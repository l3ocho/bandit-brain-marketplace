#!/usr/bin/env python3
"""PreToolUse hook (every agent): a card carries its work steps as sub-tasks before it is worked.

The rule's one home: bandit:tasks `references/execution.md` → Taking a card. Two calls are refused with exit 2
(the reason on stderr), so the call never runs:

  1. `update_tasks` moving a card to Doing (`executionState: "doing"`) while that card has no work step.
  2. A shell `git commit` whose message names a card that has no work step.

A work step is a sub-task that is not a `Gate:` line, a sprint check line or an approval line
(`Tested and approved by you`, alone or followed by `: {card id} {title}`).

The hook cannot read the board, so it reads the calling chat's own record (`transcript_path`, or a helper agent's
own file when the input carries `agent_id`), oldest first: each `get_task` answer sets a card's sub-tasks as the
app returned them; each accepted `manage_subtasks` add, and each created card's `subtasks`, adds to them. A card the
record has not read is refused too, with the read that settles it (`get_task`), so a card that already has its work
steps passes on the next try.

In a commit message a word shaped like a card id (`{prefix}-{n}`) counts only when its prefix is a board's: the prefix of a
card id or a board's `shortPrefix` seen in a board tool's call or answer in the record. `UTF-8` or `SHA-256` never
counts. The message is the command's text from `commit` on (its `-m` values and a here-document) and the file a
`-F {path}` names.

Skipped: the debug card (title `Debug: …`) and a completed card. Silent on every other call, when the payload cannot
be read, and when the record cannot be read.
"""
import json
import re
import sys
from pathlib import Path

BOARD_TOOL = re.compile(r"^mcp__.+__([a-z_]+)$")
CHECKS = ("code review passed, its fixes in", "browser check passed", "full check green", "merged into the trunk")
APPROVAL = "tested and approved by you"
SKIP = ("Debug:",)
CARD = re.compile(r"\b([A-Z][A-Z0-9]*)-(T?\d+)\b")
SHORT = re.compile(r"^[A-Za-z0-9]*[A-Za-z][A-Za-z0-9]*-[Tt]?\d+$")
SHORT_ID = re.compile(r'"shortId"\s*:\s*"([A-Za-z0-9]*[A-Za-z][A-Za-z0-9]*)-[Tt]?\d+"')
PREFIX = re.compile(r'"shortPrefix"\s*:\s*"([A-Za-z0-9]+)"')
GIT_COMMIT = re.compile(r"\bgit\b(?:\s+-C\s+\S+|\s+-c\s+\S+|\s+--[a-z-]+(?:=\S+)?)*\s+commit\b")
MESSAGE_FILE = re.compile(r"(?:^|\s)(?:-F|--file)(?:\s+|=)(\"[^\"]+\"|'[^']+'|\S+)")
OWN_LINES = ("user", "assistant")


def work_steps(titles):
    def step(t):
        low = t.strip().lower()
        return bool(low) and not low.startswith("gate:") and low not in CHECKS and not (
            low == APPROVAL or low.startswith(APPROVAL + ":"))
    return [t for t in titles or [] if isinstance(t, str) and step(t)]


def answer_of(response):
    """The tool's own answer as one mapping, whether it comes as JSON, text content or a mapping."""
    if response is None:
        return None
    if isinstance(response, str):
        try:
            return answer_of(json.loads(response))
        except ValueError:
            return None
    if isinstance(response, list):
        text = next((p.get("text") for p in response if isinstance(p, dict) and p.get("type") == "text"), None)
        return answer_of(text) if text else None
    if isinstance(response, dict) and isinstance(response.get("content"), list):
        return answer_of(response["content"])
    return response if isinstance(response, dict) else None


def text_of(response):
    """The raw text of a tool's answer, for the prefixes it shows."""
    if isinstance(response, str):
        return response
    if isinstance(response, list):
        return "\n".join(p.get("text", "") for p in response if isinstance(p, dict) and isinstance(p.get("text"), str))
    return ""


def refused(answer):
    return isinstance(answer, dict) and answer.get("ok") is False


class Record:
    """What the chat has read and written on the board, keyed by card (its short id once known)."""

    def __init__(self):
        self.steps, self.alias, self.titles, self.done, self.prefixes = {}, {}, {}, set(), set()

    def key(self, ref):
        if not isinstance(ref, str) or not ref.strip():
            return None
        ref = ref.strip()
        return self.alias.get(ref) or self.alias.get(ref.upper()) or (ref.upper() if SHORT.match(ref) else ref)

    def learn(self, uid, short, title=None):
        """Tie a uuid to its short id, moving anything recorded under the uuid alone."""
        key = short.strip().upper() if isinstance(short, str) and short.strip() else uid
        if not isinstance(key, str):
            return None
        for ref in (uid, key):
            if isinstance(ref, str) and ref != key:
                if ref in self.steps and key not in self.steps:
                    self.steps[key] = self.steps.pop(ref)
                self.alias[ref] = key
        self.alias[key] = key
        if isinstance(title, str):
            self.titles[key] = title
        if SHORT.match(key):
            self.prefixes.add(key.rsplit("-", 1)[0].upper())
        return key

    def apply(self, tool, given, answer, raw):
        given = given if isinstance(given, dict) else {}
        self.prefixes |= {p.upper() for p in SHORT_ID.findall(raw) + PREFIX.findall(raw)}
        task = given.get("taskId")
        if isinstance(task, str) and SHORT.match(task.strip()):
            self.prefixes.add(task.strip().rsplit("-", 1)[0].upper())
        if tool == "get_task" and isinstance(answer, dict):
            key = self.learn(answer.get("id"), answer.get("shortId"), answer.get("title"))
            if key and isinstance(task, str) and task.strip() and self.key(task) != key:
                self.alias[task.strip().upper() if SHORT.match(task.strip()) else task.strip()] = key  # a former id
            if key:
                self.steps[key] = [s.get("title") for s in answer.get("subtasks") or [] if isinstance(s, dict)]
                (self.done.add if answer.get("completed") else self.done.discard)(key)
        elif tool == "manage_subtasks" and given.get("action") == "add":
            key = self.key(task)
            if key and isinstance(given.get("title"), str):
                self.steps[key] = (self.steps.get(key) or []) + [given["title"]]
        elif tool == "create_tasks" and isinstance(answer, dict):
            results = answer.get("results") if isinstance(answer.get("results"), list) else []
            items = given.get("items") if isinstance(given.get("items"), list) else []
            for item, result in zip(items, results):
                if not isinstance(item, dict) or not isinstance(result, dict) or refused(result):
                    continue
                key = self.learn(result.get("taskId"), result.get("shortId"), item.get("title"))
                if key:
                    self.steps[key] = [t for t in item.get("subtasks") or [] if isinstance(t, str)]


def record_path(payload):
    """The record of the chat making the call: a helper agent's own file when the input names one."""
    main = payload.get("transcript_path")
    agent = payload.get("agent_id")
    if isinstance(main, str) and isinstance(agent, str) and agent.strip():
        own = Path(main[:-6] if main.endswith(".jsonl") else main) / "subagents" / f"agent-{agent.strip()}.jsonl"
        if own.exists():
            return str(own)
    return main


def read_record(transcript):
    """The record, or None when it cannot be read (the gate is then silent)."""
    record, calls = Record(), {}
    try:
        lines = open(transcript, encoding="utf-8", errors="replace")
    except (OSError, TypeError):
        return None
    with lines:
        for line in lines:
            try:
                entry = json.loads(line)
            except ValueError:
                continue
            if not isinstance(entry, dict) or entry.get("type") not in OWN_LINES:
                continue
            content = (entry.get("message") or {}).get("content") if isinstance(entry.get("message"), dict) else None
            for item in content if isinstance(content, list) else []:
                if not isinstance(item, dict):
                    continue
                if item.get("type") == "tool_use":
                    calls[item.get("id")] = (item.get("name"), item.get("input"))
                elif item.get("type") == "tool_result" and item.get("tool_use_id") in calls:
                    name, given = calls.pop(item["tool_use_id"])
                    m = BOARD_TOOL.match(name or "")
                    answer = answer_of(item.get("content"))
                    if m and not item.get("is_error") and not refused(answer):
                        record.apply(m.group(1), given, answer, text_of(item.get("content")))
    return record


def owed(record, refs):
    """(cards with no work step, cards the chat has not read), skipping the debug card and completed cards."""
    missing, unread = [], []
    for key in dict.fromkeys(record.key(r) for r in refs):
        if not key or key in record.done or record.titles.get(key, "").startswith(SKIP):
            continue
        if key not in record.steps:
            unread.append(key)
        elif not work_steps(record.steps[key]):
            missing.append(key)
    return missing, unread


def commit_message(command, cwd):
    """The text a `git commit` in this command carries: the command from `commit` on, and a `-F` file's text."""
    m = GIT_COMMIT.search(command or "")
    if not m:
        return None
    text = command[m.end():]
    f = MESSAGE_FILE.search(text)
    if f and f.group(1).strip("'\"") != "-":
        path = Path(f.group(1).strip("'\""))
        path = path if path.is_absolute() else Path(cwd or ".") / path
        try:
            text += "\n" + path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            pass
    return text


def refusal(tool, given, transcript, cwd=None):
    """The lines that refuse this call, or None."""
    if not isinstance(given, dict):
        return None
    m = BOARD_TOOL.match(tool or "")
    if m and m.group(1) == "update_tasks":
        refs = [i.get("taskId") for i in given.get("items") or []
                if isinstance(i, dict) and i.get("executionState") == "doing"]
        record = read_record(transcript) if refs else None
        what = "it goes to Doing only once they are there"
    elif tool == "Bash":
        text = commit_message(given.get("command"), cwd)
        record = read_record(transcript) if text is not None else None
        refs = [f"{p}-{n}" for p, n in CARD.findall(text) if p in record.prefixes] if record else []
        what = "a commit names it only once they are there"
    else:
        return None
    if record is None or not refs:
        return None
    missing, unread = owed(record, refs)
    if not missing and not unread:
        return None
    return ([f"- {c}: no work step on the board, so {what}. Write the steps you will take as sub-tasks "
             "(manage_subtasks { action: \"add\" }, one line each, a few words; an add lands at the top, so add "
             "them last to first or reorder), then get_task to read it back." for c in missing]
            + [f"- {c}: not read in this chat. get_task {c}; if it already has its work steps, retry." for c in unread])


def main():
    try:
        payload = json.load(sys.stdin)
    except Exception:
        return 0
    if not isinstance(payload, dict):
        return 0
    lines = refusal(payload.get("tool_name"), payload.get("tool_input"), record_path(payload), payload.get("cwd"))
    if not lines:
        return 0
    print("\n".join(["🧩 Work gate: a card carries the steps of its work as sub-tasks before it goes to Doing and "
                     "before a commit names it (bandit:tasks references/execution.md → Taking a card).", *lines,
                     "Then retry this call. Say in your reply which cards got their steps."]), file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())

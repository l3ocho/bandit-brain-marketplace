#!/usr/bin/env python3
"""The sprint's papers, read once: the notes file (`.sprint/{project}-sprint-notes.json`) is also the cache of their text.

The app's `notes_get` has no section read: it returns a note's whole text. So each paper is read with it only when it
changed since the notes file last held it (its `updatedAt` in `notes_list`), and an agent that needs one part of a
paper gets that part from this file, never the whole note. Contract: references/templates.md → Notes file.

Usage (every command takes --project SLUG, or --file PATH for the notes file):
  papers.py sync --log --board BOARD_ID [--logs DIR] | sync --list ANSWER [--list ANSWER] [--sprints ANSWER]
        Rebuild the file's index from the board's newest `notes_list` answers (live, then archived: true) and its
        newest `get_sprints { boardId }` answer, as this project's chat logs hold them (a large answer from the file
        the harness saved it to), or from answer files. Keeps each paper's text whose updatedAt is unchanged; prints one
        `read {id} · {title}` line per paper to read with notes_get, then `papers: {kept} kept, {n} to read`.
        Exit 0 nothing to read · 1 read the named notes and `put` them.
  papers.py put --log [--logs DIR] | put ANSWER [ANSWER …]
        Store each paper at the updatedAt notes_list shows. With --log, from this project's Claude Code chat logs (each
        session and its subagents, ~/.claude/projects/{repo path}): a paper's last notes_get answer, then each
        notes_update_section and notes_update the chats made after it, replayed as the app does and kept only when the
        rebuilt text has the length (`bodyChars`) and headings the app answered. No text is typed again. Or answer files. Prints `put {title}`, then `read …` for each paper still to read.
        Exit 0 every paper stored · 1 some still to read.
  papers.py headings (--id ID | --role ROLE --sprint NAME | --title T)
        The paper's headings, each with its section's size in characters.
  papers.py section (--id ID | --role ROLE --sprint NAME | --title T) --heading H [--heading H …] [--updated T]
        Print only those sections, each with its heading. With --updated (what notes_list shows now), a stored copy
        of another time refuses: read the note and `put` it first.

ANSWER files may hold the tool's JSON as returned, or wrapped as a list of {type, text} blocks.
Exit codes: 0 ok · 1 notes to read (sync) · 2 usage · 3 no notes file or no such paper · 4 stale copy · 5 bad answer.
"""
import argparse
import datetime
import json
import os
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_sprint import note_key  # noqa: E402

ROLES = ("sprint-plan", "execution-prompt", "ledger", "handover-report", "wave-report", "sprint-wbs", "wave-note",
         "review-record")


def fail(code, msg):
    print(f"papers: {msg}", file=sys.stderr)
    sys.exit(code)


# ── answers ───────────────────────────────────────────────────────────────────
def load_answer(path):
    """A tool answer as a dict, from the file as the harness saved it or as written out."""
    try:
        raw = Path(path).read_text(encoding="utf-8")
    except OSError as e:
        fail(5, f"cannot read {path}: {e}")
    data = None
    try:
        data = json.loads(raw)
    except ValueError:
        start = raw.find("{")
        if start >= 0:
            try:
                data, _ = json.JSONDecoder().raw_decode(raw[start:])
            except ValueError:
                data = None
    if isinstance(data, list):  # [{type: text, text: "<json>"}]
        text = "".join(b.get("text", "") for b in data if isinstance(b, dict))
        try:
            data = json.loads(text)
        except ValueError:
            data = None
    if isinstance(data, dict) and isinstance(data.get("result"), (dict, list, str)) and "ok" not in data:
        inner = data["result"]
        data = json.loads(inner) if isinstance(inner, str) else inner
    if not isinstance(data, dict):
        fail(5, f"{path} holds no tool answer in JSON")
    if data.get("ok") is False:
        fail(5, f"{path} is a refusal: {data.get('code')} {data.get('reason', '')}".rstrip())
    return data


def rows_of(answer, path):
    if isinstance(answer.get("notes"), list):
        return answer["notes"]
    fail(5, f"{path} is not a notes_list answer (no `notes` list)")


def sprints_of(answer, path):
    rows = answer.get("sprints") if isinstance(answer, dict) else None
    if rows is None and isinstance(answer, dict) and isinstance(answer.get("result"), list):
        rows = answer["result"]
    if not isinstance(rows, list):
        fail(5, f"{path} is not a get_sprints answer (no list of sprints)")
    return sorted(({"name": str(s["name"]), "status": str(s.get("status") or "")} for s in rows if s.get("name")),
                  key=lambda s: s["name"])


def load_list_or_sprints(path):
    """get_sprints { boardId } answers a bare list: accept it as well as {sprints: [...]}."""
    raw = Path(path).read_text(encoding="utf-8")
    try:
        data = json.loads(raw)
    except ValueError:
        data = load_answer(path)
    if isinstance(data, list) and data and isinstance(data[0], dict) and "type" in data[0] and "text" in data[0]:
        data = json.loads("".join(b.get("text", "") for b in data))
    return {"sprints": data} if isinstance(data, list) else data


# ── the notes file ────────────────────────────────────────────────────────────
def notes_path(args):
    if args.file:
        return Path(args.file)
    if not args.project:
        fail(2, "give --project SLUG or --file PATH")
    root = Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())
    return root / ".sprint" / f"{args.project}-sprint-notes.json"


def read_file(path, must=True):
    if not path.exists():
        if must:
            fail(3, f"no notes file at {path}: run sync first")
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except ValueError as e:
        fail(3, f"the notes file {path} is not JSON ({e}): run sync again")


def write_file(path, data):
    data["notes"].sort(key=lambda n: (n["title"], n.get("id") or ""))
    for n in data["notes"]:
        n["tags"], n["cards"] = sorted(n["tags"]), sorted(n["cards"])
    data["titles"] = sorted(data.get("titles") or [])
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    tmp.replace(path)


def is_paper(project, row):
    tags = [str(t) for t in row.get("tags") or []]
    title = str(row.get("title") or "")
    return (any(t.startswith("sprint-") or t.startswith("role/") for t in tags)
            or title.startswith(f"{project}-sprint-") or title.startswith(f"{project}-review-sprint-")
            or row.get("kind") == "brief")


def cards_of(row):
    return [str(c.get("shortId") or c.get("id")) if isinstance(c, dict) else str(c) for c in row.get("cards") or []]


def cmd_sync(args):
    path = notes_path(args)
    old = read_file(path, must=False) or {}
    project = args.project or old.get("project") or ""
    if not project:
        fail(2, "give --project SLUG: the file has none yet")
    cached = {n.get("id"): n for n in old.get("notes", []) if n.get("id")}
    notes, titles, to_read, seen = [], [], [], set()
    lists, logged_sprints = [], None
    if args.log:
        if not args.board:
            fail(2, "sync --log needs --board BOARD_ID")
        found, logged_sprints = lists_from_logs(log_dir(args), args.board)
        if "live" not in found or "archived" not in found:
            fail(3, f"the logs hold no {' and no '.join(k for k in ('live', 'archived') if k not in found)} notes_list "
                    f"of board {args.board}: call notes_list {{ boardId }} and {{ boardId, archived: true }} first")
        lists = [found["live"], found["archived"]]
    lists += [rows_of(load_answer(lst), lst) for lst in args.list or []]
    if not lists:
        fail(2, "give --log --board BOARD_ID, or --list ANSWER")
    for rows in lists:
        for row in rows:
            nid = str(row.get("id") or "")
            if not nid or nid in seen:
                continue
            seen.add(nid)
            if not is_paper(project, row):
                titles.append(str(row.get("title") or ""))
                continue
            updated = str(row.get("updatedAt") or "")
            prev = cached.get(nid)
            fresh = bool(prev) and prev.get("updated") == updated and prev.get("text") is not None
            notes.append({"id": nid, "title": str(row.get("title") or ""), "kind": str(row.get("kind") or ""),
                          "status": str(row.get("status") or ""), "tags": [str(t) for t in row.get("tags") or []],
                          "cards": cards_of(row), "listed": updated, "updated": updated if fresh else "",
                          "text": prev["text"] if fresh else None})
            if not fresh:
                to_read.append(notes[-1])
    if args.sprints:
        sprints = sprints_of(load_list_or_sprints(args.sprints), args.sprints)
    elif logged_sprints is not None:
        sprints = sprints_of({"sprints": logged_sprints}, "the logs")
    else:
        sprints = old.get("sprints")
    data = {"project": project, "built": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
            "notes": notes, "titles": titles}
    if sprints is not None:
        data["sprints"] = sprints
    write_file(path, data)
    for n in sorted(to_read, key=lambda n: n["title"]):
        print(f"read {n['id']} · {n['title']}")
    print(f"papers: {len(notes) - len(to_read)} kept, {len(to_read)} to read · {len(titles)} other titles · {path}")
    return 1 if to_read else 0


def log_dir(args):
    if args.logs:
        return Path(args.logs)
    root = Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()).resolve()
    return Path.home() / ".claude" / "projects" / re.sub(r"[/.]", "-", str(root))


SAVED = re.compile(r"saved to (\S+?)(?:[.,;)]?\s|[.,;)]?$)")


def answer_of(text):
    """A tool answer from its text in a log: the JSON itself, or the file the harness saved a large answer to."""
    try:
        return json.loads(text)
    except ValueError:
        pass
    m = SAVED.search(text or "")
    if not m:
        return None
    try:
        saved = Path(m.group(1)).read_text(encoding="utf-8")
        data = json.loads(saved)
    except (OSError, ValueError):
        return None
    if isinstance(data, list):  # [{type: text, text: "<json>"}]
        try:
            data = json.loads("".join(b.get("text", "") for b in data if isinstance(b, dict)))
        except ValueError:
            return None
    return data


def when(stamp):
    """An app time (`2026-12-14 16:05:36.48-05` or ISO) as a datetime, for ordering; None when unreadable."""
    s = str(stamp or "").strip().replace(" ", "T", 1)
    s = re.sub(r"([+-]\d\d)$", r"\1:00", s)
    try:
        return datetime.datetime.fromisoformat(s)
    except ValueError:
        return None


def events_from_logs(folder):
    """Every note read and note text write in the chat logs of the folder (each session and its subagents):
    {id: [(time, order, kind, data)]}, kind `get` (data: the note), `section` (heading, text, chars, headings)
    or `whole` (text, chars, headings). Only answers that say the write held what was sent are kept."""
    out = {}
    files = sorted(folder.glob("*.jsonl")) + sorted(folder.glob("*/subagents/*.jsonl"))
    for f in files:
        calls = {}
        try:
            lines = f.read_text(encoding="utf-8").splitlines()
        except OSError:
            continue
        for line in lines:
            if "notes_" not in line and '"tool_result"' not in line:
                continue
            try:
                row = json.loads(line)
            except ValueError:
                continue
            content = (row.get("message") or {}).get("content")
            for block in content if isinstance(content, list) else []:
                if not isinstance(block, dict):
                    continue
                if block.get("type") == "tool_use":
                    name = str(block.get("name") or "")
                    for kind in ("notes_update_section", "notes_update", "notes_get"):
                        if name.endswith(kind):
                            calls[block.get("id")] = (kind, block.get("input") or {})
                            break
                    continue
                if block.get("type") != "tool_result" or block.get("tool_use_id") not in calls:
                    continue
                kind, given = calls[block["tool_use_id"]]
                inner = block.get("content")
                text = inner if isinstance(inner, str) else "".join(x.get("text", "") for x in inner or [] if isinstance(x, dict))
                answer = answer_of(text)
                note = answer.get("note") if isinstance(answer, dict) and answer.get("ok") else None
                if not isinstance(note, dict) or not note.get("id"):
                    continue
                stamp = when(note.get("updatedAt"))
                if stamp is None:
                    continue
                if kind == "notes_get" and isinstance(note.get("body"), str):
                    out.setdefault(note["id"], []).append((stamp, 1, "get", note))
                elif kind == "notes_update_section" and answer.get("sectionMatches") is True and "bodyChars" in note:
                    out.setdefault(note["id"], []).append((stamp, 0, "section", {
                        "heading": str(given.get("heading") or ""), "text": str(given.get("text") or ""),
                        "chars": note["bodyChars"], "headings": note.get("headings"), "updatedAt": note.get("updatedAt")}))
                elif kind == "notes_update" and answer.get("textMatches") is True and "bodyChars" in note \
                        and isinstance(given.get("text"), str):
                    out.setdefault(note["id"], []).append((stamp, 0, "whole", {
                        "text": given["text"], "chars": note["bodyChars"], "headings": note.get("headings"),
                        "updatedAt": note.get("updatedAt")}))
    return out


def lists_from_logs(folder, board):
    """The newest notes_list answers of the board in the logs, live and archived, and its newest get_sprints
    answer: ({"live": rows, "archived": rows}, sprints or None). A large answer is read from the file it was saved to."""
    found, sprints = {}, None
    files = sorted(folder.glob("*.jsonl")) + sorted(folder.glob("*/subagents/*.jsonl"))
    for f in files:
        calls = {}
        try:
            lines = f.read_text(encoding="utf-8").splitlines()
        except OSError:
            continue
        for line in lines:
            if board not in line and '"tool_result"' not in line:
                continue
            try:
                row = json.loads(line)
            except ValueError:
                continue
            content = (row.get("message") or {}).get("content")
            for block in content if isinstance(content, list) else []:
                if not isinstance(block, dict):
                    continue
                if block.get("type") == "tool_use":
                    name, given = str(block.get("name") or ""), block.get("input") or {}
                    if given.get("boardId") == board and (name.endswith("notes_list") or name.endswith("get_sprints")):
                        if name.endswith("notes_list") and any(given.get(k) for k in ("folderId", "groupId", "sprintId", "type", "tags", "boardNotesOnly")):
                            continue  # a narrowed list is not the board's list
                        calls[block.get("id")] = ("sprints" if name.endswith("get_sprints") else
                                                  "archived" if given.get("archived") else "live")
                    continue
                if block.get("type") != "tool_result" or block.get("tool_use_id") not in calls:
                    continue
                kind = calls[block["tool_use_id"]]
                inner = block.get("content")
                text = inner if isinstance(inner, str) else "".join(x.get("text", "") for x in inner or [] if isinstance(x, dict))
                answer = answer_of(text)
                stamp = str(row.get("timestamp") or "")
                if kind == "sprints" and isinstance(answer, list):
                    if sprints is None or stamp >= sprints[0]:
                        sprints = (stamp, answer)
                elif isinstance(answer, dict) and isinstance(answer.get("notes"), list):
                    if kind not in found or stamp >= found[kind][0]:
                        found[kind] = (stamp, answer["notes"])
    return {k: v[1] for k, v in found.items()}, (sprints[1] if sprints else None)


def heading_marks(text):
    return [("#" * h[2] + (" " + h[3] if h[3] else "")) for h in headings_of(text.split("\n"))]


def replay(entry, events):
    """The paper's text at the time notes_list shows, rebuilt from its reads and writes in the logs; None when the
    logs do not hold every change up to then. A write counts only when the rebuilt text has the length and the
    headings the app answered with."""
    state = (entry["text"], when(entry.get("updated"))) if entry.get("text") is not None and entry.get("updated") else None
    for stamp, _, kind, data in sorted(events, key=lambda e: (e[0], e[1])):
        if kind == "get":
            state = (str(data["body"]), stamp)
            continue
        if state is None or (state[1] and stamp < state[1]):
            continue
        if kind == "section":
            try:
                new = replace_section(state[0], data["heading"], data["text"])
            except SystemExit:
                state = None
                continue
        else:
            new = data["text"] if js_length(data["text"]) == data["chars"] else data["text"].strip()
        ok = js_length(new) == data["chars"] and (data["headings"] is None or heading_marks(new) == list(data["headings"]))
        state = (new, stamp) if ok else None
    listed = when(entry.get("listed"))
    if state is None or listed is None or state[1] != listed:
        return None
    return state[0]


def store(entry, note):
    entry.update({"text": str(note["body"]), "updated": str(note.get("updatedAt") or ""),
                  "title": str(note.get("title") or entry["title"]), "status": str(note.get("status") or entry["status"]),
                  "tags": [str(t) for t in note.get("tags") or entry["tags"]]})


def fresh(entry):
    return entry.get("text") is not None and entry.get("updated") == entry.get("listed", entry.get("updated"))


def cmd_put(args):
    path = notes_path(args)
    data = read_file(path)
    by_id = {n.get("id"): n for n in data["notes"]}
    for ans in args.answers:
        note = load_answer(ans).get("note")
        if not isinstance(note, dict) or "body" not in note:
            fail(5, f"{ans} is not a notes_get answer (no note body)")
        if note.get("id") not in by_id:
            fail(3, f"{note.get('title')} ({note.get('id')}) is not a paper of the notes file: run sync first")
        if note.get("updatedAt") == by_id[note["id"]].get("listed"):
            store(by_id[note["id"]], note)
            print(f"put {by_id[note['id']]['title']} · {len(note['body'])} chars")
    if args.log:  # the reads and writes this project's chats already made: no text is typed again
        events = events_from_logs(log_dir(args))
        for entry in sorted(data["notes"], key=lambda e: e["title"]):
            if fresh(entry) or entry["id"] not in events:
                continue
            text = replay(entry, events[entry["id"]])
            if text is not None:
                entry.update({"text": text, "updated": entry["listed"]})
                print(f"put {entry['title']} · {len(text)} chars")
    write_file(path, data)
    missing = [n for n in data["notes"] if not fresh(n)]
    for n in sorted(missing, key=lambda n: n["title"]):
        print(f"read {n['id']} · {n['title']}")
    print(f"papers: {len(data['notes']) - len(missing)} stored, {len(missing)} still to read")
    return 1 if missing else 0


# ── sections: the app's own reading (BanditBrain src/domains/notes/server/noteSections.ts, ported line for line) ──
HEADING_RE = re.compile(r"^ {0,3}(#{1,6})(?:[ \t]+(.*?))?(?:[ \t]+#+)?[ \t]*$")
BACKTICK_FENCE = re.compile(r"^ {0,3}(`{3,})[^`]*$")
TILDE_FENCE = re.compile(r"^ {0,3}(~{3,})")
SETEXT = re.compile(r"^ {0,3}(=+|-+)[ \t]*$")
NOT_PARAGRAPH = re.compile(r"^ {0,3}(?:[-+*][ \t]|\d+[.)][ \t]|>|\||#{1,6}(?:[ \t]|$)|`{3,}|~{3,})")
FENCE_CLOSE = re.compile(r"^ {0,3}(`{3,}|~{3,})[ \t]*$")


def bare(line):
    return line[:-1] if line.endswith("\r") else line


def atx_words(words):
    w = (words or "").strip()
    return "" if re.fullmatch(r"#+", w) else w


def headings_of(lines):
    """[(first line, last line, level, words)] as the app reads them: ATX and setext, fenced code left out."""
    out, fence, paragraph = [], None, []
    for i, raw in enumerate(lines):
        line = bare(raw)
        if fence is not None:
            m = FENCE_CLOSE.match(line)
            if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence):
                fence = None
            continue
        m = BACKTICK_FENCE.match(line) or TILDE_FENCE.match(line)
        if m:
            fence, paragraph = m.group(1), []
            continue
        h = HEADING_RE.match(line)
        if h:
            out.append((i, i, len(h.group(1)), atx_words(h.group(2))))
            paragraph = []
            continue
        u = SETEXT.match(line)
        if u and paragraph:
            words = " ".join(bare(lines[at]).strip() for at in paragraph)
            out.append((paragraph[0], i, 1 if u.group(1)[0] == "=" else 2, words))
            paragraph = []
            continue
        if line.strip() == "" or NOT_PARAGRAPH.match(line) or u:
            paragraph = []
        else:
            paragraph.append(i)
    return out


def asked_heading(heading):
    m = HEADING_RE.match(heading.strip())
    if m and m.group(2) is not None:
        return len(m.group(1)), atx_words(m.group(2))
    return None, heading.strip()


def found_heading(text, heading):
    """(lines, headings, the one asked for); refuses none or two, as the app does."""
    level, words = asked_heading(heading)
    lines = text.split("\n")
    hs = headings_of(lines)
    hits = [h for h in hs if h[3] == words and (level is None or h[2] == level)]
    if not words or not hits:
        fail(3, f"no heading `{heading}` in the paper")
    if len(hits) > 1:
        fail(3, f"two headings `{heading}`: name it with its level (## …)")
    return lines, hs, hits[0]


def section_lines(text, heading):
    lines, hs, found = found_heading(text, heading)
    nxt = next((h for h in hs if h[0] > found[1] and h[2] <= found[2]), None)
    return lines, found, (nxt[0] if nxt else len(lines))


def section_text(text, heading):
    """The text under the heading as the app reads it: whitespace at the ends left out."""
    lines, found, stop = section_lines(text, heading)
    return found, "\n".join(lines[found[1] + 1:stop]).strip()


def new_lines(text, found):
    lines = text.split("\n")
    first = next((i for i, ln in enumerate(lines) if bare(ln).strip()), -1)
    if first != -1:
        echo = HEADING_RE.match(bare(lines[first]))
        if echo and len(echo.group(1)) == found[2] and atx_words(echo.group(2)) == found[3]:
            del lines[:first + 1]
    keep = [i for i, ln in enumerate(lines) if bare(ln).strip()]
    return lines[keep[0]:keep[-1] + 1] if keep else []


def replace_section(text, heading, new):
    lines, found, stop = section_lines(text, heading)
    before, after = lines[:found[1] + 1], lines[stop:]
    section = new_lines(new, found)
    return "\n".join(before + ([""] + section if section else []) + ([""] + after if after else []))


def js_length(text):
    """A string's length as the app counts it (JavaScript: UTF-16 code units), which `bodyChars` gives."""
    return len(text.encode("utf-16-le")) // 2


def pick(args, data):
    notes = data["notes"]
    if args.id:
        hits = [n for n in notes if n.get("id") == args.id]
    elif args.title:
        hits = [n for n in notes if n["title"] == args.title]
    elif args.role and args.sprint:
        project = data.get("project") or ""
        hits = [n for n in notes if f"role/{args.role}" in n["tags"] and f"sprint-{args.sprint}" in n["tags"]]
        if not hits:  # a paper written before the role tags: its older title
            want = {"sprint-plan": "plan", "execution-prompt": "handover-prompt", "ledger": "progress",
                    "handover-report": "handover-report", "wave-report": "wave-report", "sprint-wbs": "wbs"}.get(args.role)
            hits = [n for n in notes if want and note_key(project, n["title"], n["tags"]) == f"{project}-sprint-{args.sprint}-{want}"]
    else:
        fail(2, "name the paper: --id, --title, or --role with --sprint")
    if not hits:
        fail(3, "no such paper in the notes file: run sync")
    if len(hits) > 1:
        fail(3, f"{len(hits)} papers match: name it by --id")
    note = hits[0]
    if not fresh(note):
        fail(4, f"{note['title']} is not stored at its last change: read it with notes_get and put it")
    if args.updated is not None and note.get("updated") != args.updated:
        fail(4, f"{note['title']} changed since it was stored ({note.get('updated')} → {args.updated}): read it with notes_get and put it")
    return note


def cmd_headings(args):
    note = pick(args, read_file(notes_path(args)))
    text = note["text"]
    lines = text.split("\n")
    hs = headings_of(lines)
    print(f"{note['title']} · {len(text)} chars · updated {note.get('updated')}")
    for i, (first, last, level, words) in enumerate(hs):
        stop = next((h[0] for h in hs[i + 1:] if h[2] <= level), len(lines))
        print(f"{'#' * level} {words} · {len(chr(10).join(lines[last + 1:stop]).strip())} chars")
    return 0


def cmd_section(args):
    note = pick(args, read_file(notes_path(args)))
    for h in args.heading:
        found, body = section_text(note["text"], h)
        print(f"{'#' * found[2]} {found[3]}\n\n{body}\n")
    return 0


def main(argv):
    ap = argparse.ArgumentParser(add_help=True, usage=__doc__)
    ap.add_argument("--project")
    ap.add_argument("--file")
    sub = ap.add_subparsers(dest="cmd")
    s = sub.add_parser("sync")
    s.add_argument("--list", action="append")
    s.add_argument("--sprints")
    s.add_argument("--log", action="store_true")
    s.add_argument("--board")
    s.add_argument("--logs")
    p = sub.add_parser("put")
    p.add_argument("answers", nargs="*")
    p.add_argument("--log", action="store_true")
    p.add_argument("--logs")
    for name in ("headings", "section"):
        q = sub.add_parser(name)
        q.add_argument("--id")
        q.add_argument("--title")
        q.add_argument("--role", choices=ROLES)
        q.add_argument("--sprint")
        q.add_argument("--updated")
        if name == "section":
            q.add_argument("--heading", action="append", required=True)
    try:
        args = ap.parse_args(argv)
    except SystemExit:
        return 2
    run = {"sync": cmd_sync, "put": cmd_put, "headings": cmd_headings, "section": cmd_section}
    if args.cmd not in run:
        print(__doc__)
        return 2
    return run[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

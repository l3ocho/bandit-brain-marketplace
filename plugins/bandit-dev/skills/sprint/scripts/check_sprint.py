#!/usr/bin/env python3
"""Checks a project's bandit-dev:sprint papers from its notes file. Exit 1 on any error.

The notes file is built by the sprint helper through bandit:notes from the app's Notes
(references/templates.md → Notes file): `.sprint/{project}-sprint-notes.json` at the root of the repository, a JSON
object `{"project", "built", "notes": [{"title", "kind", "status", "tags", "cards", "text"}], "titles": [...],
"sprints": [{"name", "status"}]}` (`sprints` the home board's sprints from get_sprints, absent in an older file): in
`notes` every paper, WBS note and targets note of the project and every brief of the project whatever its tag (the
Inbox, the project's root and the domain's inbox included), in `titles` the titles of the project's other notes. A sprint's papers are the notes
tagged `sprint-{name}`; a paper is found by its role tag (`role/ledger`, …), or by its older title when it has
none (`note_key`). No script reads the app.

Rules (each one a failure, not a warning):
  SP1  every sprint has its plan, handover prompt and ledger: notes titled {project}-sprint-{name}-{record} with its tag
       (a sprint kept in the app: the ledger from plan step 1, the plan once step 7 is done, the prompt once committed);
       a note with such a title but not the tag is named as an untagged paper, and a `sprint-{name}` tag on notes when
       no paper of that sprint exists (and it is not named in `--closed`) is one line: the tag names no sprint.
       With the file's `sprints` list (the board's sprints in the app) a sprint there in Planning with no paper
       yet is valid (its briefs carry the tag before plan step 1 writes the ledger), a sprint there in a later status
       with no paper is named by its missing papers, and only a tag the app has no sprint for names no sprint; a file
       without the list (an older helper's) keeps the rule above
  SP2  a brief (kind brief) linked to a card of a sprint (a card row of the ledger's tables) carries that sprint's tag
  SP3  no two notes of the project share a title, `notes` and `titles` together (the scripts find a paper by its title)
  SP6  one brief per card: a card has at most one brief that is not archived (a card detached from a closing sprint
       carries everything into that one note, which waits in the inbox; its ledger row says "detached")
  SP7  a sprint whose ledger says it is committed (a `Committed:` line, written at plan step 12) has its independent
       plan review record, a note titled {project}-review-sprint-{name}-YYYY-MM-DD with the sprint's tag
  SP9  a sprint kept in the app (its ledger has a `Sprint record:` line) lists the 12 plan steps in order in
       its ## Plan steps table; a step marked done carries a YYYY-MM-DD date and its evidence; a committed ledger has steps 1 to 11 done
  SP10 a committed sprint kept in the app has a ## Waves table, one row per wave in order (the one place of the wave
       order); a wave marked done carries its evidence and needs only the waves it depends on to be done (a card under
       `Blocked by` in the ## Batch table, or a pair on the plan's `Lands after:` line); every card it names has a row in
       the Waves and cards table (the card in its first cell, or in its second after a Wave cell)
       (a ledger with no `Sprint record:` line, written before sprints were records in the app, is skipped by SP9 and SP10)
  SP11 a committed sprint kept in the app has, for every wave marked done in its ## Waves table (sprints committed after
       2026-11-04), a section `## 🌊 Wave {n}` in its wave report {project}-sprint-{name}-wave-report holding a
       `#### ⏱️ Flow` and a `#### 🪙 Tokens` block; a wave of one card may instead carry its numbers on its card's row
       of the Waves and cards table, a Numbers cell holding `Time:` and `Total:` (wave_flow.py --row), with no section;
       a wave of one card that is not a build card (not in the ## Batch table, as the design card the user runs in a
       design session) passes with `Time:` and `Total:` written as `not measured`, since no wave chat ran to measure it
  SP13 a committed sprint kept in the app (committed after 2026-11-08) has, in its step 9 evidence, `{card}: {n} steps`
       (n at least 1, build steps only) for every card in its ## Batch table: every planned card carries its build steps as sub-tasks
  SP14 a live sprint's plan (not archived, its sprint not closed as SP15 reads it) leaves nothing for after debug: its `Items to register` section
       schedules no item for the close, the release or after the sprint (`trigger: sprint close`, `at close`,
       `after the release`, `after the sprint`); a repository change is done in a wave or in debug, before the release
  SP15 a closed sprint keeps no paper and no WBS unarchived: a sprint whose ledger records the close (`Status: Closed …`,
       `Current wave: Sprint closed`), whose ledger is archived, or that is named in `--closed` (closed or cancelled in the app)
       fails while a note with its tag, or its WBS note {project}-sprint-{name}-wbs, has a status other than archived;
       a plan linked to a card with status done is settled too (the app keeps such a plan at its card's state and
       refuses to archive it)
  SP16 a live sprint (plan not archived, sprint not closed) committed on or after 2026-11-30 has, in its plan, a
       `## {card} …` section for every card in its ## Batch table holding `### Already there` (what earlier work
       delivered and the card keeps), `### Build steps` (numbered lines, each naming a file in backticks) and, on a
       card that names the design handover (a `Design:` line or the "matches the design handover" row), `### Handover map`
       (one `→` line per handover part): the plan is the build's instruction, nothing left to the build to work out
  SP17 a committed sprint whose ledger says `UX gates: on` (written at plan step 1 when the project's settings turn the
       UX gates on) has, in its plan, a `UX review:` line: the review's date and its log entry, or `skipped on the
       user's word, {date}` (plan step 2); a ledger without that line is never checked, so a sprint committed before
       the gates were on passes
Retired with app 0.56.0, whose sprint page draws the map: SP12 (the sprint map page beside the notes file).
Retired with the vault (2.0.0): SP4 (a vault note's frontmatter). Retired with the vault folder: SP5 (the project folder's root; bandit:audit's S16, retired with it) and the `--listing`
mode; SP8 is the repo checker's rule on this script's Stop hook.

Usage:
  check_sprint.py [--notes FILE] [--closed NAME[,NAME…]]
                           (--notes defaults to .sprint/{project}-sprint-notes.json at the root of the repository,
                            {project} from the `project:` line of the repo CLAUDE.md Project Context;
                            --closed: sprints closed or cancelled in the app, from get_sprints)
  No notes file, or one that is not a notes file: says it could not read the notes file (exit 1).
  check_sprint.py --hook   (Stop hook: reads the hook JSON on stdin, checks only when the chat used the sprint helper:
                            a Skill call or a typed /bandit-dev:sprint command, or a tool call on a notes file, never
                            the skill's name in the chat's lists; the project is the repository's own (its Project Context). A missing notes file is said
                            in a notice (exit 0); one built before the session began is said in a notice only when the chat
                            wrote a sprint paper (a notes write naming a sprint tag or a paper's title), and is otherwise
                            silent; an error in a notes file built in this session is a reminder (systemMessage, exit 0): Stop hooks never block)
"""
import argparse
import json
import os
import re
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

RECORDS = ("plan", "handover-prompt", "progress")
# A card row of a ledger table: the card ids in the second cell (`| Wave {n} | {card}, {card} |`, an older Waves and cards
# row `| {n} | {card} |`) or in the first (`| {card} | {branch} |`, the Waves and cards row with no Wave cell).
CARD_FIRST = re.compile(r"^\|\s*((?:[A-Z0-9]*[A-Z][A-Z0-9]*-T?\d+)(?:\s*,\s*[A-Z0-9]*[A-Z][A-Z0-9]*-T?\d+)*)\s*\|", re.M)
CARD_ROW = re.compile(r"^\|\s*[^|]+\|\s*((?:[A-Z0-9]*[A-Z][A-Z0-9]*-T?\d+)(?:\s*,\s*[A-Z0-9]*[A-Z][A-Z0-9]*-T?\d+)*)\s*\|", re.M)
CARD_ID = re.compile(r"[A-Z0-9]*[A-Z][A-Z0-9]*-T?\d+")  # a proper id ({prefix}-{n}) or a temporary one ({prefix}-T{n}); a prefix may hold digits
COMMITTED = re.compile(r"^\W*Committed:", re.M)
STEPS = ("Select and freeze the batch", "Spec completeness check, per card", "Close the open questions",
         "Size and classify", "Cross-card analysis", "Sequence", "Write the one technical plan", "Risk and rollback",
         "Definition of ready, per card", "Approval gate", "Independent plan review", "Commit the sprint")
SPRINT_RECORD = re.compile(r"^\W*Sprint record:", re.M)
STEP_ROW = re.compile(r"^\|\s*(\d{1,2})\s*\|\s*([^|]+?)\s*\|\s*([^|]*?)\s*\|\s*((?:[^|\\]|\\.)*?)\s*\|\s*$", re.M)
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
# SP11 holds for sprints committed after the release that brought the wave report;
# an earlier sprint never had them.
REPORTS_FROM = "2026-11-04"
# SP13 holds for sprints committed after the release that brought the build-step count; an earlier sprint never had it.
STEPS_FROM = "2026-11-08"
BATCH_CARD = re.compile(r"^\|\s*([A-Z0-9]*[A-Z][A-Z0-9]*-T?\d+)\s*\|", re.M)
COMMITTED_ON = re.compile(r"^\W*Committed:\W*(\d{4}-\d{2}-\d{2})", re.M)
LANDS_AFTER = re.compile(r"^\W*Lands after:\s*(.+)$", re.M)
LANDS_PAIR = re.compile(r"^\s*([A-Z0-9]*[A-Z][A-Z0-9]*-T?\d+)\s+after\s+(.+?)\s*\.?\s*$")
CLOSED = re.compile(r"^\W*(?:Status:\W*(?:Closed|Cancelled)\b|Current wave:\W*Sprint closed\b)", re.M | re.I)
OWED = re.compile(r"trigger\s*:[^)\n]*\b(?:close|closing|release)\b|\b(?:at|on|during|after)\s+(?:the\s+)?(?:sprint\s+)?"
                  r"(?:close|closing|release)\b|\bafter the sprint\b", re.I)
WAVE_ROW = re.compile(r"^\|\s*Wave\s+(\d+)\s*\|\s*([^|]+?)\s*\|\s*([^|]*?)\s*\|\s*((?:[^|\\]|\\.)*?)\s*\|\s*$", re.M)
SPRINT_TAG = re.compile(r"^sprint-(.+)$")
NOTES_NAME = "{project}-sprint-notes.json"
RULES = "SP1-SP3, SP6, SP7, SP9-SP11, SP13-SP17"
# SP16 holds for sprints committed on or after the release that brought the plan's three blocks.
INSTRUCTIONS_FROM = "2026-11-30"
FILE_REF = re.compile(r"`[^`\n]*(?:/|\.[A-Za-z0-9]{1,6}\b)[^`\n]*`")
UX_GATES = re.compile(r"^\W*UX gates:\W*on\b", re.M | re.I)
UX_REVIEW_LINE = re.compile(r"^\W*UX review:\s*(?:\d{4}-\d{2}-\d{2}\s*·\s*\S.*|skipped on the user's word, \d{4}-\d{2}-\d{2})\s*$", re.M)
DESIGN_CARD = re.compile(r"^\W*Design:|matches the design handover", re.M | re.I)
FIELDS = ("title", "kind", "status", "tags", "cards", "text")
# A note is found by its role tag (bandit:notes conventions §4, Roles), or by its older title when it has none. Each
# note gets a key: the older title its role stands for, so one lookup serves notes of both kinds.
ROLE_TAG = re.compile(r"^role/(.+)$")
WAVE_TAG = re.compile(r"^wave-(\d+)$")
SPRINT_ROLES = {"sprint-plan": "plan", "execution-prompt": "handover-prompt", "ledger": "progress",
                "handover-report": "handover-report", "wave-report": "wave-report", "sprint-wbs": "wbs"}
UNDATED = "0000-00-00"  # a review record found by its role tag: its key's date, which no check reads


def note_key(project: str, title: str, tags: list) -> str:
    """The older title a note's role tag stands for, or its own title when it carries no role tag the scripts know."""
    role = next((m.group(1) for m in map(ROLE_TAG.match, tags) if m), None)
    if role == "sprint-targets":
        return f"{project}-sprint-targets"
    name = next((m.group(1) for m in map(SPRINT_TAG.match, tags) if m), None)
    if role is None or name is None:
        return title
    if role in SPRINT_ROLES:
        return f"{project}-sprint-{name}-{SPRINT_ROLES[role]}"
    if role == "review-record":
        dated = re.search(r"\d{4}-\d{2}-\d{2}", title)
        return f"{project}-review-sprint-{name}-{dated.group(0) if dated else UNDATED}"
    wave = next((m.group(1) for m in map(WAVE_TAG.match, tags) if m), None)
    if role == "wave-note" and wave:
        return f"{project}-sprint-{name}-wave-{wave}"
    return title


def section(text: str, heading: str) -> str:
    m = re.search(rf"^##\s+{re.escape(heading)}\s*$", text, re.M)
    if not m:
        return ""
    nxt = re.search(r"^##\s", text[m.end():], re.M)
    return text[m.end(): m.end() + nxt.start() if nxt else None]


class NotesFileError(Exception):
    """The notes file is missing, is not JSON, or is not in the notes file's shape."""


def load_notes(path) -> dict:
    """The notes file as a dict, each note with every field (title and text strings, tags and cards lists)."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise NotesFileError(f"could not read the notes file {path}: {exc}") from exc
    if not isinstance(data, dict) or not isinstance(data.get("notes"), list):
        raise NotesFileError(f"could not read the notes file {path}: not a JSON object with a `notes` list")
    notes = []
    for i, note in enumerate(data["notes"]):
        if not isinstance(note, dict) or not isinstance(note.get("title"), str) or not note["title"]:
            raise NotesFileError(f"could not read the notes file {path}: note {i} has no title")
        tags = [str(t) for t in note.get("tags") or []]
        notes.append({"title": note["title"], "kind": str(note.get("kind") or ""), "status": str(note.get("status") or ""),
                      "tags": tags, "cards": [str(c) for c in note.get("cards") or []],
                      "text": str(note.get("text") or ""),
                      "key": note_key(str(data.get("project") or ""), note["title"], tags)})
    titles = data.get("titles") or []
    if not isinstance(titles, list):
        raise NotesFileError(f"could not read the notes file {path}: `titles` is not a list")
    # The board's sprints in the app; a file built by an older helper has none, and keeps the older behaviour.
    sprints = data.get("sprints")
    if sprints is not None:
        if not isinstance(sprints, list) or not all(isinstance(s, dict) and s.get("name") for s in sprints):
            raise NotesFileError(f"could not read the notes file {path}: `sprints` is not a list of {{name, status}}")
        sprints = {str(s["name"]).lower(): str(s.get("status") or "").lower() for s in sprints}
    return {"project": str(data.get("project") or ""), "built": str(data.get("built") or ""), "notes": notes,
            "titles": [str(t) for t in titles], "sprints": sprints}


def sprints_of(notes: list) -> dict:
    """Sprint name -> its papers (the notes carrying the tag `sprint-{name}`), key (`note_key`) -> note."""
    papers = defaultdict(dict)
    for note in notes:
        for tag in note["tags"]:
            m = SPRINT_TAG.match(tag)
            if m:
                papers[m.group(1)].setdefault(note.get("key") or note["title"], note)
    return dict(papers)


def is_archived(note) -> bool:
    return bool(note) and note["status"] == "archived"


def is_settled(note) -> bool:
    """A closed sprint's paper is settled when archived, or when it is a plan linked to a card and done: the app keeps a
    plan linked to a card at its card's state (Done once the card is done) and refuses to archive it."""
    return is_archived(note) or (note["kind"] == "plan" and note["status"] == "done" and bool(note["cards"]))


def sprint_closed(project: str, name: str, mine: dict, closed_in_app: set) -> bool:
    """Closed in the app (`--closed`), its ledger archived, or its ledger records the close."""
    ledger = mine.get(f"{project}-sprint-{name}-progress")
    return name in closed_in_app or is_archived(ledger) or bool(ledger and CLOSED.search(ledger["text"]))


def card_rows(text: str) -> list:
    """(where the row starts, its card ids) for every card row of `text`, the card first or second (CARD_FIRST, CARD_ROW)."""
    found = {m.start(): CARD_ID.findall(m.group(1)) for m in CARD_ROW.finditer(text)}
    for m in CARD_FIRST.finditer(text):
        found.setdefault(m.start(), CARD_ID.findall(m.group(1)))
    return sorted(found.items())


def table(text: str, heading: str) -> list:
    """The markdown table of `## heading` as rows of {lower-case column: cell}."""
    rows = [r for r in section(text, heading).splitlines() if r.startswith("|")]
    if len(rows) < 3:
        return []
    head = [c.strip().lower() for c in rows[0].strip().strip("|").split("|")]
    return [dict(zip(head, [c.strip() for c in r.strip().strip("|").split("|")])) for r in rows[2:]]


def numbers_of(ledger_text: str) -> dict:
    """card -> its Numbers cell in the Waves and cards table (a wave of one card writes its numbers there), or nothing."""
    return {CARD_ID.findall(r["card"])[0]: r.get("numbers", "") for r in table(ledger_text, "Waves and cards")
            if CARD_ID.findall(r.get("card", ""))}


def holds_numbers(cell: str) -> bool:
    """A Numbers cell from `wave_flow.py --row`: its Flow part (`Time:`) and its Tokens part (`Total:`)."""
    return bool(re.search(r"\bTime:\s*\d", cell)) and bool(re.search(r"\bTotal:\s*[\d.]", cell))


def unmeasured(cell: str) -> bool:
    """A Numbers cell that says its wave was never measured: `Time: not measured` and `Total: not measured`."""
    return bool(re.search(r"\bTime:\s*not measured\b", cell)) and bool(re.search(r"\bTotal:\s*not measured\b", cell))


def card_dependencies(text: str, plan_text: str) -> dict:
    """card -> the cards it depends on: the Batch table's `Blocked by` column and the plan's `Lands after:` pairs."""
    deps = defaultdict(set)
    rows = [r for r in section(text, "Batch").splitlines() if r.startswith("|")]
    if rows:
        head = [c.strip().lower() for c in rows[0].strip().strip("|").split("|")]
        if "blocked by" in head:
            col = head.index("blocked by")
            for row in rows[2:]:
                cells = [c.strip() for c in row.strip().strip("|").split("|")]
                if len(cells) > col and BATCH_CARD.match(row):
                    deps[CARD_ID.findall(cells[0])[0]].update(CARD_ID.findall(cells[col]))
    for line in LANDS_AFTER.findall(plan_text):
        for pair in line.split(";"):
            m = LANDS_PAIR.match(pair)
            if m:
                deps[m.group(1)].update(CARD_ID.findall(m.group(2)))
    return deps


def check_record_ledger(where, text: str, table_cards: set, plan_text: str = "") -> list[str]:
    """SP9 and SP10: a sprint kept as a record in the app tracks its steps and waves in the ledger."""
    errors = []
    steps = [(int(n), name, done, ev) for n, name, done, ev in STEP_ROW.findall(section(text, "Plan steps"))]
    if [(n, name) for n, name, _, _ in steps] != list(enumerate(STEPS, 1)):
        errors.append(f"SP9 {where}: the ledger's ## Plan steps table must list the 12 plan steps in order, "
                      "one row each: | n | step | done date | evidence |")
    else:
        for n, name, done, ev in steps:
            if done and not DATE.match(done):
                errors.append(f"SP9 {where}: step {n} ({name}) has `{done}` as its done date, not YYYY-MM-DD")
            elif done and not ev:
                errors.append(f"SP9 {where}: step {n} ({name}) is marked done with no evidence")
        # Step 12 is the commit itself: its row is marked once the checker passes.
        if COMMITTED.search(text) and any(not done for n, _, done, _ in steps if n < 12):
            errors.append(f"SP9 {where}: the ledger says committed but a plan step before 12 is not done")
    if COMMITTED.search(text):
        waves = WAVE_ROW.findall(section(text, "Waves"))
        if not waves or [int(n) for n, *_ in waves] != list(range(1, len(waves) + 1)):
            errors.append(f"SP10 {where}: a committed sprint's ledger has a ## Waves table, one row per wave "
                          "in order: | Wave n | card ids | done date | evidence |")
        else:
            wave_of = {c: int(n) for n, ids, *_ in waves for c in CARD_ID.findall(ids)}
            open_waves = {int(n) for n, _, done, _ in waves if not done}
            deps = card_dependencies(text, plan_text)
            for n, ids, done, ev in waves:
                if done and not DATE.match(done):
                    errors.append(f"SP10 {where}: Wave {n} has `{done}` as its done date, not YYYY-MM-DD")
                if done:
                    # Only the waves a card depends on must be done; where no dependency is written, no order is checked.
                    needs = {wave_of[d] for c in CARD_ID.findall(ids) for d in deps.get(c, ()) if d in wave_of} - {int(n)}
                    for m in sorted(needs & open_waves):
                        errors.append(f"SP10 {where}: Wave {n} is done while Wave {m}, which it depends on, is not")
                if done and not ev:
                    errors.append(f"SP10 {where}: Wave {n} is marked done with no evidence")
                missing = set(CARD_ID.findall(ids)) - table_cards
                if missing:
                    errors.append(f"SP10 {where}: Wave {n} names {', '.join(sorted(missing))}, "
                                  "not in the Waves and cards table")
    return errors


def check_build_steps(where, text: str) -> list[str]:
    """SP13: step 9's evidence gives every Batch card its build-step count (the sub-tasks planning wrote)."""
    on = COMMITTED_ON.search(text)
    if not on or on.group(1) <= STEPS_FROM:
        return []
    cards = BATCH_CARD.findall(section(text, "Batch"))
    if not cards:
        return [f"SP13 {where}: the ledger has no ## Batch table to hold step 9's build-step counts against"]
    row = next((ev for n, _, _, ev in STEP_ROW.findall(section(text, "Plan steps")) if n == "9"), "")
    return [f"SP13 {where}: step 9's evidence has no `{c}: {{n}} steps` (n at least 1): every planned card "
            "carries its build steps as sub-tasks" for c in cards
            if not any(int(n) >= 1 for n in re.findall(rf"\b{re.escape(c)}:\s*(\d+)\s+steps?\b", row))]


def check_wave_report(where, ledger_text: str, title: str, report) -> list[str]:
    """SP11: every done wave has its section, Flow block and Tokens block in the wave report (`report` is its note); a
    wave of one card may carry its numbers on its card's row instead (a Numbers cell), with no section, and a wave of
    one card outside the Batch table (the design card) may write them `not measured`."""
    on = COMMITTED_ON.search(ledger_text)
    if not on or on.group(1) <= REPORTS_FROM:
        return []
    done = [(n, CARD_ID.findall(ids)) for n, ids, d, _ in WAVE_ROW.findall(section(ledger_text, "Waves")) if d]
    if not done:
        return []
    numbers = numbers_of(ledger_text)
    batch = set(BATCH_CARD.findall(section(ledger_text, "Batch")))
    text = report["text"] if report else ""
    errors = []
    for n, cards in done:
        m = re.search(rf"^##\s+\S*\s*Wave\s+{n}\b.*$", text, re.M)
        if not m:
            if len(cards) == 1 and holds_numbers(numbers.get(cards[0], "")):
                continue
            if len(cards) == 1 and batch and cards[0] not in batch and unmeasured(numbers.get(cards[0], "")):
                continue  # not a build card (the design card, run with the user): no wave chat ran, nothing to measure
            if len(cards) == 1:
                errors.append(f"SP11 {where}: Wave {n} (one card, {cards[0]}) is done but neither its card's row in the "
                              "Waves and cards table has a Numbers cell with `Time:` and `Total:` (wave_flow.py --row) "
                              f"nor {title} has a `## 🌊 Wave {n}` section"
                              + ("" if cards[0] in batch else "; a card outside the Batch table may write both "
                                 "`not measured`"))
            elif report is None:
                errors.append(f"SP11 {where}: Wave {n} done but there is no wave report {title} (the wave-end rebuild)")
            else:
                errors.append(f"SP11 {where}: Wave {n} is done but {title} has no `## 🌊 Wave {n}` section")
            continue
        nxt = re.search(r"^##\s", text[m.end():], re.M)
        body = text[m.end(): m.end() + nxt.start() if nxt else None]
        for block in ("Flow", "Tokens"):
            if not re.search(rf"^####\s+\S*\s*{block}\s*$", body, re.M):
                errors.append(f"SP11 {where}: Wave {n}'s section in {title} has no `{block}` block")
    return errors


def block(text: str, heading: str) -> str | None:
    """The text under a `### {heading}` line, up to the next heading; None when there is no such line."""
    m = re.search(rf"^###\s+{re.escape(heading)}\b[^\n]*$", text, re.M)
    if not m:
        return None
    nxt = re.search(r"^#{1,3}\s", text[m.end():], re.M)
    return text[m.end(): m.end() + nxt.start() if nxt else None]


def check_instructions(where, ledger_text: str, plan_text: str) -> list[str]:
    """SP16: every Batch card's plan section carries Already there, Build steps with files and, on a screen card, a Handover map."""
    on = COMMITTED_ON.search(ledger_text)
    if not on or on.group(1) < INSTRUCTIONS_FROM:
        return []
    errors = []
    for card in dict.fromkeys(BATCH_CARD.findall(section(ledger_text, "Batch"))):
        m = re.search(rf"^##\s+{re.escape(card)}\b[^\n]*$", plan_text, re.M)
        if not m:
            errors.append(f"SP16 {where}: the plan has no `## {card} …` section to hold its Already there and Build steps")
            continue
        nxt = re.search(r"^##\s", plan_text[m.end():], re.M)
        part = plan_text[m.end(): m.end() + nxt.start() if nxt else None]
        if block(part, "Already there") is None:
            errors.append(f"SP16 {where}: {card} has no `### Already there` (what earlier work delivered there and the card keeps)")
        steps = block(part, "Build steps")
        lines = [ln for ln in (steps or "").splitlines() if re.match(r"\s*\d+[.)]\s", ln)]
        if not lines:
            errors.append(f"SP16 {where}: {card} has no `### Build steps` with numbered lines")
        errors += [f"SP16 {where}: {card} build step names no file in backticks: \"{ln.strip()[:100]}\""
                   for ln in lines if not FILE_REF.search(ln)]
        if DESIGN_CARD.search(part):
            hmap = block(part, "Handover map")
            if hmap is None or "→" not in hmap:
                errors.append(f"SP16 {where}: {card} builds from the design handover but has no `### Handover map` "
                              "with one `→` line per handover part (planning writes it, never the build)")
    return errors


def check_owed(where, plan_text: str) -> list[str]:
    """SP14: the plan's Items to register leaves no item for the close, the release or after the sprint."""
    m = re.search(r"^#+[^\n]*Items to register[^\n]*$", plan_text, re.M)
    if not m:
        return []
    nxt = re.search(r"^#{1,%d}\s" % len(re.match(r"#+", m.group(0)).group(0)), plan_text[m.end():], re.M)
    body = plan_text[m.end(): m.end() + nxt.start() if nxt else None]
    return [f"SP14 {where}: Items to register leaves this for after debug: \"{line.strip()[:120]}\". "
            "A repository change is done in a wave or in debug (trigger: wave n or debug), never at close or after the release"
            for line in body.splitlines() if line.strip() and OWED.search(line)]


def check_closed(project: str, notes: list, papers: dict, closed_in_app: set) -> list[str]:
    """SP15: a closed sprint's papers and WBS note are all archived."""
    errors = []
    by_title = {n.get("key") or n["title"]: n for n in notes}
    for name in sorted(set(papers) | set(closed_in_app)):
        mine = papers.get(name, {})
        if not sprint_closed(project, name, mine, closed_in_app):
            continue
        left = sorted(t for t, n in mine.items() if not is_settled(n))
        if left:
            errors.append(f"SP15 sprint {name}: closed, but {len(left)} of its papers are not archived: {', '.join(left)} "
                          "(close step 3 sets every note with the sprint's tag to archived; a plan linked to a done card "
                          "stays Done)")
        wbs = by_title.get(f"{project}-sprint-{name}-wbs")
        if wbs and not is_archived(wbs):
            errors.append(f"SP15 {wbs['title']}: the WBS of closed sprint {name} is not archived "
                          "(close step 3 archives it in the same step as the papers)")
    return errors


def records_due(ledger) -> tuple:
    """SP1: a sprint kept in the app writes its ledger at plan step 1, its plan at step 7 and its
    execution prompt at step 12, so a sprint still in planning holds only what is due so far."""
    if ledger is None:
        return RECORDS
    text = ledger["text"]
    if not SPRINT_RECORD.search(text):
        return RECORDS
    done = {int(n) for n, _, d, _ in STEP_ROW.findall(section(text, "Plan steps")) if d}
    due = ["progress"]
    if 7 in done or COMMITTED.search(text):
        due.append("plan")
    if COMMITTED.search(text):
        due.append("handover-prompt")
    return tuple(due)


def ordered_sprints(project: str, papers: dict) -> list[str]:
    """Sprint names, live sprints first, then archived ones (an archived ledger), each by name."""
    def archived(name):
        return is_archived(papers[name].get(f"{project}-sprint-{name}-progress"))
    return sorted(papers, key=lambda n: (archived(n), n))


def check(data: dict, folder: Path, closed_in_app: set = frozenset()) -> list[str]:
    """Every rule on one notes file; `folder` is where the file sits."""
    errors: list[str] = []
    project, notes = data["project"], data["notes"]
    papers = sprints_of(notes)

    # SP3 two notes of the project with one title (the notes read whole, and the titles of the others)
    by_title = defaultdict(int)
    for title in [n.get("key") or n["title"] for n in notes] + data.get("titles", []):
        by_title[title] += 1
    for title, count in sorted(by_title.items()):
        if count > 1:
            errors.append(f"SP3 {count} notes are titled {title}: the scripts find a paper by its title "
                          "(archive or rename one through bandit:notes)")

    # SP6 one brief per card that is not archived; and the briefs by card for SP2
    briefs_by_card = defaultdict(list)
    for note in notes:
        if note["kind"] == "brief":
            for card in note["cards"]:
                briefs_by_card[card].append(note)
    for card, briefs in sorted(briefs_by_card.items()):
        live = [b["title"] for b in briefs if not is_archived(b)]
        if len(live) > 1:
            errors.append(f"SP6 more than one brief for {card}: " + ", ".join(live) + " (merge them into one note per card)")

    # SP1 a paper found by its title without its sprint's tag: named as such, never counted as the sprint's paper
    untagged = set()
    paper_title = re.compile(rf"^{re.escape(project)}-sprint-(.+)-({'|'.join(RECORDS)})$")
    for note in notes:
        m = paper_title.match(note["title"])
        if m and f"sprint-{m.group(1)}" not in note["tags"]:
            untagged.add(note["title"])
            errors.append(f"SP1 {note['title']}: a paper of sprint {m.group(1)} without the tag sprint-{m.group(1)}, "
                          "so the checks do not count it (add the tag through bandit:notes)")
    all_titles = {n.get("key") or n["title"] for n in notes} | set(data.get("titles", []))
    in_app = data.get("sprints")   # sprint name (lower case) -> its status in the app, or None for an older file

    for name in ordered_sprints(project, papers):
        mine = papers[name]
        where = f"sprint {name}"
        own = {f"{project}-sprint-{name}-{r}" for r in (*RECORDS, "wbs")}
        if name not in closed_in_app and not own & all_titles and not any(
                re.fullmatch(rf"{re.escape(project)}-review-sprint-{re.escape(name)}-\d{{4}}-\d{{2}}-\d{{2}}", t)
                for t in all_titles):
            if in_app is not None and in_app.get(name.lower()) == "planning":
                continue   # made in the app, plan step 1 not run yet: its briefs carry the tag before any paper exists
            if in_app is not None and name.lower() in in_app:
                pass       # in the app past Planning with no paper: the missing papers are named below
            else:
                errors.append(f"SP1 the tag sprint-{name} names no sprint: no paper of sprint {name} exists, yet "
                              f"{', '.join(sorted(mine))} carry it (remove the tag through bandit:notes, or write the "
                              "sprint's papers)")
                continue
        ledger = mine.get(f"{project}-sprint-{name}-progress")
        for record in records_due(ledger):
            title = f"{project}-sprint-{name}-{record}"
            if title not in mine and title not in untagged:
                errors.append(f"SP1 {where}: missing {title} (a note tagged sprint-{name})")
        if ledger is None:
            continue
        ledger_text = ledger["text"]
        if COMMITTED.search(ledger_text) and not any(
                re.fullmatch(rf"{re.escape(project)}-review-sprint-{re.escape(name)}-\d{{4}}-\d{{2}}-\d{{2}}", t) for t in mine):
            errors.append(f"SP7 {where}: the ledger says committed but there is no "
                          f"{project}-review-sprint-{name}-YYYY-MM-DD (plan step 11, the independent review)")
        plan = mine.get(f"{project}-sprint-{name}-plan")
        plan_text = plan["text"] if plan else ""
        if COMMITTED.search(ledger_text) and UX_GATES.search(ledger_text) and not UX_REVIEW_LINE.search(plan_text):
            errors.append(f"SP17 {where}: the ledger says UX gates: on but the plan has no `UX review:` line (the review's "
                          "date and its log entry, or `UX review: skipped on the user's word, {date}`; plan step 2)")
        if SPRINT_RECORD.search(ledger_text):
            table_cards = {i for _, ids in card_rows(section(ledger_text, "Waves and cards")) for i in ids}
            errors.extend(check_record_ledger(where, ledger_text, table_cards, plan_text))
            errors.extend(check_build_steps(where, ledger_text))
            report_title = f"{project}-sprint-{name}-wave-report"
            errors.extend(check_wave_report(where, ledger_text, report_title, mine.get(report_title)))
        if not is_archived(plan) and not sprint_closed(project, name, mine, closed_in_app):
            errors.extend(check_owed(where, plan_text))
            errors.extend(check_instructions(where, ledger_text, plan_text))
        cards, detached = set(), set()
        for start, ids in card_rows(ledger_text):
            line_end = ledger_text.find("\n", start)
            if "detached" in ledger_text[start:line_end if line_end > 0 else None].lower():
                detached.update(ids)
            cards.update(ids)
        # A card detached at close keeps its single brief in the inbox for the next plan to file.
        for card in sorted(cards - detached):
            for brief in briefs_by_card.get(card, []):
                if f"sprint-{name}" not in brief["tags"]:
                    errors.append(f"SP2 brief for {card} is outside its sprint: {brief['title']} "
                                  f"(a brief of a card of sprint {name} carries the tag sprint-{name})")
    errors.extend(check_closed(project, notes, papers, closed_in_app))
    return errors


def transcript_text(payload: dict) -> str:
    transcript = payload.get("transcript_path")
    if not transcript or not os.path.exists(transcript):
        return ""
    with open(transcript, encoding="utf-8", errors="replace") as fh:
        return fh.read()


SPRINT_SKILL = "bandit-dev:sprint"
TYPED_COMMAND = "<command-name>/bandit-dev:sprint</command-name>"
NOTES_SUFFIX = "-sprint-notes.json"


def message_parts(record: dict) -> list:
    """The content parts of one transcript record's message (a plain string becomes one text part)."""
    message = record.get("message")
    content = message.get("content") if isinstance(message, dict) else None
    if isinstance(content, str):
        return [{"type": "text", "text": content}]
    return [p for p in content if isinstance(p, dict)] if isinstance(content, list) else []


def session_names_sprint(text: str) -> bool:
    """The chat used the sprint helper: Claude called the Skill tool with it, the user typed its command, or a tool call
    built, read or checked a notes file. The skill's name in the chat's skill and agent lists, in a loaded skill's text,
    in a tool's result or in this hook's own notice is not use: those records are never read."""
    for line in text.splitlines():
        try:
            record = json.loads(line)
        except ValueError:
            continue
        if not isinstance(record, dict):
            continue
        kind = record.get("type")
        for part in message_parts(record):
            if kind == "assistant" and part.get("type") == "tool_use":
                tool_input = part.get("input") if isinstance(part.get("input"), dict) else {}
                if part.get("name") == "Skill" and tool_input.get("skill") == SPRINT_SKILL:
                    return True
                if NOTES_SUFFIX in json.dumps(tool_input, ensure_ascii=False):
                    return True
            elif kind == "user" and part.get("type") == "text" and TYPED_COMMAND in str(part.get("text") or ""):
                return True
    return False


NOTE_WRITE = re.compile(r"^mcp__.+__notes_(create|update|update_section|set_fields|set_status|file|move|link_card|"
                        r"unlink_card|relate|unrelate)$")


def names_paper(blob: str, project: str) -> bool:
    """A tool call's input or answer names a sprint paper: a `sprint-{name}` tag, or a {project}-sprint-… or
    {project}-review-sprint-… title."""
    if re.search(r'"sprint-[^"\s]+"', blob):
        return True
    return bool(project) and bool(re.search(rf'"{re.escape(project)}-(?:review-)?sprint-[^"\s]+"', blob))


def session_wrote_paper(text: str, project: str) -> bool:
    """The chat wrote a sprint paper: a notes write tool call whose input, or whose answer, names a sprint tag or a
    paper's title (an update by note id names it only in the answer). Reads, and writes of other notes, are not."""
    writes, answers = {}, defaultdict(str)
    for line in text.splitlines():
        try:
            record = json.loads(line)
        except ValueError:
            continue
        if not isinstance(record, dict):
            continue
        for part in message_parts(record):
            if record.get("type") == "assistant" and part.get("type") == "tool_use" and NOTE_WRITE.match(str(part.get("name") or "")):
                writes[str(part.get("id") or len(writes))] = json.dumps(part.get("input"), ensure_ascii=False)
            elif record.get("type") == "user" and part.get("type") == "tool_result":
                answers[str(part.get("tool_use_id") or "")] += json.dumps(part.get("content"), ensure_ascii=False)
    # An answer arrives as JSON inside a text part, so its quotes are escaped once more: read both forms.
    return any(names_paper(blob, project) or names_paper(answers.get(i, "").replace('\\"', '"'), project)
               for i, blob in writes.items())


def session_start(text: str) -> str:
    """The first timestamp the transcript holds (when the session began), or ""."""
    m = re.search(r'"timestamp"\s*:\s*"([^"]+)"', text)
    return m.group(1) if m else ""


def when(stamp: str):
    """An ISO 8601 time as an aware datetime (`Z` or an offset; no offset read as UTC), or None."""
    try:
        t = datetime.fromisoformat(stamp.strip().replace("Z", "+00:00").replace("z", "+00:00"))
    except (ValueError, AttributeError):
        return None
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)


def built_before(built: str, start: str) -> bool:
    """The notes file is old: no `built` time it can be read by, or built before the session began."""
    b = when(built)
    if b is None:
        return True
    s = when(start)
    return s is not None and b < s


def repo_root() -> Path:
    return Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())


def context_project() -> str | None:
    """The `project:` of the Project Context in the repo's CLAUDE.md (the repository's own project)."""
    try:
        text = (repo_root() / "CLAUDE.md").read_text(encoding="utf-8")
    except OSError:
        return None
    block = re.split(r"^## [^\n]*Project Context[ \t]*$", text, maxsplit=1, flags=re.M)  # with or without the emoji
    m = re.search(r"^project:\s*(\S+)", block[1], re.M) if len(block) > 1 else None
    return m.group(1) if m else None


def default_notes(project: str) -> Path:
    return repo_root() / ".sprint" / NOTES_NAME.format(project=project)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--notes", default=None, help="the project's notes file (default: .sprint/{project}-sprint-notes.json)")
    ap.add_argument("--hook", action="store_true")
    ap.add_argument("--closed", default="", help="comma-separated names of sprints closed or cancelled in the app")
    args = ap.parse_args()
    closed = {n.strip() for n in args.closed.split(",") if n.strip()}

    text = ""
    if args.hook:
        try:
            payload = json.load(sys.stdin)
        except Exception:
            payload = {}
        text = transcript_text(payload)
        if payload.get("stop_hook_active") or not session_names_sprint(text):
            return 0

    if args.notes:
        path = Path(args.notes).expanduser()
    else:
        project = context_project()
        if not project:
            if args.hook:
                return 0  # not a repository with a Project Context: nothing to check
            print("check_sprint: no --notes and no Project Context `project:` in CLAUDE.md", file=sys.stderr)
            return 1
        path = default_notes(project)

    try:
        data = load_notes(path)
    except NotesFileError as exc:
        if args.hook:
            print(json.dumps({"systemMessage": f"bandit-dev:sprint check: {exc}; nothing was checked. Build the notes "
                              "file through bandit:notes (templates.md → Notes file) and run check_sprint.py."}))
            return 0
        print(f"check_sprint: {exc}. Build it through bandit:notes (templates.md → Notes file)", file=sys.stderr)
        return 1

    errors = check(data, path.parent, closed)
    if args.hook:
        if built_before(data["built"], session_start(text)):
            # An old file only matters when this chat wrote a paper it cannot hold: otherwise nothing to say.
            if not session_wrote_paper(text, data["project"] or context_project() or ""):
                return 0
            note = (f"bandit-dev:sprint check: the notes file {path.name} was built {data['built'] or 'at no time it says'}, "
                    "before this session began, so it may not hold this session's writes: rebuild it and run check_sprint.py.")
            if errors:
                note += f" On that copy, {len(errors)} problem(s), not blocking: " + " | ".join(errors)
            print(json.dumps({"systemMessage": note}))
            return 0
    if not errors:
        if not args.hook:
            print(f"OK: {path.name} passes the sprint rules {RULES} "
                  f"({len(sprints_of(data['notes']))} sprint(s))")
        return 0
    if args.hook:
        # A reminder, never a block: Stop hooks never block (the user, 2026-12-09). stop_gate.py is the one exception.
        print(json.dumps({"systemMessage": f"bandit-dev:sprint check FAILED on {path.name} ({len(errors)}), not blocking. "
                          "Fix these through bandit:notes, rebuild the notes file and run check_sprint.py again: "
                          + " | ".join(errors)}))
        return 0
    print(f"bandit-dev:sprint check FAILED on {path.name} ({len(errors)}). Fix these before finishing "
          "(then rebuild the notes file and run it again):")
    for line in errors:
        print(f"- {line}")
    return 1


if __name__ == "__main__":
    sys.exit(main())

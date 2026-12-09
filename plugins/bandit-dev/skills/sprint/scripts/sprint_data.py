#!/usr/bin/env python3
"""Builds a project's sprint data file from its sprint records: one CSV row per wave, every sprint of the project,
live and archived (an archived ledger), read from the project's notes file (references/templates.md → Notes file;
check_sprint.py reads the same file). Numbers come only from the records (the ledger and the wave report); a measure a
record does not hold is an empty cell, never an estimate.

Where each part is read (the measures list below is the one place a measure lives):
  ledger       `## Waves` (cards, done date; an older ledger: the cards of `## Waves and cards`, no date) · `## Batch` (effort, XS=1 S=2 M=3 L=4 XL=5) · `## Plan deviations`
  wave report  the section `## 🌊 Wave {n}`: its `#### ⏱️ Flow` and `#### 🪙 Tokens` lines, and `## 🐞 Debug` (a card's rows,
               and the debug card's size line under the table, read on the sprint's last wave only)
  card row     a wave of one card with no section: its card's Numbers cell in the ledger's `## Waves and cards`, the same
               lines joined by `; ` (wave_flow.py --row), read as the section's lines

Add a measure: one `Measure(name, source, reader)` line in MEASURES. `reader` takes the wave (see Wave) and returns the
cell text, or "" when the record does not hold it. The new measure is one new column; nothing else changes.

Usage:
  sprint_data.py --notes FILE [--project SLUG] [--out FILE]               CSV to stdout, or to FILE
  sprint_data.py --list                                                    the measures and their sources
  sprint_data.py --estimate FILE.csv [--effort 3,5,4]                     minutes per effort point from the data file's
                                                                           past waves, and each listed wave's estimate (JSON)
  (--notes: the project's notes file, .sprint/{project}-sprint-notes.json; --project defaults to the file's own)
Exit codes: 0 ok · 2 usage (no notes file, or no sprint of the project in it).
"""
import argparse
import csv
import io
import json
import re
import statistics
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_sprint import (CARD_ID, COMMITTED_ON, WAVE_ROW, NotesFileError, is_archived, load_notes,  # noqa: E402
                          numbers_of, section, sprints_of)  # one reading of the notes file and the ledger tables

EFFORT = {"XS": 1, "S": 2, "M": 3, "L": 4, "XL": 5}
FIXED = ("sprint", "where", "wave")
MIN_WAVES = 5  # fewer measured waves than this: no estimate


@dataclass
class Wave:
    """One wave of one sprint, with the records it is read from."""
    sprint: str
    where: str
    number: int
    cards: list
    done: str
    ledger: str
    report: str = ""  # the wave report's whole text ("" when the sprint has none)
    last: bool = False  # the sprint's last wave of work (the debug card's own wave has no row)
    section: str = field(init=False, default="")  # this wave's `## 🌊 Wave n` section, or its card's Numbers cell ("" when neither)

    def __post_init__(self):
        m = re.search(rf"^##\s+\S*\s*Wave\s+{self.number}\b.*$", self.report, re.M)
        if m:
            nxt = re.search(r"^##\s", self.report[m.end():], re.M)
            self.section = self.report[m.end(): m.end() + nxt.start() if nxt else None]
        elif len(self.cards) == 1:
            # A wave of one card writes no section: its numbers are the card's Numbers cell, `; `-joined lines.
            cell = numbers_of(self.ledger).get(self.cards[0], "")
            self.section = "\n".join(f"- {part.strip()}" for part in cell.split(";") if part.strip())

    def line(self, pattern):
        """The match of `pattern` on the wave section's lines, or None."""
        return re.search(pattern, self.section, re.M)

    def table(self, text, heading):
        """A markdown table of `## heading` in `text` as a list of {lower-case column: cell}."""
        rows = [r for r in section(text, heading).splitlines() if r.startswith("|")]
        if len(rows) < 3:
            return []
        head = [c.strip().lower() for c in rows[0].strip().strip("|").split("|")]
        return [dict(zip(head, [c.strip() for c in r.strip().strip("|").split("|")])) for r in rows[2:]]


def num(value, unit=""):
    """A number from the records in thousands: `5.3 M` is 5300, `524 K` is 524."""
    return str(round(float(value) * (1000 if unit == "M" else 1)))


def _time(w):
    m = w.line(r"^- Time: (\d+):(\d{2})")
    return str(int(m.group(1)) * 60 + int(m.group(2))) if m else ""


def _group(w, pattern, index):
    m = w.line(pattern)
    return m.group(index) if m else ""


def _tokens(w, index):
    m = w.line(r"^- Total: ([\d.]+) ([KM]) re-read from cache · ([\d.]+) ([KM]) new · ([\d.]+) ([KM]) written")
    return num(m.group(2 * index - 1), m.group(2 * index)) if m else ""


def _peak(w):
    m = w.line(r"^- Main chat: .*peak context ([\d.]+) ([KM])")
    return num(m.group(1), m.group(2)) if m else ""


def _effort(w):
    rows = {r.get("card"): r.get("effort", "") for r in w.table(w.ledger, "Batch")}
    values = [EFFORT.get(rows.get(c, "")) for c in w.cards]
    return str(sum(values)) if w.cards and all(values) else ""


def _debug(w):
    rows = {r.get("card"): r for r in w.table(w.report, "🐞 Debug")}
    if not rows:
        return ""
    return str(sum(int(rows[c].get(k, "0") or 0) for c in w.cards if c in rows for k in ("expected", "found", "process")))


def _debug_count(w, *columns):
    """The Debug table's `columns` summed over the wave's cards; "" when the report has no Debug table, or when a
    column is missing (a table written before that column existed holds no record of it, never 0)."""
    rows = {r.get("card"): r for r in w.table(w.report, "🐞 Debug")}
    if not rows or any(c not in next(iter(rows.values())) for c in columns):
        return ""
    return str(sum(int(rows[c].get(k, "0") or 0) for c in w.cards if c in rows for k in columns))


def _debug_card_effort(w):
    """The debug card's effort (XS=1 … XL=5) from the size line `close` writes under the Debug table, on the sprint's
    last wave only, so the sprint's one card is counted once."""
    m = re.search(r"^Debug card: \S+ · effort (XS|S|M|L|XL)\b", section(w.report, "🐞 Debug"), re.M) if w.last else None
    return str(EFFORT[m.group(1)]) if m else ""


def _deviations(w):
    """Bullets of Plan deviations that name one of the wave's cards. A bullet naming no card cannot be placed on a
    wave, so any such bullet leaves the cell empty rather than a count that might be short. A section still `_Pending_`
    (created with all its headings, not written yet) holds no record either: an empty cell, never 0."""
    body = section(w.ledger, "Plan deviations")
    bullets = re.findall(r"^-\s+(.*)$", body, re.M)
    if not body.strip() or body.strip() == "_Pending_":
        return ""
    if any(not CARD_ID.search(b) for b in bullets):
        return ""
    return str(sum(1 for b in bullets if set(CARD_ID.findall(b)) & set(w.cards)))


@dataclass
class Measure:
    name: str
    source: str
    reader: Callable[[Wave], str]
    direction: str = ""  # `at most` or `at least`: the way better runs, so a target can sit on this measure; "" = no target


# One line per measure. A new measure is one more line here; give it `direction="at most"` or `"at least"` to let a project set a
# target on it (sprint_targets.py); a measure with none only describes the wave.
MEASURES = [
    Measure("done", "ledger Waves table: the wave's done date", lambda w: w.done),
    Measure("cards", "ledger Waves table: how many cards the wave holds", lambda w: str(len(w.cards))),
    Measure("card_ids", "ledger Waves table: the card ids", lambda w: " ".join(w.cards)),
    Measure("effort", "ledger Batch table: the cards' effort summed (XS=1 S=2 M=3 L=4 XL=5)", _effort),
    Measure("plan_deviations", "ledger Plan deviations: lines that name one of the wave's cards (empty when a line names no card)", _deviations, direction="at most"),
    # The wave report's lines below are read from a one-card wave's Numbers cell when it has no section (Wave).
    Measure("time_min", "wave report Flow: `- Time`, in minutes", _time, direction="at most"),
    Measure("full_check_runs", "wave report Flow: `- Full checks`, runs",
            lambda w: _group(w, r"^- Full checks: (\d+) runs?", 1), direction="at most"),
    Measure("full_check_min", "wave report Flow: `- Full checks`, total minutes",
            lambda w: _group(w, r"^- Full checks: \d+ runs?, (\d+) min", 1), direction="at most"),
    Measure("full_check_failed", "wave report Flow: `- Full checks`, failed",
            lambda w: _group(w, r"^- Full checks: .*?(\d+) failed", 1), direction="at most"),
    Measure("test_runs", "wave report Flow: `- Test runs`, when measured",
            lambda w: str(sum(int(n) for n in re.findall(r"(\d+) (?:whole suite|targeted)", _group(w, r"^- Test runs: (.*)$", 1))))
            if _group(w, r"^- Test runs: (?!not measured)(.*)$", 1) else "", direction="at most"),
    Measure("code_review_rounds", "wave report Flow: `- Gates`, code review rounds",
            lambda w: _group(w, r"^- Gates: code review (\d+) rounds?", 1), direction="at most"),
    Measure("ui_check_rounds", "wave report Flow: `- Gates`, UI check rounds",
            lambda w: _group(w, r"^- Gates: .*UI check (\d+) rounds?", 1), direction="at most"),
    Measure("repeat_runs", "wave report Flow: `- Repeat runs`", lambda w: _group(w, r"^- Repeat runs: (\d+)", 1), direction="at most"),
    Measure("tokens_reread_k", "wave report Tokens: `- Total`, re-read from cache, in thousands", lambda w: _tokens(w, 1), direction="at most"),
    Measure("tokens_new_k", "wave report Tokens: `- Total`, new, in thousands", lambda w: _tokens(w, 2), direction="at most"),
    Measure("tokens_written_k", "wave report Tokens: `- Total`, written, in thousands", lambda w: _tokens(w, 3), direction="at most"),
    Measure("peak_context_k", "wave report Tokens: `- Main chat`, peak context, in thousands", _peak, direction="at most"),
    Measure("est_cost_usd", "wave report Tokens: `- Estimated cost` (an estimate the report itself marks)",
            lambda w: _group(w, r"^- Estimated cost: \$([\d.]+)", 1), direction="at most"),
    Measure("hook_runs", "wave report Tokens: `- Hooks`, runs", lambda w: _group(w, r"^- Hooks: (\d+) runs?", 1)),
    Measure("debug_lines", "wave report Debug table: Expected + Found + Process of the wave's cards", _debug, direction="at most"),
    Measure("defect_lines", "wave report Debug table: Expected + Found of the wave's cards",
            lambda w: _debug_count(w, "expected", "found"), direction="at most"),
    Measure("process_lines", "wave report Debug table: Process of the wave's cards",
            lambda w: _debug_count(w, "process"), direction="at most"),
    Measure("cause_request_unclear", "wave report Debug table: fixed lines with the cause `request unclear`",
            lambda w: _debug_count(w, "request unclear"), direction="at most"),
    Measure("cause_built_wrong", "wave report Debug table: fixed lines with the cause `built wrong`",
            lambda w: _debug_count(w, "built wrong"), direction="at most"),
    Measure("cause_check_missed_it", "wave report Debug table: fixed lines with the cause `check missed it`",
            lambda w: _debug_count(w, "check missed it"), direction="at most"),
    Measure("cause_environment", "wave report Debug table: fixed lines with the cause `environment`",
            lambda w: _debug_count(w, "environment"), direction="at most"),
    Measure("debug_card_effort", "wave report Debug section: the debug card's size line (XS=1 … XL=5), on the sprint's last wave",
            _debug_card_effort, direction="at most"),
]


def waves_of(project: str, name: str, papers: dict) -> tuple[list, str]:
    """The waves of one sprint (`papers`: its notes by title), or a note saying why it has none."""
    note = papers.get(f"{project}-sprint-{name}-progress")
    if note is None:
        return [], f"sprint-{name}: no ledger ({project}-sprint-{name}-progress)"
    where = "archived" if is_archived(note) else "live"
    ledger = note["text"]
    rows = WAVE_ROW.findall(section(ledger, "Waves"))
    if not rows:
        # An older ledger has only `## Waves and cards` (wave, card, ...): the cards are known, the done date is not.
        by_wave = {}
        for m in re.finditer(r"^\|\s*(\d+)\s*\|\s*([A-Z0-9]*[A-Z][A-Z0-9]*-T?\d+)\s*\|", section(ledger, "Waves and cards"), re.M):
            by_wave.setdefault(int(m.group(1)), []).append(m.group(2))
        rows = [(str(n), " ".join(ids), "", "") for n, ids in sorted(by_wave.items())]
    if not rows:
        return [], f"sprint-{name}: the ledger has neither a ## Waves nor a ## Waves and cards table"
    report_note = papers.get(f"{project}-sprint-{name}-wave-report")
    report = report_note["text"] if report_note else ""
    waves = [Wave(name, where, int(n), CARD_ID.findall(ids), done, ledger, report) for n, ids, done, _ in rows]
    max(waves, key=lambda w: w.number).last = True
    return waves, ""


def collect(data: dict, project: str = "") -> tuple[list, list]:
    """Every wave of every sprint of the project in the notes file (`load_notes`), live then archived, in the order
    sprints were committed."""
    project = project or data["project"]
    papers = sprints_of(data["notes"])
    found = {"live": [], "archived": []}
    notes = []
    for name in sorted(papers):
        got, note = waves_of(project, name, papers[name])
        if note:
            notes.append(note)
        if got:
            on = COMMITTED_ON.search(got[0].ledger)
            found[got[0].where].append((on.group(1) if on else "", got[0].sprint, got))
    waves = [w for where in ("live", "archived") for _, _, ws in sorted(found[where], key=lambda f: f[:2]) for w in ws]
    return waves, notes


def to_csv(waves: list, measures: list = None) -> str:
    measures = MEASURES if measures is None else measures
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow([*FIXED, *(m.name for m in measures)])
    for w in waves:
        writer.writerow([w.sprint, w.where, w.number, *(m.reader(w) for m in measures)])
    return out.getvalue()


def estimate(text: str, efforts: list) -> dict:
    """Minutes per effort point over the past waves that hold both `time_min` and `effort`: the median, with the
    middle half (25th to 75th percentile) as the range. A wave's estimate is its effort times each. Fewer than
    MIN_WAVES such waves: no estimate (`rate` null), never a made-up number."""
    ratios = []
    for row in csv.DictReader(io.StringIO(text)):
        try:
            minutes, effort = float(row.get("time_min") or ""), float(row.get("effort") or "")
        except ValueError:
            continue
        if effort > 0:
            ratios.append(minutes / effort)
    if len(ratios) < MIN_WAVES:
        return {"waves_used": len(ratios), "rate": None, "low": None, "high": None, "estimates": []}
    low, _, high = statistics.quantiles(ratios, n=4)
    rate = statistics.median(ratios)
    return {"waves_used": len(ratios), "rate": round(rate, 1), "low": round(low, 1), "high": round(high, 1),
            "estimates": [{"effort": e, "min": round(e * rate), "low": round(e * low), "high": round(e * high)}
                          for e in efforts]}


def main(argv) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--notes", help="the project's notes file (.sprint/{project}-sprint-notes.json)")
    ap.add_argument("--project")
    ap.add_argument("--out")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--estimate", metavar="FILE.csv")
    ap.add_argument("--effort", default="", help="with --estimate: the waves' efforts, comma-separated")
    args = ap.parse_args(argv)
    if args.estimate:
        try:
            text = Path(args.estimate).read_text(encoding="utf-8")
            efforts = [int(e) for e in args.effort.split(",") if e.strip()]
        except (OSError, ValueError) as exc:
            print(f"sprint_data: cannot estimate: {exc}", file=sys.stderr)
            return 2
        print(json.dumps(estimate(text, efforts)))
        return 0
    if args.list:
        for m in MEASURES:
            print(f"{m.name}\t{m.source}")
        return 0
    if not args.notes:
        print("sprint_data: --notes is required (the project's notes file)", file=sys.stderr)
        return 2
    try:
        data = load_notes(args.notes)
    except NotesFileError as exc:
        print(f"sprint_data: {exc}", file=sys.stderr)
        return 2
    project = args.project or data["project"]
    if not any(t.startswith(f"{project}-sprint-") for t in (n.get("key") or n["title"] for n in data["notes"])):
        print(f"sprint_data: no sprint paper of {project or 'the project'} in {args.notes}", file=sys.stderr)
        return 2
    waves, notes = collect(data, project)
    for n in notes:
        print(f"sprint_data: skipped {n}", file=sys.stderr)
    text = to_csv(waves)
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

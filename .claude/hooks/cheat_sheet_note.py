#!/usr/bin/env python3
"""Keep Leo's BanditBrain note "BB Marketplace" (private folder "🤥 Cheat Sheets", tag
bandit-brain-marketplace) in step with docs/cheat-sheet.md at every release (BM-44).

A shell hook cannot reach the app: this script prepares the note text and tells Claude what to
write through its BanditBrain connector, then checks the result.

  cheat_sheet_note.py prepare [--ref REF] [--full]   build the note text from REF (default origin/main)
  cheat_sheet_note.py status                         what is open, and the files to copy
  cheat_sheet_note.py done --chars N                 N = bodyChars from the last note write; closes it when it matches
  cheat_sheet_note.py hook post|stop|start           Claude Code hooks (PostToolUse on Bash, Stop, SessionStart)

Working state (git-ignored): .work/cheat-sheet-note/
  synced.md     the text last confirmed in the note
  new.md        the text to write
  pending.json  what is open: version, mode, sections, expected length
  sections/     one file per section to write; skeleton.md for a full rewrite
"""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STATE = ROOT / ".work" / "cheat-sheet-note"
SYNCED, NEW, PENDING, SECTIONS = STATE / "synced.md", STATE / "new.md", STATE / "pending.json", STATE / "sections"
SOURCE = "docs/cheat-sheet.md"
FOLDER, TAG, TITLE_NOW = "🤥 Cheat Sheets", "bandit-brain-marketplace", "BB Marketplace"
ME = ".claude/hooks/cheat_sheet_note.py"


def git(*args):
    r = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else ""


# ── the repo file → app-friendly markdown ─────────────────────────────────────────────────────
def convert(src):
    """Obsidian markdown → the app's Notes: no front matter, no [!callout] markers, no [[links]],
    tables without padding, single blank lines."""
    src = re.sub(r"\A---\n.*?\n---\n\n?", "", src, flags=re.S)

    def callout(m):
        title = m.group(1).strip()
        if not title:
            return ">"
        return f"> {title}" if "**" in title else f"> **{title}**"

    src = re.sub(r"^> \[!\w+\]-? ?(.*)$", callout, src, flags=re.M)
    src = re.sub(r"\[\[[^\]]*\|open skill\]\] · ", "", src)
    src = re.sub(r"\[\[#[^\]]*?\\\|([^\]]+)\]\]", r"\1", src)
    src = re.sub(r"\[\[[^\]|]*\|([^\]]+)\]\]", r"\1", src)
    src = re.sub(r"\[\[([^\]]+)\]\]", r"\1", src)
    out, code = [], False
    for ln in src.split("\n"):
        if ln.startswith("```"):
            code = not code
        quoted = ln.startswith("> ")
        body = ln[2:] if quoted else ln
        if not code and body.startswith("|"):
            cells = [c.strip() for c in re.split(r"(?<!\\)\|", body.strip().strip("|"))]
            if all(re.fullmatch(r":?-+:?", c) for c in cells if c):
                cells = ["---"] * len(cells)
            body = ("| " + " | ".join(cells) + " |").replace("|  |", "| |")
            ln = ("> " if quoted else "") + body
        out.append(ln.rstrip())
    return re.sub(r"\n{3,}", "\n\n", "\n".join(out)).strip()


def build(src, version, commit):
    """The whole note: the repo's H1, then only H2 sections, so every part can be written alone."""
    text = convert(src)
    first, _, rest = text.partition("\n")
    if not first.startswith("# "):
        first, rest = "# Cheat Sheet", text
    m = re.search(r"(?m)^## ", rest)
    intro, body = (rest[:m.start()], rest[m.start():]) if m else (rest, "")
    source = (f"## 🏷️ Source\n\nCopied from `{SOURCE}` in the bandit-brain-marketplace repo, release {version} "
              f"(commit `{commit}`). A hook refreshes this note at every release (`{ME}`): change the repo file, not this note.")
    parts = [first, source]
    if intro.strip():
        parts.append("## 📖 Read me first\n\n" + intro.strip())
    if body.strip():
        parts.append(body.strip())
    return "\n\n".join(parts) + "\n"


def sections(text):
    """[(heading, body)] for each H2 outside code blocks; the H1 line is not a section."""
    out, head, buf, code = [], None, [], False
    for ln in text.strip().split("\n"):
        if ln.startswith("```"):
            code = not code
        if not code and ln.startswith("## "):
            if head:
                out.append((head, "\n".join(buf).strip()))
            head, buf = ln, []
        elif head:
            buf.append(ln)
    if head:
        out.append((head, "\n".join(buf).strip()))
    return out


def chars(text):
    """The app's bodyChars: UTF-16 length of the stored text, ends trimmed. The app stores a `&` in a heading as `&amp;`
    (its headings answer `## 📝 Notes &amp; tasks`; seen on the v2.11.0 refresh, 12 characters for three headings), and a
    `&` elsewhere as written."""
    stored = "\n".join(ln.replace("&", "&amp;") if re.match(r"#{1,6}\s", ln) else ln for ln in text.strip().split("\n"))
    return len(stored.encode("utf-16-le")) // 2


# ── commands ──────────────────────────────────────────────────────────────────────────────────
def prepare(ref="origin/main", full=False):
    src = subprocess.run(["git", "show", f"{ref}:{SOURCE}"], cwd=ROOT, capture_output=True, text=True)
    if src.returncode != 0:
        sys.exit(f"cannot read {SOURCE} at {ref}: {src.stderr.strip()}")
    version = git("describe", "--tags", "--exact-match", ref) or f"{ref} (no release tag)"
    commit = git("rev-parse", "--short", ref)
    new = build(src.stdout, version, commit)
    new_secs = sections(new)
    old_secs = sections(SYNCED.read_text(encoding="utf-8")) if SYNCED.exists() else None
    if full or old_secs is None or [h for h, _ in old_secs] != [h for h, _ in new_secs]:
        mode, todo = "full", new_secs
    else:
        old = dict(old_secs)
        mode, todo = "sections", [(h, b) for h, b in new_secs if old.get(h) != b]
    if SECTIONS.exists():
        shutil.rmtree(SECTIONS)
    SECTIONS.mkdir(parents=True)
    NEW.write_text(new, encoding="utf-8")
    files = []
    for i, (h, b) in enumerate(todo, 1):
        f = SECTIONS / f"{i:02d}.md"
        f.write_text(b + "\n", encoding="utf-8")
        files.append({"heading": h, "file": str(f.relative_to(ROOT))})
    skeleton = new.split("\n", 1)[0] + "\n\n" + "\n\n".join(f"{h}\n\n…" for h, _ in new_secs) + "\n"
    (STATE / "skeleton.md").write_text(skeleton, encoding="utf-8")
    pending = {"version": version, "commit": commit, "mode": mode, "sections": files,
               "expected_chars": chars(new), "skeleton": str((STATE / "skeleton.md").relative_to(ROOT))}
    PENDING.write_text(json.dumps(pending, indent=1, ensure_ascii=False), encoding="utf-8")
    return pending


def instructions(p):
    find = (f"Find it: notes_list_folders → the folder \"{FOLDER}\" → notes_list with that folderId and tags "
            f"[\"{TAG}\"] (titled \"{TITLE_NOW}\" on 2026-11-29; Leo may rename it, the folder and tag find it). "
            "Not found → tell Leo and stop; never create a second copy.")
    lines = [f"🗒️ The cheat-sheet note is out of date: release {p['version']} (commit {p['commit']}). "
             "Refresh Leo's BanditBrain note now, before ending this chat (BM-44).", find]
    if p["mode"] == "full":
        lines.append(f"Whole note (the sections changed): notes_update with text = the content of `{p['skeleton']}`, "
                     "then notes_update_section for EVERY section below.")
    else:
        lines.append("Only these sections changed: notes_update_section for each.")
    lines.append("For each, `cat` the file and send its content unchanged as the text, heading exactly as written:")
    lines += [f"- {s['heading']} ← {s['file']}" for s in p["sections"]]
    lines.append(f"Each write must answer sectionMatches true. Then run: python3 {ME} done --chars <bodyChars of the "
                 f"last write> (expected {p['expected_chars']}). A mismatch: python3 {ME} prepare --full and redo it whole.")
    return "\n".join(lines)


def status():
    if not PENDING.exists():
        print("nothing open: the note matches the last release written" if SYNCED.exists()
              else f"no baseline yet: run python3 {ME} prepare --full")
        return
    print(instructions(json.loads(PENDING.read_text(encoding="utf-8"))))


def done(n):
    if not PENDING.exists():
        sys.exit("nothing open")
    p = json.loads(PENDING.read_text(encoding="utf-8"))
    if n != p["expected_chars"]:
        sys.exit(f"the note holds {n} characters, the release text {p['expected_chars']}: the note differs. "
                 f"Run python3 {ME} prepare --full and write it whole.")
    shutil.move(str(NEW), str(SYNCED))
    PENDING.unlink()
    shutil.rmtree(SECTIONS, ignore_errors=True)
    print(f"note in step with {p['version']} ({n} characters); nothing open")


def hook(kind):
    try:
        data = json.load(sys.stdin)
    except ValueError:
        data = {}
    if kind == "post":
        cmd = (data.get("tool_input") or {}).get("command", "")
        if not re.search(r"release\.py\s+\d+\.\d+\.\d+\b.*--push", cmd):
            return
        if not re.search(r"^v\d+\.\d+\.\d+$", git("tag", "--points-at", "origin/main"), re.M):
            return  # the push did not land a tagged main
        p = prepare("origin/main")
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse",
                                                 "additionalContext": instructions(p)}}, ensure_ascii=False))
    elif kind == "stop":
        if PENDING.exists() and not data.get("stop_hook_active"):
            p = json.loads(PENDING.read_text(encoding="utf-8"))
            print(json.dumps({"decision": "block", "reason": instructions(p)}, ensure_ascii=False))
    elif kind == "start":
        if PENDING.exists():
            p = json.loads(PENDING.read_text(encoding="utf-8"))
            print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart",
                                                     "additionalContext": instructions(p)}}, ensure_ascii=False))


def main(argv):
    if not argv:
        sys.exit(__doc__)
    cmd = argv[0]
    if cmd == "prepare":
        ref = argv[argv.index("--ref") + 1] if "--ref" in argv else "origin/main"
        print(instructions(prepare(ref, "--full" in argv)))
    elif cmd == "status":
        status()
    elif cmd == "done" and "--chars" in argv:
        done(int(argv[argv.index("--chars") + 1]))
    elif cmd == "hook" and len(argv) > 1:
        hook(argv[1])
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])

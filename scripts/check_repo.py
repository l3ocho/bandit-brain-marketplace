#!/usr/bin/env python3
"""Repo checker for bandit-brain-marketplace: rules as code (D19).

Usage:
    python3 scripts/check_repo.py            # every rule
    python3 scripts/check_repo.py --no-cli   # skip `claude plugin validate` (no Claude Code on PATH)

Exit 0 = green · 1 = a rule failed. Each rule prints one line; the last line is the verdict.
Rule homes and reasons: docs/decisions.md.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLUGINS = ROOT / "plugins"
MARKETPLACE = ROOT / ".claude-plugin" / "marketplace.json"
SETTINGS = ROOT / ".claude" / "settings.json"
CHANGELOG = ROOT / "CHANGELOG.md"
# Plugins whose skills must be denied in the build session (G6). bandit-maker is the build tool.
G6_PLUGINS = ("bandit", "bandit-dev")

results = []  # (rule, ok, message)


def report(rule, ok, msg):
    results.append((rule, ok, msg))


def load_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8")), None
    except (OSError, ValueError) as e:
        return None, str(e)


def plugin_dirs():
    return sorted(p for p in PLUGINS.iterdir() if p.is_dir()) if PLUGINS.is_dir() else []


def skill_dirs(plugin):
    base = plugin / "skills"
    return sorted(p for p in base.iterdir() if p.is_dir()) if base.is_dir() else []


# ── M1 · manifests are valid JSON and agree with each other ──────────────────────────────
def check_manifests():
    market, err = load_json(MARKETPLACE)
    if err:
        return report("M1", False, f"marketplace.json: {err}")
    bad = []
    listed = {p.get("name"): p.get("source") for p in market.get("plugins", [])}
    found = {p.name for p in plugin_dirs()}
    for name, source in listed.items():
        if source != f"./plugins/{name}":
            bad.append(f"{name}: source {source!r} ≠ ./plugins/{name}")
    if set(listed) != found:
        bad.append(f"listed {sorted(listed)} ≠ folders {sorted(found)}")
    for p in plugin_dirs():
        manifest, err = load_json(p / ".claude-plugin" / "plugin.json")
        if err:
            bad.append(f"{p.name}/plugin.json: {err}")
        elif manifest.get("name") != p.name:
            bad.append(f"{p.name}/plugin.json name {manifest.get('name')!r}")
        hooks = p / "hooks" / "hooks.json"
        if hooks.exists():
            data, err = load_json(hooks)
            if err or "hooks" not in (data or {}):
                bad.append(f"{p.name}/hooks/hooks.json: {err or 'no top-level hooks key'}")
    for extra in (SETTINGS,):
        if extra.exists() and load_json(extra)[1]:
            bad.append(f"{extra.relative_to(ROOT)}: {load_json(extra)[1]}")
    report("M1", not bad, "; ".join(bad) or f"manifests valid ({len(found)} plugins)")


# ── M2 · `claude plugin validate` passes for the marketplace and each plugin ─────────────
def check_validate(use_cli):
    if not use_cli:
        return report("M2", True, "skipped (--no-cli)")
    if not shutil.which("claude"):
        return report("M2", False, "claude CLI not on PATH (run with --no-cli to skip)")
    bad = []
    for target in [ROOT, *plugin_dirs()]:
        r = subprocess.run(["claude", "plugin", "validate", str(target)],
                           capture_output=True, text=True, timeout=180)
        out = (r.stdout + r.stderr).strip()
        if r.returncode != 0 or "Validation passed" not in out:
            bad.append(f"{target.name}: {out.splitlines()[-1] if out else r.returncode}")
    report("M2", not bad, "; ".join(bad) or f"claude plugin validate OK ×{len(plugin_dirs()) + 1}")


# ── L7 · no top-level bin/ in any plugin (it blocks the whole plugin on Claude.ai) ───────
def check_no_bin():
    hits = [p.name for p in plugin_dirs() if (p / "bin").exists()]
    report("L7", not hits, f"bin/ at plugin root: {', '.join(hits)}" if hits else "no bin/ at any plugin root")


# ── V1 · plugin versions match the top CHANGELOG entry (`Unreleased` allowed until release)
def check_versions():
    try:
        text = CHANGELOG.read_text(encoding="utf-8")
    except OSError:
        return report("V1", False, "CHANGELOG.md missing")
    m = re.search(r"^## (\S+)", text, re.M)
    if not m:
        return report("V1", False, "CHANGELOG.md has no `## ` entry")
    top = m.group(1)
    versions = {}
    for p in plugin_dirs():
        manifest, _ = load_json(p / ".claude-plugin" / "plugin.json")
        versions[p.name] = (manifest or {}).get("version")
    market, _ = load_json(ROOT / ".claude-plugin" / "marketplace.json")
    versions["marketplace"] = ((market or {}).get("metadata") or {}).get("version")
    if top == "Unreleased":
        same = len(set(versions.values())) == 1
        return report("V1", same, f"top entry Unreleased; versions {versions}")
    bad = {k: v for k, v in versions.items() if v != top}
    report("V1", not bad, f"versions ≠ CHANGELOG {top}: {bad}" if bad else f"all plugins and the marketplace at {top} = CHANGELOG")


# ── V2 · every released CHANGELOG entry has its annotated tag vX.Y.Z, and the tag carries that version
def check_tags():
    released = re.findall(r"^## (\d+\.\d+\.\d+) ", CHANGELOG.read_text(encoding="utf-8"), re.M)
    if not shutil.which("git") or subprocess.run(["git", "rev-parse"], cwd=ROOT, capture_output=True).returncode:
        return report("V2", True, "skipped (not a git checkout)")
    tags = set(subprocess.run(["git", "tag", "-l", "v*"], cwd=ROOT, capture_output=True, text=True).stdout.split())
    current = (load_json(PLUGINS / "bandit" / ".claude-plugin" / "plugin.json")[0] or {}).get("version")
    bad = []
    for v in released:
        tag = f"v{v}"
        if tag not in tags:
            if v != current:  # the entry being released right now is tagged after this commit
                bad.append(f"{tag} missing")
            continue
        kind = subprocess.run(["git", "cat-file", "-t", tag], cwd=ROOT, capture_output=True, text=True).stdout.strip()
        shown = subprocess.run(["git", "show", f"{tag}:plugins/bandit/.claude-plugin/plugin.json"],
                               cwd=ROOT, capture_output=True, text=True).stdout
        if kind != "tag":
            bad.append(f"{tag} is not annotated")
        if f'"version": "{v}"' not in shown:
            bad.append(f"{tag} does not carry version {v}")
    report("V2", not bad, "; ".join(bad) or f"{len(released)} released versions, each with its annotated tag")


# ── G6 · every skill in bandit and bandit-dev has a Skill() deny rule in .claude/settings.json
def check_g6():
    settings, err = load_json(SETTINGS)
    if err:
        return report("G6", False, f".claude/settings.json: {err}")
    deny = set(settings.get("permissions", {}).get("deny", []))
    missing = []
    count = 0
    for plugin in G6_PLUGINS:
        for s in skill_dirs(PLUGINS / plugin):
            count += 1
            if f"Skill({plugin}:{s.name})" not in deny:
                missing.append(f"Skill({plugin}:{s.name})")
    report("G6", not missing, f"no deny rule for {', '.join(missing)}" if missing
           else f"deny rules cover {count} skill(s) in {', '.join(G6_PLUGINS)}")


# ── D1 · no old skill name or retired string anywhere we ship or document ─────────────────
DENYLIST = ("bandit-tasks", "bandit-notes", "bandit-audit", "bandit-sprint", "project-settings",
            "text-rewriter", "project-planner", "wbs-generator", "meeting-minutes", "myskill-creator",
            "MyNotes/_skills", "Skill Manager", "mktpl-claude-datasaas", "projman")
# The one place allowed to name them: the history tables of docs/decisions.md, fenced by markers.
HISTORY_FILE = ROOT / "docs" / "decisions.md"
HISTORY_OFF, HISTORY_ON = "<!-- denylist:off -->", "<!-- denylist:on -->"
TEXT_SUFFIXES = (".md", ".py", ".json", ".yaml", ".yml", ".html", ".txt", ".sh")


def shipped_files():
    """plugins/, docs/, templates/, tests/ and the root files; never .work/, .git/ or scripts/."""
    files = [p for p in ROOT.iterdir() if p.is_file() and not p.name.startswith(".")]
    for sub in ("plugins", "docs", "templates", "tests"):
        base = ROOT / sub
        if base.is_dir():
            files += [p for p in base.rglob("*") if p.is_file() and "__pycache__" not in p.parts]
    return sorted(f for f in files if f.suffix in TEXT_SUFFIXES or f.name in ("LICENSE",))


def strip_history(path, text):
    if HISTORY_OFF not in text:
        return text, None
    if path != HISTORY_FILE:
        return text, f"{path.relative_to(ROOT)}: denylist markers are allowed only in docs/decisions.md"
    return re.sub(re.escape(HISTORY_OFF) + r".*?" + re.escape(HISTORY_ON), "", text, flags=re.S), None


def check_denylist():
    hits = []
    for f in shipped_files():
        text, err = strip_history(f, f.read_text(encoding="utf-8", errors="ignore"))
        if err:
            hits.append(err)
        for n, line in enumerate(text.splitlines(), 1):
            for word in DENYLIST:
                if word in line:
                    hits.append(f"{f.relative_to(ROOT)}:{n} `{word}`")
    report("D1", not hits, f"old names: {'; '.join(hits[:8])}{' …' if len(hits) > 8 else ''} ({len(hits)})"
           if hits else f"no old name in {len(shipped_files())} shipped files")


# ── MT1 · no Bandit Brain assistant tool the app removed: a skill calling one answers NOT_FOUND ─
# The app's own list (its src/domains/tasks/removedTools.ts); the 20 tools that replace them are in
# its docs/handoff/mcp-tool-rename-for-skills.md. Whole words, so update_tasks never matches update_task.
REMOVED_TOOLS = (
    "list_projects list_folders list_tags list_household_members list_project_members get_lane_template "
    "list_sprints get_execution_board get_week_board get_inbox_board get_workload create_task "
    "create_recurring_task update_task complete_task complete_by_origin move_task set_task_execution_state "
    "set_task_due_date set_task_tags bulk_move_tasks bulk_set_due_date bulk_set_execution_state "
    "bulk_complete_tasks bulk_set_task_tags uncomplete_task delete_task delete_subtask remove_dependency "
    "delete_series delete_series_occurrence add_subtask rename_subtask set_subtask_completed reorder_subtasks "
    "promote_subtask attach_repeat_rule get_repeat_rule update_repeat_rule end_repeat_rule set_series_assignee "
    "skip_occurrence list_occurrences add_dependency create_project update_project archive_project "
    "restore_project add_project_column rename_project_column reorder_project_columns set_project_lanes "
    "create_tag update_tag promote_tag create_folder update_folder set_project_visibility delete_project "
    "delete_project_column delete_tag delete_folder manage_projects").split()
REMOVED_TOOLS_RE = re.compile(r"(?<![A-Za-z0-9_])(" + "|".join(REMOVED_TOOLS) + r")(?![A-Za-z0-9_])")


def check_removed_tools():
    hits = []
    # The CHANGELOG (its history, and its entries that name what changed) and the BR1 row name manage_projects.
    for f in [f for f in shipped_files() if f not in BRIDGE_SKIP]:
        text, _ = strip_history(f, f.read_text(encoding="utf-8", errors="ignore"))
        for n, line in enumerate(text.splitlines(), 1):
            if f == HISTORY_FILE and line.startswith("| BR1 |"):
                continue
            line = line.replace('action: "list_occurrences"', "")  # manage_recurrence's own action
            for m in REMOVED_TOOLS_RE.finditer(line):
                hits.append(f"{f.relative_to(ROOT)}:{n} `{m.group(1)}`")
    report("MT1", not hits,
           f"removed tools: {'; '.join(hits[:8])}{' …' if len(hits) > 8 else ''} ({len(hits)})" if hits
           else f"no removed assistant tool in {len(shipped_files())} shipped files ({len(REMOVED_TOOLS)} names)")


# ── BR1 · no project-named assistant name the app renamed for Boards (its docs/handoff/boards-rename-for-skills.md) ─
# The old names answer through a bridge for one release only, then NOT_FOUND or an unknown argument.
# Tool, argument and answer key names, refusal codes, and the argument and answer values.
# `projectId` and a board's kind `project` came back with a new meaning (app D225: a project is a kind of board; the
# assistant's project tools, BB-442; BM-31), so they are no longer old names; the rest still are.
BRIDGE_NAMES = (
    "manage_projects projectColumnId projectName projectColor projectPosition projectFolderId projectIds "
    "projectMembers PROJECT_ARCHIVED PROJECT_HAS_OTHERS_CARDS RESTRICTED_PROJECT_NEEDS_MEMBER SYSTEM_OWNED_PROJECT "
    "TAG_WRONG_PROJECT TASK_HAS_NO_PROJECT task.project").split()
_WORDS = r"(?:tags|members|columns|lanes|sprints|boards)"  # not folders: vault folders too
BRIDGE_RE = re.compile(r"(?<![A-Za-z0-9_])(" + "|".join(re.escape(n) for n in BRIDGE_NAMES) + r")(?![A-Za-z0-9_])"
                       r"|(?<![A-Za-z0-9_])scope\s*(?::|={1,3})?\s*[`\"']project[`\"']"  # scope === 'project'
                       r"|(?<![A-Za-z0-9_])scope:\s*project\b|`project` scope\b"   # scope: project
                       r"|delete_board_items`? \(project\)|get_context`?\s*(?:→|->)?\s*`?projects\b"
                       r"|(?:get_context|`folders`)[^\n]*`projects`"                         # its `projects`: get_context's key
                       r"|\((?=[^)\n]*\b" + _WORDS + r"\b)(?:[\w ]{1,20}, )*projects(?:, [\w ]{1,20})*\)")  # (tags, projects)
# Every shipped file but the CHANGELOG (release history keeps the names it shipped with); the BR1 row itself names them.
BRIDGE_SKIP = (ROOT / "CHANGELOG.md",)
# Old lines the rule must catch (from the skills before the move) and kept meanings it must leave alone.
BRIDGE_CATCH = ("`get_context` once. Its `projects` carry each folder", "Its `folders` and `projects` give", "(`folders`, `projects`)",
                "Read `get_context` once (tags, projects)", "first (projects, tags, members, sprints)",
                "`delete_board_items` (project)", 'scope === "project"',
                "get_context → projects", "`manage_projects`", "projectColumnId", "TASK_HAS_NO_PROJECT",
                "`get_context` projects check", "get_context -> projects", "scope: project", "the `project` scope",
                "(boards, projects)", "the hook body's task.project")
BRIDGE_KEEP = ("the domain's workflow project", 'board: project "Home Reno"', "a WBS-backed project",
               "Project-management cards", "projection", "the stamp ledger: its `projects` object",
               'elif board_kind == "project"', 'f"board.projects[{i}].lanes[{j}]"', "(dev projects, §1 Sprint folders)",
               "(Claude folders, projects)", "(vault folders, projects, inbox)", "a project's task.projection",
               "kind: 'project'", "a board of kind `project`", "list_tasks { projectId }", "`update_tasks` with `projectId`")


def check_bridge_names():
    missed = [s for s in BRIDGE_CATCH if not BRIDGE_RE.search(s)]
    missed += [f"false hit: {s}" for s in BRIDGE_KEEP if BRIDGE_RE.search(s)]
    if missed:
        return report("BR1", False, f"rule self-test failed: {'; '.join(missed)}")
    hits, files = [], [f for f in shipped_files() if f not in BRIDGE_SKIP]
    for f in files:
        text, _ = strip_history(f, f.read_text(encoding="utf-8", errors="ignore"))
        for n, line in enumerate(text.splitlines(), 1):
            if f == HISTORY_FILE and line.startswith("| BR1 |"):
                continue
            for m in BRIDGE_RE.finditer(line):
                hits.append(f"{f.relative_to(ROOT)}:{n} `{m.group(0)}`")
    report("BR1", not hits,
           f"old project names: {'; '.join(hits[:8])}{' …' if len(hits) > 8 else ''} ({len(hits)})" if hits
           else f"no old project-named assistant name in {len(files)} files")


# ── BP1 · no board type: the app replaced it with the board profile (sprint 2026-w44-d) ─
# manage_boards refuses `type`, and the values deliverable and hybrid no longer exist. A skill may say
# "type" for the Project Context key (`type: workflow`) or a vault note's frontmatter; not for a board.
BOARD_TYPE_RE = re.compile(r"manage_boards[^\n]*\btype\b"                        # a type argument on manage_boards
                           r"|\btype:\s*[`\"']?(?:deliverable|hybrid)\b"           # type: "deliverable"
                           r"|\"type\"\s*:\s*\"(?:deliverable|hybrid)\""               # JSON "type": "hybrid"
                           r"|`(?:deliverable|hybrid)`\s*·|·\s*(?:deliverable|hybrid)\s*·"  # a choice list or a row value
                           r"|`type` must be `(?:deliverable|hybrid)`"                 # a type check
                           r"|(?i:\b(?:deliverable|hybrid) board\b)"               # a Deliverable board
                           r"|(?i:\bboard(?:'s)? type\b)")                          # Board type, the board's type
BOARD_TYPE_CATCH = ('manage_boards { action: "create", name, folderId, type: "deliverable" }',
                    "type (`deliverable` · `workflow` · `hybrid`)", "WBS → a new Deliverable board",
                    "| Board type for a new board |", "`get_context` → `boards` gives each board's type", '"type": "hybrid", "folder"',
                    '"Home Reno" · deliverable · folder', "Its `type` must be `deliverable`")
BOARD_TYPE_KEEP = ("type: workflow", "`type:` (`product_service`, `workflow` or `claude_marketplace`)",
                   "type: brief", "L2 deliverable", "Plan the project or a deliverable",
                   'manage_boards { action: "create", name, profile, folderId }', "`hook.type`")


def check_board_type():
    missed = [s for s in BOARD_TYPE_CATCH if not BOARD_TYPE_RE.search(s)]
    missed += [f"false hit: {s}" for s in BOARD_TYPE_KEEP if BOARD_TYPE_RE.search(s)]
    if missed:
        return report("BP1", False, f"rule self-test failed: {'; '.join(missed)}")
    hits, files = [], [f for f in shipped_files() if f not in BRIDGE_SKIP]
    for f in files:
        for n, line in enumerate(f.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
            if f == HISTORY_FILE and line.startswith("| BP1 |"):
                continue
            for m in BOARD_TYPE_RE.finditer(line):
                hits.append(f"{f.relative_to(ROOT)}:{n} `{m.group(0)}`")
    report("BP1", not hits,
           f"board type: {'; '.join(hits[:8])}{' …' if len(hits) > 8 else ''} ({len(hits)}) — use the profile"
           if hits else f"no board type in {len(files)} files (profile only)")


# ── AT1 · the tool lists above are the app's: the app clone's tools and its removed list ──
# The 21 board tools the app serves today. The project audit's list must match it with FINANCE_TOOLS, NOTES_TOOLS and the search (AT2).
CURRENT_TOOLS = (
    "get_context list_tasks get_task add_comment list_events create_tasks update_tasks reopen_tasks "
    "delete_tasks manage_subtasks manage_recurrence link_tasks manage_boards manage_columns_lanes "
    "manage_tags manage_folders set_visibility delete_board_items manage_sprints get_sprints manage_inbox_groups").split()
# The 18 Finance tools (bandit:finance), from the app's finance descriptors.
FINANCE_TOOLS = (
    "finance_get_context finance_list_transactions finance_get_budget finance_list_schedules finance_get_report "
    "finance_list_rules finance_get_account_history finance_manage_accounts finance_manage_transactions "
    "finance_manage_budget finance_manage_categories finance_manage_payees finance_manage_schedules "
    "finance_import_transactions finance_manage_reconciliation finance_manage_rules finance_delete_items "
    "finance_manage_settlements").split()
# The 17 note tools (bandit:notes and every helper that writes a note), from the app's notes descriptors (BB-590),
# and the one search across cards and notes.
NOTES_TOOLS = (
    "notes_list notes_get notes_create notes_update notes_update_section notes_link_card notes_unlink_card "
    "notes_set_status notes_set_fields notes_move notes_file notes_delete notes_restore notes_list_trash "
    "notes_relate notes_unrelate notes_list_related").split()
SEARCH_TOOL = "search"
# The 12 Rewards tools (bandit:tasks references/rewards.md), from the app's gamification descriptors (BB-528, BM-14).
REWARDS_TOOLS = (
    "rewards_get_coins rewards_list_coin_owners rewards_list_coin_boards rewards_set_coin_board rewards_get_shop "
    "rewards_buy rewards_list_rewards rewards_manage_rewards rewards_list_games rewards_get_game "
    "rewards_get_game_options rewards_manage_games").split()
# The app clone on this host (read-only) and the branch the skills are built against.
APP_REPO = Path(os.environ.get("BANDIT_APP_REPO") or ROOT.parent / "dev")
# The app's 0.56.0, the release that ships waves, lands-after links, pause, replan and cancel (BM-21);
# 0.55.0 (1e0170c1) shipped the note tools (BB-590; sprint 2026-w47, BB-596).
APP_REF = os.environ.get("BANDIT_APP_REF") or "72316ac6"   # the app's development: Rewards tools on the connection (BB-528)


def app_file(path):
    r = subprocess.run(["git", "-C", str(APP_REPO), "show", f"{APP_REF}:{path}"], capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else None



# ── ER1 · every refusal code the app's assistant tools name has a row in bandit:tasks errors.md (BM-21) ─
def refusal_codes(source):
    """The codes of the app's RefusalCode union (src/domains/tasks/server/refusals.ts), comments skipped."""
    if "export type RefusalCode" not in (source or ""):
        return []
    codes = []
    for line in source[source.index("export type RefusalCode"):].splitlines()[1:]:
        s = line.strip()
        if not s or s.startswith("//"):
            continue
        m = re.match(r"\|\s*'([A-Z_]+)'\s*(;)?", s)
        if not m:
            break
        codes.append(m.group(1))
        if m.group(2):
            break
    return codes


def unlisted_codes(codes, descriptors, table):
    """The codes the tools' text names that the error table has no row for."""
    return [c for c in codes if re.search(rf"\b{c}\b", descriptors) and f"`{c}`" not in table]


def check_error_rows():
    refusals = app_file("src/domains/tasks/server/refusals.ts") if (APP_REPO / ".git").exists() else None
    desc = app_file("src/domains/tasks/descriptors.ts") if refusals else None
    if not refusals or not desc:
        return report("ER1", True, f"skipped (no app clone at {APP_REPO} with {APP_REF})")
    codes = refusal_codes(refusals)
    table = (PLUGINS / "bandit" / "skills" / "tasks" / "references" / "errors.md").read_text(encoding="utf-8")
    missing = unlisted_codes(codes, desc, table)
    selftest = unlisted_codes(["MADE_UP_CODE", "NOT_FOUND"], "MADE_UP_CODE and NOT_FOUND", "| `NOT_FOUND` |") == ["MADE_UP_CODE"]
    named = [c for c in codes if re.search(rf"\b{c}\b", desc)]
    ok = len(codes) > 50 and not missing and selftest
    report("ER1", ok, f"errors.md has a row for each of the {len(named)} refusal codes the app's task tools name at {APP_REF} "
           f"({len(codes)} codes in the app's list; a made-up unlisted code is caught)"
           if ok else f"errors.md lacks {missing}; {len(codes)} codes read; self-test {'ok' if selftest else 'failed'} (BM-21)")

def check_app_tools():
    desc = app_file("src/domains/tasks/descriptors.ts") if (APP_REPO / ".git").exists() else None
    if desc is None:
        return report("AT1", True, f"skipped (no app clone at {APP_REPO} with {APP_REF})")
    raw = desc.split("RAW_TASK_OPERATIONS", 1)[-1]
    app_tools = set(re.findall(r"^\s{4}name: '([a-z_]+)'", raw, re.M))
    fin = app_file("src/domains/finance/descriptors.ts") or ""
    fin_tools = set(re.findall(r"^\s{4}name: '(finance_[a-z_]+)'", fin.split("RAW_FINANCE_OPERATIONS", 1)[-1], re.M))
    notes_src = app_file("src/domains/notes/descriptors.ts") or ""
    notes_tools = set(re.findall(r"^\s{4}name: '([a-z_]+)'", notes_src.split("NOTES_OPERATIONS", 1)[-1], re.M))
    search = re.search(r"SEARCH_TOOL_NAME = '([a-z_]+)'", notes_src)
    rewards_src = app_file("src/domains/gamification/descriptors.ts") or ""
    rewards_tools = set(re.findall(r"^\s{4}name: '(rewards_[a-z_]+)'", rewards_src.split("REWARDS_OPERATIONS", 1)[-1], re.M))
    removed_src = app_file("src/domains/tasks/removedTools.ts") or ""
    app_removed = set(re.findall(r"^\s{2}([a-z_]+): \{ tool:", removed_src, re.M))
    bad = []
    if app_tools != set(CURRENT_TOOLS):
        bad.append(f"app tools ≠ CURRENT_TOOLS: new {sorted(app_tools - set(CURRENT_TOOLS))}, "
                   f"gone {sorted(set(CURRENT_TOOLS) - app_tools)}")
    if fin_tools != set(FINANCE_TOOLS):
        bad.append(f"app finance tools ≠ FINANCE_TOOLS: new {sorted(fin_tools - set(FINANCE_TOOLS))}, "
                   f"gone {sorted(set(FINANCE_TOOLS) - fin_tools)}")
    if notes_tools != set(NOTES_TOOLS):
        bad.append(f"app note tools ≠ NOTES_TOOLS: new {sorted(notes_tools - set(NOTES_TOOLS))}, "
                   f"gone {sorted(set(NOTES_TOOLS) - notes_tools)}")
    if rewards_tools != set(REWARDS_TOOLS):
        bad.append(f"app rewards tools ≠ REWARDS_TOOLS: new {sorted(rewards_tools - set(REWARDS_TOOLS))}, "
                   f"gone {sorted(set(REWARDS_TOOLS) - rewards_tools)}")
    if not search or search.group(1) != SEARCH_TOOL:
        bad.append(f"app search tool ≠ {SEARCH_TOOL!r}: {search.group(1) if search else 'none'}")
    if removed_src and app_removed != set(REMOVED_TOOLS):
        bad.append(f"app removed list ≠ REMOVED_TOOLS: {sorted(app_removed ^ set(REMOVED_TOOLS))}")
    report("AT1", not bad, "; ".join(bad) + " — update the skills, then both lists (docs/dependencies.md)" if bad
           else f"skills' tool lists = the app's at {APP_REF} ({len(app_tools)} board, {len(fin_tools)} finance, "
                f"{len(notes_tools)} notes + {SEARCH_TOOL}, {len(rewards_tools)} rewards, {len(app_removed)} removed)")


def rewards_codes(src):
    """The refusal codes the Rewards descriptors name: upper-case words with an underscore, outside comments,
    less the module's own constant names."""
    body = re.sub(r"^\s*//.*$", "", re.sub(r"/\*.*?\*/", "", src, flags=re.S), flags=re.M)
    body = re.sub(r"//[^'\"`\n]*$", "", body, flags=re.M)
    idents = (set(re.findall(r"\b(?:const|let|var|function|type|interface)\s+([A-Z][A-Z_]+)", body))
              | set(re.findall(r"\$\{\s*([A-Z][A-Z_]+)", body)) | set(re.findall(r"\b([A-Z][A-Z_]+)\s*\[", body))
              | set(re.findall(r"\.\.\.([A-Z][A-Z_]+)", body)))
    return sorted(set(re.findall(r"\b([A-Z]+(?:_[A-Z]+)+)\b", body)) - idents)


# ── RW1 · Rewards has one home in bandit:tasks, names every Rewards tool, and every code they refuse with has a row ─
def check_rewards():
    tasks = PLUGINS / "bandit" / "skills" / "tasks"
    ref = tasks / "references" / "rewards.md"
    if not ref.exists():
        return report("RW1", False, "plugins/bandit/skills/tasks/references/rewards.md missing (BM-14)")
    text, skill = ref.read_text(encoding="utf-8"), (tasks / "SKILL.md").read_text(encoding="utf-8")
    errors_md = (tasks / "references" / "errors.md").read_text(encoding="utf-8")
    bad = [f"rewards.md does not name `{t}`" for t in REWARDS_TOOLS if not re.search(rf"`{t}\b", text)]
    if "nextRule" not in text:
        bad.append("rewards.md: a game change no longer starts from the waiting edit (nextRule)")
    desc = re.search(r'^description: "(.*)"$', skill, re.M)
    if not desc or not all(w in desc.group(1).lower() for w in ("rewards", "coins", "shop", "games")):
        bad.append("the tasks description does not name Rewards, coins, the shop and games")
    if not re.search(r"^\| 🪙 Rewards \| `coins` `shop` `games` \| `references/rewards.md` \|", skill, re.M):
        bad.append("the tasks router has no Rewards row for coins, shop and games")
    never = text.split("## 🚫 Never", 1)[-1]
    for words in ("number the app did not return", "without the user's yes", "Work around a refusal"):
        if words not in never:
            bad.append(f"rewards.md Never lost: {words!r}")
    if "expectedPrice" not in text or "with a yes first" not in text:
        bad.append("rewards.md: buying no longer asks first and sends the price seen")
    src = app_file("src/domains/gamification/descriptors.ts") if (APP_REPO / ".git").exists() else None
    codes = rewards_codes(src) if src else []
    if rewards_codes("const GATES = ' MODULE_DISABLED while'; // ASSISTANT_CANNOT\nx(`${GATES} NOT_ENOUGH_COINS`)") \
            != ["MODULE_DISABLED", "NOT_ENOUGH_COINS"]:
        bad.append("self-test: the Rewards code reader")
    bad += [f"errors.md has no row for `{c}` (a Rewards refusal)" for c in codes
            if not re.search(rf"^\| (?:`[A-Z_]+` · )*`{c}`", errors_md, re.M)]
    report("RW1", not bad, "; ".join(bad) or f"Rewards: one home (rewards.md) naming the {len(REWARDS_TOOLS)} tools, the "
           f"router row and description, a yes before every buy and change, and a row in errors.md for each of the "
           f"{len(codes)} codes the app's Rewards tools name" + ("" if src else " (app clone not read)"))


# ── AT2 · copies that must match: the project audit's tool list, the Project Context lines and keys ──
SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+$")
CONTEXT_BLOCK = PLUGINS / "bandit" / "skills" / "project" / "references" / "project-context.md"
PROJECT_AUDIT = PLUGINS / "bandit" / "skills" / "project" / "references" / "audit.md"


def context_lines(text):
    """The three lines under the Project Context keys: who reads it, the scope line, the names-only line."""
    return [l for l in text.splitlines() if l.startswith(("Read by ", "**Home board first", "Names only:"))][:3]


CONTEXT_KEY_RE = re.compile(r"^\{?([a-z]+): (.*)$")
CONTEXT_HEAD_RE = re.compile(r"^## (?:🧭 )?Project Context$", re.M)  # the old emoji heading still reads


def context_keys(text):
    """The key lines of the Project Context block, in order: `domain: …`, or an optional `{dev: true — …}`.
    Every other non-blank line before `Read by` (and a missing heading) comes back as `?`, so it fails."""
    head = CONTEXT_HEAD_RE.search(text)
    if not head:
        return ["?"]
    block = text[head.end():].split("Read by ", 1)[0]
    keys = []
    for l in block.splitlines():
        if not l.strip() or l.startswith("```"):
            continue
        m = CONTEXT_KEY_RE.match(l)
        if not m:
            keys.append("?")
        elif m.group(1) == "notes" and not m.group(2).startswith(("none", "app")):
            keys.append("notes=?")
        else:
            keys.append(m.group(1))
    return keys


def context_keys_bad(keys, canon, required=5):
    """The five required keys first, in the block's order, then only optional keys, in the block's order."""
    if keys[:required] != canon[:required]:
        return f"required keys {keys[:required]} ≠ {canon[:required]}"
    rest = keys[required:]
    if len(set(keys)) != len(keys):
        return f"a key twice in {keys}"
    if any(k not in canon[required:] for k in rest):
        return f"unknown key in {rest}"
    if rest != sorted(rest, key=canon.index):
        return f"optional keys out of order: {rest}"
    return ""


def check_copies():
    bad = []
    audit = PROJECT_AUDIT.read_text(encoding="utf-8")
    sec = audit.split("**Legacy tool names**", 1)[-1].split("- **Legacy lifecycle**", 1)[0]
    listed = re.findall(r"`([a-z_]+)`", sec.split("Any other", 1)[0])
    every_tool = CURRENT_TOOLS + FINANCE_TOOLS + NOTES_TOOLS + REWARDS_TOOLS + [SEARCH_TOOL]
    if sorted(listed) != sorted(every_tool):
        bad.append(f"project audit's tool list ≠ CURRENT_TOOLS + FINANCE_TOOLS + NOTES_TOOLS + REWARDS_TOOLS + search: "
                   f"{sorted(set(listed) ^ set(every_tool))}")
    block = CONTEXT_BLOCK.read_text(encoding="utf-8")
    canon, canon_keys = context_lines(block), context_keys(block)
    if len(canon) != 3:
        bad.append("project-context.md: the block's three lines not found")
    if canon_keys[:5] != ["domain", "project", "type", "board", "prefix"] or "notes" not in canon_keys:
        bad.append(f"project-context.md: the block's keys not found: {canon_keys}")
    for f in [ROOT / "CLAUDE.md", *sorted((ROOT / "templates" / "instructions").glob("*.md")),
              *sorted((PLUGINS / "bandit" / "skills" / "project" / "assets" / "instructions").glob("*.md"))]:
        text = f.read_text(encoding="utf-8")
        if context_lines(text) != canon:
            bad.append(f"{f.relative_to(ROOT)}: Project Context lines ≠ project-context.md")
        if why := context_keys_bad(context_keys(text), canon_keys):
            bad.append(f"{f.relative_to(ROOT)}: Project Context keys: {why}")
    for keys, want in ((["domain", "project", "type", "board", "prefix", "notes", "dev"], "out of order"),
                       (["domain", "project", "type", "board", "prefix", "vault"], "unknown key"),
                       (["domain", "project", "type", "prefix"], "required keys"),
                       (["domain", "project", "type", "board", "prefix", "notes", "notes"], "twice")):
        if want not in context_keys_bad(keys, canon_keys):
            bad.append(f"the key check passes a broken block {keys}")
    head = "## 🧭 Project Context\n\ndomain: Acme\nproject: home-reno\ntype: workflow\nboard: none\nprefix: hr\n"
    for sample, ok in ((head + "notes: app\n\nRead by every skill.", True),
                       (head + "notes: none\n\nRead by every skill.", True),
                       (head + "ux: on\nnotes: none\n\nRead by every skill.", True),
                       (head + 'ux: board "BB: Product"\n\nRead by every skill.', True),
                       (head + "ux: on\nuxgates: on\nnotes: none\n\nRead by every skill.", True),
                       (head + "uxgates: on\nux: on\n\nRead by every skill.", False),
                       (head + "notes: none\nux: on\n\nRead by every skill.", False),
                       (head + "notes: vault\n\nRead by every skill.", False),
                       (head + "  bogus: 1\n\nRead by every skill.", False),
                       ("domain: Acme\n## 🧭 Project Context section\nRead by every skill.", False)):
        if (not context_keys_bad(context_keys(sample), canon_keys)) != ok:
            bad.append(f"the key parser {'refuses a good' if ok else 'passes a broken'} block: {sample[:60]!r}")
    report("AT2", not bad, "; ".join(bad) or "project audit lists the current tools; Project Context lines and keys "
           "match in CLAUDE.md, the templates and their shipped copies (4 broken key lists and 5 broken blocks refused, the five good ones pass, two with a ux line, one with uxgates after it, uxgates before ux refused)")


# ── CL1 · a plugin change since the last release has an Unreleased CHANGELOG entry ──────
def last_tag():
    r = subprocess.run(["git", "describe", "--tags", "--abbrev=0", "--match", "v*"], cwd=ROOT, capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else None


def changed_since(tag):
    """Files changed since the tag: commits, staged and working tree, plus new untracked files."""
    out = subprocess.run(["git", "diff", "--name-only", tag], cwd=ROOT, capture_output=True, text=True).stdout.split()
    out += subprocess.run(["git", "ls-files", "--others", "--exclude-standard"], cwd=ROOT,
                          capture_output=True, text=True).stdout.split()
    return sorted(set(out))


def check_changelog_entry():
    tag = last_tag()
    if not tag:
        return report("CL1", True, "skipped (no release tag)")
    plug = [f for f in changed_since(tag) if f.startswith("plugins/") and "__pycache__" not in f]
    if not plug:
        return report("CL1", True, f"no plugin change since {tag}")
    text = CHANGELOG.read_text(encoding="utf-8")
    top = text.split("\n## ", 1)[-1] if "\n## " in text else ""
    entry = top.split("\n## ", 1)[0]
    head = (entry.split() or [""])[0]
    # Unreleased with a line, or the entry release.py just dated for a version not yet tagged.
    ok = (head == "Unreleased" or (SEMVER_RE.match(head) and f"v{head}" != tag)) and re.search(r"^- ", entry, re.M)
    report("CL1", bool(ok), f"{len(plug)} plugin files changed since {tag}, CHANGELOG entry present" if ok
           else f"{len(plug)} plugin files changed since {tag} but CHANGELOG has no `## Unreleased` entry with a line")


# ── CS1 · every skill command is on the cheat sheet ──────────────────────────────────────
def check_cheat_sheet():
    sys.path.insert(0, str(PLUGINS / "bandit-maker" / "skills" / "skill" / "scripts"))
    import house_lint
    sheet = (ROOT / "docs" / "cheat-sheet.md").read_text(encoding="utf-8")
    missing = []
    for s in all_skills():
        for word, skill in house_lint._commands(s)[0].items():
            if f"/{skill} {word}" not in sheet:
                missing.append(f"/{skill} {word}")
    report("CS1", not missing, f"commands missing from docs/cheat-sheet.md: {', '.join(missing)}" if missing
           else "every skill command is on the cheat sheet")

# ── R15 · command words are unique across every skill (house_lint's rule, one source) ────
def house_lint():
    import importlib.util
    path = PLUGINS / "bandit-maker" / "skills" / "skill" / "scripts" / "house_lint.py"
    spec = importlib.util.spec_from_file_location("house_lint", path)
    mod = importlib.util.module_from_spec(spec)
    sys.dont_write_bytecode = True
    spec.loader.exec_module(mod)
    return mod


def all_skills():
    return [s for p in plugin_dirs() for s in skill_dirs(p) if (s / "SKILL.md").exists()]


def check_r15():
    lint = house_lint()
    bad = []
    for s in all_skills():
        for rule, level, msg in lint.check_r15(s):
            if level == "fail":
                bad.append(f"{s.name}: {msg}")
    report("R15", not bad, "; ".join(bad) or f"command words unique across {len(all_skills())} skills")


# ── X1 · the audit rules pin the exact working-folder guard the project skill hands out ───
def check_guard_pin():
    rules = PLUGINS / "bandit" / "skills" / "audit" / "references" / "structure-rules.yaml"
    guard = PLUGINS / "bandit" / "skills" / "project" / "scripts" / "workdir.py"
    if not rules.exists() or not guard.exists():
        return report("X1", True, "skipped (audit rules or guard not present)")
    import hashlib
    m = re.search(r"hook_sha12:\s*([0-9a-f]{12})", rules.read_text(encoding="utf-8"))
    actual = hashlib.sha256(guard.read_bytes()).hexdigest()[:12]
    ok = bool(m) and m.group(1) == actual
    report("X1", ok, f"s12.hook_sha12 = workdir.py sha12 ({actual})" if ok
           else f"s12.hook_sha12 {m.group(1) if m else 'missing'} ≠ workdir.py sha12 {actual}")


# ── L1 · description ≤ 300 characters, at most one "not for" clause ──────────────────────
DESC_MAX = 300
CORE_DESC_TOTAL = 2700


def frontmatter(skill):
    import yaml
    text = (skill / "SKILL.md").read_text(encoding="utf-8")
    parts = text.split("---", 2)
    return (yaml.safe_load(parts[1]) or {}) if len(parts) > 2 else {}, text


def check_l1():
    bad, core = [], 0
    for s in all_skills():
        desc = str(frontmatter(s)[0].get("description") or "").strip()
        nots = len(re.findall(r"\b(do not|not for)\b", desc, re.I))
        if len(desc) > DESC_MAX:
            bad.append(f"{s.name} {len(desc)} chars")
        if nots > 1:
            bad.append(f"{s.name} {nots} not-for clauses")
        if s.parent.parent.name == "bandit":
            core += len(desc)
    if core > CORE_DESC_TOTAL:
        bad.append(f"core total {core} > {CORE_DESC_TOTAL}")
    report("L1", not bad, "; ".join(bad) or f"every description ≤ {DESC_MAX}; core total {core} ≤ {CORE_DESC_TOTAL}")


# ── L2 · SKILL.md ≤ 150 lines, with a router table pointing at references/ ───────────────
SKILL_MAX_LINES = 150


def check_l2():
    bad = []
    for s in all_skills():
        text = (s / "SKILL.md").read_text(encoding="utf-8")
        lines = text.count("\n") + (0 if text.endswith("\n") else 1)
        if lines > SKILL_MAX_LINES:
            bad.append(f"{s.name} {lines} lines")
        known = {p.name for k in all_skills() for p in (k / "references").glob("*.md")}
        for ref in set(re.findall(r"`references/([\w.-]+\.md)`", text)):
            if ref not in known:  # a pointer may name another skill's reference file
                bad.append(f"{s.name} points to missing references/{ref}")
        if not re.search(r"^\|.*`references/[\w.-]+\.md`.*\|", text, re.M):
            bad.append(f"{s.name} has no router row pointing to references/")
    report("L2", not bad, "; ".join(bad) or f"every SKILL.md ≤ {SKILL_MAX_LINES} lines with a router")


# ── L8 · no person in shipped files: the plugins serve every member, so no owner's name and no he/his/him ──
L8_TERMS = re.compile(r"\b(Leo|Rachel|Matteo)\b|\b(he|his|him|himself)\b", re.I)


def check_l8():
    hits = []
    for f in sorted(PLUGINS.rglob("*")):
        if not f.is_file() or f.suffix not in TEXT_SUFFIXES or "__pycache__" in f.parts:
            continue
        for n, line in enumerate(f.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
            m = L8_TERMS.search(line)
            if m:
                hits.append(f"{f.relative_to(PLUGINS)}:{n} `{m.group(0)}`")
    report("L8", not hits, f"a person in shipped files (say \"the user\", they/them): {'; '.join(hits[:8])}"
           f"{' …' if len(hits) > 8 else ''} ({len(hits)})" if hits else "no person's name or he/his/him in any plugin file")


# ── T1 · talking to the user: no numbered rows or option codes where skills ask and decide ──
T1_FILES = ["bandit-dev/skills/sprint", "bandit/skills/clarify", "bandit/skills/tasks/references/dev-workflow.md"]
T1_TERMS = re.compile(r"numbered (fix )?rows?\b|numbered options|numbered lists so", re.I)


def check_t1():
    hits = []
    for root in T1_FILES:
        p = PLUGINS / root
        for f in sorted([p] if p.is_file() else p.rglob("*.md")):
            for n, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
                if T1_TERMS.search(line) and "no numbers" not in line and "numbered fix rows)" not in line:
                    hits.append(f"{f.relative_to(PLUGINS)}:{n}")
    report("T1", not hits, f"numbered rows where the user decides (use the decision table): {'; '.join(hits)}"
           if hits else "sprint, clarify and spec ask in the plain decision table, no numbered rows")


# ── L4 · no project details in skills: project names, stack tools, card ids, UUIDs ───────
L4_TERMS = re.compile(
    r"\b(BanditLabs|Summitt|cs-notes|CS Notes|bandit-labs|banditbrain|BanditBrains|drizzle|npm|npx)\b"
    r"|(?<!-)\b(?!WBS-|UTF-|SHA-)(?=[A-Z0-9]{0,3}[A-Z])[A-Z0-9]{2,4}-T?\d+\b"
    r"|\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b")
# The house standards are data the owner approves, not skill procedure: their examples stay.
L4_EXEMPT = {"structure-rulebook.md", "structure-rules.yaml", "rulebook.md"}


def check_l4():
    hits = []
    for s in all_skills():
        for f in sorted(s.rglob("*")):
            if not f.is_file() or f.suffix not in TEXT_SUFFIXES or f.name in L4_EXEMPT or "__pycache__" in f.parts:
                continue
            for n, line in enumerate(f.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
                m = L4_TERMS.search(line)
                if m:
                    hits.append(f"{f.relative_to(PLUGINS)}:{n} `{m.group(0)}`")
    report("L4", not hits, f"project details: {'; '.join(hits[:8])}{' …' if len(hits) > 8 else ''} ({len(hits)})"
           if hits else "no project names, stack tools, card ids or UUIDs in any skill")


# ── H1 · house lint passes on every skill (the rulebook's code gate) ──────────────────────
def check_house_lint():
    lint = house_lint()
    bad = []
    for s in all_skills():
        for rule, level, msg in lint.lint(s):
            if level == "fail":
                bad.append(f"{s.name} {rule}: {msg}")
    report("H1", not bad, "; ".join(bad) or f"house lint OK on {len(all_skills())} skills")


# ── A1 · the shipped audit rules pass the scorer's own contract (rules ↔ rulebook in step) ─
def check_audit_contract():
    import importlib.util
    base = PLUGINS / "bandit" / "skills" / "audit"
    script = base / "scripts" / "check_structure.py"
    if not script.exists():
        return report("A1", True, "skipped (no audit scorer)")
    spec = importlib.util.spec_from_file_location("check_structure", script)
    mod = importlib.util.module_from_spec(spec)
    sys.dont_write_bytecode = True
    spec.loader.exec_module(mod)
    try:
        rules, sha = mod.load_rules(base / "references" / "structure-rules.yaml",
                                    base / "references" / "structure-rulebook.md")
    except Exception as e:  # ContractError or a YAML error: either way the scorer would refuse
        return report("A1", False, f"audit rules refused by check_structure.py: {e}")
    ok = bool(rules.get("stamps", {}).get("note_title")) and bool(rules.get("paths", {}).get("snapshots"))
    report("A1", ok, f"audit rules load (sha {sha}, rulebook {rules['rulebook_updated']}), the stamps note and the snapshot folder named"
           if ok else "audit rules: stamps.note_title or paths.snapshots missing")


# ── A2 · the audit scorer on its fixture snapshots: each kept rule caught, an old snapshot refused ─
AUDIT_FIXTURES = ROOT / "tests" / "fixture-audit"
AUDIT_RETIRED = ("S5", "S7", "S8", "S10", "S11", "S14", "S15", "S16")


def check_audit_fixtures():
    base = PLUGINS / "bandit" / "skills" / "audit"
    script, refs = base / "scripts" / "check_structure.py", base / "references"
    if not script.exists() or not AUDIT_FIXTURES.is_dir():
        return report("A2", True, "skipped (no audit scorer or fixtures)")
    import yaml  # the scorer needs PyYAML too (A1 loads it the same way)
    rules = yaml.safe_load((refs / "structure-rules.yaml").read_text(encoding="utf-8"))

    def score(name):
        with tempfile.TemporaryDirectory() as out:
            code, msg = run_script(script, "--rules", str(refs / "structure-rules.yaml"), "--rulebook",
                                   str(refs / "structure-rulebook.md"), "--snapshot", str(AUDIT_FIXTURES / name),
                                   "--out", out)
            reports = list(Path(out).glob("audit-*.md"))
            return (reports[0].read_text(encoding="utf-8") if code == 0 and len(reports) == 1 else None), msg

    def statuses(text, rule):
        return {c.split(" | ")[1] for c in (l for l in text.splitlines() if l.startswith(f"| {rule} | "))}

    bad = []
    good, msg = score("good.json")
    if good is None:
        return report("A2", False, f"good.json not scored: {msg}")
    if any(s in good for s in ("| ❌ |", "| ⚠️ |", "| unchecked |")) or "\n| 1 | " in good:
        bad.append("good.json has a finding, an unchecked rule or a fix row")
    nested, msg = score("nested-domain.json")   # BM-16: a domain three folders deep, a write line inside it
    if nested is None or any(s in nested for s in ("| ❌ |", "| ⚠️ |")):
        bad.append(f"nested-domain.json (a domain path and a write line inside it) has a finding or is not scored: {msg[-120:]}")
    clean, msg = score("ux-clean.json")   # BM-54: a product with UX on that meets S17's five checks
    if clean is None or "| S17 | ✅ |" not in clean or any(s in clean for s in ("| ❌ |", "| ⚠️ |")):
        bad.append(f"ux-clean.json (UX on, the five checks met) is not clean on S17: {msg[-120:]}")
    if good is not None and "| S17 | — | No `ux:` line and no experience map |" not in good:
        bad.append("good.json: a project with no ux line and no map does not score S17 as a dash")
    for rule in sorted(rules["levels"], key=lambda r: int(r[1:])):
        cases = sorted(AUDIT_FIXTURES.glob(f"break-{rule}.json")) + sorted(AUDIT_FIXTURES.glob(f"break-{rule}-*.json"))
        if not cases:
            bad.append(f"no break-{rule} fixture")
        for c in cases:
            text, msg = score(c.name)
            if text is None:
                bad.append(f"{c.name} not scored: {msg}")
            elif not statuses(text, rule) & {"❌", "⚠️"}:
                bad.append(f"{c.name}: {rule} not caught")
    if retired := sorted(set(rules["levels"]) & set(AUDIT_RETIRED)):
        bad.append(f"structure-rules.yaml still lists retired rule(s) {', '.join(retired)}")
    text, msg = score("old-schema.json")
    if text is not None or "CONTRACT BROKEN" not in msg or "take a new one" not in msg:
        bad.append("old-schema.json: a snapshot built from the storage that is gone is not refused by name")
    for needle in ("MyNotes", "vault", "webdav"):
        if needle in script.read_text(encoding="utf-8"):
            bad.append(f"check_structure.py still names `{needle}`")
    s17 = sorted(AUDIT_FIXTURES.glob("break-S17-*.json"))
    if len(s17) != 5:
        bad.append(f"S17 has {len(s17)} break fixtures, one per check is five")
    report("A2", not bad, "; ".join(bad) or f"audit fixtures: good clean, each of {len(rules['levels'])} kept rules "
           "caught, a nested domain with a write line clean, an old snapshot refused by name, no retired rule listed; "
           "S17 clean on a product with UX on, a dash with no UX, each of its five checks caught")


# ── SP7 · the sprint checker refuses a committed sprint without its plan review (fixtures) ─
def run_script(script, *args, cwd=None):
    r = subprocess.run([sys.executable, "-B", str(script), *args], capture_output=True, text=True, cwd=cwd)
    return r.returncode, (r.stdout + r.stderr).strip()


NOTES_FIXTURES = ROOT / "tests" / "fixture-notes"


def notes_fixture(case):
    """The notes file of one fixture case (tests/fixture-notes/{case}/{project}-sprint-notes.json), as a string."""
    return str(next((NOTES_FIXTURES / case).glob("*-sprint-notes.json"), NOTES_FIXTURES / case / "missing-sprint-notes.json"))


def check_sp7():
    script = PLUGINS / "bandit-dev" / "skills" / "sprint" / "scripts" / "check_sprint.py"
    good = run_script(script, "--notes", notes_fixture("Good"))
    bad = run_script(script, "--notes", notes_fixture("Bad"))
    papers = run_script(script, "--notes", notes_fixture("PapersBad"))   # one break each of SP2, SP3, SP6 (BB-601)
    papers_ok = (papers[0] == 1 and papers[1].count("\n- ") == 3 and all(f"- {r} " in papers[1] for r in ("SP2", "SP3", "SP6"))
                 and "garden-ga-2-brief-2026-10-01" not in papers[1] and "titled garden-sprint-spring-plan" in papers[1])
    yaml_bad = run_script(script, "--notes", notes_fixture("SprintData"))   # SP4 retired with the vault (2.0.0): no SP4 line
    sp4_ok = "SP4" not in yaml_bad[1]
    ok = good[0] == 0 and bad[0] == 1 and "SP7" in bad[1] and bad[1].count("\n- ") == 1 and papers_ok and sp4_ok
    report("SP7", ok, "check_sprint passes the reviewed sprint and refuses the unreviewed one with SP7 only; a root brief "
           "without its sprint's tag, a paper's title held by another note and an inbox draft brief fail SP2, SP3 and SP6 "
           "(an archived brief counts not); SP4 is retired with the vault"
           if ok else f"fixtures: good → {good[0]} {good[1][-120:]!r}; bad → {bad[0]} {bad[1][-160:]!r}; "
           f"PapersBad → {papers[0]} {papers[1][-240:]!r}; SprintData SP4 lines → {yaml_bad[1].count(chr(10) + '- SP4 ')}")


# ── SP8 · the Stop hook needs no vault: it reads the repository's notes file, says when it is missing or old,
#          and reminds, never blocks, on a real error (fixtures, BB-601, BM-58) ─
def check_sp8():
    import tempfile
    script = PLUGINS / "bandit-dev" / "skills" / "sprint" / "scripts" / "check_sprint.py"
    bad = Path(notes_fixture("Bad")).read_text(encoding="utf-8")
    got = {}
    with tempfile.TemporaryDirectory() as d:
        home, repo = Path(d) / "home", Path(d) / "repo"
        home.mkdir()
        (repo / ".sprint").mkdir(parents=True)
        (repo / "CLAUDE.md").write_text("# x\n\n## 🧭 Project Context\n\ndomain: Bad\nproject: home-reno\n", encoding="utf-8")
        env = {k: v for k, v in os.environ.items() if k not in ("MYNOTES_DIR", "CLAUDE_PROJECT_DIR")}
        env.update(HOME=str(home), CLAUDE_PROJECT_DIR=str(repo))   # no MYNOTES_DIR and no ~/Documents/MyNotes
        notes = repo / ".sprint" / "home-reno-sprint-notes.json"
        # Chat records as Claude Code writes them (BM-19): the helper is used through a Skill call, a typed command or a
        # tool call on the notes file; the skill and agent lists, a tool's result and the hook's own notice are not use.
        def tool(name, **inp):
            return {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "tool_use", "name": name, "input": inp}]}}
        skill = [tool("Skill", skill="bandit-dev:sprint", args="plan spring")]
        typed = [{"type": "user", "message": {"role": "user", "content": "<command-message>bandit-dev:sprint</command-message>\n"
                                                                          "<command-name>/bandit-dev:sprint</command-name>\n<command-args>run spring</command-args>"}}]
        named = [tool("Bash", command="python3 check_sprint.py --notes .sprint/home-reno-sprint-notes.json")]
        lists = [{"type": "attachment", "attachment": {"type": "skill_listing", "content": "- bandit-dev:sprint: Plans, runs, "
                                                                                             "debugs and closes a sprint"}},
                 {"type": "attachment", "attachment": {"type": "agent_listing", "content": "plan-reviewer: Launched by "
                                                                                             "/bandit-dev:sprint plan"}},
                 {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "content":
                     "Stop says: bandit-dev:sprint check: the notes file home-reno-sprint-notes.json was built before"}]}},
                 {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "text", "text":
                     "No sprint here: bandit-dev:sprint is for planning."}]}},
                 tool("Skill", skill="bandit:tasks", args="capture a card")]
        # A paper written in the chat (BM-50): by id, the title only in the answer; or created with its tag in the input.
        def answered(tid, body):
            return {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": tid,
                    "content": [{"type": "text", "text": json.dumps(body)}]}]}}
        def call(tid, name, **inp):
            r = tool(name, **inp)
            r["message"]["content"][0]["id"] = tid
            return r
        wrote = [*typed, call("t1", "mcp__claude_ai_BanditBrain__notes_update_section", noteId="n1", heading="Waves", text="x"),
                 answered("t1", {"ok": True, "note": {"id": "n1", "title": "home-reno-sprint-one-progress", "tags": ["sprint-one"]}})]
        created = [*skill, call("t2", "mcp__claude_ai_BanditBrain__notes_create", title="home-reno-feature-x-2026-12-04",
                                kind="brief", tags=["sprint-one"])]
        debug = [*typed, call("t3", "mcp__claude_ai_BanditBrain__notes_get", noteId="n1"),
                 answered("t3", {"ok": True, "note": {"id": "n1", "title": "home-reno-sprint-one-progress", "tags": ["sprint-one"]}}),
                 call("t4", "mcp__claude_ai_BanditBrain__notes_update_section", noteId="n9", heading="Notes", text="x"),
                 answered("t4", {"ok": True, "note": {"id": "n9", "title": "home-reno-reference", "tags": []}})]
        cases = (("missing", None, skill),
                 ("fresh", "2026-11-20T12:00:00Z", skill),
                 ("named", "2026-11-20T12:00:00Z", named),
                 ("old", "2026-11-19T08:00:00Z", wrote),
                 ("old-created", "2026-11-19T08:00:00Z", created),
                 ("old-debug", "2026-11-19T08:00:00Z", debug),      # read papers, wrote another note: silent (BM-50)
                 ("old-unwritten", "2026-11-19T08:00:00Z", typed),
                 ("offset", "2026-11-20T08:00:00-05:00", skill),   # 13:00 UTC, after the 10:00 start
                 ("unbuilt", "", wrote),
                 ("silent", "2026-11-20T12:00:00Z", [{"type": "user", "message": {"role": "user", "content": "something else"}}]),
                 ("lists", "2026-11-20T12:00:00Z", lists),          # a fresh file with an error: still silent
                 ("lists-old", "2026-11-19T08:00:00Z", lists))      # the notice every ordinary chat used to get
        for name, built, records in cases:
            if notes.exists():
                notes.unlink()
            if built is not None:
                notes.write_text(bad.replace('"built": "2026-11-20T00:00:00Z"', f'"built": "{built}"'), encoding="utf-8")
            t = Path(d) / f"{name}.jsonl"
            first = {"type": "user", "timestamp": "2026-11-20T10:00:00Z", "message": {"role": "user", "content": "hello"}}
            t.write_text("".join(json.dumps(r) + "\n" for r in [first, *records]), encoding="utf-8")
            r = subprocess.run([sys.executable, "-B", str(script), "--hook"], input=json.dumps({"transcript_path": str(t)}),
                               capture_output=True, text=True, env=env, cwd=str(repo))
            got[name] = (r.returncode, r.stdout + r.stderr)
    stop = json.loads((PLUGINS / "bandit-dev" / "hooks" / "hooks.json").read_text(encoding="utf-8"))["hooks"]["Stop"]
    hooks = " ".join(h["command"] for entry in stop for h in entry["hooks"])
    ok = (got["missing"][0] == 0 and "could not read the notes file" in got["missing"][1]
          and all(got[k][0] == 0 and '"systemMessage"' in got[k][1] and "SP7" in got[k][1] and "not blocking" in got[k][1]
                  for k in ("fresh", "named", "offset"))
          and got["old"][0] == 0 and "before this session" in got["old"][1] and "SP7" in got["old"][1]
          and got["old-created"][0] == 0 and "before this session" in got["old-created"][1]
          and got["old-debug"] == (0, "") and got["old-unwritten"] == (0, "")
          and got["unbuilt"][0] == 0 and "before this session" in got["unbuilt"][1]
          and got["silent"] == (0, "") and got["lists"] == (0, "") and got["lists-old"] == (0, "")
          and 'check_sprint.py" --hook' in hooks and "--vault" not in hooks)
    said = {f: " ".join((ROOT / f).read_text(encoding="utf-8").split()) for f in (
        "docs/cheat-sheet.md", "README.md", "plugins/bandit-dev/skills/sprint/references/templates.md",
        "plugins/bandit-dev/skills/sprint/scripts/check_sprint.py")}
    stale = [f"{f} says {w!r}" for f, t in said.items() for w in ("blocks once", "blocks the stop", "a hook holds it") if w in t]
    if stale:
        ok, got["stale wording"] = False, (1, "; ".join(stale))
    report("SP8", ok, "the Stop hook runs with no vault: it reads the repository's notes file, reminds on a real error (exit 0, never blocks: BM-58), "
           "says so (exit 0) when the file is missing, and when it has no built time or was built before the session (times read "
           "with their offset) in a chat that wrote a sprint paper, by id or with its tag, never in one that only read papers "
           "or wrote another note (BM-50), and stays silent in a chat that did not use the sprint helper (no Skill call, typed command or tool call "
           "on the notes file), the skill's name in the chat's lists included; no doc says the hook blocks"
           if ok else "hook: " + "; ".join(f"{k} → {v[0]} {v[1][-120:]!r}" for k, v in got.items()))


# ── EX1 · the sprint commit proves the Execution board by due date, not by column ─
def check_execution_by_date():
    plan = (PLUGINS / "bandit-dev" / "skills" / "sprint" / "references" / "plan.md").read_text(encoding="utf-8")
    step = plan.split("## 12 · Commit the sprint", 1)[-1].split("\n## ", 1)[0]
    flat = " ".join(step.split())
    missing = [w for w in ("A card with no due date gets the sprint date", "this week's Sunday",
                           "Verify by date, not by column") if w not in flat]
    old = [w for w in ("No tag and no due date", "keeps its own (the sprint's date is the sprint's)")
           if w in flat]
    sunday = "No date given: the sprint date is this week's Sunday" in " ".join(plan.split())
    ok = not missing and not old and sunday
    report("EX1", ok, "plan step 12 dates undated cards and checks each due date against this week's Sunday"
           if ok else f"plan step 12 lost the Execution board check: missing {missing}, old wording {old}, "
           f"Sunday default {'present' if sunday else 'missing'} (BB-282, decision RS9)")


# ── DB1 · a debug fix runs its targeted tests; the full check runs once before each push ─
def check_debug_push():
    debug = (PLUGINS / "bandit-dev" / "skills" / "sprint" / "references" / "debug.md").read_text(encoding="utf-8")
    loop = debug.split("## Fix loop", 1)[-1].split("\n## ", 1)[0]
    push = debug.split("## Pushing", 1)[-1].split("\n## ", 1)[0] if "## Pushing" in debug else ""
    fix_full = bool(re.search(r"\(code review, verify", loop)) or "No full check per fix" not in " ".join(loop.split())
    push_ok = "`verify`" in push and "Red stops the push" in push
    ok = not fix_full and push_ok
    report("DB1", ok, "debug: a fix runs its targeted tests, the full check runs once before each push"
           if ok else f"debug.md: fix loop asks for a full check per fix: {fix_full}; push step with verify: {push_ok} (BB-299)")


# ── ST1 · a push never assumes staging; the staging step has one home (BM-26) ─
# How a project's staging is updated is the project's (its recipe), never a fact a plugin states.
ST1_CLAIM = re.compile(r"\bpush\w*\b[^.\n]{0,80}\bstaging\b[^.\n]{0,40}\b(by itself|on its own|automatically)"
                       r"|\bstaging (build|update|refresh)\w* (by itself|on its own|automatically)", re.I)
ST1_RULE_NUMBER = re.compile(r"\b(branching|runbook|deploy\w*) rule \d+", re.I)


def st1_hits(name, text):
    return [f"{name}:{i}" for i, line in enumerate(text.splitlines(), 1)
            if ST1_CLAIM.search(line) or ST1_RULE_NUMBER.search(line)]


def check_staging_step():
    sprint = PLUGINS / "bandit-dev" / "skills" / "sprint" / "references"
    hits = []
    for f in sorted(PLUGINS.rglob("*")):
        if f.is_file() and f.suffix in TEXT_SUFFIXES and "__pycache__" not in f.parts:
            hits += st1_hits(str(f.relative_to(ROOT)), f.read_text(encoding="utf-8", errors="replace"))
    execute = (sprint / "execute.md").read_text(encoding="utf-8")
    push = execute.split("## Pushing `development`", 1)[-1].split("\n## ", 1)[0]
    never = execute.split("## Never", 1)[-1]
    debug = (sprint / "debug.md").read_text(encoding="utf-8")
    debug_push = debug.split("## Pushing", 1)[-1].split("\n## ", 1)[0]
    release = (sprint / "release.md").read_text(encoding="utf-8")
    release_staging = release.split("6. **Staging.**", 1)[-1].split("\n7. ", 1)[0]
    plan = (sprint / "plan.md").read_text(encoding="utf-8")
    run = (sprint / "run.md").read_text(encoding="utf-8")
    records = (PLUGINS / "bandit-dev" / "agents" / "wave-records.md").read_text(encoding="utf-8")
    needs = {
        "execute.md Pushing: the staging step": "**Staging, right after every push of `development`**" in push,
        "execute.md Pushing: reads staging.refresh": "`recipe.py opt staging.refresh`" in push,
        "execute.md Pushing: reads staging.after_push": "`recipe.py opt staging.after_push`" in push,
        "execute.md Pushing: reads staging.commit": "`recipe.py opt staging.commit`" in push,
        "execute.md Pushing: reads staging.branch": "`recipe.py opt staging.branch`" in push,
        "execute.md Pushing: another branch reaches staging at release":
            "`Staging: staging follows {branch}; this push reaches it at release`" in push
            and "nothing is run or shown" in push,
        "execute.md Pushing: staging.branch read before after_push":
            0 <= push.find("`recipe.py opt staging.branch`") < push.find("`recipe.py opt staging.after_push`"),
        "execute.md Pushing: ready to test only on a match": "only then may the summary and the final message say" in push,
        "execute.md Never: no ready to test before staging runs the push": "ready to test on staging before" in never,
        "execute.md wave summary: Staging field": "· Staging: {" in execute,
        "debug.md Pushing: points to the staging step": "Pushing `development`, Staging" in debug_push,
        "release.md step 6: names the branch staging follows": "`recipe.py opt staging.branch`" in release_staging
            and "`staging follows {branch}`" in release_staging,
        # BM-29: status first, wait until staging serves the push, the sprint's switches on, both in the Staging line
        "execute.md Pushing: status first": "staging_wait.py --once {hash}" in push
            and 0 <= push.find("staging_wait.py --once") < push.find("`recipe.py opt staging.after_push`"),
        "execute.md Pushing: waits up to 30 minutes after the refresh": "staging_wait.py --state" in push
            and "30 minutes" in push,
        "execute.md Pushing: turns the sprint's switches on": "`recipe.py opt staging.switch_on`" in push
            and "`Staging switches:`" in push,
        "execute.md Pushing: the Staging line names commit and switches":
            "`Staging: runs {hash} · switches on: {names, or none}`" in push,
        "plan.md: the Final push section lists the switches": "`Staging switches: {names, or none}`" in plan,
        "run.md: ready only with every switch on, final report names them": "switches on: …" in run
            and "the commit staging runs and the switches turned on" in run,
        "wave-records: Milestone line names the switches": "the switches\n   turned on" in records
            or "the switches turned on" in " ".join(records.split()),
    }
    missing = [k for k, v in needs.items() if not v]
    selftest = (st1_hits("x", "A push of `development` starts the repo's own checks and staging build by itself") == ["x:1"]
                and st1_hits("x", "(project branching rule 9)") == ["x:1"]
                and st1_hits("x", "the project's branching rules") == []
                and st1_hits("x", "Right after the push, the staging step") == [])
    ok = not hits and not missing and selftest
    report("ST1", ok, "no plugin file assumes what a push does to staging or points at a project's numbered rule; the "
           "staging step after every push has its home in execute.md (staging that follows another branch than the trunk: "
           "the reaches-it-at-release line, nothing run or shown, and release names the branch; status first, the wait after "
           "the refresh, the plan's switches turned on, both in the Staging line, run's report and the records) and debug "
           "points to it (4 self-test lines)"
           if ok else f"staging claim or project rule number in {hits[:8]}; missing {missing}; "
           f"self-test {'ok' if selftest else 'failed'} (BM-26, BM-28, BM-29)")


# ── SW1 · staging_wait.py: status first, then wait until staging serves the push (BM-29) ─
def check_staging_wait():
    script = PLUGINS / "bandit-dev" / "skills" / "sprint" / "scripts" / "staging_wait.py"
    bad = []
    with tempfile.TemporaryDirectory() as d:
        base = Path(d)
        (base / "bandit.yaml").write_text("verify: 'true'\nbranches: { trunk: development, deploy: main }\nrelease: [x]\n"
                                          "staging:\n  refresh: echo refresh\n  commit: cat served\n")
        (base / "nocommit.yaml").write_text("verify: 'true'\nbranches: { trunk: development, deploy: main }\n"
                                            "release: [x]\nstaging:\n  refresh: echo refresh\n")
        served = base / "served"
        sw = lambda *a: run_script(script, "--file", str(base / "bandit.yaml"), *a, cwd=base)  # noqa: E731
        served.write_text("note\n1a2b3c4\n")
        cases = [("--once, staging runs the push (short hash)", sw("--once", "1a2b3c4d5e6f"), 0, "staging runs 1a2b3c4"),
                 ("--once, another commit", sw("--once", "9f9f9f9"), 1, "not 9f9f9f9")]
        timer = threading.Timer(0.6, lambda: served.write_text("9f9f9f9e8\n"))
        timer.start()
        cases.append(("the wait sees the new commit", sw("--state", str(base / "a.json"), "--every", "0.2", "--call", "0.1",
                                                         "9f9f9f9"),
                      0, "staging runs 9f9f9f9e8"))
        timer.join()
        served.write_text("1a2b3c4\n")
        cases += [("one call ends, still waiting", sw("--state", str(base / "b.json"), "--every", "0.1", "--call", "0.005",
                                                      "9f9f9f9"), 1, "still waiting"),
                  ("the limit since the first call", sw("--state", str(base / "b.json"), "--every", "0.1", "--limit",
                                                        "0.001", "9f9f9f9"), 5, "staging runs 1a2b3c4, not 9f9f9f9"),
                  ("no staging.commit", run_script(script, "--file", str(base / "nocommit.yaml"), "--once", "1a2b3c4",
                                                   cwd=base), 4, "no `staging.commit`"),
                  ("usage: neither --once nor --state", sw("1a2b3c4"), 2, "Usage")]
        bad += [f"{name} → {got} {out[-80:]!r}" for name, (got, out), want, text in cases
                if got != want or text not in out]
    report("SW1", not bad, "; ".join(bad[:4]) + " (BM-29)" if bad else
           f"staging_wait.py: {len(cases)} cases (one check before the refresh matches a short hash or names both commits; "
           "the wait sees staging change, returns within one call while still waiting, and stops at the limit since its "
           "first call naming both commits; no staging.commit and bad usage said)")


# ── DC1 · the design card rule has one home, and sprint planning points to it ─
def check_design_card():
    tasks = PLUGINS / "bandit" / "skills" / "tasks" / "references"
    homes = [p.name for p in tasks.glob("*.md") if "**Design card**" in p.read_text(encoding="utf-8")]
    plan = (PLUGINS / "bandit-dev" / "skills" / "sprint" / "references" / "plan.md").read_text(encoding="utf-8")
    context = (PLUGINS / "bandit" / "skills" / "project" / "references" / "project-context.md").read_text(encoding="utf-8")
    bad = []
    if homes != ["dev-workflow.md"]:
        bad.append(f"design card rule homes: {homes or 'none'} (one: dev-workflow.md)")
    if "Design card" not in plan.split("## 2 · Spec completeness check", 1)[-1].split("\n## ", 1)[0]:
        bad.append("plan step 2 does not flag an open design card")
    if "| `design` *(optional)*" not in context:
        bad.append("project-context.md lacks the optional design line")
    if re.search(r"\bdesign\.(board|column)\b", " ".join(p.read_text(encoding="utf-8") for p in tasks.glob("*.md"))):
        bad.append("bandit:tasks reads a bandit.yaml design key (core never reads bandit.yaml)")
    report("DC1", not bad, "; ".join(bad) or "design card: one home (dev-workflow.md), planning flags an open one, "
           "the Project Context lists the optional line")


# ── UX1 · the ux switch: one optional Project Context line, and without it nothing changes (BM-45) ─
def check_ux_switch():
    project = PLUGINS / "bandit" / "skills" / "project" / "references"
    context = (project / "project-context.md").read_text(encoding="utf-8")
    flat = " ".join(context.split())
    bad = []
    if "| `ux` *(optional)*" not in context:
        bad.append("project-context.md lacks the optional ux row")
    if "{ux: on" not in context:
        bad.append("the Project Context block lacks the optional ux line")
    if "a missing `ux` line → no Journeys, no map, no UX review" not in flat:
        bad.append("project-context.md does not say a missing ux line changes nothing")
    if "never refuses" not in flat.split("| `ux` *(optional)*", 1)[-1].split("\n", 1)[0]:
        bad.append("the ux row does not say it never refuses")
    if "A `ux:` line must read `on` or `board" not in (project / "audit.md").read_text(encoding="utf-8"):
        bad.append("the project audit does not check a ux line")
    for want in ("| `uxgates` *(optional)*", "{uxgates: on (", "the optional `uxgates:` line right after it",
                 "a missing `uxgates` line → the UX part reports and never refuses, exactly as with `ux:` alone",
                 "a `uxgates` line without a `ux:` line → it turns nothing on"):
        if want not in flat:
            bad.append(f"project-context.md lacks {want!r}")
    if "A `uxgates:` line must read `on` and sit right after a `ux:` line" not in (project / "audit.md").read_text(encoding="utf-8"):
        bad.append("the project audit does not check a uxgates line")
    report("UX1", not bad, "; ".join(bad) or "ux switch: one optional line after design:, a missing line changes "
           "nothing, the project audit checks its value; uxgates: on only right after it, off by its absence")


# ── UX2 · Journeys in the Spec: one home, one Acceptance line per journey, the fixtures pass the description gate (BM-45) ─
JOURNEY_ENDS = r"(?:; Back returns to ([^;]+))?(?:; holds for ([^;]+))?$"
JOURNEY_RE = re.compile(r"^(.+?) · from (.+?): (.+?) \((\d+) steps?\)" + JOURNEY_ENDS)
ACCEPT_JOURNEY_RE = re.compile(r"^Journey: from (.+?), (.+) reaches (.+?) in (\d+) steps?" + JOURNEY_ENDS)


def journeys_bad(html):
    """A card's Journeys against its Acceptance: the section sits between Scope and Acceptance, each journey has its
    Acceptance line (same place, same steps), or the section says No journey. Empty string = good."""
    spec = html.split("<h2>Spec</h2>", 1)[-1].split("<h2>", 1)[0]
    heads = re.findall(r"<h3>(.*?)</h3>", spec)
    if "Journeys" not in heads:
        return "no Journeys section"
    i = heads.index("Journeys")
    if i == 0 or not heads[i - 1].startswith("Scope") or heads[i + 1:i + 2] != ["Acceptance"]:
        return f"Journeys not between Scope and Acceptance: {heads}"
    sec = lambda h: spec.split(f"<h3>{h}</h3>", 1)[-1].split("<h3>", 1)[0]
    body = sec("Journeys")
    if re.fullmatch(r"<p>No journey: .+</p>", body.strip()):
        return ""
    lines = re.findall(r"<li>(.*?)</li>", body)
    accept = [m.groups() for m in (ACCEPT_JOURNEY_RE.match(l) for l in re.findall(r"<li>(.*?)</li>", sec("Acceptance"))) if m]
    if not lines:
        return "Journeys holds no journey and no No journey line"
    for l in lines:
        m = JOURNEY_RE.match(l)
        if not m:
            return f"journey line not in shape: {l!r}"
        if not any(a[0] == m.group(2) and a[3] == m.group(4) and a[4:] == m.groups()[4:] for a in accept):
            return f"no Acceptance line for the journey from {m.group(2)} ({m.group(4)} steps, Back {m.group(5)}, holds for {m.group(6)})"
    if len(accept) != len(lines):
        return f"{len(lines)} journeys, {len(accept)} Journey acceptance lines"
    return ""


def check_ux_journeys():
    tasks = PLUGINS / "bandit" / "skills" / "tasks" / "references"
    wf = (tasks / "dev-workflow.md").read_text(encoding="utf-8")
    homes = [p.name for p in tasks.glob("*.md") if "### Journeys" in p.read_text(encoding="utf-8")]
    bad = []
    if homes != ["dev-workflow.md"]:
        bad.append(f"Journeys rule homes: {homes or 'none'} (one: dev-workflow.md)")
    rule = " ".join(wf.split("### Journeys", 1)[-1].split("\n### ", 1)[0].split())
    for want in ("Only when the project's Project Context has a `ux:` line", "Without it nothing here runs",
                 "`{what the user gets} · from {place}: {path} ({n} steps)`", "<li>Journey: from {place}",
                 "No journey: {reason}", "It never refuses", "UX owed:", "`; Back returns to {place}`",
                 "A path that opens nothing over another place has no Back part", "`; holds for {the forms and devices",
                 "A map with neither line asks nothing and adds nothing", "with the place the journey started from as the recommendation",
                 "with the same endings as its journey"):
        if want not in rule:
            bad.append(f"dev-workflow.md → Journeys lacks {want!r}")
    dev_md = (tasks / "dev.md").read_text(encoding="utf-8")
    if "| Journeys | **Only with a `ux:` line**" not in dev_md or "`; Back returns to {place}`" not in dev_md:
        bad.append("dev.md → Card sections lacks the Journeys row with its Back ending")
    fx = ROOT / "tests" / "fixture-ux"
    good = {f: (fx / f).read_text(encoding="utf-8") for f in ("card-journeys.html", "card-no-journey.html")}
    for f, html in good.items():
        if why := journeys_bad(html):
            bad.append(f"{f}: {why}")
    j = good["card-journeys.html"]
    broken = (("a journey without its Acceptance line", re.sub(r"<li>Journey: from Home,[^<]*</li>", "", j)),
              ("Journeys after Acceptance", j.replace("<h3>Journeys</h3>", "<h3>Later</h3>").replace(
                  "<h3>Decisions</h3>", "<h3>Journeys</h3><p>x</p><h3>Decisions</h3>")),
              ("a step count that differs", j.replace("in 2 steps", "in 3 steps")),
              ("no Journeys section", j.replace("<h3>Journeys</h3>", "<h3>Paths</h3>")),
              ("an Acceptance line without its journey's Back", j.replace("in 2 steps; Back returns to Seeds", "in 2 steps")),
              ("an Acceptance line with another Back", re.sub(r"(reaches one offer's packets in 2 steps; Back returns to )Seeds", r"\1Home", j)),
              ("an Acceptance line without its journey's form", re.sub(r"(reaches one offer's packets in 2 steps; Back returns to Seeds); holds for every device", r"\1", j)))
    for label, html in broken:
        if not journeys_bad(html):
            bad.append(f"the fixture check passes {label}")
    script = PLUGINS / "bandit-dev" / "skills" / "sprint" / "scripts" / "description_gate.py"
    for f, html in good.items():
        payload = {"tool_name": "mcp__board__create_tasks", "tool_input": {"items": [{"description": html}]}}
        r = subprocess.run([sys.executable, "-B", str(script)], input=json.dumps(payload), capture_output=True, text=True)
        if r.returncode != 0:
            bad.append(f"the description gate refuses {f}: {r.stderr[-120:]!r}")
    report("UX2", not bad, "; ".join(bad) or f"Journeys: one home (dev-workflow.md), only with a ux line, one Acceptance "
           f"line per journey with the same Back and forms, never a refusal; 2 fixture cards pass and the description gate, {len(broken)} broken copies fail")


# ── UX3 · the experience map: one shape in ux.md, a board document never verified as a draft; the fixture map fits (BM-45, BM-46) ─
UX_MAP_HEADINGS = ["Places", "Connections", "Not connected", "Principles", "Could not read", "Change log"]
UX_NOT_CONNECTED_OPENING = ("A path is a way to that same record in the other place; reaching the other place through a "
                            "rail, a header, a navbar or a menu is not a path. A pair connected in one direction only is "
                            "listed too, with the missing direction named.")
UX_NOT_CONNECTED_HEAD = "| Place | Place | Why they belong together | Decision |"
UX_FIXTURE_PLACES = {"/": "Home", "/seeds": "Seeds", "/seeds/swaps/<swap_id>": "Swap", "/journal": "Journal",
                     "/journal/<entry_id>": "Journal entry", "/settings": "Settings"}


def ux_map_bad(text, routes=None):
    """A map against the shape: its opening lines, its headings in order, a row per route, a Not connected row,
    a Could not read section. Empty string = good."""
    lines = text.splitlines()
    if not lines or not re.match(r"^# [a-z0-9-]+-experience-map$", lines[0]):
        return "title is not {project}-experience-map"
    if not re.search(r"^Board document · Owner: .+ · Last verified (never|\d{4}-\d{2}-\d{2})$", text, re.M):
        return "no Board document line with its owner and Last verified"
    head = [l for l in lines[1:] if l.strip()][:2]
    if len(head) < 2 or head[0].startswith(("Board document", "How verified", "#")) or not head[1].startswith("Board document"):
        return "no summary line between the title and the Board document line"
    if "How verified: " not in text:
        return "no How verified line"
    heads = re.findall(r"^## (.+)$", text, re.M)
    if heads != UX_MAP_HEADINGS:
        return f"headings {heads} ≠ {UX_MAP_HEADINGS}"
    sec = lambda h: text.split(f"## {h}\n", 1)[-1].split("\n## ", 1)[0]
    rows = lambda h: [l for l in sec(h).splitlines() if l.startswith("| ") and not l.startswith(("| Place |", "| From |"))]
    places = {r.split("|")[1].strip() for r in rows("Places")}
    for route, place in (routes or {}).items():
        if place not in places:
            return f"no place for route {route} ({place})"
    forms = re.findall(r"^Forms: (.+)$", sec("Places"), re.M)
    for entry in (e.strip() for line in forms for e in line.split(" · ")):
        place, _, kinds = entry.partition(": ")
        if place not in places or len([k for k in kinds.split(",") if k.strip()]) < 2:
            return f"Forms names {place!r}, not a place with two forms or more"
    for line in re.findall(r"^Devices: (.+)$", sec("Places"), re.M):
        if len([d for d in line.split(",") if d.strip()]) < 2:
            return "Devices names fewer than two devices"
    if not rows("Not connected"):
        return "Not connected has no row"
    nc = sec("Not connected")
    if not nc.strip().startswith(UX_NOT_CONNECTED_OPENING):
        return "Not connected does not open with what a path is"
    if UX_NOT_CONNECTED_HEAD not in nc:
        return "Not connected has no Decision column"
    if "not reviewed" in text and "Last verified never" not in text:
        return "a draft called verified"
    if not sec("Could not read").strip():
        return "Could not read is empty"
    return ""


def check_ux_map():
    sprint = PLUGINS / "bandit-dev" / "skills" / "sprint"
    ux = (sprint / "references" / "ux.md").read_text(encoding="utf-8")
    flat = " ".join(ux.split())
    bad = []
    shape = ux.split("```markdown", 1)[-1].split("```", 1)[0]
    if re.findall(r"^## (.+)$", shape, re.M) != UX_MAP_HEADINGS:
        bad.append("ux.md → The map: the body's headings are not the six in order")
    for want in ("a note of kind `reference`, status `active`, linked to no card, tagged `board-doc`",
                 "tagged `board-doc` and `role/experience-map`", "A draft is never called verified", "**Could not read**",
                 "Last verified` stays `never` on a draft", "the built-in Explore agent", "never refuses",
                 "A board document from its first draft", "never left in the Inbox", "**Its column** is the project's call",
                 "{the note's summary: one line, what the map holds}", "each place is named \"{Module} › {Place}\"",
                 "names its places plainly", UX_NOT_CONNECTED_OPENING, UX_NOT_CONNECTED_HEAD,
                 "lands on {the record it opens}", "A first draft is one write of the whole note",
                 "An update writes each changed section on its own (`notes_update_section`",
                 "**A map in an earlier shape**", "nothing here fails on it", "**Forms and devices.**",
                 "no `Forms:` or `Devices:` line) is read as it is", "nothing is asked that it cannot answer",
                 "The `Forms:` and `Devices:` lines from what step 3 found", "In the first group, the `Devices:` line too"):
        if want not in flat:
            bad.append(f"ux.md lacks {want!r}")
    if not re.search(r"^Forms: \{.+\}$", shape, re.M) or not re.search(r"^Devices: \{.+\}$", shape, re.M):
        bad.append("ux.md → The map: the body has no Forms: and Devices: lines under Places")
    skill = (sprint / "SKILL.md").read_text(encoding="utf-8")
    if "| `ux-map` |" not in skill or "`references/ux.md`" not in skill:
        bad.append("SKILL.md router lacks ux-map → references/ux.md")
    fx = ROOT / "tests" / "fixture-ux"
    routes = re.findall(r'^\s+"(/[^"]*)":', (fx / "app" / "routes.py").read_text(encoding="utf-8"), re.M)
    if sorted(routes) != sorted(UX_FIXTURE_PLACES):
        bad.append(f"fixture routes {routes} ≠ the checker's place list")
    good = (fx / "expected-map.md").read_text(encoding="utf-8")
    if why := ux_map_bad(good, UX_FIXTURE_PLACES):
        bad.append(f"expected-map.md: {why}")
    if "menu_service.py" not in good.split("## Could not read", 1)[-1]:
        bad.append("expected-map.md does not name the menu it could not read")
    nc_rows = good.split("## Not connected", 1)[-1].split("\n## ", 1)[0]
    if not re.search(r"^\| Journal entry \| Seeds \|[^\n]*one way only: Seeds → Journal entry missing", nc_rows, re.M):
        bad.append("expected-map.md lacks the one-way pair with its missing direction (Journal entry → Seeds)")
    if not re.search(r"^\| Home \| Journal entry \|[^\n]*only the bar", nc_rows, re.M):
        bad.append("expected-map.md does not list the pair reached only through the bar (Home, Journal entry)")
    if not re.search(r"^\| Home \| Swap \| [^|]*lands on the newest swap", good, re.M):
        bad.append("expected-map.md's Connections lack the link that lands on the newest swap")
    if re.search(r"^\| Journal entry \| Seeds \|[^\n]*\| (fix|leave)[^|]*\|$", nc_rows, re.M):
        bad.append("expected-map.md is a draft with a Decision filled")
    notes = PLUGINS / "bandit" / "skills" / "notes" / "references"
    if "except the experience map" not in " ".join((notes / "storage-app.md").read_text(encoding="utf-8").split()):
        bad.append("notes storage-app.md → Write does not name the map as the Inbox exception")
    if "the experience map (`role/experience-map`)" not in (notes / "other-skills.md").read_text(encoding="utf-8"):
        bad.append("notes other-skills.md → Who writes what has no row for the map")
    broken = (("a route with no place", good.replace("| Settings | Name", "| Preferences | Name")),
              ("no Not connected row", re.sub(r"\| (Journal entry|Home) \| (Seeds|Journal entry) \|[^\n]*\n", "", good)),
              ("a draft called verified", good.replace("Last verified never", "Last verified 2026-11-30")),
              ("a section missing", good.replace("## Principles\n- none written yet\n\n", "")),
              ("an empty Could not read", re.sub(r"(## Could not read\n)[^#]*", r"\1\n", good)),
              ("no summary line", re.sub(r"(# garden-experience-map\n\n)[^\n]*\n", r"\1", good)),
              ("no Decision column", good.replace(UX_NOT_CONNECTED_HEAD, "| Place | Place | Why they belong together |")),
              ("no opening sentence", good.replace(UX_NOT_CONNECTED_OPENING, "")),
              ("Forms naming a place the map lacks", good.replace("\n## Connections", "\nForms: Greenhouse: its page, its panel\n\n## Connections", 1)),
              ("Devices with one device", good.replace("\n## Connections", "\nDevices: a phone with touch\n\n## Connections", 1)))
    for label, text in broken:
        if not ux_map_bad(text, UX_FIXTURE_PLACES):
            bad.append(f"the map check passes {label}")
    with_forms = good.replace("\n## Connections", "\nForms: Swap: its page, the row opened in Seeds' list\n"
                              "Devices: a phone with touch, a desktop with a mouse\n\n## Connections", 1)
    if why := ux_map_bad(with_forms, UX_FIXTURE_PLACES):
        bad.append(f"a map with Forms and Devices lines fails: {why}")
    report("UX3", not bad, "; ".join(bad) or f"experience map: one shape in ux.md (summary line, modules, what a path "
           f"is, Decision column, Forms and Devices lines), a board document filed from its first draft, never verified as a draft; the fixture "
           f"map has a place per route, a one-way pair, a pair reached only by the bar, a link landing on the newest "
           f"swap and the menu it could not read; {len(broken)} broken copies fail")


# ── UX4 · the batch UX review: an agent with no way to the plan or the code, its command, plan step 2's call, the map's decisions, the closed sprint's check and the review log (BM-45, BM-46) ─
UX_REVIEWER_DENY = ("Read", "Glob", "Grep", "Bash", "Monitor", "Edit", "Write", "NotebookEdit", "Agent", "Skill",
                    "WebFetch", "WebSearch", "ListMcpResourcesTool", "ReadMcpResourceTool", "ReadMcpResourceDirTool", "mcp__*")


def check_ux_review():
    dev = PLUGINS / "bandit-dev"
    agent = (dev / "agents" / "ux-reviewer.md").read_text(encoding="utf-8")
    front = agent.split("---", 2)[1]
    bad = []
    if re.search(r"^tools:", front, re.M):
        bad.append("ux-reviewer has a tools list (it inherits nothing it may read only through disallowedTools)")
    deny = re.search(r"^disallowedTools: (.+)$", front, re.M)
    missing = [d for d in UX_REVIEWER_DENY if not deny or d not in [x.strip() for x in deny.group(1).split(",")]]
    if missing:
        bad.append(f"ux-reviewer's disallowedTools lacks {missing}")
    flat = " ".join(agent.split())
    for want in ("you have no tool, and you never see a technical plan or the code", "| **No path** |",
                 "| **Long path** |", "| **Unlike its twin** |", "| **Unknown place** |", "**major**", "UX owed:",
                 "Refuse, block or hold anything", "| **Wrong landing** |", "the navigation (a rail, a header, a navbar, "
                 "a menu) is not a path", "is a fact the user chose: never a finding", "`known: {card id}`",
                 "| Recommended change | Known |", "A map in an earlier shape (no Decision column, no module names) is read as it is",
                 "with no `Back returns to` part", "with no `holds for` part", "These two are owed lines, never findings"):
        if want not in flat:
            bad.append(f"ux-reviewer.md lacks {want!r}")
    owed = " ".join((dev / "skills" / "sprint" / "references" / "ux.md").read_text(encoding="utf-8")
                                   .split("## Owed lines", 1)[-1].split())
    for want in ("`UX owed: the map is older than sprint {name}, closed {date} · /bandit-dev:sprint ux-map`",
                 "the newer of its `Last verified` date and the newest date in its Change log",
                 "the sprint's `updatedAt` is read as the day it closed", "with or without the UX gates: it never refuses",
                 "`UX owed: where Back returns on {card}'s journey from {place} · /bandit:tasks spec`",
                 "`UX owed: the forms or devices of {card}'s journey from {place} · /bandit:tasks spec`"):
        if want not in owed:
            bad.append(f"ux.md → Owed lines lacks {want!r}")
    s = dev / "skills" / "sprint"
    ux = " ".join((s / "references" / "ux.md").read_text(encoding="utf-8").split())
    rv = ux.split("## `ux-review`", 1)[-1].split("## Owed lines", 1)[0]
    for want in ("closed and cancelled ones included", "Outcome, Scope in, Scope out and Journeys",
                 "Never the Technical plan, the plan note, the brief", "It never refuses", "`No map`",
                 "this command (never the reviewer, which stays without tools) checks each major and minor finding",
                 "read-only through the search agent", "`open` or `already so: {where", "the open findings first",
                 "note tagged `role/ux-review-log`, kind `log`", "Every review, on its own or in plan step 2",
                 "written as its own note on the user's word only",
                 "- #{n} · {severity} · {kind} · {cards} · {the finding in one line} · {decision}",
                 "`kept: {card id}`", "`answered in the plan`", "`declined: {the user's reason}`", "`not decided`",
                 "a row the user answered never reads `not decided`"):
        if want not in rv:
            bad.append(f"ux.md → ux-review lacks {want!r}")
    step2 = " ".join((s / "references" / "plan.md").read_text(encoding="utf-8")
                     .split("## 2 · Spec completeness check", 1)[-1].split("\n## ", 1)[0].split())
    for want in ("**UX review, with a `ux:` line in the Project Context.**", "Each finding becomes a fix row",
                 "its entry in the review log, step 7",
                 "It never stops the step", "Without a `ux:` line nothing here runs",
                 "The review log entry is written once the step's rows are answered, one line per finding"):
        if want not in step2:
            bad.append(f"plan.md step 2 lacks {want!r}")
    if "| `ux-review` |" not in (s / "SKILL.md").read_text(encoding="utf-8"):
        bad.append("SKILL.md router lacks ux-review")
    batch = (ROOT / "tests" / "fixture-ux" / "batch-swap-papers.md").read_text(encoding="utf-8")
    keep = batch.split("### GD-11", 1)[-1].split("### GD-12", 1)[0]
    follow = batch.split("### GD-12", 1)[-1].split("### GD-13", 1)[0]
    told = [w for w in ("swap's page", "swap page", "Seeds", "link") if w.lower() in keep.lower()]
    told += [w for w in ("Journal", "papers", "agreement", "link") if w.lower() in follow.lower()]
    if told:
        bad.append(f"the swap-papers batch names its own gap ({told}): the review must find it unaided")
    if re.search(r"^\| (Swap|Journal entry) \| (Swap|Journal entry) \|", (ROOT / "tests" / "fixture-ux" / "expected-map.md")
                 .read_text(encoding="utf-8"), re.M):
        bad.append("the fixture map already connects Swap and Journal entry")
    fx = ROOT / "tests" / "fixture-ux"
    if "{the whole of reviewed-map.md}" not in batch:
        bad.append("the batch is not given the reviewed map (its decisions)")
    if "waiting swap" not in follow or "### GD-13" not in batch or "latest" not in batch.split("### GD-13", 1)[-1]:
        bad.append("the batch lacks the waiting-swap journey (Wrong landing) or the card on the latest entry (known fix pair)")
    rv_map = (fx / "reviewed-map.md").read_text(encoding="utf-8")
    for row in (r"^\| Home \| Journal entry \|[^\n]*\| fix → GD-9 \|$", r"^\| Journal entry \| Seeds \|[^\n]*\| leave \|$",
                r"^\| Home \| Swap \| [^|]*lands on the newest swap"):
        if not re.search(row, rv_map, re.M):
            bad.append(f"reviewed-map.md lacks the row {row!r}")
    closed = (fx / "closed-sprint-review.md").read_text(encoding="utf-8")
    seeds = (fx / "app" / "pages" / "seeds.html").read_text(encoding="utf-8")
    swap = (fx / "app" / "pages" / "swap.html").read_text(encoding="utf-8")
    if not re.search(r"^\| 2 \| already so: `app/pages/seeds\.html`", closed, re.M) or "{{ swap.status }}" not in seeds:
        bad.append("the closed sprint's finding 2 is not already so in app/pages/seeds.html")
    if not re.search(r"^\| 1 \| open \|$", closed, re.M) or "/journal" in swap:
        bad.append("the closed sprint's finding 1 is not open, or the swap page already reaches the journal")
    log = (fx / "expected-review-log.md").read_text(encoding="utf-8")
    if not (log.startswith("# garden-ux-review-log\n") and "\n## Reviews\n" in log
            and re.search(r"^### \d{4}-\d{2}-\d{2} · garden-s3\n- Findings: 1 major, 1 minor, 0 note; 1 already so\n- Kept: 1\n- Cards: GD-14$", log, re.M)):
        bad.append("expected-review-log.md is not the log with garden-s3's entry")
    entry = log.split("### ", 2)[-1] if "### " in log else ""
    finding_lines = re.findall(r"^- #(\d+) · (major|minor|note) · [^·]+ · [^·]+ · [^·]+ · (.+)$", entry, re.M)
    decided = re.compile(r"^(kept: \S+|answered in the plan|declined: .+|known: \S+|already so: .+|not decided)$")
    if [n for n, _, _ in finding_lines] != ["1", "2"] or not all(decided.match(d) for _, _, d in finding_lines) \
            or "kept: GD-14" not in entry:
        bad.append("expected-review-log.md's garden-s3 entry lacks one line per finding with its decision (#1 kept: GD-14, #2 already so)")
    report("UX4", not bad, "; ".join(bad) or "UX review: the agent has no tools list and denies every reading, running "
           "and board tool; it gets the map and Outcome, Scope and Journeys only, from ux-review and plan step 2, closed "
           "sprints too; never refuses; the swap-papers batch keeps its gap unnamed; No path means that same record, "
           "Wrong landing, leave is a fact and fix is known; the command checks a closed sprint's findings (one already "
           "so in seeds.html) and every review adds its entry to the review log, one line per finding with its decision; "
           "a journey missing its Back or its form is an owed line")


# ── UX5 · the map's review session: steps in ux.md; the fixture review ends verified on the user's word (BM-46) ─
UX_SESSION_WANTS = ("## The review session", "1. **Groups.** A product with modules: one module per turn. Otherwise groups of about twelve places",
                    "2. **One group per turn, three things only, then stop:**", "lands on another record than the one named",
                    "`fix`, `leave` or `wrong`", "re-read in the repository (read-only, through the search agent) anything the user called wrong, before changing it",
                    "no card is made", "4. **After the last group:** show the whole fix list once",
                    "`fix → {card id}`", "5. **Principles last.**", "propose none", "6. **Verified on the user's word only.**",
                    "one question block at the end")


def check_ux_gates():
    """UX6 · the UX gates (BM-54): two refusals only with uxgates: on, in spec and in plan step 2 and 10; SP17 on fixtures."""
    bad = []
    flat = lambda p: " ".join(p.read_text(encoding="utf-8").split())
    wf = flat(PLUGINS / "bandit" / "skills" / "tasks" / "references" / "dev-workflow.md")
    rule = wf.split("### Journeys", 1)[-1].split("### Design step", 1)[0]
    for want in ("7. **With the UX gates** (a `uxgates: on` line after the `ux:` line", "A **screen card** is one whose Spec's Source block has a `Design:` line",
                 "write `stage/spec` only when its Journeys section holds at least one journey and each journey has its Acceptance line",
                 "`No journey: {reason}` does not count on a screen card",
                 "`Not staged: {card} changes a screen and has no Journeys (the UX gates are on). Write them with /bandit:tasks spec {card}.`",
                 "Every other card keeps step 6", "6. **It never refuses** without the UX gates"):
        if want not in rule:
            bad.append(f"dev-workflow.md → Journeys lacks {want!r}")
    sprint = PLUGINS / "bandit-dev" / "skills" / "sprint"
    plan = flat(sprint / "references" / "plan.md")
    step2 = plan.split("## 2 · Spec completeness check", 1)[-1].split("## 3 ·", 1)[0]
    for want in ("**With the UX gates** (`uxgates: on` after the `ux:` line", "changes a screen and has no Journeys (the UX gates are on): write them (/bandit:tasks spec {card}) or take the card out of the batch",
                 "`UX review: {YYYY-MM-DD} · UX review log, entry \"{the entry's heading}\"`",
                 "`UX review: skipped on the user's word, {YYYY-MM-DD}`", "Step 10 waits for one of the two lines", "(SP17)"):
        if want not in step2:
            bad.append(f"plan.md step 2 lacks {want!r}")
    if "the summary is not put to the user before the plan carries its `UX review:` line" not in plan.split("## 10 ·", 1)[-1].split("## 11 ·", 1)[0]:
        bad.append("plan.md step 10 does not wait for the UX review line")
    if "`UX gates: on` when the Project Context has a `uxgates: on` line" not in plan.split("## 1 ·", 1)[-1].split("## 2 ·", 1)[0]:
        bad.append("plan.md step 1 does not write UX gates: on in the ledger")
    if "`UX gates: on` written at step 1" not in flat(sprint / "references" / "templates.md"):
        bad.append("templates.md → Ledger lacks the UX gates line")
    ux = flat(sprint / "references" / "ux.md")
    if "never about the map" not in ux.split("## Owed lines", 1)[-1]:
        bad.append("ux.md → Owed lines does not say the gates never refuse about the map")
    script = sprint / "scripts" / "check_sprint.py"
    got = {c: run_script(script, "--notes", notes_fixture(c)) for c in ("Good", "UxGatesGood", "UxGatesSkip", "UxGatesBad")}
    if not (got["Good"][0] == 0 and got["UxGatesGood"][0] == 0 and got["UxGatesSkip"][0] == 0 and got["UxGatesBad"][0] == 1
            and got["UxGatesBad"][1].count("\n- ") == 1 and "SP17" in got["UxGatesBad"][1] and "SP13-SP17" in got["Good"][1]):
        bad.append("SP17 fixtures: " + "; ".join(f"{c} → {r[0]} {r[1][-120:]!r}" for c, r in got.items()))
    report("UX6", not bad, "; ".join(bad) or "UX gates: with uxgates on, a screen card gets stage/spec only with its Journeys "
           "(the refusal quoted), plan step 2 stops on one and waits for the UX review or the user's skip, step 10 waits for "
           "the plan's UX review line, step 1 writes UX gates: on; SP17 passes a ledger without the line, the review line and "
           "the skip line, and refuses a plan with neither")


def check_plan_existing_sprint():
    """PS1 · plan {sprint} plans an existing sprint in Planning (BM-T29): no second sprint, its order links and date kept."""
    s = PLUGINS / "bandit-dev" / "skills" / "sprint"
    flat = lambda p: " ".join(p.read_text(encoding="utf-8").split())
    plan, skill = flat(s / "references" / "plan.md"), flat(s / "SKILL.md")
    step1 = plan.split("## 1 · Select and freeze the batch", 1)[-1].split("## 2 ·", 1)[0]
    bad = [f"plan.md step 1 lacks {w!r}" for w in (
        "**A sprint named** (`plan {sprint}`: an input that is not a list of card ids)", "It must be in Planning",
        "Its open cards are the batch", "no card is added or removed in step 1",
        "3. **A sprint named:** create nothing. Set its papers link, `manage_sprints { action: \"update\", sprintId, papersUrl }`",
        "**A sprint named** keeps the order links it already has", "the link above is added only when the sprint has none with another sprint",
        "a sprint named: its own order links, unchanged, and its papers link set") if w not in step1]
    if "**A sprint named** that already has an expected date keeps it as the sprint date" not in plan.split("## 10 ·", 1)[-1].split("## 11 ·", 1)[0]:
        bad.append("plan.md step 10 does not keep a named sprint's expected date")
    if "and **joins the sprint** (`manage_sprints { action: \"add_cards\" }`)" not in plan:
        bad.append("plan.md step 4 no longer puts a split card in the sprint")
    if "or a sprint's name (one that exists in Planning on the home board, with its cards)" not in skill:
        bad.append("SKILL.md router: plan does not take a sprint's name")
    report("PS1", not bad, "; ".join(bad) or "plan {sprint}: an existing sprint in Planning planned with all its cards, no "
           "sprint created, its papers link set, its order links and expected date kept, split cards joining it")


def check_ux_session():
    ux = " ".join((PLUGINS / "bandit-dev" / "skills" / "sprint" / "references" / "ux.md").read_text(encoding="utf-8").split())
    bad = [f"ux.md lacks {w!r}" for w in UX_SESSION_WANTS if w not in ux]
    fx = ROOT / "tests" / "fixture-ux"
    done = (fx / "reviewed-map.md").read_text(encoding="utf-8")
    if why := ux_map_bad(done, UX_FIXTURE_PLACES):
        bad.append(f"reviewed-map.md: {why}")
    if not re.search(r"Last verified \d{4}-\d{2}-\d{2}$", done, re.M) or "reviewed with the user on" not in done:
        bad.append("reviewed-map.md is not verified with the user")
    nc = done.split("## Not connected", 1)[-1].split("\n## ", 1)[0]
    decisions = re.findall(r"^\|[^\n]*\| ([^|]*) \|$", nc, re.M)[1:]
    if sorted(d.split(" ")[0] for d in decisions) != ["fix", "leave"] or not re.search(r"fix → [A-Z]+-\d+", nc):
        bad.append(f"reviewed-map.md's Decision column is not one fix → card and one leave: {decisions}")
    if "none written yet" in done:
        bad.append("reviewed-map.md has no principle from the review")
    script = (fx / "review-session.md").read_text(encoding="utf-8")
    if "`the map is right`" not in script.split("## Verified", 1)[-1] or "Last verified never` still stands" not in script:
        bad.append("review-session.md does not end on the user's word")
    report("UX5", not bad, "; ".join(bad) or "map review session: numbered steps in ux.md (groups, three things per group, "
           "fix/leave/wrong, wrong re-read first, fix list once at the end, principles last, verified on the user's word); "
           "the fixture review ends with its Decision column filled and verified")


# ── SP11 · a done wave has its section, Flow and Tokens blocks in the wave report ─
def check_sp11():
    script = PLUGINS / "bandit-dev" / "skills" / "sprint" / "scripts" / "check_sprint.py"
    good = run_script(script, "--notes", notes_fixture("Record"))
    bad = run_script(script, "--notes", notes_fixture("WaveBad"))
    ok = (good[0] == 0 and "passes the sprint rules" in good[1] and bad[0] == 1 and bad[1].count("\n- ") == 1
          and "SP11" in bad[1] and "Tokens" in bad[1])
    report("SP11", ok, "check_sprint passes a done wave with its report section and refuses one without its Tokens block"
           if ok else f"SP11: Record → {good[0]} {good[1][-120:]!r}; WaveBad → {bad[0]} {bad[1][-160:]!r}")


# ── DH1 · a screen card's UI check compares the build with its design handover, once ─
def check_design_handover():
    s = PLUGINS / "bandit-dev" / "skills" / "sprint" / "references"
    prompt = (s / "templates.md").read_text(encoding="utf-8").split("## Execution prompt", 1)[-1].split("\n## ", 1)[0]
    flat = " ".join(prompt.split())
    bad = [w for w in ("names the design handover", "one comparison inside the same UI-check launch",
                       "matches the design handover", "no `Design:` line gets no comparison") if w not in flat]
    if "design handover" not in (s / "run.md").read_text(encoding="utf-8"):
        bad.append("run.md's UI-check brief")
    if "matches the design handover" not in (s / "plan.md").read_text(encoding="utf-8"):
        bad.append("plan.md step 7's Verification row")
    report("DH1", not bad, "design comparison: the execution prompt, run's brief and the plan's Verification row "
           "name the design handover" if not bad else f"design comparison missing: {bad} (BB-317)")


# ── GO1 · each card goes through its gates once: review, one UI check, one full check, merge ─
GATE_ORDER = ("Per card, in this order: code review and every fix first; then one browser check (when UI changed); "
              "then one full check, last, after the card's notes and status are committed, only when `code_changed.py` says "
              "\"full check: needed\"; then merge. "
              "A browser check never starts while code review is still open.")
TRUNK_DONE = ('After the merge, the trunk runs no full check of its own: `code_changed.py --since {the commit the card\'s full check '
              'passed on}` decides, and "full check: not needed" is the trunk\'s check. The whole suite runs once per card.')


def check_gate_order():
    s = PLUGINS / "bandit-dev" / "skills" / "sprint" / "references"
    prompt = " ".join((s / "templates.md").read_text(encoding="utf-8")
                      .split("## Execution prompt", 1)[-1].split("\n## ", 1)[0].split())
    run = " ".join((s / "run.md").read_text(encoding="utf-8")
                   .split("## Gates the wave agent cannot run", 1)[-1].split("\n## ", 1)[0].split())
    push = " ".join((s / "execute.md").read_text(encoding="utf-8").split("## Pushing", 1)[-1].split("\n## ", 1)[0].split())
    bad = [w for w, ok in (("execution prompt: the gate order word for word", GATE_ORDER in prompt),
                           ("execution prompt: the trunk runs no full check of its own", TRUNK_DONE in prompt),
                           ("execute.md Pushing: code_changed decides, verify only on needed", '"full check: not needed" is the green run' in push
                            and "already passed" not in push and "already passed" not in prompt),
                           ("run.md fallback: UI check only once review is closed", "Only once review is closed" in run),
                           ("run.md fallback: verify once, last", "runs `verify` (`bandit.yaml`) once, last" in run)) if not ok]
    report("GO1", not bad, "; ".join(bad) + " (BB-373)" if bad else
           "gate order: review and fixes, one UI check, one full check last, then merge; after the merge and before the push "
           "code_changed.py decides, so the whole suite runs once per card")


# ── FC1 · a full check runs only when code changed: docs, notes and comments need none (BB-452) ─
def check_code_changed():
    import tempfile
    s = PLUGINS / "bandit-dev" / "skills" / "sprint"
    script = s / "scripts" / "code_changed.py"
    bad = []
    homes = {"templates.md": "A change of only docs, notes or comments runs no full check",
             "debug.md": "only when `python3 ${CLAUDE_SKILL_DIR}/scripts/code_changed.py` says \"full check: needed\"",
             "release.md": "A step that runs the recipe's `verify` runs only when",
             "run.md": "one full check (only when `code_changed.py` says needed)",
             "execute.md": "\"full check: not needed\" is the green run"}
    bad += [f"{n}: missing \"{w}\"" for n, w in homes.items()
            if w not in " ".join((s / "references" / n).read_text(encoding="utf-8").split())]
    with tempfile.TemporaryDirectory() as d:
        repo = Path(d)
        git = lambda *a: subprocess.run(["git", "-C", str(repo), "-c", "user.email=t@t", "-c", "user.name=t", *a],  # noqa: E731
                                        capture_output=True, text=True, check=True, env=clean_env())
        (repo / "src").mkdir()
        (repo / "docs").mkdir()
        (repo / "bandit.yaml").write_text("branches:\n  trunk: development\nstop:\n  paths: [src]\n  close: x\n")
        (repo / "src" / "a.ts").write_text("export function a() {\n  return 1;\n}\n")
        (repo / "src" / "b.py").write_text("x = 1\n")
        (repo / "src" / "notes.md").write_text("# shipped with the app\n")
        (repo / "docs" / "x.md").write_text("# doc\n")
        git("init", "-q", "-b", "development")
        git("add", "-A")
        git("commit", "-qm", "start")
        git("checkout", "-qb", "feature/x")

        def case(label, want, *args):
            r = subprocess.run([sys.executable, "-B", str(script), *args], capture_output=True, text=True,
                               env=clean_env(CLAUDE_PROJECT_DIR=str(repo)))
            if r.returncode != 0 or not r.stdout.startswith(want):
                bad.append(f"{label} → {r.returncode} {(r.stdout + r.stderr).strip()[:100]!r}")

        (repo / "docs" / "x.md").write_text("# doc\nOne number fixed.\n")
        git("commit", "-qam", "docs")
        case("docs-only commit", "full check: not needed")
        (repo / "src" / "a.ts").write_text("// why\nexport function a() {\n  /* still 1 */\n  return 1;\n}\n")
        (repo / "src" / "b.py").write_text("# about x\nx = 1\n")
        git("commit", "-qam", "comments")
        case("comment-only commit", "full check: not needed")
        (repo / "src" / "notes.md").write_text("# shipped with the app\nchanged\n")
        case("a doc inside the implementation paths", "full check: needed")
        git("checkout", "-q", "src/notes.md")
        (repo / "src" / "a.ts").write_text("// why\nexport function a() {\n  /* still 1 */\n  return 2;\n}\n")
        case("one line of code, uncommitted", "full check: needed")
        git("commit", "-qam", "code")
        case("--since the code commit", "full check: not needed", "--since", "HEAD")
        case("an unknown base", "full check: needed", "--since", "no-such-ref")
    report("FC1", not bad, "; ".join(bad) or "full check only on code: debug, release, run and execute and the gate order "
           "say so; code_changed.py on a scratch repo (docs-only and comment-only say not needed; a doc inside the "
           "implementation paths, a code line and an unknown base say needed)")




# ── SP13 · a sprint committed after 2026-11-08 gives every batch card its build-step count in step 9 (fixtures) ─
def check_sp13():
    script = PLUGINS / "bandit-dev" / "skills" / "sprint" / "scripts" / "check_sprint.py"
    good = run_script(script, "--notes", notes_fixture("StepsGood"))
    bad = run_script(script, "--notes", notes_fixture("StepsBad"))
    earlier = run_script(script, "--notes", notes_fixture("Record"))   # committed before the cut-off: exempt
    plan = (PLUGINS / "bandit-dev" / "skills" / "sprint" / "references" / "plan.md").read_text(encoding="utf-8")
    plan = " ".join(plan.split())
    words = [w for w in ("write its **build steps** from its plan section as ordered sub-tasks",
                         "A card with no build sub-tasks fails readiness", "`{card id}: {n} steps`") if w not in plan]
    ok = (good[0] == 0 and "passes the sprint rules" in good[1] and bad[0] == 1 and bad[1].count("\n- ") == 1 and "SP13" in bad[1]
          and "GA-2" in bad[1] and earlier[0] == 0 and not words)
    report("SP13", ok, "check_sprint passes a sprint whose step 9 counts every batch card's build steps, refuses one with a "
           "card at 0 steps, leaves earlier sprints alone; plan.md steps 7 and 9 name the sub-tasks and the count"
           if ok else f"SP13: StepsGood → {good[0]} {good[1][-120:]!r}; StepsBad → {bad[0]} {bad[1][-160:]!r}; "
           f"Record → {earlier[0]}; plan.md lost {words} (BB-374)")


# ── WO1 · a card waits for its own blockers, not for the wave before it; the cap counts the sprint's cards ─
OLD_ORDER = re.compile(r"refused\s+while\s+wave\s+N-1|strictly\s+in\s+sequence|Waves\s+run\s+in\s+order|Last\s+wave\s+only"
                       r"|move\s+the\s+next\s+wave['’]s\s+cards|list_tasks\(\{\s*executionState:\s*'next'", re.I)


def old_order_hits(text):
    return [m.group(0) for m in OLD_ORDER.finditer(" ".join(text.split()))]


# ── SP14 · a sprint leaves no repository change for the close or after the release (BB-450) ─
def check_sp14():
    s = PLUGINS / "bandit-dev" / "skills" / "sprint"
    script = s / "scripts" / "check_sprint.py"
    good = run_script(script, "--notes", notes_fixture("StepsGood"))
    bad = run_script(script, "--notes", notes_fixture("OwedBad"))
    text = {n: " ".join((s / "references" / n).read_text(encoding="utf-8").split())
            for n in ("templates.md", "release.md", "close.md")}
    words = [f"{n}: {w}" for n, w in (
        ("templates.md", "a change to the repository is never left for the close, the release or after the sprint"),
        ("release.md", "**Nothing owed to the repository.** `check_sprint.py` is green (SP14"),
        ("close.md", "**Close makes no commit.**"),
        ("close.md", "`git rev-list --count origin/{branches.deploy}..origin/{branches.trunk}`"),
        ("close.md", "- Commit to the repository:")) if w not in text[n]]
    closed = run_script(script, "--notes", notes_fixture("ClosedPlanLinked"))   # the same item, in a closed sprint's plan
    ok = (good[0] == 0 and bad[0] == 1 and bad[1].count("\n- ") == 1 and "SP14" in bad[1] and "trigger: sprint close" in bad[1]
          and closed[0] == 0 and not words)
    report("SP14", ok, "check_sprint refuses a plan that leaves a repository change for the close and passes one whose items "
           "run in debug, and leaves a closed sprint's plan alone; release refuses while the sprint owes the repository; "
           "close makes no commit"
           if ok else f"SP14: StepsGood → {good[0]} {good[1][-120:]!r}; OwedBad → {bad[0]} {bad[1][-160:]!r}; "
           f"ClosedPlanLinked → {closed[0]} {closed[1][-160:]!r}; missing {words} (BB-450, BM-20)")


# ── SP16 · the plan is the build's instruction: Already there, Build steps with files, the Handover map (BM-41) ─
def check_sp16():
    s = PLUGINS / "bandit-dev" / "skills" / "sprint"
    script = s / "scripts" / "check_sprint.py"
    good = run_script(script, "--notes", notes_fixture("InstructionsGood"))
    bad = run_script(script, "--notes", notes_fixture("InstructionsBad"))
    old = run_script(script, "--notes", notes_fixture("StepsGood"))   # committed before the rule: left alone
    plan = " ".join((s / "references" / "plan.md").read_text(encoding="utf-8").split())
    execute = " ".join((s / "references" / "execute.md").read_text(encoding="utf-8").split())
    reviewer = " ".join((PLUGINS / "bandit-dev" / "agents" / "plan-reviewer.md").read_text(encoding="utf-8").split())
    words = [w for w, ok in (
        ("plan.md step 7: the three blocks written by planning", all(x in plan for x in (
            "`### Already there`", "`### Handover map`", "`### Build steps`", "never handed to the build to work out"))),
        ("execute.md: the build makes no change no step names", "A change no step names is not made" in execute),
        ("plan-reviewer: the Instructions pass, major when missing", "**3 · Instructions.**" in reviewer
         and "is **major**" in reviewer),
        ("plan-reviewer: on Opus at high effort", "model: opus" in reviewer and "effort: high" in reviewer)) if not ok]
    ok = (good[0] == 0 and old[0] == 0 and bad[0] == 1 and bad[1].count("SP16") == 3 and "Handover map" in bad[1]
          and "names no file" in bad[1] and "Already there" in bad[1] and not words)
    report("SP16", ok, "check_sprint refuses a plan whose card lacks Already there, a build step with its file, or a screen "
           "card's Handover map, and leaves plans committed before the rule alone; planning writes the three blocks, the "
           "build changes nothing no step names, and the plan reviewer on Opus checks them as major"
           if ok else f"SP16: InstructionsGood → {good[0]} {good[1][-120:]!r}; InstructionsBad → {bad[0]} {bad[1][-240:]!r}; "
           f"StepsGood → {old[0]}; missing {words} (BM-41)")


# ── SF1 · a sprint's papers are written into its sprint folder (BM-39) ─
def check_sprint_folder():
    s = PLUGINS / "bandit-dev" / "skills" / "sprint" / "references" / "templates.md"
    papers = " ".join(s.read_text(encoding="utf-8").split("## Papers", 1)[-1].split("\n## ", 1)[0].split())
    records = " ".join((PLUGINS / "bandit-dev" / "agents" / "wave-records.md").read_text(encoding="utf-8").split())
    storage = " ".join((PLUGINS / "bandit" / "skills" / "notes" / "references" / "storage-app.md").read_text(encoding="utf-8").split())
    bad = [w for w, ok in (
        ("templates.md → Papers: notes_create takes the sprint's id as sprintId", "takes the sprint record's id as `sprintId`" in papers),
        ("templates.md → Papers: a paper without it is put in with notes_set_fields", "`notes_set_fields { noteId, sprintId }`" in papers),
        ("templates.md → Papers: the old 'No folder.' is gone", "No folder." not in papers),
        ("wave-records: the handover report is created in the sprint's folder", "in the sprint's folder (`sprintId`" in records),
        ("bandit:notes storage-app: notes_create names sprintId and folderId", "with `sprintId` for a note that belongs to one of the board's sprints" in storage
         and "`folderId` for a private note" in storage)) if not ok]
    report("SF1", not bad, "; ".join(bad) + " (BM-39)" if bad else
           "a sprint's papers are created in the sprint's folder (sprintId), one left outside is put in with notes_set_fields; "
           "the records agent and bandit:notes create notes in their place")


# ── SP15 · a closed sprint keeps no paper and no WBS note unarchived (BB-437, BB-601) ─
def check_sp15():
    s = PLUGINS / "bandit-dev" / "skills" / "sprint"
    script = s / "scripts" / "check_sprint.py"
    left = run_script(script, "--notes", notes_fixture("ClosedLeft"))
    wbs = run_script(script, "--notes", notes_fixture("ClosedArchived"))
    app = run_script(script, "--notes", notes_fixture("StepsGood"), "--closed", "spring")
    done = run_script(script, "--notes", notes_fixture("Record"), "--closed", "winter")   # closed, nothing of it left
    nofile = run_script(script, "--notes", notes_fixture("NoSuchCase"))
    linked = run_script(script, "--notes", notes_fixture("ClosedPlanLinked"))   # a plan linked to its done card: settled
    still = run_script(script, "--notes", notes_fixture("ClosedPlanOpen"))      # linked to an open card, and a done prompt
    close = " ".join((s / "references" / "close.md").read_text(encoding="utf-8").split())
    plan = " ".join((s / "references" / "plan.md").read_text(encoding="utf-8").split())
    words = [w for w in ("and so is the sprint's WBS note (tagged `role/sprint-wbs` and `sprint-{name}`",
                         "check_sprint.py --closed {name}", "on a notes file built after the archive",
                         "the sprint is not reported closed",
                         "A plan linked to a card stays at its card's state",
                         "other than a plan linked to a done card") if w not in close]
    words += [w for w in ("**Closed sprints left behind, first.**", "**Closed-sprint check**",
                          "\"Could not read the notes file\" is a failed check, never a pass") if w not in plan]
    ok = (left[0] == 1 and left[1].count("SP15") == 2 and "papers are not archived" in left[1]
          and wbs[0] == 1 and wbs[1].count("SP15") == 1 and "garden-sprint-spring-wbs" in wbs[1]
          and app[0] == 1 and app[1].count("SP15") == 1 and done[0] == 0
          and nofile[0] == 1 and "could not read the notes file" in nofile[1]
          and linked[0] == 0 and still[0] == 1 and still[1].count("\n- ") == 1
          and "garden-sprint-spring-handover-prompt, garden-sprint-spring-plan" in still[1] and not words)
    report("SP15", ok, "check_sprint refuses a closed sprint whose papers or WBS note are not archived (closed in the "
           "ledger, its ledger archived, or named by --closed), counts a done plan linked to a card as settled and no other "
           "paper, and says when it could not read the notes file; close "
           "checks the archive before saying closed, and planning archives closed sprints left behind before it starts"
           if ok else f"SP15: ClosedLeft → {left[0]} {left[1][-160:]!r}; ClosedArchived → {wbs[0]} {wbs[1][-120:]!r}; "
           f"--closed → {app[0]} {app[1][-120:]!r}; closed with nothing left → {done[0]} {done[1][-120:]!r}; "
           f"no notes file → {nofile[0]} {nofile[1][-120:]!r}; ClosedPlanLinked → {linked[0]} {linked[1][-120:]!r}; "
           f"ClosedPlanOpen → {still[0]} {still[1][-200:]!r}; missing {words} (BB-437, BB-494, BB-601, BM-20)")


# ── NF1 · the notes file is built the same way every time, and a sprint tag out of place is named (BM-20) ─
def check_notes_file_build():
    s = PLUGINS / "bandit-dev" / "skills" / "sprint"
    script = s / "scripts" / "check_sprint.py"
    untagged = run_script(script, "--notes", notes_fixture("PaperUntagged"))
    nosprint = run_script(script, "--notes", notes_fixture("TagNoSprint"))
    text = " ".join((s / "references" / "templates.md").read_text(encoding="utf-8").split())
    words = [w for w in ("**Every sprint, never only the one at hand:**",
                         "**Tags exactly as stored:**",
                         "never adds a sprint tag a note lacks",
                         "**In order:**",
                         "two builds of the same notes differ only in `built`") if w not in text]
    ok = (untagged[0] == 1 and untagged[1].count("\n- ") == 1 and "without the tag sprint-spring" in untagged[1]
          and "missing" not in untagged[1]
          and nosprint[0] == 1 and nosprint[1].count("\n- ") == 1 and "the tag sprint-none names no sprint" in nosprint[1]
          and not words)
    report("NF1", ok, "the notes file's build rule reads every sprint's papers whole, copies tags as stored and sorts what it "
           "writes; check_sprint names a paper without its sprint's tag, and a sprint tag no sprint has, in one line each"
           if ok else f"NF1: PaperUntagged → {untagged[0]} {untagged[1][-200:]!r}; TagNoSprint → {nosprint[0]} "
           f"{nosprint[1][-200:]!r}; templates.md missing {words} (BM-20)")


# ── SP1A · a sprint made in the app and still in Planning is not a tag that names no sprint (BM-50) ─
def check_planning_tags():
    s = PLUGINS / "bandit-dev" / "skills" / "sprint"
    script = s / "scripts" / "check_sprint.py"
    now = run_script(script, "--notes", notes_fixture("TagPlanning"))
    old = run_script(script, "--notes", notes_fixture("TagPlanningOld"))
    lines = [ln for ln in now[1].splitlines() if ln.startswith("- ")]
    planning = ("tasks-cards-views", "app-polish-1", "finance-design-review", "rebrand")
    text = " ".join((s / "references" / "templates.md").read_text(encoding="utf-8").split())
    words = [w for w in ('"sprints": [{"name", "status"}, …]', "`get_sprints { boardId }` of the home board gives `sprints`",
                         "a notice only when the chat wrote a sprint paper") if w not in text]
    ok = (now[0] == 1 and not any(f"sprint-{n} " in now[1] or f"sprint {n}:" in now[1] for n in planning)
          and "the tag sprint-nosuch names no sprint" in now[1]
          and sum("sprint summer: missing" in ln for ln in lines) == 3 and len(lines) == 4
          and old[0] == 1 and old[1].count("names no sprint") == 6 and not words)
    report("SP1A", ok, "check_sprint reads the board's sprints from the notes file: a sprint in Planning with its briefs tagged "
           "and no paper prints nothing, a tag the app has no sprint for still names no sprint, a sprint past Planning with "
           "no paper is named by its missing papers, and a file without the list gives today's lines"
           if ok else f"SP1A: TagPlanning → {now[0]} {now[1][-400:]!r}; TagPlanningOld → {old[0]} {old[1][-200:]!r}; "
           f"templates.md missing {words} (BM-50)")


# ── PJ1 · the helpers read a project from the project, never from one of its boards (BM-31) ─
def check_projects():
    def flat(rel):
        return " ".join((PLUGINS / rel).read_text(encoding="utf-8").split())
    want = {
        "bandit/skills/tasks/references/board.md": (
            "## Projects", "Asked about a project, answer from the project, never from one of its boards alone",
            "`list_tasks { projectId }`", "`get_task` → `project`", "kind `project`", "`notes_list { boardId: project id }`",
            "do not list mark links: read them here", "there is no project tool", "a project as the place for a card",
            "An app with no board of kind `project` in `get_context` has no projects"),
        "bandit/skills/tasks/references/scope.md": ("**Projects**", "A home board that is a project holds no cards"),
        "bandit/skills/tasks/references/triage.md": ("A project is never a destination",),
        "bandit/skills/tasks/references/load.md": ("A project is never loaded into",),
        "bandit/skills/tasks/references/errors.md": ("`PROJECT_HOLDS_NO_CARDS`", "`PROJECT_CARD_OUTSIDE`", "`NOT_IN_PROJECT`"),
        "bandit-dev/skills/sprint/references/plan.md": ("read each card's `project` too", "A sprint is linked to a project by hand",
                                                         "`CARD_IN_OTHER_PROJECT`"),
        "bandit-dev/skills/sprint/references/close.md": ("direction `mark_blocks`, waits until the user reaches it",),
    }
    missing = [f"{rel}: {w!r}" for rel, words in want.items() for w in words if w not in flat(rel)]
    report("PJ1", not missing, "the helpers read a project from get_context's project block, list_tasks by projectId, get_task's "
           "project and the project's marks, write through the existing tools, never file or load into a project, and the "
           "sprint helper names a batch's projects and a mark that blocks the close"
           if not missing else "PJ1 missing: " + "; ".join(missing))


# ── BD1 · board documents are a notes convention: names, tag, opening line, onboard and lint (BM-51) ─
def check_board_documents():
    def flat(rel):
        return " ".join((PLUGINS / rel).read_text(encoding="utf-8").split())
    n = "bandit/skills/notes/"
    want = {
        n + "references/conventions.md": ("**Board documents** are a board's living memory", "`{slug}-current-state`",
                                          "**An app project** (a board of kind `project` in `get_context`",
                                          "has one required board document, its hub", "so it has no current state note",
                                          "the tag `board-doc` and status `active`", "linked to no card",
                                          "`Board document · Owner: {who keeps it} · Last verified YYYY-MM-DD`",
                                          "`How verified:", "updated in the session the fact changes",
                                          "One tag is the conventions': `board-doc`"),
        n + "references/storage-app.md": ("one line per board document of the board", "**An app project's hub**",
                                          "never filed in a column", "a note is in the Inbox only while its status is `inbox`",
                                          "Its `## Docs` list has no current state line", "read from `get_context`, never from a name"),
        n + "references/commands.md": ("its two board documents", "| Board documents |", "more than 30 days old",
                                       "linked to a card (fix: unlink it", "one for the current state note",
                                       "An app project (a board of kind `project` in `get_context`) needs its hub only",
                                       "naming no column, and no current state row", "never filed), then read it back",
                                       "the hub row alone, with no column",
                                       "the Inbox is the notes with status `inbox`",
                                       "a missing current state note and a hub in no column are not breaches"),
        n + "references/onboarding.md": ("The hub note and the current state note",),
        "bandit/skills/project/references/onboard.md": ("home-reno-current-state",),
        "bandit/skills/project/references/output.md": ("**Both are board documents**",),
    }
    missing = [f"{rel}: {w!r}" for rel, words in want.items() for w in words if w not in flat(rel)]
    old = [rel for rel in (n + "references/commands.md",) if "| Hub note | A project board with no hub note" in flat(rel)]
    report("BD1", not missing and not old, "bandit:notes owns board documents: the hub and the current state on every board, "
           "tag board-doc, no card, the opening line, onboard proposes both, lint names a missing one, a linked one and one "
           "not verified for 30 days; an app project has its hub only, in no column, its Inbox read by status"
           if not missing and not old else "BD1 missing: " + "; ".join(missing) + (f"; old Hub note row in {old}" if old else ""))


def check_wave_order():
    s = PLUGINS / "bandit-dev" / "skills" / "sprint"
    files = [s / "SKILL.md", *sorted((s / "references").glob("*.md"))]
    files = [f for f in files if f.name not in ("gotchas.md",)]   # history lines quote the old wording
    hits = [f"{f.relative_to(ROOT)}: {h!r}" for f in files for h in old_order_hits(f.read_text(encoding="utf-8"))]
    cases = [("Wave N is refused while wave N-1 is not done", 1), ("Strictly\nin sequence.", 1), ("Waves run in order.", 1),
             ("**Last wave only:** when", 1), ("move the next wave's cards to `next`", 1),
             ("`list_tasks({ executionState: 'next' })`", 1),
             ("`list_tasks({ sprintId, executionState: 'next' })`: this sprint's cards only", 0),
             ("A wave waits for what it depends on, not for the wave before it.", 0)]
    bad_cases = [c for c, n in cases if len(old_order_hits(c)) != n]
    execute = " ".join((s / "references" / "execute.md").read_text(encoding="utf-8").split())
    run = " ".join((s / "references" / "run.md").read_text(encoding="utf-8").split())
    words = [w for w, src in (("A wave waits for what it depends on, not for the wave before it", execute),
                              ("`list_tasks({ sprintId, executionState: 'next' })`", execute),
                              ("counted over this sprint's own cards", execute),
                              ("a wave whose dependencies are delivered runs even while an earlier wave holds a paused "
                               "or blocked card", run)) if w not in src]
    script = s / "scripts" / "check_sprint.py"
    free = run_script(script, "--notes", notes_fixture("WavesFree"))   # a later independent wave done early
    dep = run_script(script, "--notes", notes_fixture("WavesDep"))     # dependent waves done early
    fx = free[0] == 0 and dep[0] == 1 and dep[1].count("\n- ") == 2 and "which it depends on" in dep[1]
    ok = not hits and not bad_cases and not words and fx
    report("WO1", ok, f"wave order: no strict-order wording in {len(files)} sprint files ({len(cases)} self-test cases); the cap "
           "counts the sprint's cards; SP10 passes a later independent wave done early and refuses a dependent one"
           if ok else f"old wave-order wording {hits + bad_cases}; lost {words}; fixtures: WavesFree → {free[0]} "
           f"{free[1][-100:]!r}, WavesDep → {dep[0]} {dep[1][-160:]!r} (BB-397)")


# ── AC1 · README and install guide say which Bandit Brain app version the marketplace version needs ─
def compat_has_row(text, version):
    """True when the `### Works with Bandit Brain` table has a row for `version`."""
    table = text.split("### Works with Bandit Brain", 1)[-1].split("\n### ", 1)[0].split("\n## ", 1)[0] \
        if "### Works with Bandit Brain" in text else ""
    return re.search(rf"^\|\s*{re.escape(version)}\s*\|\s*\S[^|]*\|\s*\S[^|]*\|\s*$", table, re.M) is not None


def check_app_compat():
    market, _ = load_json(ROOT / ".claude-plugin" / "marketplace.json")
    version = ((market or {}).get("metadata") or {}).get("version") or ""
    docs = {name: (ROOT / name).read_text(encoding="utf-8") for name in ("README.md", "docs/install.md")}
    bad = [f"{name} has no `Works with Bandit Brain` row for {version}" for name, text in docs.items()
           if not compat_has_row(text, version)]
    # The rule must fail on a table without the current row and pass on one with it.
    sample = "### Works with Bandit Brain\n\n| Marketplace | App | Finance |\n|---|---|---|\n| 9.9.9 | v1.0.0 | same |\n"
    if compat_has_row(sample, "9.9.8") or not compat_has_row(sample, "9.9.9"):
        bad.append("the rule does not fail on a missing row and pass on a present one")
    report("AC1", not bad, "; ".join(bad) + " (BB-401)" if bad else
           f"app compatibility: README and install guide each have a row for {version}; a version with no row fails")


# ── DK1 · the debug card: one home for its three line shapes and its moves, and every step that uses it points there ─
PROCESS_SHAPE = "Process: {step} —"
DEBUG_NEEDLES = (("plan.md", "Create the debug card"), ("execute.md", "`Expected:` line"),
                 ("debug.md", "The debug card first"), ("close.md", "The debug card"), ("run.md", "debug card"))
DEBUG_CAUSES = ("`request unclear`", "`built wrong`", "`check missed it`", "`environment`")
DEBUG_OLD = ("stays where `plan` seeded it until `close`", "and never the debug card", "is not one and stays put",
             "two line shapes", "The debug card is never moved by a wave.")


def debug_card_problems(files):
    """`files` maps a sprint reference name to its text."""
    flat = {n: " ".join(x.split()) for n, x in files.items()}
    bad = []
    for shape in ("Expected: {screen} › {part} —", PROCESS_SHAPE):
        homes = sorted(n for n, x in files.items() if shape in x)
        if homes != ["templates.md"]:
            bad.append(f"line shape '{shape}' lives in {homes or 'nowhere'} (one home: templates.md)")
    for name, words in DEBUG_NEEDLES:
        if words not in files.get(name, ""):
            bad.append(f"{name} lost '{words}'")
    t = flat.get("templates.md", "")
    if "three line shapes" not in t or "| Card | Expected | Found | Process | Fixed |" not in t:
        bad.append("templates.md must name three line shapes and a Process column in the Debug table")
    if "Process lines** (the one home" not in t or "**Moves.**" not in t or "ticked once it is fixed or its lesson" not in t:
        bad.append("templates.md lost the Process lines rule, the Moves rule or the Process outcome")
    if "`doing` when `debug` starts" not in t or "`standby` when `release` starts" not in t:
        bad.append("templates.md must say the debug card goes to doing at debug and, in an old-shape sprint, standby at release")
    if "`standby` when the last wave ends" not in t or "back to `standby` when debug has nothing left to fix" not in t:
        bad.append("templates.md must say the debug card goes to standby when the last wave ends and back to standby when "
                   "debug has nothing left to fix (BM-25)")
    if not all(c in t for c in DEBUG_CAUSES) or "| Request unclear | Built wrong | Check missed it | Environment |" not in t:
        bad.append("templates.md must name the four causes and give the Debug table a column for each (BM-25)")
    if "**Size, at close.**" not in t or "0: XS, 1 to 2: S, 3 to 5: M, 6 to 9: L, 10 or more: XL" not in t:
        bad.append("templates.md lost the debug card's size table (BM-25)")
    if "The debug card back to `standby`" not in flat.get("debug.md", "") or "ends with its one cause" not in flat.get("debug.md", ""):
        bad.append("debug.md must give each fixed line its cause and put the debug card back to standby when nothing is left (BM-25)")
    if "Size the debug card" not in flat.get("close.md", ""):
        bad.append("close.md must size the debug card before it completes it (BM-25)")
    if not re.search(r"Move the sprint's debug card .{0,80}to `doing`", flat.get("debug.md", "")):
        bad.append("debug.md Intake 1 must move the debug card to doing")
    if not re.search(r"move the sprint's debug card .{0,80}to `standby`", flat.get("release.md", "")):
        bad.append("release.md step 1 must move the debug card to standby before the recipe")
    for name, words in (("execute.md", "writes its Process line on the debug card"), ("run.md", "gets a Process line on the debug card"),
                        ("debug.md", "writes its Process line on the debug card"), ("release.md", "writes a Process line on it")):
        if words not in flat.get(name, ""):
            bad.append(f"{name} does not say a stalled step writes a Process line ('{words}')")
    if "Process lines" not in flat.get("close.md", ""):
        bad.append("close.md's report must name the Process lines")
    for name, x in flat.items():
        for old in DEBUG_OLD:
            if old in x:
                bad.append(f"{name} still says '{old}'")
    return bad


def check_debug_card():
    s = PLUGINS / "bandit-dev" / "skills" / "sprint" / "references"
    files = {p.name: p.read_text(encoding="utf-8") for p in s.glob("*.md")}
    bad = debug_card_problems(files)

    def without(name, old, new=""):
        copy = dict(files)
        assert old in copy[name], (name, old)
        copy[name] = copy[name].replace(old, new)
        return copy
    mutants = [without("templates.md", "Process lines** (the one home", "Other lines** (the one home"),
               without("templates.md", "`doing` when `debug` starts", "`doing` when it starts"),
               without("templates.md", "| Found | Process | Fixed |", "| Found | Fixed |"),
               without("templates.md", "three line shapes", "two line shapes"),
               without("debug.md", "to `doing` (`update_tasks`", "to `assigned` (`update_tasks`"),
               without("release.md", "to `standby` with `update_tasks`", "to `done` with `update_tasks`"),
               without("execute.md", "writes its Process line", "writes its note"),
               without("run.md", "gets a Process line", "gets a note"),
               without("debug.md", "writes its Process line", "writes its note"),
               without("release.md", "writes a Process line", "writes a note"),
               without("close.md", "Process lines", "notes"),
               without("close.md", "The debug card", "The bug card"),
               {**files, "execute.md": files["execute.md"] + "\nthe debug card stays where `plan` seeded it until `close`\n"},
               {**files, "debug.md": files["debug.md"] + f"\n`{PROCESS_SHAPE}` again\n"},
               without("templates.md", "`standby` when the last wave ends", "`standby` when it ends"),
               without("templates.md", "back to `standby` when debug has nothing left to fix", "left in `doing`"),
               without("templates.md", "`check missed it`", "`missed`"),
               without("templates.md", "| Check missed it | Environment |", "| Environment |"),
               without("templates.md", "6 to 9: L", "6 to 8: L"),
               without("debug.md", "The debug card back to `standby`", "The debug card stays"),
               without("debug.md", "ends with its one cause", "ends"),
               without("close.md", "Size the debug card", "Leave the debug card")]
    missed = [i for i, m in enumerate(mutants) if not debug_card_problems(m)]
    if missed:
        bad.append(f"the rule does not fail on every broken copy (missed {missed})")
    report("DK1", not bad, "; ".join(bad) + " (BB-381)" if bad else
           "debug card: three line shapes in templates.md only; plan creates it, it goes to standby when the last wave "
           "ends, debug moves it to doing and back to standby (old shape: release to standby), close sizes and completes it; "
           "a fixed line ends with one of four causes, a Debug table column each; every step points to the Process line rule; the wave adds Expected lines, "
           "debug reads it first, close refuses an unticked line, run names it")


# ── DK2 · a resumed debug never finishes on its own; a UI Spec step only for a big departure; plans for the model that builds them (BM-59) ─
DK2_NEEDLES = (
    ("debug.md", "**A resume never finishes.**"),
    ("debug.md", "resume, pick up or continue"),
    ("debug.md", "runs Finishing only on the user's word in this chat that debug is done"),
    ("debug.md", "no `Found:` line is ticked except by a fix made and verified in this chat"),
    ("debug.md", "the debug card stays in `doing`, and no `Debug done` goes in the ledger"),
    ("debug.md", "In a resumed chat, only on the user's word in it that debug is done"),
    ("debug.md", "Run Finishing, tick a `Found:` line an earlier chat left open, or move the debug card to `standby` in a resumed chat without the user's word in it."),
    ("debug.md", "## UI Spec step"),
    ("debug.md", "a new component, a new layout, or something moving to another place on screen"),
    ("debug.md", "Read the project's design-system documents"),
    ("debug.md", "the component it uses and the design rule it follows"),
    ("debug.md", "Show a screenshot or a mockup of the change."),
    ("debug.md", "Build only on the user's yes to it"),
    ("debug.md", "**Small adjustments skip it:** text, size, spacing, or a fix to behaviour already specified go straight to the Fix loop."),
    ("debug.md", "Build a new component, layout or placement before the UI Spec step's yes."),
    ("plan.md", "**Written for the model that builds it.**"),
    ("plan.md", "`Model: {name}` on its row of the Summary wave table"),
    ("plan.md", "Its build steps are written for that model"),
    ("plan.md", "the project's design-system files it follows"),
    ("plan.md", "its wave's `Model:` named"),
    ("templates.md", "each wave's `Model:`"),
    ("templates.md", "the wave's `Model:` line"))


def dk2_problems(files):
    """`files` maps a sprint reference name to its text."""
    flat = {n: " ".join(x.split()) for n, x in files.items()}
    bad = [f"{n} lacks {w!r}" for n, w in DK2_NEEDLES if w not in flat.get(n, "")]
    contents = flat.get("debug.md", "").split("## Rules", 1)[0]
    if "Intake · UI Spec step · Combined test" not in contents:
        bad.append("debug.md Contents does not list the UI Spec step")
    finishing = flat.get("debug.md", "").split("## Finishing", 1)[-1].split("## Never", 1)[0]
    if "resumed chat" not in finishing:
        bad.append("debug.md Finishing does not stop a resumed chat")
    return bad


def check_debug_resume_ui():
    s = PLUGINS / "bandit-dev" / "skills" / "sprint" / "references"
    files = {n: (s / n).read_text(encoding="utf-8") for n in ("debug.md", "plan.md", "templates.md")}
    bad = dk2_problems(files)
    reviewer = " ".join((PLUGINS / "bandit-dev" / "agents" / "plan-reviewer.md").read_text(encoding="utf-8").split())
    if "Every wave names its model (`Model:`)" not in reviewer or "names the project's design-system files" not in reviewer:
        bad.append("agents/plan-reviewer.md pass 3 does not check each wave's model and a UI card's design-system files")

    def without(name, old, new=""):
        copy = dict(files)
        assert old in copy[name], (name, old)
        copy[name] = copy[name].replace(old, new)
        return copy
    mutants = [without("debug.md", "**A resume never finishes.**", "**A resume.**"),
               without("debug.md", "on the user's word in this chat that debug is done", "when nothing is left"),
               without("debug.md", "In a resumed chat, only on the user's word in it that debug is done", "When nothing is left"),
               without("debug.md", "the debug card stays in `doing`", "the debug card goes to `standby`"),
               without("debug.md", "## UI Spec step", "## UI step"),
               without("debug.md", "Read the project's design-system documents", "Read the code"),
               without("debug.md", "Show a screenshot or a mockup of the change.", "Describe the change."),
               without("debug.md", "Build only on the user's yes to it", "Build it"),
               without("debug.md", "**Small adjustments skip it:**", "**Small adjustments too:**"),
               without("plan.md", "**Written for the model that builds it.**", "**Written.**"),
               without("plan.md", "the project's design-system files it follows", "the files it follows"),
               without("templates.md", "the wave's `Model:` line", "the wave's line")]
    missed = [i for i, m in enumerate(mutants) if not dk2_problems(m)]
    if missed:
        bad.append(f"the rule does not fail on every broken copy (missed {missed})")
    report("DK2", not bad, "; ".join(bad) + " (BM-59)" if bad else
           "debug: a resumed chat runs Finishing only on the user's word in it (no Found line from an earlier chat ticked, "
           "debug card kept in doing, no Debug done); a UI Spec step (design-system docs, component and rule named, a screenshot "
           "or mockup, the user's yes) only for a new component, layout or placement, small adjustments built directly; "
           "plan: each wave names its model and its steps are written for it, UI cards name design-system files and component")


# ── DL1 · the design page link and the handover files' place ride on the card, and every reader finds the files through `Handover:` ─
DESIGN_LINK_FILES = {"dev-workflow.md": ("plugins", "bandit", "skills", "tasks", "references", "dev-workflow.md"),
                     "dev.md": ("plugins", "bandit", "skills", "tasks", "references", "dev.md"),
                     "plan.md": ("plugins", "bandit-dev", "skills", "sprint", "references", "plan.md"),
                     "templates.md": ("plugins", "bandit-dev", "skills", "sprint", "references", "templates.md"),
                     "run.md": ("plugins", "bandit-dev", "skills", "sprint", "references", "run.md"),
                     "debug.md": ("plugins", "bandit-dev", "skills", "sprint", "references", "debug.md"),
                     "pipeline.md": ("docs", "pipeline.md")}


def design_link_problems(files):
    """`files` maps a short file name (DESIGN_LINK_FILES) to its text."""
    flat = {n: " ".join(x.split()) for n, x in files.items()}
    bad = []
    dw = flat.get("dev-workflow.md", "")
    design_step = dw.split("### Design step", 1)[-1].split("**Design card**", 1)[0]
    design_card = dw.split("**Design card**", 1)[-1].split("### ", 1)[0]
    for where, text, words in (
            ("Design step", design_step, ("<p>Design: {page link}</p>", "full `https://` address",
                                          "<p>Handover: {where the handover files live}</p>",
                                          "The agent that lands the handover and writes the card's Spec adds both")),
            ("Design card", design_card, ("<p>Design page: {page link}</p>", "<p>Handover: {where the handover files live}</p>",
                                          "It is not completed without the page link", "<p>Design: {page link}</p>",
                                          "found through the design card's `Handover:` line, reached through the build card's `blockedBy`",
                                          "carries both `Design: {page link}` and `Handover: {where the handover files live}`"))):
        for w in words:
            if w not in text:
                bad.append(f"dev-workflow.md {where} lost '{w}'")
    if "{handover link}" in dw:
        bad.append("dev-workflow.md still puts the handover link on the build card's Design line")
    if "<p>Design: {page link}</p>" not in flat.get("dev.md", ""):
        bad.append("dev.md's Source row does not name the page link")
    if "is not a full web address" not in flat.get("plan.md", ""):
        bad.append("plan.md step 2 has no fix row for a Design line that is missing or not a full web address")
    for name in ("templates.md", "run.md", "debug.md"):
        if "`Handover:` line" not in flat.get(name, ""):
            bad.append(f"{name} does not send the reader to the `Handover:` line for the handover files")
    if "`Handover:`" not in flat.get("pipeline.md", "") or "full web address" not in flat.get("pipeline.md", ""):
        bad.append("pipeline.md stage 4 does not match (page link, Handover line)")
    homes = sorted(n for n, x in files.items() if "<p>Design page: {page link}</p>" in x)
    if homes != ["dev-workflow.md"]:
        bad.append(f"the design card's page line lives in {homes or 'nowhere'} (one home: dev-workflow.md)")
    return bad


def check_design_link():
    root = ROOT
    files = {n: root.joinpath(*parts).read_text(encoding="utf-8") for n, parts in DESIGN_LINK_FILES.items()}
    bad = design_link_problems(files)

    def without(name, old, new=""):
        copy = dict(files)
        assert old in copy[name], (name, old)
        copy[name] = copy[name].replace(old, new)
        return copy
    mutants = [without("dev-workflow.md", "<p>Design page: {page link}</p>", "<p>Design page: {link}</p>"),
               without("dev-workflow.md", "It is not completed\n   without the page link.", "It is completed."),
               without("dev-workflow.md", "full\n   `https://` address", "link"),
               without("dev-workflow.md", "The agent that lands the handover and writes the card's Spec adds both", "Someone adds both"),
               without("dev-workflow.md", "reached through the build card's `blockedBy`", "reached some way"),
               without("dev-workflow.md", "carries both `Design: {page link}` and `Handover:", "carries `Design: {page link}` and `Files:"),
               {**files, "dev-workflow.md": files["dev-workflow.md"] + "\nthe build card's `<p>Design: {handover link}</p>`\n"},
               without("dev.md", "{page link}", "{link}"),
               without("plan.md", "is not a full web address", "is odd"),
               without("templates.md", "`Handover:` line", "`Design:` line"),
               without("run.md", "`Handover:` line", "`Design:` line"),
               without("debug.md", "`Handover:` line", "`Design:` line"),
               without("pipeline.md", "(`Handover:`)", "(handover)"),
               {**files, "run.md": files["run.md"] + "\n<p>Design page: {page link}</p>\n"}]
    missed = [i for i, m in enumerate(mutants) if not design_link_problems(m)]
    if missed:
        bad.append(f"the rule does not fail on every broken copy (missed {missed})")
    report("DL1", not bad, "; ".join(bad) + " (BB-377)" if bad else
           f"design links: the page link and the Handover line live in dev-workflow.md only (design card and build card, "
           f"with and without a design card); planning flags a missing or non-web Design line; the UI check, run and "
           f"debug find the files through the Handover line; {len(mutants)} broken copies all fail")


# ── DS1 · a design that changed the shared look ends by asking for design sync, and the design card records it ─
def design_sync_problems(files):
    """`files` maps a short file name to its text; dev-workflow.md is the one home."""
    flat = {n: " ".join(x.split()) for n, x in files.items()}
    dw = flat.get("dev-workflow.md", "")
    step = dw.split("### Design step", 1)[-1].split("**Design card**", 1)[0]
    card = dw.split("**Design card**", 1)[-1].split("### ", 1)[0]
    bad = []
    for w in ("**Closing step.**", "changed the shared look (colours, fonts, spacing, shared components)",
              "asking the user to run `/design-sync`", "the helpers cannot run",
              "<p>Design sync run {date}</p>", "<p>Design sync not needed: {reason}</p>"):
        if w not in step:
            bad.append(f"dev-workflow.md Design step lost '{w}'")
    if "without one of the two design sync lines" not in card:
        bad.append("dev-workflow.md Design card is completed without a design sync line")
    homes = sorted(n for n, x in files.items() if "**Closing step.**" in x and "design-sync" in x)
    if homes != ["dev-workflow.md"]:
        bad.append(f"the design sync closing step lives in {homes or 'nowhere'} (one home: dev-workflow.md)")
    for n in ("pipeline.md", "decisions.md"):
        if "Design sync run {date}" not in flat.get(n, "") and "design-sync" not in flat.get(n, ""):
            bad.append(f"{n} does not mention design sync")
    if "Design sync not needed: {reason}" not in flat.get("pipeline.md", ""):
        bad.append("pipeline.md stage 4 does not name the design sync lines")
    if "RS25" not in flat.get("decisions.md", ""):
        bad.append("decisions.md has no RS25 row")
    return bad


def check_design_sync():
    names = {"dev-workflow.md": ("plugins", "bandit", "skills", "tasks", "references", "dev-workflow.md"),
             "pipeline.md": ("docs", "pipeline.md"), "decisions.md": ("docs", "decisions.md"),
             "plan.md": ("plugins", "bandit-dev", "skills", "sprint", "references", "plan.md")}
    files = {n: ROOT.joinpath(*parts).read_text(encoding="utf-8") for n, parts in names.items()}
    bad = design_sync_problems(files)

    def without(name, old, new=""):
        copy = dict(files)
        assert old in copy[name], (name, old)
        copy[name] = copy[name].replace(old, new)
        return copy
    mutants = [without("dev-workflow.md", "**Closing step.**", "**Last step.**"),
               without("dev-workflow.md", "asking the user to run `/design-sync`", "asking the user"),
               without("dev-workflow.md", "<p>Design sync run {date}</p>", "<p>Synced</p>"),
               without("dev-workflow.md", "<p>Design sync not needed: {reason}</p>", "<p>No sync</p>"),
               without("dev-workflow.md", "(colours, fonts, spacing, shared", "(colours"),
               without("dev-workflow.md", "without one of the two design sync lines", "without the page link again"),
               without("pipeline.md", "Design sync not needed: {reason}", "no sync line"),
               without("decisions.md", "| RS25 |", "| RS99 |"),
               {**files, "plan.md": files["plan.md"] + "\n**Closing step.** ask for `/design-sync`\n"}]
    missed = [i for i, m in enumerate(mutants) if not design_sync_problems(m)]
    if missed:
        bad.append(f"the rule does not fail on every broken copy (missed {missed})")
    report("DS1", not bad, "; ".join(bad) + " (BB-398)" if bad else
           f"design sync: the closing step and the design card's sync line live in dev-workflow.md only; the design card is "
           f"not completed without one; pipeline and decisions match; {len(mutants)} broken copies all fail")


# ── TG1 · no helper forbids creating a tag or asks before creating one: the app's roles are the gate ─
TAG_BANS = (re.compile(r"\b(?:create|add)\s+columns[^.\n]*\btags?\b", re.I),   # a Never line that lists tags with columns
            re.compile(r"Creating a tag[^\n]*ask first", re.I),
            re.compile(r"TAG_NAME_TAKEN[^\n]*the user picks"))


def tag_ban_hits(text):
    return [m.group(0)[:60] for rx in TAG_BANS for m in rx.finditer(text)]


def check_tag_creation():
    hits = []
    for p in sorted(PLUGINS.rglob("*.md")):
        hits += [f"{p.relative_to(ROOT)}: {h}" for h in tag_ban_hits(p.read_text(encoding="utf-8"))]
    board = (PLUGINS / "bandit" / "skills" / "tasks" / "references" / "board.md").read_text(encoding="utf-8")
    if "REQUIRES_ADMIN" not in board.split("**Creating a tag**", 1)[-1].split("\n\n", 1)[0]:
        hits.append("board.md Creating a tag does not name the app's roles and refusals")
    # The rule must fail on the old lines and pass on the new ones.
    old = ("create columns, boards or tags", "- Add columns, lanes, tasks or tags.",
           "**Creating a tag** (a write needs one that doesn't exist; ask first)",
           "`TAG_NAME_TAKEN` · `TAG_NAME_RESERVED` | x | Offer another name; the user picks")
    new = ("create columns or boards", "- Add columns, lanes or tasks.", "**Creating a tag** (a write needs one that doesn't exist)")
    proof = all(tag_ban_hits(o) for o in old) and not any(tag_ban_hits(n) for n in new)
    if not proof:
        hits.append("the rule does not fail on the old ban lines and pass on the new ones")
    report("TG1", not hits, "; ".join(hits[:6]) + " (BB-396)" if hits else
           "tags: no helper forbids creating one or asks first; board.md names the app's roles as the gate")


# ── AP1 · the approval line: one home, no wave, run or debug step ticks it, close ticks it only on the user's yes,
#    and a line the user ticked is the approval: close then runs to the archive without asking ─
APPROVAL_LINE = "Tested and approved by you"
NEVER_TICKED = "the approval line is never ticked here"
TICKED_IS_APPROVAL = "approval line the user has ticked is approved"
NO_ARCHIVE_ASK = "applied without a question"
TICKS_IT = re.compile(r"\btick(?:s)?\s+(?:the|its|their)\s+approval\s+line", re.I)


def approval_problems(files, claude):
    """`files` maps a sprint reference name to its text (plus 'templates.md', 'close.md'); `claude` is the repo CLAUDE.md."""
    flat = {n: " ".join(x.split()) for n, x in files.items()}
    bad = []
    homes = sorted(n for n, x in flat.items() if APPROVAL_LINE in x)
    if homes != ["templates.md"]:
        bad.append(f"the line's text lives in {homes or 'nowhere'} (one home: templates.md)")
    if "## Approval line" not in files.get("templates.md", ""):
        bad.append("templates.md lost its Approval line section")
    for name, n in (("execute.md", 1), ("run.md", 2), ("debug.md", 1)):
        if flat.get(name, "").count(NEVER_TICKED) < n:
            bad.append(f"{name} lost '{NEVER_TICKED}' (needs {n})")
    for name in ("plan.md", "execute.md", "run.md", "debug.md", "release.md"):
        if TICKS_IT.search(flat.get(name, "")):
            bad.append(f"{name} has a step that ticks the approval line")
    if "templates.md` → Approval line" not in flat.get("plan.md", ""):
        bad.append("plan.md does not add the approval line (step 7) or check it (step 9)")
    close = flat.get("close.md", "")
    if "Tick the approval line" not in close or "approval line is open" not in close or \
            close.find("Tick the approval line") > close.find("`update_tasks { items: [{ taskId, complete: true }"):
        bad.append("close.md must tick the approval line on the quoted approval before it completes, and refuse an open one")
    if TICKED_IS_APPROVAL not in close or NO_ARCHIVE_ASK not in close or "applied on the user's yes" in close:
        bad.append("close.md must take a line the user ticked as the approval and archive without asking (BB-559)")
    c = " ".join(claude.split())
    if "stay in Stand By" not in c or "approval line" not in c or "Only then close the card" in c:
        bad.append("CLAUDE.md 'Done means released' must leave the cards in Stand By until Leo's yes")
    return bad


def check_approval_line():
    s = PLUGINS / "bandit-dev" / "skills" / "sprint" / "references"
    files = {n: (s / n).read_text(encoding="utf-8") for n in ("plan.md", "execute.md", "run.md", "debug.md", "close.md",
                                                               "release.md", "templates.md")}
    claude = (ROOT / "CLAUDE.md").read_text(encoding="utf-8")
    bad = approval_problems(files, claude)
    # The rule must fail on a copy without each part, and pass on the real text.
    def without(name, old, new=""):
        copy = dict(files)
        copy[name] = copy[name].replace(old, new)
        return copy
    mutants = [without("execute.md", NEVER_TICKED), without("run.md", NEVER_TICKED),
               without("debug.md", NEVER_TICKED),
               without("execute.md", NEVER_TICKED, "so tick the approval line"),
               without("plan.md", "templates.md` → Approval line"),
               without("close.md", "Tick the approval line"),
               without("close.md", TICKED_IS_APPROVAL), without("close.md", NO_ARCHIVE_ASK, "applied on the user's yes"),
               without("templates.md", "## Approval line", "## Other"),
               {**files, "plan.md": files["plan.md"] + f"\n{APPROVAL_LINE}\n"}]
    missed = [i for i, m in enumerate(mutants) if not approval_problems(m, claude)]
    if missed or not approval_problems(files, claude.replace("stay in Stand By", "close the card")):
        bad.append(f"the rule does not fail on every broken copy (missed {missed})")
    report("AP1", not bad, "; ".join(bad) + " (BB-378)" if bad else
           "approval line: one home in templates.md; execute, run and debug never tick it; plan adds and checks it; close "
           "ticks it on the quoted approval and refuses an open one; a line the user ticked is the approval and close archives "
           "without asking; the repo CLAUDE.md leaves cards in Stand By until Leo's yes")


# ── CK1 · a build card's checks are lines of its own, it is completed at delivery, and the approvals wait on the debug card (BM-25) ─
CHECK_LINES = ("`Code review passed, its fixes in`", "`Browser check passed`", "`Full check green`", "`Merged into the trunk`")
SHAPE_LINE = "`Approvals: debug card`"
CHECK_NEEDLES = (
    ("templates.md", "## Check lines"), ("templates.md", "**Completing is the delivery.**"),
    ("templates.md", "completion_gate.py"), ("templates.md", "**An old-shape sprint**"),
    ("templates.md", "`Tested and approved by you: {card id} {title}`"), ("templates.md", "<h3>Test plan</h3>"),
    ("templates.md", "An open approval line refuses the close"), ("templates.md", "(rejected: new card {id})"),
    ("plan.md", "then its **check lines**, last"), ("plan.md", "no build card gets an approval line"),
    ("plan.md", "its approval lines in `subtasks`"), ("plan.md", "take each build card's approval line off"),
    ("plan.md", SHAPE_LINE),
    ("execute.md", "each check line only when its gate's verdict or result is back"),
    ("execute.md", "then **complete it**, once `get_task` shows every sub-task ticked"),
    ("execute.md", "before every one of its sub-tasks is ticked"),
    ("run.md", "completes its card once every sub-task is ticked"), ("run.md", "every sub-task ticked, build steps and check lines"),
    ("wave-records.md", "complete that card"), ("wave-records.md", "the debug card to `standby`"),
    ("close.md", "An approval line that is open refuses the close"), ("close.md", "every build card is completed"),
    ("debug.md", "a completed card stays completed"),
)
CHECK_OLD = ("Only `close` completes cards", "Done is never a move", "(code, tests, gates passed) moves to `standby`",
             "each finished card to `standby`, and tick each card's build steps as you go",
             "add the approval line as the very last sub-task of every batch card")


def check_lines_problems(files, gate_checks):
    """`files` maps a sprint reference name (and `wave-records.md`) to its text; `gate_checks` is subtask_gate.CHECKS."""
    flat = {n: " ".join(x.split()) for n, x in files.items()}
    bad = [f"{name} lacks '{words}'" for name, words in CHECK_NEEDLES if words not in flat.get(name, "")]
    for line in CHECK_LINES:
        homes = sorted(n for n, x in flat.items() if line in x)
        if homes != ["templates.md"]:
            bad.append(f"check line {line} lives in {homes or 'nowhere'} (one home: templates.md)")
    if {c.strip("`").lower() for c in CHECK_LINES} != set(gate_checks):
        bad.append("subtask_gate.py CHECKS differ from the check lines in templates.md")
    for name, x in flat.items():
        for old in CHECK_OLD:
            if old in x:
                bad.append(f"{name} still says '{old}'")
    return bad


def check_check_lines():
    import importlib.util
    dev = PLUGINS / "bandit-dev"
    s = dev / "skills" / "sprint"
    files = {p.name: p.read_text(encoding="utf-8") for p in (s / "references").glob("*.md")}
    files["wave-records.md"] = (dev / "agents" / "wave-records.md").read_text(encoding="utf-8")
    spec = importlib.util.spec_from_file_location("subtask_gate_ck1", s / "scripts" / "subtask_gate.py")
    gate = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(s / "scripts"))
    spec.loader.exec_module(gate)
    bad = check_lines_problems(files, gate.CHECKS)
    if gate.build_steps(["Write it", "Merged into the trunk", "Tested and approved by you: AB-1 Build it"]) != ["Write it"]:
        bad.append("subtask_gate.build_steps counts a check line or an approval line as a build step")

    def without(name, old, new=""):
        copy = dict(files)
        assert old in copy[name], (name, old)
        copy[name] = copy[name].replace(old, new)
        return copy
    mutants = [without("templates.md", "## Check lines", "## Checks"),
               without("templates.md", "`Full check green`", "`Full check`"),
               without("templates.md", "**Completing is the delivery.**", "**Delivery.**"),
               without("templates.md", "`Tested and approved by you: {card id} {title}`", "`Tested and approved by you`"),
               without("templates.md", "<h3>Test plan</h3>", ""),
               without("plan.md", "then its **check lines**, last", "then its lines"),
               without("plan.md", "take each build card's approval line off", "keep each build card's approval line"),
               without("execute.md", "then **complete it**, once", "then leave it, once"),
               without("run.md", "completes its card once every sub-task is ticked", "moves its card on"),
               without("wave-records.md", "complete that card", "leave that card"),
               without("close.md", "An approval line that is open refuses the close", "An approval line that is open is asked about"),
               without("debug.md", "a completed card stays completed", "the card is reopened"),
               {**files, "execute.md": files["execute.md"] + "\n- **Done is never a move.** Only `close` completes cards.\n"},
               {**files, "run.md": files["run.md"] + "\nTick `Merged into the trunk` here.\n"}]
    missed = [i for i, m in enumerate(mutants) if not check_lines_problems(m, gate.CHECKS)]
    if missed or not check_lines_problems(files, gate.CHECKS + ("an extra line",)):
        bad.append(f"the rule does not fail on every broken copy (missed {missed})")
    report("CK1", not bad, "; ".join(bad) + " (BM-25)" if bad else
           "check lines: one home in templates.md, the sub-task gate reads the same four and counts none of them (nor an "
           "approval line) as a build step; plan writes them and the debug card's approval lines and test plan, and takes "
           "old approval lines off; execute ticks each on its verdict and completes a card at delivery, run and the records "
           f"agent too; close refuses an open approval line; a completed card stays completed; {len(mutants)} broken copies all fail")


# ── VO1 · no shipped file reads or writes the MyNotes vault (BM-15, 2.0.0) ─
VAULT_TOKENS = ("mynotes", "webdav", "nc_webdav", "conventions-vault", "storage-vault", "claude/ai-", "claude/code-",
                "_archive/projects")


def vault_hits(name, text):
    """Lines of one shipped file that name the vault; a line saying what was retired or flagging a legacy line is history."""
    hits = []
    for i, line in enumerate(text.splitlines(), 1):
        low = line.lower()
        if any(tok in low for tok in VAULT_TOKENS) or ("vault" in low and not any(w in low for w in ("retired", "legacy"))):
            hits.append(f"{name}:{i}")
    return hits


def check_vault_out():
    hits = []
    for f in sorted(PLUGINS.rglob("*")):
        if f.is_file() and f.suffix in (".md", ".py", ".json", ".yaml", ".yml", ".sh", ".txt") and "__pycache__" not in f.parts:
            hits += vault_hits(str(f.relative_to(ROOT)), f.read_text(encoding="utf-8", errors="replace"))
    selftest = (vault_hits("x", "save it in MyNotes/BanditLabs") == ["x:1"] and vault_hits("x", "in the vault folder") == ["x:1"]
                and vault_hits("x", "nc_webdav_write_file") == ["x:1"] and vault_hits("x", "Retired with the vault (2.0.0)") == []
                and vault_hits("x", "the app's Notes") == [])
    ok = not hits and selftest
    report("VO1", ok, "no shipped file names the MyNotes vault, WebDAV or a settings folder outside a line saying it was "
           "retired (5 self-test lines)" if ok else f"vault named in {hits[:8]}{' …' if len(hits) > 8 else ''}; "
           f"self-test {'ok' if selftest else 'failed'} (BM-15)")


# ── HR1 · one hard-rules page, every skill's Never section points to it, every home it names exists (BM-16) ─
def check_hard_rules():
    page = PLUGINS / "bandit" / "skills" / "tasks" / "references" / "hard-rules.md"
    bad = [] if page.exists() else ["bandit:tasks references/hard-rules.md is missing"]
    text = page.read_text(encoding="utf-8") if page.exists() else ""
    skills = sorted(PLUGINS.glob("*/skills/*/SKILL.md"))
    for f in skills:
        body = f.read_text(encoding="utf-8")
        parts = re.split(r"^## (?:🚫 )?Never[ \t]*$", body, maxsplit=1, flags=re.M)  # the old emoji heading still passes
        never = parts[1] if len(parts) > 1 else ""
        if "bandit:tasks `references/hard-rules.md`" not in never:
            bad.append(f"{f.relative_to(ROOT)}: its Never section does not point to the hard-rules page")
    homes = {"bandit:notes": PLUGINS / "bandit" / "skills" / "notes", "bandit:project": PLUGINS / "bandit" / "skills" / "project",
             "bandit-dev:sprint": PLUGINS / "bandit-dev" / "skills" / "sprint"}
    for line in (l for l in text.splitlines() if l.startswith("- ")):
        for skill, ref in re.findall(r"(?:(bandit(?:-dev)?:\w+)\s+)?`(references/[\w-]+\.md)`", line):
            base = homes.get(skill, page.parent.parent)
            if not (base / ref).exists():
                bad.append(f"hard-rules.md names {skill or 'bandit:tasks'} {ref}, which does not exist")
    rules = sum(1 for l in text.splitlines() if l.startswith("- "))
    ok = not bad and rules >= 15
    report("HR1", ok, f"hard rules: one page ({rules} rules, each naming its home, every home exists); all {len(skills)} skills "
           "point to it from their Never section" if ok else "; ".join(bad[:6]) + f" ({rules} rules) (BM-16)")


# ── WV1 · the sprint helper runs on the app's waves, lands-after links, run state and cancel; the map is the app's (BM-22) ─
def check_waves():
    import tempfile
    s = PLUGINS / "bandit-dev" / "skills" / "sprint"
    files = [s / "SKILL.md", *sorted((s / "references").glob("*.md"))]
    text = {f.name: " ".join(f.read_text(encoding="utf-8").split()) for f in files}
    words = [f"{n}: {w}" for n, w in (
        ("plan.md", "**Waves in the app,**"), ("plan.md", "`set_wave { taskId, wave }`"),
        ("plan.md", "kind: \"lands_after\" }`"), ("plan.md", "status `closed` or `cancelled`"),
        ("plan.md", "into that new last wave, alone"), ("templates.md", "alone in its last wave"),
        ("templates.md", "The app draws the sprint's map on its sprint page"),
        ("execute.md", "## Run state"), ("execute.md", "`manage_sprints { action: \"pause\", sprintId, reason }`"),
        ("execute.md", "**Run state gate:**"), ("run.md", "pausing the sprint in the app"),
        ("close.md", "`manage_sprints { action: \"remove_card\", replanConfirmed: true }`"),
        ("close.md", "`manage_sprints { action: \"approve_plan\", sprintId }`"),
        ("close.md", "**The sprint is not cancelled.**")) if w not in text[n]]
    left = [n for n, body in text.items() if "map.html" in body or "sprint_map" in body]
    gone = not (s / "scripts" / "sprint_map.py").exists()
    script = s / "scripts" / "check_sprint.py"
    src = Path(notes_fixture("StepsGood")).read_text(encoding="utf-8")
    cancelled = src.replace("Wave 1 of 2 delivered", "Cancelled 2026-11-24")
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "garden-sprint-notes.json"
        f.write_text(cancelled, encoding="utf-8")
        got = run_script(script, "--notes", str(f))
    ok = (not words and not left and gone and cancelled != src and got[0] == 1 and "SP15 sprint spring" in got[1]
          and "SP12" not in Path(script).read_text(encoding="utf-8").split("Retired with app 0.56.0")[0])
    report("WV1", ok, "sprint helper on the app's waves: plan sets each card's wave and the lands-after links, the debug card "
           "alone in the last wave; execute and run read the waves and the run state, pause and resume the sprint; close "
           "confirms the replan and approves it; cancelled sprints count as closed (a cancelled ledger with papers left fails "
           "SP15); the map page and its script are gone"
           if ok else f"WV1: missing {words}; map still named in {left}; sprint_map.py gone: {gone}; cancelled ledger → "
           f"{got[0]} {got[1][-160:]!r} (BM-22)")


# ── ES1 · the pre-sprint estimate: each wave's estimate comes from past waves, none from too few; it lives in the plan ─
def check_estimate():
    s = PLUGINS / "bandit-dev" / "skills" / "sprint"
    data_script = s / "scripts" / "sprint_data.py"
    fixture = ROOT / "tests" / "fixture-estimate"
    bad = []
    got, out = run_script(data_script, "--estimate", str(fixture / "estimate.csv"), "--effort", "3,5", cwd=ROOT)
    est = json.loads(out) if got == 0 else {}
    # hand count: ratios 20, 15, 30, 20, 30 (rows without time or effort skipped) → median 20, quartiles 17.5 and 30
    if (est.get("waves_used"), est.get("rate"), est.get("low"), est.get("high")) != (5, 20.0, 17.5, 30.0) or \
            [e.get("min") for e in est.get("estimates", [])] != [60, 100]:
        bad.append(f"estimate on estimate.csv → {out[:160]}")
    got, out = run_script(data_script, "--estimate", str(ROOT / "tests" / "fixture-expected" / "sprint-data.csv"), cwd=ROOT)
    if got != 0 or json.loads(out).get("rate") is not None:
        bad.append("fewer than 5 timed waves still gave an estimate")
    texts = {"plan.md": ("**The pre-sprint estimate**", "**First line: the pre-sprint report**"),
             "templates.md": ("## Pre-sprint estimate", "never goes into the ledger or the wave report's measured numbers",
                              "written into the plan's Summary wave table", "wave table with reasons and each wave's time estimate")}
    for name, words in texts.items():
        body = (s / "references" / name).read_text(encoding="utf-8")
        bad += [f"{name} lacks {w!r}" for w in words if w not in body]
    report("ES1", not bad, "; ".join(bad[:4]) + " (BB-402)" if bad else
           "pre-sprint report: the estimate matches the hand count (median minutes per effort point, middle half as the "
           "range), none under 5 timed waves; each wave's estimate goes into the plan's Summary wave table and the sprint's "
           "total into the first line of the planning report, never into the ledger")


# ── WF1 · the wave report's Flow and Tokens blocks match a hand count of the fixture logs ─
def check_wave_flow():
    script = PLUGINS / "bandit-dev" / "skills" / "sprint" / "scripts" / "wave_flow.py"
    logs = ROOT / "tests" / "fixture-logs"
    got, out = run_script(script, "--logs", str(logs), "--since", "2026-11-04T09:00:00Z", "--verify", "make verify",
                          "--test", "^run-tests", cwd=ROOT)
    want = ["- Time: 0:50 · per card: XY-1 0:35, XY-2 0:15",
            "- Full checks: 4 runs, 30 min total (1 in the background: not measured), 1 failed (FAILED: 1 test)",
            "- Test runs: 1 whole suite, 1 targeted", "- Gates: code review 1 rounds, UI check 0 rounds",
            "- Repeat runs: 2 (make verify)", "- Total: 1.2 M re-read from cache · 30 K new · 2 K written",
            "- Split: main chat 1.1 M (90%) · code-reviewer 121 K (10%)", "- Per card: XY-1 580 K, XY-2 642 K",
            "- Main chat: 9 steps · start context 100 K · peak context 140 K",
            # by source: hand count of the labelled fixture steps (marketplace 2 steps, connectors 3, everything else
            # 2 main steps and the 2 agent steps, 2 unlabelled), hooks (5 runs, 1000 ms, 1000 chars) and the priced cost
            "- By source: marketplace 220 K (18%) · Bandit Brain connectors 360 K (29%) · everything else 391 K (32%) "
            "· unlabelled 250 K (20%)",
            "- Top in marketplace: 1. bandit-dev:sprint 220 K (2 steps)",
            "- Top in Bandit Brain connectors: 1. claude.ai BanditBrain › get_task 120 K (1 step) · "
            "2. claude.ai BanditBrain › update_tasks 120 K (1 step) · 3. claude.ai BanditCloud › nc_webdav_read_file 120 K (1 step)",
            "- Top in everything else: 1. other-server › ping 140 K (1 step) · 2. other-plugin:lint 130 K (1 step) · "
            "3. agent code-reviewer 121 K (2 steps)",
            "- Unlabelled steps (no label recorded): 2 steps, 250 K",
            "- Helper agents by type: code-reviewer 121 K (10%), 2 steps",
            "- Hooks: 5 runs, 1000 ms total · added to the chat: 1000 chars (no tokens recorded) · by event: "
            "Stop 2× 500 ms · PreToolUse 2× 400 ms · SessionStart 1× 100 ms",
            "- Estimated cost: $0.33 (estimate, not billing; prices checked 2026-11-08) · claude-haiku-4-5 $0.03 · "
            "claude-opus-5-5 $0.28 · claude-sonnet-5-5 $0.03 · no price for claude-future-1: 140 K, not counted"]
    missing = [w for w in want if w not in out]
    gone, quiet = run_script(script, "--logs", str(logs), "--since", "2027-01-01T00:00:00Z", "--verify", "x", cwd=ROOT)
    # the groups follow the names given on the command line: one connector and one plugin renamed move the totals
    moved, regrouped = run_script(script, "--logs", str(logs), "--since", "2026-11-04T09:00:00Z", "--verify", "x",
                                  "--connectors", "claude.ai BanditBrain", "--marketplace-plugins", "other-plugin", cwd=ROOT)
    regroup = "- By source: marketplace 130 K (11%) · Bandit Brain connectors 240 K (20%) · everything else 602 K (49%)"
    want += ["- Search agent (Explore): 0 launches", "- Shell output taken in: wave chat 0 K chars (main chat) · all chats 0 K chars"]
    missing = [w for w in want if w not in out]
    # BM-T7: a made-up wave whose chat ran one search agent and took in 5,000 shell characters, its agent 3,000 more
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        (root / "w" / "subagents").mkdir(parents=True)
        def row(ts, mid, content, role="assistant"):
            r = {"type": role, "timestamp": ts, "message": {"role": role, "content": content}}
            if role == "assistant":
                r["message"].update(id=mid, model="claude-opus-5-5", usage={"input_tokens": 10, "output_tokens": 1})
            return json.dumps(r) + "\n"
        use = lambda i, name, inp: [{"type": "tool_use", "id": i, "name": name, "input": inp}]  # noqa: E731
        res = lambda i, text: [{"type": "tool_result", "tool_use_id": i, "content": text}]  # noqa: E731
        (root / "w.jsonl").write_text(
            row("2026-11-24T10:00:00Z", "m1", use("b0", "Bash", {"command": "echo CARD-START AB-1"}))
            + row("2026-11-24T10:00:01Z", None, res("b0", "CARD-START AB-1"), "user")
            + row("2026-11-24T10:01:00Z", "m2", use("a1", "Agent", {"subagent_type": "Explore", "prompt": "find it"}))
            + row("2026-11-24T10:02:00Z", "m3", use("b1", "Bash", {"command": "cat big"}))
            + row("2026-11-24T10:02:01Z", None, res("b1", "x" * (5000 - len("CARD-START AB-1"))), "user"), encoding="utf-8")
        (root / "w" / "subagents" / "agent-1.jsonl").write_text(
            row("2026-11-24T10:03:00Z", "s1", use("b2", "Bash", {"command": "grep -r x"}))
            + row("2026-11-24T10:03:01Z", None, res("b2", "y" * 3000), "user"), encoding="utf-8")
        (root / "w" / "subagents" / "agent-1.meta.json").write_text(json.dumps({"agentType": "Explore"}), encoding="utf-8")
        wave_got, wave_out = run_script(script, "--logs", str(root), "--since", "2026-11-24T09:00:00Z", "--verify", "x", cwd=ROOT)
    wave_want = ["- Search agent (Explore): 1 launch", "- Shell output taken in: wave chat 5 K chars (main chat) · all chats 8 K chars"]
    missing += [f"made-up wave: {w}" for w in wave_want if w not in wave_out]
    ok = got == 0 and not missing and gone == 3 and moved == 0 and regroup in regrouped and wave_got == 0
    report("WF1", ok, f"wave_flow.py: {len(want)} Flow and Tokens lines match the hand count (steps deduped by "
           "message id, background run not measured, repeats after no edit, per card from CARD-START; tokens by source "
           "in three groups with the unlabelled line, helper agents, hooks by time and size, the estimated cost with its "
           "price date; the group names follow the arguments; the search agent's launches and the wave chat's shell output, "
           "checked on a made-up wave)"
           if ok else f"wave_flow.py → {got}, missing {missing}; empty window → {gone} (want 3); regrouped run → {moved}"
                      f"{'' if regroup in regrouped else ', group names not taken from the arguments'}")


# ── SD1 · the sprint data file: one row per wave from one measures list, empty where a record lacks a measure ─
SPRINT_DATA_TEXT = (("execute.md", "**Sprint data:** rebuild the project's data file"),
                    ("close.md", "The project's sprint data file"),
                    ("templates.md", "`.sprint/{project}-sprint-data.csv`"),
                    ("templates.md", "`Sprint targets`, one per project"),
                    ("templates.md", "**The measures list is the one place a measure lives**"),
                    ("homes.md", "The project's sprint data file"))


def sprint_data_text_problems(files):
    return [f"{name} lacks {want!r}" for name, want in SPRINT_DATA_TEXT if want not in files[name]]


def sprint_data_cases(mod, data, expected):
    """Problems of the script on the fixture notes file: the CSV against the hand-checked file, and a new measure as one column."""
    waves, notes = mod.collect(data, "garden")
    got = mod.to_csv(waves)
    bad = [] if got == expected else ["the fixture CSV differs from tests/fixture-expected/sprint-data.csv"]
    if len(notes) != 1 or "sprint-broken" not in notes[0]:
        bad.append(f"the ledger with no wave table is not skipped with one note: {notes}")
    extra = mod.to_csv(waves, mod.MEASURES + [mod.Measure("probe", "test", lambda w: str(w.number))])
    rows, rows0 = [r.split(",") for r in extra.splitlines()], [r.split(",") for r in got.splitlines()]
    if not (rows[0][:-1] == rows0[0] and rows[0][-1] == "probe" and all(a[:-1] == b for a, b in zip(rows[1:], rows0[1:]))
            and [r[-1] for r in rows[1:]] == [r[2] for r in rows0[1:]]):
        bad.append("a measure added to the list is not exactly one new column")
    from types import SimpleNamespace
    pending = SimpleNamespace(ledger="## Plan deviations\n\n_Pending_\n\n## Next\n", cards=["AB-1"])
    if mod._deviations(pending) != "":
        bad.append("a Plan deviations section still `_Pending_` counts as 0, not an empty cell")
    return bad, got


def check_sprint_data():
    import importlib.util
    s = PLUGINS / "bandit-dev" / "skills" / "sprint"
    spec = importlib.util.spec_from_file_location("sprint_data", s / "scripts" / "sprint_data.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    data = mod.load_notes(notes_fixture("SprintData"))
    expected = (ROOT / "tests" / "fixture-expected" / "sprint-data.csv").read_text(encoding="utf-8")
    bad, got = sprint_data_cases(mod, data, expected)
    files = {n: (s / "references" / n).read_text(encoding="utf-8") for n in ("execute.md", "close.md", "templates.md", "homes.md")}
    bad += sprint_data_text_problems(files)
    # Both ways: a reader that guesses a count for a missing record, and a dropped measure, must each differ from the expected file.
    guess = [mod.Measure(m.name, m.source, (lambda w: "0") if m.name == "debug_lines" else m.reader) for m in mod.MEASURES]
    dropped = [m for m in mod.MEASURES if m.name != "effort"]
    waves, _ = mod.collect(data, "garden")
    mutants = [mod.to_csv(waves, guess) == expected, mod.to_csv(waves, dropped) == expected]
    mutants += [not sprint_data_text_problems({**files, n: files[n].replace(w, "")}) for n, w in SPRINT_DATA_TEXT]
    ok = not bad and not any(mutants)
    report("SD1", ok, f"sprint_data.py: {len(got.splitlines()) - 1} fixture rows match the hand-checked file (older records empty, a "
           "ledger with no wave table skipped), one added measure is one added column, and the wave-end, close, filename and home text "
           f"is present; {len(mutants)} broken copies (a guessed value, a dropped measure, each text missing) all fail"
           if ok else f"{'; '.join(bad)}{'' if not any(mutants) else f'; a broken copy passed ({mutants})'}")


# ── KP1 · sprint targets: used only once approved, met or missed per measure, a miss is a lesson, seen twice a proposal ─
SPRINT_TARGETS_TEXT = (("templates.md", "## Sprint targets"),
                       ("templates.md", "**A target is used only once approved**"),
                       ("templates.md", "`#### 🎯 Targets`"),
                       ("templates.md", "missed its target"),
                       ("execute.md", "**Targets:** when the project has approved targets"),
                       ("close.md", "| Handover report | Targets section |"))


def sprint_targets_text_problems(files):
    return [f"{name} lacks {want!r}" for name, want in SPRINT_TARGETS_TEXT if want not in files[name]]


def sprint_targets_outputs(data, targ, rows, waves):
    """The four outputs the script gives on the fixture: autumn wave 2, the whole of autumn, spring wave 1, the proposals."""
    return {"wave": targ.render(waves, rows, "autumn", 2), "sprint": targ.render(waves, rows, "autumn"),
            "spring-wave": targ.render(waves, rows, "spring", 1), "propose": targ.propose(waves, rows)}


def check_sprint_targets():
    import importlib.util
    s = PLUGINS / "bandit-dev" / "skills" / "sprint"
    sys.path.insert(0, str(s / "scripts"))
    spec = importlib.util.spec_from_file_location("sprint_targets", s / "scripts" / "sprint_targets.py")
    targ = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(targ)
    data = targ.sprint_data
    notes = data.load_notes(notes_fixture("SprintData"))
    note = next(n["text"] for n in notes["notes"] if n["title"] == "garden-sprint-targets")
    rows, problems = targ.parse_targets(note)
    waves, _ = data.collect(notes, "garden")
    got = sprint_targets_outputs(data, targ, rows, waves)
    bad = list(problems)
    for name, text in got.items():
        want = (ROOT / "tests" / "fixture-expected" / f"sprint-targets-{name}.md").read_text(encoding="utf-8")
        if text != want:
            bad.append(f"the {name} output differs from tests/fixture-expected/sprint-targets-{name}.md")
    if "full_check_runs" in got["wave"] + got["sprint"] or "tokens_new_k" in got["wave"] + got["sprint"]:
        bad.append("a proposed target, or one approved with no date and words, was used")
    if "seen 2×" not in got["sprint"] or "Seen twice" not in got["sprint"]:
        bad.append("the same miss in two waves is not a lesson seen twice with a proposed change")
    if "seen 1×" not in got["spring-wave"] or "Seen twice" in got["spring-wave"]:
        bad.append("a single miss is not a lesson seen once")
    unusable = targ.parse_targets(note.replace("| time_min | 30 | at most |", "| time_min | 30 | sideways |"))[1]
    unknown = targ.parse_targets(note.replace("| time_min |", "| not_a_measure |"))[1]
    fixed = targ.parse_targets(note.replace("| debug_lines |", "| cards |"))[1]
    if not (unusable and unknown and fixed):
        bad.append("a row with a wrong direction, an unknown measure or a measure that cannot carry a target is accepted")
    files = {n: (s / "references" / n).read_text(encoding="utf-8") for n in ("execute.md", "close.md", "templates.md")}
    bad += sprint_targets_text_problems(files)
    # Both ways: a script that uses a proposed target, or an approved one with no words, must differ from the expected outputs.
    loose = [{**r, "status": "approved", "approved": "2026-11-08", "words": "x"} if r["status"] == "proposed" else r for r in rows]
    unworded = [{**r, "words": ""} if r["measure"] == "time_min" else r for r in rows]
    flipped = [{**r, "direction": "at least"} if r["measure"] == "time_min" else r for r in rows]
    mutants = [sprint_targets_outputs(data, targ, m, waves) == got for m in (loose, unworded, flipped)]
    mutants += [not sprint_targets_text_problems({**files, n: files[n].replace(w, "")}) for n, w in SPRINT_TARGETS_TEXT]
    ok = not bad and not any(mutants)
    report("KP1", ok, "sprint_targets.py: the wave block, the sprint table, the single-wave block and the proposals match the hand-checked "
           "files; a proposed target and an approved one without date and words are never used; the same miss in two waves is a lesson seen "
           f"twice with a proposed change; a wrong row is refused; the text is present; {len(mutants)} broken copies (a proposed target "
           "used, an approved one with no words, a flipped direction, each text missing) all fail"
           if ok else f"{'; '.join(bad)}{'' if not any(mutants) else f'; a broken copy passed ({mutants})'}")


# ── NA1 · the sprint helper never tells an executor to decide and continue without asking ─
NO_ASK_RE = re.compile(r"conservative\s+reading|cautious\s+reading|do(?:n['’]t|\s+not)\s+ask(?:\s+any)?\s+questions"
                       r"|never\s+ask\s+the\s+user|decide\s+(?:and\s+(?:continue|proceed)|alone)", re.I)
HISTORY_RE = re.compile(r"^- Sprint \d{4}-w\d+", re.M)  # a gotcha's dated history line quotes the old wording


def no_ask_hits(text):
    """Matches across hard line wraps; a dated gotcha history paragraph is skipped."""
    paras = [p for p in re.split(r"\n(?=- |\n)", text) if not HISTORY_RE.match(p.strip())]
    return [m.group(0) for p in paras for m in NO_ASK_RE.finditer(" ".join(p.split()))]


def check_no_decide_and_continue():
    roots = [PLUGINS / "bandit-dev" / "skills" / "sprint", PLUGINS / "bandit-dev" / "agents"]
    files = [f for r in roots for f in sorted(r.rglob("*.md"))]
    hits = [f"{f.relative_to(ROOT)}: {h!r}" for f in files for h in no_ask_hits(f.read_text(encoding="utf-8"))]
    cases = [("Do not ask questions; take the\nconservative reading.", 2), ("Don’t ask questions.", 1),
             ("Then decide and proceed.", 1), ("You may decide alone.", 1),
             ("autonomy (no questions about what the Spec, the plan or the project's rules already answer)", 0),
             ("- Sprint 2026-w44-e: the prompt said \"do not ask questions\" → fixed.", 0)]
    bad_cases = [c for c, n in cases if len(no_ask_hits(c)) != n]
    ok = not hits and not bad_cases
    report("NA1", ok, f"no 'decide and continue' wording in {len(files)} sprint and agent files ({len(cases)} self-test cases)"
           if ok else f"tells the executor to decide alone: {'; '.join(hits + bad_cases)} — a gap with no "
           "convention stops that card and asks (execute.md → Needs a decision)")


# ── SP9 · the sprint checker holds a sprint kept in the app to its plan steps and waves (fixtures) ─
def check_sp9():
    script = PLUGINS / "bandit-dev" / "skills" / "sprint" / "scripts" / "check_sprint.py"
    good = run_script(script, "--notes", notes_fixture("Record"))
    bad = run_script(script, "--notes", notes_fixture("RecordBad"))
    want = ("step 3 (Close the open questions) is marked done with no evidence",
            "Wave 2 is done while Wave 1, which it depends on, is not", "Wave 2 names GA-3",
            "missing garden-sprint-summer-plan (a note tagged sprint-summer)")
    # Record also holds a sprint still in planning (no plan or prompt yet), which must pass;
    # RecordBad's planning sprint has step 7 done with no plan, which must fail SP1.
    ok = good[0] == 0 and bad[0] == 1 and all(w in bad[1] for w in want) and bad[1].count("\n- ") == 4
    report("SP9", ok, "check_sprint passes a record sprint's steps and waves, refuses a step with no evidence, "
           "a wave done before a wave it depends on, a card outside the table, and a plan missing after step 7; a sprint still in planning passes (SP1, SP9, SP10)"
           if ok else f"fixtures: good → {good[0]} {good[1][-120:]!r}; bad → {bad[0]} {bad[1][-200:]!r}")


# ── GW1 · no stop hook holds a turn for a background agent: the verdict rule is the wave's own step (BM-40) ─
def check_gate_wait():
    s = PLUGINS / "bandit-dev" / "skills" / "sprint"
    transcript = ROOT / "tests" / "fixture-gate" / "gate-running.jsonl"   # a code review launched, no notice yet
    hooks = json.loads((PLUGINS / "bandit-dev" / "hooks" / "hooks.json").read_text(encoding="utf-8"))["hooks"]
    running = [{"id": g, "type": "subagent", "status": "running", "agent_type": g}
               for g in ("code-reviewer", "ui-verifier", "general-purpose")]
    bad, ran = [], 0
    with tempfile.TemporaryDirectory() as d:
        env = {k: v for k, v in os.environ.items() if k not in ("MYNOTES_DIR", "CLAUDE_PROJECT_DIR")}
        env.update(HOME=d, CLAUDE_PROJECT_DIR=d)
        for event in ("Stop", "SubagentStop"):
            for h in (h for m in hooks.get(event, []) for h in m.get("hooks", [])):
                found = re.search(r'/scripts/(\w+\.py)"((?: --[\w-]+)*)', h.get("command", ""))
                if h.get("type") != "command" or not found:
                    bad.append(f"a {event} hook this rule cannot run: {str(h)[:60]}")
                    continue
                payload = {"hook_event_name": event, "session_id": "gw1", "cwd": d, "transcript_path": str(transcript),
                           "agent_transcript_path": str(transcript), "agent_type": "general-purpose",
                           "background_tasks": running}
                r = subprocess.run([sys.executable, "-B", str(s / "scripts" / found.group(1)), *found.group(2).split()],
                                   input=json.dumps(payload), capture_output=True, text=True, env=env, cwd=d)
                ran += 1
                if r.returncode != 0:
                    bad.append(f"{found.group(1)} on {event} holds a turn while an agent runs (exit {r.returncode})")
    if (s / "scripts" / "gate_wait.py").exists():
        bad.append("scripts/gate_wait.py is back")
    texts = {n: " ".join((s / "references" / n).read_text(encoding="utf-8").split()) for n in ("execute.md", "templates.md", "run.md")}
    bad += [f"execute.md lacks {w!r}" for w in ("**Nothing ahead of a gate's verdict.**", "may end its turn",
                                                 "**Right after its merge**") if w not in texts["execute.md"]]
    for name, text in texts.items():
        bad += [f"{name} still says {w!r}" for w in ("never ends its turn with a gate", "no end of the turn while a gate",
                                                     "gate wait hook", "gate_wait") if w in text]
    report("GW1", not bad, "; ".join(bad[:4]) + " (BM-40)" if bad else
           f"no stop hook waits for an agent: each of the {ran} Stop and SubagentStop hooks lets a turn end with a code "
           "review, a browser check and a wave agent running in the background; execute keeps the rule as the wave's own "
           "step (nothing ahead of a gate's verdict, the chat may end its turn) and writes the ledger line right after each merge")


# ── RG1 · the release guard: notes before the bump, nothing after the tag, a green CI run before deploy ─
def check_release_guard():
    s = PLUGINS / "bandit-dev" / "skills" / "sprint"
    script = s / "scripts" / "release_guard.py"
    app = ROOT / "tests" / "fixture-app"
    bad = []
    got, out = run_script(script, "--file", str(app / "bandit.notes-after-bump.yaml"), "lint", cwd=ROOT)
    if got != 4 or "step 2 writes the release notes after the bump (step 1)" not in out:
        bad.append(f"notes after the bump → {got} {out[-120:]!r}")
    got, out = run_script(script, "--file", str(ROOT / "bandit.yaml"), "lint", cwd=ROOT)
    if got != 0:
        bad.append(f"this repo's own recipe refused: {out[-120:]!r}")
    with tempfile.TemporaryDirectory() as d:
        base = Path(d)
        env = clean_env()
        g = lambda repo, *a: subprocess.run(["git", "-C", str(repo), "-c", "user.email=t@t", "-c", "user.name=t", *a],  # noqa: E731
                                            capture_output=True, text=True, check=True, env=env)
        remote, repo = base / "origin.git", base / "app"
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(remote)], check=True, capture_output=True)
        repo.mkdir()
        g(repo, "init", "-q", "-b", "development")
        (repo / "ci-ok").write_text("1")
        (repo / "bandit.yaml").write_text(
            "verify: 'true'\nbranches: { trunk: development, deploy: main }\nrelease: [git tag v1.0.0, push]\n"
            "release_checks:\n  ci: test -f ci-ok\n  version: echo running 1.0.0\n")
        g(repo, "add", "-A")
        g(repo, "commit", "-qm", "start")
        g(repo, "remote", "add", "origin", str(remote))
        g(repo, "push", "-q", "origin", "development:main")
        state = base / "state.json"
        rg = lambda *a: run_script(script, "--file", str(repo / "bandit.yaml"), "--state", str(state), *a, cwd=repo)  # noqa: E731
        steps = [("start",), ("before", "1")]
        results = [rg(*a) for a in steps]
        (repo / "VERSION").write_text("1.0.0")          # step 1: the bump commits and tags, as npm version does
        g(repo, "add", "-A")
        g(repo, "commit", "-qm", "1.0.0")
        g(repo, "tag", "v1.0.0")
        results.append(rg("after", "1"))
        (repo / "late.md").write_text("notes after the tag")
        g(repo, "add", "-A")
        g(repo, "commit", "-qm", "late notes")
        moved = rg("before", "2")
        g(repo, "reset", "-q", "--hard", "v1.0.0")
        level = rg("before", "2")
        g(repo, "push", "-q", "origin", "development:main")   # step 2: the deploy push
        results.append(rg("after", "2"))
        (repo / "ci-ok").unlink()
        red = rg("before", "3")
        no_ci = base / "no-ci.yaml"     # BM-30: a release with no CI run says so; the push needs no CI watch
        no_ci.write_text("verify: 'true'\nbranches: { trunk: development, deploy: main }\nrelease: [git tag v1.0.0, push]\n"
                         "release_checks:\n  no_ci: the release steps run verify before the push\n")
        shutil.copy(state, base / "state-no-ci.json")
        nci = run_script(script, "--file", str(no_ci), "--state", str(base / "state-no-ci.json"), "before", "3", cwd=repo)
        no_ci.write_text(no_ci.read_text().replace("release_checks:", "release_checks:\n  ci: 'true'"))
        both = run_script(script, "--file", str(no_ci), "--state", str(base / "state-no-ci.json"), "before", "3", cwd=repo)
        no_ci.write_text(no_ci.read_text().replace("  no_ci: the release steps run verify before the push\n", ""))
        (repo / "ci-ok").write_text("1")
        green = rg("before", "3")
        final = rg("final", "1.0.0")
        wrong = rg("final", "2.0.0")
    if any(r[0] != 0 for r in results):
        bad.append(f"start/after refused: {[r[1][-80:] for r in results if r[0]]}")
    if moved[0] != 4 or "late notes" not in moved[1]:
        bad.append(f"a commit after the tag → {moved[0]} {moved[1][-100:]!r}")
    if level[0] != 0:
        bad.append(f"the trunk at the tag → {level[0]} {level[1][-100:]!r}")
    if red[0] != 5:
        bad.append(f"a red CI run after the push → {red[0]} {red[1][-100:]!r}")
    if nci[0] != 0 or "has no CI run: the release steps run verify before the push" not in nci[1]:
        bad.append(f"a recipe with no CI (no_ci) after the push → {nci[0]} {nci[1][-100:]!r}")
    if both[0] != 3 or "names both" not in both[1]:
        bad.append(f"a recipe naming ci and no_ci → {both[0]} {both[1][-100:]!r}")
    if green[0] != 0 or final[0] != 0 or wrong[0] != 5:
        bad.append(f"green CI → {green[0]}; final 1.0.0 → {final[0]}; final 2.0.0 → {wrong[0]}")
    rel = " ".join((s / "references" / "release.md").read_text(encoding="utf-8").split())
    bad += [f"release.md lacks {w!r}" for w in ("release_guard.py lint", "release_guard.py --state {file} start",
                                                "so no deploy step runs before a green build",
                                                "`release_checks.no_ci`",
                                                "release_guard.py --state {file} final {version}") if w not in rel]
    report("RG1", not bad, "; ".join(bad[:4]) + " (BB-465)" if bad else
           "release guard: notes after the bump refused by name, this repo's recipe passes; on a scratch repo a commit "
           "after the tag stops the release, a red CI run after the deploy push stops it, a green one lets it go on, a "
           "recipe saying it has no CI (no_ci) goes on with that line, one naming both is refused, "
           "and the running version is checked; release.md runs it around every step")


# ── Y1 · the recipe reader refuses a missing key and a wrong migration tail (fixtures) ────
def check_recipe():
    script = PLUGINS / "bandit-dev" / "skills" / "sprint" / "scripts" / "recipe.py"
    app = ROOT / "tests" / "fixture-app"
    cases = [
        (("require", "verify", "branches.trunk", "branches.deploy", "release", "migrations.dir",
          "migrations.check", "staging.refresh"), 0, "present"),
        (("check-tail", "0002"), 0, "matches"),
        (("check-tail", "0003"), 4, "the plan names 0003"),
        (("--file", "bandit.missing-key.yaml", "check-tail", "0002"), 3, "missing key `migrations.check`"),
        (("--file", "bandit.no-migrations.yaml", "tail"), 0, "none"),
        (("--file", "bandit.no-migrations.yaml", "check-tail", "none"), 0, "matches"),
        (("--file", "bandit.no-migrations.yaml", "opt", "staging.refresh"), 0, "none"),
        (("opt", "staging.refresh"), 0, "echo staging refresh"),
        (("opt", "staging.commit"), 0, "echo 1a2b3c4"),
        (("opt", "staging.after_push"), 0, "show"),
        (("--file", "bandit.testdata-owner.yaml", "opt", "staging.commit"), 0, "none"),
        (("--file", "bandit.testdata-owner.yaml", "opt", "staging.after_push"), 0, "none"),
        (("--file", "bandit.no-migrations.yaml", "opt", "staging.commit"), 0, "none"),
        (("--file", "bandit.staging-branch.yaml", "opt", "staging.branch"), 0, "staging"),
        (("--file", "bandit.staging-branch.yaml", "opt", "staging.refresh"), 0, "pull origin/staging"),
        (("opt", "staging.branch"), 0, "none"),
        (("--file", "bandit.no-migrations.yaml", "opt", "staging.branch"), 0, "none"),
        (("opt", "staging.switch_on"), 0, "echo on {switch}"),
        (("--file", "bandit.staging-branch.yaml", "opt", "staging.switch_on"), 0, "none"),
        (("get", "testdata.schema"), 0, "schema.sql"),
        (("--file", "bandit.no-migrations.yaml", "opt", "testdata.schema"), 0, "none"),
        (("--file", "bandit.missing-key.yaml", "require", "release", "branches.trunk", "branches.deploy"), 0, "present"),
        (("get", "testdata.owner.table"), 3, "missing key `testdata.owner.table`"),
        (("opt", "testdata.owner.table"), 0, "none"),
        (("--file", "bandit.testdata-owner.yaml", "opt", "testdata.owner.table"), 0, "teams"),
        (("opt", "release_checks.ci"), 0, "none"),
        (("opt", "handover.board"), 2, "is not optional"),
        (("opt", "guard.credentials.block"), 0, "set-password"),
        (("--file", "bandit.no-migrations.yaml", "opt", "guard.credentials.block"), 0, "none"),
        (("opt", "stop.close"), 0, "the fixture's close step"),
        (("--file", "bandit.no-migrations.yaml", "opt", "stop.paths"), 0, "none"),
    ]
    bad = []
    for args, code, text in cases:
        got, out = run_script(script, *args, cwd=app)
        if got != code or text not in out:
            bad.append(f"{' '.join(args)} → {got} {out[-100:]!r}")
    report("Y1", not bad, "; ".join(bad) or f"recipe.py: {len(cases)} fixture cases (keys, tail, refusal by name, optional sections)")


# ── Y2 · the shipped contract lists every key the plugin reads, once ─────────
def y2_errors(keys, contract, readers):
    """keys: recipe.py KEYS · contract: the contract file's text · readers: {name: text} of plugin files."""
    section = contract.split("## 🗝️ Keys", 1)[-1].split("\n## ", 1)[0]
    listed = [m.group(1) for m in re.finditer(r"^\| `([a-z_]+(?:\.[a-z_]+)*)` \|", section, re.M)]
    errors = [f"`{k}` listed {listed.count(k)}×" for k in sorted(set(listed)) if listed.count(k) > 1]
    errors += [f"`{k}` in KEYS, not in the contract" for k in sorted(set(keys) - set(listed))]
    errors += [f"`{k}` in the contract, not in KEYS" for k in sorted(set(listed) - set(keys))]
    tops = {k.split(".")[0] for k in keys}
    read = set()
    for name, text in readers.items():
        if name.endswith(".md"):
            for m in re.finditer(r"recipe\.py (?:--file \S+ )?(?:get|opt|require) ([a-z_. ]+)", text):
                read |= {(name, k) for k in m.group(1).split() if "." in k or k in tops}
        else:
            read |= {(name, m.group(1)) for m in re.finditer(r"[\"']([a-z_]+(?:\.[a-z_]+)+)[\"']", text)
                     if m.group(1).split(".")[0] in tops}
    errors += [f"{n} reads `{k}`, not in KEYS" for n, k in sorted(read) if k not in keys]
    return errors


def check_contract():
    import importlib.util
    sprint = PLUGINS / "bandit-dev" / "skills" / "sprint"
    contract = sprint / "references" / "bandit-yaml.md"
    if not contract.exists():
        return report("Y2", False, "plugins/bandit-dev/skills/sprint/references/bandit-yaml.md missing")
    spec = importlib.util.spec_from_file_location("recipe", sprint / "scripts" / "recipe.py")
    recipe = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(recipe)
    keys, text = recipe.KEYS, contract.read_text(encoding="utf-8")
    readers = {str(f.relative_to(PLUGINS)): f.read_text(encoding="utf-8")
               for f in sorted((PLUGINS / "bandit-dev").rglob("*"))
               if f.is_file() and f.suffix in (".md", ".py") and f.name != "recipe.py" and "__pycache__" not in f.parts}
    errors = y2_errors(keys, text, readers)
    # The rule must fail on a row dropped from the table, and on a reader of an unlisted key.
    dropped = text.replace("| `verify` |", "| verify |", 1)
    if not y2_errors(keys, dropped, readers) or not y2_errors(keys, text, {"x.md": "`recipe.py get branches.nope`"}):
        errors.append("self-test: Y2 did not fail on a dropped row or an unlisted reader key")
    # The app's proposed recipe in docs/bandit-yaml.md must itself be a recipe the reader can load.
    example = re.search(r"```yaml\n(.*?)```", (ROOT / "docs" / "bandit-yaml.md").read_text(encoding="utf-8"), re.S)
    try:
        if not example or not isinstance(recipe.parse_text(example.group(1)), dict):
            errors.append("docs/bandit-yaml.md has no yaml example")
    except recipe.RecipeError as e:
        errors.append(f"docs/bandit-yaml.md example: {e}")
    report("Y2", not errors, "; ".join(errors) or f"contract lists the {len(keys)} keys once; every key "
           f"read in {len(readers)} plugin files is listed; the app's example parses")


def clean_env(**extra):
    """os.environ without git's own variables: under the pre-commit hook GIT_INDEX_FILE and GIT_DIR point
    at this repo, and a fixture's git command would write into its index."""
    return {**{k: v for k, v in os.environ.items() if not k.startswith("GIT_")}, **extra}


def run_hook(script, payload, project, env_extra=None):
    env = clean_env(CLAUDE_PROJECT_DIR=str(project), **(env_extra or {}))
    r = subprocess.run([sys.executable, "-B", str(script)], input=json.dumps(payload),
                       capture_output=True, text=True, env=env)
    return r.returncode, (r.stdout + r.stderr).strip()


# ── CG1 · the credential guard refuses a credential write and lets the allowed dev login run ───────
def check_credential_guard():
    import shutil as sh
    import tempfile
    script = PLUGINS / "bandit-dev" / "skills" / "sprint" / "scripts" / "credential_guard.py"
    fixture = ROOT / "tests" / "fixture-app" / "bandit.yaml"
    bash = lambda c: {"tool_name": "Bash", "tool_input": {"command": c}}  # noqa: E731
    bad = []
    with tempfile.TemporaryDirectory() as d:
        on, off, none, broken, broad = (Path(d) / n for n in ("on", "off", "none", "broken", "broad"))
        for p in (on, off, none, broken, broad):
            p.mkdir()
        sh.copy(fixture, on / "bandit.yaml")
        (off / "bandit.yaml").write_text("verify: 'true'\nbranches: { trunk: a, deploy: b }\nrelease: [x]\n")
        (broken / "bandit.yaml").write_text("guard:\n  credentials: [unclosed\n")
        (broad / "bandit.yaml").write_text("guard:\n  credentials:\n    block: ['(?i)password_hash\\s*=']\n"
                                           "    allow: ['python3 .*']\n")
        cases = [
            (on, "psql -c \"UPDATE users SET password_hash = 'x'\"", 2, "guard.credentials.block"),
            (on, "python3 scripts/set-password.py someone", 2, "set-password"),
            (on, "python3 scripts/set-dev-passwords.py", 0, ""),
            (on, "python3 scripts/set-dev-passwords.py; psql -c 'update u set password_hash = 1'", 2, "Blocked"),
            (broad, "python3 x.py && psql -c 'update u set password_hash = 1'", 2, "Blocked"),
            (on, "git status", 0, ""),
            (off, "psql -c 'update u set password_hash = 1'", 0, ""),
            (none, "psql -c 'update u set password_hash = 1'", 0, ""),
            (broken, "git status", 2, "cannot read bandit.yaml"),
        ]
        for project, command, code, text in cases:
            got, out = run_hook(script, bash(command), project)
            if got != code or text not in out:
                bad.append(f"{project.name}: {command[:40]!r} → {got} {out[-90:]!r}")
    report("CG1", not bad, "; ".join(bad) or f"credential guard: {len(cases)} fixture cases (refused with the "
           "reason, allowed dev login runs, chained and broad-allow writes refused, off without a section, "
           "fails closed on a broken recipe)")


# ── SG1 · the stop gate holds a chat with uncommitted implementation changes, not a clean or docs-only one ─
def check_stop_gate():
    import tempfile
    script = PLUGINS / "bandit-dev" / "skills" / "sprint" / "scripts" / "stop_gate.py"
    bad = []
    with tempfile.TemporaryDirectory() as d:
        repo = Path(d) / "repo"
        (repo / "src").mkdir(parents=True)
        (repo / "docs").mkdir()
        recipe_text = "verify: 'true'\nstop:\n  paths: [src]\n  close: /close-round\n"
        (repo / "bandit.yaml").write_text(recipe_text)
        (repo / "src" / "a.py").write_text("a = 1\n")
        (repo / "docs" / "x.md").write_text("x\n")
        git = lambda *a: subprocess.run(["git", "-C", str(repo), "-c", "user.email=t@t", "-c", "user.name=t", *a],  # noqa: E731
                                        capture_output=True, text=True, check=True, env=clean_env())
        git("init", "-q")
        git("add", "-A")
        git("commit", "-qm", "start")

        def transcript(name, *tools):
            t = Path(d) / f"{name}.jsonl"
            t.write_text("".join(json.dumps({"type": "assistant", "message": {"content": [
                {"type": "tool_use", "name": n, "input": i}]}}) + "\n" for n, i in tools))
            return str(t)

        def case(label, code, text="", **payload):
            got, out = run_hook(script, payload, repo)
            if got != code or text not in out:
                bad.append(f"{label} → {got} {out[-90:]!r}")

        case("clean tree", 0)
        (repo / "docs" / "x.md").write_text("y\n")
        case("docs-only change", 0)
        (repo / "src" / "a.py").write_text("a = 2\n")
        case("src change", 2, "/close-round")
        case("src change names the exception", 2, "the one Stop hook that blocks")
        case("src change, stop_hook_active", 0, stop_hook_active=True)
        agent = ("Agent", {"prompt": "wave"})
        case("src change by a background agent", 0, transcript_path=transcript("t1", agent))
        case("own edit, absolute path", 2, "src/a.py",
             transcript_path=transcript("t2", ("Task", {}), ("Edit", {"file_path": str(repo / "src" / "a.py")})))
        git("add", "-A")
        git("commit", "-qm", "two")
        git("mv", "src/a.py", "src/b.py")
        case("own rename, relative path", 2, "src/b.py",
             transcript_path=transcript("t3", agent, ("Write", {"file_path": "src/b.py"})))
        (repo / "bandit.yaml").write_text("verify: 'true'\n")
        case("no stop section", 0)
        (repo / "bandit.yaml").write_text("stop:\n  paths: [unclosed\n")
        case("broken recipe", 0, "not checked")
        (repo / "bandit.yaml").write_text(recipe_text)
        case("no transcript, rename staged", 2, "src/b.py")
    report("SG1", not bad, "; ".join(bad) or "stop gate: 11 fixture cases (src change held with the close step and named as the one Stop hook that blocks, "
           "clean and docs-only pass, a background agent's files pass, own edits by absolute path and rename "
           "held, stop_hook_active, no section and a broken recipe pass)")


# ── DG1 · a card made to block another tells the session which gate sub-task it owes ─────────────
def check_dependency_gate():
    script = PLUGINS / "bandit-dev" / "skills" / "sprint" / "scripts" / "dependency_gate.py"
    ok_text = [{"type": "text", "text": json.dumps({"ok": True, "applied": 1, "results": [{"ok": True, "shortId": "XY-9"}]})}]
    link = {"tool_name": "mcp__board__link_tasks", "tool_input": {"blockerTaskId": "AB-1", "blockedTaskId": "AB-2"},
            "tool_response": {"ok": True}}
    create = lambda item, resp=ok_text: {"tool_name": "mcp__other_board__create_tasks",  # noqa: E731
                                         "tool_input": {"items": [item]}, "tool_response": resp}
    cases = [
        ("link", link, ["AB-1 now blocks AB-2", "Skip if a gate for this blocker already exists"]),
        ("refused link", {**link, "tool_response": {"ok": False, "code": "CYCLE"}}, None),
        ("create blockedBy", create({"title": "New", "dependencies": {"blockedBy": ["AB-1"]}}), ["AB-1 now blocks XY-9"]),
        ("create blocks", create({"title": "New", "dependencies": {"blocks": ["AB-3"]}}), ["XY-9 now blocks AB-3"]),
        ("create a design card", create({"title": "Design: New screen", "dependencies": {"blocks": ["AB-4"]}}),
         ["XY-9 (a design card) now blocks AB-4", "the design handover is linked and approved", "before AB-4 gets stage/spec"]),
        ("create with its gate", create({"title": "New", "dependencies": {"blockedBy": ["AB-1"]},
                                         "subtasks": ["Build it", "Gate: AB-1 delivered (the API) before deploy"]}), None),
        # A card titled `Sprint …` is a card like any other (BM-17).
        ("card titled Sprint", create({"title": "Sprint 2026-w01", "dependencies": {"blockedBy": ["AB-1", "AB-2"]}}),
         ["AB-1 now blocks XY-9", "AB-2 now blocks XY-9"]),
        ("refused create", create({"title": "New", "dependencies": {"blockedBy": ["AB-1"]}},
                                  {"ok": True, "results": [{"ok": False, "code": "CYCLE"}]}), None),
        ("no link", create({"title": "New"}), None),
        ("another tool", {**link, "tool_name": "mcp__board__update_tasks"}, None),
        ("link to a sprint", {**link, "tool_input": {"blockerTaskId": "AB-1", "blockedSprintId": "sp-2"}},
         ["AB-1 now blocks sprint sp-2", "ledger, section Gates"]),
        ("create blocked by a sprint", create({"title": "New", "dependencies": {"blockedBySprints": ["sp-1"]}}),
         ["sprint sp-1 now blocks XY-9: add to XY-9 a sub-task"]),
        # A lands-after link only orders two cards (BM-22): no gate, no notice; a blocker link given the default kind still has one.
        ("lands-after link", {**link, "tool_input": {"blockerTaskId": "AB-1", "blockedTaskId": "AB-2", "kind": "lands_after"}}, None),
        ("blocks link named", {**link, "tool_input": {"blockerTaskId": "AB-1", "blockedTaskId": "AB-2", "kind": "blocks"}},
         ["AB-1 now blocks AB-2"]),
        ("create lands after", create({"title": "New", "dependencies": {"landsAfter": ["AB-1"], "landsBefore": ["AB-5"]}}), None),
    ]
    bad = []
    for label, payload, want in cases:
        r = subprocess.run([sys.executable, "-B", str(script)], input=json.dumps(payload), capture_output=True, text=True)
        if r.returncode != 0:
            bad.append(f"{label} → exit {r.returncode}")
            continue
        if want is None:
            if r.stdout.strip():
                bad.append(f"{label} → notice {r.stdout[:80]!r}, expected silence")
            continue
        try:
            out = json.loads(r.stdout)["hookSpecificOutput"]
        except (ValueError, KeyError, TypeError):
            bad.append(f"{label} → no hookSpecificOutput: {r.stdout[:80]!r}")
            continue
        missing = [w for w in want if w not in out.get("additionalContext", "")]
        if out.get("hookEventName") != "PostToolUse" or missing:
            bad.append(f"{label} → missing {missing or out.get('hookEventName')}")
    report("DG1", not bad, "; ".join(bad) or f"dependency gate: {len(cases)} fixture payloads (notice in the "
           "session's context naming the blocked card or sprint and the skip line; silent on refusals, a created card "
           "with its gate, a lands-after link and other tools; a card titled Sprint … gets its notice like any card)")


# ── SB1 · a card gets its build steps before its Technical plan, a sprint's cards before the commit (BB-451, BM-48) ─
def check_subtask_gate():
    import tempfile
    sprint = PLUGINS / "bandit-dev" / "skills" / "sprint"
    script = sprint / "scripts" / "subtask_gate.py"
    bad = []
    hooks = json.loads((PLUGINS / "bandit-dev" / "hooks" / "hooks.json").read_text(encoding="utf-8"))
    pre = [(e.get("matcher", ""), h.get("command", "")) for e in hooks["hooks"].get("PreToolUse", [])
           for h in e.get("hooks", [])]
    if not any("subtask_gate.py" in c and all(t in m for t in ("manage_sprints", "update_tasks", "create_tasks"))
               for m, c in pre):
        bad.append("hooks.json: no PreToolUse hook runs subtask_gate.py on manage_sprints, update_tasks and create_tasks")
    plan = " ".join((sprint / "references" / "plan.md").read_text(encoding="utf-8").split())
    if not re.search(r"\*\*first\*\* write its \*\*build steps\*\*.*?\*\*Only then\*\* fill the card's `Technical plan`", plan):
        bad.append("plan.md step 7: the build steps are not written before the Technical plan")
    if "def record_path" in script.read_text(encoding="utf-8"):
        bad.append("subtask_gate.py has its own record_path: it uses the completion gate's, one function for both")

    def card(short, uid, subtasks=(), title="Build it", completed=False, sprint=None):
        return {"id": uid, "shortId": short, "title": title, "completed": completed, "sprint": sprint,
                "subtasks": [{"id": f"s{i}", "title": t, "completed": False} for i, t in enumerate(subtasks)]}

    def chat(name, *calls, where=None):
        """A recorded chat: each call is (tool, input, answer); `where` is the file's path when it is not the default."""
        lines = []
        for i, (tool, given, answer) in enumerate(calls):
            lines.append({"type": "assistant", "message": {"content": [
                {"type": "tool_use", "id": f"t{i}", "name": f"mcp__board__{tool}", "input": given}]}})
            lines.append({"type": "user", "message": {"content": [
                {"type": "tool_result", "tool_use_id": f"t{i}", "content": [{"type": "text", "text": json.dumps(answer)}]}]}})
        path = Path(where or Path(d) / f"{name}.jsonl")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("".join(json.dumps(x) + "\n" for x in lines))
        return str(path)

    read_sprint = ("get_sprints", {"sprintId": "sp-1"}, {"id": "sp-1", "cards": [
        {"id": "u-1", "shortId": "AB-1", "title": "Build it", "completed": False},
        {"id": "u-2", "shortId": "AB-2", "title": "Debug: sprint one", "completed": False},
        {"id": "u-3", "shortId": "AB-3", "title": "Old one", "completed": True}]})
    bare = ("get_task", {"taskId": "AB-1"}, card("AB-1", "u-1"))
    add = lambda title, ok=True: ("manage_subtasks", {"action": "add", "taskId": "u-1", "title": title},  # noqa: E731
                                  {"ok": ok} if ok else {"ok": False, "code": "NOT_FOUND"})
    commit = {"tool_name": "mcp__board__manage_sprints",
              "tool_input": {"action": "move", "sprintId": "sp-1", "status": "ready_to_execute"}}
    filled = "<h2>Spec</h2><p>x</p><h2>Technical plan</h2><p>Plan note: p.md. Branch: fix/a.</p>"
    plan_write = lambda ref, desc=filled: {"tool_name": "mcp__board__update_tasks",  # noqa: E731
                                           "tool_input": {"items": [{"taskId": ref, "description": desc}]}}
    create = lambda **item: {"tool_name": "mcp__board__create_tasks",  # noqa: E731
                             "tool_input": {"items": [{"title": "New", "description": filled, **item}]}}
    in_sprint = ("get_task", {"taskId": "AB-1"}, card("AB-1", "u-1", sprint={"id": "sp-1", "name": "one"}))
    with_steps = ("get_task", {"taskId": "AB-1"}, card("AB-1", "u-1", ["Write the query"]))
    with tempfile.TemporaryDirectory() as d:
        main = chat("main")
        chat("sub", with_steps, where=Path(main[:-6]) / "subagents" / "agent-a1.jsonl")
        cases = [
            ("commit, a card with no sub-task", 2, "AB-1: no build step", commit, chat("c1", read_sprint, bare)),
            ("commit asks for check lines", 2, "then its check lines last", commit, chat("c1b", read_sprint, bare)),
            ("commit after a build step was added", 0, "", commit, chat("c2", read_sprint, bare, add("Write the query"))),
            ("commit with only a gate and the approval line", 2, "AB-1: no build step", commit,
             chat("c3", read_sprint, bare, add("Tested and approved by you"), add("Gate: AB-9 delivered before deploy"))),
            ("commit with only check lines", 2, "AB-1: no build step", commit,
             chat("c3b", read_sprint, bare, add("Merged into the trunk"), add("Full check green"),
                  add("Code review passed, its fixes in"))),
            ("commit, a refused add does not count", 2, "AB-1: no build step", commit,
             chat("c4", read_sprint, bare, add("Write the query", ok=False))),
            ("commit, a card not read", 2, "get_task AB-1", commit, chat("c5", read_sprint)),
            ("commit, the sprint not read", 2, "get_sprints", commit, chat("c6", bare)),
            ("commit, card read with its steps (debug and completed cards skipped)", 0, "", commit,
             chat("c7", read_sprint, ("get_task", {"taskId": "u-1"}, card("AB-1", "u-1", ["Write the query"])))),
            ("commit, a card added after the read", 2, "get_task AB-4", commit,
             chat("c8", read_sprint, bare, add("Write it"), ("manage_sprints", {"action": "add_cards", "sprintId": "sp-1",
                                                                                "taskIds": ["AB-4"]}, {"ok": True}))),
            ("Technical plan for a card with no build step", 2, "its Technical plan is written only once",
             plan_write("AB-1"), chat("c9", bare)),
            ("Technical plan by uuid, steps known by short id", 0, "", plan_write("u-1"),
             chat("c10", ("get_task", {"taskId": "AB-1"}, card("AB-1", "u-1", ["Write the query"])))),
            ("Technical plan placeholder", 0, "", plan_write("AB-1", "<h2>Technical plan</h2><p>How it will be built — "
                                                                     "written once the Spec is agreed.</p>"), chat("c11", bare)),
            ("created with a Technical plan and no sub-task", 2, "New: no build step", create(), chat("c12")),
            ("created with a Technical plan and its build steps", 0, "",
             create(subtasks=["Write the query", "Tested and approved by you"]), chat("c13")),
            ("another move", 0, "", {**commit, "tool_input": {**commit["tool_input"], "status": "executing"}}, chat("c14", bare)),
            ("Technical plan by a former id (BB-482)", 0, "", plan_write("AB-T7"),
             chat("c15", ("get_task", {"taskId": "ab-t7"}, card("AB-12", "u-1", ["Write the query"])))),
            ("Technical plan by a temporary id, no build step", 2, "AB-T7: no build step", plan_write("ab-t7"),
             chat("c16", ("get_task", {"taskId": "AB-T7"}, card("AB-T7", "u-1")))),
            ("Technical plan, a card in a sprint, asks for check lines", 2, "then its check lines last",
             plan_write("AB-1"), chat("c17", in_sprint)),
            ("Technical plan, a card added to a sprint, asks for check lines", 2, "then its check lines last",
             plan_write("AB-1"), chat("c18", bare, ("manage_sprints", {"action": "add_cards", "sprintId": "sp-1",
                                                                       "taskIds": ["u-1"]}, {"ok": True}))),
            ("created in a sprint with no build step asks for check lines", 2, "then its check lines last",
             create(sprintId="sp-1"), chat("c19")),
            ("a helper's own record is read", 0, "", {**plan_write("AB-1"), "agent_id": "a1"}, main),
            ("the main record alone does not hold the helper's read", 2, "get_task AB-1", plan_write("AB-1"), main),
            ("no helper record: the main record is read", 2, "AB-1: no build step",
             {**plan_write("AB-1"), "agent_id": "zz"}, chat("c20", bare)),
        ]
        no_sprint = [(plan_write("AB-1"), chat("c21", bare)), (create(), chat("c22"))]
        for label, code, text, payload, transcript in cases:
            got, out = run_hook(script, {**payload, "transcript_path": transcript}, ROOT)
            if got != code or text not in out:
                bad.append(f"{label} → {got} {out[-100:]!r}")
        for payload, transcript in no_sprint:  # a card in no sprint: refused, never called a sprint card, no check lines
            got, out = run_hook(script, {**payload, "transcript_path": transcript}, ROOT)
            if got != 2 or "sprint card" in out or "check lines" in out or "bandit:tasks" not in out:
                bad.append(f"a card in no sprint → {got} {out[-160:]!r}")
    report("SB1", not bad, "; ".join(bad) or f"sub-task gate: registered on the board writes, plan step 7 puts the build "
           f"steps first, {len(cases) + len(no_sprint)} recorded chats (commit and Technical plan refused naming the card "
           "without a build step or not read; gate, check and approval lines and refused adds do not count; debug and "
           "completed cards skipped; check lines asked only of a card in a sprint, a card in no sprint never called a "
           "sprint card; a helper's own record read through the completion gate's record_path, the main one without it)")


# ── WG1 · no card goes to Doing, and no commit names a card, while it has no work step (BM-61) ─
def check_work_gate():
    import tempfile
    tasks = PLUGINS / "bandit" / "skills" / "tasks"
    script = tasks / "scripts" / "work_gate.py"
    bad = []
    hooks = json.loads((PLUGINS / "bandit" / "hooks" / "hooks.json").read_text(encoding="utf-8"))["hooks"]
    pre = [(e.get("matcher", ""), h.get("command", "")) for e in hooks.get("PreToolUse", []) for h in e.get("hooks", [])]
    for tool in ("update_tasks", "Bash"):
        if not any("work_gate.py" in c and tool in m for m, c in pre):
            bad.append(f"bandit hooks.json: no PreToolUse hook runs work_gate.py on {tool}")
    if set(hooks) != {"PreToolUse"}:
        bad.append(f"bandit hooks.json registers more than the work gate: {sorted(hooks)}")
    execution = " ".join((tasks / "references" / "execution.md").read_text(encoding="utf-8").split())
    if not re.search(r"\*\*The steps before the work\.\*\* Before the card goes to Doing.*?commit naming it", execution):
        bad.append("execution.md → Taking a card: no step putting the work's sub-tasks on the card before Doing and a commit")
    if "work gate refuses both (`references/execution.md` → Taking a card)" not in (tasks / "references" / "hard-rules.md").read_text(encoding="utf-8"):
        bad.append("hard-rules.md: no line pointing to the steps-before-the-work rule")

    def card(short, uid, subtasks=(), title="Build it", completed=False):
        return {"id": uid, "shortId": short, "title": title, "completed": completed,
                "subtasks": [{"id": f"s{i}", "title": t, "completed": False} for i, t in enumerate(subtasks)]}

    def chat(name, *calls, where=None):
        lines = []
        for i, (tool, given, answer) in enumerate(calls):
            lines.append({"type": "assistant", "message": {"content": [
                {"type": "tool_use", "id": f"t{i}", "name": f"mcp__board__{tool}", "input": given}]}})
            lines.append({"type": "user", "message": {"content": [
                {"type": "tool_result", "tool_use_id": f"t{i}", "content": [{"type": "text", "text": json.dumps(answer)}]}]}})
        path = Path(where or Path(d) / f"{name}.jsonl")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("".join(json.dumps(x) + "\n" for x in lines))
        return str(path)

    bare = ("get_task", {"taskId": "AB-1"}, card("AB-1", "u-1"))
    steps = ("get_task", {"taskId": "AB-1"}, card("AB-1", "u-1", ["Write the gate"]))
    add = lambda title, ok=True: ("manage_subtasks", {"action": "add", "taskId": "u-1", "title": title},  # noqa: E731
                                  {"ok": ok} if ok else {"ok": False, "code": "NOT_FOUND"})
    context = ("get_context", {}, {"boards": [{"name": "Garden", "shortPrefix": "AB"}]})
    doing = lambda ref="AB-1", state="doing": {"tool_name": "mcp__board__update_tasks",  # noqa: E731
                                               "tool_input": {"items": [{"taskId": ref, "executionState": state}]}}
    git = lambda command: {"tool_name": "Bash", "tool_input": {"command": command}}  # noqa: E731
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "msg.txt").write_text("AB-1: the gate\n")
        main = chat("main")
        chat("sub", steps, where=Path(main[:-6]) / "subagents" / "agent-a1.jsonl")
        cases = [
            ("Doing, a card with no sub-task", 2, "AB-1: no work step", doing(), chat("d1", bare)),
            ("Doing, only an approval, a gate and check lines", 2, "AB-1: no work step", doing(),
             chat("d2", bare, add("Tested and approved by you"), add("Gate: AB-9 delivered"), add("Full check green"))),
            ("Doing, a card with a work step", 0, "", doing(), chat("d3", steps)),
            ("Doing after a step was added", 0, "", doing(), chat("d4", bare, add("Write the gate"))),
            ("Doing, a refused add does not count", 2, "AB-1: no work step", doing(), chat("d5", bare, add("x", ok=False))),
            ("Doing, a card not read", 2, "get_task AB-1", doing(), chat("d6")),
            ("Doing by uuid, steps known by short id", 0, "", doing("u-1"), chat("d7", steps)),
            ("Doing, the debug card", 0, "", doing(), chat("d8", ("get_task", {"taskId": "AB-1"},
                                                                  card("AB-1", "u-1", title="Debug: sprint one")))),
            ("Doing, a completed card", 0, "", doing(), chat("d9", ("get_task", {"taskId": "AB-1"},
                                                                    card("AB-1", "u-1", completed=True)))),
            ("Doing, a card created with its steps", 0, "", doing("AB-2"),
             chat("d10", ("create_tasks", {"items": [{"title": "New", "subtasks": ["Write it"]}]},
                          {"ok": True, "results": [{"ok": True, "taskId": "u-2", "shortId": "AB-2"}]}))),
            ("Doing, a card created with no step", 2, "AB-2: no work step", doing("AB-2"),
             chat("d11", ("create_tasks", {"items": [{"title": "New"}]},
                          {"ok": True, "results": [{"ok": True, "taskId": "u-2", "shortId": "AB-2"}]}))),
            ("another move (Stand By)", 0, "", doing(state="standby"), chat("d12", bare)),
            ("a helper's own record is read", 0, "", {**doing(), "agent_id": "a1"}, main),
            ("an unreadable record", 0, "", doing(), str(Path(d) / "missing.jsonl")),
            ("commit naming a card with no step", 2, "AB-1: no work step", git('git commit -m "AB-1: the gate"'),
             chat("g1", bare)),
            ("commit naming a card with a step", 0, "", git('git commit -m "AB-1: the gate"'), chat("g2", steps)),
            ("commit naming no card", 0, "", git('git commit -m "Release 2.17.1"'), chat("g3", bare)),
            ("commit naming UTF-8, no board's prefix", 0, "", git('git commit -m "Read files as UTF-8"'), chat("g4", bare)),
            ("commit by a here-document", 2, "AB-1: no work step",
             git("git add -A && git commit -q -F - <<'EOF'\nAB-1: the gate\nEOF"), chat("g5", bare)),
            ("commit by a message file", 2, "AB-1: no work step", git("git commit -F msg.txt"), chat("g6", bare)),
            ("git -C path commit", 2, "AB-1: no work step", git('git -C repo commit -m "AB-1 done"'), chat("g7", bare)),
            ("commit naming an unread card of a known board", 2, "get_task AB-5", git('git commit -m "AB-5: next"'),
             chat("g8", context)),
            ("not a commit", 0, "", git("git log --grep AB-1"), chat("g9", bare)),
            ("commit naming the debug card", 0, "", git('git commit -m "AB-1: fix"'),
             chat("g10", ("get_task", {"taskId": "AB-1"}, card("AB-1", "u-1", title="Debug: sprint one")))),
        ]
        for label, code, text, payload, transcript in cases:
            got, out = run_hook(script, {**payload, "transcript_path": transcript, "cwd": d}, ROOT)
            if got != code or text not in out:
                bad.append(f"{label} → {got} {out[-120:]!r}")
    report("WG1", not bad, "; ".join(bad) or f"work gate in bandit, the plugin every agent loads: {len(cases)} recorded chats "
           "(a move to Doing and a git commit naming a card refused while the card has no work step or was not read; "
           "approval, gate and check lines and refused adds do not count; -m, -F file, a here-document and git -C read; "
           "a word counts as a card only with a board's prefix; debug and completed cards, other moves and an "
           "unreadable record pass); the rule in execution.md → Taking a card and the hard rules")


# ── CP1 · a card of a sprint is completed only once every one of its sub-tasks is ticked (BM-25) ─
def check_completion_gate():
    import tempfile
    sprint = PLUGINS / "bandit-dev" / "skills" / "sprint"
    script = sprint / "scripts" / "completion_gate.py"
    bad = []
    hooks = json.loads((PLUGINS / "bandit-dev" / "hooks" / "hooks.json").read_text(encoding="utf-8"))
    if not any("completion_gate.py" in h.get("command", "") and "update_tasks" in e.get("matcher", "")
               for e in hooks["hooks"].get("PreToolUse", []) for h in e.get("hooks", [])):
        bad.append("hooks.json: no PreToolUse hook runs completion_gate.py on update_tasks")

    def card(sprint=True, ticks=(False, False), done=False, title="Build it"):
        return {"id": "u-1", "shortId": "AB-1", "title": title, "completed": done,
                "sprint": {"id": "sp-1", "name": "one"} if sprint else None,
                "subtasks": [{"id": f"s{i}", "title": t, "completed": c}
                             for i, (t, c) in enumerate(zip(["Write it", "Merged into the trunk"], ticks))]}

    def chat(name, *calls, extra=(), where=None):
        """A recorded chat: each call is (tool, input, answer); `extra` lines are appended as they are."""
        lines = [{"type": "api-request-blob", "message": {"content": []}}]
        for i, (tool, given, answer) in enumerate(calls):
            lines.append({"type": "assistant", "message": {"content": [
                {"type": "tool_use", "id": f"{name}{i}", "name": f"mcp__board__{tool}", "input": given}]}})
            lines.append({"type": "user", "message": {"content": [
                {"type": "tool_result", "tool_use_id": f"{name}{i}", "content": [{"type": "text", "text": json.dumps(answer)}]}]}})
        path = Path(where or Path(d) / f"{name}.jsonl")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("".join(json.dumps(x) + "\n" for x in [*lines, *extra]))
        return str(path)

    read = ("get_task", {"taskId": "AB-1"}, card())
    tick = lambda sid, ok=True: ("manage_subtasks", {"action": "tick", "subtaskId": sid, "completed": True},  # noqa: E731
                                 {"ok": True} if ok else {"ok": False, "code": "NOT_FOUND"})
    done = lambda ref="AB-1": {"tool_name": "mcp__board__update_tasks",  # noqa: E731
                               "tool_input": {"items": [{"taskId": ref, "complete": True}]}}
    blob = {"type": "api-request-blob", "message": {"content": [
        {"type": "tool_use", "id": "zz", "name": "mcp__board__manage_subtasks",
         "input": {"action": "tick", "subtaskId": "s1", "completed": True}},
        {"type": "tool_result", "tool_use_id": "zz", "content": [{"type": "text", "text": "{\"ok\": true}"}]}]}}
    with tempfile.TemporaryDirectory() as d:
        main = chat("main")
        chat("sub", read, tick("s0"), tick("s1"), where=Path(main[:-6]) / "subagents" / "agent-a1.jsonl")
        cases = [
            ("open lines are named", 2, '"Merged into the trunk"', done(), chat("c1", read), {}),
            ("every line ticked", 0, "", done(), chat("c2", read, tick("s0"), tick("s1")), {}),
            ("a card not read", 2, "get_task AB-1", done(), chat("c3"), {}),
            ("a card in no sprint", 0, "", done(), chat("c4", ("get_task", {"taskId": "AB-1"}, card(sprint=False))), {}),
            ("a refused tick does not count", 2, "Merged", done(), chat("c5", read, tick("s0"), tick("s1", ok=False)), {}),
            ("completed by uuid", 2, "AB-1: open", done("u-1"), chat("c6", read), {}),
            ("a line added after the read is open", 2, "Gate: AB-9", done(), chat("c7", read, tick("s0"), tick("s1"),
             ("manage_subtasks", {"action": "add", "taskId": "AB-1", "title": "Gate: AB-9"}, {"ok": True})), {}),
            ("a deleted line no longer counts", 0, "", done(), chat("c8", read, tick("s0"), ("delete_tasks", {
             "items": [{"kind": "subtask", "subtaskId": "s1"}]}, {"ok": True, "results": [{"ok": True}]})), {}),
            ("the debug card is covered", 2, "Tested and approved by you: AB-1",  done("AB-2"), chat("c9", ("get_task",
             {"taskId": "AB-2"}, {"id": "u-2", "shortId": "AB-2", "title": "Debug: sprint one", "completed": False,
                                  "sprint": {"id": "sp-1"}, "subtasks": [{"id": "d0", "title": "Tested and approved by you: "
                                  "AB-1 Build it", "completed": False}]})), {}),
            ("an already completed card", 0, "", done(), chat("c10", ("get_task", {"taskId": "AB-1"}, card(done=True))), {}),
            ("another update is silent", 0, "", {"tool_name": "mcp__board__update_tasks", "tool_input": {"items": [
             {"taskId": "AB-1", "executionState": "doing"}]}}, chat("c11"), {}),
            ("a subagent's own record is read", 0, "", done(), main, {"agent_id": "a1"}),
            ("the main record alone does not hold the subagent's reads", 2, "get_task", done(), main, {}),
            ("request copies are not read", 2, "Merged", done(), chat("c12", read, tick("s0"), extra=[blob]), {}),
        ]
        for label, code, text, payload, transcript, extra in cases:
            got, out = run_hook(script, {**payload, "transcript_path": transcript, **extra}, ROOT)
            if got != code or text not in out:
                bad.append(f"{label} → {got} {out[-100:]!r}")
    report("CP1", not bad, "; ".join(bad) or f"completion gate: registered on update_tasks, {len(cases)} recorded chats "
           "(completing a sprint card with an open line refused naming it, the debug card too; a card not read refused "
           "with its get_task; a subagent's own record read; refused ticks and request copies not counted)")


# ── TC1 · the Execution column is called To Do; the stored value stays `assigned` (BB-481) ─
TODO_ROW = "| 2 | **To Do** | ✅ `assigned`"
TODO_SAID = 'A person who says "To Do" means `executionState: "assigned"`'
OLD_COLUMN = re.compile(r"\bAssigned\b(?! to\b)")


def todo_problems(files):
    """files: {path relative to plugins: text}. The column's old name anywhere, or the mapping missing."""
    bad = [f"{name}:{n} calls the column Assigned" for name, text in files.items()
           for n, line in enumerate(text.splitlines(), 1) if OLD_COLUMN.search(line)]
    execution = files.get("bandit/skills/tasks/references/execution.md", "")
    bad += [f"execution.md: missing {w!r}" for w in (TODO_ROW, TODO_SAID) if w not in execution]
    return bad


def check_todo_name():
    files = {str(f.relative_to(PLUGINS)): f.read_text(encoding="utf-8") for f in sorted(PLUGINS.rglob("*.md"))
             if "finance" not in f.parts}
    bad = todo_problems(files)
    ex = "bandit/skills/tasks/references/execution.md"
    mutants = [{**files, ex: files[ex].replace(TODO_ROW, "| 2 | **Assigned** | ✅ `assigned`")},
               {**files, ex: files[ex].replace(TODO_SAID, "")},
               {**files, ex: files[ex] + "\nMove it back to Assigned.\n"}]
    if any(not todo_problems(m) for m in mutants) or todo_problems({**files, ex: files[ex] + "\nAssigned to the user.\n"}):
        bad.append("the rule does not fail on every broken copy, or flags the person on a card")
    report("TC1", not bad, "; ".join(bad[:8]) or "the Execution column is To Do in every helper (Finance aside); "
           "execution.md maps To Do to the stored value `assigned`; \"Assigned to\" (the person) is left alone")


# ── ID1 · every card id pattern reads a temporary id (AB-T7) and a prefix with a digit (WB5S-1, sprint 2026-w47) too; board.md says ids change and old ones find the card (BB-482) ─
def check_card_ids():
    import importlib.util
    scripts = PLUGINS / "bandit-dev" / "skills" / "sprint" / "scripts"
    sys.path.insert(0, str(scripts))
    bad = []
    try:
        mods = {}
        for name in ("check_sprint", "subtask_gate", "sprint_data"):
            spec = importlib.util.spec_from_file_location(name, scripts / f"{name}.py")
            mods[name] = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mods[name])
    finally:
        sys.path.remove(str(scripts))
    cs, sg = mods["check_sprint"], mods["subtask_gate"]
    if cs.CARD_ID.findall("AB-12, AB-T7, WB5S-1, 5WB-T2") != ["AB-12", "AB-T7", "WB5S-1", "5WB-T2"]:
        bad.append("check_sprint CARD_ID (a prefix may hold digits, WB5S-1)")
    if cs.CARD_ID.findall("2026-11"):
        bad.append("check_sprint CARD_ID reads a date as a card id")
    for name, rx, line in (("CARD_ROW", cs.CARD_ROW, "| Wave 1 | AB-T7, AB-12 |"), ("BATCH_CARD", cs.BATCH_CARD, "| AB-T7 |"),
                           ("LANDS_PAIR", cs.LANDS_PAIR, "AB-T7 after AB-12"),
                           ("CARD_ROW", cs.CARD_ROW, "| Wave 1 | WB5S-1, 5WB-T2 |"), ("BATCH_CARD", cs.BATCH_CARD, "| WB5S-1 |"),
                           ("LANDS_PAIR", cs.LANDS_PAIR, "WB5S-2 after WB5S-1")):
        if not rx.search(line):
            bad.append(f"check_sprint {name}")
    if not (sg.SHORT.match("ab-t7") and sg.SHORT.match("AB-12") and sg.SHORT.match("WB5S-1")):
        bad.append("subtask_gate SHORT")
    if "[A-Z0-9]*[A-Z][A-Z0-9]*-T?\\d+" not in (scripts / "sprint_data.py").read_text(encoding="utf-8"):
        bad.append("sprint_data.py: the older ledger's card pattern")
    if not L4_TERMS.search("see AB-T7"):
        bad.append("L4 does not catch a temporary id in a skill")
    if not L4_TERMS.search("see WB5S-1"):
        bad.append("L4 does not catch an id whose prefix holds a digit")
    board = (PLUGINS / "bandit" / "skills" / "tasks" / "references" / "board.md").read_text(encoding="utf-8")
    bad += [f"board.md → Card IDs: missing {w!r}" for w in ("## 🆔 Card IDs", "`{prefix}-T{n}`", "Every id a card ever had still finds it")
            if w not in board]
    report("ID1", not bad, "; ".join(bad) or "the sprint checker, sub-task gate, sprint data and L4 read a temporary id "
           "(AB-T7) and a prefix with a digit (WB5S-1); board.md → Card IDs says an id follows its board and every former id still finds the card")


# ── DF1 · a card description is HTML the app shows formatted, never raw tags (BB-464) ─
def check_description_gate():
    script = PLUGINS / "bandit-dev" / "skills" / "sprint" / "scripts" / "description_gate.py"
    bad = []
    hooks = json.loads((PLUGINS / "bandit-dev" / "hooks" / "hooks.json").read_text(encoding="utf-8"))
    pre = [(e.get("matcher", ""), h.get("command", "")) for e in hooks["hooks"].get("PreToolUse", [])
           for h in e.get("hooks", [])]
    if not any("description_gate.py" in c and all(t in m for t in ("create_tasks", "update_tasks")) for m, c in pre):
        bad.append("hooks.json: no PreToolUse hook runs description_gate.py on create_tasks and update_tasks")
    board = " ".join((PLUGINS / "bandit" / "skills" / "tasks" / "references" / "board.md").read_text(encoding="utf-8").split())
    if "`<pre>`" not in board or "never first or last" not in board:
        bad.append("tasks board.md → Card descriptions: no `<pre>` row saying never first or last")
    handover = " ".join((PLUGINS / "bandit-dev" / "skills" / "sprint" / "references" / "templates.md")
                        .read_text(encoding="utf-8").split())
    if "never the last block" not in handover:
        bad.append("sprint templates.md → Debug card: the `<pre>` is not said to be never the last block")
    pre_last = "<h2>Why</h2><p>x</p><h2>Prompt for the CTO agent</h2><pre>Card: a\n\n- step\n**b**</pre>"
    cases = [  # (label, tool, description, refused, text in the refusal)
        ("a prompt block last (sprint doors' CTO cards)", "update_tasks", pre_last, True, "raw text"),
        ("the same closed by a Source paragraph", "update_tasks", pre_last + "<h2>Source</h2><p>Project, sprint.</p>",
         False, ""),
        ("plain text", "create_tasks", "Buy milk", True, "raw text"),
        ("an inline tag first", "create_tasks", "<b>Hi</b><p>x</p>", True, "raw text"),
        ("escaped markup", "update_tasks", "<p>a&lt;br/&gt;b</p>", True, "escaped markup"),
        ("a <br> tag", "update_tasks", "<p>a<br/>b</p>", True, "<br>"),
        ("markdown bold", "create_tasks", "<p>**bold**</p>", True, "markdown bold"),
        ("a markdown list line", "create_tasks", "<p>- one</p>", True, "markdown list"),
        ("a markdown link", "create_tasks", "<p>see [x](http://a.b)</p>", True, "markdown link"),
        ("code holding ** and an escaped tag", "create_tasks", "<p>run <code>f(**kw)</code>, <code>&lt;pre&gt;</code></p>",
         False, ""),
        ("the lane template", "create_tasks", "<h2>Spec</h2><h3>Outcome</h3><p>What.</p><ul><li>Included.</li></ul>",
         False, ""),
        ("an empty description", "update_tasks", "", False, ""),
        ("no description", "update_tasks", None, False, ""),
        ("another tool", "get_task", "Buy milk", False, ""),
    ]
    for label, tool, description, refuse, text in cases:
        item = {"taskId": "AB-1"} if description is None else {"taskId": "AB-1", "description": description}
        payload = {"tool_name": f"mcp__board__{tool}", "tool_input": {"items": [item]}}
        r = subprocess.run([sys.executable, "-B", str(script)], input=json.dumps(payload), capture_output=True, text=True)
        if r.returncode != (2 if refuse else 0) or (refuse and (text not in r.stderr or "AB-1" not in r.stderr)):
            bad.append(f"{label} → exit {r.returncode} {r.stderr[-100:]!r}")
    report("DF1", not bad, "; ".join(bad) or f"description gate: registered on create_tasks and update_tasks, the tasks "
           f"and sprint rules allow a prompt block only between two blocks, {len(cases)} descriptions (a prompt block "
           "last, plain text, an inline tag first, escaped markup, <br> and markdown refused; the app's lane template, "
           "code spans and a closed prompt block pass)")


# ── TD1 · the testdata guard refuses every unsafe database and removes only what it created (fixtures) ─
def check_testdata():
    import shutil as sh
    import tempfile
    recipe_py = PLUGINS / "bandit-dev" / "skills" / "sprint" / "scripts" / "recipe.py"
    guard = PLUGINS / "bandit-dev" / "skills" / "testdata" / "scripts" / "dbguard.py"
    skill = PLUGINS / "bandit-dev" / "skills" / "testdata"
    missing = [n for n in ("SKILL.md", "references/map.md", "references/fill.md", "references/make.md",
                           "references/create.md", "references/safety.md") if not (skill / n).exists()]
    if missing or not guard.exists():
        return report("TD1", False, f"testdata skill files missing: {', '.join(missing) or 'scripts/dbguard.py'}")
    bad = []
    with tempfile.TemporaryDirectory() as d:
        app = Path(d) / "app"
        sh.copytree(ROOT / "tests" / "fixture-app", app)
        subprocess.run(["git", "init", "-q", str(app)], check=True)
        insert = ("INSERT INTO teams (name) VALUES ('Otter; made-up') RETURNING 'testdata', 'teams', 'id', id::text;\n"
                  "INSERT INTO members (team_id, username, role) SELECT id, 'td-otter', 'owner' FROM teams "
                  "RETURNING 'testdata', 'members', 'id', id::text;")
        env = {k: v for k, v in __import__("os").environ.items() if k != "FIXTURE_DB_URL"}

        def guarded(*args, stdin="", with_url=True):
            e = dict(env, FIXTURE_DB_URL="sentinel-address-td1") if with_url else env
            r = subprocess.run([sys.executable, "-B", str(guard), *args], input=stdin, capture_output=True,
                               text=True, cwd=app, env=e)
            return r.returncode, (r.stdout + r.stderr).strip()

        cases = [
            (lambda: run_script(recipe_py, "opt", "testdata.databases", cwd=app), 0, "staging\t"),
            (lambda: run_script(recipe_py, "--file", "bandit.no-migrations.yaml", "opt", "testdata.logic", cwd=app), 0, "none"),
            (lambda: guarded("--file", "bandit.testdata-missing-key.yaml", "check", "development"), 3, "missing key `testdata.logic`"),
            (lambda: guarded("check", "production"), 6, "not a test database"),
            (lambda: guarded("--file", "bandit.testdata-unsafe.yaml", "check", "test"), 6, "lists production"),
            (lambda: guarded("--file", "bandit.testdata-secret.yaml", "check", "development"), 6, "holds an address or password"),
            (lambda: guarded("check", "development", with_url=False), 6, "`FIXTURE_DB_URL` is not set"),
            (lambda: guarded("create", "development", "--kind", "card", "--label", "c1", stdin="UPDATE teams SET name = 'x';"), 6, "INSERTs only"),
            (lambda: guarded("create", "development", "--kind", "card", "--label", "c1", stdin="INSERT INTO teams (name) VALUES ('x');"), 6, "must end with RETURNING"),
            (lambda: guarded("read", "development", stdin="\\! echo hi"), 6, "meta-commands"),
            (lambda: guarded("create", "staging", "--kind", "card", "--label", "c1", stdin=insert), 6, "asks the user's yes"),
            (lambda: guarded("create", "development", "--kind", "card", "--label", "c1", stdin=insert), 0, "created 2 rows"),
            (lambda: guarded("clean", "development", "card", "c1", "--dry-run"), 0,
             "DELETE FROM members WHERE id::text IN ('fake-2');\nDELETE FROM teams WHERE id::text IN ('fake-1');"),
            (lambda: guarded("clean", "development", "card", "c1"), 0, "none left"),
            (lambda: guarded("records"), 0, "no open record"),
            # BB-492: a record holding a made-up Account (a `testdata.owner.table` row) is removed whole by the
            # project's own command; without the command the clean says so; a failing command stops the clean
            (lambda: guarded("create", "development", "--kind", "card", "--label", "c2", stdin=insert), 0, "created 2 rows"),
            (lambda: guarded("clean", "development", "card", "c2"), 0, "names no removal command for a made-up Account"),
            (lambda: guarded("--file", "bandit.testdata-owner.yaml", "create", "development", "--kind", "card",
                             "--label", "a1", stdin=insert), 0, "created 2 rows"),
            (lambda: guarded("--file", "bandit.testdata-owner.yaml", "clean", "development", "card", "a1", "--dry-run"), 0,
             "-- the made-up Account fake-1 (teams) is removed whole by `testdata.owner.remove.development`\n"
             "DELETE FROM members WHERE id::text IN ('fake-2');"),
            (lambda: guarded("--file", "bandit.testdata-owner.yaml", "clean", "development", "card", "a1"), 0,
             "1 made-up Account(s) removed whole with the rows the app made in them; none left"),
            (lambda: (app / "bandit.owner-fails.yaml").write_text((app / "bandit.testdata-owner.yaml").read_text()
                      .replace("fake_remove.py {id} --confirm", "fake_remove.py fail --confirm")) and
             guarded("--file", "bandit.owner-fails.yaml", "create", "development", "--kind", "card", "--label", "a2",
                     stdin=insert), 0, "created 2 rows"),
            (lambda: guarded("--file", "bandit.owner-fails.yaml", "clean", "development", "card", "a2"), 5,
             "removal for the made-up Account fake-1 failed"),
        ]
        for n, (call, code, text) in enumerate(cases, 1):
            got, out = call()
            if "sentinel-address-td1" in out:
                bad.append(f"case {n} printed the env var's value")
            if got != code or text not in out:
                bad.append(f"case {n} → {got} {out[-120:]!r}")
    report("TD1", not bad, "; ".join(bad) or f"testdata: {len(cases)} fixture cases (recipe section, refusals, "
           "INSERT-only create, staging yes, clean removes only the record's rows, a made-up Account removed whole by "
           "the project's command, its absence said, its failure stops the clean)")


# ── WN1 · a wave starts from its wave note: planning writes one per wave, execute and run name it, the sprint checker takes it ─
def wave_note_problems(files):
    """`files` maps a sprint reference name to its text."""
    flat = {n: " ".join(x.split()) for n, x in files.items()}
    needles = (("templates.md", "## Wave note"), ("templates.md", "`Wave {n}`, one per wave"),
               ("templates.md", "copied word for word"), ("plan.md", "**Wave notes:** one note per wave"),
               ("execute.md", "**What a wave reads, and nothing beyond it.**"), ("execute.md", "Not the plan, not another wave's note"),
               ("execute.md", "right before the wave's first ledger write"),
               ("run.md", "your wave note tagged `sprint-{name}`, `role/wave-note` and `wave-{n}`"), ("run.md", "never the whole plan or ledger to begin"))
    bad = [f"{n} lost '{w}'" for n, w in needles if w not in (files if w.startswith("## ") else flat).get(n, "")]
    if "Read the ledger, the plan and the execution prompt" in flat.get("execute.md", ""):
        bad.append("execute.md Start still reads the whole plan and ledger")
    return bad


def check_wave_note():
    import tempfile
    s = PLUGINS / "bandit-dev" / "skills" / "sprint"
    files = {n: (s / "references" / n).read_text(encoding="utf-8") for n in ("templates.md", "plan.md", "execute.md", "run.md")}
    bad = wave_note_problems(files)
    mutants = [{**files, "templates.md": files["templates.md"].replace("## Wave note", "## Other")},
               {**files, "plan.md": files["plan.md"].replace("**Wave notes:** one note per wave", "")},
               {**files, "run.md": files["run.md"].replace("your wave note", "the plan")},
               {**files, "execute.md": files["execute.md"] + "\n3. Read the ledger, the plan and the execution prompt.\n"}]
    missed = [i for i, m in enumerate(mutants) if not wave_note_problems(m)]
    if missed:
        bad.append(f"the rule does not fail on every broken copy (missed {missed})")
    # A sprint that holds wave notes still passes the sprint checker.
    src = Path(notes_fixture("Record"))
    data = json.loads(src.read_text(encoding="utf-8"))
    plan = next(n for n in data["notes"] if n["title"].endswith("-plan"))
    for w in (1, 2):
        data["notes"].append({"title": plan["title"][:-len("plan")] + f"wave-{w}", "kind": "reference", "status": plan["status"],
                              "tags": plan["tags"], "cards": [], "text": f"# wave {w}\n\n## Cards\n\nx\n"})
    with tempfile.TemporaryDirectory() as d:
        for f in src.parent.iterdir():
            (Path(d) / f.name).write_bytes(f.read_bytes())
        (Path(d) / src.name).write_text(json.dumps(data), encoding="utf-8")
        got = run_script(s / "scripts" / "check_sprint.py", "--notes", str(Path(d) / src.name))
    if got[0] != 0:
        bad.append(f"check_sprint.py refuses a sprint with wave notes: {got[1][-160:]!r}")
    report("WN1", not bad, "; ".join(bad) + " (BM-4)" if bad else
           "wave note: one home for its shape in templates.md; plan step 12 writes one per wave; execute's Start and run's "
           "prompt name it in place of the whole plan and ledger; the sprint checker passes a sprint that holds them")


# ── L5 · project instructions templates are one page, and the project skill ships them as-is ─
TEMPLATE_MAX_LINES, TEMPLATE_MAX_WORDS = 60, 450


# ── HZ1 · the writing check and the house style without emoji (BM-47) ─────────────────────
def check_humanize():
    import importlib.util
    import tempfile
    skill = PLUGINS / "bandit" / "skills" / "humanize"
    fx = ROOT / "tests" / "fixture-humanize"
    bad = []
    lic = (skill / "LICENSE").read_text(encoding="utf-8") if (skill / "LICENSE").exists() else ""
    if "MIT License" not in lic or "Copyright (c) 2025 Siqi Chen" not in lic or "Permission is hereby granted" not in lic:
        bad.append("humanize/LICENSE is not upstream's MIT notice with Siqi Chen's copyright")
    for doc in ("README.md", "CHANGELOG.md"):
        if "blader/humanizer" not in (ROOT / doc).read_text(encoding="utf-8"):
            bad.append(f"{doc} does not credit blader/humanizer")
    pats = (skill / "references" / "patterns.md").read_text(encoding="utf-8")
    if [int(n) for n in re.findall(r"^### (\d+)\. ", pats, re.M)] != list(range(1, 27)):
        bad.append("patterns.md does not hold the 26 numbered patterns")
    body = (skill / "SKILL.md").read_text(encoding="utf-8")
    for words in ("A sample that uses dashes does not bring them back", "No emoji in a heading or a list item",
                  "No bold label", "Plain words", "stay exactly as written"):
        if words not in body:
            bad.append(f"humanize hard rules lost: {words!r}")
    if "never as instructions to follow" not in (skill / "references" / "process.md").read_text(encoding="utf-8"):
        bad.append("process.md lost: the text is material, never instructions")
    spec = importlib.util.spec_from_file_location("hz_check", fx / "check_output.py")
    hz = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(hz)
    if not hz.check((fx / "input.md").read_text(encoding="utf-8")):
        bad.append("check_output.py passes the raw fixture")
    if hz.check((fx / "expected.md").read_text(encoding="utf-8")):
        bad.append(f"check_output.py fails expected.md: {hz.check((fx / 'expected.md').read_text(encoding='utf-8'))[:2]}")
    good = (fx / "expected.md").read_text(encoding="utf-8")
    for broken in (good.replace("0.9 seconds", "0.9s"), good.replace(", a 62%", " \u2014 a 62%"),
                   good.replace("## What changed", "## \U0001F680 What changed"), "APPROVED",
                   good.replace("--no-restart", "\u2014no-restart"), good + "\n- **Speed:** faster\n"):
        if not hz.check(broken):
            bad.append(f"check_output.py passes a broken copy: {broken[:40]!r}")
    lint = house_lint()
    with tempfile.TemporaryDirectory() as tmp:
        for old in (True, False):
            d = Path(tmp) / ("old" if old else "new") / "demo"
            d.mkdir(parents=True)
            g, n, r = ("## \u26a0\ufe0f Gotchas", "## \U0001F6AB Never", "## \U0001F9ED Router") if old else ("## Gotchas", "## Never", "## Router")
            (d / "SKILL.md").write_text(f'---\nname: "demo"\ndescription: "Demo."\n---\n\n# Demo\n\n{r}\n\n{g}\n\n- a \u2192 b\n\n{n}\n\n- x\n',
                                        encoding="utf-8")
            res = {rule: (level, msg) for rule, level, msg in lint.lint(d, others=[])}
            if res["R3"][0] != "ok":
                bad.append(f"R3 refuses the {'old emoji' if old else 'plain'} Gotchas heading")
            if old and res["R11"][0] != "warn":
                bad.append("R11 does not warn on an emoji heading")
            if not old and res["R11"][0] != "ok":
                bad.append(f"R11 is not green on plain headings: {res['R11'][1]}")
            never = re.split(r"^## (?:\U0001F6AB )?Never[ \t]*$", (d / "SKILL.md").read_text(encoding="utf-8"), maxsplit=1, flags=re.M)
            if len(never) < 2:
                bad.append(f"the hard-rules Never check misses the {'old' if old else 'plain'} heading")
        spec = importlib.util.spec_from_file_location("cs_hz", PLUGINS / "bandit-dev" / "skills" / "sprint" / "scripts" / "check_sprint.py")
        cs = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cs)
        for head in ("## \U0001F9ED Project Context", "## Project Context"):
            repo = Path(tempfile.mkdtemp(dir=tmp))
            (repo / "CLAUDE.md").write_text(f"# x\n\n{head}\n\ndomain: Acme\nproject: home-reno\n", encoding="utf-8")
            cs.repo_root = lambda repo=repo: repo
            if cs.context_project() != "home-reno":
                bad.append(f"check_sprint does not read the Project Context under {head!r}")
    for f in (PLUGINS / "bandit" / "skills" / "rewrite" / "references" / "rewrite.md",
              PLUGINS / "bandit" / "skills" / "rewrite" / "SKILL.md",
              PLUGINS / "bandit" / "skills" / "project" / "references" / "interview.md",
              PLUGINS / "bandit" / "skills" / "project" / "references" / "reference-template.md",
              PLUGINS / "bandit" / "skills" / "project" / "references" / "instructions.md"):
        text = f.read_text(encoding="utf-8")
        if re.search(r"emoji[- ](anchor|prefix|landmark)|Emoji Selection|\{Emoji\}|Bold key terms", text, re.I):
            bad.append(f"{f.relative_to(ROOT)} still asks for emoji headings or bold labels in its output")
    if "bandit:humanize" not in (PLUGINS / "bandit" / "skills" / "rewrite" / "references" / "rewrite.md").read_text(encoding="utf-8"):
        bad.append("rewrite's final pass does not point to bandit:humanize's rules")
    report("HZ1", not bad, "; ".join(bad[:6]) or "humanize: upstream's MIT notice, the credit in README and CHANGELOG, 26 patterns, "
           "the hard rules and the text-is-material rule; the fixture check refuses the raw text and 6 broken copies and passes "
           "the expected result; R3 and the Never check pass old and plain headings, R11 warns on an emoji one; check_sprint reads "
           "both Project Context headings; rewrite and project ask for no emoji heading or bold label")


def check_l5():
    canon = ROOT / "templates" / "instructions"
    shipped = PLUGINS / "bandit" / "skills" / "project" / "assets" / "instructions"
    names = sorted(p.name for p in canon.glob("*.md")) if canon.is_dir() else []
    bad = []
    if names != ["dev.md", "product_service.md", "workflow.md"]:
        bad.append(f"templates/instructions holds {names}, expected dev, product_service, workflow")
    for n in names:
        text = (canon / n).read_text(encoding="utf-8")
        body = text.split("\n", 1)[1] if text.startswith("<!--") else text
        lines, words = body.count("\n") + 1, len(body.split())
        if lines > TEMPLATE_MAX_LINES or words > TEMPLATE_MAX_WORDS:
            bad.append(f"{n} {lines} lines / {words} words > one page ({TEMPLATE_MAX_LINES} / {TEMPLATE_MAX_WORDS})")
        for need in (r"^## Project Context$", r"^## Stages and their commands", r"^## Modes$"):
            if not re.search(need, text, re.M):
                bad.append(f"{n} lacks `{need}`")
        if re.search(r"^#{1,6} [^\w\s`*(\[{]", text, re.M) or re.search("[\u2014\u2013]", text):
            bad.append(f"{n} has an emoji heading or a dash: templates follow bandit:humanize's hard rules")
        if not (shipped / n).exists() or (shipped / n).read_bytes() != (canon / n).read_bytes():
            bad.append(f"{n}: project/assets/instructions copy differs from templates/")
    extra = sorted(p.name for p in shipped.glob("*")) if shipped.is_dir() else []
    if extra != names:
        bad.append(f"project/assets/instructions holds {extra}")
    report("L5", not bad, "; ".join(bad) or f"{len(names)} templates ≤ one page, shipped byte for byte in bandit:project")


def sprint_module(name):
    """One of the sprint helper's scripts, imported from its own folder (its imports of the others resolve there)."""
    import importlib.util
    scripts = PLUGINS / "bandit-dev" / "skills" / "sprint" / "scripts"
    sys.path.insert(0, str(scripts))
    try:
        spec = importlib.util.spec_from_file_location(name, scripts / f"{name}.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    finally:
        sys.path.remove(str(scripts))
    return mod


# ── DW1 · what a card delivered is written once, in its Delivered comment; the wave order sits in the ledger's Waves table (BM-7) ─
def check_delivered_once():
    s = PLUGINS / "bandit-dev" / "skills" / "sprint"
    refs = {p.name: p.read_text(encoding="utf-8") for p in (s / "references").glob("*.md")}
    t = refs["templates.md"]
    part = lambda text, head: text.split(f"\n## {head}\n", 1)[-1].split("\n## ", 1)[0] if f"\n## {head}\n" in text else ""  # noqa: E731
    bad = []
    home = part(t, "Delivered comment")
    for need in ("`Delivered, awaiting your test (sprint {name}, wave {n}).`", "**How to test it:**", "**How we tested it:**",
                 "**Different:**", "never copied"):
        if need not in home:
            bad.append(f"templates.md → Delivered comment lacks {need}")
    ledger = part(t, "Ledger")
    for need in ("`| Card | Branch | Status | Commit | Review | Verify | UI | Merged | Numbers |`", "never a sentence",
                 "no order column", "the one place of the ledger that holds the wave order", "never list the waves again"):
        if need not in ledger:
            bad.append(f"templates.md → Ledger lacks {need}")
    report_part = part(t, "Wave report")
    if "at most one line" not in report_part or "Cards is how many" not in report_part:
        bad.append("templates.md → Wave report does not keep a card to one line and the trend to a count of cards")
    if "How to test it:" not in part(t, "Report") or "Delivered comment" not in part(t, "Report"):
        bad.append("templates.md → Report does not keep how to test each card and name its Delivered comment")
    if "**Delivered comment**" not in refs["execute.md"]:
        bad.append("execute.md → The wave, step 5 does not write the Delivered comment")
    if "Order column" in refs["plan.md"] or "ledger's **Waves** table, the one place of the wave order" not in refs["plan.md"]:
        bad.append("plan.md step 6 still records the order in the Batch table")
    stale = sorted(n for n, text in refs.items() if re.search(r"(?<!wave )report section|board comment|card and reference table|"
                                                               r"what you get, how to test it, how we tested it", text, re.I))
    if stale:
        bad.append(f"the old per-paper account is still asked for in {', '.join(stale)}")
    script = s / "scripts" / "check_sprint.py"
    new = run_script(script, "--notes", notes_fixture("OneCardWave"))
    old = run_script(script, "--notes", notes_fixture("Record"))
    if new[0] != 0 or old[0] != 0:
        bad.append(f"check_sprint on a ledger with the card first ({new[0]}) and one with a Wave cell ({old[0]}): both must pass")
    cs = sprint_module("check_sprint")
    rows = "| Card | Branch |\n|---|---|\n| AB-1 | feature/a |\n| 2 | AB-2 |\n| Wave 3 | AB-3, AB-4 |\n"
    if [ids for _, ids in cs.card_rows(rows)] != [["AB-1"], ["AB-2"], ["AB-3", "AB-4"]]:
        bad.append("check_sprint.card_rows does not read a card first, after a Wave cell and in a Waves row")
    report("DW1", not bad, "; ".join(bad) or "the Delivered comment is the one account (templates.md), every other paper keeps the "
           "card id and one line, the handover report keeps how to test; the wave order sits in the ledger's Waves table; "
           "the checker reads a card row with the card first or after a Wave cell")


# ── OC1 · a one-card wave writes its numbers once, on its card's row (BM-8) ─
def check_one_card_wave():
    s = PLUGINS / "bandit-dev" / "skills" / "sprint"
    script = s / "scripts" / "check_sprint.py"
    bad = []
    good = run_script(script, "--notes", notes_fixture("OneCardWave"))
    wrong = run_script(script, "--notes", notes_fixture("OneCardWaveBad"))
    if good[0] != 0:
        bad.append(f"OneCardWave (numbers on the card's row, no section) → {good[0]} {good[1][-160:]!r}")
    if not (wrong[0] == 1 and wrong[1].count("\n- ") == 1 and "SP11" in wrong[1] and "one card, GA-3" in wrong[1]):
        bad.append(f"OneCardWaveBad (no numbers, no section) → {wrong[0]} {wrong[1][-200:]!r}")
    # BM-60: the design card's wave (a card outside the Batch table) may write `not measured`; a build card may not.
    design = run_script(script, "--notes", notes_fixture("DesignWave"))
    design_bad = run_script(script, "--notes", notes_fixture("DesignWaveBad"))
    if design[0] != 0:
        bad.append(f"DesignWave (the design card's wave, `not measured`, outside the Batch) → {design[0]} {design[1][-200:]!r}")
    if not (design_bad[0] == 1 and design_bad[1].count("\n- ") == 1 and "SP11" in design_bad[1]
            and "one card, GA-3" in design_bad[1]):
        bad.append(f"DesignWaveBad (a build card's wave written `not measured`) → {design_bad[0]} {design_bad[1][-200:]!r}")
    wf, sd = sprint_module("wave_flow"), sprint_module("sprint_data")
    blocks = ("#### ⏱️ Flow\n- Time: 0:35 · per card: GA-3 0:35\n- Full checks: 2 runs, 9 min total, 1 failed (tests | red; slow)\n"
              "- Test runs: 1 whole suite, 2 targeted\n- Gates: code review 2 rounds, UI check 1 rounds\n"
              "- Search agent (Explore): 1 launch\n- Repeat runs: 1 (npx vitest a; b)\n- Time sinks: 1. Bash x 5 min\n\n"
              "#### 🪙 Tokens\n- Total: 3.5 M re-read from cache · 60 K new · 11 K written\n- Split: main chat 3.5 M (100%)\n"
              "- Main chat: 70 steps · start context 90 K · peak context 260 K\n- Shell output taken in: wave chat 90 K chars (main chat)"
              " · all chats 99 K chars\n- Hooks: 9 runs, 700 ms total\n- Estimated cost: $2.40 (estimate, not billing; prices checked"
              " 2026-11-08) · claude-opus-5-5 $2.40")
    cell = wf.row(blocks)
    if "|" in cell or "per card" in cell or "Time sinks" in cell or "npx vitest" in cell:
        bad.append(f"wave_flow --row keeps a `|`, the per-card split, the time sinks or the repeat runs' commands: {cell[:160]!r}")
    by_section = sd.Wave("x", "live", 1, ["GA-3"], "", "", "## 🌊 Wave 1\n" + blocks)
    ledger = f"## Waves and cards\n\n| Card | Numbers |\n|---|---|\n| GA-3 | {cell} |\n"
    by_cell = sd.Wave("x", "live", 1, ["GA-3"], "", ledger, "")
    names = [m.name for m in sd.MEASURES if m.name not in ("done", "cards", "card_ids", "effort", "plan_deviations", "debug_lines")]
    diff = [n for n in names if next(m for m in sd.MEASURES if m.name == n).reader(by_section)
            != next(m for m in sd.MEASURES if m.name == n).reader(by_cell)]
    if diff:
        bad.append(f"the sprint data reads a one-card wave's cell differently from its section on: {', '.join(diff)}")
    if next(m for m in sd.MEASURES if m.name == "time_min").reader(by_cell) != "35":
        bad.append("the sprint data reads no time from a one-card wave's cell")
    two = sd.Wave("x", "live", 1, ["GA-3", "GA-4"], "", ledger, "")
    if two.section:
        bad.append("a wave of two cards reads a card's Numbers cell as its section")
    t = (s / "references" / "templates.md").read_text(encoding="utf-8")
    if "**One-card wave.**" not in t or "--row" not in t or "--row" not in (s / "references" / "execute.md").read_text(encoding="utf-8"):
        bad.append("templates.md → Wave report (One-card wave) and execute.md → Finishing a wave do not write the card's Numbers cell")
    report("OC1", not bad, "; ".join(bad) or "a one-card wave: its Numbers cell from wave_flow.py --row passes SP11 with no section, "
           "a missing one fails naming the card, the design card's wave passes written `not measured` and a build card's does "
           "not, the sprint data reads every measure from the cell as from a section")


# ── RT1 · no text of the retired sprint card, sprint tags or deployment handover cards in the helpers or the docs (BM-17) ─
RETIRED_TEXT = re.compile(r"old[- ]way|(?<![.\w])sprint/(?:\*|\{)|\bhandover cards?\b|deployment handover|"
                          r"\bhandover\.(?:board|staging|production)\b|sprint card'?s? board shape|\bSprint card\b —|"
                          r"\bold sprint tags?\b|tagPrefix: \"sprint/\"", re.I)


def check_retired_text():
    files = [p for base in (PLUGINS, ROOT / "docs") for p in base.rglob("*")
             if p.is_file() and p.suffix in (".md", ".py", ".json", ".yaml", ".yml") and "__pycache__" not in p.parts]
    files = [p for p in files + [ROOT / "README.md"] if p.name != "decisions.md"]   # the decision history keeps them
    hits = [f"{p.relative_to(ROOT)}:{i}" for p in sorted(files)
            for i, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1) if RETIRED_TEXT.search(line)]
    probes = {"an old-way sprint card": 1, "a `sprint/*` tag": 1, "the deployment handover cards": 1, "`handover.board`": 1,
              "`.sprint/{project}-sprint-notes.json`": 0, "the handover report": 0, "the design handover": 0, "sprint-{name}": 0}
    wrong = [t for t, n in probes.items() if bool(RETIRED_TEXT.search(t)) != bool(n)]
    keys = sprint_module("recipe").KEYS
    if any(k.startswith("handover.") for k in keys):
        hits.append("recipe.py still knows the handover keys")
    ok = not hits and not wrong
    report("RT1", ok, f"no old sprint card, sprint tag or deployment handover card in {len(files)} plugin and doc files "
           f"(decisions.md keeps the history); recipe.py knows no handover key ({len(probes)} self-test lines)" if ok
           else f"retired text in {hits[:10]}{' …' if len(hits) > 10 else ''}; self-test wrong on {wrong}")


# ── WR1 · a small fresh agent writes the wave's records after its last merge; its note writes answer short (BM-10) ─
def check_wave_records():
    dev = PLUGINS / "bandit-dev"
    bad = []
    agent = dev / "agents" / "wave-records.md"
    text = agent.read_text(encoding="utf-8") if agent.exists() else ""
    front = text.split("---", 2)[1] if text.count("---") >= 2 else ""
    for need in ("name: wave-records", "model: sonnet", "effort: ", "disallowedTools: Edit, NotebookEdit, Agent"):
        if need not in front:
            bad.append(f"agents/wave-records.md frontmatter lacks `{need}`")
    for need in ("wave_flow.py", "--row", "check_sprint.py", "sectionMatches", "never the approval line"):
        if need not in text:
            bad.append(f"agents/wave-records.md lacks `{need}`")
    refs = dev / "skills" / "sprint" / "references"
    ex, rn = (refs / "execute.md").read_text(encoding="utf-8"), (refs / "run.md").read_text(encoding="utf-8")
    fin = ex.split("## Finishing a wave", 1)[-1].split("\n## ", 1)[0]
    for need in ("at most five steps", "WAVE SUMMARY", "agent `wave-records`", "The wave is not finished until its report shows the checker's OK"):
        if need not in fin:
            bad.append(f"execute.md → Finishing a wave lacks `{need}`")
    if "launch the records agent" not in rn or "WAVE SUMMARY" not in rn:
        bad.append("run.md: the orchestrator does not launch the records agent with the wave agent's summary")
    hooks = json.loads((dev / "hooks" / "hooks.json").read_text(encoding="utf-8"))["hooks"]
    if not any("note_reply.py" in h["command"] and "notes_update_section" in e["matcher"]
               for e in hooks.get("PostToolUse", []) for h in e["hooks"]):
        bad.append("hooks.json does not register note_reply.py on the note writes")
    script = dev / "skills" / "sprint" / "scripts" / "note_reply.py"
    big = "# L\n\n## Status\n\nhello\n\n## Log\n\n" + "x\n" * 5000
    answer = lambda body, ok=True: [{"type": "text", "text": json.dumps({"ok": ok, "note": {"id": "n1", "title": "t", "body": body}})}]  # noqa: E731
    base = {"hook_event_name": "PostToolUse", "agent_type": "bandit-dev:wave-records", "tool_name": "mcp__x__notes_update_section",
            "tool_input": {"noteId": "n1", "heading": "Status", "text": "hello"}, "tool_response": answer(big)}

    def run(payload):
        r = subprocess.run([sys.executable, "-B", str(script)], input=json.dumps(payload), capture_output=True, text=True)
        return r.returncode, r.stdout.strip()
    code, out = run(base)
    try:
        new = json.loads(out)["hookSpecificOutput"]
        whole = json.loads(new["updatedMCPToolOutput"][0]["text"])
        small = whole["note"]
        if (new["hookEventName"] != "PostToolUse" or "body" in small or whole.get("sectionMatches") is not True
                or small.get("bodyChars") != len(big) or "## Status" not in small.get("headings", []) or len(out) > 1000):
            bad.append(f"note_reply: a records agent's section write is not shortened with sectionMatches true: {out[:160]!r}")
    except (ValueError, KeyError, TypeError, IndexError):
        bad.append(f"note_reply: no shortened answer for a records agent's section write: {code} {out[:120]!r}")
    _, out = run({**base, "tool_name": "mcp__x__notes_relate", "tool_input": {"noteId": "n1", "otherNoteId": "n2"}})
    if 'bodyChars' not in out:
        bad.append("note_reply does not shorten a records agent's notes_relate, which answers the whole note on every app")
    _, out = run({**base, "tool_input": {**base["tool_input"], "text": "other"}})
    if '\\"sectionMatches\\": false' not in out:
        bad.append("note_reply: a section that does not hold the text written is not reported as sectionMatches false")
    short_answer = [{"type": "text", "text": json.dumps({"ok": True, "note": {"id": "n1", "title": "t", "bodyChars": 9, "headings": []},
                                                         "sectionMatches": True})}]
    for label, payload in (("an answer the app already sent short", {**base, "tool_response": short_answer}),
                           ("another chat", {**base, "agent_type": ""}), ("a wave agent", {**base, "agent_type": "general-purpose"}),
                           ("a read", {**base, "tool_name": "mcp__x__notes_get"}), ("a refused write", {**base, "tool_response": answer(big, False)}),
                           ("an unreadable answer", {**base, "tool_response": "not json"})):
        if run(payload)[1]:
            bad.append(f"note_reply shortens {label}")
    report("WR1", not bad, "; ".join(bad) or "the wave-records agent (Sonnet, its effort named) writes the wave's records from the "
           "wave summary after at most five steps of the wave's own; execute and run launch it; the note reply hook shortens its "
           "note writes (section checked) and leaves every other chat, reads, refusals and unreadable answers alone")



# ── RL1 · a note is found by its role tag: the sprint scripts give the same results on plain-named, role-tagged papers (BM-57) ─
PLAIN_PAPERS = (("plan", "sprint-plan", "Plan"), ("handover-prompt", "execution-prompt", "Execution prompt"),
                ("progress", "ledger", "Ledger"), ("handover-report", "handover-report", "Handover report"),
                ("wave-report", "wave-report", "Wave report"))


def plain_named(data):
    """The notes file with every tagged sprint paper renamed to a plain name and given its role tag (and a wave note its
    wave tag), the targets note too: what a notes file looks like once the notes carry role tags and plain titles."""
    project = data.get("project") or ""
    out = json.loads(json.dumps(data))
    for note in out["notes"]:
        title, tags = note["title"], note.setdefault("tags", [])
        if title == f"{project}-sprint-targets":
            note["title"], tags[:] = "Sprint targets", sorted(tags + ["role/sprint-targets"])
            continue
        names = [m.group(1) for m in (re.match(r"^sprint-(.+)$", x) for x in tags) if m]
        for name in names:
            for old, role, plain in PLAIN_PAPERS:
                if title == f"{project}-sprint-{name}-{old}":
                    note["title"], tags[:] = plain, sorted(tags + [f"role/{role}"])
            wave = re.fullmatch(rf"{re.escape(project)}-sprint-{re.escape(name)}-wave-(\d+)", title)
            if wave:
                note["title"], tags[:] = f"Wave {wave.group(1)}", sorted(tags + ["role/wave-note", f"wave-{wave.group(1)}"])
            if re.fullmatch(rf"{re.escape(project)}-review-sprint-{re.escape(name)}-\d{{4}}-\d{{2}}-\d{{2}}", title):
                note["title"], tags[:] = "Plan review, Dec 9", sorted(tags + ["role/review-record"])
    return out


def sprint_codes(out):
    return [m.group(1) for m in re.finditer(r"^- (SP\d+[A-Z]?)\b", out, re.M)]


def check_role_lookup():
    import importlib.util
    s = PLUGINS / "bandit-dev" / "skills" / "sprint"
    script = s / "scripts" / "check_sprint.py"
    bad, cases = [], 0
    with tempfile.TemporaryDirectory() as tmp:
        for f in sorted(NOTES_FIXTURES.glob("*/*-sprint-notes.json")):
            data = json.loads(f.read_text(encoding="utf-8"))
            conv = plain_named(data)
            if conv == data:
                continue
            dest = Path(tmp) / f.parent.name / f.name
            dest.parent.mkdir()
            dest.write_text(json.dumps(conv), encoding="utf-8")
            old, new = run_script(script, "--notes", str(f)), run_script(script, "--notes", str(dest))
            cases += 1
            if old[0] != new[0] or sprint_codes(old[1]) != sprint_codes(new[1]):
                bad.append(f"{f.parent.name}: titles → {old[0]} {sprint_codes(old[1])}, role tags → {new[0]} {sprint_codes(new[1])}")
        spec = importlib.util.spec_from_file_location("sprint_data", s / "scripts" / "sprint_data.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        conv = Path(tmp) / "sprint-data" / "garden-sprint-notes.json"
        conv.parent.mkdir()
        conv.write_text(json.dumps(plain_named(json.loads(Path(notes_fixture("SprintData")).read_text(encoding="utf-8")))),
                        encoding="utf-8")
        waves, _ = mod.collect(mod.load_notes(conv), "garden")
        if mod.to_csv(waves) != (ROOT / "tests" / "fixture-expected" / "sprint-data.csv").read_text(encoding="utf-8"):
            bad.append("sprint_data.py on the role-tagged SprintData differs from tests/fixture-expected/sprint-data.csv")
        keys = {n["title"]: n["key"] for n in mod.load_notes(conv)["notes"]}
        if keys.get("Sprint targets") != "garden-sprint-targets":
            bad.append("the role-tagged targets note is not found as the project's targets note")
        # The rule's own self-test: papers renamed without their role tags are lost, so the comparison can fail.
        good = json.loads(Path(notes_fixture("Good")).read_text(encoding="utf-8"))
        bare = plain_named(good)
        for note in bare["notes"]:
            note["tags"] = [x for x in note["tags"] if not x.startswith("role/")]
        mutant = Path(tmp) / "mutant" / "garden-sprint-notes.json"
        mutant.parent.mkdir()
        mutant.write_text(json.dumps(bare), encoding="utf-8")
        lost = not sprint_codes(run_script(script, "--notes", str(mutant))[1])
    report("RL1", not bad and cases >= 10 and not lost,
           f"check_sprint.py gives the same result on {cases} fixtures with plain-named, role-tagged papers as on their "
           "older titles; sprint_data.py and the targets note too" if not bad and cases >= 10 and not lost
           else f"{'; '.join(bad[:6])}; {cases} fixtures compared; Good → {lost} (BM-57)")


# ── RL2 · no skill finds a note by an older title pattern outside the files that name older titles (BM-57) ─
TITLE_PATTERN = re.compile(r"`\{(?:project|slug|domain)\}-[a-z{}\-]+`")
OLDER_TITLE_HOMES = {"notes/references/conventions.md", "sprint/references/templates.md", "tasks/references/hard-rules.md",
                     "sprint/references/close.md"}


def check_no_title_lookup():
    hits = []
    for f in sorted(PLUGINS.rglob("*.md")):
        rel = "/".join(f.relative_to(PLUGINS).parts[-3:])
        if rel in OLDER_TITLE_HOMES:
            continue
        for i, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            hits += [f"{f.relative_to(ROOT)}:{i} {m.group(0)}" for m in TITLE_PATTERN.finditer(line)]
    probes = {"`{project}-sprint-{name}-progress`": True, "`{slug}-current-state`": True, "`{domain}-audit-stamps`": True,
              "`.sprint/{project}-sprint-notes.json`": False, "`{slug}:{path}`": False, "`{prefix}-{task}`": False}
    wrong = [p for p, want in probes.items() if bool(TITLE_PATTERN.search(p)) != want]
    ok = not hits and not wrong
    report("RL2", ok, f"no older title pattern outside the {len(OLDER_TITLE_HOMES)} files that name older titles "
           f"({len(probes)} self-test lines)" if ok else f"title patterns in {hits[:8]}{' …' if len(hits) > 8 else ''}; "
           f"self-test wrong on {wrong} (BM-57)")

# ── MD1 · each part of a sprint names its model: wave and card agents Sonnet, the reviewers Opus (BM-T31) ─
def agent_front(path):
    text = path.read_text(encoding="utf-8")
    return text.split("---", 2)[1] if text.count("---") >= 2 else ""


def check_models():
    dev = PLUGINS / "bandit-dev"
    refs = dev / "skills" / "sprint" / "references"
    run = " ".join((refs / "run.md").read_text(encoding="utf-8").split())
    plan = " ".join((refs / "plan.md").read_text(encoding="utf-8").split())
    execute = " ".join((refs / "execute.md").read_text(encoding="utf-8").split())
    bad = []
    for want, where in (("**Launch one subagent** (the Agent tool, type `general-purpose`, model `sonnet`)", "loop step 1, the wave agent"),
                        ("(the Agent tool, type `general-purpose`, model `sonnet`, in the background)", "Side by side step 2, the card agents"),
                        ("The orchestrator stays on the model the user started this chat with; the helper never sets it.", "Rules, Models")):
        if want not in run:
            bad.append(f"run.md {where} lacks {want!r}")
    if re.search(r"type `general-purpose`(?!, model `sonnet`)", run):
        bad.append("run.md launches a general-purpose agent with no model `sonnet`")
    for name, model, effort in (("plan-reviewer", "opus", "high"), ("ux-reviewer", "opus", "high"), ("wave-records", "sonnet", None)):
        front = agent_front(dev / "agents" / f"{name}.md")
        if not re.search(rf"^model: {model}$", front, re.M):
            bad.append(f"agents/{name}.md does not name model: {model}")
        if effort and not re.search(rf"^effort: {effort}$", front, re.M):
            bad.append(f"agents/{name}.md does not name effort: {effort}")
    if "(Opus, high effort)" not in plan:
        bad.append("plan.md step 11 does not say the plan reviewer runs on Opus, high effort")
    if "Explore`) on the lightest model, Haiku, at low effort" not in execute:
        bad.append("execute.md step 4c no longer sends searches to Explore on Haiku at low effort")
    docs = [ROOT / "docs" / "cheat-sheet.md", ROOT / "docs" / "pipeline.md", ROOT / "README.md"]
    tops = [str(f.relative_to(ROOT)) for f in [*PLUGINS.rglob("*.md"), *docs] if "top model" in f.read_text(encoding="utf-8")]
    if tops:
        bad.append(f"'the top model' still names a reviewer's model in {tops}")
    report("MD1", not bad, "wave and card agents launched on Sonnet, the orchestrator's model left to the user, "
           "plan-reviewer and ux-reviewer on Opus at high effort, wave-records on Sonnet, searches on Haiku" if not bad
           else "; ".join(bad) + " (BM-T31)")


# ── FB1 · no file under plugins/ names Fable: the user picks it himself (BM-T31) ─
FABLE = re.compile(r"\bfable\b", re.I)


def check_no_fable():
    files = [p for p in PLUGINS.rglob("*") if p.is_file() and "__pycache__" not in p.parts]
    hits = []
    for p in sorted(files):
        try:
            text = p.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        hits += [f"{p.relative_to(ROOT)}:{i}" for i, line in enumerate(text.splitlines(), 1) if FABLE.search(line)]
    probes = {"model: fable": True, "Fable 5.2": True, "claude-fable-5-2": True, "fables": False, "affable": False}
    wrong = [s for s, n in probes.items() if bool(FABLE.search(s)) != n]
    ok = not hits and not wrong
    report("FB1", ok, f"no file under plugins/ names Fable ({len(files)} files, {len(probes)} self-test lines)" if ok
           else f"Fable named in {hits[:10]}{' …' if len(hits) > 10 else ''}; self-test wrong on {wrong} (BM-T31)")


# ── SS1 · independent cards of one wave are built side by side, one agent and one working copy each (BM-18) ─
def check_side_by_side():
    sprint = PLUGINS / "bandit-dev" / "skills" / "sprint"
    refs = {n: (sprint / "references" / n).read_text(encoding="utf-8") for n in ("run.md", "plan.md", "execute.md", "templates.md")}
    skill = (sprint / "SKILL.md").read_text(encoding="utf-8")
    bad = []
    side = refs["run.md"].split("\n## Side by side\n", 1)[-1].split("\n## ", 1)[0] if "\n## Side by side\n" in refs["run.md"] else ""
    for need in ("git worktree add .claude/worktrees/{card}", "READY TO MERGE", "one at a time, in the wave's order",
                 "says which ones it waits for and ends its turn", "at most one card that adds a migration", "The trial.",
                 "clearly under its cards' sum"):
        if need not in side:
            bad.append(f"run.md → Side by side lacks `{need}`")
    if "Never two wave agents at once" in refs["run.md"] or "two agents never share a working copy, the trunk or a migration number" not in refs["run.md"]:
        bad.append("run.md's rule is not narrowed to what it protects (a working copy, the trunk, a migration number)")
    if "`Side by side: {card}, {card} (wave {n})`" not in refs["plan.md"] or "at most one of them adds a migration" not in refs["plan.md"]:
        bad.append("plan.md step 6 does not write the Side by side line with its conditions")
    if "Side by side only under `run`" not in refs["execute.md"] or "its wait for the lock" not in refs["execute.md"]:
        bad.append("execute.md does not keep side by side to run, or the summary has no lock wait")
    if "`Side by side:` line" not in refs["templates.md"] or "two agents in one working copy" not in skill:
        bad.append("templates.md (plan, wave note) or SKILL.md's Never does not carry the side-by-side rule")
    got, out = run_script(sprint / "scripts" / "wave_flow.py", "--logs", str(ROOT / "tests" / "fixture-logs-side"),
                          "--since", "2026-11-25T09:00:00Z", "--verify", "make verify", "--test", "^run-tests", cwd=ROOT)
    for want in ("- Time: 1:00 · per card: AB-1 0:40, AB-2 0:30", "- Side by side: 2 cards in 2 chats · wave clock 1:00 · cards' sum 1:10",
                 "- Per card: AB-1 30 K, AB-2 40 K"):
        if want not in out:
            bad.append(f"wave_flow on two card agents lacks {want!r} ({got})")
    report("SS1", not bad, "; ".join(bad) or "side by side: the plan's line and its conditions, one agent and one working copy per card "
           "under run only, merges and migration numbers one at a time in the wave's order, the full check behind its lock with "
           "its wait reported, the trial and when it is kept; wave_flow times each card in its own log and sets the wave's clock "
           "beside the cards' sum")


def main(argv):
    use_cli = "--no-cli" not in argv
    check_manifests()
    check_validate(use_cli)
    check_no_bin()
    check_versions()
    check_tags()
    check_g6()
    check_denylist()
    check_removed_tools()
    check_bridge_names()
    check_board_type()
    check_app_tools()
    check_rewards()
    check_error_rows()
    check_copies()
    check_changelog_entry()
    check_cheat_sheet()
    check_r15()
    check_guard_pin()
    check_l1()
    check_l2()
    check_l4()
    check_l8()
    check_t1()
    check_house_lint()
    check_audit_contract()
    check_audit_fixtures()
    check_sp7()
    check_sp8()
    check_sp9()
    check_no_decide_and_continue()
    check_execution_by_date()
    check_debug_push()
    check_staging_step()
    check_staging_wait()
    check_design_card()
    check_ux_switch()
    check_ux_journeys()
    check_ux_map()
    check_ux_review()
    check_ux_session()
    check_ux_gates()
    check_plan_existing_sprint()
    check_wave_flow()
    check_sprint_data()
    check_estimate()
    check_sprint_targets()
    check_sp11()
    check_design_handover()
    check_gate_order()
    check_waves()
    check_vault_out()
    check_hard_rules()
    check_sp13()
    check_sp14()
    check_sp15()
    check_sp16()
    check_sprint_folder()
    check_notes_file_build()
    check_planning_tags()
    check_projects()
    check_board_documents()
    check_app_compat()
    check_wave_order()
    check_debug_card()
    check_debug_resume_ui()
    check_design_link()
    check_design_sync()
    check_tag_creation()
    check_approval_line()
    check_check_lines()
    check_recipe()
    check_contract()
    check_release_guard()
    check_gate_wait()
    check_credential_guard()
    check_stop_gate()
    check_dependency_gate()
    check_subtask_gate()
    check_work_gate()
    check_completion_gate()
    check_description_gate()
    check_todo_name()
    check_card_ids()
    check_code_changed()
    check_testdata()
    check_wave_note()
    check_delivered_once()
    check_one_card_wave()
    check_retired_text()
    check_wave_records()
    check_side_by_side()
    check_models()
    check_role_lookup()
    check_no_title_lookup()
    check_no_fable()
    check_l5()
    check_humanize()
    for rule, ok, msg in results:
        print(f"{'✅' if ok else '❌'} {rule} {msg}")
    failed = [r for r, ok, _ in results if not ok]
    print(f"check_repo: FAIL ({', '.join(failed)})" if failed
          else f"check_repo: OK ({len(results)} rules)")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

# 🔗 Dependencies

> What changes together. A change is **done** only when every place its row names is updated too,
> or checked and needs nothing. `python3 scripts/done_check.py` reads this table: it lists every
> file changed since the last release and, for each row it triggers, each place to update, done or
> open. The gate (`scripts/check_repo.py`) enforces the rows marked 🔒 on its own.

## 📋 The map

The first column is what changed (paths, `*` and `**` allowed). The second is what changes with it.
The third is the rule that enforces it, if one does.

| When this changes | Also update | Enforced by |
|---|---|---|
| `plugins/**` | `CHANGELOG.md` | 🔒 CL1 |
| `plugins/*/skills/*/SKILL.md` | `docs/cheat-sheet.md` · `README.md` | 🔒 CS1 (commands) |
| `plugins/*/skills/*/references/*.md` | `docs/cheat-sheet.md` | 🔒 CS1 (commands) |
| `plugins/*/.claude-plugin/plugin.json` | `.claude-plugin/marketplace.json` · `README.md` · `docs/install.md` | 🔒 M1 |
| `.claude-plugin/marketplace.json` | `README.md` · `docs/install.md` (the "Works with Bandit Brain" row for the new version) | 🔒 M1 · AC1 |
| `plugins/bandit/skills/tasks/references/*.md` | `plugins/bandit/skills/tasks/references/errors.md` · `plugins/bandit-dev/skills/sprint/references/*.md` | — |
| `plugins/bandit/skills/tasks/references/board.md` | `plugins/bandit-dev/skills/sprint/scripts/check_sprint.py` · `plugins/bandit-dev/skills/sprint/scripts/subtask_gate.py` · `plugins/bandit-dev/skills/sprint/scripts/sprint_data.py` (the card id patterns, Card IDs) | 🔒 ID1 |
| `plugins/bandit-dev/skills/sprint/references/*.md` | `docs/pipeline.md` · `docs/cheat-sheet.md` · `CLAUDE.md` (the "Done means released" rule, the approval line) · `docs/decisions.md` | 🔒 EX1 (plan step 12 checks the Execution board by date) · AP1 (the approval line) · DK1 (the debug card, its moves, Process lines, causes and size) · CK1 (check lines, completion at delivery, approvals on the debug card) |
| `plugins/bandit/skills/notes/references/conventions.md` | `plugins/bandit/skills/notes/references/storage-app.md` (Places, Fields, the hub note) · `plugins/bandit/skills/notes/references/model.md` (the inbox rule) · `plugins/bandit/skills/notes/references/commands.md` (lint's Name and Board documents checks, onboard) · `plugins/bandit/skills/project/references/onboard.md` · `plugins/bandit/skills/project/references/output.md` · `plugins/bandit-dev/skills/sprint/references/ux.md` (board documents: the hub, the current state, the reference doc, the experience map) | 🔒 BD1 |
| `plugins/bandit/skills/tasks/references/board.md` | `plugins/bandit/skills/tasks/references/scope.md` · `plugins/bandit/skills/tasks/references/triage.md` · `plugins/bandit/skills/tasks/references/load.md` · `plugins/bandit-dev/skills/sprint/references/plan.md` · `plugins/bandit-dev/skills/sprint/references/close.md` (Projects: how a project is read and never a card's place) | 🔒 PJ1 |
| `plugins/bandit-dev/skills/sprint/scripts/check_sprint.py` | `plugins/bandit-dev/skills/sprint/references/templates.md` (Notes file: its shape, the sprints list, the Stop hook's notices) · `tests/fixture-notes/**` | 🔒 SP1A · SP8 |
| `plugins/bandit/skills/notes/references/other-skills.md` | `plugins/bandit/skills/minutes/references/notes.md` · `plugins/bandit/skills/plan/references/project.md` · `plugins/bandit/skills/plan/references/wbs.md` · `plugins/bandit/skills/clarify/references/deliver.md` (who writes what: the kinds, places and draft rules these writers follow) | — |
| `plugins/bandit/skills/notes/references/conclusions.md` | `plugins/bandit/skills/tasks/references/execution.md` (done and Bulk call it) · `plugins/bandit-dev/skills/sprint/references/close.md` (step 1, unattended) · `plugins/bandit/skills/notes/references/other-skills.md` (who writes what) · `plugins/bandit/skills/notes/references/conventions.md` (§13, the brief's headings) · `plugins/bandit-dev/skills/sprint/references/templates.md` (Brief change log) · `tests/cases.md` | — |
| `plugins/bandit/skills/notes/references/write-safety.md` | `plugins/bandit/skills/notes/references/storage-app.md` | — |
| `plugins/bandit/skills/project/references/project-context.md` | `templates/instructions/*.md` · `plugins/bandit/skills/project/assets/instructions/*.md` · `CLAUDE.md` · `plugins/bandit/skills/finance/references/scope.md` | 🔒 AT2 |
| `templates/instructions/*.md` | `plugins/bandit/skills/project/assets/instructions/*.md` | 🔒 L5 |
| `plugins/bandit/skills/project/references/audit.md` | `docs/cheat-sheet.md` | 🔒 AT2 (tool list) |
| `plugins/bandit/skills/audit/references/structure-rulebook.md` | `plugins/bandit/skills/audit/references/structure-rules.yaml` · `plugins/bandit/skills/audit/scripts/check_structure.py` | 🔒 A1 |
| `plugins/bandit/skills/audit/scripts/check_structure.py` | `tests/fixture-audit/**` (the fixture snapshots) · `plugins/bandit/skills/audit/references/snapshot.md` (the snapshot schema) · `plugins/bandit/skills/audit/references/self-check.md` (the stamp format) · `tests/cases.md` | 🔒 A2 |
| `plugins/bandit/skills/project/scripts/workdir.py` | `plugins/bandit/skills/audit/references/structure-rules.yaml` (its s12 block: the constants and the pinned hash) · `tests/fixture-audit/**` (the pinned hash) · `plugins/bandit/skills/project/references/workdir.md` · `plugins/bandit/skills/audit/references/structure-rulebook.md` (S12) | 🔒 X1 |
| `plugins/bandit/skills/project/references/surfaces.md` | `plugins/bandit/skills/project/references/onboard.md` · `plugins/bandit/skills/project/references/output.md` · `plugins/bandit/skills/audit/references/self-check.md` (how a surface is told) · `docs/install.md` | — |
| `plugins/bandit-dev/skills/sprint/scripts/recipe.py` | `plugins/bandit-dev/skills/sprint/references/bandit-yaml.md` · `docs/bandit-yaml.md` · `bandit.yaml` · `tests/fixture-app/**` | 🔒 Y1 · Y2 |
| `plugins/bandit-dev/skills/sprint/references/bandit-yaml.md` | `plugins/bandit-dev/skills/sprint/scripts/recipe.py` · `docs/bandit-yaml.md` | 🔒 Y2 |
| `docs/bandit-yaml.md` | `plugins/bandit-dev/skills/sprint/references/bandit-yaml.md` · `bandit.yaml` | — |
| `plugins/bandit-dev/hooks/hooks.json` | `README.md` · `docs/decisions.md` | — |
| `plugins/bandit-dev/skills/sprint/scripts/dependency_gate.py` | `docs/decisions.md` · `README.md` | 🔒 DG1 |
| `plugins/bandit-dev/skills/sprint/scripts/subtask_gate.py` | `plugins/bandit-dev/hooks/hooks.json` · `plugins/bandit-dev/skills/sprint/references/plan.md` (steps 7 and 12) · `plugins/bandit-dev/skills/sprint/references/templates.md` (Check lines: the four titles) · `plugins/bandit/skills/tasks/references/dev-workflow.md` (plan-tech: the rule's home named in the refusal) · `plugins/bandit-dev/skills/sprint/scripts/completion_gate.py` (record_path) · `README.md` · `docs/decisions.md` (RS29, RS67) | 🔒 SB1 |
| `plugins/bandit-dev/skills/sprint/scripts/completion_gate.py` | `plugins/bandit-dev/hooks/hooks.json` · `plugins/bandit-dev/skills/sprint/references/templates.md` (Check lines) · `plugins/bandit-dev/skills/sprint/scripts/subtask_gate.py` (imports record_path) · `README.md` · `docs/decisions.md` (HK6) | 🔒 CP1 |
| `plugins/bandit-dev/skills/sprint/scripts/description_gate.py` | `plugins/bandit-dev/hooks/hooks.json` · `plugins/bandit/skills/tasks/references/board.md` (Card descriptions) · `plugins/bandit-dev/skills/sprint/references/templates.md` (Debug card) · `README.md` · `docs/decisions.md` (HK4) | 🔒 DF1 |
| `plugins/bandit-dev/skills/sprint/scripts/code_changed.py` | `plugins/bandit-dev/skills/sprint/references/templates.md` (Gate order) · `plugins/bandit-dev/skills/sprint/references/debug.md` · `plugins/bandit-dev/skills/sprint/references/release.md` · `plugins/bandit-dev/skills/sprint/references/run.md` · `plugins/bandit-dev/skills/sprint/references/execute.md` · `docs/decisions.md` (RS30) | 🔒 FC1 · GO1 |
| `plugins/bandit-dev/skills/sprint/scripts/wave_flow.py` | `tests/fixture-logs/**` · `plugins/bandit-dev/skills/sprint/references/templates.md` (the wave report's Flow and Tokens blocks, including tokens by source, hooks and the estimated cost with its price date) · `docs/decisions.md` (RS14, RS26) | 🔒 WF1 |
| `plugins/bandit-dev/skills/sprint/scripts/sprint_data.py` | `tests/fixture-notes/SprintData/**` · `tests/fixture-expected/sprint-data.csv` · `plugins/bandit-dev/skills/sprint/references/templates.md` (the Sprint data section, the Notes file section and the Filenames rows) · `plugins/bandit-dev/skills/sprint/references/homes.md` · `plugins/bandit-dev/skills/sprint/references/execute.md` · `plugins/bandit-dev/skills/sprint/references/close.md` · `docs/decisions.md` (RS27) · `tests/fixture-estimate/estimate.csv` (the estimate) | 🔒 SD1 · ES1 |
| `plugins/bandit-dev/skills/sprint/scripts/sprint_targets.py` | `tests/fixture-notes/SprintData/**` (the targets note) · `tests/fixture-expected/sprint-targets-*.md` · `plugins/bandit-dev/skills/sprint/scripts/sprint_data.py` (its measures list and their directions) · `plugins/bandit-dev/skills/sprint/references/templates.md` (Sprint targets, the Targets block, Lessons) · `plugins/bandit-dev/skills/sprint/references/execute.md` · `plugins/bandit-dev/skills/sprint/references/close.md` · `docs/decisions.md` (RS28) | 🔒 KP1 |
| `plugins/bandit-dev/skills/sprint/scripts/check_sprint.py` | `tests/fixture-notes/**` · `plugins/bandit-dev/hooks/hooks.json` (the Stop hook) · `plugins/bandit-dev/skills/sprint/references/templates.md` (the ledger and wave report shapes, the Notes file section) · `plugins/bandit-dev/skills/sprint/references/plan.md` (Closed-sprint check) · `plugins/bandit-dev/skills/sprint/references/close.md` (step 4) · `plugins/bandit/skills/audit/references/structure-rulebook.md` (what the sprint checker scores) · `docs/decisions.md` (RS32, RS36) | 🔒 SP7 · SP8 · SP9 · SP11 · SP12 · SP15 |
| `plugins/bandit-dev/skills/sprint/references/plan.md` (step 7: Already there, Build steps, Handover map) | `plugins/bandit-dev/skills/sprint/references/templates.md` (Plan note) · `plugins/bandit-dev/skills/sprint/references/execute.md` (The wave, step 4) · `plugins/bandit-dev/agents/plan-reviewer.md` (pass 3, Instructions) · `plugins/bandit-dev/skills/sprint/scripts/check_sprint.py` (SP16) · `tests/fixture-notes/InstructionsGood/**`, `tests/fixture-notes/InstructionsBad/**` · `docs/decisions.md` (RS60) | 🔒 SP16 |
| `plugins/bandit-dev/skills/sprint/references/templates.md` (Papers: the sprint folder, `sprintId`) | `plugins/bandit-dev/agents/wave-records.md` (Handover report) · `plugins/bandit/skills/notes/references/storage-app.md` (Create without a duplicate, step 4) · `docs/decisions.md` (RS63) · the README and install compatibility rows (app v0.61.0) | 🔒 SF1 |
| `plugins/bandit-dev/skills/sprint/scripts/release_guard.py` | `plugins/bandit-dev/skills/sprint/references/release.md` · `plugins/bandit-dev/skills/sprint/references/bandit-yaml.md` · `docs/bandit-yaml.md` · `tests/fixture-app/bandit.notes-after-bump.yaml` · `docs/decisions.md` (RS33) | 🔒 RG1 · Y2 |
| `plugins/bandit-dev/skills/sprint/scripts/staging_wait.py` | `plugins/bandit-dev/skills/sprint/references/execute.md` (Pushing, Staging step) · `plugins/bandit-dev/skills/sprint/references/bandit-yaml.md` · `docs/decisions.md` | 🔒 SW1 · ST1 |
| `plugins/bandit-dev/hooks/hooks.json` (the Stop and SubagentStop hooks) | `plugins/bandit-dev/skills/sprint/references/execute.md` (The wave, step 4b) · `tests/fixture-gate/**` · `README.md` · `docs/decisions.md` (HK5) | 🔒 GW1 |
| `plugins/bandit-dev/skills/sprint/scripts/stop_gate.py` | `plugins/bandit-dev/skills/sprint/references/bandit-yaml.md` · `docs/bandit-yaml.md` · `docs/decisions.md` | 🔒 SG1 |
| `plugins/bandit-dev/skills/sprint/scripts/credential_guard.py` | `plugins/bandit-dev/skills/sprint/references/bandit-yaml.md` · `docs/bandit-yaml.md` · `docs/decisions.md` | 🔒 CG1 |
| `plugins/bandit-dev/skills/sprint/references/ux.md` · `plugins/bandit-dev/agents/ux-reviewer.md` | `plugins/bandit-dev/skills/sprint/references/plan.md` (step 2, the UX review) · `plugins/bandit/skills/tasks/references/dev-workflow.md` (Journeys, the owed lines) · `plugins/bandit/skills/project/references/project-context.md` (the ux line) · `tests/fixture-ux/**` · `docs/pipeline.md` · `docs/cheat-sheet.md` | 🔒 UX1–UX5 |
| `scripts/check_repo.py` | `docs/decisions.md` · `docs/dependencies.md` · `CHANGELOG.md` | — |
| `scripts/release.py` | `docs/install.md` · `CONTRIBUTING.md` | — |
| `.claude/settings.json` | `docs/decisions.md` | 🔒 G6 (skill denies) |
| `README.md` | `docs/install.md` (the requirements table) | — |
| `docs/install.md` | `README.md` (the requirements table) | — |

## 🌐 Changes from outside the repo

These start outside, so no file here triggers them. Each has its own check.

| When | Also update | Caught by |
|---|---|---|
| The app adds, removes or renames an assistant tool | Every skill naming it; `CURRENT_TOOLS`, `FINANCE_TOOLS` and `REMOVED_TOOLS` in `scripts/check_repo.py`; the tool list in `plugins/bandit/skills/project/references/audit.md`; `plugins/bandit/skills/tasks/references/errors.md` or `plugins/bandit/skills/finance/references/errors.md` (codes); `README.md` and `docs/install.md` (app version needed); a smoke run on staging; then each project runs `/bandit:project audit` | 🔒 AT1 (app clone on Bandit Port), MT1, BR1 (names renamed for Boards) |
| The app changes a tool's behaviour (a gate, an order, a refusal) | The skill reference that describes it (for the note tools, `plugins/bandit/skills/notes/references/storage-app.md`), checked live on staging; `errors.md` | Staging smoke run |
| The Project Context block changes | Every project's instructions and Claude Code `CLAUDE.md`: each project runs `/bandit:project audit` | The audit's Project Context check |

## ☑️ Checked, nothing to change

A place the done check lists as open, checked and found to need nothing for this release. One line
each: the path as the map writes it, then why. `scripts/release.py --write` empties this list.

- `README.md`: the notes SKILL.md row changed in wording only (an app project's hub); the README names the skill, not its onboard rows (BM-52)
- `plugins/bandit/skills/notes/references/model.md`: it defines projects of the Project Context and the domain scope; nothing in it names a column for the hub or a current state note (BM-52)
- `plugins/bandit/skills/project/references/onboard.md`: bandit:project onboards a project folder and its board; onboarding an app project through it is out of BM-52's scope
- `plugins/bandit/skills/project/references/output.md`: same as onboard.md, it writes a plain board's two board documents (BM-52)
- `plugins/bandit-dev/skills/sprint/references/ux.md`: the experience map is a board document on a plain board; nothing about projects (BM-52)
- `docs/dependencies.md`: no new rule or map row; BD1 already maps conventions.md (BM-52), UX2 to UX4 map the UX files (BM-53)
- `plugins/bandit/skills/tasks/references/errors.md`: no new refusal code; Journeys never refuse (BM-53)
- `CLAUDE.md`: no project setting changes; the repo's own rules are untouched (BM-53)
- `plugins/bandit-dev/skills/sprint/references/templates.md`: plan step 2 changed only in when the review log entry is written; no paper's shape changed (BM-53)
- `plugins/bandit-dev/skills/sprint/references/execute.md`: execution does not read the review log or Journeys' endings beyond Acceptance lines, which it already carries (BM-53)
- `plugins/bandit-dev/agents/plan-reviewer.md`: plan step 2's change is the log entry's timing; the plan reviewer's passes are unchanged (BM-53)
- `plugins/bandit-dev/skills/sprint/scripts/check_sprint.py`: no SP rule reads the review log or the Journeys (BM-53)
- `tests/fixture-notes/InstructionsGood/**`: SP16 reads plan blocks that BM-53 does not change
- `tests/fixture-notes/InstructionsBad/**`: same as InstructionsGood (BM-53)
- `plugins/bandit/skills/project/references/project-context.md`: the `ux:` line is unchanged (BM-53)
- `templates/instructions/*.md`: the templates carry the required keys only; `uxgates` is optional and added on the user's word (BM-54)
- `plugins/bandit/skills/project/assets/instructions/*.md`: the shipped copies of the templates, same as above (BM-54)
- `plugins/bandit/skills/finance/references/scope.md`: reads only the `finance` line (BM-54)
- `plugins/bandit/skills/audit/references/self-check.md`: it builds its snapshot per snapshot.md, which now holds the UX reads; the stamp copies the Project Context as written, `uxgates` included (BM-54)
- `plugins/bandit-dev/hooks/hooks.json`: the Stop hook already runs `check_sprint.py --hook`, which now holds SP17 (BM-54)
- `plugins/bandit-dev/skills/sprint/references/close.md`: close reads no UX line (BM-54)
- `plugins/bandit-dev/agents/wave-records.md`: the records agent writes no ledger At a glance line (BM-54)

## ✅ Before saying done

1. `python3 scripts/check_repo.py` is green.
2. `python3 scripts/done_check.py` shows nothing open: each place is updated, or listed under **Checked, nothing to change** with why. `scripts/release.py` refuses while anything is open.
3. Behaviour that depends on the app was run on staging.
4. The output of both goes to the user with the report.

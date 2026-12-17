# 🚀 Install, update and set up

> How to install the `bandit-brain` marketplace on Claude.ai and Claude Code, keep it updated, set up a first project, and cut a release.

## 1. Before you start

| You need | Why |
|---|---|
| A paid Claude plan (Pro, Max, Team or Enterprise) | Plugins on Claude.ai need one |
| Claude.ai → Settings → Capabilities → **Code execution and file creation** on | Skills run in the code sandbox |
| The **Bandit Brain** MCP server connected, on app v0.41.0 or later: the one with inbox groups (`manage_inbox_groups`) besides sprints as records (`get_sprints`, `manage_sprints`), board profiles and tag view, serving the 21 assistant tools under their Board names (`get_context`, `list_tasks`, `create_tasks`, `update_tasks`, `manage_boards` …) | The task board: `tasks`, `audit`, `project`, `sprint`, `testdata`; Finance (`finance`) needs app v0.31.0 or later, which serves the 18 `finance_*` tools; card reads in `notes` and `plan`; saving a spec as a card in `clarify`. After an app upgrade, reconnect the connector so it loads the new tool list |
| The **Bandit Brain** app on v0.55.0 or later for notes: the 17 `notes_*` tools and `search` | Every note a helper writes (`notes`, `minutes`, `plan`, `clarify`, `rewrite`, `finance` reviews, `tasks` briefs and plans, `sprint` papers, `audit` reports) |
| The **Bandit Brain** app release that ships the Rewards tools (after v0.57.0; v0.57.0 does not), with Tasks on and Rewards allowed for the Account: the 12 `rewards_*` tools | Rewards in `tasks`: `coins`, `shop`, `games`. Without them those commands say Rewards is not on and stop |
| The **Bandit Brain** app on v0.56.0 or later for sprints: waves, lands-after links, pause, replan and cancel | `bandit-dev:sprint`; the sprint and link rules of `bandit:tasks` |
| A file storage connector (Nextcloud, a drive) | Not needed. Since 2.0.0 no skill reads or writes one |
| Gmail connected (optional) | `/bandit:tasks email` |

### Works with Bandit Brain

| Marketplace | Bandit Brain app, at least | Finance, at least |
|---|---|---|
| 0.16.0 | v0.41.0 | same |
| 0.16.1 | v0.41.0 | same |
| 0.17.0 | v0.41.0 | same |
| 0.18.0 | v0.41.0 | same |
| 0.19.0 | v0.41.0 | same |
| 0.20.0 | v0.41.0 | same |
| 2.0.0 | v0.56.0 | same |
| 2.1.0 | v0.56.0 | same |
| 2.2.0 | v0.56.0 | same |
| 2.3.0 | v0.56.0; Rewards (`coins`, `shop`, `games`) needs the app release after v0.57.0 that ships the Rewards tools | same |
| 2.4.0 | v0.56.0; Rewards (`coins`, `shop`, `games`) needs the app release after v0.57.0 that ships the Rewards tools | same |
| 2.5.0 | v0.56.0; Rewards (`coins`, `shop`, `games`) needs the app release after v0.57.0 that ships the Rewards tools | same |
| 2.6.0 | v0.56.0; Rewards (`coins`, `shop`, `games`) needs the app release after v0.57.0 that ships the Rewards tools | same |
| 2.7.0 | v0.56.0; Rewards (`coins`, `shop`, `games`) needs the app release after v0.57.0 that ships the Rewards tools; a sprint's papers go into its sprint folder with v0.61.0 (`sprintId` on `notes_create` and `notes_set_fields`) | same |
| 2.8.0 | v0.56.0; Rewards (`coins`, `shop`, `games`) needs the app release after v0.57.0 that ships the Rewards tools; a sprint's papers go into its sprint folder with v0.61.0 (`sprintId` on `notes_create` and `notes_set_fields`); the UX journeys use no newer tool | same |
| 2.8.1 | v0.56.0; Rewards (`coins`, `shop`, `games`) needs the app release after v0.57.0 that ships the Rewards tools; a sprint's papers go into its sprint folder with v0.61.0 (`sprintId` on `notes_create` and `notes_set_fields`); the UX journeys use no newer tool | same |
| 2.9.0 | v0.56.0; Rewards (`coins`, `shop`, `games`) needs the app release after v0.57.0 that ships the Rewards tools; a sprint's papers go into its sprint folder with v0.61.0 (`sprintId` on `notes_create` and `notes_set_fields`); the UX tooling (map, review session, review log) uses only note tools the app already has (`notes_file`, `notes_update_section`) | same |
| 2.10.0 | v0.56.0; Rewards (`coins`, `shop`, `games`) needs the app release after v0.57.0 that ships the Rewards tools; a sprint's papers go into its sprint folder with v0.61.0 (`sprintId` on `notes_create` and `notes_set_fields`); the writing check (`humanize`) and the house style use no app tool | same |
| 2.10.1 | v0.56.0; Rewards (`coins`, `shop`, `games`) needs the app release after v0.57.0 that ships the Rewards tools; a sprint's papers go into its sprint folder with v0.61.0 (`sprintId` on `notes_create` and `notes_set_fields`); the writing check (`humanize`) and the house style use no app tool; the sub-task gate's fix (BM-48) uses no new app tool | same |
| 2.11.0 | v0.56.0; Rewards (`coins`, `shop`, `games`) needs the app release after v0.57.0 that ships the Rewards tools; a sprint's papers go into its sprint folder with v0.61.0 (`sprintId` on `notes_create` and `notes_set_fields`); reading projects (BM-31) needs the app release after v0.62.0 that ships the assistant's project tools (BB-442), and an app without them reads as before; the sprint checker's fix (BM-50) and board documents (BM-51) use no new app tool | same |
| 2.15.0 | v0.56.0; Rewards (`coins`, `shop`, `games`) needs the app release after v0.57.0 that ships the Rewards tools; a sprint's papers go into its sprint folder with v0.61.0 (`sprintId` on `notes_create` and `notes_set_fields`); reading projects (BM-31) and an app project's hub (BM-52) need the app release after v0.62.0 that ships the assistant's project tools (BB-442), and an app without them reads as before; Back and forms in the Journeys (BM-53), the UX gates and audit rule S17 (BM-54) and planning an existing sprint (BM-T29) use no new app tool | same |
| 2.16.0 | v0.56.0; Rewards (`coins`, `shop`, `games`) needs the app release after v0.57.0 that ships the Rewards tools; a sprint's papers go into its sprint folder with v0.61.0 (`sprintId` on `notes_create` and `notes_set_fields`); reading projects (BM-31) and an app project's hub (BM-52) need the app release after v0.62.0 that ships the assistant's project tools (BB-442), and an app without them reads as before; Back and forms in the Journeys (BM-53), the UX gates and audit rule S17 (BM-54) planning an existing sprint (BM-T29) and the Stop hooks' change (BM-58) use no new app tool | same |
| 2.16.1 | v0.56.0; Rewards (`coins`, `shop`, `games`) needs the app release after v0.57.0 that ships the Rewards tools; a sprint's papers go into its sprint folder with v0.61.0 (`sprintId` on `notes_create` and `notes_set_fields`); reading projects (BM-31) and an app project's hub (BM-52) need the app release after v0.62.0 that ships the assistant's project tools (BB-442), and an app without them reads as before; Back and forms in the Journeys (BM-53), the UX gates and audit rule S17 (BM-54) planning an existing sprint (BM-T29) and the Stop hooks' change (BM-58) use no new app tool | same |
| 2.17.0 | v0.56.0; Rewards (`coins`, `shop`, `games`) needs the app release after v0.57.0 that ships the Rewards tools; a sprint's papers go into its sprint folder with v0.61.0 (`sprintId` on `notes_create` and `notes_set_fields`); reading projects (BM-31) and an app project's hub (BM-52) need the app release after v0.62.0 that ships the assistant's project tools (BB-442), and an app without them reads as before; Back and forms in the Journeys (BM-53), the UX gates and audit rule S17 (BM-54) planning an existing sprint (BM-T29) and the Stop hooks' change (BM-58) and the debug resume, UI Spec step and plans per model (BM-59) use no new app tool | same |
| 2.17.1 | v0.56.0; Rewards (`coins`, `shop`, `games`) needs the app release after v0.57.0 that ships the Rewards tools; a sprint's papers go into its sprint folder with v0.61.0 (`sprintId` on `notes_create` and `notes_set_fields`); reading projects (BM-31) and an app project's hub (BM-52) need the app release after v0.62.0 that ships the assistant's project tools (BB-442), and an app without them reads as before; Back and forms in the Journeys (BM-53), the UX gates and audit rule S17 (BM-54) planning an existing sprint (BM-T29) and the Stop hooks' change (BM-58) and the debug resume, UI Spec step and plans per model (BM-59) and the design wave's unmeasured Numbers cell (BM-60) use no new app tool | same |
| 2.18.0 | v0.56.0; Rewards (`coins`, `shop`, `games`) needs the app release after v0.57.0 that ships the Rewards tools; a sprint's papers go into its sprint folder with v0.61.0 (`sprintId` on `notes_create` and `notes_set_fields`); reading projects (BM-31) and an app project's hub (BM-52) need the app release after v0.62.0 that ships the assistant's project tools (BB-442), and an app without them reads as before; Back and forms in the Journeys (BM-53), the UX gates and audit rule S17 (BM-54) planning an existing sprint (BM-T29) and the Stop hooks' change (BM-58) and the debug resume, UI Spec step and plans per model (BM-59) the design wave's unmeasured Numbers cell (BM-60) and the work gate (BM-61) use no new app tool | same |
| 2.19.0 | v0.56.0; Rewards (`coins`, `shop`, `games`) needs the app release after v0.57.0 that ships the Rewards tools; a sprint's papers go into its sprint folder with v0.61.0 (`sprintId` on `notes_create` and `notes_set_fields`); reading projects (BM-31) and an app project's hub (BM-52) need the app release after v0.62.0 that ships the assistant's project tools (BB-442), and an app without them reads as before; Back and forms in the Journeys (BM-53), the UX gates and audit rule S17 (BM-54) planning an existing sprint (BM-T29) and the Stop hooks' change (BM-58) and the debug resume, UI Spec step and plans per model (BM-59) the design wave's unmeasured Numbers cell (BM-60) and the work gate (BM-61) use no new app tool; the move to Doing and a sprint card's completion are refused by the app from v0.67.0 (BM-62): on an older app those two are not checked | same |
| 2.21.0 | v0.56.0; Rewards (`coins`, `shop`, `games`) needs the app release after v0.57.0 that ships the Rewards tools; a sprint's papers go into its sprint folder with v0.61.0 (`sprintId` on `notes_create` and `notes_set_fields`); reading projects (BM-31) and an app project's hub (BM-52) need the app release after v0.62.0 that ships the assistant's project tools (BB-442), and an app without them reads as before; Back and forms in the Journeys (BM-53), the UX gates and audit rule S17 (BM-54) planning an existing sprint (BM-T29) and the Stop hooks' change (BM-58) and the debug resume, UI Spec step and plans per model (BM-59) the design wave's unmeasured Numbers cell (BM-60) and the work gate (BM-61) and the sprint check off the Stop hook (BM-63) use no new app tool; the move to Doing and a sprint card's completion are refused by the app from v0.67.0 (BM-62): on an older app those two are not checked | same |
| 2.20.0 | v0.56.0; Rewards (`coins`, `shop`, `games`) needs the app release after v0.57.0 that ships the Rewards tools; a sprint's papers go into its sprint folder with v0.61.0 (`sprintId` on `notes_create` and `notes_set_fields`); reading projects (BM-31) and an app project's hub (BM-52) need the app release after v0.62.0 that ships the assistant's project tools (BB-442), and an app without them reads as before; Back and forms in the Journeys (BM-53), the UX gates and audit rule S17 (BM-54) planning an existing sprint (BM-T29) and the Stop hooks' change (BM-58) and the debug resume, UI Spec step and plans per model (BM-59) the design wave's unmeasured Numbers cell (BM-60) and the work gate (BM-61) and the sprint check off the Stop hook (BM-63) use no new app tool; the move to Doing and a sprint card's completion are refused by the app from v0.67.0 (BM-62): on an older app those two are not checked | same |
| 2.14.0 | v0.56.0; Rewards (`coins`, `shop`, `games`) needs the app release after v0.57.0 that ships the Rewards tools; a sprint's papers go into its sprint folder with v0.61.0 (`sprintId` on `notes_create` and `notes_set_fields`); reading projects (BM-31) and an app project's hub (BM-52) need the app release after v0.62.0 that ships the assistant's project tools (BB-442), and an app without them reads as before; Back and forms in the Journeys (BM-53), the UX gates and audit rule S17 (BM-54) and planning an existing sprint (BM-T29) use no new app tool | same |
| 2.13.1 | v0.56.0; Rewards (`coins`, `shop`, `games`) needs the app release after v0.57.0 that ships the Rewards tools; a sprint's papers go into its sprint folder with v0.61.0 (`sprintId` on `notes_create` and `notes_set_fields`); reading projects (BM-31) and an app project's hub (BM-52) need the app release after v0.62.0 that ships the assistant's project tools (BB-442), and an app without them reads as before; Back and forms in the Journeys (BM-53), the UX gates and audit rule S17 (BM-54) and planning an existing sprint (BM-T29) use no new app tool | same |
| 2.13.0 | v0.56.0; Rewards (`coins`, `shop`, `games`) needs the app release after v0.57.0 that ships the Rewards tools; a sprint's papers go into its sprint folder with v0.61.0 (`sprintId` on `notes_create` and `notes_set_fields`); reading projects (BM-31) and an app project's hub (BM-52) need the app release after v0.62.0 that ships the assistant's project tools (BB-442), and an app without them reads as before; Back and forms in the Journeys (BM-53), the UX gates and audit rule S17 (BM-54) and planning an existing sprint (BM-T29) use no new app tool | same |
| 2.12.0 | v0.56.0; Rewards (`coins`, `shop`, `games`) needs the app release after v0.57.0 that ships the Rewards tools; a sprint's papers go into its sprint folder with v0.61.0 (`sprintId` on `notes_create` and `notes_set_fields`); reading projects (BM-31) and an app project's hub (BM-52) need the app release after v0.62.0 that ships the assistant's project tools (BB-442), and an app without them reads as before; Back and forms in the Journeys (BM-53), the UX gates and audit rule S17 (BM-54) and planning an existing sprint (BM-T29) use no new app tool | same |
| 1.1.0 | v0.55.0 | same |
| 1.0.2 | v0.55.0 | same |
| 1.0.1 | v0.55.0 | same |
| 1.0.0 | v0.55.0 | same |
| 0.22.0 | v0.51.0 | v0.52.0 |
| 0.21.0 | v0.51.0 | v0.52.0 |
| 0.15.0 | v0.41.0 | same |
| 0.14.0 | v0.41.0 | same |
| 0.13.0 | v0.38.0 | same |
| 0.12.1 | v0.38.0 | same |
| 0.12.0 | v0.38.0 | same |
| 0.11.0 | v0.38.0 | same |
| 0.10.0 | v0.37.0 | same |
| 0.9.0 | v0.36.0 | same |
| 0.8.0 | not recorded | v0.31.0 |
| 0.7.0 | not recorded | v0.31.0 |
| 0.6.0 | not recorded | no Finance skill |
| 0.5.2 | not recorded | no Finance skill |
| 0.5.1 | not recorded | no Finance skill |
| 0.5.0 | not recorded | no Finance skill |
| 0.4.0 | not recorded | no Finance skill |
| 0.3.2 | not recorded | no Finance skill |
| 0.3.1 | not recorded | no Finance skill |
| 0.3.0 | not recorded | no Finance skill |
| 0.2.0 | not recorded | no Finance skill |
| 0.1.1 | not recorded | no Finance skill |
| 0.1.0 | not recorded | no Finance skill |

Each row takes the app need its CHANGELOG entry names; a version that names none keeps the row below it. "Not recorded" means the CHANGELOG names no app version for it. The minimums are the app's release tags. Every release adds its row before it ships; the checker refuses a release without one (`scripts/check_repo.py`, rule AC1).

## 2. Claude.ai (web, desktop, mobile)

1. Customize → Plugins → **Add → Add marketplace** → `l3ocho/bandit-brain-marketplace`.
2. Install **`bandit`**. (`bandit-dev` and `bandit-maker` are for Claude Code: their agents and hooks don't run in chat.)
3. Check: type `/` in a chat on the web; the `bandit` skills are listed with the plugin name. The mobile apps don't list skills in the `/` menu, but a typed command (`/bandit:tasks today`) runs.

## 3. Claude Code

Plugins on your claude.ai account already reach Claude Code: they appear as `bandit@synced` and sync each time Claude Code starts. Install from the command line only on a machine that doesn't use that account:

```
/plugin marketplace add l3ocho/bandit-brain-marketplace
/plugin install bandit@bandit-brain
/plugin install bandit-dev@bandit-brain          # developers
/plugin install bandit-maker@bandit-brain        # maintainers
```

- `bandit-dev` declares `bandit` as a dependency: Claude Code disables it (its hooks and agents included) unless `bandit` is installed too.
- Turn **auto-update** on: `/plugin` → Marketplaces → `bandit-brain` → **Enable auto-update** (off by default for marketplaces outside Anthropic's).

## 4. Update

| Where the plugins come from | How to get a new release |
|---|---|
| Your claude.ai account (web, desktop, mobile, and Claude Code as `@synced`) | In the **Claude desktop app**, switch to the **Chat** tab → Customize → Plugins → **Manage marketplaces** → ⋮ on `bandit-brain-marketplace` → **Check for updates**. Claude Code picks the new version up at its next start (or run `/reload-plugins`) |
| A marketplace added from the Claude Code command line | `/plugin` → Marketplaces → `bandit-brain` → **Update marketplace**, or `claude plugin update bandit@bandit-brain` per plugin |

Known limits on Anthropic's side (as of 2026-10-14):

- The claude.ai web app has no update control for a marketplace you added; use the desktop app.
- In the desktop app, **Check for updates** works from the **Chat** tab only. From the Code tab it fails with "Couldn't check for updates. Try again." ([anthropics/claude-code#86818](https://github.com/anthropics/claude-code/issues/86818)).
- **Sync automatically** on an account marketplace doesn't re-sync when a release is pushed, so every release needs the manual check ([anthropics/claude-code#93825](https://github.com/anthropics/claude-code/issues/93825)).
- `/plugin marketplace update` only refreshes the marketplace's listing; it doesn't update installed plugins.

What changed in each release: [CHANGELOG.md](../CHANGELOG.md). After a release that changes the Project Context or the instruction templates, run `/bandit:project audit` in each project to pick up the new version of its instructions.

## 5. First project

1. Where the project runs: a Claude.ai project's chat, or Claude Code in the project's folder. Run `/bandit:project onboard` there. One proposal covers the hub note, the board and the instructions, with the **Project Context** block every skill reads; in Claude Code it also lists each change to `CLAUDE.md` and `.claude/`. Answer all, a list, or none: nothing is written before.
2. On Claude.ai, paste the instructions it hands over into the project. Then, on either surface, run `/bandit:audit check` there: the project checks in.
3. **Dev projects** (`dev: true`) run in Claude Code, from their repository: add a [`bandit.yaml`](bandit-yaml.md) at the repo root and install the `bandit-dev` plugin.

## 6. Moving from the old standalone skills

If you used the earlier uploaded skills (task board, notes, audit, project settings, clarify, text rewriter, project planner, WBS generator, meeting minutes, skill creator):

- Claude.ai → Customize → Skills: remove the uploaded copies, so no skill appears twice.
- Claude Code: remove their folders from `~/.claude/skills/` (the retired names are listed under D18 in [decisions](decisions.md)), and remove any hand-wired sprint-checker `Stop` hook from `~/.claude/settings.json`; `bandit-dev` ships its own.

## 7. Release (maintainers)

Releases follow [Semantic Versioning](https://semver.org); the three plugins and the marketplace share one version. The rules for major, minor and patch are at the top of the [changelog](../CHANGELOG.md).

```
git checkout development && git pull
python3 scripts/release.py X.Y.Z             # dry run: shows what changes
python3 scripts/release.py X.Y.Z --write     # versions, CHANGELOG date, gate, commit, main, tag
python3 scripts/release.py X.Y.Z --push      # pushes development, main and the tag
```

The pushed tag publishes a [GitHub release](https://github.com/l3ocho/bandit-brain-marketplace/releases) with that version's changelog entry. Then run [tests/cases.md](../tests/cases.md) on each surface you use.

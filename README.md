<div align="center">

<img src="assets/bandit-brain-logo.svg" alt="Bandit Brain logo" width="128" height="128">

# Bandit Brain Marketplace

**Claude skills, agents and hooks that run your task board, your notes and your delivery pipeline: from an idea in the inbox to a tagged release.**

[![Release](https://img.shields.io/github/v/tag/l3ocho/bandit-brain-marketplace?label=release&sort=semver&color=1a1918)](CHANGELOG.md)
[![Gate](https://github.com/l3ocho/bandit-brain-marketplace/actions/workflows/check.yml/badge.svg?branch=development)](https://github.com/l3ocho/bandit-brain-marketplace/actions/workflows/check.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-1a1918)](LICENSE)
[![Claude.ai](https://img.shields.io/badge/Claude.ai-plugin-d97757)](#-install)
[![Claude Code](https://img.shields.io/badge/Claude%20Code-plugin-d97757)](#-install)

[Install](#-install) · [Plugins](#-the-three-plugins) · [Pipeline](#-the-delivery-pipeline) · [Docs](#-documentation) · [Changelog](CHANGELOG.md)

</div>

---

## 🦝 What it is

**Bandit Brain** is a self-hosted task board with an MCP server. This marketplace, `bandit-brain`, teaches Claude to work it the way a disciplined team would, on **Claude.ai** (web, desktop and phone) and in **Claude Code**:

- 📥 **Capture and triage**: brain dumps become cards; every card leaves the inbox with its fields answered and its date set last
- 🗺️ **Domain-aware**: each project works its own board first, reads and writes across its domain, and never sees anything outside it
- 💰 **Money from chat**: log spending in plain words, import a bank CSV with a preview, sort the uncategorised, run the budget month, bills and reconciliation, track investments (room, market values, goals), and see net worth as the app's labelled estimate, never a figure Claude converted
- 🗂️ **Notes that file themselves**: one set of note conventions in the app's Notes, meeting minutes from a recording, clean rewrites of messy text, and a writing check that makes text read like a person wrote it
- 🧭 **From idea to plan**: clarify a fuzzy idea, write a project plan and architecture, break it into a gap-checked WBS
- 🏃 **A sprint pipeline with gates**: plan in waves, an independent plan review, one subagent per wave, test, debug, release on your word
- 🧱 **Rules as code**: structure audits are scored by a script, sprints by a checker, and this repo by its own gate

## 🧩 The three plugins

| Plugin | For | Contents | Runs on |
|---|---|---|---|
| **`bandit`** | Everyone | 10 skills: `tasks` · `notes` · `project` · `audit` · `clarify` · `rewrite` · `humanize` · `plan` · `minutes` · `finance` · hook: work gate (PreToolUse on `git commit`: a commit names a card only once it has the steps of its work as sub-tasks; the app refuses the move to Doing; Claude Code and Cowork, ignored in Claude.ai Chat) | Claude.ai + Claude Code |
| **`bandit-dev`** | Developers | Skills `sprint` and `testdata` · agents `plan-reviewer`, `ux-reviewer`, `wave-records`, and on Sonnet `code-reviewer`, `ui-verifier`, `test-writer`, `browser-measurer` (each reads the repo's `CLAUDE.md`) · hooks: credential guard (PreToolUse, on with a `guard` section in `bandit.yaml`), stop gate (Stop, on with a `stop` section, the one Stop hook that blocks), dependency gate (PostToolUse on board links, always on), sub-task gate (PreToolUse on the sprint commit and Technical plans, always on), description gate (PreToolUse on card writes, always on), note reply (PostToolUse on note writes: on an app from before note writes answered short, the records agent still gets the short answer). Needs `bandit` | Claude Code |
| **`bandit-maker`** | Maintainers | Skill `skill`: create, evaluate and lint skills to the house standard | Claude Code |

Every skill is called by plugin and area, with the verb as argument:

```
/bandit:tasks today          /bandit:notes file           /bandit:plan wbs
/bandit:tasks triage         /bandit:project audit        /bandit-dev:sprint plan
```

Plain words work too ("what's on my board today?"). On the mobile apps the `/` menu doesn't list skills yet, but typed commands run. Every command, with its modifiers and example workflows: **[the cheat sheet](docs/cheat-sheet.md)**.

## 🚀 Install

**Claude.ai** (web, desktop, mobile): Customize → Plugins → **Add → Add marketplace** → `l3ocho/bandit-brain-marketplace` → install **`bandit`**. Plugins on your account also reach Claude Code (as `bandit@synced`).

**Claude Code**:

```
/plugin marketplace add l3ocho/bandit-brain-marketplace
/plugin install bandit@bandit-brain
/plugin install bandit-dev@bandit-brain       # developers
/plugin install bandit-maker@bandit-brain     # maintainers
```

Then `/plugin` → Marketplaces → `bandit-brain` → **Enable auto-update** (off by default for marketplaces outside Anthropic's).

**Updating:** on a claude.ai account, a new release arrives only through the **Claude desktop app**: **Chat** tab → Customize → Plugins → **Manage marketplaces** → ⋮ → **Check for updates**. The web app has no update control, the Code tab's check fails, and automatic sync doesn't fire on push (Anthropic issues [#86818](https://github.com/anthropics/claude-code/issues/86818), [#93825](https://github.com/anthropics/claude-code/issues/93825)). Details: [install, section 4](docs/install.md#4-update).

### Requirements

| Connector | Used by | Needed |
|---|---|---|
| **Bandit Brain** MCP server (the task board), on app v0.41.0 or later: the one with inbox groups (`manage_inbox_groups`) besides sprints as records (`get_sprints`, `manage_sprints`), board profiles and tag view, serving the 21 assistant tools under their Board names (`get_context`, `list_tasks`, `create_tasks`, `update_tasks`, `manage_boards` …). For `finance`, app v0.31.0 or later (its 18 `finance_*` tools). After an app upgrade, reconnect the connector | `tasks`, `finance`, `audit`, `project`, `sprint`, `testdata`; card reads in `notes` and `plan`; saving a spec as a card in `clarify` | ✅ |
| **Bandit Brain** app v0.55.0 or later for notes: the note tools (`notes_create`, `notes_get`, `notes_list`, `notes_update`, `notes_update_section`, `notes_set_status`, `notes_set_fields`, `notes_file`, `notes_move`, `notes_link_card`, `notes_unlink_card`, `notes_relate`, `notes_unrelate`, `notes_list_related`, `notes_delete`, `notes_restore`, `notes_list_trash`) and `search` | Every note a helper writes: `notes`, `minutes`, `plan`, `clarify`, `rewrite`, `finance` reviews, `tasks` briefs and plans, `sprint` papers, `audit` reports | ✅ |
| **Bandit Brain** app v0.56.0 or later for sprints: waves (`set_wave`, `add_wave`, `remove_wave`), lands-after links (`link_tasks` kind `lands_after`), pause, replan and cancel (`manage_sprints`) | `bandit-dev:sprint`; the sprint and link rules of `bandit:tasks` | ✅ for sprints |
| **Bandit Brain** app with the Rewards tools (the release after v0.57.0 that ships them; v0.57.0 does not), with Tasks on and Rewards allowed for the Account: the 12 `rewards_*` tools (`rewards_get_coins`, `rewards_get_shop`, `rewards_buy`, `rewards_manage_rewards`, `rewards_list_games`, `rewards_manage_games` …) | `/bandit:tasks coins`, `shop`, `games` | For Rewards |
| A file storage (Nextcloud, a drive) | Nothing. Since 2.0.0 no skill reads or writes one: notes are in the app, a project's instructions and working files in its own folder | Not needed |
| Gmail | `/bandit:tasks email` | Optional |
| Code execution (Claude.ai: Settings → Capabilities) | Every skill on Claude.ai | ✅ |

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

Each project tells the skills where it lives with a short **Project Context** block in its instructions (or its repo's `CLAUDE.md`); `/bandit:project onboard` writes it. Full steps, including first-time setup: **[docs/install.md](docs/install.md)**.

## 🔄 The delivery pipeline

```mermaid
flowchart LR
  subgraph AI["Claude.ai · plan and decide"]
    A[1 Capture] --> B[2 Clarify] --> C[3 Triage + Spec]
  end
  subgraph CC["Claude Code · build and ship"]
    D[4 Plan sprint] --> E[5 Plan review] --> F[6 Run waves]
    F --> G[7 Test on staging] --> H[8 Debug] --> I[9 Release] --> J[10 Close]
  end
  C --> D
```

Every stage has an owner command, a record and a gate that fails when it's skipped. A project supplies its own recipe (verify, branches, migrations, staging, release) in a `bandit.yaml` at its repo root. Details: **[docs/pipeline.md](docs/pipeline.md)** · **[docs/bandit-yaml.md](docs/bandit-yaml.md)**.

## 📚 Documentation

| Doc | Read it for |
|---|---|
| [Cheat sheet](docs/cheat-sheet.md) | Every command, mode and modifier, grouped by skill, plus full-review prompts |
| [Install](docs/install.md) | Installing, updating and first-time setup on each surface |
| [Pipeline](docs/pipeline.md) | The eleven stages from idea to closed release: surface, command, record, gate |
| [`bandit.yaml` contract](plugins/bandit-dev/skills/sprint/references/bandit-yaml.md) | The recipe a dev project supplies to the sprint skills, shipped in `bandit-dev`; the app's proposed recipe is in [docs/bandit-yaml.md](docs/bandit-yaml.md) |
| [Decisions](docs/decisions.md) | Why things are the way they are: architecture, rules, guards |
| [Dependencies](docs/dependencies.md) | What changes together: every place a change has to reach before it's done, and the done check that lists them |
| [Changelog](CHANGELOG.md) · [Releases](https://github.com/l3ocho/bandit-brain-marketplace/releases) | What changed in each release |
| [Instruction templates](templates/instructions/) | The one-page project instructions per project type |
| [Test cases](tests/cases.md) | One case per behaviour, input → expected result |
| [Contributing](CONTRIBUTING.md) | How to propose and make a change |
| [Contributor guide](CLAUDE.md) | Layout, rules, the gate and branches for working on this repo |
| [Security](SECURITY.md) | How to report a problem privately |

## 🏷️ Versioning

The three plugins and the marketplace share one version and follow [Semantic Versioning](https://semver.org): **major** when a command, mode or skill is removed or renamed or the Project Context format changes, **minor** for new commands or behaviour, **patch** for fixes. `scripts/release.py X.Y.Z` cuts a release: it dates the [changelog](CHANGELOG.md) entry, bumps every version and tags `vX.Y.Z` on `main`, and each tag is published as a [GitHub release](https://github.com/l3ocho/bandit-brain-marketplace/releases). The gate refuses a released version without its tag. Installed copies don't update on their own yet: see **Updating** under [Install](#-install).

## 🔧 Develop

```
python3 scripts/check_repo.py                              # the gate (pre-commit hook and CI)
python3 scripts/done_check.py                              # what changed since the last release, and each place that must change with it
claude plugin validate plugins/<plugin>                    # one plugin
python3 plugins/bandit-maker/skills/skill/scripts/house_lint.py plugins/bandit/skills/*
```

Work happens on `development`; `main` moves only at a release. Every skill stays light: a description of at most 300 characters and a `SKILL.md` of at most 150 lines, because every installed skill loads into every chat. A new kind of mistake becomes a checker rule, not a new sentence: the gate also checks that the skills' board tool lists match the app's (AT1), that the project audit's tool list and the Project Context lines match their source (AT2), that a plugin change has a changelog entry (CL1) and that every skill command is on the [cheat sheet](docs/cheat-sheet.md) (CS1). Before a change is done, `done_check.py` lists every place it has to reach ([dependencies](docs/dependencies.md)): update each open one, or check it needs nothing. The full rules are in the [contributor guide](CLAUDE.md) and [decisions](docs/decisions.md); start with [CONTRIBUTING](CONTRIBUTING.md).

## 📄 License

[MIT](LICENSE). `plugins/bandit-maker/skills/skill/` keeps its upstream Apache 2.0 [`LICENSE.txt`](plugins/bandit-maker/skills/skill/LICENSE.txt). `plugins/bandit/skills/humanize/` is adapted from [blader/humanizer](https://github.com/blader/humanizer) 4.0.0 by Siqi Chen (MIT) and keeps its [`LICENSE`](plugins/bandit/skills/humanize/LICENSE).

<div align="center">
<sub>Made by <a href="https://banditlabs.ca">Bandit Labs</a> 🦝</sub>
</div>

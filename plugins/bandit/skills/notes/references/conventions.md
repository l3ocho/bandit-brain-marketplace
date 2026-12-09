# Part 2 — Conventions

> What a note is: its kind, its status, its one-line summary, its fields, its name and its body.
> Where a note sits and how it is saved is `references/storage-app.md`.

Contents: Section map · Modules (§2) · Names (§4) · Fields (§5) · Status (§6) · Note body shape (§12) ·
Dev projects (§13)

---

### Section map

The section numbers are fixed: other skills say "conventions §N". Numbers no longer used (3, and 8
to 11) named parts of a storage that is gone and are never reused.

| § | Subject | Written in |
|---|---|---|
| 1 | Where notes sit | `storage-app.md` → Places |
| 2 | Modules | Here |
| 4 | How a note is named | Here. Looking for a note of that name first: `storage-app.md` → Create without a duplicate |
| 5 | Fields | Here. How the app holds each: `storage-app.md` → Fields |
| 6 | Status | Here. Filing and the Inbox: `storage-app.md` → Status and filing |
| 7 | Archive | `storage-app.md` → Archive, restore, delete |
| 12 | Note body shape | Here |
| 13 | Dev projects | Here. In the app: `storage-app.md` → Dev projects |

---

### 2. Modules

Two optional sets of records, switched on per domain. Both are dated.

| Module | Kind | Holds |
|---|---|---|
| meetings | `minutes` | Every meeting's minutes or entry note, **including project meetings** |
| requests | `request` | Outstanding asks from other people: analyses and one-off work outside the daily routine |

- **Project meetings are minutes**, with the meeting value `project` and the project set. The
  minutes name the project, never the other way round, so no helper has to edit a project's own
  notes to list its meetings.
- A record that fits no kind and no module is never an invitation to invent one. It comes back as
  a fix row with the options, recommended first: map it to an existing module, put it with a
  project, or propose a new module (which means changing this file).

---

### 4. Names

A note's name is its **title**, written for people: a plain name in sentence case, for what the note
holds. Never the board's, project's or domain's name in front (the board already shows it), never a
kind label (`Brief: …`, `Plan: …`: a card's `Brief:` or `Technical plan` line adds its own), never a
file extension. A helper never finds a note by its title (Roles, below).

| Kind of note | Name | Example |
|---|---|---|
| **Dated** (something that happened or arrived on a day) | What it is, a comma, the month and day | `Supplier call, Sep 23` |
| **Minutes** | The meeting, `minutes`, the day; a project meeting: `Project minutes`; the short version adds `, short` | `Department minutes, Sep 23` |
| **Evergreen** (reference, living document) | What it holds | `Genesys queue map` |
| **Project hub** (a board document) | `Front page` | `Front page` |
| **Current state** (a board document) | `Current state`, unless the project's settings name another title | `Current state` |
| **Other board documents** | What they hold | `Decision log`, `Runbook`, `Reference`, `Experience map`, `UX review log`, `Audit stamps` |
| **Brief** | Its card's title | `Export button on the report page` |
| **Plan** (dev projects, §13) | Its card's title (kind `plan`); a sprint's plan: `Plan` | `Export button on the report page` |
| **Sprint records** (dev projects, §13) | What the paper is, in the sprint's folder: `Plan`, `Execution prompt`, `Ledger`, `Wave {n}`, `Handover report`, `Wave report`, `WBS`; the review record is dated: `Plan review, {Mon d}` | `Ledger` |
| **A helper's dated report** | What it is and the day | `Audit report, Dec 9` |

Dated by kind: `minutes`, `request`, `brief`, `log`. Evergreen: `note`, `reference`, `plan`.

**A card's lines name its notes by title, for the reader.** A helper finds a card's brief or plan by
the card link (`notes_list` rows carry `cards`) and the kind, never by the title its line names. A
line written before, ending in `.md`, has it stripped first.

**One name, one note in a place.** The app accepts two notes with the same title, so the helper
looks first (`storage-app.md` → Create without a duplicate). On a collision with another note, make
the name more specific (`Department minutes, Sep 23, afternoon`, `Genesys queue map, billing`), or
add the year to a dated name (`Supplier call, Sep 23 2027`). Never a counter (`… 2`).

**Older titles.** Notes written before 2.15.0 carry kebab-case titles with the project in front. A
helper never writes one; Roles (below) finds such a note once by its older title and tags it, and
`lint` proposes the plain name:

| Kind of note | Older title |
|---|---|
| Dated, minutes | `{slug}-YYYY-MM-DD`, `{meeting}-minutes-YYYY-MM-DD`, `{project}-minutes-YYYY-MM-DD` |
| Hub, current state, other board documents | `{slug}`, `{slug}-current-state`, `{slug}-{subject}` (`{slug}-reference`, `{slug}-instructions`, `{project}-experience-map`, `{project}-ux-review-log`) |
| Brief, plan | `{project}-{lane}-{slug}-YYYY-MM-DD`, `{project}-{lane}-{slug}-plan` |
| Sprint records | `{project}-sprint-{name}-{record}` (`plan`, `handover-prompt`, `progress`, `wave-{n}`, `handover-report`, `wave-report`, `wbs`), `{project}-review-sprint-{name}-YYYY-MM-DD`, `{project}-sprint-targets` |
| Planning and audit notes | `{project}-project-plan`, `{project}-architecture`, `{project}-wbs`, `{domain}-audit-stamps`, `audit-{YYYY-MM-DD}` |

**Board documents** are a board's living memory: how things stand now. A board document is a note
on the board, linked to no card, with the tag `board-doc` and status `active`. Every board has at
least two: its **hub** (the project's slug), the board's front page listing every board document
with what it holds, and its **current state** (what is live or in production now, its version and
where; for a client, what has been delivered and what is running). Others as the board needs:
reference, definitions, runbooks, standards, inventories, stakeholders, the experience map. A card's
notes (briefs, plans, sprint records, dated logs and snapshots) are never board documents: a lasting
fact from a card is copied into the board document it belongs to. Found with
`notes_list { boardId, boardNotesOnly: true, tags: ["board-doc"] }`. Its opening line is §12.
**An app project** (a board of kind `project` in `get_context`; what one is: bandit:tasks `board.md`
→ Projects) has one required board document, its hub: "Where it stands" on the hub holds its state
and its close report holds the end state, so it has no current state note. Its hub sits in no column
(`storage-app.md` → The hub note).

#### Roles: how a note is found

A helper finds a note by its place, its tags and its card link, never by its title: the title is for
people. Each note a helper looks up carries a **role tag** next to its other tags, written
when the note is created:

| Role tag | The note | Also tagged |
|---|---|---|
| `role/hub` | A project's hub | `board-doc` |
| `role/current-state` | A board's current state | `board-doc` |
| `role/reference-doc` | A project's reference doc (bandit:project) | `board-doc` |
| `role/instructions-copy` | The copy of a Claude.ai project's instructions (bandit:project) | `board-doc` |
| `role/project-plan` · `role/architecture` · `role/wbs` | A project's plan, architecture and WBS (bandit:plan) | |
| `role/experience-map` · `role/ux-review-log` | The product's experience map and UX review log (bandit-dev:sprint) | `board-doc` on the map |
| `role/audit-stamps` · `role/audit-report` | A domain's audit stamps note and its live audit report (bandit:audit) | |
| `role/sprint-targets` | A project's sprint targets (bandit-dev:sprint) | |
| `role/sprint-plan` · `role/execution-prompt` · `role/ledger` · `role/handover-report` · `role/wave-report` · `role/review-record` · `role/sprint-wbs` | A sprint's papers (§13; bandit-dev:sprint `templates.md` → Papers) | `sprint-{name}` |
| `role/wave-note` | One wave's note | `sprint-{name}` and `wave-{n}` |

- **Find:** `notes_list { boardId, tags: [the role tag] }` (a private note: no `boardId`, and the
  project's `{slug}` tag beside the role tag); a sprint's paper adds `sprint-{name}`. Archived ones
  with `archived: true` when the step reads them too.
- **One per place:** two live notes with one role tag in one place (one sprint's place for a paper)
  is a finding for `lint`, never a guess: the helper names both and asks which is the note.
- **Notes written before the role tags** carry none. Found by role tag → none: look once for the
  older title (Older titles, above) in the same place. Found → that is the note: add its role tag (`notes_set_fields`, keeping every other
  tag) and go on. The older titles are found this way only, never written for a new note.

Inbox notes keep whatever title the user gave them ("Untitled", "Meeting - Project Updates")
until review renames them on the way out.

---

### 5. Fields

A helper adds missing fields and fixes malformed values; it **never removes a field value or a
tag the user added**. A note in the inbox is exempt until it is reviewed (`references/model.md`,
*The inbox is the user's*).

#### Every note

| Field | Values | Notes |
|---|---|---|
| Kind | `note` · `minutes` · `request` · `brief` · `reference` · `log` · `plan` | What the note is. Exactly these seven (`plan`: dev projects only, §13) |
| Status | `inbox` · `triaged` · `active` · `waiting` · `done` · `archived` | §6 |
| Summary | One sentence, ≤ 25 words | What the note covers, written so an agent can decide from the summary alone whether to open it. Not needed in the inbox; **required once reviewed** |
| Tags | Free words | The user's own. Untouched. One tag is the conventions': `board-doc`, on a board document (§4) and on nothing else |
| Domain and project | The domain, and the project when the note is about one | Given by the board the note is on (§1) |
| Created and updated | Dates | Kept by the app, never written by a helper |

#### When they apply

| Field | Values | Used by |
|---|---|---|
| Source | `chat` · `manual` · `meeting` · `email` · `migrated` | Where the content came from. `migrated` = moved in from another system (a repo, a wiki, another notes app, an older layout) by whichever step moves it; the original location goes in the body's first line |
| Card | One Bandit Brain card | The card that tracks the work. A plan or a brief belongs to exactly one card |
| Related notes | Other notes of the same domain | Each with its reason in the body's `## Related` (§12) |
| Lane | The repo's lane name; on a dev project the bare lane value (`feature`, not `lane/feature`) | Briefs and plans; bandit:tasks' vocabulary |
| Handler | `claude-code` · `claude-design` · `claude-ai` | Briefs; bandit:tasks' Handler vocabulary |
| Sprint | The sprint's name in the app | A sprint's records (§13) |

#### By kind

| Kind | Its own fields |
|---|---|
| `minutes` | Meeting: `supervisors` · `department` · `project` (nothing else) — meeting date — participants: the names mentioned — room: where it was held (free text, optional) |
| `request` | Requester: a **role**, not a name ("CS Director", "Billing team") — received: a date — due: a date or empty |
| `brief` | Lane, handler |
| `plan` | Lane, **left out on a sprint plan** (a sprint has no lane) — card: **required**; a sprint plan carries the sprint's name instead — related notes |

The meeting field has **exactly three values**: `supervisors`, `department`, `project`. The user
has settled it: there is **no Ad-hoc and no Outstanding**. Never propose, add or suggest another
value ("ad-hoc", "other", "misc"…). "Outstanding" is the requests module, not a meeting. If a
meeting fits none of the three, ask the user which one it is; don't invent one.

---

### 6. Status

A note's lifecycle, **independent of the task board**. The board owns work state
(`backlog · assigned · next · doing · standby · done`); the note names its card and never mirrors
that state: two copies of one state drift the first time a card is ticked on the phone.

| Status | Means |
|---|---|
| `inbox` | The user's note in progress, in the inbox. What may be touched there: `references/model.md`, *The inbox is the user's* |
| `triaged` | Structured; nothing pending on it |
| `active` | Being worked on or referenced as current |
| `waiting` | Blocked on someone else |
| `done` | Finished: ready to be archived |
| `archived` | Kept, out of the way: in its place, out of the lists and the search (§7) |

A helper's draft waiting for the user's review also sits in the Inbox, with status `inbox`: who
created it tells it from the user's own (`references/model.md`, *The inbox is the user's*).

**A plan linked to its card follows that card** (§13): `active` while the card is open, `done`
once it is complete, and never its stage or execution state. No helper sets it: the app keeps it
so (`storage-app.md` → Status and filing).

---

### 12. Note body shape (notes a skill or chat writes)

The user's own notes and templates keep their structure. Notes written by a skill or in a chat
(briefs, drafts, references, logs) use this shape, so any agent can take the slice it needs
without reading the whole note:

1. **One title**, saying what the note is.
2. **Summary line** directly under it: `> {same sentence as the summary}`.
3. **H2 sections**, short, H3 inside when needed. Tables over paragraphs for structured facts.
4. **Unambiguous dates** in the body: `YYYY-MM-DD` or a written month ("Sep 21"). Never
   `09/10/2026`.
5. **`## Related`** last, when the note names other notes: one line per note with the reason
   (`home-reno — project hub` · `department-minutes-2026-09-17 — decision source`). Every note
   named here is also among the note's related notes (or is its project).
6. **No customer data** (names, account numbers, addresses, call contents). Use placeholders
   (`[customer]`, `[account]`).
7. **A board document** (§4) opens, right under the summary line, with
   `Board document · Owner: {who keeps it} · Last verified YYYY-MM-DD` (or `never` before anyone has
   checked it) and, on the next line, `How verified: {what was read, run or asked}`. It is updated in the session the fact changes,
   not when a card closes, and its Last verified date moves only when the facts were checked again.

Minutes follow the bandit:minutes skill's layout, which already meets 1 and 3; they add the
summary line (2), `## Related` (5) when they name other notes, and rule 6 applies to them in full.

---

### 13. Dev projects (`dev: true`)

Written only from a project whose Project Context has `dev: true` (key owned by bandit:project).
Every other project keeps the rules above unchanged. Once written, a plan note carries its own
rules wherever `file` or `lint` meet it. The card workflow itself is bandit:tasks'
(`references/dev-workflow.md` there).

- **Plan notes** (kind `plan`, §5 fields, its status following its card, §6) hold a card's full technical plan:
  the plan itself and the landing/commit sequence for an L card (any WBS L4 lines: bandit-dev:sprint's
  rule). Body per §12. They're written **inbox-first** like any skill-written note; they are
  **not** part of the planning-docs exception.
  **Sprint plan:** one plan note shared by every card of a sprint, written straight in with the
  sprint's records, no lane, the sprint's name in place of the card.
  Each card's `Technical plan` names it.
- **Card briefs** (kind `brief`, §5 fields) are the long form of one card's Spec: one brief per
  card, its card set, written when `/bandit:tasks spec` writes the card (the card names it).
  **Inbox-first** like any skill-written note. Body per §12, with these H2s in order: `## Summary` ·
  `## Scope` (**In scope** / **Out of scope** lists) · `## Requirements` (table: `#` · Requirement ·
  Priority `Must`/`Should`/`Could` · Notes) · `## Decisions` (dated) · `## Verified facts
  (YYYY-MM-DD)` (each with where it was checked: a file, a tool result) · `## Open questions` ·
  `## Change log` (optional: one dated line per change to the brief and why) · `## Conclusions`
  (written when its card is completed: `references/conclusions.md`) · `## Related`.
  **No card state in the body** (column, lane, stage): the card holds it, so a copy goes stale. A
  `Card: {short id}` line under the summary is fine; it stays as written even when the card later
  gets a new id, since a former id still finds the card (bandit:tasks `references/board.md` → Card IDs).
  A sprint's card briefs sit with that sprint's records: they carry the tag `sprint-{name}`.
- **A sprint's records** are its plan, execution prompt, ledger, handover report and review record,
  plus the briefs of its cards. Kinds: the plan is a `plan`; the execution prompt, the ledger and
  the report are `reference`; the review record is a `log`; each carries the sprint's name in place
  of a card. They are written straight in, like the planning documents
  (`references/other-skills.md`): they are worked on across many sessions while the sprint runs.
- **WBS card links.** A project's WBS note carries a `## 🔗 Card links` table (format owned by
  bandit:plan: WBS id · card id · card title at creation · created). A row is added when its card
  is created, or, for a card that already exists, when bandit:plan builds a WBS over it (sprint
  mode). Writer: the chat that ran `/bandit:tasks spec` or bandit:plan, through this skill, as an
  edit of an existing note: its own approval row, read right before it is written.
- **WBS levels:** the names are bandit:plan's; L3 = one card is bandit:tasks'
  (`references/dev-workflow.md`); where L4 lines go is bandit-dev:sprint's.

---

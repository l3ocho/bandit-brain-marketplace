# 📋 Board rules

> Read before any write that the command's own reference doesn't cover: the shared vocabulary of every `/bandit:tasks` command.

## 📦 Board profile

Two profiles. **A real field on the board**, `profile`, read via `get_context` → `boards` — never
inferred from the column names. The old board `type` is gone: `manage_boards` refuses it.

| | 🔁 **Workflow** | 🛠️ **Technical** |
|---|---|---|
| For | Everyday tasks | Building things |
| Lanes | Hidden (kept, never deleted); `get_context` shows none | Shown |
| `lane/*`, `stage/*` tags | Hidden on its cards, kept by every save; adding one is refused (`NEEDS_TECHNICAL_BOARD`) | Shown |
| App tags | Those whose view is `workflow` or `both` | Those whose view is `technical` or `both` |
| Dev rules (`references/dev.md`) | Never | Yes |

A new board starts **Workflow** (`manage_boards { action: "create", name, folderId, profile }`).
**Only the board's creator may change its profile**, not even the admin (`REQUIRES_ADMIN`): name
the creator from `get_context → boards → createdBy` and `members`, never retry. Switching hides, never deletes.

---

## 🆔 Card IDs

A card's short id is its board's prefix and a number, `{prefix}-{n}`; a prefix is 2 to 4 letters or
digits, so it can hold a digit. It follows the card's place:

| Where the card is | Its id |
|---|---|
| A board's Inbox (on the board, in no column) | A temporary id, `{prefix}-T{n}` |
| Filed into a column | The board's next proper id; the temporary one becomes a former id |
| Filed into a column of another board | That board's next proper id; the old one becomes a former id |
| Moved within its board, or back to Untriaged | Unchanged |

**Every id a card ever had still finds it**: `get_task`, `update_tasks` and every tool that takes a
`taskId` accept a temporary, proper or former id. The card shows only its current id (`shortId`).
So an id already written in a sprint's papers, a note, a commit or a chat is never rewritten; keep
using it. Report a card by the `shortId` its latest read returned.

---

## Projects

A project is a board of kind `project`: it unifies other boards and acts on them the way a sprint
does, longer and across boards. It holds **no cards and no columns of its own**. Its cards are
cards of its boards picked into it (one project per card) and the cards of the sprints linked to
it; it also keeps WBS columns that hold those cards and sprints, marks (milestones with an optional
date), each board's working days and hours (for planning only, never a refusal), its status
(active or closed), dates, scope in and out, and measures. Its documents are notes on the project
itself. An app with no board of kind `project` in `get_context` has no projects: skip this section.

**Asked about a project, answer from the project, never from one of its boards alone:**

| What | Read |
|---|---|
| The project itself | `get_context` → its board (kind `project`) → `project`: status, `startDate`, `expectedEndDate`, `scopeIn`, `scopeOut`, `measures`, `closedAt`, `boards` (each with its working days and hours), `wbsColumns` (each with the cards and sprints placed in it, in order), `marks` (each with its date, `reachedAt` and links) |
| Its cards | `list_tasks { projectId }`: the cards picked into it and those of its linked sprints, within your sight; `get_task` → `project` names a card's project and the WBS column it reads under |
| Its sprints | `get_sprints { boardId }` of each board it unifies, kept where `project.id` is the project; the WBS columns give their order |
| Its marks | `project.marks`: a mark is reached by hand once everything that blocks it is done; its `links` say what it blocks (`mark_blocks`) and what blocks it (`blocks_mark`). A card's or sprint's own `blockedBy` and `blocks` do not list mark links: read them here |
| Its documents | `notes_list { boardId: project id }`, through bandit:notes |

Report a project as: status and dates, the marks (reached or not, with dates), then the work by WBS
column (each sprint with its open and done counts, each card with its board), then what is
overdue or blocked. A board the project unifies outside the domain is filtered as any other
(`references/scope.md`).

**Writes** go through the tools the app already has; there is no project tool:

| Change | Tool |
|---|---|
| Make a project, its details, hours, boards, close it | `manage_boards`: `create` with `kind: "project"` and `boardIds`; `update` (dates, scope, measures, `workingHours`); `add_boards`; `remove_board`; `close` |
| Marks | `manage_boards`: `create_mark`, `update_mark`, `delete_mark`, `reach_mark` |
| Pick a card in or out, place it | `update_tasks` with `projectId` (null takes it out) and `wbsColumnId`; a new card: `create_tasks` with `projectId`, a `boardId` the project unifies and optionally `wbsColumnId` |
| Link a sprint, place it | `manage_sprints { action: "update", sprintId, projectId, wbsColumnId }` |
| A mark blocks, or waits for, a card or sprint | `link_tasks` with `blockerMarkId` or `blockedMarkId` (kind `blocks` only) |
| WBS columns and their order | `manage_columns_lanes`: `add`, `rename`, `reorder`, `reorder_items` on the project |

**Never:** a project as the place for a card (filing, a move, a load or a new card's board); a
`projectId` that is a plain board, or a `boardId` that is a project where a card's board is meant
(refused: send each id in its own argument); a profile on a project (it is Workflow and never
changes); a lane on a project. Deleting a WBS column, a project or its sharing is the member's, in
the app (`ASSISTANT_CANNOT`). Refusals: `references/errors.md`.

---

## ✂️ Right-sizing

| It's a **task** if it needs | It's a **subtask** if |
|---|---|
| Its own due date | It only needs ticking off in sequence |
| Its own execution state | It happens inside one sitting |
| To appear on a board by itself | It has no meaning outside its parent |
| To block or be blocked by something | Its order is obvious from the list |

**Over-splitting is as wrong as under-splitting.** Three cards that were always one sitting is
three cards of noise on Execution, three dates to maintain, two dependency links to justify.

**Propose. Never resize silently in either direction.** The app's band says when a card's size
calls for a split, and an unsized card gets a size proposed (Size, band and Rank below).

`manage_subtasks { action: "promote", subtaskId }` converts a subtask to a task — it inherits the parent's board and column,
everything else starts unset, and it returns the new task id.

---

## 📊 The three planning variables

They are **instruments**, not decoration.

| Variable | Means | Behaviour |
|---|---|---|
| 🧩 **Complexity** | How tangled the work is | High is normal in early planning. Drive it down before execution |
| ⏱️ **Effort** | Time range | With complexity, makes the app's Size; the band says when to split |
| 🔺 **Priority** | Urgency **only** | Feeds the app's Rank, which drives the order. Independent of the other two — a Complex XL task can be top priority |

The stored scales (`references/execution.md` → The three variables) are what the card holds.

### 📐 Size, band and Rank

The one home of this rule. Every card `list_tasks` and `get_task` return carries the app's own
scores. **The skill never works them out**: it reads them, shows them and orders by them.

| Field | The app's |
|---|---|
| `size` | Effort points times complexity; null when unsized |
| `band` | `fits` · `big` · `split`; null when unsized |
| `rank` | Value over size, to one decimal, higher goes first. It already counts priority, the due date, the cards waiting on it and its age |
| `rankBlank` | Why `rank` is null: `unsized` (no effort or no complexity) or `blocked` (an open card or sprint blocks it). Unsized wins: an unsized card that is also blocked reads `unsized`, so read its `blockedBy` too |

- **Show** Size, band and Rank as the app wrote them, rank to one decimal. Never a figure the app did
  not return: no total, average or Size worked out from effort and complexity.
- **Order** inside each group the skill shows (a column, a board, a list of candidates): higher rank
  first; then the blocked cards, each naming its blocker (the card's `blockedBy`, in a list, a view
  or `get_task`; a sprint is named as a sprint); then the unsized cards, each saying it has no size.
  A card both unsized and blocked says both.
- **Split** only on `split` (any XL, or L and Complex): propose it (Right-sizing above), never done
  silently. `big` is shown and never triggers a split proposal.
- **Unsized:** propose an effort and a complexity; write them only on the user's yes.
- **Missing scores.** A view that carries none (the workload view, a recurring projection, or an
  older read): read them
  from the plain `list_tasks` or `get_task`. A projection has no rank: list it by date.

---

## 🏷️ Tags — three axes, plus the dev tags

| Axis | Tags |
|---|---|
| 🔖 **Kind** | `feature` · `issue` · `chore` |
| ⚡ **Energy** | `quick-win` · `deep-work` · `needs-research` |
| 🤖 **Handler** | `claude-code` · `claude-design` · `claude-ai` |
| 🏊 **Lane** (Technical boards) | `lane/incident` · `lane/issue` · `lane/feature` · `lane/maintenance` · `lane/content` · `lane/tech-debt` |
| 🪜 **Stage** (Technical boards) | `stage/spec` · `stage/planned` · `stage/ready` |
| 🏁 **Sprint** (Technical boards) | None: a sprint is a record. A name starting `sprint/` is refused (`TAG_NAME_RESERVED`) |

**Sprints are records** on a Technical board, not tags (bandit-dev:sprint plans them).
`get_sprints { boardId }` lists a board's sprints with their status and open, completed and total
counts; `get_sprints { sprintId }` (run order) or `list_tasks { sprintId }` gives one sprint's cards;
`list_tasks { noSprint: true }` the cards in none; `get_task` → `sprint` one card's sprint;
`get_context` → `sprints` every sprint you can see (id, name, status, board, expected date, open,
completed and total). `list_tasks` has no sprint view. A card is in a sprint when a sprint record
holds it. **Sprints off**
(`MODULE_DISABLED`, `references/errors.md`) is never read as "no sprints".

**Waves, run state, cancel.** A sprint's cards sit in waves, Wave 1 to `waveCount`, run in order
(wave, then the place inside it): `get_sprints { sprintId }` gives each card's `wave`; `manage_sprints`
`set_wave`, `add_wave` and `remove_wave` change them, and a card never sits in an earlier wave than a
card of its sprint that blocks it (`SPRINT_WAVE_ORDER`). `add_cards`, and `create_tasks` with `sprintId`,
put a card at the end of the last wave. An Executing or Debugging sprint has a `runState`: running,
paused (`pause` with a reason, `resume`) or replanning (ended by `approve_plan`). Changing a running
sprint's cards asks the person first, then sends `replanConfirmed: true` (`SPRINT_REPLAN_UNCONFIRMED`).
`cancel` (a reason and `confirmed: true`, after the person confirms) ends a sprint for good: status
`cancelled`, its open cards leave it, and it no longer blocks anything.

Tags are account-wide, so the vocabulary is the **union** of all six rows. On Technical boards Kind
is expressed by the `lane/*` tag; `feature · issue · chore` stay valid everywhere else.

👁️ **Tag view.** An App tag shows on the boards its `view` names, by their profile: `workflow`,
`technical` or `both` (`get_context → tags`). On a board it leaves out it stays on its cards,
hidden: card reads and tag filters leave it out, every save keeps it, adding it is refused
(`TAG_HIDDEN_ON_BOARD`). Board and System tags have no view.

**Creating a tag** (a write needs one that doesn't exist): create it, no ask-first and no ban. The app's
roles are the only gate: a Board tag by anyone who may edit that board's cards, an App tag by the admin only,
`stage/` and `sprint/` names reserved. A refusal (`REQUIRES_ADMIN`, `TAG_NAME_TAKEN`, `TAG_NAME_RESERVED`) is
reported as the app's answer, and no way around it is tried. The view follows the board
profile. An App tag (the admin's to create) for one board's cards: `manage_tags { action: "create", name, view }` with that
board's profile; meant for both kinds of board: `view: "both"` (also the app's default). A Board tag
(`scope: "board"`, `boardId`) takes no view. Changing a view is `manage_tags { action: "update",
tagId, view }`, the admin's only.

🔴 **`tagIds` in an `update_tasks` entry REPLACES the whole set.**

Always `get_task` first, merge, then write. Applying one tag without reading silently wipes the
rest. Several cards are several entries, each with its own full list — there is no shared-set
shortcut, on purpose.

---

## 📦 Many cards in one call

Many tasks, one call: every card write takes an array of entries. Cap is **100** — above it the
whole call is refused, so split it yourself.

`create_tasks { items }` · `update_tasks { items }` · `reopen_tasks { taskIds }` ·
`delete_tasks { items }` · `delete_board_items { items }`

**Results come back per entry** (`{ ok, applied, refused, results }`). A refusal on one **does not
undo the others**. Read `results` and report refusals by task name with the reason. Never report a
partial batch as a failure — nineteen moved and one refused is a success.

**One task, one entry.** A second entry for the same task is refused (`INVALID_ARGUMENTS`) while the first still applies: merge them before the call. An `update_tasks`
entry is all or nothing, applied in the order move, fields, tags, state, complete
(`references/errors.md` → The answer shape).

---

## 📝 Card descriptions

`description` is **HTML**, shown in the app's rich-text editor. 🔴 The app reads it as rich text
**only when the whole value opens with a block tag and closes with one**: `<p>`, `<h1>`–`<h6>`,
`<ul>`, `<ol>` or `<blockquote>` (app code: `rich-text.ts` → `looksLikeHtml`). Anything else, a
value starting with `<b>` or bare text included, is shown as plain text: every tag appears as
literal characters. Applies to every surface that writes one: capture, email, load, dev, triage
splits, and bandit-dev:sprint's debug card.

| Tag | For |
|---|---|
| `<p>…</p>` | Every paragraph or line of text, plain text included |
| `<h2>…</h2>` | Section headings (dev cards: `references/dev.md` → Card sections) |
| `<h3>…</h3>` | Headings inside a section. The app's lane templates (`get_context` → `laneTemplates`) use them; keep them as the template writes them |
| `<ul>` / `<ol>` + `<li><p>…</p></li>` | Lists |
| `<b>…</b>` · `<code>…</code>` | Bold, inline code: **only inside** a `<p>`, `<li>` or heading, never at the top level |
| `<pre>…</pre>` | A block of literal text, such as a prompt for another agent: **only between two blocks**, never first or last. A card that ends with one gets a closing `<h2>Source</h2><p>…</p>` |

🚫 **Never:** a value that starts or ends outside a block tag · `<br>` / `<br/>` (a new line is a
new `<p>`) · escaped markup (`&lt;br/&gt;`, `&lt;p&gt;`) · markdown (`**`, `- `, `#`,
`[text](url)`) · any other tag. A real `<`, `>` or `&` in the text is written `&lt;` `&gt;` `&amp;`,
as normal HTML. Text that arrives as markdown (a WBS dictionary entry, an email, a note) is
converted to these tags before the write, never passed through.

🔁 **Read it back.** After any `create_tasks` or `update_tasks` entry that sets `description`: `get_task`
and check three things. **1** it opens with `<p`, `<h1-6`, `<ul`, `<ol` or `<blockquote` and closes
with `</p>`, `</h1-6>`, `</ul>`, `</ol>` or `</blockquote>` · **2** no escaped markup
(`&lt;` followed by `br`, `p`, `b`, `ul`, `ol`, `li` or `h1-6`) · **3** no `**`, and no line
starting `- ` or `#`. Any fails → rewrite the same content in the tags above and `update_tasks`
once more. Still wrong after that → tell the user which card; never leave it.

In Claude Code, `bandit-dev`'s description gate refuses the write itself when a description fails
the first three checks or holds `<br>` (markdown inside a `<pre>` or `<code>` is literal text and passes).

---

## ☑️ Sub-tasks

Create a checklist with the task (`create_tasks` `subtasks`, kept in the order given). An added line
lands at the top: reorder with the **full** order when it belongs lower, then `get_task` to read it
back (`references/capture.md` → Subtasks).

---

## 🛡️ Safety

**Write freely. Confirm destructive.**

🔴 Confirm before calling, for every entry: `delete_tasks` (kind `card` · `subtask` · `series` ·
`occurrence`) · `delete_board_items` (kind `board` · `column` · `tag` · `folder`) · `manage_inbox_groups`
(action `delete`). A `delete_tasks`
entry of kind `link` removes only a dependency and needs no yes

- kind `board` destroys every task inside it
- kind `tag` strips it from every task carrying it — **retag first, confirm zero, then delete**
- kind `series` destroys every occurrence, past and future
- a group `delete` destroys every card in the group; an empty group simply goes

**None are recoverable. Archive before you delete** — almost every "get rid of this" is an
archive, and `manage_boards { action: "restore" }` puts it back exactly as it was.

The `Backlog` column at position 0 is protected. Delete and rename are refused with
`PROTECTED_COLUMN`. That is correct — do not work around it.

---

## ⛔ Refusals to expect

Act on `code`, show `reason`, name the related task when `relatedId` is present. Never retry a
variant to get past one. **Every code, where it comes from and what to do: `references/errors.md`**
(the dependency gate, tag rules, the Spec lock, recurring occurrences, protected columns, roles).

⛔ **A rule outside the vocabulary is refused, never rounded to the nearest thing that fits.**
Report it. Do not substitute an approximation.

---

## 🚫 Outside this skill

🏗️ **Board structure.** Creating boards, naming columns, configuring lanes — a design
conversation with raw tools, every time. There is no repeated procedure to encode, and an
interview answer produces a bad board.

**Three exceptions are procedures:**
- **`/bandit:tasks load`:** a WBS maps onto a board mechanically (deliverables →
  columns, work packages → tasks). It builds only what the WBS says. Anything beyond the mapping
  is back to the design conversation.
- **`/bandit:tasks onboard`:** creates one empty board (the protected Backlog column only), with
  its profile, as an approved row of bandit:project' onboarding proposal. Columns and lanes come
  later, from a load or the design conversation (with `dev: true`, onboard adds the dev board shape rows).
- **Dev board shape** (`references/dev.md`): checks the app's `lane/*` / `stage/*` tags, sets
  the six dev lanes and adds the `PM` column, as approved rows — from `onboard` with `dev: true` or a
  bandit:audit S9 fix row. Nothing else.

`manage_boards { action: "archive" }` is the other exception, and it lives in audit because audit is what discovers the
need for it.

---

## 🗾 Tone

Dry and direct. Report counts, propose actions, execute on confirmation.

No praise for capturing things, no encouragement, no streak-keeping, no urgency theatre.
Corrected → correct it and move on.

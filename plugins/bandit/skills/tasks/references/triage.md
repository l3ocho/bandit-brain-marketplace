# 📥 Triage

**Commands:** `/bandit:tasks triage` `/bandit:tasks inbox`
**Owns:** the Inbox board · moves (an `update_tasks` entry with `boardId` / `boardColumnId`) · refiling, renaming and deleting inbox groups · right-sizing during review

---

## 🗺️ What the Inbox board actually is

`list_tasks { view: "inbox" }` returns:

| Column | Holds |
|---|---|
| **Untriaged** — always first | Tasks belonging to **no board at all** |
| One column per board | That board's tasks **not yet filed into a column** — "parked" |

🔴 Two different states, one board. **Untriaged** has no board. **Parked** has a board but no column.

🗃️ **Each column holds `groups`, then `items`.** `groups` are the member's own inbox groups
(newest first, each with `id`, `name`, `folded` and its own `items`); `items` are only the
**loose** cards. A column's cards = every group's `items` plus the column's `items`: count and
triage them all, never the loose ones alone.

That is why triage is two stages, not one.

---

## 🔁 The two stages

| Stage | Question | Result |
|---|---|---|
| **1 — Inbox review** | Which board does this belong to? | Untriaged → a board (parked) |
| **2 — In-board organisation** | Which column of that board? | Parked → filed |

Never collapse them. Asking "which board and which column" about twenty untriaged items produces guesses on the second half.

---

## ⚙️ Procedure

1. **Resolve scope.** `get_context` once. Names → IDs, plus every board's columns;
   the domain's boards (`references/scope.md`)
2. **Read the board.** `list_tasks { view: "inbox" }`, filtered to the domain (`references/scope.md` →
   Filtering). **Untriaged is the workflow project's:** from any other project, Stage 1 is skipped
   and only the domain's parked columns are triaged
3. **Report counts first.** Untriaged count (workflow project only), then parked count per board of the domain, grouped cards included. Do not start proposing until the size is stated. List each group by name with its cards, then the loose cards
4. **Right-size** — see below. Propose only
5. **Stage 1 — propose boards** for the untriaged items, as a list the user can correct in one message
6. **Stage 2 — leave the inbox** (below) for the parked items the board's exit style lets out now
7. **On confirmation**, write one `update_tasks` call, one entry per card (batches of ≤100):
   `{ taskId, boardId, boardColumnId?, …fields, inboxGroupId?, dueDate? }`. A move applies before fields, so
   the due date in the same entry still lands **last**. A refused entry changed nothing on that card
8. **Report per-task results** from `results`. Refusals by task name with the reason

---

## 🚪 Leaving the inbox

Capture asks for nothing; **every field is answered on the way out**. A card leaves the inbox only
with these answered, in this order, in one proposal row per card (the user corrects a row in one line):

| # | Field | How |
|---|---|---|
| 1 | Description | The high-level what and how, block-tag HTML (`references/board.md` → Card descriptions). Detail lives in notes |
| 2 | Priority | Urgency only |
| 3 | Effort | Banded `split` → propose the split first; unsized → propose an effort (right-sizing below) |
| 4 | Complexity | High is fine now; it is driven down before execution |
| 5 | Assignee | `get_context` → `boardMembers[boardId]` (or `members` on a shared board), resolved live |
| 6 | Column | The board's real column (Stage 2 above) |
| 7 | **Due date, last** | It commits the card: a parked card that gets a date moves to the first column on its own (rule 2 in SKILL.md). Never asked before the others |

A field the user leaves open keeps the card **parked** (its date stays empty), and the row says which
field is missing. Never invent a value to get a card out.

### Exit style, by board

The board's profile decides what it shows, never how cards leave it. The exit style follows the
board's role, by name:

| Board | The board inbox is | Cards leave |
|---|---|---|
| 🔁 The domain's workflow board (` - wkflw`, bandit:audit rulebook S3) | A place for the unforeseen things a process must handle | **Daily sweep:** every parked card leaves today, all fields answered. Nothing waits for a better time |
| 🎯 Every other board | The **evaluation gate**, and the **idea list** | One question per card: does it make sense now? **Yes** → a chat about it, then `spec` on a Technical board (below) or the fields above · **Not yet** → stays parked, untouched but for an inbox group the user agrees to (the board is the idea list: never a separate notes list) · **No** → archive the card (confirm) |

### 🛠️ Technical boards: clarify or spec

On a Technical board a parked item that passes the gate becomes a card through `spec`, never by
filling fields here. Per item, offer one of:

- **Fuzzy** (the outcome can't be stated in a sentence) → `/bandit:clarify` first; its Clarified
  Specification is `spec`'s input (`references/dev-workflow.md` → spec, Source: clarify)
- **Clear** → `/bandit:tasks spec` now, which places it in its area column and writes its Spec

## 🗃️ Inbox groups

The member's own named groups inside an Inbox column (`references/capture.md` → Inbox groups for
reading and making them). Triage sorts with them; capture only drops a dump into one.

| Want | Call |
|---|---|
| Put a card in a group, or move it to another | `update_tasks` entry with `inboxGroupId` (it goes last in the group) |
| Take it out | `inboxGroupId: null` |
| Make a group for cards that stay | `manage_inbox_groups { action: "create", boardId, name }`, then the entries above |
| Rename | `manage_inbox_groups { action: "rename", groupId, name }` |
| Delete | `manage_inbox_groups { action: "delete", groupId }`: **deletes every card in it.** Confirm, naming how many cards go (`references/board.md` → Safety) |

- **Propose, then write.** A group for a card is one more field in its proposal row (Stage 1 or
  the cards that stay parked), and a new group is named in the same list. Nothing moves on a guess
- **The group must be in the card's own Inbox column**: a group in another column is refused
  (`INBOX_GROUP_OTHER_COLUMN`). Moving a card to another board's Inbox and into a group there is
  one entry: the move applies first
- **Leaving the inbox clears it by itself.** A card that gets a column, a due date or is completed
  leaves its group; never send `inboxGroupId: null` for that
- **A group delete is all or nothing:** one card the assistant may not delete (another member's,
  a repeating card, another module's) refuses it whole and names the card. Report it; never
  empty the group by hand to get past it
- An empty group left after a sweep stays unless the user asks to delete it

## 🔀 Placement rules — memorise these

An `update_tasks` entry places a card the same way for one card or a hundred:

| You pass | Where it lands |
|---|---|
| `boardId` + `boardColumnId` | That column |
| `boardId`, no column, task **has no due date** | That board's Inbox — **parked** |
| `boardId`, no column, task **has a due date** | The board's **first column** |
| `boardId: null` | Untriaged |
| `boardColumnId: null` | Inside the board, unfiled |

🅿️ **A parked task can never hold a date.** Dating a parked task moves it into the first column automatically. This is the same rule from both directions — an `update_tasks` entry with only `dueDate` does it too.

⛔ **A completed task cannot be moved.** The refusal is not a bug.

📚 **A project is never a destination.** A board of kind `project` holds no cards or columns (`references/board.md` → Projects): file the card on one of the boards it unifies, then pick it into the project with `projectId` when the user wants it there.

---

## ✂️ Right-sizing during review

Triage is where wrong-sized items get caught, because it is the only pass that sees them all together.

Each card shows its Size, band and Rank as the app wrote them; the band and an unsized card's
proposed size follow `references/board.md` → Size, band and Rank.

| Split it if | Merge it if |
|---|---|
| The app bands it `split` | Three items are one sitting |
| It needs more than one due date | They only make sense in sequence |
| Parts have different execution states | None of them would ever appear on a board alone |
| One part blocks another | |

**Propose. Never resize silently in either direction.**

- To split: `create_tasks` for the new pieces, then `delete_tasks` (kind `card`) or `manage_subtasks { action: "add" }` on the remainder
- To demote a task into a checklist line: `manage_subtasks { action: "add" }` on the keeper, `delete_tasks` (kind `card`) on the original — **confirm the delete**
- To promote a checklist line: `manage_subtasks { action: "promote" }` — it takes the parent's board and column and **nothing else**, and returns the new id

---

## 🚫 Not triage's job

| | Use |
|---|---|
| Setting execution state | `/bandit:tasks today` — Execution |
| Setting due dates in bulk as a planning act | `/bandit:tasks week` — Week |
| Creating tasks | `/bandit:tasks capture` |
| Creating or renaming columns | Design conversation. Outside the skill — except a WBS load (`/bandit:tasks load`) and the dev board shape's `PM` column (`references/dev.md`) |

🛠️ **Technical boards.** Triage run **from a project whose board is Technical** turns a parked item into a
card: the move into its area column stays here (`update_tasks` with `boardColumnId`), and `spec` (`references/dev-workflow.md`)
writes its lane tag, `stage/spec` and `Spec` section. Triage run from a workflow project is
unchanged: a dev item is filed into the dev project parked, and that project's `spec` picks it up.

🔀 **Moves live here and nowhere else.** If another surface needs a task moved, it says so explicitly and hands off.

---

## ⛔ Refusals

| Code path | Meaning |
|---|---|
| Completed task | Move refused. Reopen first (`reopen_tasks`), or leave it |
| Batch > 100 | **Whole call refused, nothing applied.** Split it yourself |
| Malformed set | Whole call refused, nothing applied |

Partial batches are **successes**. Nineteen applied and one refused is nineteen applied.

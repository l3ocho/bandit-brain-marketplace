# ▶️ Execution

**Commands:** `/bandit:tasks today` `/bandit:tasks doing` `/bandit:tasks done` `/bandit:tasks bump`
**Owns:** the six Execution columns · the dependency gate · the five-item cap

---

## 🗂️ The six columns

`list_tasks { view: "execution" }` returns them in fixed order, but for **every card in the household with full descriptions**: on a busy household it overflows the tool output. Read one column at a time instead: `list_tasks({ executionState, boardId })` per board of the domain (add `tagName` for a sprint). Use the `execution` view only with `assignee` on a small board (a view refuses any other filter).

| # | Column | Settable via `update_tasks` `executionState`? |
|---|---|---|
| 1 | **Backlog** | ✅ `backlog` |
| 2 | **To Do** | ✅ `assigned` (the stored value keeps its old name) |
| 3 | **Next** | ✅ `next` |
| 4 | **Doing** | ✅ `doing` |
| 5 | **Stand By** | ✅ `standby` |
| 6 | **Done** | 🔴 **Not settable.** A task reaches Done by being completed |

🗣️ **The column is To Do.** A person who says "To Do" means `executionState: "assigned"`; say To Do back, never the column's old name.

🗣️ **This is the Execution Backlog.** Never say bare "backlog" — the board Backlog column is a different thing entirely.

---

## 🚧 The dependency gate

**One gate: completing.** `complete: true` is refused with `BLOCKED_BY_INCOMPLETE_TASK` while any
blocking task is incomplete; a blocker in **Stand By is not complete**. A blocking task never stops
a move to Next, Doing or Stand By (checked on the app 2026-10-20): a chained card can be worked
while its blocker waits for the user's test.

**Any column but Done can be set explicitly**, from any column. A sprint plan may seed its whole
batch to To Do in one `update_tasks` call, one entry per card.

⛔ When the gate refuses: **name the blocking task**, do not retry, do not route around it. `relatedId` in the refusal is the blocker — resolve it to a title before reporting. Codes: `references/errors.md`.

---

## 📥 What the board contains

Tasks that are **assigned to a board** and either:

- still due at any age, or
- due this week, or
- completed this week

📌 Tasks with no board never appear here. They are in Untriaged — that is Triage's problem, not Execution's.

📌 **The midnight job** (`actor: system`) already moved anything due today or overdue into **To Do**. `/bandit:tasks today` reads that result. **Do not synthesise a today-list** — the board is the list.

---

## 🖐️ The five-item cap

More than five items live across **Next + Doing** is the signal to stop and say so.

Report the breach. Propose what moves back to To Do or Stand By, starting from the lowest rank.
**Do not silently trim.**

---

## ⚙️ Procedures

### `/bandit:tasks today`

1. `list_tasks({ executionState, boardId })` for `doing`, `next`, `assigned` and `standby`, one call per board of the domain (`references/scope.md` → Filtering)
2. Report **Doing** first, then **Next**, then To Do; inside each, the home board first, then
   the rest of the domain by board; inside each board, the app's rank order, each card with its
   Size, band and Rank as the app wrote them (`references/board.md` → Size, band and Rank)
3. Flag: cap breach · anything overdue · anything in Stand By older than a week, **except** a
   card in a sprint (`references/board.md` → Tags): it waits
   in Stand By for the user's test on purpose
4. Stop. `/bandit:tasks today` is a read.

### `/bandit:tasks doing`

1. Resolve the named task — `list_tasks` or the board just read — and `get_task` it: no step of the
   work among its sub-tasks → write them first (Taking a card, step 2)
2. `update_tasks { items: [{ taskId, executionState: "doing" }] }`. **A card with no due date gets
   today's** in the same entry (`dueDate`): work that is started is dated (Taking a card, below).
   A card in an Inbox lands in its board's first column when it is dated
3. The card still has an incomplete blocker (`get_task` → `blockedBy`) → say so: it can be worked,
   not completed, until the blocker is. A refusal → report its reason and stop

### Taking a card

Whoever takes a card to work on it, a person or an agent, with `doing` or without typing it:

1. **The due date first.** Read the card. No due date → set today's. A date it already has stays.
2. **The steps before the work.** Before the card goes to Doing, and before any work on it (a build, a
   change, a commit naming it), the steps of that work are on the card as sub-tasks, a few words each
   (`manage_subtasks { action: "add" }`; an add lands at the top, so add them last to first), then
   `get_task` to read them back. An approval line, a `Gate:` line or a sprint check line is not a step.
   Tick each one as its part is done. The app refuses an assistant's move to Doing with no sub-task, and a
   move out of Backlog with no due date (and, on a Technical board, no priority, effort or complexity):
   `CARD_NOT_READY` (`references/errors.md`). The plugin's work gate refuses a `git commit` whose message
   names a card with no step (Claude Code and Cowork). Skipped: the debug card and a completed card.
3. **The card follows the work** in Execution: `doing` while it is worked, `standby` when it waits
   on someone else, complete (`done`) when it is finished. One `update_tasks` entry at each change,
   never at the end for all of them.
4. Not for cards a sprint moves: bandit-dev:sprint sets its batch's dates and states itself.

### `/bandit:tasks done`

1. **Conclusions first** (a project whose Project Context says `notes: none` skips this step and
   completes its cards with no note). bandit:notes
   `references/conclusions.md`: what each card's comments taught goes into its linked note, one row
   a card in one proposal; a card with nothing worth keeping gets no row. For an approved row
   bandit:notes writes the note, then, on a Workflow board only, this skill writes the description
   bandit:notes drafted (`update_tasks`, read back as `references/board.md` → Card descriptions
   says). A refused write is reported by card and never stops the completion. Completing by origin
   (below) skips this step
2. Once the proposal is answered (all, a list or none), or at once when step 1 did not run or made no
   row: `update_tasks { items: [{ taskId, complete: true }] }`
   — this is what moves it to Done. Every card another system made for one record:
   `{ originSystem, originReference, complete: true }`. `ASSISTANT_CANNOT` (a card another member
   made): report it; the member completes it in the app
3. **If it was a recurring occurrence**, completion advances the series and creates the next occurrence. Say so, and report the next date
4. If the whole series just ended because the rule ran out, say that too

⚠️ `reopen_tasks { taskIds }` returns the task to Backlog and makes it movable. On a recurring occurrence it also removes the next occurrence, and only when that one is an unedited fresh copy and this is the series' latest completion; otherwise it is refused (`references/errors.md`).

### `/bandit:tasks bump`

Bumping is a **date** change, not a column change.

1. `update_tasks { items: [{ taskId, dueDate }] }`, one entry per task for several
2. Refused if the new date puts it out of order with something it blocks or that blocks it — report which
3. Refused outright on a recurring occurrence — **its date comes from the rule.** Offer `manage_recurrence { action: "skip", taskId }` instead (the next occurrence is a new task: use the id it returns)

📌 Three bumps on the same task is a right-sizing signal. Say it once. Do not nag.

---

## 📦 Bulk

`update_tasks` with `executionState` — applied per entry. Done is not a destination;
`executionState` and `complete` never share an entry.

`update_tasks` with `complete: true` or `dueDate` — cap 100, one result per entry
(`references/board.md` → Many cards in one call). Completing several cards at once runs `done`'s
step 1 first, the same way and on the same projects: one proposal, one row a card.

**Completing blockers and their dependents:** entries apply in list order, so one call works with
every blocker **listed before** its dependents (checked on the app 2026-10-20). A dependent listed
before its blocker is refused with `BLOCKED_BY_INCOMPLETE_TASK`; the rest still apply.

Over 100, or malformed → **whole call refused, nothing changed.**

---

## 🎚️ The three variables

Read them off the task; do not invent them. These are the stored scales; the Size, band and Rank
the app makes from them live in `references/board.md` → Size, band and Rank.

| Field | Scale |
|---|---|
| 🧩 **Complexity** | Simple 1 · Medium 2 · Complex 3 |
| ⏱️ **Effort** | XS 1 · S 2 · M 3 · L 4 · XL 5 |
| 🔺 **Priority** | Low 1 · Medium 2 · High 3 · Urgent 4 |

Priority is **urgency only** and is independent. A Complex XL task can be Urgent.

A card in Doing the app bands `split` is a split candidate — propose, never act (`references/board.md` → Size, band and Rank).

---

## 🕐 A note on `dueTime`

`HH:MM`, 24-hour, **display only.** It never affects placement and never affects whether something is overdue. Do not use it to sequence a day.

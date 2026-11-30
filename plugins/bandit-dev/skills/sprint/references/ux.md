# 🧭 UX: the experience map and the batch review

Part of `bandit-dev:sprint`. Read before `/bandit-dev:sprint ux-map` and `ux-review`, and at plan step 2 in a project with a `ux:` line. The `ux:` line is bandit:project's
(`references/project-context.md` there); Journeys in a Spec are bandit:tasks' (`references/dev-workflow.md`
→ Journeys); notes are written through bandit:notes. This file owns the map's shape, the command that
drafts and updates it, and the batch UX review.

Contents: The map · `ux-map` · `ux-review` · Owed lines

## The map

One note per product: the product's places, what lives in each, how each is reached from the others, the
pairs that belong together and are not connected, and the product's few standing principles. It is how
Journeys name places, and the only thing besides the cards that the UX review reads.

- **Where.** On the board the `ux:` line names: the home board for `ux: on`, the named board for
  `ux: board "{name}"`. No `ux:` line → the home board, and the report carries the owed line for the switch.
- **What it is.** A board document: a note of kind `reference`, status `active`, linked to no card, tagged
  `board-doc`, titled `{project}-experience-map` (an evergreen title, bandit:notes conventions §4). It
  holds how the product stands now, so it is changed in the session the product changes, never kept as
  a dated copy.
- **Its body**, in this order, these headings word for word:

```markdown
# {project}-experience-map

Board document · Owner: {who keeps it: the project's agent} · Last verified {YYYY-MM-DD, or "never"}
How verified: {drafted by ux-map from {what was read}, at commit {short hash}, not reviewed | reviewed with the user on {date}}

## Places
| Place | What lives there | Reached from |
|---|---|---|
| {name the user knows it by} | {what the user finds or does there} | {places with a direct path, comma-separated} |

## Connections
| From | To | Path | Steps |
|---|---|---|---|
| {place} | {place} | {what the user does, in their words} | {n} |

## Not connected
| Place | Place | Why they belong together |
|---|---|---|
| {place} | {place} | {the same thing, seen or made in both; or "none found"} |

## Principles
- {a standing rule of the product, e.g. "anything a member makes is reachable from where it was made in at most 2 steps"}

## Could not read
- {what the draft could not see, and where it is: "none" when it read everything}

## Change log
- {date}: {what changed and why}
```

- **Places** are named as the user knows them: the label on screen, or for a command-line product the
  command the user types. A place is a page, a panel or a dialog with its own way in; a command-line
  product's places are its commands and their sub-commands, and a path is what the user types.
- **Not connected** lists two places that show or make the same thing (one stores what the other is about,
  both show the same record) with no path between them. It is a fact of the product, not a finding: the
  UX review reads it.
- **Principles** come from the user, the project's own docs or its design system, each with where it came
  from. The draft proposes none of its own: no source → the section says `none written yet`.
- **Verified.** A draft is never called verified: `Last verified never` until the user reviews it. A
  review session goes through the map with the user, writes their corrections and then
  `Last verified {date}` with `reviewed with the user on {date}`. A later draft keeps every line the user
  corrected unless the code removed that place, and names it when it does.

## `ux-map`

`/bandit-dev:sprint ux-map` drafts the map from the project's repository, or updates it. Claude Code, from
the product's repository. Gate 0 applies without its Sprints step.

1. **Read the Project Context.** The `ux:` line names the map's board (The map → Where). Resolve the
   board live. A line whose board does not resolve → say so and stop (bandit:project's rule for a value
   that does not check out).
2. **Find the map**: `notes_list { boardId, tags: ["board-doc"] }` on that board, the note titled
   `{project}-experience-map`, then `notes_get`. Found → this run updates it; none → it drafts it.
3. **Read the repository, read-only.** Sweep through the search agent (the built-in Explore agent), not
   file by file: for a web product its routes or pages, its navigation (menus, tabs, links between pages,
   buttons that open another place) and the screens' own labels; for a command-line product its commands,
   sub-commands and help text. Note each place, what it holds, and each path out of it. Anything it
   cannot see from the code (a menu built at run time, a place behind a flag it cannot read, a page from
   another service) goes in **Could not read**, with where it is.
4. **Build the body** in the shape above. Connections are counted from the code's own links: one click,
   tap or command is one step. **Not connected**: for each place, the things it stores or shows; two
   places about the same thing with no path between them, in either direction, are one row.
5. **Update, not overwrite.** On an existing map, show old and new for each changed section, keeping the
   user's corrections (The map → Verified), and write only on the user's yes. A draft is written without a
   question: it is a draft.
6. **Write through bandit:notes**: create or update the note with the kind, status, tag and title of The
   map, linked to no card, each section in one write. `Last verified` stays `never` on a draft, and on an
   update it is set back to `never` with the date of the draft in How verified. Read it back.
7. **Report** in a few lines: where the map is, what changed, the Could not read lines, and the owed
   lines (below). Then offer the review session; on the user's corrections, write them and set
   `Last verified`.

## `ux-review`

`/bandit-dev:sprint ux-review {sprint | card…}` reads a batch of cards as the user would, through the
`ux-reviewer` agent. Any sprint of the home board, closed and cancelled ones included, or any list of
cards; plan step 2 runs the same steps on the batch it is planning. Gate 0 applies; its Sprints step only
for a sprint. It changes no card, no Spec and no sprint.

1. **The batch.** A sprint: `get_sprints { sprintId }` (resolved by name, `get_sprints { boardId }`, any
   status) and its cards. A list: the cards given. `get_task` each.
2. **The map** (The map → Where), read whole with `notes_get`. None → the review goes on with `No map`
   and the owed line.
3. **What the agent gets, and only that.** For each card: its id, its title, and from its Spec the
   Outcome, Scope in, Scope out and Journeys sections as they are written (a card with none: `No Journeys
   section`, and the owed line). Never the Technical plan, the plan note, the brief, sub-tasks, comments or
   any file: the agent's value is that it reads as the user would.
4. **Launch `ux-reviewer`** in the foreground (it is the step's result), with the map's text, or `No map`,
   then the cards in that order. Its report comes back in the shape its definition fixes.
5. **Record it.** In plan step 2, each finding becomes a fix row and the owed lines go in the step's row
   (`references/plan.md`). On its own, the report is the result: shown whole, with the owed lines, and
   written as a note on the user's word only (through bandit:notes, kind `log` on the home board,
   `{project}-ux-review-{date}`).
6. **It never refuses.** No finding holds a card, a stage, a step or a sprint. A major finding is a fix
   row or a line for the user to decide, never a stop.

## Owed lines

The UX part reports and never refuses: nothing it finds holds a stage, a step or a command. What is
missing is one line in the report of the command that found it, `UX owed: {what} · {who or which command}`:

| Missing | Line |
|---|---|
| The `ux:` line, on a project that ran `ux-map` | `UX owed: the ux line in the Project Context · the project's own settings` |
| The map | `UX owed: the experience map · /bandit-dev:sprint ux-map (Claude Code)` |
| A map never reviewed | `UX owed: the map's review with you · /bandit-dev:sprint ux-map` |
| Journeys on a card | `UX owed: Journeys on {card} · /bandit:tasks spec` |

# 🧭 UX: the experience map and the batch review

Part of `bandit-dev:sprint`. Read before `/bandit-dev:sprint ux-map` and `ux-review`, and at plan step 2 in a project with a `ux:` line. The `ux:` line is bandit:project's
(`references/project-context.md` there); Journeys in a Spec are bandit:tasks' (`references/dev-workflow.md`
→ Journeys); notes are written through bandit:notes. This file owns the map's shape, the command that
drafts and updates it, and the batch UX review.

Contents: The map · `ux-map` · The review session · `ux-review` · Owed lines

## The map

One note per product: the product's places, what lives in each, how each is reached from the others, the
pairs that belong together and are not connected, and the product's few standing principles. It is how
Journeys name places, and the only thing besides the cards that the UX review reads.

- **Where.** On the board the `ux:` line names: the home board for `ux: on`, the named board for
  `ux: board "{name}"`. No `ux:` line → the home board, and the report carries the owed line for the switch.
- **What it is.** A board document from its first draft: a note of kind `reference`, status `active`,
  linked to no card, tagged `board-doc` and `role/experience-map` (found by that tag, titled as
  bandit:notes conventions §4 names a board document), filed in a column of its board, never left in the Inbox. `Last verified
  never` is what marks it unreviewed. It holds how the product stands now, so it is changed in the session
  the product changes, never kept as a dated copy.
- **Its column** is the project's call: the one its settings name for the map, else its hub note's column,
  else the board's first column. The report names the column.
- **Its body**, in this order, these headings word for word:

```markdown
# {project}-experience-map

{the note's summary: one line, what the map holds}
Board document · Owner: {who keeps it: the project's agent} · Last verified {YYYY-MM-DD, or "never"}
How verified: {drafted by ux-map from {what was read}, at commit {short hash}, not reviewed | reviewed with the user on {date}}

## Places
{with modules: Places and Connections are ordered by module; each place is named "{Module} › {Place}". With none: no line}

| Place | What lives there | Reached from |
|---|---|---|
| {name the user knows it by} | {what the user finds or does there} | {places with a direct path, comma-separated} |

Forms: {a place that shows in more than one form, "{place}: {form}, {form}", places separated by " · "; no line when every place has one form}
Devices: {the devices the product is used on, when more than one, e.g. "desktop with a mouse, tablet with touch, tablet with a mouse"; no line when there is one}

## Connections
| From | To | Path | Steps |
|---|---|---|---|
| {place} | {place} | {what the user does, in their words; "lands on {the record it opens}" when it opens another record than the one named} | {n} |

## Not connected
A path is a way to that same record in the other place; reaching the other place through a rail, a header, a navbar or a menu is not a path. A pair connected in one direction only is listed too, with the missing direction named.

| Place | Place | Why they belong together | Decision |
|---|---|---|---|
| {place} | {place} | {the same thing, seen or made in both; "one way only: {A} → {B} missing" for a one-way pair; or "none found"} | {empty on a draft; after the review "fix → {card id}" or "leave"} |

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
- **Forms and devices.** A place that shows in more than one form (a card as a page, a side drawer and a
  pane beside a list; a list as a table and as a board) is named once in Places, and the `Forms:` line under
  the table names its forms. `Devices:` names the devices the product is used on when there is more than
  one, each with how it is driven where that changes what works (touch, a mouse). Journeys on such a place
  name the forms and devices they hold for (bandit:tasks `dev-workflow.md` → Journeys). Neither line is
  written when it has only one entry.
- **Modules.** A product with modules (sections the user sees as separate, each with its own places)
  names each place `{Module} › {Place}`, orders Places and Connections by module, and says so in the line
  above the Places table. A product with no modules names its places plainly and has no such line.
- **A path** is a way to that same record in the other place: a link, a button, a row that opens it. Going
  to the other place through a rail, a header, a navbar or a menu is not a path, because the user still
  has to find the record there. A link that opens another record than the one it names (the newest one,
  the first one) is a path that lands wrong: its Path says `lands on {the record it opens}`.
- **Not connected** lists two places that show or make the same thing (one stores what the other is about,
  both show the same record) with no path between them, and a pair with a path one way only, naming the
  missing direction. It is a fact of the product, not a finding: the UX review reads it.
- **Decision** is empty on a draft. The review session fills it: `fix → {card id}` once the card exists, or
  `leave`. The row is removed when the card that fixes it is delivered, with a Change log line. The UX
  review reads a `leave` pair as a fact and a `fix` pair as known.
- **Principles** come from the user, the project's own docs or its design system, each with where it came
  from. The draft proposes none of its own: no source → the section says `none written yet`.
- **Verified.** A draft is never called verified: `Last verified never` until the user reviews it. A
  review session goes through the map with the user, writes their corrections and then
  `Last verified {date}` with `reviewed with the user on {date}`, on the user's word only. A later draft
  keeps every line the user corrected and every Decision unless the code removed that place, and names it
  when it does.
- **A map in an earlier shape** (no summary line, no Decision column, no module names, no `Forms:` or
  `Devices:` line) is read as it is: nothing here fails on it, and nothing is asked that it cannot answer. `ux-map` brings it to this shape at its next update, shown like any change.

## `ux-map`

`/bandit-dev:sprint ux-map` drafts the map from the project's repository, or updates it. Claude Code, from
the product's repository. Gate 0 applies without its Sprints step.

1. **Read the Project Context.** The `ux:` line names the map's board (The map → Where). Resolve the
   board live. A line whose board does not resolve → say so and stop (bandit:project's rule for a value
   that does not check out).
2. **Find the map**: `notes_list { boardId, tags: ["role/experience-map"] }` on that board (one written
   before the role tags: bandit:notes conventions §4 → Roles), then `notes_get`. Found → this run updates it; none → it drafts it.
3. **Read the repository, read-only.** Sweep through the search agent (the built-in Explore agent), not
   file by file: for a web product its routes or pages, its navigation (menus, tabs, links between pages,
   buttons that open another place) and the screens' own labels; for a command-line product its commands,
   sub-commands and help text. Note each place, what it holds, each path out of it, each form a place
   shows in (the same record opened as a page, a drawer, a pane) and what the code says about devices (a
   layout for small screens, touch or pointer handling). Anything it
   cannot see from the code (a menu built at run time, a place behind a flag it cannot read, a page from
   another service) goes in **Could not read**, with where it is.
4. **Build the body** in the shape above. Connections are counted from the code's own links: one click,
   tap or command is one step. A link that opens another record than the one it names (the newest, the
   first) says so in Path: `lands on {the record it opens}`. **Not connected**: for each place, the things
   it stores or shows; two places about the same record with no path between them are one row, and so is
   a pair with a path one way only, naming the missing direction. The navigation (a rail, a header, a
   navbar, a menu) is never the path (The map → A path). The `Forms:` and `Devices:` lines from what step 3
   found, each only when it has more than one entry (The map → Forms and devices).
5. **Update, not overwrite.** On an existing map, show old and new for each changed section, keeping the
   user's corrections (The map → Verified), and write only on the user's yes. A draft is written without a
   question: it is a draft.
6. **Write through bandit:notes**: the kind, status, tag and title of The map, linked to no card. A first
   draft is one write of the whole note (`notes_create`), then `notes_file` into its column (The map → Its
   column): it never waits in the Inbox. An update writes each changed section on its own
   (`notes_update_section`, one call per section). `Last verified` stays `never` on a draft, and on an
   update it is set back to `never` with the date of the draft in How verified. Read it back.
7. **Report** in a few lines: where the map is, its column, what changed, the Could not read lines, and
   the owed lines (below). Then offer the review session (below); on the user's yes, run it.

## The review session

The map goes through the user, group by group, with `ux-map` in the same chat. It is what makes the map
right: only the user knows what belongs together. Every message is short enough to read on a tablet:
tables, and one question block at the end.

1. **Groups.** A product with modules: one module per turn. Otherwise groups of about twelve places, in
   the order of the Places table. Say how many groups there are, then start.
2. **One group per turn, three things only, then stop:**
   1. Its places: a table of name and what lives there, with each place's forms from the `Forms:` line;
      ask what is missing, misnamed or wrong, and which forms a place has that the map leaves out. In the
      first group, the `Devices:` line too: which devices the product is used on, and how each is driven.
   2. Its connections that take more than one step, and any that lands on another record than the one
      named (`lands on` in Path). Nothing else of Connections.
   3. Its Not connected pairs, the one-way ones included, numbered; the user answers each with one word:
      `fix`, `leave` or `wrong`.
3. **After the answers:** re-read in the repository (read-only, through the search agent) anything the user
   called wrong, before changing it; then write the corrections into the map (`notes_update_section`, one
   call per changed section) and `leave` into Decision. A `fix` goes on the fix list, not into Decision
   yet, and no card is made. Say in two lines what changed, then wait for the user to say next.
4. **After the last group:** show the whole fix list once, one row per pair. The user says which become
   cards and how they group. Make those cards as the user grouped them (through bandit:tasks), then write
   `fix → {card id}` into each pair's Decision. A pair the user drops from the list is `leave`.
5. **Principles last.** Ask for the product's standing rules; propose none. The user's own words from this
   review may be quoted back and offered as a principle, saying where they were said. Write the ones the
   user keeps, each with where it came from.
6. **Verified on the user's word only.** When the user says the map is right: `Last verified {date}`,
   `How verified: reviewed with the user on {date}`, and a Change log line naming the groups reviewed and
   the cards made. A session that stops before the last group keeps `Last verified never` and says in the
   Change log which groups are done; the next session starts at the first group not done.

## `ux-review`

`/bandit-dev:sprint ux-review {sprint | card…}` reads a batch of cards as the user would, through the
`ux-reviewer` agent. Any sprint of the home board, closed and cancelled ones included, or any list of
cards; plan step 2 runs the same steps on the batch it is planning. Gate 0 applies; its Sprints step only
for a sprint. It changes no card, no Spec and no sprint.

1. **The batch.** A sprint: `get_sprints { sprintId }` (resolved by name, `get_sprints { boardId }`, any
   status) and its cards. A list: the cards given. `get_task` each.
2. **The map** (The map → Where), read whole with `notes_get`. None → the review goes on with `No map`
   and the owed line. Then its age against the board's last closed sprint (Owed lines → A map behind the
   product): older → the owed line, and the review goes on.
3. **What the agent gets, and only that.** For each card: its id, its title, and from its Spec the
   Outcome, Scope in, Scope out and Journeys sections as they are written (a card with none: `No Journeys
   section`, and the owed line). Never the Technical plan, the plan note, the brief, sub-tasks, comments or
   any file: the agent's value is that it reads as the user would.
4. **Launch `ux-reviewer`** in the foreground (it is the step's result), with the map's text, or `No map`,
   then the cards in that order. Its report comes back in the shape its definition fixes.
5. **A closed sprint's findings are checked before they are shown.** When the batch is a closed sprint,
   this command (never the reviewer, which stays without tools) checks each major and minor finding
   against the repository, read-only through the search agent (the built-in Explore agent): does the
   product already give that path or behave that way? It adds a column Checked, `open` or `already so:
   {where: the file and what is there}`, and orders the table with the open findings first. A finding it
   cannot settle from the code is `open`. Notes and any other batch are shown as the reviewer gave them.
6. **Show it.** In plan step 2, each open finding becomes a fix row and the owed lines go in the step's
   row (`references/plan.md`). On its own, the report is the result: shown whole, with the owed lines;
   the user says which findings they keep. A finding marked `known` needs no new card: its card exists.
7. **Log it.** Every review, on its own or in plan step 2, adds one entry to the project's review log: the
   note tagged `role/ux-review-log`, kind `log`, status `active`, linked to no card, on the map's board
   (The map → Where), created at the first review and filed in the map's column. One section `Reviews`,
   newest entry first, written with `notes_update_section`:

   ```markdown
   ### {YYYY-MM-DD} · {the batch: sprint name, or the card ids}
   - Findings: {n} major, {n} minor, {n} note{; closed sprint: {n} already so}{; {n} known}
   - Kept: {the finding numbers the user kept, or "not decided in this session"}
   - Cards: {the card ids made from it, or "none"}
   - #{n} · {severity} · {kind} · {cards} · {the finding in one line} · {decision}
   ```

   One `#{n}` line per finding, in the report's order (none when the report had none). Its decision is one
   of: `kept: {card id}` (a card made or widened for it), `answered in the plan` (a fix row the plan
   carries), `declined: {the user's reason}`, `known: {card id}`, `already so: {where}`, or `not decided`.
   In plan step 2 the entry is written once the step's rows are answered, so a row the user answered never
   reads `not decided`; on its own, a finding the user did not answer in the session is `not decided`.
   The full report is written as its own note on the user's word only (through bandit:notes, kind `log`
   on the map's board, titled as bandit:notes conventions §4 names a dated note); the log entry then names it.
8. **It never refuses.** No finding holds a card, a stage, a step or a sprint. A major finding is a fix
   row or a line for the user to decide, never a stop. With the UX gates on, what stops is the plan, not
   a finding: it waits for the review to have run, or for the user's word to skip it (`references/plan.md`
   step 2).

## Owed lines

The UX part reports and never refuses: nothing it finds holds a stage, a step or a command. The two
refusals of the UX gates (a screen card with no Journeys; a plan before its UX review) are the plan's and
`spec`'s, only with `uxgates: on`, and never about the map. What is
missing is one line in the report of the command that found it, `UX owed: {what} · {who or which command}`:

| Missing | Line |
|---|---|
| The `ux:` line, on a project that ran `ux-map` | `UX owed: the ux line in the Project Context · the project's own settings` |
| The map | `UX owed: the experience map · /bandit-dev:sprint ux-map (Claude Code)` |
| A map never reviewed | `UX owed: the map's review with you · /bandit-dev:sprint ux-map` |
| Journeys on a card | `UX owed: Journeys on {card} · /bandit:tasks spec` |
| Where Back returns, on a journey whose path opens a place over another | `UX owed: where Back returns on {card}'s journey from {place} · /bandit:tasks spec` |
| The forms or devices, on a journey through a place the map gives several forms, or with a map that lists several devices | `UX owed: the forms or devices of {card}'s journey from {place} · /bandit:tasks spec` |
| A map older than the last closed sprint of the home board | `UX owed: the map is older than sprint {name}, closed {date} · /bandit-dev:sprint ux-map` |

**A map behind the product.** The map's age is the newer of its `Last verified` date and the newest date
in its Change log. The last closed sprint is the newest of the home board's sprints with status `closed`
(`get_sprints { boardId }`: the board the sprints run on, the map's own for `ux: on`); the app gives no closing date, so the sprint's `updatedAt` is read as the day
it closed, and the line says so when it is shown on its own. A map older than that day gives the line,
with or without the UX gates: it never refuses (fixing a map needs a session with the user). `ux-map`,
`ux-review` and plan step 2 check it each time they read the map.

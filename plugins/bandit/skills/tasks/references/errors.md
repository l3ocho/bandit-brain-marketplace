# ⛔ Refusal codes

Read when a Bandit Brain call, or one entry of it, comes back `{ ok: false, code, reason, field,
relatedId? }`. Act on `code`, show `reason`, and resolve `relatedId` (the task responsible) to a
title before reporting. Never retry a variant of the same call to get past a refusal. Codes are from
the app's own refusal set and the tools that return them.

## 📦 The answer shape

- **Array calls** (`create_tasks`, `update_tasks`, `reopen_tasks`, `delete_tasks`,
  `delete_board_items`) answer `{ ok, applied, refused, results }`, one result per entry, in order.
  **One entry's refusal does not undo the others.** Read `results` and report every refused entry
  by card name with its reason; a partly applied call is a success. The whole call is refused,
  **nothing changed**, only when `items` is malformed or empty (`INVALID_ARGUMENTS`) or holds more
  than 100 (`BULK_SET_TOO_LARGE`).
- **Entries run in list order.** In `update_tasks`, list a blocker before the cards it blocks.
- **One `update_tasks` entry is all or nothing**: refused → nothing on that card changed.
- **`field`** names the argument that failed, as a path (`items[2].tagIds`). Use it to say which
  part of which entry was refused.
- 👶 **A child's assistant** lists only `get_context`, `list_tasks`, `get_task`, `create_tasks`,
  `update_tasks` and `manage_subtasks`. Any other board tool is refused with `ROLE_CANNOT`. The `rewards_` tools are
  listed to a child too (when Rewards is on): a child's adult action on them is refused `ROLE_CANNOT` on the call
  (`references/rewards.md`).

## 🗂️ Codes

| Code | Means | Where | Do |
|---|---|---|---|
| `NOT_FOUND` | The id names nothing, or something hidden from you. Also an unknown or deleted task in `get_task`, an unknown short id, and a malformed id (in an array call, that entry's `NOT_FOUND`) | Any call that takes an id. `update_tasks` by origin with no match: not an error | Re-resolve the name live (`list_tasks`, `get_context`); never guess the nearest match |
| `NOT_VISIBLE_TO_MEMBER` | The task is in your household but not shared with you | Writes on a task by id: `update_tasks`, `reopen_tasks`, `delete_tasks`, `manage_subtasks`, `manage_recurrence`. Rewards: a child asking for another member's coins (`rewards_get_coins`), or a reward not in this member's shop (`rewards_buy`) | Tell the user it is not shared with them (Rewards: not theirs to see, or not in their shop); stop |
| `INVALID_ARGUMENTS` | A malformed call: a missing or wrong-type argument, a bad date, `weekStart` not a Monday, a `view` with another filter, an action given another action's argument, a patch naming no change, two entries for one task (the first applies), a partial or gapped reorder, a filter value out of range, a malformed rule, a recurring occurrence's date cleared, a rule attached to a task with no due date | Every tool | Fix the call: reorders need **every** item, positions 0..n-1 once; merge two entries for one task |
| `UNKNOWN_FIELD` | An argument the tool or entry does not take; the reason lists what it takes | Structure tools, array-call entries | Fix the call |
| `BULK_SET_TOO_LARGE` | More than 100 entries: the whole call is refused, nothing changed | The array calls | Split the set and call again |
| `INTERNAL` | The server failed; the same call will fail again | Any tool | Report it; no retry |
| `BLOCKED_BY_INCOMPLETE_TASK` | A blocker isn't complete. **Stand By is not complete**. Moving a blocked card to Next or Doing is not refused | `update_tasks` with `complete: true`, also by origin | Name the blocker and stop; list blockers before their dependents (`references/execution.md` → gates) |
| `DONE_REACHED_BY_COMPLETION_ONLY` | Done is not a state you set | `update_tasks` (`executionState: "done"`) | Use `complete: true` |
| `COMPLETED_CANNOT_MOVE` | A completed task can't move, or take a repeat rule | `update_tasks` (`boardId`, `executionState`), `manage_recurrence { action: "attach" }` | Report it; reopen first only if the user asks |
| `CARD_NOT_READY` | An assistant's move or completion breaks a board rule; the reason names what is missing: a due date or, on a Technical board, priority, effort or complexity to leave the Execution Backlog; a sub-task to go to Doing; on a Technical board those settings to complete; every sub-task ticked to complete a sprint card | `update_tasks` (`executionState`, `complete`) | Set what it names in the same entry (add or tick the sub-tasks first), then retry |
| `DEPENDENCY_CYCLE` | The link would make a loop, or a task block itself; the reason names the link responsible | `link_tasks`, `create_tasks` (`dependencies`), `manage_sprints` (add_cards: a card that blocks its own sprint) | Report the link; no workaround |
| `DEPENDENCY_DATE_ORDER` | A blocker would be due after the task it blocks; the reason names **every** link | `link_tasks`, `create_tasks` (`dependencies`), `update_tasks` (`dueDate`) | Report the links; clearing them is a separate call, after the user agrees |
| `DEPENDENCY_LIMIT` | A task already holds 30 links, both directions counted | `link_tasks`, `create_tasks` (`dependencies`) | Report it; the user picks a link to remove |
| `DEPENDENCY_AUDIENCE` | Someone who can see the blocked task can't see the blocker | `link_tasks`, `create_tasks` (`dependencies`) | Report it; the reason names neither card |
| `ALREADY_LINKED` | The link exists | `link_tasks`, `create_tasks` (`dependencies`) | Nothing to do; say so |
| `RECURRING_CANNOT_DEPEND` | A recurring task can't take part in a link | `link_tasks`, `create_tasks` (`dependencies`), `manage_recurrence { action: "attach" }` on a linked task | Report it; no workaround |
| `TAG_RULE_VIOLATION` | Two `stage/*` tags, or `lane/incident` with a `stage/*` | `create_tasks`, `update_tasks` (`tagIds`), per entry | Merge the tags right (`references/dev.md` → Tag merging) |
| `NEEDS_TECHNICAL_BOARD` | A `lane/*` or `stage/*` tag, a lane template or lanes on a Workflow board | `create_tasks`, `update_tasks` (`tagIds`), `manage_columns_lanes` (`set_lanes`), `manage_sprints` (a sprint on a Workflow board) | Leave the tag out, or the board's creator switches it to Technical (`references/board.md` → Board profile) |
| `TAG_HIDDEN_ON_BOARD` | Adding an App tag whose view leaves the card's board out | `create_tasks`, `update_tasks` (`tagIds`) | Leave it out, or the admin widens its view (`references/board.md` → Tag view) |
| `TAG_WRONG_BOARD` | A Board tag of another board, or on a card with no board | `create_tasks`, `update_tasks` (`tagIds`) | Use an App tag or this board's own |
| `SPEC_LOCKED` | The write changes a Spec that holds text | `update_tasks` (`description`) | Settled change → override and report; not settled → comment `Spec change needed:` (`references/dev.md` → Spec lock) |
| `PROTECTED_COLUMN` | Backlog at position 0: no rename, no delete, never moved off 0 | `manage_columns_lanes` (rename, reorder), `delete_board_items` (column) | Correct. Report it; no workaround |
| `BOARD_ARCHIVED` | The board is archived: it takes no writes until restored | Card writes on its tasks, a move or create into it, `manage_columns_lanes`, `manage_sprints`, `manage_inbox_groups` (delete: a card in the group is on one; nothing deleted) | Report it; restoring is the user's call |
| `ORIGIN_TASK_READ_ONLY` | Another module created the task: its title, description, due date, priority and removal are that module's | `update_tasks`, `delete_tasks`, `manage_recurrence`, `manage_inbox_groups` (delete: nothing deleted) | You can still complete, move on Execution, tag, comment, set effort and complexity |
| `ORIGIN_FIELD_READ_ONLY` | A task's origin never changes | `update_tasks` entry with a `taskId` and an origin | Drop the origin, or name the origin alone to complete its cards |
| `ORIGIN_INCOMPLETE` · `ORIGIN_LINK_NOT_IN_APP` | An origin needs system, reference and link; the link is a path in the app | `create_tasks` (`origin`) | Fix it, or leave `origin` out for anything a person asked for |
| `SYSTEM_OWNED_BOARD` | The board is kept in step with another module (`systemOwner`) | `create_tasks`, `update_tasks` (move), `delete_tasks` (series), `manage_subtasks` (promote), `manage_recurrence`, `manage_boards`, `manage_columns_lanes`, `manage_tags`, `set_visibility`, `delete_board_items` | Tell the user to change it there |
| `ROLE_CANNOT` | The household role doesn't allow it on this board, or a child's assistant called a tool outside its seven | Any card write; a Board tag in `manage_tags` or `delete_board_items`; for a child, any tool outside the seven (`manage_inbox_groups` is one of them). Rewards: a child on an adult's action (coin boards, stocking the shop, setting up or changing a game), a game the member sees but may not change (another adult made it with the member as player), a lane pick without Builder | Stop: it is the role, not the arguments. Rewards: say in plain words who may do it (`references/rewards.md`) |
| `ASSISTANT_CANNOT` | An assistant never does this: complete, reopen or delete a card another member created; change a board's sharing; delete a board or column | `update_tasks` (`complete`), `reopen_tasks`, `delete_tasks`, `set_visibility`, `delete_board_items`, `manage_inbox_groups` (delete of a group holding such a card: nothing deleted) | Tell the user to do it in the app |
| `REQUIRES_ADMIN` | Only the board's creator or the admin may do this (a profile: the creator alone; name them from `get_context → boards → createdBy`); App tags are the admin's | `manage_boards`, `manage_columns_lanes`, `set_visibility`, `delete_board_items`, `manage_tags` | Name who can; stop |
| `BOARD_HAS_OTHERS_CARDS` | Not the admin, and the board holds other people's cards | `manage_boards` (archive), `delete_board_items` (board) | Ask the admin to do it |
| `RESTRICTED_BOARD_NEEDS_MEMBER` | Narrowing a board with no creator on record to nobody | `set_visibility` (`memberIds`) | Name at least one member |
| `SHORT_PREFIX_TAKEN` | Another board uses that card id prefix (`relatedId`) | `manage_boards` (`shortPrefix`) | Offer another prefix; the user picks |
| `TAG_SYSTEM_LOCKED` | A System tag (`lane/*`, `stage/*`) is locked for everyone | `manage_tags` (update, promote), `delete_board_items` (tag) | Correct. Report it; no workaround |
| `TAG_NAME_TAKEN` · `TAG_NAME_RESERVED` | The name is another tag's, or starts with `lane/`, `stage/` or `sprint/` (a sprint is its own record) | `manage_tags` (create, update, promote) | Report the app's answer; no workaround |
| `MODULE_DISABLED` | Sprints is off for this member or the household. On a `rewards_` tool: Tasks is off for this member, or the Account may not use Rewards (the reason says "This account may not use Rewards."), the admin included | `get_sprints`, `manage_sprints`, `list_tasks` (`sprintId`, `noSprint`), `create_tasks` (`sprintId`, a sprint end), `link_tasks` (a sprint end); every `rewards_` tool | Never read it as "no sprints". Say Sprints is off: the admin turns it on in Settings → Household → Members, anyone else asks the admin. A command whose job is sprints (a sprint plan, the audit snapshot's sprint cards, test data's sprint input, `pick-ready`) stops; one that reads sprints only for an exemption (`today`, the hygiene audit) says so and goes on without the exemption. On a `rewards_` tool: say Rewards is not on for this member or this Account, show the reason, and stop |
| `SPRINT_MOVE_REFUSED` | A status move that is not true: one step at a time either way (Executing to Closed is the one skip), Ready to execute needs an expected date and a card, Closed needs no open card (hidden ones count), Closed is final; a Paused or Replanning sprint does not move until it is resumed or its new plan approved | `manage_sprints` (move) | Show the reason; fix what it names, or report it |
| `SPRINT_CLOSED` | A Closed sprint changes only its papers link (it can still be deleted) | `manage_sprints` | Report it; nothing changed |
| `SPRINT_CANCELLED` | A Cancelled sprint changes only its papers link, like a Closed one (it can still be deleted; its cards stay on their boards) | `manage_sprints` | Report it; nothing changed |
| `SPRINT_REPLAN_UNCONFIRMED` | A running sprint's cards were changed (Executing or Debugging: `add_cards`, `remove_card`, `reorder_cards`, `set_wave`, or a card created into it) without `replanConfirmed: true`. Nothing changed | `manage_sprints`, `create_tasks` (`sprintId`) | Ask the person whether the change may mean redoing the sprint plan; on yes send it again with `replanConfirmed: true`. The sprint then sits in Replanning (from Debugging, back in Executing) and takes no status move until `approve_plan` |
| `SPRINT_WAVE_ORDER` | A card would sit in an earlier wave than a card of the same sprint that blocks it, or above a card of its wave that blocks it; for a lands-after link, the card landed after would sit in a later wave. The reason names both cards and their waves | `manage_sprints` (`add_cards`, `set_wave`, `reorder_cards`), `link_tasks`, `create_tasks` (`sprintId`) | Move one of the two with `set_wave` first, or report it; never drop the link to make it fit |
| `SPRINT_WAVE_NOT_EMPTY` | The wave to remove still holds cards | `manage_sprints` (`remove_wave`) | Move its cards to another wave with `set_wave` first |
| `SPRINT_NEEDS_REASON` | A pause or a cancel was sent with no reason | `manage_sprints` (`pause`, `cancel`) | Ask for the reason in words; a cancel also needs `confirmed: true` after the person confirms it is final |
| `ALREADY_IN_SPRINT` · `SPRINT_CARD_COMPLETED` · `SPRINT_CARD_REPEATING` · `SPRINT_CARD_ON_INBOX` · `SPRINT_AUDIENCE` | That card (`relatedId`) cannot join: it is in another sprint, completed, repeating, on the Inbox, or hidden from someone who sees the sprint's board. All or none: nothing was added | `manage_sprints` (add_cards), `create_tasks` (`sprintId`) | Show the reason; the user picks: fix that card or leave it out |
| `NOT_IN_SPRINT` | The sprint does not hold that card | `manage_sprints` (remove_card) | Re-read the sprint (`get_sprints { sprintId }`) |
| `FOLDER_NESTING_DEPTH` | Folders nest three levels deep at most | `manage_folders` (`parentFolderId`) | Nest it higher up instead |
| `FOLDER_OWNER_MISMATCH` | The parent folder is not yours: a folder tree has one owner | `manage_folders` (`parentFolderId`) | Nest it under one of your own folders |
| `ASSIGNEE_NOT_ELIGIBLE` | The assignee can't take work on a restricted board, or is not on the account's list of a card another module made | `create_tasks`, `update_tasks`, `manage_recurrence` (update, set_assignee) | Ask the user who |
| `TASK_HAS_NO_BOARD` | The task has no board: it can't be assigned, completed, block a task or repeat, and can't go back to Untriaged while it blocks one | `create_tasks`, `update_tasks`, `link_tasks`, `manage_recurrence { action: "attach" }` | File it into a board first, or remove the link |
| `REMINDER_NEEDS_DATE_AND_TIME` | A reminder without both a due date and a time | `create_tasks`, `update_tasks` | Set both, or no reminder |
| `RECURRING_CANNOT_RESCHEDULE` | An occurrence's time and reminder are the series'; a completed occurrence keeps its date | `update_tasks` (`dueTime`, `reminderEnabled`, `dueDate`) | Change the series (`manage_recurrence` update), or report it |
| `RECURRING_CANNOT_DELETE` | Deleting an occurrence as a card would stall its series | `delete_tasks` (kind card), `manage_inbox_groups` (delete of a group holding one: nothing deleted) | Use kind `occurrence` or `series`, as the user means; for a group, the user takes the repeating card out first |
| `INBOX_GROUP_OTHER_COLUMN` | The group is in another Inbox column than the card, or the card sits in a board's real column | `create_tasks`, `update_tasks` (`inboxGroupId`) | Use a group of the card's own Inbox column, or make one there (`references/triage.md` → Inbox groups) |
| `RECURRING_CANNOT_PROMOTE` | A sub-task of an occurrence can't become a task | `manage_subtasks { action: "promote" }` | Create a task with its text instead, if the user wants |
| `TASK_ALREADY_RECURRING` | The task already repeats | `manage_recurrence { action: "attach" }` | Use `update` to change the rule |
| `NOT_RECURRING` | The task doesn't repeat. (`rule: null` is different: a rule this app can't author) | `manage_recurrence` (every action but attach), `delete_tasks` (series, occurrence) | `references/capture.md` → lifecycle |
| `RULE_CASE_NOT_SUPPORTED` | A rule outside the closed vocabulary, never rounded to the nearest fit; on `action: "list_occurrences"`, a completion-anchored rule | `create_tasks` (`repeat`), `manage_recurrence` (attach, update, and `action: "list_occurrences"`) | Report it; offer the nearest rule the app can author, the user picks |
| `RULE_YIELDS_NO_OCCURRENCE` | The rule never fires, e.g. its end date is past | `create_tasks` (`repeat`), `manage_recurrence` (attach, update) | Fix the end, after the user agrees |
| `SERIES_UNREADABLE` | The stored rule can't be read; nothing changed | `update_tasks`, `reopen_tasks`, `delete_tasks`, `manage_recurrence` | Report it; the user fixes it in the app |
| `RECURRING_NEXT_CHANGED` · `RECURRING_NOT_LATEST_COMPLETION` · `RECURRING_SERIES_ENDED` · `RECURRING_MULTIPLE_OPEN` · `RECURRING_COMPLETION_UNVERIFIABLE` | Reopening a recurring occurrence isn't safe | `reopen_tasks` | Report it; nothing changed |
| `PRICE_CHANGED` | An adult changed the reward's price after the member saw it; nothing was charged | `rewards_buy` | Read the shop again, show the new price, ask again |
| `NOT_ENOUGH_COINS` | The balance is short; the reason says how many more | `rewards_buy` | Show the reason; never suggest a way around it |
| `GAME_ENDED` | The game was already ended | `rewards_manage_games` (`update`, `end`) | Say so; an ended game cannot change |
| `PROJECT_CARD_OUTSIDE` · `PROJECT_SPRINT_OUTSIDE` | The card's, or the sprint's, board is not one the project unifies | `create_tasks`, `update_tasks`, `manage_sprints` (`update`) with `projectId` | Name the project's boards (`get_context` → its `project.boards`); adding a board is the user's call (`manage_boards { action: "add_boards" }`) |
| `ALREADY_IN_PROJECT` · `SPRINT_IN_PROJECT` · `CARD_IN_OTHER_PROJECT` | The card or sprint is already in another project; one project each | `create_tasks`, `update_tasks`, `manage_sprints` | Name that project; take it out first only on the user's word |
| `PROJECT_CARD_COMPLETED` · `PROJECT_CARD_REPEATING` · `PROJECT_CARD_UNDER_SPRINT` | A done card, a repeating card, or a card inside a sprint placed in the project cannot be picked | `create_tasks`, `update_tasks` | Say why; a card under a placed sprint is already in the project through its sprint |
| `PROJECT_HOLDS_NO_CARDS` | A card was sent to a project as its board | `create_tasks`, `update_tasks` | Put it on one of the project's boards (`project.boards`) and pick it in with `projectId` |
| `NOT_IN_PROJECT` | A `wbsColumnId` for a card or sprint in no project | `update_tasks`, `manage_sprints` | Send `projectId` with it |

## 🔕 Refusals with no documented code

None. Every refusal the tools return carries a code from the table above. If one ever comes back
without a code, act on `reason` and `field`, and report it.

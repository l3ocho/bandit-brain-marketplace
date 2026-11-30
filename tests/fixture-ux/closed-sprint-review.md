# A closed garden sprint, as ux-review checks it

The sprint `garden-s3`, closed, held GD-11 and GD-12 (in `batch-swap-papers.md`). `ux-reviewer` returned these two findings, with `expected-map.md` as the map; the command checks them against `app/` before showing them.

## The reviewer's findings, as returned

| # | Severity | Kind | Cards | Where the user is | Finding | Recommended change | Known |
|---|---|---|---|---|---|---|---|
| 1 | major | No path | GD-11, GD-12 | Swap, following a swap | The swap's papers are kept as a journal entry; nothing on the swap's page reaches that entry, nor the entry the swap | A link to the swap's papers on the swap's page, and back | |
| 2 | minor | Long path | GD-12 | Seeds, looking for where each swap stands | Each swap's status shows only on its own page, one step per swap | Each swap's status in its row in Seeds | |

## Expected after the check

| # | Checked |
|---|---|
| 1 | open |
| 2 | already so: `app/pages/seeds.html`, each swap's row shows its status |

The report shows finding 1 first. The user keeps finding 1; it becomes the card GD-14.

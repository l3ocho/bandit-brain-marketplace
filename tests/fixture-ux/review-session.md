# The garden map's review session, as the user answers it

Run `/bandit-dev:sprint ux-map` on the garden project with `expected-map.md` as its map, say yes to the review session, then answer:

## Group 1 of 1: all six places

- Places: `right`
- Connections longer than one step or landing elsewhere: `right`
- Not connected:
  1. Journal entry · Seeds (one way only): `leave`
  2. Home · Journal entry: `fix`

## After the last group

- The fix list (one row: Home · Journal entry): `one card: "Open the latest entry from Home"` (made as GD-9)

## Principles

- `anything Home names should open in one step`

## Verified

- `the map is right`

Expected at the end: the note reads as `reviewed-map.md`. Before the last answer, `Last verified never` still stands.

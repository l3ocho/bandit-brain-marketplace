# garden-experience-map

The garden app's places, how each is reached, the pairs not connected and its principles.
Board document · Owner: the garden project's agent · Last verified 2026-11-30
How verified: reviewed with the user on 2026-11-30

## Places
| Place | What lives there | Reached from |
|---|---|---|
| Home | This season's packets, the latest journal entry's title, a swap waiting on you | Every place (the bar) |
| Seeds | Every packet held, with its variety and year; the list of swaps | Every place (the bar), Swap, Journal entry |
| Swap | One swap: its status and its packets | Seeds, Home |
| Journal | The journal entries by date; New entry | Every place (the bar), Journal entry |
| Journal entry | One entry: its text and the packets sown | Journal |
| Settings | Name, plot and reminders | Every place (the bar) |

## Connections
| From | To | Path | Steps |
|---|---|---|---|
| Any place | Home, Seeds, Journal, Settings | The bar's link | 1 |
| Seeds | Swap | The swap's row in Swaps | 1 |
| Swap | Seeds | Back to Seeds | 1 |
| Journal | Journal entry | The entry's row | 1 |
| Journal entry | Journal | Back to Journal | 1 |
| Journal entry | Seeds | A packet sown; lands on Seeds' Packets list, not that packet | 1 |
| Home | Swap | A swap waiting on you; lands on the newest swap, not necessarily the one named | 1 |
| Home | Swap | Seeds, then the swap's row | 2 |

## Not connected
A path is a way to that same record in the other place; reaching the other place through a rail, a header, a navbar or a menu is not a path. A pair connected in one direction only is listed too, with the missing direction named.

| Place | Place | Why they belong together | Decision |
|---|---|---|---|
| Journal entry | Seeds | The entry lists the packets sown; Seeds holds those packets; one way only: Seeds → Journal entry missing | leave |
| Home | Journal entry | Home shows the latest entry's title; only the bar's Journal, then the entry's row, reaches it | fix → GD-9 |

## Principles
- Anything Home names opens that same thing in one step (the user, in the review of 2026-11-30)

## Could not read
- The club's own menu links in the bar: fetched when the page is served from another server (`app/menu_service.py`, `MENU_URL`)

## Change log
- {date}: drafted from the repository
- 2026-11-30: reviewed with the user, one group (all six places): Journal entry and Seeds left one way; Home to the latest entry to fix (GD-9); one principle

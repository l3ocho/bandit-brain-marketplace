# garden-experience-map

Board document · Owner: the garden project's agent · Last verified never
How verified: drafted by ux-map from `app/routes.py`, `app/menu_service.py` and `app/pages/`, at commit {short hash}, not reviewed

## Places
| Place | What lives there | Reached from |
|---|---|---|
| Home | This season's packets and the latest journal entry | Every place (the bar) |
| Seeds | Every packet held, with its variety and year; the list of swaps | Every place (the bar), Swap |
| Swap | One swap: its status and its packets | Seeds |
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
| Home | Swap | Seeds, then the swap's row | 2 |

## Not connected
| Place | Place | Why they belong together |
|---|---|---|
| Journal entry | Seeds | The entry lists the packets sown; Seeds holds those packets; no link either way |

## Principles
- none written yet

## Could not read
- The club's own menu links in the bar: fetched when the page is served from another server (`app/menu_service.py`, `MENU_URL`)

## Change log
- {date}: drafted from the repository

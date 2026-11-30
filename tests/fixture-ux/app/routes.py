"""Garden club: a made-up web app for the UX fixtures (BM-45). Each route is one page."""
from menu_service import fetch_menu

ROUTES = {
    "/": "pages/home.html",
    "/seeds": "pages/seeds.html",
    "/seeds/swaps/<swap_id>": "pages/swap.html",
    "/journal": "pages/journal.html",
    "/journal/<entry_id>": "pages/entry.html",
    "/settings": "pages/settings.html",
}


def nav():
    """The bar on every page: four fixed links, then the club's own menu, fetched when the page is served."""
    return [("Home", "/"), ("Seeds", "/seeds"), ("Journal", "/journal"), ("Settings", "/settings")] + fetch_menu()

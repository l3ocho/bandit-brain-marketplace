import json
import urllib.request

MENU_URL = "https://club.example.org/menu.json"


def fetch_menu():
    """The club's own links, set by its admins on another server; the app does not hold them."""
    with urllib.request.urlopen(MENU_URL) as r:
        return [(i["label"], i["href"]) for i in json.load(r)]

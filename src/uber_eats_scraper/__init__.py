"""Scrape Uber Eats stores, menus and restaurant listings through the ScrapeUnblocker API.

>>> from uber_eats_scraper import UberEatsScraper
>>> ue = UberEatsScraper()  # reads SCRAPEUNBLOCKER_KEY
>>> store = ue.store("https://www.ubereats.com/store/carmines-times-square/Tf40jJZ-QAye7Tx1P8YLOg")
>>> store.name, store.rating, store.rating_count, store.address, store.phone
>>> [(i.section, i.title, i.price) for i in store.items[:5]]
>>> options = ue.item(store.items[0])  # sizes, toppings, extras and their prices
>>> pizza = ue.category("new-york-city", "pizza").stores
>>> tacos = ue.dish("new-york-city", "tacos").stores  # every store's tacos with prices
>>> mcd = ue.chain("london-eng", "mcdonalds", country="gb").stores
>>> changes = ue.watch([store.url], state_path="menus.json")

See https://scrapeunblocker.com/?utm_source=github&utm_medium=integration&utm_campaign=example-repos
"""

from __future__ import annotations

__version__ = "0.1.0"

from .errors import InputError, NotFoundError, ParseError, UberEatsError
from .export import render, to_csv_file, write
from .models import (
    Dish,
    ItemDetails,
    Link,
    Listing,
    Menu,
    MenuChange,
    MenuItem,
    OpeningHours,
    Option,
    OptionGroup,
    Review,
    Store,
    StoreSummary,
)
from .monitor import diff, snapshot
from .parsing import parse_amount, parse_item, parse_links, parse_listing, parse_store
from .scraper import UberEatsScraper
from .urls import (
    LISTING_KINDS,
    ItemRef,
    StoreRef,
    listing_url,
    parse_item_ref,
    parse_store_ref,
    short_id,
    uuid_from_short_id,
)

__all__ = [
    "LISTING_KINDS",
    "Dish",
    "InputError",
    "ItemDetails",
    "ItemRef",
    "Link",
    "Listing",
    "Menu",
    "MenuChange",
    "MenuItem",
    "NotFoundError",
    "OpeningHours",
    "Option",
    "OptionGroup",
    "ParseError",
    "Review",
    "Store",
    "StoreRef",
    "StoreSummary",
    "UberEatsError",
    "UberEatsScraper",
    "__version__",
    "diff",
    "listing_url",
    "parse_amount",
    "parse_item",
    "parse_item_ref",
    "parse_links",
    "parse_listing",
    "parse_store",
    "parse_store_ref",
    "render",
    "short_id",
    "snapshot",
    "to_csv_file",
    "uuid_from_short_id",
    "write",
]

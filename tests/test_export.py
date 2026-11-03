from __future__ import annotations

import csv
import io
import json
from dataclasses import replace

from conftest import chain_page, dish_page, item_page, links_page, store_page

from uber_eats_scraper import parse_item, parse_links, parse_listing, parse_store, render, write


def _csv(text: str) -> list[dict[str, str]]:
    return list(csv.DictReader(io.StringIO(text)))


def test_store_json_is_nested():
    data = json.loads(render(parse_store(store_page()), "json"))
    assert data["name"].startswith("Bravo")
    assert data["items"][0]["title"] == "Cheese Pizza"
    assert data["hours"][0] == {
        "days": "Monday - Friday",
        "open": "10:00",
        "close": "21:30",
        "menu": "Menu",
    }


def test_store_csv_is_one_row_per_menu_item():
    rows = _csv(render(parse_store(store_page()), "csv"))
    assert [r["title"] for r in rows] == ["Cheese Pizza", "White Pizza", "Cheese Slice"]
    assert rows[2]["menus"] == "Delivery & Pickup Menu; Lunch Menu"
    assert rows[0]["store_name"].startswith("Bravo")


def test_store_info_csv_without_items():
    store = replace(parse_store(store_page()), items=[], menus=[], reviews=[])
    (row,) = _csv(render(store, "csv"))
    assert row["phone"] == "+12125550100"
    assert row["cuisines"] == "Pizza; Kosher"
    assert row["hours"].startswith("Monday - Friday Menu 10:00-21:30")
    assert row["item_count"] == "0"


def test_tables():
    store = parse_store(store_page())
    menu = render(store.items, "table")
    assert menu.splitlines()[0].split() == ["section", "item", "price", "liked", "flags"]
    assert "30.99 USD" in menu and "sold out" in menu
    assert "Bravo" in render([store], "table")
    options = render(parse_item(item_page()), "table")
    assert "Choose a size (pick 1-1)" in options and "+4.50" in options
    dishes = render(parse_listing(dish_page()).stores, "table")
    assert "  Crunchy Taco" in dishes and "$3.65" in dishes
    assert "kfc" in render(parse_links(links_page()), "table")
    assert render([], "table") == "(no results)\n"


def test_listing_csv_and_jsonl():
    rows = _csv(render(parse_listing(chain_page()).stores, "csv"))
    assert rows[0]["latitude"] == "51.37" and rows[0]["price_level"] == "1"
    lines = render(parse_listing(dish_page()).stores, "jsonl").splitlines()
    assert json.loads(lines[0])["dishes"][0]["price"] == 3.65


def test_csv_file_has_a_byte_order_mark(tmp_path):
    path = tmp_path / "menu.csv"
    write(parse_store(store_page()).items, "csv", str(path))
    assert path.read_bytes().startswith(b"\xef\xbb\xbf")

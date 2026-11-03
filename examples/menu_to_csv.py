"""Export a store's full menu (every item, price, section and rating) to CSV.

python examples/menu_to_csv.py https://www.ubereats.com/store/carmines-times-square/Tf40jJZ-QAye7Tx1P8YLOg
"""

from __future__ import annotations

import sys

from uber_eats_scraper import UberEatsScraper, to_csv_file


def main(store_url: str, path: str = "menu.csv") -> None:
    store = UberEatsScraper().store(store_url)
    to_csv_file(store.items, path)
    priced = [i for i in store.items if i.price is not None]
    print(f"{store.name}: {len(store.items)} items in {len(store.menus)} menu(s) -> {path}")
    print(f"rating {store.rating} ({store.rating_count_text}), {store.address}")
    if priced:
        cheapest = min(priced, key=lambda i: i.price)
        priciest = max(priced, key=lambda i: i.price)
        print(f"cheapest: {cheapest.title} {cheapest.price} {store.currency}")
        print(f"priciest: {priciest.title} {priciest.price} {store.currency}")
    if not store.menu_complete:
        print("note: grocery-style catalog, only the first shelves are on the page")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("usage: menu_to_csv.py STORE_URL [OUTPUT.csv]")
    main(*sys.argv[1:3])

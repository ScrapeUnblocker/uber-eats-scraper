"""Collect a city's restaurants across its top cuisine categories, then add store details.

    python examples/city_restaurants.py chicago-il --categories 8 --details 5

Writes ``restaurants.csv`` (one row per store, with the categories it was found in).
``--details N`` opens the first N stores for rating, phone, coordinates and menu size
(one request each).
"""

from __future__ import annotations

import argparse

from uber_eats_scraper import UberEatsScraper, to_csv_file


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("city")
    parser.add_argument("--country")
    parser.add_argument("--categories", type=int, default=8)
    parser.add_argument("--details", type=int, default=0)
    parser.add_argument("-o", "--output", default="restaurants.csv")
    args = parser.parse_args()

    ue = UberEatsScraper(country=args.country)
    stores = ue.sweep(args.city, top=args.categories)
    to_csv_file(stores, args.output)
    print(f"{len(stores)} unique stores in {ue.requests} requests -> {args.output}")

    for summary in stores[: args.details]:
        store = ue.store(summary)
        print(
            f"{store.name}: {store.rating} ({store.rating_count_text}), {store.phone}, "
            f"{store.item_count} menu items, {', '.join(summary.found_in)}"
        )


if __name__ == "__main__":
    main()

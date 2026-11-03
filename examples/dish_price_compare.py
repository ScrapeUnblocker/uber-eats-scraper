"""Compare what stores in a city charge for one dish (one request for up to 300 stores).

    python examples/dish_price_compare.py new-york-city poke-bowl
    python examples/dish_price_compare.py london-eng burrito --country gb

Dish slugs for a city: ``uber-eats-scraper links new-york-city --kind dish``.
"""

from __future__ import annotations

import argparse
import statistics

from uber_eats_scraper import UberEatsScraper


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("city")
    parser.add_argument("dish")
    parser.add_argument("--country")
    parser.add_argument("--top", type=int, default=10)
    args = parser.parse_args()

    listing = UberEatsScraper(country=args.country).dish(args.city, args.dish)
    offers = [
        (dish.price, dish.title, store.name, store.rating)
        for store in listing.stores
        for dish in store.dishes
        if dish.price
    ]
    if not offers:
        print("no priced dishes on the page")
        return
    prices = [p for p, *_ in offers]
    print(f"{len(listing.stores)} stores, {len(offers)} dishes")
    print(f"median {statistics.median(prices):.2f}, min {min(prices):.2f}, max {max(prices):.2f}")
    print(f"\ncheapest {args.top}:")
    for price, title, store, rating in sorted(offers)[: args.top]:
        stars = f" ({rating})" if rating else ""
        print(f"  {price:>7.2f}  {title} - {store}{stars}")


if __name__ == "__main__":
    main()

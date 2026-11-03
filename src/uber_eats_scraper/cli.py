"""Command-line interface for ``uber-eats-scraper``.

Commands: ``store``, ``menu``, ``item``, ``restaurants``, ``dish``, ``chain``,
``sweep``, ``links``, ``watch``.
"""

from __future__ import annotations

import argparse
import logging
import os
import sys
from collections.abc import Sequence
from dataclasses import replace

from . import __version__
from .errors import NotFoundError, UberEatsError
from .export import FORMATS, write
from .scraper import UberEatsScraper

log = logging.getLogger("uber_eats_scraper")

_EXTENSIONS = {".csv": "csv", ".jsonl": "jsonl", ".json": "json", ".txt": "table"}
LINK_KINDS = ("category", "dish", "city", "neighborhood", "region", "brand-city")


def _split(values: Sequence[str] | None) -> list[str]:
    """Repeatable options that also accept comma-separated values."""
    return [part.strip() for value in values or () for part in value.split(",") if part.strip()]


def _add_common(parser: argparse.ArgumentParser, *, default_format: str = "table") -> None:
    parser.add_argument(
        "-f",
        "--format",
        choices=FORMATS,
        help=f"output format (default: from the --output extension, else {default_format})",
    )
    parser.set_defaults(default_format=default_format)
    parser.add_argument("-o", "--output", help="write to this file instead of stdout")
    parser.add_argument(
        "-c",
        "--country",
        help="Uber Eats country site for city slugs and store ids: gb, fr, ca, ... (default us)",
    )
    parser.add_argument("--proxy-country", help="route requests through this country")
    parser.add_argument(
        "--retries", type=int, default=3, help="extra attempts per request on transient errors"
    )
    parser.add_argument("-v", "--verbose", action="store_true", help="log progress to stderr")


def _add_refs(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "stores", nargs="*", help="store URLs, store UUIDs or the 22-character id from a store URL"
    )
    parser.add_argument("--from-file", help="read store references from a file, one per line")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="uber-eats-scraper",
        description=(
            "Scrape Uber Eats stores, full menus with prices, item options, reviews and "
            "restaurant listings via the ScrapeUnblocker API."
        ),
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("store", help="store details, hours, full menu and reviews")
    _add_refs(p)
    p.add_argument("--info", action="store_true", help="store details only, without menu/reviews")
    p.add_argument("--no-reviews", action="store_true", help="leave out customer reviews")
    _add_common(p, default_format="json")

    p = sub.add_parser("menu", help="every menu item of a store with its price")
    p.add_argument("store", help="store URL, store UUID or store id")
    p.add_argument("--section", help="only sections whose name contains this text")
    p.add_argument("--available", action="store_true", help="leave out sold-out items")
    _add_common(p)

    p = sub.add_parser("item", help="option groups of menu items (sizes, toppings, extras)")
    p.add_argument("urls", nargs="*", help="item URLs (the url column of the menu command)")
    p.add_argument("--store", help="read the options of this store's items instead")
    p.add_argument("--match", help="with --store: only items whose name contains this text")
    p.add_argument(
        "--limit", type=int, default=20, help="with --store: at most this many items (default 20)"
    )
    _add_common(p)

    p = sub.add_parser("restaurants", help="restaurants on a city or cuisine category page")
    p.add_argument("city", nargs="?", help="city slug, e.g. new-york-city, chicago-il, london-eng")
    p.add_argument("--category", help="cuisine category slug, e.g. pizza, sushi, vegan")
    p.add_argument(
        "--neighborhood", help="neighborhood slug instead of a city, e.g. coombe-london-eng"
    )
    p.add_argument("--url", help="any ubereats.com city, category, dish or chain page URL")
    _add_common(p)

    p = sub.add_parser("dish", help="stores selling a dish in a city, with the dish prices")
    p.add_argument("city", help="city slug, e.g. new-york-city")
    p.add_argument("dish", help="dish slug, e.g. tacos, pad-thai, poke-bowl (see links)")
    _add_common(p)

    p = sub.add_parser("chain", help="every location of a chain in a city, with coordinates")
    p.add_argument("city", help="city slug, e.g. new-york-city")
    p.add_argument("brand", help="chain slug, e.g. mcdonalds, chipotle, starbucks")
    _add_common(p)

    p = sub.add_parser("sweep", help="collect a city's restaurants across category pages")
    p.add_argument("city", help="city slug, e.g. new-york-city")
    p.add_argument("--categories", action="append", help="category slugs (comma-separated)")
    p.add_argument(
        "--top", type=int, default=10, help="without --categories: the city's top N (default 10)"
    )
    p.add_argument("--no-city", action="store_true", help="skip the city page itself")
    _add_common(p)

    p = sub.add_parser("links", help="a city's category, dish, city, area and chain slugs")
    p.add_argument("city", help="city slug, e.g. new-york-city")
    p.add_argument("--kind", choices=LINK_KINDS, help="only links of this kind")
    _add_common(p)

    p = sub.add_parser("watch", help="menu price and availability changes since the last run")
    _add_refs(p)
    p.add_argument("--state", required=True, help="JSON file that remembers the menus")
    _add_common(p)
    return parser


def _format(args: argparse.Namespace) -> str:
    if args.format:
        return args.format
    if args.output:
        ext = os.path.splitext(args.output)[1].lower()
        if ext in _EXTENSIONS:
            return _EXTENSIONS[ext]
    return args.default_format


def _refs(args: argparse.Namespace) -> list[str]:
    refs = list(args.stores)
    if args.from_file:
        with open(args.from_file, encoding="utf-8") as handle:
            refs += [line.strip() for line in handle if line.strip() and line[0] != "#"]
    if not refs:
        raise ValueError("give store URLs or ids, or --from-file")
    return refs


def _run(args: argparse.Namespace) -> int:
    scraper = UberEatsScraper(
        country=args.country, proxy_country=args.proxy_country, max_retries=args.retries
    )
    cmd = args.command
    fmt = _format(args)

    if cmd == "store":
        stores = []
        for store in scraper.iter_stores(_refs(args)):
            if args.info:
                store = replace(store, menus=[], items=[], reviews=[])
            elif args.no_reviews:
                store = replace(store, reviews=[])
            if not store.menu_complete:
                log.warning("%s: grocery-style catalog, only the first shelves", store.name)
            stores.append(store)
        write(stores[0] if len(stores) == 1 and fmt == "json" else stores, fmt, args.output)
        return 0 if stores else 1

    if cmd == "menu":
        store = scraper.store(args.store)
        items = [
            i
            for i in store.items
            if (not args.section or args.section.lower() in (i.section or "").lower())
            and (not args.available or not i.sold_out)
        ]
        print(f"{store.name}: {len(items)} items", file=sys.stderr)
        write(items, fmt, args.output)
        return 0

    if cmd == "item":
        if args.store:
            store = scraper.store(args.store)
            details = scraper.item_options(store, match=args.match, limit=args.limit)
        elif args.urls:
            details = []
            for url in args.urls:
                try:
                    details.append(scraper.item(url))
                except NotFoundError:
                    print(f"no such item: {url}", file=sys.stderr)
        else:
            raise ValueError("give item URLs or --store")
        write(details[0] if len(details) == 1 and fmt == "json" else details, fmt, args.output)
        return 0 if details else 1

    if cmd in ("restaurants", "dish", "chain"):
        if cmd == "dish":
            listing = scraper.dish(args.city, args.dish)
        elif cmd == "chain":
            listing = scraper.chain(args.city, args.brand)
        elif args.url:
            listing = scraper.listing(args.url)
        elif args.neighborhood:
            listing = scraper.neighborhood(args.neighborhood)
        elif args.city and args.category:
            listing = scraper.category(args.city, args.category)
        elif args.city:
            listing = scraper.city(args.city)
        else:
            raise ValueError("give a city slug or --url")
        print(f"{listing.title or listing.url}: {len(listing.stores)} stores", file=sys.stderr)
        write(listing.stores, fmt, args.output)
        return 0

    if cmd == "sweep":
        stores = scraper.sweep(
            args.city,
            categories=_split(args.categories) or None,
            top=args.top,
            include_city=not args.no_city,
        )
        print(f"{len(stores)} unique stores in {scraper.requests} requests", file=sys.stderr)
        write(stores, fmt, args.output)
        return 0

    if cmd == "links":
        write(scraper.links(args.city, kind=args.kind), fmt, args.output)
        return 0

    if cmd == "watch":
        first_run = not os.path.exists(args.state)
        changes = scraper.watch(_refs(args), state_path=args.state)
        if first_run:
            print(f"first run: menus saved to {args.state}", file=sys.stderr)
        else:
            print(f"{len(changes)} menu changes", file=sys.stderr)
        write(changes, fmt, args.output)
        return 0

    raise AssertionError(f"unhandled command {cmd}")


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    logging.basicConfig(
        level=logging.INFO if args.verbose else logging.WARNING,
        format="%(levelname)s %(message)s",
        stream=sys.stderr,
    )
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        return _run(args)
    except NotFoundError as exc:
        print(f"error: {exc} (check the slug with the links command)", file=sys.stderr)
    except UberEatsError as exc:
        print(f"error: {exc}", file=sys.stderr)
    except ValueError as exc:
        parser.error(str(exc))
    except Exception as exc:  # SDK errors: bad key, no credit, network
        print(f"error: {type(exc).__name__}: {exc}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())

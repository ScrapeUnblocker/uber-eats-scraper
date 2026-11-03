"""Scrape Uber Eats through the ScrapeUnblocker ``getPageSource`` API.

:class:`UberEatsScraper` fetches the same server-rendered pages ubereats.com shows
in a browser (store pages, item pages, city, category, dish and chain pages) with
the official ``scrapeunblocker`` SDK and turns the data embedded in them into
typed records.

* Throttled, blocked and timed-out requests are retried with doubling backoff.
* A response without the expected page data is fetched once more, then raises
  :class:`ParseError`.
* An unknown store, item, city or slug raises :class:`NotFoundError`.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Iterable, Iterator
from typing import Any, Callable

from .errors import InputError, NotFoundError, ParseError
from .models import ItemDetails, Link, Listing, MenuChange, MenuItem, Store, StoreSummary
from .monitor import diff, load_state, save_state, snapshot
from .parsing import parse_item, parse_links, parse_listing, parse_store
from .urls import (
    ItemRef,
    StoreRef,
    country_prefix,
    listing_url,
    parse_item_ref,
    parse_store_ref,
)

_TRANSIENT_NAMES = (
    "UpstreamOutageError",
    "RateLimitError",
    "ScrapeTimeoutError",
    "BrowserTimeoutError",
    "BlockedError",
    "ServerError",
    "ConnectionError",
)
_NOT_FOUND_NAMES = ("TargetNotFoundError",)

log = logging.getLogger(__name__)


def _is_named(error: BaseException, *names: str) -> bool:
    return any(cls.__name__ in names for cls in type(error).__mro__)


class _BadPage(Exception):
    """A response without the expected data (fetched once more)."""


class UberEatsScraper:
    """Store pages with full menus, item options, listings, sweeps and menu monitoring.

    Args:
        api_key: Your ScrapeUnblocker API key. Defaults to the
            ``SCRAPEUNBLOCKER_KEY`` environment variable (read by the SDK).
        client: A ready ``scrapeunblocker.Client`` (or anything with a compatible
            ``get_page_source``); handy for tests.
        country: Default Uber Eats country site for city slugs and store ids
            (``"gb"``, ``"fr"``, ``"ca"``, ...; default the US site).
        proxy_country: Country to route requests through (default: let the API pick).
        max_retries: Extra attempts for a request that fails transiently.
        backoff: Seconds before the first retry; doubles on each retry.
        timeout: Seconds to wait for one API response.
    """

    def __init__(
        self,
        api_key: str | None = None,
        *,
        client: Any = None,
        country: str | None = None,
        proxy_country: str | None = None,
        max_retries: int = 3,
        backoff: float = 2.0,
        timeout: float = 120.0,
        sleep: Callable[[float], None] = time.sleep,
    ):
        if client is None:
            from scrapeunblocker import Client

            client = Client(api_key=api_key, timeout=timeout)
        self.client = client
        self.country = country_prefix(country).lstrip("/")
        self.proxy_country = proxy_country or None
        self.max_retries = max_retries
        self.backoff = backoff
        self.sleep = sleep
        #: Number of API requests made so far.
        self.requests = 0

    # -- fetching ----------------------------------------------------------------------

    def fetch(self, url: str, parse: Callable[[str], Any]) -> Any:
        """Fetch ``url`` and return ``parse(html)``.

        Transient SDK errors are retried with doubling backoff. If ``parse`` raises
        ``ValueError`` the URL is fetched once more, then :class:`ParseError` is
        raised. A 404 from Uber Eats raises :class:`NotFoundError`.
        """
        attempt = 0
        bad_pages = 0
        while True:
            self.requests += 1
            try:
                try:
                    if self.proxy_country:
                        body = self.client.get_page_source(url, proxy_country=self.proxy_country)
                    else:
                        body = self.client.get_page_source(url)
                except Exception as exc:
                    if _is_named(exc, *_NOT_FOUND_NAMES):
                        raise NotFoundError(f"Uber Eats answered 404 for {url}") from exc
                    raise
                try:
                    return parse(body if isinstance(body, str) else str(body))
                except ValueError as exc:
                    bad_pages += 1
                    if bad_pages > 1:
                        raise ParseError(f"{exc} ({url})") from None
                    raise _BadPage(str(exc)) from None
            except Exception as exc:
                retryable = isinstance(exc, _BadPage) or _is_named(exc, *_TRANSIENT_NAMES)
                if not retryable or attempt >= self.max_retries:
                    if isinstance(exc, _BadPage):
                        raise ParseError(f"{exc} ({url})") from None
                    raise
                reason = str(exc) if isinstance(exc, _BadPage) else type(exc).__name__
                log.info("retrying %s after %s", url, reason)
                self.sleep(self.backoff * (2**attempt))
                attempt += 1

    def _country(self, country: str | None) -> str:
        return country_prefix(country).lstrip("/") if country is not None else self.country

    # -- stores, menus and items -------------------------------------------------------

    def store_ref(self, ref: Any, country: str | None = None) -> StoreRef:
        """A :class:`StoreRef` from a URL, UUID, short id, listing entry or store."""
        if isinstance(ref, (Store, StoreSummary)):
            ref = ref.url
        return parse_store_ref(ref, self._country(country))

    def store(self, ref: Any, *, country: str | None = None) -> Store:
        """A store page: details, hours, every menu item with its price, and reviews.

        ``ref`` is a store URL, a store UUID, the 22-character id from a store URL,
        or a :class:`StoreSummary` from a listing.
        """
        store_ref = self.store_ref(ref, country)
        return self.fetch(store_ref.url, lambda html: parse_store(html, store_ref))

    def iter_stores(self, refs: Iterable[Any], *, country: str | None = None) -> Iterator[Store]:
        """Yield each store in turn; unknown stores are logged and skipped."""
        for ref in refs:
            try:
                yield self.store(ref, country=country)
            except NotFoundError as exc:
                log.warning("%s", exc)

    def menu(self, ref: Any, *, country: str | None = None) -> list[MenuItem]:
        """Every item on a store's menus, once each, in menu order."""
        return self.store(ref, country=country).items

    def item(self, ref: Any) -> ItemDetails:
        """A menu item with every option group (sizes, toppings, sides) and their prices.

        ``ref`` is an item URL (the ``url`` of a :class:`MenuItem` or a dish) or a
        :class:`MenuItem`.
        """
        url = ref.url if isinstance(ref, MenuItem) else ref
        if not url:
            raise InputError("this item has no item URL")
        item_ref: ItemRef = parse_item_ref(url)
        return self.fetch(item_ref.url, lambda html: parse_item(html, item_ref.url))

    def item_options(
        self,
        store: Store,
        *,
        match: str | None = None,
        limit: int | None = 20,
    ) -> list[ItemDetails]:
        """Option groups of a store's items that have options (one request per item).

        ``match`` keeps items whose title contains it (case-insensitive); ``limit``
        caps the number of item pages fetched.
        """
        wanted = [
            i
            for i in store.items
            if i.has_options and i.url and (not match or match.lower() in i.title.lower())
        ]
        out = []
        for item in wanted[:limit] if limit is not None else wanted:
            try:
                out.append(self.item(item))
            except NotFoundError as exc:
                log.warning("%s", exc)
        return out

    # -- listings ----------------------------------------------------------------------

    def listing(self, url: str) -> Listing:
        """Any city, category, dish, chain or neighborhood page by URL."""
        if url.startswith("/"):
            url = "https://www.ubereats.com" + url
        return self.fetch(url, lambda html: parse_listing(html, url))

    def city(self, city: str, *, country: str | None = None) -> Listing:
        """The restaurants a city page lists (about 20), e.g. ``city("new-york-city")``."""
        return self.listing(listing_url("city", city, country=self._country(country)))

    def category(self, city: str, category: str, *, country: str | None = None) -> Listing:
        """The restaurants of a cuisine category page, e.g. ``category("chicago-il", "sushi")``."""
        return self.listing(listing_url("category", city, category, self._country(country)))

    def neighborhood(self, neighborhood: str, *, country: str | None = None) -> Listing:
        """The restaurants of a neighborhood page, e.g. ``neighborhood("coombe-london-eng")``.

        Neighborhood slugs are the ``neighborhood`` links of :meth:`links`.
        """
        url = listing_url("neighborhood", neighborhood, country=self._country(country))
        return self.listing(url)

    def dish(self, city: str, dish: str, *, country: str | None = None) -> Listing:
        """Stores selling a dish in a city (up to 300); the top ones list items and prices."""
        return self.listing(listing_url("dish", city, dish, self._country(country)))

    def chain(self, city: str, brand: str, *, country: str | None = None) -> Listing:
        """Every location of a chain in a city with address and coordinates."""
        return self.listing(listing_url("brand-city", city, brand, self._country(country)))

    def links(
        self, city: str, *, country: str | None = None, kind: str | None = None
    ) -> list[Link]:
        """A city's directory: category, dish, city, area, region and chain slugs."""
        url = listing_url("city", city, country=self._country(country))
        links = self.fetch(url, parse_links)
        return [link for link in links if not kind or link.kind == kind]

    def sweep(
        self,
        city: str,
        *,
        categories: Iterable[str] | None = None,
        top: int = 10,
        include_city: bool = True,
        country: str | None = None,
    ) -> list[StoreSummary]:
        """Collect a city's restaurants from its city page and cuisine category pages.

        Each page lists about 20 stores, so the sweep visits the city page and the
        given ``categories`` (default: the first ``top`` categories of the city's
        directory, which costs one request for the directory). Stores are
        de-duplicated by UUID and ``found_in`` lists the pages each one was on.
        """
        code = self._country(country)
        slugs = list(categories or [])
        if not slugs and top:
            slugs = [link.slug for link in self.links(city, country=code, kind="category")][:top]
        pages: list[tuple[str, Callable[[], Listing]]] = []
        if include_city:
            pages.append(("city", lambda: self.city(city, country=code)))
        for slug in slugs:
            pages.append((slug, lambda slug=slug: self.category(city, slug, country=code)))
        found: dict[str, StoreSummary] = {}
        for label, load in pages:
            try:
                listing = load()
            except NotFoundError as exc:
                log.warning("%s", exc)
                continue
            for store in listing.stores:
                key = store.uuid or store.url or store.name
                if key not in found:
                    found[key] = store
                if label not in found[key].found_in:
                    found[key].found_in.append(label)
            log.info("%s: %d stores, %d unique so far", label, len(listing.stores), len(found))
        return list(found.values())

    # -- monitoring --------------------------------------------------------------------

    def watch(
        self, refs: Iterable[Any], *, state_path: str, country: str | None = None
    ) -> list[MenuChange]:
        """Menu changes since the last run: new and removed items, price changes, sell-outs.

        The first run for a store only records its menu. The state lives in a small
        JSON file at ``state_path``.
        """
        state = load_state(state_path)
        changes: list[MenuChange] = []
        for store in self.iter_stores(refs, country=country):
            changes += diff(state["stores"].get(store.uuid), store)
            state["stores"][store.uuid] = snapshot(store)
        save_state(state_path, state)
        return changes

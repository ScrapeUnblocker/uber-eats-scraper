"""Turn Uber Eats pages into records.

* Store pages (``/store/<slug>/<id>``) carry the ``getStoreV1`` answer: store
  details, hours, every menu with its sections and items, and reviews.
* Item pages (``/store/<slug>/<id>/<menu>/<section>/<item>``) add ``getMenuItemV1``
  with the item's option groups.
* City, category, dish and chain pages carry their listing under ``seoFeed``.
* Every page carries the directory links (``getNavigationLinksV1``) of its city.

Each parser raises ``ValueError`` when the page lacks the data it needs.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable
from typing import Any

from .models import (
    Dish,
    ItemDetails,
    Link,
    Listing,
    Menu,
    MenuItem,
    OpeningHours,
    Option,
    OptionGroup,
    Review,
    Store,
    StoreSummary,
)
from .state import queries, seo_feed
from .urls import StoreRef, absolute, country_prefix, parse_listing_url, short_id

BULLET = chr(0x2022)
_SEPARATORS = " " + chr(0xA0) + chr(0x202F) + "'"
_NUMBER = re.compile("[0-9](?:[0-9.," + re.escape(_SEPARATORS) + "]*[0-9])?")
_ENERGY = re.compile(r"(?i)\d.*\b(?:k?cal|kj)\b")
_LINK_PATH = re.compile(
    r"^(?:/[a-z]{2}(?:-[a-z]{2})?)?/(category|dish|city|neighborhood|region|brand-city)/(.+?)/?$"
)


# -- small helpers ---------------------------------------------------------------------


def _text(value: Any) -> str | None:
    """The text of a plain string or an Uber Eats ``{"text": ...}`` badge, stripped."""
    if isinstance(value, dict):
        value = value.get("text")
    if isinstance(value, str):
        value = " ".join(value.split())
        return value or None
    return None


def _unique(values: Iterable[Any]) -> list[str]:
    out: list[str] = []
    for value in values:
        if isinstance(value, str) and value.strip() and value.strip() not in out:
            out.append(value.strip())
    return out


def _coord(value: Any) -> float | None:
    """A latitude or longitude; listings use 0 for "not given"."""
    if isinstance(value, (int, float)) and value != 0:
        return float(value)
    return None


def parse_amount(text: str | None) -> float | None:
    """The number in a price label: ``"$4.50"`` -> 4.5, ``"4,50 EUR"`` -> 4.5, ``"1,200"`` -> 1200.

    A comma or dot followed by exactly three digits is read as a thousands separator.
    """
    if not text:
        return None
    m = _NUMBER.search(text)
    if not m:
        return None
    raw = m.group(0)
    for ch in _SEPARATORS:
        raw = raw.replace(ch, "")
    if "," in raw and "." in raw:
        if raw.rfind(",") > raw.rfind("."):
            raw = raw.replace(".", "").replace(",", ".")
        else:
            raw = raw.replace(",", "")
    elif "," in raw:
        decimal = raw.count(",") == 1 and re.search(r",\d{1,2}$", raw)
        raw = raw.replace(",", "." if decimal else "")
    elif raw.count(".") > 1 or re.search(r"\.\d{3}$", raw):
        raw = raw.replace(".", "")
    try:
        return float(raw)
    except ValueError:
        return None


def parse_count(text: Any) -> int | None:
    """The lower bound of a count label: ``"2,000+"`` -> 2000, ``"86%"`` -> 86."""
    if isinstance(text, int):
        return text
    digits = re.sub(r"\D", "", str(text or ""))
    return int(digits) if digits else None


def price_level(bucket: Any) -> int | None:
    """The price range as a number: ``"$$$"``, ``"€€€"`` and ``"R$R$R$"`` are all 3."""
    text = "".join(str(bucket or "").split())
    for size in range(1, len(text) + 1):
        if len(text) % size == 0 and text[:size] * (len(text) // size) == text:
            return len(text) // size
    return None


def price_divisor(raw_items: Iterable[dict[str, Any]]) -> int:
    """How many minor units make one unit of the store's currency (100, or 1 for yen-like).

    Uber Eats stores prices as integers next to a display label; comparing the two
    on the first priced item tells which scale the store uses.
    """
    for raw in raw_items:
        minor = raw.get("price")
        label = _text(raw.get("priceTagline"))
        if not isinstance(minor, int) or minor <= 0 or not label:
            continue
        amount = parse_amount(label.split(BULLET)[0])
        if amount is None:
            continue
        if abs(amount * 100 - minor) < 0.6:
            return 100
        if abs(amount - minor) < 0.6:
            return 1
    return 100


def _price(minor: Any, divisor: int) -> float | None:
    if not isinstance(minor, (int, float)) or isinstance(minor, bool):
        return None
    return round(minor / divisor, 2)


def _calories(label: str | None) -> str | None:
    for part in (label or "").split(BULLET)[1:]:
        part = part.strip()
        if _ENERGY.search(part):
            return part
    return None


def _clock(minutes: Any) -> str:
    value = int(minutes or 0) % 1440
    return f"{value // 60:02d}:{value % 60:02d}"


def _catalog_items(store: dict[str, Any]) -> Iterable[dict[str, Any]]:
    for sections in (store.get("catalogSectionsMap") or {}).values():
        for section in sections or []:
            payload = (section.get("payload") or {}).get("standardItemsPayload") or {}
            yield from payload.get("catalogItems") or []


def _store_country(store: dict[str, Any]) -> str:
    code = str(((store.get("location") or {}).get("country")) or "").lower()
    return "" if code in ("", "us") else code


def _store_data(html: str) -> dict[str, Any]:
    data = queries(html).get("getStoreV1")
    if not isinstance(data, dict) or not data.get("uuid"):
        raise ValueError("no store data on the page (not an Uber Eats store page)")
    return data


# -- store pages -----------------------------------------------------------------------


def _hours(store: dict[str, Any]) -> list[OpeningHours]:
    out = []
    for day in store.get("hours") or []:
        for span in day.get("sectionHours") or []:
            out.append(
                OpeningHours(
                    days=_text(day.get("dayRange")) or "",
                    open=_clock(span.get("startTime")),
                    close=_clock(span.get("endTime")),
                    menu=_text(span.get("sectionTitle")),
                )
            )
    return out


def _reviews(store: dict[str, Any]) -> list[Review]:
    featured = {r.get("contentUUID") for r in store.get("featuredReviews") or []}
    out: list[Review] = []
    seen: set[Any] = set()
    for raw in (store.get("storeReviews") or []) + (store.get("featuredReviews") or []):
        rid = raw.get("contentUUID")
        text = _text(raw.get("reviewText"))
        if not text or (rid and rid in seen):
            continue
        seen.add(rid)
        created = str(raw.get("createdAt") or "")[:10] or None
        out.append(
            Review(
                id=rid,
                text=text,
                author=_text(raw.get("eaterName")),
                date=created,
                time_ago=_text(raw.get("timeSinceReview")),
                featured=rid in featured,
            )
        )
    return out


def _liked(raw: dict[str, Any]) -> tuple[int | None, int | None]:
    meta = (raw.get("catalogItemAnalyticsData") or {}).get("endorsementMetadata") or {}
    if meta.get("rating") is None:
        return None, None
    return parse_count(meta.get("rating")), parse_count(meta.get("numRatings"))


class _MenuBuilder:
    """Collects menu items once each, in menu order, from every section they appear in."""

    def __init__(self, store: dict[str, Any], ref: StoreRef, currency: str | None):
        self.ref = ref
        self.store_uuid = store.get("uuid")
        self.store_name = _text(store.get("title"))
        self.currency = currency
        self.divisor = price_divisor(_catalog_items(store))
        self.menu_titles = {
            m.get("uuid"): _text(m.get("title")) for m in store.get("sections") or []
        }
        self.items: dict[str, MenuItem] = {}
        self.sections: dict[str, list[str]] = {}

    def _new(self, raw: dict[str, Any]) -> MenuItem:
        label = _text(raw.get("priceTagline"))
        liked, count = _liked(raw)
        return MenuItem(
            uuid=raw["uuid"],
            title=_text(raw.get("title")) or "",
            price=_price(raw.get("price"), self.divisor),
            currency=self.currency,
            price_text=label.split(BULLET)[0].strip() if label else None,
            calories=_calories(label),
            description=_text(raw.get("itemDescription")),
            sold_out=bool(raw.get("isSoldOut")),
            available=raw.get("isAvailable") is not False,
            has_options=bool(raw.get("hasCustomizations")),
            liked_percent=liked,
            rating_count=count,
            image_url=raw.get("imageUrl") or None,
            store_uuid=self.store_uuid,
            store_name=self.store_name,
        )

    def add(self, raw: dict[str, Any], section: str | None, menu_uuid: str, featured: bool):
        uid = raw.get("uuid")
        if not uid or not _text(raw.get("title")):
            return
        item = self.items.get(uid)
        if item is None:
            item = self.items[uid] = self._new(raw)
        menu = self.menu_titles.get(raw.get("sectionUuid") or menu_uuid)
        if menu and menu not in item.menus:
            item.menus.append(menu)
        if featured:
            item.featured = True
            if item.section is not None:
                return
        elif item.section is not None and item.section_uuid:
            return
        item.section = section
        item.menu_uuid = raw.get("sectionUuid") or menu_uuid
        item.section_uuid = raw.get("subsectionUuid")
        if item.menu_uuid and item.section_uuid:
            item.url = self.ref.item_url(item.menu_uuid, item.section_uuid, uid)

    def build(self, store: dict[str, Any]) -> list[MenuItem]:
        featured: list[tuple[dict[str, Any], str | None, str]] = []
        for menu_uuid, sections in (store.get("catalogSectionsMap") or {}).items():
            vertical = any(s.get("type") == "VERTICAL_GRID" for s in sections or [])
            for section in sections or []:
                payload = (section.get("payload") or {}).get("standardItemsPayload") or {}
                title = _text(payload.get("title"))
                raws = payload.get("catalogItems") or []
                if vertical and section.get("type") == "HORIZONTAL_GRID":
                    featured += [(raw, title, menu_uuid) for raw in raws]
                    continue
                if raws and title:
                    self.sections.setdefault(menu_uuid, []).append(title)
                for raw in raws:
                    self.add(raw, title, menu_uuid, False)
        extra = store.get("featuredItemsSections") or {}
        for menu_uuid, value in extra.items():
            for section in value if isinstance(value, list) else [value]:
                payload = ((section or {}).get("payload") or {}).get("standardItemsPayload") or {}
                title = _text(payload.get("title"))
                featured += [(raw, title, menu_uuid) for raw in payload.get("catalogItems") or []]
        for raw, title, menu_uuid in featured:
            self.add(raw, title, menu_uuid, True)
        return list(self.items.values())


def parse_store(html: str, ref: StoreRef | None = None) -> Store:
    """A :class:`Store` from a store page (or an item page, which embeds its store)."""
    s = _store_data(html)
    uid = str(s["uuid"]).lower()
    slug = s.get("slug") or (ref.slug if ref else "store")
    country = ref.country if ref else _store_country(s)
    store_ref = StoreRef(short_id(uid), slug, country)
    currency = s.get("currencyCode") or None
    builder = _MenuBuilder(s, store_ref, currency)
    items = builder.build(s)
    menus = [
        Menu(
            uuid=m.get("uuid"),
            title=_text(m.get("title")),
            hours_text=_text(m.get("subtitle")),
            sections=builder.sections.get(m.get("uuid"), []),
        )
        for m in s.get("sections") or []
        if m.get("uuid")
    ]
    location = s.get("location") or {}
    geo = location.get("geo") or {}
    rating = s.get("rating") or {}
    stats = (s.get("storeInfoMetadata") or {}).get("rawRatingStats") or {}
    count_text = _text(stats.get("ratingCount")) or _text(rating.get("reviewCount"))
    score = stats.get("storeRatingScore")
    chain = s.get("parentChain") or {}
    images = [i for i in s.get("heroImageUrls") or [] if isinstance(i, dict) and i.get("url")]
    image = max(images, key=lambda i: i.get("width") or 0)["url"] if images else None
    cuisines = s.get("cuisineList") or [
        c for c in s.get("categories") or [] if c != s.get("priceBucket")
    ]
    paging = s.get("catalogSectionPagingInfo") or {}
    return Store(
        uuid=uid,
        name=_text(s.get("title")) or "",
        url=store_ref.url,
        short_id=store_ref.short_id,
        slug=slug,
        country=_text(location.get("country")),
        address=_text(location.get("address")),
        street=_text(location.get("streetAddress")),
        city=_text(location.get("city")),
        region=_text(location.get("region")),
        postal_code=_text(location.get("postalCode")),
        latitude=_coord(location.get("latitude")),
        longitude=_coord(location.get("longitude")),
        city_slug=geo.get("city") or s.get("citySlug") or None,
        neighborhood=geo.get("neighborhood") or None,
        phone=s.get("phoneNumber") or None,
        currency=currency,
        rating=rating.get("ratingValue"),
        rating_score=round(score, 3) if isinstance(score, (int, float)) else None,
        rating_count=parse_count(count_text),
        rating_count_text=count_text,
        price_level=price_level(s.get("priceBucket")),
        cuisines=_unique(cuisines),
        tags=_unique(s.get("tags") or []),
        chain=_text(chain.get("name")),
        chain_uuid=chain.get("uuid") or None,
        is_open=s.get("isOpen"),
        is_orderable=s.get("isOrderable"),
        dining_modes=[
            m["mode"]
            for m in s.get("supportedDiningModes") or []
            if m.get("mode") and m.get("isAvailable")
        ],
        promotion=_text(s.get("promotion")),
        image_url=image,
        hours=_hours(s),
        menus=menus,
        items=items,
        menu_complete="offset" not in paging,
        reviews=_reviews(s),
    )


# -- item pages ------------------------------------------------------------------------


def _groups(raws: Any, divisor: int, depth: int = 0) -> list[OptionGroup]:
    groups = []
    for raw in raws or []:
        options = [
            Option(
                uuid=opt.get("uuid"),
                title=_text(opt.get("title")) or "",
                price=_price(opt.get("price"), divisor),
                default_quantity=int(opt.get("defaultQuantity") or 0),
                max_quantity=opt.get("maxPermitted"),
                sold_out=bool(opt.get("isSoldOut")),
                groups=_groups(opt.get("childCustomizationList"), divisor, depth + 1)
                if depth < 6
                else [],
            )
            for opt in raw.get("options") or []
        ]
        groups.append(
            OptionGroup(
                uuid=raw.get("uuid"),
                title=_text(raw.get("title")) or "",
                min=int(raw.get("minPermitted") or 0),
                max=raw.get("maxPermitted"),
                options=options,
            )
        )
    return groups


def _pricing_label(item: dict[str, Any]) -> str | None:
    for block in item.get("productDetailsItems") or []:
        if block.get("type") == "PRICING":
            rich = ((block.get("payload") or {}).get("pricingPayload") or {}).get("pricingRichText")
            return _text((rich or {}).get("accessibilityText"))
    return None


def parse_item(html: str, url: str | None = None) -> ItemDetails:
    """An :class:`ItemDetails` from a menu item page."""
    found = queries(html)
    item = found.get("getMenuItemV1")
    if not isinstance(item, dict) or not item.get("uuid"):
        raise ValueError("no menu item data on the page (not an Uber Eats item page)")
    store = found.get("getStoreV1") if isinstance(found.get("getStoreV1"), dict) else {}
    divisor = price_divisor(
        [{"price": item.get("price"), "priceTagline": _pricing_label(item)}, *_catalog_items(store)]
    )
    liked = count = None
    for tag in item.get("endorsementTags") or []:
        label = _text(tag.get("text")) or ""
        m = re.match(r"\s*(\d+)\s*%\s*\(([\d,.\s]+)\)", label)
        if m:
            liked, count = int(m.group(1)), parse_count(m.group(2))
            break
    images = [i.get("imageUrl") for i in item.get("images") or [] if i.get("imageUrl")]
    if not images and item.get("imageUrl"):
        images = [item["imageUrl"]]
    return ItemDetails(
        uuid=item["uuid"],
        title=_text(item.get("title")) or "",
        url=url or "",
        price=_price(item.get("price"), divisor),
        currency=store.get("currencyCode") or None,
        description=_text(item.get("itemDescription")),
        sold_out=bool(item.get("isSoldOut")),
        liked_percent=liked,
        rating_count=count,
        image_urls=images,
        store_uuid=store.get("uuid") or None,
        store_name=_text(store.get("title")),
        option_groups=_groups(item.get("customizationsList"), divisor),
    )


# -- listings --------------------------------------------------------------------------


def _store_url(prefix: str, slug: str | None, uid: str) -> str:
    return absolute(f"{prefix}/store/{slug or 'store'}/{short_id(uid)}") or ""


def _rating_info(entry: dict[str, Any]) -> dict[str, Any]:
    code = entry.get("trackingCode")
    if not isinstance(code, str) or not code.startswith("{"):
        return {}
    try:
        payload = json.loads(code).get("storePayload") or {}
    except (ValueError, AttributeError):
        return {}
    return payload.get("ratingInfo") or {}


def _dishes(entry: dict[str, Any], store_url: str) -> list[Dish]:
    out = []
    for raw in entry.get("dishes") or []:
        title = _text(raw.get("title"))
        if not title:
            continue
        url = None
        if raw.get("sectionUuid") and raw.get("subsectionUuid") and raw.get("dishUuid"):
            url = f"{store_url}/{raw['sectionUuid']}/{raw['subsectionUuid']}/{raw['dishUuid']}"
        label = _text(raw.get("price"))
        out.append(
            Dish(
                title=title,
                price=parse_amount(label),
                price_text=label,
                uuid=raw.get("dishUuid") or None,
                image_url=raw.get("imageUrl") or None,
                url=url,
            )
        )
    return out


def _listed(element: dict[str, Any], prefix: str) -> list[StoreSummary]:
    stores = element.get("storesMap") or {}
    entries: list[dict[str, Any]] = []
    for feed_item in element.get("feedItems") or []:
        if feed_item.get("type") == "STORES":
            entries += feed_item.get("stores") or []
        elif feed_item.get("type") == "STORE":
            entries.append(feed_item)
    out: list[StoreSummary] = []
    seen: set[str] = set()
    for entry in entries:
        uid = entry.get("uuid")
        info = stores.get(uid) or {}
        name = _text(info.get("title"))
        if not uid or uid in seen or not name:
            continue
        seen.add(uid)
        url = _store_url(prefix, info.get("slug"), uid)
        meta = info.get("meta") or {}
        location = info.get("location") or {}
        rating = _rating_info(entry)
        out.append(
            StoreSummary(
                uuid=uid,
                name=name,
                url=url,
                address=_text(location.get("formattedAddress")),
                cuisines=_unique(meta.get("categories") or []),
                price_level=price_level(meta.get("priceBucket")),
                rating=round(rating["storeRatingScore"], 1)
                if isinstance(rating.get("storeRatingScore"), (int, float))
                else None,
                rating_count_text=_text(rating.get("ratingCount")),
                is_open=info.get("isOpen"),
                is_chain=info.get("isChain"),
                dining_modes=[m for m in info.get("modalities") or [] if isinstance(m, str)],
                promotion=_text(info.get("promotion")),
                latitude=_coord(location.get("latitude")),
                longitude=_coord(location.get("longitude")),
                image_url=info.get("heroImageUrl") or None,
                dishes=_dishes(entry, url),
            )
        )
    return out


def _chain(element: dict[str, Any], markers: dict[str, dict[str, Any]]) -> list[StoreSummary]:
    out = []
    for link in element.get("links") or []:
        href = link.get("href")
        name = _text(link.get("text"))
        if not href or not name:
            continue
        m = re.search(r"/store/[^/]+/([A-Za-z0-9_-]{22})", href)
        parts = [p.strip() for p in (_text(link.get("label")) or "").split(BULLET) if p.strip()]
        bucket = parts[0] if parts and not re.search(r"[\w]", parts[0]) else None
        address = BULLET.join(parts[1:] if bucket else parts).strip() or None
        marker = markers.get(href) or {}
        out.append(
            StoreSummary(
                uuid=StoreRef(m.group(1)).uuid if m else None,
                name=name,
                url=absolute(href),
                address=address,
                price_level=price_level(bucket),
                is_chain=True,
                latitude=_coord(marker.get("latitude")),
                longitude=_coord(marker.get("longitude")),
            )
        )
    return out


def parse_listing(html: str, url: str | None = None) -> Listing:
    """A :class:`Listing` from a city, category, dish, chain, neighborhood or region page."""
    path, elements = seo_feed(html)
    country, kind, _ = parse_listing_url(path)
    prefix = country_prefix(country)
    title = next((_text(e.get("title")) for e in elements if e.get("type") == "metadata"), None)
    markers = {}
    for element in elements:
        if element.get("type") == "map":
            markers = {m.get("href"): m for m in element.get("markers") or [] if m.get("href")}
    stores: list[StoreSummary] = []
    for element in elements:
        if "storesMap" in element:
            stores += _listed(element, prefix)
        elif element.get("id") == "brandCityStores":
            stores += _chain(element, markers)
    return Listing(
        url=url or absolute(path) or "",
        kind=kind,
        title=title,
        country=country or "us",
        stores=stores,
    )


# -- directory links -------------------------------------------------------------------


def parse_links(html: str) -> list[Link]:
    """The directory of a city page: categories, dishes, nearby cities, areas, regions, chains."""
    nav = queries(html).get("getNavigationLinksV1")
    if not isinstance(nav, dict):
        raise ValueError("no directory links on the page")
    out: list[Link] = []
    seen: set[str] = set()
    for group in nav.get("navigationLinks") or []:
        heading = _text(group.get("title"))
        for link in group.get("subNav") or []:
            href = link.get("href") or ""
            m = _LINK_PATH.match(href)
            title = _text(link.get("text"))
            if not m or not title or href in seen:
                continue
            seen.add(href)
            kind, rest = m.groups()
            out.append(
                Link(
                    kind=kind,
                    slug=rest.rsplit("/", 1)[-1],
                    title=title,
                    url=absolute(href) or href,
                    group=heading,
                )
            )
    return out

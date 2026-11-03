"""Typed records returned by the scraper.

Every record is a dataclass with ``to_dict()`` (nested, JSON-ready) and
``to_row()`` (flat, CSV-ready). Prices are in the currency's main unit
(``12.5`` = $12.50) and missing values are ``None`` rather than empty strings.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


class _Record:
    def to_dict(self) -> dict[str, Any]:
        return asdict(self)  # type: ignore[call-overload]

    def to_row(self) -> dict[str, Any]:
        """A flat dict for CSV: lists are joined with ``; ``, nested records dropped."""
        row: dict[str, Any] = {}
        for key, value in self.to_dict().items():
            if isinstance(value, list):
                if all(not isinstance(v, (dict, list)) for v in value):
                    row[key] = "; ".join(str(v) for v in value)
            elif isinstance(value, dict):
                if all(not isinstance(v, (dict, list)) for v in value.values()):
                    row[key] = "; ".join(f"{k}={v}" for k, v in value.items())
            else:
                row[key] = value
        return row


def _money(value: float | None, currency: str | None = None) -> str:
    if value is None:
        return ""
    text = f"{value:,.2f}" if value != int(value) or value < 1000 else f"{value:,.0f}"
    return f"{text} {currency}" if currency else text


def _level(level: int | None) -> str:
    """A price level for terminal tables (``3/4``), the same in any currency."""
    return f"{level}/4" if level else ""


# -- store pages -----------------------------------------------------------------------


@dataclass
class MenuItem(_Record):
    """One item on a store's menu.

    ``section`` is the menu section the item is listed under and ``menus`` every
    menu it appears on (stores can have a breakfast and a lunch menu that share
    items). ``featured`` marks items the store also shows in its "Featured items"
    carousel. ``liked_percent`` and ``rating_count`` are the thumbs-up share and
    number of ratings the site shows next to popular items. ``url`` opens the item
    (and is what :meth:`UberEatsScraper.item` takes to read its options).
    """

    uuid: str
    title: str
    price: float | None = None
    currency: str | None = None
    price_text: str | None = None
    calories: str | None = None
    description: str | None = None
    section: str | None = None
    menus: list[str] = field(default_factory=list)
    featured: bool = False
    sold_out: bool = False
    available: bool = True
    has_options: bool = False
    liked_percent: int | None = None
    rating_count: int | None = None
    image_url: str | None = None
    url: str | None = None
    store_uuid: str | None = None
    store_name: str | None = None
    menu_uuid: str | None = None
    section_uuid: str | None = None

    TABLE_HEADER = ("section", "item", "price", "liked", "flags")

    def table_row(self) -> tuple[str, ...]:
        liked = f"{self.liked_percent}% ({self.rating_count})" if self.liked_percent else ""
        flags = ", ".join(
            name
            for name, on in (
                ("sold out", self.sold_out),
                ("options", self.has_options),
                ("featured", self.featured),
            )
            if on
        )
        return (self.section or "", self.title, _money(self.price, self.currency), liked, flags)


@dataclass
class Menu(_Record):
    """A menu of the store (e.g. "Breakfast", "Lunch & Dinner") and its sections in order."""

    uuid: str
    title: str | None = None
    hours_text: str | None = None
    sections: list[str] = field(default_factory=list)


@dataclass
class OpeningHours(_Record):
    """Opening hours for a range of days (``close`` before ``open`` means after midnight)."""

    days: str
    open: str
    close: str
    menu: str | None = None


@dataclass
class Review(_Record):
    """A customer review as shown on the store page (Uber Eats shows first name + initial)."""

    id: str | None
    text: str
    author: str | None = None
    date: str | None = None
    time_ago: str | None = None
    featured: bool = False


@dataclass
class Store(_Record):
    """A store page: details, opening hours, menus with every item, and reviews.

    ``rating`` is the rounded star rating on the page and ``rating_score`` the
    unrounded value behind it. ``rating_count`` is the lower bound of the count the
    site shows (``"2,000+"`` becomes 2000; the text is in ``rating_count_text``).
    ``price_level`` is the site's price range from 1 (``$``) to 4 (``$$$$``); it is a
    number because the symbol the site draws follows the visitor's locale.
    ``menu_complete`` is ``False`` for grocery and convenience stores, whose
    catalog the site loads shelf by shelf: only the first shelves are included.
    Delivery fees and times are not included: they depend on the delivery address.
    """

    uuid: str
    name: str
    url: str
    short_id: str | None = None
    slug: str | None = None
    country: str | None = None
    address: str | None = None
    street: str | None = None
    city: str | None = None
    region: str | None = None
    postal_code: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    city_slug: str | None = None
    neighborhood: str | None = None
    phone: str | None = None
    currency: str | None = None
    rating: float | None = None
    rating_score: float | None = None
    rating_count: int | None = None
    rating_count_text: str | None = None
    price_level: int | None = None
    cuisines: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    chain: str | None = None
    chain_uuid: str | None = None
    is_open: bool | None = None
    is_orderable: bool | None = None
    dining_modes: list[str] = field(default_factory=list)
    promotion: str | None = None
    image_url: str | None = None
    hours: list[OpeningHours] = field(default_factory=list)
    menus: list[Menu] = field(default_factory=list)
    items: list[MenuItem] = field(default_factory=list)
    menu_complete: bool = True
    reviews: list[Review] = field(default_factory=list)

    TABLE_HEADER = ("store", "rating", "price", "items", "address")

    @property
    def item_count(self) -> int:
        return len(self.items)

    def table_row(self) -> tuple[str, ...]:
        rating = f"{self.rating} ({self.rating_count_text})" if self.rating else ""
        items = str(self.item_count) + ("" if self.menu_complete else "+")
        return (self.name, rating, _level(self.price_level), items, self.address or "")

    def to_row(self) -> dict[str, Any]:
        row = super().to_row()
        row["item_count"] = self.item_count
        row["hours"] = "; ".join(
            f"{h.days}{' ' + h.menu if h.menu else ''} {h.open}-{h.close}" for h in self.hours
        )
        return row

    def csv_rows(self) -> list[dict[str, Any]]:
        """One row per menu item; a store without items is one row of store details."""
        if not self.items:
            return [self.to_row()]
        return [item.to_row() for item in self.items]


# -- item pages ------------------------------------------------------------------------


@dataclass
class Option(_Record):
    """One choice in an option group (a size, a topping, a side). ``price`` is the extra cost."""

    uuid: str
    title: str
    price: float | None = None
    default_quantity: int = 0
    max_quantity: int | None = None
    sold_out: bool = False
    groups: list[OptionGroup] = field(default_factory=list)


@dataclass
class OptionGroup(_Record):
    """A customization step such as "Choose a size": pick between ``min`` and ``max`` options."""

    uuid: str
    title: str
    min: int = 0
    max: int | None = None
    options: list[Option] = field(default_factory=list)

    @property
    def required(self) -> bool:
        return self.min > 0


@dataclass
class ItemDetails(_Record):
    """A menu item page with all its option groups (nested groups are inside each option)."""

    uuid: str
    title: str
    url: str
    price: float | None = None
    currency: str | None = None
    description: str | None = None
    sold_out: bool = False
    liked_percent: int | None = None
    rating_count: int | None = None
    image_urls: list[str] = field(default_factory=list)
    store_uuid: str | None = None
    store_name: str | None = None
    option_groups: list[OptionGroup] = field(default_factory=list)

    TABLE_HEADER = ("item", "group", "option", "extra")

    def _flat(self) -> list[tuple[int, OptionGroup, Option]]:
        out: list[tuple[int, OptionGroup, Option]] = []

        def walk(groups: list[OptionGroup], depth: int) -> None:
            for group in groups:
                for option in group.options:
                    out.append((depth, group, option))
                    walk(option.groups, depth + 1)

        walk(self.option_groups, 0)
        return out

    def table_rows(self) -> list[tuple[str, ...]]:
        head = f"{self.title} ({_money(self.price, self.currency)})"
        rows = [(head, "", "", "")]
        previous = None
        for depth, group, option in self._flat():
            label = ""
            if group is not previous:
                need = f" (pick {group.min}-{group.max})" if group.max is not None else ""
                label = "  " * depth + group.title + need
                previous = group
            extra = f"+{_money(option.price)}" if option.price else ""
            rows.append(("", label, "  " * depth + option.title, extra))
        return rows

    def csv_rows(self) -> list[dict[str, Any]]:
        """One row per option (nested options carry their depth), or one row without options."""
        base = {
            "store_name": self.store_name,
            "item_uuid": self.uuid,
            "item": self.title,
            "item_price": self.price,
            "currency": self.currency,
        }
        rows = [
            {
                **base,
                "depth": depth,
                "group": group.title,
                "group_min": group.min,
                "group_max": group.max,
                "option": option.title,
                "option_price": option.price,
                "option_uuid": option.uuid,
                "sold_out": option.sold_out,
            }
            for depth, group, option in self._flat()
        ]
        return rows or [base]


# -- listings --------------------------------------------------------------------------


@dataclass
class Dish(_Record):
    """A dish matched on a dish page (e.g. every store's tacos), with the store's price."""

    title: str
    price: float | None = None
    price_text: str | None = None
    uuid: str | None = None
    image_url: str | None = None
    url: str | None = None


@dataclass
class StoreSummary(_Record):
    """A store as listed on a city, category, dish or chain page.

    ``rating`` and ``rating_count_text`` are only on dish pages, ``latitude`` and
    ``longitude`` only on dish and chain pages; ``price_level`` runs from 1 to 4
    as on :class:`Store`. Open the store with
    :meth:`UberEatsScraper.store` for everything. ``found_in`` lists the pages a
    sweep found the store on.
    """

    uuid: str | None
    name: str
    url: str | None = None
    address: str | None = None
    cuisines: list[str] = field(default_factory=list)
    price_level: int | None = None
    rating: float | None = None
    rating_count_text: str | None = None
    is_open: bool | None = None
    is_chain: bool | None = None
    dining_modes: list[str] = field(default_factory=list)
    promotion: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    image_url: str | None = None
    dishes: list[Dish] = field(default_factory=list)
    found_in: list[str] = field(default_factory=list)

    TABLE_HEADER = ("store", "price", "cuisines", "address")

    def table_rows(self) -> list[tuple[str, ...]]:
        cuisines = ", ".join(self.cuisines[:3])
        rows = [(self.name, _level(self.price_level), cuisines, self.address or "")]
        for dish in self.dishes:
            rows.append(("  " + dish.title, dish.price_text or "", "", ""))
        return rows

    def csv_rows(self) -> list[dict[str, Any]]:
        """One row per matched dish on dish pages, else one row per store."""
        row = self.to_row()
        if not self.dishes:
            return [row]
        return [
            {
                **row,
                "dish": d.title,
                "dish_price": d.price,
                "dish_price_text": d.price_text,
                "dish_uuid": d.uuid,
                "dish_url": d.url,
            }
            for d in self.dishes
        ]


@dataclass
class Listing(_Record):
    """A city, category, dish or chain page: its title and the stores it lists."""

    url: str
    kind: str
    title: str | None = None
    country: str | None = None
    stores: list[StoreSummary] = field(default_factory=list)


@dataclass
class Link(_Record):
    """A link from a city page's directory: a category, dish, city, area, region or chain.

    ``kind`` comes from the URL (``category``, ``dish``, ``city``, ``neighborhood``,
    ``region``, ``brand-city``); ``group`` is the heading it is listed under.
    """

    kind: str
    slug: str
    title: str
    url: str
    group: str | None = None

    TABLE_HEADER = ("kind", "slug", "title")

    def table_row(self) -> tuple[str, ...]:
        return (self.kind, self.slug, self.title)


# -- monitoring ------------------------------------------------------------------------


@dataclass
class MenuChange(_Record):
    """A menu change since the last run.

    ``change`` is one of ``new``, ``removed``, ``price_up``, ``price_down``,
    ``sold_out`` or ``back``.
    """

    change: str
    store_name: str
    title: str
    item_uuid: str
    store_uuid: str | None = None
    section: str | None = None
    old_price: float | None = None
    new_price: float | None = None
    currency: str | None = None

    TABLE_HEADER = ("change", "store", "item", "old", "new")

    def table_row(self) -> tuple[str, ...]:
        return (
            self.change,
            self.store_name,
            self.title,
            _money(self.old_price),
            _money(self.new_price),
        )

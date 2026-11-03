"""Uber Eats URLs: country sites, store and item ids, and listing pages.

Uber Eats serves every country from ``www.ubereats.com``; only the path prefix
changes (``/gb/...`` for the UK, ``/fr/...`` for France, none for the US). A
store URL is ``/store/<slug>/<short id>`` where the short id is the store UUID
as unpadded URL-safe base64, and Uber Eats accepts any slug with a valid id.
"""

from __future__ import annotations

import base64
import re
import uuid as _uuid
from dataclasses import dataclass
from urllib.parse import unquote, urlsplit

from .errors import InputError

BASE_URL = "https://www.ubereats.com"

#: Listing page types and the path they live under. ``city`` and ``neighborhood``
#: pages need one slug, the others a city slug plus a category, dish or chain slug.
LISTING_KINDS = ("city", "category", "dish", "brand-city", "neighborhood")

_COUNTRY = re.compile(r"[a-z]{2}(?:-[a-z]{2})?")
_SLUG = re.compile(r"[a-z0-9][a-z0-9-]*")
_UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", re.I)
_SHORT = re.compile(r"[A-Za-z0-9_-]{22}")
_STORE_PATH = re.compile(
    r"^(?:/(?P<country>[a-z]{2}(?:-[a-z]{2})?))?/store/(?P<slug>[^/]+)/(?P<short>[A-Za-z0-9_-]{22})"
    r"(?:/(?P<menu>[0-9a-f-]{36})/(?P<section>[0-9a-f-]{36})/(?P<item>[0-9a-f-]{36}))?/?$",
    re.I,
)
_LISTING_PATH = re.compile(
    r"^(?:/(?P<country>[a-z]{2}(?:-[a-z]{2})?))?/(?P<kind>city|category|dish|brand-city|"
    r"neighborhood|region|near-me|brand)/(?P<rest>[^?#]+?)/?$"
)


def country_prefix(country: str | None) -> str:
    """The path prefix of an Uber Eats country site: ``""`` for the US, ``"/gb"`` for the UK."""
    code = (country or "").strip().lower().strip("/")
    if code in ("", "us"):
        return ""
    if not _COUNTRY.fullmatch(code):
        raise InputError(
            f"country must be an Uber Eats country code such as gb, fr, ca or au, got {country!r}"
        )
    return "/" + code


def short_id(store_uuid: str) -> str:
    """The 22-character id Uber Eats uses in store URLs for a store UUID."""
    try:
        raw = _uuid.UUID(store_uuid).bytes
    except ValueError:
        raise InputError(f"not a store UUID: {store_uuid!r}") from None
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def uuid_from_short_id(value: str) -> str:
    """The store UUID behind a 22-character store URL id."""
    if not _SHORT.fullmatch(value or ""):
        raise InputError(f"not a store id: {value!r}")
    return str(_uuid.UUID(bytes=base64.urlsafe_b64decode(value + "==")))


def check_slug(value: str, what: str = "slug") -> str:
    slug = (value or "").strip().strip("/").lower()
    if not _SLUG.fullmatch(slug):
        raise InputError(
            f"{what} must be an Uber Eats URL slug such as new-york-city or pizza, got {value!r}"
            " (run the links command to list valid slugs)"
        )
    return slug


@dataclass(frozen=True)
class StoreRef:
    """A store: its URL id, a slug (any slug works) and the country site."""

    short_id: str
    slug: str = "store"
    country: str = ""

    @property
    def uuid(self) -> str:
        return uuid_from_short_id(self.short_id)

    @property
    def url(self) -> str:
        return f"{BASE_URL}{country_prefix(self.country)}/store/{self.slug}/{self.short_id}"

    def item_url(self, menu_uuid: str, section_uuid: str, item_uuid: str) -> str:
        """The page of one menu item (the same URL the site opens for it)."""
        return f"{self.url}/{menu_uuid}/{section_uuid}/{item_uuid}"


@dataclass(frozen=True)
class ItemRef:
    store: StoreRef
    menu_uuid: str
    section_uuid: str
    item_uuid: str

    @property
    def url(self) -> str:
        return self.store.item_url(self.menu_uuid, self.section_uuid, self.item_uuid)


def _path(value: str) -> str | None:
    text = value.strip()
    if text.lower().startswith(("http://", "https://")):
        parts = urlsplit(text)
        if not parts.netloc.lower().endswith("ubereats.com"):
            raise InputError(f"not an Uber Eats URL: {value!r}")
        return parts.path
    if text.startswith("/"):
        return urlsplit(text).path
    return None


def parse_store_ref(ref: str, country: str | None = None) -> StoreRef:
    """A :class:`StoreRef` from a store URL, a store UUID, a short id or ``slug/short-id``.

    ``country`` is used for UUIDs and short ids; a URL brings its own country.
    """
    if isinstance(ref, StoreRef):
        return ref
    text = (ref or "").strip()
    path = _path(text)
    if path is not None:
        m = _STORE_PATH.match(path)
        if not m:
            raise InputError(f"not an Uber Eats store URL: {ref!r}")
        return StoreRef(m["short"], m["slug"], (m["country"] or "").lower())
    code = country_prefix(country).lstrip("/")
    if _UUID.fullmatch(text):
        return StoreRef(short_id(text), country=code)
    if _SHORT.fullmatch(text):
        return StoreRef(text, country=code)
    if "/" in text:
        slug, _, short = text.rpartition("/")
        if _SHORT.fullmatch(short) and slug:
            return StoreRef(short, slug.strip("/"), code)
    raise InputError(
        f"expected an Uber Eats store URL, a store UUID or a 22-character store id, got {ref!r}"
    )


def parse_item_ref(url: str) -> ItemRef:
    """An :class:`ItemRef` from a menu item URL (``/store/<slug>/<id>/<menu>/<section>/<item>``)."""
    path = _path(url or "")
    m = _STORE_PATH.match(path or "")
    if not m or not m["item"]:
        raise InputError(f"not an Uber Eats menu item URL: {url!r}")
    store = StoreRef(m["short"], m["slug"], (m["country"] or "").lower())
    return ItemRef(store, m["menu"].lower(), m["section"].lower(), m["item"].lower())


def listing_url(kind: str, city: str, slug: str | None = None, country: str | None = None) -> str:
    """The URL of a city, category, dish, chain (``brand-city``) or neighborhood page."""
    if kind not in LISTING_KINDS:
        raise InputError(f"unknown listing kind {kind!r}; choose from {', '.join(LISTING_KINDS)}")
    prefix = country_prefix(country)
    place = check_slug(city, "neighborhood" if kind == "neighborhood" else "city")
    if kind in ("city", "neighborhood"):
        return f"{BASE_URL}{prefix}/{kind}/{place}"
    if not slug:
        raise InputError(f"a {kind} page needs a {kind.replace('brand-city', 'chain')} slug")
    return f"{BASE_URL}{prefix}/{kind}/{place}/{check_slug(slug)}"


def parse_listing_url(url: str) -> tuple[str, str, str]:
    """``(country, kind, rest)`` of a listing URL, e.g. ``("gb", "city", "london-eng")``."""
    path = _path(url or "")
    m = _LISTING_PATH.match(unquote(path or ""))
    if not m:
        raise InputError(f"not an Uber Eats city, category, dish or chain URL: {url!r}")
    return (m["country"] or "", m["kind"], m["rest"])


def absolute(href: str | None) -> str | None:
    """An absolute ubereats.com URL for a site-relative link."""
    if not href:
        return None
    if href.startswith("//"):
        return "https:" + href
    if href.startswith("/"):
        return BASE_URL + href
    return href

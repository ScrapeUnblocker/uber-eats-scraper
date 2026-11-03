"""Shared fixtures: a fake SDK client and small Uber Eats pages built from real page shapes.

The pages are generated rather than saved from the site: each one is the
``__REACT_QUERY_STATE__`` / ``__REDUX_STATE__`` JSON a real page embeds, trimmed to
the fields the scraper reads and escaped the way Uber Eats escapes it.
"""

from __future__ import annotations

import json
from typing import Any

import pytest

from uber_eats_scraper import UberEatsScraper, short_id
from uber_eats_scraper.state import escape

STORE_UUID = "4dae4b99-1f6e-4287-9800-97320a739b93"
MENU_UUID = "ffbc226f-4881-5e79-97bc-d73f96b6683d"
LUNCH_UUID = "c2e4fae2-0000-4000-8000-000000000002"
PIES_UUID = "383dce6c-7f8e-5f5a-8289-c52bb5046c81"
SLICES_UUID = "ecb2dea5-8597-5781-a59a-8b9caecb58a3"
FEATURED_UUID = "0379a62a-1156-4ddb-a09a-7e1dc45d5dfb"


def item_uuid(n: int) -> str:
    return f"00000000-0000-4000-8000-{n:012d}"


ITEM_URL_PARTS = (MENU_UUID, PIES_UUID, item_uuid(2))


# Exceptions named like the SDK's: the scraper matches them by class name, so the
# tests do not depend on the SDK's constructor signatures.
class BlockedError(Exception):
    pass


class ScrapeTimeoutError(Exception):
    pass


class TargetNotFoundError(Exception):
    pass


class AuthenticationError(Exception):
    pass


def page(queries: dict[str, Any] | None = None, redux: dict[str, Any] | None = None) -> str:
    """An HTML page carrying the given React Query answers and Redux state."""
    state = {
        "mutations": [],
        "queries": [
            {"queryKey": [name, {}, None], "state": {"data": data, "status": "success"}}
            for name, data in (queries or {}).items()
        ],
    }
    parts = [
        "<!DOCTYPE html><html><head><title>Uber Eats</title></head><body>",
        '<script id="__REACT_QUERY_STATE__" type="application/json">',
        escape(json.dumps(state)),
        "</script>",
    ]
    if redux is not None:
        parts += [
            '<script id="__REDUX_STATE__" type="application/json">',
            escape(json.dumps(redux)),
            "</script>",
        ]
    return "\n".join(parts + ["</body></html>"])


def catalog_item(
    n: int,
    title: str,
    cents: int | None,
    label: str | None = None,
    *,
    menu: str = MENU_UUID,
    section: str = PIES_UUID,
    **extra: Any,
) -> dict[str, Any]:
    raw: dict[str, Any] = {
        "uuid": item_uuid(n),
        "title": title,
        "price": cents,
        "sectionUuid": menu,
        "subsectionUuid": section,
        "isSoldOut": False,
        "isAvailable": True,
        "hasCustomizations": False,
        "catalogItemAnalyticsData": {"catalogSectionItemPosition": 0},
    }
    if label is not None:
        raw["priceTagline"] = {"text": label, "accessibilityText": label}
    raw.update(extra)
    return raw


def section(kind: str, uuid: str, title: str | None, items: list[dict[str, Any]]):
    return {
        "type": kind,
        "catalogSectionUUID": uuid,
        "payload": {
            "type": "standardItemsPayload",
            "standardItemsPayload": {"title": {"text": title}, "catalogItems": items},
        },
    }


def store_data(**overrides: Any) -> dict[str, Any]:
    """A trimmed ``getStoreV1`` answer for a pizzeria with two menus and a featured carousel."""
    cheese = catalog_item(
        1,
        "Cheese Pizza",
        3099,
        "$30.99",
        itemDescription="Classic melted cheese on a crispy crust.",
        imageUrl="https://tb-static.uber.com/cheese.jpeg",
        catalogItemAnalyticsData={
            "catalogSectionItemPosition": 0,
            "endorsementMetadata": {
                "endorsementType": "ratings",
                "rating": "79%",
                "numRatings": 295,
            },
        },
    )
    white = catalog_item(2, "White Pizza", 3600, "$36.00 • 2,400 Cal.", hasCustomizations=True)
    slice_ = catalog_item(3, "Cheese Slice", 450, "$4.50", section=SLICES_UUID, isSoldOut=True)
    lunch_slice = dict(slice_, sectionUuid=LUNCH_UUID)
    data: dict[str, Any] = {
        "uuid": STORE_UUID,
        "title": "Bravo Kosher Pizza - Garment District",
        "slug": "bravo-kosher-pizza-garment-district",
        "citySlug": "new-york",
        "currencyCode": "USD",
        "location": {
            "address": "378 5th Avenue, New York, NY 10018",
            "streetAddress": "378 5th Avenue",
            "city": "New York",
            "country": "US",
            "postalCode": "10018",
            "region": "NY",
            "latitude": 40.7493896,
            "longitude": -73.9841371,
            "geo": {
                "city": "new-york-city",
                "neighborhood": "midtown-west-manhattan-new-york-city",
            },
        },
        "rating": {"ratingValue": 4.6, "reviewCount": "2000+"},
        "storeInfoMetadata": {
            "rawRatingStats": {"storeRatingScore": 4.588991923422068, "ratingCount": "2,000+"}
        },
        "phoneNumber": "+12125550100",
        "priceBucket": "$",
        "categories": ["$", "Pizza", "Kosher"],
        "cuisineList": ["Pizza", "Kosher", "Pizza"],
        "tags": ["Tasty food", "Fresh"],
        "parentChain": {"uuid": "98d62a2b-6f55-490f-bdea-7b34672f420e", "name": "bravo pizza nyc"},
        "isOpen": True,
        "isOrderable": True,
        "supportedDiningModes": [
            {"mode": "DELIVERY", "isAvailable": True},
            {"mode": "PICKUP", "isAvailable": True},
            {"mode": "DINE_IN", "isAvailable": False},
        ],
        "promotion": {"text": " $6 off $20+", "promotionUuid": "x"},
        "heroImageUrls": [
            {"url": "https://tb-static.uber.com/small.jpeg", "width": 240},
            {"url": "https://tb-static.uber.com/large.jpeg", "width": 2880},
        ],
        "hours": [
            {
                "dayRange": "Monday - Friday",
                "sectionHours": [{"startTime": 600, "endTime": 1290, "sectionTitle": "Menu"}],
            },
            {
                "dayRange": "Saturday",
                "sectionHours": [{"startTime": 1365, "endTime": 285, "sectionTitle": ""}],
            },
        ],
        "sections": [
            {
                "uuid": MENU_UUID,
                "title": "Delivery & Pickup Menu",
                "subtitle": "10:00 AM - 9:30 PM",
            },
            {"uuid": LUNCH_UUID, "title": "Lunch Menu", "subtitle": "11:00 AM - 3:00 PM"},
        ],
        "catalogSectionsMap": {
            MENU_UUID: [
                section("HORIZONTAL_GRID", FEATURED_UUID, "Featured items", [white]),
                section("VERTICAL_GRID", PIES_UUID, "Pizza Pies", [cheese, white]),
                section("VERTICAL_GRID", SLICES_UUID, "Pizza by the Slice", [slice_]),
            ],
            LUNCH_UUID: [
                section("VERTICAL_GRID", SLICES_UUID, "Pizza by the Slice", [lunch_slice])
            ],
        },
        "featuredItemsSections": {
            MENU_UUID: section("HORIZONTAL_GRID", FEATURED_UUID, "Featured items", [cheese])
        },
        "catalogSectionPagingInfo": {"isFirstPage": True},
        "storeReviews": [
            {
                "contentUUID": "r1",
                "reviewText": {"text": "Great experience.  On time!"},
                "eaterName": {"text": "Loren D."},
                "createdAt": "2022-01-02T00:00:00Z",
                "timeSinceReview": "5 years ago",
            },
            {"contentUUID": "r2", "reviewText": {"text": ""}, "eaterName": {"text": "Empty"}},
        ],
        "featuredReviews": [
            {
                "contentUUID": "r1",
                "reviewText": {"text": "Great experience.  On time!"},
                "eaterName": {"text": "Loren D."},
                "createdAt": "2022-01-02T00:00:00Z",
            },
            {
                "contentUUID": "r3",
                "reviewText": {"text": "very tasty food"},
                "eaterName": {"text": "A."},
                "createdAt": "2024-07-03T00:00:00Z",
            },
        ],
    }
    data.update(overrides)
    return data


def store_page(**overrides: Any) -> str:
    return page({"getUserV1": {"isLoggedIn": False}, "getStoreV1": store_data(**overrides)})


def item_data(**overrides: Any) -> dict[str, Any]:
    """A trimmed ``getMenuItemV1`` answer with a nested option group."""
    data: dict[str, Any] = {
        "uuid": item_uuid(2),
        "title": "White Pizza",
        "price": 3600,
        "itemDescription": "Fresh ricotta, mozzarella and parmesan.",
        "isSoldOut": False,
        "images": [{"imageUrl": "https://tb-static.uber.com/white.jpeg"}],
        "endorsementTags": [{"text": "74% (123)"}],
        "productDetailsItems": [
            {
                "type": "PRICING",
                "payload": {"pricingPayload": {"pricingRichText": {"accessibilityText": "$36.00"}}},
            }
        ],
        "customizationsList": [
            {
                "uuid": "g-size",
                "title": "Choose a size",
                "minPermitted": 1,
                "maxPermitted": 1,
                "options": [
                    {"uuid": "o-small", "title": "Small", "price": 0, "defaultQuantity": 1},
                    {
                        "uuid": "o-large",
                        "title": "Large",
                        "price": 450,
                        "maxPermitted": 1,
                        "childCustomizationList": [
                            {
                                "uuid": "g-crust",
                                "title": "Crust",
                                "minPermitted": 0,
                                "maxPermitted": 1,
                                "options": [
                                    {"uuid": "o-thin", "title": "Thin", "price": 0},
                                    {"uuid": "o-gf", "title": "Gluten free", "price": 299},
                                ],
                            }
                        ],
                    },
                ],
            },
            {
                "uuid": "g-extra",
                "title": "Extras",
                "minPermitted": 0,
                "maxPermitted": 3,
                "options": [{"uuid": "o-basil", "title": "Basil", "price": 100, "isSoldOut": True}],
            },
        ],
    }
    data.update(overrides)
    return data


def item_page(**overrides: Any) -> str:
    return page({"getStoreV1": store_data(), "getMenuItemV1": item_data(**overrides)})


def listing_store(uid: str, title: str, **extra: Any) -> dict[str, Any]:
    info = {
        "uuid": uid,
        "title": title,
        "slug": title.lower().replace(" ", "-"),
        "heroImageUrl": "https://tb-static.uber.com/hero.jpeg",
        "isOpen": True,
        "isChain": False,
        "modalities": ["PICKUP", "DELIVERY"],
        "meta": {"priceBucket": "$$", "categories": ["Pizza", "Italian", "Pizza"]},
        "location": {"latitude": 0, "longitude": 0, "formattedAddress": "1 Main St, New York, NY"},
        "promotion": None,
    }
    info.update(extra)
    return info


STORE_A = "85a048e1-df72-5c1c-a91f-644166bb7646"
STORE_B = "0c02d00b-e9e2-577b-bebc-50bb331ed42b"
STORE_C = "a2d3b8e8-0162-4ddb-aef1-95ba6f9e149d"


def category_page(path: str = "/category/new-york-city/pizza", uuids=(STORE_A, STORE_B)) -> str:
    names = {STORE_A: "Goop Kitchen", STORE_B: "Upside Pizza", STORE_C: "Taco Bell"}
    stores = {u: listing_store(u, names[u]) for u in uuids}
    stores[uuids[0]]["promotion"] = {"text": " $6 off $20+"}
    elements = [
        {"type": "metadata", "id": "metadata", "title": "THE 10 BEST PIZZA DELIVERY in New York"},
        {
            "type": "stores",
            "id": "categoryPaginatedStores",
            "feedItems": [
                {"type": "STORES", "stores": [{"type": "STORE", "uuid": u} for u in uuids]},
            ],
            "storesMap": stores,
            "totalPages": 5,
        },
    ]
    return page(redux={"seoFeed": {path: {"data": {"elements": elements}}}})


def dish_page() -> str:
    tracking = json.dumps(
        {
            "storePayload": {
                "storeUUID": STORE_C,
                "ratingInfo": {"storeRatingScore": 4.55064382033865, "ratingCount": "7,000+"},
            }
        }
    )
    dish = {
        "title": "Crunchy Taco",
        "price": "$3.65",
        "dishUuid": item_uuid(9),
        "storeUuid": STORE_C,
        "sectionUuid": MENU_UUID,
        "subsectionUuid": PIES_UUID,
        "imageUrl": "https://tb-static.uber.com/taco.jpeg",
    }
    elements = [
        {"type": "metadata", "id": "metadata", "title": ""},
        {
            "type": "stores",
            "id": "dishStores",
            "feedItems": [
                {"type": "ITEM_CAROUSEL", "items": []},
                {"type": "STORE", "uuid": STORE_C, "trackingCode": tracking, "dishes": [dish]},
                {"type": "STORE", "uuid": STORE_C, "trackingCode": "", "dishes": []},
            ],
            "storesMap": {
                STORE_C: listing_store(
                    STORE_C,
                    "Taco Bell",
                    location={
                        "latitude": 40.72,
                        "longitude": -74.0,
                        "formattedAddress": "230 Varick",
                    },
                )
            },
        },
    ]
    return page(redux={"seoFeed": {"/dish/new-york-city/tacos": {"data": {"elements": elements}}}})


def chain_page() -> str:
    href = f"/gb/store/mcdonalds-norfolk-house/{short_id(STORE_A)}"
    elements = [
        {"type": "metadata", "id": "metadata", "title": "McDonald's Delivery in London"},
        {
            "type": "map",
            "id": "map",
            "markers": [{"latitude": 51.37, "longitude": -0.09, "label": "x", "href": href}],
        },
        {
            "type": "linkBlock",
            "id": "brandCityStores",
            "links": [
                {
                    "text": "McDonald's - Norfolk House",
                    "label": "£ • Unit 23, Croydon",
                    "href": href,
                },
                {"text": "No href"},
            ],
        },
    ]
    path = "/gb/brand-city/london-eng/mcdonalds"
    return page(redux={"seoFeed": {path: {"data": {"elements": elements}}}})


def links_page() -> str:
    def group(title: str, hrefs: list[tuple[str, str]]):
        return {"title": title, "subNav": [{"href": h, "text": t} for h, t in hrefs]}

    nav = {
        "pathname": "/city/new-york-city",
        "navigationLinks": [
            group(
                "Top categories",
                [
                    ("/category/new-york-city/pizza", "Pizza Delivery in New York"),
                    ("/category/new-york-city/sushi", "Sushi Delivery in New York"),
                    ("/category/new-york-city/vegan", "Vegan Delivery in New York"),
                ],
            ),
            group("Top dishes", [("/dish/new-york-city/tacos", "Tacos Delivery in New York")]),
            group(
                "Popular areas",
                [("/city/brooklyn-new-york-city", "Brooklyn"), ("/pickup/near-me", "Pickup")],
            ),
            group("Popular chains", [("/brand-city/new-york-city/kfc", "Kfc Delivery")]),
        ],
    }
    return page({"getNavigationLinksV1": nav})


class FakeClient:
    """Stands in for ``scrapeunblocker.Client``: answers (or raises) from a script."""

    def __init__(self, answers: Any):
        self.answers = answers
        self.calls: list[dict[str, Any]] = []

    def get_page_source(self, url: str, **kwargs: Any) -> str:
        self.calls.append({"url": url, **kwargs})
        if callable(self.answers):
            answer = self.answers(url)
        else:
            answer = self.answers.pop(0)
        if isinstance(answer, BaseException):
            raise answer
        return answer


@pytest.fixture
def make_scraper():
    def make(answers: Any, **kwargs: Any) -> tuple[UberEatsScraper, FakeClient]:
        client = FakeClient(answers)
        kwargs.setdefault("sleep", lambda s: None)
        return UberEatsScraper(client=client, **kwargs), client

    return make

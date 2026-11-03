from __future__ import annotations

import pytest
from conftest import ITEM_URL_PARTS, STORE_UUID

from uber_eats_scraper import (
    InputError,
    StoreRef,
    listing_url,
    parse_item_ref,
    parse_store_ref,
    short_id,
    uuid_from_short_id,
)
from uber_eats_scraper.urls import country_prefix, parse_listing_url

SHORT = "Ta5LmR9uQoeYAJcyCnObkw"


def test_short_id_is_the_url_safe_base64_of_the_uuid():
    assert short_id(STORE_UUID) == SHORT
    assert uuid_from_short_id(SHORT) == STORE_UUID
    with pytest.raises(InputError):
        short_id("not-a-uuid")
    with pytest.raises(InputError):
        uuid_from_short_id("short")


@pytest.mark.parametrize(
    "ref, country, url",
    [
        (
            "https://www.ubereats.com/store/bravo-kosher-pizza/Ta5LmR9uQoeYAJcyCnObkw?diningMode=PICKUP",
            None,
            "https://www.ubereats.com/store/bravo-kosher-pizza/Ta5LmR9uQoeYAJcyCnObkw",
        ),
        (
            "https://www.ubereats.com/gb/store/mcdonalds/Ta5LmR9uQoeYAJcyCnObkw",
            "fr",
            "https://www.ubereats.com/gb/store/mcdonalds/Ta5LmR9uQoeYAJcyCnObkw",
        ),
        (STORE_UUID, None, "https://www.ubereats.com/store/store/Ta5LmR9uQoeYAJcyCnObkw"),
        (
            STORE_UUID.upper(),
            "gb",
            "https://www.ubereats.com/gb/store/store/Ta5LmR9uQoeYAJcyCnObkw",
        ),
        (SHORT, "us", "https://www.ubereats.com/store/store/Ta5LmR9uQoeYAJcyCnObkw"),
        (
            "bravo/" + SHORT,
            "ca-fr",
            "https://www.ubereats.com/ca-fr/store/bravo/Ta5LmR9uQoeYAJcyCnObkw",
        ),
        ("/store/x/" + SHORT, None, "https://www.ubereats.com/store/x/Ta5LmR9uQoeYAJcyCnObkw"),
    ],
)
def test_parse_store_ref(ref, country, url):
    parsed = parse_store_ref(ref, country)
    assert parsed.url == url
    assert parsed.uuid == STORE_UUID


@pytest.mark.parametrize(
    "ref",
    ["", "pizza", "https://example.com/store/x/" + SHORT, "https://www.ubereats.com/city/x"],
)
def test_parse_store_ref_rejects_other_input(ref):
    with pytest.raises(InputError):
        parse_store_ref(ref)


def test_item_url_round_trip():
    store = StoreRef(SHORT, "bravo")
    url = store.item_url(*ITEM_URL_PARTS)
    ref = parse_item_ref(url)
    assert ref.store == store
    assert (ref.menu_uuid, ref.section_uuid, ref.item_uuid) == ITEM_URL_PARTS
    assert ref.url == url
    with pytest.raises(InputError):
        parse_item_ref(store.url)


def test_listing_urls():
    assert listing_url("city", "new-york-city") == "https://www.ubereats.com/city/new-york-city"
    assert (
        listing_url("category", "london-eng", "pizza", "gb")
        == "https://www.ubereats.com/gb/category/london-eng/pizza"
    )
    assert (
        listing_url("brand-city", "New-York-City", "mcdonalds")
        == "https://www.ubereats.com/brand-city/new-york-city/mcdonalds"
    )
    with pytest.raises(InputError):
        listing_url("dish", "new-york-city")
    with pytest.raises(InputError):
        listing_url("city", "New York")
    with pytest.raises(InputError):
        listing_url("shop", "new-york-city")


def test_country_prefix_and_listing_paths():
    assert country_prefix(None) == "" and country_prefix("US") == ""
    assert country_prefix("/GB/") == "/gb"
    with pytest.raises(InputError):
        country_prefix("france")
    assert parse_listing_url("/gb/city/london-eng") == ("gb", "city", "london-eng")
    assert parse_listing_url("https://www.ubereats.com/dish/new-york-city/tacos/") == (
        "",
        "dish",
        "new-york-city/tacos",
    )
    with pytest.raises(InputError):
        parse_listing_url("/store/x/" + SHORT)

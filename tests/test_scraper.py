from __future__ import annotations

import json

import pytest
from conftest import (
    STORE_A,
    STORE_B,
    STORE_C,
    STORE_UUID,
    AuthenticationError,
    BlockedError,
    FakeClient,
    ScrapeTimeoutError,
    TargetNotFoundError,
    category_page,
    item_page,
    links_page,
    page,
    store_data,
    store_page,
)

from uber_eats_scraper import (
    InputError,
    NotFoundError,
    ParseError,
    UberEatsScraper,
    listing_url,
    short_id,
)

SHORT = short_id(STORE_UUID)


def test_retries_transient_errors_with_backoff():
    waits = []
    client = FakeClient([BlockedError("blocked"), ScrapeTimeoutError("slow"), store_page()])
    scraper = UberEatsScraper(client=client, sleep=waits.append)
    store = scraper.store(STORE_UUID)
    assert store.name.startswith("Bravo")
    assert waits == [2.0, 4.0]
    assert scraper.requests == 3


def test_gives_up_after_max_retries(make_scraper):
    scraper, client = make_scraper([BlockedError("x")] * 3, max_retries=2)
    with pytest.raises(BlockedError):
        scraper.store(STORE_UUID)
    assert len(client.calls) == 3


def test_does_not_retry_other_sdk_errors(make_scraper):
    scraper, client = make_scraper([AuthenticationError("bad key")])
    with pytest.raises(AuthenticationError):
        scraper.store(STORE_UUID)
    assert len(client.calls) == 1


def test_bad_page_is_fetched_once_more_then_parse_error(make_scraper):
    scraper, client = make_scraper(["<html>Please wait</html>", store_page()])
    assert scraper.store(STORE_UUID).uuid == STORE_UUID
    scraper, client = make_scraper(["<html>Please wait</html>"] * 2)
    with pytest.raises(ParseError):
        scraper.store(STORE_UUID)
    assert len(client.calls) == 2


def test_not_found_is_not_retried(make_scraper):
    scraper, client = make_scraper([TargetNotFoundError("404")])
    with pytest.raises(NotFoundError):
        scraper.city("atlantis")
    assert len(client.calls) == 1


def test_store_urls_use_the_country_site_and_proxy(make_scraper):
    scraper, client = make_scraper([store_page(), store_page()], country="gb", proxy_country="GB")
    scraper.store(SHORT)
    scraper.store(f"https://www.ubereats.com/store/bravo/{SHORT}")
    assert client.calls[0] == {
        "url": f"https://www.ubereats.com/gb/store/store/{SHORT}",
        "proxy_country": "GB",
    }
    assert client.calls[1]["url"] == f"https://www.ubereats.com/store/bravo/{SHORT}"


def test_store_ref_rejects_bad_input(make_scraper):
    scraper, client = make_scraper([])
    with pytest.raises(InputError):
        scraper.store("pizza near me")
    with pytest.raises(InputError):
        UberEatsScraper(client=client, country="france")
    assert client.calls == []


def test_listing_urls(make_scraper):
    scraper, client = make_scraper(lambda url: category_page())
    scraper.city("new-york-city")
    scraper.category("london-eng", "pizza", country="gb")
    scraper.dish("new-york-city", "tacos")
    scraper.chain("new-york-city", "mcdonalds")
    scraper.listing("/neighborhood/coombe-london-eng")
    scraper.neighborhood("coombe-london-eng", country="gb")
    assert [c["url"] for c in client.calls] == [
        "https://www.ubereats.com/city/new-york-city",
        "https://www.ubereats.com/gb/category/london-eng/pizza",
        "https://www.ubereats.com/dish/new-york-city/tacos",
        "https://www.ubereats.com/brand-city/new-york-city/mcdonalds",
        "https://www.ubereats.com/neighborhood/coombe-london-eng",
        "https://www.ubereats.com/gb/neighborhood/coombe-london-eng",
    ]


def test_region_pages_are_not_listings():
    with pytest.raises(InputError):
        listing_url("region", "ny")


def test_sweep_deduplicates_and_records_where_stores_were_found(make_scraper):
    pages = {
        "https://www.ubereats.com/city/new-york-city": [
            links_page(),
            category_page(uuids=(STORE_A,)),
        ],
        "https://www.ubereats.com/category/new-york-city/pizza": [
            category_page(uuids=(STORE_A, STORE_B))
        ],
        "https://www.ubereats.com/category/new-york-city/sushi": [TargetNotFoundError("404")],
    }
    scraper, client = make_scraper(lambda url: pages[url].pop(0))
    stores = scraper.sweep("new-york-city", top=2)
    assert [(s.uuid, s.found_in) for s in stores] == [
        (STORE_A, ["city", "pizza"]),
        (STORE_B, ["pizza"]),
    ]
    assert len(client.calls) == 4


def test_sweep_with_explicit_categories_skips_the_directory(make_scraper):
    scraper, client = make_scraper(lambda url: category_page(uuids=(STORE_C,)))
    stores = scraper.sweep("new-york-city", categories=["tacos"], include_city=False)
    assert [s.found_in for s in stores] == [["tacos"]]
    assert [c["url"] for c in client.calls] == [
        "https://www.ubereats.com/category/new-york-city/tacos"
    ]


def test_links_filter_by_kind(make_scraper):
    scraper, _ = make_scraper([links_page()])
    assert [link.slug for link in scraper.links("new-york-city", kind="dish")] == ["tacos"]


def test_item_and_item_options(make_scraper):
    scraper, client = make_scraper(lambda url: item_page() if url.count("/") > 6 else store_page())
    store = scraper.store(STORE_UUID)
    details = scraper.item_options(store)
    assert [d.title for d in details] == ["White Pizza"]
    assert client.calls[1]["url"] == store.items[1].url
    assert scraper.item_options(store, match="cheese") == []
    assert scraper.item(store.items[1].url).option_groups[0].title == "Choose a size"
    with pytest.raises(InputError):
        scraper.item(store.url)


def test_watch_reports_menu_changes(make_scraper, tmp_path):
    state = str(tmp_path / "menus.json")
    data = store_data()
    pies = data["catalogSectionsMap"][next(iter(data["catalogSectionsMap"]))][1]
    items = pies["payload"]["standardItemsPayload"]["catalogItems"]
    pages = [store_page()]
    items[0] = dict(items[0], price=3299, priceTagline={"text": "$32.99"})
    items[1] = dict(items[1], isSoldOut=True)
    pages.append(page({"getStoreV1": data}))
    scraper, _ = make_scraper(pages)
    assert scraper.watch([STORE_UUID], state_path=state) == []
    saved = json.loads(open(state, encoding="utf-8").read())
    assert saved["stores"][STORE_UUID]["items"]
    changes = scraper.watch([STORE_UUID], state_path=state)
    assert [(c.change, c.title, c.old_price, c.new_price) for c in changes] == [
        ("price_up", "Cheese Pizza", 30.99, 32.99),
        ("sold_out", "White Pizza", 36.0, 36.0),
    ]


def test_watch_skips_unknown_stores(make_scraper, tmp_path):
    scraper, _ = make_scraper([TargetNotFoundError("gone"), store_page()])
    changes = scraper.watch([STORE_B, STORE_UUID], state_path=str(tmp_path / "s.json"))
    assert changes == []


def test_non_string_bodies_are_parsed_as_text(make_scraper):
    class Body:
        def __str__(self) -> str:
            return store_page()

    scraper, _ = make_scraper([Body()])
    assert scraper.store(STORE_UUID).items

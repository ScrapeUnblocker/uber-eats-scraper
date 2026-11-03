from __future__ import annotations

import pytest
from conftest import (
    LUNCH_UUID,
    MENU_UUID,
    PIES_UUID,
    SLICES_UUID,
    STORE_A,
    STORE_B,
    STORE_C,
    STORE_UUID,
    catalog_item,
    category_page,
    chain_page,
    dish_page,
    item_page,
    item_uuid,
    links_page,
    page,
    section,
    store_data,
    store_page,
)

from uber_eats_scraper import (
    StoreRef,
    parse_amount,
    parse_item,
    parse_links,
    parse_listing,
    parse_store,
    short_id,
)
from uber_eats_scraper.parsing import parse_count, price_divisor, price_level


@pytest.mark.parametrize(
    "text, value",
    [
        ("$4.50", 4.5),
        ("£2.89 • 6 kcal", 2.89),
        ("4,50 €", 4.5),
        ("1.234,56 €", 1234.56),
        ("$1,234.56", 1234.56),
        ("¥1,200", 1200.0),
        ("1.200 CLP", 1200.0),
        ("CHF 12", 12.0),
        ("", None),
        ("Free", None),
    ],
)
def test_parse_amount(text, value):
    assert parse_amount(text) == value


def test_parse_count():
    assert parse_count("2,000+") == 2000
    assert parse_count("86%") == 86
    assert parse_count(382) == 382
    assert parse_count(None) is None


@pytest.mark.parametrize(
    "bucket, level",
    [("$", 1), ("$$$", 3), ("€€€", 3), ("£ £", 2), ("R$R$R$", 3), ("", None), (None, None)],
)
def test_price_level_does_not_depend_on_the_symbol(bucket, level):
    assert price_level(bucket) == level


def test_price_divisor_reads_the_scale_from_the_price_label():
    assert price_divisor([{"price": 450, "priceTagline": {"text": "$4.50"}}]) == 100
    assert price_divisor([{"price": 1200, "priceTagline": {"text": "¥1,200"}}]) == 1
    assert price_divisor([{"price": 0}, {"price": 89, "priceTagline": None}]) == 100


def test_store_details():
    store = parse_store(store_page())
    assert store.uuid == STORE_UUID
    assert store.name == "Bravo Kosher Pizza - Garment District"
    assert store.url == f"https://www.ubereats.com/store/{store.slug}/{short_id(STORE_UUID)}"
    assert (store.address, store.city, store.region, store.postal_code) == (
        "378 5th Avenue, New York, NY 10018",
        "New York",
        "NY",
        "10018",
    )
    assert (store.latitude, store.longitude) == (40.7493896, -73.9841371)
    assert store.city_slug == "new-york-city"
    assert store.neighborhood == "midtown-west-manhattan-new-york-city"
    assert store.phone == "+12125550100"
    assert (store.rating, store.rating_score, store.rating_count) == (4.6, 4.589, 2000)
    assert store.rating_count_text == "2,000+"
    assert store.cuisines == ["Pizza", "Kosher"] and store.price_level == 1
    assert store.chain == "bravo pizza nyc"
    assert store.dining_modes == ["DELIVERY", "PICKUP"]
    assert store.promotion == "$6 off $20+"
    assert store.image_url == "https://tb-static.uber.com/large.jpeg"
    assert store.menu_complete is True


def test_store_hours_and_menus():
    store = parse_store(store_page())
    hours = [(h.days, h.open, h.close, h.menu) for h in store.hours]
    assert hours == [
        ("Monday - Friday", "10:00", "21:30", "Menu"),
        ("Saturday", "22:45", "04:45", None),
    ]
    assert [(m.title, m.hours_text, m.sections) for m in store.menus] == [
        ("Delivery & Pickup Menu", "10:00 AM - 9:30 PM", ["Pizza Pies", "Pizza by the Slice"]),
        ("Lunch Menu", "11:00 AM - 3:00 PM", ["Pizza by the Slice"]),
    ]


def test_menu_items_are_unique_and_keep_their_section():
    store = parse_store(store_page())
    by_title = {i.title: i for i in store.items}
    assert [i.title for i in store.items] == ["Cheese Pizza", "White Pizza", "Cheese Slice"]

    cheese = by_title["Cheese Pizza"]
    assert (cheese.price, cheese.currency, cheese.price_text) == (30.99, "USD", "$30.99")
    assert cheese.section == "Pizza Pies" and cheese.featured is True
    assert (cheese.liked_percent, cheese.rating_count) == (79, 295)
    assert cheese.description == "Classic melted cheese on a crispy crust."
    assert cheese.store_name == store.name and cheese.store_uuid == STORE_UUID

    white = by_title["White Pizza"]
    assert white.section == "Pizza Pies" and white.featured and white.has_options
    assert white.calories == "2,400 Cal." and white.price_text == "$36.00"
    assert white.url == StoreRef(short_id(STORE_UUID), store.slug).item_url(
        MENU_UUID, PIES_UUID, item_uuid(2)
    )

    slice_ = by_title["Cheese Slice"]
    assert slice_.menus == ["Delivery & Pickup Menu", "Lunch Menu"]
    assert slice_.sold_out and slice_.section_uuid == SLICES_UUID
    assert slice_.menu_uuid == MENU_UUID


def test_featured_only_items_and_grocery_catalogs():
    shelf = [catalog_item(7, "Banana", 89), catalog_item(8, "Cookies", 300, "$3.00")]
    featured = [catalog_item(9, "Chef special", 1500, "$15.00")]
    data = store_data(
        catalogSectionsMap={
            STORE_UUID: [section("HORIZONTAL_GRID", "s1", None, shelf)],
            LUNCH_UUID: [
                section("HORIZONTAL_GRID", "f", "Featured items", featured),
                section("VERTICAL_GRID", "v", "Mains", []),
                section("EATER_MESSAGE", "m", None, []),
            ],
        },
        featuredItemsSections=None,
        catalogSectionPagingInfo={"offset": 8, "isFirstPage": True},
    )
    store = parse_store(page({"getStoreV1": data}))
    by_title = {i.title: i for i in store.items}
    # A store made only of horizontal shelves is a grocery catalog, not a featured carousel.
    assert by_title["Banana"].featured is False and by_title["Banana"].price == 0.89
    assert (
        by_title["Chef special"].featured and by_title["Chef special"].section == "Featured items"
    )
    assert store.menu_complete is False


def test_reviews_are_deduplicated():
    reviews = parse_store(store_page()).reviews
    assert [(r.id, r.author, r.date, r.featured) for r in reviews] == [
        ("r1", "Loren D.", "2022-01-02", True),
        ("r3", "A.", "2024-07-03", True),
    ]
    assert reviews[0].text == "Great experience. On time!"


def test_store_country_comes_from_the_ref_or_the_location():
    loc = dict(store_data()["location"], country="GB")
    assert "/gb/store/" in parse_store(page({"getStoreV1": store_data(location=loc)})).url
    ref = StoreRef(short_id(STORE_UUID), "x", "ca-fr")
    assert "/ca-fr/store/" in parse_store(store_page(), ref).url


def test_store_page_without_store_data_is_a_value_error():
    with pytest.raises(ValueError):
        parse_store(page({"getUserV1": {}}))


def test_item_options():
    item = parse_item(item_page(), "https://www.ubereats.com/store/x/y")
    assert (item.title, item.price, item.currency) == ("White Pizza", 36.0, "USD")
    assert (item.liked_percent, item.rating_count) == (74, 123)
    assert item.store_name == "Bravo Kosher Pizza - Garment District"
    assert item.image_urls == ["https://tb-static.uber.com/white.jpeg"]
    size, extras = item.option_groups
    assert (size.title, size.min, size.max, size.required) == ("Choose a size", 1, 1, True)
    assert [(o.title, o.price, o.default_quantity) for o in size.options] == [
        ("Small", 0.0, 1),
        ("Large", 4.5, 0),
    ]
    crust = size.options[1].groups[0]
    assert [(o.title, o.price) for o in crust.options] == [("Thin", 0.0), ("Gluten free", 2.99)]
    assert extras.options[0].sold_out and not extras.required
    rows = item.csv_rows()
    assert [(r["depth"], r["group"], r["option"]) for r in rows] == [
        (0, "Choose a size", "Small"),
        (0, "Choose a size", "Large"),
        (1, "Crust", "Thin"),
        (1, "Crust", "Gluten free"),
        (0, "Extras", "Basil"),
    ]


def test_item_page_without_item_data_is_a_value_error():
    with pytest.raises(ValueError):
        parse_item(store_page())


def test_category_listing():
    listing = parse_listing(category_page())
    assert listing.kind == "category" and listing.country == "us"
    assert listing.title == "THE 10 BEST PIZZA DELIVERY in New York"
    assert [s.uuid for s in listing.stores] == [STORE_A, STORE_B]
    first = listing.stores[0]
    assert first.url == f"https://www.ubereats.com/store/goop-kitchen/{short_id(STORE_A)}"
    assert first.cuisines == ["Pizza", "Italian"] and first.price_level == 2
    assert first.promotion == "$6 off $20+"
    assert first.latitude is None and first.rating is None


def test_dish_listing_has_dishes_and_ratings():
    listing = parse_listing(dish_page())
    assert listing.kind == "dish" and listing.title is None
    (store,) = listing.stores
    assert store.uuid == STORE_C and (store.rating, store.rating_count_text) == (4.6, "7,000+")
    assert (store.latitude, store.longitude) == (40.72, -74.0)
    (dish,) = store.dishes
    assert (dish.title, dish.price, dish.price_text) == ("Crunchy Taco", 3.65, "$3.65")
    assert dish.url == f"{store.url}/{MENU_UUID}/{PIES_UUID}/{item_uuid(9)}"
    rows = store.csv_rows()
    assert rows[0]["dish"] == "Crunchy Taco" and rows[0]["name"] == "Taco Bell"


def test_chain_listing_has_locations_with_coordinates():
    listing = parse_listing(chain_page())
    assert listing.kind == "brand-city" and listing.country == "gb"
    (store,) = listing.stores
    assert store.uuid == STORE_A and store.name == "McDonald's - Norfolk House"
    assert (store.price_level, store.address) == (1, "Unit 23, Croydon")
    assert (store.latitude, store.longitude) == (51.37, -0.09)
    assert store.url.startswith("https://www.ubereats.com/gb/store/")


def test_country_listing_builds_country_store_urls():
    listing = parse_listing(category_page("/gb/city/london-eng"))
    assert listing.kind == "city" and listing.country == "gb"
    assert listing.stores[0].url.startswith("https://www.ubereats.com/gb/store/")


def test_links():
    links = parse_links(links_page())
    assert [(link.kind, link.slug, link.group) for link in links] == [
        ("category", "pizza", "Top categories"),
        ("category", "sushi", "Top categories"),
        ("category", "vegan", "Top categories"),
        ("dish", "tacos", "Top dishes"),
        ("city", "brooklyn-new-york-city", "Popular areas"),
        ("brand-city", "kfc", "Popular chains"),
    ]
    assert links[0].url == "https://www.ubereats.com/category/new-york-city/pizza"

# Uber Eats Scraper

[![CI](https://github.com/ScrapeUnblocker/uber-eats-scraper/actions/workflows/ci.yml/badge.svg)](https://github.com/ScrapeUnblocker/uber-eats-scraper/actions/workflows/ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Powered by ScrapeUnblocker](https://img.shields.io/badge/powered%20by-ScrapeUnblocker-6f42c1.svg)](https://scrapeunblocker.com/?utm_source=github&utm_medium=integration&utm_campaign=example-repos)

**Scrape [Uber Eats](https://www.ubereats.com) restaurants and menus into clean JSON or CSV:
store details, every menu item with its price, item options with their extra cost, customer
reviews, and restaurants by city, cuisine, dish and chain, on any Uber Eats country site.**
For a store you get the name, star rating (rounded and exact) and rating count, address with
coordinates, neighborhood, phone number, cuisines, price level, chain, opening hours per menu,
dining modes and the current promotion, plus every menu (breakfast, lunch, ...) with its
sections and items: title, description, price and currency, calories where the site shows
them, sold-out flag, "% liked" score and number of ratings, photo and a link to the item. Open
an item to get its option groups (sizes, toppings, sides) with minimum / maximum picks, extra
prices and nested choices. List the restaurants of a city or a cuisine category, find every
store selling a dish, map every location of a chain in a city, sweep a city's categories into
one de-duplicated list, and watch menus for price changes, new and removed items and sell-outs.

Powered by [ScrapeUnblocker](https://scrapeunblocker.com/?utm_source=github&utm_medium=integration&utm_campaign=example-repos):
Uber Eats has no public API for browsing restaurants and menus, so the `getPageSource` API
fetches the same server-rendered
pages ubereats.com shows in a browser and this package reads the data embedded in them. You
don't need an Uber account, cookies, proxies, a headless browser or retry logic of your own.

## Features

- **Full menus.** Every item of every menu a store has, listed once (items shared by a
  breakfast and a lunch menu are not repeated) with its section, all the menus it appears on,
  a `featured` flag for the "Featured items" carousel, price as a number in the store's
  currency, the price label, calories (`"476 kcal"`, `"410 Cal."`), description, sold-out
  and has-options flags, the thumbs-up score and rating count, image and item URL.
- **Store details.** Rating, exact rating score, rating count, address, street, city,
  region, postal code, latitude / longitude, Uber Eats city and neighborhood slugs, phone,
  currency, price level (1-4), cuisines, review tags, parent chain, open / orderable flags,
  delivery and pickup availability, promotion, hero image, opening hours per menu and
  customer reviews (text, first name + initial, date).
- **Item options.** `item` reads an item page: every option group with its min / max picks,
  every option with its extra price, default quantity and sold-out flag, and nested groups
  (choose a size, then a crust). CSV gets one row per option.
- **Restaurant listings.** City pages (`new-york-city`, `chicago-il`, `london-eng`),
  cuisine category pages (`pizza`, `sushi`, `vegan`, ...), neighborhood pages
  (`coombe-london-eng`), or any listing URL you paste.
- **Dish search.** `dish new-york-city tacos` lists up to 300 stores selling the dish in one
  request, with their rating and coordinates; the top-ranked stores also show their matching
  menu items and prices (one CSV row per dish).
- **Chain locator.** `chain new-york-city mcdonalds` lists every location of a chain in a
  city with address, price level and coordinates.
- **City sweeps.** A city or category page lists about 20 stores and Uber Eats does not
  serve further pages reliably, so `sweep` visits the city page and its top cuisine
  categories, de-duplicates by store UUID and records the pages each store was found on.
- **Directory.** `links` lists a city's category, dish, nearby city, area, region and chain
  slugs, so you never have to guess a slug.
- **Menu monitoring.** `watch` remembers each store's menu in a small JSON file and reports
  new and removed items, price increases and drops, sell-outs and items back in stock.
- **Every country site.** `--country gb`, `fr`, `ca`, `au`, `mx`, `jp`, ... (any
  ubereats.com country prefix), or paste URLs from any country site.
- **Clean output.** JSON, JSON Lines, CSV (UTF-8 with BOM for Excel) or a terminal table.
- **Robust fetching.** Blocked, throttled and timed-out requests are retried with backoff;
  a page without data is fetched once more; unknown stores and slugs raise `NotFoundError`.

## Install

```bash
git clone https://github.com/ScrapeUnblocker/uber-eats-scraper.git
cd uber-eats-scraper
pip install .            # or: pip install -r requirements.txt
cp .env.example .env     # then put your key in it, or export it:
export SCRAPEUNBLOCKER_KEY=your_key_here
```

Get an API key at [scrapeunblocker.com](https://scrapeunblocker.com/?utm_source=github&utm_medium=integration&utm_campaign=example-repos).
The official [`scrapeunblocker`](https://pypi.org/project/scrapeunblocker/) SDK reads it from
`SCRAPEUNBLOCKER_KEY`.

## CLI usage

```bash
# Store details + full menu + reviews as JSON (store URL, store UUID or the id from the URL)
uber-eats-scraper store https://www.ubereats.com/store/carmines-times-square/Tf40jJZ-QAye7Tx1P8YLOg

# The menu as a table, or as CSV (one row per item)
uber-eats-scraper menu https://www.ubereats.com/store/carmines-times-square/Tf40jJZ-QAye7Tx1P8YLOg
uber-eats-scraper menu Tf40jJZ-QAye7Tx1P8YLOg --section pasta --available -o pasta.csv

# Store details only, for many stores
uber-eats-scraper store --from-file stores.txt --info -o stores.csv

# Options of an item (paste the url column of the menu output) or of a store's items
uber-eats-scraper item "https://www.ubereats.com/store/taco-bell-230-varick-st/otO46AFiTduu8ZW6b54UnQ/1b17acc1-9dc5-57c2-99b5-fd2a4d0a4232/81795d52-eca6-5f22-aba8-b048f6784393/19f65fe8-d112-5dfa-b146-9a54087f12a9"
uber-eats-scraper item --store Tf40jJZ-QAye7Tx1P8YLOg --match parm --limit 5 -o options.csv

# Restaurants of a city or a cuisine category, in the US or on another country site
uber-eats-scraper restaurants new-york-city --category sushi
uber-eats-scraper restaurants london-eng --country gb -o london.csv
uber-eats-scraper restaurants --neighborhood coombe-london-eng --country gb
uber-eats-scraper restaurants --url https://www.ubereats.com/category/chicago-il/vegan

# Stores selling a dish, with the dish prices (one row per dish in CSV)
uber-eats-scraper dish new-york-city poke-bowl -o poke.csv

# Every location of a chain in a city, with coordinates
uber-eats-scraper chain london-eng mcdonalds --country gb -o mcdonalds-london.csv

# One de-duplicated list from the city page and its top 10 categories (11 requests)
uber-eats-scraper sweep chicago-il --top 10 -o chicago.csv
uber-eats-scraper sweep new-york-city --categories pizza,sushi,vegan --no-city

# Category, dish, city, area, region and chain slugs of a city
uber-eats-scraper links new-york-city --kind category

# Menu changes since the last run (run it daily from cron)
uber-eats-scraper watch --from-file stores.txt --state menus.json -o changes.csv
```

Common options: `-f/--format json|jsonl|csv|table` (default from the `-o` extension),
`-o/--output FILE`, `-c/--country gb|fr|ca|...`, `--proxy-country`, `--retries N`,
`-v/--verbose`.

## Library usage

```python
from uber_eats_scraper import UberEatsScraper, to_csv_file

ue = UberEatsScraper()  # reads SCRAPEUNBLOCKER_KEY; UberEatsScraper(api_key="...") also works

store = ue.store("https://www.ubereats.com/store/carmines-times-square/Tf40jJZ-QAye7Tx1P8YLOg")
print(store.name, store.rating, store.rating_count_text, store.phone, store.address)
for item in store.items[:5]:
    print(item.section, item.title, item.price, store.currency, item.liked_percent)
to_csv_file(store.items, "carmines-menu.csv")

# Options (sizes, toppings, extras) of the items that have them, one request per item
for details in ue.item_options(store, limit=3):
    for group in details.option_groups:
        print(details.title, group.title, [(o.title, o.price) for o in group.options])

# Listings: city, category, dish and chain pages
pizza = ue.category("new-york-city", "pizza").stores
tacos = ue.dish("new-york-city", "tacos").stores  # up to 300 stores
london_mcd = ue.chain("london-eng", "mcdonalds", country="gb").stores
everything = ue.sweep("chicago-il", top=10)  # de-duplicated, with found_in
full = ue.store(everything[0])  # open any listed store

# Directory slugs and menu monitoring
dishes = ue.links("new-york-city", kind="dish")
changes = ue.watch([store.url], state_path="menus.json")
```

### Examples

| Script | What it does |
| --- | --- |
| [`examples/menu_to_csv.py`](examples/menu_to_csv.py) | Export a store's full menu to CSV with its cheapest and priciest items |
| [`examples/dish_price_compare.py`](examples/dish_price_compare.py) | Median, min and max price of a dish across a city, cheapest offers first |
| [`examples/city_restaurants.py`](examples/city_restaurants.py) | Sweep a city's top categories into one CSV, then open the first stores for details |
| [`examples/menu_price_watch.py`](examples/menu_price_watch.py) | Cron-ready menu price monitor that appends changes to a JSON Lines log |

## Example output

`uber-eats-scraper store https://www.ubereats.com/store/carmines-times-square/Tf40jJZ-QAye7Tx1P8YLOg --no-reviews` (trimmed):

```json
{
  "uuid": "4dfe348c-967e-400c-9eed-3c753fc60b3a",
  "name": "Carmine's (Times Square)",
  "url": "https://www.ubereats.com/store/carmines-times-square/Tf40jJZ-QAye7Tx1P8YLOg",
  "address": "200 W 44th St, New York, NY 10036",
  "city": "New York",
  "postal_code": "10036",
  "latitude": 40.7577514,
  "longitude": -73.9866052,
  "neighborhood": "midtown-west-manhattan-new-york-city",
  "phone": "+12122213800",
  "currency": "USD",
  "rating": 4.6,
  "rating_score": 4.617,
  "rating_count": 1000,
  "rating_count_text": "1,000+",
  "price_level": 3,
  "cuisines": ["Italian", "Mediterranean"],
  "chain": "Alicart Restaurant Group",
  "is_open": true,
  "dining_modes": ["DELIVERY", "PICKUP"],
  "hours": [
    {"days": "Sunday - Thursday", "open": "10:45", "close": "22:00", "menu": null},
    {"days": "Friday - Saturday", "open": "10:45", "close": "23:00", "menu": null}
  ],
  "menus": [
    {
      "uuid": "21e92293-5f80-5313-8715-eb139b839328",
      "title": "Menu",
      "hours_text": "10:45 AM – 10:00 PM",
      "sections": ["Appetizers", "Salad", "Pasta", "Entree", "..."]
    }
  ],
  "items": [
    {
      "uuid": "7974c1d3-1db5-54cd-89c2-fd0fe4d22fb8",
      "title": "Fried Calamari",
      "price": 52.58,
      "currency": "USD",
      "price_text": "$52.58",
      "calories": null,
      "description": "Fresh Calamari Lightly Dusted in Seasoned Flour & Fried Until Golden & Crispy, ...",
      "section": "Appetizers",
      "menus": ["Menu"],
      "featured": true,
      "sold_out": false,
      "available": true,
      "has_options": true,
      "liked_percent": 88,
      "rating_count": 25,
      "image_url": "https://tb-static.uber.com/prod/image-proc/processed_images/62407f9a8ea1bf1d94d963601efb5a11/3093d07d5a810674a6d7adf26679874b.jpeg",
      "url": "https://www.ubereats.com/store/carmines-times-square/Tf40jJZ-QAye7Tx1P8YLOg/21e92293-5f80-5313-8715-eb139b839328/da2a0ac8-bcc9-5155-90ce-ea2e181533de/7974c1d3-1db5-54cd-89c2-fd0fe4d22fb8",
      "store_uuid": "4dfe348c-967e-400c-9eed-3c753fc60b3a",
      "store_name": "Carmine's (Times Square)",
      "menu_uuid": "21e92293-5f80-5313-8715-eb139b839328",
      "section_uuid": "da2a0ac8-bcc9-5155-90ce-ea2e181533de"
    }
  ]
}
```

`uber-eats-scraper menu ... --section pasta`:

```text
Carmine's (Times Square): 25 items
section  item                    price       liked      flags
Pasta    Bolognese               44.74 USD              options, featured
Pasta    Broccoli Red            40.26 USD              options
Pasta    Broccoli Sausage Red    44.74 USD              options
Pasta    Calamari Red            46.98 USD              options
Pasta    Clam Sauce Red          43.62 USD              options
```

`uber-eats-scraper item <item url>`:

```text
item                                                   group                                                      option                 extra
Nacho Cheese Doritos® Locos Tacos Supreme® (5.72 USD)
                                                       Seasoned Beef - Would you like to change this? (pick 1-1)  No Seasoned Beef
                                                                                                                  Extra Seasoned Beef    +1.04
                                                                                                                  Black Beans
                                                                                                                  Chicken                +1.33
                                                                                                                  Steak                  +1.59
                                                       Cheese (pick 1-1)                                          No Cheese
                                                                                                                  Extra Cheese           +0.85
```

`uber-eats-scraper chain london-eng mcdonalds --country gb`:

```text
Order McDonald's - Menu Deals & Prices - London Delivery Near Me | Uber Eats: 141 stores
store                                       price  cuisines  address
McDonald's® - 34/35 Strand                  1/4              34/35 Strand, Westminster, London WC2N 5
McDonald's® - Holborn                       1/4              Basement Ground & First, Camden, UK WC1V 6
McDonald's® - Islington                     1/4              67 Chapel Market, Islington, UK N1 9
```

`python examples/dish_price_compare.py new-york-city pad-thai --top 5`:

```text
300 stores, 6 dishes
median 15.95, min 15.95, max 17.99

cheapest 5:
    15.95  Pad Thai - Little Mint: Thai Kitchen (4.4)
    15.95  Pad Thai - Thai Noodle House (New York) (4.5)
    15.95  Pad Thai Chicken - New Asian (4.2)
    15.95  Pad Thai Shrimp - New Asian (4.2)
    16.00  Pad Thai (P) (GF) - Nur Thai Astoria (4.7)
```

`uber-eats-scraper sweep new-york-city --categories pizza,sushi -v`:

```text
INFO city: 20 stores, 20 unique so far
INFO pizza: 21 stores, 39 unique so far
INFO sushi: 21 stores, 60 unique so far
60 unique stores in 3 requests
```

## How it works

Every ubereats.com page is rendered on the server with the data it shows embedded as JSON:
`__REACT_QUERY_STATE__` holds the API answers the page was built from (`getStoreV1` for a
store, `getMenuItemV1` for an item, the city directory links) and `__REDUX_STATE__` holds
city, category, dish and chain listings. Uber Eats escapes quotes and angle brackets in those
scripts as JSON unicode escapes and backslashes and percent signs as `%5C` and `%25`; the
scraper decodes both in a single pass and parses the JSON.

| Data | Page | Requests |
| --- | --- | --- |
| Store details, hours, full menus, reviews | `/store/<slug>/<id>` | 1 per store |
| Item option groups | `/store/<slug>/<id>/<menu>/<section>/<item>` | 1 per item |
| City and category restaurants (about 20) | `/city/<city>`, `/category/<city>/<cuisine>` | 1 |
| Neighborhood restaurants | `/neighborhood/<neighborhood>` | 1 |
| Stores selling a dish (up to 300) | `/dish/<city>/<dish>` | 1 |
| Chain locations in a city | `/brand-city/<city>/<chain>` | 1 |
| Directory slugs | the city page's navigation links | 1 |

Store URLs are `/store/<slug>/<id>`, where the id is the store UUID in URL-safe base64, and
any slug works with a valid id, so a bare UUID is enough to open a store. Prices are stored
as integers in minor units; the scraper reads the scale from the price label of the first
priced item, so currencies without minor units come out right too.

Things worth knowing:

- **No delivery fees or delivery times.** They depend on the delivery address, which an
  anonymous page does not have, so they are left out instead of returning misleading values.
- **Price level, not the `$$` symbol.** The symbol the site draws follows the visitor's
  locale (a New York restaurant can show `€€€`), so `price_level` is a number from 1 to 4.
- **About 20 stores per city or category page.** The `?page=N` links on those pages do not
  reliably return further pages, so use `sweep`, neighborhood pages, `dish` (up to 300
  stores) or `chain` (every location) to collect more.
- **Grocery and convenience stores** load their catalog shelf by shelf; their store page
  carries the first shelves only and `menu_complete` is `False`. Restaurant menus are complete.
- **Item options come from the item page.** A menu can flag an item as having options while
  its item page currently lists none; `item` returns what the item page shows.
- **Reviews** are the ones the store page shows, with the reviewer's first name and initial
  as Uber Eats displays them.

## Project layout

```text
uber-eats-scraper/
├── src/uber_eats_scraper/
│   ├── __init__.py      # public API and __version__
│   ├── scraper.py       # UberEatsScraper: fetch + retries, store, item, listings, sweep, watch
│   ├── parsing.py       # store, item, listing and directory pages -> records
│   ├── state.py         # decode the JSON state embedded in Uber Eats pages
│   ├── urls.py          # store ids <-> UUIDs, store / item / listing URLs, country sites
│   ├── models.py        # dataclasses with to_dict / to_row / table layouts
│   ├── monitor.py       # menu snapshots and change detection
│   ├── export.py        # JSON / JSONL / CSV / table output
│   └── cli.py           # uber-eats-scraper command
├── examples/            # menu export, dish price comparison, city sweep, menu price watch
├── tests/               # offline tests with a mocked client (no API credit used)
├── pyproject.toml
├── Makefile
└── .github/workflows/ci.yml
```

## Development

```bash
pip install -e ".[dev]"
make lint      # ruff check + ruff format --check
make test      # pytest, offline
make format    # ruff format
```

The tests build small Uber Eats pages from the real page structure and use a fake client, so
they run without an API key or network access.

## Links

- [ScrapeUnblocker](https://scrapeunblocker.com/?utm_source=github&utm_medium=integration&utm_campaign=example-repos)
- [ScrapeUnblocker documentation](https://docs.scrapeunblocker.com/?utm_source=github&utm_medium=integration&utm_campaign=example-repos)
- [Python SDK on PyPI](https://pypi.org/project/scrapeunblocker/)

## License

[MIT](LICENSE) - Copyright (c) 2026 ScrapeUnblocker. This project is not affiliated with
or endorsed by Uber Technologies. Respect Uber Eats' terms of use and the restaurants' data.

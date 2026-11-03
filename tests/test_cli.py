from __future__ import annotations

import json

import pytest
from conftest import (
    STORE_UUID,
    FakeClient,
    TargetNotFoundError,
    category_page,
    dish_page,
    item_page,
    links_page,
    store_page,
)

from uber_eats_scraper import UberEatsScraper, cli


@pytest.fixture
def run(monkeypatch, capsys):
    """Run the CLI against scripted pages; returns (exit code, stdout, stderr, calls)."""

    def go(argv, answers):
        client = FakeClient(answers)
        real = UberEatsScraper

        def factory(**kwargs):
            return real(client=client, sleep=lambda s: None, **kwargs)

        monkeypatch.setattr(cli, "UberEatsScraper", factory)
        code = cli.main(argv)
        out, err = capsys.readouterr()
        return code, out, err, client.calls

    return go


def test_parser_defaults_and_options():
    parser = cli.build_parser()
    args = parser.parse_args(["store", STORE_UUID, "--info", "-c", "gb"])
    assert (args.stores, args.info, args.country, args.default_format) == (
        [STORE_UUID],
        True,
        "gb",
        "json",
    )
    args = parser.parse_args(["menu", "x", "-o", "menu.csv", "--section", "pizza"])
    assert cli._format(args) == "csv" and args.section == "pizza"
    args = parser.parse_args(
        ["sweep", "new-york-city", "--categories", "pizza,sushi", "--top", "3"]
    )
    assert cli._split(args.categories) == ["pizza", "sushi"] and args.top == 3
    args = parser.parse_args(["item", "--store", "x", "--match", "pizza", "--limit", "5"])
    assert (args.store, args.match, args.limit, args.urls) == ("x", "pizza", 5, [])
    args = parser.parse_args(["links", "london-eng", "--kind", "dish", "-f", "json"])
    assert cli._format(args) == "json"
    with pytest.raises(SystemExit):
        parser.parse_args(["links", "london-eng", "--kind", "shop"])
    with pytest.raises(SystemExit):
        parser.parse_args(["watch", STORE_UUID])  # --state is required


def test_store_command_prints_json(run):
    code, out, _, calls = run(["store", STORE_UUID, "--no-reviews"], [store_page()])
    data = json.loads(out)
    assert code == 0 and data["reviews"] == [] and len(data["items"]) == 3
    assert calls[0]["url"].startswith("https://www.ubereats.com/store/store/")


def test_store_command_skips_unknown_stores(run):
    code, out, err, _ = run(
        ["store", STORE_UUID, "-f", "csv", "--info"], [TargetNotFoundError("x")]
    )
    assert code == 1 and out == ""


def test_menu_command_filters(run):
    code, out, err, _ = run(["menu", STORE_UUID, "--available", "-f", "csv"], [store_page()])
    assert code == 0 and "Cheese Slice" not in out and "White Pizza" in out
    assert "2 items" in err


def test_item_command(run):
    code, out, _, calls = run(
        ["item", "--store", STORE_UUID, "-f", "csv"], [store_page(), item_page()]
    )
    assert code == 0 and "Choose a size" in out and len(calls) == 2
    with pytest.raises(SystemExit):
        run(["item"], [])


def test_listing_commands(run):
    code, out, err, calls = run(
        ["restaurants", "new-york-city", "--category", "pizza"], [category_page()]
    )
    assert code == 0 and "Goop Kitchen" in out and "2 stores" in err
    assert calls[0]["url"] == "https://www.ubereats.com/category/new-york-city/pizza"
    code, out, _, calls = run(
        ["dish", "new-york-city", "tacos", "-f", "csv", "-c", "gb"], [dish_page()]
    )
    assert "Crunchy Taco" in out
    assert calls[0]["url"] == "https://www.ubereats.com/gb/dish/new-york-city/tacos"


def test_sweep_and_links_commands(run):
    code, out, err, calls = run(
        ["sweep", "new-york-city", "--categories", "pizza", "-f", "json"],
        [category_page(), category_page()],
    )
    assert code == 0 and len(json.loads(out)) == 2 and len(calls) == 2
    code, out, _, _ = run(["links", "new-york-city", "--kind", "category"], [links_page()])
    assert "pizza" in out and "tacos" not in out


def test_watch_command(run, tmp_path):
    state = str(tmp_path / "menus.json")
    code, _, err, _ = run(["watch", STORE_UUID, "--state", state], [store_page()])
    assert code == 0 and "first run" in err
    code, _, err, _ = run(["watch", STORE_UUID, "--state", state], [store_page()])
    assert "0 menu changes" in err


def test_bad_input_and_sdk_errors(run):
    code, _, err, calls = run(["store", "pizza near me"], [])
    assert code == 1 and "error:" in err and calls == []

    class PaymentRequiredError(Exception):
        pass

    code, _, err, _ = run(["restaurants", "new-york-city"], [PaymentRequiredError("no credit")])
    assert code == 1 and "PaymentRequiredError" in err
    code, _, err, _ = run(["restaurants", "atlantis"], [TargetNotFoundError("404")])
    assert code == 1 and "links command" in err

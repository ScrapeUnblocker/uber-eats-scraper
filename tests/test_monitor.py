from __future__ import annotations

from dataclasses import replace

from conftest import store_page

from uber_eats_scraper import diff, parse_store, snapshot
from uber_eats_scraper.monitor import load_state, save_state


def _store():
    return parse_store(store_page())


def test_first_run_has_no_changes():
    assert diff(None, _store()) == []


def test_new_removed_price_and_stock_changes():
    before = _store()
    old = snapshot(before)
    cheese, white, slice_ = before.items
    after = replace(
        before,
        items=[
            replace(cheese, price=27.99),
            replace(white, price=38.0, sold_out=True),
            replace(slice_, uuid="new-item", title="Garlic Knots"),
        ],
    )
    changes = [(c.change, c.title, c.old_price, c.new_price) for c in diff(old, after)]
    assert changes == [
        ("price_down", "Cheese Pizza", 30.99, 27.99),
        ("price_up", "White Pizza", 36.0, 38.0),
        ("sold_out", "White Pizza", 36.0, 38.0),
        ("new", "Garlic Knots", None, 4.5),
        ("removed", "Cheese Slice", 4.5, None),
    ]


def test_back_in_stock():
    store = _store()
    old = snapshot(store)
    slice_ = store.items[2]
    assert slice_.sold_out
    after = replace(store, items=[*store.items[:2], replace(slice_, sold_out=False)])
    assert [c.change for c in diff(old, after)] == ["back"]


def test_partial_menus_do_not_report_removed_items():
    store = _store()
    old = snapshot(store)
    partial = replace(store, items=store.items[:1], menu_complete=False)
    assert diff(old, partial) == []


def test_state_file_round_trip(tmp_path):
    path = str(tmp_path / "sub" / "menus.json")
    assert load_state(path) == {"version": 1, "stores": {}}
    save_state(path, {"version": 1, "stores": {"x": snapshot(_store())}})
    assert load_state(path)["stores"]["x"]["name"].startswith("Bravo")

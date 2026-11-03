"""Menu price and availability monitoring: compare a store's menu with the last run."""

from __future__ import annotations

import json
import os
from typing import Any

from .models import MenuChange, Store

STATE_VERSION = 1


def snapshot(store: Store) -> dict[str, Any]:
    """What the monitor remembers about a store: name, currency and each item's price."""
    return {
        "name": store.name,
        "currency": store.currency,
        "menu_complete": store.menu_complete,
        "items": {
            item.uuid: {
                "title": item.title,
                "price": item.price,
                "sold_out": item.sold_out,
                "section": item.section,
            }
            for item in store.items
        },
    }


def diff(old: dict[str, Any] | None, store: Store) -> list[MenuChange]:
    """Menu changes between a previous :func:`snapshot` and the store as it is now.

    Items missing from a partial (grocery) menu are not reported as removed, since
    the page only shows the first shelves of such stores.
    """
    if not old:
        return []
    before: dict[str, Any] = old.get("items") or {}
    changes: list[MenuChange] = []

    def change(kind: str, uid: str, title: str, section: Any, old_price: Any, new_price: Any):
        changes.append(
            MenuChange(
                change=kind,
                store_name=store.name,
                title=title,
                item_uuid=uid,
                store_uuid=store.uuid,
                section=section,
                old_price=old_price,
                new_price=new_price,
                currency=store.currency,
            )
        )

    for item in store.items:
        prev = before.get(item.uuid)
        if prev is None:
            change("new", item.uuid, item.title, item.section, None, item.price)
            continue
        old_price = prev.get("price")
        if old_price is not None and item.price is not None and item.price != old_price:
            kind = "price_up" if item.price > old_price else "price_down"
            change(kind, item.uuid, item.title, item.section, old_price, item.price)
        if item.sold_out and not prev.get("sold_out"):
            change("sold_out", item.uuid, item.title, item.section, old_price, item.price)
        elif prev.get("sold_out") and not item.sold_out:
            change("back", item.uuid, item.title, item.section, old_price, item.price)
    if store.menu_complete and old.get("menu_complete", True):
        current = {item.uuid for item in store.items}
        for uid, prev in before.items():
            if uid not in current:
                change(
                    "removed",
                    uid,
                    prev.get("title") or "",
                    prev.get("section"),
                    prev.get("price"),
                    None,
                )
    return changes


def load_state(path: str) -> dict[str, Any]:
    if not os.path.exists(path):
        return {"version": STATE_VERSION, "stores": {}}
    with open(path, encoding="utf-8") as handle:
        state = json.load(handle)
    state.setdefault("stores", {})
    return state


def save_state(path: str, state: dict[str, Any]) -> None:
    folder = os.path.dirname(os.path.abspath(path))
    os.makedirs(folder, exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as handle:
        json.dump(state, handle, ensure_ascii=False, indent=1, sort_keys=True)
    os.replace(tmp, path)

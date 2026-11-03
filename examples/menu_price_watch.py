"""Watch stores' menus for price changes, new and removed items and sell-outs.

Run it on a schedule (cron, Task Scheduler, a CI job). The first run saves the menus;
later runs print what changed and append it to ``menu_changes.jsonl``.

    python examples/menu_price_watch.py stores.txt
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone

from uber_eats_scraper import UberEatsScraper


def main(stores_file: str, state: str = "menus.json", log: str = "menu_changes.jsonl") -> None:
    with open(stores_file, encoding="utf-8") as handle:
        stores = [line.strip() for line in handle if line.strip() and not line.startswith("#")]
    changes = UberEatsScraper().watch(stores, state_path=state)
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with open(log, "a", encoding="utf-8") as handle:
        for change in changes:
            handle.write(
                json.dumps({"seen_at": now, **change.to_dict()}, ensure_ascii=False) + "\n"
            )
    for c in changes:
        prices = f"{c.old_price} -> {c.new_price}" if c.change.startswith("price") else ""
        print(f"{c.change:<10} {c.store_name}: {c.title} {prices}")
    print(f"{len(changes)} changes across {len(stores)} stores")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("usage: menu_price_watch.py STORES.txt (one store URL per line)")
    main(sys.argv[1])

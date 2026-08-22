"""One-off Apify scrape: UK Grocery Price Matrix -> store_prices.

Usage:
  uv run python scripts/scrape_prices.py --dry-run          # start run, print raw rows, write nothing
  uv run python scripts/scrape_prices.py                    # scrape DEFAULT_ITEMS and upsert prices
  uv run python scripts/scrape_prices.py "oat milk" "eggs"  # scrape specific items

Cost note: roughly $1 per product across all six chains. Default list is the
five demo-critical items to stay inside a free-credit budget.
"""

import argparse
import os
import sys
import time
from datetime import datetime, timezone

import httpx
from sqlalchemy import insert, select

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app.db import get_engine, metadata, products, store_prices  # noqa: E402
from app.stores import RETAILERS  # noqa: E402

ACTOR = "studio-amba~uk-grocery-price-matrix"
APIFY = "https://api.apify.com/v2"
DEFAULT_ITEMS = [
    "lasagne sheets",
    "beef mince 500g",
    "chopped tomatoes",
    "cheddar 400g",
    "mozzarella",
]


def run_actor(token: str, queries: list[str]) -> list[dict]:
    payload = {"searchQueries": queries, "maxItemsPerSource": 3}
    r = httpx.post(
        f"{APIFY}/acts/{ACTOR}/runs", params={"token": token}, json=payload, timeout=30
    )
    r.raise_for_status()
    run = r.json()["data"]
    run_id, dataset_id = run["id"], run["defaultDatasetId"]
    print(f"run {run_id} started, waiting", end="", flush=True)
    deadline = time.time() + 600
    while time.time() < deadline:
        time.sleep(10)
        status = httpx.get(
            f"{APIFY}/actor-runs/{run_id}", params={"token": token}, timeout=30
        ).json()["data"]["status"]
        print(".", end="", flush=True)
        if status in ("SUCCEEDED", "FAILED", "ABORTED", "TIMED-OUT"):
            print(f" {status}")
            break
    items = httpx.get(
        f"{APIFY}/datasets/{dataset_id}/items",
        params={"token": token, "clean": "true"},
        timeout=60,
    ).json()
    return items


def normalize_retailer(value: str) -> str | None:
    v = (value or "").lower().replace("'", "").replace(" ", "")
    for r in RETAILERS:
        if r in v or v in r:
            return r
    return None


def pick(row: dict, *candidates: str):
    lowered = {k.lower(): v for k, v in row.items()}
    for c in candidates:
        if c.lower() in lowered and lowered[c.lower()] is not None:
            return lowered[c.lower()]
    return None


def upsert(query: str, rows: list[dict]) -> int:
    # Multiple candidates come back per retailer (multipacks, premium ranges,
    # ready meals). The base product is reliably the cheapest priced candidate.
    best: dict[str, dict] = {}
    for row in rows:
        retailer = normalize_retailer(str(pick(row, "retailer", "source", "store")))
        price = pick(row, "price", "regularPrice", "regular_price")
        if retailer is None or price is None:
            continue
        if retailer not in best or price < pick(best[retailer], "price", "regularPrice"):
            best[retailer] = row

    engine = get_engine()
    metadata.create_all(engine)
    with engine.begin() as conn:
        pid = conn.execute(
            select(products.c.id).where(products.c.name == query)
        ).scalar()
        if pid is None:
            pid = conn.execute(insert(products).values(name=query)).inserted_primary_key[0]
        for retailer, row in best.items():
            conn.execute(store_prices.delete().where(
                (store_prices.c.product_id == pid) & (store_prices.c.retailer == retailer)
            ))
            conn.execute(insert(store_prices).values(
                product_id=pid,
                retailer=retailer,
                price=float(pick(row, "price", "regularPrice")),
                promo_price=pick(row, "promoPrice", "promo_price", "promotionalPrice"),
                fetched_at=datetime.now(timezone.utc),
            ))
            print(f"  {retailer}: {pick(row, 'price', 'regularPrice')} "
                  f"({str(pick(row, 'productName', 'name'))[:50]})")
    return len(best)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("items", nargs="*", default=None)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--from-file", help="reprocess a saved scrape_raw.json instead of running the actor")
    args = parser.parse_args()
    queries = args.items or DEFAULT_ITEMS

    import json
    if args.from_file:
        rows = json.load(open(args.from_file))
    else:
        token = os.getenv("APIFY_TOKEN")
        if not token:
            sys.exit("APIFY_TOKEN not set")
        rows = run_actor(token, queries)
        with open("scrape_raw.json", "w") as f:
            json.dump(rows, f, indent=1)
        print("raw rows saved to scrape_raw.json")
    print(f"{len(rows)} rows")
    if args.dry_run:
        for row in rows[:3]:
            print(row)
        return

    by_query: dict[str, list[dict]] = {}
    for row in rows:
        q = pick(row, "query", "searchQuery", "search_term") or ""
        best = next((x for x in queries if x.lower() in str(q).lower() or str(q).lower() in x.lower()), None)
        if best:
            by_query.setdefault(best, []).append(row)
    total = 0
    for query, group in by_query.items():
        n = upsert(query, group)
        print(f"{query}: {n} retailer prices")
        total += n
    print(f"done: {total} prices written")


if __name__ == "__main__":
    main()

import difflib

from sqlalchemy import select

from app.db import get_engine, products, store_prices
from app.stores import RETAILERS


def _normalize(name: str) -> str:
    return name.strip().lower()


def _score(query: str, name: str) -> float:
    ratio = difflib.SequenceMatcher(None, query, name).ratio()
    if query in name or name in query:
        ratio = max(ratio, 0.61)
    return ratio


def lookup(items: list[str]) -> dict:
    with get_engine().connect() as conn:
        rows = conn.execute(select(products.c.id, products.c.name)).all()
        by_norm = {_normalize(name): (pid, name) for pid, name in rows}
        all_names = list(by_norm)

        matches = []
        unmatched = []
        for query in items:
            norm = _normalize(query)
            key = max(all_names, key=lambda n: _score(norm, n), default=None) if norm else None
            if key is None or _score(norm, key) < 0.6:
                unmatched.append(query)
            else:
                matches.append((query, *by_norm[key]))

        prices_by_pid: dict[int, dict[str, float]] = {}
        if matches:
            price_rows = conn.execute(
                select(
                    store_prices.c.product_id, store_prices.c.retailer, store_prices.c.price
                ).where(store_prices.c.product_id.in_({pid for _, pid, _ in matches}))
            ).all()
            for pid, retailer, price in price_rows:
                prices_by_pid.setdefault(pid, {})[retailer] = price

    matched = [
        {"query": query, "product_name": product_name, "prices": prices_by_pid.get(pid, {})}
        for query, pid, product_name in matches
    ]

    totals: dict[str, float | None] = {}
    for retailer in RETAILERS:
        if all(retailer in row["prices"] for row in matched):
            totals[retailer] = round(sum(row["prices"][retailer] for row in matched), 2)
        else:
            totals[retailer] = None

    return {"items": matched, "totals": totals, "unmatched": unmatched}

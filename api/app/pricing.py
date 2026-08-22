import difflib

from sqlalchemy import select

from app.db import get_engine, products, store_prices

RETAILERS = ["tesco", "sainsburys", "asda", "morrisons", "waitrose", "aldi"]


def _normalize(name: str) -> str:
    return name.strip().lower()


def lookup(items: list[str]) -> dict:
    engine = get_engine()
    with engine.connect() as conn:
        rows = conn.execute(select(products.c.id, products.c.name)).all()
        by_norm = {_normalize(name): (pid, name) for pid, name in rows}
        all_names = list(by_norm)

        matched = []
        unmatched = []
        for query in items:
            norm = _normalize(query)
            if norm in by_norm:
                key = norm
            else:
                close = difflib.get_close_matches(norm, all_names, n=1, cutoff=0.6)
                key = close[0] if close else None
            if key is None and norm:
                candidates = [n for n in all_names if norm in n or n in norm]
                if candidates:
                    key = max(
                        candidates,
                        key=lambda n: difflib.SequenceMatcher(None, norm, n).ratio(),
                    )
            if key is None:
                unmatched.append(query)
                continue
            pid, product_name = by_norm[key]
            price_rows = conn.execute(
                select(store_prices.c.retailer, store_prices.c.price).where(
                    store_prices.c.product_id == pid
                )
            ).all()
            matched.append(
                {
                    "query": query,
                    "product_name": product_name,
                    "prices": {retailer: price for retailer, price in price_rows},
                }
            )

    totals: dict[str, float | None] = {}
    for retailer in RETAILERS:
        if all(retailer in row["prices"] for row in matched):
            totals[retailer] = round(sum(row["prices"][retailer] for row in matched), 2)
        else:
            totals[retailer] = None

    return {"items": matched, "totals": totals, "unmatched": unmatched}

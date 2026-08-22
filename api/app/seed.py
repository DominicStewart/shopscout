from datetime import datetime, timezone

from sqlalchemy import delete, insert

from app.db import get_engine, metadata, products, store_prices

SEED = {
  "lasagne sheets":    {"tesco": 1.10, "sainsburys": 1.15, "asda": 0.98, "morrisons": 1.05, "waitrose": 1.60, "aldi": 0.89},
  "beef mince 500g":   {"tesco": 3.49, "sainsburys": 3.65, "asda": 3.28, "morrisons": 3.39, "waitrose": 4.50, "aldi": 2.99},
  "veggie mince 500g": {"tesco": 2.50, "sainsburys": 2.75, "asda": 2.35, "morrisons": 2.48, "waitrose": 3.20, "aldi": 2.19},
  "chopped tomatoes":  {"tesco": 0.52, "sainsburys": 0.55, "asda": 0.47, "morrisons": 0.49, "waitrose": 0.85, "aldi": 0.41},
  "passata":           {"tesco": 0.75, "sainsburys": 0.80, "asda": 0.62, "morrisons": 0.69, "waitrose": 1.10, "aldi": 0.55},
  "onions 1kg":        {"tesco": 0.95, "sainsburys": 1.00, "asda": 0.89, "morrisons": 0.92, "waitrose": 1.30, "aldi": 0.79},
  "garlic":            {"tesco": 0.79, "sainsburys": 0.85, "asda": 0.69, "morrisons": 0.75, "waitrose": 1.05, "aldi": 0.59},
  "cheddar 400g":      {"tesco": 2.85, "sainsburys": 3.00, "asda": 2.68, "morrisons": 2.75, "waitrose": 3.90, "aldi": 2.49},
  "mozzarella":        {"tesco": 0.95, "sainsburys": 1.00, "asda": 0.87, "morrisons": 0.90, "waitrose": 1.40, "aldi": 0.75},
  "milk 2 pints":      {"tesco": 1.20, "sainsburys": 1.20, "asda": 1.18, "morrisons": 1.20, "waitrose": 1.35, "aldi": 1.15},
  "butter 250g":       {"tesco": 1.99, "sainsburys": 2.10, "asda": 1.89, "morrisons": 1.95, "waitrose": 2.60, "aldi": 1.79},
  "plain flour 1kg":   {"tesco": 0.85, "sainsburys": 0.90, "asda": 0.78, "morrisons": 0.80, "waitrose": 1.20, "aldi": 0.65},
  "olive oil 500ml":   {"tesco": 4.50, "sainsburys": 4.75, "asda": 4.20, "morrisons": 4.35, "waitrose": 5.80, "aldi": 3.99},
  "eggs 12":           {"tesco": 2.90, "sainsburys": 3.05, "asda": 2.75, "morrisons": 2.85, "waitrose": 3.80, "aldi": 2.59},
  "bread white loaf":  {"tesco": 0.85, "sainsburys": 0.90, "asda": 0.75, "morrisons": 0.79, "waitrose": 1.25, "aldi": 0.69},
  "bananas 1kg":       {"tesco": 1.15, "sainsburys": 1.17, "asda": 1.12, "morrisons": 1.14, "waitrose": 1.35, "aldi": 1.09},
  "penne pasta 500g":  {"tesco": 0.75, "sainsburys": 0.80, "asda": 0.69, "morrisons": 0.72, "waitrose": 1.10, "aldi": 0.59},
  "basmati rice 1kg":  {"tesco": 1.85, "sainsburys": 1.95, "asda": 1.75, "morrisons": 1.80, "waitrose": 2.50, "aldi": 1.65},
  "chicken breast 600g": {"tesco": 4.25, "sainsburys": 4.40, "asda": 3.99, "morrisons": 4.10, "waitrose": 5.50, "aldi": 3.79},
  "tea bags 80":       {"tesco": 2.49, "sainsburys": 2.60, "asda": 2.30, "morrisons": 2.40, "waitrose": 3.10, "aldi": 1.99},
}


def load():
    engine = get_engine()
    metadata.create_all(engine)
    now = datetime.now(timezone.utc)
    with engine.begin() as conn:
        conn.execute(delete(store_prices))
        conn.execute(delete(products))
        for name, by_retailer in SEED.items():
            product_id = conn.execute(
                insert(products).values(name=name)
            ).inserted_primary_key[0]
            conn.execute(
                insert(store_prices),
                [
                    {
                        "product_id": product_id,
                        "retailer": retailer,
                        "price": price,
                        "promo_price": None,
                        "fetched_at": now,
                    }
                    for retailer, price in by_retailer.items()
                ],
            )


if __name__ == "__main__":
    load()
    print(f"seeded {len(SEED)} products")

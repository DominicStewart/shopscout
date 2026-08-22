import difflib
from dataclasses import asdict
from datetime import datetime, timezone

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy import select

from app import geo, pricing
from app.db import get_engine, metadata, shopping_lists
from app.optimizer import build_plans
from app.stores import STORES


class LookupRequest(BaseModel):
    items: list[str]


class SaveListRequest(BaseModel):
    device_id: str
    name: str
    items: list[str]
    plan: dict | None = None


class PlanRequest(BaseModel):
    items: list[str]
    time_value_per_hour: float = 12.0
    lat: float | None = None
    lng: float | None = None


app = FastAPI(title="shopscout-api")
metadata.create_all(get_engine())
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.post("/prices/lookup")
def prices_lookup(req: LookupRequest):
    return pricing.lookup(req.items)


@app.get("/stores")
def stores():
    return STORES


@app.get("/stores/nearby")
def stores_nearby(lat: float, lng: float):
    return geo.nearby_stores(lat, lng)


@app.post("/lists")
def save_list(req: SaveListRequest):
    now = datetime.now(timezone.utc)
    with get_engine().begin() as conn:
        existing = conn.execute(
            select(shopping_lists.c.id).where(
                (shopping_lists.c.device_id == req.device_id)
                & (shopping_lists.c.name == req.name.strip().lower())
            )
        ).scalar()
        values = {"items": req.items, "plan": req.plan, "updated_at": now}
        if existing:
            conn.execute(
                shopping_lists.update().where(shopping_lists.c.id == existing).values(**values)
            )
        else:
            conn.execute(
                shopping_lists.insert().values(
                    device_id=req.device_id, name=req.name.strip().lower(), **values
                )
            )
    return {"ok": True, "name": req.name.strip().lower(), "item_count": len(req.items)}


@app.get("/lists")
def get_lists(device_id: str):
    with get_engine().connect() as conn:
        rows = conn.execute(
            select(shopping_lists.c.name, shopping_lists.c["items"], shopping_lists.c.updated_at)
            .where(shopping_lists.c.device_id == device_id)
            .order_by(shopping_lists.c.updated_at.desc())
        ).all()
    return [
        {"name": name, "item_count": len(items), "updated_at": str(updated)}
        for name, items, updated in rows
    ]


@app.get("/lists/one")
def get_list(device_id: str, name: str):
    with get_engine().connect() as conn:
        rows = conn.execute(
            select(shopping_lists.c.name, shopping_lists.c["items"], shopping_lists.c.plan)
            .where(shopping_lists.c.device_id == device_id)
        ).all()
    if not rows:
        raise HTTPException(404, "no saved lists for this device")
    names = [r[0] for r in rows]
    target = name.strip().lower()
    match = target if target in names else next(
        iter(difflib.get_close_matches(target, names, n=1, cutoff=0.5)), None
    )
    if match is None:
        raise HTTPException(404, f"no list named '{name}'; saved lists: {names}")
    row = next(r for r in rows if r[0] == match)
    return {"name": row[0], "items": row[1], "plan": row[2]}


@app.post("/plan")
def plan(req: PlanRequest):
    data = pricing.lookup(req.items)
    prices_by_item = {row["product_name"]: row["prices"] for row in data["items"]}
    travel = geo.travel_map(req.lat, req.lng)
    plans = build_plans(prices_by_item, travel, time_value_per_hour=req.time_value_per_hour)
    return {
        "plans": [asdict(p) for p in plans],
        "recommended_index": 0,
        "unmatched": data["unmatched"],
    }

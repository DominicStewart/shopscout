from dataclasses import asdict

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app import pricing
from app.optimizer import build_plans
from app.stores import STORES, TRAVEL


class LookupRequest(BaseModel):
    items: list[str]


class PlanRequest(BaseModel):
    items: list[str]
    time_value_per_hour: float = 12.0


app = FastAPI(title="shopscout-api")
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


@app.post("/plan")
def plan(req: PlanRequest):
    data = pricing.lookup(req.items)
    prices_by_item = {row["product_name"]: row["prices"] for row in data["items"]}
    plans = build_plans(prices_by_item, TRAVEL, time_value_per_hour=req.time_value_per_hour)
    return {
        "plans": [asdict(p) for p in plans],
        "recommended_index": 0,
        "unmatched": data["unmatched"],
    }

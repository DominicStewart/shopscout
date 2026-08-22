import os

import httpx
from pipecat.services.llm_service import FunctionCallParams

from judge import judge_plans

API = os.getenv("API_BASE_URL", "http://localhost:8080")
_http = httpx.AsyncClient(timeout=8)


def make_tools(rtvi, location: dict | None = None):
    basket: list[str] = []

    async def _post(path: str, payload: dict, timeout: float = 8) -> dict:
        r = await _http.post(f"{API}{path}", json=payload, timeout=timeout)
        r.raise_for_status()
        return r.json()

    async def _reprice() -> dict:
        data = await _post("/prices/lookup", {"items": basket})
        await rtvi.send_server_message({"type": "basket_updated", **data})
        return data

    async def add_items(params: FunctionCallParams, items: list[str]):
        """Add items to the shopping basket.

        Args:
            items: plain item names, e.g. ["beef mince", "lasagne sheets"].
        """
        try:
            seen = {b.lower() for b in basket}
            basket.extend(i for i in items if i.lower() not in seen)
            data = await _reprice()
            await params.result_callback({"basket": basket, "totals": data["totals"],
                                          "unmatched": data["unmatched"]})
        except Exception as e:
            await params.result_callback({"error": str(e)})

    async def remove_item(params: FunctionCallParams, item: str):
        """Remove one item from the basket by name.

        Args:
            item: the item name to remove, e.g. "beef mince".
        """
        try:
            basket[:] = [b for b in basket if b.lower() != item.lower()]
            data = await _reprice()
            await params.result_callback({"basket": basket, "totals": data["totals"]})
        except Exception as e:
            await params.result_callback({"error": str(e)})

    async def price_basket(params: FunctionCallParams):
        """Price the current basket across all supermarkets."""
        try:
            data = await _reprice()
            await params.result_callback(data["totals"])
        except Exception as e:
            await params.result_callback({"error": str(e)})

    async def plan_trip(params: FunctionCallParams, time_value_per_hour: float = 12.0):
        """Recommend which store or pair of stores to visit, weighing basket cost against travel time.

        Args:
            time_value_per_hour: how much the user values an hour, in pounds.
        """
        try:
            data = await _post("/plan", {"items": basket,
                                         "time_value_per_hour": time_value_per_hour,
                                         **(location or {})}, timeout=25)
            if data["plans"]:
                try:
                    data.update(await judge_plans(data["plans"], time_value_per_hour))
                except Exception:
                    pass
            await rtvi.send_server_message({"type": "plan_updated", **data,
                                            "time_value_per_hour": time_value_per_hour})
            await params.result_callback({
                "plans": data["plans"][:2],
                "recommended_index": data["recommended_index"],
                "rationale": data.get("rationale"),
            })
        except Exception as e:
            await params.result_callback({"error": str(e)})

    def reset_basket():
        basket.clear()

    async def warm_stores():
        """Pre-warm the api's nearby-store cache so the first plan_trip is fast."""
        if location:
            try:
                await _http.get(f"{API}/stores/nearby", params=location, timeout=25)
            except Exception:
                pass

    return [add_items, remove_item, price_basket, plan_trip], reset_basket, warm_stores

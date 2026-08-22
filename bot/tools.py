import os

import httpx
from pipecat.services.llm_service import FunctionCallParams

API = os.getenv("API_BASE_URL", "http://localhost:8080")
_basket: list[str] = []


def make_tools(rtvi):
    async def _send(msg: dict):
        await rtvi.send_server_message(msg)

    async def _priced():
        async with httpx.AsyncClient(timeout=8) as c:
            r = await c.post(f"{API}/prices/lookup", json={"items": _basket})
            r.raise_for_status()
            return r.json()

    async def add_items(params: FunctionCallParams, items: list[str]):
        """Add items to the shopping basket.

        Args:
            items: plain item names, e.g. ["beef mince", "lasagne sheets"].
        """
        try:
            _basket.extend(i for i in items if i.lower() not in [b.lower() for b in _basket])
            data = await _priced()
            await _send({"type": "basket_updated", **data})
            await params.result_callback({"basket": _basket, "totals": data["totals"],
                                          "unmatched": data["unmatched"]})
        except Exception as e:
            await params.result_callback({"error": str(e)})

    async def remove_item(params: FunctionCallParams, item: str):
        """Remove one item from the basket by name.

        Args:
            item: the item name to remove, e.g. "beef mince".
        """
        try:
            _basket[:] = [b for b in _basket if b.lower() != item.lower()]
            data = await _priced()
            await _send({"type": "basket_updated", **data})
            await params.result_callback({"basket": _basket, "totals": data["totals"]})
        except Exception as e:
            await params.result_callback({"error": str(e)})

    async def price_basket(params: FunctionCallParams):
        """Price the current basket across all supermarkets."""
        try:
            data = await _priced()
            await _send({"type": "basket_updated", **data})
            await params.result_callback(data["totals"])
        except Exception as e:
            await params.result_callback({"error": str(e)})

    async def plan_trip(params: FunctionCallParams, time_value_per_hour: float = 12.0):
        """Recommend which store or pair of stores to visit, weighing basket cost against travel time.

        Args:
            time_value_per_hour: how much the user values an hour, in pounds.
        """
        try:
            async with httpx.AsyncClient(timeout=8) as c:
                r = await c.post(f"{API}/plan", json={"items": _basket,
                                                      "time_value_per_hour": time_value_per_hour})
                r.raise_for_status()
                data = r.json()
            await _send({"type": "plan_updated", **data})
            await params.result_callback(data["plans"][:2])
        except Exception as e:
            await params.result_callback({"error": str(e)})

    return [add_items, remove_item, price_basket, plan_trip]

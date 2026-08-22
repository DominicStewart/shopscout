import json
import os

import httpx
from pipecat.services.llm_service import FunctionCallParams

from camera import frame_to_jpeg
from judge import _get_client, judge_plans

API = os.getenv("API_BASE_URL", "http://localhost:8080")
_http = httpx.AsyncClient(timeout=8)


DEFAULT_RATE = 12.0


def make_tools(rtvi, location: dict | None = None, device_id: str = "default-device",
               frame_cache=None):
    basket: list[str] = []
    last_plan: dict = {}
    session_rate: list[float | None] = [None]  # spoken > loaded list > DEFAULT_RATE

    async def _post(path: str, payload: dict, timeout: float = 8) -> dict:
        r = await _http.post(f"{API}{path}", json=payload, timeout=timeout)
        r.raise_for_status()
        return r.json()

    async def _reprice(extra: dict | None = None) -> dict:
        data = await _post("/prices/lookup", {"items": basket})
        await rtvi.send_server_message({"type": "basket_updated", **data, **(extra or {})})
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

    async def plan_trip(params: FunctionCallParams, time_value_per_hour: float | None = None):
        """Recommend which store or pair of stores to visit, weighing basket cost against travel time.

        Args:
            time_value_per_hour: how much the user values an hour, in pounds. Only pass
                this when the user has stated a rate; omit it otherwise.
        """
        try:
            if time_value_per_hour is not None:
                session_rate[0] = time_value_per_hour
            rate = session_rate[0] or DEFAULT_RATE
            data = await _post("/plan", {"items": basket,
                                         "time_value_per_hour": rate,
                                         **(location or {})}, timeout=25)
            if data["plans"]:
                try:
                    data.update(await judge_plans(data["plans"], rate))
                except Exception:
                    pass
                last_plan.clear()
                last_plan.update(data["plans"][data["recommended_index"]])
            await rtvi.send_server_message({"type": "plan_updated", **data,
                                            "time_value_per_hour": rate})
            await params.result_callback({
                "plans": data["plans"][:2],
                "recommended_index": data["recommended_index"],
                "rationale": data.get("rationale"),
            })
        except Exception as e:
            await params.result_callback({"error": str(e)})

    async def save_list(params: FunctionCallParams, name: str):
        """Save the current basket (and latest recommended plan) as a named shopping list.

        Args:
            name: what to call the list, e.g. "weekly shop".
        """
        try:
            data = await _post("/lists", {"device_id": device_id, "name": name,
                                          "items": basket,
                                          "plan": last_plan or None,
                                          "time_value_per_hour": session_rate[0]})
            await params.result_callback(data)
        except Exception as e:
            await params.result_callback({"error": str(e)})

    async def load_list(params: FunctionCallParams, name: str):
        """Load a previously saved shopping list into the basket, replacing its contents.

        Args:
            name: the saved list's name, e.g. "weekly shop".
        """
        try:
            r = await _http.get(f"{API}/lists/one",
                                params={"device_id": device_id, "name": name})
            if r.status_code == 404:
                await params.result_callback(r.json())
                return
            r.raise_for_status()
            saved = r.json()
            basket[:] = saved["items"]
            if saved.get("time_value_per_hour"):
                session_rate[0] = saved["time_value_per_hour"]
            data = await _reprice(
                {"time_value_per_hour": session_rate[0]} if session_rate[0] else None
            )
            await params.result_callback({"loaded": saved["name"], "basket": basket,
                                          "totals": data["totals"]})
        except Exception as e:
            await params.result_callback({"error": str(e)})

    async def list_saved_lists(params: FunctionCallParams):
        """Name the shopping lists the user has saved before."""
        try:
            r = await _http.get(f"{API}/lists", params={"device_id": device_id})
            r.raise_for_status()
            await params.result_callback(r.json())
        except Exception as e:
            await params.result_callback({"error": str(e)})

    async def read_list_from_camera(params: FunctionCallParams):
        """Read the shopping list the user is holding up to the camera.

        Returns the item names it can read; add them with add_items afterwards.
        """
        try:
            frame = frame_cache.latest if frame_cache else None
            if frame is None:
                await params.result_callback(
                    {"error": "no camera frame yet; ask the user to hold the list up"}
                )
                return
            from google.genai import types
            resp = await _get_client().aio.models.generate_content(
                model=os.getenv("GEMINI_JUDGE_MODEL", "gemini-3.7-flash"),
                contents=[
                    types.Part.from_bytes(data=frame_to_jpeg(frame), mime_type="image/jpeg"),
                    "Read the handwritten or printed shopping list in this image. "
                    "Reply with a JSON array of plain grocery item names, nothing else. "
                    "Reply with [] if there is no readable list.",
                ],
                config=types.GenerateContentConfig(response_mime_type="application/json"),
            )
            await params.result_callback({"items_read": json.loads(resp.text)})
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

    tools = [add_items, remove_item, price_basket, plan_trip,
             save_list, load_list, list_saved_lists]
    if frame_cache is not None:
        tools.append(read_list_from_camera)
    return tools, reset_basket, warm_stores

import json
import os

from google import genai
from google.genai import types
from pydantic import BaseModel


class Verdict(BaseModel):
    recommended_index: int
    rationale: str


_client = None


def _get_client():
    global _client
    if _client is None:
        _client = genai.Client(api_key=os.getenv("GOOGLE_API_KEY"))
    return _client


async def judge_plans(plans: list[dict], time_value_per_hour: float) -> dict:
    """Pick the best plan with Gemini 3.7 Flash and explain why in one sentence.

    The optimizer computes the numbers; the judge only chooses among them and
    writes the rationale. Falls back to the optimizer's own ranking on error.
    """
    prompt = (
        "You are the trip judge for a grocery shopping copilot. The optimizer "
        "computed these candidate shopping plans (already sorted by effective "
        f"cost, which prices travel time at {time_value_per_hour} pounds per "
        "hour):\n"
        f"{json.dumps(plans)}\n"
        "Pick the plan a sensible UK shopper should choose. Prefer the lowest "
        "effective cost, but break near-ties (within about 50p) toward fewer "
        "stores and less travel. Reply with the plan index and one short "
        "spoken-style sentence of rationale that quotes the key numbers."
    )
    resp = await _get_client().aio.models.generate_content(
        model=os.getenv("GEMINI_JUDGE_MODEL", "gemini-3.7-flash"),
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=Verdict,
        ),
    )
    verdict = Verdict.model_validate_json(resp.text)
    if not 0 <= verdict.recommended_index < len(plans):
        verdict.recommended_index = 0
    return {
        "recommended_index": verdict.recommended_index,
        "rationale": verdict.rationale,
    }

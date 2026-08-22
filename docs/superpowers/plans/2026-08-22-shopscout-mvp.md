# Shopscout 3-Hour MVP Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A voice-and-video shopping copilot: talk to it or show it a shopping list on camera, and it prices your basket across six UK supermarkets and recommends where to shop, weighing savings against travel time.

**Architecture:** Three pieces. `bot/` is a Pipecat pipeline (Daily transport, Gemini 3.7 Flash Live speech-to-speech with 1fps camera in) whose tools are thin HTTP calls. `api/` is FastAPI owning prices (DB cache), hardcoded demo stores, and a deterministic optimizer. `web/` is a Vite React SPA joined to the Daily call, rendering a live basket matrix and plan card from RTVI server messages.

**Tech Stack:** Python 3.12 + uv, pipecat-ai (daily + google extras), FastAPI + SQLAlchemy (SQLite default, Supabase Postgres via `DATABASE_URL` swap), httpx, Vite + React + TS, `@pipecat-ai/client-js` / `client-react` / `daily-transport`.

**Spec:** `docs/superpowers/specs/2026-08-22-shopscout-design.md` (sections 10-scope amended: saved lists, SerpApi, live Places/Routes, PCC deploy, Apify live scrape are STRETCH, listed at the bottom).

## Global Constraints

- Deadline discipline: at 4:30 PM stop feature work regardless of position in this plan; jump to Task 8 (submission artifacts).
- Model: Gemini 3.7 Flash Live variant, id read from env `GEMINI_MODEL` (resolved in Task 2 checkpoint; never hardcode elsewhere).
- Gemini narrates, code computes: no arithmetic in prompts; all numbers originate from api responses.
- Repo is public with MIT license; secrets only in `.env` files (gitignored); `.env.example` documents every var.
- Env names: `GOOGLE_API_KEY`, `GEMINI_MODEL`, `DAILY_API_KEY`, `API_BASE_URL`, `DATABASE_URL`, `VITE_API_BASE_URL`.
- Retailer enum everywhere: `tesco`, `sainsburys`, `asda`, `morrisons`, `waitrose`, `aldi`.
- No em dashes in any user-facing copy or docs.

---

### Task 1: Repo scaffold (target 10 min, done by ~2:00)

**Files:**
- Create: `LICENSE` (MIT, 2026, Dominic Stewart), `.gitignore`, `README.md` (stub: name + one-liner, filled in Task 8), `.env.example`
- Create: `api/pyproject.toml`, `api/app/__init__.py`
- Create: `bot/pyproject.toml`
- Create: `web/` via Vite scaffold

**Interfaces:**
- Produces: repo layout every later task assumes; uv envs for `api/` and `bot/`; runnable Vite app.

- [ ] **Step 1: Scaffold**

```bash
cd ~/shopscout && git checkout -b feat/mvp
printf 'node_modules/\n.env\n__pycache__/\n*.sqlite\n.venv/\ndist/\n' > .gitignore
cd api && uv init --name shopscout-api --python 3.12 && uv add fastapi 'uvicorn[standard]' sqlalchemy httpx pytest && mkdir -p app tests
cd ../bot && uv init --name shopscout-bot --python 3.12 && uv add 'pipecat-ai[daily,google]' httpx python-dotenv
cd .. && npm create vite@latest web -- --template react-ts && cd web && npm i && npm i @pipecat-ai/client-js @pipecat-ai/client-react @pipecat-ai/daily-transport
```

- [ ] **Step 2: LICENSE (MIT), README stub, .env.example listing all six env vars with comments**
- [ ] **Step 3: Commit**

```bash
git add -A && git commit -m "chore: scaffold api, bot, web"
```

### Task 2: Talking bot + model checkpoint zero (target 35 min, done by ~2:35)

**Files:**
- Create: `bot/bot.py`, `bot/.env`

**Interfaces:**
- Produces: `run_bot(transport, runner_args)`; a Gemini Live conversation in a Daily room; camera frames flowing to Gemini.

- [ ] **Step 1: Checkpoint zero, resolve the Live model id**

Open AI Studio model list (or `curl -s "https://generativelanguage.googleapis.com/v1beta/models?key=$GOOGLE_API_KEY" | grep -i -A2 'flash.*live\|live.*flash'`). Pick the Gemini 3.7 Flash Live/native-audio id; set `GEMINI_MODEL` in `bot/.env`. **If no Live variant exists:** fall back to cascaded pipeline (add `deepgram` + `cartesia` extras or Google STT/TTS, `GoogleLLMService` with `gemini-3.7-flash`); the rest of this plan is unchanged since tools and RTVI sit LLM-agnostic in the pipeline.

- [ ] **Step 2: Write `bot/bot.py`**

```python
import os
from dotenv import load_dotenv
from pipecat.audio.vad.silero import SileroVADAnalyzer
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.runner import PipelineRunner
from pipecat.pipeline.task import PipelineParams, PipelineTask
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.aggregators.llm_response_universal import LLMContextAggregatorPair
from pipecat.processors.frameworks.rtvi import RTVIConfig, RTVIObserver, RTVIProcessor
from pipecat.runner.types import RunnerArguments
from pipecat.runner.utils import create_transport, maybe_capture_participant_camera
from pipecat.services.google.gemini_live import GeminiLiveLLMService
from pipecat.transports.daily.transport import DailyParams

load_dotenv()

SYSTEM_PROMPT = """You are Shopscout, a friendly UK grocery shopping copilot on a video call.
The user builds a shopping basket by talking or by holding a written list, recipe, or product up to the camera.
Rules:
- When the user mentions items, or you can read items from the camera, call add_items with plain item names.
- Never guess or compute prices, totals, or savings yourself. Always call price_basket or plan_trip and only speak numbers from their results.
- Keep replies to one or two short sentences; the on-screen panel shows the details.
- When reading a list from camera, confirm the items you read before pricing.
- If a tool returns an error, say so briefly and carry on."""

rtvi = RTVIProcessor(config=RTVIConfig(config=[]))

async def run_bot(transport, runner_args: RunnerArguments):
    from tools import make_tools  # Task 5; returns [] until then
    llm = GeminiLiveLLMService(
        api_key=os.getenv("GOOGLE_API_KEY"),
        settings=GeminiLiveLLMService.Settings(
            model=os.getenv("GEMINI_MODEL"),
            voice="Puck",
            system_instruction=SYSTEM_PROMPT,
        ),
    )
    context = LLMContext(tools=make_tools(rtvi))
    agg = LLMContextAggregatorPair(context)
    pipeline = Pipeline([
        transport.input(), rtvi, agg.user(), llm, transport.output(), agg.assistant(),
    ])
    task = PipelineTask(pipeline, params=PipelineParams(allow_interruptions=True),
                        observers=[RTVIObserver(rtvi)])

    @transport.event_handler("on_client_connected")
    async def on_client_connected(transport, client):
        await maybe_capture_participant_camera(transport, client, framerate=1)

    await PipelineRunner().run(task)

async def bot(runner_args: RunnerArguments):
    transport_params = {
        "daily": lambda: DailyParams(
            audio_in_enabled=True, audio_out_enabled=True,
            video_in_enabled=True,
            vad_analyzer=SileroVADAnalyzer(),
        ),
    }
    transport = await create_transport(runner_args, transport_params)
    await run_bot(transport, runner_args)

if __name__ == "__main__":
    from pipecat.runner.run import main
    main()
```

Also create `bot/tools.py` with a temporary `def make_tools(rtvi): return []` so this runs before Task 5.

If any import errors (these names track current Pipecat docs but the library moves): `uv run python -c "import pipecat; print(pipecat.__version__)"` and grep the installed package (`uv run python -c "import pipecat, pathlib; print(pathlib.Path(pipecat.__file__).parent)"`) for the right module path. Do not burn more than 10 min; the quickstart example in the pipecat repo is the tiebreaker.

- [ ] **Step 3: Run and talk to it**

`cd bot && uv run bot.py -t daily` (needs `DAILY_API_KEY` in `bot/.env`; runner prints a Daily room URL). Join in browser, confirm two-way speech and that saying "what can you see?" while showing the camera something gets a grounded answer (proves video-in).

- [ ] **Step 4: Commit** `git add -A && git commit -m "feat: talking Gemini Live bot with camera-in"`

### Task 3: DB schema + seed prices (target 15 min, done by ~2:50)

**Files:**
- Create: `api/app/db.py`, `api/app/seed.py`

**Interfaces:**
- Produces: `get_engine()` (SQLAlchemy engine from `DATABASE_URL`, default `sqlite:///shopscout.sqlite`); tables `products(id, name)`, `store_prices(id, product_id, retailer, price, promo_price, fetched_at)`; `python -m app.seed` idempotently loads SEED.
- Seed dict shape consumed by Task 4: `SEED: dict[str, dict[str, float]]` item name -> retailer -> price.

- [ ] **Step 1: Write `db.py`** (SQLAlchemy Core: `metadata`, two `Table`s as above, `get_engine()` reading `DATABASE_URL`, `metadata.create_all(engine)` on import of seed).

- [ ] **Step 2: Write `seed.py` with real seed content**

```python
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
```

Seed data note for README and pitch: prices are demo-seeded at realistic Aug 2026 levels; the production path is the Apify scrape (stretch S5).

- [ ] **Step 3: Run `uv run python -m app.seed` twice** (second run proves idempotent: upsert or delete-and-reload).
- [ ] **Step 4: Commit** `git commit -am "feat: price cache schema and seeded demo prices"`

### Task 4: API, optimizer TDD (target 35 min, done by ~3:25)

**Files:**
- Create: `api/app/optimizer.py`, `api/tests/test_optimizer.py`, `api/app/pricing.py`, `api/app/stores.py`, `api/app/main.py`

**Interfaces:**
- Produces (consumed by bot Task 5 and web Task 6):
  - `POST /prices/lookup` body `{"items": ["beef mince", ...]}` -> `{"items": [{"query", "product_name", "prices": {retailer: price}}], "totals": {retailer: total_or_null}, "unmatched": [...]}` (totals null for a retailer missing any item)
  - `GET /stores` -> `[{"retailer", "name", "travel_minutes"}]`
  - `POST /plan` body `{"time_value_per_hour": 12.0}` optional -> `{"plans": [{"stores": [...], "basket_total", "travel_minutes", "effective_cost", "assignments": {item: retailer}, "missing": [...]}], "recommended_index": 0}`
  - Basket state lives in the BOT, so `/prices/lookup` and `/plan` both take the item list; `/plan` body also accepts `{"items": [...]}`.

- [ ] **Step 1: Write failing optimizer tests** in `api/tests/test_optimizer.py`:

```python
from app.optimizer import build_plans

TRAVEL = {"aldi": 20.0, "tesco": 8.0}

def test_single_store_winner():
    prices = {"milk": {"aldi": 1.0, "tesco": 1.1}, "bread": {"aldi": 0.6, "tesco": 0.7}}
    plans = build_plans(prices, {"aldi": 5.0, "tesco": 5.0}, time_value_per_hour=12)
    assert plans[0].stores == ["aldi"]

def test_split_beats_single_when_time_cheap():
    prices = {"a": {"aldi": 1.0, "tesco": 5.0}, "b": {"aldi": 5.0, "tesco": 1.0}}
    plans = build_plans(prices, {"aldi": 5.0, "tesco": 5.0}, time_value_per_hour=1)
    assert sorted(plans[0].stores) == ["aldi", "tesco"]

def test_time_value_flips_winner():
    prices = {"a": {"aldi": 1.0, "tesco": 5.0}, "b": {"aldi": 5.0, "tesco": 1.0}}
    plans = build_plans(prices, TRAVEL, time_value_per_hour=60)
    assert len(plans[0].stores) == 1  # travel now too expensive for the split

def test_missing_item_penalised_not_dropped():
    prices = {"caviar": {"waitrose": 9.0}, "milk": {"aldi": 1.0, "waitrose": 1.4}}
    plans = build_plans(prices, {"aldi": 5.0, "waitrose": 5.0}, time_value_per_hour=12)
    aldi_only = next(p for p in plans if p.stores == ["aldi"])
    assert "caviar" in aldi_only.missing and aldi_only.basket_total >= 9.0 + 1.0
```

- [ ] **Step 2: Run, verify all four FAIL** (`cd api && uv run pytest -q`).
- [ ] **Step 3: Implement `app/optimizer.py`**

```python
from dataclasses import dataclass
from itertools import combinations

@dataclass
class TripPlan:
    stores: list[str]
    basket_total: float
    travel_minutes: float
    effective_cost: float
    assignments: dict[str, str]
    missing: list[str]

def build_plans(prices, travel, time_value_per_hour=12.0, max_stores=2, top_n=4):
    retailers = [r for r in travel if any(r in p for p in prices.values())]
    combos = [(r,) for r in retailers]
    if max_stores >= 2:
        combos += list(combinations(retailers, 2))
    max_price = max((v for p in prices.values() for v in p.values()), default=0.0)
    plans = []
    for combo in combos:
        total, assignments, missing = 0.0, {}, []
        for item, by_r in prices.items():
            options = {r: by_r[r] for r in combo if r in by_r}
            if not options:
                missing.append(item); total += max_price; continue
            best = min(options, key=options.get)
            assignments[item] = best; total += options[best]
        travel_minutes = sum(travel[r] for r in combo)
        effective = total + travel_minutes / 60.0 * time_value_per_hour
        plans.append(TripPlan(list(combo), round(total, 2), travel_minutes,
                              round(effective, 2), assignments, missing))
    plans.sort(key=lambda p: p.effective_cost)
    return plans[:top_n]
```

- [ ] **Step 4: Run tests, all four PASS. Commit** `git commit -am "feat: trip optimizer with tests"`
- [ ] **Step 5: `app/pricing.py`**: `lookup(items) -> dict` querying products by normalized name, fuzzy via `difflib.get_close_matches(query, all_names, n=1, cutoff=0.6)`; returns the /prices/lookup response shape above.
- [ ] **Step 6: `app/stores.py`**: hardcoded list near Imperial (real branches, realistic round-trip minutes): Sainsbury's Cromwell Rd 12, Tesco Express Gloucester Rd 8, Waitrose Gloucester Rd 10, Aldi Kensington High St 22, Asda Park Royal 38, Morrisons Camden 44. Exposed as `TRAVEL: dict[retailer, minutes]` and `STORES` list for `GET /stores`.
- [ ] **Step 7: `app/main.py`**: FastAPI wiring the three routes + `CORSMiddleware(allow_origins=["*"])`. Smoke test: `uv run uvicorn app.main:app --port 8080` then `curl -s localhost:8080/prices/lookup -H 'content-type: application/json' -d '{"items":["beef mince","milk"]}'` returns matched prices.
- [ ] **Step 8: Commit** `git commit -am "feat: prices, stores, plan endpoints"`

### Task 5: Bot tools + RTVI messages (target 25 min, done by ~3:50)

**Files:**
- Modify: `bot/tools.py` (replace stub)

**Interfaces:**
- Consumes: api endpoints (Task 4), `rtvi` processor instance (Task 2).
- Produces: tools `add_items(items: list[str])`, `remove_item(item: str)`, `price_basket()`, `plan_trip(time_value_per_hour: float | None)`; RTVI server messages `{"type": "basket_updated", ...}` and `{"type": "plan_updated", ...}` matching spec section 6.

- [ ] **Step 1: Verify the server-message send method**

`cd bot && uv run python -c "from pipecat.processors.frameworks.rtvi import RTVIProcessor; print([m for m in dir(RTVIProcessor) if 'message' in m.lower()])"`. Use `send_server_message` if present; otherwise push an `RTVIServerMessageFrame` via `params.llm.push_frame(...)` from inside the tool handler.

- [ ] **Step 2: Write `bot/tools.py`**

```python
import os, httpx
from pipecat.services.llm_service import FunctionCallParams

API = os.getenv("API_BASE_URL", "http://localhost:8080")
_basket: list[str] = []

def make_tools(rtvi):
    async def _send(msg: dict):
        await rtvi.send_server_message(msg)  # see Step 1 fallback

    async def _priced():
        async with httpx.AsyncClient(timeout=8) as c:
            r = await c.post(f"{API}/prices/lookup", json={"items": _basket})
            r.raise_for_status(); return r.json()

    async def add_items(params: FunctionCallParams, items: list[str]):
        """Add items to the shopping basket.

        Args:
            items: plain item names, e.g. ["beef mince", "lasagne sheets"].
        """
        _basket.extend(i for i in items if i.lower() not in [b.lower() for b in _basket])
        data = await _priced()
        await _send({"type": "basket_updated", **data})
        await params.result_callback({"basket": _basket, "totals": data["totals"],
                                      "unmatched": data["unmatched"]})

    async def remove_item(params: FunctionCallParams, item: str):
        """Remove one item from the basket by name."""
        _basket[:] = [b for b in _basket if b.lower() != item.lower()]
        data = await _priced()
        await _send({"type": "basket_updated", **data})
        await params.result_callback({"basket": _basket, "totals": data["totals"]})

    async def price_basket(params: FunctionCallParams):
        """Price the current basket across all supermarkets."""
        data = await _priced()
        await _send({"type": "basket_updated", **data})
        await params.result_callback(data["totals"])

    async def plan_trip(params: FunctionCallParams, time_value_per_hour: float = 12.0):
        """Recommend which store or pair of stores to visit, weighing basket cost against travel time.

        Args:
            time_value_per_hour: how much the user values an hour, in pounds.
        """
        async with httpx.AsyncClient(timeout=8) as c:
            r = await c.post(f"{API}/plan", json={"items": _basket,
                                                  "time_value_per_hour": time_value_per_hour})
            r.raise_for_status(); data = r.json()
        await _send({"type": "plan_updated", **data})
        await params.result_callback(data["plans"][:2])

    return [add_items, remove_item, price_basket, plan_trip]
```

Wrap each tool body in try/except returning `{"error": str(e)}` via `result_callback` so the bot narrates failures instead of stalling.

- [ ] **Step 3: Manual test**: api running, `uv run bot.py -t daily`, say "add beef mince and milk", confirm the bot speaks totals that match the curl output from Task 4 Step 7.
- [ ] **Step 4: Commit** `git commit -am "feat: basket tools wired to api with RTVI updates"`

### Task 6: Web UI (target 35 min, done by ~4:25)

**Files:**
- Create: `web/src/App.tsx` (replace scaffold), `web/src/components/BasketMatrix.tsx`, `web/src/components/PlanCard.tsx`, `web/src/types.ts`, `web/.env` (`VITE_API_BASE_URL=http://localhost:7860`)

**Interfaces:**
- Consumes: runner `/start` endpoint (bot), RTVI server messages (Task 5 shapes).

- [ ] **Step 1: `types.ts`**: TS types mirroring `basket_updated` and `plan_updated` payloads from Task 4/5 exactly.
- [ ] **Step 2: `App.tsx`**: `PipecatClient` with `DailyTransport`, `enableMic: true, enableCam: true`; Connect button calling `client.connect({ endpoint: import.meta.env.VITE_API_BASE_URL + "/start" })`; `PipecatClientProvider` + `PipecatClientAudio`; local camera preview tile; `useRTVIClientEvent(RTVIEvent.ServerMessage, cb)` switching on `msg.type` into `basket` / `plan` state passed to the two components. If hook names differ in the installed client-react version, check `node_modules/@pipecat-ai/client-react/README.md` (5 min timebox).
- [ ] **Step 3: `BasketMatrix.tsx`**: table, rows = items, columns = the six retailers, cheapest cell per row highlighted green, footer row = totals (dash when null). `PlanCard.tsx`: ranked plans, each showing store names, basket total, travel minutes, effective cost; index 0 badged "Recommended".
- [ ] **Step 4: Layout + minimal styling**: left column video + status, right column matrix over plan card. Dark background, readable at projector distance (18px+ base font).
- [ ] **Step 5: End-to-end manual test** (the demo script, first full run): connect, voice-add lasagne items, watch matrix fill, "where should I shop?", watch plan card, "my time is worth 60 pounds an hour", watch recommendation flip. Fix what breaks.
- [ ] **Step 6: Commit** `git commit -am "feat: basket matrix and plan card driven by RTVI messages"`

### Task 7: Camera list-reading polish (target 10 min, done by ~4:35; SKIP if behind)

- [ ] **Step 1**: Handwrite the demo list (lasagne items). Test "here's my list" holding it steady ~30cm from camera. If Gemini misreads: bump `media_resolution` to HIGH in `Settings`, retest.
- [ ] **Step 2**: Commit any prompt tweaks. `git commit -am "feat: camera list reading tuning"`

### Task 8: Submission artifacts (start 4:30 HARD, done by 5:15)

**Files:**
- Modify: `README.md`; Create: `docs/writeup.md`

- [ ] **Step 1: README**: what it is (2 sentences), demo storyboard, mermaid architecture diagram (web -> Daily room -> Pipecat bot -> Gemini 3.7 Flash Live; bot tools -> FastAPI -> price cache/optimizer; RTVI messages -> UI), setup instructions (the exact commands from Tasks 1-6), env table from `.env.example`, seed-data disclosure, stretch list.
- [ ] **Step 2: Write-up** (`docs/writeup.md`, 3 paragraphs): problem = UK cost-of-living grocery maths nobody does; architecture = Daily WebRTC + Pipecat pipeline + Gemini Live vision-in-the-loop + deterministic optimizer with the LLM as judge not calculator; why Gemini = only API combining low-latency native audio, live video, and tool use in one stream; roadmap = live scrape refresh (Apify), Routes API, loyalty pricing, saved lists, Gemma-4 on-device list parsing.
- [ ] **Step 3: Publish**: create public GitHub repo `shopscout`, merge `feat/mvp` to main locally, push. Verify no secrets: `git grep -iE 'AIza|sk-|pk_|apify_api'` returns nothing.
- [ ] **Step 4: 4:45 record the 2-minute video** (Loom): 15s problem, 75s live flow per demo script, 15s architecture diagram, 15s roadmap. One retake max.
- [ ] **Step 5: Submit by 5:15**, leaving 15 min buffer.

---

### Stretch (only if ahead; in order)

- S1 Places/Routes live store lookup replacing `stores.py` hardcode
- S2 Saved lists (`shopping_lists`/`list_items` tables + `GET/POST /lists` + load_list tool)
- S3 Pipecat Cloud deploy (Dockerfile + `pcc deploy`, api via ngrok)
- S4 SerpApi live fallback in `pricing.py` for unmatched items
- S5 Apify scrape (`scripts/scrape_prices.py`) replacing seed data

## Self-review notes

- Spec coverage: sections 1-4, 6, 7 (tool errors, camera retry), 8 (optimizer TDD, router smoke), 10-12 covered by Tasks 1-8; section 5 reduced to 2 tables per approved 3-hour scope; geolocation deferred with S1; `/start` proxy unnecessary while the runner serves `/start` (S3 revisits).
- Known API-drift risks are contained in explicit verify steps with timeboxes: Task 2 Step 2 (imports), Task 5 Step 1 (server message method), Task 6 Step 2 (react hook names).
- Type consistency: `basket_updated`/`plan_updated` shapes defined once in Task 4 interfaces and reused verbatim in Tasks 5-6.

# Shopscout: Design Spec

Date: 2026-08-22
Context: Gemini hackathon (UK AI Agents Lab / Imperial), solo, submission deadline 5:30 PM GMT. Entered in Track 1 (Most Creative Hack with Gemini 3.7 Flash): real-time multimodal workflows, live vision-in-the-loop agents. Also a showcase for Daily, Pipecat, and Pipecat Cloud.

Track requirements folded into this spec:

- Must explicitly use Gemini 3.7 Flash via the Google GenAI SDK: pin the 3.7 Flash Live variant id from AI Studio in `GeminiLiveLLMService.Settings(model=...)`. Checkpoint zero at build start: verify 3.7 Flash has a Live/native-audio endpoint; if not, swap to a cascaded pipeline (streaming Gemini 3.7 Flash LLM + STT/TTS services) — a contained change in bot/bot.py.
- Submission artifacts (see section 12): public GitHub repo, MIT license, README with setup + architecture diagram, 2-minute demo video, 2-3 paragraph write-up.
- Judging weights: model leverage 30%, innovation 25%, impact/UX 25% (pitch the cost-of-living angle), live demo 20% (OFFLINE_DEMO mode and cut lines exist for this).

## 1. Overview

Shopscout is a voice-and-video shopping copilot. The user joins a call with an agent, describes what they need (or shows a handwritten list, recipe page, or product to the camera), and gets a live price comparison across UK supermarkets plus a recommended shopping plan that weighs basket savings against travel time from their current location.

Demo storyboard:

1. User opens the web app, clicks Start, and is in a Daily call with the agent.
2. "I'm making lasagne for six on Friday." The agent builds the ingredient list; a basket matrix (items x supermarkets) fills in beside the video.
3. User holds a handwritten list up to the camera. Gemini reads it; items appear in the matrix.
4. "Swap the beef for veggie mince." The row updates.
5. The agent presents the plan: "Aldi wins the whole basket at 23.40. Splitting between Aldi and Tesco saves another 2.10 but adds 18 minutes. Given your time, stick with Aldi."
6. "Actually my time's worth more than that." The recommendation recomputes and may flip.

## 2. Goals and non-goals

Goals:

- Live speech-to-speech conversation via Gemini Live, with real-time camera understanding.
- Real cross-supermarket price data (Tesco, Sainsbury's, Asda, Morrisons, Waitrose, Aldi) from a read-through cache.
- Location-aware plan: single-store and 2-store-split options scored by effective cost (basket cost + travel time x time value).
- UI that updates mid-sentence via RTVI server messages.
- Persisted shopping lists across sessions (device-scoped, no auth).
- Production-shaped structure: API as the single source of truth, bot and web as thin clients, migrations, typed models, unit-tested optimizer.

Non-goals (explicitly cut for the hackathon):

- User accounts / auth. Device id in localStorage instead.
- Full product catalogue. ~50-100 pre-scraped staples plus live fallback.
- In-store stock levels, delivery slots, loyalty-card pricing variants beyond what the scrape returns.
- Mobile app. Responsive web only.
- Multi-user shared lists.

## 3. Architecture

```
web (Vite + React SPA)             bot (Pipecat Cloud)
  mic + camera <-> Daily room <-> DailyTransport
  matrix + plan UI  <---- RTVI server messages ----  pipeline
  lists UI, /start        GeminiLiveLLMService (s2s + video in)
      |                        | tools = thin HTTP calls
      v                        v
              api (FastAPI)
     start-proxy | lists | prices | stores | plan
                       |
              Supabase Postgres
```

- The api owns all business logic and secrets. The bot and the web app are both clients of it.
- Gemini narrates; deterministic code computes. Every number spoken or rendered originates from an api response.
- Deployment for demo day: web local (or Vercel), bot on Pipecat Cloud, Postgres on Supabase. The api runs on the laptop; since the PCC bot must be able to reach it, expose it via an ngrok tunnel (API_BASE_URL = the tunnel URL). Fallbacks, in order: deploy the api to Render, or run the bot locally with the dev runner so everything except Supabase is on the laptop.

## 4. Components

### 4.1 web/

- Vite + React + TypeScript.
- `@pipecat-ai/client-js`, `@pipecat-ai/client-react`, `@pipecat-ai/daily-transport`; voice-ui-kit for call chrome.
- Connects via `client.connect({ endpoint: <api>/start })`.
- On connect: sends `navigator.geolocation` position as a client message (`user_location`). Hardcoded postcode fallback if permission denied.
- Components: `BasketMatrix` (items x retailers, cheapest cell highlighted, running totals per store), `PlanCard` (ranked plans with store set, basket total, travel minutes, effective cost), `ListPicker` (saved lists via api).
- `useServerMessages` hook maps RTVI server messages to UI state.

### 4.2 bot/

- Python, uv. Pipeline: `transport.input() -> context aggregator -> GeminiLiveLLMService -> transport.output()`. No separate STT/TTS (Gemini Live is speech-to-speech).
- Video: `maybe_capture_participant_camera(transport, client, framerate=1)`. Bump `media_resolution` only if handwriting reads poorly.
- Tools (plain async functions, schemas auto-derived; each calls the api then pushes an RTVI server message and returns a compact summary to Gemini):
  - `add_items(items: list[str])`
  - `remove_item(item: str)`
  - `swap_item(old: str, new: str)`
  - `price_basket()`
  - `plan_trip(time_value_per_hour: float | None, max_stores: int | None, mode: "driving" | "walking" | None)`
  - `save_list(name: str)` / `load_list(name: str)`
- System prompt: friendly UK shopping copilot; always call tools for items/prices/plans; never do arithmetic yourself; speak totals only from tool results; keep replies short because the UI shows detail.
- Session state: basket id + device id + location held in process, keyed per session; durable state lives in the api.

### 4.3 api/

- FastAPI + SQLModel + pydantic-settings. Async httpx clients for Apify, SerpApi, Google Maps.
- Routers:
  - `POST /start`: proxies Pipecat Cloud `POST /v1/public/{agent}/start` (secret server-side); in local dev the Pipecat runner's own /start is used instead.
  - `GET/POST /lists`, `POST /lists/{id}/items`, `DELETE /lists/{id}/items/{item_id}`: CRUD keyed by `device_id` header.
  - `POST /prices/lookup`: body = item names. Resolves each to a product (exact, then fuzzy), returns per-retailer prices from cache. Items with no fresh cache row (TTL 24h) trigger a live fetch (SerpApi first for speed; Apify for scheduled refresh) and are backfilled.
  - `GET /stores/nearby?lat&lng&mode`: Google Places (filtered to the six chains) + Routes travel times; cached in `stores` with a 7-day TTL keyed on rounded coordinates.
  - `POST /plan`: optimizer over basket + nearby stores. Pure function in `services/optimizer.py`.
- `scripts/scrape_prices.py`: one-off Apify "UK Grocery Price Matrix" pull for the staples list into `store_prices`. Run before the demo.

### 4.4 Optimizer (services/optimizer.py)

- Input: priced basket (item -> {retailer -> price}), candidate stores with travel minutes, `time_value_per_hour` (default 12.0), `max_stores` (default 2).
- Enumerate all single stores and all pairs (6 stores = 21 combos). For each combo: assign every item to its cheapest in-combo retailer; missing items are penalised (counted at the max observed price + flag) rather than silently dropped.
- Score: `effective_cost = basket_cost + total_travel_minutes / 60 * time_value_per_hour` (travel = round trip to one store, or a simple chained route for pairs using Routes legs).
- Output: top 4 plans sorted by effective cost, each with itemised assignments, basket total, travel minutes, effective cost, and deltas vs the best single-store plan. Gemini picks among these and narrates; it never recomputes.
- Unit tests cover: single obvious winner, split-basket beats single store, time value flips the winner, missing item handling.

## 5. Data model (Supabase Postgres, via migrations)

- `products` (id, name, brand, ean nullable, canonical_name)
- `store_prices` (id, product_id FK, retailer enum, price, promo_price nullable, unit_price nullable, in_stock bool, source enum[apify|serpapi], fetched_at)
- `stores` (id, retailer, name, lat, lng, place_id, geohash4, travel_minutes_driving nullable, travel_minutes_walking nullable, fetched_at)
- `shopping_lists` (id, device_id, name, plan jsonb nullable, created_at, updated_at)
- `list_items` (id, list_id FK, raw_text, product_id FK nullable, quantity, added_via enum[voice|camera|ui])

## 6. RTVI message contract (bot -> web)

- `basket_updated`: `{ items: [{raw_text, product_name, quantity, prices: {retailer: {price, promo_price}}}], totals: {retailer: number} }`
- `plan_updated`: `{ plans: [{stores, basket_total, travel_minutes, effective_cost, assignments, missing}], recommended_index }`
- `status`: `{ state: "pricing" | "planning" | "reading_list", detail }` for UI spinners while tools run.

Web -> bot client messages: `user_location {lat, lng}`, `set_device_id {device_id}`.

## 7. Error handling

- Tool/api failure: bot receives `{error}` result and says so briefly ("Tesco prices are being slow, here's what I have"), UI keeps last good state. Never invent prices.
- Camera frame unreadable: agent asks the user to hold the list closer/steadier (prompted behaviour).
- Geolocation denied: fall back to configured demo postcode; agent mentions it once.
- Live fetch timeout (>4s): return cache-only response flagged `stale`; agent phrases prices as "as of this morning".
- PCC session start failure: web shows retry with error detail.

## 8. Testing

- `api`: pytest for optimizer (the four cases above) plus a pricing-cache test (fresh hit, stale triggers fetch stub, miss path). Routers smoke-tested with httpx TestClient.
- `bot`: no automated tests day-of beyond a scripted local conversation checklist; tool functions are thin enough that api tests cover the logic.
- `web`: manual against the demo script. TypeScript + the RTVI message types are the safety net.

## 9. Env and secrets

- api: `SUPABASE_DB_URL`, `GOOGLE_MAPS_API_KEY`, `SERPAPI_KEY`, `APIFY_TOKEN`, `PCC_PUBLIC_KEY`, `PCC_AGENT_NAME`
- bot: `GOOGLE_API_KEY` (Gemini), `API_BASE_URL`; in dev also `DAILY_API_KEY` for the runner
- web: `VITE_API_BASE_URL`

## 10. Build order (with cut lines)

1. Scaffold: `pipecat init quickstart` for bot; FastAPI skeleton; Vite app; Supabase project + migrations. Talking bot in a Daily room.
2. Basket tools + `POST /prices/lookup` against seeded fake prices; `basket_updated` -> BasketMatrix rendering.
3. Real data: run Apify scrape into `store_prices`; SerpApi fallback path.
4. Stores + optimizer + `plan_updated` -> PlanCard.
5. Camera list-reading prompt work; saved lists.
6. Deploy bot to Pipecat Cloud; end-to-end rehearsal; prompt polish.

Cut lines if time runs short, in order: saved lists -> SerpApi live fallback (cache only) -> camera reading (voice only) -> 2-store splits (single-store ranking only). The demo still works after every cut.

## 11. Submission checklist (due 5:30 PM GMT)

- [ ] Public GitHub repo, MIT license, clean history
- [ ] README: what it is, setup instructions, architecture diagram (mermaid), env vars table
- [ ] Explicit Gemini 3.7 Flash usage visible in code (model id pinned, GenAI SDK path)
- [ ] 2-minute Loom/YouTube demo video: record the first time the full demo path works, re-record later only if time allows
- [ ] Write-up (2-3 paragraphs): problem (cost-of-living grocery maths), architecture (Daily WebRTC + Pipecat on Pipecat Cloud + Gemini Live vision-in-the-loop + deterministic optimizer), why Gemini (only model with low-latency native audio + live video + tool use in one API), roadmap (loyalty prices, delivery, more retailers, Gemma-4 on-device list parsing)

Repo goes public at creation time; nothing secret lives in the codebase (.env only).

## 12. Risks

- Gemini Live model behaviour (tool-call eagerness, chattiness) is prompt-sensitive: budget prompt-tuning time in step 6.
- Apify cost/latency: only used offline pre-demo; never in the live loop.
- Venue wifi: everything except Supabase and Google APIs runs locally; keep a cache-only mode flag (`OFFLINE_DEMO=1`) that disables live fetches.
- Exact Gemini Live model id churns: take the Pipecat quickstart default; revisit only if quality disappoints.

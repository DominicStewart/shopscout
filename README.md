# Shopscout

A voice-and-video grocery shopping copilot. Talk to it, or hold your handwritten shopping list up to the camera, and it prices your basket across six UK supermarkets (Tesco, Sainsbury's, Asda, Morrisons, Waitrose, Aldi) and tells you where to shop, weighing basket savings against your travel time.

Built solo in one afternoon at the UK AI Agents Lab hackathon (Track 1: Most Creative Hack with Gemini 3.7 Flash), on Daily, Pipecat, and the Gemini Live API.

## What it does

1. Join a video call with the agent in your browser (mic, speaker, and camera selectable in-app).
2. Say "I'm making lasagne for six" or hold a written list up to the camera. Gemini reads it and builds your basket.
3. A live basket matrix (items x supermarkets) fills in beside the video as you talk, cheapest price highlighted per item, with a running transcript and a live indicator of what the agent is doing (listening, thinking, speaking, checking prices).
4. Ask "where should I shop?" and it recommends a store, or a two-store split, near your actual location: nearest branches from OpenStreetMap, real round-trip driving times from OSRM, scored by effective cost: basket total plus travel time priced at your hourly rate.
5. Tell it "my time is worth 60 pounds an hour" and watch the recommendation flip.
6. Say "save this as my weekly shop" and both the list and your hourly rate are remembered per browser; load and extend it in a later session.

The LLM never does arithmetic. A deterministic optimizer computes every plan; **Gemini 3.7 Flash** then acts as the judge: via the GenAI SDK with structured output it picks among the optimizer's ranked plans, breaks near-ties toward less faff, and writes the one-line rationale the bot speaks and the UI shows. The realtime voice-and-vision loop runs on Gemini Live (`gemini-3.1-flash-live-preview`, the newest Live-capable model; 3.7 Flash has no Live variant, so each model does what only it can do). Every number spoken or rendered comes from the same API response.

## Architecture

```mermaid
flowchart LR
    subgraph Browser
        UI[React SPA<br/>basket matrix + plan card]
    end
    subgraph Daily[Daily WebRTC room]
        RTC[audio + video + data]
    end
    subgraph Bot[Pipecat pipeline]
        LLM[Gemini Live model<br/>speech-to-speech, camera in at 1fps]
        JUDGE[Gemini 3.7 Flash<br/>plan judge, structured output]
        TOOLS[tools: add_items, price_basket, plan_trip]
    end
    subgraph API[FastAPI]
        PRICES[price cache]
        OPT[trip optimizer]
        STORES[stores + travel times]
    end
    DB[(SQLite / Supabase Postgres)]

    UI <--> RTC <--> LLM
    LLM --> TOOLS --> API
    TOOLS --> JUDGE
    PRICES --> DB
    TOOLS -- RTVI server messages --> UI
```

- `web/`: Vite + React + TypeScript, Pipecat client SDK over Daily transport. UI updates mid-sentence via RTVI server messages.
- `bot/`: Pipecat pipeline, Daily transport in, Gemini Live speech-to-speech with live camera frames, function calling into thin HTTP tools.
- `api/`: FastAPI. Read-through price cache, hardcoded demo stores near Imperial with travel times, and the optimizer: it enumerates every single store and store pair, assigns each item to its cheapest in-combo retailer, and scores `effective_cost = basket_total + travel_minutes / 60 * time_value_per_hour`.

## Setup

Prereqs: uv, Node 20+, a Daily API key, a Gemini API key (AI Studio).

```bash
# 1. API (terminal 1)
cd api
uv sync
uv run python -m app.seed          # load demo prices
uv run uvicorn app.main:app --port 8080

# 2. Bot (terminal 2)
cd bot
uv sync
cp ../.env.example .env            # fill in GOOGLE_API_KEY, GEMINI_MODEL, DAILY_API_KEY
uv run bot.py -t daily             # dev runner exposes POST /start on :7860

# 3. Web (terminal 3)
cd web
npm i
npm run dev                        # open the printed URL, click Connect
```

Environment variables are documented in `.env.example`.

## Data honesty

Store locations and travel times are **live**: browser geolocation flows to the bot at connect, nearby branches come from OpenStreetMap (Overpass) and round-trip driving times from OSRM, per retailer, cached per location. Chains with no branch near you fall back to demo values (marked `source: "fallback"` in `/stores/nearby`).

Prices are a mix: the core demo items (lasagne sheets, beef mince, chopped tomatoes) were **scraped live on demo day** across all six chains via the Apify UK Grocery Price Matrix actor (`api/scripts/scrape_prices.py`); the remaining staples are demo-seeded at realistic levels. In production the scrape runs on a schedule over the full catalogue into the same `store_prices` table. No interface changes either way.

## Stretch roadmap

- Apify scrape scheduled across the full catalogue, plus SerpApi fallback for unknown items
- Google Routes for richer travel modes (walking, transit)
- Pipecat Cloud deployment (the bot is already runner-shaped; it is one `pcc deploy` away)
- Loyalty-card price variants
- Gemma 4 on-device list parsing for an offline mode

## License

MIT

# Shopscout

A voice-and-video grocery shopping copilot. Talk to it, or hold your handwritten shopping list up to the camera, and it prices your basket across six UK supermarkets (Tesco, Sainsbury's, Asda, Morrisons, Waitrose, Aldi) and tells you where to shop, weighing basket savings against your travel time.

Built solo in one afternoon at the UK AI Agents Lab hackathon (Track 1: Most Creative Hack with Gemini 3.7 Flash), on Daily, Pipecat, and Gemini 3.7 Flash as the conversation brain, vision reader, and plan judge.

**Demo video:** https://www.loom.com/share/982b85bc8e514794bbb0806ee457a6c7

## What it does

1. Join a video call with the agent in your browser (mic, speaker, and camera selectable in-app).
2. Say "I'm making lasagne for six" or hold a written list up to the camera. Gemini reads it and builds your basket.
3. A live basket matrix (items x supermarkets) fills in beside the video as you talk, cheapest price highlighted per item, with a running transcript and a live indicator of what the agent is doing (listening, thinking, speaking, checking prices).
4. Ask "where should I shop?" and it recommends a store, or a two-store split, near your actual location: nearest branches from OpenStreetMap, real round-trip driving times from OSRM, scored by effective cost: basket total plus travel time priced at your hourly rate.
5. Tell it "my time is worth 60 pounds an hour" and watch the recommendation flip.
6. Say "save this as my weekly shop" and both the list and your hourly rate are remembered per browser; load and extend it in a later session.

**Gemini 3.7 Flash does the thinking three times over**: it is the conversation brain (streaming tool calls in the cascade), the vision reader (extracting items from a camera frame), and the plan judge (structured output picking among the optimizer's ranked plans and writing the spoken rationale). The LLM never does arithmetic: a deterministic optimizer computes every plan, and every number spoken or rendered comes from the same API response. Voice in and out are Deepgram and ElevenLabs; `PIPELINE_MODE=live` switches to Gemini Live speech-to-speech (`gemini-3.1-flash-live-preview`) for a native-audio variant, since 3.7 Flash has no Live API.

## Architecture

```mermaid
flowchart LR
    subgraph Browser
        UI[React SPA<br/>matrix, plan, transcript, activity]
    end
    subgraph Daily[Daily WebRTC room]
        RTC[audio + video + data]
    end
    subgraph Bot[Pipecat pipeline]
        STT[Deepgram STT]
        LLM[Gemini 3.7 Flash<br/>conversation brain, tool calling]
        TTS[ElevenLabs TTS]
        VISION[Gemini 3.7 Flash vision<br/>reads the list off a camera frame]
        JUDGE[Gemini 3.7 Flash judge<br/>structured-output plan pick]
        TOOLS[basket, prices, plan,<br/>saved lists, camera tools]
    end
    subgraph API[FastAPI]
        PRICES[price cache]
        OPT[trip optimizer]
        GEO[OpenStreetMap + OSRM<br/>nearby stores, travel times]
    end
    DB[(SQLite / Supabase Postgres)]

    UI <--> RTC --> STT --> LLM --> TTS --> RTC
    LLM --> TOOLS --> API
    TOOLS --> VISION
    TOOLS --> JUDGE
    PRICES --> DB
    TOOLS -- RTVI server messages --> UI
```

- `web/`: Vite + React + TypeScript, Pipecat client SDK over Daily transport. UI updates mid-sentence via RTVI server messages.
- `bot/`: Pipecat cascade pipeline: Deepgram STT into **Gemini 3.7 Flash** (conversation, tool calling) into ElevenLabs TTS. Camera frames are cached at 1fps; a vision tool snapshots the latest frame and 3.7 Flash reads the shopping list off it. `PIPELINE_MODE=live` swaps the whole cascade for Gemini Live speech-to-speech with native video-in.
- `api/`: FastAPI. Price cache (core items scraped on demo day), live nearby-store discovery (OpenStreetMap Overpass for branches, OSRM for round-trip driving times, per-retailer fallback to demo stores), saved lists, and the optimizer: it enumerates every single store and store pair, assigns each item to its cheapest in-combo retailer, and scores `effective_cost = basket_total + travel_minutes / 60 * time_value_per_hour`.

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

# Shopscout web

Vite + React client for Shopscout. Joins the Daily call via the Pipecat client
SDK and renders the live basket matrix and trip plan from RTVI server messages.

## Run

```bash
npm i
cp .env.example .env   # point VITE_API_BASE_URL at the bot runner
npm run dev
```

`VITE_API_BASE_URL` is the base URL of the Pipecat bot runner (default
`http://localhost:7860`); the app POSTs to `<base>/start` to join a call.

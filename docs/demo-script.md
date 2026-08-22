# Demo Script (2-minute video)

Prep: api running (seeded + scraped), bot running (`uv run bot.py -t daily`), web connected at localhost:4173, handwritten lasagne list on paper. Allow the location prompt. Quiet corner; pick your headphones in the Speaker selector and confirm you hear the greeting.

- 0:00-0:12 Problem, over the start screen: "Same basket, six supermarkets, prices differ by up to 30 percent. Nobody has time to compare. Shopscout does it on a video call."
- 0:12-0:30 Click Connect; the bot greets (audio proof). "Add lasagne sheets, beef mince and chopped tomatoes." Matrix fills; mention those prices were scraped from the six supermarkets today; transcript and activity pill visibly working.
- 0:30-0:50 Hold up the handwritten list: "and here's the rest of my list." Bot reads it off camera, confirms, matrix grows. (The money shot: Gemini seeing.)
- 0:50-1:15 "Where should I shop?" Plan card renders with real nearby branches and driving times from your location. Bot speaks the 3.7 Flash judge's rationale with the numbers.
- 1:15-1:30 "My time is worth 60 pounds an hour." Recommendation recomputes toward the closer store; the time card updates.
- 1:30-1:42 "Save this as Friday's shop." Confirmation; mention the list and your rate are remembered for next session.
- 1:42-2:00 Cut to the README architecture diagram: "Daily WebRTC, Pipecat pipeline, Gemini Live watching and talking, Gemini 3.7 Flash judging plans via structured output, a deterministic optimizer doing the maths. Roadmap: full-catalogue scrape, Pipecat Cloud, on-device Gemma."

Fallbacks: skip the camera segment if it misreads (voice-only still lands everything); a stuck session recovers with Disconnect then Connect in about 10 seconds; localhost:4173/?demo=1 shows a pre-filled UI if live data misbehaves mid-recording.

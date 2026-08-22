# Demo Script (2-minute video, record at 4:45)

Prep: api running (seeded), bot running (`-t daily`), web connected, handwritten lasagne list on paper within reach. Quiet corner, headphones for echo control.

- 0:00-0:15 Problem, over the app's start screen: "Same basket, six supermarkets, prices differ by up to 30 percent. Nobody has time to compare. Shopscout does it on a video call."
- 0:15-0:35 Click Connect. "I'm making lasagne for six on Friday." Matrix fills in while the bot confirms items.
- 0:35-0:55 Hold up the handwritten list: "I've also got this list." Bot reads items off camera, confirms, matrix grows. (This is the money shot: Gemini seeing.)
- 0:55-1:20 "Where should I shop?" Plan card renders. Bot recommends, citing totals and travel minutes.
- 1:20-1:35 "My time is worth 60 pounds an hour." Recommendation flips to the closer store. One sentence on why.
- 1:35-2:00 Cut to README architecture diagram. "Daily WebRTC, Pipecat pipeline, Gemini Live with camera-in plus a Gemini 3.7 Flash plan judge, deterministic optimizer, the model judges but never does the maths. Roadmap: live scrape, real travel times, Pipecat Cloud."

Fallbacks if something misbehaves on take two: skip the camera segment (voice-only still demos everything else), or restart bot + reconnect (10 seconds).

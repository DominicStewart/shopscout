import asyncio
import os

from dotenv import load_dotenv
from pipecat.audio.vad.silero import SileroVADAnalyzer
from pipecat.frames.frames import LLMRunFrame
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.runner import PipelineRunner
from pipecat.pipeline.task import PipelineParams, PipelineTask
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.aggregators.llm_response_universal import LLMContextAggregatorPair
from pipecat.processors.frameworks.rtvi import RTVIObserver, RTVIProcessor
from pipecat.runner.types import RunnerArguments
from pipecat.runner.utils import create_transport, maybe_capture_participant_camera
from pipecat.transports.daily.transport import DailyParams

from camera import LatestFrameCache
from tools import make_tools

load_dotenv()

# "cascade": Deepgram STT -> Gemini 3.7 Flash -> ElevenLabs TTS (camera via
# the read_list_from_camera vision tool). "live": Gemini Live speech-to-speech
# with native video-in.
MODE = os.getenv("PIPELINE_MODE", "cascade")

SYSTEM_PROMPT = """You are Shopscout, a friendly UK grocery shopping copilot on a video call.
The user builds a shopping basket by talking or by holding a written list, recipe, or product up to the camera.
Rules:
- When the user mentions items, call add_items with plain item names.
- Never guess or compute prices, totals, or savings yourself. Always call price_basket or plan_trip and only speak numbers from their results.
- Keep replies to one or two short sentences; the on-screen panel shows the details.
- When reading a list from camera, confirm the items you read before pricing.
- If a tool returns an error, say so briefly and carry on.
- At the start of the call, greet the user in one short sentence and invite them to name items or show a list.
- The user can save the basket as a named list (save_list), load one later (load_list), and keep adding to it. If they ask what lists they have, call list_saved_lists."""

CAMERA_TOOL_PROMPT = """
- When the user shows a list to the camera or asks you to read it, call read_list_from_camera, confirm the items it returns, then add them with add_items."""


def build_conversation(rtvi, tools):
    """Return (processors_between_rtvi_and_output, context aggregator) for MODE."""
    context = LLMContext(
        messages=[{"role": "system", "content": SYSTEM_PROMPT + CAMERA_TOOL_PROMPT}]
        if MODE == "cascade"
        else None,
        tools=tools,
    )
    agg = LLMContextAggregatorPair(context)

    if MODE == "cascade":
        from pipecat.services.deepgram.stt import DeepgramSTTService
        from pipecat.services.elevenlabs.tts import ElevenLabsTTSService
        from pipecat.services.google.llm import GoogleLLMService

        stt = DeepgramSTTService(api_key=os.getenv("DEEPGRAM_API_KEY"))
        llm = GoogleLLMService(
            api_key=os.getenv("GOOGLE_API_KEY"),
            settings=GoogleLLMService.Settings(
                model=os.getenv("GEMINI_TEXT_MODEL", "gemini-3.7-flash"),
                # pipecat defaults Gemini 3 Flash to thinking_level "minimal",
                # which 3.7-flash rejects; "low" is its fastest supported level
                thinking=GoogleLLMService.ThinkingConfig(thinking_level="low"),
            ),
        )
        tts = ElevenLabsTTSService(
            api_key=os.getenv("ELEVENLABS_API_KEY"),
            voice_id=os.getenv("ELEVENLABS_VOICE_ID", "Xb7hH8MSUJpSbSDYk0k2"),  # Alice (British)
        )
        return [stt, agg.user(), llm, tts], agg

    from pipecat.services.google.gemini_live.llm import GeminiLiveLLMService

    llm = GeminiLiveLLMService(
        api_key=os.getenv("GOOGLE_API_KEY"),
        model=os.getenv("GEMINI_MODEL") or "gemini-3.1-flash-live-preview",
        voice_id="Puck",
        system_instruction=SYSTEM_PROMPT,
    )
    return [agg.user(), llm], agg


async def run_bot(transport, runner_args: RunnerArguments, location: dict | None = None,
                  device_id: str = "default-device"):
    rtvi = RTVIProcessor(transport=transport)
    frame_cache = LatestFrameCache() if MODE == "cascade" else None
    tools, reset_basket, warm_stores = make_tools(rtvi, location, device_id, frame_cache)
    conversation, agg = build_conversation(rtvi, tools)

    processors = [transport.input(), rtvi]
    if frame_cache is not None:
        processors.append(frame_cache)
    processors += conversation + [transport.output(), agg.assistant()]

    pipeline = Pipeline(processors)
    task = PipelineTask(pipeline, params=PipelineParams(allow_interruptions=True),
                        observers=[RTVIObserver(rtvi)])

    warm_task = None  # holds the reference so the task isn't garbage-collected

    @transport.event_handler("on_client_connected")
    async def on_client_connected(transport, client):
        nonlocal warm_task
        reset_basket()
        warm_task = asyncio.create_task(warm_stores())
        await maybe_capture_participant_camera(transport, client, framerate=1)
        await task.queue_frames([LLMRunFrame()])

    await PipelineRunner(handle_sigint=runner_args.handle_sigint).run(task)


async def bot(runner_args: RunnerArguments):
    transport_params = {
        "daily": lambda: DailyParams(
            audio_in_enabled=True,
            audio_out_enabled=True,
            video_in_enabled=True,
            vad_analyzer=SileroVADAnalyzer(),
        ),
    }
    body = getattr(runner_args, "body", None) or {}
    if not isinstance(body, dict):
        body = {}
    location = (
        {"lat": body["lat"], "lng": body["lng"]}
        if "lat" in body and "lng" in body
        else None
    )
    device_id = body.get("device_id", "default-device")
    transport = await create_transport(runner_args, transport_params)
    await run_bot(transport, runner_args, location, device_id)


if __name__ == "__main__":
    from pipecat.runner.run import main

    main()

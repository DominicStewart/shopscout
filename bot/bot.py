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
from pipecat.services.google.gemini_live.llm import GeminiLiveLLMService
from pipecat.transports.daily.transport import DailyParams

from tools import make_tools

load_dotenv()

SYSTEM_PROMPT = """You are Shopscout, a friendly UK grocery shopping copilot on a video call.
The user builds a shopping basket by talking or by holding a written list, recipe, or product up to the camera.
Rules:
- When the user mentions items, or you can read items from the camera, call add_items with plain item names.
- Never guess or compute prices, totals, or savings yourself. Always call price_basket or plan_trip and only speak numbers from their results.
- Keep replies to one or two short sentences; the on-screen panel shows the details.
- When plan_trip returns a rationale, deliver that rationale as your recommendation.
- When reading a list from camera, confirm the items you read before pricing.
- If a tool returns an error, say so briefly and carry on.
- At the start of the call, greet the user in one short sentence and invite them to name items or show a list."""


async def run_bot(transport, runner_args: RunnerArguments, location: dict | None = None):
    rtvi = RTVIProcessor(transport=transport)
    llm = GeminiLiveLLMService(
        api_key=os.getenv("GOOGLE_API_KEY"),
        model=os.getenv("GEMINI_MODEL") or "gemini-2.5-flash-native-audio-preview-09-2025",
        voice_id="Puck",
        system_instruction=SYSTEM_PROMPT,
    )
    tools, reset_basket, warm_stores = make_tools(rtvi, location)
    context = LLMContext(tools=tools)
    agg = LLMContextAggregatorPair(context)
    pipeline = Pipeline([
        transport.input(), rtvi, agg.user(), llm, transport.output(), agg.assistant(),
    ])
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
    location = (
        {"lat": body["lat"], "lng": body["lng"]}
        if isinstance(body, dict) and "lat" in body and "lng" in body
        else None
    )
    transport = await create_transport(runner_args, transport_params)
    await run_bot(transport, runner_args, location)


if __name__ == "__main__":
    from pipecat.runner.run import main

    main()

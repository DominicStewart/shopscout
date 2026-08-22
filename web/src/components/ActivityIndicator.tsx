import { useCallback, useState } from "react";
import { RTVIEvent } from "@pipecat-ai/client-js";
import type { LLMFunctionCallStartedData } from "@pipecat-ai/client-js";
import { useRTVIClientEvent } from "@pipecat-ai/client-react";

const TOOL_LABELS: Record<string, string> = {
  add_items: "Updating basket...",
  remove_item: "Updating basket...",
  price_basket: "Checking prices...",
  plan_trip: "Planning your trip...",
  save_list: "Saving list...",
  load_list: "Loading list...",
  list_saved_lists: "Checking your lists...",
};

type Activity = "listening" | "hearing" | "thinking" | "speaking" | "tool";

export default function ActivityIndicator({ connected }: { connected: boolean }) {
  const [activity, setActivity] = useState<Activity>("listening");
  const [toolLabel, setToolLabel] = useState("Working...");

  useRTVIClientEvent(RTVIEvent.UserStartedSpeaking, useCallback(() => setActivity("hearing"), []));
  useRTVIClientEvent(RTVIEvent.UserStoppedSpeaking, useCallback(() => setActivity("thinking"), []));
  useRTVIClientEvent(RTVIEvent.BotStartedSpeaking, useCallback(() => setActivity("speaking"), []));
  useRTVIClientEvent(RTVIEvent.BotStoppedSpeaking, useCallback(() => setActivity("listening"), []));
  useRTVIClientEvent(
    RTVIEvent.LLMFunctionCallStarted,
    useCallback((data: LLMFunctionCallStartedData) => {
      setToolLabel(TOOL_LABELS[data.function_name ?? ""] ?? "Working...");
      setActivity("tool");
    }, []),
  );
  useRTVIClientEvent(RTVIEvent.LLMFunctionCallStopped, useCallback(() => setActivity("thinking"), []));

  if (!connected) return null;

  const label =
    activity === "listening" ? "Listening" :
    activity === "hearing" ? "Hearing you" :
    activity === "thinking" ? "Thinking" :
    activity === "speaking" ? "Speaking" :
    toolLabel;

  return (
    <div className={`activity activity-${activity}`}>
      <span className="activity-dot" />
      <span>{label}</span>
    </div>
  );
}

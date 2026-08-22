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

function Glyph({ variant }: { variant: string }) {
  switch (variant) {
    case "hearing":
    case "speaking":
      return (
        <span className={`glyph glyph-bars glyph-${variant}`}>
          <i /><i /><i />
        </span>
      );
    case "thinking":
      return (
        <span className="glyph glyph-think">
          <i /><i /><i />
        </span>
      );
    case "tool":
    case "connecting":
      return <span className="glyph glyph-spinner" />;
    case "disconnected":
      return <span className="glyph glyph-dot glyph-danger" />;
    default:
      return <span className="glyph glyph-dot glyph-pulse" />;
  }
}

export default function ActivityIndicator({
  transportState,
}: {
  transportState: string;
}) {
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

  const connected = transportState === "connected" || transportState === "ready";
  let variant: string;
  let label: string;
  if (connected) {
    variant = activity;
    label =
      activity === "listening" ? "Listening" :
      activity === "hearing" ? "Hearing you" :
      activity === "thinking" ? "Thinking" :
      activity === "speaking" ? "Speaking" :
      toolLabel;
  } else if (["authenticating", "authenticated", "connecting"].includes(transportState)) {
    variant = "connecting";
    label = "Connecting...";
  } else {
    variant = "disconnected";
    label = transportState === "error" ? "Error" : "Disconnected";
  }

  return (
    <div className="activity">
      <Glyph variant={variant} />
      <span key={label} className="activity-label">{label}</span>
    </div>
  );
}

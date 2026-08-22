import { useCallback, useState } from "react";
import { PipecatClient, RTVIEvent } from "@pipecat-ai/client-js";
import { DailyTransport } from "@pipecat-ai/daily-transport";
import {
  PipecatClientAudio,
  PipecatClientProvider,
  PipecatClientVideo,
  usePipecatClientTransportState,
  useRTVIClientEvent,
} from "@pipecat-ai/client-react";
import BasketMatrix from "./components/BasketMatrix";
import PlanCard from "./components/PlanCard";
import type { BasketUpdated, PlanUpdated, ServerMessage } from "./types";

const API_BASE_URL: string =
  import.meta.env.VITE_API_BASE_URL ?? "http://localhost:7860";

const client = new PipecatClient({
  transport: new DailyTransport(),
  enableMic: true,
  enableCam: true,
});

function Shell() {
  const transportState = usePipecatClientTransportState();
  const [basket, setBasket] = useState<BasketUpdated | null>(null);
  const [plan, setPlan] = useState<PlanUpdated | null>(null);
  const [error, setError] = useState<string | null>(null);

  useRTVIClientEvent(
    RTVIEvent.ServerMessage,
    useCallback((msg: ServerMessage) => {
      if (!msg || typeof msg !== "object") return;
      switch (msg.type) {
        case "basket_updated":
          setBasket(msg);
          break;
        case "plan_updated":
          setPlan(msg);
          break;
      }
    }, []),
  );

  const connected = transportState === "connected" || transportState === "ready";
  const busy =
    transportState === "initializing" ||
    transportState === "initialized" ||
    transportState === "authenticating" ||
    transportState === "authenticated" ||
    transportState === "connecting";
  const disconnecting = transportState === "disconnecting";

  const handleConnectClick = useCallback(async () => {
    setError(null);
    try {
      if (connected || busy) {
        await client.disconnect();
      } else {
        await client.startBotAndConnect({
          endpoint: `${API_BASE_URL}/start`,
        });
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }, [connected, busy]);

  const buttonLabel = connected
    ? "Disconnect"
    : busy
      ? "Cancel connecting"
      : disconnecting
        ? "Disconnecting"
        : "Connect";

  return (
    <div className="app">
      <aside className="sidebar">
        <header>
          <h1>Shopscout</h1>
          <p className="muted">Voice and video grocery copilot</p>
        </header>
        <div className={`status status-${transportState}`}>
          <span className="status-dot" />
          <span className="status-label">{transportState}</span>
        </div>
        <div className="camera-tile">
          <PipecatClientVideo participant="local" fit="cover" mirror />
        </div>
        <button
          type="button"
          className="connect-button"
          onClick={handleConnectClick}
          disabled={disconnecting}
        >
          {buttonLabel}
        </button>
        {error && <p className="error">{error}</p>}
      </aside>
      <main className="content">
        <BasketMatrix basket={basket} />
        <PlanCard plan={plan} />
      </main>
    </div>
  );
}

export default function App() {
  return (
    <PipecatClientProvider client={client}>
      <Shell />
      <PipecatClientAudio />
    </PipecatClientProvider>
  );
}

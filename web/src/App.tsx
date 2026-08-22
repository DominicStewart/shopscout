import { useCallback, useEffect, useState } from "react";
import { PipecatClient, RTVIEvent } from "@pipecat-ai/client-js";
import { DailyTransport } from "@pipecat-ai/daily-transport";
import {
  PipecatClientAudio,
  PipecatClientProvider,
  PipecatClientVideo,
  usePipecatClientTransportState,
  useRTVIClientEvent,
} from "@pipecat-ai/client-react";
import ActivityIndicator from "./components/ActivityIndicator";
import BasketMatrix from "./components/BasketMatrix";
import DeviceSettings from "./components/DeviceSettings";
import Transcript from "./components/Transcript";
import PlanCard from "./components/PlanCard";
import type { BasketUpdated, PlanUpdated, ServerMessage } from "./types";
import { formatPounds } from "./types";
import { DEMO_BASKET, DEMO_MODE, DEMO_PLAN } from "./demo";

const API_BASE_URL: string =
  import.meta.env.VITE_API_BASE_URL ?? "http://localhost:7860";

const client = new PipecatClient({
  transport: new DailyTransport(),
  enableMic: true,
  enableCam: true,
});

function getDeviceId(): string {
  try {
    let id = localStorage.getItem("shopscout-device-id");
    if (!id) {
      id = crypto.randomUUID();
      localStorage.setItem("shopscout-device-id", id);
    }
    return id;
  } catch {
    return "default-device";
  }
}

function getLocation(): Promise<{ lat: number; lng: number } | null> {
  return new Promise((resolve) => {
    if (!navigator.geolocation) return resolve(null);
    navigator.geolocation.getCurrentPosition(
      (p) => resolve({ lat: p.coords.latitude, lng: p.coords.longitude }),
      () => resolve(null),
      { timeout: 2500, maximumAge: 600000 },
    );
  });
}

function Shell() {
  const transportState = usePipecatClientTransportState();
  const [basket, setBasket] = useState<BasketUpdated | null>(DEMO_MODE ? DEMO_BASKET : null);
  const [plan, setPlan] = useState<PlanUpdated | null>(DEMO_MODE ? DEMO_PLAN : null);

  useEffect(() => {
    client.initDevices().catch(() => {});
  }, []);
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
  const busy = ["authenticating", "authenticated", "connecting"].includes(
    transportState,
  );
  const disconnecting = transportState === "disconnecting";

  const handleConnectClick = useCallback(async () => {
    setError(null);
    try {
      if (connected || busy) {
        await client.disconnect();
      } else {
        const location = await getLocation();
        await client.startBotAndConnect({
          endpoint: `${API_BASE_URL}/start`,
          requestData: {
            transport: "daily",
            createDailyRoom: true,
            body: { device_id: getDeviceId(), ...(location ?? {}) },
          },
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
          <div className="logo-row">
            <span className="logo-mark" aria-hidden="true">
              <svg
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="2.2"
                strokeLinecap="round"
                strokeLinejoin="round"
              >
                <circle cx="9" cy="20" r="1.6" />
                <circle cx="17" cy="20" r="1.6" />
                <path d="M3 4h2l2.4 11h10.2l2-8H6.2" />
              </svg>
            </span>
            <h1>Shopscout</h1>
          </div>
          <p className="muted">Your basket, six supermarkets, one conversation.</p>
        </header>
        {connected ? (
          <ActivityIndicator connected={connected} />
        ) : (
          <div className={`status status-${transportState}`}>
            <span className="status-dot" />
            <span className="status-label">{transportState}</span>
          </div>
        )}
        <div className="camera-tile">
          <PipecatClientVideo participant="local" fit="cover" mirror />
          <span className="camera-label">You</span>
        </div>
        <DeviceSettings />
        <div className="time-card">
          <span className="time-label">Your time</span>
          <strong>{formatPounds(plan?.time_value_per_hour ?? 12)}/hr</strong>
          <span className="time-hint">
            Say "my time is worth 60 pounds an hour" to change it
          </span>
        </div>
        <button
          type="button"
          className={connected ? "connect-button connected" : "connect-button"}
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
        <Transcript />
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

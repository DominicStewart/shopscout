import { useCallback, useRef } from "react";
import { RTVIEvent } from "@pipecat-ai/client-js";
import {
  usePipecatClientMediaDevices,
  useRTVIClientEvent,
} from "@pipecat-ai/client-react";

const BAR_GAIN = [2.2, 3.0, 2.6];

function MicLevelBars() {
  const ref = useRef<HTMLSpanElement>(null);
  useRTVIClientEvent(
    RTVIEvent.LocalAudioLevel,
    useCallback((level: number) => {
      const bars = ref.current?.children;
      if (!bars) return;
      for (let i = 0; i < bars.length; i++) {
        const scale = Math.min(1, 0.15 + level * BAR_GAIN[i]);
        (bars[i] as HTMLElement).style.transform = `scaleY(${scale.toFixed(2)})`;
      }
    }, []),
  );
  return (
    <span className="mic-level" ref={ref} aria-hidden="true">
      <i /><i /><i />
    </span>
  );
}

const ICONS = {
  mic: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M12 2a3 3 0 0 0-3 3v7a3 3 0 0 0 6 0V5a3 3 0 0 0-3-3Z" />
      <path d="M19 10v2a7 7 0 0 1-14 0v-2" />
      <line x1="12" x2="12" y1="19" y2="22" />
    </svg>
  ),
  speaker: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5" />
      <path d="M15.54 8.46a5 5 0 0 1 0 7.07" />
      <path d="M19.07 4.93a10 10 0 0 1 0 14.14" />
    </svg>
  ),
  camera: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="m22 8-6 4 6 4V8Z" />
      <rect width="14" height="12" x="2" y="6" rx="2" ry="2" />
    </svg>
  ),
  chevron: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="m6 9 6 6 6-6" />
    </svg>
  ),
};

function DeviceRow({
  kind,
  label,
  devices,
  selectedId,
  onChange,
}: {
  kind: "mic" | "speaker" | "camera";
  label: string;
  devices: MediaDeviceInfo[];
  selectedId: string | undefined;
  onChange: (id: string) => void;
}) {
  return (
    <div className="device-row">
      <span className="device-icon">{ICONS[kind]}</span>
      <select
        className="device-select"
        aria-label={label}
        value={selectedId ?? ""}
        onChange={(e) => onChange(e.target.value)}
      >
        {devices.length === 0 && <option value="">Default</option>}
        {devices.map((d) => (
          <option key={d.deviceId} value={d.deviceId}>
            {d.label || `${label} ${d.deviceId.slice(0, 6)}`}
          </option>
        ))}
      </select>
      {kind === "mic" && <MicLevelBars />}
      <span className="device-chevron">{ICONS.chevron}</span>
    </div>
  );
}

export default function DeviceSettings() {
  const {
    availableCams,
    availableMics,
    availableSpeakers,
    selectedCam,
    selectedMic,
    selectedSpeaker,
    updateCam,
    updateMic,
    updateSpeaker,
  } = usePipecatClientMediaDevices();

  return (
    <div className="device-settings">
      <span className="device-title">Devices</span>
      <DeviceRow kind="mic" label="Microphone" devices={availableMics}
        selectedId={selectedMic?.deviceId} onChange={updateMic} />
      <DeviceRow kind="speaker" label="Speaker" devices={availableSpeakers}
        selectedId={selectedSpeaker?.deviceId} onChange={updateSpeaker} />
      <DeviceRow kind="camera" label="Camera" devices={availableCams}
        selectedId={selectedCam?.deviceId} onChange={updateCam} />
    </div>
  );
}

import { usePipecatClientMediaDevices } from "@pipecat-ai/client-react";

function DeviceSelect({
  label,
  devices,
  selectedId,
  onChange,
}: {
  label: string;
  devices: MediaDeviceInfo[];
  selectedId: string | undefined;
  onChange: (id: string) => void;
}) {
  return (
    <label className="device-row">
      <span className="device-label">{label}</span>
      <select
        className="device-select"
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
    </label>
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
      <DeviceSelect
        label="Microphone"
        devices={availableMics}
        selectedId={selectedMic?.deviceId}
        onChange={updateMic}
      />
      <DeviceSelect
        label="Speaker"
        devices={availableSpeakers}
        selectedId={selectedSpeaker?.deviceId}
        onChange={updateSpeaker}
      />
      <DeviceSelect
        label="Camera"
        devices={availableCams}
        selectedId={selectedCam?.deviceId}
        onChange={updateCam}
      />
    </div>
  );
}

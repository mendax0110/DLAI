import { useEffect, useState } from "react";
import type { AppMode, CameraInfo } from "../types";

interface Props {
  connected: boolean;
  streaming: boolean;
  mode: AppMode;
  onStart: (cameraIndex: number, modelPath: string) => void;
  onPreview: (cameraIndex: number) => void;
  onStop: () => void;
  onReset: () => void;
}

/**
 * Header control bar with camera selector, model path input, and
 * start / stop / reset buttons.  Adapts its layout based on the
 * current {@link AppMode}.
 */
export function Controls({
  connected,
  streaming,
  mode,
  onStart,
  onPreview,
  onStop,
  onReset,
}: Props) {
  const [cameras, setCameras] = useState<CameraInfo[]>([]);
  const [selectedCamera, setSelectedCamera] = useState(0);
  const [modelPath, setModelPath] = useState("models/best.pt");

  useEffect(() => {
    fetch("/api/cameras")
      .then((r) => r.json())
      .then((data: CameraInfo[]) => {
        setCameras(data);
        if (data.length > 0) setSelectedCamera(data[0].index);
      })
      .catch(() => {});
  }, []);

  const handleStart = () => {
    if (mode === "learn") {
      onPreview(selectedCamera);
    } else {
      onStart(selectedCamera, modelPath);
    }
  };

  return (
    <div className="flex items-center gap-3 ml-auto">
      <select
        value={selectedCamera}
        onChange={(e) => setSelectedCamera(Number(e.target.value))}
        disabled={streaming}
        className="bg-gray-800 text-sm rounded px-2 py-1.5 border border-gray-700 disabled:opacity-50"
      >
        {cameras.map((c) => (
          <option key={c.index} value={c.index}>
            {c.name} ({c.width}x{c.height})
          </option>
        ))}
        {cameras.length === 0 && <option>No cameras</option>}
      </select>

      {mode === "live" && (
        <input
          type="text"
          value={modelPath}
          onChange={(e) => setModelPath(e.target.value)}
          disabled={streaming}
          placeholder="Model path"
          className="bg-gray-800 text-sm rounded px-2 py-1.5 border border-gray-700 w-44 disabled:opacity-50"
        />
      )}

      {!streaming ? (
        <button
          onClick={handleStart}
          disabled={!connected}
          className={`${
            mode === "learn"
              ? "bg-amber-600 hover:bg-amber-700"
              : "bg-green-600 hover:bg-green-700"
          } disabled:opacity-50 text-sm font-medium rounded px-4 py-1.5 cursor-pointer disabled:cursor-not-allowed`}
        >
          {mode === "learn" ? "Preview" : "Start"}
        </button>
      ) : (
        <button
          onClick={onStop}
          className="bg-red-600 hover:bg-red-700 text-sm font-medium rounded px-4 py-1.5 cursor-pointer"
        >
          Stop
        </button>
      )}

      {mode === "live" && (
        <button
          onClick={onReset}
          disabled={!streaming}
          className="bg-gray-700 hover:bg-gray-600 disabled:opacity-50 text-sm font-medium rounded px-4 py-1.5 cursor-pointer disabled:cursor-not-allowed"
        >
          Reset
        </button>
      )}

      <span
        className={`text-xs ${connected ? "text-green-400" : "text-red-400"}`}
      >
        {connected ? "Connected" : "Disconnected"}
      </span>
    </div>
  );
}

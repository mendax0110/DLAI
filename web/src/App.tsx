import { useState } from "react";
import { VideoFeed } from "./components/VideoFeed";
import { MetricsPanel } from "./components/MetricsPanel";
import { Charts } from "./components/Charts";
import { Controls } from "./components/Controls";
import { AnnotationCanvas } from "./components/AnnotationCanvas";
import { TrainingPanel } from "./components/TrainingPanel";
import { useWebSocket } from "./hooks/useWebSocket";
import type { AppMode, BBoxAnnotation, DatasetStats } from "./types";

const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
const WS_URL = `${protocol}//${window.location.host}/ws`;

/**
 * Root application component.
 *
 * Manages the WebSocket connection, application mode (live / learn),
 * and routes the UI to either the analysis view or the annotation /
 * training view.
 */
export default function App() {
  const {
    connected,
    streaming,
    previewing,
    frame,
    metrics,
    lastCapture,
    lastAnnotated,
    trainingProgress,
    error,
    send,
    clearError,
  } = useWebSocket(WS_URL);
  const [mode, setMode] = useState<AppMode>("live");

  const isActive = streaming || previewing;

  const lastStats: DatasetStats | null =
    lastAnnotated?.stats ?? lastCapture?.stats ?? null;

  return (
    <div className="h-screen bg-gray-950 text-white flex flex-col">
      <header className="h-14 border-b border-gray-800 flex items-center px-6 shrink-0">
        <h1 className="text-lg font-semibold tracking-tight">DLAI</h1>
        <span className="text-xs text-gray-500 ml-2">Deadlift AI</span>

        <div className="flex items-center gap-1 ml-6 bg-gray-800 rounded p-0.5">
          <button
            onClick={() => setMode("live")}
            className={`text-xs px-3 py-1 rounded cursor-pointer ${
              mode === "live"
                ? "bg-gray-600 text-white"
                : "text-gray-400 hover:text-white"
            }`}
          >
            Live
          </button>
          <button
            onClick={() => setMode("learn")}
            className={`text-xs px-3 py-1 rounded cursor-pointer ${
              mode === "learn"
                ? "bg-amber-600 text-white"
                : "text-gray-400 hover:text-white"
            }`}
          >
            Learn
          </button>
        </div>

        <Controls
          connected={connected}
          streaming={isActive}
          mode={mode}
          onStart={(cam, model) =>
            send({ action: "start", camera_index: cam, model_path: model })
          }
          onPreview={(cam) => send({ action: "preview", camera_index: cam })}
          onStop={() => send({ action: "stop" })}
          onReset={() => send({ action: "reset" })}
        />
      </header>

      {error && (
        <div className="bg-red-900/50 border-b border-red-800 px-6 py-2 flex items-center">
          <p className="text-red-300 text-sm flex-1">{error}</p>
          <button
            onClick={clearError}
            className="text-red-400 hover:text-red-200 text-xs cursor-pointer"
          >
            Dismiss
          </button>
        </div>
      )}

      <main className="flex-1 flex overflow-hidden min-h-0">
        <div className="flex-1 p-4">
          {mode === "live" ? (
            <VideoFeed frameUrl={frame} />
          ) : (
            <AnnotationCanvas
              frameUrl={frame}
              onCapture={() => send({ action: "capture" })}
              onAnnotate={(frameId: string, annotations: BBoxAnnotation[]) =>
                send({ action: "annotate", frame_id: frameId, annotations })
              }
              lastCaptureId={lastCapture?.frame_id ?? null}
              capturing={false}
            />
          )}
        </div>
        <aside className="w-96 border-l border-gray-800 flex flex-col overflow-hidden">
          {mode === "live" ? (
            <>
              <MetricsPanel metrics={metrics} />
              <Charts metrics={metrics} />
            </>
          ) : (
            <TrainingPanel
              lastStats={lastStats}
              send={send}
              trainingProgress={trainingProgress}
            />
          )}
        </aside>
      </main>
    </div>
  );
}

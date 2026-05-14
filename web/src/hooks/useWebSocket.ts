import { useCallback, useEffect, useRef, useState } from "react";
import type { DatasetStats, Metrics, TrainingProgress } from "../types";

interface WSState {
  connected: boolean;
  streaming: boolean;
  previewing: boolean;
  frame: string | null;
  metrics: Metrics | null;
  lastCapture: { frame_id: string; stats: DatasetStats } | null;
  lastAnnotated: { frame_id: string; stats: DatasetStats } | null;
  trainingProgress: TrainingProgress | null;
  error: string | null;
}

/**
 * React hook that manages a WebSocket connection to the DLAI backend.
 *
 * Handles binary video frames, JSON metrics, status updates,
 * capture confirmations, annotation confirmations, training progress,
 * and error messages.
 *
 * @param url - WebSocket endpoint URL (e.g. ``ws://localhost:8000/ws``).
 * @returns Connection state, latest frame URL, metrics, and control callbacks.
 */
export function useWebSocket(url: string) {
  const ws = useRef<WebSocket | null>(null);
  const prevFrameUrl = useRef<string | null>(null);
  const [state, setState] = useState<WSState>({
    connected: false,
    streaming: false,
    previewing: false,
    frame: null,
    metrics: null,
    lastCapture: null,
    lastAnnotated: null,
    trainingProgress: null,
    error: null,
  });

  useEffect(() => {
    const socket = new WebSocket(url);
    socket.binaryType = "blob";

    socket.onopen = () => {
      setState((s) => ({ ...s, connected: true }));
    };

    socket.onclose = () => {
      setState((s) => ({
        ...s,
        connected: false,
        streaming: false,
        previewing: false,
      }));
    };

    socket.onmessage = (event: MessageEvent) => {
      if (event.data instanceof Blob) {
        if (prevFrameUrl.current) {
          URL.revokeObjectURL(prevFrameUrl.current);
        }
        const blobUrl = URL.createObjectURL(event.data);
        prevFrameUrl.current = blobUrl;
        setState((s) => ({ ...s, frame: blobUrl }));
      } else {
        const msg = JSON.parse(event.data as string);
        if (msg.type === "metrics") {
          setState((s) => ({ ...s, metrics: msg.data }));
        } else if (msg.type === "status") {
          setState((s) => ({
            ...s,
            streaming: msg.data === "started",
            previewing: msg.data === "preview",
            error: null,
          }));
        } else if (msg.type === "capture") {
          setState((s) => ({ ...s, lastCapture: msg.data }));
        } else if (msg.type === "annotated") {
          setState((s) => ({ ...s, lastAnnotated: msg.data }));
        } else if (msg.type === "training_progress") {
          setState((s) => ({ ...s, trainingProgress: msg.data }));
        } else if (msg.type === "error") {
          setState((s) => ({ ...s, error: msg.data }));
        } else if (msg.type === "trigger") {
          // Remote trigger from ESP32/BLE - auto start/stop/reset
          console.log("[DLAI] Received trigger:", msg.data);
          if (socket.readyState === WebSocket.OPEN) {
            if (msg.data === "start") {
              socket.send(JSON.stringify({ action: "start", camera_index: 0, model_path: "models/best.pt" }));
            } else if (msg.data === "stop") {
              socket.send(JSON.stringify({ action: "stop" }));
            } else if (msg.data === "reset") {
              socket.send(JSON.stringify({ action: "reset" }));
            }
          }
        }
      }
    };

    ws.current = socket;

    return () => {
      if (prevFrameUrl.current) {
        URL.revokeObjectURL(prevFrameUrl.current);
      }
      socket.close();
    };
  }, [url]);

  const send = useCallback((data: Record<string, unknown>) => {
    if (ws.current?.readyState === WebSocket.OPEN) {
      ws.current.send(JSON.stringify(data));
    }
  }, []);

  const clearError = useCallback(() => {
    setState((s) => ({ ...s, error: null }));
  }, []);

  return { ...state, send, clearError };
}

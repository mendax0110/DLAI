import { useEffect, useState } from "react";
import type { DatasetStats, TrainingProgress } from "../types";

interface Props {
  lastStats: DatasetStats | null;
  send: (data: Record<string, unknown>) => void;
  trainingProgress: TrainingProgress | null;
}

/**
 * Training side-panel showing dataset statistics, hyper-parameter
 * inputs (epochs, patience, freeze), and train / stop controls.
 *
 * Training is triggered over WebSocket so the UI remains responsive
 * and can display progress updates.
 */
export function TrainingPanel({ lastStats, send, trainingProgress }: Props) {
  const [stats, setStats] = useState<DatasetStats | null>(null);
  const [epochs, setEpochs] = useState(50);
  const [patience, setPatience] = useState(15);
  const [freeze, setFreeze] = useState(10);

  const training =
    trainingProgress?.status === "starting";

  // Fetch stats on mount and when lastStats changes
  useEffect(() => {
    if (lastStats) {
      setStats(lastStats);
      return;
    }
    fetch("/api/training/stats")
      .then((r) => r.json())
      .then(setStats)
      .catch(() => {});
  }, [lastStats]);

  // Update stats when training completes
  useEffect(() => {
    if (trainingProgress?.stats) {
      setStats(trainingProgress.stats);
    }
  }, [trainingProgress]);

  const handleTrain = () => {
    send({ action: "train", epochs, patience, freeze });
  };

  return (
    <div className="p-4 border-b border-gray-800 space-y-3">
      <h3 className="text-sm font-semibold text-gray-300">Training</h3>

      {stats && (
        <div className="grid grid-cols-3 gap-2 text-center">
          <div>
            <p className="text-2xl font-mono">{stats.total_frames}</p>
            <p className="text-[10px] text-gray-500 uppercase">Frames</p>
          </div>
          <div>
            <p className="text-2xl font-mono text-green-400">
              {stats.labeled_frames}
            </p>
            <p className="text-[10px] text-gray-500 uppercase">Labeled</p>
          </div>
          <div>
            <p className="text-2xl font-mono text-amber-400">
              {stats.unlabeled_frames}
            </p>
            <p className="text-[10px] text-gray-500 uppercase">Unlabeled</p>
          </div>
        </div>
      )}

      <div className="space-y-2">
        <div className="grid grid-cols-3 gap-2">
          <div>
            <label className="text-[10px] text-gray-500 uppercase block">
              Epochs
            </label>
            <input
              type="number"
              value={epochs}
              onChange={(e) => setEpochs(Math.max(1, Number(e.target.value)))}
              disabled={training}
              min={1}
              max={500}
              className="bg-gray-800 text-sm rounded px-2 py-1 border border-gray-700 w-full disabled:opacity-50"
            />
          </div>
          <div>
            <label className="text-[10px] text-gray-500 uppercase block">
              Patience
            </label>
            <input
              type="number"
              value={patience}
              onChange={(e) => setPatience(Math.max(1, Number(e.target.value)))}
              disabled={training}
              min={1}
              max={100}
              className="bg-gray-800 text-sm rounded px-2 py-1 border border-gray-700 w-full disabled:opacity-50"
            />
          </div>
          <div>
            <label className="text-[10px] text-gray-500 uppercase block">
              Freeze
            </label>
            <input
              type="number"
              value={freeze}
              onChange={(e) => setFreeze(Math.max(0, Number(e.target.value)))}
              disabled={training}
              min={0}
              max={24}
              className="bg-gray-800 text-sm rounded px-2 py-1 border border-gray-700 w-full disabled:opacity-50"
            />
          </div>
        </div>

        <button
          onClick={handleTrain}
          disabled={training || !stats || stats.labeled_frames < 2}
          className="w-full bg-purple-600 hover:bg-purple-700 disabled:opacity-50 text-sm font-medium rounded px-4 py-2 cursor-pointer disabled:cursor-not-allowed"
        >
          {training ? "Training..." : "Train Model"}
        </button>

        {training && (
          <button
            onClick={() => send({ action: "stop_training" })}
            className="w-full bg-red-600 hover:bg-red-700 text-sm font-medium rounded px-4 py-2 cursor-pointer"
          >
            Stop Training
          </button>
        )}

        {!training && stats && stats.labeled_frames < 2 && (
          <p className="text-[11px] text-gray-500">
            Need at least 2 labeled frames to start training.
          </p>
        )}

        {training && (
          <div className="space-y-1">
            <div className="w-full bg-gray-800 rounded-full h-2">
              <div className="bg-purple-500 h-2 rounded-full animate-pulse w-full" />
            </div>
            <p className="text-[11px] text-gray-400">
              Training in progress...
            </p>
          </div>
        )}

        {trainingProgress?.status === "completed" && (
          <p className="text-xs text-green-400">
            Model saved to {trainingProgress.model_path}
          </p>
        )}

        {trainingProgress?.status === "cancelled" && (
          <p className="text-xs text-amber-400">Training stopped by user.</p>
        )}

        {trainingProgress?.status === "error" && (
          <p className="text-xs text-red-400">
            Error: {trainingProgress.message}
          </p>
        )}
      </div>

      {stats?.device && (
        <p className="text-[10px] text-gray-600">Device: {stats.device}</p>
      )}
    </div>
  );
}

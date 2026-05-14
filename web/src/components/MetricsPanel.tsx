import type { Metrics } from "../types";

const severityClasses: Record<string, string> = {
  good: "text-green-400",
  warning: "text-amber-400",
  danger: "text-red-400",
};

interface Props {
  metrics: Metrics | null;
}

function Metric({ label, value }: { label: string; value: string | number }) {
  return (
    <div>
      <p className="text-[11px] text-gray-500 uppercase tracking-wide">
        {label}
      </p>
      <p className="text-lg font-mono leading-tight">{value}</p>
    </div>
  );
}

/**
 * Side-panel showing real-time lift metrics (reps, phase, angles, etc.).
 */
export function MetricsPanel({ metrics }: Props) {
  if (!metrics) {
    return (
      <div className="p-4 border-b border-gray-800">
        <p className="text-gray-500 text-sm">Waiting for data...</p>
      </div>
    );
  }

  return (
    <div className="p-4 border-b border-gray-800 space-y-3">
      <div className="grid grid-cols-2 gap-x-6 gap-y-2">
        <Metric label="Reps" value={metrics.rep_count} />
        <Metric label="Phase" value={metrics.phase.toUpperCase()} />
        <Metric label="Live Time" value={`${metrics.live_time.toFixed(2)}s`} />
        <Metric label="Avg Time" value={`${metrics.avg_time.toFixed(2)}s`} />
        <Metric label="Hip Angle" value={`${metrics.hip_angle.toFixed(1)}\u00B0`} />
        <Metric label="Peak Vel" value={metrics.peak_velocity.toFixed(1)} />
      </div>
      <div
        className={`text-center text-lg font-bold py-2 rounded ${severityClasses[metrics.form_severity] ?? "text-white"}`}
      >
        {metrics.form_message}
      </div>
    </div>
  );
}

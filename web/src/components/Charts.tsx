import { useEffect, useState } from "react";
import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  ResponsiveContainer,
  ReferenceLine,
} from "recharts";
import type { Metrics } from "../types";

const MAX_POINTS = 120;

interface ChartPoint {
  t: number;
  d: number;
  v: number;
}

interface Props {
  metrics: Metrics | null;
}

/**
 * Real-time displacement and velocity line charts.
 *
 * Maintains a rolling window of up to {@link MAX_POINTS} data points
 * and renders them with Recharts ``LineChart`` components.
 */
export function Charts({ metrics }: Props) {
  const [data, setData] = useState<ChartPoint[]>([]);

  useEffect(() => {
    if (!metrics) return;
    setData((prev) => {
      const next = [
        ...prev,
        {
          t: metrics.timestamp,
          d: metrics.displacement,
          v: metrics.velocity,
        },
      ];
      return next.length > MAX_POINTS ? next.slice(-MAX_POINTS) : next;
    });
  }, [metrics]);

  return (
    <div className="flex-1 flex flex-col gap-2 p-4 min-h-0">
      <div className="flex-1 min-h-0">
        <h3 className="text-[11px] font-medium text-gray-400 uppercase tracking-wide mb-1">
          Displacement (px)
        </h3>
        <ResponsiveContainer width="100%" height="90%">
          <LineChart data={data}>
            <XAxis dataKey="t" hide />
            <YAxis width={36} tick={{ fontSize: 10 }} />
            <Line
              type="monotone"
              dataKey="d"
              stroke="#00d4ff"
              dot={false}
              strokeWidth={2}
              isAnimationActive={false}
            />
          </LineChart>
        </ResponsiveContainer>
      </div>
      <div className="flex-1 min-h-0">
        <h3 className="text-[11px] font-medium text-gray-400 uppercase tracking-wide mb-1">
          Velocity (px/frame)
        </h3>
        <ResponsiveContainer width="100%" height="90%">
          <LineChart data={data}>
            <XAxis dataKey="t" hide />
            <YAxis width={36} tick={{ fontSize: 10 }} />
            <Line
              type="monotone"
              dataKey="v"
              stroke="#22c55e"
              dot={false}
              strokeWidth={2}
              isAnimationActive={false}
            />
            <ReferenceLine y={-50} stroke="#ef4444" strokeDasharray="3 3" />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}

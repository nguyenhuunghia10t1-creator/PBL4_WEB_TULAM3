import { useState } from "react";
import {
  Bar,
  CartesianGrid,
  ComposedChart,
  Legend,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { useHistoryPower } from "../hooks/useHistoryPower";
import type { HistoryPowerParams } from "../hooks/useHistoryPower";
import type { HistoryMetric } from "./KpiStrip";

type TimeRange = "24h" | "7d" | "30d";
type ChartType = "Line" | "Bar";

const RANGES: Record<TimeRange, Required<HistoryPowerParams>> = {
  "24h": { start: "-24h", end: "now()", interval: "1h" },
  "7d": { start: "-7d", end: "now()", interval: "1d" },
  "30d": { start: "-30d", end: "now()", interval: "1d" },
};

function formatTime(iso: string, range: TimeRange): string {
  try {
    const d = new Date(iso);
    if (range === "24h") {
      return d.toLocaleTimeString("vi-VN", {
        hour: "2-digit",
        minute: "2-digit",
      });
    }
    return d.toLocaleDateString("vi-VN", {
      month: "2-digit",
      day: "2-digit",
    });
  } catch {
    return iso;
  }
}

interface Props {
  className?: string;
  focusMetric?: HistoryMetric;
  title?: string;
}

export function HistoryChart({
  className,
  focusMetric,
  title = "Power history",
}: Props) {
  const [timeRange, setTimeRange] = useState<TimeRange>("24h");
  const [chartType, setChartType] = useState<ChartType>("Line");

  const { points, loading, error } = useHistoryPower(RANGES[timeRange]);

  if (loading) {
    return (
      <div className={`hmi-chart-placeholder ${className ?? ""}`}>
        Loading history...
      </div>
    );
  }

  if (error) {
    return (
      <div className={`hmi-chart-placeholder hmi-chart-placeholder--err ${className ?? ""}`}>
        Error: {error}
      </div>
    );
  }

  if (points.length === 0) {
    return (
      <div className={`hmi-chart-placeholder ${className ?? ""}`}>
        No history points
      </div>
    );
  }

  const chartData = points.map((p) => ({
    time: formatTime(p.time, timeRange),
    P_total: p.P_total,
    E_total: p.E_total,
  }));
  const powerOpacity = !focusMetric || focusMetric === "P_total" ? 0.95 : 0.34;
  const energyOpacity = !focusMetric || focusMetric === "E_total" ? 0.95 : 0.34;

  return (
    <div className={`hmi-history-chart ${className ?? ""}`}>
      <div className="hmi-chart-header">
        <h3 className="hmi-panel-title">{title}</h3>
        <div className="hmi-chart-controls">
          <div className="hmi-seg">
            {(["24h", "7d", "30d"] as TimeRange[]).map((r) => (
              <button
                key={r}
                type="button"
                className={`hmi-seg-btn${timeRange === r ? " hmi-seg-btn--active" : ""}`}
                onClick={() => setTimeRange(r)}
              >
                {r}
              </button>
            ))}
          </div>
          <div className="hmi-seg">
            {(["Line", "Bar"] as ChartType[]).map((t) => (
              <button
                key={t}
                type="button"
                className={`hmi-seg-btn${chartType === t ? " hmi-seg-btn--active" : ""}`}
                onClick={() => setChartType(t)}
              >
                {t}
              </button>
            ))}
          </div>
        </div>
      </div>

      <ResponsiveContainer width="100%" height={280}>
        <ComposedChart
          data={chartData}
          margin={{ top: 8, right: 56, bottom: 8, left: 8 }}
        >
          <CartesianGrid strokeDasharray="3 3" stroke="var(--color-border)" />
          <XAxis dataKey="time" tick={{ fontSize: 11 }} />
          <YAxis
            yAxisId="left"
            orientation="left"
            tick={{ fontSize: 11 }}
            tickFormatter={(v) => (typeof v === "number" ? v.toFixed(1) : v)}
            label={{
              value: "kW",
              angle: -90,
              position: "insideLeft",
              offset: 8,
              style: { fontSize: 11, fill: "var(--color-running)" },
            }}
          />
          <YAxis
            yAxisId="right"
            orientation="right"
            tick={{ fontSize: 11 }}
            tickFormatter={(v) => (typeof v === "number" ? v.toFixed(0) : v)}
            label={{
              value: "kWh",
              angle: 90,
              position: "insideRight",
              offset: 8,
              style: { fontSize: 11, fill: "var(--color-standby)" },
            }}
          />
          <Tooltip
            formatter={(value, name) => {
              if (typeof value !== "number") return ["--", name as string];
              return [`${value.toFixed(2)}`, name as string];
            }}
            contentStyle={{
              background: "#ffffff",
              border: "1px solid #e2e7ef",
              borderRadius: 6,
              fontSize: 12,
              color: "#1f2a37",
              boxShadow: "0 4px 12px rgba(15, 23, 42, 0.08)",
            }}
          />
          <Legend />

          {chartType === "Bar" ? (
            <Bar
              yAxisId="left"
              dataKey="P_total"
              name="P_total (kW)"
              fill="var(--color-running)"
              opacity={powerOpacity}
            />
          ) : (
            <Line
              yAxisId="left"
              type="monotone"
              dataKey="P_total"
              name="P_total (kW)"
              stroke="var(--color-running)"
              opacity={powerOpacity}
              dot={false}
              connectNulls={false}
            />
          )}

          <Line
            yAxisId="right"
            type="monotone"
            dataKey="E_total"
            name="E_total (kWh)"
            stroke="var(--color-standby)"
            opacity={energyOpacity}
            dot={false}
            connectNulls={false}
          />
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  );
}

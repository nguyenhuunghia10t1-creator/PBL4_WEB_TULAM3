import { KpiIcon } from "./KpiIcon";
import { KpiSparkline } from "./KpiSparkline";
import type { HmiKpi, HmiSystemStatus } from "../types/hmi";

export type HistoryMetric = "P_total" | "E_total";

function statusClassName(status: HmiSystemStatus): string {
  switch (status) {
    case "Normal":  return "status--normal";
    case "Warning": return "status--warning";
    case "Fault":   return "status--fault";
    case "Offline": return "status--offline";
  }
}

function statusTone(status: HmiSystemStatus): string {
  switch (status) {
    case "Normal":  return "ok";
    case "Warning": return "warn";
    case "Fault":   return "fault";
    case "Offline": return "off";
  }
}

function fmt(value: number | null, decimals: number): string {
  if (value === null) return "--";
  return value.toFixed(decimals);
}

interface Props {
  kpi: HmiKpi;
  onOpenHistory?: (metric: HistoryMetric) => void;
}

export function KpiStrip({ kpi, onOpenHistory }: Props) {
  return (
    <div className="hmi-kpi-strip">
      <button
        type="button"
        className="hmi-kpi-card hmi-kpi-card--power hmi-kpi-card--button"
        onClick={() => onOpenHistory?.("P_total")}
      >
        <KpiIcon kind="chart" />
        <div className="hmi-kpi-body">
          <span className="hmi-kpi-label">P_total</span>
          <div className="hmi-kpi-value">
            {fmt(kpi.P_total, 2)}
            <span className="hmi-kpi-unit">kW</span>
          </div>
          <span className="hmi-kpi-sub">Trend</span>
        </div>
        <KpiSparkline metric="P_total" />
      </button>

      <button
        type="button"
        className="hmi-kpi-card hmi-kpi-card--energy hmi-kpi-card--button"
        onClick={() => onOpenHistory?.("E_total")}
      >
        <KpiIcon kind="bolt" />
        <div className="hmi-kpi-body">
          <span className="hmi-kpi-label">E_total</span>
          <div className="hmi-kpi-value">
            {fmt(kpi.E_total, 1)}
            <span className="hmi-kpi-unit">kWh</span>
          </div>
          <span className="hmi-kpi-sub">Trend</span>
        </div>
        <KpiSparkline metric="E_total" />
      </button>

      <div className={`hmi-kpi-card hmi-kpi-card--${statusTone(kpi.System_Status)}`}>
        <KpiIcon kind="check" />
        <div className="hmi-kpi-body">
          <span className="hmi-kpi-label">System Status</span>
          <div className="hmi-kpi-status">
            <span className={`hmi-status-badge ${statusClassName(kpi.System_Status)}`}>
              {kpi.System_Status}
            </span>
          </div>
          <span className="hmi-kpi-sub">Payload state</span>
        </div>
      </div>

      <div className={`hmi-kpi-card ${kpi.Active_Alarm ? "hmi-kpi-card--fault" : "hmi-kpi-card--ok"}`}>
        <KpiIcon kind="bell" />
        <div className="hmi-kpi-body">
          <span className="hmi-kpi-label">Active Alarm</span>
          <span className={kpi.Active_Alarm ? "hmi-active-alarm" : "hmi-no-alarm"}>
            {kpi.Active_Alarm ?? "--"}
          </span>
          <span className="hmi-kpi-sub">{kpi.Active_Alarm ? "Attention required" : "No active alarms"}</span>
        </div>
      </div>
    </div>
  );
}

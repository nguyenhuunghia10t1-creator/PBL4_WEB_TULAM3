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
        <span className="hmi-kpi-label">P_total</span>
        <div className="hmi-kpi-value">
          {fmt(kpi.P_total, 2)}
          <span className="hmi-kpi-unit">kW</span>
        </div>
        <span className="hmi-kpi-sub">History chart</span>
      </button>

      <button
        type="button"
        className="hmi-kpi-card hmi-kpi-card--energy hmi-kpi-card--button"
        onClick={() => onOpenHistory?.("E_total")}
      >
        <span className="hmi-kpi-label">E_total</span>
        <div className="hmi-kpi-value">
          {fmt(kpi.E_total, 1)}
          <span className="hmi-kpi-unit">kWh</span>
        </div>
        <span className="hmi-kpi-sub">History chart</span>
      </button>

      <div className={`hmi-kpi-card hmi-kpi-card--${statusTone(kpi.System_Status)}`}>
        <span className="hmi-kpi-label">System_Status</span>
        <div className="hmi-kpi-status">
          <span className={`hmi-status-badge ${statusClassName(kpi.System_Status)}`}>
            {kpi.System_Status}
          </span>
        </div>
        <span className="hmi-kpi-sub">Backend system state</span>
      </div>

      <div className={`hmi-kpi-card ${kpi.Active_Alarm ? "hmi-kpi-card--warn" : "hmi-kpi-card--ok"}`}>
        <span className="hmi-kpi-label">Active_Alarm</span>
        <span className={kpi.Active_Alarm ? "hmi-active-alarm" : "hmi-no-alarm"}>
          {kpi.Active_Alarm ?? "--"}
        </span>
      </div>
    </div>
  );
}

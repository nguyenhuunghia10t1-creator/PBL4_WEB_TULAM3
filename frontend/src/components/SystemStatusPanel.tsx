import type { HmiRealtimePayload, HmiSystemStatus } from "../types/hmi";

function statusClassName(status: HmiSystemStatus): string {
  switch (status) {
    case "Normal":  return "status--normal";
    case "Warning": return "status--warning";
    case "Fault":   return "status--fault";
    case "Offline": return "status--offline";
  }
}

function fmtTime(iso: string | null): string {
  if (!iso) return "--";
  try {
    return new Date(iso).toLocaleTimeString("vi-VN", {
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit",
    });
  } catch {
    return "--";
  }
}

interface Props {
  payload: HmiRealtimePayload;
}

export function SystemStatusPanel({ payload }: Props) {
  const { kpi, alarms, timestamp } = payload;

  return (
    <div className="hmi-system-panel">
      <div className="hmi-panel-heading">
        <div>
          <h3 className="hmi-panel-title">System Status</h3>
          <span className="hmi-panel-subtitle">Realtime payload</span>
        </div>
        <span className={`hmi-status-badge ${statusClassName(kpi.System_Status)}`}>
          {kpi.System_Status}
        </span>
      </div>

      <div className="hmi-system-panel__grid">
        <div>
          <span>Timestamp</span>
          <strong>{fmtTime(timestamp)}</strong>
        </div>
        <div>
          <span>Alarm count</span>
          <strong>{alarms.length}</strong>
        </div>
        <div className="hmi-system-panel__wide">
          <span>Active_Alarm</span>
          <strong>{kpi.Active_Alarm ?? "--"}</strong>
        </div>
      </div>
    </div>
  );
}

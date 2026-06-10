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
          <span className="hmi-panel-subtitle">Realtime</span>
        </div>
        <span className={`hmi-status-badge ${statusClassName(kpi.System_Status)}`}>
          {kpi.System_Status}
        </span>
      </div>

      <div className="hmi-system-hero">
        <div className="hmi-system-hero__cell">
          <span className="hmi-system-hero__icon" aria-hidden="true">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <circle cx="12" cy="12" r="9" />
              <path d="M12 7v5l3 2" />
            </svg>
          </span>
          <div>
            <span className="hmi-system-hero__label">Timestamp</span>
            <strong className="hmi-system-hero__value">{fmtTime(timestamp)}</strong>
          </div>
        </div>

        <div className="hmi-system-hero__cell">
          <span className="hmi-system-hero__icon hmi-system-hero__icon--bell" aria-hidden="true">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <path d="M6 8a6 6 0 1 1 12 0c0 7 3 8 3 8H3s3-1 3-8z" />
              <path d="M10 21a2 2 0 0 0 4 0" />
            </svg>
          </span>
          <div>
            <span className="hmi-system-hero__label">Alarm count</span>
            <strong className="hmi-system-hero__value">{alarms.length}</strong>
          </div>
        </div>

        <div className="hmi-system-hero__sub">
          <span>Active alarm</span>
          <strong>{kpi.Active_Alarm ?? "--"}</strong>
        </div>
      </div>
    </div>
  );
}

import type { HmiSdm630, HmiAlarm } from "../types/hmi";

function fmt(v: number | null, decimals = 2): string {
  if (v === null) return "--";
  return v.toFixed(decimals);
}

function fmtTime(iso: string | null): string {
  if (!iso) return "--";
  try {
    const d = new Date(iso);
    return d.toLocaleTimeString("vi-VN", {
      hour: "2-digit", minute: "2-digit", second: "2-digit",
    });
  } catch {
    return iso;
  }
}

interface Props {
  sdm: HmiSdm630;
  alarms?: HmiAlarm[];
}

export function Sdm630Panel({ sdm, alarms = [] }: Props) {
  // Offline when primary measurements are all null (last_update_at may still be set)
  const isOffline = sdm.P_Total === null && sdm.U_L1 === null && sdm.Freq === null;
  const isStale = alarms.some(
    (a) => a.device_id === "SDM630" && a.code === "DEVICE_STALE",
  );

  let panelClass = "hmi-sdm-panel";
  if (isOffline) panelClass += " hmi-sdm-panel--offline";
  else if (isStale) panelClass += " hmi-sdm-panel--stale";

  const phases = [
    { cls: "l1", label: "L1", U: sdm.U_L1, I: sdm.I_L1, P: sdm.P_L1 },
    { cls: "l2", label: "L2", U: sdm.U_L2, I: sdm.I_L2, P: sdm.P_L2 },
    { cls: "l3", label: "L3", U: sdm.U_L3, I: sdm.I_L3, P: sdm.P_L3 },
  ];

  return (
    <div className={panelClass}>
      <div className="hmi-sdm-panel__header">
        <h3 className="hmi-panel-title">SDM630 — Đồng hồ tổng</h3>
        {isStale && !isOffline && (
          <span className="hmi-status-badge status--warning">Stale</span>
        )}
        {isOffline && (
          <span className="hmi-status-badge status--offline">Offline</span>
        )}
        <span className="hmi-panel-ts">Cập nhật: {fmtTime(sdm.last_update_at)}</span>
      </div>

      {/* Per-phase rows: L1/L2/L3 with colored badges */}
      {phases.map((ph) => (
        <div key={ph.label} className="hmi-sdm-phase-row">
          <span className={`hmi-phase-badge hmi-phase-badge--${ph.cls}`}>
            {ph.label}
          </span>
          <div className="hmi-sdm-cell">
            <span className="hmi-sdm-cell__key">V</span>
            <span className="hmi-sdm-cell__val">
              {fmt(ph.U, 1)}
              <span className="hmi-sdm-cell__unit"> V</span>
            </span>
          </div>
          <div className="hmi-sdm-cell">
            <span className="hmi-sdm-cell__key">I</span>
            <span className="hmi-sdm-cell__val">
              {fmt(ph.I, 2)}
              <span className="hmi-sdm-cell__unit"> A</span>
            </span>
          </div>
          <div className="hmi-sdm-cell">
            <span className="hmi-sdm-cell__key">P</span>
            <span className="hmi-sdm-cell__val">
              {fmt(ph.P, 2)}
              <span className="hmi-sdm-cell__unit"> kW</span>
            </span>
          </div>
        </div>
      ))}

      {/* Footer totals */}
      <div className="hmi-sdm-foot">
        <div className="hmi-sdm-foot__item">
          <span className="hmi-sdm-foot__label">Σ P_Total</span>
          <span className="hmi-sdm-foot__value">
            {fmt(sdm.P_Total, 2)}
            <span
              style={{ fontSize: 13, color: "var(--color-text-dim)", marginLeft: 4 }}
            >
              kW
            </span>
          </span>
        </div>
        <div className="hmi-sdm-foot__item">
          <span className="hmi-sdm-foot__label">E_Total</span>
          <span className="hmi-sdm-foot__value hmi-sdm-foot__value--secondary">
            {fmt(sdm.E_Total, 1)}
            <span
              style={{ fontSize: 11, color: "var(--color-text-dim)", marginLeft: 4 }}
            >
              kWh
            </span>
          </span>
        </div>
        <div className="hmi-sdm-foot__item">
          <span className="hmi-sdm-foot__label">Freq</span>
          <span className="hmi-sdm-foot__value hmi-sdm-foot__value--secondary">
            {fmt(sdm.Freq, 2)}
            <span
              style={{ fontSize: 11, color: "var(--color-text-dim)", marginLeft: 4 }}
            >
              Hz
            </span>
          </span>
        </div>
        <div className="hmi-sdm-foot__item">
          <span className="hmi-sdm-foot__label">PF</span>
          <span className="hmi-sdm-foot__value hmi-sdm-foot__value--secondary">
            {fmt(sdm.PF, 3)}
          </span>
        </div>
      </div>
    </div>
  );
}

import type { HmiInverter, HmiInverterStatus, HmiAlarm } from "../types/hmi";

function statusClass(s: HmiInverterStatus): string {
  switch (s) {
    case "Running": return "status--normal";
    case "Standby": return "status--standby";
    case "Fault":   return "status--fault";
    case "Offline": return "status--offline";
  }
}

function dotClass(s: HmiInverterStatus): string {
  switch (s) {
    case "Running": return "hmi-dot--ok";
    case "Standby": return "hmi-dot--off";
    case "Fault":   return "hmi-dot--alarm";
    case "Offline": return "hmi-dot--off";
  }
}

function fmt(v: number | null, decimals = 2, unit = ""): string {
  if (v === null) return "--";
  return `${v.toFixed(decimals)}${unit}`;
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
  deviceId: string;
  inverter: HmiInverter | null;
  alarms?: HmiAlarm[];
}

export function InverterCard({ deviceId, inverter, alarms = [] }: Props) {
  const status: HmiInverterStatus = inverter?.Status ?? "Offline";
  const isOffline = inverter === null || status === "Offline";
  const isStale = alarms.some(
    (a) => a.device_id === deviceId && a.code === "DEVICE_STALE",
  );

  let cardClass = "hmi-inv-card";
  if (isOffline) cardClass += " hmi-inv-card--offline";
  else if (isStale) cardClass += " hmi-inv-card--stale";

  return (
    <div className={cardClass}>
      <div className="hmi-inv-card__header">
        <span className="hmi-inv-card__id">{deviceId}</span>
        <div className="hmi-inv-card__badges">
          <span className={`hmi-dot ${dotClass(status)}`} />
          <span className={`hmi-status-badge ${statusClass(status)}`}>{status}</span>
          {isStale && !isOffline && (
            <span className="hmi-status-badge status--warning hmi-inv-stale-badge">
              Stale
            </span>
          )}
        </div>
      </div>

      {/* Big Pac number */}
      <div className="hmi-inv-card__pac-row">
        <span className="hmi-inv-card__pac">
          {inverter?.Pac !== null && inverter?.Pac !== undefined
            ? inverter.Pac.toFixed(2)
            : "--"}
        </span>
        <span className="hmi-inv-card__pac-unit">kW</span>
      </div>

      <div className="hmi-inv-card__grid">
        <div className="hmi-inv-card__row">
          <span>Udc</span>
          <strong>{fmt(inverter?.Udc ?? null, 1, " V")}</strong>
        </div>
        <div className="hmi-inv-card__row">
          <span>Idc</span>
          <strong>{fmt(inverter?.Idc ?? null, 2, " A")}</strong>
        </div>
        <div className="hmi-inv-card__row">
          <span>Uac</span>
          <strong>{fmt(inverter?.Uac ?? null, 1, " V")}</strong>
        </div>
        <div className="hmi-inv-card__row">
          <span>Iac</span>
          <strong>{fmt(inverter?.Iac ?? null, 2, " A")}</strong>
        </div>
        <div className="hmi-inv-card__row">
          <span>Freq</span>
          <strong>{fmt(inverter?.Freq ?? null, 2, " Hz")}</strong>
        </div>
        <div className="hmi-inv-card__row">
          <span>Energy</span>
          <strong>{fmt(inverter?.Energy ?? null, 1, " kWh")}</strong>
        </div>
      </div>

      {inverter?.Alarm && (
        <div className="hmi-inv-card__alarm">⚠ {inverter.Alarm}</div>
      )}
      <div className="hmi-inv-card__ts">
        {fmtTime(inverter?.last_update_at ?? null)}
      </div>
    </div>
  );
}

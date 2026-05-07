import type { HmiPvmet75, HmiPvmetStatus } from "../types/hmi";

function statusClass(status: HmiPvmetStatus): string {
  switch (status) {
    case "Normal":  return "status--normal";
    case "Stale":   return "status--warning";
    case "Offline": return "status--offline";
  }
}

function fmt(value: number | null, decimals = 1, unit = ""): string {
  if (value === null) return "--";
  return `${value.toFixed(decimals)}${unit}`;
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

type TempKind = "ambient" | "module";

function tempMeta(value: number | null, kind: TempKind) {
  if (value === null) {
    return { pct: 0, tone: "offline" };
  }

  const max = kind === "ambient" ? 60 : 90;
  const warm = kind === "ambient" ? 35 : 55;
  const hot = kind === "ambient" ? 45 : 70;
  const pct = Math.max(0, Math.min(100, (value / max) * 100));

  if (value >= hot) {
    return { pct, tone: "hot" };
  }
  if (value >= warm) {
    return { pct, tone: "warm" };
  }
  return { pct, tone: "normal" };
}

interface Props {
  pvmet: HmiPvmet75;
  onOpenDetails?: () => void;
}

export function Pvmet75Panel({ pvmet, onOpenDetails }: Props) {
  const irrPct =
    pvmet.Irradiance !== null
      ? Math.min(100, (pvmet.Irradiance / 1100) * 100)
      : 0;
  const ambientTemp = tempMeta(pvmet.Ambient_Temp, "ambient");
  const moduleTemp = tempMeta(pvmet.Module_Temp, "module");

  return (
    <button type="button" className="hmi-pvmet-panel" onClick={onOpenDetails}>
      <div className="hmi-pvmet-panel__header">
        <div>
          <h3 className="hmi-panel-title">PVmet75</h3>
          <span className="hmi-panel-subtitle">Environmental sensor</span>
        </div>
        <span className={`hmi-status-badge ${statusClass(pvmet.Status)}`}>
          {pvmet.Status}
        </span>
        <span className="hmi-panel-ts">Updated {fmtTime(pvmet.last_update_at)}</span>
      </div>

      <div className="hmi-pvmet-grid">
        <div className="hmi-pvmet-row">
          <span>Irradiance</span>
          <strong>{fmt(pvmet.Irradiance, 0, " W/m2")}</strong>
          <div className="hmi-pvmet-irr-bar">
            <div className="hmi-pvmet-irr-fill" style={{ width: `${irrPct}%` }} />
          </div>
        </div>
        <div className="hmi-pvmet-row">
          <span>Ambient_Temp</span>
          <strong>{fmt(pvmet.Ambient_Temp, 1, " C")}</strong>
          <div className="hmi-pvmet-temp-meter">
            <div
              className={`hmi-pvmet-temp-fill hmi-pvmet-temp-fill--${ambientTemp.tone}`}
              style={{ width: `${ambientTemp.pct}%` }}
            />
          </div>
        </div>
        <div className="hmi-pvmet-row">
          <span>Module_Temp</span>
          <strong>{fmt(pvmet.Module_Temp, 1, " C")}</strong>
          <div className="hmi-pvmet-temp-meter">
            <div
              className={`hmi-pvmet-temp-fill hmi-pvmet-temp-fill--${moduleTemp.tone}`}
              style={{ width: `${moduleTemp.pct}%` }}
            />
          </div>
        </div>
      </div>
    </button>
  );
}

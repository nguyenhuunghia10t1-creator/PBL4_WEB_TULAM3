import type { CSSProperties } from "react";
import type {
  HmiAlarm,
  HmiInverter,
  HmiInverterStatus,
  HmiRealtimePayload,
  HmiSdm630,
} from "../types/hmi";
import type { HistoryMetric } from "./KpiStrip";

const STAGE_W = 1000;
const STAGE_H = 460;

const ROWS = [
  { id: "INV1", y: 86, phaseY: 116, phase: "L1", phaseClass: "l1" },
  { id: "INV2", y: 178, phaseY: 176, phase: "L2", phaseClass: "l2" },
  { id: "INV3", y: 270, phaseY: 236, phase: "L3", phaseClass: "l3" },
  { id: "INV4", y: 362, phaseY: 362, phase: null, phaseClass: "bypass" },
] as const;

const BOX = {
  pv:   { x: 18,  w: 120, h: 70 },
  dc:   { x: 170, w: 108, h: 70 },
  inv:  { x: 318, w: 174, h: 84 },
  ac:   { x: 532, w: 108, h: 78 },
  sdm:  { x: 696, y: 70,  w: 150, h: 252 },
  grid: { x: 878, y: 70,  w: 104, h: 252 },
};

const COLUMNS = [
  { label: "PV ARRAY",  x: BOX.pv.x,   w: BOX.pv.w },
  { label: "DC",        x: BOX.dc.x,   w: BOX.dc.w },
  { label: "INVERTERS", x: BOX.inv.x,  w: BOX.inv.w },
  { label: "AC",        x: BOX.ac.x,   w: BOX.ac.w },
  { label: "METER",     x: BOX.sdm.x,  w: BOX.sdm.w },
  { label: "GRID",      x: BOX.grid.x, w: BOX.grid.w },
];

const INV_PROFILE: Record<string, { model: string; capacity_kw: number }> = {
  INV1: { model: "SUN-10K-G",   capacity_kw: 10 },
  INV2: { model: "SUN-10K-G",   capacity_kw: 10 },
  INV3: { model: "SUN-10K-G",   capacity_kw: 10 },
  INV4: { model: "SUN-5K-G1P",  capacity_kw: 5  },
};

type LineState = "live" | "idle" | "alarm" | "offline";

function flowStatusClass(status: HmiInverterStatus | undefined): string {
  switch (status) {
    case "Running": return "hmi-node--running";
    case "Standby": return "hmi-node--standby";
    case "Fault":   return "hmi-node--fault";
    case "Offline":
    default:        return "hmi-node--offline";
  }
}

function inverterLineState(inverter: HmiInverter | undefined): LineState {
  if (!inverter || inverter.Status === "Offline") return "offline";
  if (inverter.Status === "Fault" || inverter.Alarm) return "alarm";
  if (inverter.Status === "Running") return "live";
  return "idle";
}

function dcLineState(
  payload: HmiRealtimePayload,
  inverter: HmiInverter | undefined,
): LineState {
  const invState = inverterLineState(inverter);
  if (payload.pvmet75.Status === "Offline" || invState === "offline") {
    return "offline";
  }
  if (payload.pvmet75.Status === "Stale" || invState === "alarm") {
    return "alarm";
  }
  return invState;
}

function highestDeviceAlarm(
  alarms: HmiAlarm[],
  deviceId: string,
): HmiAlarm | null {
  const rank: Record<string, number> = { Warning: 1, Fault: 2, Critical: 3 };
  return alarms
    .filter((alarm) => alarm.device_id === deviceId)
    .sort((a, b) => (rank[b.severity] ?? 0) - (rank[a.severity] ?? 0))[0] ?? null;
}

function lineStateWithTargetAlarm(
  source: LineState,
  alarm: HmiAlarm | null,
): LineState {
  if (!alarm) return source;
  if (alarm.code === "DEVICE_OFFLINE" || alarm.severity === "Fault" || alarm.severity === "Critical") {
    return "offline";
  }
  return "alarm";
}

function lineClass(state: LineState, extra = ""): string {
  return `hmi-flow-line hmi-flow-line--${state}${extra ? ` ${extra}` : ""}`;
}

function pulseClass(state: LineState, extra = ""): string {
  return `hmi-flow-pulse hmi-flow-pulse--${state}${extra ? ` ${extra}` : ""}`;
}

function fmt(value: number | null | undefined, decimals = 2, unit = ""): string {
  if (value === null || value === undefined) return "--";
  return `${value.toFixed(decimals)}${unit}`;
}

function pct(value: number, total: number): string {
  return `${(value / total) * 100}%`;
}

function boxStyle(box: { x: number; y: number; w: number; h: number }): CSSProperties {
  return {
    left: pct(box.x, STAGE_W),
    top: pct(box.y, STAGE_H),
    width: pct(box.w, STAGE_W),
    height: pct(box.h, STAGE_H),
  };
}

function rowBox(
  kind: "pv" | "dc" | "inv" | "ac",
  y: number,
): { x: number; y: number; w: number; h: number } {
  const box = BOX[kind];
  return { x: box.x, y: y - box.h / 2, w: box.w, h: box.h };
}

function flowRailY(y: number): number {
  return y + 31;
}

function loadPercent(inverter: HmiInverter | undefined, capacity: number): number {
  if (!inverter || inverter.Pac === null || inverter.Pac === undefined) return 0;
  if (capacity <= 0) return 0;
  return Math.max(0, Math.min(100, (Math.abs(inverter.Pac) / capacity) * 100));
}

function inverterDisplayStatus(
  inverter: HmiInverter | undefined,
): { text: string; tone: "ok" | "warn" | "fault" | "off" } {
  if (!inverter || inverter.Status === "Offline") return { text: "OFFLINE", tone: "off" };
  if (inverter.Alarm) return { text: inverter.Alarm.toUpperCase(), tone: "fault" };
  switch (inverter.Status) {
    case "Running": return { text: "GENERATING", tone: "ok" };
    case "Standby": return { text: "STANDBY", tone: "warn" };
    case "Fault":   return { text: "FAULT", tone: "fault" };
    default:        return { text: "--", tone: "off" };
  }
}

function MetricRow({ label, value }: { label: string; value: string }) {
  return (
    <div className="hmi-flow-metric">
      <span>{label}</span>
      <strong>{value}</strong>
    </div>
  );
}

function ColumnLabels() {
  return (
    <div className="hmi-diagram__columns">
      {COLUMNS.map((col) => (
        <span
          key={col.label}
          className="hmi-diagram__col-label"
          style={{ left: pct(col.x, STAGE_W), width: pct(col.w, STAGE_W) }}
        >
          {col.label}
        </span>
      ))}
    </div>
  );
}

function PvArrayTile({
  index,
  state,
  y,
}: {
  index: number;
  state: LineState;
  y: number;
}) {
  return (
    <div
      className={`hmi-node hmi-node--pv hmi-node--${state}`}
      style={boxStyle(rowBox("pv", y))}
    >
      <span>PV String {index}</span>
      <div className="hmi-pv-mini" aria-hidden="true">
        {Array.from({ length: 12 }).map((_, cell) => (
          <i key={cell} />
        ))}
      </div>
    </div>
  );
}

function DcCard({
  inverter,
  state,
  y,
}: {
  inverter: HmiInverter | undefined;
  state: LineState;
  y: number;
}) {
  const pdc =
    inverter?.Udc !== null && inverter?.Udc !== undefined &&
    inverter?.Idc !== null && inverter?.Idc !== undefined
      ? (inverter.Udc * inverter.Idc) / 1000
      : null;
  return (
    <div
      className={`hmi-node hmi-node--plate hmi-node--dc hmi-node--${state}`}
      style={boxStyle(rowBox("dc", y))}
    >
      <div className="hmi-node__top">
        <span className="hmi-node__label">DC IN</span>
        <span className="hmi-node__arrow" aria-hidden="true">▸</span>
      </div>
      <MetricRow label="V" value={fmt(inverter?.Udc, 1, " V")} />
      <MetricRow label="I" value={fmt(inverter?.Idc, 2, " A")} />
      <MetricRow label="P" value={fmt(pdc, 2, " kW")} />
    </div>
  );
}

function AcCard({
  inverter,
  state,
  y,
}: {
  inverter: HmiInverter | undefined;
  state: LineState;
  y: number;
}) {
  return (
    <div
      className={`hmi-node hmi-node--plate hmi-node--ac hmi-node--${state}`}
      style={boxStyle(rowBox("ac", y))}
    >
      <div className="hmi-node__top">
        <span className="hmi-node__label">AC OUT</span>
        <span className="hmi-node__arrow" aria-hidden="true">▸</span>
      </div>
      <MetricRow label="V" value={fmt(inverter?.Uac, 1, " V")} />
      <MetricRow label="P" value={fmt(inverter?.Pac, 2, " kW")} />
      <MetricRow label="F" value={fmt(inverter?.Freq, 2, " Hz")} />
    </div>
  );
}

function InverterNode({
  id,
  inverter,
  y,
  onOpen,
}: {
  id: string;
  inverter: HmiInverter | undefined;
  y: number;
  onOpen?: (deviceId: string) => void;
}) {
  const status = inverter?.Status;
  const profile = INV_PROFILE[id] ?? { model: "--", capacity_kw: 10 };
  const percent = loadPercent(inverter, profile.capacity_kw);
  const display = inverterDisplayStatus(inverter);
  const labelId = id.replace(/^INV/, "INV-0");

  return (
    <button
      type="button"
      className={`hmi-node hmi-node--inverter ${flowStatusClass(status)}`}
      style={boxStyle(rowBox("inv", y))}
      onClick={() => onOpen?.(id)}
    >
      <div className="hmi-node__top">
        <div className="hmi-inv-title">
          <strong>{labelId}</strong>
          <span className="hmi-inv-model">{profile.model}</span>
        </div>
        <span className="hmi-inv-load">{percent.toFixed(0)}%</span>
      </div>
      <div className="hmi-node__power">
        {fmt(inverter?.Pac, 2)}
        <span> kW</span>
      </div>
      <div className={`hmi-inv-status hmi-inv-status--${display.tone}`}>
        <span className="hmi-inv-dot" aria-hidden="true" />
        {display.text}
      </div>
      <div className="hmi-inv-bar" aria-hidden="true">
        <div
          className={`hmi-inv-bar__fill hmi-inv-bar__fill--${display.tone}`}
          style={{ width: `${percent}%` }}
        />
      </div>
    </button>
  );
}

function MeterPanel({
  sdm,
  alarm,
  sumInv1to3,
  inv4Pac,
  onOpen,
}: {
  sdm: HmiSdm630;
  alarm: HmiAlarm | null;
  sumInv1to3: number | null;
  inv4Pac: number | null;
  onOpen?: () => void;
}) {
  const phases = [
    { cls: "l1", label: "L1", U: sdm.U_L1, I: sdm.I_L1, P: sdm.P_L1 },
    { cls: "l2", label: "L2", U: sdm.U_L2, I: sdm.I_L2, P: sdm.P_L2 },
    { cls: "l3", label: "L3", U: sdm.U_L3, I: sdm.I_L3, P: sdm.P_L3 },
  ];

  return (
    <button
      type="button"
      className={`hmi-node hmi-node--sdm${alarm ? " hmi-node--alarm" : ""}`}
      style={boxStyle(BOX.sdm)}
      onClick={() => onOpen?.()}
    >
      <div className="hmi-node__top">
        <div className="hmi-sdm-title">
          <strong>SDM630</strong>
          <span className="hmi-sdm-sub">3-PHASE METER</span>
        </div>
        {alarm ? (
          <span className={`hmi-status-badge ${alarm.severity === "Warning" ? "status--warning" : "status--fault"}`}>
            {alarm.severity}
          </span>
        ) : (
          <span className="hmi-sdm-tag">RS485</span>
        )}
      </div>
      <div className="hmi-sdm-phases">
        {phases.map((phase) => (
          <div className="hmi-sdm-phase" key={phase.label}>
            <span className={`hmi-phase-badge hmi-phase-badge--${phase.cls}`}>
              {phase.label}
            </span>
            <strong>{fmt(phase.U, 1)}</strong>
            <strong>{fmt(phase.I, 2)}</strong>
            <strong>{fmt(phase.P, 2)}</strong>
          </div>
        ))}
      </div>
      <div className="hmi-sdm-sum">
        <span>Σ INV 1-3 (3-PHASE)</span>
        <strong>{fmt(sumInv1to3, 2, " kW")}</strong>
        <em>
          + Inv 4 direct = {fmt(
            sumInv1to3 !== null && inv4Pac !== null ? sumInv1to3 + inv4Pac : null,
            2,
            " kW",
          )}
        </em>
      </div>
    </button>
  );
}

function UtilityGridPanel({
  pTotal,
  voltage,
  freq,
  onOpenHistory,
}: {
  pTotal: number | null;
  voltage: number | null;
  freq: number | null;
  onOpenHistory?: (metric: HistoryMetric) => void;
}) {
  return (
    <div className="hmi-node hmi-node--grid-total" style={boxStyle(BOX.grid)}>
      <svg className="hmi-grid-scene" viewBox="0 0 220 110" aria-hidden="true">
        {/* Tree */}
        <ellipse cx="22" cy="74" rx="14" ry="18" fill="#86efac" />
        <ellipse cx="14" cy="64" rx="10" ry="12" fill="#a7f3d0" />
        <ellipse cx="30" cy="62" rx="10" ry="12" fill="#a7f3d0" />
        <rect x="20" y="84" width="4" height="14" fill="#92400e" />

        {/* Ground line */}
        <line x1="0" y1="100" x2="220" y2="100" stroke="#cbd5e1" strokeWidth="1" />

        {/* House */}
        <path d="M50 100 L50 70 L80 48 L110 70 L110 100 Z" fill="#fef3c7" stroke="#f59e0b" strokeWidth="1.5" strokeLinejoin="round" />
        {/* Roof line accent */}
        <path d="M50 70 L80 48 L110 70" fill="none" stroke="#d97706" strokeWidth="1.5" strokeLinejoin="round" />
        {/* Door */}
        <rect x="74" y="80" width="12" height="20" fill="#92400e" />
        {/* Windows */}
        <rect x="58" y="76" width="10" height="10" fill="#bae6fd" stroke="#0284c7" strokeWidth="0.8" />
        <rect x="92" y="76" width="10" height="10" fill="#bae6fd" stroke="#0284c7" strokeWidth="0.8" />

        {/* Power line dashed from tower top to house roof */}
        <line x1="80" y1="48" x2="170" y2="34" stroke="#94a3b8" strokeWidth="1.2" strokeDasharray="4 3" />

        {/* Utility tower */}
        <g stroke="#475569" strokeWidth="1.6" strokeLinecap="round" fill="none">
          <path d="M158 100 L170 30 L182 100" />
          <path d="M162 80 L178 80" />
          <path d="M158 100 L182 100" />
          <path d="M150 56 L190 56" />
          <path d="M154 42 L186 42" />
          <path d="M162 80 L178 64 M178 80 L162 64" />
          <path d="M164 62 L176 50 M176 62 L164 50" />
        </g>
        <g fill="#f59e0b">
          <circle cx="150" cy="56" r="2" />
          <circle cx="190" cy="56" r="2" />
          <circle cx="154" cy="42" r="2" />
          <circle cx="186" cy="42" r="2" />
        </g>
      </svg>
      <div className="hmi-grid-label">Building / Utility Grid</div>
      <button
        type="button"
        className="hmi-grid-power"
        onClick={() => onOpenHistory?.("P_total")}
      >
        <strong>{fmt(pTotal, 2)}</strong>
        <span> kW</span>
      </button>
      <div className="hmi-grid-sub">
        {fmt(voltage, 0, " V")} <em>·</em> {fmt(freq, 2, " Hz")}
      </div>
    </div>
  );
}

function FlowOverlay({
  payload,
  sdmAlarm,
}: {
  payload: HmiRealtimePayload;
  sdmAlarm: HmiAlarm | null;
}) {
  const x = {
    pvL: BOX.pv.x,
    pvR: BOX.pv.x + BOX.pv.w,
    dcL: BOX.dc.x,
    dcR: BOX.dc.x + BOX.dc.w,
    invL: BOX.inv.x,
    invM: BOX.inv.x + BOX.inv.w / 2,
    invR: BOX.inv.x + BOX.inv.w,
    acL: BOX.ac.x,
    acR: BOX.ac.x + BOX.ac.w,
    sdmL: BOX.sdm.x,
    sdmR: BOX.sdm.x + BOX.sdm.w,
    gridL: BOX.grid.x,
  };
  const gridBypassY = BOX.grid.y + BOX.grid.h - 30;
  const inv4RailY = flowRailY(ROWS[3].y);
  const bypassPath = `M ${x.acR - 4} ${inv4RailY} L ${x.gridL - 28} ${inv4RailY} L ${x.gridL - 28} ${gridBypassY} L ${x.gridL} ${gridBypassY}`;
  const bypassState = lineStateWithTargetAlarm(
    inverterLineState(payload.inverters.INV4),
    null,
  );

  return (
    <svg
      className="hmi-flow-svg"
      viewBox={`0 0 ${STAGE_W} ${STAGE_H}`}
      preserveAspectRatio="none"
      aria-hidden="true"
    >
      <defs>
        <filter id="hmi-dc-glow" x="-40%" y="-40%" width="180%" height="180%">
          <feGaussianBlur stdDeviation="2.6" result="blur" />
          <feMerge>
            <feMergeNode in="blur" />
            <feMergeNode in="SourceGraphic" />
          </feMerge>
        </filter>
        <filter id="hmi-ac-glow" x="-40%" y="-40%" width="180%" height="180%">
          <feGaussianBlur stdDeviation="2.3" result="blur" />
          <feMerge>
            <feMergeNode in="blur" />
            <feMergeNode in="SourceGraphic" />
          </feMerge>
        </filter>
      </defs>

      {ROWS.map((row) => {
        const inverter = payload.inverters[row.id];
        const dcState = dcLineState(payload, inverter);
        const acState = inverterLineState(inverter);
        const railY = flowRailY(row.y);
        const pvDcPath = `M ${x.pvR - 4} ${railY} L ${x.dcL} ${railY}`;
        const dcInvPath = `M ${x.dcR} ${railY} L ${x.invL + 6} ${railY}`;
        const acPath = `M ${x.invR - 6} ${railY} L ${x.acL + 4} ${railY}`;
        return (
          <g key={row.id}>
            <path className="hmi-flow-line-base hmi-flow-line-base--dc" d={pvDcPath} />
            <path className={lineClass(dcState, "hmi-flow-line--dc")} d={pvDcPath} />
            <path className={pulseClass(dcState, "hmi-flow-pulse--dc")} d={pvDcPath} />
            <path className="hmi-flow-line-base hmi-flow-line-base--dc" d={dcInvPath} />
            <path className={lineClass(dcState, "hmi-flow-line--dc")} d={dcInvPath} />
            <path className={pulseClass(dcState, "hmi-flow-pulse--dc")} d={dcInvPath} />
            <path className="hmi-flow-line-base hmi-flow-line-base--ac" d={acPath} />
            <path className={lineClass(acState, "hmi-flow-line--ac")} d={acPath} />
            <path className={pulseClass(acState, "hmi-flow-pulse--ac")} d={acPath} />
          </g>
        );
      })}

      {ROWS.slice(0, 3).map((row) => {
        const sourceState = inverterLineState(payload.inverters[row.id]);
        const state = lineStateWithTargetAlarm(sourceState, sdmAlarm);
        const phasePath = `M ${x.acR - 4} ${row.phaseY} L ${x.sdmL} ${row.phaseY}`;
        return (
          <g key={`${row.id}-sdm`}>
            <path
              className={`hmi-flow-line-base hmi-flow-line-base--phase hmi-flow-line-base--${row.phaseClass}`}
              d={phasePath}
            />
            <path
              className={lineClass(state, `hmi-flow-line--phase hmi-flow-line--${row.phaseClass}`)}
              d={phasePath}
            />
            <path
              className={pulseClass(state, `hmi-flow-pulse--phase hmi-flow-pulse--${row.phaseClass}`)}
              d={phasePath}
            />
          </g>
        );
      })}

      {ROWS.slice(0, 3).map((row) => {
        const sourceState = inverterLineState(payload.inverters[row.id]);
        const state = lineStateWithTargetAlarm(sourceState, sdmAlarm);
        const exitPath = `M ${x.sdmR} ${row.phaseY} L ${x.gridL} ${row.phaseY}`;
        return (
          <g key={`${row.id}-grid`}>
            <path
              className="hmi-flow-line-base hmi-flow-line-base--ac"
              d={exitPath}
            />
            <path
              className={lineClass(state, "hmi-flow-line--ac")}
              d={exitPath}
            />
            <path
              className={pulseClass(state, "hmi-flow-pulse--ac")}
              d={exitPath}
            />
          </g>
        );
      })}

      <g>
        <path className="hmi-flow-line-base hmi-flow-line-base--bypass" d={bypassPath} />
        <path
          className={lineClass(bypassState, "hmi-flow-line--ac hmi-flow-line--bypass")}
          d={bypassPath}
        />
        <path
          className={pulseClass(bypassState, "hmi-flow-pulse--ac hmi-flow-pulse--bypass")}
          d={bypassPath}
        />
      </g>
    </svg>
  );
}

interface Props {
  payload: HmiRealtimePayload;
  onOpenInverter?: (deviceId: string) => void;
  onOpenHistory?: (metric: HistoryMetric) => void;
  onOpenSdm?: () => void;
}

export function ProcessDiagram({
  payload,
  onOpenInverter,
  onOpenHistory,
  onOpenSdm,
}: Props) {
  const { inverters, kpi, sdm630, alarms } = payload;
  const sdmAlarm = highestDeviceAlarm(alarms, "SDM630");

  const sumInv1to3 =
    sdm630.P_L1 !== null && sdm630.P_L2 !== null && sdm630.P_L3 !== null
      ? sdm630.P_L1 + sdm630.P_L2 + sdm630.P_L3
      : sdm630.P_Total;

  const inv4Pac = inverters.INV4?.Pac ?? null;

  const uAvg =
    sdm630.U_L1 !== null && sdm630.U_L2 !== null && sdm630.U_L3 !== null
      ? (sdm630.U_L1 + sdm630.U_L2 + sdm630.U_L3) / 3
      : null;

  return (
    <section className="hmi-diagram">
      <div className="hmi-diagram__header">
        <div className="hmi-diagram__title">
          {"PROCESS - PV / DC / INV / AC / SDM630 / GRID"}
        </div>
        <div className="hmi-diagram__legend">
          <div className="hmi-diagram__legend-item">
            <div className="hmi-diagram__legend-bar hmi-diagram__legend-bar--dc" />
            DC
          </div>
          <div className="hmi-diagram__legend-item">
            <div className="hmi-diagram__legend-bar hmi-diagram__legend-bar--ac" />
            AC
          </div>
          <div className="hmi-diagram__legend-item">
            <span className="hmi-diagram__legend-dot" />
            Live data
          </div>
        </div>
      </div>

      <ColumnLabels />

      <div className="hmi-process-stage">
        <FlowOverlay payload={payload} sdmAlarm={sdmAlarm} />

        {ROWS.map((row, index) => {
          const inverter = inverters[row.id];
          const state = dcLineState(payload, inverter);
          return (
            <PvArrayTile
              key={`pv-${row.id}`}
              index={index + 1}
              state={state}
              y={row.y}
            />
          );
        })}

        {ROWS.map((row) => {
          const inverter = inverters[row.id];
          const dcState = dcLineState(payload, inverter);
          const acState = inverterLineState(inverter);
          return (
            <div key={row.id}>
              <DcCard inverter={inverter} state={dcState} y={row.y} />
              <InverterNode
                id={row.id}
                inverter={inverter}
                y={row.y}
                onOpen={onOpenInverter}
              />
              <AcCard inverter={inverter} state={acState} y={row.y} />
            </div>
          );
        })}

        <MeterPanel
          sdm={sdm630}
          alarm={sdmAlarm}
          sumInv1to3={sumInv1to3}
          inv4Pac={inv4Pac}
          onOpen={onOpenSdm}
        />
        <UtilityGridPanel
          pTotal={kpi.P_total}
          voltage={uAvg}
          freq={sdm630.Freq}
          onOpenHistory={onOpenHistory}
        />
      </div>
    </section>
  );
}

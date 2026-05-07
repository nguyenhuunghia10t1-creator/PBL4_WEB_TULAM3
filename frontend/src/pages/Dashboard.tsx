import { useEffect, useState } from "react";
import { AlarmList } from "../components/AlarmList";
import { HistoryChart } from "../components/HistoryChart";
import { KpiStrip } from "../components/KpiStrip";
import type { HistoryMetric } from "../components/KpiStrip";
import { ProcessDiagram } from "../components/ProcessDiagram";
import { Pvmet75Panel } from "../components/Pvmet75Panel";
import { SystemStatusPanel } from "../components/SystemStatusPanel";
import { useRealtimeData } from "../hooks/useRealtimeData";
import type {
  HmiAlarm,
  HmiInverter,
  HmiRealtimePayload,
  HmiSdm630,
  HmiSystemStatus,
} from "../types/hmi";

type DetailModal =
  | { type: "history"; metric: HistoryMetric }
  | { type: "inverter"; deviceId: string }
  | { type: "sdm630" }
  | { type: "pvmet75" };

function systemDotClass(status: HmiSystemStatus | undefined): string {
  switch (status) {
    case "Normal":  return "hmi-dot--ok";
    case "Warning": return "hmi-dot--warn";
    case "Fault":   return "hmi-dot--alarm";
    case "Offline":
    default:        return "hmi-dot--off";
  }
}

function formatPayloadTime(iso: string | null | undefined): string {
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

function fmt(value: number | null | undefined, decimals = 2, unit = ""): string {
  if (value === null || value === undefined) return "--";
  return `${value.toFixed(decimals)}${unit}`;
}

function textValue(value: string | null | undefined): string {
  return value ?? "--";
}

function DetailRow({
  label,
  value,
}: {
  label: string;
  value: string;
}) {
  return (
    <div className="hmi-detail-row">
      <span>{label}</span>
      <strong>{value}</strong>
    </div>
  );
}

function RelatedAlarms({
  alarms,
  deviceId,
}: {
  alarms: HmiAlarm[];
  deviceId: string;
}) {
  const related = alarms.filter((alarm) => alarm.device_id === deviceId);
  return (
    <div className="hmi-detail-alarms">
      <span>payload.alarms</span>
      {related.length === 0 ? (
        <strong>--</strong>
      ) : (
        related.map((alarm, index) => (
          <div className="hmi-detail-alarm" key={`${alarm.code}-${index}`}>
            <b>{alarm.severity}</b>
            <span>{alarm.code}</span>
            <em>{alarm.message}</em>
          </div>
        ))
      )}
    </div>
  );
}

function InverterDetail({
  deviceId,
  inverter,
  alarms,
}: {
  deviceId: string;
  inverter: HmiInverter | undefined;
  alarms: HmiAlarm[];
}) {
  return (
    <>
      <div className="hmi-detail-grid">
        <DetailRow label="Status" value={textValue(inverter?.Status)} />
        <DetailRow label="Udc" value={fmt(inverter?.Udc, 1, " V")} />
        <DetailRow label="Idc" value={fmt(inverter?.Idc, 2, " A")} />
        <DetailRow label="Uac" value={fmt(inverter?.Uac, 1, " V")} />
        <DetailRow label="Iac" value={fmt(inverter?.Iac, 2, " A")} />
        <DetailRow label="Pac" value={fmt(inverter?.Pac, 2, " kW")} />
        <DetailRow label="Freq" value={fmt(inverter?.Freq, 2, " Hz")} />
        <DetailRow label="Energy" value={fmt(inverter?.Energy, 1, " kWh")} />
        <DetailRow label="Alarm" value={textValue(inverter?.Alarm)} />
        <DetailRow
          label="last_update_at"
          value={formatPayloadTime(inverter?.last_update_at)}
        />
      </div>
      <RelatedAlarms alarms={alarms} deviceId={deviceId} />
    </>
  );
}

function SdmDetail({
  sdm,
  alarms,
}: {
  sdm: HmiSdm630;
  alarms: HmiAlarm[];
}) {
  return (
    <>
      <div className="hmi-detail-grid hmi-detail-grid--wide">
        <DetailRow label="U_L1" value={fmt(sdm.U_L1, 1, " V")} />
        <DetailRow label="U_L2" value={fmt(sdm.U_L2, 1, " V")} />
        <DetailRow label="U_L3" value={fmt(sdm.U_L3, 1, " V")} />
        <DetailRow label="I_L1" value={fmt(sdm.I_L1, 2, " A")} />
        <DetailRow label="I_L2" value={fmt(sdm.I_L2, 2, " A")} />
        <DetailRow label="I_L3" value={fmt(sdm.I_L3, 2, " A")} />
        <DetailRow label="P_L1" value={fmt(sdm.P_L1, 2, " kW")} />
        <DetailRow label="P_L2" value={fmt(sdm.P_L2, 2, " kW")} />
        <DetailRow label="P_L3" value={fmt(sdm.P_L3, 2, " kW")} />
        <DetailRow label="P_Total" value={fmt(sdm.P_Total, 2, " kW")} />
        <DetailRow label="E_Total" value={fmt(sdm.E_Total, 1, " kWh")} />
        <DetailRow label="Freq" value={fmt(sdm.Freq, 2, " Hz")} />
        <DetailRow label="PF" value={fmt(sdm.PF, 3)} />
        <DetailRow
          label="last_update_at"
          value={formatPayloadTime(sdm.last_update_at)}
        />
      </div>
      <RelatedAlarms alarms={alarms} deviceId="SDM630" />
    </>
  );
}

function PvmetDetail({ payload }: { payload: HmiRealtimePayload }) {
  const { pvmet75, alarms } = payload;
  return (
    <>
      <div className="hmi-detail-grid">
        <DetailRow label="Status" value={textValue(pvmet75.Status)} />
        <DetailRow
          label="Irradiance"
          value={fmt(pvmet75.Irradiance, 0, " W/m2")}
        />
        <DetailRow
          label="Ambient_Temp"
          value={fmt(pvmet75.Ambient_Temp, 1, " C")}
        />
        <DetailRow
          label="Module_Temp"
          value={fmt(pvmet75.Module_Temp, 1, " C")}
        />
        <DetailRow
          label="last_update_at"
          value={formatPayloadTime(pvmet75.last_update_at)}
        />
      </div>
      <RelatedAlarms alarms={alarms} deviceId="PVmet75" />
    </>
  );
}

function RealtimeModal({
  modal,
  payload,
  onClose,
}: {
  modal: DetailModal;
  payload: HmiRealtimePayload;
  onClose: () => void;
}) {
  const title =
    modal.type === "history"
      ? `${modal.metric} History`
      : modal.type === "inverter"
        ? modal.deviceId
        : modal.type === "sdm630"
          ? "SDM630"
          : "PVmet75";

  return (
    <div
      className="hmi-modal-backdrop"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <section className="hmi-modal" role="dialog" aria-modal="true" aria-label={title}>
        <div className="hmi-modal__header">
          <div>
            <h2>{title}</h2>
            <span>
              {modal.type === "history"
                ? "/api/history/power"
                : "hmi:realtime"}
            </span>
          </div>
          <button type="button" className="hmi-modal__close" onClick={onClose}>
            Close
          </button>
        </div>

        <div className="hmi-modal__body">
          {modal.type === "history" && (
            <HistoryChart
              focusMetric={modal.metric}
              title={`${modal.metric} history`}
            />
          )}
          {modal.type === "inverter" && (
            <InverterDetail
              deviceId={modal.deviceId}
              inverter={payload.inverters[modal.deviceId]}
              alarms={payload.alarms}
            />
          )}
          {modal.type === "sdm630" && (
            <SdmDetail sdm={payload.sdm630} alarms={payload.alarms} />
          )}
          {modal.type === "pvmet75" && <PvmetDetail payload={payload} />}
        </div>
      </section>
    </div>
  );
}

export function Dashboard() {
  const { data, isConnected, lastError } = useRealtimeData();
  const [now, setNow] = useState(() => new Date());
  const [modal, setModal] = useState<DetailModal | null>(null);

  useEffect(() => {
    const id = window.setInterval(() => setNow(new Date()), 1000);
    return () => window.clearInterval(id);
  }, []);

  useEffect(() => {
    if (!modal) return undefined;
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") setModal(null);
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [modal]);

  const timeStr = now.toLocaleTimeString("vi-VN", {
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  });
  const dateStr = now
    .toLocaleDateString("vi-VN", {
      weekday: "long",
      day: "2-digit",
      month: "2-digit",
      year: "numeric",
    })
    .toUpperCase();

  if (!isConnected && data === null) {
    return (
      <div className="hmi-connecting">
        <span className="hmi-connecting__dot" />
        <div>
          <div>Connecting to backend...</div>
          {lastError && <div className="hmi-connecting__error">{lastError}</div>}
        </div>
      </div>
    );
  }

  if (isConnected && data === null) {
    return (
      <div className="hmi-connecting">
        <span className="hmi-connecting__dot hmi-connecting__dot--ok" />
        <span>Connected. Waiting for first realtime payload...</span>
      </div>
    );
  }

  const payload = data!;
  const alarmCount = payload.alarms.length;
  const sampleTime = formatPayloadTime(payload.timestamp);

  return (
    <div className="hmi-dashboard">
      <header className="hmi-header">
        <div className="hmi-brand">
          <div className="hmi-brand-mark" />
          <div>
            <div className="hmi-brand-name">SOLAR PV - HMI</div>
            <div className="hmi-brand-sub">Realtime monitoring</div>
          </div>
        </div>

        <div className="hmi-header-status">
          <div className="hmi-pill">
            <span className={`hmi-dot ${systemDotClass(payload.kpi.System_Status)}`} />
            {payload.kpi.System_Status ?? "--"}
          </div>
          <div className="hmi-pill">
            <span className={`hmi-dot ${alarmCount > 0 ? "hmi-dot--alarm" : "hmi-dot--ok"}`} />
            {alarmCount} Alarm{alarmCount === 1 ? "" : "s"}
          </div>
          <div className="hmi-pill">
            <span className="hmi-dot hmi-dot--ok" />
            Sample {sampleTime}
          </div>
        </div>

        <div className="hmi-header-clock">
          <div className="hmi-header-clock__time">{timeStr}</div>
          <div className="hmi-header-clock__date">{dateStr}</div>
        </div>
      </header>

      <KpiStrip
        kpi={payload.kpi}
        onOpenHistory={(metric) => setModal({ type: "history", metric })}
      />
      <ProcessDiagram
        payload={payload}
        onOpenInverter={(deviceId) => setModal({ type: "inverter", deviceId })}
        onOpenHistory={(metric) => setModal({ type: "history", metric })}
        onOpenSdm={() => setModal({ type: "sdm630" })}
      />

      <section className="hmi-bottom-grid">
        <Pvmet75Panel
          pvmet={payload.pvmet75}
          onOpenDetails={() => setModal({ type: "pvmet75" })}
        />
        <SystemStatusPanel payload={payload} />
        <AlarmList alarms={payload.alarms} />
      </section>

      {modal && (
        <RealtimeModal
          modal={modal}
          payload={payload}
          onClose={() => setModal(null)}
        />
      )}
    </div>
  );
}

import type { HmiAlarm } from "../types/hmi";

function severityClass(severity: string): string {
  switch (severity) {
    case "Critical": return "alarm--critical";
    case "Fault":    return "alarm--fault";
    case "Warning":  return "alarm--warning";
    default:         return "alarm--info";
  }
}

interface Props {
  alarms: HmiAlarm[];
}

export function AlarmList({ alarms }: Props) {
  if (alarms.length === 0) {
    return (
      <div className="hmi-alarm-list">
        <div className="hmi-panel-heading">
          <div>
            <h3 className="hmi-panel-title">Event Log</h3>
            <span className="hmi-panel-subtitle">Backend alarms</span>
          </div>
          <span className="hmi-status-badge status--normal">0 Active</span>
        </div>
        <div className="hmi-alarm-list--empty">--</div>
      </div>
    );
  }

  return (
    <div className="hmi-alarm-list">
      <div className="hmi-panel-heading">
        <div>
          <h3 className="hmi-panel-title">Event Log</h3>
          <span className="hmi-panel-subtitle">Backend alarms</span>
        </div>
        <span className="hmi-status-badge status--fault">
          {alarms.length} Active
        </span>
      </div>
      <ul className="hmi-alarm-list__items">
        {alarms.map((alarm, index) => (
          <li
            key={`${alarm.code}-${alarm.device_id ?? "system"}-${index}`}
            className={`hmi-alarm-item ${severityClass(alarm.severity)}`}
          >
            <span className="hmi-alarm-item__severity">{alarm.severity}</span>
            <span className="hmi-alarm-item__code">{alarm.code}</span>
            <span className="hmi-alarm-item__msg">{alarm.message}</span>
            <span className="hmi-alarm-item__device">{alarm.device_id ?? "--"}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

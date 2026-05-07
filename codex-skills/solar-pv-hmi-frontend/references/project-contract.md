# Project Contract Reference

## Stack

- Frontend: Vite, React, TypeScript, Recharts, `socket.io-client`.
- Frontend entry: `frontend/src/main.tsx` -> `frontend/src/App.tsx` -> `frontend/src/pages/Dashboard.tsx`.
- Backend: FastAPI + Socket.IO ASGI app.
- Runtime data path: Modbus devices or simulator -> backend poller/status store -> `backend/app/realtime.py` -> Socket.IO `hmi:realtime` -> frontend hooks/components.
- Historical data path: backend writes KPI snapshots to InfluxDB, then `/api/history/power` queries `P_total` and `E_total`.

## Realtime Contract

Frontend hook:

- `frontend/src/hooks/useRealtimeData.ts`
- Default backend URL: `import.meta.env.VITE_BACKEND_URL ?? "http://localhost:8000"`
- Socket.IO event: `hmi:realtime`

Payload type:

```ts
interface HmiRealtimePayload {
  timestamp: string;
  kpi: HmiKpi;
  inverters: Record<string, HmiInverter>;
  sdm630: HmiSdm630;
  pvmet75: HmiPvmet75;
  alarms: HmiAlarm[];
}
```

KPI fields:

- `P_total: number | null`
- `E_total: number | null`
- `System_Status: "Normal" | "Warning" | "Fault" | "Offline"`
- `Active_Alarm: string | null`

Inverter fields:

- `Status: "Running" | "Standby" | "Fault" | "Offline"`
- `Udc`, `Idc`, `Uac`, `Iac`, `Pac`, `Freq`, `Energy`: `number | null`
- `Alarm: string | null`
- `last_update_at: string | null`

SDM630 fields:

- `U_L1`, `U_L2`, `U_L3`, `I_L1`, `I_L2`, `I_L3`
- `P_L1`, `P_L2`, `P_L3`, `P_Total`, `E_Total`
- `Freq`, `PF`
- all numeric fields are `number | null`
- `last_update_at: string | null`

PVmet75 fields:

- `Irradiance`, `Ambient_Temp`, `Module_Temp`: `number | null`
- `Status: "Normal" | "Stale" | "Offline"`
- `last_update_at: string | null`

Alarm fields:

- `code: string`
- `severity: string`
- `message: string`
- `device_id: string | null`

## History Contract

Frontend hook:

- `frontend/src/hooks/useHistoryPower.ts`
- Endpoint: `/api/history/power`
- Query params: `start`, `end`, `interval`
- Defaults: `start=-24h`, `end=now()`, `interval=1h`

Response:

```ts
{
  points: Array<{
    time: string;
    P_total: number | null;
    E_total: number | null;
  }>;
}
```

Current chart metrics:

- `P_total` in kW
- `E_total` in kWh

## Docker And Env

- Root `docker-compose.yml` runs `influxdb`, `backend`, and `frontend`.
- Frontend service exposes `http://localhost:3000`.
- Backend service exposes `http://localhost:8000`.
- InfluxDB exposes `http://localhost:8086`.
- Frontend build arg: `VITE_BACKEND_URL: ${VITE_BACKEND_URL:-http://localhost:8000}`.

## Real-Device UI Implications

- Offline devices produce `null` telemetry plus offline/stale statuses and alarms.
- The UI must make missing data clear without replacing it with fake zeros.
- Stale/offline alarms are operationally important and should be visible near affected devices and in the alarm list.
- The same UI path must work for simulator data and real RJ45 Modbus data; avoid simulator-specific assumptions in normal components.

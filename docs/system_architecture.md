---
title: "System Architecture"
project: "Web HMI giam sat he thong dien mat troi"
version: "1.1"
date: "2026-05-09"
---

# System Architecture - Solar PV HMI

Tai lieu nay mo ta kien truc hien tai cua repo. Neu can chi tiet register/tag/UI/runbook, doc them:

- `CLAUDE.md` cho hard contracts ngan gon.
- `docs/session-notes.md` cho cac thay doi da verify gan day.
- `docs/device_register_map_v1_5.md` cho register, tag, KPI, alarm, payload.
- `docs/thiet_ke_hmi_solar_pv.md` cho HMI behavior/visual direction.
- `RUN_PROGRAM_GUIDE.md` cho simulator, real lab, Docker, cleanup.

## 1. System Overview

```text
Field devices over Modbus TCP
  INV1..INV4  192.168.10.31..34:502  slave 126  poll 2000 ms
  SDM630      192.168.10.21:502       slave 2    poll 2000 ms
  PVmet75     192.168.10.23:502       slave 60   poll 5000 ms

Backend Python 3.11 / FastAPI / python-socketio
  ModbusClientPool -> DevicePoller -> DeviceStatusStore
  realtime loop in main.py:
    snapshot store -> build_payload() -> emit hmi:realtime -> write_snapshot()
  REST:
    GET /api/history/power -> InfluxDB query
    GET /api/health -> {"status": "ok"}

InfluxDB 2.7
  measurements: inverter, grid, weather, kpi

Frontend React 19 / Vite 8 / TypeScript 6
  useRealtimeData() listens to hmi:realtime
  useHistoryPower() fetches /api/history/power
  Dashboard renders SCADA/HMI panels with plain CSS
```

Ports/mac dinh:

- Frontend Docker/nginx: host `3000` -> container `80`.
- Backend: host/container `8000`.
- InfluxDB: host/container `8086`.

## 2. Backend Runtime

Module ownership hien tai:

- `backend/app/modbus/client.py`: async Modbus TCP pool keyed by `(ip, port)`, co lock rieng cho moi socket.
- `backend/app/modbus/register_map.py`: parse `backend/device_config.yaml`, preserve `optional`, `scale_factor`, `extras`.
- `backend/app/modbus/poller.py`: mot polling task moi device; doc register blocks, decode, update `DeviceStatusStore`.
- `backend/app/modbus/device_status.py`: in-memory store voi `comm_status`, `tags`, `expected_tags`, stale/offline refresh.
- `backend/app/realtime.py`: pure payload builder; tinh status, alarms, KPI.
- `backend/app/influx_writer.py`: build Influx points tu realtime payload va write snapshot.
- `backend/app/history.py`: validate va query `/api/history/power`.
- `backend/app/main.py`: FastAPI app, Socket.IO ASGI app, lifespan, poller start/stop, realtime loop, routes.

Quan trong: `poller.py` khong tinh KPI, khong emit Socket.IO, va khong ghi InfluxDB. KPI/status/alarm nam trong `realtime.py`; emit va persist nam trong realtime loop cua `main.py`.

Startup trong FastAPI lifespan:

1. `get_settings()` doc env lazily.
2. `load_runtime_config()` doc device config.
3. Tao `ModbusClientPool`, `DeviceStatusStore`, `DevicePoller`.
4. Tao `InfluxDBClient`, `write_api(SYNCHRONOUS)`, `query_api()`.
5. `await poller.start()`.
6. Spawn realtime task.

Shutdown theo thu tu: stop realtime task -> `poller.stop()` -> `influx.close()`.

## 3. Realtime Contract

Socket.IO event name co dinh: `hmi:realtime`.

Emit cadence hien tai: `REALTIME_EMIT_INTERVAL_S = 1.0`.

Realtime loop:

```text
DeviceStatusStore.all_states()
  -> realtime.build_payload(states, devices, now)
  -> sio.emit("hmi:realtime", payload)
  -> influx_writer.write_snapshot(write_api, payload, bucket, org)
  -> sleep up to 1 second
```

Payload root keys phai giu:

- `timestamp`
- `kpi`
- `inverters`
- `sdm630`
- `pvmet75`
- `alarms`

Frontend type contract nam o `frontend/src/types/hmi.ts`. Khi thay doi payload backend, phai cap nhat frontend types/hooks/components/tests lien quan cung luc.

## 4. KPI, Status, Alarm

Backend la source of truth cho KPI:

- `P_total = SDM_P_Total + INV4_Pac`
- `E_total = SDM_E_Total + INV4_Energy`

Frontend khong tinh lai KPI va khong cong `INV1_Pac`, `INV2_Pac`, `INV3_Pac` vao `P_total`.

Status enums:

- `INVx_Status`: `Running`, `Standby`, `Fault`, `Offline`
- `PVmet_Status`: `Normal`, `Stale`, `Offline`
- `System_Status`: `Normal`, `Warning`, `Fault`, `Offline`
- Internal Modbus `comm_status`: `Running`, `Stale`, `Offline`

Stale/offline rules:

- stale khi `now - last_successful_poll_at > 2 * polling_interval_ms`
- offline khi `now - last_successful_poll_at > 5 * polling_interval_ms`
- stale giu last value va tao `DEVICE_STALE`
- offline null tat ca expected tags cua device va tao `DEVICE_OFFLINE`

Alarm MVP hien co:

- `DEVICE_STALE`
- `DEVICE_OFFLINE`
- `INVERTER_EVENT`

`compute_inverter_status()` hien xem `INVx_PVConn == 0` la `Fault`; can verify tren inverter that neu enum thiet bi khac SunSpec convention.

## 5. Modbus/Register Rules

Device IP, port, slave ID, poll interval, register map nam trong `backend/device_config.yaml`.

Poller rules:

- FC03/FC04 block count khong vuot 125 registers.
- Data register va scale-factor register phai nam trong cung TCP read block.
- Optional register khong merge voi mandatory block.
- Optional block failure chi degrade optional tag thanh `None`, khong mark failed ca device.
- `signed_value=True` chi dung cho `INVx_Pac`/W register.
- SunSpec scale-factor sentinel `0x8000` decode thanh `None`.

PVmet irradiance:

- Config `irradiance_source` mac dinh la `poa`.
- Payload va Influx chi expose alias `pvmet75.Irradiance`.
- Khong expose/write raw `PVmet_Irradiance_GHI` va `PVmet_Irradiance_POA` vao UI/history.

## 6. History and InfluxDB

REST endpoint hien co:

```text
GET /api/history/power?start=-24h&end=now()&interval=1h
```

Response shape:

```json
{
  "points": [
    {"time": "2026-05-09T00:00:00+00:00", "P_total": 12.3, "E_total": 456.7}
  ]
}
```

`history.py` validate `start`, `end`, `interval` bang regex truoc khi noi suy vao Flux query. Invalid input -> HTTP 400. Runtime query error -> HTTP 500.

Influx measurements:

- `inverter`: tag `device_id`; fields `Pac`, `Uac`, `Iac`, `Udc`, `Idc`, `Freq`, `Energy`, `Status`.
- `grid`: SDM630 fields `U_L1..3`, `I_L1..3`, `P_L1..3`, `P_Total`, `E_Total`, `Freq`, `PF`.
- `weather`: fields `Irradiance`, `Ambient_Temp`, `Module_Temp`.
- `kpi`: fields `P_total`, `E_total`, `System_Status`.

Influx writer rules:

- `None` fields are skipped; never write `field=null`.
- `weather` writes only alias `Irradiance`.
- Sync `WriteApi.write()` is wrapped in `asyncio.to_thread()`.
- Write exceptions are logged as warning and do not kill realtime loop.
- There is no poller-level Influx retry/backoff. Slow Influx can still delay realtime cadence because `write_snapshot()` is awaited in the realtime loop.

## 7. Frontend Architecture

Frontend stack:

- React 19
- Vite 8
- TypeScript 6
- socket.io-client
- Recharts
- plain CSS in `frontend/src/hmi.css`
- No Tailwind, no UI kit

Main files:

- `frontend/src/types/hmi.ts`: realtime/history payload types.
- `frontend/src/hooks/useRealtimeData.ts`: Socket.IO `hmi:realtime`.
- `frontend/src/hooks/useHistoryPower.ts`: REST `/api/history/power`.
- `frontend/src/pages/Dashboard.tsx`: HMI orchestration.
- `frontend/src/components/*`: KPI, process diagram, device panels, alarms, history chart.

Frontend rules:

- Khong dung mock/default fake telemetry trong production path.
- Render null/missing telemetry thanh `--`.
- Status color/style dua tren backend `Status` fields va `payload.alarms`.
- History chart chi dung `P_total` va `E_total` tu `/api/history/power`.
- Khong invent per-inverter history endpoint neu backend chua co.

## 8. Config and Deployment

Env/config:

- Secrets/token/password doc tu `.env` hoac env vars.
- `.env.example` la public default; `.env` optional va khong commit.
- `INFLUXDB_TOKEN` placeholder chi dung local/dev.
- `DEVICE_CONFIG_PATH` chi set khi chay simulator hoac override co chu dich.
- Real lab: khong tro `DEVICE_CONFIG_PATH` den `tools/sim/runtime/device_config.sim.yaml`.

Docker compose hien tai:

- `influxdb` image `influxdb:2.7`, healthcheck `/ping`.
- `backend` build tu `./backend`, mount `./backend/device_config.yaml:/app/device_config.yaml:ro`.
- `frontend` build tu `./frontend`, build arg `VITE_BACKEND_URL`.
- `env_file` dung `.env.example` va optional `.env`.
- Tranh chay Docker frontend port 3000 cung luc voi Vite dev server port 3000.

CORS:

- REST CORS doc tu `CORS_ALLOWED_ORIGINS`, default `http://localhost:3000`.
- Socket.IO hien cau hinh `cors_allowed_origins="*"`.

## 9. Operational Risks

- Full-stack simulator/lab acceptance chua duoc ghi nhan la hoan tat.
- Slow Influx write co the lam tre realtime cadence.
- Alarm threshold day du cho AC voltage/frequency/module temperature/low-power chua implement het.
- `sdm_energy_mode`/`energy_mode` la commissioning risk; KPI hien dung `SDM_E_Total + INV4_Energy`.
- SDM byte/word order va PVConn enum can verify voi thiet bi that.
- History API validate syntax nhung chua co production-grade query bound/rate-limit.


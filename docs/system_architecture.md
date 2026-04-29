---
title: "System Architecture"
project: "Web HMI giám sát hệ thống điện mặt trời"
version: "1.0"
date: "2026-04-28"
---

# System Architecture — Solar PV HMI

---

## 1. System Overview

```
  Field Devices (Modbus TCP)
  ┌─────────────────────────────────────────────────────┐
  │  INV1    192.168.10.31:502  slave 126  poll 2000 ms │
  │  INV2    192.168.10.32:502  slave 126  poll 2000 ms │
  │  INV3    192.168.10.33:502  slave 126  poll 2000 ms │
  │  INV4    192.168.10.34:502  slave 126  poll 2000 ms │
  │  SDM630  192.168.10.21:502  slave 2    poll 2000 ms │
  │  PVmet75 192.168.10.23:502  slave 60   poll 5000 ms │
  └──────────────────────┬──────────────────────────────┘
                         │ Modbus TCP  (FC 03 / FC 04)
                         ▼
  ┌──────────────────────────────────────────────────────┐
  │           Backend  (Python 3.11 / FastAPI)           │
  │                                                      │
  │  modbus/poller.py                                    │
  │    ├─ reads registers  →  modbus/decoders.py         │
  │    ├─ updates in-memory  modbus/device_status.py     │
  │    ├─ computes KPI  (P_total, E_total,               │
  │    │                 System_Status, Active_Alarm)    │
  │    └─ writes timeseries ──────────────────────────►  │
  │                                         InfluxDB 2.7 │
  │  main.py  (FastAPI + python-socketio)      :8086     │
  │    ├─ background task: emit "hmi:realtime"           │
  │    └─ REST  GET /api/history/*  ◄── InfluxDB query   │
  │                                                      │
  └──────────┬───────────────────────────────────────────┘
             │  Socket.IO  event "hmi:realtime"
             │  HTTP REST  /api/history/*
             ▼
  ┌──────────────────────────────────────────────────────┐
  │       Frontend  (React 18 / Vite / TypeScript)       │
  │                                                      │
  │  hooks/useRealtimeData.ts  ← socket.io-client        │
  │  pages/Dashboard.tsx       ← KPI strip + cards       │
  │  Recharts                  ← history power chart     │
  └──────────────────────────────────────────────────────┘
```

---

## 2. Backend Module Map

| File | Responsibility |
|---|---|
| `app/main.py` | FastAPI application entry point. Mounts python-socketio ASGI app, registers REST routes (`/api/history/*`), starts the background polling task on startup event. |
| `app/config.py` | Loads `.env` and `device_config.yaml`. Exposes typed `Settings` and `DeviceConfig` objects consumed by every other module. Contains no business logic. |
| `app/modbus/client.py` | Thin wrapper around `pymodbus.AsyncModbusTcpClient`. Manages one TCP connection per device: connect, read holding or input registers, auto-reconnect on failure. Returns raw `list[int]` or raises on timeout/error. |
| `app/modbus/decoders.py` | Pure decode functions with no I/O side effects. Implements `to_int16`, `to_uint32`, `decode_sunspec_scaled_value`, `decode_acc32_scaled`, `decode_float32_be`. These are the only functions that may touch raw register integers. |
| `app/modbus/register_map.py` | Loads the `register_groups` section of `device_config.yaml`. Provides device-keyed definitions (address, count, decode method, scale, unit) that `poller.py` uses to build poll requests. |
| `app/modbus/poller.py` | Core polling loop — one `asyncio.Task` per device. Per tick: calls `client.py` → `decoders.py` → updates `device_status.py` → computes KPI tags → writes a point to InfluxDB → signals `main.py` to emit the Socket.IO event. |
| `app/modbus/device_status.py` | Thread-safe in-memory state store. Holds per device: `last_successful_poll_at`, `last_values`, `status`. Exposes `update()` and `snapshot()` called by `poller.py` (writer) and `main.py` (reader). |

---

## 3. Data Flow A — Realtime

```
Modbus device
    │
    │  TCP read_holding_registers / read_input_registers
    ▼
modbus/client.py
    │  raw list[int] registers
    ▼
modbus/decoders.py
    │  decode_sunspec_scaled_value / decode_float32_be / decode_acc32_scaled
    │  → engineering-unit float values
    ▼
modbus/poller.py
    │  • record last_successful_poll_at
    │  • compute INVx_Status  (PVConn + Evt1 + Pac + timestamp)
    │  • compute P_total  = SDM_P_Total + INV4_Pac
    │  • compute E_total  = SDM_E_Total + INV4_Energy
    │  • compute System_Status, Active_Alarm
    ▼
modbus/device_status.py
    │  store snapshot in memory
    ▼
app/main.py  (background task reads snapshot each cycle)
    │
    │  sio.emit("hmi:realtime", payload)
    ▼
Frontend — hooks/useRealtimeData.ts
    │  socket.on("hmi:realtime", handler)
    ▼
pages/Dashboard.tsx
    re-renders KPI strip, inverter cards, SDM630 panel, PVmet75 panel
```

Socket.IO event name: `hmi:realtime` (fixed — never rename).

Payload root keys: `timestamp`, `kpi`, `inverters`, `sdm630`, `pvmet75`, `alarms`.
Full payload schema and canonical tag → path mapping: `device_register_map_v1_5.md` section 11.3.

---

## 4. Data Flow B — History

```
modbus/poller.py
    │  after each successful decode + KPI computation
    │
    ├─► InfluxDB write  (influxdb-client WriteApi, non-blocking)
    │       bucket  : INFLUXDB_BUCKET  (from .env)
    │       measurements : inverter | grid | weather | kpi
    │       precision    : seconds
    │
    │   [user opens history chart on the frontend]
    │
    └─► GET /api/history/power?start=...&end=...&interval=...
                │
                ▼
            app/main.py  (FastAPI route handler)
                │  builds Flux query → influxdb-client QueryApi
                ▼
            InfluxDB 2.7
                │  returns time-bucketed  kpi.P_total / kpi.E_total
                ▼
            JSON response  →  Frontend Recharts chart component
```

Supported query parameters for `/api/history/power`:

| Param | Example | Meaning |
|---|---|---|
| `start` | `-24h` or ISO8601 | Query range start |
| `end` | `now()` or ISO8601 | Query range end |
| `interval` | `1h`, `1d` | Aggregation window (mean) |

---

## 5. Startup Sequence

Services must become available in this order. `docker-compose.yml` encodes this via `depends_on` + `healthcheck`.

```
Step 1 — InfluxDB ready
    Container  : influxdb
    Healthcheck: curl -f http://localhost:8086/ping
    Must pass before the backend container starts.

Step 2 — Backend starts
    Container  : backend
    depends_on : influxdb  (condition: service_healthy)
    Startup sequence inside container:
      1. config.py   — load .env + device_config.yaml
      2. main.py     — initialise InfluxDB WriteApi + QueryApi
      3. main.py     — launch asyncio polling tasks (one per device)
      4. uvicorn     — bind FastAPI + Socket.IO on 0.0.0.0:8000

Step 3 — Frontend starts
    Container  : frontend
    depends_on : backend  (condition: service_started)
    Vite dev-server (dev mode) or nginx (prod image) on port 3000/80.
    Browser connects Socket.IO to VITE_BACKEND_URL on page load.
```

If InfluxDB is temporarily unavailable after startup, `poller.py` must catch `WriteApiException` and retry with exponential back-off — it must **not** crash the polling loop or block the Socket.IO emission.

---

## 6. Error Handling per Device State

### State definitions

| State | Trigger | Timer basis |
|---|---|---|
| `Running` | Last successful poll within `1 × poll_interval` | per-device `polling_interval_ms` in `device_config.yaml` |
| `Stale` | `now − last_successful_poll_at > 2 × poll_interval` | same |
| `Offline` | `now − last_successful_poll_at > 5 × poll_interval` | same |

Concrete thresholds: INV1–INV4 / SDM630 → stale at 4 s, offline at 10 s. PVmet75 → stale at 10 s, offline at 25 s.

### Data returned per state

**Running**
- All tag values reflect the latest decoded measurement.
- `status` = `"Running"` (or `"Standby"` / `"Fault"` for inverters based on `PVConn` + `Evt1` + `Pac`).
- `last_update_at` = timestamp of the most recent successful poll.

**Stale** (2× interval elapsed, 5× not yet)
- Tag values = last known values preserved in `device_status.py`.
- `status` = `"Stale"`.
- Alarm `DEVICE_STALE` raised at severity `Warning`.
- `last_update_at` = timestamp of last successful poll (not current time).
- Frontend shows values in muted colour to signal potential staleness.

**Offline** (5× interval elapsed)
- **All** tag values for the affected device = `null` in the Socket.IO payload. Old values are never presented as current.
- `status` = `"Offline"`.
- Alarm `DEVICE_OFFLINE` raised at severity `Fault`.
- `last_update_at` = timestamp of last successful poll (displayed so the operator knows when contact was lost).
- Frontend shows `--` for every value of that device.

Example offline payload fragment:

```json
{
  "inverters": {
    "INV3": {
      "Status": "Offline",
      "Pac": null,
      "Uac": null,
      "Iac": null,
      "Udc": null,
      "Idc": null,
      "Freq": null,
      "Energy": null,
      "Alarm": null,
      "last_update_at": "2026-04-27T10:21:35+07:00"
    }
  }
}
```

**System_Status escalation rule:**

```
all devices Offline                  → System_Status = "Offline"
any Fault-severity alarm             → System_Status = "Fault"
any Warning-severity alarm / Stale  → System_Status = "Warning"
all devices Running, no alarms       → System_Status = "Normal"
```

Allowed values: `"Normal"` | `"Warning"` | `"Fault"` | `"Offline"` — no other strings.

---

## 7. InfluxDB Schema

InfluxDB 2.x data model: **measurement** + **tag set** (indexed) + **field set** (values) + **timestamp**.

### measurement: `inverter`

One point per device per poll cycle.

| Kind | Key | Type | Unit / Notes |
|---|---|---|---|
| tag | `device_id` | string | `"INV1"` \| `"INV2"` \| `"INV3"` \| `"INV4"` |
| field | `Pac` | float | kW |
| field | `Uac` | float | V |
| field | `Iac` | float | A |
| field | `Udc` | float | V |
| field | `Idc` | float | A |
| field | `Freq` | float | Hz |
| field | `Energy` | float | kWh (lifetime acc32) |
| field | `Status` | string | `"Running"` \| `"Standby"` \| `"Fault"` \| `"Offline"` |

### measurement: `grid`

One point per SDM630 poll cycle. No tags (single meter).

| Kind | Key | Type | Unit |
|---|---|---|---|
| field | `U_L1` | float | V |
| field | `U_L2` | float | V |
| field | `U_L3` | float | V |
| field | `I_L1` | float | A |
| field | `I_L2` | float | A |
| field | `I_L3` | float | A |
| field | `P_L1` | float | kW |
| field | `P_L2` | float | kW |
| field | `P_L3` | float | kW |
| field | `P_Total` | float | kW |
| field | `Freq` | float | Hz |
| field | `PF` | float | dimensionless |
| field | `E_Total` | float | kWh |

### measurement: `weather`

One point per PVmet75 poll cycle. No tags (single station).

| Kind | Key | Type | Unit / Notes |
|---|---|---|---|
| field | `Irradiance` | float | W/m² — computed alias per `irradiance_source` (`poa` or `ghi`) |
| field | `Ambient_Temp` | float | °C |
| field | `Module_Temp` | float | °C |

### measurement: `kpi`

One point per full computation cycle (after all device snapshots are merged). No tags.

| Kind | Key | Type | Unit / Notes |
|---|---|---|---|
| field | `P_total` | float | kW — `SDM_P_Total + INV4_Pac` |
| field | `E_total` | float | kWh — `SDM_E_Total + INV4_Energy` |
| field | `System_Status` | string | `"Normal"` \| `"Warning"` \| `"Fault"` \| `"Offline"` |

> `null` values (device offline) are **not written** for that cycle — omitting the field preserves the last written value for gap-fill queries. The frontend determines whether to show `--` from the Socket.IO `status` field, not from InfluxDB records.
> `irradiance_source` is read from device_config.yaml (value: "poa" or "ghi").
> Field `Irradiance` in measurement `weather` is always the alias of the selected source.
> Do NOT write both GHI and POA fields to InfluxDB — only write field `Irradiance`.
---

## 8. Docker Services Summary

```
Service     Internal port   External port   Key volumes                   depends_on
─────────── ─────────────   ─────────────   ──────────────────────────    ─────────────────────────
influxdb    8086            8086            influxdb_data, influxdb_config  —
backend     8000            8000            device_config.yaml (ro mount)   influxdb (healthy)
frontend    80              3000            —                               backend (started)
```

Condensed `docker-compose.yml` structure:

```yaml
services:

  influxdb:
    image: influxdb:2.7
    ports: ["8086:8086"]
    volumes:
      - influxdb_data:/var/lib/influxdb2
      - influxdb_config:/etc/influxdb2
    environment:
      DOCKER_INFLUXDB_INIT_MODE: setup
      DOCKER_INFLUXDB_INIT_USERNAME: ${INFLUXDB_ADMIN_USER}
      DOCKER_INFLUXDB_INIT_PASSWORD: ${INFLUXDB_ADMIN_PASSWORD}
      DOCKER_INFLUXDB_INIT_ORG: ${INFLUXDB_ORG}
      DOCKER_INFLUXDB_INIT_BUCKET: ${INFLUXDB_BUCKET}
      DOCKER_INFLUXDB_INIT_ADMIN_TOKEN: ${INFLUXDB_TOKEN}
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8086/ping"]
      interval: 10s
      timeout: 5s
      retries: 5

  backend:
    build: ./backend
    ports: ["8000:8000"]
    volumes:
      - ./backend/device_config.yaml:/app/device_config.yaml:ro
    env_file: .env
    depends_on:
      influxdb:
        condition: service_healthy

  frontend:
    build: ./frontend
    ports: ["3000:80"]
    env_file: .env
    depends_on:
      - backend

volumes:
  influxdb_data:
  influxdb_config:
```

---

## 9. Environment Variables (.env)

Copy `.env.example` to `.env` before running `docker compose up`. Never commit `.env` to git.

| Variable | Required | Description |
|---|---|---|
| `INFLUXDB_URL` | Yes | Base URL of the InfluxDB API. Inside Docker: `http://influxdb:8086`. From host machine: `http://localhost:8086`. |
| `INFLUXDB_TOKEN` | Yes | InfluxDB API token with read + write permission on `INFLUXDB_BUCKET`. Generated during InfluxDB first-run init. |
| `INFLUXDB_ORG` | Yes | InfluxDB organisation name, e.g. `solar-hmi`. Must match `DOCKER_INFLUXDB_INIT_ORG`. |
| `INFLUXDB_BUCKET` | Yes | InfluxDB bucket where all measurements are written, e.g. `pv_data`. |
| `INFLUXDB_ADMIN_USER` | Init only | Username for the initial InfluxDB admin account. Read only by the `influxdb` container on first start. |
| `INFLUXDB_ADMIN_PASSWORD` | Init only | Password for the initial InfluxDB admin account. Read only by the `influxdb` container on first start. |
| `VITE_BACKEND_URL` | Yes | WebSocket + HTTP base URL the browser uses to reach the backend, e.g. `http://localhost:8000`. Injected at Vite build time via `import.meta.env.VITE_BACKEND_URL`. |
| `BACKEND_HOST` | Optional | Host uvicorn binds to inside the container. Default `0.0.0.0`. |
| `BACKEND_PORT` | Optional | Port uvicorn listens on inside the container. Default `8000`. |
| `LOG_LEVEL` | Optional | Python logging level: `DEBUG` \| `INFO` \| `WARNING` \| `ERROR`. Default `INFO`. |
| `TZ` | Optional | Timezone for log timestamps, e.g. `Asia/Ho_Chi_Minh`. Applied to all containers. |

> Device IPs, Modbus ports, slave IDs, and poll intervals are **not** stored in `.env` — they belong in `backend/device_config.yaml` (versioned, non-secret configuration). Only tokens, passwords, and service URLs go in `.env`.

## 10. Logging Strategy

| Module | What to log | Level |
|---|---|---|
| `poller.py` | Poll success (device, duration_ms) | DEBUG |
| `poller.py` | Poll failure (device, error, retry count) | WARNING |
| `poller.py` | Device state change (Running→Stale→Offline) | INFO |
| `client.py` | TCP connect / disconnect | INFO |
| `main.py` | Socket.IO emit failure | WARNING |
| `main.py` | InfluxDB write failure + retry | WARNING |

Log format: JSON with fields: timestamp, level, module, device_id (if applicable), message.
Do not log raw register values at INFO level — only at DEBUG.
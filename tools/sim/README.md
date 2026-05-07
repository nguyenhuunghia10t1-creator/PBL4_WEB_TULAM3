# Solar PV HMI Simulation Harness

This folder is a runtime test harness only. It does not modify files under
`backend/` or `frontend/`.

## What It Tests

The full runtime path:

```text
fake Modbus TCP devices
  -> backend poller/decoder
  -> backend hmi:realtime Socket.IO payload
  -> backend InfluxDB write
  -> GET /api/history/power
  -> frontend realtime panels and history chart
```

## Docker-Only Flow

Use this when Windows `python` points to the Microsoft Store alias.

```powershell
docker compose -f docker-compose.yml -f tools\sim\docker-compose.sim.yml up --build
```

The compose override starts `modbus-sim`, generates
`tools/sim/runtime/device_config.sim.yaml`, waits until that file exists, then
starts the backend with `DEVICE_CONFIG_PATH=/app/sim/device_config.sim.yaml`.
For simulation only, the backend image is built with `pymodbus==3.7.3` because
the current backend client code calls the pymodbus `slave=` keyword.

Then open:

```text
http://localhost:3000
http://localhost:8000/api/history/power?start=-24h&end=now()&interval=1h
```

After a few backend emit cycles, `/api/history/power` should return non-empty
`points`, and the frontend history modal should show the range and chart-type
controls.

## Host-Python Docker Flow

Run these from the repo root.

Terminal 1:

```powershell
$PY="C:\Users\nguye\AppData\Local\Python\bin\python.exe"
& $PY -m pip install pymodbus pyyaml
& $PY tools\sim\modbus_simulator.py --mode docker
```

Leave that terminal running.

Terminal 2:

```powershell
docker compose -f docker-compose.yml -f tools\sim\docker-compose.host-sim.yml up --build
```

Then open:

```text
http://localhost:3000
http://localhost:8000/api/history/power?start=-24h&end=now()&interval=1h
```

## Local Backend Flow

Terminal 1:

```powershell
$PY="C:\Users\nguye\AppData\Local\Python\bin\python.exe"
& $PY -m pip install pymodbus pyyaml
& $PY tools\sim\modbus_simulator.py --mode local
```

Terminal 2:

```powershell
$env:DEVICE_CONFIG_PATH="tools\sim\runtime\device_config.sim.yaml"
$env:INFLUXDB_URL="http://localhost:8086"
$env:INFLUXDB_TOKEN="your-influxdb-api-token-here"
$env:INFLUXDB_ORG="solar-hmi"
$env:INFLUXDB_BUCKET="pv_data"
$env:CORS_ALLOWED_ORIGINS="http://localhost:3000,http://localhost:5173"
uvicorn app.main:socket_app --app-dir backend --host 0.0.0.0 --port 8000
```

Start the frontend as usual. The simulator updates values once per second.

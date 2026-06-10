# Session Notes - Solar PV HMI

Muc tieu cua file nay: ghi nho trang thai du an va cac thay doi da verify. Day la context nhanh, khong phai bang chung doc lap; khi can ket luan ky thuat phai doi chieu source, docs contract, va tests hien tai.

## Trang thai hien tai

- Stage 1 Scaffold: DONE.
- Stage 2 Backend Modbus core: DONE.
- Stage 3 Backend API/realtime/history: DONE.
- Stage 4 Frontend HMI: DONE.
- Stage 5 Test full stack/simulator: chua hoan tat end-to-end chinh thuc.
- Stage 6 Commissioning real lab: chua hoan tat; can verify tren thiet bi that.

Current app state:

- Backend FastAPI + python-socketio poll Modbus, build realtime payload, write/query InfluxDB.
- Frontend React/Vite/TypeScript dashboard da wire data that qua Socket.IO `hmi:realtime` va REST `/api/history/power`.
- HMI khong dung mock/default fake data, khong co `Math.random()` path, va khong tu tinh lai KPI tren frontend.
- Styling hien theo huong SCADA Pro dark industrial/control-room trong `frontend/src/hmi.css`.

## Source/doc routing

- Doc `CLAUDE.md` truoc de lay hard contracts ngan gon.
- Doc source lien quan truc tiep den task.
- Doc `docs/device_register_map_v1_5.md` cho register/tag/KPI/alarm/payload.
- Doc `docs/system_architecture.md` cho runtime/data flow.
- Doc `docs/thiet_ke_hmi_solar_pv.md` cho HMI behavior/visual direction.
- Doc `RUN_PROGRAM_GUIDE.md` khi task lien quan run app, simulator, real lab, Docker, cleanup.
- Audit cu chi dung de truy vet lich su; khong coi la source of truth neu chua verify lai bang code.

## Hard contracts can giu

- Socket.IO event: `hmi:realtime`.
- History endpoint: `GET /api/history/power`.
- Realtime payload root keys: `timestamp`, `kpi`, `inverters`, `sdm630`, `pvmet75`, `alarms`.
- KPI backend truth:
  - `P_total = SDM_P_Total + INV4_Pac`
  - `E_total = SDM_E_Total + INV4_Energy`
- Frontend khong cong lai `INV1_Pac`, `INV2_Pac`, `INV3_Pac` vao `P_total`.
- Status enums:
  - `INVx_Status`: `Running`, `Standby`, `Fault`, `Offline`
  - `PVmet_Status`: `Normal`, `Stale`, `Offline`
  - `System_Status`: `Normal`, `Warning`, `Fault`, `Offline`
  - Internal Modbus `comm_status`: `Running`, `Stale`, `Offline`
- Stale/offline:
  - stale sau `2 * polling_interval`
  - offline sau `5 * polling_interval`
  - stale giu last value va tao `DEVICE_STALE`
  - offline null expected tags va tao `DEVICE_OFFLINE`
- Alarm MVP hien co: `DEVICE_STALE`, `DEVICE_OFFLINE`, `INVERTER_EVENT`.
- PVmet payload/Influx chi expose alias `pvmet75.Irradiance`.
- `DEVICE_CONFIG_PATH` chi set khi chay simulator hoac override co chu dich.

## Backend decisions da chot

- Poller chi update `DeviceStatusStore`; khong emit Socket.IO va khong ghi Influx truc tiep.
- `main.py` lifespan khoi tao settings, runtime config, Modbus pool, poller, Influx client, realtime task; shutdown theo thu tu stop realtime -> poller -> Influx close.
- `Settings()` va `InfluxDBClient(...)` khong instantiate o import time.
- Modbus client la pool keyed by `(ip, port)` de support gateway nhieu slave cung IP.
- Poller doc data register va scale-factor register trong cung TCP block, khong vuot 125 registers cho FC03/FC04.
- Optional register duoc preserve tu YAML; optional block fail chi degrade tag optional thanh `None`, khong mark failed ca device.
- Decoder SunSpec scale-factor sentinel `0x8000` tra `None` cho ca `decode_sunspec_scaled_value()` va `decode_acc32_scaled()`.
- `compute_inverter_status()` hien xem `INVx_PVConn == 0` la `Fault`; can verify real lab neu inverter dung enum khac.
- History API validate `start`, `end`, `interval` truoc khi noi suy vao Flux query.
- Influx writer skip `None` fields; exception khi write bi log warning va khong lam chet realtime loop.

## Frontend decisions da chot

- Dung plain CSS trong `frontend/src/hmi.css`; No Tailwind, no UI kit.
- `useRealtimeData()` la duong Socket.IO chinh cho `hmi:realtime`.
- `useHistoryPower()` la duong REST chinh cho `/api/history/power`.
- `Dashboard.tsx` la main HMI view.
- Null/missing telemetry render thanh `--`.
- `AlarmList` dung `alarm.device_id`, khong dung `alarm.device`.
- History chart chi dung endpoint power history hien co; khong invent per-inverter history endpoint.
- Long alarm/detail/history content dung internal scrolling; main desktop dashboard huong toi 100dvh, khong scroll vo ly.

## Verified milestones

- Stage 2 backend Modbus bugfix round: backend tests 82/82 PASS.
- Stage 3 backend API/realtime/history: backend tests 164/164 PASS.
- Pre-Stage-4 browser/runtime fixes: backend tests 188/188 PASS sau cac batch CORS, optional registers, PVConn, dependency/readiness.
- Stage 4 frontend initial HMI: `npm run lint` PASS, `npm run build` PASS; chunk-size warning tu Recharts duoc chap nhan.
- Stage 4 SCADA Pro one-screen refinement: frontend lint/build PASS; backend contract files khong doi.
- Pre-lab decoder hardening: `backend/tests/test_decoders.py` 30/30 PASS; `backend/tests` 190/190 PASS khi dung `--basetemp=backend\.pytest_tmp_run`.
- Process diagram dual-layer fix: `npm.cmd --prefix frontend run build` PASS; warning chunk-size van la warning-only.
- SDM630 power sign convention: backend focused tests 78/78 PASS; frontend build PASS, warning chunk-size van la warning-only.
- AC OUT compact display: frontend lint/build PASS; warning chunk-size van la warning-only.

## Thay doi chinh theo moc thoi gian

### 2026-04-29 - Stage 2/3 foundation

- Hoan thanh backend Modbus modules: decoders, client pool, register map, device status store, poller.
- Hoan thanh backend API modules: config, realtime payload builder, Influx writer, history query, FastAPI lifespan/main.
- Tach KPI/status/alarm sang `realtime.py` pure logic thay vi tinh trong poller.
- Chot realtime cadence 1 Hz (`REALTIME_EMIT_INTERVAL_S = 1.0`).

### 2026-04-30 - Pre-Stage-4 fixes

- Them frontend lockfile va Docker build ARG `VITE_BACKEND_URL`.
- Compose dung fallback tu `.env.example` va optional `.env`.
- Them REST CORS middleware doc tu `CORS_ALLOWED_ORIGINS`.
- Sua PVConn status behavior.
- Sua optional Modbus register handling.
- Them dev requirements/test config de backend tests reproducible hon.

### 2026-05-02 - Stage 4 frontend HMI

- Hoan thanh React/Vite/TypeScript HMI dashboard va components chinh.
- Wire realtime/history data that; khong dung mock path.
- Them KPI strip, process diagram, inverter cards, SDM630, PVmet75, alarm list, history chart.
- Modal/detail/history UI dung existing backend contracts.

### 2026-05-07 - Frontend refinement va pre-lab hardening

- Rebuild desktop layout density cho one-screen SCADA HMI 1366x768-class.
- Shorten UI labels/subtitles de tranh overflow.
- Sua `decode_acc32_scaled()` de handle SunSpec SF sentinel `0x8000`.
- Process diagram them dual-layer flow lines: base topology luon hien, active flow layer moi doi theo state.

### 2026-05-09 - Agent docs compaction

- `CLAUDE.md` da duoc rut gon thanh router + hard contracts de giam token nhung van giu contract chinh.
- `docs/session-notes.md` duoc rut gon thanh current status + verified milestones + decision log ngan gon.

### 2026-06-10 - SDM630 power sign convention

- Changed `backend/device_config.yaml`: chi 4 tag cong suat SDM630 (`SDM_P_L1`, `SDM_P_L2`, `SDM_P_L3`, `SDM_P_Total`) doi `display_scale` tu `0.001` sang `-0.001`.
- Behavior moi: SDM630 raw power am khi PV export se hien thi duong tren HMI; `P_total` van giu cong thuc backend `SDM_P_Total + INV4_Pac`. Khong dao dau voltage/current/frequency/PF/energy hay inverter power.
- Updated `tools/sim/modbus_simulator.py` de simulator phat raw SDM630 power am khi PV dang phat; sau scale moi HMI demo van hien thi duong.
- Updated `docs/device_register_map_v1_5.md`, `backend/tests/test_register_map.py`, va `backend/tests/test_poller.py` de ghi nhan/verify quy uoc dau moi.
- Verify:
  - `py -3 -m pytest backend/tests/test_register_map.py backend/tests/test_poller.py backend/tests/test_realtime.py -p no:cacheprovider --basetemp=backend\.pytest_tmp_sdm_sign` -> 78/78 PASS.
  - `npm.cmd --prefix frontend run build` -> PASS; Vite chunk-size warning only.
- Residual risk: can xac nhan lai tren thiet bi that. Neu sau nay SDM630/CT dau day doi chieu va meter tra power phat la duong san, can revert scale ve `0.001` hoac bien thanh option config.

### 2026-06-10 - AC OUT compact display

- Changed `frontend/src/components/ProcessDiagram.tsx`: AC OUT card trong process diagram chi hien `V`, `P`, `F`; dong `I`/`Iac` khong con hien tren card nho.
- Backend/data contract khong doi: `HmiInverter.Iac` van giu trong payload va inverter detail modal van con hien `Iac` khi can xem chi tiet.
- Verify:
  - `npm.cmd --prefix frontend run lint` -> PASS.
  - `npm.cmd --prefix frontend run build` -> PASS; Vite chunk-size warning only.
- Residual risk: chua chup lai browser screenshot sau thay doi; can nhin UI thuc te neu muon can chinh them khoang trong cua card AC OUT.

## Run/verify notes

- Simulator/local/dev/lab chi tiet doc `RUN_PROGRAM_GUIDE.md`.
- Real lab: khong chay simulator va khong tro `DEVICE_CONFIG_PATH` den runtime sim config.
- Neu PowerShell dang set sim config, clear bang:

```powershell
Remove-Item Env:DEVICE_CONFIG_PATH -ErrorAction SilentlyContinue
```

- Backend focused check:

```powershell
py -3 -m pytest backend\tests -p no:cacheprovider --basetemp=backend\.pytest_tmp_run
```

- Frontend focused checks:

```powershell
npm.cmd --prefix frontend run lint
npm.cmd --prefix frontend run build
```

Known verification note: tren may Windows nay, pytest co the fail voi OS temp ACL neu khong dung `--basetemp`; Vite co the gap sandbox `spawn EPERM`, nhung build pass khi rerun ngoai sandbox/voi quyen phu hop.

## Rui ro con lai

- Chua co full-stack simulator/lab acceptance test duoc ghi nhan la hoan tat.
- Influx write van await trong realtime loop; slow Influx co the lam tre cadence.
- Alarm threshold day du cho AC voltage/frequency/module temperature/low-power chua implement het.
- `sdm_energy_mode`/`energy_mode` la commissioning risk; KPI hien dung `SDM_E_Total + INV4_Energy`.
- SDM byte/word order va PVConn enum can verify voi thiet bi that.
- History API validate syntax nhung chua co production-grade query bound/rate-limit.

## Nguyen tac update file nay

- Chi update sau khi work da hoan tat va co verify.
- Ghi ngan: changed files, behavior chinh, lenh verify, residual risk.
- Khong bien file nay thanh audit dai; neu can chi tiet, tao/giu tai lieu rieng va link den do.

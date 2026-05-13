# CLAUDE.md - Solar PV HMI Agent Router

## Vai tro

Ban la coding agent cho repo Solar PV HMI tai:

`D:\tailieuhoctapki2\PBL4_WEB_TULAM3`

File nay la router ngan gon de giu cac contract quan trong. Khi can chi tiet, doc source va docs duoc tro ben duoi thay vi suy doan tu audit cu.

## Doc truoc khi sua

1. Source lien quan truc tiep den task.
2. `docs/session-notes.md` cho quyet dinh gan day va ket qua verify.
3. `docs/device_register_map_v1_5.md` cho register/tag/KPI/alarm/payload.
4. `docs/system_architecture.md` cho data flow, lifecycle, runtime.
5. `docs/thiet_ke_hmi_solar_pv.md` cho UI/HMI behavior.
6. `RUN_PROGRAM_GUIDE.md` khi task lien quan run app, simulator, real lab, Docker, cleanup.

Audit cu chi dung de truy vet lich su, khong coi la source of truth neu chua verify lai bang code:

- `docs/master_pre_stage4_fix_list.md`
- `docs/pre_stage4_backend_api_audit.md`
- `docs/audit_pre_stage4_backend.md`

## Snapshot hien tai

- Stage 1-4: DONE.
- Backend: Python 3.11, FastAPI, python-socketio, pymodbus 3.x, influxdb-client, pydantic-settings.
- Frontend: React 19, Vite 8, TypeScript 6, socket.io-client, Recharts.
- Styling: plain CSS tai `frontend/src/hmi.css`; No Tailwind, no UI kit.
- Database: InfluxDB 2.7.
- Dashboard dung data that qua Socket.IO `hmi:realtime` va REST `/api/history/power`.
- Khong dung mock/default fake data/`Math.random()` trong HMI.
- Frontend khong tu tinh lai KPI; backend la source of truth.

## Hard contracts

- Backend Modbus polling phai la Python.
- Socket.IO event name: `hmi:realtime`.
- Realtime emit cadence: `REALTIME_EMIT_INTERVAL_S = 1.0`.
- REST history endpoint: `GET /api/history/power`.
- Health endpoint: `GET /api/health` -> `{"status": "ok"}`.
- Payload root keys: `timestamp`, `kpi`, `inverters`, `sdm630`, `pvmet75`, `alarms`.
- Frontend type contract: `frontend/src/types/hmi.ts`.
- Khi doi backend payload, phai cap nhat frontend types/hooks/components/tests lien quan cung luc.
- Khong invent API, schema, tag, key name, hoac data source moi neu task khong yeu cau.

## KPI/status contracts

- `P_total = SDM_P_Total + INV4_Pac`
- `E_total = SDM_E_Total + INV4_Energy`
- Khong cong `INV1_Pac`, `INV2_Pac`, `INV3_Pac` vao `P_total`.
- `INVx_Status`: `Running`, `Standby`, `Fault`, `Offline`.
- `PVmet_Status`: `Normal`, `Stale`, `Offline`.
- `System_Status`: `Normal`, `Warning`, `Fault`, `Offline`.
- Modbus internal `comm_status`: `Running`, `Stale`, `Offline`; khong tron voi UI/system status.

## Stale/offline/alarm

- `stale`: `now - last_successful_poll_at > 2 * polling_interval`.
- `offline`: `now - last_successful_poll_at > 5 * polling_interval`.
- Khi stale: giu last value va surface `DEVICE_STALE`.
- Khi offline: null tat ca expected tags cua device do va surface `DEVICE_OFFLINE`.
- Alarm MVP hien co: `DEVICE_STALE`, `DEVICE_OFFLINE`, `INVERTER_EVENT`.
- Alarm threshold day du cho AC voltage/frequency/module temperature/low-power chua implement het; verify source truoc khi noi da day du.

## Modbus/register rules

- IP/port/slave_id/poll interval/register map doc tu `backend/device_config.yaml`.
- Optional register failure chi degrade optional tag thanh `None`; khong mark failed ca device.
- Poller phai doc data register va scale-factor register trong cung TCP block; FC03/FC04 block count khong vuot 125 registers.
- SunSpec scale factor sentinel `0x8000` phai decode thanh `None`.
- `signed_value=True` chi dung cho `INVx_Pac`/W register.
- PVmet alias: payload/Influx chi expose `pvmet75.Irradiance`; source la POA mac dinh hoac GHI theo `irradiance_source`.
- `INVx_PVConn == 0` hien duoc xem la `Fault`; can verify lab neu inverter that khac behavior.

## Config/run rules

- Secrets doc tu `.env` hoac env var; `.env` khong commit.
- `INFLUXDB_TOKEN` placeholder chi dung local/dev.
- `DEVICE_CONFIG_PATH` chi set khi chay simulator hoac override co chu dich.
- Real lab: khong chay simulator, khong tro `DEVICE_CONFIG_PATH` den runtime sim config.
- Simulator/Docker/lab steps chi tiet nam trong `RUN_PROGRAM_GUIDE.md`.
- CORS REST doc tu `CORS_ALLOWED_ORIGINS`, default `http://localhost:3000`; Socket.IO hien `cors_allowed_origins="*"`.
- Tranh chay Docker frontend port 3000 cung luc voi Vite dev server port 3000.

## Frontend rules

- Dung `useRealtimeData()` cho `hmi:realtime`.
- Dung `useHistoryPower()` cho `/api/history/power`.
- Render null/missing telemetry thanh `--`.
- Offline/stale/fault UI dua tren backend `Status` fields va `payload.alarms`.
- Giu visual direction SCADA Pro dark industrial/control-room trong `frontend/src/hmi.css`.
- Khong them Tailwind/UI kit/mock data neu khong co yeu cau ro.
- Long alarm/detail/history content dung internal scrolling de dashboard desktop khong scroll vo ly.

## Verify theo pham vi

- Doc-only: read back file, `git diff --name-only`; khong can backend/frontend tests.
- Backend: `py -3 -m pytest backend\tests -p no:cacheprovider`.
- Backend Windows temp ACL issue: them `--basetemp=backend\.pytest_tmp_run`.
- Frontend: `npm.cmd --prefix frontend run lint` va/hoac `npm.cmd --prefix frontend run build`.
- Vite/Recharts chunk warning > 500 kB co the chap nhan neu build pass.

## Workflow rules

1. Doc source lien quan va `docs/session-notes.md` truoc khi ket luan.
2. Sua minimal diff theo pattern hien co.
3. Khong overwrite dirty changes cua user.
4. Khong sua `.claude/settings.local.json` tru khi user yeu cau.
5. Khong dung audit cu lam bang chung hien tai neu source da khac.
6. Cap nhat `docs/session-notes.md` chi sau khi work da xong va verify.
7. Neu task la chay app, doc `RUN_PROGRAM_GUIDE.md` truoc.
8. Neu task la frontend/HMI, giu `hmi:realtime`, `/api/history/power`, no mock data, no frontend KPI recomputation.


# Session Notes — Solar PV HMI

## Trạng thái hiện tại
Giai đoạn 1 (Scaffold) đã HOÀN THÀNH.
Giai đoạn 2 (Backend Modbus core) đã HOÀN THÀNH — 82/82 tests xanh (bao gồm Stage 2 bugfix round).
Giai đoạn 3 (Backend API) đã HOÀN THÀNH — 164/164 tests xanh (82 Stage 2 + 82 Stage 3).

## Files đã tạo
- backend/app/modbus/decoders.py: DONE (Step 2.1, tests xanh: 26/26)
- backend/app/modbus/client.py: DONE (Step 2.2, tests xanh: 7/7)
- backend/app/modbus/register_map.py: DONE (Step 2.3, tests xanh: 17/17)
- backend/app/modbus/device_status.py: DONE (Step 2.4, tests xanh: 11/11)
- backend/app/modbus/poller.py: DONE (Step 2.5, tests xanh: 11/11)
- backend/app/config.py: DONE (Step 3.1, tests xanh: 9/9)
- backend/app/main.py: DONE (Step 3.5, tests xanh: 4/4 import smoke)
- backend/app/realtime.py: DONE (Step 3.2, tests xanh: 30/30)
- backend/app/influx_writer.py: DONE (Step 3.3, tests xanh: 10/10)
- backend/app/history.py: DONE (Step 3.4, tests xanh: 29/29)
- backend/device_config.yaml: DONE (đầy đủ IP, port, slave_id)
- backend/requirements.txt: DONE
- backend/Dockerfile: DONE
- frontend/: DONE (Vite + React + TS scaffold)
- frontend/src/types/hmi.ts: DONE (HmiRealtimePayload + all sub-types per §11.3)
- frontend/src/hooks/useRealtimeData.ts: DONE (typed, isConnected, VITE_BACKEND_URL)
- frontend/src/hooks/useHistoryPower.ts: DONE
- frontend/src/pages/Dashboard.tsx: DONE
- frontend/src/components/KpiStrip.tsx: DONE
- frontend/src/components/ProcessDiagram.tsx: DONE
- frontend/src/components/InverterCard.tsx: DONE
- frontend/src/components/Sdm630Panel.tsx: DONE
- frontend/src/components/Pvmet75Panel.tsx: DONE
- frontend/src/components/AlarmList.tsx: DONE
- frontend/src/components/HistoryChart.tsx: DONE
- frontend/src/hmi.css: DONE (dark theme, status colors, responsive)
- docker-compose.yml: DONE

## Roadmap — làm đúng thứ tự này

### Giai đoạn 2 — Backend Modbus core — DONE
Step 2.1: decoders.py — 5 pure functions + 2 PVmet helpers — DONE
Step 2.2: client.py — pymodbus AsyncModbusTcpClient pool — DONE
Step 2.3: register_map.py — load register groups từ device_config.yaml — DONE
Step 2.4: device_status.py — in-memory state, stale/offline detection — DONE
Step 2.5: poller.py — async polling loop, 1 task per device — DONE

## Decisions made
- Step 2.1: thêm 2 hàm helper cho PVmet75 (`decode_pvmet_int16_sf_minus1`,
  `decode_pvmet_uint16_sf0`) bên cạnh 5 hàm bắt buộc; SunSpec NOT_IMPLEMENTED
  sentinel `0x8000` được xử lý trong `decode_sunspec_scaled_value` (trả về
  `None`) để cho caller phân biệt giá trị thật và sentinel.
- Test runner: `py -3 -m pytest` (Python 3.14, pytest 9.0.3, pymodbus 3.7.3 đã
  cài sẵn). Thêm `backend/conftest.py` để tự thêm `backend/` vào `sys.path`
  cho import tuyệt đối `from app.modbus...` khi chạy pytest từ thư mục backend.
- Step 2.2: client là một **pool keyed by `(ip, port)`** thay cho
  `ModbusDeviceClient` per-device trong stub gốc — phù hợp với SDM630/PVmet75
  qua RTU-over-TCP gateway (nhiều slave trên cùng 1 IP). Mỗi (ip, port) có 1
  `asyncio.Lock` riêng để serialize Modbus frame trên cùng socket. Phân biệt
  `ModbusReadError` (slave trả exception, không retry) vs `ModbusConnectionError`
  (TCP/timeout, retry tối đa 3 lần với exponential backoff 0.1/0.2/0.4 s).
- Step 2.3: loader chuẩn hoá `data_type` thành nội bộ `uint16_sf | int16_sf |
  acc32_sf` khi entry yaml có `scale_address`. PVmet75 dùng `scale_factor`
  literal (không phải register), giữ nguyên qua trường mới `scale_factor` trên
  `RegisterDefinition`. Tag template `{device}_X` được substitute tại load time
  vì `RegisterGroup` đã bound vào `device_id`. Các trường yaml ngoài 6 trường
  bắt buộc của device đi vào `DeviceConfig.extras` (giữ `protocol`,
  `function_code`, `irradiance_source`, `energy_mode`...).
- Đã thêm `pyyaml` vào môi trường thử nghiệm (đã có sẵn trong
  `backend/requirements.txt`).
- Step 2.4: per-device `status` dùng bộ giá trị "Running" | "Stale" | "Offline"
  theo `docs/system_architecture.md` §6 (KHÔNG dùng "Normal" | "Warning" |
  "Fault" | "Offline" — bộ đó chỉ áp dụng cho `System_Status`, sẽ tính ở
  poller). `get_state()` chấp nhận tham số `now` để test có thể bơm thời
  gian xác định mà không cần mock `datetime`. Trả về defensive copy của
  `DeviceState` để caller không vô tình mutate state nội bộ.
- Step 2.5: poller bin-pack các register thành block đọc TCP tối thiểu, ràng
  buộc data register và scale-factor register luôn ở **cùng một block** bằng
  thuật toán "spanning interval" (mỗi register tạo 1 interval bao gồm cả
  data lẫn SF; merge các interval cách nhau ≤ 8 thanh ghi và ≤ 125 regs/block
  theo giới hạn FC03/04). Poller chỉ gọi update/mark_failed trên store —
  KHÔNG emit Socket.IO, KHÔNG ghi InfluxDB (đã giữ cho Stage 3). Graceful
  shutdown qua `asyncio.Event` + `asyncio.wait_for` để task ngủ giữa cycle
  vẫn thoát ngay khi `stop()` được gọi.
- Stage 2 bugfix round (2026-04-29) — DONE (82/82 tests xanh):
  - `DeviceState.status` đổi tên thành `comm_status` để phân biệt rõ với
    `INVx_Status` / `System_Status` (Stage 3 computed fields). `comm_status`
    chỉ phản ánh trạng thái giao tiếp Modbus nội bộ ("Running"/"Stale"/"Offline").
  - `register()` nhận tham số `expected_tags`; tags được khởi tạo `{tag: None}`
    ngay tại registration nên caller luôn biết tập tags của device dù chưa poll.
  - `mark_failed()` không còn đổi `last_update_at` (field đó chỉ set khi poll
    thành công). `last_failure_at` ghi riêng thời điểm fail.
  - `_poll_once()` validate `len(regs) == block.count`; nếu lệch → `mark_failed()`.
  - `_poll_once()` theo dõi decode exceptions riêng; nếu TẤT CẢ tags fail bằng
    exception → `mark_failed()` thay vì `update()` (tránh advance
    `last_successful_poll_at` với data rỗng). `None` từ sentinel 0x8000 KHÔNG
    tính là exception — đó là giá trị hợp lệ từ device.
  - `_read()` trong client.py: `ModbusConnectionError` từ `_ensure_connected()`
    (khi `connect()` trả False) đã được thêm vào clause catch retryable, nên
    lần kết nối đầu thất bại cũng được retry đúng số lần.
  - `decode_sunspec_scaled_value()` trả `None` khi `raw_sf == 0x8000` (SF
    register NOT_IMPLEMENTED), tránh tính `10^-32768`.
  - `ModbusDefaults` dataclass + `load_modbus_defaults()` đọc section
    `modbus_defaults` từ YAML (timeout_ms, retries). Stage 3 sẽ dùng để
    khởi tạo `ModbusClientPool` thay vì hardcode.
  - Comment `# {device} is substituted at load time` thêm tại điểm substitution
    trong `register_map.py`.
  - `DeviceState` thêm field `expected_tags: tuple[str, ...]` (lưu tại
    registration time). `_refresh_status_locked` khi offline dùng `expected_tags`
    làm nguồn sự thật để null, không dùng `state.tags.keys()` — tránh bỏ sót
    tag khi `update()` được gọi với tập tag ít hơn expected.
- Stage 2 KPI computation (P_total, E_total, System_Status, Active_Alarm) —
  **chưa tính** trong poller, sẽ chuyển sang module riêng ở Stage 3 vì cần
  cross-device read (cần status snapshot tổng). Method `_compute_kpi` trong
  stub gốc đã loại bỏ, sẽ tạo lại ở Stage 3 dưới dạng pure function nhận
  `dict[device_id, DeviceState]`.

## Decisions made — Stage 3 (2026-04-29)
- **Cấu trúc module**: Tách thành 3 file thuần logic (`realtime.py`,
  `influx_writer.py`, `history.py`) thay vì gom hết vào `main.py`. Giải quyết
  mâu thuẫn giữa `system_architecture.md` §3 (vẽ poller ghi InfluxDB trực tiếp)
  và Stage 2 bugfix decisions (poller chỉ update store, không emit/ghi).
  → Theo session-notes (mới hơn, rõ ràng hơn): poller giữ nguyên; vòng
  realtime trong `main.py` đọc snapshot store rồi gọi
  `build_payload()` + `write_snapshot()`.
- **Realtime cadence**: 1 Hz (`REALTIME_EMIT_INTERVAL_S = 1.0` trong
  `main.py`). Nhanh hơn poll chậm nhất (5 s PVmet75), chậm hơn poll nhanh
  nhất (2 s) → HMI cảm giác sống mà không lặp data. Cùng 1 vòng emit
  Socket.IO + ghi Influx; không tách 2 cadence cho đơn giản.
- **Sửa 4 sai lệch trong prompt Codex** so với docs:
  1. **`INVx_Status` enum** giữ đúng 4 giá trị `Running|Standby|Fault|Offline`
     theo `device_register_map_v1_5.md` §5.2 — KHÔNG bịa thêm
     `Stale`/`Warning`. Khi `comm_status == Stale`, status được tính từ
     dữ liệu cuối cùng (Pac > 0 → Running, Pac ≈ 0 → Standby). Trạng thái
     "stale" hiện ra qua DEVICE_STALE alarm → System_Status = Warning.
  2. **`PVmet_Status` enum**: dùng `Normal|Stale|Offline` theo ví dụ payload
     `pvmet75.Status: "Normal"` ở §11.3 — không phải `Running|Stale|Offline`.
  3. **`System_Status` cascade** đơn giản hoá thành 1 chuỗi:
     ```
     all comm_status == Offline                          → "Offline"
     any active alarm severity ∈ {Fault, Critical}       → "Fault"
     any active alarm severity == Warning                → "Warning"
     otherwise                                           → "Normal"
     ```
     (DEVICE_OFFLINE = Fault → tự kéo lên Fault qua cascade alarm thay vì
     check riêng "any device Offline → Fault".)
  4. **`last_update_at`** đặt trong từng device object
     (`inverters.INVx.last_update_at`, `sdm630.last_update_at`,
     `pvmet75.last_update_at`) đúng §11.3 — KHÔNG có ở root payload.
- **Alarm engine MVP** chỉ 3 code: `DEVICE_STALE` (Warning, mọi device stale),
  `DEVICE_OFFLINE` (Fault, mọi device offline), `INVERTER_EVENT` (Warning,
  inverter có `INVx_Alarm` ≠ 0 và đang online). Các alarm AC voltage / freq /
  module temp / low_power_high_irradiance trong §9.2 sẽ thêm sau khi có data
  thực tế (Stage 5/6).
- **Alarm shape**: `{"code": str, "severity": str, "message": str,
  "device_id": str | None}`. Sort theo severity desc (Critical > Fault >
  Warning), tie break bằng `code` asc — output deterministic cho test.
- **`Active_Alarm`** = alarms[0].message (top-of-list sau sort) hoặc `None`
  nếu list rỗng. Trả message string đúng §4.1 ("severity cao nhất hoặc mới
  nhất").
- **`compute_inverter_status` ngưỡng Standby**: `|Pac| < 0.01 kW = 10 W`.
  Pac đã được poller chia `display_scale = 0.001` nên đơn vị lưu trong
  `state.tags` là kW.
- **PVmet alias**: đọc `device.extras.get("irradiance_source", "poa")` —
  default `poa`. Emit duy nhất `pvmet75.Irradiance`. Code influx_writer
  cũng chỉ map `Irradiance` (không nhìn vào `Irradiance_GHI`/`POA` ngay cả
  khi caller cố nhét vào payload — defence in depth).
- **`config.py`**:
  - Không instantiate `Settings()` ở module level → `import app.main`
    không cần env vars (test smoke `test_main_import.py` verify điều này
    qua `get_settings.cache_info().currsize == 0` sau import).
  - `extra="ignore"` trong `SettingsConfigDict` để env không liên quan
    không làm crash (ví dụ user có nhiều env trong shell).
  - `resolve_device_config_path()` thử thứ tự: `$DEVICE_CONFIG_PATH` →
    `./device_config.yaml` → `./backend/device_config.yaml` →
    `/app/device_config.yaml`. Raise `FileNotFoundError` nếu hết.
- **`/api/history/power`**: regex-validate `start`/`end` (Flux duration |
  `now()` | RFC3339 UTC) và `interval` (`<int><s|m|h|d|w>`) trước khi nội
  suy vào Flux query → chống Flux injection. Validation fail → HTTP 400
  qua `HTTPException`. Lỗi runtime khác → 500 (log exception).
- **Influx points**:
  - Skip None fields (gọi `Point.field()` chỉ khi value not None) — ngăn
    ghi `field=null`. Giữ gap-fill query đúng theo §7.
  - `inverter` measurement có tag `device_id`, fields kèm `Status` string.
  - `weather` measurement chỉ ghi `Irradiance` (alias) — không ghi
    `Irradiance_GHI`/`POA` raw (test verify ngay cả khi payload có).
  - `kpi` measurement: P_total/E_total + System_Status string.
  - `WriteApi.write()` (sync) bọc `asyncio.to_thread()`.
  - Mọi exception trong write bị nuốt và log WARNING — KHÔNG propagate ra
    realtime loop.
- **Lifespan startup**: `get_settings()` → `load_runtime_config()` →
  tạo `ModbusClientPool(timeout_s=defaults.timeout_ms/1000.0,
  max_retries=defaults.retries)` → `DeviceStatusStore` →
  `DevicePoller` → `InfluxDBClient` + `write_api(SYNCHRONOUS)` +
  `query_api()` → `await poller.start()` → spawn realtime task. Stash
  trên `app.state` để route `/api/history/power` lấy `query_api`.
- **Lifespan shutdown** (đảo thứ tự): `stop_event.set()` → cancel realtime
  task → `await poller.stop()` → `influx.close()`. Mọi step bọc
  `try/except` để 1 lỗi không cản trở các step sau.
- **Dependencies thực tế cần cài** (đã có trong `requirements.txt` nhưng
  môi trường test ban đầu thiếu): `pydantic-settings`, `influxdb-client`,
  `fastapi`, `python-socketio`. Cài bằng
  `py -3 -m pip install pydantic-settings influxdb-client fastapi python-socketio`.

### Giai đoạn 3 — Backend API — DONE
Step 3.1: config.py — load .env + device_config.yaml (resolve_device_config_path + load_runtime_config) — DONE
Step 3.2: realtime.py — pure payload builder + status/alarm/KPI helpers — DONE
Step 3.3: influx_writer.py — InfluxDB Point builder + write_snapshot() — DONE
Step 3.4: history.py — query_power_history() cho REST endpoint — DONE
Step 3.5: main.py — FastAPI lifespan, Socket.IO emit, GET /api/history/power — DONE

### Giai đoạn 4 — Frontend — DONE (2026-05-02)
Step 4.1: types/hmi.ts — TypeScript interfaces khớp payload section 11.3 — DONE
Step 4.2: hooks/useRealtimeData.ts — Socket.IO + isConnected state, VITE_BACKEND_URL — DONE
Step 4.3: pages/Dashboard.tsx — 5-zone layout, wire trực tiếp useRealtimeData, loading/offline states — DONE
Step 4.4: components/InverterCard.tsx — status badge, Pac/Udc/Uac/Freq/Energy, alarm indicator — DONE
Step 4.5: components/Sdm630Panel.tsx — U/I/P per phase + P_Total/E_Total/Freq/PF — DONE
Step 4.6: components/Pvmet75Panel.tsx — Irradiance/Ambient_Temp/Module_Temp, Normal|Stale|Offline — DONE
Step 4.7: components/KpiStrip.tsx — P_total/E_total/System_Status/Active_Alarm, live/offline indicator — DONE
Step 4.8: components/ProcessDiagram.tsx — PV→INV1/2/3→SDM630, INV4 riêng, P_total từ kpi — DONE
Step 4.9: components/AlarmList.tsx — severity colors, device_id (không dùng device) — DONE
Step 4.10: hooks/useHistoryPower.ts — GET /api/history/power, parse {points:[...]} — DONE
Step 4.11: components/HistoryChart.tsx — Recharts LineChart, connectNulls=false cho gap-fill — DONE
Step 4.12: hmi.css — dark theme, status colors per thiet_ke_hmi_solar_pv.md, responsive — DONE
Build: npm run build — PASS (Vite 8, 627 kB bundle — Recharts expected)
Lint: npm run lint — PASS (0 errors)

### Giai đoạn 5 — Test
Step 5.1: tests/mock_modbus_server.py — mock device trả dữ liệu giả
Step 5.2: docker compose up — test full stack

### Giai đoạn 6 — Commissioning
Step 6.1: Kết nối thiết bị thật, chạy /check-tags /check-formula /check-decoder

## Pre-Stage-4 Fix — Batch 1: Build / Compose / Dependency Readiness (2026-04-30)

Fix-list items addressed (from docs/master_pre_stage4_fix_list.md §1 Must Fix):
- #1 Frontend Docker build broken — no lockfile
- #2 Compose requires `.env` but repo only has `.env.example`
- #3 `VITE_BACKEND_URL` not injected into Vite build in Docker
- #7 Test environment not reproducible from repo dependencies

Files changed:
- `frontend/package-lock.json` — generated via `npm install` (new file)
- `frontend/Dockerfile` — added `ARG VITE_BACKEND_URL` before `npm run build`
- `docker-compose.yml` — influxdb env uses `${VAR:-default}` fallbacks; backend/frontend use `env_file: [.env.example, {path:.env, required:false}]`; frontend build passes `VITE_BACKEND_URL` as ARG
- `backend/requirements-dev.txt` — new file: `-r requirements.txt` + `pytest>=7.4` + `pytest-asyncio>=0.23`
- `backend/pytest.ini` — new file: `asyncio_mode = auto`

Verification:
- `npm ci` in frontend — PASS (200 packages installed from lockfile)
- `npm run build` in frontend — PASS (Vite 8 build, 193 kB JS bundle)
- `py -3 -m pytest` from backend — PASS (164/164 tests green)
- `pip install -r requirements-dev.txt --dry-run` — PASS (pytest 9.0.3, pytest-asyncio 1.3.0 satisfied)
- `docker compose config` (no .env present) — PASS (renders full config with defaults from .env.example)

Remaining risks / follow-up:
- Docker image build (`docker compose build`) not verified — requires Docker daemon with network access for npm/pip downloads.
- INFLUXDB_TOKEN default (`your-influxdb-api-token-here`) must be overridden via `.env` before real InfluxDB use.
- Batch 2–5 items (CORS, PVConn, optional Modbus registers, Influx backoff) still open.

### Batch 3 - Backend runtime contract (2026-04-30)
Issues fixed (from docs/master_pre_stage4_fix_list.md §1 Must Fix):
- #5 `INVx_Status` ignored `PVConn` — `compute_inverter_status()` now checks `PVConn == 0` → Fault before the Alarm/Pac cascade; `PVConn is None` falls through to preserve existing behavior.
- #6 Optional Modbus register polled as mandatory — `RegisterDefinition.optional` field added; `build_plan()` groups by `(fc, optional)` to isolate optional registers into separate blocks; `_poll_once()` refactored to per-block try/except so optional-block failures degrade the tag to `None` without calling `mark_failed()`.
Files changed:
- `backend/app/realtime.py` — `_PVCONN_DISCONNECTED = 0` constant; PVConn check in `compute_inverter_status()`
- `backend/app/modbus/register_map.py` — `optional: bool = False` on `RegisterDefinition`; read in `_build_register()`
- `backend/app/modbus/poller.py` — `optional: bool = False` on `_ReadBlock`; `build_plan()` groups by `(fc, optional)`; `_poll_once()` per-block error isolation
- `backend/tests/test_realtime.py` — 8 new PVConn tests
- `backend/tests/test_register_map.py` — 3 new optional-field tests
- `backend/tests/test_poller.py` — 3 new optional-isolation tests
Verification:
- `py -3 -m pytest tests/test_realtime.py tests/test_register_map.py tests/test_poller.py -p no:cacheprovider` — 77/77 PASS
- `py -3 -m pytest tests -p no:cacheprovider` — 188/188 PASS (14 new, 174 existing)
Remaining risks:
- PVConn enum value 0=disconnected follows SunSpec convention; if a specific device uses a non-standard enum (e.g., 2=disconnected), behavior must be re-verified on real hardware.
- Optional block uses the same TCP pool as mandatory blocks; if the device drops the connection on the optional read, the next mandatory poll cycle will open a fresh connection (handled by existing retry logic).

### Batch 2 - Browser integration (2026-04-30)
Issue: REST `/api/history/power` had no FastAPI CORS middleware — browser `fetch()` from frontend origin was blocked.
Files changed:
- `backend/app/main.py` — added `CORSMiddleware` (allow_methods GET, allow_headers *); origins read from `CORS_ALLOWED_ORIGINS` env var (comma-separated, default `http://localhost:3000`) at module level to preserve lazy-Settings invariant
- `.env.example` — added `CORS_ALLOWED_ORIGINS=http://localhost:3000` with comment
- `backend/requirements-dev.txt` — added `httpx>=0.27` (required by `starlette.testclient`)
- `backend/tests/test_cors.py` — 10 new tests: HTTP behaviour (allowed/disallowed/preflight/multi-origin/no-origin) + env-var parsing + middleware wiring
Verification: `py -3 -m pytest` — 174/174 PASS (10 new, 164 existing).
Remaining risks: Socket.IO already uses `cors_allowed_origins="*"` — REST and Socket.IO CORS are independent; REST now controlled, Socket.IO still open (deferred).

### Batch 1 cleanup (2026-04-30)
- Restored `docs/pre_stage4_backend_api_audit.md` (accidentally deleted from working tree, was committed).
- Fixed token mismatch: compose fallback `DOCKER_INFLUXDB_INIT_ADMIN_TOKEN` now uses `your-influxdb-api-token-here` matching `.env.example`, so backend and InfluxDB share the same token in fresh local runs.
- Files changed: `docker-compose.yml` (1 line), `docs/pre_stage4_backend_api_audit.md` (restored).
- `git status`: deletion cleared; `docker compose config` token consistent — PASS.

### Batch 4 - Test reproducibility (2026-04-30)
Verification-only batch; no backend code changes were needed.
Evidence:
- `backend/requirements-dev.txt` includes runtime deps via `-r requirements.txt`, plus `pytest`, `pytest-asyncio`, and `httpx`.
- `backend/pytest.ini` sets `asyncio_mode = auto`.
Verification:
- `py -3 -m pip install -r backend\requirements-dev.txt --dry-run --no-cache-dir` - PASS.
- `py -3 -m pytest backend\tests -p no:cacheprovider` - 188/188 PASS.
Remaining risks:
- Dependency versions are still mostly ranges/unpinned; treat that as broader reproducibility hardening, not a Stage 4 blocker.
- Docker image build was not re-run in this verification-only batch.

## Decisions made — Stage 4 (2026-05-02)
- **No Tailwind**: dùng plain CSS trong `frontend/src/hmi.css` (import từ `index.css`). Không thêm dependency mới.
- **No mock default**: Dashboard wire trực tiếp `useRealtimeData()`; khi `!isConnected && data===null` hiển thị "Đang kết nối"; khi `isConnected && data===null` hiển thị "Chờ dữ liệu đầu tiên". Không có mock path.
- **P_total trong ProcessDiagram**: lấy từ `payload.kpi.P_total` — KHÔNG tự tính lại `SDM_P_Total + INV4_Pac` ở frontend. Đúng với CLAUDE.md và ràng buộc audit.
- **alarm.device_id**: AlarmList dùng `alarm.device_id` (không phải `alarm.device`) — khớp backend contract.
- **INVx_Status**: không có `Stale` — chỉ Running/Standby/Fault/Offline trong `HmiInverterStatus`. `statusClass()` trong InverterCard.tsx không map Stale.
- **PVmet status**: `Normal | Stale | Offline` trong `HmiPvmetStatus`; Stale → `status--warning` CSS class.
- **SDM630**: không có field `Status` bắt buộc trong `HmiSdm630`; offline detection qua `last_update_at === null && P_Total === null`.
- **useHistoryPower**: tất cả `setState` nằm trong `.then()/.catch()` async callbacks (không synchronous ở top-level effect) để pass `react-hooks/set-state-in-effect` ESLint rule. Tradeoff: khi params thay đổi, data cũ hiển thị cho đến khi fetch mới xong (không vấn đề vì params tĩnh).
- **HistoryChart Tooltip**: cast `value` qua `typeof value !== "number"` thay vì annotate `number | null` để match Recharts `ValueType` generic.
- **Chunk size warning**: Recharts 2.15 + React 19 = ~627 kB minified, vượt Vite 500 kB warning. Không phải error — chấp nhận; có thể lazy-import HistoryChart nếu cần sau.

## Stage 4 frontend HMI refinement (2026-05-02)

Scope:
- Only frontend HMI was changed; no edits to `backend/**`, backend routes, payload builder, register map, or backend Docker config.
- Frontend still uses Socket.IO event `hmi:realtime` and payload root keys `timestamp`, `kpi`, `inverters`, `sdm630`, `pvmet75`, `alarms`.
- No new API, no fake data, no `Math.random`, no simulation/static event rows, and no frontend KPI recomputation.
- Null/missing backend values render `--`; offline/stale/fault styling is derived from backend `Status` fields and `payload.alarms`.

Files changed:
- `frontend/src/pages/Dashboard.tsx` - added modal controller; inverter click opens realtime detail; `P_total` / `E_total` clicks open history chart; ESC/backdrop closes modal.
- `frontend/src/components/KpiStrip.tsx` - made `P_total` and `E_total` clickable history controls; `Active_Alarm === null` renders `--`.
- `frontend/src/components/ProcessDiagram.tsx` - rebuilt payload-driven process diagram: `PV Array -> DC IN -> INV -> AC OUT -> SDM630 -> GRID`; SVG flow lines for DC/AC/phase/bypass; inverter/SDM/grid click actions.
- `frontend/src/components/HistoryChart.tsx` - uses existing `/api/history/power` via `useHistoryPower`; supports focus on `P_total` or `E_total`; no inverter history chart because backend has no per-inverter endpoint.
- `frontend/src/components/Pvmet75Panel.tsx` - click opens realtime-only PVmet75 detail.
- `frontend/src/components/SystemStatusPanel.tsx` and `AlarmList.tsx` - no-alarm/null display normalized to `--`; alarm list renders only `payload.alarms`.
- `frontend/src/hooks/useHistoryPower.ts` - kept state updates inside async callbacks to pass ESLint `react-hooks/set-state-in-effect`.
- `frontend/src/hmi.css` - desktop `100dvh` grid layout, process diagram as main area, bottom/event log internal scrolling, dark SCADA styling, compact cards.

Visual refinements after screenshot review:
- Process title changed to `PROCESS DIAGRAM · PV → DC → INVERTER → AC → SDM630 → GRID`.
- PV illustration changed to cyan/blue mini module tiles similar to the visual reference, while keeping safe labels `PV Array 1..4`.
- Right-side output card changed into a GRID visual with pylon icon; removed `UTILITY GRID` wording.
- GRID visual shows clickable `P_total` as the main metric and clickable `E_total` below it.
- INV4 bypass line remains separate to GRID/P_total per docs; frontend still does not compute `P_total`.

Verification:
- `npm.cmd run lint` from `frontend` - PASS.
- `npm.cmd run build` from `frontend` - PASS after escalated rerun because Vite hit Windows sandbox `spawn EPERM`; only Vite chunk-size warning remains.
- `py -3 -m pytest backend\tests\test_realtime.py backend\tests\test_history.py -p no:cacheprovider` - PASS, 67/67.
- `git diff --name-only -- backend` - empty; backend was not modified.
- Dev server check: `http://127.0.0.1:3000` returned HTTP 200 and served the updated `ProcessDiagram` module.

Run notes:
- Frontend dev: `cd frontend`; `npm.cmd run dev -- --host 127.0.0.1 --port 3000 --strictPort`.
- Backend must also be running on `http://localhost:8000`; otherwise UI stays in connecting/waiting state.
- For local full-stack dev, avoid running the Docker frontend container on port 3000 at the same time as the Vite dev server.

## Stage 4 frontend SCADA Pro one-screen refinement (2026-05-07)

Scope:
- Only frontend UI was changed; no edits to backend code, backend routes, realtime payload builder, history API, frontend data hooks, or `frontend/src/types/hmi.ts`.
- Backend contract remains unchanged: Socket.IO `hmi:realtime`, REST `/api/history/power`, and `VITE_BACKEND_URL` are still the active interfaces.
- No mock data, no new API, no UI library, and no `Math.random()` path were added.
- `.claude/settings.local.json` remains untracked and was not edited.

Files changed:
- `frontend/src/hmi.css` - rebuilt the desktop layout density for a one-screen HMI: thinner header, shorter KPI row, larger process area, compact bottom dock, internal Event Log/modal scrolling, cleaner SCADA dark surfaces, lower glow/grid noise, tighter typography, and a `max-height: 780px` desktop rule targeting 1366x768-class screens.
- `frontend/src/components/KpiStrip.tsx` - shortened secondary KPI copy from `History chart` to `Trend` and reduced the system-state subtitle for a denser KPI strip.
- `frontend/src/components/ProcessDiagram.tsx` - shortened the process title to avoid desktop overflow while preserving the same payload-driven PV/DC/INV/AC/SDM630/GRID flow.
- `frontend/src/components/Pvmet75Panel.tsx`, `SystemStatusPanel.tsx`, and `AlarmList.tsx` - shortened panel subtitles so the bottom dock fits better without page scroll.

Design result:
- Main desktop dashboard is now designed to fit inside `100dvh` at 1366x768 and larger without vertical page scroll.
- Long alarm sets are constrained to the Event Log list via internal scrolling.
- Device detail and history remain in modal surfaces with internal scrolling instead of expanding the main dashboard.
- Null telemetry still renders as `--`; all status colors still come from backend-compatible states.

Verification:
- `npm.cmd run lint` from `frontend` - PASS.
- `npm.cmd run build` from `frontend` - initial sandbox run hit Windows/Vite `spawn EPERM`; rerun outside sandbox - PASS.
- Vite build warning remains: main JS chunk is larger than 500 kB because Recharts is bundled. This is warning-only and was already accepted previously.
- `git diff --name-only -- backend` - empty.
- `git diff --name-only -- frontend/src/types/hmi.ts frontend/src/hooks/useRealtimeData.ts frontend/src/hooks/useHistoryPower.ts` - empty.
- Dev server started outside sandbox at `http://127.0.0.1:3000` - HTTP 200, PID 18844.

## Pre-lab decoder hardening (2026-05-07)

Scope:
- Backend decoder fix only; no frontend, config, or realtime/payload changes.

Files changed:
- `backend/app/modbus/decoders.py` — `decode_acc32_scaled` now returns `None` when `raw_sf == 0x8000` (SunSpec NOT_IMPLEMENTED), mirroring `decode_sunspec_scaled_value`. Without this guard, `10**-32768` underflows to 0.0, so `INVx_Energy` silently reported `0 kWh` instead of unknown when an inverter firmware leaves `WH_SF` unimplemented. Return type updated to `float | None`.
- `backend/tests/test_decoders.py` — added `test_sf_sentinel_returns_none` and `test_sf_sentinel_returns_none_when_value_is_zero` inside `TestDecodeAcc32Scaled`, mirroring the existing pattern used for `decode_sunspec_scaled_value`.

Caller verification (no code change needed):
- `backend/app/modbus/poller.py:_decode_register` already guards the post-decode `display_scale` multiplication with `if value is not None`. `None` from acc32 propagates cleanly to `decoded[reg.tag] = None`, then to the realtime payload as `Energy: null`, then renders as `--` in the HMI.
- No other module imports `decode_acc32_scaled`.

Decisions:
- `_SUNSPEC_NOT_IMPLEMENTED = 0x8000` constant is reused (already defined at decoders.py:12) — not re-declared.
- acc32 is unsigned, so the data sentinel does not apply on `high`/`low` themselves; only the SF register needs a guard.

Verification:
- `py -3 -m pytest backend\tests\test_decoders.py -p no:cacheprovider -v` — 30/30 PASS (28 existing + 2 new).
- `py -3 -m pytest backend\tests --basetemp=backend\.pytest_tmp_run -p no:cacheprovider` — 190/190 PASS. Note: running pytest without the `--basetemp` override fails 14 setups with `PermissionError` on `C:\Users\nguye\AppData\Local\Temp\pytest-of-nguye\` — this is a pre-existing Windows ACL deny on the OS-level pytest tmp dir, NOT a regression. Same root cause as the `.codex-tmp/` and `.codex-basetemp/` ACL artifacts already noted.

Run notes for next session (pre-lab smoke test):
- `tools/sim/README.md` Local Backend Flow stays the recommended path on this Windows host.
- After running the simulator + uvicorn, verify on the dashboard: inverter `Energy` is a positive number (decoder happy path), and System_Status transitions Normal → Warning → Fault when the simulator is killed (stale/offline path).

## Process diagram dual-layer fix (2026-05-07)

Scope:
- Frontend HMI process diagram only; no backend, payload, or business-rule changes.

Files changed:
- `frontend/src/components/ProcessDiagram.tsx` — `FlowOverlay` wraps each connection in a `<g>` containing a base `<path>` (always-rendered solid topology) plus the existing state-driven active path. Bypass path string + state lifted out of JSX into local consts to share between layers. 15 base paths added (4 PV→INV DC, 4 INV→AC, 3 AC→SDM phase collectors, 3 SDM→Grid phase exits, 1 INV4 single-phase bypass).
- `frontend/src/hmi.css` — 7 new CSS rules after `.hmi-flow-line-base--meter-grid` (line 587): `--dc`, `--ac`, `--phase`, `--l1/--l2/--l3`, `--bypass`. Solid stroke, no glow filter, opacity 0.34–0.38.

Why:
- Original render used a single state-driven path per connection. When `state==offline`, `hmi-flow-line--offline { opacity: 0.2 }` made topology near-invisible; combined with rail line at `flowRailY = y + 31` (≈11 px above the 7 px INV bottom accent strip = `::after` glow + `hmi-inv-bar`), the eye perceived rails as merging into the green/yellow status accent on running/standby cards. Topology must be fixed in SCADA convention — only flow indicators (color, animation, opacity) should track data state.
- The meter→grid trunk already used the dual-layer pattern at ProcessDiagram.tsx:525-534 and hmi.css:583-587. This change applies the same pattern uniformly.

Decisions:
- Geometry kept untouched (`flowRailY`, `phaseY`, `BOX`, `ROWS` unchanged). Active layer state thresholds also unchanged.
- Base layer chosen solid (no `stroke-dasharray`) so it visually distinct from the dashed/animated active layer regardless of color.
- Standby case (yellow accent vs yellow `--color-ac` base at 0.38 opacity) flagged as the only at-risk pairing; if visual verify shows blending in lab, follow-up plan to either reroute railY to card center (`y` instead of `y+31`) or shrink the INV `::after` accent. Not bundled with this fix to keep scope small.

Verification:
- `npm.cmd --prefix frontend run build` — TypeScript + Vite build pass clean (633 modules transformed). Pre-existing chunk-size warning unrelated.
- Visual check at `http://localhost:3000` with simulator running pending lab session: confirm topology stays put across Connecting → Live → Stale → Offline transitions; only active-layer dashes/colors animate.

## Cách bắt đầu session mới
Read CLAUDE.md and docs/session-notes.md, then continue with the next incomplete step.

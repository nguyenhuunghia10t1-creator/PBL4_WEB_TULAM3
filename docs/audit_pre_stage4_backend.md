---
title: "Pre-Stage-4 Backend Audit Report"
project: "Web HMI giám sát hệ thống điện mặt trời"
version: "1.0"
date: "2026-04-30"
auditor: "Principal Backend Engineer (independent review)"
scope: "Stage 1 scaffold + Stage 2 Modbus core + Stage 3 Backend API"
status: "Independent audit — no source/docs modified"
---

# Pre-Stage-4 Backend Audit — Solar PV HMI

> Audit độc lập trước khi sang Stage 4 (Frontend). Không sửa source. Không sửa
> docs hiện có (kể cả `session-notes.md`). Mọi finding đều có bằng chứng
> file/line.

## 1. Phương pháp

- Đọc 5 docs chính + tất cả source backend (`backend/app/**/*.py`,
  `backend/tests/**/*.py`, `backend/device_config.yaml`,
  `backend/Dockerfile`, `backend/conftest.py`, `backend/requirements.txt`).
- Đọc Stage 1 scaffold: `docker-compose.yml`, `.env.example`,
  `frontend/package.json`, `frontend/Dockerfile`, `frontend/src/`.
- Đối chiếu mọi tag, register, công thức, payload key, enum string với
  contract trong `docs/device_register_map_v1_5.md` và
  `docs/system_architecture.md`. Khi docs mâu thuẫn, dùng source/test làm
  trọng tài.
- Static scan TODO/FIXME/STUB/Phase-2/NotImplemented.
- KHÔNG chạy code, KHÔNG sửa file. Đây là **paper review**.

Bằng chứng được trích theo định dạng `path:line`.

---

## 2. Bảng findings

| # | Finding | Severity | Evidence | Contract vi phạm | Rủi ro | Reproduce / Verify | Đề xuất | Cần sửa trước Stage 4? |
|---|---|---|---|---|---|---|---|---|
| 1 | Frontend Docker build sẽ FAIL — `npm ci` cần `package-lock.json` nhưng không tồn tại | **Critical** | `frontend/Dockerfile:6` (`RUN npm ci`); `ls frontend/` không có `package-lock.json` | `system_architecture.md` §8 ("frontend builds via Dockerfile"); thông lệ Docker `npm ci` | `docker compose up` không tạo được image frontend → toàn bộ stack không khởi động được; release sẽ vỡ ở smoke test đầu tiên | `docker compose build frontend` hoặc `docker build ./frontend` | (Stage 4) Tạo `package-lock.json` (chạy `npm install` rồi commit) hoặc đổi sang `npm install` trong Dockerfile. Trước Stage 4 do Stage 4 sẽ chạm package.json. | **Có** — Stage 4 cần build được frontend. |
| 2 | `VITE_BACKEND_URL` không được inject vào Vite build → frontend production sẽ trỏ sai/`undefined` backend URL | **High** | `frontend/Dockerfile:6-9` (`COPY` rồi `npm run build`, không `ARG`/`ENV VITE_BACKEND_URL`). `docker-compose.yml:38` (`env_file: .env` chỉ áp lúc runtime của nginx, không vào build stage). `system_architecture.md:379` ghi rõ "Injected at Vite build time". | `system_architecture.md` §9 (`VITE_BACKEND_URL`: "Injected at Vite build time via `import.meta.env.VITE_BACKEND_URL`") | Browser sẽ kết nối Socket.IO tới URL rỗng → realtime không hoạt động trong build production | Build image, mở DevTools, xem socket connect URL | Đổi Dockerfile thành multi-stage với `ARG VITE_BACKEND_URL` + `ENV VITE_BACKEND_URL` trước `npm run build`; thêm `build.args` trong docker-compose. | **Có** — Stage 4 phải kết nối backend. |
| 3 | Stage 2/3 tests không thể chạy với `requirements.txt` hiện tại — thiếu `pytest`, `pytest-asyncio` | **High** | `backend/requirements.txt:1-8` (không có pytest/pytest-asyncio); 35+ test files dùng `@pytest.mark.asyncio` (`backend/tests/test_*.py`); không có `pytest.ini` / `pyproject.toml` / `conftest` cấu hình `asyncio_mode` | CLAUDE.md "Stack" + session-notes "164/164 tests xanh" — nhưng môi trường repro mặc định không có deps test | Người mới clone không repro được test suite; CI sẽ fail nếu cài đúng `requirements.txt` | `pip install -r backend/requirements.txt && pytest backend` — async test sẽ skip/fail vì thiếu pytest-asyncio | Thêm `requirements-dev.txt` (`pytest`, `pytest-asyncio`, `pytest-mock`); thêm `pyproject.toml` với `[tool.pytest.ini_options] asyncio_mode = "auto"`. | **Có** — không có gate này thì regression Stage 4 sẽ không phát hiện được. |
| 4 | Frontend dependencies pin các phiên bản chưa tồn tại / preview của TS 6 + Vite 8 + React 19.2 — npm resolve có thể fail | **High** | `frontend/package.json:13-31` (`react ^19.2.5`, `vite ^8.0.10`, `typescript ~6.0.2`, `eslint ^10.2.1`) | Stage 1 readiness | Khi không có lockfile, `npm ci`/`npm install` có thể fail resolve; ngay cả khi cài được, TS 6 / Vite 8 có thể mang breaking changes ngoài Vite scaffold gốc | `npm install` trên máy sạch | Phải sinh lockfile **đồng thời** với Stage 4 và pin xuống phiên bản đã verify (Vite 5/6, TS 5.x); release notes phải ghi nguy cơ này | **Có** — Stage 4 build frontend. |
| 5 | Sai cascade `INVx_Status` so với contract — KHÔNG dùng `PVConn` | **Medium** | `backend/app/realtime.py:79-88` (`compute_inverter_status` chỉ check `comm_status` + `Alarm` + `Pac`, không truy `{device}_PVConn`). `device_register_map_v1_5.md:261,§5.2` ("Tính từ: `last_successful_poll_at` + `PVConn` + `Evt1` + `Pac`"); §10 `computed_tags` ghi rõ `Running:  online + {device}_PVConn connected + {device}_Alarm == 0 + {device}_Pac > 0` | `device_register_map_v1_5.md` §5.2 + §10 `computed_tags.{device}_Status` | Khi inverter mất kết nối DC (PVConn=Disconnect) nhưng Evt1=0 và Pac=0 → code phát "Standby" thay vì "Fault". Operator sẽ không nhận thông báo lỗi DC. | `_running_state("INV1", {"INV1_Pac": 0, "INV1_Alarm": 0, "INV1_PVConn": 0})` → assert phải là Fault, hiện đang Standby | Bổ sung kiểm tra `INV1_PVConn` enum (PVConn Disconnect → Fault). Hoặc cập nhật doc nếu MVP cố ý drop PVConn (session-notes có note nhưng không khẳng định bỏ contract). | Nên — risk vận hành thực; nhưng có thể defer nếu commissioning chấp nhận. |
| 6 | `decode_acc32_scaled` KHÔNG check sentinel `0x8000` cho SF register → giá trị Energy sai im lặng (≈ 0.0) khi SF NOT_IMPLEMENTED | **Medium** | `backend/app/modbus/decoders.py:55-60` (không có check `raw_sf == 0x8000`); ngược lại `decode_sunspec_scaled_value:49` có check. Session-notes (line 89-90) khẳng định fix cho `decode_sunspec_scaled_value` nhưng không ext sang `decode_acc32_scaled`. | `device_register_map_v1_5.md` Step 2.1 helper convention; SunSpec spec | `INVx_Energy` decode về `raw * 10**-32768` ≈ 0.0 → `E_total = SDM_E_Total + 0.0` mất sản lượng INV4 | Truyền `raw_sf=0x8000` vào `decode_acc32_scaled` → trả 0.0 thay vì None | Trả `None` khi `raw_sf == 0x8000` (giống `decode_sunspec_scaled_value`); test bổ sung. | Nên (commissioning risk); không critical vì SMA inverter thường có SF hợp lệ cho WH. |
| 7 | `sdm_energy_mode` cấu hình nhưng không có hiệu lực — code luôn dùng `SDM_E_Total` | **Medium** | `backend/device_config.yaml:13,66` (định nghĩa); `backend/app/realtime.py:175` (`sdm_e = _tag(states.get("SDM630"), "SDM_E_Total")`); grep `sdm_energy_mode` trong `backend/app/` không có match. | `device_register_map_v1_5.md` §6.4 + §10 (`sdm_energy_mode: total_kwh | import_wh | export_wh`) | Khi commissioning xác nhận chiều đo đảo (export thực tế tăng), eng đổi yaml → code vẫn dùng `SDM_E_Total` cũ → E_total sai mãi mãi mà không có signal | Đặt `sdm_energy_mode: import_wh` trong yaml, expect E_total dùng `SDM_E_Import` | Trong `compute_kpi` đọc `device.extras.get("energy_mode", ...)` và rẽ nhánh chọn tag. Hoặc xoá option khỏi yaml để tránh false config. | Nên xử lý hoặc xoá option → tránh tích nợ silently. |
| 8 | Backend KHÔNG retry InfluxDB write theo `system_architecture.md` §5 (chỉ log WARNING rồi drop) | **Medium** | `backend/app/influx_writer.py:106-111` (`except Exception: _LOG.warning ... return`); `system_architecture.md:172` ("must catch `WriteApiException` and retry with exponential back-off") | `system_architecture.md` §5 đoạn cuối | Khi InfluxDB tạm thời down trong Docker → mất dữ liệu lịch sử trong khoảng đó (không bù sau khi up lại) | Stop influxdb container 30s rồi start lại → thấy gap permanent trên `/api/history/power` | Wrap với retry + exponential back-off (asyncio.sleep) hoặc dùng `WriteApi` async batch của influxdb-client với built-in retry. Nếu accept "best-effort + drop", phải sửa contract trong architecture.md. | Nên — vận hành thực sẽ gặp restart InfluxDB. Có thể defer nếu architecture chấp nhận MVP. |
| 9 | FastAPI thiếu `CORSMiddleware` → frontend production chạy ở origin khác sẽ không gọi được `/api/history/power` | **Medium** | `backend/app/main.py:18-37` (chỉ có `socketio.AsyncServer(cors_allowed_origins="*")`, không có `app.add_middleware(CORSMiddleware, ...)`). Test/spec không cover. | `system_architecture.md` §3 (frontend gọi REST `/api/history/*`) | Stage 4 frontend mở từ `http://localhost:3000` gọi `http://localhost:8000/api/history/power` → browser block CORS preflight | Mở dev server frontend, gọi REST → CORS lỗi | Thêm `app.add_middleware(CORSMiddleware, allow_origins=["*"])` (hoặc đọc từ env). | **Có** — Stage 4 sẽ chạm REST endpoint. |
| 10 | `Settings.log_level` bị bỏ qua — không gọi `logging.basicConfig` ở đâu | **Medium** | `backend/app/config.py:36` định nghĩa `log_level: str = "INFO"`; grep `basicConfig` toàn `backend/` → 0 match | `system_architecture.md` §10 ("Log format: JSON with fields: ...") | Mặc định Python logging level = WARNING → mất log INFO của poller (state changes), debug Modbus rất khó | Set `LOG_LEVEL=DEBUG` trong .env → log không đổi | Trong lifespan, sau `get_settings()`, gọi `logging.basicConfig(level=settings.log_level, format=...)`. | Nên — commissioning cần log INFO của poller. |
| 11 | `compute_pvmet_status` enum không có quy định trong docs (Normal/Stale/Offline) — chỉ suy luận từ ví dụ payload | **Low** | `backend/app/realtime.py:91-96` + session-notes line 124-125. `device_register_map_v1_5.md` §11.3 chỉ cho ví dụ `pvmet75.Status: "Normal"`, không có bảng enum chính thức | Contract gap | Frontend Stage 4 có thể assume enum khác (Running/Standby/Fault) | Stage 4 type definitions | Bổ sung bảng enum chính thức cho PVmet trong device_register_map_v1_5.md, hoặc giữ nguyên + ghi chú trong session-notes (đã làm). | Không — đã có quyết định trong session-notes; là item docs hardening. |
| 12 | Alarms §9.2 (`AC_VOLTAGE_*`, `FREQ_*`, `HIGH_MODULE_TEMP`, `CRITICAL_MODULE_TEMP`, `LOW_POWER_HIGH_IRRADIANCE`) chưa được implement | **Medium** | grep `FREQ_LOW|AC_VOLTAGE|HIGH_MODULE_TEMP|CRITICAL_MODULE_TEMP|LOW_POWER_HIGH_IRRADIANCE` trong `backend/app/` → 0 match. `device_register_map_v1_5.md:712-723` đầy đủ ngưỡng | `device_register_map_v1_5.md` §9.2 | HMI không cảnh báo điện áp/tần số/module temp → operator không biết cần can thiệp | Inject voltage 250V/freq 51Hz vào tags → expect Warning alarm | Implement alarm engine đầy đủ với debounce theo `delay_seconds`. | Không — session-notes đã ghi defer Stage 5/6 do cần data thực. Document risk rõ trước khi go-live. |
| 13 | Realtime payload `timestamp` ở UTC offset, ví dụ doc dùng `+07:00` | **Low** | `backend/app/realtime.py:222` (`_iso(now)` → `+00:00` cho `datetime.now(timezone.utc)`); `device_register_map_v1_5.md:1357` ví dụ `2026-04-27T10:30:00+07:00` | Cosmetic vs. example — contract docs không bắt buộc tz cụ thể | UI frontend phải convert; không sai data | Quan sát payload | Nếu muốn local tz, đọc `plant.timezone` từ yaml. UTC trong wire-format là chuẩn industrial; giữ. | Không. |
| 14 | `app.state.*` truy cập trực tiếp trong route — không có guard nếu lifespan chưa chạy | **Low** | `backend/app/main.py:141-142` (`settings = app.state.settings`) | Best practice FastAPI | Khi gọi route từ test client không qua lifespan → AttributeError 500 | TestClient(app) không bật lifespan | Thêm dependency injection (`Depends`) hoặc check `getattr`. | Không — FastAPI luôn chạy lifespan trước requests. |
| 15 | `WriteApi(SYNCHRONOUS)` mỗi tick wrapped `to_thread` — không tận dụng batching native của influxdb-client | **Low** | `backend/app/main.py:88` + `influx_writer.py:107-109` | Performance hardening | Với cadence 1Hz × 6 devices ≈ 9 points/s thì OK; nhưng dùng `WriteOptions(batch_size=...)` async sẽ tốt hơn. | Profile dưới load | Đổi sang batched async write hoặc đặt `WriteApi` ở `ASYNCHRONOUS`. | Không — dưới load hiện tại không vấn đề. |
| 16 | Backend `Dockerfile` không có `.dockerignore`; image sẽ chứa `__pycache__/`, `.pytest_cache/`, `tests/` | **Low** | `backend/Dockerfile:8` (`COPY . .`); thư mục `backend/` còn `.pytest_cache/`, `__pycache__/` từ session test | Build hygiene | Image phình; tests bị deploy production | Build và `docker image inspect` | Thêm `backend/.dockerignore` (`__pycache__`, `.pytest_cache`, `tests`, `*.pyc`). | Nên — pre-Stage-4 housekeeping; không blocking. |
| 17 | Influx healthcheck dùng `curl`; tuỳ image `influxdb:2.7` có sẵn curl | **Low** | `docker-compose.yml:18` (`["CMD", "curl", "-f", "http://localhost:8086/ping"]`) | Best practice — image dependency | Nếu phiên bản future bỏ curl, healthcheck fail → backend không bao giờ start | `docker compose up influxdb`; quan sát healthy state | Đổi sang `wget --spider` hoặc image-native check. | Không — `influxdb:2.7` hiện có curl. |
| 18 | Frontend scaffold chưa làm gì (Stage 4 sẽ rebuild) — `App.tsx` còn template Vite, `types/hmi.ts` rỗng, hook `useRealtimeData.ts` trả `unknown` | **Info** | `frontend/src/App.tsx:1-122` (Vite default), `frontend/src/types/hmi.ts:1` (chỉ comment), `frontend/src/hooks/useRealtimeData.ts:5` (`Phase 2: replace unknown`) | Roadmap session-notes — Stage 4 task | Chấp nhận theo session-notes | n/a | Stage 4 work. | Không. |
| 19 | `SDM630` `byte_order`/`word_order` từ yaml không được decoder dùng — hardcode `>HH` `>f` trong `decode_float32_be` | **Low** | `backend/device_config.yaml:18-19`; `backend/app/modbus/decoders.py:79-80` | `device_register_map_v1_5.md` §6.3 (note byte order là setting của meter, có thể đảo) | Nếu meter set "reversed" word order khi commissioning → đọc ra giá trị vô lý | Đổi flag yaml + commissioning check | Tham số hoá `decode_float32_be` (truyền byte/word order) hoặc dùng `BinaryPayloadDecoder` với `Endian` đúng. | Không — commissioning đã có checklist; defer. |
| 20 | `system_architecture.md` §6 mâu thuẫn với `device_register_map_v1_5.md` §10 về cascade System_Status | **Info** | `system_architecture.md:230-237` (`any Warning / Stale → Warning`); `device_register_map_v1_5.md:8.4` (Fault nếu thiết bị critical/offline kéo dài). Code dùng cascade qua alarm severity (DEVICE_OFFLINE=Fault, DEVICE_STALE=Warning) → quy về cùng kết quả | Docs internal consistency | Reader confusion | n/a | Đồng bộ docs (đã có session-notes ghi sự cố, là item docs cleanup). | Không. |
| 21 | Không có integration / mock-modbus test cho Stage 3 lifespan → main.py chỉ cover bằng smoke import | **Info** | `backend/tests/test_main_import.py` chỉ check import không chạy lifespan; session-notes Step 5.1 (mock_modbus_server) đặt cho Stage 5 | Roadmap | Không phát hiện regression lifespan/startup ordering trước khi triển khai | Stage 5 mock server | Stage 5 sẽ làm. | Không (đúng roadmap). |
| 22 | Tag `INVx_Pdc_MPPT1` được poll trong default plan vì yaml không bật flag `optional: true` filter ở loader | **Low** | `backend/device_config.yaml:181-193` (có `optional: true` ở entry); `backend/app/modbus/register_map.py:181-238` không đọc field `optional` → vẫn load như register thường | `device_register_map_v1_5.md` §5.2 ("Pdc MPPT1, không bắt buộc trên màn hình chính"); session-notes "không poll mặc định trong MVP" | Tốn thêm 1 read mỗi cycle inverter; SF dùng chung block nên có thể không phình; nhưng contract ghi "không poll mặc định" | Đo `len(plan.blocks)` trong test → có thêm block do MPPT1 nằm gần Idc/Udc | Loader đọc `optional`; bỏ qua khi load (hoặc thêm flag bật). | Không — performance impact nhỏ. |
| 23 | `register_map.py` default `_DEFAULT_RETRIES = 3` nhưng `client.py` `_DEFAULT_MAX_RETRIES = 3` và yaml `retries: 2` → trùng nhưng dễ drift | **Low** | `register_map.py:20`, `client.py:21`, `device_config.yaml:17` | Consistency | Tương lai user đổi yaml `retries: 5` → không có constraint; OK | n/a | Document mỗi nguồn, hoặc xoá fallback trong `register_map.py` (luôn yêu cầu yaml). | Không. |
| 24 | `decode_sunspec_scaled_value` khi SF dương rất lớn (ví dụ raw_sf hợp lệ nhưng meter lỗi truyền thành 32767) → `10**32767` overflow → `OverflowError` | **Low** | `backend/app/modbus/decoders.py:52` (`value * (10.0 ** to_int16(raw_sf))`) | Edge case robustness | Một spike sẽ ném `OverflowError` → vào `decode_exception_count` → mark_failed nếu tất cả tags fail. Acceptable | Inject `raw_sf=32767` trong test | Có thể clamp `to_int16(raw_sf)` vào [-10, 6] (phạm vi SunSpec hợp lý). | Không. |

---

## 3. Tổng hợp theo severity

### Critical (blocker)
- **Finding 1** — Frontend Docker build fail vì thiếu `package-lock.json`.

### High (blocker / strong block)
- **Finding 2** — `VITE_BACKEND_URL` không vào Vite build → realtime production không hoạt động.
- **Finding 3** — Test deps thiếu trong `requirements.txt` → CI/test repro không chạy được.
- **Finding 4** — Frontend deps pin phiên bản preview/chưa stable.

### Medium (hardening, nên xử lý pre-Stage-4)
- **Finding 5** — `INVx_Status` không dùng PVConn (sai contract §5.2/§10).
- **Finding 6** — `decode_acc32_scaled` không check sentinel SF.
- **Finding 7** — `sdm_energy_mode` config không có hiệu lực.
- **Finding 8** — Influx write không retry theo architecture §5.
- **Finding 9** — FastAPI thiếu CORSMiddleware (Stage 4 chắc chắn chạm).
- **Finding 10** — `LOG_LEVEL` không được áp dụng.
- **Finding 12** — Alarms §9.2 chưa implement (đã defer trong session-notes nhưng cần document risk).

### Low / Info
- **Finding 11, 13–24** — đã liệt kê.

---

## 4. Kết luận Go / No-Go Stage 4

**Sơ bộ: NO-GO (cần xử lý 4 finding High/Critical trước khi mở Stage 4).**

Stage 4 là frontend build & realtime wire-up. Để Stage 4 có thể test được dù
chỉ ở local dev:

| Stage 4 cần | Phụ thuộc finding |
|---|---|
| `docker compose up` thành công | F1 (lockfile), F4 (deps stable) |
| Browser kết nối Socket.IO/REST → backend | F2 (VITE_BACKEND_URL build inject), F9 (CORS) |
| Repro tests sau mỗi PR | F3 (pytest-asyncio in deps) |

Stage 1-3 backend logic (Modbus, decoder, realtime payload, Influx writer, history)
**đã đủ chất lượng cho Stage 4 nếu dev chạy backend riêng** (ngoài Docker), do:

- Toàn bộ test 164/164 do session-notes báo xanh là **đáng tin cho phạm vi
  unit + plan + payload contract** — đối chiếu trực tiếp với
  `tests/test_realtime.py` cho thấy assert đúng đến từng key payload §11.3.
- Decoder match với `device_register_map_v1_5.md` §5.4 / §6.3 / §7.3.
- Stale/offline logic match `system_architecture.md` §6 (verified bởi
  `tests/test_device_status.py`).
- `P_total = SDM_P_Total + INV4_Pac` và `E_total = SDM_E_Total + INV4_Energy`
  được test bằng `test_p_total_does_not_double_count_inv1_to_inv3`.
- Socket.IO event name `"hmi:realtime"` và payload root keys khớp §11.3.

Khuyến nghị **GO Stage 4 sau khi đóng F1, F2, F3, F4**. F5/F6/F7/F8/F9/F10
nên được lên backlog nhưng không bắt buộc đóng trước Stage 4 (Stage 4 thuần
frontend không bị F5–F8 chặn; F9 sẽ phát hiện ngay khi browser request và có
thể fix nhanh).

---

## 5. Critical / High blockers (must fix)

1. **F1** — Generate `frontend/package-lock.json` (commit cùng PR Stage 4
   start) hoặc tạm đổi `npm ci` → `npm install` trong Dockerfile cho đến khi
   Stage 4 có lock.
2. **F2** — Refactor `frontend/Dockerfile`:
   ```Dockerfile
   ARG VITE_BACKEND_URL
   ENV VITE_BACKEND_URL=${VITE_BACKEND_URL}
   ```
   trước `RUN npm run build`; thêm `build.args` trong docker-compose.
3. **F3** — Bổ sung `backend/requirements-dev.txt` với `pytest>=8`,
   `pytest-asyncio>=0.23`, `pytest-mock`. Thêm `pyproject.toml` với
   `[tool.pytest.ini_options] asyncio_mode = "auto"`.
4. **F4** — `npm install` thử trên môi trường sạch; nếu fail, downgrade Vite
   xuống 5.4.x / TS 5.6.x / React 19.0.x; commit `package-lock.json`.

## 6. Medium hardening nên xử lý pre-Stage-4 (recommend)

- **F9** — Thêm `CORSMiddleware` (Stage 4 chắc chắn cần REST cross-origin).
- **F10** — Áp `LOG_LEVEL` trong lifespan (debug Stage 4 cần log INFO của
  poller).
- **F8** — Tối thiểu wrap Influx write trong retry 1 lần (không cần exponential
  backoff đầy đủ) để giữ tiệm cận spec §5.

Các Medium còn lại (F5 PVConn, F6 acc32 sentinel, F7 sdm_energy_mode, F12 alarm
§9.2) là commissioning risk — defer được vào Stage 5/6 nếu document rõ.

## 7. Findings cần đối chiếu thêm

- **F5 (PVConn)** — Cần xác nhận với product owner liệu MVP có chấp nhận drop
  PVConn khỏi `INVx_Status` không. Nếu yes, sửa
  `device_register_map_v1_5.md` §5.2 / §10 cho khớp implementation. Nếu no,
  bổ sung logic.
- **F7 (sdm_energy_mode)** — Cần commissioning xác nhận chiều đo SDM630 thật
  để biết có cần code path import_wh/export_wh thực sự hay không.
- **F19 (byte/word order)** — Cần kiểm tra thực tế meter SDM630 setting; nếu
  factory default là "most significant first" thì giữ hardcode an toàn.
- **F11 (PVmet enum)** — Cần consensus team về tên enum chính thức cho
  `PVmet_Status` để chốt vào `device_register_map_v1_5.md`.

---

## 8. Static-scan summary

```text
TODO       : 0 hits trong source code backend
FIXME      : 0
HACK       : 0
NotImplemented: 0 (chỉ là string sentinel SunSpec, không phải code stub)
STUB       : chỉ trong session-notes (lịch sử Stage 1) và frontend hooks/types
             (chấp nhận theo roadmap Stage 4)
Phase 2    : 1 hit trong frontend/src/hooks/useRealtimeData.ts:4 (chấp nhận)
             1 hit trong device_register_map_v1_5.md:1177 (decode bit Evt1 — defer)
```

Source backend hoàn toàn sạch markers — không còn dead code stub.

---

## 9. Phạm vi audit (đối chứng)

Files đã đọc nguyên văn:

```
docs/CLAUDE.md
docs/device_register_map_v1_5.md
docs/system_architecture.md
docs/thiet_ke_hmi_solar_pv.md (200 dòng đầu)
docs/session-notes.md
.env.example
.gitignore
docker-compose.yml
backend/Dockerfile
backend/conftest.py
backend/device_config.yaml
backend/requirements.txt
backend/app/config.py
backend/app/main.py
backend/app/realtime.py
backend/app/influx_writer.py
backend/app/history.py
backend/app/modbus/decoders.py
backend/app/modbus/client.py
backend/app/modbus/register_map.py
backend/app/modbus/poller.py
backend/app/modbus/device_status.py
backend/tests/test_decoders.py
backend/tests/test_client.py
backend/tests/test_register_map.py
backend/tests/test_device_status.py
backend/tests/test_poller.py
backend/tests/test_config.py
backend/tests/test_realtime.py
backend/tests/test_influx_writer.py
backend/tests/test_history.py
backend/tests/test_main_import.py
frontend/Dockerfile
frontend/package.json
frontend/index.html
frontend/.gitignore
frontend/tsconfig.app.json
frontend/vite.config.ts
frontend/src/App.tsx
frontend/src/types/hmi.ts
frontend/src/hooks/useRealtimeData.ts
```

Files KHÔNG đọc (audit không yêu cầu):

```
docs/thiet_ke_hmi_solar_pv.md (sau dòng 200 — chi tiết HMI design, không
ảnh hưởng backend contract)
frontend/src/{App.css,index.css,main.tsx,assets/*} (Stage 4 sẽ rewrite)
frontend/{eslint.config.js,tsconfig.json,tsconfig.node.json,README.md}
.git/, .pytest_cache/, __pycache__/
```

---

## 10. Quy trình audit (transparency)

1. Đọc 5 docs chính → xác lập contract.
2. Liệt kê toàn bộ source backend (tree).
3. Đọc từng file source backend + test backend.
4. Đối chiếu tag/register/payload key/enum string vs. doc.
5. Static scan markers.
6. Đối chiếu Stage 1 scaffold (Docker, deps).
7. Soạn finding table với evidence file:line.
8. Phân loại severity dựa trên blast radius (Critical = stack không
   khởi động, High = test/release pipeline, Medium = commissioning risk,
   Low = hardening).

Audit này KHÔNG sửa code, KHÔNG sửa docs gốc. Báo cáo tạo file mới
`docs/audit_pre_stage4_backend.md`.

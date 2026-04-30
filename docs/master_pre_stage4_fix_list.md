# Master Pre-Stage-4 Backend Fix List

Date: 2026-04-30

Scope: merged fix list from:

- `docs/audit_pre_stage4_backend.md` (Claude Code audit)
- `docs/pre_stage4_backend_api_audit.md` (Codex audit)

Method:

- Deduplicated overlapping findings.
- Verified each included finding against current repository files.
- Included only findings with concrete `file:line` evidence.
- Classified each item by severity and Stage 4 decision.

## 1. Must Fix Before Stage 4

### 1. Frontend Docker build is structurally broken because `npm ci` has no lockfile

- Severity: Critical
- Decision: Must fix before Stage 4
- Evidence:
  - `frontend/Dockerfile:5` copies `package*.json`.
  - `frontend/Dockerfile:6` runs `npm ci`.
  - `frontend/package.json:12-30` defines npm dependencies/devDependencies.
  - Current repo has no `frontend/package-lock.json`, `npm-shrinkwrap.json`, `pnpm-lock.yaml`, or `yarn.lock`.
- Operational risk:
  - Docker-based Stage 4 cannot reliably build or run; `npm ci` requires a committed lockfile.
- Recommended fix:
  - If staying with npm, generate and commit `frontend/package-lock.json`.
  - Otherwise change Dockerfile/package manager consistently.

### 2. Compose requires `.env`, but the repository only provides `.env.example`

- Severity: High
- Decision: Must fix before Stage 4 if Stage 4 is tested via Docker Compose
- Evidence:
  - `docker-compose.yml:29` uses `env_file: .env` for backend.
  - `docker-compose.yml:38` uses `env_file: .env` for frontend.
  - `.env.example:1-16` exists and contains the expected variables.
  - Current repo has no `.env`.
  - `docker compose config` fails with missing `.env`.
- Operational risk:
  - A fresh checkout cannot render/run the compose stack without undocumented manual setup.
- Recommended fix:
  - Add explicit setup documentation, or provide safe local defaults, or restructure compose to use documented defaults plus an override.

### 3. `VITE_BACKEND_URL` is documented as build-time config, but Docker only passes runtime env to nginx

- Severity: High
- Decision: Must fix before Stage 4 if validating frontend through Docker
- Evidence:
  - `docs/system_architecture.md:379` says `VITE_BACKEND_URL` is injected at Vite build time.
  - `.env.example:10` defines `VITE_BACKEND_URL=http://localhost:8000`.
  - `frontend/Dockerfile:5-9` builds with `npm run build` but has no `ARG` or `ENV VITE_BACKEND_URL`.
  - `docker-compose.yml:35-38` builds frontend and passes `.env` only to the running frontend container.
- Operational risk:
  - The built frontend can embed an empty or wrong backend URL, breaking realtime/history calls in the browser.
- Recommended fix:
  - Pass `VITE_BACKEND_URL` into the Vite build with Docker build args, or switch to a runtime config file generated before nginx starts.

### 4. REST history API has no FastAPI CORS middleware or same-origin proxy path

- Severity: High
- Decision: Must fix before Stage 4
- Evidence:
  - `backend/app/main.py:37` configures Socket.IO CORS with `cors_allowed_origins="*"`.
  - `backend/app/main.py:131` creates `FastAPI(lifespan=lifespan)`.
  - `backend/app/main.py:135` exposes `GET /api/history/power`.
  - No `CORSMiddleware` is registered in `backend/app/main.py`.
- Operational risk:
  - Socket.IO may connect, but browser `fetch()` calls from the Stage 4 frontend origin can be blocked when calling `/api/history/power`.
- Recommended fix:
  - Add controlled FastAPI CORS for configured frontend origins, or route REST calls through a same-origin frontend proxy.

### 5. `INVx_Status` ignores `PVConn` despite the contract requiring it

- Severity: High
- Decision: Must fix before Stage 4
- Evidence:
  - `docs/device_register_map_v1_5.md:176` defines `INVx_Status` as computed from `PVConn + Evt1 + Pac + poll timestamp`.
  - `docs/device_register_map_v1_5.md:260-261` says `INVx_PVConn` is the raw source for computed status and disconnect should produce Fault.
  - `docs/device_register_map_v1_5.md:1171-1175` defines the computed status formula and PVConn disconnect behavior.
  - `backend/app/realtime.py:79-88` checks only comm status, `{device}_Alarm`, and `{device}_Pac`.
- Operational risk:
  - A PV-side disconnect can be shown as `Running` or `Standby`, hiding an inverter-side fault from operators.
- Recommended fix:
  - Define the connected/disconnected PVConn enum values and include PVConn in `compute_inverter_status()` with tests.

### 6. Optional Modbus register is loaded and polled as mandatory

- Severity: High
- Decision: Must fix before Stage 4 real-device testing
- Evidence:
  - `backend/device_config.yaml:181-193` marks `{device}_Pdc_MPPT1` as `optional: true`.
  - `backend/app/modbus/register_map.py:36-45` has no `optional` field on `RegisterDefinition`.
  - `backend/app/modbus/register_map.py:223-238` builds `RegisterDefinition` without preserving `optional`.
  - `backend/app/modbus/poller.py:74-82` plans every loaded register.
  - `backend/app/modbus/poller.py:277-281` marks the whole device failed on `ModbusError`.
- Operational risk:
  - If a device rejects the optional register or the block containing it, healthy inverter data can become `Stale` or `Offline`.
- Recommended fix:
  - Preserve optional metadata, isolate optional reads where needed, and degrade optional tags to `None` without failing the whole device.

### 7. Test environment is not reproducible from repository dependencies

- Severity: High
- Decision: Must fix before Stage 4
- Evidence:
  - `backend/requirements.txt:1-8` contains runtime dependencies only and does not include `pytest` or `pytest-asyncio`.
  - Tests import pytest, for example `backend/tests/test_client.py:10`.
  - Async tests use `@pytest.mark.asyncio`, for example `backend/tests/test_client.py:50`.
- Operational risk:
  - New contributors or CI cannot reproduce the green backend suite from the repo dependency files, so Stage 4 regressions may be missed.
- Recommended fix:
  - Add `backend/requirements-dev.txt` or equivalent dev dependency file, and add pytest async configuration if needed.

## 2. Can Defer

### 1. Influx write path has no documented retry/backoff and is awaited in the realtime loop

- Severity: High
- Decision: Can defer only for local Stage 4 UI work; fix before production-like demo/release
- Evidence:
  - `docs/system_architecture.md:172` requires retry with exponential backoff and not blocking Socket.IO emission.
  - `backend/app/main.py:56-57` awaits Socket.IO emit and then awaits `write_snapshot()`.
  - `backend/app/influx_writer.py:107-111` writes via `asyncio.to_thread()` and only logs/swallow exceptions.
- Operational risk:
  - Slow or unavailable InfluxDB can delay realtime cadence or permanently drop history data.
- Recommended fix:
  - Decouple persistence using a bounded queue/background writer, add timeout/backoff, and expose write health.

### 2. `decode_acc32_scaled` does not handle `raw_sf == 0x8000`

- Severity: Medium
- Decision: Can defer if commissioning accepts risk; recommended before real device validation
- Evidence:
  - `backend/app/modbus/decoders.py:49-52` handles the SunSpec `0x8000` sentinel in `decode_sunspec_scaled_value()`.
  - `backend/app/modbus/decoders.py:55-60` does not handle the same sentinel in `decode_acc32_scaled()`.
- Operational risk:
  - Inverter energy can silently decode to a near-zero value if the WH scale factor is not implemented.
- Recommended fix:
  - Return `None` when `raw_sf == 0x8000` and add a decoder test.

### 3. `sdm_energy_mode` exists in config but KPI always uses `SDM_E_Total`

- Severity: Medium
- Decision: Can defer for UI layout; must resolve before commissioning/release
- Evidence:
  - `backend/device_config.yaml:9-13` defines `sdm_energy_mode`.
  - `backend/device_config.yaml:66` defines SDM630 `energy_mode`.
  - `backend/app/realtime.py:175-183` always computes `E_total` from `SDM_E_Total + INV4_Energy`.
- Operational risk:
  - If commissioning determines import/export is the correct counter, changing YAML will not affect `E_total`.
- Recommended fix:
  - Wire energy mode into runtime KPI computation, or remove/rename unsupported config to avoid a false knob.

### 4. Alarm thresholds are configured/documented but not implemented beyond MVP alarms

- Severity: Medium
- Decision: Can defer if the Stage 4 UI clearly treats these as out of scope
- Evidence:
  - `docs/device_register_map_v1_5.md:714-723` defines voltage, frequency, temperature, and low-power/high-irradiance alarms.
  - `backend/device_config.yaml:389-410` contains corresponding alarm thresholds.
  - `backend/app/realtime.py:100-130` implements only `DEVICE_OFFLINE`, `DEVICE_STALE`, and `INVERTER_EVENT`.
- Operational risk:
  - The HMI can show `Normal` while voltage/frequency/temperature conditions are degraded.
- Recommended fix:
  - Decide the Stage 4 contract explicitly: either label these alarms as future work or implement threshold evaluation with delay/debounce.

### 5. History API validates syntax but has no practical query bounds

- Severity: Medium
- Decision: Can defer for local-only Stage 4; harden before broader user exposure
- Evidence:
  - `backend/app/history.py:19-24` allows arbitrary digit counts for range and interval strings.
  - `backend/app/history.py:73-79` validates syntax then sends the query to Influx.
  - `backend/app/main.py:135-139` exposes these values directly as query parameters.
- Operational risk:
  - Very large lookbacks or tiny intervals can produce expensive Influx queries and tie up backend worker threads.
- Recommended fix:
  - Enforce max lookback, minimum interval, maximum point count, and query timeout/cancellation.

### 6. Remaining dependency reproducibility is weak after the frontend lockfile issue

- Severity: Medium
- Decision: Can defer partly, but lockfile must be fixed before Stage 4
- Evidence:
  - `backend/requirements.txt:1-8` is largely unpinned.
  - `backend/Dockerfile:1` uses floating `python:3.11-slim`.
  - `frontend/package.json:13-30` uses version ranges.
- Operational risk:
  - Clean rebuilds can resolve different dependency versions than the tested environment.
- Recommended fix:
  - Pin or lock backend dependencies, commit frontend lockfile, and consider digest-pinning production base images.

### 7. Health/logging contract is shallow

- Severity: Low
- Decision: Can defer to pre-release hardening
- Evidence:
  - `backend/app/main.py:159-161` always returns `{"status": "ok"}`.
  - `backend/app/config.py:36` defines `log_level`.
  - `docs/system_architecture.md:382` documents `LOG_LEVEL`.
  - `docs/system_architecture.md:398` requires JSON log fields.
- Operational risk:
  - Operators cannot distinguish a live process from degraded poller/realtime/Influx behavior; logs are harder to ingest.
- Recommended fix:
  - Add readiness checks and configure logging from `LOG_LEVEL`, preferably with structured JSON logs.

### 8. SDM byte/word-order config is ignored

- Severity: Low
- Decision: Can defer, but verify before commissioning
- Evidence:
  - `backend/device_config.yaml:18-19` defines `byte_order` and `word_order`.
  - `backend/app/modbus/register_map.py:24-32` stores only timeout and retries in `ModbusDefaults`.
  - `backend/app/modbus/register_map.py:93-95` loads only timeout and retries.
  - `backend/app/modbus/decoders.py:79-80` hardcodes big-endian float32 decoding.
- Operational risk:
  - If SDM630 is configured with different byte/word order, the field team cannot fix decoding by config only.
- Recommended fix:
  - Either remove unsupported knobs or implement configurable byte/word-order decoding with tests.

### 9. Backend Docker image hygiene: `COPY . .` with no `.dockerignore`

- Severity: Low
- Decision: Can defer
- Evidence:
  - `backend/Dockerfile:8` copies the whole backend directory.
  - Current backend directory contains `.pytest_cache`, `__pycache__`, and `tests`.
  - Current repo has no `backend/.dockerignore`.
- Operational risk:
  - Production image is larger and includes test/cache artifacts.
- Recommended fix:
  - Add `backend/.dockerignore` excluding caches, tests, and bytecode artifacts.

## 3. Rejected / Invalid Findings

### 1. Frontend dependency versions are nonexistent as a separate blocker

- Severity: Rejected as separate finding
- Decision: Reject / fold into lockfile and dependency reproducibility
- Evidence:
  - Version ranges are present at `frontend/package.json:13-30`.
- Reason:
  - The concrete repository problem is lack of a lockfile and reproducibility. Version-existence claims should be verified against the package registry before being treated as an independent blocker.

### 2. PVmet status enum is undefined

- Severity: Rejected
- Decision: Reject
- Evidence:
  - `backend/app/realtime.py:34-36` defines `Normal`, `Stale`, and `Offline`.
  - `docs/session-notes.md:124-125` records the Stage 3 decision.
  - `docs/device_register_map_v1_5.md:1324` maps `PVmet_Status` to `pvmet75.Status`.
- Reason:
  - The enum is sufficiently defined for Stage 4.

### 3. UTC timestamp is wrong because examples use `+07:00`

- Severity: Rejected
- Decision: Reject
- Evidence:
  - `backend/app/realtime.py:204` defaults payload time to UTC.
  - `backend/app/realtime.py:222` emits `_iso(now)`.
  - `backend/app/realtime.py:241-245` emits ISO timestamps with timezone.
  - `docs/device_register_map_v1_5.md:1357` shows an example timestamp with `+07:00`.
- Reason:
  - The doc line is an example, not a strict requirement that the wire format must use Asia/Saigon time.

### 4. Direct `app.state.*` access in route is a Stage 4 blocker

- Severity: Rejected
- Decision: Reject as blocker
- Evidence:
  - `backend/app/main.py:72` defines lifespan.
  - `backend/app/main.py:101-110` initializes `app.state`.
  - `backend/app/main.py:131` creates the app with lifespan.
  - `backend/app/main.py:141-142` reads `app.state.settings` and `app.state.query_api`.
- Reason:
  - This is acceptable for the current ASGI runtime path. It may affect isolated route tests, but it is not a concrete Stage 4 runtime blocker.

### 5. Influx healthcheck using `curl` is a current defect

- Severity: Rejected
- Decision: Reject as current defect
- Evidence:
  - `docker-compose.yml:17-18` uses `curl -f http://localhost:8086/ping`.
  - `docs/system_architecture.md:153` and `docs/system_architecture.md:337-338` describe the same healthcheck.
- Reason:
  - This is speculative future image drift, not a verified current repository defect.

### 6. Frontend Vite scaffold/stubs are backend defects

- Severity: Rejected
- Decision: Reject
- Evidence:
  - `frontend/src/App.tsx:21` and `frontend/src/App.tsx:46` are still Vite scaffold UI.
  - `frontend/src/hooks/useRealtimeData.ts:4-5` marks hook typing as Phase 2.
  - `docs/session-notes.md:22-24` records frontend scaffold/stubs as expected state before Stage 4.
- Reason:
  - Stage 4 is the frontend implementation stage, so scaffold UI is expected and not a pre-Stage-4 backend defect.

### 7. `WriteApi(SYNCHRONOUS)` performance concern as a separate finding

- Severity: Rejected as duplicate
- Decision: Reject / merge into Influx retry-cadence item
- Evidence:
  - `backend/app/main.py:88` creates `write_api` with `SYNCHRONOUS`.
  - `backend/app/influx_writer.py:107-109` wraps the sync write in `asyncio.to_thread()`.
- Reason:
  - The real operational issue is lack of decoupling/backoff and realtime-loop coupling, already tracked in Can Defer item 1.

## 4. Recommended Fix Batches

### Batch 1: Build and compose readiness

Fix:

- Frontend lockfile / package manager consistency.
- `.env` setup path.
- `VITE_BACKEND_URL` build-time/runtime config.

Verify:

- `docker compose config`
- `docker compose build frontend`
- Frontend container serves built app on port `3000`.

### Batch 2: Browser integration

Fix:

- Add FastAPI CORS for configured frontend origins, or implement a same-origin proxy.

Verify:

- From frontend origin, call `GET /api/history/power`.
- Confirm browser does not block REST due to CORS.
- Confirm Socket.IO still connects to `hmi:realtime`.

### Batch 3: Backend contract correctness

Fix:

- Add PVConn into `compute_inverter_status()`.
- Preserve and handle optional Modbus registers safely.

Verify:

- Add focused tests for PVConn disconnected status.
- Add focused tests for optional-register illegal-address behavior.
- Run backend tests.

### Batch 4: Test reproducibility

Fix:

- Add dev test dependencies and pytest async configuration.

Verify:

- On a clean environment, install runtime + dev deps.
- Run backend test suite.

### Batch 5: Operational hardening backlog

Fix:

- Influx retry/queue/backoff.
- `decode_acc32_scaled()` sentinel handling.
- SDM energy mode behavior.
- Alarm thresholds or explicit out-of-scope contract.
- History query bounds.
- Readiness/logging.
- SDM byte/word-order config support.
- Backend `.dockerignore`.

Verify:

- Targeted unit tests for each behavior.
- One Docker smoke test after build-path fixes.

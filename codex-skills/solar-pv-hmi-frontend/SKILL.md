---
name: solar-pv-hmi-frontend
description: Build, redesign, refactor, or review the frontend for the Solar PV HMI project at D:\tailieuhoctapki2\PBL4_WEB_TULAM3. Use when Codex works on the Vite + React + TypeScript HMI UI, Socket.IO hmi:realtime data, /api/history/power charts, dashboard components, SCADA/HMI layout, frontend/backend contract alignment, or real-device/simulation-safe UI behavior.
---

# Solar PV HMI Frontend

## Overview

Use this skill to create or change frontend code for this Solar PV HMI while preserving the backend data contract and the operational SCADA-style dashboard.

The frontend is not a marketing site. It is a real-time monitoring surface for inverters, SDM630, PVmet75, alarms, history, and system status.

## Workflow

1. Start from the current repo, not memory alone.
   Read these files before implementation: `frontend/package.json`, `frontend/src/types/hmi.ts`, `frontend/src/hooks/useRealtimeData.ts`, `frontend/src/hooks/useHistoryPower.ts`, `frontend/src/pages/Dashboard.tsx`, key files in `frontend/src/components/`, `frontend/src/hmi.css`, `backend/app/realtime.py`, `backend/app/history.py`, and `docker-compose.yml`.

2. Preserve the backend contract.
   Treat `frontend/src/types/hmi.ts` and `backend/app/realtime.py` as the live contract for `hmi:realtime`. Treat `backend/app/history.py` and `useHistoryPower.ts` as the contract for `/api/history/power`. Do not rename fields, invent statuses, or convert nulls to fake numbers unless the user explicitly asks for a mock/demo mode.

3. Build an HMI, not a landing page.
   Prioritize dense status scanning, process flow, alarms, trend history, device detail, and real operational states. Avoid oversized hero sections, decorative explanations, random demo values, and UI text that explains how the app works.

4. Fit the existing frontend shape.
   Keep page orchestration in `frontend/src/pages/Dashboard.tsx` unless a split is clearly needed. Put reusable UI in `frontend/src/components/`, data access in `frontend/src/hooks/`, shared contract types in `frontend/src/types/hmi.ts`, and shared styling in `frontend/src/hmi.css` unless the repo has been refactored.

5. Verify contract and build health.
   For frontend work, run `npm.cmd run lint` and `npm.cmd run build` from `frontend/` when dependencies are available. If runtime verification is allowed, use Docker Compose and verify `http://localhost:3000`, `http://localhost:8000/api/health`, Socket.IO updates, and history chart loading.

## References

- Read `references/project-contract.md` before implementing contract-sensitive UI, hooks, payload handling, charts, or real-device/simulation states.
- Read `references/ui-patterns.md` before redesigning layout, adding components, changing CSS, or creating a new frontend screen for this project.

## Hard Rules

- Do not use `Math.random()`, static fake telemetry, or frontend-only generated plant data in the production path.
- Do not break `VITE_BACKEND_URL`; Docker Compose currently builds the frontend with `VITE_BACKEND_URL` defaulting to `http://localhost:8000`.
- Render `null` telemetry as missing/unavailable (`--` or an equivalent empty state), not as zero.
- Keep status values compatible with the backend enums: inverter `Running | Standby | Fault | Offline`, PVmet `Normal | Stale | Offline`, system `Normal | Warning | Fault | Offline`.
- Keep trend history tied to `/api/history/power` fields `P_total` and `E_total`.
- If the user asks for a visual upgrade, improve clarity and industrial polish while keeping the first screen immediately usable as the HMI dashboard.

# UI Patterns Reference

## Product Shape

This is a Solar PV HMI dashboard for monitoring an actual plant-like system. The strongest first screen is the working dashboard itself:

- Header with plant/system status, alarm count, sample time, and clock.
- KPI strip for `P_total`, `E_total`, `System_Status`, and `Active_Alarm`.
- Process diagram showing PV array -> DC -> inverters -> AC -> SDM630 -> grid.
- Bottom panels for PVmet75 weather, system payload/status, alarms, and details.
- Modal or drill-down surfaces for inverter, meter, PVmet, and history details.

Do not replace this with a landing page, hero marketing section, or explanatory tutorial.

## Visual Direction

- Use a restrained industrial/SCADA look: dark surfaces, crisp borders, compact panels, strong status color semantics, and dense but readable values.
- Keep cards and panels at 8px radius or less unless the existing CSS changes.
- Use stable dimensions for process diagram nodes, KPI cards, icon buttons, status badges, charts, and modal grids so live data does not shift layout.
- Keep text small enough for dashboard surfaces. Hero-scale type does not belong inside compact HMI panels.
- Do not let labels or numbers overlap at desktop or mobile widths.
- Do not create decorative gradient orbs, bokeh blobs, or stock-style background art.

## Data Display

- Show real backend field names when useful for engineering clarity: `P_total`, `E_total`, `SDM630`, `PVmet75`, `INV1` to `INV4`.
- Format missing numeric values as `--`.
- Use units consistently:
  - Power: `kW`
  - Energy: `kWh`
  - Voltage: `V`
  - Current: `A`
  - Frequency: `Hz`
  - Irradiance: `W/m2`
  - Temperature: `C`
- Preserve locale-aware time formatting with `vi-VN` where current code already does it.

## Status Semantics

- Running/Normal: green or positive live state.
- Standby/Stale/Warning: yellow or muted caution state.
- Fault/Critical/Alarm: red fault state.
- Offline: gray/off state.
- Stale must not look identical to fully healthy data.

## Component Guidance

- `Dashboard.tsx`: page composition, connection state, modal state, cross-component orchestration.
- `KpiStrip.tsx`: top-level KPIs and history entry points.
- `ProcessDiagram.tsx`: primary operational flow; use it for device relationships, line states, and per-inverter status.
- `HistoryChart.tsx`: Recharts display for `/api/history/power`.
- `AlarmList.tsx`: visible alarm queue.
- `SystemStatusPanel.tsx`, `Sdm630Panel.tsx`, `Pvmet75Panel.tsx`, `InverterCard.tsx`: device/status-specific panels.
- `hmi.css`: shared visual system and layout. Split only when the stylesheet becomes hard to maintain and the user has authorized the refactor.

## Interaction Expectations

- Device tiles or KPI cards may open details/history when that makes monitoring faster.
- Buttons should use clear affordances and stable sizes.
- Connection states must be explicit: connecting, connected but waiting for first payload, connected with realtime data, error/offline.
- Avoid visible instructional copy about how to use the app unless the user specifically asks for training/help content.

## Implementation Guardrails

- Prefer existing React + TypeScript patterns over adding state libraries or UI kits.
- Do not add a new charting library while Recharts is already installed and working.
- Do not add a mock-data layer into production hooks.
- Keep CSS class naming compatible with the existing `hmi-*` convention.
- If new fields are needed, first verify backend payload generation and update types/hooks/components together.

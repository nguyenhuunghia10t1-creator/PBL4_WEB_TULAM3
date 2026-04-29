"""InfluxDB write path — runs off a built realtime payload.

Schema follows ``docs/system_architecture.md`` §7. Critical contracts:

* ``None`` fields are *omitted entirely* — never write ``field=null``.
  The doc requires this so gap-fill queries return last-written values.
* ``weather`` measurement carries only the ``Irradiance`` alias; raw
  ``Irradiance_GHI``/``Irradiance_POA`` must NOT leak into InfluxDB.
  (The payload builder already filters; this module never touches raw
  values.)
* Failures (timeouts, ApiException, write back-pressure) are caught and
  logged at WARNING — they must NEVER propagate to the realtime emit loop.
* Synchronous ``WriteApi.write()`` is wrapped in ``asyncio.to_thread()``.
"""
from __future__ import annotations

import asyncio
import logging
from typing import Any

from influxdb_client import Point

_LOG = logging.getLogger(__name__)

_INVERTER_FIELDS = ("Pac", "Uac", "Iac", "Udc", "Idc", "Freq", "Energy")
_GRID_FIELDS = (
    "U_L1", "U_L2", "U_L3",
    "I_L1", "I_L2", "I_L3",
    "P_L1", "P_L2", "P_L3",
    "P_Total", "Freq", "PF", "E_Total",
)
_WEATHER_FIELDS = ("Irradiance", "Ambient_Temp", "Module_Temp")


def build_points(payload: dict[str, Any]) -> list[Point]:
    """Convert a realtime payload dict to a list of InfluxDB ``Point``s.

    None-valued fields are skipped per §7. Returns an empty list if the
    payload is empty or has no writeable values.
    """
    points: list[Point] = []

    # measurement: inverter (one point per INVx)
    for inv_id, inv in (payload.get("inverters") or {}).items():
        p = Point("inverter").tag("device_id", inv_id)
        wrote_any = _add_float_fields(p, inv, _INVERTER_FIELDS)
        status = inv.get("Status")
        if isinstance(status, str):
            p.field("Status", status)
            wrote_any = True
        if wrote_any:
            points.append(p)

    # measurement: grid
    sdm = payload.get("sdm630") or {}
    p_grid = Point("grid")
    if _add_float_fields(p_grid, sdm, _GRID_FIELDS):
        points.append(p_grid)

    # measurement: weather  (NEVER GHI/POA raw — only alias `Irradiance`)
    pvmet = payload.get("pvmet75") or {}
    p_weather = Point("weather")
    if _add_float_fields(p_weather, pvmet, _WEATHER_FIELDS):
        points.append(p_weather)

    # measurement: kpi
    kpi = payload.get("kpi") or {}
    p_kpi = Point("kpi")
    wrote_any = _add_float_fields(p_kpi, kpi, ("P_total", "E_total"))
    sys_status = kpi.get("System_Status")
    if isinstance(sys_status, str):
        p_kpi.field("System_Status", sys_status)
        wrote_any = True
    if wrote_any:
        points.append(p_kpi)

    return points


def _add_float_fields(
    point: Point, source: dict[str, Any], keys: tuple[str, ...]
) -> bool:
    wrote = False
    for k in keys:
        v = source.get(k)
        if v is None:
            continue
        try:
            point.field(k, float(v))
            wrote = True
        except (TypeError, ValueError):
            _LOG.debug("skipping non-numeric field %s=%r", k, v)
    return wrote


async def write_snapshot(
    write_api: Any,
    payload: dict[str, Any],
    bucket: str,
    org: str,
) -> None:
    """Build points from ``payload`` and write to InfluxDB. Never raises."""
    points = build_points(payload)
    if not points:
        return
    try:
        await asyncio.to_thread(
            write_api.write, bucket=bucket, org=org, record=points
        )
    except Exception as exc:  # noqa: BLE001
        _LOG.warning("InfluxDB write failed: %s", exc)

"""REST endpoint helper: time-bucketed P_total / E_total history.

Used by ``GET /api/history/power``. Inputs are user-supplied so they are
regex-validated before interpolation into a Flux query — anything that
doesn't fit a narrow shape is rejected with ``ValueError``.

The synchronous ``QueryApi.query()`` is wrapped in ``asyncio.to_thread()``.
"""
from __future__ import annotations

import asyncio
import logging
import re
from typing import Any

_LOG = logging.getLogger(__name__)

# Accept Flux duration shorthand (``-24h``, ``2h``), ``now()``, or RFC3339 UTC.
_RANGE_RE = re.compile(
    r"^(?:-?\d+[smhdwMy])$"
    r"|^now\(\)$"
    r"|^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z$"
)
_INTERVAL_RE = re.compile(r"^\d+[smhdw]$")


def validate_range(value: str, *, field: str) -> str:
    if not isinstance(value, str) or not _RANGE_RE.match(value):
        raise ValueError(
            f"invalid {field}={value!r}: expected Flux duration "
            "(e.g. '-24h'), 'now()', or RFC3339 UTC"
        )
    return value


def validate_interval(value: str) -> str:
    if not isinstance(value, str) or not _INTERVAL_RE.match(value):
        raise ValueError(
            f"invalid interval={value!r}: expected '<int><s|m|h|d|w>' "
            "(e.g. '1h')"
        )
    return value


def build_flux_query(
    start: str, end: str, interval: str, bucket: str
) -> str:
    """Compose the Flux query. Caller must validate all string inputs."""
    return (
        f'from(bucket: "{bucket}")\n'
        f"  |> range(start: {start}, stop: {end})\n"
        f'  |> filter(fn: (r) => r["_measurement"] == "kpi")\n'
        f'  |> filter(fn: (r) => r["_field"] == "P_total" '
        f'or r["_field"] == "E_total")\n'
        f"  |> aggregateWindow(every: {interval}, fn: mean, "
        f"createEmpty: true)\n"
        f'  |> pivot(rowKey: ["_time"], columnKey: ["_field"], '
        f'valueColumn: "_value")\n'
        f'  |> keep(columns: ["_time", "P_total", "E_total"])'
    )


async def query_power_history(
    query_api: Any,
    *,
    start: str,
    end: str,
    interval: str,
    bucket: str,
    org: str,
) -> list[dict]:
    """Return ``[{"time": iso, "P_total": float|None, "E_total": float|None}]``."""
    validate_range(start, field="start")
    validate_range(end, field="end")
    validate_interval(interval)

    flux = build_flux_query(start, end, interval, bucket)

    tables = await asyncio.to_thread(query_api.query, flux, org=org)
    points: list[dict] = []
    for table in tables or []:
        for record in table.records:
            time_obj = record.get_time()
            time_iso = time_obj.isoformat() if time_obj is not None else None
            values = record.values
            points.append(
                {
                    "time": time_iso,
                    "P_total": _coerce(values.get("P_total")),
                    "E_total": _coerce(values.get("E_total")),
                }
            )
    points.sort(key=lambda p: p["time"] or "")
    return points


def _coerce(v: Any) -> float | None:
    if v is None:
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None

"""Tests for backend/app/influx_writer.py — Step 3.3."""
from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from app.influx_writer import build_points, write_snapshot


def _full_payload() -> dict:
    return {
        "timestamp": "2026-04-29T10:00:00+00:00",
        "kpi": {
            "P_total": 12.0,
            "E_total": 5000.0,
            "System_Status": "Normal",
            "Active_Alarm": None,
        },
        "inverters": {
            "INV1": {
                "Status": "Running",
                "Pac": 3.0, "Uac": 230.0, "Iac": 4.0,
                "Udc": 400.0, "Idc": 3.0, "Freq": 50.0,
                "Energy": 100.0,
                "Alarm": None,
                "last_update_at": "2026-04-29T10:00:00+00:00",
            },
            "INV4": {
                "Status": "Standby",
                "Pac": None, "Uac": None, "Iac": None,
                "Udc": None, "Idc": None, "Freq": None,
                "Energy": None, "Alarm": None,
                "last_update_at": None,
            },
        },
        "sdm630": {
            "U_L1": 230.0, "U_L2": 230.0, "U_L3": 230.0,
            "I_L1": 4.0, "I_L2": 4.0, "I_L3": 4.0,
            "P_L1": 3.0, "P_L2": 3.0, "P_L3": 4.0,
            "P_Total": 10.0, "E_Total": 5000.0,
            "Freq": 50.0, "PF": 0.99,
            "last_update_at": "2026-04-29T10:00:00+00:00",
        },
        "pvmet75": {
            "Irradiance": 850.0,
            "Ambient_Temp": 30.0,
            "Module_Temp": 50.0,
            "Status": "Normal",
            "last_update_at": "2026-04-29T10:00:00+00:00",
        },
        "alarms": [],
    }


# ---------------------------------------------------------------------------
# build_points — schema + None handling
# ---------------------------------------------------------------------------

def test_inverter_point_has_device_id_tag() -> None:
    payload = _full_payload()
    points = build_points(payload)
    inv_lines = [
        p.to_line_protocol() for p in points
        if p.to_line_protocol().startswith("inverter,")
    ]
    assert any("device_id=INV1" in line for line in inv_lines)


def test_skip_none_fields_in_inverter() -> None:
    """An offline inverter (all-None numeric) must produce no inverter point
    OR a point with only the Status field — not a point with null fields."""
    payload = _full_payload()
    points = build_points(payload)
    # INV4 has all numeric fields None; only Status="Standby" is set.
    inv4_lines = [
        p.to_line_protocol() for p in points
        if "device_id=INV4" in p.to_line_protocol()
    ]
    # Either zero points (if Status alone was discarded) or one point with Status only.
    if inv4_lines:
        line = inv4_lines[0]
        # No numeric fields appear.
        for f in ("Pac=", "Uac=", "Iac=", "Udc=", "Idc=", "Freq=", "Energy="):
            assert f not in line, f"unexpected None field {f} in {line}"
        # Status string must be present since it's not None.
        assert "Status=" in line


def test_grid_point_skips_none_fields() -> None:
    payload = _full_payload()
    payload["sdm630"]["P_L3"] = None  # selectively remove one field
    points = build_points(payload)
    grid_lines = [
        p.to_line_protocol() for p in points
        if p.to_line_protocol().startswith("grid ")
    ]
    assert grid_lines, "grid point should still be written"
    line = grid_lines[0]
    assert "P_L3=" not in line
    assert "P_Total=" in line


def test_weather_never_writes_ghi_or_poa() -> None:
    """Even if someone hand-crafts GHI/POA into payload, writer must not pass them."""
    payload = _full_payload()
    payload["pvmet75"]["Irradiance_GHI"] = 700.0  # type: ignore[index]
    payload["pvmet75"]["Irradiance_POA"] = 850.0  # type: ignore[index]
    points = build_points(payload)
    weather_lines = [
        p.to_line_protocol() for p in points
        if p.to_line_protocol().startswith("weather ")
    ]
    assert weather_lines
    line = weather_lines[0]
    assert "Irradiance_GHI" not in line
    assert "Irradiance_POA" not in line
    assert "Irradiance=" in line  # alias is written


def test_kpi_point_includes_system_status_string() -> None:
    payload = _full_payload()
    points = build_points(payload)
    kpi_lines = [
        p.to_line_protocol() for p in points
        if p.to_line_protocol().startswith("kpi ")
    ]
    assert kpi_lines
    line = kpi_lines[0]
    assert "P_total=12" in line
    assert 'System_Status="Normal"' in line


def test_empty_payload_returns_no_points() -> None:
    assert build_points({}) == []


def test_kpi_with_all_none_numeric_omits_those_fields() -> None:
    payload = _full_payload()
    payload["kpi"]["P_total"] = None
    payload["kpi"]["E_total"] = None
    points = build_points(payload)
    kpi_lines = [
        p.to_line_protocol() for p in points
        if p.to_line_protocol().startswith("kpi ")
    ]
    # Still get a kpi point because System_Status string is set.
    assert len(kpi_lines) == 1
    assert "P_total" not in kpi_lines[0]
    assert "E_total" not in kpi_lines[0]


# ---------------------------------------------------------------------------
# write_snapshot — never raises
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_write_snapshot_calls_write_api() -> None:
    write_api = MagicMock()
    payload = _full_payload()
    await write_snapshot(write_api, payload, "buck", "org")
    write_api.write.assert_called_once()
    kwargs = write_api.write.call_args.kwargs
    assert kwargs["bucket"] == "buck"
    assert kwargs["org"] == "org"
    assert isinstance(kwargs["record"], list)
    assert len(kwargs["record"]) >= 1


@pytest.mark.asyncio
async def test_write_snapshot_swallows_exceptions() -> None:
    write_api = MagicMock()
    write_api.write.side_effect = RuntimeError("influx down")
    payload = _full_payload()
    # Must not raise.
    await write_snapshot(write_api, payload, "buck", "org")


@pytest.mark.asyncio
async def test_write_snapshot_skips_call_when_no_points() -> None:
    write_api = MagicMock()
    await write_snapshot(write_api, {}, "buck", "org")
    write_api.write.assert_not_called()

"""Tests for backend/app/realtime.py — Step 3.2."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from app.modbus.device_status import (
    STATUS_OFFLINE,
    STATUS_RUNNING,
    STATUS_STALE,
    DeviceState,
)
from app.modbus.register_map import load_config
from app.realtime import (
    INVERTER_STATUS_FAULT,
    INVERTER_STATUS_OFFLINE,
    INVERTER_STATUS_RUNNING,
    INVERTER_STATUS_STANDBY,
    PVMET_STATUS_NORMAL,
    PVMET_STATUS_OFFLINE,
    PVMET_STATUS_STALE,
    SYSTEM_STATUS_FAULT,
    SYSTEM_STATUS_NORMAL,
    SYSTEM_STATUS_OFFLINE,
    SYSTEM_STATUS_WARNING,
    Alarm,
    build_payload,
    compute_active_alarm,
    compute_inverter_status,
    compute_kpi,
    compute_pvmet_status,
    compute_system_status,
    evaluate_alarms,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
REAL_YAML = REPO_ROOT / "backend" / "device_config.yaml"

ALLOWED_INVERTER_STATUS = {
    INVERTER_STATUS_RUNNING,
    INVERTER_STATUS_STANDBY,
    INVERTER_STATUS_FAULT,
    INVERTER_STATUS_OFFLINE,
}
ALLOWED_SYSTEM_STATUS = {
    SYSTEM_STATUS_NORMAL,
    SYSTEM_STATUS_WARNING,
    SYSTEM_STATUS_FAULT,
    SYSTEM_STATUS_OFFLINE,
}
ALLOWED_PVMET_STATUS = {
    PVMET_STATUS_NORMAL,
    PVMET_STATUS_STALE,
    PVMET_STATUS_OFFLINE,
}


@pytest.fixture
def devices():
    return load_config(REAL_YAML)


@pytest.fixture
def t0() -> datetime:
    return datetime(2026, 4, 29, 10, 0, 0, tzinfo=timezone.utc)


def _running_state(
    device_id: str,
    tags: dict[str, float | None],
    *,
    last_update: datetime,
    polling_interval_ms: int = 2000,
) -> DeviceState:
    expected = tuple(tags.keys())
    return DeviceState(
        device_id=device_id,
        polling_interval_ms=polling_interval_ms,
        last_successful_poll_at=last_update,
        last_update_at=last_update,
        comm_status=STATUS_RUNNING,
        expected_tags=expected,
        tags=dict(tags),
    )


def _offline_state(device_id: str, expected_tags: list[str]) -> DeviceState:
    return DeviceState(
        device_id=device_id,
        polling_interval_ms=2000,
        comm_status=STATUS_OFFLINE,
        expected_tags=tuple(expected_tags),
        tags={t: None for t in expected_tags},
    )


def _stale_state(
    device_id: str,
    tags: dict[str, float | None],
    *,
    last_update: datetime,
) -> DeviceState:
    return DeviceState(
        device_id=device_id,
        polling_interval_ms=2000,
        last_successful_poll_at=last_update,
        last_update_at=last_update,
        comm_status=STATUS_STALE,
        stale=True,
        expected_tags=tuple(tags.keys()),
        tags=dict(tags),
    )


# ---------------------------------------------------------------------------
# Payload root + structure
# ---------------------------------------------------------------------------

def test_payload_root_keys(devices, t0) -> None:
    states = {d.id: _offline_state(d.id, [r.tag for r in d.register_group.registers]) for d in devices}
    payload = build_payload(states, devices, now=t0)
    assert set(payload) == {
        "timestamp", "kpi", "inverters", "sdm630", "pvmet75", "alarms",
    }


def test_inverters_is_dict_keyed_by_id(devices, t0) -> None:
    states = {d.id: _offline_state(d.id, [r.tag for r in d.register_group.registers]) for d in devices}
    payload = build_payload(states, devices, now=t0)
    assert isinstance(payload["inverters"], dict)
    assert set(payload["inverters"].keys()) == {"INV1", "INV2", "INV3", "INV4"}


def test_offline_device_emits_null_values(devices, t0) -> None:
    states = {}
    for d in devices:
        states[d.id] = _offline_state(
            d.id, [r.tag for r in d.register_group.registers]
        )
    payload = build_payload(states, devices, now=t0)
    inv1 = payload["inverters"]["INV1"]
    assert inv1["Status"] == INVERTER_STATUS_OFFLINE
    assert inv1["Pac"] is None
    assert inv1["Uac"] is None
    assert inv1["Alarm"] is None
    assert payload["sdm630"]["P_Total"] is None
    assert payload["pvmet75"]["Irradiance"] is None
    assert payload["pvmet75"]["Status"] == PVMET_STATUS_OFFLINE


# ---------------------------------------------------------------------------
# KPI formulas — must NOT double count INV1/INV2/INV3
# ---------------------------------------------------------------------------

def test_p_total_does_not_double_count_inv1_to_inv3(devices, t0) -> None:
    states = {
        "INV1": _running_state("INV1", {
            "INV1_Pac": 1.0, "INV1_Uac": 230, "INV1_Iac": 4,
            "INV1_Udc": 400, "INV1_Idc": 3, "INV1_Freq": 50,
            "INV1_Energy": 100, "INV1_Alarm": 0,
            "INV1_PVConn": 1, "INV1_Pdc_MPPT1": 1.0,
        }, last_update=t0),
        "INV2": _running_state("INV2", {
            "INV2_Pac": 1.0, "INV2_Uac": 230, "INV2_Iac": 4,
            "INV2_Udc": 400, "INV2_Idc": 3, "INV2_Freq": 50,
            "INV2_Energy": 100, "INV2_Alarm": 0,
            "INV2_PVConn": 1, "INV2_Pdc_MPPT1": 1.0,
        }, last_update=t0),
        "INV3": _running_state("INV3", {
            "INV3_Pac": 1.0, "INV3_Uac": 230, "INV3_Iac": 4,
            "INV3_Udc": 400, "INV3_Idc": 3, "INV3_Freq": 50,
            "INV3_Energy": 100, "INV3_Alarm": 0,
            "INV3_PVConn": 1, "INV3_Pdc_MPPT1": 1.0,
        }, last_update=t0),
        "INV4": _running_state("INV4", {
            "INV4_Pac": 2.0, "INV4_Uac": 230, "INV4_Iac": 8,
            "INV4_Udc": 400, "INV4_Idc": 6, "INV4_Freq": 50,
            "INV4_Energy": 200, "INV4_Alarm": 0,
            "INV4_PVConn": 1, "INV4_Pdc_MPPT1": 2.0,
        }, last_update=t0),
        "SDM630": _running_state("SDM630", {
            "SDM_P_Total": 10.0, "SDM_E_Total": 1000.0,
            "SDM_U_L1": 230, "SDM_U_L2": 230, "SDM_U_L3": 230,
            "SDM_I_L1": 4, "SDM_I_L2": 4, "SDM_I_L3": 4,
            "SDM_P_L1": 3, "SDM_P_L2": 3, "SDM_P_L3": 4,
            "SDM_PF": 0.99, "SDM_Freq": 50,
            "SDM_E_Import": 1000.0, "SDM_E_Export": 0.0,
        }, last_update=t0),
        "PVmet75": _running_state("PVmet75", {
            "PVmet_Ambient_Temp": 30.0,
            "PVmet_Irradiance_GHI": 700.0,
            "PVmet_Irradiance_POA": 800.0,
            "PVmet_Module_Temp": 50.0,
        }, last_update=t0, polling_interval_ms=5000),
    }
    payload = build_payload(states, devices, now=t0)
    assert payload["kpi"]["P_total"] == pytest.approx(12.0)


def test_e_total_combines_sdm_and_inv4(devices, t0) -> None:
    states = {
        "SDM630": _running_state("SDM630", {
            "SDM_P_Total": 0, "SDM_E_Total": 5000.0,
            "SDM_U_L1": 230, "SDM_U_L2": 230, "SDM_U_L3": 230,
            "SDM_I_L1": 0, "SDM_I_L2": 0, "SDM_I_L3": 0,
            "SDM_P_L1": 0, "SDM_P_L2": 0, "SDM_P_L3": 0,
            "SDM_PF": 0.99, "SDM_Freq": 50,
            "SDM_E_Import": 5000.0, "SDM_E_Export": 0.0,
        }, last_update=t0),
        "INV4": _running_state("INV4", {
            "INV4_Pac": 0, "INV4_Energy": 1234.5,
            "INV4_Uac": 230, "INV4_Iac": 0,
            "INV4_Udc": 400, "INV4_Idc": 0, "INV4_Freq": 50,
            "INV4_Alarm": 0, "INV4_PVConn": 1, "INV4_Pdc_MPPT1": 0,
        }, last_update=t0),
    }
    payload = build_payload(states, devices, now=t0)
    assert payload["kpi"]["E_total"] == pytest.approx(6234.5)


def test_p_total_none_when_either_input_none(devices, t0) -> None:
    inv4 = _offline_state("INV4", ["INV4_Pac", "INV4_Energy"])
    sdm = _running_state("SDM630", {
        "SDM_P_Total": 5.0, "SDM_E_Total": 100.0,
    }, last_update=t0)
    payload = build_payload({"INV4": inv4, "SDM630": sdm}, devices, now=t0)
    assert payload["kpi"]["P_total"] is None
    assert payload["kpi"]["E_total"] is None


# ---------------------------------------------------------------------------
# PVmet alias — never emit raw GHI/POA
# ---------------------------------------------------------------------------

def test_pvmet_alias_poa(devices, t0) -> None:
    states = {
        "PVmet75": _running_state("PVmet75", {
            "PVmet_Irradiance_POA": 850.0,
            "PVmet_Irradiance_GHI": 700.0,
            "PVmet_Ambient_Temp": 30.0,
            "PVmet_Module_Temp": 50.0,
        }, last_update=t0, polling_interval_ms=5000),
    }
    payload = build_payload(states, devices, now=t0)
    pvmet = payload["pvmet75"]
    assert pvmet["Irradiance"] == 850.0
    assert "Irradiance_POA" not in pvmet
    assert "Irradiance_GHI" not in pvmet


def test_pvmet_alias_ghi_when_configured(devices, t0, tmp_path: Path) -> None:
    """When irradiance_source='ghi', emit GHI value as Irradiance."""
    # Synthesize a device with ghi source.
    from dataclasses import replace
    pvmet_dev = next(d for d in devices if d.id == "PVmet75")
    ghi_extras = dict(pvmet_dev.extras)
    ghi_extras["irradiance_source"] = "ghi"
    pvmet_ghi = replace(pvmet_dev, extras=ghi_extras)
    new_devices = [d if d.id != "PVmet75" else pvmet_ghi for d in devices]

    states = {
        "PVmet75": _running_state("PVmet75", {
            "PVmet_Irradiance_POA": 850.0,
            "PVmet_Irradiance_GHI": 700.0,
            "PVmet_Ambient_Temp": 30.0,
            "PVmet_Module_Temp": 50.0,
        }, last_update=t0, polling_interval_ms=5000),
    }
    payload = build_payload(states, new_devices, now=t0)
    assert payload["pvmet75"]["Irradiance"] == 700.0


# ---------------------------------------------------------------------------
# Inverter status enum
# ---------------------------------------------------------------------------

def test_inverter_status_offline_when_comm_offline() -> None:
    s = _offline_state("INV1", ["INV1_Pac", "INV1_Alarm"])
    assert compute_inverter_status(s) == INVERTER_STATUS_OFFLINE


def test_inverter_status_fault_when_alarm_nonzero(t0) -> None:
    s = _running_state("INV1", {
        "INV1_Pac": 3.0, "INV1_Alarm": 0x00000001,
    }, last_update=t0)
    assert compute_inverter_status(s) == INVERTER_STATUS_FAULT


def test_inverter_status_standby_when_pac_zero(t0) -> None:
    s = _running_state("INV1", {
        "INV1_Pac": 0.0, "INV1_Alarm": 0,
    }, last_update=t0)
    assert compute_inverter_status(s) == INVERTER_STATUS_STANDBY


def test_inverter_status_running_when_pac_positive(t0) -> None:
    s = _running_state("INV1", {
        "INV1_Pac": 3.5, "INV1_Alarm": 0,
    }, last_update=t0)
    assert compute_inverter_status(s) == INVERTER_STATUS_RUNNING


def test_inverter_status_only_uses_documented_enum_values(devices, t0) -> None:
    """No invented values like 'Stale' or 'Warning' — must match doc §5.2."""
    # All possible comm_status × alarm × Pac × PVConn combinations should still
    # produce one of the 4 documented values.
    cases = [
        _offline_state("INV1", ["INV1_Pac", "INV1_Alarm"]),
        _stale_state("INV1", {"INV1_Pac": 0.0, "INV1_Alarm": 0}, last_update=t0),
        _stale_state("INV1", {"INV1_Pac": 5.0, "INV1_Alarm": 0}, last_update=t0),
        _running_state("INV1", {"INV1_Pac": None, "INV1_Alarm": None}, last_update=t0),
        _running_state("INV1", {"INV1_Pac": 0.0, "INV1_Alarm": 0}, last_update=t0),
        _running_state("INV1", {"INV1_Pac": 3.0, "INV1_Alarm": 0}, last_update=t0),
        _running_state("INV1", {"INV1_Pac": 3.0, "INV1_Alarm": 5}, last_update=t0),
        # PVConn cases
        _running_state("INV1", {"INV1_Pac": 5.0, "INV1_Alarm": 0, "INV1_PVConn": 0}, last_update=t0),
        _running_state("INV1", {"INV1_Pac": 5.0, "INV1_Alarm": 0, "INV1_PVConn": 1}, last_update=t0),
    ]
    for s in cases:
        assert compute_inverter_status(s) in ALLOWED_INVERTER_STATUS


# ---------------------------------------------------------------------------
# INVx_Status — PVConn (Fix #5: PVConn disconnect must produce Fault)
# ---------------------------------------------------------------------------

def test_inverter_status_fault_when_pvconn_disconnected(t0) -> None:
    """PVConn == 0 (disconnected) must produce Fault regardless of Pac value."""
    s = _running_state("INV1", {
        "INV1_Pac": 5.0, "INV1_Alarm": 0, "INV1_PVConn": 0,
    }, last_update=t0)
    assert compute_inverter_status(s) == INVERTER_STATUS_FAULT


def test_inverter_status_fault_pvconn_disconnected_overrides_pac(t0) -> None:
    """PVConn disconnect takes priority over high Pac — doc §5.2 Fault condition."""
    s = _running_state("INV1", {
        "INV1_Pac": 10.0, "INV1_Alarm": 0, "INV1_PVConn": 0,
    }, last_update=t0)
    assert compute_inverter_status(s) == INVERTER_STATUS_FAULT


def test_inverter_status_running_when_pvconn_connected(t0) -> None:
    s = _running_state("INV1", {
        "INV1_Pac": 3.5, "INV1_Alarm": 0, "INV1_PVConn": 1,
    }, last_update=t0)
    assert compute_inverter_status(s) == INVERTER_STATUS_RUNNING


def test_inverter_status_pvconn_none_falls_through_to_pac_logic(t0) -> None:
    """Absent PVConn tag (None) must not block Running/Standby status."""
    s = _running_state("INV1", {"INV1_Pac": 3.5, "INV1_Alarm": 0}, last_update=t0)
    assert compute_inverter_status(s) == INVERTER_STATUS_RUNNING


def test_inverter_status_standby_when_pvconn_connected_pac_zero(t0) -> None:
    s = _running_state("INV1", {
        "INV1_Pac": 0.0, "INV1_Alarm": 0, "INV1_PVConn": 1,
    }, last_update=t0)
    assert compute_inverter_status(s) == INVERTER_STATUS_STANDBY


def test_inverter_status_fault_alarm_wins_over_connected_pvconn(t0) -> None:
    """Alarm != 0 still produces Fault even when PVConn == 1."""
    s = _running_state("INV1", {
        "INV1_Pac": 5.0, "INV1_Alarm": 0x00000001, "INV1_PVConn": 1,
    }, last_update=t0)
    assert compute_inverter_status(s) == INVERTER_STATUS_FAULT


def test_inverter_status_pvconn_disconnected_stale_comm(t0) -> None:
    """PVConn disconnect on a stale device must still show Fault, not Offline."""
    s = _stale_state("INV1", {
        "INV1_Pac": 5.0, "INV1_Alarm": 0, "INV1_PVConn": 0,
    }, last_update=t0)
    assert compute_inverter_status(s) == INVERTER_STATUS_FAULT


def test_inverter_status_offline_wins_over_pvconn_disconnect() -> None:
    """comm_status == Offline always returns Offline regardless of PVConn."""
    s = _offline_state("INV1", ["INV1_Pac", "INV1_Alarm", "INV1_PVConn"])
    # offline state has all tags as None, so PVConn is None
    assert compute_inverter_status(s) == INVERTER_STATUS_OFFLINE


# ---------------------------------------------------------------------------
# PVmet status enum
# ---------------------------------------------------------------------------

def test_pvmet_status_normal_when_running(t0) -> None:
    s = _running_state("PVmet75", {
        "PVmet_Irradiance_POA": 800,
    }, last_update=t0, polling_interval_ms=5000)
    assert compute_pvmet_status(s) == PVMET_STATUS_NORMAL


def test_pvmet_status_stale_when_comm_stale(t0) -> None:
    s = _stale_state(
        "PVmet75", {"PVmet_Irradiance_POA": 800}, last_update=t0
    )
    assert compute_pvmet_status(s) == PVMET_STATUS_STALE


def test_pvmet_status_offline_when_comm_offline() -> None:
    s = _offline_state("PVmet75", ["PVmet_Irradiance_POA"])
    assert compute_pvmet_status(s) == PVMET_STATUS_OFFLINE


# ---------------------------------------------------------------------------
# Alarm engine
# ---------------------------------------------------------------------------

def test_evaluate_alarms_includes_device_offline(t0) -> None:
    states = {"INV1": _offline_state("INV1", ["INV1_Pac", "INV1_Alarm"])}
    alarms = evaluate_alarms(states)
    codes = [a.code for a in alarms]
    assert "DEVICE_OFFLINE" in codes
    fault = next(a for a in alarms if a.code == "DEVICE_OFFLINE")
    assert fault.severity == "Fault"
    assert fault.device_id == "INV1"


def test_evaluate_alarms_includes_device_stale(t0) -> None:
    states = {
        "INV1": _stale_state(
            "INV1", {"INV1_Pac": 3.0, "INV1_Alarm": 0}, last_update=t0
        )
    }
    alarms = evaluate_alarms(states)
    codes = [a.code for a in alarms]
    assert "DEVICE_STALE" in codes
    stale = next(a for a in alarms if a.code == "DEVICE_STALE")
    assert stale.severity == "Warning"


def test_evaluate_alarms_includes_inverter_event(t0) -> None:
    states = {
        "INV2": _running_state(
            "INV2",
            {"INV2_Pac": 1.0, "INV2_Alarm": 0x00000003},
            last_update=t0,
        )
    }
    alarms = evaluate_alarms(states)
    invs = [a for a in alarms if a.code == "INVERTER_EVENT"]
    assert len(invs) == 1
    assert "0x00000003" in invs[0].message


def test_evaluate_alarms_no_inverter_event_when_offline() -> None:
    """Offline devices must not raise INVERTER_EVENT (Alarm tag is None)."""
    states = {
        "INV1": _offline_state("INV1", ["INV1_Pac", "INV1_Alarm"]),
    }
    alarms = evaluate_alarms(states)
    assert all(a.code != "INVERTER_EVENT" for a in alarms)


# ---------------------------------------------------------------------------
# System_Status cascade
# ---------------------------------------------------------------------------

def test_system_status_normal_when_all_running(t0) -> None:
    states = {
        "INV1": _running_state(
            "INV1", {"INV1_Pac": 3.0, "INV1_Alarm": 0}, last_update=t0
        ),
    }
    alarms: list[Alarm] = []
    assert compute_system_status(states, alarms) == SYSTEM_STATUS_NORMAL


def test_system_status_warning_when_any_stale(t0) -> None:
    states = {
        "INV1": _stale_state(
            "INV1", {"INV1_Pac": 3.0, "INV1_Alarm": 0}, last_update=t0
        ),
    }
    alarms = evaluate_alarms(states)
    assert compute_system_status(states, alarms) == SYSTEM_STATUS_WARNING


def test_system_status_fault_when_any_offline(t0) -> None:
    states = {
        "INV1": _offline_state("INV1", ["INV1_Pac"]),
        "INV2": _running_state(
            "INV2", {"INV2_Pac": 1.0, "INV2_Alarm": 0}, last_update=t0
        ),
    }
    alarms = evaluate_alarms(states)
    assert compute_system_status(states, alarms) == SYSTEM_STATUS_FAULT


def test_system_status_offline_when_all_offline() -> None:
    states = {
        "INV1": _offline_state("INV1", ["INV1_Pac"]),
        "INV2": _offline_state("INV2", ["INV2_Pac"]),
    }
    alarms = evaluate_alarms(states)
    assert compute_system_status(states, alarms) == SYSTEM_STATUS_OFFLINE


def test_system_status_enum_values_only(t0) -> None:
    """Sweep states; result must always be one of the 4 documented values."""
    cases = [
        # all running, no alarms
        ({"INV1": _running_state(
            "INV1", {"INV1_Pac": 3.0, "INV1_Alarm": 0}, last_update=t0
        )}, []),
        # stale → Warning
        ({"INV1": _stale_state(
            "INV1", {"INV1_Pac": 3.0, "INV1_Alarm": 0}, last_update=t0
        )}, None),
        # offline → Fault
        ({"INV1": _offline_state("INV1", ["INV1_Pac"]),
          "INV2": _running_state(
              "INV2", {"INV2_Pac": 1.0, "INV2_Alarm": 0}, last_update=t0
          )}, None),
        # all offline
        ({"INV1": _offline_state("INV1", ["INV1_Pac"])}, None),
    ]
    for states, alarms in cases:
        a = alarms if alarms is not None else evaluate_alarms(states)
        result = compute_system_status(states, a)
        assert result in ALLOWED_SYSTEM_STATUS, f"got {result!r}"


# ---------------------------------------------------------------------------
# Active_Alarm
# ---------------------------------------------------------------------------

def test_active_alarm_picks_highest_severity(t0) -> None:
    states = {
        "INV1": _stale_state(
            "INV1", {"INV1_Pac": 3.0, "INV1_Alarm": 0}, last_update=t0
        ),
        "INV2": _offline_state("INV2", ["INV2_Pac"]),
    }
    alarms = evaluate_alarms(states)
    msg = compute_active_alarm(alarms)
    # Fault from DEVICE_OFFLINE outranks Warning from DEVICE_STALE.
    assert msg is not None
    assert "INV2" in msg
    assert "offline" in msg.lower()


def test_active_alarm_none_when_no_alarms() -> None:
    assert compute_active_alarm([]) is None


# ---------------------------------------------------------------------------
# Inverter Alarm formatting
# ---------------------------------------------------------------------------

def test_inverter_alarm_zero_is_null_in_payload(devices, t0) -> None:
    states = {"INV1": _running_state(
        "INV1",
        {
            "INV1_Pac": 3.0, "INV1_Uac": 230, "INV1_Iac": 4,
            "INV1_Udc": 400, "INV1_Idc": 3, "INV1_Freq": 50,
            "INV1_Energy": 100, "INV1_Alarm": 0,
            "INV1_PVConn": 1, "INV1_Pdc_MPPT1": 1.0,
        },
        last_update=t0,
    )}
    payload = build_payload(states, devices, now=t0)
    assert payload["inverters"]["INV1"]["Alarm"] is None


def test_inverter_alarm_nonzero_is_hex_string(devices, t0) -> None:
    states = {"INV1": _running_state(
        "INV1",
        {
            "INV1_Pac": 3.0, "INV1_Uac": 230, "INV1_Iac": 4,
            "INV1_Udc": 400, "INV1_Idc": 3, "INV1_Freq": 50,
            "INV1_Energy": 100, "INV1_Alarm": 0xDEADBEEF,
            "INV1_PVConn": 1, "INV1_Pdc_MPPT1": 1.0,
        },
        last_update=t0,
    )}
    payload = build_payload(states, devices, now=t0)
    assert payload["inverters"]["INV1"]["Alarm"] == "0xDEADBEEF"


# ---------------------------------------------------------------------------
# last_update_at placement (per device, not root)
# ---------------------------------------------------------------------------

def test_last_update_at_per_device_only(devices, t0) -> None:
    states = {"INV1": _running_state(
        "INV1",
        {
            "INV1_Pac": 3.0, "INV1_Uac": 230, "INV1_Iac": 4,
            "INV1_Udc": 400, "INV1_Idc": 3, "INV1_Freq": 50,
            "INV1_Energy": 100, "INV1_Alarm": 0,
            "INV1_PVConn": 1, "INV1_Pdc_MPPT1": 1.0,
        },
        last_update=t0,
    )}
    payload = build_payload(states, devices, now=t0)
    assert "last_update_at" in payload["inverters"]["INV1"]
    assert "last_update_at" in payload["sdm630"]
    assert "last_update_at" in payload["pvmet75"]
    # Not at root.
    assert "last_update_at" not in payload

"""Pure realtime payload builder — no I/O.

Builds the Socket.IO ``hmi:realtime`` payload defined in
``docs/device_register_map_v1_5.md`` §11.3 from a snapshot of
``DeviceStatusStore.all_states()`` plus the loaded device configs.

Status enums kept strictly to the doc:
    * INVx_Status:    Running | Standby | Fault | Offline
    * PVmet_Status:   Normal  | Stale  | Offline
    * System_Status:  Normal  | Warning | Fault | Offline

The internal Modbus ``comm_status`` (Running/Stale/Offline) is *not* the same
enum — it surfaces only via the alarm cascade (DEVICE_STALE / DEVICE_OFFLINE).
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Iterable

from app.modbus.device_status import (
    STATUS_OFFLINE,
    STATUS_STALE,
    DeviceState,
)
from app.modbus.register_map import DeviceConfig

# Per-device computed status (distinct from System_Status enum).
INVERTER_STATUS_RUNNING = "Running"
INVERTER_STATUS_STANDBY = "Standby"
INVERTER_STATUS_FAULT = "Fault"
INVERTER_STATUS_OFFLINE = "Offline"

PVMET_STATUS_NORMAL = "Normal"
PVMET_STATUS_STALE = "Stale"
PVMET_STATUS_OFFLINE = "Offline"

# System_Status — only these four values per docs/device_register_map_v1_5.md §10.
SYSTEM_STATUS_NORMAL = "Normal"
SYSTEM_STATUS_WARNING = "Warning"
SYSTEM_STATUS_FAULT = "Fault"
SYSTEM_STATUS_OFFLINE = "Offline"

# Alarm severities — ordered low → high.
ALARM_SEVERITY_WARNING = "Warning"
ALARM_SEVERITY_FAULT = "Fault"
ALARM_SEVERITY_CRITICAL = "Critical"

_SEVERITY_RANK: dict[str, int] = {
    ALARM_SEVERITY_WARNING: 1,
    ALARM_SEVERITY_FAULT: 2,
    ALARM_SEVERITY_CRITICAL: 3,
}

# Stored Pac values are kW (poller applies display_scale=0.001). 0.01 kW = 10 W.
_INVERTER_STANDBY_THRESHOLD_KW = 0.01

# PVConn SunSpec enum: 0 = disconnected. Any non-zero value is treated as connected.
_PVCONN_DISCONNECTED = 0


@dataclass(frozen=True)
class Alarm:
    code: str
    severity: str
    message: str
    device_id: str | None = None

    def to_dict(self) -> dict:
        return {
            "code": self.code,
            "severity": self.severity,
            "message": self.message,
            "device_id": self.device_id,
        }


# ---------------------------------------------------------------------------
# Per-device status
# ---------------------------------------------------------------------------

def compute_inverter_status(state: DeviceState | None) -> str:
    if state is None or state.comm_status == STATUS_OFFLINE:
        return INVERTER_STATUS_OFFLINE
    pvconn = state.tags.get(f"{state.device_id}_PVConn")
    if pvconn is not None and int(pvconn) == _PVCONN_DISCONNECTED:
        return INVERTER_STATUS_FAULT
    alarm = state.tags.get(f"{state.device_id}_Alarm")
    if alarm is not None and alarm != 0:
        return INVERTER_STATUS_FAULT
    pac = state.tags.get(f"{state.device_id}_Pac")
    if pac is None or abs(pac) < _INVERTER_STANDBY_THRESHOLD_KW:
        return INVERTER_STATUS_STANDBY
    return INVERTER_STATUS_RUNNING


def compute_pvmet_status(state: DeviceState | None) -> str:
    if state is None or state.comm_status == STATUS_OFFLINE:
        return PVMET_STATUS_OFFLINE
    if state.comm_status == STATUS_STALE:
        return PVMET_STATUS_STALE
    return PVMET_STATUS_NORMAL


# ---------------------------------------------------------------------------
# Alarm engine (MVP: DEVICE_STALE, DEVICE_OFFLINE, INVERTER_EVENT)
# ---------------------------------------------------------------------------

def evaluate_alarms(states: dict[str, DeviceState]) -> list[Alarm]:
    out: list[Alarm] = []
    for device_id, state in states.items():
        if state.comm_status == STATUS_OFFLINE:
            out.append(Alarm(
                code="DEVICE_OFFLINE",
                severity=ALARM_SEVERITY_FAULT,
                message=f"Device {device_id} is offline",
                device_id=device_id,
            ))
        elif state.comm_status == STATUS_STALE:
            out.append(Alarm(
                code="DEVICE_STALE",
                severity=ALARM_SEVERITY_WARNING,
                message=f"Device {device_id} data is stale",
                device_id=device_id,
            ))
        # Inverter Evt1 bitmask alarm only emitted when comm is alive.
        if state.comm_status != STATUS_OFFLINE:
            alarm_value = state.tags.get(f"{device_id}_Alarm")
            if alarm_value is not None and alarm_value != 0:
                code_hex = f"0x{int(alarm_value):08X}"
                out.append(Alarm(
                    code="INVERTER_EVENT",
                    severity=ALARM_SEVERITY_WARNING,
                    message=(
                        f"Inverter {device_id} event active, Evt1={code_hex}"
                    ),
                    device_id=device_id,
                ))
    out.sort(
        key=lambda a: (
            -_SEVERITY_RANK.get(a.severity, 0),
            a.code,
            a.device_id or "",
        )
    )
    return out


def compute_system_status(
    states: dict[str, DeviceState],
    alarms: list[Alarm],
) -> str:
    if states and all(s.comm_status == STATUS_OFFLINE for s in states.values()):
        return SYSTEM_STATUS_OFFLINE
    severities = {a.severity for a in alarms}
    if (
        ALARM_SEVERITY_CRITICAL in severities
        or ALARM_SEVERITY_FAULT in severities
    ):
        return SYSTEM_STATUS_FAULT
    if ALARM_SEVERITY_WARNING in severities:
        return SYSTEM_STATUS_WARNING
    return SYSTEM_STATUS_NORMAL


def compute_active_alarm(alarms: list[Alarm]) -> str | None:
    if not alarms:
        return None
    return alarms[0].message


# ---------------------------------------------------------------------------
# KPI
# ---------------------------------------------------------------------------

def compute_kpi(
    states: dict[str, DeviceState],
    alarms: list[Alarm],
) -> dict:
    sdm_p = _tag(states.get("SDM630"), "SDM_P_Total")
    sdm_e = _tag(states.get("SDM630"), "SDM_E_Total")
    inv4_p = _tag(states.get("INV4"), "INV4_Pac")
    inv4_e = _tag(states.get("INV4"), "INV4_Energy")
    p_total = (
        sdm_p + inv4_p if sdm_p is not None and inv4_p is not None else None
    )
    e_total = (
        sdm_e + inv4_e if sdm_e is not None and inv4_e is not None else None
    )
    return {
        "P_total": p_total,
        "E_total": e_total,
        "System_Status": compute_system_status(states, alarms),
        "Active_Alarm": compute_active_alarm(alarms),
    }


# ---------------------------------------------------------------------------
# Payload builder
# ---------------------------------------------------------------------------

def build_payload(
    states: dict[str, DeviceState],
    devices: Iterable[DeviceConfig],
    *,
    now: datetime | None = None,
) -> dict:
    """Assemble the full hmi:realtime payload per §11.3."""
    if now is None:
        now = datetime.now(timezone.utc)
    devices_by_id = {d.id: d for d in devices}

    alarms = evaluate_alarms(states)
    kpi = compute_kpi(states, alarms)

    inverters: dict[str, dict] = {}
    for inv_id in ("INV1", "INV2", "INV3", "INV4"):
        if inv_id in devices_by_id:
            inverters[inv_id] = _build_inverter(states.get(inv_id))

    sdm = _build_sdm(states.get("SDM630"))
    pvmet = _build_pvmet(
        states.get("PVmet75"),
        devices_by_id.get("PVmet75"),
    )

    return {
        "timestamp": _iso(now),
        "kpi": kpi,
        "inverters": inverters,
        "sdm630": sdm,
        "pvmet75": pvmet,
        "alarms": [a.to_dict() for a in alarms],
    }


# ---------------------------------------------------------------------------
# Internals
# ---------------------------------------------------------------------------

def _tag(state: DeviceState | None, tag: str) -> float | None:
    if state is None:
        return None
    return state.tags.get(tag)


def _iso(ts: datetime | None) -> str | None:
    if ts is None:
        return None
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=timezone.utc)
    return ts.isoformat()


def _format_inverter_alarm(value: float | None) -> str | None:
    if value is None or value == 0:
        return None
    return f"0x{int(value):08X}"


def _build_inverter(state: DeviceState | None) -> dict:
    if state is None or state.comm_status == STATUS_OFFLINE:
        return {
            "Status": INVERTER_STATUS_OFFLINE,
            "Udc": None, "Idc": None,
            "Uac": None, "Iac": None,
            "Pac": None, "Freq": None,
            "Energy": None, "Alarm": None,
            "last_update_at": _iso(state.last_update_at) if state else None,
        }
    device_id = state.device_id

    def _v(suffix: str) -> float | None:
        return state.tags.get(f"{device_id}_{suffix}")

    return {
        "Status": compute_inverter_status(state),
        "Udc": _v("Udc"),
        "Idc": _v("Idc"),
        "Uac": _v("Uac"),
        "Iac": _v("Iac"),
        "Pac": _v("Pac"),
        "Freq": _v("Freq"),
        "Energy": _v("Energy"),
        "Alarm": _format_inverter_alarm(state.tags.get(f"{device_id}_Alarm")),
        "last_update_at": _iso(state.last_update_at),
    }


def _build_sdm(state: DeviceState | None) -> dict:
    null_payload = {
        "U_L1": None, "U_L2": None, "U_L3": None,
        "I_L1": None, "I_L2": None, "I_L3": None,
        "P_L1": None, "P_L2": None, "P_L3": None,
        "P_Total": None, "E_Total": None,
        "Freq": None, "PF": None,
        "last_update_at": None,
    }
    if state is None:
        return null_payload
    if state.comm_status == STATUS_OFFLINE:
        null_payload["last_update_at"] = _iso(state.last_update_at)
        return null_payload

    def _v(tag: str) -> float | None:
        return state.tags.get(tag)

    return {
        "U_L1": _v("SDM_U_L1"),
        "U_L2": _v("SDM_U_L2"),
        "U_L3": _v("SDM_U_L3"),
        "I_L1": _v("SDM_I_L1"),
        "I_L2": _v("SDM_I_L2"),
        "I_L3": _v("SDM_I_L3"),
        "P_L1": _v("SDM_P_L1"),
        "P_L2": _v("SDM_P_L2"),
        "P_L3": _v("SDM_P_L3"),
        "P_Total": _v("SDM_P_Total"),
        "E_Total": _v("SDM_E_Total"),
        "Freq": _v("SDM_Freq"),
        "PF": _v("SDM_PF"),
        "last_update_at": _iso(state.last_update_at),
    }


def _build_pvmet(
    state: DeviceState | None,
    device: DeviceConfig | None,
) -> dict:
    if state is None:
        return {
            "Irradiance": None,
            "Ambient_Temp": None,
            "Module_Temp": None,
            "Status": PVMET_STATUS_OFFLINE,
            "last_update_at": None,
        }

    if state.comm_status == STATUS_OFFLINE:
        return {
            "Irradiance": None,
            "Ambient_Temp": None,
            "Module_Temp": None,
            "Status": PVMET_STATUS_OFFLINE,
            "last_update_at": _iso(state.last_update_at),
        }

    src = "poa"
    if device is not None:
        src = str(device.extras.get("irradiance_source", "poa")).lower()
    irr_tag = (
        "PVmet_Irradiance_POA" if src == "poa" else "PVmet_Irradiance_GHI"
    )

    return {
        "Irradiance": state.tags.get(irr_tag),
        "Ambient_Temp": state.tags.get("PVmet_Ambient_Temp"),
        "Module_Temp": state.tags.get("PVmet_Module_Temp"),
        "Status": compute_pvmet_status(state),
        "last_update_at": _iso(state.last_update_at),
    }

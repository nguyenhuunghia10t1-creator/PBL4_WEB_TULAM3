"""Typed loader for ``backend/device_config.yaml``.

Returns a list of ``DeviceConfig`` objects, each with its own ``RegisterGroup``
of ``RegisterDefinition`` entries. Tag templates like ``{device}_Pac`` are
substituted with the owning device id at load time.

Validation philosophy: fail fast with a clear ``ConfigError`` when any
required field is missing or any scaled register is missing its scale-factor
register address. Do not silently default.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

_DEFAULT_TIMEOUT_MS = 3000
_DEFAULT_RETRIES = 3


@dataclass(frozen=True)
class ModbusDefaults:
    """Top-level modbus_defaults from device_config.yaml.

    Used to construct ``ModbusClientPool`` with values from config rather
    than hardcoded constants. Per-device overrides (if present in extras)
    take precedence.
    """
    timeout_ms: int
    retries: int


@dataclass(frozen=True)
class RegisterDefinition:
    tag: str
    address: int
    fc: int
    quantity: int
    data_type: str  # uint16 | int16 | uint32 | acc32 | float32 | uint16_sf | int16_sf | acc32_sf
    scale_address: int | None = None  # SunSpec scale-factor register
    scale_factor: int | None = None   # literal SF (e.g. PVmet75 -1 / 0)
    signed_value: bool | None = None  # for SunSpec uint16-vs-int16 disambiguation
    display_scale: float | None = None
    unit: str | None = None
    optional: bool = False


@dataclass(frozen=True)
class RegisterGroup:
    device_id: str
    device_type: str
    registers: tuple[RegisterDefinition, ...]


@dataclass(frozen=True)
class DeviceConfig:
    id: str
    type: str
    ip: str
    port: int
    slave_id: int
    polling_interval_ms: int
    register_group: RegisterGroup
    extras: dict[str, Any] = field(default_factory=dict)


class ConfigError(ValueError):
    """Raised when device_config.yaml is missing required fields or contains
    invalid combinations of fields.
    """


_REQUIRED_DEVICE_FIELDS = (
    "id", "type", "ip", "port", "slave_id", "polling_interval_ms",
)
_REQUIRED_REGISTER_FIELDS = ("tag", "address", "fc", "quantity", "data_type")
_SCALED_TYPES_REQUIRING_SCALE_ADDRESS = {"uint16_sf", "int16_sf", "acc32_sf"}


def load_modbus_defaults(path: str | Path) -> ModbusDefaults:
    """Read the ``modbus_defaults`` section from ``device_config.yaml``.

    Falls back to ``_DEFAULT_TIMEOUT_MS`` / ``_DEFAULT_RETRIES`` if the
    section or individual keys are absent.
    """
    p = Path(path)
    if not p.is_file():
        raise FileNotFoundError(f"device_config.yaml not found: {p}")
    with p.open("r", encoding="utf-8") as fh:
        data = yaml.safe_load(fh) or {}
    defaults = data.get("modbus_defaults") or {}
    return ModbusDefaults(
        timeout_ms=int(defaults.get("timeout_ms", _DEFAULT_TIMEOUT_MS)),
        retries=int(defaults.get("retries", _DEFAULT_RETRIES)),
    )


def load_config(path: str | Path) -> list[DeviceConfig]:
    """Parse, validate, and return all devices from ``device_config.yaml``."""
    p = Path(path)
    if not p.is_file():
        raise FileNotFoundError(f"device_config.yaml not found: {p}")
    with p.open("r", encoding="utf-8") as fh:
        data = yaml.safe_load(fh) or {}

    devices_raw = data.get("devices")
    register_groups_raw = data.get("register_groups") or {}
    if not devices_raw:
        raise ConfigError(
            "device_config.yaml: 'devices' section is empty or missing"
        )
    if not register_groups_raw:
        raise ConfigError(
            "device_config.yaml: 'register_groups' section is empty or missing"
        )

    return [_build_device(raw, register_groups_raw) for raw in devices_raw]


def _build_device(
    raw: dict[str, Any],
    register_groups_raw: dict[str, Any],
) -> DeviceConfig:
    for required in _REQUIRED_DEVICE_FIELDS:
        if raw.get(required) in (None, ""):
            raise ConfigError(
                f"device_config.yaml: device entry missing required field "
                f"'{required}': {raw}"
            )

    device_id = str(raw["id"])
    device_type = str(raw["type"])
    group_key = _resolve_group_key(device_id, device_type)
    group_raw = register_groups_raw.get(group_key)
    if not group_raw:
        raise ConfigError(
            f"device_config.yaml: register_groups['{group_key}'] not defined "
            f"for device id={device_id}"
        )

    registers = tuple(
        _build_register(entry, device_id) for entry in group_raw
    )
    register_group = RegisterGroup(
        device_id=device_id,
        device_type=device_type,
        registers=registers,
    )

    extras = {
        k: v for k, v in raw.items() if k not in _REQUIRED_DEVICE_FIELDS
    }

    return DeviceConfig(
        id=device_id,
        type=device_type,
        ip=str(raw["ip"]),
        port=int(raw["port"]),
        slave_id=int(raw["slave_id"]),
        polling_interval_ms=int(raw["polling_interval_ms"]),
        register_group=register_group,
        extras=extras,
    )


def _resolve_group_key(device_id: str, device_type: str) -> str:
    """Map a device to its register-group key in device_config.yaml."""
    if device_type == "sma_inverter":
        return "sma_inverter"
    if device_id.lower().startswith("sdm"):
        return "sdm630"
    if device_id.lower().startswith("pvmet"):
        return "pvmet75"
    raise ConfigError(
        f"Cannot resolve register_group for device id={device_id!r} "
        f"type={device_type!r}"
    )


def _build_register(
    raw: dict[str, Any],
    device_id: str,
) -> RegisterDefinition:
    for required in _REQUIRED_REGISTER_FIELDS:
        if raw.get(required) in (None, ""):
            raise ConfigError(
                f"register entry missing required field '{required}': {raw}"
            )

    tag_template = str(raw["tag"])
    # {device} is substituted at load time; tags are device-bound after load_config().
    tag = (
        tag_template.format(device=device_id)
        if "{device}" in tag_template
        else tag_template
    )

    data_type = str(raw["data_type"])
    scale_address = raw.get("scale_address")
    scale_factor = raw.get("scale_factor")

    # Normalise to the internal "_sf" form when a scale-factor register is
    # referenced. The downstream poller branches on these strings to choose
    # the correct decoder.
    if scale_address is not None:
        if data_type == "uint16":
            data_type = "uint16_sf"
        elif data_type == "int16":
            data_type = "int16_sf"
        elif data_type == "acc32":
            data_type = "acc32_sf"

    if (
        data_type in _SCALED_TYPES_REQUIRING_SCALE_ADDRESS
        and scale_address is None
    ):
        raise ConfigError(
            f"register {raw['tag']!r}: data_type={data_type!r} requires "
            f"'scale_address' but none was provided"
        )

    return RegisterDefinition(
        tag=tag,
        address=int(raw["address"]),
        fc=int(raw["fc"]),
        quantity=int(raw["quantity"]),
        data_type=data_type,
        scale_address=int(scale_address) if scale_address is not None else None,
        scale_factor=int(scale_factor) if scale_factor is not None else None,
        signed_value=(
            bool(raw["signed_value"]) if "signed_value" in raw else None
        ),
        display_scale=(
            float(raw["display_scale"]) if "display_scale" in raw else None
        ),
        unit=raw.get("unit"),
        optional=bool(raw.get("optional", False)),
    )

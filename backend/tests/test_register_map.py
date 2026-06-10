"""Tests for backend/app/modbus/register_map.py — Step 2.3."""
from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from app.modbus.register_map import (
    ConfigError,
    DeviceConfig,
    ModbusDefaults,
    RegisterDefinition,
    RegisterGroup,
    load_config,
    load_modbus_defaults,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
REAL_YAML = REPO_ROOT / "backend" / "device_config.yaml"


# ---------------------------------------------------------------------------
# Real device_config.yaml round-trip
# ---------------------------------------------------------------------------

def test_load_real_yaml_returns_six_devices() -> None:
    devices = load_config(REAL_YAML)
    ids = [d.id for d in devices]
    assert ids == ["INV1", "INV2", "INV3", "INV4", "SDM630", "PVmet75"]


def test_inverter_polling_interval_2000() -> None:
    devices = {d.id: d for d in load_config(REAL_YAML)}
    for inv in ("INV1", "INV2", "INV3", "INV4"):
        assert devices[inv].polling_interval_ms == 2000


def test_pvmet_polling_interval_5000() -> None:
    devices = {d.id: d for d in load_config(REAL_YAML)}
    assert devices["PVmet75"].polling_interval_ms == 5000


def test_inverter_tags_substituted_with_device_id() -> None:
    devices = {d.id: d for d in load_config(REAL_YAML)}
    inv1_tags = [r.tag for r in devices["INV1"].register_group.registers]
    # All inverter tags must be device-prefixed (template {device}_X expanded).
    assert "INV1_Pac" in inv1_tags
    assert "INV1_Iac" in inv1_tags
    assert "INV1_Energy" in inv1_tags
    # And no template placeholders should leak through.
    assert all("{device}" not in t for t in inv1_tags)


def test_inv_pac_register_definition() -> None:
    devices = {d.id: d for d in load_config(REAL_YAML)}
    pac = next(
        r for r in devices["INV1"].register_group.registers if r.tag == "INV1_Pac"
    )
    # INVx_Pac is the W register (40200). SMA inverter uses pymodbus_address = register - 1
    # (verified on lab hardware), so addr = 40199 and W_SF (40201) addr = 40200.
    assert pac.address == 40199
    assert pac.fc == 3
    assert pac.quantity == 1
    assert pac.signed_value is True
    assert pac.scale_address == 40200
    # Loader normalises int16 + scale → int16_sf so poller picks the right decoder.
    assert pac.data_type == "int16_sf"
    assert pac.display_scale == pytest.approx(0.001)


def test_inv_iac_uses_unsigned_uint16_sf() -> None:
    devices = {d.id: d for d in load_config(REAL_YAML)}
    iac = next(
        r for r in devices["INV1"].register_group.registers if r.tag == "INV1_Iac"
    )
    assert iac.address == 40188
    assert iac.scale_address == 40191
    assert iac.signed_value is False
    assert iac.data_type == "uint16_sf"


def test_inv_energy_acc32_with_scale() -> None:
    devices = {d.id: d for d in load_config(REAL_YAML)}
    energy = next(
        r for r in devices["INV1"].register_group.registers
        if r.tag == "INV1_Energy"
    )
    assert energy.address == 40209
    assert energy.quantity == 2
    assert energy.scale_address == 40211
    assert energy.data_type == "acc32_sf"


def test_sdm_uses_float32_no_scale_address() -> None:
    devices = {d.id: d for d in load_config(REAL_YAML)}
    sdm = devices["SDM630"]
    p_total = next(
        r for r in sdm.register_group.registers if r.tag == "SDM_P_Total"
    )
    assert p_total.data_type == "float32"
    assert p_total.address == 52
    assert p_total.quantity == 2
    assert p_total.scale_address is None
    assert p_total.fc == 4


def test_sdm_power_tags_invert_meter_export_sign_only() -> None:
    devices = {d.id: d for d in load_config(REAL_YAML)}
    regs = {r.tag: r for r in devices["SDM630"].register_group.registers}
    inverted_power_tags = {
        "SDM_P_L1",
        "SDM_P_L2",
        "SDM_P_L3",
        "SDM_P_Total",
    }

    for tag in inverted_power_tags:
        assert regs[tag].display_scale == pytest.approx(-0.001)

    assert regs["SDM_U_L1"].display_scale is None
    assert regs["SDM_I_L1"].display_scale is None
    assert regs["SDM_E_Total"].display_scale is None


def test_pvmet_literal_scale_factor_preserved() -> None:
    devices = {d.id: d for d in load_config(REAL_YAML)}
    ambient = next(
        r for r in devices["PVmet75"].register_group.registers
        if r.tag == "PVmet_Ambient_Temp"
    )
    # PVmet uses a literal scale_factor (-1), not a separate SF register.
    assert ambient.scale_address is None
    assert ambient.scale_factor == -1
    assert ambient.data_type == "int16"
    assert ambient.signed_value is True


def test_device_extras_preserve_irradiance_source() -> None:
    devices = {d.id: d for d in load_config(REAL_YAML)}
    pvmet = devices["PVmet75"]
    assert pvmet.extras.get("irradiance_source") in ("poa", "ghi")


# ---------------------------------------------------------------------------
# Error cases — synthetic YAML
# ---------------------------------------------------------------------------

def _write_yaml(tmp_path: Path, payload: dict) -> Path:
    p = tmp_path / "cfg.yaml"
    p.write_text(yaml.safe_dump(payload), encoding="utf-8")
    return p


def test_missing_devices_section_raises(tmp_path: Path) -> None:
    p = _write_yaml(tmp_path, {"register_groups": {}})
    with pytest.raises(ConfigError, match="devices"):
        load_config(p)


def test_missing_required_device_field_raises(tmp_path: Path) -> None:
    payload = {
        "devices": [{"id": "X", "type": "sma_inverter"}],  # missing ip etc.
        "register_groups": {"sma_inverter": []},
    }
    p = _write_yaml(tmp_path, payload)
    with pytest.raises(ConfigError, match="ip"):
        load_config(p)


def test_register_with_scale_address_uint16_sf_normalised(tmp_path: Path) -> None:
    payload = {
        "devices": [{
            "id": "INV9", "type": "sma_inverter", "ip": "1.2.3.4",
            "port": 502, "slave_id": 1, "polling_interval_ms": 2000,
        }],
        "register_groups": {"sma_inverter": [{
            "tag": "{device}_Iac", "address": 188, "fc": 3, "quantity": 1,
            "data_type": "uint16", "signed_value": False,
            "scale_address": 191,
        }]},
    }
    p = _write_yaml(tmp_path, payload)
    devs = load_config(p)
    reg = devs[0].register_group.registers[0]
    assert reg.tag == "INV9_Iac"
    assert reg.data_type == "uint16_sf"


def test_unknown_device_type_raises(tmp_path: Path) -> None:
    payload = {
        "devices": [{
            "id": "MYSTERY", "type": "unknown_device", "ip": "1.2.3.4",
            "port": 502, "slave_id": 1, "polling_interval_ms": 2000,
        }],
        "register_groups": {"sma_inverter": []},
    }
    p = _write_yaml(tmp_path, payload)
    with pytest.raises(ConfigError, match="register_group"):
        load_config(p)


def test_file_not_found(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        load_config(tmp_path / "no-such.yaml")


def test_dataclasses_are_frozen() -> None:
    devices = load_config(REAL_YAML)
    with pytest.raises(Exception):
        devices[0].id = "MUTATED"  # type: ignore[misc]
    reg = devices[0].register_group.registers[0]
    with pytest.raises(Exception):
        reg.tag = "MUTATED"  # type: ignore[misc]


def test_dataclass_types() -> None:
    devices = load_config(REAL_YAML)
    assert isinstance(devices[0], DeviceConfig)
    assert isinstance(devices[0].register_group, RegisterGroup)
    assert all(
        isinstance(r, RegisterDefinition)
        for r in devices[0].register_group.registers
    )


# ---------------------------------------------------------------------------
# ModbusDefaults / load_modbus_defaults
# ---------------------------------------------------------------------------

def test_load_modbus_defaults_reads_yaml_values() -> None:
    defaults = load_modbus_defaults(REAL_YAML)
    assert isinstance(defaults, ModbusDefaults)
    # device_config.yaml has timeout_ms: 3000, retries: 2
    assert defaults.timeout_ms == 3000
    assert defaults.retries == 2


def test_load_modbus_defaults_fallback_when_section_missing(tmp_path: Path) -> None:
    payload = {
        "devices": [{"id": "INV1", "type": "sma_inverter", "ip": "1.2.3.4",
                      "port": 502, "slave_id": 1, "polling_interval_ms": 2000}],
        "register_groups": {"sma_inverter": []},
    }
    p = _write_yaml(tmp_path, payload)
    defaults = load_modbus_defaults(p)
    # Falls back to module-level defaults (3000 ms / 3 retries).
    assert defaults.timeout_ms == 3000
    assert defaults.retries == 3


def test_load_modbus_defaults_file_not_found(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        load_modbus_defaults(tmp_path / "no-such.yaml")


# ---------------------------------------------------------------------------
# optional register field (Fix #6)
# ---------------------------------------------------------------------------

def test_pdc_mppt1_is_optional() -> None:
    """INVx_Pdc_MPPT1 must carry optional=True from device_config.yaml."""
    devices = {d.id: d for d in load_config(REAL_YAML)}
    pdc = next(
        r for r in devices["INV1"].register_group.registers
        if r.tag == "INV1_Pdc_MPPT1"
    )
    assert pdc.optional is True


def test_mandatory_registers_have_optional_false() -> None:
    """All non-optional inverter registers must have optional=False."""
    devices = {d.id: d for d in load_config(REAL_YAML)}
    mandatory_tags = [
        "INV1_Pac", "INV1_Iac", "INV1_Uac", "INV1_Freq",
        "INV1_Energy", "INV1_Alarm", "INV1_PVConn",
        "INV1_Idc", "INV1_Udc",
    ]
    regs = {r.tag: r for r in devices["INV1"].register_group.registers}
    for tag in mandatory_tags:
        assert regs[tag].optional is False, f"{tag} should not be optional"


def test_optional_field_loaded_from_synthetic_yaml(tmp_path: Path) -> None:
    """optional: true in YAML is preserved on RegisterDefinition."""
    payload = {
        "devices": [{
            "id": "INV9", "type": "sma_inverter", "ip": "1.2.3.4",
            "port": 502, "slave_id": 1, "polling_interval_ms": 2000,
        }],
        "register_groups": {"sma_inverter": [
            {
                "tag": "{device}_Pac", "address": 199, "fc": 3,
                "quantity": 1, "data_type": "uint16",
            },
            {
                "tag": "{device}_Pdc", "address": 642, "fc": 3,
                "quantity": 1, "data_type": "uint16",
                "optional": True,
            },
        ]},
    }
    p = _write_yaml(tmp_path, payload)
    devs = load_config(p)
    regs = {r.tag: r for r in devs[0].register_group.registers}
    assert regs["INV9_Pac"].optional is False
    assert regs["INV9_Pdc"].optional is True

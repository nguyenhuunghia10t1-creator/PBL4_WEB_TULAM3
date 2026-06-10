#!/usr/bin/env python3
"""Standalone fake Modbus devices for the Solar PV HMI stack.

This script does not import or modify backend/frontend source. It:
1. Reads backend/device_config.yaml.
2. Writes tools/sim/runtime/device_config.sim.yaml with fake TCP endpoints.
3. Starts one Modbus TCP server per configured device.

Run the backend with DEVICE_CONFIG_PATH pointing at the generated config, or use
tools/sim/docker-compose.sim.yml.
"""
from __future__ import annotations

import argparse
import asyncio
import math
import struct
import time
from pathlib import Path
from typing import Any

try:
    import yaml
except ImportError as exc:  # pragma: no cover - user environment guard
    raise SystemExit("Missing dependency: pip install pyyaml") from exc

try:
    from pymodbus.datastore import (
        ModbusSequentialDataBlock,
        ModbusServerContext,
    )

    try:
        from pymodbus.datastore import ModbusDeviceContext as SlaveContext
    except ImportError:  # pymodbus 3.6/older naming
        from pymodbus.datastore import ModbusSlaveContext as SlaveContext

    from pymodbus.server import StartAsyncTcpServer
except ImportError as exc:  # pragma: no cover - user environment guard
    raise SystemExit("Missing dependency: pip install pymodbus") from exc


DEVICE_PORTS = {
    "INV1": 15031,
    "INV2": 15032,
    "INV3": 15033,
    "INV4": 15034,
    "SDM630": 15021,
    "PVmet75": 15023,
}

DEVICE_SLAVES = {
    "INV1": 126,
    "INV2": 126,
    "INV3": 126,
    "INV4": 126,
    "SDM630": 2,
    "PVmet75": 60,
}


def repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


def runtime_dir() -> Path:
    out = Path(__file__).resolve().parent / "runtime"
    out.mkdir(parents=True, exist_ok=True)
    return out


def write_sim_config(mode: str) -> Path:
    """Generate a runtime-only device config for backend polling."""
    root = repo_root()
    src = root / "backend" / "device_config.yaml"
    if not src.is_file():
        raise FileNotFoundError(f"cannot find source config: {src}")

    with src.open("r", encoding="utf-8") as fh:
        data: dict[str, Any] = yaml.safe_load(fh)

    fake_ip_by_mode = {
        "local": "127.0.0.1",
        "docker": "host.docker.internal",
        "compose": "modbus-sim",
    }
    fake_ip = fake_ip_by_mode[mode]
    for device in data["devices"]:
        device_id = device["id"]
        if device_id not in DEVICE_PORTS:
            raise ValueError(f"no fake port configured for device {device_id}")
        device["ip"] = fake_ip
        device["port"] = DEVICE_PORTS[device_id]

    out = runtime_dir() / "device_config.sim.yaml"
    with out.open("w", encoding="utf-8") as fh:
        yaml.safe_dump(data, fh, sort_keys=False, allow_unicode=False)
    return out


def as_i16(value: int) -> int:
    return value & 0xFFFF


def u32_regs(value: int) -> list[int]:
    return [(value >> 16) & 0xFFFF, value & 0xFFFF]


def f32_regs(value: float) -> list[int]:
    packed = struct.pack(">f", float(value))
    return [
        int.from_bytes(packed[0:2], "big"),
        int.from_bytes(packed[2:4], "big"),
    ]


def make_slave_context(hr_size: int = 800, ir_size: int = 400) -> Any:
    hr = ModbusSequentialDataBlock(0, [0] * hr_size)
    ir = ModbusSequentialDataBlock(0, [0] * ir_size)
    try:
        return SlaveContext(hr=hr, ir=ir, zero_mode=True)
    except TypeError:
        return SlaveContext(hr=hr, ir=ir)


def make_server_context(slave_id: int, store: Any) -> ModbusServerContext:
    try:
        return ModbusServerContext(devices={slave_id: store}, single=False)
    except TypeError:
        return ModbusServerContext(slaves={slave_id: store}, single=False)


def set_hr(store: Any, address: int, values: list[int]) -> None:
    store.setValues(3, address, values)


def set_ir(store: Any, address: int, values: list[int]) -> None:
    store.setValues(4, address, values)


def write_inverter(store: Any, index: int, t: float) -> dict[str, float]:
    phase = index * 0.7
    pac_kw = 2.2 + index * 0.35 + 0.45 * math.sin(t / 8.0 + phase)
    pac_w = max(0.0, pac_kw * 1000.0)
    uac = 221.0 + 1.5 * math.sin(t / 13.0 + phase)
    iac = pac_w / max(uac, 1.0)
    udc = 420.0 + 8.0 * math.sin(t / 11.0 + phase)
    idc = pac_w / max(udc, 1.0)
    pdc_w = pac_w * 1.04
    freq = 50.0 + 0.03 * math.sin(t / 9.0)
    energy_kwh = 3000.0 + index * 120.0 + (t / 3600.0) * pac_kw

    # SMA gateway maps PDU addr as (register - 1), not (register - 40001).
    # docs/device_register_map_v1_5.md §3 — must mirror lab convention or
    # backend reads at addr 40188+ will land outside the data block.
    base = 40000
    set_hr(store, base + 188, [round(iac * 10)])
    set_hr(store, base + 191, [as_i16(-1)])
    set_hr(store, base + 195, [round(uac * 10)])
    set_hr(store, base + 198, [as_i16(-1)])
    set_hr(store, base + 199, [as_i16(round(pac_w))])
    set_hr(store, base + 200, [0])
    set_hr(store, base + 201, [round(freq * 100)])
    set_hr(store, base + 202, [as_i16(-2)])
    set_hr(store, base + 209, u32_regs(round(energy_kwh * 1000)))
    set_hr(store, base + 211, [0])
    set_hr(store, base + 225, u32_regs(0))
    set_hr(store, base + 299, [1])  # PVConn connected
    set_hr(store, base + 623, [as_i16(-1)])
    set_hr(store, base + 624, [as_i16(-1)])
    set_hr(store, base + 625, [0])
    set_hr(store, base + 640, [round(idc * 10)])
    set_hr(store, base + 641, [round(udc * 10)])
    set_hr(store, base + 642, [as_i16(round(pdc_w))])

    return {"pac_kw": pac_kw, "energy_kwh": energy_kwh}


def write_sdm630(store: Any, inv_metrics: list[dict[str, float]], t: float) -> None:
    inv1_to_inv3_kw = sum(item["pac_kw"] for item in inv_metrics[:3])
    total_w = inv1_to_inv3_kw * 1000.0
    per_phase_w = total_w / 3.0
    # Match real-lab SDM630 direction: PV export is negative at the meter.
    meter_total_w = -total_w
    meter_phase_w = -per_phase_w
    voltage = [221.0, 220.5, 221.4]
    current = [per_phase_w / v for v in voltage]
    energy_kwh = 9000.0 + (t / 3600.0) * inv1_to_inv3_kw

    for addr, value in {
        0: voltage[0],
        2: voltage[1],
        4: voltage[2],
        6: current[0],
        8: current[1],
        10: current[2],
        12: meter_phase_w,
        14: meter_phase_w,
        16: meter_phase_w,
        52: meter_total_w,
        62: 0.99,
        70: 50.0 + 0.02 * math.sin(t / 10.0),
        72: energy_kwh,
        74: 0.0,
        342: energy_kwh,
    }.items():
        set_ir(store, addr, f32_regs(value))


def write_pvmet75(store: Any, t: float) -> None:
    ambient = 31.5 + 1.2 * math.sin(t / 30.0)
    module = ambient + 15.0 + 2.0 * math.sin(t / 18.0)
    ghi = 720.0 + 45.0 * math.sin(t / 16.0)
    poa = 840.0 + 65.0 * math.sin(t / 14.0)

    set_hr(store, 71, [as_i16(round(ambient * 10))])
    set_hr(store, 84, [round(ghi)])
    set_hr(store, 85, [round(poa)])
    set_hr(store, 91, [as_i16(round(module * 10))])


async def update_loop(stores: dict[str, Any]) -> None:
    started_at = time.monotonic()
    while True:
        t = time.monotonic() - started_at
        inv_metrics = []
        for index, device_id in enumerate(("INV1", "INV2", "INV3", "INV4"), start=1):
            inv_metrics.append(write_inverter(stores[device_id], index, t))
        write_sdm630(stores["SDM630"], inv_metrics, t)
        write_pvmet75(stores["PVmet75"], t)

        p_total = sum(item["pac_kw"] for item in inv_metrics)
        print(
            f"fake sample: P_total~{p_total:0.2f} kW, "
            f"INV4={inv_metrics[3]['pac_kw']:0.2f} kW",
            flush=True,
        )
        await asyncio.sleep(1.0)


async def serve_device(device_id: str, store: Any) -> None:
    port = DEVICE_PORTS[device_id]
    slave_id = DEVICE_SLAVES[device_id]
    context = make_server_context(slave_id, store)
    print(f"{device_id}: Modbus TCP 0.0.0.0:{port} slave={slave_id}", flush=True)
    await StartAsyncTcpServer(context=context, address=("0.0.0.0", port))


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--mode",
        choices=("local", "docker", "compose"),
        default="local",
        help=(
            "local writes 127.0.0.1 endpoints; docker writes "
            "host.docker.internal endpoints for backend containers; "
            "compose writes modbus-sim endpoints for the bundled compose service"
        ),
    )
    args = parser.parse_args()

    config_path = write_sim_config(args.mode)
    print(f"wrote simulated backend config: {config_path}", flush=True)

    stores = {
        device_id: make_slave_context(
            hr_size=41000 if device_id.startswith("INV") else 800,
        )
        for device_id in DEVICE_PORTS
    }
    await update_loop_once(stores)

    server_tasks = [
        asyncio.create_task(serve_device(device_id, store))
        for device_id, store in stores.items()
    ]
    updater = asyncio.create_task(update_loop(stores))
    await asyncio.gather(updater, *server_tasks)


async def update_loop_once(stores: dict[str, Any]) -> None:
    inv_metrics = []
    for index, device_id in enumerate(("INV1", "INV2", "INV3", "INV4"), start=1):
        inv_metrics.append(write_inverter(stores[device_id], index, 0.0))
    write_sdm630(stores["SDM630"], inv_metrics, 0.0)
    write_pvmet75(stores["PVmet75"], 0.0)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("stopped", flush=True)

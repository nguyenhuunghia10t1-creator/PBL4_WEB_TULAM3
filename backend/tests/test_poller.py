"""Tests for backend/app/modbus/poller.py — Step 2.5.

Mocks the Modbus client; no real hardware required.
"""
from __future__ import annotations

import asyncio
from pathlib import Path
from unittest.mock import AsyncMock

import pytest

from app.modbus.client import ModbusConnectionError
from app.modbus.device_status import (
    STATUS_OFFLINE,
    STATUS_RUNNING,
    DeviceStatusStore,
)
from app.modbus.poller import DevicePoller, build_plan
from app.modbus.register_map import load_config

REPO_ROOT = Path(__file__).resolve().parents[2]
REAL_YAML = REPO_ROOT / "backend" / "device_config.yaml"


# ---------------------------------------------------------------------------
# Plan builder — no I/O, exercise contiguous-block + SF-with-data invariants
# ---------------------------------------------------------------------------

def test_inverter_plan_keeps_each_data_with_its_sf_in_same_block() -> None:
    devices = {d.id: d for d in load_config(REAL_YAML)}
    plan = build_plan(devices["INV1"])

    for reg in devices["INV1"].register_group.registers:
        if reg.scale_address is None:
            continue
        block_idx, _data_off, sf_off = plan.decode_map[id(reg)]
        assert sf_off is not None, f"{reg.tag}: SF offset missing"
        block = plan.blocks[block_idx]
        # Both data and SF must lie within [block.start, block.start + count).
        assert block.start <= reg.address < block.start + block.count
        assert block.start <= reg.scale_address < block.start + block.count


def test_inverter_plan_uses_few_blocks() -> None:
    """Bin-packing should reduce the inverter group to a small number of TCP reads."""
    devices = {d.id: d for d in load_config(REAL_YAML)}
    plan = build_plan(devices["INV1"])
    # 12 register entries on the inverter; expect at most 5 TCP reads.
    assert len(plan.blocks) <= 5
    # Sanity: every register has a decode-map entry.
    assert len(plan.decode_map) == len(devices["INV1"].register_group.registers)


def test_sdm_plan_uses_fc4_only() -> None:
    devices = {d.id: d for d in load_config(REAL_YAML)}
    plan = build_plan(devices["SDM630"])
    assert all(b.fc == 4 for b in plan.blocks)


def test_pvmet_plan_uses_fc3_only() -> None:
    devices = {d.id: d for d in load_config(REAL_YAML)}
    plan = build_plan(devices["PVmet75"])
    assert all(b.fc == 3 for b in plan.blocks)


def test_block_count_within_modbus_limit() -> None:
    for device in load_config(REAL_YAML):
        plan = build_plan(device)
        for block in plan.blocks:
            assert 1 <= block.count <= 125, f"{device.id}: block too large"


# ---------------------------------------------------------------------------
# Poll-once with mocked client
# ---------------------------------------------------------------------------

class _FakePool:
    """Minimal stand-in for ``ModbusClientPool`` keyed by (ip, port, fc, addr)."""

    def __init__(self) -> None:
        self.holding: dict[tuple[str, int, int, int, int], list[int]] = {}
        self.input: dict[tuple[str, int, int, int, int], list[int]] = {}
        self.holding_fail = False
        self.input_fail = False
        self.read_holding_registers = AsyncMock(side_effect=self._read_holding)
        self.read_input_registers = AsyncMock(side_effect=self._read_input)
        self.close_all = AsyncMock()

    def set_holding(
        self, ip: str, port: int, slave: int, start: int, count: int,
        regs: list[int],
    ) -> None:
        self.holding[(ip, port, slave, start, count)] = regs

    def set_input(
        self, ip: str, port: int, slave: int, start: int, count: int,
        regs: list[int],
    ) -> None:
        self.input[(ip, port, slave, start, count)] = regs

    async def _read_holding(self, ip, port, slave_id, address, count):
        if self.holding_fail:
            raise ModbusConnectionError("simulated TCP failure")
        key = (ip, port, slave_id, address, count)
        if key not in self.holding:
            raise AssertionError(f"unexpected holding read: {key}")
        return self.holding[key]

    async def _read_input(self, ip, port, slave_id, address, count):
        if self.input_fail:
            raise ModbusConnectionError("simulated TCP failure")
        key = (ip, port, slave_id, address, count)
        if key not in self.input:
            raise AssertionError(f"unexpected input read: {key}")
        return self.input[key]


@pytest.mark.asyncio
async def test_poll_once_decodes_inverter_pac_correctly() -> None:
    devices = {d.id: d for d in load_config(REAL_YAML)}
    inv1 = devices["INV1"]
    plan = build_plan(inv1)

    # Build a register-buffer where each block satisfies the read.
    # We craft values so INV1_Pac decodes to a known number.
    pool = _FakePool()
    for block in plan.blocks:
        regs = [0] * block.count
        # Identify which registers fall in this block and inject test values.
        # SunSpec convention: pac=W, sf=W_SF. SMA pymodbus addr = register - 1.
        # Pac data at addr 40199, sf at addr 40200 → raw_w=1234 raw_w_sf=65534 (SF=-2)
        # → 1234 * 10^-2 = 12.34 W → display_scale 0.001 → 0.01234 kW
        if block.start <= 40199 < block.start + block.count:
            regs[40199 - block.start] = 1234
            regs[40200 - block.start] = 65534  # SF = -2
        # Iac at 40188 + A_SF at 40191. raw=2214, sf=65535 (SF=-1) → 221.4 A
        if block.start <= 40188 < block.start + block.count:
            regs[40188 - block.start] = 2214
            regs[40191 - block.start] = 65535
        pool.set_holding(
            inv1.ip, inv1.port, inv1.slave_id,
            block.start, block.count, regs,
        )

    store = DeviceStatusStore()
    poller = DevicePoller([inv1], pool, store)  # type: ignore[arg-type]
    await store.register(inv1.id, inv1.polling_interval_ms)

    # Drive a single poll without starting the loop.
    await poller._poll_once(plan)

    state = await store.get_state(inv1.id)
    assert state.comm_status == STATUS_RUNNING
    assert state.tags["INV1_Pac"] == pytest.approx(0.01234)
    assert state.tags["INV1_Iac"] == pytest.approx(221.4)


@pytest.mark.asyncio
async def test_poll_once_decodes_sdm_p_total_correctly() -> None:
    devices = {d.id: d for d in load_config(REAL_YAML)}
    sdm = devices["SDM630"]
    plan = build_plan(sdm)

    pool = _FakePool()
    for block in plan.blocks:
        regs = [0] * block.count
        # SDM_P_Total at addr 52..53 (float32 BE). 0x43DC0000 -> 440.0 W
        # -> display_scale -0.001 -> -0.44 kW.
        if block.start <= 52 < block.start + block.count:
            regs[52 - block.start] = 0x43DC
            regs[53 - block.start] = 0x0000
        pool.set_input(
            sdm.ip, sdm.port, sdm.slave_id, block.start, block.count, regs
        )

    store = DeviceStatusStore()
    poller = DevicePoller([sdm], pool, store)  # type: ignore[arg-type]
    await store.register(sdm.id, sdm.polling_interval_ms)
    await poller._poll_once(plan)

    state = await store.get_state(sdm.id)
    assert state.comm_status == STATUS_RUNNING
    assert state.tags["SDM_P_Total"] == pytest.approx(-0.44)


@pytest.mark.asyncio
async def test_poll_once_decodes_pvmet_irradiance_and_temp() -> None:
    devices = {d.id: d for d in load_config(REAL_YAML)}
    pvmet = devices["PVmet75"]
    plan = build_plan(pvmet)

    pool = _FakePool()
    for block in plan.blocks:
        regs = [0] * block.count
        # PVmet_Ambient_Temp at 71, raw=253 → 25.3 °C
        if block.start <= 71 < block.start + block.count:
            regs[71 - block.start] = 253
        # PVmet_Irradiance_POA at 85, raw=850 → 850 W/m²
        if block.start <= 85 < block.start + block.count:
            regs[85 - block.start] = 850
        pool.set_holding(
            pvmet.ip, pvmet.port, pvmet.slave_id,
            block.start, block.count, regs,
        )

    store = DeviceStatusStore()
    poller = DevicePoller([pvmet], pool, store)  # type: ignore[arg-type]
    await store.register(pvmet.id, pvmet.polling_interval_ms)
    await poller._poll_once(plan)

    state = await store.get_state(pvmet.id)
    assert state.comm_status == STATUS_RUNNING
    assert state.tags["PVmet_Ambient_Temp"] == pytest.approx(25.3)
    assert state.tags["PVmet_Irradiance_POA"] == pytest.approx(850.0)


@pytest.mark.asyncio
async def test_poll_failure_calls_mark_failed() -> None:
    devices = {d.id: d for d in load_config(REAL_YAML)}
    inv1 = devices["INV1"]
    plan = build_plan(inv1)

    pool = _FakePool()
    pool.holding_fail = True

    store = DeviceStatusStore()
    poller = DevicePoller([inv1], pool, store)  # type: ignore[arg-type]
    await store.register(inv1.id, inv1.polling_interval_ms)

    await poller._poll_once(plan)  # must NOT raise

    state = await store.get_state(inv1.id)
    assert state.last_failure_at is not None
    assert state.last_successful_poll_at is None
    # No successful poll → still offline.
    assert state.comm_status == STATUS_OFFLINE


@pytest.mark.asyncio
async def test_start_stop_clean_shutdown() -> None:
    """Polling tasks must exit cleanly when stop() is called."""
    devices = [load_config(REAL_YAML)[0]]  # just INV1
    inv1 = devices[0]
    plan = build_plan(inv1)

    pool = _FakePool()
    for block in plan.blocks:
        pool.set_holding(
            inv1.ip, inv1.port, inv1.slave_id,
            block.start, block.count, [0] * block.count,
        )

    store = DeviceStatusStore()
    poller = DevicePoller(devices, pool, store)  # type: ignore[arg-type]
    await poller.start()

    # Let the loop run at least one iteration.
    await asyncio.sleep(0.05)

    await poller.stop()
    assert poller._tasks == []
    pool.close_all.assert_awaited()


@pytest.mark.asyncio
async def test_one_failing_device_does_not_crash_others() -> None:
    devices = {d.id: d for d in load_config(REAL_YAML)}
    inv1 = devices["INV1"]
    sdm = devices["SDM630"]

    pool = _FakePool()
    pool.holding_fail = True  # inverter (FC3) reads will fail
    # SDM (FC4) reads succeed.
    sdm_plan = build_plan(sdm)
    for block in sdm_plan.blocks:
        pool.set_input(
            sdm.ip, sdm.port, sdm.slave_id,
            block.start, block.count, [0] * block.count,
        )

    store = DeviceStatusStore()
    poller = DevicePoller([inv1, sdm], pool, store)  # type: ignore[arg-type]
    await poller.start()
    await asyncio.sleep(0.1)
    await poller.stop()

    inv_state = await store.get_state("INV1")
    sdm_state = await store.get_state("SDM630")

    assert inv_state.last_failure_at is not None
    assert sdm_state.last_successful_poll_at is not None


# ---------------------------------------------------------------------------
# Block-length validation
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_poll_once_short_block_calls_mark_failed() -> None:
    """If pymodbus returns fewer registers than block.count, mark_failed() must be
    called and last_successful_poll_at must NOT be advanced."""
    devices = {d.id: d for d in load_config(REAL_YAML)}
    inv1 = devices["INV1"]
    plan = build_plan(inv1)

    pool = _FakePool()
    # Return one fewer register than expected for the first block.
    first_block = plan.blocks[0]
    short_regs = [0] * (first_block.count - 1)  # one short
    pool.set_holding(
        inv1.ip, inv1.port, inv1.slave_id,
        first_block.start, first_block.count, short_regs,
    )

    store = DeviceStatusStore()
    poller = DevicePoller([inv1], pool, store)  # type: ignore[arg-type]
    await store.register(inv1.id, inv1.polling_interval_ms)

    await poller._poll_once(plan)

    state = await store.get_state(inv1.id)
    assert state.last_failure_at is not None
    assert state.last_successful_poll_at is None
    assert state.comm_status == STATUS_OFFLINE


# ---------------------------------------------------------------------------
# All-exception decode → mark_failed
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_poll_once_all_decode_exceptions_calls_mark_failed() -> None:
    """If every tag raises an exception during decode, mark_failed() not update()."""
    from unittest.mock import patch

    devices = {d.id: d for d in load_config(REAL_YAML)}
    inv1 = devices["INV1"]
    plan = build_plan(inv1)

    pool = _FakePool()
    for block in plan.blocks:
        pool.set_holding(
            inv1.ip, inv1.port, inv1.slave_id,
            block.start, block.count, [0] * block.count,
        )

    store = DeviceStatusStore()
    poller = DevicePoller([inv1], pool, store)  # type: ignore[arg-type]
    await store.register(inv1.id, inv1.polling_interval_ms)

    # Make every decode call raise an exception.
    with patch("app.modbus.poller._decode_register", side_effect=ValueError("bad decode")):
        await poller._poll_once(plan)

    state = await store.get_state(inv1.id)
    assert state.last_failure_at is not None
    assert state.last_successful_poll_at is None
    assert state.comm_status == STATUS_OFFLINE


# ---------------------------------------------------------------------------
# Optional register isolation (Fix #6)
# ---------------------------------------------------------------------------

def test_optional_register_in_own_block() -> None:
    """INV1_Pdc_MPPT1 (optional) must be isolated in its own block."""
    devices = {d.id: d for d in load_config(REAL_YAML)}
    plan = build_plan(devices["INV1"])

    optional_blocks = [b for b in plan.blocks if b.optional]
    mandatory_blocks = [b for b in plan.blocks if not b.optional]

    assert len(optional_blocks) >= 1, "Expected at least one optional block"
    # Pdc_MPPT1 data address 40642 must be in an optional block (SMA addr = register - 1).
    pdc_in_optional = any(
        b.start <= 40642 < b.start + b.count for b in optional_blocks
    )
    assert pdc_in_optional, "INV1_Pdc_MPPT1 (addr 40642) not in an optional block"
    # No mandatory register should be in an optional block.
    pdc_in_mandatory = any(
        b.start <= 40642 < b.start + b.count for b in mandatory_blocks
    )
    assert not pdc_in_mandatory, "INV1_Pdc_MPPT1 must not share a mandatory block"


@pytest.mark.asyncio
async def test_optional_block_failure_does_not_mark_device_failed() -> None:
    """Mandatory registers decode fine even when the optional block fails."""
    devices = {d.id: d for d in load_config(REAL_YAML)}
    inv1 = devices["INV1"]
    plan = build_plan(inv1)

    pool = _FakePool()
    for block in plan.blocks:
        if not block.optional:
            # Provide zeros for all mandatory blocks.
            pool.set_holding(
                inv1.ip, inv1.port, inv1.slave_id,
                block.start, block.count, [0] * block.count,
            )
        # Optional blocks deliberately left out → _FakePool raises AssertionError,
        # which _poll_once handles gracefully for optional blocks.

    store = DeviceStatusStore()
    poller = DevicePoller([inv1], pool, store)  # type: ignore[arg-type]
    await store.register(inv1.id, inv1.polling_interval_ms)
    await poller._poll_once(plan)

    state = await store.get_state(inv1.id)
    assert state.comm_status == STATUS_RUNNING, (
        "Device must stay Running when only optional block fails"
    )
    assert state.last_successful_poll_at is not None
    assert state.last_failure_at is None
    # Optional tag must be None; mandatory tags must be decoded (zeros → 0.0).
    assert state.tags.get("INV1_Pdc_MPPT1") is None
    assert "INV1_Pac" in state.tags


@pytest.mark.asyncio
async def test_mandatory_block_failure_still_marks_device_failed() -> None:
    """Mandatory block failure must still call mark_failed() as before."""
    devices = {d.id: d for d in load_config(REAL_YAML)}
    inv1 = devices["INV1"]
    plan = build_plan(inv1)

    pool = _FakePool()
    pool.holding_fail = True  # all holding reads fail, including mandatory blocks

    store = DeviceStatusStore()
    poller = DevicePoller([inv1], pool, store)  # type: ignore[arg-type]
    await store.register(inv1.id, inv1.polling_interval_ms)
    await poller._poll_once(plan)

    state = await store.get_state(inv1.id)
    assert state.last_failure_at is not None
    assert state.comm_status == STATUS_OFFLINE

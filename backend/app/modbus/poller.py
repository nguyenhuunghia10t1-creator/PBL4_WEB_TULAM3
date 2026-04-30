"""Async polling orchestrator — one ``asyncio.Task`` per device.

Each cycle the poller:

1. Reads contiguous register blocks via :class:`ModbusClientPool`
   (data register and its scale-factor register are always in the same TCP
   request — never reuse an SF from a previous cycle).
2. Decodes each register using :mod:`app.modbus.decoders`.
3. Updates :class:`DeviceStatusStore` (success → ``update``,
   failure → ``mark_failed``).

Socket.IO emission, KPI computation, and InfluxDB writes belong to Stage 3
and are deliberately NOT in this module.
"""
from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass
from datetime import datetime, timezone

from app.modbus.client import ModbusClientPool, ModbusError
from app.modbus.decoders import (
    decode_acc32_scaled,
    decode_float32_be,
    decode_pvmet_int16_sf_minus1,
    decode_pvmet_uint16_sf0,
    decode_sunspec_scaled_value,
    to_int16,
    to_uint32,
)
from app.modbus.device_status import DeviceStatusStore
from app.modbus.register_map import DeviceConfig, RegisterDefinition

_LOG = logging.getLogger(__name__)

# Allow merging two intervals into one TCP request when the gap (number of
# unused registers between them) is at most this. Bigger = fewer round trips
# but more wasted bytes per request. Empirical safe value for SunSpec.
_MAX_BLOCK_GAP = 8
# Modbus FC03/04 spec ceiling on registers per request.
_MAX_BLOCK_COUNT = 125


@dataclass(frozen=True)
class _ReadBlock:
    fc: int
    start: int
    count: int
    optional: bool = False


@dataclass(frozen=True)
class _BlockPlan:
    """Pre-computed polling plan for a device.

    ``decode_map`` keys registers by ``id(reg)`` because ``RegisterDefinition``
    is frozen and tags are unique per device, so identity is a clean key.
    The value is ``(block_index, data_offset, sf_offset_or_None)``.
    """
    device: DeviceConfig
    blocks: tuple[_ReadBlock, ...]
    decode_map: dict[int, tuple[int, int, int | None]]


def build_plan(device: DeviceConfig) -> _BlockPlan:
    """Group ``device.register_group`` into minimal contiguous TCP blocks.

    A register's data range and its scale-factor register address are always
    forced into the **same** block (spanning interval), so a single TCP read
    yields both — never reusing an SF from a previous cycle.

    Optional registers are kept in their own blocks (never merged with
    mandatory registers) so that an optional-block failure can be degraded
    to ``None`` without failing the whole device.
    """
    # Key: (fc, optional) — prevents optional registers from merging into
    # mandatory blocks.
    intervals: dict[tuple[int, bool], list[tuple[int, int, RegisterDefinition]]] = {}
    for reg in device.register_group.registers:
        data_start = reg.address
        data_end = reg.address + reg.quantity - 1
        if reg.scale_address is not None:
            start = min(data_start, reg.scale_address)
            end = max(data_end, reg.scale_address)
        else:
            start, end = data_start, data_end
        intervals.setdefault((reg.fc, reg.optional), []).append((start, end, reg))

    blocks: list[_ReadBlock] = []
    decode_map: dict[int, tuple[int, int, int | None]] = {}

    for (fc, is_optional) in sorted(intervals.keys()):
        items = sorted(intervals[(fc, is_optional)], key=lambda it: it[0])
        merged: list[list] = []  # [start, end, [regs]]
        for start, end, reg in items:
            if merged:
                cur_start, cur_end, cur_regs = merged[-1]
                gap = start - cur_end - 1
                new_count = max(cur_end, end) - cur_start + 1
                if gap <= _MAX_BLOCK_GAP and new_count <= _MAX_BLOCK_COUNT:
                    merged[-1][1] = max(cur_end, end)
                    cur_regs.append(reg)
                    continue
            merged.append([start, end, [reg]])

        for m_start, m_end, regs in merged:
            block_index = len(blocks)
            blocks.append(
                _ReadBlock(
                    fc=fc,
                    start=m_start,
                    count=m_end - m_start + 1,
                    optional=is_optional,
                )
            )
            for reg in regs:
                data_off = reg.address - m_start
                sf_off = (
                    reg.scale_address - m_start
                    if reg.scale_address is not None
                    else None
                )
                decode_map[id(reg)] = (block_index, data_off, sf_off)

    return _BlockPlan(
        device=device,
        blocks=tuple(blocks),
        decode_map=decode_map,
    )


def _decode_register(
    reg: RegisterDefinition,
    block_registers: list[int],
    data_off: int,
    sf_off: int | None,
) -> float | None:
    """Decode a single register entry from its already-read block."""
    dt = reg.data_type
    value: float | None

    if dt == "uint16_sf":
        assert sf_off is not None
        value = decode_sunspec_scaled_value(
            block_registers[data_off],
            block_registers[sf_off],
            signed_value=False,
        )
    elif dt == "int16_sf":
        assert sf_off is not None
        value = decode_sunspec_scaled_value(
            block_registers[data_off],
            block_registers[sf_off],
            signed_value=True,
        )
    elif dt == "acc32_sf":
        assert sf_off is not None
        value = decode_acc32_scaled(
            block_registers[data_off],
            block_registers[data_off + 1],
            block_registers[sf_off],
        )
    elif dt == "float32":
        value = decode_float32_be(
            block_registers[data_off : data_off + 2]
        )
    elif dt == "uint32":
        value = float(
            to_uint32(
                block_registers[data_off],
                block_registers[data_off + 1],
            )
        )
    elif dt == "uint16":
        if reg.scale_factor == 0:
            value = decode_pvmet_uint16_sf0(block_registers[data_off])
        else:
            value = float(block_registers[data_off])
    elif dt == "int16":
        if reg.scale_factor == -1:
            value = decode_pvmet_int16_sf_minus1(block_registers[data_off])
        else:
            value = float(to_int16(block_registers[data_off]))
    else:
        raise ValueError(
            f"unknown data_type {dt!r} on register {reg.tag!r}"
        )

    if value is not None and reg.display_scale is not None:
        value = value * reg.display_scale
    return value


class DevicePoller:
    """Spawns one ``asyncio.Task`` per device. Cancel-safe."""

    def __init__(
        self,
        devices: list[DeviceConfig],
        client_pool: ModbusClientPool,
        status_store: DeviceStatusStore,
    ) -> None:
        self._devices = list(devices)
        self._pool = client_pool
        self._store = status_store
        self._plans = [build_plan(d) for d in self._devices]
        self._tasks: list[asyncio.Task[None]] = []
        self._shutdown = asyncio.Event()

    async def start(self) -> None:
        for d in self._devices:
            expected_tags = [r.tag for r in d.register_group.registers]
            await self._store.register(d.id, d.polling_interval_ms, expected_tags)
        self._shutdown.clear()
        self._tasks = [
            asyncio.create_task(
                self._poll_loop(plan), name=f"poll-{plan.device.id}"
            )
            for plan in self._plans
        ]

    async def stop(self) -> None:
        """Cancel polling tasks and close all client connections."""
        self._shutdown.set()
        for task in self._tasks:
            task.cancel()
        await asyncio.gather(*self._tasks, return_exceptions=True)
        self._tasks = []
        await self._pool.close_all()

    # ------------------------------------------------------------------
    # Internals (unit-testable, used by tests as well)
    # ------------------------------------------------------------------
    async def _poll_loop(self, plan: _BlockPlan) -> None:
        device = plan.device
        interval_s = device.polling_interval_ms / 1000.0
        try:
            while not self._shutdown.is_set():
                cycle_start = time.monotonic()
                await self._poll_once(plan)
                elapsed = time.monotonic() - cycle_start
                sleep_for = max(0.0, interval_s - elapsed)
                if self._shutdown.is_set():
                    return
                if sleep_for > 0:
                    try:
                        await asyncio.wait_for(
                            self._shutdown.wait(), timeout=sleep_for
                        )
                        return  # shutdown signalled during sleep
                    except asyncio.TimeoutError:
                        pass
        except asyncio.CancelledError:
            _LOG.info("poll task cancelled: %s", device.id)
            raise

    async def _poll_once(self, plan: _BlockPlan) -> None:
        device = plan.device
        # None means the block was not read (optional block unavailable).
        block_registers: list[list[int] | None] = [None] * len(plan.blocks)

        for i, block in enumerate(plan.blocks):
            try:
                if block.fc == 3:
                    regs = await self._pool.read_holding_registers(
                        device.ip, device.port, device.slave_id,
                        block.start, block.count,
                    )
                elif block.fc == 4:
                    regs = await self._pool.read_input_registers(
                        device.ip, device.port, device.slave_id,
                        block.start, block.count,
                    )
                else:
                    raise ValueError(f"unsupported fc={block.fc}")

                if len(regs) != block.count:
                    _LOG.warning(
                        "block length mismatch %s fc=%s start=%s: "
                        "expected %s got %s",
                        device.id, block.fc, block.start, block.count, len(regs),
                    )
                    if block.optional:
                        continue
                    await self._store.mark_failed(
                        device.id, datetime.now(timezone.utc)
                    )
                    return

                block_registers[i] = regs

            except ModbusError as exc:
                if block.optional:
                    _LOG.warning(
                        "optional block unavailable %s fc=%s start=%s: %s",
                        device.id, block.fc, block.start, exc,
                    )
                    continue
                _LOG.warning("poll fail %s: %s", device.id, exc)
                await self._store.mark_failed(
                    device.id, datetime.now(timezone.utc)
                )
                return
            except asyncio.CancelledError:
                raise
            except Exception:  # noqa: BLE001
                if block.optional:
                    _LOG.warning(
                        "optional block error %s fc=%s start=%s",
                        device.id, block.fc, block.start, exc_info=True,
                    )
                    continue
                _LOG.exception("unexpected read error %s", device.id)
                await self._store.mark_failed(
                    device.id, datetime.now(timezone.utc)
                )
                return

        decoded: dict[str, float | None] = {}
        decode_exception_count = 0
        mandatory_count = sum(
            1 for r in device.register_group.registers if not r.optional
        )
        for reg in device.register_group.registers:
            block_idx, data_off, sf_off = plan.decode_map[id(reg)]
            if block_registers[block_idx] is None:
                # Block was not read — optional block unavailable; degrade to None.
                decoded[reg.tag] = None
                continue
            try:
                decoded[reg.tag] = _decode_register(
                    reg, block_registers[block_idx], data_off, sf_off
                )
            except Exception:  # noqa: BLE001
                _LOG.exception(
                    "decode fail device=%s tag=%s", device.id, reg.tag
                )
                decoded[reg.tag] = None
                if not reg.optional:
                    decode_exception_count += 1

        # If every mandatory tag failed via exception, do not advance
        # last_successful_poll_at.  None from a SunSpec 0x8000 sentinel
        # is a valid decoded value, not a failure.
        if mandatory_count > 0 and decode_exception_count == mandatory_count:
            _LOG.warning(
                "all %d mandatory tags failed to decode for %s — marking failed",
                decode_exception_count, device.id,
            )
            await self._store.mark_failed(
                device.id, datetime.now(timezone.utc)
            )
            return

        await self._store.update(
            device.id, decoded, datetime.now(timezone.utc)
        )

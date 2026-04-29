"""Tests for backend/app/modbus/client.py — Step 2.2.

Mocks pymodbus so no real TCP connection is opened.
"""
from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from pymodbus.exceptions import ConnectionException

from app.modbus.client import (
    ModbusClientPool,
    ModbusConnectionError,
    ModbusReadError,
)


def _ok_result(registers: list[int]) -> SimpleNamespace:
    """Build a fake pymodbus response object."""
    return SimpleNamespace(
        registers=registers,
        isError=lambda: False,
    )


def _err_result() -> SimpleNamespace:
    return SimpleNamespace(
        registers=[],
        isError=lambda: True,
    )


def _build_fake_client(read_holding=None, read_input=None):
    """Create a MagicMock that imitates AsyncModbusTcpClient enough for the pool."""
    fc = MagicMock(name="AsyncModbusTcpClient")
    fc.connected = True
    fc.connect = AsyncMock(return_value=True)
    fc.close = MagicMock(return_value=None)
    fc.read_holding_registers = AsyncMock(
        side_effect=read_holding if read_holding is not None else [_ok_result([0])]
    )
    fc.read_input_registers = AsyncMock(
        side_effect=read_input if read_input is not None else [_ok_result([0])]
    )
    return fc


@pytest.mark.asyncio
async def test_read_holding_registers_returns_list() -> None:
    pool = ModbusClientPool(timeout_s=1.0, max_retries=0)
    fc = _build_fake_client(read_holding=[_ok_result([10, 20, 30])])
    pool._build_client = lambda ip, port: fc  # type: ignore[method-assign]

    result = await pool.read_holding_registers(
        "1.2.3.4", 502, slave_id=1, address=0, count=3
    )

    assert result == [10, 20, 30]
    fc.read_holding_registers.assert_awaited_once_with(
        address=0, count=3, slave=1
    )
    fc.connect.assert_awaited_once()


@pytest.mark.asyncio
async def test_read_input_registers_returns_list() -> None:
    pool = ModbusClientPool(timeout_s=1.0, max_retries=0)
    fc = _build_fake_client(read_input=[_ok_result([5, 6])])
    pool._build_client = lambda ip, port: fc  # type: ignore[method-assign]

    result = await pool.read_input_registers(
        "1.2.3.4", 502, slave_id=2, address=52, count=2
    )

    assert result == [5, 6]
    fc.read_input_registers.assert_awaited_once_with(
        address=52, count=2, slave=2
    )


@pytest.mark.asyncio
async def test_modbus_exception_response_raises_read_error_no_retry() -> None:
    pool = ModbusClientPool(timeout_s=1.0, max_retries=3)
    fc = _build_fake_client(read_holding=[_err_result(), _err_result()])
    pool._build_client = lambda ip, port: fc  # type: ignore[method-assign]

    with pytest.raises(ModbusReadError):
        await pool.read_holding_registers(
            "1.2.3.4", 502, slave_id=1, address=0, count=1
        )

    # ModbusReadError must NOT retry — exactly one call.
    assert fc.read_holding_registers.await_count == 1


@pytest.mark.asyncio
async def test_connection_failure_retries_and_raises_connection_error() -> None:
    pool = ModbusClientPool(timeout_s=1.0, max_retries=2)
    fc = _build_fake_client(
        read_holding=[ConnectionException("boom")] * 5
    )
    pool._build_client = lambda ip, port: fc  # type: ignore[method-assign]

    with pytest.raises(ModbusConnectionError):
        await pool.read_holding_registers(
            "1.2.3.4", 502, slave_id=1, address=0, count=1
        )

    # 1 try + 2 retries == 3 calls total.
    assert fc.read_holding_registers.await_count == 3


@pytest.mark.asyncio
async def test_pool_keyed_by_ip_port_not_just_ip() -> None:
    """Two devices on the same IP but different ports must each get a client."""
    pool = ModbusClientPool(timeout_s=1.0, max_retries=0)

    built: list[tuple[str, int]] = []

    def factory(ip: str, port: int):
        built.append((ip, port))
        return _build_fake_client(read_holding=[_ok_result([1])])

    pool._build_client = factory  # type: ignore[method-assign]

    await pool.read_holding_registers("1.2.3.4", 502, 1, 0, 1)
    await pool.read_holding_registers("1.2.3.4", 503, 1, 0, 1)

    assert built == [("1.2.3.4", 502), ("1.2.3.4", 503)]


@pytest.mark.asyncio
async def test_same_ip_port_different_slaves_share_one_client() -> None:
    pool = ModbusClientPool(timeout_s=1.0, max_retries=0)
    fc = _build_fake_client(
        read_holding=[_ok_result([1]), _ok_result([2])]
    )
    factory_calls = []

    def factory(ip: str, port: int):
        factory_calls.append((ip, port))
        return fc

    pool._build_client = factory  # type: ignore[method-assign]

    await pool.read_holding_registers("1.2.3.4", 502, 1, 0, 1)
    await pool.read_holding_registers("1.2.3.4", 502, 2, 0, 1)

    assert len(factory_calls) == 1
    assert fc.read_holding_registers.await_count == 2
    # The two reads carried different slave IDs.
    assert fc.read_holding_registers.await_args_list[0].kwargs["slave"] == 1
    assert fc.read_holding_registers.await_args_list[1].kwargs["slave"] == 2


@pytest.mark.asyncio
async def test_connect_failure_is_retried_and_raises_connection_error() -> None:
    """If _ensure_connected raises ModbusConnectionError (connect() returns False),
    the retry loop must catch it and retry, not let it bypass retries."""
    pool = ModbusClientPool(timeout_s=1.0, max_retries=2)

    build_calls = 0

    def factory(ip: str, port: int):
        nonlocal build_calls
        build_calls += 1
        fc = MagicMock(name="AsyncModbusTcpClient")
        fc.connected = False  # already-connected check fails
        fc.connect = AsyncMock(return_value=False)  # connect returns False
        fc.close = MagicMock(return_value=None)
        fc.read_holding_registers = AsyncMock()
        fc.read_input_registers = AsyncMock()
        return fc

    pool._build_client = factory  # type: ignore[method-assign]

    with pytest.raises(ModbusConnectionError):
        await pool.read_holding_registers("1.2.3.4", 502, slave_id=1, address=0, count=1)

    # max_retries=2 → 1 initial + 2 retries = 3 build attempts.
    assert build_calls == 3


@pytest.mark.asyncio
async def test_disconnect_closes_and_forgets_client() -> None:
    pool = ModbusClientPool(timeout_s=1.0, max_retries=0)
    fc = _build_fake_client(read_holding=[_ok_result([1])])
    pool._build_client = lambda ip, port: fc  # type: ignore[method-assign]

    await pool.connect("1.2.3.4", 502)
    await pool.disconnect("1.2.3.4", 502)

    fc.close.assert_called_once()
    assert ("1.2.3.4", 502) not in pool._clients

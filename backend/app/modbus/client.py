"""Async Modbus TCP client pool, keyed by (ip, port).

Multiple slave IDs share the same TCP connection per (ip, port) — typical for
RTU-over-TCP gateways (e.g. SDM630, PVmet75) where one IP fronts several
RS-485 devices. Concurrent reads against the same connection are serialised
with an ``asyncio.Lock`` to avoid interleaved Modbus frames on the wire.

pymodbus 3.x API: ``read_holding_registers(address, count, slave)``.
"""
from __future__ import annotations

import asyncio
import logging

from pymodbus.client import AsyncModbusTcpClient
from pymodbus.exceptions import ConnectionException, ModbusException

_LOG = logging.getLogger(__name__)

_DEFAULT_TIMEOUT_S = 3.0
_DEFAULT_MAX_RETRIES = 3
_BASE_BACKOFF_S = 0.1  # exponential backoff: 0.1, 0.2, 0.4 ...


class ModbusError(Exception):
    """Base error for the pool."""


class ModbusConnectionError(ModbusError):
    """TCP-level connection or socket failure (likely transient)."""


class ModbusReadError(ModbusError):
    """Slave returned a Modbus exception response (illegal address, etc.)."""


class ModbusClientPool:
    """Pool of ``AsyncModbusTcpClient`` instances, keyed by ``(ip, port)``."""

    def __init__(
        self,
        timeout_s: float = _DEFAULT_TIMEOUT_S,
        max_retries: int = _DEFAULT_MAX_RETRIES,
    ) -> None:
        self._timeout_s = timeout_s
        self._max_retries = max_retries
        self._clients: dict[tuple[str, int], AsyncModbusTcpClient] = {}
        self._locks: dict[tuple[str, int], asyncio.Lock] = {}
        self._registry_lock = asyncio.Lock()

    # ------------------------------------------------------------------
    # Public connection management
    # ------------------------------------------------------------------
    async def connect(self, ip: str, port: int) -> None:
        await self._ensure_connected(ip, port)

    async def disconnect(self, ip: str, port: int) -> None:
        key = (ip, port)
        async with self._registry_lock:
            client = self._clients.pop(key, None)
        if client is not None:
            try:
                client.close()
            except Exception:  # noqa: BLE001 — best-effort cleanup
                _LOG.debug("error closing modbus client %s:%s", ip, port, exc_info=True)

    async def close_all(self) -> None:
        async with self._registry_lock:
            keys = list(self._clients.keys())
        for ip, port in keys:
            await self.disconnect(ip, port)

    # ------------------------------------------------------------------
    # Public read methods
    # ------------------------------------------------------------------
    async def read_holding_registers(
        self,
        ip: str,
        port: int,
        slave_id: int,
        address: int,
        count: int,
    ) -> list[int]:
        return await self._read("holding", ip, port, slave_id, address, count)

    async def read_input_registers(
        self,
        ip: str,
        port: int,
        slave_id: int,
        address: int,
        count: int,
    ) -> list[int]:
        return await self._read("input", ip, port, slave_id, address, count)

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------
    async def _read(
        self,
        kind: str,
        ip: str,
        port: int,
        slave_id: int,
        address: int,
        count: int,
    ) -> list[int]:
        last_exc: Exception | None = None
        attempts = self._max_retries + 1  # 1 try + N retries
        for attempt in range(attempts):
            try:
                client = await self._ensure_connected(ip, port)
                lock = self._locks[(ip, port)]
                async with lock:
                    if kind == "holding":
                        result = await client.read_holding_registers(
                            address=address, count=count, slave=slave_id
                        )
                    else:
                        result = await client.read_input_registers(
                            address=address, count=count, slave=slave_id
                        )
                if result.isError():
                    # Slave-level exception response — retry won't help.
                    raise ModbusReadError(
                        f"Modbus exception from {ip}:{port} slave={slave_id} "
                        f"addr={address} count={count}: {result}"
                    )
                return list(result.registers)
            except ModbusReadError:
                raise
            except (ConnectionException, asyncio.TimeoutError, OSError,
                    ModbusConnectionError) as exc:
                last_exc = exc
                _LOG.warning(
                    "modbus read failed %s:%s slave=%s addr=%s count=%s "
                    "attempt=%s/%s: %s",
                    ip, port, slave_id, address, count,
                    attempt + 1, attempts, exc,
                )
                # Force a fresh TCP socket on the next attempt.
                await self.disconnect(ip, port)
                if attempt < attempts - 1:
                    await asyncio.sleep(_BASE_BACKOFF_S * (2 ** attempt))
            except ModbusException as exc:
                last_exc = exc
                _LOG.warning(
                    "modbus protocol error %s:%s slave=%s addr=%s count=%s: %s",
                    ip, port, slave_id, address, count, exc,
                )
                if attempt < attempts - 1:
                    await asyncio.sleep(_BASE_BACKOFF_S * (2 ** attempt))
        raise ModbusConnectionError(
            f"Failed to read {kind} registers from {ip}:{port} "
            f"slave={slave_id} addr={address} count={count} after "
            f"{attempts} attempts: {last_exc}"
        ) from last_exc

    async def _ensure_connected(
        self, ip: str, port: int
    ) -> AsyncModbusTcpClient:
        key = (ip, port)
        async with self._registry_lock:
            client = self._clients.get(key)
            lock = self._locks.get(key)
            if lock is None:
                lock = asyncio.Lock()
                self._locks[key] = lock
        if client is not None and client.connected:
            return client

        new_client = self._build_client(ip, port)
        ok = await new_client.connect()
        if not ok or not new_client.connected:
            raise ModbusConnectionError(
                f"Cannot connect to Modbus TCP {ip}:{port}"
            )
        async with self._registry_lock:
            existing = self._clients.get(key)
            if existing is not None and existing.connected:
                # Lost the race against a concurrent caller — reuse theirs.
                new_client.close()
                return existing
            self._clients[key] = new_client
        return new_client

    def _build_client(self, ip: str, port: int) -> AsyncModbusTcpClient:
        # Factored out so tests can monkey-patch a mock factory.
        return AsyncModbusTcpClient(host=ip, port=port, timeout=self._timeout_s)

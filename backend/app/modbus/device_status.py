"""In-memory device-state store with stale/offline detection.

Thresholds (per ``docs/system_architecture.md`` §6):

* ``stale``  : ``now − last_successful_poll_at > 2 × polling_interval_ms``
  Keep last known values; flag ``stale=True``.
* ``offline``: ``now − last_successful_poll_at > 5 × polling_interval_ms``
  **Null** every tag value — never present old values as current.

Per-device ``comm_status`` strings: ``"Running"`` | ``"Stale"`` | ``"Offline"``.
This is the internal Modbus communication state — NOT the same as the
higher-level ``INVx_Status`` or ``System_Status`` (``"Normal"`` | ``"Warning"``
| ``"Fault"`` | ``"Offline"``) which are Stage 3 computed fields.
"""
from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import datetime, timezone

STATUS_RUNNING = "Running"
STATUS_STALE = "Stale"
STATUS_OFFLINE = "Offline"


@dataclass
class DeviceState:
    device_id: str
    polling_interval_ms: int
    last_successful_poll_at: datetime | None = None
    last_update_at: datetime | None = None
    last_failure_at: datetime | None = None
    comm_status: str = STATUS_OFFLINE
    stale: bool = False
    # Canonical set of tags for this device, fixed at registration time.
    # Used to null ALL tags on offline — not just the subset last seen in update().
    expected_tags: tuple[str, ...] = field(default_factory=tuple)
    tags: dict[str, float | None] = field(default_factory=dict)


class DeviceNotRegisteredError(KeyError):
    """Raised when a caller refers to a device that was never registered."""


class DeviceStatusStore:
    """Thread-safe in-memory state for all polled devices.

    A separate ``asyncio.Lock`` per device serialises concurrent
    update/read on the same record. The registry-level lock only guards the
    dictionary structure (adding/removing devices), not the individual
    states.
    """

    def __init__(self) -> None:
        self._states: dict[str, DeviceState] = {}
        self._locks: dict[str, asyncio.Lock] = {}
        self._registry_lock = asyncio.Lock()

    # ------------------------------------------------------------------
    # Registration
    # ------------------------------------------------------------------
    async def register(
        self,
        device_id: str,
        polling_interval_ms: int,
        expected_tags: list[str] | None = None,
    ) -> None:
        """Add a device to the store. Idempotent.

        ``expected_tags`` pre-populates the tag dict with ``None`` values so
        callers can always enumerate all tags for a device, even before the
        first successful poll.
        """
        async with self._registry_lock:
            if device_id not in self._states:
                initial_tags: dict[str, float | None] = (
                    {t: None for t in expected_tags} if expected_tags else {}
                )
                self._states[device_id] = DeviceState(
                    device_id=device_id,
                    polling_interval_ms=polling_interval_ms,
                    expected_tags=tuple(expected_tags) if expected_tags else (),
                    tags=initial_tags,
                )
                self._locks[device_id] = asyncio.Lock()

    # ------------------------------------------------------------------
    # Mutation
    # ------------------------------------------------------------------
    async def update(
        self,
        device_id: str,
        tags: dict[str, float | None],
        timestamp: datetime,
    ) -> None:
        """Record a successful poll: store decoded tags + timestamps."""
        lock = self._require_lock(device_id)
        async with lock:
            state = self._states[device_id]
            state.last_successful_poll_at = timestamp
            state.last_update_at = timestamp
            state.tags = dict(tags)
            state.stale = False
            state.comm_status = STATUS_RUNNING

    async def mark_failed(self, device_id: str, timestamp: datetime) -> None:
        """Record a failed poll attempt.

        ``last_successful_poll_at`` and ``last_update_at`` are intentionally
        NOT touched — they reflect the last *successful* data update only.
        """
        lock = self._require_lock(device_id)
        async with lock:
            state = self._states[device_id]
            state.last_failure_at = timestamp
            self._refresh_status_locked(state, now=timestamp)

    # ------------------------------------------------------------------
    # Read
    # ------------------------------------------------------------------
    async def get_state(
        self, device_id: str, now: datetime | None = None
    ) -> DeviceState:
        """Return a defensive copy of the device state, with comm_status freshly
        re-evaluated against ``now`` (defaults to ``datetime.now(UTC)``).
        """
        if now is None:
            now = datetime.now(timezone.utc)
        lock = self._require_lock(device_id)
        async with lock:
            state = self._states[device_id]
            self._refresh_status_locked(state, now=now)
            return _snapshot(state)

    async def all_states(
        self, now: datetime | None = None
    ) -> dict[str, DeviceState]:
        if now is None:
            now = datetime.now(timezone.utc)
        async with self._registry_lock:
            ids = list(self._states.keys())
        return {did: await self.get_state(did, now=now) for did in ids}

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------
    def _require_lock(self, device_id: str) -> asyncio.Lock:
        lock = self._locks.get(device_id)
        if lock is None:
            raise DeviceNotRegisteredError(
                f"device {device_id!r} not registered — call register() first"
            )
        return lock

    @staticmethod
    def _refresh_status_locked(state: DeviceState, *, now: datetime) -> None:
        last = state.last_successful_poll_at
        interval_ms = state.polling_interval_ms
        if last is None:
            state.comm_status = STATUS_OFFLINE
            state.stale = False
            state.tags = _null_all(state)
            return
        elapsed_ms = (now - last).total_seconds() * 1000.0
        if elapsed_ms > 5 * interval_ms:
            state.comm_status = STATUS_OFFLINE
            state.stale = False
            # CRITICAL: do NOT keep old values once offline.
            # Null ALL expected_tags, not just the subset last seen in update().
            state.tags = _null_all(state)
        elif elapsed_ms > 2 * interval_ms:
            state.comm_status = STATUS_STALE
            state.stale = True
            # last values kept as-is
        else:
            state.comm_status = STATUS_RUNNING
            state.stale = False


def _null_all(state: DeviceState) -> dict[str, None]:
    """Return a dict of all expected tags set to None.

    Falls back to current state.tags keys when no expected_tags were registered
    (e.g., legacy callers that omit expected_tags from register()).
    """
    keys = state.expected_tags if state.expected_tags else state.tags.keys()
    return {tag: None for tag in keys}


def _snapshot(state: DeviceState) -> DeviceState:
    return DeviceState(
        device_id=state.device_id,
        polling_interval_ms=state.polling_interval_ms,
        last_successful_poll_at=state.last_successful_poll_at,
        last_update_at=state.last_update_at,
        last_failure_at=state.last_failure_at,
        comm_status=state.comm_status,
        stale=state.stale,
        expected_tags=state.expected_tags,
        tags=dict(state.tags),
    )

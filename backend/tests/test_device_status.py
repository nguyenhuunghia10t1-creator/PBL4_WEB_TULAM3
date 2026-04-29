"""Tests for backend/app/modbus/device_status.py — Step 2.4."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from app.modbus.device_status import (
    STATUS_OFFLINE,
    STATUS_RUNNING,
    STATUS_STALE,
    DeviceNotRegisteredError,
    DeviceStatusStore,
)

POLL_MS = 2000  # 2 second polling, like INV1..INV4 / SDM630
INV1_TAGS = ["INV1_Pac", "INV1_Uac", "INV1_Iac"]


@pytest.fixture
def t0() -> datetime:
    return datetime(2026, 4, 29, 12, 0, 0, tzinfo=timezone.utc)


@pytest.mark.asyncio
async def test_unregistered_device_raises() -> None:
    store = DeviceStatusStore()
    with pytest.raises(DeviceNotRegisteredError):
        await store.update("INV1", {"INV1_Pac": 1.0}, datetime.now(timezone.utc))


@pytest.mark.asyncio
async def test_initial_state_is_offline_no_tags(t0: datetime) -> None:
    """register() without expected_tags → empty tag dict."""
    store = DeviceStatusStore()
    await store.register("INV1", POLL_MS)
    state = await store.get_state("INV1", now=t0)
    assert state.comm_status == STATUS_OFFLINE
    assert state.stale is False
    assert state.tags == {}
    assert state.last_successful_poll_at is None


@pytest.mark.asyncio
async def test_initial_state_offline_with_expected_tags(t0: datetime) -> None:
    """register() with expected_tags → all tags pre-set to None (offline)."""
    store = DeviceStatusStore()
    await store.register("INV1", POLL_MS, expected_tags=INV1_TAGS)
    state = await store.get_state("INV1", now=t0)
    assert state.comm_status == STATUS_OFFLINE
    assert state.tags == {"INV1_Pac": None, "INV1_Uac": None, "INV1_Iac": None}
    assert state.last_successful_poll_at is None


@pytest.mark.asyncio
async def test_update_marks_running(t0: datetime) -> None:
    store = DeviceStatusStore()
    await store.register("INV1", POLL_MS, expected_tags=INV1_TAGS)
    await store.update("INV1", {"INV1_Pac": 4.2, "INV1_Uac": 230.0}, t0)

    state = await store.get_state("INV1", now=t0)
    assert state.comm_status == STATUS_RUNNING
    assert state.stale is False
    assert state.tags == {"INV1_Pac": 4.2, "INV1_Uac": 230.0}
    assert state.last_successful_poll_at == t0
    assert state.last_update_at == t0


@pytest.mark.asyncio
async def test_within_one_interval_still_running(t0: datetime) -> None:
    store = DeviceStatusStore()
    await store.register("INV1", POLL_MS, expected_tags=INV1_TAGS)
    await store.update("INV1", {"INV1_Pac": 4.2}, t0)

    later = t0 + timedelta(milliseconds=POLL_MS + 500)  # 1.25 × interval
    state = await store.get_state("INV1", now=later)
    assert state.comm_status == STATUS_RUNNING


@pytest.mark.asyncio
async def test_after_2x_interval_goes_stale_keeps_values(t0: datetime) -> None:
    store = DeviceStatusStore()
    await store.register("INV1", POLL_MS, expected_tags=INV1_TAGS)
    await store.update("INV1", {"INV1_Pac": 4.2, "INV1_Uac": 230.0}, t0)

    later = t0 + timedelta(milliseconds=POLL_MS * 2 + 500)  # 2.25 × interval
    state = await store.get_state("INV1", now=later)
    assert state.comm_status == STATUS_STALE
    assert state.stale is True
    # Stale must preserve last known values.
    assert state.tags == {"INV1_Pac": 4.2, "INV1_Uac": 230.0}
    # last_successful_poll_at unchanged.
    assert state.last_successful_poll_at == t0


@pytest.mark.asyncio
async def test_after_5x_interval_goes_offline_nulls_all_expected_tags(t0: datetime) -> None:
    """Offline must null ALL expected_tags, even tags absent from the last update()."""
    store = DeviceStatusStore()
    # Register 3 tags, but update only 2 — INV1_Iac is never written.
    await store.register("INV1", POLL_MS, expected_tags=INV1_TAGS)
    await store.update("INV1", {"INV1_Pac": 4.2, "INV1_Uac": 230.0}, t0)

    later = t0 + timedelta(milliseconds=POLL_MS * 5 + 1)
    state = await store.get_state("INV1", now=later)
    assert state.comm_status == STATUS_OFFLINE
    assert state.stale is False
    # All 3 expected tags must be None — not just the 2 seen in update().
    assert state.tags == {"INV1_Pac": None, "INV1_Uac": None, "INV1_Iac": None}


@pytest.mark.asyncio
async def test_returning_to_running_after_offline(t0: datetime) -> None:
    store = DeviceStatusStore()
    await store.register("INV1", POLL_MS, expected_tags=INV1_TAGS)
    await store.update("INV1", {"INV1_Pac": 4.2}, t0)
    later = t0 + timedelta(milliseconds=POLL_MS * 6)
    state = await store.get_state("INV1", now=later)
    assert state.comm_status == STATUS_OFFLINE

    # Device comes back online.
    t_recover = later + timedelta(milliseconds=10)
    await store.update("INV1", {"INV1_Pac": 5.0}, t_recover)
    state = await store.get_state("INV1", now=t_recover)
    assert state.comm_status == STATUS_RUNNING
    assert state.tags == {"INV1_Pac": 5.0}


@pytest.mark.asyncio
async def test_mark_failed_does_not_change_last_successful_or_update(t0: datetime) -> None:
    """mark_failed() must not touch last_successful_poll_at or last_update_at."""
    store = DeviceStatusStore()
    await store.register("INV1", POLL_MS, expected_tags=INV1_TAGS)
    await store.update("INV1", {"INV1_Pac": 4.2}, t0)

    fail_time = t0 + timedelta(milliseconds=500)
    await store.mark_failed("INV1", fail_time)

    state = await store.get_state("INV1", now=fail_time)
    # Successful timestamps must be unchanged.
    assert state.last_successful_poll_at == t0
    assert state.last_update_at == t0
    # Failure timestamp recorded.
    assert state.last_failure_at == fail_time
    # Still inside 1× interval window since last success.
    assert state.comm_status == STATUS_RUNNING


@pytest.mark.asyncio
async def test_mark_failed_before_any_poll_stays_offline(t0: datetime) -> None:
    """mark_failed() before first successful poll must not change comm_status from Offline."""
    store = DeviceStatusStore()
    await store.register("INV1", POLL_MS, expected_tags=INV1_TAGS)

    await store.mark_failed("INV1", t0)

    state = await store.get_state("INV1", now=t0)
    assert state.comm_status == STATUS_OFFLINE
    assert state.last_successful_poll_at is None
    assert state.last_update_at is None
    assert state.last_failure_at == t0
    # Tags remain all-None.
    assert all(v is None for v in state.tags.values())


@pytest.mark.asyncio
async def test_pvmet_uses_5s_interval(t0: datetime) -> None:
    """PVmet75 polls every 5000 ms → stale at 10s, offline at 25s."""
    store = DeviceStatusStore()
    await store.register("PVmet75", 5000, expected_tags=["PVmet_Irradiance"])
    await store.update("PVmet75", {"PVmet_Irradiance": 800.0}, t0)

    # 9s elapsed → still running (< 2 × 5000ms)
    s = await store.get_state("PVmet75", now=t0 + timedelta(seconds=9))
    assert s.comm_status == STATUS_RUNNING

    # 11s elapsed → stale
    s = await store.get_state("PVmet75", now=t0 + timedelta(seconds=11))
    assert s.comm_status == STATUS_STALE

    # 26s elapsed → offline
    s = await store.get_state("PVmet75", now=t0 + timedelta(seconds=26))
    assert s.comm_status == STATUS_OFFLINE
    assert s.tags == {"PVmet_Irradiance": None}


@pytest.mark.asyncio
async def test_get_state_returns_defensive_copy(t0: datetime) -> None:
    store = DeviceStatusStore()
    await store.register("INV1", POLL_MS, expected_tags=INV1_TAGS)
    await store.update("INV1", {"INV1_Pac": 4.2}, t0)

    snap = await store.get_state("INV1", now=t0)
    snap.tags["INV1_Pac"] = 999.0  # mutate the copy
    snap.comm_status = "MUTATED"

    snap2 = await store.get_state("INV1", now=t0)
    assert snap2.tags == {"INV1_Pac": 4.2}
    assert snap2.comm_status == STATUS_RUNNING


@pytest.mark.asyncio
async def test_all_states_returns_every_registered_device(t0: datetime) -> None:
    store = DeviceStatusStore()
    await store.register("INV1", 2000, expected_tags=["INV1_Pac"])
    await store.register("PVmet75", 5000, expected_tags=["PVmet_Irradiance"])
    await store.update("INV1", {"INV1_Pac": 1.0}, t0)
    # PVmet75 never updated.

    states = await store.all_states(now=t0)
    assert set(states.keys()) == {"INV1", "PVmet75"}
    assert states["INV1"].comm_status == STATUS_RUNNING
    assert states["PVmet75"].comm_status == STATUS_OFFLINE

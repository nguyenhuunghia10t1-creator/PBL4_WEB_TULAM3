"""Tests for backend/app/history.py — Step 3.4."""
from __future__ import annotations

from datetime import datetime, timezone
from unittest.mock import MagicMock

import pytest

from app.history import (
    build_flux_query,
    query_power_history,
    validate_interval,
    validate_range,
)


# ---------------------------------------------------------------------------
# Input validation
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("good", ["-24h", "-30m", "-1d", "now()", "2026-04-29T00:00:00Z", "1h", "0s"])
def test_validate_range_accepts_valid(good: str) -> None:
    assert validate_range(good, field="start") == good


@pytest.mark.parametrize(
    "bad",
    [
        "24h; drop", "$(rm -rf /)", "'-OR-1=1", "abc", "",
        "now() |> drop", "select * from bucket",
    ],
)
def test_validate_range_rejects_bad(bad: str) -> None:
    with pytest.raises(ValueError, match="invalid start"):
        validate_range(bad, field="start")


@pytest.mark.parametrize("good", ["1h", "30m", "5s", "1d", "1w"])
def test_validate_interval_accepts_valid(good: str) -> None:
    assert validate_interval(good) == good


@pytest.mark.parametrize("bad", ["1y", "1M", "0", "abc", "1h; drop"])
def test_validate_interval_rejects_bad(bad: str) -> None:
    with pytest.raises(ValueError, match="invalid interval"):
        validate_interval(bad)


# ---------------------------------------------------------------------------
# Flux query composition
# ---------------------------------------------------------------------------

def test_build_flux_query_includes_bucket_and_range() -> None:
    flux = build_flux_query("-24h", "now()", "1h", "pv_data")
    assert 'from(bucket: "pv_data")' in flux
    assert "range(start: -24h, stop: now())" in flux
    assert "every: 1h" in flux
    assert '"P_total"' in flux
    assert '"E_total"' in flux


# ---------------------------------------------------------------------------
# query_power_history — mocked QueryApi
# ---------------------------------------------------------------------------

def _fake_record(time: datetime, *, p: float | None, e: float | None):
    rec = MagicMock()
    rec.get_time.return_value = time
    rec.values = {"P_total": p, "E_total": e, "_time": time}
    return rec


def _fake_table(records):
    table = MagicMock()
    table.records = records
    return table


@pytest.mark.asyncio
async def test_query_power_history_returns_points() -> None:
    t1 = datetime(2026, 4, 29, 0, 0, tzinfo=timezone.utc)
    t2 = datetime(2026, 4, 29, 1, 0, tzinfo=timezone.utc)
    records = [
        _fake_record(t1, p=10.0, e=100.0),
        _fake_record(t2, p=12.0, e=110.0),
    ]
    query_api = MagicMock()
    query_api.query.return_value = [_fake_table(records)]

    result = await query_power_history(
        query_api,
        start="-2h", end="now()", interval="1h",
        bucket="pv_data", org="solar-hmi",
    )
    assert len(result) == 2
    assert result[0]["P_total"] == 10.0
    assert result[0]["E_total"] == 100.0
    assert result[0]["time"].startswith("2026-04-29T00:00")
    assert result[1]["P_total"] == 12.0
    # query_api.query called with flux + org=
    query_api.query.assert_called_once()
    flux_arg = query_api.query.call_args.args[0]
    assert 'from(bucket: "pv_data")' in flux_arg


@pytest.mark.asyncio
async def test_query_power_history_handles_none_values() -> None:
    t1 = datetime(2026, 4, 29, 0, 0, tzinfo=timezone.utc)
    records = [_fake_record(t1, p=None, e=None)]
    query_api = MagicMock()
    query_api.query.return_value = [_fake_table(records)]

    result = await query_power_history(
        query_api,
        start="-1h", end="now()", interval="1h",
        bucket="pv_data", org="solar-hmi",
    )
    assert result[0]["P_total"] is None
    assert result[0]["E_total"] is None


@pytest.mark.asyncio
async def test_query_power_history_empty_tables_return_empty_list() -> None:
    query_api = MagicMock()
    query_api.query.return_value = []
    result = await query_power_history(
        query_api,
        start="-1h", end="now()", interval="1h",
        bucket="pv_data", org="solar-hmi",
    )
    assert result == []


@pytest.mark.asyncio
async def test_query_power_history_validates_inputs() -> None:
    query_api = MagicMock()
    with pytest.raises(ValueError):
        await query_power_history(
            query_api,
            start="bad; drop", end="now()", interval="1h",
            bucket="pv_data", org="solar-hmi",
        )
    query_api.query.assert_not_called()

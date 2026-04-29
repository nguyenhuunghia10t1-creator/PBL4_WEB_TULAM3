"""Importing app.main must NOT require INFLUXDB_* env or Modbus hardware.

This pins the lazy-init contract: ``Settings()`` and ``InfluxDBClient(...)``
are only constructed inside the FastAPI lifespan, never at module import.
"""
from __future__ import annotations

import importlib
import sys

import pytest


@pytest.fixture
def _scrub_env(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("INFLUXDB_URL", raising=False)
    monkeypatch.delenv("INFLUXDB_TOKEN", raising=False)
    monkeypatch.delenv("INFLUXDB_ORG", raising=False)
    monkeypatch.delenv("INFLUXDB_BUCKET", raising=False)
    monkeypatch.delenv("DEVICE_CONFIG_PATH", raising=False)


def _fresh_import(name: str):
    """Re-import a module from scratch."""
    sys.modules.pop(name, None)
    return importlib.import_module(name)


def test_import_app_main_without_env(_scrub_env) -> None:
    mod = _fresh_import("app.main")
    assert mod.app is not None
    assert mod.socket_app is not None
    assert mod.REALTIME_EVENT == "hmi:realtime"


def test_app_main_routes_registered(_scrub_env) -> None:
    mod = _fresh_import("app.main")
    paths = {r.path for r in mod.app.routes if hasattr(r, "path")}
    assert "/api/history/power" in paths
    assert "/api/health" in paths


def test_realtime_emit_interval_is_one_second(_scrub_env) -> None:
    mod = _fresh_import("app.main")
    assert mod.REALTIME_EMIT_INTERVAL_S == 1.0


def test_get_settings_not_called_at_import(_scrub_env) -> None:
    """Importing app.main must not trigger Settings() (which would crash with
    no INFLUXDB_* env vars)."""
    from app import config
    config.get_settings.cache_clear()
    # If module import had called get_settings(), the cache would be primed.
    _fresh_import("app.main")
    # Cache is still empty.
    info = config.get_settings.cache_info()
    assert info.currsize == 0

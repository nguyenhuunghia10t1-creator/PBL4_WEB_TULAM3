"""Tests for backend/app/config.py — Step 3.1."""
from __future__ import annotations

from pathlib import Path

import pytest

from app import config as cfg

REPO_ROOT = Path(__file__).resolve().parents[2]
REAL_YAML = REPO_ROOT / "backend" / "device_config.yaml"


# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------

def test_settings_loads_required_env(monkeypatch: pytest.MonkeyPatch) -> None:
    cfg.get_settings.cache_clear()
    monkeypatch.setenv("INFLUXDB_URL", "http://x:8086")
    monkeypatch.setenv("INFLUXDB_TOKEN", "tok")
    monkeypatch.setenv("INFLUXDB_ORG", "org")
    monkeypatch.setenv("INFLUXDB_BUCKET", "buck")
    s = cfg.Settings(_env_file=None)
    assert s.influxdb_url == "http://x:8086"
    assert s.influxdb_token == "tok"
    assert s.influxdb_org == "org"
    assert s.influxdb_bucket == "buck"
    # Defaults retain their declared values.
    assert s.backend_host == "0.0.0.0"
    assert s.backend_port == 8000
    assert s.log_level == "INFO"


def test_settings_extra_env_ignored(monkeypatch: pytest.MonkeyPatch) -> None:
    """Unknown env vars must not crash validation."""
    cfg.get_settings.cache_clear()
    monkeypatch.setenv("INFLUXDB_URL", "http://x:8086")
    monkeypatch.setenv("INFLUXDB_TOKEN", "tok")
    monkeypatch.setenv("INFLUXDB_ORG", "org")
    monkeypatch.setenv("INFLUXDB_BUCKET", "buck")
    monkeypatch.setenv("UNRELATED_VAR", "value")
    s = cfg.Settings(_env_file=None)
    assert s.influxdb_url == "http://x:8086"


# ---------------------------------------------------------------------------
# resolve_device_config_path
# ---------------------------------------------------------------------------

def test_resolve_path_from_env_var(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    yaml_file = tmp_path / "custom.yaml"
    yaml_file.write_text("version: 1\n")
    monkeypatch.setenv("DEVICE_CONFIG_PATH", str(yaml_file))
    assert cfg.resolve_device_config_path() == yaml_file


def test_resolve_path_env_var_missing_raises(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(
        "DEVICE_CONFIG_PATH", str(tmp_path / "nonexistent.yaml")
    )
    with pytest.raises(FileNotFoundError, match="DEVICE_CONFIG_PATH"):
        cfg.resolve_device_config_path()


def test_resolve_path_fallback_to_backend_dir(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """When neither env nor cwd has the file, backend/ subpath is tried."""
    monkeypatch.delenv("DEVICE_CONFIG_PATH", raising=False)
    monkeypatch.chdir(tmp_path)
    backend_dir = tmp_path / "backend"
    backend_dir.mkdir()
    target = backend_dir / "device_config.yaml"
    target.write_text("version: 1\n")
    assert cfg.resolve_device_config_path() == Path("backend") / "device_config.yaml"


def test_resolve_path_no_candidates_raises(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("DEVICE_CONFIG_PATH", raising=False)
    monkeypatch.chdir(tmp_path)
    with pytest.raises(FileNotFoundError, match="device_config.yaml"):
        cfg.resolve_device_config_path()


# ---------------------------------------------------------------------------
# load_runtime_config
# ---------------------------------------------------------------------------

def test_load_runtime_config_explicit_path() -> None:
    devices, defaults = cfg.load_runtime_config(REAL_YAML)
    ids = [d.id for d in devices]
    assert ids == ["INV1", "INV2", "INV3", "INV4", "SDM630", "PVmet75"]
    assert defaults.timeout_ms == 3000
    assert defaults.retries == 2


def test_load_runtime_config_uses_resolver(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DEVICE_CONFIG_PATH", str(REAL_YAML))
    devices, defaults = cfg.load_runtime_config()
    assert len(devices) == 6
    assert defaults.timeout_ms == 3000


def test_get_settings_is_lazy_singleton(
    monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg.get_settings.cache_clear()
    monkeypatch.setenv("INFLUXDB_URL", "http://x:8086")
    monkeypatch.setenv("INFLUXDB_TOKEN", "tok")
    monkeypatch.setenv("INFLUXDB_ORG", "org")
    monkeypatch.setenv("INFLUXDB_BUCKET", "buck")
    s1 = cfg.get_settings()
    s2 = cfg.get_settings()
    assert s1 is s2  # cached

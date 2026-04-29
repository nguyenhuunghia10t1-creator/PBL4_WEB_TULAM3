"""Backend configuration: env-backed settings + device_config.yaml resolution.

`Settings` is intentionally NOT instantiated at import time. Tests should be
able to ``import app.main`` without `INFLUXDB_*` env vars set; the FastAPI
lifespan startup is the only place that calls ``get_settings()``.
"""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

from app.modbus.register_map import (
    DeviceConfig,
    ModbusDefaults,
    load_config,
    load_modbus_defaults,
)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    influxdb_url: str
    influxdb_token: str
    influxdb_org: str
    influxdb_bucket: str
    backend_host: str = "0.0.0.0"
    backend_port: int = 8000
    log_level: str = "INFO"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Lazy singleton — only validated when a caller actually needs env vars."""
    return Settings()  # type: ignore[call-arg]


# ---------------------------------------------------------------------------
# device_config.yaml resolution
# ---------------------------------------------------------------------------

_CANDIDATE_PATHS: tuple[Path, ...] = (
    Path("device_config.yaml"),
    Path("backend") / "device_config.yaml",
    Path("/app/device_config.yaml"),
)


def resolve_device_config_path() -> Path:
    """Locate ``device_config.yaml`` across the supported run contexts.

    Resolution order:
        1. ``$DEVICE_CONFIG_PATH`` if set and points to an existing file.
        2. ``./device_config.yaml`` (running from ``backend/``).
        3. ``./backend/device_config.yaml`` (running from repo root).
        4. ``/app/device_config.yaml`` (Docker image layout).
    """
    env_path = os.environ.get("DEVICE_CONFIG_PATH")
    if env_path:
        p = Path(env_path)
        if p.is_file():
            return p
        raise FileNotFoundError(
            f"DEVICE_CONFIG_PATH={env_path!r} is set but does not exist"
        )
    for candidate in _CANDIDATE_PATHS:
        if candidate.is_file():
            return candidate
    raise FileNotFoundError(
        "device_config.yaml not found. Tried: "
        + ", ".join(str(p) for p in _CANDIDATE_PATHS)
    )


def load_runtime_config(
    path: Path | None = None,
) -> tuple[list[DeviceConfig], ModbusDefaults]:
    """Load both device list and modbus defaults from a single YAML file."""
    p = path if path is not None else resolve_device_config_path()
    return load_config(p), load_modbus_defaults(p)

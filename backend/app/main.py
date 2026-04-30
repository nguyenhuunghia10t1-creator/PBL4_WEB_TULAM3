"""FastAPI + Socket.IO entry point for the Solar PV HMI backend.

The ``hmi:realtime`` event is emitted at ``REALTIME_EMIT_INTERVAL_S`` by a
background task created in lifespan. The same task also writes the snapshot
to InfluxDB; failures there are isolated so they never kill the loop.

Module-level imports MUST stay free of env-var validation and InfluxDB
client construction — tests rely on ``import app.main`` succeeding without
``INFLUXDB_*`` set.
"""
from __future__ import annotations

import asyncio
import logging
import os
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Any

import socketio
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from influxdb_client import InfluxDBClient
from influxdb_client.client.write_api import SYNCHRONOUS

from app.config import get_settings, load_runtime_config
from app.history import query_power_history
from app.influx_writer import write_snapshot
from app.modbus.client import ModbusClientPool
from app.modbus.device_status import DeviceStatusStore
from app.modbus.poller import DevicePoller
from app.realtime import build_payload

_LOG = logging.getLogger(__name__)

REALTIME_EMIT_INTERVAL_S = 1.0
REALTIME_EVENT = "hmi:realtime"

sio = socketio.AsyncServer(async_mode="asgi", cors_allowed_origins="*")


async def _realtime_loop(
    sio_server: socketio.AsyncServer,
    store: DeviceStatusStore,
    devices: list,
    write_api: Any,
    bucket: str,
    org: str,
    stop_event: asyncio.Event,
) -> None:
    """Snapshot → emit → persist, every REALTIME_EMIT_INTERVAL_S."""
    while not stop_event.is_set():
        try:
            states = await store.all_states()
            payload = build_payload(
                states, devices, now=datetime.now(timezone.utc)
            )
            await sio_server.emit(REALTIME_EVENT, payload)
            await write_snapshot(write_api, payload, bucket, org)
        except asyncio.CancelledError:
            raise
        except Exception:  # noqa: BLE001
            _LOG.exception("realtime cycle failed")
        try:
            await asyncio.wait_for(
                stop_event.wait(), timeout=REALTIME_EMIT_INTERVAL_S
            )
            return
        except asyncio.TimeoutError:
            continue


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    devices, modbus_defaults = load_runtime_config()

    pool = ModbusClientPool(
        timeout_s=modbus_defaults.timeout_ms / 1000.0,
        max_retries=modbus_defaults.retries,
    )
    store = DeviceStatusStore()
    poller = DevicePoller(devices, pool, store)

    influx = InfluxDBClient(
        url=settings.influxdb_url,
        token=settings.influxdb_token,
        org=settings.influxdb_org,
    )
    write_api = influx.write_api(write_options=SYNCHRONOUS)
    query_api = influx.query_api()

    stop_event = asyncio.Event()
    await poller.start()
    realtime_task = asyncio.create_task(
        _realtime_loop(
            sio, store, devices, write_api,
            settings.influxdb_bucket, settings.influxdb_org, stop_event,
        ),
        name="realtime-loop",
    )

    app.state.settings = settings
    app.state.devices = devices
    app.state.store = store
    app.state.poller = poller
    app.state.pool = pool
    app.state.influx = influx
    app.state.write_api = write_api
    app.state.query_api = query_api
    app.state.realtime_stop = stop_event
    app.state.realtime_task = realtime_task

    try:
        yield
    finally:
        stop_event.set()
        realtime_task.cancel()
        try:
            await realtime_task
        except (asyncio.CancelledError, Exception):  # noqa: BLE001
            pass
        try:
            await poller.stop()
        except Exception:  # noqa: BLE001
            _LOG.exception("error stopping poller")
        try:
            influx.close()
        except Exception:  # noqa: BLE001
            _LOG.exception("error closing InfluxDB client")


app = FastAPI(lifespan=lifespan)

_cors_origins = [
    o.strip()
    for o in os.environ.get("CORS_ALLOWED_ORIGINS", "http://localhost:3000").split(",")
    if o.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_methods=["GET"],
    allow_headers=["*"],
)

socket_app = socketio.ASGIApp(sio, app)


@app.get("/api/history/power")
async def get_history_power(
    start: str = Query("-24h"),
    end: str = Query("now()"),
    interval: str = Query("1h"),
) -> dict:
    settings = app.state.settings
    query_api = app.state.query_api
    try:
        points = await query_power_history(
            query_api,
            start=start, end=end, interval=interval,
            bucket=settings.influxdb_bucket, org=settings.influxdb_org,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:  # noqa: BLE001
        _LOG.exception("history query failed")
        raise HTTPException(
            status_code=500, detail="history query failed"
        ) from exc
    return {"points": points}


@app.get("/api/health")
async def health() -> dict:
    return {"status": "ok"}

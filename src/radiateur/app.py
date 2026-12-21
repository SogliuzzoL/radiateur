"""Application FastAPI, API JSON et service des fichiers statiques."""

from __future__ import annotations

import logging
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Literal

import uvicorn
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import __version__
from .config import AppConfig, load_config
from .engine import ThermostatEngine
from .models import PresenceOverride, SleepOverride
from .presence import ArpScanScanner, WifiMacPresenceDetector
from .rf import CodesendTransmitter
from .sensor import Dht11Sensor
from .storage import Storage

logger = logging.getLogger("radiateur.app")
STATIC_DIR = Path(__file__).parent / "static"
MAX_HISTORY_HOURS = 24 * 90


class SetpointsUpdate(BaseModel):
    present: float | None = Field(default=None, ge=5, le=30)
    away: float | None = Field(default=None, ge=5, le=30)
    sleep: float | None = Field(default=None, ge=5, le=30)


class VacationRequest(BaseModel):
    active: bool
    end: datetime | None = None


class PresenceOverrideRequest(BaseModel):
    override: PresenceOverride


class SleepOverrideRequest(BaseModel):
    override: SleepOverride


class ControlUpdate(BaseModel):
    controller: Literal["hysteresis", "pid"] | None = None
    pwm_mode: Literal["fixed", "sliding"] | None = None
    kp: float | None = Field(default=None, ge=0, le=10)
    ki: float | None = Field(default=None, ge=0, le=10)
    kd: float | None = Field(default=None, ge=0, le=10)
    period_s: float | None = Field(default=None, ge=300, le=7200)
    sliding_band_s: float | None = Field(default=None, ge=5, le=120)


def build_engine(config: AppConfig) -> ThermostatEngine:
    storage = Storage(config.storage.database_path)
    sensor = Dht11Sensor(config.sensor.gpio_pin)
    rf = CodesendTransmitter(config.rf)
    scanner = ArpScanScanner(
        timeout_s=config.presence.scan_timeout_s,
        target_ip=config.presence.phone_ip,
        target_mac=config.presence.phone_mac,
        target_interface=config.presence.phone_interface,
    )
    presence = WifiMacPresenceDetector(
        scanner=scanner,
        phone_mac=config.presence.phone_mac,
        absent_grace_s=config.presence.absent_grace_s,
    )
    return ThermostatEngine(
        config=config,
        sensor=sensor,
        rf=rf,
        presence=presence,
        storage=storage,
    )


def _local_naive(value: datetime | None) -> datetime | None:
    if value is None or value.tzinfo is None:
        return value
    return value.astimezone().replace(tzinfo=None)


def create_app(
    config: AppConfig | None = None,
    engine: ThermostatEngine | None = None,
    start_engine: bool = True,
) -> FastAPI:
    owns_engine = engine is None
    if engine is None:
        if config is None:
            config_path = os.environ.get("RADIATEUR_CONFIG", "config.local.toml")
            config = load_config(config_path)
        engine = build_engine(config)
    app_config = config or engine.config

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        if start_engine:
            engine.start()
        try:
            yield
        finally:
            if start_engine:
                engine.stop()
            if owns_engine:
                engine.close()

    app = FastAPI(title="Radiateur", version=__version__, lifespan=lifespan)
    app.state.engine = engine
    app.state.config = app_config
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    @app.middleware("http")
    async def no_store_ui(request, call_next):
        response = await call_next(request)
        path = request.url.path
        if path == "/" or path.startswith("/static/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    @app.get("/healthz")
    def healthz() -> dict[str, Any]:
        status = engine.status()
        return {
            "status": "ok",
            "sensor_ok": status["sensor_ok"],
            "heater_on": status["heater_on"],
            "mode": status["mode"],
        }

    @app.get("/api/status")
    def get_status() -> dict[str, Any]:
        return engine.status()

    @app.patch("/api/setpoints")
    def patch_setpoints(payload: SetpointsUpdate) -> dict[str, Any]:
        try:
            return engine.update_setpoints(
                present=payload.present,
                away=payload.away,
                sleep=payload.sleep,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/vacation")
    def post_vacation(payload: VacationRequest) -> dict[str, Any]:
        try:
            return engine.set_vacation(payload.active, _local_naive(payload.end))
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/presence/override")
    def post_presence_override(payload: PresenceOverrideRequest) -> dict[str, Any]:
        try:
            return engine.set_presence_override(payload.override)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/sleep/override")
    def post_sleep_override(payload: SleepOverrideRequest) -> dict[str, Any]:
        try:
            return engine.set_sleep_override(payload.override)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/safety/reset")
    def post_safety_reset() -> dict[str, Any]:
        return engine.reset_max_duration_lock()

    @app.post("/api/control")
    def post_control(payload: ControlUpdate) -> dict[str, Any]:
        try:
            return engine.set_control(
                controller=payload.controller,
                pwm_mode=payload.pwm_mode,
                kp=payload.kp,
                ki=payload.ki,
                kd=payload.kd,
                period_s=payload.period_s,
                sliding_band_s=payload.sliding_band_s,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/api/history")
    def get_history(
        hours: float = Query(default=24, ge=0.5, le=MAX_HISTORY_HOURS),
    ) -> dict[str, Any]:
        return {"hours": hours, "measurements": engine.history(hours)}

    @app.get("/api/events")
    def get_events(limit: int = Query(default=30, ge=1, le=200)) -> dict[str, Any]:
        return {"events": engine.events(limit)}

    return app


def main() -> None:
    config_path = os.environ.get("RADIATEUR_CONFIG", "config.local.toml")
    config = load_config(config_path)
    level_name = config.log_level.upper()
    logging.basicConfig(
        level=getattr(logging, level_name, logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    app = create_app(config=config)
    uvicorn.run(
        app,
        host=config.web.host,
        port=config.web.port,
        log_level=config.log_level.lower(),
    )


if __name__ == "__main__":
    main()

"""Chargement et validation de la configuration locale."""

from __future__ import annotations

import re
import tomllib
from ipaddress import AddressValueError, IPv4Address
from pathlib import Path

from pydantic import BaseModel, Field, field_validator, model_validator

from .models import PwmMode

_MAC_RE = re.compile(r"^[0-9A-F]{2}(:[0-9A-F]{2}){5}$")
_TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


class SensorConfig(BaseModel):
    gpio_pin: int = Field(default=4, ge=0, le=27)
    read_interval_s: float = Field(default=12.0, ge=2, le=60)
    median_window: int = Field(default=3, ge=1, le=11)
    offset_c: float = Field(default=0.0, ge=-5, le=5)
    failure_timeout_s: float = Field(default=180.0, ge=30)


class RfConfig(BaseModel):
    codesend_path: str
    on_code: int = Field(ge=0)
    off_code: int = Field(ge=0)
    repeats: int = Field(default=5, ge=1, le=20)
    repeat_delay_s: float = Field(default=0.2, ge=0, le=2)
    command_timeout_s: float = Field(default=5.0, gt=0)
    confirmation_window_s: float = Field(default=900.0, ge=60)
    confirmation_delta_c: float = Field(default=0.5, ge=0.1, le=3.0)
    retry_interval_s: float = Field(default=20.0, ge=5, le=300)
    retry_count: int = Field(default=3, ge=0, le=10)
    state_refresh_interval_s: float = Field(default=300.0, ge=0, le=3600)

    @model_validator(mode="after")
    def _different_codes(self) -> RfConfig:
        if self.on_code == self.off_code:
            raise ValueError("on_code et off_code doivent être différents")
        return self


class ThermalModelConfig(BaseModel):
    enabled: bool = True
    gain_c: float = Field(default=1.974, gt=0, le=20)
    tau_s: float = Field(default=4080.0, gt=0, le=36000)
    delay_s: float = Field(default=720.0, ge=0, le=3600)
    false_off_delta_c: float = Field(default=0.3, ge=0.1, le=2.0)
    history_window_s: float = Field(default=21600.0, ge=1800, le=86400)


class PresenceConfig(BaseModel):
    enabled: bool = True
    phone_mac: str = Field(default="AA:BB:CC:DD:EE:FF")
    phone_ip: str | None = None
    phone_interface: str = Field(default="wlan0", min_length=1, max_length=32)
    check_interval_s: float = Field(default=30.0, ge=5)
    absent_grace_s: float = Field(default=300.0, ge=0)
    scan_timeout_s: float = Field(default=20.0, gt=0)

    @field_validator("phone_mac")
    @classmethod
    def _normalize_mac(cls, value: str) -> str:
        normalized = value.strip().upper().replace("-", ":")
        if not _MAC_RE.match(normalized):
            raise ValueError("phone_mac doit être une adresse MAC au format AA:BB:CC:DD:EE:FF")
        return normalized

    @field_validator("phone_ip")
    @classmethod
    def _normalize_ip(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        if not stripped:
            return None
        try:
            return str(IPv4Address(stripped))
        except AddressValueError as exc:
            raise ValueError("phone_ip doit être une adresse IPv4 valide") from exc


class SleepSlot(BaseModel):
    start: str
    end: str

    @field_validator("start", "end")
    @classmethod
    def _validate_time(cls, value: str) -> str:
        if not _TIME_RE.match(value):
            raise ValueError("horaire attendu au format HH:MM")
        return value

    @model_validator(mode="after")
    def _different_times(self) -> SleepSlot:
        if self.start == self.end:
            raise ValueError("start et end doivent être différents")
        return self


class ThermostatConfig(BaseModel):
    present_setpoint_c: float = Field(default=21.0, ge=5, le=30)
    absent_setpoint_c: float = Field(default=15.0, ge=5, le=30)
    sleep_setpoint_c: float = Field(default=18.0, ge=5, le=30)
    hysteresis_c: float = Field(default=1.0, ge=0.2, le=5)
    min_switch_interval_s: float = Field(default=60.0, ge=0)
    max_heating_duration_s: float = Field(default=14400.0, ge=60)
    max_temperature_c: float = Field(default=28.0, ge=15, le=45)
    sleep_schedule: list[SleepSlot] = Field(
        default_factory=lambda: [SleepSlot(start="23:00", end="07:00")]
    )


class PidConfig(BaseModel):
    kp: float = Field(default=0.3, ge=0, le=10)
    ki: float = Field(default=0.01, ge=0, le=10)
    kd: float = Field(default=0.0, ge=0, le=10)
    period_s: float = Field(default=900.0, ge=300, le=7200)
    pwm_mode: PwmMode = PwmMode.FIXED
    sliding_band_s: float = Field(default=30.0, ge=5, le=120)


class StorageConfig(BaseModel):
    database_path: str = "data/radiateur.db"
    measurement_interval_s: float = Field(default=30.0, ge=10, le=300)
    retention_days: int = Field(default=30, ge=1)


class WebConfig(BaseModel):
    host: str = "0.0.0.0"
    port: int = Field(default=8080, ge=1, le=65535)


class AppConfig(BaseModel):
    sensor: SensorConfig = Field(default_factory=SensorConfig)
    rf: RfConfig
    presence: PresenceConfig = Field(default_factory=PresenceConfig)
    thermal: ThermalModelConfig = Field(default_factory=ThermalModelConfig)
    thermostat: ThermostatConfig = Field(default_factory=ThermostatConfig)
    pid: PidConfig = Field(default_factory=PidConfig)
    storage: StorageConfig = Field(default_factory=StorageConfig)
    web: WebConfig = Field(default_factory=WebConfig)
    log_level: str = "INFO"


def load_config(path: str | Path) -> AppConfig:
    config_path = Path(path)
    with config_path.open("rb") as handle:
        raw = tomllib.load(handle)
    return AppConfig.model_validate(raw)

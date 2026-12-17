from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from radiateur.config import (
    AppConfig,
    PresenceConfig,
    RfConfig,
    SensorConfig,
    StorageConfig,
    ThermostatConfig,
)
from radiateur.models import SensorReading
from radiateur.storage import Storage

DEFAULT_READING = SensorReading(20.0, 50.0)


class MutableClock:
    def __init__(self, start: datetime | None = None) -> None:
        self.now = start or datetime(2026, 1, 15, 12, 0, 0)

    def __call__(self) -> datetime:
        return self.now

    def advance(self, seconds: float) -> datetime:
        self.now = self.now + timedelta(seconds=seconds)
        return self.now


class FakeSensor:
    def __init__(self, reading: SensorReading | None = None) -> None:
        self.reading = reading
        self.closed = False

    def read(self) -> SensorReading | None:
        return self.reading

    def close(self) -> None:
        self.closed = True


class FakeRf:
    def __init__(self) -> None:
        self.commands: list[str] = []
        self.fail_next = False

    def send_on(self) -> None:
        if self.fail_next:
            self.fail_next = False
            raise RuntimeError("radio failure")
        self.commands.append("on")

    def send_off(self) -> None:
        if self.fail_next:
            self.fail_next = False
            raise RuntimeError("radio failure")
        self.commands.append("off")


class FakeScanner:
    def __init__(self, macs: set[str] | None = None) -> None:
        self.macs = {mac.upper() for mac in (macs or set())}
        self.error: Exception | None = None
        self.calls = 0

    def scan(self) -> set[str]:
        self.calls += 1
        if self.error is not None:
            raise self.error
        return set(self.macs)


class FakePresence:
    def __init__(self, present: bool = True) -> None:
        self.present = present

    def poll(self, now: datetime) -> None:
        return None

    def is_present(self) -> bool:
        return self.present

    def snapshot(self) -> dict:
        return {"present": self.present, "last_seen": None, "last_scan_error": None}


@pytest.fixture
def clock() -> MutableClock:
    return MutableClock()


@pytest.fixture
def config(tmp_path) -> AppConfig:
    return AppConfig(
        sensor=SensorConfig(
            gpio_pin=4,
            read_interval_s=12.0,
            median_window=1,
            failure_timeout_s=180.0,
        ),
        rf=RfConfig(
            codesend_path="/bin/true",
            on_code=111111,
            off_code=222222,
            repeats=1,
            repeat_delay_s=0,
            retry_count=0,
            state_refresh_interval_s=0,
        ),
        presence=PresenceConfig(
            enabled=True,
            phone_mac="AA:BB:CC:DD:EE:FF",
            check_interval_s=30,
            absent_grace_s=300,
        ),
        thermostat=ThermostatConfig(
            present_setpoint_c=21.0,
            absent_setpoint_c=15.0,
            sleep_setpoint_c=18.0,
            hysteresis_c=1.0,
            min_switch_interval_s=60.0,
            max_heating_duration_s=3600.0,
            max_temperature_c=28.0,
        ),
        storage=StorageConfig(
            database_path=str(tmp_path / "radiateur.db"),
            measurement_interval_s=30.0,
            retention_days=30,
        ),
    )


@pytest.fixture
def storage(config) -> Storage:
    storage = Storage(config.storage.database_path)
    yield storage
    storage.close()


@pytest.fixture
def make_engine(config, storage, clock):
    from radiateur.engine import ThermostatEngine

    def _make(reading: SensorReading | None = DEFAULT_READING, present: bool = True):
        sensor = FakeSensor(reading)
        rf = FakeRf()
        presence = FakePresence(present)
        engine = ThermostatEngine(
            config=config,
            sensor=sensor,
            rf=rf,
            presence=presence,
            storage=storage,
            clock=clock,
        )
        return engine, sensor, rf, presence

    return _make

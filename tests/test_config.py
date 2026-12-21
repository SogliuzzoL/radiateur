from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from radiateur.config import (
    AppConfig,
    PidConfig,
    PresenceConfig,
    RfConfig,
    SleepSlot,
    ThermalModelConfig,
    ThermostatConfig,
    load_config,
)


def test_presence_mac_normalized_and_validated():
    config = PresenceConfig(phone_mac="aa-bb-cc-dd-ee-ff")
    assert config.phone_mac == "AA:BB:CC:DD:EE:FF"
    with pytest.raises(ValidationError):
        PresenceConfig(phone_mac="not-a-mac")


def test_presence_phone_ip_validated():
    assert PresenceConfig(phone_ip=" 192.0.2.42 ").phone_ip == "192.0.2.42"
    assert PresenceConfig(phone_ip="").phone_ip is None
    assert PresenceConfig(phone_ip=None).phone_ip is None
    with pytest.raises(ValidationError):
        PresenceConfig(phone_ip="not-an-ip")


def test_rf_codes_must_differ():
    with pytest.raises(ValidationError):
        RfConfig(codesend_path="/bin/true", on_code=1, off_code=1)


def test_sleep_slot_validation():
    slot = SleepSlot(start="23:00", end="07:00")
    assert slot.start == "23:00"
    with pytest.raises(ValidationError):
        SleepSlot(start="23:00", end="23:00")
    with pytest.raises(ValidationError):
        SleepSlot(start="24:00", end="07:00")


def test_thermostat_default_setpoints():
    thermostat = ThermostatConfig()
    assert thermostat.present_setpoint_c == 21.0
    assert thermostat.absent_setpoint_c == 15.0
    assert thermostat.sleep_setpoint_c == 18.0


def test_pid_sliding_band_default_and_bounds():
    pid = PidConfig()
    assert pid.sliding_band_s == 30.0
    assert PidConfig(sliding_band_s=15).sliding_band_s == 15.0
    with pytest.raises(ValidationError):
        PidConfig(sliding_band_s=4)
    with pytest.raises(ValidationError):
        PidConfig(sliding_band_s=121)


def test_thermal_model_config_defaults_and_bounds():
    thermal = ThermalModelConfig()
    assert thermal.enabled is True
    assert thermal.gain_c == pytest.approx(1.974)
    assert thermal.tau_s == pytest.approx(4080.0)
    assert thermal.delay_s == pytest.approx(720.0)
    assert thermal.false_off_delta_c == pytest.approx(0.3)
    with pytest.raises(ValidationError):
        ThermalModelConfig(tau_s=0)
    with pytest.raises(ValidationError):
        ThermalModelConfig(false_off_delta_c=0.05)


def test_load_config_from_toml(tmp_path: Path):
    config_path = tmp_path / "config.toml"
    config_path.write_text(
        """
log_level = "DEBUG"

[sensor]
gpio_pin = 4

[rf]
codesend_path = "/opt/codesend"
on_code = 1111111111
off_code = 2222222222
repeats = 3

[presence]
enabled = true
phone_mac = "AA:BB:CC:DD:EE:FF"

[storage]
database_path = "data/test.db"
""",
        encoding="utf-8",
    )
    config = load_config(config_path)
    assert isinstance(config, AppConfig)
    assert config.log_level == "DEBUG"
    assert config.rf.repeats == 3
    assert config.presence.phone_mac == "AA:BB:CC:DD:EE:FF"

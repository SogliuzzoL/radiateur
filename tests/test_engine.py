from __future__ import annotations

import json
from datetime import datetime, timedelta

from radiateur.config import SleepSlot
from radiateur.engine import in_sleep_schedule
from radiateur.models import PresenceOverride, SensorReading, SleepOverride


def test_in_sleep_schedule_overnight_and_day():
    slots = [SleepSlot(start="23:00", end="07:00")]
    assert in_sleep_schedule(datetime(2026, 1, 15, 23, 30), slots)
    assert in_sleep_schedule(datetime(2026, 1, 16, 6, 59), slots)
    assert not in_sleep_schedule(datetime(2026, 1, 15, 7, 0), slots)
    assert not in_sleep_schedule(datetime(2026, 1, 15, 12, 0), slots)
    day_slots = [SleepSlot(start="13:00", end="15:00")]
    assert in_sleep_schedule(datetime(2026, 1, 15, 14, 0), day_slots)
    assert not in_sleep_schedule(datetime(2026, 1, 15, 15, 0), day_slots)


def test_startup_sends_off_then_regulates(make_engine, clock):
    engine, sensor, rf, presence = make_engine(reading=SensorReading(20.0, 50.0))
    engine.tick(clock.now)
    assert rf.commands == ["off"]
    assert engine.status()["heater_on"] is False
    clock.advance(1)
    engine.tick(clock.now)
    assert rf.commands == ["off", "on"]
    status = engine.status()
    assert status["heater_on"] is True
    assert status["mode"] == "present"
    assert status["target_setpoint"] == 21.0


def test_hysteresis_and_min_interval(make_engine, clock):
    engine, sensor, rf, presence = make_engine(reading=SensorReading(20.0, 50.0))
    engine.tick(clock.now)
    clock.advance(1)
    engine.tick(clock.now)
    assert rf.commands == ["off", "on"]

    # 21.0 reste dans la bande morte (20.5 à 21.5), le radiateur reste allumé
    sensor.reading = SensorReading(21.0, 50.0)
    clock.advance(70)
    engine.tick(clock.now)
    assert engine.status()["heater_on"] is True

    # 22.0 >= 21.5, extinction immédiate
    sensor.reading = SensorReading(22.0, 50.0)
    clock.advance(12)
    engine.tick(clock.now)
    assert rf.commands == ["off", "on", "off"]

    # Retour sous 20.5 mais délai minimal de 60 s non écoulé
    sensor.reading = SensorReading(20.0, 50.0)
    clock.advance(10)
    engine.tick(clock.now)
    assert engine.status()["heater_on"] is False
    assert engine.status()["reason"].endswith("min_interval")

    clock.advance(60)
    engine.tick(clock.now)
    assert engine.status()["heater_on"] is True


def test_away_mode_setpoint(make_engine, clock):
    engine, sensor, rf, presence = make_engine(reading=SensorReading(16.0, 50.0), present=False)
    engine.tick(clock.now)
    clock.advance(1)
    engine.tick(clock.now)
    assert engine.status()["mode"] == "away"
    assert engine.status()["target_setpoint"] == 15.0
    assert engine.status()["heater_on"] is False
    clock.advance(120)
    engine.tick(clock.now)
    assert engine.status()["heater_on"] is False


def test_presence_override(make_engine, clock):
    engine, sensor, rf, presence = make_engine(reading=SensorReading(20.0, 50.0), present=False)
    engine.tick(clock.now)
    engine.set_presence_override(PresenceOverride.PRESENT)
    assert engine.status()["presence"]["override"] == "present"
    assert engine.status()["mode"] == "present"
    engine.set_presence_override(PresenceOverride.ABSENT)
    assert engine.status()["mode"] == "away"


def test_sleep_schedule_and_override(make_engine, clock):
    clock.now = datetime(2026, 1, 15, 23, 30, 0)
    engine, sensor, rf, presence = make_engine(reading=SensorReading(17.0, 50.0))
    engine.tick(clock.now)
    clock.advance(1)
    engine.tick(clock.now)
    assert engine.status()["mode"] == "sleep"
    assert engine.status()["target_setpoint"] == 18.0
    engine.set_sleep_override(SleepOverride.AWAKE)
    assert engine.status()["mode"] == "present"
    assert engine.status()["target_setpoint"] == 21.0
    engine.set_sleep_override(SleepOverride.SLEEP)
    assert engine.status()["mode"] == "sleep"


def test_vacation_off_and_expiry(make_engine, clock):
    engine, sensor, rf, presence = make_engine(reading=SensorReading(10.0, 50.0))
    engine.tick(clock.now)
    clock.advance(1)
    engine.tick(clock.now)
    assert engine.status()["heater_on"] is True

    end = clock.now + timedelta(minutes=10)
    engine.set_vacation(True, end=end)
    status = engine.status()
    assert status["mode"] == "vacation"
    assert status["target_setpoint"] is None
    assert status["heater_on"] is False
    assert rf.commands[-1] == "off"

    clock.now = end + timedelta(seconds=1)
    engine.tick(clock.now)
    assert engine.status()["settings"]["vacation_active"] is False
    assert engine.status()["mode"] == "present"


def test_sensor_fault_and_recovery(make_engine, clock, config):
    engine, sensor, rf, presence = make_engine(reading=SensorReading(18.0, 50.0))
    engine.tick(clock.now)
    clock.advance(1)
    engine.tick(clock.now)
    assert engine.status()["heater_on"] is True

    sensor.reading = None
    clock.advance(config.sensor.failure_timeout_s + 1)
    engine.tick(clock.now)
    status = engine.status()
    assert status["sensor_fault"] is True
    assert status["heater_on"] is False
    assert status["reason"] == "sensor_fault"
    assert rf.commands[-1] == "off"

    sensor.reading = SensorReading(18.0, 50.0)
    clock.advance(12)
    engine.tick(clock.now)
    assert engine.status()["sensor_fault"] is False


def test_overheat_lock(make_engine, clock):
    engine, sensor, rf, presence = make_engine(reading=SensorReading(18.0, 50.0))
    engine.tick(clock.now)
    clock.advance(1)
    engine.tick(clock.now)
    assert engine.status()["heater_on"] is True

    sensor.reading = SensorReading(29.0, 50.0)
    clock.advance(12)
    engine.tick(clock.now)
    status = engine.status()
    assert status["safety"]["overheat_lock"] is True
    assert status["heater_on"] is False
    assert status["reason"] == "overheat"

    sensor.reading = SensorReading(20.0, 50.0)
    clock.advance(12)
    engine.tick(clock.now)
    assert engine.status()["safety"]["overheat_lock"] is False


def test_max_heating_duration_lock_and_reset(make_engine, clock, config):
    engine, sensor, rf, presence = make_engine(reading=SensorReading(19.0, 50.0))
    engine.tick(clock.now)
    clock.advance(1)
    engine.tick(clock.now)
    assert engine.status()["heater_on"] is True

    clock.advance(config.thermostat.max_heating_duration_s + 1)
    engine.tick(clock.now)
    status = engine.status()
    assert status["safety"]["max_duration_lock"] is True
    assert status["heater_on"] is False
    assert status["reason"] == "max_duration_lock"

    engine.reset_max_duration_lock()
    assert engine.status()["safety"]["max_duration_lock"] is False


def test_state_persisted_across_engines(make_engine, config, storage, clock):
    engine, sensor, rf, presence = make_engine()
    engine.update_setpoints(present=22.0, away=16.0, sleep=17.5)
    engine.set_vacation(True)
    engine.set_presence_override(PresenceOverride.ABSENT)

    new_engine, _, _, _ = make_engine(reading=SensorReading(20.0, 50.0))
    settings = new_engine.status()["settings"]
    assert settings["present_setpoint_c"] == 22.0
    assert settings["absent_setpoint_c"] == 16.0
    assert settings["sleep_setpoint_c"] == 17.5
    assert settings["vacation_active"] is True
    assert settings["presence_override"] == "absent"


def test_rf_supervision_on_retries_when_temperature_stays_flat(make_engine, clock, config):
    engine, sensor, rf, presence = make_engine(reading=SensorReading(20.0, 50.0))
    engine.tick(clock.now)
    clock.advance(1)
    engine.tick(clock.now)
    assert rf.commands == ["off", "on"]
    assert engine.status()["rf_supervision"]["command"] == "on"
    assert engine.status()["rf_supervision"]["confirmed"] is False

    sensor.reading = SensorReading(20.0, 50.0)
    clock.advance(config.rf.confirmation_window_s - 10)
    engine.tick(clock.now)
    assert rf.commands == ["off", "on"]

    clock.advance(20)
    engine.tick(clock.now)
    assert rf.commands == ["off", "on", "on"]
    supervision = engine.status()["rf_supervision"]
    assert supervision["retry_count"] == 1
    assert supervision["confirmed"] is False


def test_rf_supervision_on_confirms_when_temperature_rises(make_engine, clock, config):
    engine, sensor, rf, presence = make_engine(reading=SensorReading(20.0, 50.0))
    engine.tick(clock.now)
    clock.advance(1)
    engine.tick(clock.now)
    assert rf.commands == ["off", "on"]

    sensor.reading = SensorReading(20.5, 50.0)
    clock.advance(300)
    engine.tick(clock.now)
    supervision = engine.status()["rf_supervision"]
    assert supervision["confirmed"] is True
    assert supervision["temperature_delta_c"] == 0.5
    assert rf.commands == ["off", "on"]

    clock.advance(config.rf.confirmation_window_s + 10)
    engine.tick(clock.now)
    assert rf.commands == ["off", "on"]
    assert any(event["type"] == "rf_confirmed" for event in engine.events(20))


def test_rf_supervision_off_retries_on_unexpected_rise(make_engine, clock, config):
    engine, sensor, rf, presence = make_engine(reading=SensorReading(20.0, 50.0))
    engine.tick(clock.now)
    clock.advance(1)
    engine.tick(clock.now)
    assert engine.status()["heater_on"] is True

    engine.set_vacation(True)
    assert engine.status()["rf_supervision"]["command"] == "off"
    assert rf.commands[-1] == "off"

    sensor.reading = SensorReading(21.0, 50.0)
    clock.advance(config.rf.confirmation_window_s + 1)
    engine.tick(clock.now)
    assert rf.commands[-2:] == ["off", "off"]
    supervision = engine.status()["rf_supervision"]
    assert supervision["retry_count"] == 1
    assert supervision["confirmed"] is False


def test_rf_supervision_off_confirms_when_temperature_falls(make_engine, clock, config):
    engine, sensor, rf, presence = make_engine(reading=SensorReading(20.0, 50.0))
    engine.tick(clock.now)
    clock.advance(1)
    engine.tick(clock.now)
    engine.set_vacation(True)
    commands_before = list(rf.commands)

    sensor.reading = SensorReading(19.0, 50.0)
    clock.advance(config.rf.confirmation_window_s + 1)
    engine.tick(clock.now)
    assert rf.commands == commands_before
    supervision = engine.status()["rf_supervision"]
    assert supervision["confirmed"] is True
    assert supervision["temperature_delta_c"] == -1.0


def _fill_heater_history(storage, now, minutes=120):
    for minute in range(minutes, 0, -1):
        moment = now - timedelta(minutes=minute)
        storage.record_measurement(
            moment,
            temperature=20.0,
            humidity=50.0,
            mode="present",
            setpoint=21.0,
            heater_on=True,
            sensor_ok=True,
        )


def test_thermal_model_detects_false_off_confirmation(make_engine, clock, config, storage):
    engine, sensor, rf, presence = make_engine(reading=SensorReading(20.0, 50.0))
    engine.tick(clock.now)
    clock.advance(1)
    engine.tick(clock.now)
    _fill_heater_history(storage, clock.now)
    engine.set_vacation(True)
    assert rf.commands[-1] == "off"
    assert engine.status()["rf_supervision"]["model_residual_c"] is not None

    commands_before = list(rf.commands)
    sensor.reading = SensorReading(20.4, 50.0)
    clock.advance(1300)
    engine.tick(clock.now)
    assert len(rf.commands) == len(commands_before) + 1
    assert rf.commands[-1] == "off"
    supervision = engine.status()["rf_supervision"]
    assert supervision["retry_count"] == 1
    assert supervision["confirmed"] is False
    assert supervision["model_false_off_detected"] is True
    retries = [event for event in engine.events(30) if event["type"] == "rf_retry"]
    assert retries
    assert retries[0]["data"]["reason"] == "thermal_model"


def test_thermal_model_allows_normal_off_cooling(make_engine, clock, config, storage):
    engine, sensor, rf, presence = make_engine(reading=SensorReading(20.0, 50.0))
    engine.tick(clock.now)
    clock.advance(1)
    engine.tick(clock.now)
    _fill_heater_history(storage, clock.now)
    engine.set_vacation(True)
    commands_before = list(rf.commands)

    sensor.reading = SensorReading(19.6, 50.0)
    clock.advance(1300)
    engine.tick(clock.now)
    assert rf.commands == commands_before
    supervision = engine.status()["rf_supervision"]
    assert supervision["confirmed"] is True
    assert supervision["retry_count"] == 0
    assert supervision["model_false_off_detected"] is False


def test_fast_rf_retries_cover_short_on_pulse(make_engine, clock, config):
    config.rf.retry_count = 3
    config.rf.retry_interval_s = 20
    engine, sensor, rf, presence = make_engine(reading=SensorReading(20.0, 50.0))
    engine.tick(clock.now)
    clock.advance(1)
    engine.tick(clock.now)
    assert rf.commands == ["off", "on"]

    clock.advance(20)
    engine.tick(clock.now)
    assert rf.commands[-2:] == ["on", "on"]
    assert engine.status()["rf_supervision"]["fast_retry_count"] == 1

    clock.advance(20)
    engine.tick(clock.now)
    assert engine.status()["rf_supervision"]["fast_retry_count"] == 2

    clock.advance(20)
    engine.tick(clock.now)
    assert engine.status()["rf_supervision"]["fast_retry_count"] == 3
    command_count = len(rf.commands)
    clock.advance(20)
    engine.tick(clock.now)
    assert len(rf.commands) == command_count


def test_fast_rf_retries_cover_short_off_pulse(make_engine, clock, config):
    config.rf.retry_count = 3
    config.rf.retry_interval_s = 20
    engine, sensor, rf, presence = make_engine(reading=SensorReading(20.0, 50.0))
    engine.tick(clock.now)
    clock.advance(1)
    engine.tick(clock.now)
    engine.set_vacation(True)
    commands_after_off = list(rf.commands)
    assert commands_after_off[-1] == "off"

    clock.advance(20)
    engine.tick(clock.now)
    assert rf.commands[-2:] == ["off", "off"]
    assert engine.status()["rf_supervision"]["fast_retry_count"] == 1
    assert engine.status()["rf_supervision"]["retry_count"] == 1

    clock.advance(20)
    engine.tick(clock.now)
    assert engine.status()["rf_supervision"]["fast_retry_count"] == 2


def test_periodic_rf_refresh_resends_current_state(make_engine, clock, config):
    config.rf.state_refresh_interval_s = 300
    engine, sensor, rf, presence = make_engine(reading=SensorReading(20.0, 50.0))
    engine.tick(clock.now)
    clock.advance(1)
    engine.tick(clock.now)
    assert rf.commands == ["off", "on"]

    clock.advance(300)
    engine.tick(clock.now)
    assert rf.commands[-2:] == ["on", "on"]

    engine.set_vacation(True)
    assert rf.commands[-1] == "off"
    count = len(rf.commands)
    clock.advance(301)
    engine.tick(clock.now)
    assert len(rf.commands) == count + 1
    assert rf.commands[-1] == "off"


def test_off_confirmation_event_not_repeated_every_tick(make_engine, clock, config):
    engine, sensor, rf, presence = make_engine(reading=SensorReading(20.0, 50.0))
    engine.tick(clock.now)
    clock.advance(1)
    engine.tick(clock.now)
    engine.set_vacation(True)
    sensor.reading = SensorReading(19.0, 50.0)
    clock.advance(config.rf.confirmation_window_s + 1)
    engine.tick(clock.now)
    clock.advance(1)
    engine.tick(clock.now)
    clock.advance(1)
    engine.tick(clock.now)
    confirmed_events = [
        event for event in engine.events(50) if event["type"] == "rf_confirmed"
    ]
    assert len(confirmed_events) == 1


def test_rf_supervision_off_retries_after_previous_confirmation(make_engine, clock, config):
    engine, sensor, rf, presence = make_engine(reading=SensorReading(20.0, 50.0))
    engine.tick(clock.now)
    clock.advance(1)
    engine.tick(clock.now)
    engine.set_vacation(True)
    commands_before = list(rf.commands)

    sensor.reading = SensorReading(20.0, 50.0)
    clock.advance(config.rf.confirmation_window_s + 1)
    engine.tick(clock.now)
    assert rf.commands == commands_before
    assert engine.status()["rf_supervision"]["confirmed"] is True

    sensor.reading = SensorReading(21.0, 50.0)
    clock.advance(60)
    engine.tick(clock.now)
    assert rf.commands[-1] == "off"
    assert rf.commands != commands_before
    supervision = engine.status()["rf_supervision"]
    assert supervision["confirmed"] is False
    assert supervision["retry_count"] == 1


def test_pid_mode_duty_cycle_switches_heater(make_engine, clock, config):
    engine, sensor, rf, presence = make_engine(reading=SensorReading(20.0, 50.0))
    engine.tick(clock.now)
    clock.advance(1)
    engine.tick(clock.now)
    engine.set_control(controller="pid", kp=0.5, ki=0.0, kd=0.0, period_s=600)
    status = engine.status()
    assert status["controller"]["mode"] == "pid"
    assert status["controller"]["pid"]["scheduled_duty"] == 0.5
    assert status["controller"]["pid"]["scheduled_on_s"] == 300.0
    assert status["heater_on"] is True
    assert status["reason"] == "pid:present"

    clock.advance(299)
    engine.tick(clock.now)
    assert engine.status()["heater_on"] is True

    clock.advance(2)
    engine.tick(clock.now)
    assert engine.status()["heater_on"] is False
    assert rf.commands[-1] == "off"

    clock.advance(300)
    engine.tick(clock.now)
    assert engine.status()["heater_on"] is True


def test_api_control_settings_persist(make_engine, clock, config, storage):
    engine, sensor, rf, presence = make_engine(reading=SensorReading(20.0, 50.0))
    engine.set_control(
        controller="pid",
        pwm_mode="sliding",
        kp=0.45,
        ki=0.03,
        kd=0.02,
        period_s=3600,
        sliding_band_s=25,
    )
    new_engine, _, _, _ = make_engine(reading=SensorReading(20.0, 50.0))
    status = new_engine.status()
    assert status["controller"]["mode"] == "pid"
    assert status["controller"]["pwm_mode"] == "sliding"
    assert status["controller"]["pid"]["kp"] == 0.45
    assert status["controller"]["pid"]["ki"] == 0.03
    assert status["controller"]["pid"]["kd"] == 0.02
    assert status["controller"]["pid"]["period_s"] == 3600.0
    assert status["controller"]["pid"]["sliding_band_s"] == 25.0
    assert storage.get_kv("runtime_settings_v1") is not None


def test_legacy_persisted_settings_default_sliding_band(make_engine, storage):
    storage.set_kv(
        "runtime_settings_v1",
        json.dumps(
            {
                "controller": "pid",
                "pwm_mode": "sliding",
                "pid_kp": 0.957,
                "pid_ki": 0.0141,
                "pid_kd": 0.0,
                "pid_period_s": 900.0,
            }
        ),
    )
    engine, _, _, _ = make_engine(reading=SensorReading(20.0, 50.0))
    status = engine.status()
    assert status["controller"]["mode"] == "pid"
    assert status["controller"]["pwm_mode"] == "sliding"
    assert status["controller"]["pid"]["sliding_band_s"] == 30.0


def test_startup_without_phone_is_away_and_does_not_heat(make_engine, clock):
    engine, sensor, rf, presence = make_engine(reading=SensorReading(17.5, 50.0), present=False)
    engine.tick(clock.now)
    clock.advance(1)
    engine.tick(clock.now)
    status = engine.status()
    assert status["mode"] == "away"
    assert status["target_setpoint"] == 15.0
    assert status["heater_on"] is False
    assert rf.commands == ["off"]


def test_measurement_history(make_engine, clock, storage):
    engine, sensor, rf, presence = make_engine()
    engine.tick(clock.now)
    engine.record_measurement(clock.now)
    rows = storage.measurements_since(clock.now - timedelta(minutes=1))
    assert len(rows) == 1
    assert rows[0]["temperature"] == 20.0
    assert rows[0]["heater_on"] is False

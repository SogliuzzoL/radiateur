from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from radiateur.controller import PidController, PwmScheduler, SlidingWindowPwmScheduler


def test_pid_proportional_and_clamp():
    pid = PidController(kp=0.3, ki=0.0, kd=0.0)
    t0 = datetime(2026, 1, 15, 12, 0, 0)
    assert pid.update(t0, setpoint=21.0, temperature=20.0) == pytest.approx(0.3)
    assert pid.update(
        t0 + timedelta(minutes=1), setpoint=21.0, temperature=19.0
    ) == pytest.approx(0.6)
    assert pid.update(
        t0 + timedelta(minutes=2), setpoint=21.0, temperature=15.0
    ) == pytest.approx(1.0)
    assert pid.update(
        t0 + timedelta(minutes=3), setpoint=21.0, temperature=22.0
    ) == pytest.approx(0.0)


def test_pid_integral_accumulates_over_minutes():
    pid = PidController(kp=0.0, ki=0.1, kd=0.0)
    t0 = datetime(2026, 1, 15, 12, 0, 0)
    assert pid.update(t0, 21.0, 20.0) == 0.0
    assert pid.update(t0 + timedelta(minutes=1), 21.0, 20.0) == pytest.approx(0.1)
    assert pid.update(t0 + timedelta(minutes=2), 21.0, 20.0) == pytest.approx(0.2)
    assert pid.integral == pytest.approx(0.2)


def test_pid_anti_windup_when_saturated_high():
    pid = PidController(kp=1.0, ki=0.5, kd=0.0)
    t0 = datetime(2026, 1, 15, 12, 0, 0)
    assert pid.update(t0, 21.0, 18.0) == 1.0
    for minute in range(1, 10):
        duty = pid.update(t0 + timedelta(minutes=minute), 21.0, 18.0)
        assert duty == 1.0
    assert pid.integral == 0.0


def test_pid_integral_decreases_when_too_hot():
    pid = PidController(kp=0.0, ki=1.0, kd=0.0)
    t0 = datetime(2026, 1, 15, 12, 0, 0)
    pid.update(t0, 21.0, 20.0)
    assert pid.update(t0 + timedelta(minutes=1), 21.0, 20.0) == pytest.approx(1.0)
    assert pid.update(t0 + timedelta(minutes=2), 21.0, 22.0) == pytest.approx(0.0)
    assert pid.integral == 0.0


def test_pid_derivative_term_reacts_to_falling_temperature():
    pid = PidController(kp=0.0, ki=0.0, kd=0.5)
    t0 = datetime(2026, 1, 15, 12, 0, 0)
    assert pid.update(t0, 21.0, 21.0) == 0.0
    duty = pid.update(t0 + timedelta(minutes=1), 21.0, 20.5)
    assert duty > 0.0


def test_pid_reset_clears_state():
    pid = PidController(kp=0.0, ki=0.1, kd=0.0)
    t0 = datetime(2026, 1, 15, 12, 0, 0)
    pid.update(t0, 21.0, 20.0)
    pid.update(t0 + timedelta(minutes=1), 21.0, 20.0)
    assert pid.integral > 0
    pid.reset()
    assert pid.integral == 0.0
    assert pid.last_duty == 0.0


def test_pwm_scheduler_splits_cycle_and_resets_each_period():
    pwm = PwmScheduler(period_s=900)
    t0 = datetime(2026, 1, 15, 12, 0, 0)
    assert pwm.update(t0, 0.25) is True
    assert pwm.scheduled_on_s == 225.0
    assert pwm.update(t0 + timedelta(seconds=224), 0.25) is True
    assert pwm.update(t0 + timedelta(seconds=225), 0.25) is False
    assert pwm.update(t0 + timedelta(seconds=899), 0.25) is False
    assert pwm.update(t0 + timedelta(seconds=900), 0.5) is True
    assert pwm.scheduled_on_s == 450.0
    assert pwm.duty == 0.5


def test_sliding_pwm_starts_on_and_tracks_duty():
    pwm = SlidingWindowPwmScheduler(period_s=900, min_pulse_s=60, min_off_s=60, band_s=30)
    assert pwm.band_s == 30.0
    t0 = datetime(2026, 1, 15, 12, 0, 0)
    assert pwm.update(t0, 0.2) is True
    assert pwm.update(t0 + timedelta(seconds=179), 0.2) is True
    assert pwm.update(t0 + timedelta(seconds=209), 0.2) is True
    assert pwm.update(t0 + timedelta(seconds=210), 0.2) is False
    assert pwm.update(t0 + timedelta(seconds=269), 0.2) is False
    assert pwm.update(t0 + timedelta(seconds=959), 0.2) is False
    assert pwm.update(t0 + timedelta(seconds=960), 0.2) is True


def test_sliding_pwm_average_matches_duty_over_long_run():
    pwm = SlidingWindowPwmScheduler(period_s=900, min_pulse_s=60, min_off_s=60, band_s=30)
    t0 = datetime(2026, 1, 15, 12, 0, 0)
    states = [
        pwm.update(t0 + timedelta(seconds=second), 0.2)
        for second in range(0, 4 * 3600)
    ]
    steady = states[2 * 3600 :]
    assert sum(steady) / len(steady) == pytest.approx(0.2, abs=0.02)


def test_sliding_pwm_saturation_keeps_heater_continuously_on():
    t0 = datetime(2026, 1, 15, 12, 0, 0)
    for duty in (0.95, 1.0):
        pwm = SlidingWindowPwmScheduler(period_s=900, min_pulse_s=60, min_off_s=60)
        assert pwm.scheduled_on_s == 0.0
        states = [
            pwm.update(t0 + timedelta(seconds=second), duty)
            for second in range(0, 2 * 900 + 1)
        ]
        assert all(states)
        assert pwm.scheduled_on_s == 900.0


def test_sliding_pwm_tracks_duty_across_range():
    t0 = datetime(2026, 1, 15, 12, 0, 0)
    for duty in (0.1, 0.2, 0.5, 0.8, 0.9):
        pwm = SlidingWindowPwmScheduler(period_s=900, min_pulse_s=60, min_off_s=60, band_s=30)
        states = [
            pwm.update(t0 + timedelta(seconds=second), duty)
            for second in range(0, 4 * 3600)
        ]
        measured = sum(states[2 * 3600 :]) / len(states[2 * 3600 :])
        assert measured == pytest.approx(duty, abs=0.035)


def test_sliding_pwm_band_validation_and_configure():
    with pytest.raises(ValueError, match="strictement positif"):
        SlidingWindowPwmScheduler(period_s=900, band_s=0)
    with pytest.raises(ValueError, match="inférieur"):
        SlidingWindowPwmScheduler(period_s=300, band_s=300)
    pwm = SlidingWindowPwmScheduler(period_s=900, band_s=30)
    t0 = datetime(2026, 1, 15, 12, 0, 0)
    assert pwm.update(t0, 0.5) is True
    pwm.configure(period_s=900, band_s=20)
    assert pwm.band_s == 20.0
    assert pwm.heater_on is False


def test_sliding_pwm_stops_quickly_when_duty_becomes_zero():
    pwm = SlidingWindowPwmScheduler(period_s=900, min_pulse_s=60, min_off_s=60)
    t0 = datetime(2026, 1, 15, 12, 0, 0)
    assert pwm.update(t0, 0.5) is True
    assert pwm.update(t0 + timedelta(seconds=60), 0.0) is False


def test_pwm_scheduler_minimum_pulse_and_off():
    pwm = PwmScheduler(period_s=900, min_pulse_s=60, min_off_s=60)
    t0 = datetime(2026, 1, 15, 12, 0, 0)
    assert pwm.update(t0, 0.01) is False
    assert pwm.scheduled_on_s == 0.0
    pwm.reset()
    assert pwm.update(t0, 0.99) is True
    assert pwm.scheduled_on_s == 900.0

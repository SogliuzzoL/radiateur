from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from radiateur.thermal import FirstOrderThermalParams, predict_off_response


def test_predict_off_response_requires_enough_history():
    t0 = datetime(2026, 12, 21, 12, 0, 0)
    params = FirstOrderThermalParams(gain_c=2.0, tau_s=600.0, delay_s=120.0)
    samples = [(t0 - timedelta(minutes=5), 20.0, True)]
    assert (
        predict_off_response(
            samples,
            t0=t0,
            current_temp_c=20.0,
            params=params,
            history_window_s=3600.0,
        )
        is None
    )


def test_predict_off_response_decays_after_delay():
    t0 = datetime(2026, 12, 21, 12, 0, 0)
    params = FirstOrderThermalParams(gain_c=2.0, tau_s=600.0, delay_s=120.0)
    samples = []
    for minute in range(-180, 1, 5):
        samples.append((t0 + timedelta(minutes=minute), 20.0, True))
    prediction = predict_off_response(
        samples,
        t0=t0,
        current_temp_c=20.0,
        params=params,
        history_window_s=7200.0,
        horizon_s=3600.0,
        dt_s=5.0,
    )
    assert prediction is not None
    assert prediction.expected_delta_at(0.0) == pytest.approx(0.0, abs=0.01)
    assert prediction.expected_delta_at(60.0) <= 0.01
    assert prediction.expected_delta_at(1200.0) < prediction.expected_delta_at(240.0)
    assert prediction.expected_delta_at(3600.0) < -0.1


def test_predict_off_response_flags_sustained_rise_residual():
    t0 = datetime(2026, 12, 21, 12, 0, 0)
    params = FirstOrderThermalParams(gain_c=2.0, tau_s=600.0, delay_s=120.0)
    samples = [
        (t0 + timedelta(minutes=minute), 20.0, True)
        for minute in range(-180, 1, 5)
    ]
    prediction = predict_off_response(
        samples,
        t0=t0,
        current_temp_c=20.0,
        params=params,
        history_window_s=7200.0,
        horizon_s=3600.0,
        dt_s=5.0,
    )
    assert prediction is not None
    expected = prediction.expected_delta_at(1200.0)
    observed_if_stuck_on = 0.4
    assert observed_if_stuck_on - expected > 0.3

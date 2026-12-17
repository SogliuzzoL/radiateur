from __future__ import annotations

import pytest

from radiateur.models import SensorReading
from radiateur.sensor import ReadingSmoother


def test_median_smoothing_and_offset():
    smoother = ReadingSmoother(window=3, offset_c=0.5)
    first = smoother.add(SensorReading(20.0, 40.0))
    assert first == SensorReading(20.5, 40.0)
    smoother.add(SensorReading(22.0, 46.0))
    smoothed = smoother.add(SensorReading(21.0, 44.0))
    assert smoothed.temperature == 21.5
    assert smoothed.humidity == 44.0


def test_window_keeps_last_values():
    smoother = ReadingSmoother(window=2, offset_c=0.0)
    smoother.add(SensorReading(20.0, 40.0))
    smoother.add(SensorReading(22.0, 46.0))
    result = smoother.add(SensorReading(30.0, 50.0))
    assert result.temperature == 26.0
    assert result.humidity == 48.0


def test_invalid_readings_and_window():
    with pytest.raises(ValueError):
        ReadingSmoother(window=0)
    smoother = ReadingSmoother()
    with pytest.raises(ValueError):
        smoother.add(SensorReading(200.0, 50.0))
    with pytest.raises(ValueError):
        smoother.add(SensorReading(20.0, 150.0))


def test_reset_clears_history():
    smoother = ReadingSmoother(window=3, offset_c=0.0)
    smoother.add(SensorReading(10.0, 40.0))
    smoother.reset()
    assert smoother.add(SensorReading(20.0, 50.0)) == SensorReading(20.0, 50.0)

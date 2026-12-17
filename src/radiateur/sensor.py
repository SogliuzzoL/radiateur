"""Capteur de température et dehumidité DHT11 avec lissage."""

from __future__ import annotations

import contextlib
from collections import deque
from statistics import median
from typing import Protocol

from .models import SensorReading


class Sensor(Protocol):
    def read(self) -> SensorReading | None: ...

    def close(self) -> None: ...


class ReadingSmoother:
    """Lisse les lectures par médiane glissante et applique un offset de calibration."""

    def __init__(self, window: int = 3, offset_c: float = 0.0) -> None:
        if window < 1:
            raise ValueError("window doit être supérieur ou égal à 1")
        self._temperatures: deque[float] = deque(maxlen=window)
        self._humidities: deque[float] = deque(maxlen=window)
        self._offset_c = float(offset_c)

    def add(self, reading: SensorReading) -> SensorReading:
        temperature = float(reading.temperature)
        humidity = float(reading.humidity)
        if not (-40.0 <= temperature <= 80.0):
            raise ValueError("température hors plage")
        if not (0.0 <= humidity <= 100.0):
            raise ValueError("humidité hors plage")
        self._temperatures.append(temperature)
        self._humidities.append(humidity)
        smoothed_temperature = round(median(self._temperatures) + self._offset_c, 2)
        smoothed_humidity = round(median(self._humidities), 1)
        return SensorReading(temperature=smoothed_temperature, humidity=smoothed_humidity)

    def reset(self) -> None:
        self._temperatures.clear()
        self._humidities.clear()


class Dht11Sensor:
    """Adaptateur Blinka pour le DHT11. Les imports matériels sont paresseux."""

    def __init__(self, gpio_pin: int = 4) -> None:
        self._gpio_pin = gpio_pin
        self._sensor = None

    def _get_sensor(self):
        if self._sensor is None:
            import adafruit_dht  # type: ignore[import-not-found]
            import board  # type: ignore[import-not-found]

            pin = getattr(board, f"D{self._gpio_pin}")
            self._sensor = adafruit_dht.DHT11(pin)
        return self._sensor

    def read(self) -> SensorReading | None:
        try:
            sensor = self._get_sensor()
            temperature = sensor.temperature
            humidity = sensor.humidity
            if temperature is None or humidity is None:
                return None
            temperature_f = float(temperature)
            humidity_f = float(humidity)
            if not (-40.0 <= temperature_f <= 80.0) or not (0.0 <= humidity_f <= 100.0):
                return None
            return SensorReading(temperature=temperature_f, humidity=humidity_f)
        except Exception:
            return None

    def close(self) -> None:
        if self._sensor is not None:
            with contextlib.suppress(Exception):
                self._sensor.exit()
            self._sensor = None

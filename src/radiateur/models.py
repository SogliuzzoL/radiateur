"""Modèles de domaine partagés."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class Mode(StrEnum):
    PRESENT = "present"
    AWAY = "away"
    SLEEP = "sleep"
    VACATION = "vacation"


class PresenceOverride(StrEnum):
    AUTO = "auto"
    PRESENT = "present"
    ABSENT = "absent"


class SleepOverride(StrEnum):
    AUTO = "auto"
    SLEEP = "sleep"
    AWAKE = "awake"


class ControllerMode(StrEnum):
    HYSTERESIS = "hysteresis"
    PID = "pid"


class PwmMode(StrEnum):
    FIXED = "fixed"
    SLIDING = "sliding"


@dataclass(frozen=True)
class SensorReading:
    temperature: float
    humidity: float

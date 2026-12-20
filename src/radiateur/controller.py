"""Régulation PI/PID à sortie en duty cycle et ordonnancement PWM."""

from __future__ import annotations

from collections import deque
from datetime import datetime, timedelta

_DERIVATIVE_FILTER_TAU_MIN = 2.0


class PidController:
    """PID chauffage avec sortie normalisée u dans [0, 1].

    Gains :
    - kp : fraction de puissance par °C d'erreur
    - ki : fraction de puissance par °C d'erreur et par minute
    - kd : fraction de puissance par °C par minute de variation de température
    """

    def __init__(self, kp: float, ki: float, kd: float) -> None:
        self.kp = float(kp)
        self.ki = float(ki)
        self.kd = float(kd)
        self._integral = 0.0
        self._last_time: datetime | None = None
        self._last_temperature: float | None = None
        self._filtered_rate_c_per_min = 0.0
        self._last_duty = 0.0
        self._last_error = 0.0

    def reset(self) -> None:
        self._integral = 0.0
        self._last_time = None
        self._last_temperature = None
        self._filtered_rate_c_per_min = 0.0
        self._last_duty = 0.0
        self._last_error = 0.0

    @property
    def integral(self) -> float:
        return self._integral

    @property
    def last_duty(self) -> float:
        return self._last_duty

    @property
    def last_error(self) -> float:
        return self._last_error

    def update(self, now: datetime, setpoint: float, temperature: float) -> float:
        error = setpoint - temperature
        if self._last_time is None or self._last_temperature is None:
            dt_min = 0.0
            raw_rate = 0.0
        else:
            dt_s = (now - self._last_time).total_seconds()
            if dt_s <= 0:
                return self._last_duty
            dt_min = dt_s / 60.0
            raw_rate = (temperature - self._last_temperature) / dt_min

        if dt_min > 0:
            alpha = dt_min / (_DERIVATIVE_FILTER_TAU_MIN + dt_min)
            self._filtered_rate_c_per_min = (
                alpha * raw_rate + (1.0 - alpha) * self._filtered_rate_c_per_min
            )
        proportional = self.kp * error
        derivative = -self.kd * self._filtered_rate_c_per_min

        if self.ki > 0 and dt_min > 0:
            u_without_integration = proportional + self._integral + derivative
            can_integrate_high = u_without_integration < 1.0 or error < 0
            can_integrate_low = u_without_integration > 0.0 or error > 0
            if can_integrate_high and can_integrate_low:
                candidate = self._integral + self.ki * error * dt_min
                self._integral = min(1.0, max(0.0, candidate))

        duty = proportional + self._integral + derivative
        duty = min(1.0, max(0.0, duty))
        self._last_time = now
        self._last_temperature = temperature
        self._last_duty = duty
        self._last_error = error
        return duty


class PwmScheduler:
    """Transforme un duty cycle en créneaux ON/OFF sur une période fixe."""

    def __init__(
        self,
        period_s: float,
        min_pulse_s: float = 60.0,
        min_off_s: float = 60.0,
    ) -> None:
        self._period_s = float(period_s)
        self._min_pulse_s = float(min_pulse_s)
        self._min_off_s = float(min_off_s)
        self._period_start: datetime | None = None
        self._duty = 0.0
        self._scheduled_on_s = 0.0

    @property
    def period_s(self) -> float:
        return self._period_s

    @property
    def duty(self) -> float:
        return self._duty

    @property
    def scheduled_on_s(self) -> float:
        return self._scheduled_on_s

    def elapsed_s(self, now: datetime) -> float:
        if self._period_start is None:
            return 0.0
        return max(0.0, (now - self._period_start).total_seconds())

    def configure(self, period_s: float) -> None:
        period_s = float(period_s)
        if period_s != self._period_s:
            self._period_s = period_s
            self.reset()

    def reset(self) -> None:
        self._period_start = None
        self._duty = 0.0
        self._scheduled_on_s = 0.0

    def update(self, now: datetime, duty: float) -> bool:
        duty = min(1.0, max(0.0, float(duty)))
        if (
            self._period_start is None
            or (now - self._period_start).total_seconds() >= self._period_s
        ):
            self._period_start = now
            self._duty = duty
            on_s = duty * self._period_s
            if on_s < self._min_pulse_s:
                on_s = 0.0
            elif self._period_s - on_s < self._min_off_s:
                on_s = self._period_s
            self._scheduled_on_s = on_s
        return self.elapsed_s(now) < self._scheduled_on_s


class SlidingWindowPwmScheduler:
    """Fenêtre glissante : le radiateur est allumé par blocs pour respecter
    la fraction u(t) sur les `period_s` dernières secondes, sans frontière fixe.

    L'écart entre le temps ON cible et le temps ON cumulé est encadré par
    une bande symétrique +/- band_s. Une demande proche de 100 % est traitée
    comme un ON continu lorsque le temps OFF cible serait inférieur au
    minimum d'extinction.
    """

    def __init__(
        self,
        period_s: float,
        min_pulse_s: float = 60.0,
        min_off_s: float = 60.0,
        band_s: float = 30.0,
    ) -> None:
        period_s = float(period_s)
        band_s = float(band_s)
        if band_s <= 0:
            raise ValueError("band_s doit être strictement positif")
        if band_s >= period_s:
            raise ValueError("band_s doit être inférieur à period_s")
        self._period_s = period_s
        self._min_pulse_s = float(min_pulse_s)
        self._min_off_s = float(min_off_s)
        self._band_s = band_s
        self._intervals: deque[tuple[datetime, datetime]] = deque()
        self._on_start: datetime | None = None
        self._heater_on = False
        self._last_switch_at: datetime | None = None
        self._last_duty = 0.0

    @property
    def period_s(self) -> float:
        return self._period_s

    @property
    def band_s(self) -> float:
        return self._band_s

    @property
    def duty(self) -> float:
        return self._last_duty

    @property
    def scheduled_on_s(self) -> float:
        target = self._last_duty * self._period_s
        if self._period_s - target < self._min_off_s:
            return self._period_s
        return target

    @property
    def heater_on(self) -> bool:
        return self._heater_on

    def elapsed_s(self, now: datetime) -> float:
        return self._on_time_s(now)

    def configure(self, period_s: float, band_s: float | None = None) -> None:
        period_s = float(period_s)
        new_band = self._band_s if band_s is None else float(band_s)
        if new_band <= 0:
            raise ValueError("band_s doit être strictement positif")
        if new_band >= period_s:
            raise ValueError("band_s doit être inférieur à period_s")
        if period_s != self._period_s or new_band != self._band_s:
            self._period_s = period_s
            self._band_s = new_band
            self.reset()

    def reset(self) -> None:
        self._intervals.clear()
        self._on_start = None
        self._heater_on = False
        self._last_switch_at = None
        self._last_duty = 0.0

    def _prune(self, now: datetime) -> None:
        window_start = now - timedelta(seconds=self._period_s)
        while self._intervals and self._intervals[0][1] <= window_start:
            self._intervals.popleft()

    def _on_time_s(self, now: datetime) -> float:
        window_start = now - timedelta(seconds=self._period_s)
        total = 0.0
        for start, end in self._intervals:
            overlap_start = max(start, window_start)
            overlap_end = min(end, now)
            if overlap_end > overlap_start:
                total += (overlap_end - overlap_start).total_seconds()
        if self._heater_on and self._on_start is not None:
            overlap_start = max(self._on_start, window_start)
            if now > overlap_start:
                total += (now - overlap_start).total_seconds()
        return total

    def update(self, now: datetime, duty: float) -> bool:
        duty = min(1.0, max(0.0, float(duty)))
        self._last_duty = duty
        self._prune(now)
        target_on_s = duty * self._period_s
        if self._period_s - target_on_s < self._min_off_s:
            target_on_s = self._period_s
        deficit_s = target_on_s - self._on_time_s(now)

        if not self._heater_on:
            min_off_elapsed = (
                self._last_switch_at is None
                or (now - self._last_switch_at).total_seconds() >= self._min_off_s
            )
            if duty > 0 and min_off_elapsed and deficit_s >= self._band_s:
                self._heater_on = True
                self._on_start = now
                self._last_switch_at = now
            return self._heater_on

        min_on_elapsed = (
            self._on_start is not None
            and (now - self._on_start).total_seconds() >= self._min_pulse_s
        )
        if min_on_elapsed and (duty <= 0 or deficit_s <= -self._band_s):
            self._intervals.append((self._on_start or now, now))
            self._heater_on = False
            self._on_start = None
            self._last_switch_at = now
        return self._heater_on

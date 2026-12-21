"""Moteur du thermostat : modes, régulation, sécurité et orchestration."""

from __future__ import annotations

import json
import logging
import threading
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from .config import AppConfig, SleepSlot
from .controller import PidController, PwmScheduler, SlidingWindowPwmScheduler
from .models import ControllerMode, Mode, PresenceOverride, PwmMode, SleepOverride
from .presence import PresenceDetector
from .rf import RfTransmitter
from .sensor import ReadingSmoother, Sensor
from .storage import Storage, isoformat_seconds
from .thermal import (
    FirstOrderThermalParams,
    OffModelPrediction,
    predict_off_response,
)

logger = logging.getLogger("radiateur.engine")
SETTINGS_KEY = "runtime_settings_v1"
MIN_SETPOINT_C = 5.0
MAX_SETPOINT_C = 30.0


def _parse_hhmm(value: str) -> int:
    hours, minutes = value.split(":")
    return int(hours) * 60 + int(minutes)


def in_sleep_schedule(now: datetime, slots: list[SleepSlot]) -> bool:
    current = now.hour * 60 + now.minute
    for slot in slots:
        start = _parse_hhmm(slot.start)
        end = _parse_hhmm(slot.end)
        if start < end and start <= current < end:
            return True
        if start > end and (current >= start or current < end):
            return True
    return False


@dataclass
class RuntimeSettings:
    present_setpoint_c: float
    absent_setpoint_c: float
    sleep_setpoint_c: float
    vacation_active: bool = False
    vacation_end: datetime | None = None
    presence_override: PresenceOverride = PresenceOverride.AUTO
    sleep_override: SleepOverride = SleepOverride.AUTO
    controller: ControllerMode = ControllerMode.HYSTERESIS
    pid_kp: float = 0.3
    pid_ki: float = 0.01
    pid_kd: float = 0.0
    pid_period_s: float = 900.0
    pwm_mode: PwmMode = PwmMode.FIXED
    pid_sliding_band_s: float = 30.0

    @classmethod
    def from_config(cls, config: AppConfig) -> RuntimeSettings:
        thermostat = config.thermostat
        pid = config.pid
        return cls(
            present_setpoint_c=thermostat.present_setpoint_c,
            absent_setpoint_c=thermostat.absent_setpoint_c,
            sleep_setpoint_c=thermostat.sleep_setpoint_c,
            pid_kp=pid.kp,
            pid_ki=pid.ki,
            pid_kd=pid.kd,
            pid_period_s=pid.period_s,
            pwm_mode=pid.pwm_mode,
            pid_sliding_band_s=pid.sliding_band_s,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "present_setpoint_c": self.present_setpoint_c,
            "absent_setpoint_c": self.absent_setpoint_c,
            "sleep_setpoint_c": self.sleep_setpoint_c,
            "vacation_active": self.vacation_active,
            "vacation_end": None
            if self.vacation_end is None
            else isoformat_seconds(self.vacation_end),
            "presence_override": self.presence_override.value,
            "sleep_override": self.sleep_override.value,
            "controller": self.controller.value,
            "pid_kp": self.pid_kp,
            "pid_ki": self.pid_ki,
            "pid_kd": self.pid_kd,
            "pid_period_s": self.pid_period_s,
            "pwm_mode": self.pwm_mode.value,
            "pid_sliding_band_s": self.pid_sliding_band_s,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any], defaults: RuntimeSettings) -> RuntimeSettings:
        vacation_end_value = data.get("vacation_end")
        vacation_end = (
            datetime.fromisoformat(vacation_end_value) if vacation_end_value else None
        )
        return cls(
            present_setpoint_c=float(
                data.get("present_setpoint_c", defaults.present_setpoint_c)
            ),
            absent_setpoint_c=float(data.get("absent_setpoint_c", defaults.absent_setpoint_c)),
            sleep_setpoint_c=float(data.get("sleep_setpoint_c", defaults.sleep_setpoint_c)),
            vacation_active=bool(data.get("vacation_active", defaults.vacation_active)),
            vacation_end=vacation_end,
            presence_override=PresenceOverride(
                data.get("presence_override", defaults.presence_override.value)
            ),
            sleep_override=SleepOverride(
                data.get("sleep_override", defaults.sleep_override.value)
            ),
            controller=ControllerMode(
                data.get("controller", defaults.controller.value)
            ),
            pid_kp=float(data.get("pid_kp", defaults.pid_kp)),
            pid_ki=float(data.get("pid_ki", defaults.pid_ki)),
            pid_kd=float(data.get("pid_kd", defaults.pid_kd)),
            pid_period_s=float(data.get("pid_period_s", defaults.pid_period_s)),
            pwm_mode=PwmMode(data.get("pwm_mode", defaults.pwm_mode.value)),
            pid_sliding_band_s=float(
                data.get("pid_sliding_band_s", defaults.pid_sliding_band_s)
            ),
        )


class ThermostatEngine:
    def __init__(
        self,
        config: AppConfig,
        sensor: Sensor,
        rf: RfTransmitter,
        presence: PresenceDetector,
        storage: Storage,
        clock: Callable[[], datetime] = datetime.now,
    ) -> None:
        self.config = config
        self._sensor = sensor
        self._rf = rf
        self._presence = presence
        self._storage = storage
        self._clock = clock
        self._lock = threading.RLock()
        self._started_at = clock()
        self._smoother = ReadingSmoother(
            window=config.sensor.median_window,
            offset_c=config.sensor.offset_c,
        )
        self._temperature: float | None = None
        self._humidity: float | None = None
        self._last_valid_reading_at: datetime | None = None
        self._sensor_fault = False
        self._heater_on = False
        self._last_switch_at: datetime | None = None
        self._heating_started_at: datetime | None = None
        self._max_duration_lock = False
        self._overheat_lock = False
        self._startup_off_pending = True
        self._effective_mode = Mode.PRESENT
        self._target_setpoint: float | None = config.thermostat.present_setpoint_c
        self._last_reason = "startup"
        self._last_logged_mode: Mode | None = None
        self._last_measurement_at: datetime | None = None
        self._last_prune_at: datetime | None = None
        self._rf_command: str | None = None
        self._rf_baseline_temperature: float | None = None
        self._rf_command_sent_at: datetime | None = None
        self._rf_confirmed = False
        self._rf_retry_count = 0
        self._rf_last_retry_at: datetime | None = None
        self._rf_last_tx_at: datetime | None = None
        self._rf_fast_retry_count = 0
        self._rf_off_prediction: OffModelPrediction | None = None
        self._rf_model_expected_delta: float | None = None
        self._rf_model_residual: float | None = None
        self._rf_model_false_off = False
        self._settings = self._load_settings()
        self._pid = PidController(
            kp=self._settings.pid_kp,
            ki=self._settings.pid_ki,
            kd=self._settings.pid_kd,
        )
        self._pwm: PwmScheduler | SlidingWindowPwmScheduler = self._make_pwm_scheduler()
        self._pid_setpoint: float | None = None
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None

    # ------------------------------------------------------------------ settings
    def _make_pwm_scheduler(self) -> PwmScheduler | SlidingWindowPwmScheduler:
        if self._settings.pwm_mode is PwmMode.SLIDING:
            return SlidingWindowPwmScheduler(
                period_s=self._settings.pid_period_s,
                band_s=self._settings.pid_sliding_band_s,
            )
        return PwmScheduler(period_s=self._settings.pid_period_s)

    def _load_settings(self) -> RuntimeSettings:
        defaults = RuntimeSettings.from_config(self.config)
        raw = self._storage.get_kv(SETTINGS_KEY)
        if not raw:
            return defaults
        try:
            return RuntimeSettings.from_dict(json.loads(raw), defaults)
        except (ValueError, TypeError, json.JSONDecodeError):
            logger.warning("paramètres persistés illisibles, retour aux valeurs par défaut")
            return defaults

    def _save_settings(self) -> None:
        self._storage.set_kv(SETTINGS_KEY, json.dumps(self._settings.to_dict()))

    def _record_event(
        self,
        moment: datetime,
        event_type: str,
        message: str,
        data: dict[str, Any] | None = None,
    ) -> None:
        try:
            self._storage.record_event(moment, event_type, message, data)
        except Exception:
            logger.exception("impossible d'enregistrer l'événement")

    # ------------------------------------------------------------------ sensor
    def _read_sensor(self, now: datetime) -> None:
        try:
            reading = self._sensor.read()
        except Exception:
            logger.exception("erreur inattendue du capteur")
            return
        if reading is None:
            return
        try:
            smoothed = self._smoother.add(reading)
        except ValueError:
            return
        self._temperature = smoothed.temperature
        self._humidity = smoothed.humidity
        self._last_valid_reading_at = now

    def _update_sensor_health(self, now: datetime) -> None:
        timeout = self.config.sensor.failure_timeout_s
        if self._last_valid_reading_at is None:
            fault = (now - self._started_at).total_seconds() > timeout
        else:
            fault = (now - self._last_valid_reading_at).total_seconds() > timeout
        if fault and not self._sensor_fault:
            self._sensor_fault = True
            self._record_event(now, "sensor_fault", "Capteur DHT11 muet : radiateur coupé")
        elif not fault and self._sensor_fault:
            self._sensor_fault = False
            self._record_event(now, "sensor_restored", "Capteur DHT11 rétabli")

    def _sensor_ok(self) -> bool:
        return self._temperature is not None and not self._sensor_fault

    # ------------------------------------------------------------------ presence
    def _poll_presence(self, now: datetime) -> None:
        if not self.config.presence.enabled:
            return
        try:
            self._presence.poll(now)
        except Exception:
            logger.exception("erreur pendant la détection de présence")

    def _is_present(self) -> bool:
        override = self._settings.presence_override
        if override is PresenceOverride.PRESENT:
            return True
        if override is PresenceOverride.ABSENT:
            return False
        if not self.config.presence.enabled:
            return True
        return self._presence.is_present()

    def _is_sleep(self, now: datetime) -> bool:
        override = self._settings.sleep_override
        if override is SleepOverride.SLEEP:
            return True
        if override is SleepOverride.AWAKE:
            return False
        return in_sleep_schedule(now, self.config.thermostat.sleep_schedule)

    def _resolve_mode(self, now: datetime) -> tuple[Mode, float | None]:
        settings = self._settings
        if (
            settings.vacation_active
            and settings.vacation_end is not None
            and now >= settings.vacation_end
        ):
            settings.vacation_active = False
            settings.vacation_end = None
            self._save_settings()
            self._record_event(now, "vacation_end", "Fin automatique du mode vacances")
        if settings.vacation_active:
            return Mode.VACATION, None
        if not self._is_present():
            return Mode.AWAY, settings.absent_setpoint_c
        if self._is_sleep(now):
            return Mode.SLEEP, settings.sleep_setpoint_c
        return Mode.PRESENT, settings.present_setpoint_c

    # ------------------------------------------------------------------ control
    def _reset_off_model(self) -> None:
        self._rf_off_prediction = None
        self._rf_model_expected_delta = None
        self._rf_model_residual = None

    def _start_off_model_check(self, now: datetime) -> None:
        self._reset_off_model()
        thermal = self.config.thermal
        if not thermal.enabled or self._temperature is None:
            return
        since = now - timedelta(seconds=thermal.history_window_s)
        rows = self._storage.measurements_since(since)
        samples: list[tuple[datetime, float, bool]] = []
        for row in rows:
            temp = row["temperature"]
            if temp is None:
                continue
            try:
                moment = datetime.fromisoformat(row["ts"])
            except ValueError:
                continue
            samples.append((moment, float(temp), bool(row["heater_on"])))
        samples.append((now, self._temperature, self._heater_on))
        params = FirstOrderThermalParams(
            gain_c=thermal.gain_c,
            tau_s=thermal.tau_s,
            delay_s=thermal.delay_s,
        )
        prediction = predict_off_response(
            samples,
            t0=now,
            current_temp_c=self._temperature,
            params=params,
            history_window_s=thermal.history_window_s,
            horizon_s=max(3600.0, 4.0 * params.tau_s),
        )
        self._rf_off_prediction = prediction
        if prediction is not None:
            self._rf_model_expected_delta = prediction.expected_delta_at(0.0)
            self._rf_model_residual = 0.0

    def _update_off_model(self, now: datetime) -> None:
        prediction = self._rf_off_prediction
        if prediction is None or self._temperature is None:
            return
        elapsed = max(0.0, (now - prediction.t0).total_seconds())
        expected = prediction.expected_delta_at(elapsed)
        observed = self._temperature - prediction.baseline_temp_c
        self._rf_model_expected_delta = round(expected, 2)
        self._rf_model_residual = round(observed - expected, 2)

    def _begin_rf_supervision(self, command: str, now: datetime) -> None:
        self._rf_command = command
        self._rf_baseline_temperature = self._temperature
        self._rf_command_sent_at = now
        self._rf_confirmed = False
        self._rf_retry_count = 0
        self._rf_last_retry_at = None
        self._rf_last_tx_at = now
        self._rf_fast_retry_count = 0
        self._rf_model_false_off = False
        self._reset_off_model()
        if command == "off":
            self._start_off_model_check(now)

    def _fast_retry(self, now: datetime, command: str, baseline: float, delta: float) -> bool:
        if self._rf_fast_retry_count >= self.config.rf.retry_count:
            return False
        last_tx = self._rf_last_tx_at or self._rf_command_sent_at or now
        if (now - last_tx).total_seconds() < self.config.rf.retry_interval_s:
            return False
        try:
            if command == "on":
                self._rf.send_on()
            else:
                self._rf.send_off()
        except Exception as exc:
            logger.error("échec du renvoi RF rapide %s : %s", command, exc)
            self._record_event(now, "rf_error", "Échec d'un renvoi RF rapide")
            self._rf_last_tx_at = now
            return True
        self._rf_fast_retry_count += 1
        self._rf_retry_count += 1
        self._rf_last_retry_at = now
        self._rf_last_tx_at = now
        self._record_event(
            now,
            "rf_retry",
            f"Signal RF {command.upper()} renvoyé (renvoi rapide "
            f"{self._rf_fast_retry_count}/{self.config.rf.retry_count})",
            {
                "command": command,
                "temperature": self._temperature,
                "baseline_temperature": baseline,
                "delta_c": delta,
                "retry_count": self._rf_retry_count,
                "fast_retry": True,
            },
        )
        return True

    def _resend_off(
        self,
        now: datetime,
        baseline: float,
        delta: float,
        message: str,
        extra: dict[str, Any] | None = None,
    ) -> None:
        try:
            self._rf.send_off()
        except Exception as exc:
            logger.error("échec du renvoi RF OFF : %s", exc)
            self._record_event(now, "rf_error", "Échec du renvoi RF OFF")
            self._rf_command_sent_at = now
            self._rf_last_tx_at = now
            return
        self._rf_retry_count += 1
        self._rf_last_retry_at = now
        self._rf_baseline_temperature = self._temperature
        self._rf_command_sent_at = now
        self._rf_last_tx_at = now
        self._rf_confirmed = False
        self._start_off_model_check(now)
        data: dict[str, Any] = {
            "command": "off",
            "temperature": self._temperature,
            "baseline_temperature": baseline,
            "delta_c": delta,
            "retry_count": self._rf_retry_count,
        }
        if extra:
            data.update(extra)
        self._record_event(now, "rf_retry", message, data)

    def _supervise_rf(self, now: datetime) -> None:
        if (
            self._rf_command is None
            or self._temperature is None
            or self._sensor_fault
            or self._startup_off_pending
        ):
            return
        if self._rf_baseline_temperature is None or self._rf_command_sent_at is None:
            self._rf_baseline_temperature = self._temperature
            self._rf_command_sent_at = now
            return
        baseline = self._rf_baseline_temperature
        delta = round(self._temperature - baseline, 2)
        window_s = self.config.rf.confirmation_window_s
        threshold = self.config.rf.confirmation_delta_c
        elapsed = (now - self._rf_command_sent_at).total_seconds()
        if self._rf_command == "off":
            self._update_off_model(now)
        else:
            self._reset_off_model()

        refresh_s = self.config.rf.state_refresh_interval_s
        if (
            refresh_s > 0
            and self._rf_last_tx_at is not None
            and (now - self._rf_last_tx_at).total_seconds() >= refresh_s
        ):
            try:
                if self._rf_command == "on":
                    self._rf.send_on()
                else:
                    self._rf.send_off()
                logger.info("rafraîchissement périodique de la commande RF %s", self._rf_command)
            except Exception as exc:
                logger.error("échec du rafraîchissement RF %s : %s", self._rf_command, exc)
            self._rf_last_tx_at = now
            return

        if self._rf_command == "on":
            if self._rf_confirmed:
                return
            if delta >= threshold:
                self._rf_confirmed = True
                self._record_event(
                    now,
                    "rf_confirmed",
                    f"Signal RF ON confirmé (hausse de {delta:+.2f} °C)",
                    {
                        "command": "on",
                        "temperature": self._temperature,
                        "baseline_temperature": baseline,
                        "delta_c": delta,
                        "retry_count": self._rf_retry_count,
                    },
                )
                return
            if self._fast_retry(now, "on", baseline, delta):
                return
            if elapsed < window_s:
                return
            try:
                self._rf.send_on()
            except Exception as exc:
                logger.error("échec du renvoi RF ON : %s", exc)
                self._record_event(now, "rf_error", "Échec du renvoi RF ON")
                self._rf_command_sent_at = now
                self._rf_last_tx_at = now
                return
            self._rf_retry_count += 1
            self._rf_last_retry_at = now
            self._rf_command_sent_at = now
            self._rf_last_tx_at = now
            self._record_event(
                now,
                "rf_retry",
                "Signal RF ON renvoyé : aucune hausse détectée",
                {
                    "command": "on",
                    "temperature": self._temperature,
                    "baseline_temperature": baseline,
                    "delta_c": delta,
                    "retry_count": self._rf_retry_count,
                },
            )
            return

        if self._fast_retry(now, "off", baseline, delta):
            return
        thermal = self.config.thermal
        if (
            thermal.enabled
            and self._rf_off_prediction is not None
            and self._rf_model_residual is not None
            and elapsed >= thermal.delay_s
            and self._rf_model_residual >= thermal.false_off_delta_c
        ):
            self._rf_model_false_off = True
            expected = self._rf_model_expected_delta
            residual = self._rf_model_residual
            self._resend_off(
                now,
                baseline,
                delta,
                "Signal RF OFF renvoyé : hausse incompatible avec le modèle thermique",
                {
                    "reason": "thermal_model",
                    "model_expected_delta_c": expected,
                    "model_residual_c": residual,
                },
            )
            return
        if elapsed < window_s:
            return
        if delta >= threshold:
            self._resend_off(
                now,
                baseline,
                delta,
                "Signal RF OFF renvoyé : température en hausse malgré l'arrêt",
            )
            return
        if not self._rf_confirmed:
            self._rf_confirmed = True
            data: dict[str, Any] = {
                "command": "off",
                "temperature": self._temperature,
                "baseline_temperature": baseline,
                "delta_c": delta,
                "retry_count": self._rf_retry_count,
            }
            if self._rf_model_residual is not None:
                data["model_expected_delta_c"] = self._rf_model_expected_delta
                data["model_residual_c"] = self._rf_model_residual
            self._record_event(
                now,
                "rf_confirmed",
                f"Signal RF OFF confirmé (variation {delta:+.2f} °C)",
                data,
            )

    def _apply_heater(
        self,
        now: datetime,
        desired: bool,
        mode: Mode,
        setpoint: float | None,
        reason: str,
    ) -> None:
        if self._startup_off_pending:
            try:
                self._rf.send_off()
            except Exception as exc:
                logger.error("échec de l'extinction au démarrage : %s", exc)
                self._record_event(now, "rf_error", "Échec de l'extinction au démarrage")
                return
            self._startup_off_pending = False
            self._heater_on = False
            self._heating_started_at = None
            self._last_switch_at = None
            self._begin_rf_supervision("off", now)
            self._record_event(now, "startup_off", "Extinction de sécurité au démarrage")
            return
        if desired == self._heater_on:
            return
        try:
            if desired:
                self._rf.send_on()
                self._heater_on = True
                self._heating_started_at = now
                self._last_switch_at = now
                self._begin_rf_supervision("on", now)
                self._record_event(
                    now,
                    "heater_on",
                    "Radiateur allumé",
                    {
                        "mode": mode.value,
                        "temperature": self._temperature,
                        "setpoint": setpoint,
                        "reason": reason,
                    },
                )
            else:
                self._rf.send_off()
                self._heater_on = False
                self._heating_started_at = None
                self._last_switch_at = now
                self._begin_rf_supervision("off", now)
                self._record_event(
                    now,
                    "heater_off",
                    "Radiateur éteint",
                    {
                        "mode": mode.value,
                        "temperature": self._temperature,
                        "setpoint": setpoint,
                        "reason": reason,
                    },
                )
        except Exception as exc:
            logger.error("échec de la commande RF : %s", exc)
            self._record_event(now, "rf_error", "Échec de la commande RF")

    def _evaluate(self, now: datetime) -> None:
        self._update_sensor_health(now)
        mode, setpoint = self._resolve_mode(now)
        self._effective_mode = mode
        self._target_setpoint = setpoint
        if self._last_logged_mode is not mode:
            if self._last_logged_mode is not None:
                self._record_event(
                    now,
                    "mode_change",
                    f"Mode {self._last_logged_mode.value} -> {mode.value}",
                    {
                        "from": self._last_logged_mode.value,
                        "to": mode.value,
                        "setpoint": setpoint,
                    },
                )
            self._last_logged_mode = mode

        if self._temperature is not None:
            max_t = self.config.thermostat.max_temperature_c
            if self._temperature >= max_t and not self._overheat_lock:
                self._overheat_lock = True
                self._record_event(
                    now,
                    "overheat",
                    f"Température maximale atteinte ({self._temperature} °C) : radiateur coupé",
                )
            elif self._overheat_lock and self._temperature <= max_t - 1.0:
                self._overheat_lock = False
                self._record_event(now, "overheat_cleared", "Température revenue à la normale")

        if (
            self._heater_on
            and self._heating_started_at is not None
            and not self._max_duration_lock
            and (now - self._heating_started_at).total_seconds()
            >= self.config.thermostat.max_heating_duration_s
        ):
            self._max_duration_lock = True
            self._record_event(
                now,
                "max_heating_duration",
                "Durée maximale de chauffe atteinte : radiateur coupé, réarmement requis",
            )

        desired = False
        reason = "startup"
        pid_eligible = not (
            self._startup_off_pending
            or self._sensor_fault
            or self._temperature is None
            or mode is Mode.VACATION
            or setpoint is None
            or self._overheat_lock
            or self._max_duration_lock
        )
        if self._startup_off_pending:
            reason = "startup"
        elif self._sensor_fault:
            reason = "sensor_fault"
        elif self._temperature is None:
            reason = "waiting_sensor"
        elif mode is Mode.VACATION or setpoint is None:
            reason = "vacation"
        elif self._overheat_lock:
            reason = "overheat"
        elif self._max_duration_lock:
            reason = "max_duration_lock"
        elif self._settings.controller is ControllerMode.PID:
            if self._pid_setpoint != setpoint:
                self._reset_pid_state()
                self._pid_setpoint = setpoint
            duty = self._pid.update(now, setpoint, self._temperature)
            desired = self._pwm.update(now, duty)
            reason = f"pid:{mode.value}"
        else:
            if self._pid_setpoint is not None:
                self._reset_pid_state()
            hysteresis = self.config.thermostat.hysteresis_c
            lower = setpoint - hysteresis / 2.0
            upper = setpoint + hysteresis / 2.0
            desired = (
                self._temperature < upper if self._heater_on else self._temperature <= lower
            )
            reason = mode.value
            if desired and not self._heater_on and self._last_switch_at is not None:
                elapsed = (now - self._last_switch_at).total_seconds()
                if elapsed < self.config.thermostat.min_switch_interval_s:
                    desired = False
                    reason = f"{mode.value}:min_interval"
            elif not desired and self._heater_on:
                reason = f"{mode.value}:at_setpoint"

        if self._settings.controller is ControllerMode.PID and not pid_eligible:
            self._reset_pid_state()

        self._last_reason = reason
        self._apply_heater(now, desired, mode, setpoint, reason)
        self._supervise_rf(now)

    def _reset_pid_state(self) -> None:
        self._pid.reset()
        self._pwm.reset()
        self._pid_setpoint = None

    # ------------------------------------------------------------------ history
    def record_measurement(self, now: datetime | None = None) -> None:
        with self._lock:
            now = now or self._clock()
            self._storage.record_measurement(
                now,
                self._temperature,
                self._humidity,
                self._effective_mode.value,
                self._target_setpoint,
                self._heater_on,
                self._sensor_ok(),
            )
            self._last_measurement_at = now

    def _prune(self, now: datetime) -> None:
        cutoff = now - timedelta(days=self.config.storage.retention_days)
        deleted = self._storage.prune_before(cutoff)
        if deleted:
            logger.info("%d mesures anciennes supprimées", deleted)
        self._last_prune_at = now

    # ------------------------------------------------------------------ lifecycle
    def tick(self, now: datetime | None = None) -> None:
        with self._lock:
            now = now or self._clock()
            self._poll_presence(now)
            self._read_sensor(now)
            self._evaluate(now)

    def _run(self) -> None:
        now = self._clock()
        next_sensor = now
        next_presence = now
        next_measure = now
        next_prune = now
        while not self._stop_event.is_set():
            now = self._clock()
            try:
                if now >= next_presence:
                    with self._lock:
                        self._poll_presence(now)
                    next_presence = now + timedelta(
                        seconds=self.config.presence.check_interval_s
                    )
                if now >= next_sensor:
                    with self._lock:
                        self._read_sensor(now)
                    next_sensor = now + timedelta(seconds=self.config.sensor.read_interval_s)
                with self._lock:
                    self._evaluate(now)
                    if now >= next_measure:
                        self._record_measurement_locked(now)
                        next_measure = now + timedelta(
                            seconds=self.config.storage.measurement_interval_s
                        )
                    if now >= next_prune:
                        self._prune(now)
                        next_prune = now + timedelta(hours=6)
            except Exception:
                logger.exception("erreur dans la boucle du thermostat")
            self._stop_event.wait(1.0)

    def _record_measurement_locked(self, now: datetime) -> None:
        self._storage.record_measurement(
            now,
            self._temperature,
            self._humidity,
            self._effective_mode.value,
            self._target_setpoint,
            self._heater_on,
            self._sensor_ok(),
        )
        self._last_measurement_at = now

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run, name="radiateur-engine", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread is not None:
            self._thread.join(timeout=5)
            self._thread = None

    def close(self) -> None:
        self.stop()
        try:
            self._sensor.close()
        finally:
            self._storage.close()

    # ------------------------------------------------------------------ API data
    def now(self) -> datetime:
        return self._clock()

    def history(self, hours: float) -> list[dict[str, Any]]:
        with self._lock:
            since = self._clock() - timedelta(hours=hours)
            return self._storage.measurements_since(since)

    def events(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._lock:
            return self._storage.recent_events(limit)

    def status(self) -> dict[str, Any]:
        with self._lock:
            now = self._clock()
            presence_snapshot = (
                self._presence.snapshot() if hasattr(self._presence, "snapshot") else {}
            )
            return {
                "temperature": self._temperature,
                "humidity": self._humidity,
                "sensor_ok": self._sensor_ok(),
                "sensor_fault": self._sensor_fault,
                "last_valid_reading_at": None
                if self._last_valid_reading_at is None
                else isoformat_seconds(self._last_valid_reading_at),
                "heater_on": self._heater_on,
                "mode": self._effective_mode.value,
                "target_setpoint": self._target_setpoint,
                "reason": self._last_reason,
                "settings": {
                    "present_setpoint_c": self._settings.present_setpoint_c,
                    "absent_setpoint_c": self._settings.absent_setpoint_c,
                    "sleep_setpoint_c": self._settings.sleep_setpoint_c,
                    "vacation_active": self._settings.vacation_active,
                    "vacation_end": None
                    if self._settings.vacation_end is None
                    else isoformat_seconds(self._settings.vacation_end),
                    "presence_override": self._settings.presence_override.value,
                    "sleep_override": self._settings.sleep_override.value,
                },
                "presence": {
                    "enabled": self.config.presence.enabled,
                    "present": self._is_present(),
                    "override": self._settings.presence_override.value,
                    "last_seen": presence_snapshot.get("last_seen"),
                    "last_scan_error": presence_snapshot.get("last_scan_error"),
                },
                "sleep": {
                    "active": self._is_sleep(now),
                    "override": self._settings.sleep_override.value,
                    "schedule": [
                        slot.model_dump() for slot in self.config.thermostat.sleep_schedule
                    ],
                },
                "safety": {
                    "max_duration_lock": self._max_duration_lock,
                    "overheat_lock": self._overheat_lock,
                    "sensor_fault": self._sensor_fault,
                    "max_heating_duration_s": self.config.thermostat.max_heating_duration_s,
                    "max_temperature_c": self.config.thermostat.max_temperature_c,
                    "min_switch_interval_s": self.config.thermostat.min_switch_interval_s,
                },
                "history": {
                    "measurement_interval_s": self.config.storage.measurement_interval_s,
                    "retention_days": self.config.storage.retention_days,
                },
                "rf_supervision": {
                    "command": self._rf_command,
                    "confirmed": self._rf_confirmed
                    if self._rf_baseline_temperature is not None
                    else None,
                    "baseline_temperature": self._rf_baseline_temperature,
                    "temperature_delta_c": None
                    if self._rf_baseline_temperature is None or self._temperature is None
                    else round(self._temperature - self._rf_baseline_temperature, 2),
                    "sent_at": None
                    if self._rf_command_sent_at is None
                    else isoformat_seconds(self._rf_command_sent_at),
                    "retry_count": self._rf_retry_count,
                    "fast_retry_count": self._rf_fast_retry_count,
                    "last_retry_at": None
                    if self._rf_last_retry_at is None
                    else isoformat_seconds(self._rf_last_retry_at),
                    "model_expected_delta_c": self._rf_model_expected_delta,
                    "model_residual_c": self._rf_model_residual,
                    "model_false_off_detected": self._rf_model_false_off,
                    "confirmation_window_s": self.config.rf.confirmation_window_s,
                    "confirmation_delta_c": self.config.rf.confirmation_delta_c,
                    "retry_interval_s": self.config.rf.retry_interval_s,
                    "max_fast_retries": self.config.rf.retry_count,
                },
                "controller": {
                    "mode": self._settings.controller.value,
                    "pwm_mode": self._settings.pwm_mode.value,
                    "pid": {
                        "kp": self._settings.pid_kp,
                        "ki": self._settings.pid_ki,
                        "kd": self._settings.pid_kd,
                        "period_s": self._settings.pid_period_s,
                        "integral": round(self._pid.integral, 4),
                        "duty": round(self._pid.last_duty, 4),
                        "error_c": round(self._pid.last_error, 2),
                        "scheduled_duty": round(self._pwm.duty, 4),
                        "scheduled_on_s": round(self._pwm.scheduled_on_s, 1),
                        "sliding_band_s": self._settings.pid_sliding_band_s,
                        "elapsed_in_period_s": round(self._pwm.elapsed_s(now), 1),
                    },
                },
            }

    def _validate_setpoint(self, value: float) -> float:
        value_f = float(value)
        if not MIN_SETPOINT_C <= value_f <= MAX_SETPOINT_C:
            raise ValueError(
                f"consigne hors limites ({MIN_SETPOINT_C} à {MAX_SETPOINT_C} °C)"
            )
        return value_f

    def update_setpoints(
        self,
        present: float | None = None,
        away: float | None = None,
        sleep: float | None = None,
    ) -> dict[str, Any]:
        with self._lock:
            now = self._clock()
            updated: dict[str, float] = {}
            if present is not None:
                self._settings.present_setpoint_c = self._validate_setpoint(present)
                updated["present"] = self._settings.present_setpoint_c
            if away is not None:
                self._settings.absent_setpoint_c = self._validate_setpoint(away)
                updated["away"] = self._settings.absent_setpoint_c
            if sleep is not None:
                self._settings.sleep_setpoint_c = self._validate_setpoint(sleep)
                updated["sleep"] = self._settings.sleep_setpoint_c
            if updated:
                self._save_settings()
                self._record_event(now, "setpoints_updated", "Consignes mises à jour", updated)
                self._evaluate(now)
            return self.status()

    def set_vacation(self, active: bool, end: datetime | None = None) -> dict[str, Any]:
        with self._lock:
            now = self._clock()
            if active:
                if end is not None and end <= now:
                    raise ValueError("la date de fin des vacances doit être dans le futur")
                self._settings.vacation_active = True
                self._settings.vacation_end = end
                message = "Mode vacances activé"
            else:
                self._settings.vacation_active = False
                self._settings.vacation_end = None
                message = "Mode vacances désactivé"
            self._save_settings()
            self._record_event(
                now,
                "vacation",
                message,
                {
                    "active": self._settings.vacation_active,
                    "end": None
                    if self._settings.vacation_end is None
                    else isoformat_seconds(self._settings.vacation_end),
                },
            )
            self._evaluate(now)
            return self.status()

    def set_presence_override(self, override: PresenceOverride | str) -> dict[str, Any]:
        with self._lock:
            now = self._clock()
            parsed = PresenceOverride(override)
            self._settings.presence_override = parsed
            self._save_settings()
            self._record_event(now, "presence_override", f"Présence forcée : {parsed.value}")
            self._evaluate(now)
            return self.status()

    def set_sleep_override(self, override: SleepOverride | str) -> dict[str, Any]:
        with self._lock:
            now = self._clock()
            parsed = SleepOverride(override)
            self._settings.sleep_override = parsed
            self._save_settings()
            self._record_event(now, "sleep_override", f"Sommeil forcé : {parsed.value}")
            self._evaluate(now)
            return self.status()

    def set_control(
        self,
        controller: ControllerMode | str | None = None,
        pwm_mode: PwmMode | str | None = None,
        kp: float | None = None,
        ki: float | None = None,
        kd: float | None = None,
        period_s: float | None = None,
        sliding_band_s: float | None = None,
    ) -> dict[str, Any]:
        with self._lock:
            now = self._clock()
            update: dict[str, Any] = {}
            if controller is not None:
                parsed = ControllerMode(controller)
                self._settings.controller = parsed
                update["controller"] = parsed.value
            if pwm_mode is not None:
                parsed_pwm = PwmMode(pwm_mode)
                self._settings.pwm_mode = parsed_pwm
                update["pwm_mode"] = parsed_pwm.value
            if kp is not None:
                value = float(kp)
                if not 0 <= value <= 10:
                    raise ValueError("kp doit être entre 0 et 10")
                self._settings.pid_kp = value
                self._pid.kp = value
                update["kp"] = value
            if ki is not None:
                value = float(ki)
                if not 0 <= value <= 10:
                    raise ValueError("ki doit être entre 0 et 10")
                self._settings.pid_ki = value
                self._pid.ki = value
                update["ki"] = value
            if kd is not None:
                value = float(kd)
                if not 0 <= value <= 10:
                    raise ValueError("kd doit être entre 0 et 10")
                self._settings.pid_kd = value
                self._pid.kd = value
                update["kd"] = value
            if period_s is not None:
                value = float(period_s)
                if not 300 <= value <= 7200:
                    raise ValueError("period_s doit être entre 300 et 7200")
                self._settings.pid_period_s = value
                update["period_s"] = value
            if sliding_band_s is not None:
                value = float(sliding_band_s)
                if not 5 <= value <= 120:
                    raise ValueError("sliding_band_s doit être entre 5 et 120")
                self._settings.pid_sliding_band_s = value
                update["sliding_band_s"] = value
            if update:
                self._pwm = self._make_pwm_scheduler()
                self._reset_pid_state()
                self._save_settings()
                self._record_event(now, "control_updated", "Régulation mise à jour", update)
                self._evaluate(now)
            return self.status()

    def reset_max_duration_lock(self) -> dict[str, Any]:
        with self._lock:
            now = self._clock()
            self._max_duration_lock = False
            if self._heater_on:
                self._heating_started_at = now
            self._record_event(now, "safety_reset", "Verrou de durée maximale réarmé")
            self._evaluate(now)
            return self.status()

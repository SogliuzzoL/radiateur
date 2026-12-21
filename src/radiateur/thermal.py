"""Modèle thermique du premier ordre avec retard pour la supervision RF."""

from __future__ import annotations

import bisect
import math
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta


@dataclass(frozen=True)
class FirstOrderThermalParams:
    gain_c: float
    tau_s: float
    delay_s: float


@dataclass(frozen=True)
class OffModelPrediction:
    """Prédiction de l'évolution de la température après un ordre OFF.

    Le modèle est calibré sur la température courante au moment de l'ordre OFF.
    Les écarts prédits sont relatifs à cette température de départ.
    """

    t0: datetime
    baseline_temp_c: float
    horizon_s: float
    sample_dt_s: float
    expected_delta_c: tuple[float, ...]

    def expected_delta_at(self, elapsed_s: float) -> float:
        if elapsed_s <= 0:
            return self.expected_delta_c[0]
        idx = int(elapsed_s / self.sample_dt_s)
        if idx >= len(self.expected_delta_c):
            return self.expected_delta_c[-1]
        if idx < 0:
            return self.expected_delta_c[0]
        t0 = idx * self.sample_dt_s
        remainder = elapsed_s - t0
        if remainder <= 0 or idx + 1 >= len(self.expected_delta_c):
            return self.expected_delta_c[idx]
        frac = remainder / self.sample_dt_s
        start = self.expected_delta_c[idx]
        end = self.expected_delta_c[idx + 1]
        return start + (end - start) * frac


def _build_input_history(
    samples: Sequence[tuple[datetime, float, bool]],
    t0: datetime,
) -> tuple[list[datetime], list[bool]]:
    filtered = sorted(
        (
            (moment, heater_on)
            for moment, temperature, heater_on in samples
            if temperature is not None and moment <= t0
        ),
        key=lambda item: item[0],
    )
    if not filtered:
        return [], []
    # Fusionne les échantillons consécutifs de même état pour accélérer la recherche.
    times: list[datetime] = []
    states: list[bool] = []
    for moment, state in filtered:
        if times and states[-1] == state:
            continue
        times.append(moment)
        states.append(state)
    return times, states


def predict_off_response(
    samples: Sequence[tuple[datetime, float, bool]],
    *,
    t0: datetime,
    current_temp_c: float,
    params: FirstOrderThermalParams,
    history_window_s: float = 21600.0,
    horizon_s: float = 14400.0,
    dt_s: float = 5.0,
) -> OffModelPrediction | None:
    """Prédit la trajectoire thermique si l'ordre OFF est bien appliqué.

    `samples` contient l'historique logique de chauffe sous forme
    `(timestamp, température mesurée, heater_on)`. Le modèle est un FOPDT
    `K e^{-θs}/(1+τs)` discrétisé à pas fixe. La température de base est
    recalée sur `current_temp_c` pour éliminer un éventuel décalage absolu.
    """
    if params.gain_c <= 0 or params.tau_s <= 0 or params.delay_s < 0 or dt_s <= 0:
        raise ValueError("paramètres de modèle thermique invalides")
    valid = [
        (moment, float(temperature), bool(heater_on))
        for moment, temperature, heater_on in samples
        if temperature is not None and moment <= t0
    ]
    if len(valid) < 4:
        return None
    span_s = (t0 - min(item[0] for item in valid)).total_seconds()
    if span_s < max(600.0, params.tau_s):
        return None

    times, states = _build_input_history(valid, t0)
    if not times:
        return None

    history_s = min(float(history_window_s), span_s)
    steps_history = max(1, int(math.ceil(history_s / dt_s)))
    steps_future = max(1, int(math.ceil(horizon_s / dt_s)))
    decay = math.exp(-dt_s / params.tau_s)
    start_offset_s = -steps_history * dt_s

    def input_at(seconds_from_t0: float) -> float:
        # L'ordre OFF est envoyé à t0 : toute entrée logique ultérieure est nulle.
        if seconds_from_t0 >= 0:
            return 0.0
        moment = t0 + timedelta(seconds=seconds_from_t0)
        if moment < times[0]:
            return 1.0 if states[0] else 0.0
        idx = bisect.bisect_right(times, moment) - 1
        idx = max(0, min(idx, len(states) - 1))
        return 1.0 if states[idx] else 0.0

    # Simulation du filtre du premier ordre sur l'historique récent, avec
    # entrée retardée θ. On conserve la réponse future à partir de t0.
    state = 0.0
    future_x: list[float] = []
    for step in range(steps_history + steps_future + 1):
        offset_s = start_offset_s + step * dt_s
        delayed_time_s = offset_s - params.delay_s
        delayed_input = input_at(delayed_time_s)
        state = delayed_input + (state - delayed_input) * decay
        if step >= steps_history:
            future_x.append(state)

    x0 = future_x[0]
    base_temp = current_temp_c - params.gain_c * x0
    deltas: list[float] = []
    for x_value in future_x:
        expected_abs = base_temp + params.gain_c * x_value
        deltas.append(round(expected_abs - current_temp_c, 4))
    return OffModelPrediction(
        t0=t0,
        baseline_temp_c=current_temp_c,
        horizon_s=steps_future * dt_s,
        sample_dt_s=dt_s,
        expected_delta_c=tuple(deltas),
    )

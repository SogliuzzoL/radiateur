"""Émission des commandes RF 433 MHz via le binaire codesend configuré."""

from __future__ import annotations

import subprocess
import time
from pathlib import Path
from typing import Protocol

from .config import RfConfig


class RfError(RuntimeError):
    pass


class RfTransmitter(Protocol):
    def send_on(self) -> None: ...

    def send_off(self) -> None: ...


class CodesendTransmitter:
    def __init__(self, config: RfConfig) -> None:
        self._config = config
        self._path = Path(config.codesend_path)

    def _send(self, code: int) -> None:
        if not self._path.is_file():
            raise RfError(f"binaire codesend introuvable : {self._path}")
        for attempt in range(self._config.repeats):
            try:
                result = subprocess.run(
                    [str(self._path), str(code)],
                    capture_output=True,
                    text=True,
                    timeout=self._config.command_timeout_s,
                    check=False,
                )
            except subprocess.TimeoutExpired as exc:
                raise RfError("délai dépassé lors de l'envoi RF") from exc
            except OSError as exc:
                raise RfError("impossible d'exécuter codesend") from exc
            if result.returncode != 0:
                raise RfError(f"codesend a échoué avec le code {result.returncode}")
            if attempt + 1 < self._config.repeats and self._config.repeat_delay_s > 0:
                time.sleep(self._config.repeat_delay_s)

    def send_on(self) -> None:
        self._send(self._config.on_code)

    def send_off(self) -> None:
        self._send(self._config.off_code)

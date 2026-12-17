"""Détection de présence du téléphone par adresse MAC sur le réseau local."""

from __future__ import annotations

import re
import subprocess
from datetime import datetime
from typing import Protocol

_MAC_RE = re.compile(r"^[0-9A-F]{2}(:[0-9A-F]{2}){5}$")


class PresenceScanError(RuntimeError):
    pass


class PresenceDetector(Protocol):
    def poll(self, now: datetime) -> None: ...

    def is_present(self) -> bool: ...

    def snapshot(self) -> dict[str, str | bool | None]: ...


class MacScanner(Protocol):
    def scan(self) -> set[str]: ...


def normalize_mac(value: str) -> str:
    normalized = value.strip().upper().replace("-", ":")
    if not _MAC_RE.match(normalized):
        raise ValueError("adresse MAC invalide")
    return normalized


class ArpScanScanner:
    """Scanner ARP local via arp-scan, avec ciblage optionnel sur l'IP du téléphone."""

    def __init__(
        self,
        timeout_s: float = 20.0,
        executable: str = "arp-scan",
        target_ip: str | None = None,
        target_mac: str | None = None,
        target_interface: str | None = None,
        arping_executable: str = "arping",
    ) -> None:
        self._timeout_s = timeout_s
        self._executable = executable
        self._target_ip = target_ip
        self._target_mac = normalize_mac(target_mac) if target_mac else None
        self._target_interface = target_interface
        self._arping_executable = arping_executable

    def _run(self, args: list[str]) -> set[str]:
        try:
            result = subprocess.run(
                [self._executable, *args],
                capture_output=True,
                text=True,
                timeout=self._timeout_s,
                check=False,
            )
        except FileNotFoundError as exc:
            raise PresenceScanError("arp-scan introuvable") from exc
        except subprocess.TimeoutExpired as exc:
            raise PresenceScanError("délai dépassé lors du balayage réseau") from exc
        except OSError as exc:
            raise PresenceScanError("impossible d'exécuter arp-scan") from exc
        if result.returncode != 0:
            raise PresenceScanError(f"arp-scan a échoué avec le code {result.returncode}")
        macs: set[str] = set()
        for line in result.stdout.splitlines():
            for token in line.split():
                candidate = token.upper()
                if _MAC_RE.match(candidate):
                    macs.add(candidate)
                    break
        return macs

    def _arping_target(self) -> set[str]:
        if not (self._target_ip and self._target_mac and self._target_interface):
            return set()
        try:
            result = subprocess.run(
                [
                    self._arping_executable,
                    "-c",
                    "3",
                    "-w",
                    "5",
                    "-I",
                    self._target_interface,
                    self._target_ip,
                ],
                capture_output=True,
                text=True,
                timeout=self._timeout_s,
                check=False,
            )
        except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
            return set()
        macs: set[str] = set()
        for line in result.stdout.splitlines():
            for token in line.split():
                candidate = token.upper().strip(",")
                if _MAC_RE.match(candidate):
                    macs.add(candidate)
        return macs

    def scan(self) -> set[str]:
        if self._target_ip and self._target_mac:
            macs = self._arping_target()
            if self._target_mac in macs:
                return {self._target_mac}
        return self._run(["--localnet", "--plain"])


class WifiMacPresenceDetector:
    def __init__(
        self,
        scanner: MacScanner,
        phone_mac: str,
        absent_grace_s: float = 300.0,
    ) -> None:
        self._scanner = scanner
        self._phone_mac = normalize_mac(phone_mac)
        self._absent_grace_s = float(absent_grace_s)
        # Fail-safe : sans detection du telephone, on se considere absent.
        self._present = False
        self._last_seen: datetime | None = None
        self._last_error: str | None = None

    def poll(self, now: datetime) -> None:
        try:
            macs = self._scanner.scan()
        except Exception as exc:
            self._last_error = str(exc) or exc.__class__.__name__
            return
        self._last_error = None
        if self._phone_mac in {mac.upper() for mac in macs}:
            self._last_seen = now
            self._present = True
            return
        if not self._present:
            return
        if (
            self._last_seen is not None
            and (now - self._last_seen).total_seconds() >= self._absent_grace_s
        ):
            self._present = False

    def is_present(self) -> bool:
        return self._present

    def snapshot(self) -> dict[str, str | bool | None]:
        return {
            "present": self._present,
            "last_seen": None
            if self._last_seen is None
            else self._last_seen.isoformat(timespec="seconds"),
            "last_scan_error": self._last_error,
        }

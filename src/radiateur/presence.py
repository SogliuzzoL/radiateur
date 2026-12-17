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
    """Scanner ARP local via la commande arp-scan."""

    def __init__(self, timeout_s: float = 20.0, executable: str = "arp-scan") -> None:
        self._timeout_s = timeout_s
        self._executable = executable

    def scan(self) -> set[str]:
        try:
            result = subprocess.run(
                [self._executable, "--localnet", "--plain"],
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
        self._present = True
        self._last_seen: datetime | None = None
        self._absent_since: datetime | None = None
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
            self._absent_since = None
            self._present = True
            return
        if not self._present:
            return
        if self._last_seen is not None:
            since = self._last_seen
        else:
            if self._absent_since is None:
                self._absent_since = now
            since = self._absent_since
        if (now - since).total_seconds() >= self._absent_grace_s:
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

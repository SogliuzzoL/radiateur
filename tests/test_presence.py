from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path

import pytest

from radiateur.presence import (
    ArpScanScanner,
    PresenceScanError,
    WifiMacPresenceDetector,
    normalize_mac,
)

PHONE_MAC = "AA:BB:CC:DD:EE:FF"


class FakeScanner:
    def __init__(self, macs: set[str] | None = None) -> None:
        self.macs = {mac.upper() for mac in (macs or set())}
        self.error: Exception | None = None
        self.calls = 0

    def scan(self) -> set[str]:
        self.calls += 1
        if self.error is not None:
            raise self.error
        return set(self.macs)


def test_normalize_mac():
    assert normalize_mac("aa-bb-cc-dd-ee-ff") == PHONE_MAC
    with pytest.raises(ValueError):
        normalize_mac("invalid")


def test_presence_seen_and_absent_after_grace():
    scanner = FakeScanner({PHONE_MAC})
    detector = WifiMacPresenceDetector(scanner, PHONE_MAC, absent_grace_s=300)
    now = datetime(2026, 1, 15, 12, 0, 0)
    assert not detector.is_present()
    detector.poll(now)
    assert detector.is_present()
    assert detector.snapshot()["last_seen"] == "2026-01-15T12:00:00"

    scanner.macs = set()
    detector.poll(now + timedelta(seconds=120))
    assert detector.is_present()
    detector.poll(now + timedelta(seconds=301))
    assert not detector.is_present()

    scanner.macs = {PHONE_MAC}
    detector.poll(now + timedelta(seconds=330))
    assert detector.is_present()


def test_absent_by_default_when_never_seen():
    scanner = FakeScanner(set())
    detector = WifiMacPresenceDetector(scanner, PHONE_MAC, absent_grace_s=300)
    now = datetime(2026, 1, 15, 12, 0, 0)
    assert not detector.is_present()
    detector.poll(now)
    assert not detector.is_present()
    detector.poll(now + timedelta(seconds=300))
    assert not detector.is_present()


def test_scan_error_preserves_state_and_is_reported():
    scanner = FakeScanner({PHONE_MAC})
    detector = WifiMacPresenceDetector(scanner, PHONE_MAC, absent_grace_s=300)
    now = datetime(2026, 1, 15, 12, 0, 0)
    detector.poll(now)
    assert detector.is_present()
    scanner.macs.clear()
    scanner.error = RuntimeError("arp-scan introuvable")
    detector.poll(now + timedelta(seconds=1000))
    assert detector.is_present()
    assert detector.snapshot()["last_scan_error"] == "arp-scan introuvable"
    scanner.error = None
    detector.poll(now + timedelta(seconds=1001))
    assert not detector.is_present()
    assert detector.snapshot()["last_scan_error"] is None


def test_arp_scan_scanner_parses_output(tmp_path: Path):
    script = tmp_path / "arp-scan"
    script.write_text(
        "#!/bin/sh\n"
        'echo "10.0.0.2\taa:bb:cc:dd:ee:ff\t(Unknown)"\n'
        'echo "10.0.0.3\t11:22:33:44:55:66\tExample vendor"\n'
        'echo "Interface: eth0"\n',
        encoding="utf-8",
    )
    script.chmod(0o755)
    scanner = ArpScanScanner(executable=str(script))
    assert scanner.scan() == {"AA:BB:CC:DD:EE:FF", "11:22:33:44:55:66"}


def test_arp_scan_uses_arping_target_and_falls_back(tmp_path: Path):
    log = tmp_path / "args.log"
    arping = tmp_path / "arping"
    arping.write_text(
        "#!/bin/sh\n"
        f'echo "arping $@" >> "{log}"\n'
        'echo "60 bytes from aa:bb:cc:dd:ee:ff (10.0.0.2): index=0 time=12.0 msec"\n',
        encoding="utf-8",
    )
    arping.chmod(0o755)
    arpscan = tmp_path / "arp-scan"
    arpscan.write_text(
        "#!/bin/sh\n"
        f'echo "arp-scan $@" >> "{log}"\n'
        'case "$*" in\n'
        '  *"--localnet"*) echo "10.0.0.9 11:22:33:44:55:66";;\n'
        '  *) echo nothing;;\n'
        "esac\n",
        encoding="utf-8",
    )
    arpscan.chmod(0o755)
    scanner = ArpScanScanner(
        executable=str(arpscan),
        arping_executable=str(arping),
        target_ip="10.0.0.2",
        target_mac=PHONE_MAC,
        target_interface="wlan0",
    )
    assert scanner.scan() == {PHONE_MAC}
    calls = log.read_text(encoding="utf-8").splitlines()
    assert calls == ["arping -c 3 -w 5 -I wlan0 10.0.0.2"]

    arping.write_text(
        "#!/bin/sh\n"
        f'echo "arping $@" >> "{log}"\n'
        "echo no reply\n",
        encoding="utf-8",
    )
    assert scanner.scan() == {"11:22:33:44:55:66"}
    calls = log.read_text(encoding="utf-8").splitlines()
    assert calls[-2] == "arping -c 3 -w 5 -I wlan0 10.0.0.2"
    assert calls[-1] == "arp-scan --localnet --plain"


def test_arp_scan_failure_raises(tmp_path: Path):
    script = tmp_path / "arp-scan"
    script.write_text("#!/bin/sh\nexit 2\n", encoding="utf-8")
    script.chmod(0o755)
    with pytest.raises(PresenceScanError, match="code 2"):
        ArpScanScanner(executable=str(script)).scan()
    with pytest.raises(PresenceScanError, match="introuvable"):
        ArpScanScanner(executable=str(tmp_path / "missing")).scan()

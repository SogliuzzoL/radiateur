from __future__ import annotations

from pathlib import Path

import pytest

from radiateur.config import RfConfig
from radiateur.rf import CodesendTransmitter, RfError


def make_script(tmp_path: Path, body: str) -> Path:
    script = tmp_path / "fake-codesend"
    script.write_text("#!/bin/sh\n" + body, encoding="utf-8")
    script.chmod(0o755)
    return script


def test_send_repeats_on_and_off(tmp_path: Path):
    log = tmp_path / "calls.log"
    script = make_script(tmp_path, f'echo "$1" >> "{log}"\n')
    config = RfConfig(
        codesend_path=str(script),
        on_code=111111,
        off_code=222222,
        repeats=3,
        repeat_delay_s=0,
    )
    transmitter = CodesendTransmitter(config)
    transmitter.send_on()
    transmitter.send_off()
    lines = log.read_text(encoding="utf-8").splitlines()
    assert lines == ["111111", "111111", "111111", "222222", "222222", "222222"]


def test_missing_binary_raises_rf_error(tmp_path: Path):
    config = RfConfig(
        codesend_path=str(tmp_path / "missing"),
        on_code=111111,
        off_code=222222,
    )
    with pytest.raises(RfError):
        CodesendTransmitter(config).send_on()


def test_non_zero_exit_raises_rf_error(tmp_path: Path):
    script = make_script(tmp_path, "exit 3\n")
    config = RfConfig(codesend_path=str(script), on_code=1, off_code=2, repeats=1)
    transmitter = CodesendTransmitter(config)
    with pytest.raises(RfError, match="code 3"):
        transmitter.send_on()

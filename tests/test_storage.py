from __future__ import annotations

from datetime import datetime, timedelta

from radiateur.storage import Storage


def test_kv_roundtrip(storage: Storage):
    assert storage.get_kv("missing") is None
    storage.set_kv("key", "value")
    storage.set_kv("key", "updated")
    assert storage.get_kv("key") == "updated"


def test_measurements_and_events(storage: Storage):
    start = datetime(2026, 1, 15, 12, 0, 0)
    storage.record_measurement(start, 20.0, 50.0, "present", 21.0, True, True)
    storage.record_measurement(start + timedelta(minutes=5), 21.0, 49.0, "sleep", 18.0, False, True)
    storage.record_event(start, "heater_on", "Radiateur allumé", {"mode": "present"})

    rows = storage.measurements_since(start)
    assert len(rows) == 2
    assert rows[0]["temperature"] == 20.0
    assert rows[0]["heater_on"] is True
    assert rows[1]["mode"] == "sleep"
    assert storage.measurements_since(start + timedelta(minutes=4))[0]["temperature"] == 21.0

    events = storage.recent_events(10)
    assert len(events) == 1
    assert events[0]["type"] == "heater_on"
    assert events[0]["data"] == {"mode": "present"}


def test_prune_before(storage: Storage):
    start = datetime(2026, 1, 1, 12, 0, 0)
    storage.record_measurement(start, 20.0, 50.0, "present", 21.0, False, True)
    storage.record_measurement(start + timedelta(days=10), 20.0, 50.0, "present", 21.0, False, True)
    deleted = storage.prune_before(start + timedelta(days=5))
    assert deleted == 1
    rows = storage.measurements_since(start)
    assert len(rows) == 1
    assert rows[0]["ts"].startswith("2026-01-11")

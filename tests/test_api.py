from __future__ import annotations

from datetime import timedelta

from fastapi.testclient import TestClient

from radiateur.app import create_app
from radiateur.models import SensorReading


def build_client(make_engine, clock):
    engine, sensor, rf, presence = make_engine(reading=SensorReading(20.0, 50.0))
    engine.tick(clock.now)
    clock.advance(1)
    engine.tick(clock.now)
    app = create_app(engine=engine, start_engine=False)
    return TestClient(app), engine, sensor, rf, presence


def test_index_static_status_and_health(make_engine, clock):
    client, engine, sensor, rf, presence = build_client(make_engine, clock)
    response = client.get("/")
    assert response.status_code == 200
    assert "Radiateur" in response.text
    assert "no-store" in response.headers["cache-control"]
    assert 'data-hours="0.5">30 min<' in response.text
    assert 'data-hours="1">1 h<' in response.text
    assert 'data-hours="3">3 h<' in response.text
    assert 'data-hours="6">6 h<' in response.text
    assert 'id="state-card"' in response.text
    assert 'id="pid-settings"' in response.text
    assert 'id="model-supervision"' in response.text
    assert client.get("/static/app.js").status_code == 200
    assert "no-store" in client.get("/static/app.js").headers["cache-control"]
    assert client.get("/static/style.css").status_code == 200
    assert "no-store" in client.get("/static/style.css").headers["cache-control"]

    status = client.get("/api/status").json()
    assert status["temperature"] == 20.0
    assert status["mode"] == "present"
    assert status["heater_on"] is True
    assert status["settings"]["present_setpoint_c"] == 21.0
    assert status["presence"]["present"] is True
    assert status["rf_supervision"]["command"] == "on"
    assert status["rf_supervision"]["confirmed"] is False

    health = client.get("/healthz").json()
    assert health["status"] == "ok"
    assert health["sensor_ok"] is True


def test_setpoints_patch(make_engine, clock):
    client, _, _, _, _ = build_client(make_engine, clock)
    response = client.patch(
        "/api/setpoints",
        json={"present": 22.0, "away": 16.0, "sleep": 17.5},
    )
    assert response.status_code == 200
    settings = response.json()["settings"]
    assert settings["present_setpoint_c"] == 22.0
    assert settings["absent_setpoint_c"] == 16.0
    assert settings["sleep_setpoint_c"] == 17.5

    assert client.patch("/api/setpoints", json={"present": 4}).status_code == 422
    assert client.patch("/api/setpoints", json={"present": 31}).status_code == 422
    assert client.patch("/api/setpoints", json={}).status_code == 200


def test_presence_override(make_engine, clock):
    client, _, _, _, _ = build_client(make_engine, clock)
    away = client.post("/api/presence/override", json={"override": "absent"})
    assert away.status_code == 200
    assert away.json()["mode"] == "away"
    assert away.json()["target_setpoint"] == 15.0

    present = client.post("/api/presence/override", json={"override": "present"})
    assert present.status_code == 200
    assert present.json()["mode"] == "present"

    assert client.post("/api/presence/override", json={"override": "bogus"}).status_code == 422


def test_sleep_override(make_engine, clock):
    client, _, _, _, _ = build_client(make_engine, clock)
    sleep = client.post("/api/sleep/override", json={"override": "sleep"})
    assert sleep.status_code == 200
    assert sleep.json()["mode"] == "sleep"
    assert sleep.json()["target_setpoint"] == 18.0

    awake = client.post("/api/sleep/override", json={"override": "awake"})
    assert awake.json()["mode"] == "present"

    auto = client.post("/api/sleep/override", json={"override": "auto"})
    assert auto.json()["mode"] == "present"
    assert client.post("/api/sleep/override", json={"override": "nope"}).status_code == 422


def test_vacation_activation_deactivation_and_validation(make_engine, clock):
    client, engine, _, rf, _ = build_client(make_engine, clock)
    end = (clock.now + timedelta(hours=2)).isoformat(timespec="seconds")
    response = client.post("/api/vacation", json={"active": True, "end": end})
    assert response.status_code == 200
    payload = response.json()
    assert payload["mode"] == "vacation"
    assert payload["target_setpoint"] is None
    assert payload["heater_on"] is False
    assert rf.commands[-1] == "off"

    past = (clock.now - timedelta(hours=1)).isoformat(timespec="seconds")
    assert client.post("/api/vacation", json={"active": True, "end": past}).status_code == 400

    stop = client.post("/api/vacation", json={"active": False})
    assert stop.status_code == 200
    assert stop.json()["settings"]["vacation_active"] is False
    assert stop.json()["mode"] == "vacation" or stop.json()["mode"] == "present"


def test_history_and_events_endpoints(make_engine, clock):
    client, engine, _, _, _ = build_client(make_engine, clock)
    engine.record_measurement(clock.now)
    history = client.get("/api/history?hours=24")
    assert history.status_code == 200
    assert history.json()["hours"] == 24.0
    measurements = history.json()["measurements"]
    assert len(measurements) == 1
    assert measurements[0]["temperature"] == 20.0
    assert measurements[0]["humidity"] == 50.0
    half_hour = client.get("/api/history?hours=0.5")
    assert half_hour.status_code == 200
    assert half_hour.json()["hours"] == 0.5
    assert len(half_hour.json()["measurements"]) == 1
    one_hour = client.get("/api/history?hours=1")
    assert one_hour.status_code == 200
    assert one_hour.json()["hours"] == 1.0
    assert client.get("/api/history?hours=3").status_code == 200
    assert client.get("/api/history?hours=6").status_code == 200
    assert client.get("/api/history?hours=0.4").status_code == 422
    assert client.get("/api/history?hours=0").status_code == 422
    assert client.get("/api/history?hours=99999").status_code == 422

    events = client.get("/api/events?limit=10")
    assert events.status_code == 200
    types = [event["type"] for event in events.json()["events"]]
    assert "startup_off" in types
    assert "heater_on" in types
    assert client.get("/api/events?limit=0").status_code == 422


def test_history_30min_filters_older_measurements(make_engine, clock):
    client, engine, _, _, _ = build_client(make_engine, clock)
    engine.record_measurement(clock.now)
    clock.advance(40 * 60)
    engine.record_measurement(clock.now)
    half_hour = client.get("/api/history?hours=0.5").json()["measurements"]
    assert len(half_hour) == 1
    assert half_hour[0]["ts"] == clock.now.isoformat(timespec="seconds")
    one_hour = client.get("/api/history?hours=1").json()["measurements"]
    assert len(one_hour) == 2


def test_control_endpoint_switches_to_pid(make_engine, clock):
    client, engine, _, _, _ = build_client(make_engine, clock)
    assert client.get("/api/status").json()["controller"]["mode"] == "hysteresis"
    response = client.post(
        "/api/control",
        json={
            "controller": "pid",
            "pwm_mode": "sliding",
            "period_s": 3600,
            "sliding_band_s": 25,
            "kp": 0.4,
            "ki": 0.02,
            "kd": 0.01,
        },
    )
    assert response.status_code == 200
    controller = response.json()["controller"]
    assert controller["mode"] == "pid"
    assert controller["pwm_mode"] == "sliding"
    assert controller["pid"]["kp"] == 0.4
    assert controller["pid"]["ki"] == 0.02
    assert controller["pid"]["kd"] == 0.01
    assert controller["pid"]["period_s"] == 3600.0
    assert controller["pid"]["sliding_band_s"] == 25.0
    assert client.post("/api/control", json={"controller": "bogus"}).status_code == 422
    assert client.post("/api/control", json={"period_s": 100}).status_code == 422
    assert client.post("/api/control", json={"sliding_band_s": 4}).status_code == 422
    assert client.post("/api/control", json={"sliding_band_s": 121}).status_code == 422


def test_safety_reset_endpoint(make_engine, clock, config):
    client, engine, _, rf, _ = build_client(make_engine, clock)
    clock.advance(config.thermostat.max_heating_duration_s + 1)
    engine.tick(clock.now)
    assert client.get("/api/status").json()["safety"]["max_duration_lock"] is True
    response = client.post("/api/safety/reset")
    assert response.status_code == 200
    assert response.json()["safety"]["max_duration_lock"] is False


def test_create_app_from_config_without_hardware_access(config):
    app = create_app(config=config, start_engine=False)
    with TestClient(app) as client:
        response = client.get("/healthz")
        assert response.status_code == 200
        assert response.json()["sensor_ok"] is False

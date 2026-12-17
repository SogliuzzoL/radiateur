"""Persistance locale SQLite : mesures, événements et état d'exécution."""

from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime
from pathlib import Path
from typing import Any


def isoformat_seconds(moment: datetime) -> str:
    return moment.isoformat(timespec="seconds")


class Storage:
    def __init__(self, database_path: str | Path) -> None:
        self._path = Path(database_path)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._connection = sqlite3.connect(self._path, check_same_thread=False)
        self._connection.row_factory = sqlite3.Row
        with self._lock:
            self._connection.execute("PRAGMA journal_mode=WAL")
            self._connection.execute("PRAGMA synchronous=NORMAL")
            self._create_schema()

    def _create_schema(self) -> None:
        self._connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS kv (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS measurements (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ts TEXT NOT NULL,
                temperature REAL,
                humidity REAL,
                mode TEXT,
                setpoint REAL,
                heater_on INTEGER NOT NULL,
                sensor_ok INTEGER NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_measurements_ts ON measurements(ts);
            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ts TEXT NOT NULL,
                event_type TEXT NOT NULL,
                message TEXT NOT NULL,
                data TEXT
            );
            CREATE INDEX IF NOT EXISTS idx_events_ts ON events(ts);
            """
        )
        self._connection.commit()

    def get_kv(self, key: str) -> str | None:
        with self._lock:
            row = self._connection.execute("SELECT value FROM kv WHERE key = ?", (key,)).fetchone()
        return None if row is None else str(row["value"])

    def set_kv(self, key: str, value: str) -> None:
        with self._lock:
            self._connection.execute(
                "INSERT INTO kv(key, value) VALUES(?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (key, value),
            )
            self._connection.commit()

    def record_measurement(
        self,
        moment: datetime,
        temperature: float | None,
        humidity: float | None,
        mode: str | None,
        setpoint: float | None,
        heater_on: bool,
        sensor_ok: bool,
    ) -> None:
        with self._lock:
            self._connection.execute(
                "INSERT INTO measurements"
                "(ts, temperature, humidity, mode, setpoint, heater_on, sensor_ok) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    isoformat_seconds(moment),
                    temperature,
                    humidity,
                    mode,
                    setpoint,
                    int(heater_on),
                    int(sensor_ok),
                ),
            )
            self._connection.commit()

    def record_event(
        self,
        moment: datetime,
        event_type: str,
        message: str,
        data: dict[str, Any] | None = None,
    ) -> None:
        payload = None if data is None else json.dumps(data, ensure_ascii=False, sort_keys=True)
        with self._lock:
            self._connection.execute(
                "INSERT INTO events(ts, event_type, message, data) VALUES (?, ?, ?, ?)",
                (isoformat_seconds(moment), event_type, message, payload),
            )
            self._connection.commit()

    def measurements_since(self, since: datetime) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._connection.execute(
                "SELECT ts, temperature, humidity, mode, setpoint, heater_on, sensor_ok "
                "FROM measurements WHERE ts >= ? ORDER BY ts ASC",
                (isoformat_seconds(since),),
            ).fetchall()
        return [
            {
                "ts": row["ts"],
                "temperature": row["temperature"],
                "humidity": row["humidity"],
                "mode": row["mode"],
                "setpoint": row["setpoint"],
                "heater_on": bool(row["heater_on"]),
                "sensor_ok": bool(row["sensor_ok"]),
            }
            for row in rows
        ]

    def recent_events(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._connection.execute(
                "SELECT id, ts, event_type, message, data FROM events ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        result: list[dict[str, Any]] = []
        for row in rows:
            data = None
            if row["data"]:
                try:
                    data = json.loads(row["data"])
                except json.JSONDecodeError:
                    data = None
            result.append(
                {
                    "id": row["id"],
                    "ts": row["ts"],
                    "type": row["event_type"],
                    "message": row["message"],
                    "data": data,
                }
            )
        return result

    def prune_before(self, cutoff: datetime) -> int:
        with self._lock:
            cursor = self._connection.execute(
                "DELETE FROM measurements WHERE ts < ?",
                (isoformat_seconds(cutoff),),
            )
            self._connection.commit()
            return int(cursor.rowcount)

    def close(self) -> None:
        with self._lock:
            self._connection.close()

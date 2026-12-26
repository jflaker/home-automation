#!/usr/bin/env python3
"""SQLite helper for the garage door monitor and local dashboard."""

from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Iterator

ROOT = Path(__file__).resolve().parent
DEFAULT_DB_PATH = str(ROOT / "data" / "garage.db")
SENSOR = "garage"

SETTING_DEFAULTS = {
    "garage_autoclose_enabled": "1",
    "garage_autoclose_start_hour": "21",
    "garage_autoclose_end_hour": "5",
    "garage_autoclose_grace_sec": "300",
}

SETTING_ENV_KEYS = {
    "garage_autoclose_enabled": "GARAGE_AUTOCLOSE_ENABLED",
    "garage_autoclose_start_hour": "AUTOCLOSE_START_HOUR",
    "garage_autoclose_end_hour": "AUTOCLOSE_END_HOUR",
    "garage_autoclose_grace_sec": "AUTOCLOSE_GRACE_SECONDS",
}


def load_local_config() -> None:
    for name in ("config.env", ".env"):
        path = ROOT / name
        if not path.exists():
            continue
        for raw in path.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip())


def now_ts() -> str:
    return datetime.now().isoformat(timespec="seconds")


def resolve_db_path(db_path: str | None = None) -> str:
    load_local_config()
    raw = db_path or os.getenv("DB_PATH") or DEFAULT_DB_PATH
    path = Path(raw)
    if not path.is_absolute():
        path = (ROOT / path).resolve()
    return str(path)


def seeded_defaults() -> dict[str, str]:
    load_local_config()
    defaults = dict(SETTING_DEFAULTS)
    for key, env_name in SETTING_ENV_KEYS.items():
        raw = os.getenv(env_name)
        if raw is not None and str(raw).strip() != "":
            defaults[key] = str(raw).strip()
    return defaults


def connect(db_path: str | None = None) -> sqlite3.Connection:
    path = resolve_db_path(db_path)
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=5.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=5000")
    return conn


@contextmanager
def session(db_path: str | None = None) -> Iterator[sqlite3.Connection]:
    conn = connect(db_path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: str | None = None) -> str:
    path = resolve_db_path(db_path)
    with session(path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ts TEXT NOT NULL,
                sensor TEXT NOT NULL,
                value TEXT NOT NULL,
                note TEXT
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS device_state (
                sensor TEXT PRIMARY KEY,
                value TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                note TEXT
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        ts = now_ts()
        for key, value in seeded_defaults().items():
            conn.execute(
                """
                INSERT OR IGNORE INTO settings (key, value, updated_at)
                VALUES (?, ?, ?)
                """,
                (key, value, ts),
            )
    return path


def journal_mode(db_path: str | None = None) -> str:
    with session(db_path) as conn:
        row = conn.execute("PRAGMA journal_mode").fetchone()
        return str(row[0]).lower()


def log_event(
    sensor: str,
    value: str,
    note: str = "",
    db_path: str | None = None,
    ts: str | None = None,
) -> dict[str, Any]:
    stamp = ts or now_ts()
    with session(db_path) as conn:
        cur = conn.execute(
            "INSERT INTO events (ts, sensor, value, note) VALUES (?, ?, ?, ?)",
            (stamp, sensor, value, note or None),
        )
        event_id = cur.lastrowid
    return {"id": event_id, "ts": stamp, "sensor": sensor, "value": value, "note": note or None}


def upsert_device_state(
    sensor: str,
    value: str,
    note: str = "",
    db_path: str | None = None,
    updated_at: str | None = None,
) -> dict[str, Any]:
    stamp = updated_at or now_ts()
    with session(db_path) as conn:
        conn.execute(
            """
            INSERT INTO device_state (sensor, value, updated_at, note)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(sensor) DO UPDATE SET
                value = excluded.value,
                updated_at = excluded.updated_at,
                note = excluded.note
            """,
            (sensor, value, stamp, note or None),
        )
    return {"sensor": sensor, "value": value, "updated_at": stamp, "note": note or None}


def get_device_state(sensor: str, db_path: str | None = None) -> dict[str, Any] | None:
    with session(db_path) as conn:
        row = conn.execute(
            "SELECT sensor, value, updated_at, note FROM device_state WHERE sensor = ?",
            (sensor,),
        ).fetchone()
    return dict(row) if row else None


def get_setting(key: str, default: str | None = None, db_path: str | None = None) -> str | None:
    with session(db_path) as conn:
        row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    if row is None:
        return default
    return str(row["value"])


def get_settings(db_path: str | None = None) -> dict[str, str]:
    with session(db_path) as conn:
        rows = conn.execute("SELECT key, value FROM settings").fetchall()
    values = {row["key"]: str(row["value"]) for row in rows}
    for key, default in SETTING_DEFAULTS.items():
        values.setdefault(key, default)
    return values


def set_settings(updates: dict[str, str], db_path: str | None = None) -> dict[str, str]:
    stamp = now_ts()
    with session(db_path) as conn:
        for key, value in updates.items():
            conn.execute(
                """
                INSERT INTO settings (key, value, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET
                    value = excluded.value,
                    updated_at = excluded.updated_at
                """,
                (key, str(value), stamp),
            )
    return get_settings(db_path)


def get_events(
    sensor: str | None = None,
    limit: int = 50,
    db_path: str | None = None,
) -> list[dict[str, Any]]:
    limit = max(1, min(int(limit), 500))
    query = "SELECT id, ts, sensor, value, note FROM events"
    params: list[Any] = []
    if sensor and sensor != "all":
        query += " WHERE sensor = ?"
        params.append(sensor)
    query += " ORDER BY id DESC LIMIT ?"
    params.append(limit)
    with session(db_path) as conn:
        rows = conn.execute(query, params).fetchall()
    return [dict(row) for row in rows]


def setting_enabled(key: str, db_path: str | None = None) -> bool:
    value = get_setting(key, SETTING_DEFAULTS.get(key, "0"), db_path)
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


def setting_int(key: str, db_path: str | None = None) -> int:
    default = SETTING_DEFAULTS.get(key, "0")
    raw = get_setting(key, default, db_path) or default
    try:
        return int(raw)
    except (TypeError, ValueError):
        return int(default)

#!/usr/bin/env python3
"""SQLite access for the unified automations/web webpage. Opens each automation DB by path."""

from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Iterator

ROOT = Path(__file__).resolve().parent
DEFAULT_MAILBOX_DB = "../mailbox/data/mailbox.db"
DEFAULT_GARAGE_DB = "../garage-door/data/garage.db"

MAILBOX_SETTING_DEFAULTS = {
    "mailbox_email_enabled": "1",
}
GARAGE_SETTING_DEFAULTS = {
    "garage_autoclose_enabled": "1",
    "garage_autoclose_start_hour": "21",
    "garage_autoclose_end_hour": "5",
    "garage_autoclose_grace_sec": "300",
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


def resolve_path(raw: str) -> str:
    path = Path(raw)
    if not path.is_absolute():
        path = (ROOT / path).resolve()
    return str(path)


def mailbox_db_path(db_path: str | None = None) -> str:
    load_local_config()
    return resolve_path(db_path or os.getenv("MAILBOX_DB_PATH") or DEFAULT_MAILBOX_DB)


def garage_db_path(db_path: str | None = None) -> str:
    load_local_config()
    return resolve_path(db_path or os.getenv("GARAGE_DB_PATH") or DEFAULT_GARAGE_DB)


def connect(db_path: str) -> sqlite3.Connection:
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path, timeout=5.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=5000")
    return conn


@contextmanager
def session(db_path: str) -> Iterator[sqlite3.Connection]:
    conn = connect(db_path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: str, defaults: dict[str, str]) -> str:
    with session(db_path) as conn:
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
        for key, value in defaults.items():
            conn.execute(
                """
                INSERT OR IGNORE INTO settings (key, value, updated_at)
                VALUES (?, ?, ?)
                """,
                (key, value, ts),
            )
    return db_path


def db_ready(db_path: str) -> bool:
    return Path(db_path).exists()


def log_event(db_path: str, sensor: str, value: str, note: str = "") -> dict[str, Any]:
    stamp = now_ts()
    with session(db_path) as conn:
        cur = conn.execute(
            "INSERT INTO events (ts, sensor, value, note) VALUES (?, ?, ?, ?)",
            (stamp, sensor, value, note or None),
        )
        event_id = cur.lastrowid
    return {"id": event_id, "ts": stamp, "sensor": sensor, "value": value, "note": note or None}


def get_device_state(db_path: str, sensor: str) -> dict[str, Any] | None:
    if not db_ready(db_path):
        return None
    with session(db_path) as conn:
        try:
            row = conn.execute(
                "SELECT sensor, value, updated_at, note FROM device_state WHERE sensor = ?",
                (sensor,),
            ).fetchone()
        except sqlite3.OperationalError:
            return None
    return dict(row) if row else None


def get_settings(db_path: str, defaults: dict[str, str]) -> dict[str, str]:
    values = dict(defaults)
    if not db_ready(db_path):
        return values
    with session(db_path) as conn:
        try:
            rows = conn.execute("SELECT key, value FROM settings").fetchall()
        except sqlite3.OperationalError:
            return values
    for row in rows:
        values[row["key"]] = str(row["value"])
    return values


def set_settings(db_path: str, updates: dict[str, str], defaults: dict[str, str]) -> dict[str, str]:
    init_db(db_path, defaults)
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
    return get_settings(db_path, defaults)


def get_events(db_path: str, sensor: str | None = None, limit: int = 50) -> list[dict[str, Any]]:
    if not db_ready(db_path):
        return []
    limit = max(1, min(int(limit), 500))
    query = "SELECT id, ts, sensor, value, note FROM events"
    params: list[Any] = []
    if sensor and sensor != "all":
        query += " WHERE sensor = ?"
        params.append(sensor)
    query += " ORDER BY id DESC LIMIT ?"
    params.append(limit)
    with session(db_path) as conn:
        try:
            rows = conn.execute(query, params).fetchall()
        except sqlite3.OperationalError:
            return []
    return [dict(row) for row in rows]

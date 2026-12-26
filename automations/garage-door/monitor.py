#!/usr/bin/env python3
"""
Garage door MQTT monitor
- Subscribes to home/garage/state -> "open" | "closed"
- Logs transitions to local SQLite and upserts device_state
- Opening the garage door is out of scope
- If/when close control is implemented: after the configured auto-close window,
  if the door stays open for the grace period, publishes close-only CLOSE to
  home/garage/cmd and verifies closure (max 1 retry; never loops endlessly if obstructed)
- Reads auto-close settings from SQLite so dashboard changes apply without restart
"""

from __future__ import annotations

import os
import smtplib
import threading
import time
from datetime import datetime
from email.message import EmailMessage

import paho.mqtt.client as mqtt

import db

db.load_local_config()

MQTT_HOST = os.getenv("MQTT_HOST", "127.0.0.1")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))
DB_PATH = db.resolve_db_path()

AUTOCLOSE_VERIFY_SECONDS = int(os.getenv("AUTOCLOSE_VERIFY_SECONDS", "30"))
AUTOCLOSE_MAX_RETRIES = int(os.getenv("AUTOCLOSE_MAX_RETRIES", "1"))

SMTP_HOST = os.getenv("SMTP_HOST", "").strip()
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "").strip()
SMTP_PASS = os.getenv("SMTP_PASS", "").strip()
ALERT_TO = os.getenv("ALERT_TO", "").strip()
ALERT_FROM = os.getenv("ALERT_FROM", SMTP_USER or "user@example.com").strip()

state_lock = threading.Lock()
last_state = None
garage_open_since = None
autoclose_attempts = 0
last_autoclose_ts = 0.0
autoclose_aborted = False


def log_event(sensor: str, value: str, note: str = "") -> None:
    event = db.log_event(sensor, value, note, db_path=DB_PATH)
    print(f"[{event['ts']}] {sensor}={value} {note}".strip(), flush=True)


def send_email(subject: str, body: str) -> None:
    if not (SMTP_HOST and ALERT_TO):
        return
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = ALERT_FROM
    msg["To"] = ALERT_TO
    msg.set_content(body)
    try:
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=15) as smtp:
            smtp.starttls()
            if SMTP_USER:
                smtp.login(SMTP_USER, SMTP_PASS)
            smtp.send_message(msg)
    except Exception as exc:
        print(f"[EMAIL ERROR] {exc}", flush=True)


def in_autoclose_window(now: datetime, start_hour: int, end_hour: int) -> bool:
    hour = now.hour
    if start_hour > end_hour:
        return hour >= start_hour or hour < end_hour
    return start_hour <= hour < end_hour


def on_connect(client, userdata, flags, reason_code, properties=None):
    client.subscribe("home/garage/state")
    log_event("garage", "connected", f"rc={reason_code}")


def on_message(client, userdata, msg):
    global last_state, garage_open_since, autoclose_attempts, autoclose_aborted
    val = msg.payload.decode("utf-8", errors="ignore").strip().lower()
    if msg.topic != "home/garage/state" or val not in ("open", "closed"):
        return

    with state_lock:
        db.upsert_device_state("garage", val, db_path=DB_PATH)
        if last_state != val:
            last_state = val
            log_event("garage", val)
            if val == "open":
                garage_open_since = time.monotonic()
                autoclose_attempts = 0
                autoclose_aborted = False
            else:
                garage_open_since = None
                autoclose_attempts = 0
                autoclose_aborted = False


def watchdog_loop(client: mqtt.Client) -> None:
    global autoclose_attempts, last_autoclose_ts, autoclose_aborted
    while True:
        time.sleep(5)
        now = datetime.now()
        enabled = db.setting_enabled("garage_autoclose_enabled", DB_PATH)
        start_hour = db.setting_int("garage_autoclose_start_hour", DB_PATH)
        end_hour = db.setting_int("garage_autoclose_end_hour", DB_PATH)
        grace_seconds = db.setting_int("garage_autoclose_grace_sec", DB_PATH)
        with state_lock:
            if last_state != "open" or garage_open_since is None:
                continue
            if not enabled or not in_autoclose_window(now, start_hour, end_hour) or autoclose_aborted:
                continue

            elapsed_open = time.monotonic() - garage_open_since
            if elapsed_open < grace_seconds:
                continue

            if autoclose_attempts == 0:
                autoclose_attempts = 1
                last_autoclose_ts = time.monotonic()
                client.publish("home/garage/cmd", "CLOSE")
                log_event("garage", "autoclose_sent", "attempt=1")
                send_email(
                    "Garage door auto-closing",
                    f"Garage door was still open after {start_hour}:00; sent close pulse at {now.strftime('%I:%M %p')}.",
                )
            elif (time.monotonic() - last_autoclose_ts) >= AUTOCLOSE_VERIFY_SECONDS:
                if autoclose_attempts <= AUTOCLOSE_MAX_RETRIES:
                    autoclose_attempts += 1
                    last_autoclose_ts = time.monotonic()
                    client.publish("home/garage/cmd", "CLOSE")
                    log_event("garage", "autoclose_retry", f"attempt={autoclose_attempts}")
                else:
                    autoclose_aborted = True
                    client.publish("home/garage/led", "FAULT_BLINK")
                    log_event("garage", "autoclose_aborted", "door_still_open_check_obstruction")
                    send_email(
                        "ACTION NEEDED: Garage door did not close",
                        f"Garage door remained open after auto-close attempts at {now.strftime('%I:%M %p')}. Check for an obstruction.",
                    )


def main() -> None:
    db.init_db(DB_PATH)
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    client.on_connect = on_connect
    client.on_message = on_message
    client.connect(MQTT_HOST, MQTT_PORT, keepalive=60)
    thread = threading.Thread(target=watchdog_loop, args=(client,), daemon=True)
    thread.start()
    client.loop_forever()


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""
Mailbox MQTT monitor
- Subscribes to home/mailbox/state -> "present" | "empty"
- Logs transitions to local SQLite and upserts device_state
- Sends optional SMTP email when mail arrives, if mailbox_email_enabled is on
- Reads mailbox_email_enabled from SQLite so dashboard changes apply without restart
"""

from __future__ import annotations

import os
import smtplib
from datetime import datetime
from email.message import EmailMessage

import paho.mqtt.client as mqtt

import db

db.load_local_config()

MQTT_HOST = os.getenv("MQTT_HOST", "127.0.0.1")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))
DB_PATH = db.resolve_db_path()

SMTP_HOST = os.getenv("SMTP_HOST", "").strip()
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "").strip()
SMTP_PASS = os.getenv("SMTP_PASS", "").strip()
ALERT_TO = os.getenv("ALERT_TO", "").strip()
ALERT_FROM = os.getenv("ALERT_FROM", SMTP_USER or "user@example.com").strip()

last_state = None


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


def on_connect(client, userdata, flags, reason_code, properties=None):
    client.subscribe("home/mailbox/state")
    log_event("mailbox", "connected", f"rc={reason_code}")


def on_message(client, userdata, msg):
    global last_state
    val = msg.payload.decode("utf-8", errors="ignore").strip().lower()
    if msg.topic != "home/mailbox/state" or val not in ("present", "empty"):
        return
    db.upsert_device_state("mailbox", val, db_path=DB_PATH)
    if last_state != val:
        last_state = val
        log_event("mailbox", val)
        if val == "present" and db.setting_enabled("mailbox_email_enabled", DB_PATH):
            send_email(
                "US Mail arrived",
                f"Mail detected in mailbox at {datetime.now().strftime('%I:%M %p')}.",
            )


def main() -> None:
    db.init_db(DB_PATH)
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    client.on_connect = on_connect
    client.on_message = on_message
    client.connect(MQTT_HOST, MQTT_PORT, keepalive=60)
    client.loop_forever()


if __name__ == "__main__":
    main()

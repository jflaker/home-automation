#!/usr/bin/env python3
"""Unified local webpage for mailbox and garage door automations."""

from __future__ import annotations

import os
from typing import Callable

from flask import Flask, jsonify, request
import paho.mqtt.client as mqtt

import db

db.load_local_config()

MQTT_HOST = os.getenv("MQTT_HOST", "127.0.0.1")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))
WEB_HOST = os.getenv("WEB_HOST", "0.0.0.0")
WEB_PORT = int(os.getenv("WEB_PORT", "8080"))

MqttPublish = Callable[[str, str], None]

PAGE_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Home Sensors</title>
  <style>
    :root {
      --bg: #f4f1ea;
      --card: #fffdf8;
      --ink: #1f2933;
      --muted: #5f6b76;
      --line: #d9d2c5;
      --accent: #2f5d50;
      --warn: #9a3412;
      --ok: #166534;
      --unknown: #6b7280;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: "Segoe UI", system-ui, sans-serif;
      background: var(--bg);
      color: var(--ink);
    }
    main {
      max-width: 960px;
      margin: 0 auto;
      padding: 24px 16px 48px;
    }
    h1 { margin: 0 0 4px; font-size: 1.6rem; }
    .sub { color: var(--muted); margin-bottom: 20px; }
    .cards {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
      gap: 16px;
      margin-bottom: 20px;
    }
    .card, section {
      background: var(--card);
      border: 1px solid var(--line);
      border-radius: 12px;
      padding: 16px;
    }
    section { margin-bottom: 16px; }
    h2 { margin: 0 0 12px; font-size: 1.05rem; }
    .label { color: var(--muted); font-size: 0.85rem; }
    .value { font-size: 1.6rem; font-weight: 650; margin: 6px 0; text-transform: capitalize; }
    .present, .open { color: var(--warn); }
    .empty, .closed { color: var(--ok); }
    .unknown { color: var(--unknown); }
    button, select, input[type="number"] {
      font: inherit;
      padding: 8px 12px;
      border-radius: 8px;
      border: 1px solid var(--line);
      background: #fff;
    }
    button.primary {
      background: var(--accent);
      color: #fff;
      border-color: var(--accent);
      cursor: pointer;
    }
    button.danger {
      background: var(--warn);
      color: #fff;
      border-color: var(--warn);
      cursor: pointer;
    }
    button.filter { cursor: pointer; margin-right: 6px; }
    button.filter.active { background: var(--accent); color: #fff; border-color: var(--accent); }
    form.settings {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
      gap: 12px;
      align-items: end;
    }
    label { display: flex; flex-direction: column; gap: 6px; font-size: 0.9rem; }
    .row { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
    table { width: 100%; border-collapse: collapse; font-size: 0.92rem; table-layout: fixed; }
    th, td { text-align: left; padding: 8px 6px; border-bottom: 1px solid var(--line); overflow-wrap: anywhere; word-break: break-word; }
    th:nth-child(1), td:nth-child(1) { width: 28%; }
    th:nth-child(2), td:nth-child(2) { width: 16%; }
    th:nth-child(3), td:nth-child(3) { width: 24%; }
    .msg { min-height: 1.2em; color: var(--muted); margin-top: 8px; }
    .ok { color: var(--ok); }
    .err { color: var(--warn); }
    @media (max-width: 640px) {
      table, thead, tbody, th, td, tr { display: block; width: auto; }
      thead { display: none; }
      tr { border-bottom: 1px solid var(--line); padding: 8px 0; }
      td { border: 0; padding: 2px 0; }
      td:nth-child(1) { color: var(--muted); font-size: 0.82rem; }
    }
  </style>
</head>
<body>
  <main>
    <h1>Home Sensors</h1>
    <p class="sub">Mailbox detector and garage door on one local page. Status refreshes automatically.</p>

    <div class="cards">
      <article class="card">
        <div class="label">Mailbox</div>
        <div id="mailbox-value" class="value unknown">unknown</div>
        <div id="mailbox-updated" class="label">Last updated: —</div>
      </article>
      <article class="card">
        <div class="label">Garage Door</div>
        <div id="garage-value" class="value unknown">unknown</div>
        <div id="garage-updated" class="label">Last updated: —</div>
      </article>
    </div>

    <section>
      <h2>Garage Close</h2>
      <p class="label">Opening the garage door is out of scope. Close is available only if close control is implemented; actuation is close-only.</p>
      <div class="row">
        <button id="close-btn" class="danger" type="button">Close Garage Door</button>
      </div>
      <div id="close-msg" class="msg"></div>
    </section>

    <section>
      <h2>Settings</h2>
      <form id="settings-form" class="settings">
        <label>Garage auto-close (if close control is implemented)
          <select name="garage_autoclose_enabled">
            <option value="1">Enabled</option>
            <option value="0">Disabled</option>
          </select>
        </label>
        <label>Start hour (0–23)
          <input type="number" name="garage_autoclose_start_hour" min="0" max="23" required>
        </label>
        <label>End hour (0–23)
          <input type="number" name="garage_autoclose_end_hour" min="0" max="23" required>
        </label>
        <label>Grace period (seconds)
          <input type="number" name="garage_autoclose_grace_sec" min="0" max="86400" required>
        </label>
        <label>Mailbox email alerts
          <select name="mailbox_email_enabled">
            <option value="1">Enabled</option>
            <option value="0">Disabled</option>
          </select>
        </label>
        <button class="primary" type="submit">Save Settings</button>
      </form>
      <div id="settings-msg" class="msg"></div>
    </section>

    <section>
      <h2>Recent Events</h2>
      <div class="row" style="margin-bottom: 10px;">
        <button class="filter active" data-sensor="all" type="button">All</button>
        <button class="filter" data-sensor="mailbox" type="button">Mailbox</button>
        <button class="filter" data-sensor="garage" type="button">Garage</button>
      </div>
      <table>
        <thead>
          <tr><th>Time</th><th>Sensor</th><th>Value</th><th>Note</th></tr>
        </thead>
        <tbody id="events-body">
          <tr><td colspan="4">Loading…</td></tr>
        </tbody>
      </table>
    </section>
  </main>
  <script>
    let eventFilter = "all";

    function setStatus(kind, data) {
      const valueEl = document.getElementById(kind + "-value");
      const updatedEl = document.getElementById(kind + "-updated");
      const value = (data && data.value) ? data.value : "unknown";
      valueEl.textContent = value;
      valueEl.className = "value " + value;
      updatedEl.textContent = "Last updated: " + ((data && data.updated_at) ? data.updated_at : "—");
    }

    async function refreshStatus() {
      const res = await fetch("/api/status");
      const data = await res.json();
      setStatus("mailbox", data.mailbox);
      setStatus("garage", data.garage);
    }

    async function refreshEvents() {
      const res = await fetch("/api/events?sensor=" + encodeURIComponent(eventFilter));
      const data = await res.json();
      const body = document.getElementById("events-body");
      if (!data.events.length) {
        body.innerHTML = "<tr><td colspan='4'>No events yet.</td></tr>";
        return;
      }
      body.innerHTML = data.events.map(ev => (
        "<tr><td>" + ev.ts + "</td><td>" + ev.sensor + "</td><td>" + ev.value +
        "</td><td>" + (ev.note || "") + "</td></tr>"
      )).join("");
    }

    async function loadSettings() {
      const res = await fetch("/api/settings");
      const data = await res.json();
      const form = document.getElementById("settings-form");
      for (const [key, value] of Object.entries(data.settings)) {
        if (form.elements[key]) form.elements[key].value = value;
      }
    }

    document.getElementById("close-btn").addEventListener("click", async () => {
      if (!confirm("Close the garage door now?")) return;
      const msg = document.getElementById("close-msg");
      msg.className = "msg";
      msg.textContent = "Sending close command…";
      try {
        const res = await fetch("/api/garage/close", { method: "POST" });
        const data = await res.json();
        if (!res.ok) throw new Error(data.error || "Close failed");
        msg.className = "msg ok";
        msg.textContent = "Close command sent.";
        refreshEvents();
      } catch (err) {
        msg.className = "msg err";
        msg.textContent = err.message;
      }
    });

    document.getElementById("settings-form").addEventListener("submit", async (event) => {
      event.preventDefault();
      const form = event.target;
      const payload = {};
      for (const el of form.elements) {
        if (el.name) payload[el.name] = el.value;
      }
      const msg = document.getElementById("settings-msg");
      try {
        const res = await fetch("/api/settings", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });
        const data = await res.json();
        if (!res.ok) throw new Error(data.error || "Save failed");
        msg.className = "msg ok";
        msg.textContent = "Settings saved. Monitors pick them up without a restart.";
      } catch (err) {
        msg.className = "msg err";
        msg.textContent = err.message;
      }
    });

    document.querySelectorAll("button.filter").forEach(btn => {
      btn.addEventListener("click", () => {
        document.querySelectorAll("button.filter").forEach(b => b.classList.remove("active"));
        btn.classList.add("active");
        eventFilter = btn.dataset.sensor;
        refreshEvents();
      });
    });

    loadSettings();
    refreshStatus();
    refreshEvents();
    setInterval(() => { refreshStatus(); refreshEvents(); }, 3000);
  </script>
</body>
</html>
"""


def default_mqtt_publish(topic: str, payload: str) -> None:
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    client.connect(MQTT_HOST, MQTT_PORT, keepalive=10)
    client.loop_start()
    try:
        info = client.publish(topic, payload)
        info.wait_for_publish(timeout=5)
        if info.rc != mqtt.MQTT_ERR_SUCCESS:
            raise RuntimeError(f"MQTT publish failed rc={info.rc}")
    finally:
        client.loop_stop()
        client.disconnect()


def _card(db_path: str, sensor: str) -> dict:
    row = db.get_device_state(db_path, sensor)
    if not row:
        return {"sensor": sensor, "value": "unknown", "updated_at": None, "note": None}
    return {
        "sensor": sensor,
        "value": row["value"] or "unknown",
        "updated_at": row["updated_at"],
        "note": row["note"],
    }


def _validate_settings(payload: dict) -> dict[str, str]:
    allowed = set(db.MAILBOX_SETTING_DEFAULTS) | set(db.GARAGE_SETTING_DEFAULTS)
    unknown = [key for key in payload if key not in allowed]
    if unknown:
        raise ValueError(f"Unknown setting(s): {', '.join(sorted(unknown))}")

    cleaned: dict[str, str] = {}
    bool_keys = {"garage_autoclose_enabled", "mailbox_email_enabled"}
    hour_keys = {"garage_autoclose_start_hour", "garage_autoclose_end_hour"}

    for key, raw in payload.items():
        value = str(raw).strip()
        if key in bool_keys:
            if value.lower() in {"1", "true", "yes", "on"}:
                cleaned[key] = "1"
            elif value.lower() in {"0", "false", "no", "off"}:
                cleaned[key] = "0"
            else:
                raise ValueError(f"{key} must be 0 or 1")
        elif key in hour_keys:
            hour = int(value)
            if hour < 0 or hour > 23:
                raise ValueError(f"{key} must be between 0 and 23")
            cleaned[key] = str(hour)
        elif key == "garage_autoclose_grace_sec":
            grace = int(value)
            if grace < 0 or grace > 86400:
                raise ValueError("garage_autoclose_grace_sec must be between 0 and 86400")
            cleaned[key] = str(grace)
        else:
            cleaned[key] = value
    if not cleaned:
        raise ValueError("No settings provided")
    return cleaned


def create_app(
    mailbox_db: str | None = None,
    garage_db: str | None = None,
    mqtt_publish: MqttPublish | None = None,
) -> Flask:
    app = Flask(__name__)
    mailbox_path = db.mailbox_db_path(mailbox_db)
    garage_path = db.garage_db_path(garage_db)
    db.init_db(mailbox_path, db.MAILBOX_SETTING_DEFAULTS)
    db.init_db(garage_path, db.GARAGE_SETTING_DEFAULTS)
    publish = mqtt_publish or default_mqtt_publish

    @app.get("/")
    def index():
        return PAGE_HTML

    @app.get("/api/status")
    def api_status():
        return jsonify(
            {
                "mailbox": _card(mailbox_path, "mailbox"),
                "garage": _card(garage_path, "garage"),
            }
        )

    @app.get("/api/events")
    def api_events():
        sensor = (request.args.get("sensor") or "all").strip().lower()
        if sensor not in {"all", "mailbox", "garage"}:
            return jsonify({"error": "sensor must be all, mailbox, or garage"}), 400
        try:
            limit = int(request.args.get("limit", "50"))
        except ValueError:
            return jsonify({"error": "limit must be an integer"}), 400

        events: list[dict] = []
        if sensor in {"all", "mailbox"}:
            events.extend(db.get_events(mailbox_path, None if sensor == "all" else "mailbox", limit))
        if sensor in {"all", "garage"}:
            events.extend(db.get_events(garage_path, None if sensor == "all" else "garage", limit))
        events.sort(key=lambda row: (row.get("ts") or "", row.get("id") or 0), reverse=True)
        return jsonify({"events": events[: max(1, min(limit, 500))], "sensor": sensor})

    @app.get("/api/settings")
    def api_get_settings():
        settings = {}
        settings.update(db.get_settings(mailbox_path, db.MAILBOX_SETTING_DEFAULTS))
        settings.update(db.get_settings(garage_path, db.GARAGE_SETTING_DEFAULTS))
        return jsonify({"settings": settings})

    @app.post("/api/settings")
    def api_set_settings():
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            return jsonify({"error": "JSON object required"}), 400
        try:
            cleaned = _validate_settings(payload)
        except (TypeError, ValueError) as exc:
            return jsonify({"error": str(exc)}), 400

        mailbox_updates = {k: v for k, v in cleaned.items() if k in db.MAILBOX_SETTING_DEFAULTS}
        garage_updates = {k: v for k, v in cleaned.items() if k in db.GARAGE_SETTING_DEFAULTS}
        if mailbox_updates:
            db.set_settings(mailbox_path, mailbox_updates, db.MAILBOX_SETTING_DEFAULTS)
            db.log_event(mailbox_path, "mailbox", "settings_updated", ",".join(sorted(mailbox_updates)))
        if garage_updates:
            db.set_settings(garage_path, garage_updates, db.GARAGE_SETTING_DEFAULTS)
            db.log_event(garage_path, "garage", "settings_updated", ",".join(sorted(garage_updates)))

        settings = {}
        settings.update(db.get_settings(mailbox_path, db.MAILBOX_SETTING_DEFAULTS))
        settings.update(db.get_settings(garage_path, db.GARAGE_SETTING_DEFAULTS))
        return jsonify({"settings": settings})

    @app.post("/api/garage/close")
    def api_garage_close():
        try:
            publish("home/garage/cmd", "CLOSE")
        except Exception as exc:
            return jsonify({"error": f"MQTT publish failed: {exc}"}), 503
        db.log_event(garage_path, "garage", "manual_close_requested", "source=web")
        return jsonify({"ok": True, "topic": "home/garage/cmd", "payload": "CLOSE"})

    return app


def main() -> None:
    app = create_app()
    app.run(host=WEB_HOST, port=WEB_PORT, debug=False)


if __name__ == "__main__":
    main()

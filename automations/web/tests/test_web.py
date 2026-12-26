import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import db
from web import create_app


class DashboardWebTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.mailbox_db = str(Path(self.tmp.name) / "mailbox.db")
        self.garage_db = str(Path(self.tmp.name) / "garage.db")
        self.published = []

        def fake_publish(topic, payload):
            self.published.append((topic, payload))

        self.app = create_app(
            mailbox_db=self.mailbox_db,
            garage_db=self.garage_db,
            mqtt_publish=fake_publish,
        )
        self.client = self.app.test_client()

    def tearDown(self):
        self.tmp.cleanup()

    def test_default_db_paths(self):
        self.assertEqual(db.DEFAULT_MAILBOX_DB, "../mailbox/data/mailbox.db")
        self.assertEqual(db.DEFAULT_GARAGE_DB, "../garage-door/data/garage.db")
        mailbox = Path(db.mailbox_db_path())
        garage = Path(db.garage_db_path())
        self.assertEqual(mailbox, (ROOT / db.DEFAULT_MAILBOX_DB).resolve())
        self.assertEqual(garage, (ROOT / db.DEFAULT_GARAGE_DB).resolve())
        self.assertTrue(str(mailbox).endswith("automations/mailbox/data/mailbox.db"))
        self.assertTrue(str(garage).endswith("automations/garage-door/data/garage.db"))

    def test_index_page(self):
        res = self.client.get("/")
        self.assertEqual(res.status_code, 200)
        html = res.get_data(as_text=True)
        self.assertIn("Home Sensors", html)
        self.assertIn("Close Garage Door", html)
        self.assertIn("/api/status", html)

    def test_status_unknown_then_live(self):
        data = self.client.get("/api/status").get_json()
        self.assertEqual(data["mailbox"]["value"], "unknown")
        self.assertEqual(data["garage"]["value"], "unknown")

        db.init_db(self.mailbox_db, db.MAILBOX_SETTING_DEFAULTS)
        db.init_db(self.garage_db, db.GARAGE_SETTING_DEFAULTS)
        with db.session(self.mailbox_db) as conn:
            conn.execute(
                "INSERT INTO device_state (sensor, value, updated_at, note) VALUES (?, ?, ?, ?)",
                ("mailbox", "present", "2026-12-26T21:00:00", None),
            )
        with db.session(self.garage_db) as conn:
            conn.execute(
                "INSERT INTO device_state (sensor, value, updated_at, note) VALUES (?, ?, ?, ?)",
                ("garage", "closed", "2026-12-26T21:00:01", None),
            )
        data = self.client.get("/api/status").get_json()
        self.assertEqual(data["mailbox"]["value"], "present")
        self.assertEqual(data["garage"]["value"], "closed")

    def test_events_combined_and_filtered(self):
        db.log_event(self.mailbox_db, "mailbox", "present")
        db.log_event(self.garage_db, "garage", "open")

        all_events = self.client.get("/api/events").get_json()["events"]
        sensors = {row["sensor"] for row in all_events}
        self.assertEqual(sensors, {"mailbox", "garage"})

        mailbox = self.client.get("/api/events?sensor=mailbox").get_json()["events"]
        self.assertTrue(mailbox)
        self.assertTrue(all(row["sensor"] == "mailbox" for row in mailbox))

        garage = self.client.get("/api/events?sensor=garage").get_json()["events"]
        self.assertTrue(garage)
        self.assertTrue(all(row["sensor"] == "garage" for row in garage))

        bad = self.client.get("/api/events?sensor=kitchen")
        self.assertEqual(bad.status_code, 400)

    def test_settings_get_and_post(self):
        settings = self.client.get("/api/settings").get_json()["settings"]
        self.assertEqual(settings["garage_autoclose_start_hour"], "21")
        self.assertEqual(settings["mailbox_email_enabled"], "1")

        res = self.client.post(
            "/api/settings",
            json={
                "garage_autoclose_enabled": "0",
                "garage_autoclose_start_hour": "22",
                "garage_autoclose_end_hour": "6",
                "garage_autoclose_grace_sec": "180",
                "mailbox_email_enabled": "0",
            },
        )
        self.assertEqual(res.status_code, 200)
        saved = res.get_json()["settings"]
        self.assertEqual(saved["garage_autoclose_enabled"], "0")
        self.assertEqual(saved["mailbox_email_enabled"], "0")
        self.assertEqual(
            db.get_settings(self.garage_db, db.GARAGE_SETTING_DEFAULTS)["garage_autoclose_grace_sec"],
            "180",
        )
        self.assertEqual(
            db.get_settings(self.mailbox_db, db.MAILBOX_SETTING_DEFAULTS)["mailbox_email_enabled"],
            "0",
        )

        bad = self.client.post("/api/settings", json={"garage_autoclose_start_hour": "99"})
        self.assertEqual(bad.status_code, 400)

    def test_manual_close_publishes_mqtt_and_logs_event(self):
        res = self.client.post("/api/garage/close")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(self.published, [("home/garage/cmd", "CLOSE")])
        events = db.get_events(self.garage_db, sensor="garage")
        self.assertEqual(events[0]["value"], "manual_close_requested")

    def test_manual_close_mqtt_failure(self):
        def boom(topic, payload):
            raise RuntimeError("broker down")

        app = create_app(
            mailbox_db=self.mailbox_db,
            garage_db=self.garage_db,
            mqtt_publish=boom,
        )
        res = app.test_client().post("/api/garage/close")
        self.assertEqual(res.status_code, 503)
        events = [
            row
            for row in db.get_events(self.garage_db, sensor="garage")
            if row["value"] == "manual_close_requested"
        ]
        self.assertEqual(events, [])


if __name__ == "__main__":
    unittest.main()

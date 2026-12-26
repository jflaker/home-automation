import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import db


class GarageDbTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = str(Path(self.tmp.name) / "nested" / "garage.db")
        self._old = {
            key: os.environ.get(key)
            for key in (
                "DB_PATH",
                "AUTOCLOSE_START_HOUR",
                "AUTOCLOSE_END_HOUR",
                "AUTOCLOSE_GRACE_SECONDS",
                "GARAGE_AUTOCLOSE_ENABLED",
            )
        }
        for key in self._old:
            os.environ.pop(key, None)
        db.init_db(self.db_path)

    def tearDown(self):
        for key, value in self._old.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        self.tmp.cleanup()

    def test_creates_parent_directories_and_wal_mode(self):
        self.assertTrue(Path(self.db_path).exists())
        self.assertEqual(db.journal_mode(self.db_path), "wal")
        with db.session(self.db_path) as conn:
            timeout = conn.execute("PRAGMA busy_timeout").fetchone()[0]
        self.assertEqual(int(timeout), 5000)

    def test_default_path_is_local_data_dir(self):
        self.assertTrue(db.DEFAULT_DB_PATH.endswith("data/garage.db"))

    def test_events_device_state_and_settings(self):
        db.log_event("garage", "open", db_path=self.db_path)
        db.log_event("garage", "closed", "seated", db_path=self.db_path)
        events = db.get_events(sensor="garage", db_path=self.db_path)
        self.assertEqual([row["value"] for row in events], ["closed", "open"])

        db.upsert_device_state("garage", "open", db_path=self.db_path)
        db.upsert_device_state("garage", "closed", db_path=self.db_path)
        state = db.get_device_state("garage", db_path=self.db_path)
        self.assertEqual(state["value"], "closed")

        settings = db.get_settings(self.db_path)
        self.assertEqual(settings["garage_autoclose_enabled"], "1")
        self.assertEqual(settings["garage_autoclose_start_hour"], "21")
        self.assertEqual(settings["garage_autoclose_end_hour"], "5")
        self.assertEqual(settings["garage_autoclose_grace_sec"], "300")
        db.set_settings({"garage_autoclose_grace_sec": "120"}, db_path=self.db_path)
        self.assertEqual(db.setting_int("garage_autoclose_grace_sec", self.db_path), 120)
        db.init_db(self.db_path)
        self.assertEqual(db.get_setting("garage_autoclose_grace_sec", db_path=self.db_path), "120")


if __name__ == "__main__":
    unittest.main()

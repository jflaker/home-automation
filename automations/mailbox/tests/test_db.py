import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import db


class MailboxDbTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = str(Path(self.tmp.name) / "nested" / "mailbox.db")
        self._old = {key: os.environ.get(key) for key in ("DB_PATH", "MAILBOX_EMAIL_ENABLED")}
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
        self.assertTrue(db.DEFAULT_DB_PATH.endswith("data/mailbox.db"))

    def test_events_device_state_and_settings(self):
        db.log_event("mailbox", "present", db_path=self.db_path)
        db.log_event("mailbox", "empty", "cleared", db_path=self.db_path)
        events = db.get_events(sensor="mailbox", db_path=self.db_path)
        self.assertEqual([row["value"] for row in events], ["empty", "present"])

        db.upsert_device_state("mailbox", "present", db_path=self.db_path)
        db.upsert_device_state("mailbox", "empty", db_path=self.db_path)
        state = db.get_device_state("mailbox", db_path=self.db_path)
        self.assertEqual(state["value"], "empty")

        settings = db.get_settings(self.db_path)
        self.assertEqual(settings["mailbox_email_enabled"], "1")
        db.set_settings({"mailbox_email_enabled": "0"}, db_path=self.db_path)
        self.assertFalse(db.setting_enabled("mailbox_email_enabled", self.db_path))
        db.init_db(self.db_path)
        self.assertEqual(db.get_setting("mailbox_email_enabled", db_path=self.db_path), "0")


if __name__ == "__main__":
    unittest.main()

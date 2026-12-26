import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class WebSetupTests(unittest.TestCase):
    def test_required_files_exist(self):
        for name in (
            "db.py",
            "web.py",
            "setup.py",
            "config.example.env",
            "requirements.txt",
            "home-sensors-web.service",
            "README.md",
        ):
            self.assertTrue((ROOT / name).exists(), name)

    def test_setup_dry_run(self):
        result = subprocess.run(
            [sys.executable, str(ROOT / "setup.py"), "--dry-run"],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("DRY RUN", result.stdout)
        self.assertIn(".venv/bin/python", result.stdout)
        self.assertIn("web.py", result.stdout)

    def test_no_hardcoded_home_automation_paths(self):
        for name in ("db.py", "web.py", "setup.py", "config.example.env"):
            text = (ROOT / name).read_text(encoding="utf-8")
            self.assertNotIn("/home/automation", text, name)
        service = (ROOT / "home-sensors-web.service").read_text(encoding="utf-8")
        self.assertNotIn("/home/automation", service)
        self.assertIn("PLACEHOLDER PATHS", service)
        self.assertIn("REPLACE_WITH_ABSOLUTE_PATH_TO_THIS_FOLDER", service)

    def test_copied_folder_resolves_db_paths_from_itself(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "web-copy"
            shutil.copytree(
                ROOT,
                dest,
                ignore=shutil.ignore_patterns(".venv", "__pycache__", "config.env", "tests"),
            )
            env = os.environ.copy()
            env.pop("MAILBOX_DB_PATH", None)
            env.pop("GARAGE_DB_PATH", None)
            result = subprocess.run(
                [
                    sys.executable,
                    "-c",
                    "import db; print(db.mailbox_db_path()); print(db.garage_db_path())",
                ],
                cwd="/tmp",
                env={**env, "PYTHONPATH": str(dest)},
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            mailbox, garage = result.stdout.splitlines()
            self.assertEqual(
                Path(mailbox),
                (dest / ".." / "mailbox" / "data" / "mailbox.db").resolve(),
            )
            self.assertEqual(
                Path(garage),
                (dest / ".." / "garage-door" / "data" / "garage.db").resolve(),
            )


if __name__ == "__main__":
    unittest.main()

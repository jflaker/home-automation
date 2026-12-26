import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class GarageSetupTests(unittest.TestCase):
    def test_required_files_exist(self):
        for name in (
            "db.py",
            "monitor.py",
            "setup.py",
            "config.example.env",
            "requirements.txt",
            "garage-door-monitor.service",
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
        self.assertIn("monitor.py", result.stdout)
        self.assertIn("garage.db", result.stdout)

    def test_no_hardcoded_home_automation_paths(self):
        for name in ("db.py", "monitor.py", "setup.py", "config.example.env"):
            text = (ROOT / name).read_text(encoding="utf-8")
            self.assertNotIn("/home/automation", text, name)
        service = (ROOT / "garage-door-monitor.service").read_text(encoding="utf-8")
        self.assertNotIn("/home/automation", service)
        self.assertIn("PLACEHOLDER PATHS", service)

    def test_copied_folder_resolves_db_inside_itself(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "garage-copy"
            shutil.copytree(
                ROOT,
                dest,
                ignore=shutil.ignore_patterns(".venv", "data", "__pycache__", "config.env", "tests"),
            )
            env = os.environ.copy()
            env.pop("DB_PATH", None)
            result = subprocess.run(
                [sys.executable, "-c", "import db; print(db.resolve_db_path()); print(db.init_db())"],
                cwd="/tmp",
                env={**env, "PYTHONPATH": str(dest)},
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            resolved = Path(result.stdout.splitlines()[0])
            self.assertEqual(resolved, (dest / "data" / "garage.db").resolve())
            self.assertTrue(resolved.exists())
            dry = subprocess.run(
                [sys.executable, str(dest / "setup.py"), "--dry-run"],
                cwd=str(dest),
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(dry.returncode, 0, dry.stderr)
            self.assertIn(str(dest / ".venv" / "bin" / "python"), dry.stdout)


if __name__ == "__main__":
    unittest.main()

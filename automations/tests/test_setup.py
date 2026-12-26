import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class AutomationsSetupTests(unittest.TestCase):
    def test_required_files_exist(self):
        for name in (
            "setup.py",
            "README.md",
            "mailbox/setup.py",
            "garage-door/setup.py",
            "web/setup.py",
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
        self.assertIn("mailbox/setup.py", result.stdout)
        self.assertIn("garage-door/setup.py", result.stdout)
        self.assertIn("web/setup.py", result.stdout)
        discovered = [
            line.split()[-2]
            for line in result.stdout.splitlines()
            if line.startswith("Would run:")
        ]
        self.assertEqual(
            discovered,
            [
                str(ROOT / "garage-door" / "setup.py"),
                str(ROOT / "mailbox" / "setup.py"),
                str(ROOT / "web" / "setup.py"),
            ],
        )

    def test_discovers_future_automation_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "automations-copy"
            shutil.copytree(
                ROOT,
                dest,
                ignore=shutil.ignore_patterns(".venv", "data", "__pycache__", "config.env", "tests"),
            )
            extra = dest / "aaa-sensor"
            extra.mkdir()
            (extra / "setup.py").write_text("print('aaa-sensor setup')\n", encoding="utf-8")
            (dest / "notes").mkdir()
            hidden = dest / ".venv"
            hidden.mkdir()
            (hidden / "setup.py").write_text("print('hidden setup')\n", encoding="utf-8")
            result = subprocess.run(
                [sys.executable, str(dest / "setup.py"), "--dry-run"],
                cwd="/tmp",
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            discovered = [
                Path(line.split()[-2]).parent.name
                for line in result.stdout.splitlines()
                if line.startswith("Would run:")
            ]
            self.assertEqual(discovered, ["aaa-sensor", "garage-door", "mailbox", "web"])
            self.assertNotIn("notes", discovered)
            self.assertNotIn("tests", discovered)
            self.assertNotIn(".venv", discovered)

    def test_copied_automations_folder_resolves_paths_from_itself(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "automations-copy"
            shutil.copytree(
                ROOT,
                dest,
                ignore=shutil.ignore_patterns(".venv", "data", "__pycache__", "config.env", "tests"),
            )
            dry = subprocess.run(
                [sys.executable, str(dest / "setup.py"), "--dry-run"],
                cwd="/tmp",
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(dry.returncode, 0, dry.stderr)
            self.assertIn(str(dest / "mailbox" / "setup.py"), dry.stdout)
            self.assertIn(str(dest / "web" / "setup.py"), dry.stdout)

            env = os.environ.copy()
            env.pop("DB_PATH", None)
            env.pop("MAILBOX_DB_PATH", None)
            env.pop("GARAGE_DB_PATH", None)

            mailbox = subprocess.run(
                [sys.executable, "-c", "import db; print(db.resolve_db_path()); print(db.init_db())"],
                cwd="/tmp",
                env={**env, "PYTHONPATH": str(dest / "mailbox")},
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(mailbox.returncode, 0, mailbox.stderr)
            self.assertEqual(
                Path(mailbox.stdout.splitlines()[0]),
                (dest / "mailbox" / "data" / "mailbox.db").resolve(),
            )

            garage = subprocess.run(
                [sys.executable, "-c", "import db; print(db.resolve_db_path()); print(db.init_db())"],
                cwd="/tmp",
                env={**env, "PYTHONPATH": str(dest / "garage-door")},
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(garage.returncode, 0, garage.stderr)
            self.assertEqual(
                Path(garage.stdout.splitlines()[0]),
                (dest / "garage-door" / "data" / "garage.db").resolve(),
            )

            web = subprocess.run(
                [
                    sys.executable,
                    "-c",
                    "import db; print(db.mailbox_db_path()); print(db.garage_db_path())",
                ],
                cwd="/tmp",
                env={**env, "PYTHONPATH": str(dest / "web")},
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(web.returncode, 0, web.stderr)
            mailbox_db, garage_db = web.stdout.splitlines()
            self.assertEqual(Path(mailbox_db), (dest / "mailbox" / "data" / "mailbox.db").resolve())
            self.assertEqual(Path(garage_db), (dest / "garage-door" / "data" / "garage.db").resolve())


if __name__ == "__main__":
    unittest.main()

#!/usr/bin/env python3
"""Create a local .venv, install deps, copy config, and initialize SQLite."""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VENV = ROOT / ".venv"
REQUIREMENTS = ROOT / "requirements.txt"
EXAMPLE_CONFIG = ROOT / "config.example.env"
CONFIG = ROOT / "config.env"
START_SCRIPT = ROOT / "monitor.py"
REQUIRED_FILES = (
    "db.py",
    "monitor.py",
    "config.example.env",
    "requirements.txt",
    "setup.py",
)


def venv_python() -> Path:
    return VENV / "bin" / "python"


def start_command() -> str:
    return f"{venv_python()} {START_SCRIPT}"


def check_structure() -> list[str]:
    missing = [name for name in REQUIRED_FILES if not (ROOT / name).exists()]
    if not START_SCRIPT.exists():
        missing.append(START_SCRIPT.name)
    return missing


def create_venv() -> None:
    if venv_python().exists():
        return
    try:
        subprocess.check_call([sys.executable, "-m", "venv", str(VENV)])
    except subprocess.CalledProcessError as exc:
        raise SystemExit(
            "Could not create .venv. On Debian, install python3-venv and retry: "
            "sudo apt install python3-venv"
        ) from exc


def run_setup(dry_run: bool = False) -> str:
    missing = check_structure()
    if missing:
        raise SystemExit(f"Missing required files: {', '.join(missing)}")

    command = start_command()
    if dry_run:
        print("DRY RUN: garage-door setup")
        print(f"Would create virtualenv: {VENV}")
        print(f"Would install: {REQUIREMENTS}")
        print(f"Would copy {EXAMPLE_CONFIG.name} -> {CONFIG.name} if missing")
        print("Would initialize SQLite at ./data/garage.db")
        print(f"Start with: {command}")
        return command

    create_venv()
    py = str(venv_python())
    subprocess.check_call([py, "-m", "pip", "install", "--upgrade", "pip"])
    subprocess.check_call([py, "-m", "pip", "install", "-r", str(REQUIREMENTS)])
    if not CONFIG.exists():
        shutil.copy(EXAMPLE_CONFIG, CONFIG)
        print(f"Created {CONFIG}")
    subprocess.check_call([py, "-c", "import db; print(db.init_db())"], cwd=str(ROOT))
    print("Garage door setup complete.")
    print("Start with:")
    print(f"  {command}")
    return command


def main() -> None:
    parser = argparse.ArgumentParser(description="Set up the garage door monitor")
    parser.add_argument("--dry-run", action="store_true", help="Check files and print actions only")
    args = parser.parse_args()
    run_setup(dry_run=args.dry_run)


if __name__ == "__main__":
    main()

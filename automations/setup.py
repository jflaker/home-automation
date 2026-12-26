#!/usr/bin/env python3
"""Set up every immediate automations subfolder that contains a setup.py."""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def discover_setup_folders(root: Path | None = None) -> list[Path]:
    base = root or ROOT
    folders = [
        path
        for path in base.iterdir()
        if path.is_dir()
        and not path.name.startswith(".")
        and (path / "setup.py").is_file()
    ]
    return sorted(folders, key=lambda path: path.name)


def start_hint(folder: Path) -> str | None:
    python = folder / ".venv" / "bin" / "python"
    if (folder / "monitor.py").is_file():
        return f"{python} {folder / 'monitor.py'}"
    if (folder / "web.py").is_file():
        return f"{python} {folder / 'web.py'}"
    return None


def run_setup(dry_run: bool = False) -> None:
    folders = discover_setup_folders()
    if not folders:
        raise SystemExit(f"No immediate subfolders with setup.py found under {ROOT}")

    if dry_run:
        print("DRY RUN: automations setup")
        for folder in folders:
            print(f"Would run: {sys.executable} {folder / 'setup.py'} --dry-run")
        print("Start with:")
        for folder in folders:
            hint = start_hint(folder)
            if hint:
                print(f"  {hint}")
        return

    for folder in folders:
        print(f"==> Setting up {folder.name}/")
        subprocess.check_call(
            [sys.executable, str(folder / "setup.py")],
            cwd=str(folder),
        )

    print("Automations setup complete.")
    print("Start with:")
    for folder in folders:
        hint = start_hint(folder)
        if hint:
            print(f"  {hint}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Set up every automations subfolder that contains setup.py"
    )
    parser.add_argument("--dry-run", action="store_true", help="Check files and print actions only")
    args = parser.parse_args()
    run_setup(dry_run=args.dry_run)


if __name__ == "__main__":
    main()

# Mailbox Monitor

Self-contained MQTT logger for the US mailbox mail detector. Phase 1 is a standalone `true`/`false` LED detector at the mailbox and does not need this folder. This software is for Phase 2, after optional signaling (RF or hardwire short) is implemented, so the Linux hub can log events and send notifications. Copy this folder to any Linux machine and run it on its own:

```bash
scp -r mailbox/ user@newpc:~/
ssh user@newpc
cd ~/mailbox
python3 setup.py
.venv/bin/python monitor.py
```

`setup.py` creates `.venv` (avoids Debian PEP 668 system-pip errors), installs `requirements.txt`, copies `config.example.env` to `config.env` if needed, and initializes `./data/mailbox.db`. All default paths are resolved from this folder (`Path(__file__).resolve().parent`), so the folder can live at any path.

The monitor subscribes to `home/mailbox/state` (`present` / `empty`), writes `events` and `device_state` in SQLite (WAL mode), and can email when mail arrives. Toggle `mailbox_email_enabled` in SQLite or from the unified dashboard.

Optional systemd unit: `mailbox-monitor.service`. Replace the placeholder absolute paths in that unit after copying this folder.

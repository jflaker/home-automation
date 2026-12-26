# Garage Door Monitor

Self-contained MQTT logger for the garage door sensor. At this stage the spec is strictly **detect**, **report**, and—**if/when close control is implemented**—**auto-close after a configured time** (e.g., 21:00). **Opening the garage door is out of scope and is not assumed**; any relay/opener actuation is close-only. Copy this folder to any Linux machine and run it on its own:

```bash
scp -r garage-door/ user@newpc:~/
ssh user@newpc
cd ~/garage-door
python3 setup.py
.venv/bin/python monitor.py
```

`setup.py` creates `.venv` (avoids Debian PEP 668 system-pip errors), installs `requirements.txt`, copies `config.example.env` to `config.env` if needed, and initializes `./data/garage.db`. All default paths are resolved from this folder (`Path(__file__).resolve().parent`), so the folder can live at any path.

The monitor subscribes to `home/garage/state` (`open` / `closed`) and writes `events` and `device_state` in SQLite (WAL mode). If/when close control is implemented, after the configured night window it publishes close-only `CLOSE` to `home/garage/cmd` if the door stays open past the grace period. Safety interlocks: 30-second verify, max 1 retry, then abort and publish `FAULT_BLINK` to `home/garage/led`. Auto-close settings are read from SQLite so dashboard changes apply without a restart. The monitor does not open the garage door.

Optional systemd unit: `garage-door-monitor.service`. Replace the placeholder absolute paths in that unit after copying this folder.

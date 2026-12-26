# Unified Home Sensors Webpage

One local webpage for both automations. Default database paths are resolved relative to this folder:

- `../mailbox/data/mailbox.db`
- `../garage-door/data/garage.db`

Copy or move this folder with the rest of `automations/`; `db.py` and `setup.py` resolve paths from `Path(__file__).resolve().parent`.

```bash
cd automations/web
python3 setup.py
.venv/bin/python web.py
```

Then open `http://<linux-pc>:8080`. The page shows live mailbox and garage cards, a confirmed Close Garage Door button (`CLOSE` on `home/garage/cmd`; close-only, and only if/when close control is implemented), SQLite-backed settings for both automations, and a combined event table with All / Mailbox / Garage filters. The page does not open the garage door.

Optional systemd unit: `home-sensors-web.service`. Replace the placeholder absolute paths in that unit after copying this folder.

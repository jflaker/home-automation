# Home DIY Sensors Workspace

The spec is a little silly, but doable. The two automations solve real everyday needs: knowing whether you have mail, and closing the garage door if you forgot.

Backburner home automation projects built around an existing **Linux computer inside the house** as the central brains (logging, email notifications, scheduled logic, and a local status page).

## Projects
1. **US Mail Box Mail Detector** — **Phase 1 (standalone baseline):** strictly a `true`/`false` mail-presence detector (`true` = outside LED blinks; `false` = LED stays off/quiet), solar/power-independent at the mailbox. If you can see the mailbox from the house, the LED alone completes the build—no radio or wiring required. **Phase 2 (optional signaling, TBD):** detect the `true`/`false` state (or sense the LED) and pass it back to the house via RF or a hardwire short (`on`/`true`), depending on distance; once signaling is implemented, the Linux hub can log events and send notifications.
2. **Garage Door Sensor & Auto-Close** — USB-powered IR/proximity sensor, very dim LED mounted above the garage man-door inside the house. At this stage the spec is strictly **detect**, **report**, and—**if/when close control is implemented**—**auto-close after a configured time** (e.g., 21:00 CT) with safety interlocks. **Opening the garage door is out of scope and is not assumed**; relay/opener actuation, if implemented, is close-only.

## Workspace Layout
- `docs/` — Full design docs, options, wiring diagrams, and mounting checklists:
  - `docs/linux-hub-architecture.md`
  - `docs/mailbox-detector.md`
  - `docs/garage-door-sensor.md`
- `bom/` — Parts checklists (`mailbox-bom.csv`, `garage-bom.csv`)
- `automations/mailbox/` — Self-contained mailbox monitor (`db.py`, `monitor.py`, `setup.py`, config, systemd unit)
- `automations/garage-door/` — Self-contained garage door monitor (`db.py`, `monitor.py`, `setup.py`, config, systemd unit)
- `automations/web/` — Unified local webpage that reads/writes both automation SQLite databases
- `automations/setup.py` — One-shot setup that auto-discovers every immediate subfolder with a `setup.py`
- `linux-hub/` — Pointer only; the webpage moved to `automations/web/`
- `firmware/` — Starter ESP32 sketches for the garage node (`firmware/garage-esp32/garage_node.ino`) and mailbox node (`firmware/mailbox-esp32/mailbox_node.ino`)
- `notes/build-log.md` — Hardware check sheet (opener learn-button color, Wi-Fi signal at mailbox, empty-floor calibration)

## Moving to another computer (`scp`)
Stop running services first so SQLite WAL files flush cleanly, then copy the whole automations folder:

```bash
scp -r ~/home-automation/automations user@ThatLaptop:~/
```

On ThatLaptop:

```bash
cd ~/automations
python3 setup.py
```

That one setup command auto-discovers every immediate subfolder with a `setup.py`, currently `garage-door/`, `mailbox/`, and `web/`. Each subfolder's own `python3 setup.py` still works standalone.

Single-folder option:

```bash
scp -r ~/home-automation/automations/mailbox user@ThatLaptop:~/
scp -r ~/home-automation/automations/garage-door user@ThatLaptop:~/
scp -r ~/home-automation/automations/web user@ThatLaptop:~/
```

Optional faster copy that skips local virtualenvs:

```bash
rsync -a --exclude '.venv' ~/home-automation/automations/ user@ThatLaptop:~/automations/
```

Each folder resolves default paths from its own directory (`Path(__file__).resolve().parent`). `setup.py` creates a local `.venv` (so Debian 13 PEP 668 does not block pip), installs that folder's `requirements.txt`, copies `config.example.env` to `config.env` if missing, initializes SQLite, and prints the start command. Mailbox and garage databases default to `./data/mailbox.db` and `./data/garage.db` inside their folders. Each database uses SQLite WAL mode and `busy_timeout=5000`, with `events`, `device_state`, and `settings` tables. No root is required.

## Unified webpage
The webpage in `automations/web/` monitors both automations from one page. Garage opening is out of scope; close, if/when close control is implemented, is close-only:

```bash
cd automations/web
.venv/bin/python web.py
```

Default DB paths (relative to `automations/web/`):

- `../mailbox/data/mailbox.db`
- `../garage-door/data/garage.db`

The page serves on `WEB_HOST` (default `0.0.0.0`) and `WEB_PORT` (default `8080`) and includes live Mailbox / Garage Door cards, a confirmed Close Garage Door button (close-only, and only if/when close control is implemented), SQLite-backed settings, and a combined event table with All / Mailbox / Garage filters. The page does not open the garage door. Settings saved on the page take effect in the monitors without a restart.

Open `http://<linux-pc>:8080`.

Systemd unit files use clearly labeled placeholder absolute paths, because systemd cannot use relative `Path(__file__)` defaults. Replace those placeholders after copying a folder.

## Tests

```bash
python3 -m unittest discover -s automations/mailbox/tests -v
python3 -m unittest discover -s automations/garage-door/tests -v
python3 -m unittest discover -s automations/web/tests -v
python3 -m unittest discover -s automations/tests -v
```

## First Hardware Checks When Ready to Start
1. **Garage opener:** Check brand and learn-button color (yellow = Security+ 2.0 → use `ratgdo` or spare-remote relay; otherwise dry-contact relay works directly). Close control is optional; if implemented, actuation is close-only and must not open the door.
2. **Mailbox:** Check material (metal vs. plastic), whether the mailbox is visible from the house (Phase 1 LED-only is enough if it is), and—only if Phase 2 signaling is needed—distance to the box and whether RF or a hardwire short is the better path.

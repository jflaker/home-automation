# Unified Linux Hub Architecture (Mailbox + Garage Door)

**Status:** Backburner (planned Dec 25, 2026; software layout updated Dec 26, 2026)  
**Core idea:** Use Jeffrey's existing **Linux computer inside the house** as the central "brains" for data collection, logging, email notifications, scheduled logic, and a single local webpage, while keeping the mailbox power-independent at the curb (40 ft away). Each automation is also a self-contained folder that can be copied to another Linux machine.  
**Garage scope (Dec 26, 2026):** At this stage the garage door automation is strictly **detect**, **report**, and—**if/when close control is implemented**—**auto-close after a configured time** (e.g., 21:00 CT). **Opening the garage door is out of scope and is not assumed.** Relay or opener actuation, if implemented, is **close-only**.  
**Mailbox scope (Dec 26, 2026):** **Phase 1** is a standalone `true`/`false` mail-presence detector at the mailbox (`true` = LED blinks; `false` = LED off/quiet). If the mailbox is visible from the house, the LED alone completes the build. **Phase 2** is optional signaling (TBD): pass that state to the house via RF or a hardwire short (`on`/`true`), depending on distance. Linux hub logging and notifications apply only after Phase 2 signaling is implemented.

---

## 1. House Brains (Existing Linux PC)
- **Local message bus:** `mosquitto` (lightweight MQTT broker, listens on LAN)
- **Portable `automations/` tree** that can be copied with one `scp -r` of that folder:
  - `automations/mailbox/` — mailbox MQTT monitor for Phase 2 signaling (once implemented), own `db.py`, `./data/mailbox.db`
  - `automations/garage-door/` — garage MQTT monitor (detect/report; close-only auto-close only if/when close control is implemented), own `db.py`, `./data/garage.db`
  - `automations/web/` — unified webpage
  - `automations/setup.py` — auto-discovers every immediate subfolder with a `setup.py` (sorted alphabetically) and runs those setups in one shot. Each subfolder's own `python3 setup.py` still works standalone.
  - Each subfolder has `setup.py`, `config.example.env`, `requirements.txt`, a systemd unit, and a README. `python3 setup.py` creates `.venv`, installs modules, copies `config.env`, and initializes SQLite with no root required.
  - Default paths resolve from each folder's own directory (`Path(__file__).resolve().parent`). Python defaults and `config.example.env` use relative paths only, so a folder can be copied to any location.
  - SQLite uses `PRAGMA journal_mode=WAL` and `busy_timeout=5000`.
  - Schema in each DB:
    - `events (id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT NOT NULL, sensor TEXT NOT NULL, value TEXT NOT NULL, note TEXT)`
    - `device_state (sensor TEXT PRIMARY KEY, value TEXT NOT NULL, updated_at TEXT NOT NULL, note TEXT)`
    - `settings (key TEXT PRIMARY KEY, value TEXT NOT NULL, updated_at TEXT NOT NULL)`
  - Mailbox settings seed: `mailbox_email_enabled=1`
  - Garage settings seed (used if/when close control is implemented): `garage_autoclose_enabled=1`, `garage_autoclose_start_hour=21`, `garage_autoclose_end_hour=5`, `garage_autoclose_grace_sec=300`
- **Mailbox monitor:** used after Phase 2 signaling is implemented. Subscribes to `home/mailbox/state` (`present` / `empty`), logs events, upserts `device_state`, and can email on mail arrival when `mailbox_email_enabled` is on. Settings are read from SQLite so webpage changes apply without restart.
- **Garage monitor:** subscribes to `home/garage/state` (`open` / `closed`), logs events, and upserts `device_state`. If/when close control is implemented, it also runs the **21:00–05:00 CT garage auto-close check** (5-minute open grace period, max 1 retry, abort + email alert if still open), publishing close-only `CLOSE` to `home/garage/cmd` and `FAULT_BLINK` to `home/garage/led` if the door stays open. It does not open the garage door.
- **Unified webpage:** `automations/web/web.py` (Flask) on `WEB_HOST` (default `0.0.0.0`) and `WEB_PORT` (default `8080`)
  - Reads/writes both SQLite files. Default paths, resolved relative to `automations/web/`: `../mailbox/data/mailbox.db` and `../garage-door/data/garage.db`
  - One page monitors both automations: live Mailbox and Garage Door status cards from `GET /api/status`
  - Manual **Close Garage Door** (with confirmation) is close-only and applies only if/when close control is implemented; it publishes `CLOSE` to `home/garage/cmd` and logs `manual_close_requested` in the garage DB. The page does not open the garage door.
  - Settings form (`POST /api/settings`) writes mailbox email alerts and, if/when close control is implemented, garage auto-close enable/hours/grace
  - Recent event history from `GET /api/events` with All / Mailbox / Garage filters
  - `automations/web/setup.py` plus `automations/web/home-sensors-web.service` (placeholder absolute paths in the unit file only)
  - `linux-hub/` now only points at `automations/web/`

---

## 2. Mailbox Node (Power-Independent at the Curb)
- **Phase 1 (standalone baseline):** solar/power-independent `true`/`false` detector at the mailbox. `true` blinks the outside LED; `false` leaves the LED off/quiet. If the mailbox is visible from the house, this LED alone completes the build—no radio or wiring required.
- **Power:** 6V 2W mini solar panel + 5V regulator. Phase 2 signaling, if added, may need a small energy buffer for radio bursts:
  - **Battery-free option:** `5F–10F` 5.5V supercapacitor (charges in minutes of sunlight, handles brief radio transmit bursts, zero battery chemistry wear).
  - **Cold-weather rechargeable option:** 1× `LiFePO4` AA (3.2V) with simple solar charge board (works down to freezing and lasts 5+ years).
- **Sensing & Local Indicator:** IR break-beam (or `VL53L0X`) + external high-brightness blinking LED on the house-facing side of the mailbox.
- **Phase 2 (optional signaling, TBD):** detect the `true`/`false` state (or sense the LED) and pass it back to the house via either **RF** or **switching a hardwire to short (`on`/`true`)**, depending on distance to the box. Once signaling is implemented, the Linux hub can log events and send notifications.
- **RF options (Phase 2, pick one if RF is the chosen path):**
  1. **915 MHz LoRa (Best for metal mailbox / longer penetration):**
     - Mailbox: Low-power MCU + `RFM95W` / `SX1262` LoRa board (~$10–$15). Sends a 50 ms packet only when state changes (or heartbeat every 15 min in daylight).
     - House: USB LoRa receiver (or ESP32-LoRa plugged into Linux PC via USB serial) bridges packets straight into Python/MQTT.
  2. **Wi-Fi via ESP32 (Simplest if Wi-Fi reaches the mailbox cleanly):**
     - ESP32 wakes periodically in daylight (or on sensor change), connects to Wi-Fi, publishes `mailbox/state` to `mosquitto` on the Linux PC, and goes back to sleep.
- **Hardwire option (Phase 2):** switch a wire to short (`on`/`true`) when mail is present, if distance makes a wired run practical.

---

## 3. Garage Door Node (USB-Powered, Talks to Linux PC)
- **Garage unit:** $6 ESP32 on a 5V USB wall charger in the garage ceiling outlet:
  - Reads the **IR/proximity sensor** (`E18-D80NK`, 5mm IR break-beam, or `VL53L1X`).
  - Publishes `garage/state` (`open`/`closed`) to the Linux PC over Wi-Fi/MQTT.
  - If/when close control is implemented, subscribes to `garage/cmd` — when the Linux PC publishes close-only `CLOSE` after 21:00 CT, pulses the **5V opto-isolated relay** for 500 ms (or triggers `ratgdo` / spare remote for Security+ 2.0 openers) only to close a door that is known open. Opening the door is out of scope.
- **Very dim LED above the garage man-door:**
  - Either wired directly from the garage ESP32 (one thin 2-conductor wire through the wall) OR driven by a second $6 indoor ESP32 plugged into a USB charger by the man-door, subscribed to `garage/state` over MQTT.

---

## 4. Portability, Moving Between Computers (`scp`), & Extending
Stop running services first so SQLite WAL files flush cleanly, then move the software.

**Move the entire `automations/` folder in one command:**
```bash
scp -r ~/home-automation/automations user@ThatLaptop:~/
# or:
rsync -av --exclude '.venv' ~/home-automation/automations/ user@ThatLaptop:~/automations/
```
On the target computer:
```bash
cd ~/automations && python3 setup.py
```
That creates fresh `.venv`s and downloads all Python modules for every discovered subfolder.

**Move a single automation folder independently:**
```bash
scp -r ~/home-automation/automations/mailbox user@ThatLaptop:~/
cd ~/mailbox && python3 setup.py
```

**Extensibility convention:** any future automation drops into its own self-contained subfolder under `automations/<name>/` with its own `setup.py`, `requirements.txt`, relative paths, and `./data/<name>.db`. `automations/setup.py` discovers it automatically, and the same single `scp -r ~/home-automation/automations ...` command moves it with the rest of the tree.

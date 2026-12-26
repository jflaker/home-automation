# Home DIY Sensors — Build Log & Site Measurements

Fill these in whenever you're ready to start buying/building:

## Garage Opener Check
- **Opener brand & model:** _TBD_
- **Learn-button color:** _TBD_ (Yellow = Security+ 2.0 → `ratgdo` or spare remote; other = dry-contact relay). Close control is optional; if implemented, actuation is close-only and must not open the door.
- **Distance from Linux PC / man-door to garage track:** _TBD_
- **Preferred dim LED resistor / PWM value:** _TBD_

## Mailbox Site Check
- **Mailbox material:** _TBD_ (Metal vs. plastic)
- **Inside dimensions (W × H × D):** _TBD_
- **Visible from the house?** _TBD_ (If yes, Phase 1 LED-only completes the build)
- **Distance from house to mailbox:** _TBD_ (Phase 2 signaling, if needed: RF or hardwire short)
- **Wi-Fi signal (RSSI) inside closed mailbox:** _TBD_ (Phase 2 RF only; if weaker than -80 dBm, use 915 MHz LoRa)
- **Sunlight hours on top of mailbox:** _TBD_

## Log
- **2026-12-25:** Workspace initialized with design docs, BOM CSVs, starter Linux hub daemon (`hub.py`), and ESP32 firmware sketches.
- **2026-12-26:** Split the Linux software into two scp-portable automation folders plus one unified webpage. `automations/mailbox/` and `automations/garage-door/` each have their own `db.py` (WAL SQLite, `events` / `device_state` / `settings`), `monitor.py`, `setup.py`, config, and systemd unit. The webpage moved to `automations/web/` and reads `../mailbox/data/mailbox.db` and `../garage-door/data/garage.db`. `automations/setup.py` auto-discovers every immediate subfolder with a `setup.py` and sets them up in one shot so the whole `automations/` tree can move with a single `scp`.
- **2026-12-26:** Garage door scope clarified: detect, report, and—if/when close control is implemented—auto-close after a configured time (e.g., 21:00). Opening the door is out of scope; relay/opener actuation, if implemented, is close-only.
- **2026-12-26:** Mailbox detector scope clarified into Phase 1 standalone `true`/`false` LED detection (LED alone completes a line-of-sight build) and Phase 2 optional signaling (RF or hardwire short, TBD) before Linux hub logging/notifications.

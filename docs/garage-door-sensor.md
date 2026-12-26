# Garage Door Sensor & Auto-Close After 21:00 (Mini-Computer + Very Dim LED)

**Status:** Backburner (updated Dec 26, 2026)  
**Scope (Dec 26, 2026):** At this stage the garage door automation is strictly **detect**, **report**, and—**if/when close control is implemented**—**auto-close after a configured time** (e.g., 21:00). **Opening the garage door is out of scope and is not assumed.** This spec does not claim or imply that the app can open the garage door. Relay or opener actuation, if implemented, is **close-only**.  
**Design goals:**
- Detect whether the garage door is open using a **proximity sensor** or **infrared detector**
- Report door state (very dim indoor LED, Linux hub logging, and the local webpage)
- Powered by a **5V USB wall plug** in the garage (isolated from opener control wiring; works 24/7)
- Drive a **VERY dim LED** mounted above the garage man-door inside the house
- **If/when close control is implemented:** run on a **mini-computer** with code that checks after a configured time (e.g., **21:00 / 9:00 PM CT**) and **closes the garage door automatically** if left open

---

## Recommended Hardware Stack (~$15–$30)

### 1. Mini-Computer (Pick One)
- **Option A — ESP32 Dev Board (~$5–$8, recommended):** Built-in Wi-Fi (syncs exact local time via NTP for 21:00 CT without needing an RTC coin battery), boots in <1 second, runs C++/Arduino or MicroPython, zero SD card corruption risk if power blinks.
- **Option B — Raspberry Pi Zero 2 W (~$15 + microSD):** Full Linux/Python environment if you want SSH access, logs, or easy integration with scripts later.

### 2. Door-State Sensor (Pick One)
- **Proximity Sensor (Ceiling-Mounted):**
  - **`VL53L1X` (IR Laser Time-of-Flight, up to 4m)** or **`HC-SR04` (Ultrasonic, 5V)** mounted on the garage ceiling directly above where the open garage door panel rests.
  - Door closed → sensor sees the garage floor (~2.2–2.5 m away).
  - Door open → sensor sees the raised door panel (~0.2–0.5 m away).
- **Infrared Detector:**
  - **5mm IR Break-Beam pair** mounted across the upper horizontal door track (beam broken = door open), OR
  - **IR Reflective proximity module (`E18-D80NK` adjustable 3–80 cm industrial IR switch, 5V)** aimed at the open-door track/panel.

### 3. Very Dim Indoor LED (Above Garage Man-Door)
- **5mm diffused red or amber LED** driven from a GPIO pin through a **`4.7 kΩ–10 kΩ` resistor** (or `2.2 kΩ` fixed + `10 kΩ` trimpot).
- With an ESP32 or Pi Zero, you can ALSO use **PWM dimming in code** (e.g., 1–5% duty cycle) so you can fine-tune "very dim" in software without touching resistors—and, if close control is implemented, gently pulse/blink faster if an auto-close attempt fails!

### 4. Auto-Close Actuator (Optional; only if/when close control is implemented; Depends on Opener Type)
Close control is optional at this stage. If it is implemented, actuation is **close-only**: the relay or opener interface must never be used to open the door.
- **Standard dry-contact opener (older / non-Security+ 2.0):**
  - **1× 5V Opto-isolated Single-Channel Relay Module (~$2):** Wire its `COM` and `NO` dry contacts in parallel with the opener's wall-pushbutton terminals. If close control is implemented, code fires a **500 ms momentary pulse** only to close a door that is known open. A wall-button pulse is a toggle on most openers, so it must never be fired when the door is closed (that would open it). Opening remains out of scope. (Because the relay is electrically isolated, the ESP32/Pi runs safely on its own 5V USB plug and never loads down the opener's control line.)
- **Modern LiftMaster/Chamberlain Security+ 2.0 opener (yellow learn button):**
  - Do NOT short the wall-button wires directly. Either:
    1. Use a **`ratgdo`** board (plugs straight into Security+ 2.0 and reads native open/closed state + obstruction beam!). If used, send **close-only** commands; do not send open. OR
    2. Solder the relay's `COM`/`NO` wires across the tiny tactile switch pads inside a spare **$10 wireless garage remote** (or spare Security+ 2.0 wall button) so the relay can issue a **close-only** pulse with rolling-code security intact. A remote/wall-button press is a toggle, so it must be used only to close a door that is known open, never to open the door.

---

## Bill of Materials (~$18–$28)
| Qty | Part | Spec / Notes | Est. Cost |
|---|---|---|---|
| 1 | 5V USB power adapter + cable | 5V 1A–2A USB brick plugged into garage ceiling outlet | $0–$5 |
| 1 | ESP32 DevKit (or Pi Zero 2 W) | Built-in Wi-Fi for NTP time sync (`America/Chicago`) | $6–$15 |
| 1 | Sensor (choose one) | `VL53L1X` ToF IR laser, `HC-SR04` ultrasonic, `E18-D80NK` IR proximity, or 5mm IR break-beam | $3–$8 |
| 1 | 5V 1-Channel Relay Module | Optional; only if/when close control is implemented. Opto-isolated dry contact (or spare $10 remote + relay for Security+ 2.0). Close-only. | $2–$3 |
| 1 | 5mm diffused red/amber LED | Mounted above garage man-door inside the house | $0.25 |
| 1 | `4.7 kΩ` resistor (or `2.2 kΩ` + `10 kΩ` trimpot) | Keeps LED whisper-dim at night (can also PWM-dim via GPIO) | $0.50 |
| — | 22 AWG 2-conductor wire | Runs from garage controller to the dim LED above the man-door | $3–$5 |

---

## Wiring Overview (ESP32 Example)
```text
[5V USB Plug] ---> ESP32 USB Port (powers ESP32 + 5V/3.3V pins)

Sensor (example: VL53L1X I2C on 3.3V):
  VCC ---> 3.3V
  GND ---> GND
  SDA ---> GPIO 21
  SCL ---> GPIO 22

Very Dim Indoor LED (above garage man-door):
  GPIO 25 (PWM) ---> [4.7 kOhm] ---> LED (+) long leg
  GND <----------------------------- LED (-) short leg

Auto-Close Relay Module (optional; only if/when close control is implemented; close-only):
  VCC ---> 5V (VIN)
  GND ---> GND
  IN  ---> GPIO 26
  Relay COM & NO ---> Parallel to opener dry-contact button (or spare remote button pads); pulse only to close a door that is known open
```

---

## Auto-Close Software Logic & Safety Interlocks
This close logic applies **only if/when close control is implemented**. Detect-and-report does not require it. Opening the door is out of scope; any close command is close-only.
1. **Clock Sync:** Sync time via NTP on boot and daily using POSIX TZ string `CST6CDT,M3.2.0,M11.1.0` (`America/Chicago`), so Daylight Saving Time adjusts automatically.
2. **Debounce / Continuous Reading:** Sample the proximity/IR sensor every 2 seconds; require 3 consecutive "OPEN" readings before changing state (eliminates false glitches).
3. **Very Dim LED Indicator:**
   - Door **CLOSED** → LED **OFF**.
   - Door **OPEN** → LED **ON** (steady very dim via resistor + optional low PWM).
4. **After-21:00 Auto-Close Rule:**
   - Active window: **21:00 to 05:00 CT** (configurable).
   - **Grace period:** Door must remain continuously OPEN for **5 minutes** after 21:00 (so walking out at 9:05 PM doesn't immediately trigger a close).
   - **Close pulse:** Trigger relay for **500 ms** (`HIGH` → delay 500 ms → `LOW`), then wait **30 seconds** for door travel.
   - **Verification & Safety Abort:** Re-check sensor after 30 seconds:
     - If **CLOSED** → done, LED turns off.
     - If still **OPEN** (e.g., opener's built-in photo-eye safety beam detected a car bumper or object) → retry at most **once** after 60 seconds; if still open, **STOP retrying** (never loop endlessly!) and switch the indoor LED to a slow dim blink so you know it needs a look.
5. **Power-Loss Safety:** On boot after a power outage, **never** pulse the relay immediately — wait for valid NTP time sync AND normal grace period first.
6. **Note on Physical Safety:** Always rely on the garage door opener's factory lower photo-eye safety beam and force-reverse sensor as the primary crush protection. If close control is implemented, the relay issues a **close-only** command and must not open the door.

---

## Quick Verification Checklist (When Ready to Build)
1. Check opener model / learn-button color first (yellow learn button = Security+ 2.0 → use `ratgdo` or spare-remote relay). Close control is optional; if implemented, actuation is close-only.
2. Bench-test NTP time sync + sensor distance threshold + LED dimness at night before mounting.
3. If close control is implemented, test the 500 ms close-only relay pulse with the garage door open and verify the safety beam still reverses the door normally. Never pulse to open the door.

---

## Indoor Placement Note (Added Dec 25, 2026)
- **Mount the mini-computer inside the house** (near/above the garage man-door, climate-controlled and protected from garage heat, cold, and humidity).
- **Wiring advantage:** The very dim LED mounts right at the indoor unit (short/zero wire run), and a single low-voltage cable (e.g., Cat5e or 4–6 conductor thermostat wire) runs through the wall into the garage for the sensor and, if close control is implemented, the close-only auto-close relay.
- **Sensor selection for longer cable runs (10–40 ft):** Avoid raw I2C (`VL53L1X`) over long wires (I2C degrades past ~3 ft without buffers). Instead, use a simple digital/switch-output sensor that handles long Cat5e runs effortlessly:
  - **`E18-D80NK`** adjustable IR proximity sensor (5V, open-collector NPN output), OR
  - **5mm IR break-beam pair** (5V, open-collector NPN output), OR
  - **Heavy-duty SPDT garage track reed switch**.

---

## Linux Hub Software & Portability Spec (Updated Dec 26, 2026)
The garage Linux software lives in `automations/garage-door/`, a self-contained folder that can be copied with `scp -r`. It stores SQLite WAL data in `./data/garage.db`, including events, current door state, and the 21:00–05:00 auto-close settings used if/when close control is implemented. Running `python3 setup.py` creates a local `.venv` and installs the required Python modules. Garage status is reported on the unified webpage in `automations/web/`. Manual close and auto-close settings apply only if/when close control is implemented; opening the garage door is out of scope. The whole `automations/` tree, or `automations/garage-door/` by itself, can move to another Linux computer with `scp -r`.

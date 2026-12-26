# US Mail Box Mail Detector (Strictly Solar, Self-Contained)

**Status:** Backburner (updated Dec 26, 2026)  
**Scope (Dec 26, 2026):** Two layers, so this works for Jeffrey's line-of-sight box and for other DIYers at longer distances.

## Phase 1 (standalone baseline)
Strictly a **`true`/`false` mail-presence detector**:
- **`true`** = outside LED blinks
- **`false`** = LED stays off/quiet
- Solar / power-independent at the mailbox
- If you can see the mailbox from the house, the LED alone completes the build — **no radio or wiring required**

**Phase 1 design goals:**
- 100% self-contained on/inside the mailbox
- Strictly solar-powered — **no battery**, no charging circuit, no cold/heat battery maintenance
- Daylight-only operation (shuts off automatically after dark)
- **No door switch** — directly senses mail sitting inside the black mailbox
- **Alert:** Single high-brightness blinking LED mounted outside on the house-facing side of the mailbox

## Phase 2 (foreseeable improvement — optional signaling, TBD)
Detect the **`true`/`false`** state (or sense the LED) and pass it back to the house via either **RF** or **switching a hardwire to short (`on`/`true`)**, depending on distance to the box. Once signaling is implemented, the Linux hub can log events and send notifications.

---

## Recommended Build: Zero-Code IR Break-Beam + Self-Blinking LED (Phase 1)

A low horizontal IR break-beam (~¼" above the mailbox floor) is the cleanest zero-code sensor for a black mailbox: any envelope, magazine, dark/kraft mailer, or padded package resting on the floor breaks the beam regardless of color or reflectivity.

### Power Budget (Why a 2W Panel Matters)
- IR Emitter LED (5V): ~15–20 mA
- IR Receiver + pull-up: ~2–5 mA
- Self-blinking high-brightness LED (average, ~50% duty cycle): ~10 mA
- **Total peak draw:** ~30–35 mA at 5V (~0.18 W)
- A **6V 2W solar panel** (~330 mA peak in full sun) provides ~10× headroom so the circuit still runs reliably on overcast Arkansas winter days.

### Bill of Materials (~$15–$20)
| Qty | Part | Spec / Notes | Est. Cost |
|---|---|---|---|
| 1 | Mini epoxy solar panel | 6V, 2W (~110mm × 60mm), weatherproof epoxy-coated | $5–$7 |
| 1 | 5V mini buck regulator | DC-DC step-down (e.g., Mini360 or MP1584EN, set to 5.0V before wiring; or `L7805` / `AMS1117-5.0` if simpler) | $1–$2 |
| 1 | Electrolytic capacitor | `1000 µF`, 10V or 16V (buffers brief shadows / cloud flickers) | $0.50 |
| 1 | 5mm IR break-beam sensor pair | 5V emitter + 3-wire open-collector receiver (e.g., Adafruit #2168 or generic 5mm IR break-beam; ~20" range) | $2–$4 |
| 1 | NPN transistor | `2N2222` or `2N3904` | $0.25 |
| 1 | `10 kΩ` resistor | 1/4W (receiver signal pull-up) | $0.10 |
| 1 | `1 kΩ` resistor | 1/4W (transistor base current limiter) | $0.10 |
| 1 | `180 Ω` resistor | 1/4W (LED current limiter; use `150 Ω` for slightly brighter) | $0.10 |
| 1 | Self-blinking 5mm LED | Water-clear, ultra-bright red or amber (10,000+ mcd, ~1.5–2 Hz flash) | $0.50 |
| — | Weatherproofing & mount | Clear outdoor RTV silicone, 1/2" black heat-shrink tubing (LED sun hood), small plastic pill bottle / project box for regulator & transistor | $2–$3 |

---

### Wiring Diagram (Zero Code)
```text
[6V 2W Solar Panel] ---> [5V Buck Regulator] ---+---> +5V Rail
                                                |
                                           [1000 uF Cap]  (+ to +5V, - to GND)
                                                |
                                               GND

IR Emitter (2 wires):
  Red   ---> +5V
  Black ---> GND

IR Receiver (3 wires, open-collector NPN):
  Red          ---> +5V
  Black        ---> GND
  White/Yellow ---> (Node S)
                      +-- [10 kOhm] ---> +5V
                      +-- [1 kOhm]  ---> Base (B) of 2N2222

2N2222 NPN Transistor (flat face toward you: E - B - C):
  Emitter   (E) ---> GND
  Collector (C) ---> LED Cathode (-, short leg / flat edge)

Blinking LED:
  Anode (+, long leg) ---> [180 Ohm] ---> +5V
```

### Logic Verification
- **Empty mailbox (daylight):** IR beam hits receiver → receiver pulls Node S to `GND` (~0V) → `2N2222` Base is 0V → transistor OFF → **LED OFF**.
- **Mail inside (daylight):** Mail blocks beam → receiver releases Node S → `10 kΩ` pulls Base HIGH through `1 kΩ` → transistor ON → **LED BLINKS** at the house.
- **After dark:** Solar panel drops to 0V → entire circuit is **OFF** until sunrise.

*(Optional dual-beam upgrade: if short letters sometimes get shoved way to the back, add a second IR break-beam pair and wire both receiver Signal lines into two separate `2N2222` transistors with their Collectors tied together to the LED cathode — wired-OR so breaking EITHER beam blinks the LED!)*

---

### Physical Mounting & Weatherproofing
1. **Solar panel:** Clean top of mailbox with isopropyl alcohol. Mount flat on top with outdoor clear RTV silicone. Route wires through a small drilled hole near the back top edge, sealed with RTV (add a small drip loop inside).
2. **IR break-beam alignment:** Mount emitter and receiver directly opposite each other on the inside left/right walls, about **¼ inch above the floor** and roughly **1/3 of the way back from the door** (where letters naturally land). Use small L-brackets, hot glue, or silicone so they stay flush against the walls and don't get snagged by packages.
3. **External blinking LED:** Drill one **5mm hole** on the **house-facing side** of the mailbox. Push the LED through from inside, seal the back with RTV silicone, and slip a **½-inch piece of black heat-shrink tubing** (or a short black rubber grommet) over the tip as a sun hood so the red/amber blink pops clearly in direct sunlight at 40 feet.
4. **Electronics protection:** Tuck the 5V regulator, capacitor, transistor, and resistors inside a small sealed pill bottle or heat-shrink sleeve taped/glued up under the roof of the mailbox so moisture and condensation stay off the connections.

### Bench Test Checklist (Before Mounting)
1. Adjust buck converter output to **5.0V** using a multimeter under a bright lamp or sunlight BEFORE connecting the IR sensors.
2. Connect IR emitter & receiver; verify receiver Signal reads **~0V** when aligned and **~5V** when you slip a piece of paper between them.
3. Connect transistor + blinking LED; verify LED stays off when clear and blinks cleanly when a single envelope breaks the beam.
4. Test under shade / overcast sky to confirm the 2W panel holds ~5V while blinking.

---

## Alternative Sensor Option (If Overhead Sensing Is Preferred Later)
If you ever want zero hardware near the floor (so big boxes can never bump the side-wall sensors):
- Replace the break-beam pair with a **`VL53L0X` IR Time-of-Flight laser** mounted on the ceiling pointing down at the black floor + an **`ATtiny85`** or **`Arduino Nano`** running straight off the regulated solar 5V rail (no sleep code needed).
- Empty floor baseline is calibrated once (e.g., `180 mm`); any reading `< baseline - 5 mm` turns on the blinking LED.

---

## Linux Hub Software & Portability Spec (Updated Dec 26, 2026)
Phase 1 does not need the Linux hub. After Phase 2 signaling is implemented, the mailbox Linux software lives in `automations/mailbox/`, a self-contained folder that can be copied with `scp -r`. It stores SQLite WAL data in `./data/mailbox.db`. Running `python3 setup.py` creates a local `.venv` and installs the required Python modules. Mailbox status and email-alert settings are monitored and configured from the unified webpage in `automations/web/`. The whole `automations/` tree, or `automations/mailbox/` by itself, can move to another Linux computer with `scp -r`.

# Pico 2 W Internet Clock & Weather (16x2 LCD)

MicroPython firmware for a **Raspberry Pi Pico 2 W** wired directly to a standard **16x2 HD44780 (`1602A`) character LCD** in 4-bit parallel mode—no I2C backpack or extra driver IC required.

- **Time & Date:** Synced over Wi-Fi via NTP, with automatic local timezone & DST offset from Open-Meteo. Centered on Row 0 using Java `DateTimeFormatter`-style patterns (`TIME_FORMAT`, `DATE_FORMAT`).
- **Day-Outline Weather:** Polls [Open-Meteo](https://open-meteo.com/) every 10 minutes (free, no API key required) and cycles Row 1 through:
  1. Daily **High / Low** + 3 time-window weather icons (Morning `5–10am`, Mid-afternoon `10am–3pm`, Late-afternoon `3–8pm`), prioritizing precipitation so commute rain/snow/storms are never hidden
  2. Formatted **Date**
  3. **Sunrise / Sunset** times (`^7:12a  v4:31p`)
- **Zero external dependencies:** Uses only MicroPython built-in modules (`machine`, `network`, `ntptime`, `socket`, `ssl`, `json`).

---

## Breadboard Wiring (4-Bit Mode)

> **Important:** Tie LCD pin `RW` (Pin 5) directly to **`GND`**. This keeps the 5 V LCD in write-only mode so it cannot drive 5 V back into the Pico 2 W's 3.3 V GPIO pins.

| LCD Pin | Name | Connect To | Notes |
|---|---|---|---|
| 1 | `VSS` | `GND` | Ground rail |
| 2 | `VDD` | `VBUS` (Pico Pin 40) | 5 V USB power |
| 3 | `V0` | `10 kΩ` pot wiper *(or resistor divider)* | Contrast (~0.3–0.8 V; divider: `10 kΩ` to `3V3`, `1 kΩ–2.2 kΩ` to `GND`) |
| 4 | `RS` | `GP16` (Pico Pin 21) | Register select |
| 5 | `RW` | **`GND`** | Must tie to `GND` |
| 6 | `E` | `GP17` (Pico Pin 22) | Enable strobe |
| 7–10 | `D0`–`D3` | *(unconnected)* | Unused in 4-bit mode |
| 11 | `D4` | `GP18` (Pico Pin 24) | Data bit 4 |
| 12 | `D5` | `GP19` (Pico Pin 25) | Data bit 5 |
| 13 | `D6` | `GP20` (Pico Pin 26) | Data bit 6 |
| 14 | `D7` | `GP21` (Pico Pin 27) | Data bit 7 |
| 15 | `A` | `220 Ω` → `VBUS` | Backlight anode |
| 16 | `K` | `GND` | Backlight cathode |

*Optional pushbutton:* Connect a momentary switch between **`GP15` (Pico Pin 20)** and **`GND`** to manually advance the weather line on Row 1.

---

## Setup & Deployment

### 1. Flash MicroPython on the Pico 2 W
1. Download the latest **Raspberry Pi Pico 2 W** `.uf2` firmware from [micropython.org/download/RPI_PICO2_W](https://micropython.org/download/RPI_PICO2_W/).
2. Hold the **BOOTSEL** button while plugging the Pico 2 W into USB, then copy the `.uf2` file onto the `RP2350` drive.

### 2. Test the LCD Wiring First
Upload `lcd1602.py` and `test_lcd.py` (using **Thonny** or **`mpremote`**) and run `test_lcd.py`:

```bash
mpremote cp lcd1602.py :lcd1602.py
mpremote cp test_lcd.py :test_lcd.py
mpremote run test_lcd.py
```

You should see `Pico 2 W Clock` / `LCD 4-bit OK!`, followed by the 8 custom icons on Row 0 and an incrementing uptime counter on Row 1.

### 3. Configure & Run the Clock
1. Copy the template config and add your Wi-Fi credentials and latitude/longitude:
   ```bash
   cp config.example.py config.py
   ```
2. Upload all runtime files to the Pico 2 W:
   ```bash
   mpremote cp lcd1602.py :lcd1602.py
   mpremote cp dtformat.py :dtformat.py
   mpremote cp weather.py :weather.py
   mpremote cp config.py :config.py
   mpremote cp main.py :main.py
   mpremote reset
   ```
   *(Because `main.py` runs automatically on boot, the clock will start up whenever the Pico 2 W is powered.)*

---

## Troubleshooting

- **Backlight is on, screen is blank or all white boxes:** Adjust `V0` contrast voltage. With a resistor divider, try lowering the `GND`-side resistor (`470 Ω`–`1.5 kΩ`) until crisp characters appear.
- **Garbled characters:** Double-check `D4–D7` (`GP18–GP21`), `RS` (`GP16`), `E` (`GP17`), and confirm `RW` is grounded.
- **Clock shows wrong offset before weather loads:** Update `FALLBACK_UTC_OFFSET_S` in `config.py`; once the first Open-Meteo fetch completes, `utc_offset_seconds` takes over automatically (including DST).

---

## Running Unit Tests (on Host)

Formatting and HTTP parsing helpers can be verified on your host machine with CPython:

```bash
python3 -m unittest discover -s tests -v
```

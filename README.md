# Pico 2 W Internet Clock & Weather

Nightstand Internet clock and day-outline weather appliance built with a **Raspberry Pi Pico 2 W** and zero-dependency **MicroPython**.

- **Active Phase (Phase 2 — Breadboard & UI):** **3.12" Blue Monochrome `SSD1322` (`256×64`) SPI OLED** displaying time, date, sunrise/sunset, daily high/low, and 3 commute-period weather icons simultaneously with 16-level grayscale, night dimming, and pixel-shift protection.
- **Legacy Fallback (Phase 1):** Original **16×2 HD44780 (`1602A`) character LCD** remains supported by setting `DISPLAY_TYPE = "lcd1602"` in `config.py`.

See [ARCHITECTURE.md](ARCHITECTURE.md) for the full project context, display selection rationale, UI design, and pinout allocation.

## Features

- **Time & Date:** Synced over Wi-Fi via NTP, with automatic local timezone & DST offset from Open-Meteo. Configurable with Java `DateTimeFormatter`-style patterns (`TIME_FORMAT`, `DATE_FORMAT`, `BLINK_COLON`).
- **Simultaneous Weather Dashboard:** Polls [Open-Meteo](https://open-meteo.com/) every 10 minutes (free, no API key required) and renders:
  - Large rounded 7-segment clock with jitter-free blinking colon and `AM`/`PM` badge
  - **Sunrise / Sunset** times with horizon icons
  - Formatted **Date**
  - Daily **High / Low** temperatures with `▲` / `▼` indicators
  - **3 commute-window weather icons** (`5–10am`, `10am–3pm`, `3–8pm`, configurable via `PERIOD_HOURS`), prioritizing precipitation so rain/snow/storms are never hidden
- **OLED Safeguards:** Hardware contrast/master-current **auto night dimming** (`NIGHT_START_HOUR`–`NIGHT_END_HOUR`) and subtle periodic **3×3 px pixel shifting** (`PIXEL_SHIFT_INTERVAL_S`) to protect the blue OLED.
- **Controls (`GP15` button to `GND`):**
  - **Short press:** Cycles brightness mode (`Auto → High → Med → Low → Night`) with a brief HUD pill.
  - **Long press (`≥ 0.8 s`):** Forces an immediate NTP + weather refresh.
- **Zero external dependencies:** Uses only MicroPython built-in modules (`machine`, `framebuf`, `network`, `ntptime`, `socket`, `ssl`, `json`).

---

## Phase 2 Breadboard Wiring (3.12" `SSD1322` `256×64` OLED, 4-Wire `SPI0`)

> **Important:** Power the `SSD1322` module from **`3V3` (Pin 36)**—not `VBUS` (5 V). Add a **`100 nF` ceramic** and a **`10–100 µF` electrolytic** capacitor across `VCC`/`GND` close to the OLED header for clean power delivery during bright frames.

| OLED Pin (Silkscreen) | Function | Connect To (Pico 2 W) | Notes |
|---|---|---|---|
| 1 `GND` | Ground | `GND` (Pin 38) | Common ground |
| 2 `VCC` | 3.3 V Power | `3V3` (Pin 36) | Add `100 nF` + `10–100 µF` rail decoupling |
| 3 `SCL` | `SPI0` Clock (`SCK`) | `GP18` (Pin 24) | Module labels SPI clock `SCL` |
| 4 `SDA` | `SPI0` Data (`MOSI`) | `GP19` (Pin 25) | Module labels SPI MOSI `SDA` |
| 5 `RES` | Reset (active low) | `GP20` (Pin 26) | Hardware reset |
| 6 `DC` | Data / Command | `GP21` (Pin 27) | `0` = command, `1` = RAM data |
| 7 `CS` | Chip Select | `GP17` (Pin 22) | Active-low `SPI0` CS |

*Optional pushbuttons:*
- Connect a momentary switch between **`GP15` (Pin 20)** and **`GND`** (short press cycles brightness, long press refreshes).
- Optional second button between **`GP14` (Pin 19)** and **`GND`** (set `PIN_BUTTON_2 = 14` in `config.py`) for dedicated manual refresh.

---

## Setup & Deployment

### 1. Flash MicroPython on the Pico 2 W
1. Download the latest **Raspberry Pi Pico 2 W** `.uf2` firmware from [micropython.org/download/RPI_PICO2_W](https://micropython.org/download/RPI_PICO2_W/).
2. Hold **BOOTSEL** while plugging the Pico 2 W into USB, then copy the `.uf2` file onto the `RP2350` drive.

### 2. Test the OLED Wiring First
Upload the OLED driver, UI module, and standalone bring-up script (using **`mpremote`** or **Thonny**) and run `test_oled.py`:

```bash
mpremote cp dtformat.py :dtformat.py
mpremote cp weather.py :weather.py
mpremote cp ssd1322.py :ssd1322.py
mpremote cp oled_ui.py :oled_ui.py
mpremote cp test_oled.py :test_oled.py
mpremote run test_oled.py
```

`test_oled.py` runs three stages:
1. Full `256×64` border with bright corner ticks, `"SSD1322 256x64 SPI OK"`, and a 16-level (`0..15`) grayscale ramp bar.
2. Weather and sunrise/sunset grayscale icon gallery.
3. Live mock clock dashboard cycling through `High → Med → Low → Night` brightness presets.

### 3. Configure & Run the Clock
1. Copy the template config (if you don't already have a `config.py`) and add your Wi-Fi credentials and latitude/longitude:
   ```bash
   cp config.example.py config.py
   ```
   *(Existing Phase 1 `config.py` files continue working automatically—`main.py` defaults to `DISPLAY_TYPE = "ssd1322"` with the `GP17–GP21` pinout.)*
2. Upload all runtime files to the Pico 2 W:
   ```bash
   mpremote cp dtformat.py :dtformat.py
   mpremote cp weather.py :weather.py
   mpremote cp ssd1322.py :ssd1322.py
   mpremote cp oled_ui.py :oled_ui.py
   mpremote cp config.py :config.py
   mpremote cp main.py :main.py
   mpremote reset
   ```

---

## Troubleshooting

- **Screen stays completely dark:** Verify `VCC` is connected to `3V3` (Pin 36) and `GND` to Pin 38, check `CS`/`DC`/`RES`/`SCL`/`SDA` wiring, and confirm your module's rear jumper resistors (`BS0`/`BS1` or similar) are configured for **4-wire SPI** (usually factory default).
- **Upside down:** Set `OLED_ROTATE_180 = True` in `config.py`.
- **Left/right edge shifted or noisy vertical stripe:** Check that all jumper wires are seated firmly; try a shorter wire run or lower `OLED_SPI_BAUDRATE` to `2000000`.
- **Flicker or reset on bright frames:** Add `100 nF` + `10–100 µF` decoupling capacitors across OLED `VCC` and `GND`.
- **Clock shows wrong offset before weather loads:** Update `FALLBACK_UTC_OFFSET_S` in `config.py`; once the first Open-Meteo fetch completes, `utc_offset_seconds` takes over automatically (including DST).

---

## Legacy Phase 1 Reference (16×2 `1602A` LCD, 4-Bit Mode)

To run the original 16×2 LCD prototype, set `DISPLAY_TYPE = "lcd1602"` in `config.py`, also upload `lcd1602.py`, and use this wiring:

| LCD Pin | Name | Connect To | Notes |
|---|---|---|---|
| 1 | `VSS` | `GND` | Ground rail |
| 2 | `VDD` | `VBUS` (Pin 40) | 5 V USB power |
| 3 | `V0` | `10 kΩ` pot wiper *(or divider)* | Contrast (~0.3–0.8 V) |
| 4 | `RS` | `GP16` (Pin 21) | Register select |
| 5 | `RW` | **`GND`** | Must tie to `GND` (write-only protects 3.3 V GPIOs) |
| 6 | `E` | `GP17` (Pin 22) | Enable strobe |
| 11–14 | `D4`–`D7` | `GP18`–`GP21` | 4-bit data bus |
| 15–16 | `A` / `K` | `220 Ω` → `VBUS` / `GND` | Backlight |

Test standalone with `mpremote cp lcd1602.py :lcd1602.py && mpremote run test_lcd.py`.

---

## Running Unit Tests (on Host)

Formatting, HTTP parsing, OLED canvas packing, brightness/pixel-shift logic, and `SSD1322` SPI command sequences can be verified on your host machine with CPython:

```bash
python3 -m unittest discover -s tests -v
```

---
description: Project context, settled hardware/UI decisions, and MicroPython guardrails for the Pico 2 W nightstand clock & weather appliance.
---

# Pico Clock — Agent Context & Decision History

## Project Overview & Current Phase
- **Goal:** Wi-Fi-connected nightstand Internet clock and day-outline weather appliance readable from across a bedroom.
- **Phase 1 (Completed — Legacy Fallback):** Proved Wi-Fi, NTP, Open-Meteo fetching, and formatting on a **Raspberry Pi Pico 2 W** + **16×2 HD44780 (`1602A`) LCD** (selectable via `DISPLAY_TYPE = "lcd1602"`).
- **Phase 2 (Current — Breadboard & UI):** Upgraded to a **3.12" Blue Monochrome OLED (`SSD1322`, `256×64`, 16-level grayscale, 4-wire `SPI0`)** displaying clock, date, sunrise/sunset, daily Hi/Lo, and 3 period weather icons simultaneously (`ssd1322.py`, `oled_ui.py`, `test_oled.py`).
- **Phase 3 (Final — Enclosure & Layout):** Design a durable nightstand enclosure (e.g., with a flush smoked/tinted acrylic front faceplate) and, if warranted, a custom carrier PCB.

See `ARCHITECTURE.md` and `README.md` for full wiring tables, specs, and deployment steps.

## Settled Decisions
- **MCU:** Stick with **Raspberry Pi Pico 2 W** (`RP2350`, 3.3 V logic, 2.4 GHz Wi-Fi). Do not propose switching to ESP32-S3 or all-in-one AMOLED boards unless asked.
- **Firmware Stack:** Zero-dependency **MicroPython** (no `typing` imports, no external `pip`/`mip` dependencies). Keep pure domain/UI modules (`dtformat.py`, `weather.py`, `oled_ui.py`) and drivers (`ssd1322.py`) free of top-level `machine`/`network` imports so host CPython unit tests run cleanly.
- **Target Display Choice:** **3.12" Blue Monochrome `SSD1322` (`256×64`, 4-wire SPI default, 3.3 V native)** — `100.50 × 33.50 mm` PCB, `76.78 × 19.18 mm` active area, 7-pin 2.54 mm header (`GND, VCC, SCL, SDA, RES, DC, CS`). Chosen for across-the-room nightstand legibility, true pitch-black contrast (zero backlight bleed vs. `1602A`), and blue monochrome aesthetic.
- **UI & Weather Requirements:**
  - Configurable date/time using Java `DateTimeFormatter`-style patterns (`dtformat.py`: `TIME_FORMAT`, `DATE_FORMAT`, `BLINK_COLON`).
  - Time synced via NTP (`ntptime`) + automatic timezone/DST from Open-Meteo `utc_offset_seconds` (`timezone=auto`).
  - Day's weather outline from Open-Meteo (free, no API key): daily **High / Low**, **3 commute-window weather icons** (`5–10am`, `10am–3pm`, `3–8pm`, configurable via `PERIOD_HOURS`), and **Sunrise / Sunset**.
  - Period aggregation (`weather.summarize_period_codes`): precipitation overrides dry hours (`Thunderstorm > Snow/Freezing > Rain/Drizzle/Showers`); dry windows pick the most common sky icon (`Sun`, `Partly Cloudy`, `Cloud/Fog`), breaking ties toward cloudier.
- **Planned Phase 2 Pinout & OLED Safeguards:**
  - `SPI0`: `CS=GP17`, `SCL/SCK=GP18`, `SDA/MOSI=GP19`, `RES=GP20`, `DC=GP21`, `VCC=3V3` (with rail decoupling caps), `GND=GND`.
  - Expansion: `I2C0` (`GP4/GP5`) reserved for optional `BH1750` light sensor or `SHT40`/`BME280` indoor sensor; buttons on `GP14/GP15`.
  - Include `SSD1322` hardware contrast/master-current night dimming and subtle periodic pixel-shifting to mitigate blue OLED burn-in.
- **Explicitly Deferred / Out of Scope:**
  - Voice / AI assistant features (`INMP441` I2S mic, Core 1 wake-word, off-device LLM audio relay) are skipped for now; keep focus on display, UI, and enclosure.
  - `0.96" SSD1306` OLEDs are too small for across-the-room nightstand reading and are only considered for a separate small desk project.

## Repository Guardrails & Verification
- **Secrets:** Never commit, overwrite, or print `config.py` (contains local Wi-Fi credentials and is gitignored). Add new settings to `config.example.py` and read them in `main.py` with `getattr` defaults so existing `config.py` files remain compatible.
- **Keep docs current:** Update `ARCHITECTURE.md` and `AGENTS.md` whenever major hardware, pinout, or architecture decisions change.
- **Verification commands:**
  - `python3 -m py_compile dtformat.py lcd1602.py ssd1322.py oled_ui.py config.example.py weather.py test_lcd.py test_oled.py main.py tests/test_formatting.py tests/test_oled_ui.py`
  - `python3 -m unittest discover -s tests -v`

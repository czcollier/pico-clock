# Project Context & Architecture

## 1. Project Context & Goals

**Pico Clock** is a Wi-Fi-connected nightstand clock and day-outline weather appliance built around a **Raspberry Pi Pico 2 W (RP2350)** running zero-dependency **MicroPython**.

- **Primary use case:** Placed on a nightstand and readable at a glance from across a bedroom, day or night.
- **Core purpose:** Show the current time, date, daily high/low temperatures, sunrise/sunset times, and a 3-period weather summary (morning, mid-afternoon, late-afternoon) so you know what jacket or umbrella you need before heading out.
- **Iterative build plan:**
  1. **Phase 1 (Completed — Breadboard Prototype):** Proved Wi-Fi, NTP sync, Open-Meteo fetching, period aggregation, and formatting on a 16×2 HD44780 (`1602A`) character LCD (kept as fallback via `DISPLAY_TYPE = "lcd1602"`).
  2. **Phase 2 (Current — Target Display Breadboard & UI):** **3.12" Blue Monochrome `SSD1322` (`256×64`) OLED** over 4-wire `SPI0`, rendering all clock, date, sun, and 3-period weather info simultaneously with 16-level grayscale, night dimming, and pixel-shift protection.
  3. **Phase 3 (Enclosure & Layout):** Design a durable, attractive nightstand enclosure (e.g., with a flush smoked/tinted acrylic front faceplate), adding a custom carrier PCB if warranted by connector clearances and mounting geometry.

---

## 2. Hardware & Display Decisions

| Decision | Choice | Rationale |
|---|---|---|
| **Microcontroller** | **Raspberry Pi Pico 2 W** (RP2350, 520 KB SRAM, 2.4 GHz Wi-Fi, 3.3 V logic) | Plenty of SRAM for full `256×64` 4-bit grayscale framebuffers (8 KB) and TLS/JSON parsing; clean MicroPython ecosystem; keeps the project on a single standard MCU platform. |
| **Phase 1 Display (Current)** | **16×2 `1602A` HD44780 LCD** (4-bit write-only parallel, `RW` tied to `GND`) | Already on hand; validates all networking, timekeeping, and weather aggregation immediately. Suffers from STN backlight bleed in a dark room and requires cycling Row 1 views due to 16×2 character limits. |
| **Phase 2 Target Display (Selected)** | **3.12" Blue Monochrome OLED (`SSD1322`, `256×64`, 16-level grayscale, 4-wire SPI default, 3.3 V)** | True pitch-black background with zero backlight bleed; wide `76.78 × 19.18 mm` active area on a `100.50 × 33.50 mm` PCB for easy across-the-room legibility; matches blue monochrome aesthetic; native 3.3 V SPI connects directly to Pico 2 W without level shifting. |
| **Rejected / Alternate Displays** | **0.96" `SSD1306` (`128×64`, I2C)** | Active area (`21.74 × 10.86 mm`) is too small to read across a bedroom; kept only as an option for a future secondary desk gadget. |
| | **1.5"–1.69" Color OLED (`SSD1351` / `SSD1333`)** | Vivid color, but too small for across-the-room nightstand reading. |
| | **Smartwatch-class QSPI AMOLEDs (`1.91"` / `2.41"`)** | Sold primarily as all-in-one ESP32-S3 boards rather than standalone Pico 2 W SPI breakouts; excluded because we are sticking with the Pico 2 W. |
| | **1.9"–2.8" Color IPS (`ST7789`)** | Higher PPI color option, but transmissive IPS still leaks dark-gray backlight glow in a dark bedroom compared to self-emissive OLED. |
| **Wiring & Enclosure Path** | **7-pin 2.54 mm header** (`GND, VCC, SCL, SDA, RES, DC, CS`) | Breadboard with jumper wires or a short **10–15 cm 7-wire ribbon**. For a slim no-PCB enclosure, use a right-angle 2.54 mm or 7-pin JST-XH connector; for a custom carrier PCB, mate straight pins into a 7-pin female header with corner standoffs. A thin **smoked/tinted acrylic** front panel hides the display frame and bezel. |

---

## 3. Information & UI Requirements

1. **Date & Time (Configurable):**
   - Formatted with Java `DateTimeFormatter`-style pattern strings (`TIME_FORMAT`, `DATE_FORMAT`, `BLINK_COLON`) implemented in `dtformat.py`.
   - Local time is maintained via UTC NTP sync (`ntptime`) combined with `utc_offset_seconds` returned by Open-Meteo (`timezone=auto`), handling DST transitions automatically (`FALLBACK_UTC_OFFSET_S` is used before the first weather fetch).
2. **Day's Weather Outline (Commute & Jacket Planning):**
   - Daily **High / Low** temperatures (`daily.temperature_2m_max`, `daily.temperature_2m_min`).
   - **Three time-window weather icons** configured by `PERIOD_HOURS` (defaulting to Morning `5–10am`, Mid-afternoon `10am–3pm`, Late-afternoon `3–8pm`), derived from Open-Meteo `hourly.weather_code`.
   - **Period Aggregation Rule (`weather.summarize_period_codes`):** Precipitation overrides dry hours so a brief shower or storm during a commute window is never hidden by clear hours (`Thunderstorm > Snow/Freezing > Rain/Drizzle/Showers`). Dry windows select the most common sky condition (`Sun`, `Partly Cloudy`, `Cloud/Fog`), breaking ties toward cloudier.
3. **Sunrise & Sunset Times:**
   - Parsed from Open-Meteo `daily.sunrise` and `daily.sunset`.
4. **Display Mapping (Phase 1 vs. Phase 2):**
   - **Phase 1 (`1602A` 16×2 LCD):** Row 0 shows centered time; Row 1 cycles (via `DISPLAY_CYCLE_S` timer or `GP15` pushbutton) between `H/L  icon1 icon2 icon3`, formatted date, and `^sunrise  vsunset`.
   - **Phase 2 (`SSD1322` 256×64 OLED):** All elements render simultaneously—large crisp clock digits on one side/zone, date, sunrise/sunset, daily Hi/Lo, and the 3 labeled commute period icons using 16-level grayscale hierarchy.
5. **Planned OLED Safeguards (Phase 2):**
   - **Night dimming:** Use `SSD1322` hardware contrast / master current registers over SPI to dim aggressively in a dark bedroom (by schedule and/or an ambient light sensor such as a `BH1750` or LDR).
   - **Burn-in mitigation:** Subtle periodic 1–2 px coordinate shift on static elements and dimmed night brightness to preserve blue OLED uniformity.

---

## 4. Software Architecture & Data Flow

The codebase separates **display-agnostic, host-testable domain logic** from **MicroPython hardware drivers**:

```text
  Wi-Fi (NTP + Open-Meteo HTTPS)
               │
               ▼
  ┌─────────────────────────┐     ┌──────────────────────────────┐
  │  weather.py             │────▶│  dtformat.py                 │
  │  - HTTP/chunked JSON    │     │  - Java DateTimeFormatter    │
  │  - 3-period aggregator  │     │    patterns & ISO parser     │
  │  - sunrise/sunset parse │     └──────────────────────────────┘
  └────────────┬────────────┘
               │  normalized state (time tuple, hi/lo, 3 period icons, sun times)
               ▼
  ┌─────────────────────────┐
  │  main.py                │  (Wi-Fi reconnect, NTP/weather timers, button polling)
  └────────────┬────────────┘
               │
       ┌───────┴────────┐
       ▼                ▼
  ┌──────────┐    ┌───────────────┐
  │lcd1602.py│    │  ssd1322.py   │
  │ (Legacy) │    │  + oled_ui.py │
  └──────────┘    │   (Phase 2)   │
                  └───────────────┘
```

### Module Responsibilities
- **`dtformat.py`** — Pure-Python `DateTimeFormatter`-style formatter (`format_datetime`) and `parse_iso_local()`; no `machine`/`network` dependencies.
- **`weather.py`** — Pure-Python Open-Meteo HTTPS client (`http_get_json`, `parse_http_response` with `chunked` decoding), `summarize_period_codes()`, `parse_open_meteo()`, and Phase 1 16-character formatters; free of `machine`/`network` top-level imports so it runs on CPython for unit testing.
- **`ssd1322.py`** — Phase 2 MicroPython 4-wire SPI driver (`SSD1322`) for `256×64` 4-bit grayscale OLEDs (`COL_START=0x1C..COL_END=0x5B`, `A[2]=1` nibble remap for `GS4_HMSB`, cached contrast/master-current control). Free of top-level `machine` imports for mock-SPI unit testing.
- **`oled_ui.py`** — Pure-Python `GS4_HMSB` `Canvas` (accelerated by MicroPython `framebuf` when present), 5×7 ASCII font, rounded 7-segment digit renderer with fixed colon slot width, `16×16` grayscale weather icons, `9×9` sunrise/sunset sprites, night-dimming & pixel-shift helpers, and simultaneous clock/status screen renderers.
- **`lcd1602.py`** — Phase 1 legacy MicroPython 4-bit HD44780 driver (`LCD1602`) with row write-caching and 8 custom CGRAM glyphs.
- **`main.py`** — MicroPython runtime loop supporting both `ssd1322` (default) and `lcd1602` via `DISPLAY_TYPE`: connects Wi-Fi, schedules NTP and Open-Meteo refreshes, manages brightness modes and pixel shifting, handles short/long button presses on `PIN_BUTTON` (and optional `PIN_BUTTON_2`), and reads config safely via `getattr` defaults.
- **`test_oled.py` / `test_lcd.py`** — Standalone hardware wiring sanity checks (no Wi-Fi required).
- **`config.example.py` / `config.py`** — Configuration template committed to git; `config.py` holds local Wi-Fi credentials and coordinates and is excluded via `.gitignore`.
- **`tests/test_formatting.py` / `tests/test_oled_ui.py`** — Host CPython `unittest` suites covering `dtformat`, `summarize_period_codes`, Open-Meteo/chunked HTTP parsing, 16-char LCD rows, `Canvas` `GS4_HMSB` packing, sprite integrity, OLED layout/jitter/pixel-shift bounds, night dimming, and `SSD1322` SPI command sequences.

---

## 5. Hardware Pinout Allocation

### Phase 1 (Legacy): 16×2 LCD (4-Bit Parallel)

| Pico 2 W Pin | Signal | Notes |
|---|---|---|
| `VBUS` (Pin 40) | `VDD`, `A` (via `220 Ω`) | 5 V glass & backlight supply |
| `3V3` (Pin 36) / `GND` | `V0` divider | Contrast (~0.3–0.8 V via `10 kΩ` pot or divider) |
| `GND` | `VSS`, `RW`, `K` | **`RW` tied to `GND`** (write-only protects 3.3 V GPIOs) |
| `GP16`–`GP21` | `RS`, `E`, `D4`–`D7` | 6-wire 4-bit data/control bus |
| `GP15` | `PIN_BUTTON` | Optional tactile button to `GND` (internal pull-up) |

### Phase 2 (Active): 3.12" Blue `SSD1322` OLED (`SPI0`) & Expansion

| Pico 2 W Pin | Target Function | Notes |
|---|---|---|
| `3V3` (Pin 36) | OLED `VCC` | Native 3.3 V (+ `100 nF` ceramic & `10–100 µF` electrolytic rail decoupling) |
| `GND` (Pin 38) | OLED `GND` | Common ground |
| `GP17` | `CS` | `SPI0` chip select |
| `GP18` | `SCL` (`SCK`) | `SPI0` clock (module silkscreen uses `SCL` for SPI clock) |
| `GP19` | `SDA` (`MOSI`) | `SPI0` data (module silkscreen uses `SDA` for SPI MOSI) |
| `GP20` | `RES` | Active-low hardware reset |
| `GP21` | `DC` | Data / Command select |
| `GP14`, `GP15` | User buttons | Mode / brightness / manual refresh (`Pin.PULL_UP` to `GND`) |
| `GP4`, `GP5` | `I2C0` (`SDA`, `SCL`) | Reserved for optional `BH1750` ambient light sensor or `SHT40`/`BME280` indoor sensor |
| `GP26` (`ADC0`) | Optional LDR | Analog ambient light divider fallback |

---

## 6. Deferred / Out-of-Scope Ideas

- **Voice / AI assistant features:** Always-on audio capture (`INMP441` I2S mic), on-device Core 1 wake-word detection, and off-device LLM command relays are **deferred** for now so effort stays focused on the `SSD1322` display, UI layout, and enclosure.
- **Secondary display experiments:** Any 0.96" `SSD1306` modules are reserved for a separate small desk project rather than this nightstand clock.

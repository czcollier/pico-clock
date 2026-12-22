# Pico Clock v2 (Alarm Edition) — Design Summary & Artifact Index

## Project Summary

**Pico Clock** is a Wi-Fi-connected nightstand Internet clock, day-outline weather display, and gentle alarm appliance built around a **Raspberry Pi Pico 2 W (RP2350)** running zero-dependency **MicroPython**. It pairs a **3.12" blue monochrome `SSD1322` (`256×64`) OLED** behind a flush smoked acrylic lens with a **plug-in `MAX98357A` I2S Class-D amplifier** and a **downward-firing Dayton Audio `CE32A-4` full-range speaker**, housed in a **transparent/translucent SLA resin** wedge enclosure built around a custom 2-layer carrier PCB.

---

## Design Overview

### Enclosure & Acoustics (`cad/pico_clock_alarm_enclosure.py`)
- **Form factor:** `120.0 × 84.0 × 70.0 mm` (`W × D × H`) triangular wedge, `72.0°` front tilt, `16.0 mm` flat top ridge, `~57.1°` rear slope, `3.0 mm` walls (`4.2 mm` front wall), `R3.0 mm` profile corners, `R2.5 mm` side fillets.
- **High display placement:** `79.0 × 21.4 mm` (`R1.0 mm`) viewing aperture sits **`33.1 mm` (`1.30"`)** above the shell base (`~1.48"` above the nightstand on `5–6 mm` silicone feet), behind a flush-recessed `86.0 × 26.0 × 2.0 mm` smoked/tinted acrylic faceplate.
- **Speaker bay & damping:** Right-floor square locating collar (`32.6 × 32.6 mm` inner, `-X` wire notch) for the **Dayton Audio `CE32A-4` (`32 × 32 × 16 mm`, $F_s$ `262 Hz`, $V_{as}$ `0.15 L`)**, seated on a **`1.0 mm` closed-cell EVA foam gasket** over a **`Ø25.0 mm` 6-sector spoked bottom grille** (`333.0 mm²`, **`67.8%` open**). Clamped from above by a bolted `3.0 mm` `speaker_retainer` strap (`0.5 mm` rear foam pad allowance).
- **SLA-safe fastening:** **All 14 mounting bosses** use a single brass insert SKU (**M2.5 × 4 mm × OD 3.5 mm** knurled inserts, epoxied into `Ø3.5 × 4.5 mm` bores): 4× OLED (`Ø6.8 mm` OD), 4× carrier PCB (`Ø7.2 mm` OD), 4× gusseted rear cover (`Ø7.2 mm` OD), and 2× speaker clamp posts (`Ø7.2 mm` OD, `17.5 mm` tall).
- **Controls & power:** Top-ridge **Snooze/Alarm-Stop (`GP14`)** button (`Ø7.2 mm` bore + `Ø10.5 × 0.8 mm` recess), recessed rear **Mode/Brightness (`GP15`)** button (`Ø7.2 mm` bore + `Ø11.0 × 1.2 mm` recess), and a centered horizontal rear Micro-USB stadium cutout (`16.0 × 11.0 mm`) aligned straight to the Pico 2 W.
- **Foot recesses:** 4× underside `Ø10.5 × 0.6 mm` recesses for `Ø10 × 5–6 mm` soft silicone feet (`4.4–5.4 mm` 360° acoustic exit gap).
- **Fit-check verification:** `8/8` valid watertight B-Rep solids, `0` collisions (`0.0 mm³` overlap), `1` connected component, `7/7` mating contacts seated cleanly. All 6 spoked grille sectors are programmatically verified open through-holes. *(SLA DFM passes wall thickness cleanly across all printable parts — `wedge_shell` `p01 = 1.64 mm`, median `3.0 mm`, `0` knife edges; its only note is a `5.7%` upright overhang heuristic handled by JLC3DP's angled SLA supports.)*

### Custom 2-Layer Carrier PCB (`hardware/pico_clock_carrier/`)
- **Board:** `70.0 × 56.0 × 1.6 mm` (`R3.0 mm` corners), 2-layer FR-4, `B.Cu` `GND` pour with `0.5 mm` thermal reliefs, **`ANTENNA KEEPOUT`** under the Pico 2 W front RF antenna, `1.0 mm` speaker traces, `0.8 mm` power rails, `C1/C2` `3V3` and `C3/C4` `VBUS` decoupling.
- **Placement contract:** `world_X = -51.0 + kx`, `world_Y = 67.5 - ky` (`Z = 6.5..8.1 mm` on `3.5 mm` floor standoffs). Pico 2 W mounts dead-center (`world X = 0.0`) on dual `8.5 mm` female headers.
- **DRC verification:** `kicad-cli pcb drc --refill-zones` passed with **`0` errors, `0` unconnected items**.

### Pinout (`Pico 2 W`)
| Function | Connector | Pico 2 W GPIO / Rail | Notes |
|---|---|---|---|
| **3.12" `SSD1322` OLED (`SPI0`)** | `J2` (7-pin `2.54 mm`) | `GND, 3V3, GP18 (SCK), GP19 (MOSI), GP20 (RES), GP21 (DC), GP17 (CS)` | Directly beneath OLED left header |
| **`MAX98357A` I2S Amp** | `U1` (7-pin `2.54 mm`) | `VBUS (5V), GND, GP13 (SD), GAIN (NC=9 dB), GP12 (DIN), GP10 (BCLK), GP11 (LRC)` | Consecutive `BCLK`/`LRC` for MicroPython `I2S` |
| **Dayton `CE32A-4` Speaker** | `J3_IN` → `J3` (2-pin `2.0 mm` JST-PH) | `SPK_P`, `SPK_N` (`1.0 mm` traces) | Feed `J3_IN` from amp `SPK+/−` pads |
| **Top Snooze / Stop Button** | `J5` (2-pin `2.54 mm`) | `GP14`, `GND` | Active-low, internal pull-up |
| **Rear Mode / Brightness Button** | `J4` (2-pin `2.54 mm`) | `GP15`, `GND` | Active-low, internal pull-up |
| **`I2C0` Expansion** | `J6` (4-pin `2.54 mm`) | `3V3, GND, GP4 (SDA), GP5 (SCL)` | Optional `BH1750` / `SHT40` |

### Firmware Status
Zero-dependency MicroPython runs NTP time sync, automatic timezone/DST via Open-Meteo, 3-period weather icons, hardware night dimming, and `3×3 px` burn-in pixel shifting on the `SSD1322` OLED (with `1602A` LCD kept as legacy fallback). *Next firmware task: add `machine.I2S` alarm chime playback and `GP14` snooze/stop handling.*

---

## Durable Artifact Links

### 1. JLC3DP — Translucent/Transparent SLA Resin (Upload Qty 1 Each)
Do **not** upload multi-body assembly `.step` files for printing; upload only these 3 standalone parts (matching `.stl` meshes are gitignored and can be regenerated locally if needed):

| Part | STEP (Tracked & Preferred) | STL (Regenerable Locally) |
|---|---|---|
| **Main Wedge Shell** | [wedge_shell.step](cad/out_alarm/wedge_shell.step) | `cad/out_alarm/wedge_shell.stl` |
| **Rear Cover** | [rear_cover.step](cad/out_alarm/rear_cover.step) | `cad/out_alarm/rear_cover.stl` |
| **Speaker Retainer Strap** | [speaker_retainer.step](cad/out_alarm/speaker_retainer.step) | `cad/out_alarm/speaker_retainer.stl` |

### 2. Smoked/Tinted Acrylic Front Lens (`86.0 × 26.0 × 2.0 mm`, `R1.7 mm`)
- Laser cutting (Ponoko / TAP Plastics): [acrylic_faceplate.dxf](cad/out_alarm/acrylic_faceplate.dxf)
- CNC milling (JLCCNC PMMA): [acrylic_faceplate.step](cad/out_alarm/acrylic_faceplate.step)
- Template / SLA 8001 clear resin fallback (gitignored, regenerable): `cad/out_alarm/acrylic_faceplate.stl`

### 3. JLCPCB — Custom 2-Layer Carrier PCB (`70.0 × 56.0 × 1.6 mm`, 1 oz FR-4)
- **Ready-to-upload Gerber + Drill zip:** [pico_clock_carrier-jlcpcb.zip](hardware/pico_clock_carrier/pico_clock_carrier-jlcpcb.zip)
- **KiCad / PCBJam source project zip:** [pico_clock_carrier.zip](hardware/pico_clock_carrier/pico_clock_carrier.zip)
- **Generator script:** [generate_kicad.py](hardware/pico_clock_carrier/generate_kicad.py)
- **KiCad native files:** [pico_clock_carrier.kicad_pro](hardware/pico_clock_carrier/pico_clock_carrier.kicad_pro) · [pico_clock_carrier.kicad_sch](hardware/pico_clock_carrier/pico_clock_carrier.kicad_sch) · [pico_clock_carrier.kicad_pcb](hardware/pico_clock_carrier/pico_clock_carrier.kicad_pcb)
- **3D PCB STEP:** [pico_clock_carrier.step](hardware/pico_clock_carrier/pico_clock_carrier.step) *(local `drc_report.json` and unpacked `gerbers/` are gitignored)*

### 4. Parametric CAD Source, Assemblies & Visual Previews
- **Parametric Build123d source:** [pico_clock_alarm_enclosure.py](cad/pico_clock_alarm_enclosure.py)
- **Assemblies (gitignored, regenerable locally for inspection only):** `cad/out_alarm/pico_clock_alarm_enclosure.step` (4 enclosure parts) · `cad/out_alarm/pico_clock_alarm_fitcheck.step` (all 8 parts incl. reference electronics & speaker)
- **Visual previews:**
  - PCB Top: [pico_clock_carrier_top.png](hardware/pico_clock_carrier/pico_clock_carrier_top.png)
  - PCB Bottom (`B.Cu` pour + keepout): [pico_clock_carrier_bottom.png](hardware/pico_clock_carrier/pico_clock_carrier_bottom.png)
  - Enclosure Cross-Section (through `CE32A-4` bay, `X = 39 mm`): [pico_clock_alarm_fitcheck_section_views.png](cad/out_alarm/pico_clock_alarm_fitcheck_section_views.png)

### 5. Firmware & Project Docs
- Docs: [README.md](README.md) · [ARCHITECTURE.md](ARCHITECTURE.md)
- Runtime: [main.py](main.py) · [oled_ui.py](oled_ui.py) · [ssd1322.py](ssd1322.py) · [weather.py](weather.py) · [dtformat.py](dtformat.py) · [config.example.py](config.example.py) · [test_oled.py](test_oled.py) *(local `config.py` with Wi-Fi credentials is intentionally gitignored)*

### 6. Legacy v1 Simple Wedge Archive (No Speaker, No Carrier PCB)
- Source: [pico_clock_enclosure.py](cad/pico_clock_enclosure.py)
- Printable STEPs: [wedge_shell.step](cad/out/wedge_shell.step) · [rear_cover.step](cad/out/rear_cover.step)
- Acrylic DXF: [acrylic_faceplate.dxf](cad/out/acrylic_faceplate.dxf)

---

## Complete Ordering & Assembly BOM

| Qty | Item | Spec / Source Notes |
|---|---|---|
| 1 | **Raspberry Pi Pico 2 W** | RP2350, 3.3 V logic, micro-USB power/data |
| 1 | **3.12" Blue `SSD1322` OLED** | `256×64`, 4-wire SPI default, `100.5 × 33.5 mm` PCB, 7-pin `2.54 mm` header |
| 1 | **`MAX98357A` I2S Amp Breakout** | 3 W Class-D, 7-pin `2.54 mm` header (`VIN, GND, SD, GAIN, DIN, BCLK, LRC`) |
| 1 | **Dayton Audio `CE32A-4` Speaker** | `32 × 32 × 16 mm`, 4 Ω, 2 W (Parts Express `#285-103`, ~\$4.79) |
| 1 | **Smoked Acrylic Front Lens** | `86.0 × 26.0 × 2.0 mm`, `R1.7 mm` dark gray cast acrylic (`acrylic_faceplate.dxf`) |
| 1 | **2-Layer Carrier PCB** | JLCPCB `FR-4`, `1.6 mm`, `1 oz`, Qty 5 (`pico_clock_carrier-jlcpcb.zip`) |
| 1 set | **SLA Resin Enclosure** | JLC3DP transparent/translucent resin (`wedge_shell`, `rear_cover`, `speaker_retainer`) |
| 14 | **Knurled Brass Inserts** | **M2.5 × 4 mm × OD 3.5 mm** (single SKU for all bosses; bond with 2-part epoxy, **do not** heat-set into SLA resin) |
| 10 | **M2.5 Pan-Head Screws** | `6–8 mm` length (4× OLED, 4× carrier PCB, 2× speaker retainer) |
| 4 | **M2.5 Flat-Head CSK Screws** | `8 mm` length, 90° countersunk (rear cover) |
| 2 | **Momentary Pushbuttons** | `7 mm` panel-mount, NO (`GP14` top snooze, `GP15` rear mode) |
| 4 | **Silicone Rubber Feet** | `Ø10 × 5–6 mm` adhesive soft silicone (fits `0.6 mm` recesses for `4.4–5.4 mm` acoustic gap) |
| 1 | **`1 mm` EVA Foam Sheet** | Cut `32 × 32 mm` front sealing gasket (`Ø25 mm` hole) + small rear pad under `speaker_retainer` |
| 2 | **20-pin Female Headers** | `2.54 mm` pitch, `8.5 mm` tall (for Pico 2 W on `J1A`/`J1B`) |
| 1 | **7-pin Female Header** | `2.54 mm` pitch (for `MAX98357A` on `U1`) |
| 1 | **2-pin `JST-PH` Header + Plug** | `2.0 mm` pitch (speaker disconnect at `J3`) |
| 4 | **Pin Headers / Harnesses** | `J2` (7-pin OLED ribbon), `J4`/`J5` (2-pin buttons), `J6` (4-pin `I2C0` optional) |
| 2 | **`100 µF` Electrolytic Caps** | Radial, `≥ 10 V` (`C1` `3V3`, `C3` `VBUS`) |
| 2 | **`100 nF` Ceramic Caps** | `2.54 mm` pitch (`C2` `3V3`, `C4` `VBUS`) |
| 1 | **Micro-USB Power Cable** | 5 V ≥ 1 A regulated USB supply |

---

## Pre-Order & Bring-Up Checklist

1. **Caliper check before ordering:** Verify your physical `SSD1322` PCB mounting holes match `95.5 × 28.5 mm` and its 7-pin header sits on the left (`x_f = -46.5 mm`). If different, update `PARAMS` in [pico_clock_alarm_enclosure.py](cad/pico_clock_alarm_enclosure.py) and re-export.
2. **Double-check acrylic thickness:** If ordering `1/16"` (`1.6 mm`) or `1/8"` (`3.0 mm`) cast acrylic instead of `2.0 mm`, update `acrylic_pocket_depth` before printing `wedge_shell.step`.
3. **PCB soldering:** Leave Pico 2 W and `MAX98357A` **unplugged** while soldering headers and caps. Run a multimeter continuity check (`3V3–GND`, `VBUS–GND`, `SPK_P–SPK_N`) before plugging in modules.
4. **Brass inserts in SLA resin:** Clean dust from `Ø3.5 mm` bores, seat each insert square with a small dab of 2-part epoxy, and let fully cure before torquing screws.
5. **Acoustic seal:** Ensure the `1 mm` EVA foam gasket seats flat between the `CE32A-4` front rim and the `3.5 mm` floor ledge so front and back waves cannot short-circuit.

---

## Regenerating Ignored Local Artifacts

Large `.stl` meshes, multi-body assembly `.step` files, preview SVGs, unpacked `gerbers/`, and `drc_report.json` are excluded in `.gitignore` because they are deterministically reproducible from the tracked sources:

```bash
# 1. Regenerate v2 alarm enclosure STLs, STEPs, DXF, and assembly STEP (using Build123d Python)
python cad/pico_clock_alarm_enclosure.py

# 2. Regenerate legacy v1 simple wedge STLs, STEPs, DXF, and assembly STEP
python cad/pico_clock_enclosure.py

# 3. Regenerate KiCad carrier PCB, run DRC, and rebuild JLCPCB Gerber zip
DIR=hardware/pico_clock_carrier
python3 "$DIR/generate_kicad.py"
kicad-cli pcb drc --refill-zones --save-board --severity-all --format json -o "$DIR/drc_report.json" "$DIR/pico_clock_carrier.kicad_pcb"
rm -rf "$DIR/gerbers" && mkdir -p "$DIR/gerbers"
kicad-cli pcb export gerbers --layers F.Cu,B.Cu,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts -o "$DIR/gerbers/" "$DIR/pico_clock_carrier.kicad_pcb"
kicad-cli pcb export drill --format excellon --excellon-units mm --excellon-zeros-format decimal --drill-origin absolute -o "$DIR/gerbers/" "$DIR/pico_clock_carrier.kicad_pcb"
rm -f "$DIR/pico_clock_carrier-jlcpcb.zip" && (cd "$DIR/gerbers" && zip -r "../pico_clock_carrier-jlcpcb.zip" .)
```

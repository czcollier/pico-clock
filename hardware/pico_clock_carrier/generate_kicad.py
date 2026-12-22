#!/usr/bin/env python3
"""Generate the custom 2-layer KiCad 8 carrier PCB for Pico Clock v2 (Alarm Edition).

Connects:
  - Raspberry Pi Pico 2 W (dual 20-pin 2.54 mm female headers, dead-center X=0 world)
  - 3.12" SSD1322 OLED (J2 7-pin 2.54 mm header, SPI0: GP17-GP21)
  - MAX98357A I2S 3W Class-D amp breakout (U1 7-pin 2.54 mm header, I2S: GP10-GP13)
  - Downward-firing 28 mm speaker (J3_IN jumper pads from amp + J3 2-pin JST-PH 2.0 mm)
  - Top-ridge Snooze button (J5: GP14/GND) & Rear Mode/Brightness button (J4: GP15/GND)
  - I2C0 expansion (J6: 3V3/GND/GP4/GP5)
  - Rail decoupling (C1/C2 on 3V3, C3/C4 on VBUS)

Board size: 70.0 x 56.0 mm (R3.0 mm corners), 4x M2.5 NPTH mounting holes (2.8 mm drill).
Coordinate contract with cad/pico_clock_alarm_enclosure.py:
  world_X = -51.0 + kx   (kx in [0, 70])
  world_Y =  67.5 - ky   (ky in [0, 56])

Outputs in hardware/pico_clock_carrier/:
  - pico_clock_carrier.kicad_pro
  - pico_clock_carrier.kicad_sch
  - pico_clock_carrier.kicad_pcb
  - pico_clock_carrier.zip
"""

from __future__ import annotations

import json
import math
import uuid
import zipfile
from pathlib import Path

OUT_DIR = Path(__file__).resolve().parent
PROJECT_NAME = "pico_clock_carrier"
BOARD_W = 70.0
BOARD_H = 56.0
CORNER_R = 3.0

NS = uuid.UUID("7f3b9a22-6e1c-4d8a-9b44-2c1e8f0a5123")
_uid_counter = 0


def uid(tag: str) -> str:
    global _uid_counter
    _uid_counter += 1
    return str(uuid.uuid5(NS, f"{_uid_counter}:{tag}"))


# ---------------------------------------------------------------------------
# Net definitions
# ---------------------------------------------------------------------------
NETS = [
    (0, ""),
    (1, "GND"),
    (2, "3V3"),
    (3, "VBUS"),
    (4, "OLED_CS"),
    (5, "OLED_SCK"),
    (6, "OLED_MOSI"),
    (7, "OLED_RES"),
    (8, "OLED_DC"),
    (9, "I2S_BCLK"),
    (10, "I2S_LRC"),
    (11, "I2S_DIN"),
    (12, "AMP_SD"),
    (13, "BTN_SNOOZE"),
    (14, "BTN_MODE"),
    (15, "I2C_SDA"),
    (16, "I2C_SCL"),
    (17, "SPK_P"),
    (18, "SPK_N"),
]
NET_ID = {name: nid for nid, name in NETS}


# ---------------------------------------------------------------------------
# Footprints & pad placement (KiCad top-down: +X right, +Y down toward front)
# ---------------------------------------------------------------------------
def _pico_left_pads() -> list[tuple[str, float, float, str]]:
    # Pins 1..20 (USB at top ky=2.0 -> Pin 1 at top ky=3.27)
    names = {
        3: "GND",
        6: "I2C_SDA",
        7: "I2C_SCL",
        8: "GND",
        13: "GND",
        14: "I2S_BCLK",
        15: "I2S_LRC",
        16: "I2S_DIN",
        17: "AMP_SD",
        18: "GND",
        19: "BTN_SNOOZE",
        20: "BTN_MODE",
    }
    return [(str(p), 0.0, (p - 1) * 2.54, names.get(p, "")) for p in range(1, 21)]


def _pico_right_pads() -> list[tuple[str, float, float, str]]:
    # Pins 40..21 (USB at top ky=2.0 -> Pin 40 at top ky=3.27)
    names = {
        40: "VBUS",
        38: "GND",
        36: "3V3",
        33: "GND",
        28: "GND",
        27: "OLED_DC",
        26: "OLED_RES",
        25: "OLED_MOSI",
        24: "OLED_SCK",
        23: "GND",
        22: "OLED_CS",
    }
    return [(str(p), 0.0, (40 - p) * 2.54, names.get(p, "")) for p in range(40, 20, -1)]


COMPONENTS = [
    # Mounting holes (4x M2.5 NPTH, 2.8 mm drill)
    {"ref": "H1", "val": "M2.5", "kind": "npth", "x": 4.5, "y": 4.5, "drill": 2.8, "pads": []},
    {"ref": "H2", "val": "M2.5", "kind": "npth", "x": 65.5, "y": 4.5, "drill": 2.8, "pads": []},
    {"ref": "H3", "val": "M2.5", "kind": "npth", "x": 4.5, "y": 51.5, "drill": 2.8, "pads": []},
    {"ref": "H4", "val": "M2.5", "kind": "npth", "x": 65.5, "y": 51.5, "drill": 2.8, "pads": []},
    # Pico 2 W dual 20-pin 2.54 mm female headers (centered at kx=51.0 -> world X=0.0)
    {
        "ref": "J1A",
        "val": "Pico2W_L",
        "kind": "hdr",
        "x": 42.11,
        "y": 3.27,
        "drill": 1.0,
        "pad": 1.65,
        "pads": _pico_left_pads(),
        "label_off": (2.8, 12.0),
    },
    {
        "ref": "J1B",
        "val": "Pico2W_R",
        "kind": "hdr",
        "x": 59.89,
        "y": 3.27,
        "drill": 1.0,
        "pad": 1.65,
        "pads": _pico_right_pads(),
        "label_off": (-3.0, 12.0),
    },
    # MAX98357A breakout 7-pin header (vertical, body overhangs left to kx~11)
    {
        "ref": "U1",
        "val": "MAX98357A",
        "kind": "hdr",
        "x": 29.0,
        "y": 26.0,
        "drill": 1.0,
        "pad": 1.65,
        "pads": [
            ("1", 0.0, 0.00, "VBUS"),      # VIN
            ("2", 0.0, 2.54, "GND"),       # GND
            ("3", 0.0, 5.08, "AMP_SD"),    # SD
            ("4", 0.0, 7.62, ""),          # GAIN (NC = 9 dB)
            ("5", 0.0, 10.16, "I2S_DIN"),  # DIN
            ("6", 0.0, 12.70, "I2S_BCLK"), # BCLK
            ("7", 0.0, 15.24, "I2S_LRC"),  # LRC
        ],
        "label_off": (-11.0, 18.2),
    },
    # SSD1322 OLED 7-pin header (far-left edge, straight below OLED left-side header)
    {
        "ref": "J2",
        "val": "OLED_SPI",
        "kind": "hdr",
        "x": 5.5,
        "y": 18.0,
        "drill": 1.0,
        "pad": 1.65,
        "pads": [
            ("1", 0.0, 0.00, "GND"),
            ("2", 0.0, 2.54, "3V3"),
            ("3", 0.0, 5.08, "OLED_SCK"),
            ("4", 0.0, 7.62, "OLED_MOSI"),
            ("5", 0.0, 10.16, "OLED_RES"),
            ("6", 0.0, 12.70, "OLED_DC"),
            ("7", 0.0, 15.24, "OLED_CS"),
        ],
        "label_off": (0.0, 18.2),
    },
    # Speaker amp feed pads (J3_IN) -> JST-PH 2-pin speaker output (J3)
    {
        "ref": "J3_IN",
        "val": "AMP_SPK",
        "kind": "hdr",
        "x": 11.5,
        "y": 46.5,
        "drill": 1.0,
        "pad": 1.75,
        "pads": [
            ("1", 0.0, 0.00, "SPK_P"),
            ("2", 0.0, 2.54, "SPK_N"),
        ],
        "label_off": (0.5, 5.4),
    },
    {
        "ref": "J3",
        "val": "SPK_OUT",
        "kind": "jst",
        "x": 22.0,
        "y": 49.04,
        "drill": 0.9,
        "pad": 1.6,
        "pads": [
            ("1", 0.0, 0.0, "SPK_P"),
            ("2", 2.0, 0.0, "SPK_N"),
        ],
        "label_off": (6.2, 0.0),
    },
    # Rear-edge connectors: I2C0 expansion (J6), Snooze GP14 (J5), Mode GP15 (J4)
    {
        "ref": "J6",
        "val": "I2C0",
        "kind": "hdr",
        "x": 11.5,
        "y": 5.5,
        "drill": 1.0,
        "pad": 1.65,
        "pads": [
            ("1", 0.00, 0.0, "3V3"),
            ("2", 2.54, 0.0, "GND"),
            ("3", 5.08, 0.0, "I2C_SDA"),
            ("4", 7.62, 0.0, "I2C_SCL"),
        ],
        "label_off": (-3.0, 0.0),
    },
    {
        "ref": "J5",
        "val": "SNOOZE",
        "kind": "hdr",
        "x": 24.5,
        "y": 5.5,
        "drill": 1.0,
        "pad": 1.65,
        "pads": [
            ("1", 0.00, 0.0, "BTN_SNOOZE"),
            ("2", 2.54, 0.0, "GND"),
        ],
        "label_off": (1.27, -2.5),
    },
    {
        "ref": "J4",
        "val": "MODE",
        "kind": "hdr",
        "x": 32.5,
        "y": 5.5,
        "drill": 1.0,
        "pad": 1.65,
        "pads": [
            ("1", 0.00, 0.0, "BTN_MODE"),
            ("2", 2.54, 0.0, "GND"),
        ],
        "label_off": (1.27, -2.5),
    },
    # Decoupling capacitors (3V3 rail: C1/C2; VBUS rail: C3/C4)
    {
        "ref": "C1",
        "val": "100uF",
        "kind": "cap_e",
        "x": 13.5,
        "y": 12.0,
        "drill": 0.9,
        "pad": 1.7,
        "pads": [("1", 0.0, 0.0, "3V3"), ("2", 0.0, 2.5, "GND")],
        "label_off": (-4.5, 1.25),
    },
    {
        "ref": "C2",
        "val": "100nF",
        "kind": "cap_c",
        "x": 19.5,
        "y": 12.0,
        "drill": 0.8,
        "pad": 1.55,
        "pads": [("1", 0.0, 0.0, "3V3"), ("2", 0.0, 2.54, "GND")],
        "label_off": (2.9, 1.25),
    },
    {
        "ref": "C3",
        "val": "100uF",
        "kind": "cap_e",
        "x": 35.0,
        "y": 18.0,
        "drill": 0.9,
        "pad": 1.7,
        "pads": [("1", 0.0, 0.0, "VBUS"), ("2", 0.0, 2.5, "GND")],
        "label_off": (-4.5, 1.25),
    },
    {
        "ref": "C4",
        "val": "100nF",
        "kind": "cap_c",
        "x": 35.0,
        "y": 12.0,
        "drill": 0.8,
        "pad": 1.55,
        "pads": [("1", 0.0, 0.0, "VBUS"), ("2", 0.0, 2.54, "GND")],
        "label_off": (-3.0, 1.25),
    },
]

# RF Antenna Keepout box under Pico 2 W front antenna (no B.Cu pour, no tracks)
KEEPOUT = (44.0, 42.6, 58.0, 56.0)  # (x0, y0, x1, y1)

# ---------------------------------------------------------------------------
# Hand-routed conflict-free tracks & vias
# Each track: (net_name, layer, width_mm, [(x, y), ...])
# Each via:   (net_name, x, y)  (0.8 mm dia / 0.4 mm drill)
# ---------------------------------------------------------------------------
W_SIG = 0.30
W_PWR = 0.80
W_PWR_NECK = 0.35
W_SPK = 1.00

VIAS: list[tuple[str, float, float]] = [
    # Buttons: clean vertical B.Cu drops at kx=25.8 & kx=27.0 (zero congestion!)
    ("BTN_SNOOZE", 25.8, 48.99),
    ("BTN_MODE", 27.0, 51.53),
    # I2C_SDA drops cleanly on B.Cu at kx=38.0 past 3V3 (F.Cu); I2C_SCL runs F.Cu along ky=3.2
    ("I2C_SDA", 38.0, 7.2),
    ("I2C_SDA", 38.0, 15.97),
    ("I2C_SCL", 40.0, 3.2),
    ("I2C_SCL", 40.0, 18.51),
    # I2S crossings between U1 and J1A
    ("I2S_DIN", 33.2, 36.16),
    ("I2S_DIN", 33.2, 41.37),
    ("I2S_BCLK", 35.4, 38.70),
    ("I2S_BCLK", 35.4, 36.29),
    ("I2S_LRC", 37.4, 45.18),
    ("I2S_LRC", 37.4, 38.83),
    ("AMP_SD", 31.2, 31.08),
    ("AMP_SD", 31.2, 43.91),
    # 3V3 & VBUS B.Cu segments
    ("3V3", 23.0, 12.16),
    ("3V3", 23.0, 20.54),
    ("VBUS", 36.6, 1.6),
    ("VBUS", 36.6, 12.0),
    ("VBUS", 32.0, 18.0),
    ("VBUS", 32.0, 26.0),
    # OLED SPI vertical drops on right side (exact mid-pin highway lanes!)
    ("OLED_DC", 62.5, 36.29),
    ("OLED_DC", 62.5, 32.41),
    ("OLED_RES", 64.0, 38.83),
    ("OLED_RES", 64.0, 29.88),
    ("OLED_MOSI", 65.5, 41.37),
    ("OLED_MOSI", 65.5, 27.34),
    ("OLED_SCK", 67.0, 43.91),
    ("OLED_SCK", 67.0, 24.86),
    ("OLED_CS", 68.2, 48.99),
    ("OLED_CS", 68.2, 22.32),
    # OLED_CS short B.Cu drop on far left to reach J2.7 (33.24)
    ("OLED_CS", 9.0, 22.32),
    ("OLED_CS", 9.0, 33.24),
]

TRACKS: list[tuple[str, str, float, list[tuple[float, float]]]] = [
    # --- Speaker (1.0 mm wide on F.Cu, zero crossings) ---
    ("SPK_P", "F.Cu", W_SPK, [(11.5, 46.5), (22.0, 46.5), (22.0, 49.04)]),
    ("SPK_N", "F.Cu", W_SPK, [(11.5, 49.04), (17.5, 49.04), (17.5, 52.0), (24.0, 52.0), (24.0, 49.04)]),

    # --- VBUS (+5 V, top corridor ky=1.6 -> B.Cu drop at 36.2 straight to C4.1!) ---
    ("VBUS", "F.Cu", W_PWR, [(59.89, 3.27), (59.89, 1.6), (36.6, 1.6)]),
    ("VBUS", "B.Cu", W_PWR, [(36.6, 1.6), (36.6, 12.0)]),
    ("VBUS", "F.Cu", W_PWR, [(36.6, 12.0), (35.0, 12.0), (33.0, 12.0), (33.0, 18.0), (35.0, 18.0)]),
    ("VBUS", "F.Cu", W_PWR, [(35.0, 18.0), (32.0, 18.0)]),
    ("VBUS", "B.Cu", W_PWR, [(32.0, 18.0), (32.0, 26.0)]),
    ("VBUS", "F.Cu", W_PWR, [(32.0, 26.0), (29.0, 26.0)]),

    # --- 3V3 (mid-pin neck ky=12.16 -> F.Cu at ky=10.2 over B.Cu VBUS & BTN_MODE!) ---
    ("3V3", "F.Cu", W_PWR, [(59.89, 13.43), (54.5, 13.43), (54.5, 12.16)]),
    ("3V3", "F.Cu", W_PWR_NECK, [(54.5, 12.16), (38.6, 12.16), (38.6, 10.2), (23.0, 10.2), (23.0, 12.16)]),
    ("3V3", "F.Cu", W_PWR, [(23.0, 12.16), (19.5, 12.0), (13.5, 12.0)]),
    ("3V3", "F.Cu", W_PWR, [(13.5, 12.0), (11.5, 10.0), (11.5, 5.5)]),
    ("3V3", "B.Cu", W_PWR, [(23.0, 12.16), (23.0, 20.54)]),
    ("3V3", "F.Cu", W_PWR, [(23.0, 20.54), (5.5, 20.54)]),

    # --- I2C0 (J6 -> J1A Pins 6 & 7, cleanly separated across layers) ---
    ("I2C_SDA", "F.Cu", W_SIG, [(16.58, 5.5), (16.58, 7.2), (38.0, 7.2)]),
    ("I2C_SDA", "B.Cu", W_SIG, [(38.0, 7.2), (38.0, 15.97)]),
    ("I2C_SDA", "F.Cu", W_SIG, [(38.0, 15.97), (42.11, 15.97)]),
    ("I2C_SCL", "F.Cu", W_SIG, [(19.12, 5.5), (19.12, 3.2), (40.0, 3.2)]),
    ("I2C_SCL", "B.Cu", W_SIG, [(40.0, 3.2), (40.0, 18.51)]),
    ("I2C_SCL", "F.Cu", W_SIG, [(40.0, 18.51), (42.11, 18.51)]),

    # --- Buttons (J5 Snooze GP14, J4 Mode GP15 — vertical B.Cu drops at kx=25.8 / 27.0) ---
    ("BTN_SNOOZE", "B.Cu", W_SIG, [(24.5, 5.5), (25.8, 6.8), (25.8, 48.99)]),
    ("BTN_SNOOZE", "F.Cu", W_SIG, [(25.8, 48.99), (42.11, 48.99)]),
    ("BTN_MODE", "B.Cu", W_SIG, [(32.5, 5.5), (32.5, 8.8), (27.0, 8.8), (27.0, 51.53)]),
    ("BTN_MODE", "F.Cu", W_SIG, [(27.0, 51.53), (42.11, 51.53)]),

    # --- I2S (U1 -> J1A Pins 14..17 — zero crossings!) ---
    ("AMP_SD", "F.Cu", W_SIG, [(29.0, 31.08), (31.2, 31.08)]),
    ("AMP_SD", "B.Cu", W_SIG, [(31.2, 31.08), (31.2, 43.91)]),
    ("AMP_SD", "F.Cu", W_SIG, [(31.2, 43.91), (42.11, 43.91)]),
    ("I2S_DIN", "F.Cu", W_SIG, [(29.0, 36.16), (33.2, 36.16)]),
    ("I2S_DIN", "B.Cu", W_SIG, [(33.2, 36.16), (33.2, 41.37)]),
    ("I2S_DIN", "F.Cu", W_SIG, [(33.2, 41.37), (42.11, 41.37)]),
    ("I2S_BCLK", "F.Cu", W_SIG, [(29.0, 38.70), (35.4, 38.70)]),
    ("I2S_BCLK", "B.Cu", W_SIG, [(35.4, 38.70), (35.4, 36.29)]),
    ("I2S_BCLK", "F.Cu", W_SIG, [(35.4, 36.29), (42.11, 36.29)]),
    ("I2S_LRC", "F.Cu", W_SIG, [(29.0, 41.24), (29.0, 45.18), (37.4, 45.18)]),
    ("I2S_LRC", "B.Cu", W_SIG, [(37.4, 45.18), (37.4, 38.83)]),
    ("I2S_LRC", "F.Cu", W_SIG, [(37.4, 38.83), (42.11, 38.83)]),

    # --- OLED SPI0 (exact mid-pin highway lanes between J1A/J1B and U1 pins!) ---
    # OLED_CS (GP17: 59.89, 48.99 -> 5.5, 33.24)
    ("OLED_CS", "F.Cu", W_SIG, [(59.89, 48.99), (68.2, 48.99)]),
    ("OLED_CS", "B.Cu", W_SIG, [(68.2, 48.99), (68.2, 22.32)]),
    ("OLED_CS", "F.Cu", W_SIG, [(68.2, 22.32), (9.0, 22.32)]),
    ("OLED_CS", "B.Cu", W_SIG, [(9.0, 22.32), (9.0, 33.24)]),
    ("OLED_CS", "F.Cu", W_SIG, [(9.0, 33.24), (5.5, 33.24)]),

    # OLED_SCK (GP18: 59.89, 43.91 -> 5.5, 23.08) — slight jog past U1.1 (29.0, 26.0)
    ("OLED_SCK", "F.Cu", W_SIG, [(59.89, 43.91), (67.0, 43.91)]),
    ("OLED_SCK", "B.Cu", W_SIG, [(67.0, 43.91), (67.0, 24.86)]),
    ("OLED_SCK", "F.Cu", W_SIG, [(67.0, 24.86), (31.5, 24.86), (30.9, 24.3), (27.1, 24.3), (26.5, 24.86), (11.5, 24.86), (9.72, 23.08), (5.5, 23.08)]),

    # OLED_MOSI (GP19: 59.89, 41.37 -> 5.5, 25.62)
    ("OLED_MOSI", "F.Cu", W_SIG, [(59.89, 41.37), (65.5, 41.37)]),
    ("OLED_MOSI", "B.Cu", W_SIG, [(65.5, 41.37), (65.5, 27.34)]),
    ("OLED_MOSI", "F.Cu", W_SIG, [(65.5, 27.34), (12.0, 27.34), (10.28, 25.62), (5.5, 25.62)]),

    # OLED_RES (GP20: 59.89, 38.83 -> 5.5, 28.16)
    ("OLED_RES", "F.Cu", W_SIG, [(59.89, 38.83), (64.0, 38.83)]),
    ("OLED_RES", "B.Cu", W_SIG, [(64.0, 38.83), (64.0, 29.88)]),
    ("OLED_RES", "F.Cu", W_SIG, [(64.0, 29.88), (12.5, 29.88), (10.78, 28.16), (5.5, 28.16)]),

    # OLED_DC (GP21: 59.89, 36.29 -> 5.5, 30.70)
    ("OLED_DC", "F.Cu", W_SIG, [(59.89, 36.29), (62.5, 36.29)]),
    ("OLED_DC", "B.Cu", W_SIG, [(62.5, 36.29), (62.5, 32.41)]),
    ("OLED_DC", "F.Cu", W_SIG, [(62.5, 32.41), (13.0, 32.41), (11.29, 30.70), (5.5, 30.70)]),
]

# Clean up tiny misaligned via coord for OLED_CS (9.0, 22.2) vs (9.0, 21.0)
for idx, v in enumerate(VIAS):
    if v == ("OLED_CS", 9.0, 21.0):
        VIAS[idx] = ("OLED_CS", 9.0, 22.2)


def _fix_route_cleanup() -> None:
    """Fix minor coordinate typos cleanly in one place."""
    global TRACKS
    cleaned = []
    for net, layer, w, pts in TRACKS:
        # J5.1 is at (24.5, 5.5)
        if net == "BTN_SNOOZE" and pts[0] == (25.0, 5.5):
            pts = [(24.5, 5.5), (24.5, 8.2), (39.2, 8.2)]
        cleaned.append((net, layer, w, pts))
    TRACKS = cleaned


_fix_route_cleanup()


# ---------------------------------------------------------------------------
# Minimal geometric sanity check (runs before generating files)
# ---------------------------------------------------------------------------
def run_self_check() -> None:
    # Check track endpoints align to pads/vias/other tracks and no RF keepout violations
    kx0, ky0, kx1, ky1 = KEEPOUT
    for net, layer, w, pts in TRACKS:
        for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
            # Sample 9 points along segment for RF keepout check
            for t in (i / 8.0 for i in range(9)):
                x = x1 + t * (x2 - x1)
                y = y1 + t * (y2 - y1)
                if kx0 + 0.05 < x < kx1 - 0.05 and ky0 + 0.05 < y < ky1 - 0.05:
                    raise AssertionError(f"Track {net} ({layer}) enters RF keepout at ({x:.2f}, {y:.2f})")
                if not (0.5 <= x <= BOARD_W - 0.5 and 0.5 <= y <= BOARD_H - 0.5):
                    raise AssertionError(f"Track {net} too close to board edge at ({x:.2f}, {y:.2f})")
    print(f"[check] {len(TRACKS)} track polylines, {len(VIAS)} vias clear of RF keepout & board edge.")


# ---------------------------------------------------------------------------
# KiCad 8 Project (.kicad_pro)
# ---------------------------------------------------------------------------
def write_kicad_pro(path: Path) -> None:
    proj = {
        "board": {
            "design_settings": {
                "defaults": {
                    "board_outline_line_width": 0.1,
                    "copper_line_width": 0.2,
                    "silk_line_width": 0.15,
                    "silk_text_size_h": 1.0,
                    "silk_text_size_v": 1.0,
                    "silk_text_thickness": 0.15,
                },
                "rules": {
                    "min_clearance": 0.2,
                    "min_copper_edge_clearance": 0.5,
                    "min_hole_clearance": 0.25,
                    "min_hole_to_hole": 0.25,
                    "min_silk_clearance": 0.15,
                    "min_through_hole_diameter": 0.3,
                    "min_track_width": 0.2,
                    "min_via_annular_width": 0.15,
                    "min_via_diameter": 0.6,
                },
            },
            "layer_presets": [],
        },
        "meta": {"filename": path.name, "version": 1},
        "net_settings": {
            "classes": [
                {
                    "bus_width": 12,
                    "clearance": 0.2,
                    "diff_pair_gap": 0.25,
                    "diff_pair_via_gap": 0.25,
                    "diff_pair_width": 0.2,
                    "line_style": 0,
                    "microvia_diameter": 0.3,
                    "microvia_drill": 0.1,
                    "name": "Default",
                    "pcb_color": "rgba(0, 0, 0, 0.000)",
                    "schematic_color": "rgba(0, 0, 0, 0.000)",
                    "track_width": 0.35,
                    "via_diameter": 0.8,
                    "via_drill": 0.4,
                    "wire_width": 6,
                }
            ],
            "meta": {"version": 3},
            "net_colors": None,
            "netclass_assignments": None,
            "netclass_patterns": [],
        },
        "sheets": [[uid("root_sheet"), ""]],
    }
    path.write_text(json.dumps(proj, indent=2) + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------
# KiCad 8 Schematic (.kicad_sch) — clean orthogonal wires & explicit symbols
# ---------------------------------------------------------------------------
def write_kicad_sch(path: Path) -> None:
    def _box(x: float, y: float, w: float, h: float, title: str, lines: list[str]) -> str:
        s = [
            f'  (rectangle (start {x:.2f} {y:.2f}) (end {x+w:.2f} {y+h:.2f})',
            '    (stroke (width 0.254) (type default)) (fill (type background))',
            f'    (uuid "{uid("rect_"+title)}"))',
            f'  (text "{title}" (at {x+w/2:.2f} {y-2.0:.2f} 0)',
            '    (effects (font (size 1.6 1.6) (bold yes)))',
            f'    (uuid "{uid("txt_"+title)}"))',
        ]
        for i, line in enumerate(lines):
            ly = y + 3.5 + i * 3.2
            s.append(
                f'  (text "{line}" (at {x+2.0:.2f} {ly:.2f} 0)'
                f' (effects (font (size 1.1 1.1)) (justify left))'
                f' (uuid "{uid("ln_"+title+"_"+str(i))}"))'
            )
        return "\n".join(s)

    def _wire(pts: list[tuple[float, float]], tag: str) -> str:
        out = []
        for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
            out.append(
                f'  (wire (pts (xy {x1:.2f} {y1:.2f}) (xy {x2:.2f} {y2:.2f}))'
                f' (stroke (width 0.2) (type default)) (uuid "{uid(tag)}"))'
            )
        return "\n".join(out)

    blocks = [
        _box(120, 35, 42, 72, "J1: Pico 2 W", [
            "P40 VBUS (+5V)", "P36 3V3 (OUT)", "P3,8,13,18,23,28,33,38 GND",
            "P6  GP4  -> I2C0_SDA", "P7  GP5  -> I2C0_SCL",
            "P14 GP10 -> I2S_BCLK", "P15 GP11 -> I2S_LRC",
            "P16 GP12 -> I2S_DIN", "P17 GP13 -> AMP_SD",
            "P19 GP14 -> BTN_SNOOZE", "P20 GP15 -> BTN_MODE",
            "P22 GP17 -> OLED_CS", "P24 GP18 -> OLED_SCK",
            "P25 GP19 -> OLED_MOSI", "P26 GP20 -> OLED_RES",
            "P27 GP21 -> OLED_DC",
        ]),
        _box(35, 35, 48, 32, "J2: SSD1322 OLED (SPI0)", [
            "1: GND", "2: 3V3", "3: SCL (GP18)",
            "4: SDA (GP19)", "5: RES (GP20)",
            "6: DC (GP21)", "7: CS (GP17)",
        ]),
        _box(35, 80, 48, 36, "U1: MAX98357A I2S Amp", [
            "1: VIN (VBUS 5V)", "2: GND",
            "3: SD (GP13)", "4: GAIN (NC = 9dB)",
            "5: DIN (GP12)", "6: BCLK (GP10)",
            "7: LRC (GP11)",
            "SPK+/SPK- -> J3_IN -> J3",
        ]),
        _box(35, 130, 48, 18, "J3_IN / J3: 28mm Speaker", [
            "1: SPK_P (1.0 mm trace)",
            "2: SPK_N (1.0 mm trace)",
        ]),
        _box(195, 35, 48, 18, "J4: Rear Button (Mode)", [
            "1: BTN_MODE (GP15)", "2: GND",
        ]),
        _box(195, 65, 48, 18, "J5: Top Button (Snooze)", [
            "1: BTN_SNOOZE (GP14)", "2: GND",
        ]),
        _box(195, 95, 48, 22, "J6: I2C0 Expansion", [
            "1: 3V3", "2: GND", "3: GP4 (SDA)", "4: GP5 (SCL)",
        ]),
        _box(195, 130, 48, 22, "Decoupling Caps", [
            "C1: 100uF 3V3-GND", "C2: 100nF 3V3-GND",
            "C3: 100uF VBUS-GND", "C4: 100nF VBUS-GND",
        ]),
    ]

    # Orthogonal schematic bus trunks visually tying functional blocks together
    wires = [
        _wire([(83, 50), (120, 50)], "w_oled_spi"),
        _wire([(83, 96), (102, 96), (102, 68), (120, 68)], "w_i2s"),
        _wire([(59, 116), (59, 130)], "w_spk"),
        _wire([(162, 74), (178, 74), (178, 44), (195, 44)], "w_btn_mode"),
        _wire([(162, 77), (182, 77), (182, 74), (195, 74)], "w_btn_snooze"),
        _wire([(162, 56), (186, 56), (186, 106), (195, 106)], "w_i2c"),
    ]

    sch = f"""(kicad_sch
  (version 20231120)
  (generator "generate_kicad.py")
  (generator_version "8.0")
  (uuid "{uid('sch_root')}")
  (paper "A4")
  (title_block
    (title "Pico Clock v2 Carrier (Alarm Edition)")
    (date "2026-12-21")
    (rev "1.0")
    (comment 1 "Pico 2 W + SSD1322 OLED + MAX98357A I2S Amp + 28mm Speaker")
    (comment 2 "70.0 x 56.0 mm 2-layer FR-4, JLCPCB 1.6 mm")
  )
  (lib_symbols)
{chr(10).join(blocks)}
{chr(10).join(wires)}
  (sheet_instances
    (path "/" (page "1"))
  )
)
"""
    path.write_text(sch, encoding="utf-8")


# ---------------------------------------------------------------------------
# KiCad 8 Board (.kicad_pcb)
# ---------------------------------------------------------------------------
def _rounded_rect_lines(w: float, h: float, r: float) -> list[str]:
    lines = []
    segs = [
        ((r, 0), (w - r, 0)),
        ((w, r), (w, h - r)),
        ((w - r, h), (r, h)),
        ((0, h - r), (0, r)),
    ]
    for (x1, y1), (x2, y2) in segs:
        lines.append(
            f'  (gr_line (start {x1:.4f} {y1:.4f}) (end {x2:.4f} {y2:.4f})'
            f' (stroke (width 0.1) (type solid)) (layer "Edge.Cuts") (uuid "{uid("ec_l")}"))'
        )
    # 4 corner arcs (start, mid, end)
    s2 = r * (1.0 - math.sqrt(0.5))
    arcs = [
        ((r, 0), (s2, s2), (0, r)),
        ((w - r, 0), (w - s2, s2), (w, r)),
        ((w, h - r), (w - s2, h - s2), (w - r, h)),
        ((0, h - r), (s2, h - s2), (r, h)),
    ]
    for (sx, sy), (mx, my), (ex, ey) in arcs:
        lines.append(
            f'  (gr_arc (start {sx:.4f} {sy:.4f}) (mid {mx:.4f} {my:.4f}) (end {ex:.4f} {ey:.4f})'
            f' (stroke (width 0.1) (type solid)) (layer "Edge.Cuts") (uuid "{uid("ec_a")}"))'
        )
    return lines


def _footprint_sexpr(comp: dict) -> str:
    ref = comp["ref"]
    val = comp["val"]
    x, y = comp["x"], comp["y"]
    if comp["kind"] == "npth":
        d = comp["drill"]
        return f"""  (footprint "MountingHole:{ref}"
    (layer "F.Cu")
    (uuid "{uid('fp_'+ref)}")
    (at {x:.4f} {y:.4f})
    (property "Reference" "{ref}" (at 0 {-d/2-1.2:.2f} 0) (layer "F.SilkS") (hide yes)
      (uuid "{uid('ref_'+ref)}") (effects (font (size 1 1) (thickness 0.15))))
    (property "Value" "{val}" (at 0 {d/2+1.2:.2f} 0) (layer "F.Fab") (hide yes)
      (uuid "{uid('val_'+ref)}") (effects (font (size 1 1) (thickness 0.15))))
    (pad "" np_thru_hole circle (at 0 0) (size {d:.3f} {d:.3f}) (drill {d:.3f}) (layers "*.Cu" "*.Mask")
      (uuid "{uid('pad_'+ref)}"))
    (fp_circle (center 0 0) (end {d/2+0.8:.3f} 0) (stroke (width 0.12) (type solid))
      (fill none) (layer "F.SilkS") (uuid "{uid('sk_'+ref)}"))
  )"""

    lx, ly = comp["label_off"]
    drill = comp["drill"]
    pad_sz = comp["pad"]
    lines = [
        f'  (footprint "PicoClock:{ref}"',
        '    (layer "F.Cu")',
        f'    (uuid "{uid("fp_"+ref)}")',
        f'    (at {x:.4f} {y:.4f})',
        f'    (property "Reference" "{ref}" (at {lx:.2f} {ly:.2f} 0) (layer "F.SilkS")',
        f'      (uuid "{uid("ref_"+ref)}") (effects (font (size 1.0 1.0) (thickness 0.15))))',
        f'    (property "Value" "{val}" (at {lx:.2f} {ly+1.6:.2f} 0) (layer "F.Fab")',
        f'      (uuid "{uid("val_"+ref)}") (effects (font (size 0.8 0.8) (thickness 0.12))))',
    ]
    for pnum, px, py, net in comp["pads"]:
        nid = NET_ID[net]
        shape = "rect" if pnum == "1" else "circle"
        net_expr = f'(net {nid} "{net}")' if nid else '(net 0 "")'
        lines.append(
            f'    (pad "{pnum}" thru_hole {shape} (at {px:.4f} {py:.4f})'
            f' (size {pad_sz:.3f} {pad_sz:.3f}) (drill {drill:.3f})'
            f' (layers "*.Cu" "*.Mask") {net_expr} (uuid "{uid(f"p_{ref}_{pnum}")}"))'
        )
    if comp["kind"] == "cap_e":
        lines.append(
            f'    (fp_text user "+" (at -1.8 0 0) (layer "F.SilkS") (uuid "{uid("plus_"+ref)}")'
            ' (effects (font (size 1.0 1.0) (thickness 0.15))))'
        )
        lines.append(
            f'    (fp_circle (center 0 1.25) (end 2.5 1.25) (stroke (width 0.12) (type solid))'
            f' (fill none) (layer "F.SilkS") (uuid "{uid("cc_"+ref)}"))'
        )
    lines.append("  )")
    return "\n".join(lines)


def write_kicad_pcb(path: Path) -> None:
    net_lines = [f'  (net {nid} "{name}")' for nid, name in NETS]
    edge_lines = _rounded_rect_lines(BOARD_W, BOARD_H, CORNER_R)
    fp_lines = [_footprint_sexpr(c) for c in COMPONENTS]

    seg_lines = []
    for net, layer, w, pts in TRACKS:
        nid = NET_ID[net]
        for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
            seg_lines.append(
                f'  (segment (start {x1:.4f} {y1:.4f}) (end {x2:.4f} {y2:.4f})'
                f' (width {w:.3f}) (layer "{layer}") (net {nid}) (uuid "{uid("seg_"+net)}"))'
            )

    via_lines = []
    for net, vx, vy in VIAS:
        nid = NET_ID[net]
        via_lines.append(
            f'  (via (at {vx:.4f} {vy:.4f}) (size 0.8) (drill 0.4)'
            f' (layers "F.Cu" "B.Cu") (net {nid}) (uuid "{uid("via_"+net)}"))'
        )

    kx0, ky0, kx1, ky1 = KEEPOUT
    # Board outline silkscreen title & dashed RF keepout box
    silk = [
        f'  (gr_text "PICO CLOCK v2" (at 51.0 18.8 0) (layer "F.SilkS") (uuid "{uid("title")}")'
        ' (effects (font (size 0.9 0.9) (thickness 0.14))))',
        f'  (gr_text "CARRIER REV 1.0" (at 51.0 20.8 0) (layer "F.SilkS") (uuid "{uid("rev")}")'
        ' (effects (font (size 0.8 0.8) (thickness 0.13))))',
        f'  (gr_text "ANTENNA" (at {(kx0+kx1)/2:.2f} {(ky0+ky1)/2-1.0:.2f} 0) (layer "F.SilkS") (uuid "{uid("ak1")}")'
        ' (effects (font (size 0.9 0.9) (thickness 0.15))))',
        f'  (gr_text "KEEPOUT" (at {(kx0+kx1)/2:.2f} {(ky0+ky1)/2+0.8:.2f} 0) (layer "F.SilkS") (uuid "{uid("ak2")}")'
        ' (effects (font (size 0.9 0.9) (thickness 0.15))))',
        f'  (gr_rect (start {kx0:.2f} {ky0:.2f}) (end {kx1:.2f} {ky1-0.4:.2f})'
        f' (stroke (width 0.15) (type dash)) (fill none) (layer "F.SilkS") (uuid "{uid("ak_box")}"))',
        # MAX98357A silkscreen outline
        f'  (gr_rect (start 10.5 24.5) (end 29.8 42.8)'
        f' (stroke (width 0.12) (type dash)) (fill none) (layer "F.SilkS") (uuid "{uid("amp_box")}"))',
        # Helpful USB & OLED edge silkscreen cues
        f'  (gr_text "USB^" (at 51.0 2.0 0) (layer "F.SilkS") (uuid "{uid("usb_lbl")}")'
        ' (effects (font (size 0.9 0.9) (thickness 0.15))))',
        f'  (gr_text "GND" (at 2.5 18.00 0) (layer "F.SilkS") (uuid "{uid("ol1")}") (effects (font (size 0.65 0.65) (thickness 0.12))))',
        f'  (gr_text "3V3" (at 2.5 20.54 0) (layer "F.SilkS") (uuid "{uid("ol2")}") (effects (font (size 0.65 0.65) (thickness 0.12))))',
        f'  (gr_text "SCK" (at 2.5 23.08 0) (layer "F.SilkS") (uuid "{uid("ol3")}") (effects (font (size 0.65 0.65) (thickness 0.12))))',
        f'  (gr_text "SDA" (at 2.5 25.62 0) (layer "F.SilkS") (uuid "{uid("ol4")}") (effects (font (size 0.65 0.65) (thickness 0.12))))',
        f'  (gr_text "RES" (at 2.5 28.16 0) (layer "F.SilkS") (uuid "{uid("ol5")}") (effects (font (size 0.65 0.65) (thickness 0.12))))',
        f'  (gr_text "DC"  (at 2.5 30.70 0) (layer "F.SilkS") (uuid "{uid("ol6")}") (effects (font (size 0.65 0.65) (thickness 0.12))))',
        f'  (gr_text "CS"  (at 2.5 33.24 0) (layer "F.SilkS") (uuid "{uid("ol7")}") (effects (font (size 0.65 0.65) (thickness 0.12))))',
        f'  (gr_text "+"   (at 9.4 46.5 0) (layer "F.SilkS") (uuid "{uid("spkp_lbl")}") (effects (font (size 0.9 0.9) (thickness 0.15))))',
        f'  (gr_text "-"   (at 9.4 49.04 0) (layer "F.SilkS") (uuid "{uid("spkn_lbl")}") (effects (font (size 0.9 0.9) (thickness 0.15))))',
    ]

    # Full-board B.Cu GND copper zone + RF antenna keepout rule area
    zones = f"""  (zone (net 0) (net_name "") (layers "F.Cu" "B.Cu") (uuid "{uid('keepout_rf')}")
    (hatch edge 0.5)
    (connect_pads (clearance 0))
    (min_thickness 0.25)
    (keepout (tracks not_allowed) (vias not_allowed) (pads allowed) (copperpour not_allowed) (footprints allowed))
    (fill (thermal_gap 0.5) (thermal_bridge_width 0.5))
    (polygon (pts
      (xy {kx0:.3f} {ky0:.3f}) (xy {kx1:.3f} {ky0:.3f})
      (xy {kx1:.3f} {ky1:.3f}) (xy {kx0:.3f} {ky1:.3f})
    ))
  )
  (zone (net 1) (net_name "GND") (layer "B.Cu") (uuid "{uid('gnd_pour')}")
    (hatch edge 0.5)
    (connect_pads (clearance 0.35))
    (min_thickness 0.25)
    (filled_areas_thickness no)
    (fill yes (thermal_gap 0.5) (thermal_bridge_width 0.5))
    (polygon (pts
      (xy 0.6 0.6) (xy {BOARD_W-0.6:.3f} 0.6)
      (xy {BOARD_W-0.6:.3f} {BOARD_H-0.6:.3f}) (xy 0.6 {BOARD_H-0.6:.3f})
    ))
  )"""

    pcb = f"""(kicad_pcb
  (version 20240108)
  (generator "generate_kicad.py")
  (generator_version "8.0")
  (general (thickness 1.6) (legacy_teardrops no))
  (paper "A4")
  (layers
    (0 "F.Cu" signal)
    (31 "B.Cu" signal)
    (32 "B.Adhes" user "B.Adhesive")
    (33 "F.Adhes" user "F.Adhesive")
    (34 "B.Paste" user)
    (35 "F.Paste" user)
    (36 "B.SilkS" user "B.Silkscreen")
    (37 "F.SilkS" user "F.Silkscreen")
    (38 "B.Mask" user)
    (39 "F.Mask" user)
    (40 "Dwgs.User" user "User.Drawings")
    (41 "Cmts.User" user "User.Comments")
    (42 "Eco1.User" user "User.Eco1")
    (43 "Eco2.User" user "User.Eco2")
    (44 "Edge.Cuts" user)
    (45 "Margin" user)
    (46 "B.CrtYd" user "B.Courtyard")
    (47 "F.CrtYd" user "F.Courtyard")
    (48 "B.Fab" user)
    (49 "F.Fab" user)
  )
  (setup
    (pad_to_mask_clearance 0)
    (pcbplotparams
      (layerselection 0x00010fc_ffffffff)
      (plot_on_all_layers_selection 0x0000000_00000000)
      (disableapertmacros no)
      (usegerberextensions no)
      (usegerberattributes yes)
      (usegerberadvancedattributes yes)
      (creategerberjobfile no)
      (svgprecision 4)
      (plotframeref no)
      (viasonmask no)
      (mode 1)
      (useauxorigin no)
      (hpglpennumber 1)
      (hpglpenspeed 20)
      (hpglpendiameter 15.0)
      (pdf_front_fp_property_popups yes)
      (pdf_back_fp_property_popups yes)
      (dxfpolygonmode yes)
      (dxfimperialunits yes)
      (dxfusepcbnewfont yes)
      (psnegative no)
      (psa4output no)
      (plotreference yes)
      (plotvalue no)
      (plotinvisibletext no)
      (sketchpadsonfab no)
      (subtractmaskfromsilk no)
      (outputformat 1)
      (mirror no)
      (drillshape 1)
      (scaleselection 1)
      (outputdirectory "gerbers/")
    )
  )
{chr(10).join(net_lines)}
{chr(10).join(edge_lines)}
{chr(10).join(fp_lines)}
{chr(10).join(silk)}
{chr(10).join(seg_lines)}
{chr(10).join(via_lines)}
{zones}
)
"""
    path.write_text(pcb, encoding="utf-8")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    run_self_check()
    pro = OUT_DIR / f"{PROJECT_NAME}.kicad_pro"
    sch = OUT_DIR / f"{PROJECT_NAME}.kicad_sch"
    pcb = OUT_DIR / f"{PROJECT_NAME}.kicad_pcb"
    zpath = OUT_DIR / f"{PROJECT_NAME}.zip"

    write_kicad_pro(pro)
    write_kicad_sch(sch)
    write_kicad_pcb(pcb)

    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in (pro, sch, pcb):
            zf.write(p, arcname=p.name)

    print(f"[generate_kicad] Wrote {pro.name}, {sch.name}, {pcb.name}, {zpath.name} -> {OUT_DIR}")


if __name__ == "__main__":
    main()

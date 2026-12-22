"""Parametric translucent-resin wedge enclosure for Pico Clock v2 (Alarm Edition).

Houses:
  - Raspberry Pi Pico 2 W mounted on dual 2.54 mm female headers on custom 70x56 mm carrier PCB
  - MAX98357A I2S 3W Class-D amp breakout on carrier PCB
  - 3.12" SSD1322 OLED (256x64) behind a flush 2 mm smoked/tinted acrylic faceplate
  - Downward-firing Dayton Audio CE32A-4 (32x32x16 mm) full-range speaker w/ 1.0 mm foam gasket,
    6-sector spoked floor grille (~68% open), square locating collar & clamping strap
  - Top-ridge GP14 Snooze/Alarm-Stop button + recessed rear GP15 Mode/Brightness button
  - All 14 mounting bosses sized for M2.5 x 4 mm x OD 3.5 mm knurled brass threaded inserts

Generates in cad/out_alarm/:
  - wedge_shell.stl / .step              Main translucent-resin wedge housing
  - rear_cover.stl / .step               Removable rear cover w/ USB stadium & GP15 button recess
  - speaker_retainer.stl / .step         Clamping strap for 28 mm downward-firing speaker
  - acrylic_faceplate.stl / .step / .dxf Flush 2 mm smoked/tinted acrylic lens
  - pico_clock_alarm_enclosure.step      4-part printable/cut enclosure assembly
  - pico_clock_alarm_fitcheck.step       Full fit-check assembly incl. internal showcase parts

Coordinate contract with hardware/pico_clock_carrier/generate_kicad.py:
  world_X = -51.0 + kx   (kx in [0, 70]  => X in [-51, +19])
  world_Y =  67.5 - ky   (ky in [0, 56]  => Y in [11.5, 67.5])
"""

from __future__ import annotations

import math
from pathlib import Path

from build123d import (
    Align,
    Box,
    BuildPart,
    BuildSketch,
    Circle,
    Color,
    Compound,
    Cone,
    Cylinder,
    ExportDXF,
    Locations,
    Plane,
    Polygon,
    Pos,
    Rectangle,
    RectangleRounded,
    Rot,
    Solid,
    export_step,
    export_stl,
    extrude,
    fillet,
)

# ---------------------------------------------------------------------------
# User-adjustable parameters (mm, degrees)
# ---------------------------------------------------------------------------
PARAMS = {
    # Outer wedge envelope (expanded from v1 to showcase carrier PCB + 28 mm speaker)
    "width": 120.0,
    "height": 70.0,
    "base_depth": 84.0,
    "front_angle_deg": 72.0,
    "top_ridge_depth": 16.0,
    "wall": 3.0,
    "front_wall_total": 4.2,         # 2.1 mm acrylic pocket + 2.1 mm bezel shelf
    "profile_corner_radius": 3.0,    # 2D trapezoid corner radius (Y-Z plane)
    "side_edge_fillet": 2.5,         # 3D perimeter fillet on left/right side faces

    # Single brass insert SKU for all 14 mounting bosses: M2.5 x 4 mm x OD 3.5 mm
    "insert_bore_d": 3.5,
    "insert_bore_depth": 4.5,
    "boss_od_std": 7.2,
    "boss_od_oled": 6.8,             # Clears SSD1322 glass edge (47.75 - 3.4 = 44.35 > 44.0)

    # Front smoked/tinted acrylic lens & stepped pocket
    "acrylic_w": 86.0,
    "acrylic_h": 26.0,
    "acrylic_t": 2.0,
    "acrylic_r": 1.7,
    "acrylic_clearance": 0.3,
    "acrylic_pocket_depth": 2.1,     # 0.1 mm flush-recessed
    "acrylic_pocket_r": 2.0,

    # Display aperture along front slope
    "display_center_yf": 45.5,       # Aperture bottom Z = 33.1 mm (1.30" above shell base)
    "aperture_w": 79.0,
    "aperture_h": 21.4,
    "aperture_r": 1.0,

    # SSD1322 3.12" OLED reference & 4x M2.5 brass-insert standoffs
    "oled_pcb_w": 100.5,
    "oled_pcb_h": 33.5,
    "oled_pcb_t": 1.6,
    "oled_glass_w": 88.0,
    "oled_glass_h": 27.8,
    "oled_glass_t": 2.2,
    "oled_hole_dx": 95.5,
    "oled_hole_dy": 28.5,
    "oled_standoff_proud": 3.2,      # Leaves 1.0 mm gap between glass front & bezel shelf
    "oled_header_x": -46.5,          # Left-side 7-pin header
    "oled_header_w": 2.54,
    "oled_header_h": 17.8,
    "oled_header_depth": 8.5,

    # Custom 70x56 mm Carrier PCB (matches hardware/pico_clock_carrier/generate_kicad.py)
    "carrier_x0": -51.0,
    "carrier_y_rear": 67.5,
    "carrier_w": 70.0,
    "carrier_h": 56.0,
    "carrier_t": 1.6,
    "carrier_r": 3.0,
    "carrier_standoff_h": 3.5,       # Inner floor Z=3.0 -> PCB bottom Z=6.5, top Z=8.1
    "carrier_holes_kicad": [
        (4.5, 4.5),
        (65.5, 4.5),
        (4.5, 51.5),
        (65.5, 51.5),
    ],
    "header_height": 8.5,            # 2.54 mm female headers for Pico 2 W & MAX98357A

    # Downward-firing Dayton Audio CE32A-4 (32x32x16 mm) speaker bay + 1.0 mm foam gasket
    "spk_cx": 39.0,
    "spk_cy": 39.0,                  # Shifted forward 4 mm so 16 mm speaker + gasket clears rear slope
    "spk_w": 32.0,                   # Square frame 32 x 32 mm
    "spk_h": 16.0,                   # Overall depth 16 mm
    "spk_r": 2.5,                    # Corner radius on frame reference
    "spk_gasket_t": 1.0,             # 1.0 mm closed-cell EVA foam gasket under front rim
    "spk_collar_inner": 32.6,        # 0.3 mm slip clearance per side
    "spk_collar_wall": 2.0,          # 36.6 x 36.6 mm outer; right edge fuses into X=+57 inner wall
    "spk_collar_h": 3.5,             # Engages 1.0 mm gasket + 2.5 mm of speaker frame
    "spk_grille_od": 25.0,           # Leaves 3.5 mm flat sealing ledge around 32 mm frame
    "spk_hub_d": 7.0,                # Central hub of 6-sector spoked grille
    "spk_spoke_w": 2.2,              # 3 crossing spokes at 0/60/120 deg (well above 0.8 mm SLA min)
    "spk_post_dy": 20.5,             # Posts at cy +/- 20.5 -> (39.0, 18.5) & (39.0, 59.5)
    "spk_post_h": 17.5,              # Z=3.0..20.5 (1 mm gasket + 16 mm speaker + 0.5 mm rear foam pad)
    "spk_retainer_t": 3.0,
    "spk_screw_through_d": 2.8,      # M2.5 clearance

    # 4x underside silicone rubber foot recesses (recommend 10x5-6 mm soft feet -> 4.4-5.4 mm gap)
    "foot_x": 48.0,
    "foot_y_front": 12.0,
    "foot_y_rear": 72.0,
    "foot_recess_d": 10.5,
    "foot_recess_depth": 0.6,

    # Removable rear cover & 4x M2.5 CSK bosses
    "cover_clearance": 0.3,
    "cover_yr_min": 5.5,
    "cover_yr_max": 77.5,
    "cover_pocket_r": 2.0,
    "cover_boss_x": 51.0,
    "cover_boss_yr_bot": 13.0,
    "cover_boss_yr_top": 71.0,
    "cover_boss_depth": 5.5,
    "cover_csk_through_d": 2.8,
    "cover_csk_head_d": 5.2,

    # Horizontal Micro-USB stadium cutout on rear cover (aligned to Pico 2 W on 8.5 mm headers)
    "usb_w": 16.0,
    "usb_h": 11.0,
    "usb_r": 4.5,
    "usb_center_z": 19.1,            # PCB top 8.1 + hdr 8.5 + Pico 1.0 + USB mid 1.5 = 19.1

    # Buttons (both 7 mm panel-mount momentary pushbuttons)
    "btn_through_d": 7.2,
    "btn_top_recess_d": 10.5,
    "btn_top_recess_depth": 0.8,
    "btn_rear_yr": 53.0,
    "btn_rear_recess_d": 11.0,
    "btn_rear_recess_depth": 1.2,
}


# ---------------------------------------------------------------------------
# Frames & helpers
# ---------------------------------------------------------------------------
def _compute_frames(p: dict) -> dict:
    h = p["height"]
    d = p["base_depth"]
    a_front = math.radians(p["front_angle_deg"])
    y_ft = h / math.tan(a_front)
    y_rt = y_ft + p["top_ridge_depth"]
    dx_rear = d - y_rt
    if dx_rear <= 5.0:
        raise ValueError(f"Rear slope run too small ({dx_rear:.2f} mm).")
    a_rear = math.atan2(h, dx_rear)
    front_len = h / math.sin(a_front)
    rear_len = math.hypot(h, dx_rear)

    poly_yz = [(0.0, 0.0), (y_ft, h), (y_rt, h), (d, 0.0)]

    # x_dir=(1,0,0), z_dir=(0,-sin,cos) => y_dir=(0, cos, sin) (UP front slope)
    front_plane = Plane(
        origin=(0.0, 0.0, 0.0),
        x_dir=(1.0, 0.0, 0.0),
        z_dir=(0.0, -math.sin(a_front), math.cos(a_front)),
    )
    # x_dir=(-1,0,0), z_dir=(0,sin,cos) => y_dir=(0, -cos, sin) (UP rear slope)
    rear_plane = Plane(
        origin=(0.0, d, 0.0),
        x_dir=(-1.0, 0.0, 0.0),
        z_dir=(0.0, math.sin(a_rear), math.cos(a_rear)),
    )
    return {
        "a_front": a_front,
        "a_rear": a_rear,
        "y_ft": y_ft,
        "y_rt": y_rt,
        "y_top_c": 0.5 * (y_ft + y_rt),
        "front_len": front_len,
        "rear_len": rear_len,
        "poly_yz": poly_yz,
        "front_plane": front_plane,
        "rear_plane": rear_plane,
    }


def _kicad_to_world(p: dict, kx: float, ky: float) -> tuple[float, float]:
    return (p["carrier_x0"] + kx, p["carrier_y_rear"] - ky)


def _yz_prism_solid(poly_yz: list[tuple[float, float]], x_width: float, corner_r: float = 0.0) -> Solid:
    yz_plane = Plane(origin=(0.0, 0.0, 0.0), x_dir=(0.0, 1.0, 0.0), z_dir=(1.0, 0.0, 0.0))
    with BuildSketch(yz_plane) as sk:
        Polygon(*poly_yz, align=None)
        if corner_r > 0.0:
            fillet(sk.vertices(), radius=corner_r)
    return extrude(sk.sketch, amount=x_width / 2.0, both=True)


def _single_solid(shape, label: str, color: Color) -> Solid:
    if isinstance(shape, Compound):
        shape = sorted(shape.solids(), key=lambda s: s.volume, reverse=True)[0]
    shape.label = label
    shape.color = color
    return shape


# ---------------------------------------------------------------------------
# Printable enclosure parts
# ---------------------------------------------------------------------------
def build_wedge_shell(p: dict, f: dict) -> Solid:
    w_outer = p["width"]
    w_inner = w_outer - 2.0 * p["wall"]
    fp: Plane = f["front_plane"]
    rp: Plane = f["rear_plane"]

    # 1. Outer wedge prism with 2D profile corner radii & 3D side fillets
    outer = _yz_prism_solid(f["poly_yz"], w_outer, corner_r=p["profile_corner_radius"])
    if p["side_edge_fillet"] > 0.0:
        side_edges = outer.edges().filter_by(lambda e: abs(e.center().X) > (w_outer / 2.0 - 0.1))
        outer = fillet(side_edges, radius=p["side_edge_fillet"])

    # 2. Inner cavity (capped at rear inner plane so bottom/top rear rim stays solid)
    z_bot = p["wall"]
    z_top = p["height"] - p["wall"]
    y_f_bot = z_bot / math.tan(f["a_front"]) + p["front_wall_total"] / math.sin(f["a_front"])
    y_f_top = z_top / math.tan(f["a_front"]) + p["front_wall_total"] / math.sin(f["a_front"])
    cavity_raw = _yz_prism_solid(
        [(y_f_bot, z_bot), (y_f_top, z_top), (p["base_depth"] + 12.0, z_top), (p["base_depth"] + 12.0, z_bot)],
        w_inner,
    )
    with BuildPart() as bp_rear_keep:
        with BuildSketch(rp.offset(-p["wall"])):
            with Locations((0.0, 0.5 * f["rear_len"])):
                Rectangle(w_outer + 10.0, f["rear_len"] + 20.0)
        extrude(amount=p["wall"] + 20.0)
    cavity = cavity_raw - bp_rear_keep.part

    # 3. Rear stepped cover seat pocket
    yr_c = 0.5 * (p["cover_yr_min"] + p["cover_yr_max"])
    yr_h = p["cover_yr_max"] - p["cover_yr_min"]
    with BuildPart() as bp_pocket:
        with BuildSketch(rp.offset(-p["wall"])):
            with Locations((0.0, yr_c)):
                RectangleRounded(w_inner, yr_h, radius=p["cover_pocket_r"])
        extrude(amount=p["wall"] + 6.0)
    shell = (outer - cavity) - bp_pocket.part

    # 4. Front stepped acrylic pocket & viewing aperture
    ap_yf = p["display_center_yf"]
    pocket_w = p["acrylic_w"] + 2.0 * p["acrylic_clearance"]
    pocket_h = p["acrylic_h"] + 2.0 * p["acrylic_clearance"]
    with BuildPart() as bp_front:
        with BuildSketch(fp.offset(-p["acrylic_pocket_depth"])):
            with Locations((0.0, ap_yf)):
                RectangleRounded(pocket_w, pocket_h, radius=p["acrylic_pocket_r"])
        extrude(amount=p["acrylic_pocket_depth"] + 2.0)
        with BuildSketch(fp.offset(-(p["front_wall_total"] + 1.5))):
            with Locations((0.0, ap_yf)):
                RectangleRounded(p["aperture_w"], p["aperture_h"], radius=p["aperture_r"])
        extrude(amount=p["front_wall_total"] + 3.0)
    shell = shell - bp_front.part

    # 5. Top-ridge GP14 Snooze/Alarm-Stop button cutout + subtle recess
    top_y = f["y_top_c"]
    top_z = p["height"]
    with BuildPart() as bp_top_btn:
        with Locations(Pos(0.0, top_y, top_z - p["wall"] - 1.5)):
            Cylinder(
                radius=p["btn_through_d"] / 2.0,
                height=p["wall"] + 3.0,
                align=(Align.CENTER, Align.CENTER, Align.MIN),
            )
        with Locations(Pos(0.0, top_y, top_z - p["btn_top_recess_depth"])):
            Cylinder(
                radius=p["btn_top_recess_d"] / 2.0,
                height=p["btn_top_recess_depth"] + 1.0,
                align=(Align.CENTER, Align.CENTER, Align.MIN),
            )
    shell = shell - bp_top_btn.part

    # Speaker center (6-sector spoked grille is cut after Step 10 so nothing can seal it)
    sx, sy = p["spk_cx"], p["spk_cy"]

    # 7. 4x underside silicone rubber foot recesses
    foot_pts = [
        (-p["foot_x"], p["foot_y_front"]),
        (p["foot_x"], p["foot_y_front"]),
        (-p["foot_x"], p["foot_y_rear"]),
        (p["foot_x"], p["foot_y_rear"]),
    ]
    with BuildPart() as bp_feet:
        for fx, fy in foot_pts:
            with Locations(Pos(fx, fy, -0.2)):
                Cylinder(
                    radius=p["foot_recess_d"] / 2.0,
                    height=p["foot_recess_depth"] + 0.2,
                    align=(Align.CENTER, Align.CENTER, Align.MIN),
                )
    shell = shell - bp_feet.part

    # 8. 4x OLED M2.5 brass-insert standoffs on front inner wall
    ins_r = p["insert_bore_d"] / 2.0
    ins_d = p["insert_bore_depth"]
    z_oled_seat = -(p["front_wall_total"] + p["oled_standoff_proud"])
    oled_dx = p["oled_hole_dx"] / 2.0
    oled_dy = p["oled_hole_dy"] / 2.0
    oled_pts = [
        (-oled_dx, ap_yf - oled_dy),
        (oled_dx, ap_yf - oled_dy),
        (-oled_dx, ap_yf + oled_dy),
        (oled_dx, ap_yf + oled_dy),
    ]
    with BuildPart() as bp_oled_b:
        with Locations(fp.offset(z_oled_seat)):
            with Locations(*oled_pts):
                Cylinder(
                    radius=p["boss_od_oled"] / 2.0,
                    height=p["oled_standoff_proud"] + 0.5,
                    align=(Align.CENTER, Align.CENTER, Align.MIN),
                )
    with BuildPart() as bp_oled_h:
        with Locations(fp.offset(z_oled_seat - 0.1)):
            with Locations(*oled_pts):
                Cylinder(
                    radius=ins_r,
                    height=ins_d + 0.1,
                    align=(Align.CENTER, Align.CENTER, Align.MIN),
                )
    shell = (shell + bp_oled_b.part) - bp_oled_h.part

    # 9. 4x Carrier PCB M2.5 brass-insert standoffs on inner floor (Z=3.0..6.5)
    pcb_pts = [_kicad_to_world(p, kx, ky) for kx, ky in p["carrier_holes_kicad"]]
    with BuildPart() as bp_pcb_b:
        with Locations(Pos(0.0, 0.0, p["wall"] - 0.5)):
            with Locations(*pcb_pts):
                Cylinder(
                    radius=p["boss_od_std"] / 2.0,
                    height=p["carrier_standoff_h"] + 0.5,
                    align=(Align.CENTER, Align.CENTER, Align.MIN),
                )
    with BuildPart() as bp_pcb_h:
        with Locations(Pos(0.0, 0.0, p["wall"] + p["carrier_standoff_h"] - ins_d)):
            with Locations(*pcb_pts):
                Cylinder(
                    radius=ins_r,
                    height=ins_d + 0.1,
                    align=(Align.CENTER, Align.CENTER, Align.MIN),
                )
    shell = (shell + bp_pcb_b.part) - bp_pcb_h.part

    # 10. Square CE32A-4 locating collar (hollow perimeter frame fused to +X wall, -X wire notch) + 2x clamp posts
    col_in = p["spk_collar_inner"]
    col_out = col_in + 2.0 * p["spk_collar_wall"]
    with BuildPart() as bp_spk_collar:
        with BuildSketch(Plane.XY.offset(p["wall"] - 0.4)):
            with Locations((sx, sy)):
                RectangleRounded(col_out, col_out, radius=p["spk_r"] + p["spk_collar_wall"])
        extrude(amount=p["spk_collar_h"] + 0.4)
    with BuildPart() as bp_spk_cut:
        with BuildSketch(Plane.XY.offset(p["wall"] - 0.6)):
            with Locations((sx, sy)):
                RectangleRounded(col_in, col_in, radius=p["spk_r"] + 0.3)
        extrude(amount=p["spk_collar_h"] + 1.5)
        # -X wire exit notch toward carrier PCB J3
        with Locations(Pos(sx - col_out / 2.0, sy, p["wall"] + p["spk_gasket_t"])):
            Box(8.0, 6.0, p["spk_collar_h"] + 1.0, align=(Align.CENTER, Align.CENTER, Align.MIN))
    spk_collar = bp_spk_collar.part - bp_spk_cut.part

    spk_post_pts = [(sx, sy - p["spk_post_dy"]), (sx, sy + p["spk_post_dy"])]
    with BuildPart() as bp_spk_posts:
        with Locations(Pos(0.0, 0.0, p["wall"] - 0.5)):
            with Locations(*spk_post_pts):
                Cylinder(
                    radius=p["boss_od_std"] / 2.0,
                    height=p["spk_post_h"] + 0.5,
                    align=(Align.CENTER, Align.CENTER, Align.MIN),
                )
    with BuildPart() as bp_spk_holes:
        with Locations(Pos(0.0, 0.0, p["wall"] + p["spk_post_h"] - ins_d)):
            with Locations(*spk_post_pts):
                Cylinder(
                    radius=ins_r,
                    height=ins_d + 0.1,
                    align=(Align.CENTER, Align.CENTER, Align.MIN),
                )
    shell = ((shell + spk_collar) + bp_spk_posts.part) - bp_spk_holes.part

    # 10b. Cut downward-firing CE32A-4 6-sector spoked acoustic grille (~67.8% open area)
    # Placed AFTER Step 10 so the locating collar can never leave a floor membrane across the slots.
    with BuildPart() as bp_grille_disc:
        with Locations(Pos(sx, sy, -0.5)):
            Cylinder(
                radius=p["spk_grille_od"] / 2.0,
                height=p["wall"] + 1.5,
                align=(Align.CENTER, Align.CENTER, Align.MIN),
            )
    with BuildPart() as bp_grille_keep:
        with Locations(Pos(sx, sy, -0.6)):
            Cylinder(
                radius=p["spk_hub_d"] / 2.0,
                height=p["wall"] + 1.7,
                align=(Align.CENTER, Align.CENTER, Align.MIN),
            )
        for ang in (0.0, 60.0, 120.0):
            with Locations(Pos(sx, sy, -0.6) * Rot(0.0, 0.0, ang)):
                Box(
                    p["spk_grille_od"] + 1.0,
                    p["spk_spoke_w"],
                    p["wall"] + 1.7,
                    align=(Align.CENTER, Align.CENTER, Align.MIN),
                )
    shell = shell - (bp_grille_disc.part - bp_grille_keep.part)

    # 11. 4x rear cover M2.5 brass-insert bosses with integral side-wall gussets
    bx = p["cover_boss_x"]
    by_bot, by_top = p["cover_boss_yr_bot"], p["cover_boss_yr_top"]
    boss_pts = [(-bx, by_bot), (bx, by_bot), (-bx, by_top), (bx, by_top)]
    boss_d = p["cover_boss_depth"]
    boss_z0 = -p["wall"] - boss_d
    half_inner_w = w_inner / 2.0
    with BuildPart() as bp_rb:
        with Locations(rp.offset(boss_z0)):
            with Locations(*boss_pts):
                Cylinder(
                    radius=p["boss_od_std"] / 2.0,
                    height=boss_d,
                    align=(Align.CENTER, Align.CENTER, Align.MIN),
                )
            for sign in (-1.0, 1.0):
                cx = sign * 0.5 * (bx + half_inner_w + 0.6)
                rib_w = (half_inner_w + 0.6) - bx
                for by in (by_bot, by_top):
                    with Locations((cx, by)):
                        Box(rib_w, p["boss_od_std"], boss_d, align=(Align.CENTER, Align.CENTER, Align.MIN))
    with BuildPart() as bp_rh:
        with Locations(rp.offset(-p["wall"] - ins_d)):
            with Locations(*boss_pts):
                Cylinder(
                    radius=ins_r,
                    height=ins_d + 0.2,
                    align=(Align.CENTER, Align.CENTER, Align.MIN),
                )
    shell = (shell + bp_rb.part) - bp_rh.part

    # Translucent frosted SLA resin preview color
    return _single_solid(shell, "wedge_shell", Color(0.76, 0.84, 0.90, 0.52))


def build_rear_cover(p: dict, f: dict) -> Solid:
    rp: Plane = f["rear_plane"]
    w_inner = p["width"] - 2.0 * p["wall"]
    clr = p["cover_clearance"]
    cover_w = w_inner - 2.0 * clr
    yr_min = p["cover_yr_min"] + clr
    yr_max = p["cover_yr_max"] - clr
    yr_c = 0.5 * (yr_min + yr_max)
    yr_h = yr_max - yr_min
    t = p["wall"]

    with BuildPart() as bp:
        with BuildSketch(rp.offset(-t)):
            with Locations((0.0, yr_c)):
                RectangleRounded(cover_w, yr_h, radius=max(0.5, p["cover_pocket_r"] - clr))
        extrude(amount=t)
    cover = bp.part

    # 4x M2.5 flat-head countersunk screw holes
    bx = p["cover_boss_x"]
    boss_pts = [
        (-bx, p["cover_boss_yr_bot"]),
        (bx, p["cover_boss_yr_bot"]),
        (-bx, p["cover_boss_yr_top"]),
        (bx, p["cover_boss_yr_top"]),
    ]
    csk_depth = 0.5 * (p["cover_csk_head_d"] - p["cover_csk_through_d"])
    with BuildPart() as bp_csk:
        with Locations(rp.offset(-t - 0.5)):
            with Locations(*boss_pts):
                Cylinder(
                    radius=p["cover_csk_through_d"] / 2.0,
                    height=t + 1.0,
                    align=(Align.CENTER, Align.CENTER, Align.MIN),
                )
        with Locations(rp.offset(-csk_depth)):
            with Locations(*boss_pts):
                Cone(
                    bottom_radius=p["cover_csk_through_d"] / 2.0,
                    top_radius=p["cover_csk_head_d"] / 2.0,
                    height=csk_depth,
                    align=(Align.CENTER, Align.CENTER, Align.MIN),
                )
    cover = cover - bp_csk.part

    # Recessed GP15 Mode/Brightness button cutout
    btn_pt = (0.0, p["btn_rear_yr"])
    with BuildPart() as bp_btn:
        with Locations(rp.offset(-t - 0.5)):
            with Locations(btn_pt):
                Cylinder(
                    radius=p["btn_through_d"] / 2.0,
                    height=t + 1.0,
                    align=(Align.CENTER, Align.CENTER, Align.MIN),
                )
        with Locations(rp.offset(-p["btn_rear_recess_depth"])):
            with Locations(btn_pt):
                Cylinder(
                    radius=p["btn_rear_recess_d"] / 2.0,
                    height=p["btn_rear_recess_depth"] + 0.5,
                    align=(Align.CENTER, Align.CENTER, Align.MIN),
                )
    cover = cover - bp_btn.part

    # Horizontal world-axis Micro-USB stadium cutout aligned straight with Pico 2 W port
    usb_plane = Plane(
        origin=(0.0, p["base_depth"] - 30.0, p["usb_center_z"]),
        x_dir=(-1.0, 0.0, 0.0),
        z_dir=(0.0, 1.0, 0.0),
    )
    with BuildSketch(usb_plane) as sk_usb:
        RectangleRounded(p["usb_w"], p["usb_h"], radius=p["usb_r"])
    usb_cutter = extrude(sk_usb.sketch, amount=40.0)
    bb = usb_cutter.bounding_box()
    assert abs(bb.center().Z - p["usb_center_z"]) < 0.05, f"USB stadium Z misaligned: {bb.center().Z}"
    cover = cover - usb_cutter

    return _single_solid(cover, "rear_cover", Color(0.68, 0.76, 0.84, 0.58))


def build_speaker_retainer(p: dict) -> Solid:
    sx, sy = p["spk_cx"], p["spk_cy"]
    z0 = p["wall"] + p["spk_post_h"]
    t = p["spk_retainer_t"]
    post_dy = p["spk_post_dy"]

    with BuildPart() as bp:
        with BuildSketch(Plane.XY.offset(z0)):
            with Locations((sx, sy)):
                RectangleRounded(8.6, 2.0 * post_dy + 8.6, radius=4.2)
            with Locations((sx, sy)):
                # Central pad ring spreads clamp force cleanly across speaker magnet cup
                Circle(radius=10.5)
        extrude(amount=t)
    retainer = bp.part
    with BuildPart() as bp_holes:
        with Locations(Pos(sx, sy - post_dy, z0 - 0.5), Pos(sx, sy + post_dy, z0 - 0.5)):
            Cylinder(
                radius=p["spk_screw_through_d"] / 2.0,
                height=t + 1.0,
                align=(Align.CENTER, Align.CENTER, Align.MIN),
            )
    retainer = retainer - bp_holes.part
    return _single_solid(retainer, "speaker_retainer", Color(0.65, 0.74, 0.82, 0.85))


def build_acrylic_faceplate(p: dict, f: dict) -> Solid:
    fp: Plane = f["front_plane"]
    with BuildPart() as bp:
        with BuildSketch(fp.offset(-p["acrylic_pocket_depth"])):
            with Locations((0.0, p["display_center_yf"])):
                RectangleRounded(p["acrylic_w"], p["acrylic_h"], radius=p["acrylic_r"])
        extrude(amount=p["acrylic_t"])
    return _single_solid(bp.part, "acrylic_faceplate", Color(0.06, 0.10, 0.16, 0.55))


# ---------------------------------------------------------------------------
# Internal showcase reference models (fitcheck assembly only)
# ---------------------------------------------------------------------------
def build_carrier_pcb_ref(p: dict) -> Solid:
    cx = p["carrier_x0"] + p["carrier_w"] / 2.0
    cy = p["carrier_y_rear"] - p["carrier_h"] / 2.0
    z_bot = p["wall"] + p["carrier_standoff_h"]
    z_top = z_bot + p["carrier_t"]
    with BuildPart() as bp:
        with BuildSketch(Plane.XY.offset(z_bot)):
            with Locations((cx, cy)):
                RectangleRounded(p["carrier_w"], p["carrier_h"], radius=p["carrier_r"])
        extrude(amount=p["carrier_t"])
        # Dual 20-pin female headers for Pico 2 W (8.5 mm tall)
        for kx in (42.11, 59.89):
            hx, hy = _kicad_to_world(p, kx, 27.4)
            with Locations(Pos(hx, hy, z_top)):
                Box(2.54, 50.8, p["header_height"], align=(Align.CENTER, Align.CENTER, Align.MIN))
        # MAX98357A breakout floating on 7-pin header (kx=11..29, ky=25..42.5)
        ax, ay = _kicad_to_world(p, 20.0, 33.6)
        with Locations(Pos(ax, ay, z_top + p["header_height"])):
            Box(18.5, 17.5, 1.6, align=(Align.CENTER, Align.CENTER, Align.MIN))
        # 2x bulk electrolytic caps (C1, C3)
        for kx, ky in ((13.5, 13.25), (35.0, 19.25)):
            ex, ey = _kicad_to_world(p, kx, ky)
            with Locations(Pos(ex, ey, z_top)):
                Cylinder(radius=2.5, height=7.0, align=(Align.CENTER, Align.CENTER, Align.MIN))
    return _single_solid(bp.part, "carrier_pcb_ref", Color(0.08, 0.22, 0.14, 1.0))


def build_pico2w_ref(p: dict) -> Solid:
    z_pcb = p["wall"] + p["carrier_standoff_h"] + p["carrier_t"] + p["header_height"]
    px, py = _kicad_to_world(p, 51.0, 27.5)
    with BuildPart() as bp:
        with Locations(Pos(px, py, z_pcb)):
            Box(21.0, 51.0, 1.0, align=(Align.CENTER, Align.CENTER, Align.MIN))
        # Micro-USB receptacle facing rear (+Y)
        with Locations(Pos(px, py + 25.5 + 1.3 - 2.75, z_pcb + 1.0)):
            Box(8.0, 5.5, 3.0, align=(Align.CENTER, Align.CENTER, Align.MIN))
        # RF shield can near front (-Y)
        with Locations(Pos(px, py - 14.5, z_pcb + 1.0)):
            Box(12.0, 11.0, 2.2, align=(Align.CENTER, Align.CENTER, Align.MIN))
    return _single_solid(bp.part, "pico_2w_ref", Color(0.10, 0.56, 0.26, 1.0))


def build_ssd1322_ref(p: dict, f: dict) -> Solid:
    fp: Plane = f["front_plane"]
    ap_yf = p["display_center_yf"]
    z_pcb_front = -(p["front_wall_total"] + p["oled_standoff_proud"])
    with BuildPart() as bp:
        with Locations(fp.offset(z_pcb_front - p["oled_pcb_t"])):
            with Locations((0.0, ap_yf)):
                Box(p["oled_pcb_w"], p["oled_pcb_h"], p["oled_pcb_t"], align=(Align.CENTER, Align.CENTER, Align.MIN))
        with Locations(fp.offset(z_pcb_front)):
            with Locations((0.0, ap_yf)):
                Box(p["oled_glass_w"], p["oled_glass_h"], p["oled_glass_t"], align=(Align.CENTER, Align.CENTER, Align.MIN))
        with Locations(fp.offset(z_pcb_front - p["oled_pcb_t"] - p["oled_header_depth"])):
            with Locations((p["oled_header_x"], ap_yf)):
                Box(p["oled_header_w"], p["oled_header_h"], p["oled_header_depth"], align=(Align.CENTER, Align.CENTER, Align.MIN))
    return _single_solid(bp.part, "ssd1322_oled_ref", Color(0.06, 0.26, 0.58, 1.0))


def build_speaker_ce32a_ref(p: dict) -> Solid:
    """Dayton Audio CE32A-4 (32x32x16 mm) seated on 1.0 mm closed-cell foam gasket ring."""
    sx, sy = p["spk_cx"], p["spk_cy"]
    z0 = p["wall"]
    gt = p["spk_gasket_t"]
    with BuildPart() as bp:
        # 1.0 mm EVA foam sealing gasket under front rim (contacts inner floor at Z=3.0)
        with BuildSketch(Plane.XY.offset(z0)):
            with Locations((sx, sy)):
                RectangleRounded(p["spk_w"], p["spk_w"], radius=p["spk_r"])
        extrude(amount=gt)
        # 32x32x6 mm square frame
        with BuildSketch(Plane.XY.offset(z0 + gt)):
            with Locations((sx, sy)):
                RectangleRounded(p["spk_w"], p["spk_w"], radius=p["spk_r"])
        extrude(amount=6.0)
        # Tapered rear basket
        with Locations(Pos(sx, sy, z0 + gt + 6.0)):
            Cone(bottom_radius=13.5, top_radius=9.5, height=5.0, align=(Align.CENTER, Align.CENTER, Align.MIN))
        # Neodymium magnet cup (total speaker height 16.0 mm -> Z=4.0..20.0)
        with Locations(Pos(sx, sy, z0 + gt + 11.0)):
            Cylinder(radius=9.0, height=5.0, align=(Align.CENTER, Align.CENTER, Align.MIN))
    return _single_solid(bp.part, "dayton_ce32a_ref", Color(0.20, 0.22, 0.25, 1.0))


# ---------------------------------------------------------------------------
# Build, verify, and export
# ---------------------------------------------------------------------------
def build_all(export_files: bool = True) -> Compound:
    f = _compute_frames(PARAMS)

    wedge_shell = build_wedge_shell(PARAMS, f)
    rear_cover = build_rear_cover(PARAMS, f)
    spk_retainer = build_speaker_retainer(PARAMS)
    acrylic = build_acrylic_faceplate(PARAMS, f)

    carrier_ref = build_carrier_pcb_ref(PARAMS)
    pico_ref = build_pico2w_ref(PARAMS)
    oled_ref = build_ssd1322_ref(PARAMS, f)
    speaker_ref = build_speaker_ce32a_ref(PARAMS)

    parts = [wedge_shell, rear_cover, spk_retainer, acrylic, carrier_ref, pico_ref, oled_ref, speaker_ref]

    for part in parts:
        assert part.is_valid, f"Invalid B-Rep solid: {part.label}"

    ap_bottom_z = (PARAMS["display_center_yf"] - PARAMS["aperture_h"] / 2.0) * math.sin(f["a_front"])
    ap_top_z = (PARAMS["display_center_yf"] + PARAMS["aperture_h"] / 2.0) * math.sin(f["a_front"])
    assert 25.4 <= ap_bottom_z <= 38.1, f"Aperture bottom Z={ap_bottom_z:.2f} mm outside 1.0-1.5 in target!"

    # Confirm all 6 spoked speaker grille sectors are 100% open through-holes (no residual floor membrane)
    sx, sy = PARAMS["spk_cx"], PARAMS["spk_cy"]
    for ang_deg in (30.0, 90.0, 150.0, 210.0, 270.0, 330.0):
        px = sx + 8.0 * math.cos(math.radians(ang_deg))
        py = sy + 8.0 * math.sin(math.radians(ang_deg))
        with BuildPart() as bp_probe:
            with Locations(Pos(px, py, -1.0)):
                Cylinder(radius=1.0, height=11.0, align=(Align.CENTER, Align.CENTER, Align.MIN))
        probe_inter = wedge_shell.intersect(bp_probe.part)
        if probe_inter is None:
            pvol = 0.0
        elif hasattr(probe_inter, "volume"):
            pvol = float(probe_inter.volume)
        else:
            pvol = float(sum(s.volume for s in probe_inter))
        assert pvol < 1e-6, f"Speaker grille sector at {ang_deg:.0f} deg is blocked ({pvol:.4f} mm^3)!"

    for i in range(len(parts)):
        for j in range(i + 1, len(parts)):
            inter = parts[i].intersect(parts[j])
            if inter is None:
                vol = 0.0
            elif hasattr(inter, "volume"):
                vol = float(inter.volume)
            else:
                vol = float(sum(s.volume for s in inter))
            assert vol < 1e-4, f"Interference between {parts[i].label} and {parts[j].label}: {vol:.4f} mm^3"

    print(
        f"[pico-clock v2 CAD] OK | envelope={PARAMS['width']}x{PARAMS['base_depth']}x{PARAMS['height']} mm | "
        f"front={PARAMS['front_angle_deg']:.1f} deg | rear={math.degrees(f['a_rear']):.1f} deg | "
        f"aperture_Z={ap_bottom_z:.2f}..{ap_top_z:.2f} mm ({ap_bottom_z/25.4:.2f} in above shell base)"
    )

    out_dir = Path(__file__).resolve().parent / "out_alarm"
    if export_files:
        out_dir.mkdir(parents=True, exist_ok=True)
        for p_obj in (wedge_shell, rear_cover, spk_retainer, acrylic):
            export_stl(p_obj, str(out_dir / f"{p_obj.label}.stl"))
            export_step(p_obj, str(out_dir / f"{p_obj.label}.step"))

        with BuildSketch() as sk_dxf:
            RectangleRounded(PARAMS["acrylic_w"], PARAMS["acrylic_h"], radius=PARAMS["acrylic_r"])
        exporter = ExportDXF(unit="mm")
        exporter.add_shape(sk_dxf.sketch)
        exporter.write(str(out_dir / "acrylic_faceplate.dxf"))

        enclosure_asm = Compound(
            label="pico_clock_alarm_enclosure",
            children=[wedge_shell, rear_cover, spk_retainer, acrylic],
        )
        export_step(enclosure_asm, str(out_dir / "pico_clock_alarm_enclosure.step"))

    fitcheck_asm = Compound(label="pico_clock_alarm_fitcheck", children=parts)
    if export_files:
        export_step(fitcheck_asm, str(out_dir / "pico_clock_alarm_fitcheck.step"))
        print(f"[pico-clock v2 CAD] Exported deliverables to {out_dir}")

    return fitcheck_asm


result = build_all(export_files=True)
part = result

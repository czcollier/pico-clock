"""Parametric 3D-printable wedge enclosure for the Pico 2 W + 3.12" SSD1322 OLED clock.

Generates:
  - cad/out/wedge_shell.stl / .step         Main triangular wedge housing
  - cad/out/rear_cover.stl / .step          Removable rear access cover w/ USB arch & GP15 button recess
  - cad/out/acrylic_faceplate.stl / .dxf    Flush 2 mm smoked/tinted acrylic front lens
  - cad/out/pico_clock_enclosure.step       3-part enclosure assembly
  - cad/out/pico_clock_fitcheck.step        5-part fit-check assembly incl. reference OLED & Pico 2 W

Run directly inside the GemCAD Build123d venv or via `cadquery_or_build123d_execute`.
All dimensions are in millimeters (mm).
"""

from __future__ import annotations

import math
from pathlib import Path

from build123d import (
    Align,
    Axis,
    Box,
    BuildLine,
    BuildPart,
    BuildSketch,
    Color,
    Compound,
    Cylinder,
    ExportDXF,
    Location,
    Locations,
    Mode,
    Plane,
    Polygon,
    Pos,
    Rectangle,
    RectangleRounded,
    Rot,
    Solid,
    Vector,
    chamfer,
    export_step,
    export_stl,
    extrude,
    fillet,
    make_face,
)

# ---------------------------------------------------------------------------
# User-adjustable parameters (mm, degrees)
# ---------------------------------------------------------------------------
PARAMS = {
    # Outer wedge envelope
    "width": 114.0,
    "height": 68.0,
    "base_depth": 74.0,
    "front_angle_deg": 72.0,       # Steepness of front face from horizontal
    "top_ridge_depth": 12.0,       # Flat top strip depth
    "wall": 3.0,                   # Side, top, bottom, and rear-cover thickness
    "front_wall_total": 4.2,       # 2.1 mm acrylic pocket + 2.1 mm bezel shelf
    "profile_corner_radius": 3.0,  # 2D trapezoid corner radius (Y-Z plane)
    "side_edge_fillet": 2.5,       # 3D perimeter fillet on left/right side faces

    # Front smoked/tinted acrylic lens & pocket
    "acrylic_w": 86.0,
    "acrylic_h": 26.0,
    "acrylic_t": 2.0,
    "acrylic_r": 1.7,
    "acrylic_clearance": 0.3,      # Per side (pocket = acrylic + 2 * clearance)
    "acrylic_pocket_depth": 2.1,   # 0.1 mm recessed below front outer face
    "acrylic_pocket_r": 2.0,

    # Display aperture & placement along front slope
    "display_center_yf": 43.3,     # Slant distance from bottom-front edge (gives ~31 mm Z below window)
    "aperture_w": 79.0,            # Frames 76.78 mm active area with ~1.11 mm/side margin
    "aperture_h": 21.4,            # Frames 19.18 mm active area with ~1.11 mm/side margin
    "aperture_r": 1.0,

    # SSD1322 3.12" OLED reference & M2.5 corner standoffs
    "oled_pcb_w": 100.5,
    "oled_pcb_h": 33.5,
    "oled_pcb_t": 1.6,
    "oled_glass_w": 88.0,
    "oled_glass_h": 27.8,
    "oled_glass_t": 2.2,
    "oled_hole_dx": 95.5,          # Adjustable to match specific SSD1322 PCB revision
    "oled_hole_dy": 28.5,
    "oled_standoff_od": 6.0,
    "oled_standoff_proud": 3.2,    # Leaves 1.0 mm gap between glass front and inner bezel shelf
    "oled_pilot_d": 2.2,           # M2.5 self-tapping pilot diameter
    "oled_pilot_depth": 5.0,
    "oled_header_x": -46.5,        # 7-pin header X offset on rear of PCB (left side from front view)
    "oled_header_w": 2.54,
    "oled_header_h": 17.8,         # 7 * 2.54 mm
    "oled_header_depth": 8.5,

    # Raspberry Pi Pico 2 W reference & M2 bottom standoffs
    "pico_w": 21.0,
    "pico_len": 51.0,
    "pico_t": 1.0,
    "pico_y_front": 13.0,          # Distance from front bottom edge (Y = 0) to Pico front edge
    "pico_hole_dx": 11.4,
    "pico_hole_dy": 47.0,
    "pico_standoff_od": 4.6,
    "pico_standoff_h": 3.0,        # Inner floor Z=3.0 -> Pico bottom Z=6.0
    "pico_pilot_d": 1.7,           # M2 self-tapping pilot diameter
    "pico_pilot_depth": 4.5,
    "pico_usb_w": 8.0,
    "pico_usb_len": 5.5,
    "pico_usb_h": 3.0,
    "pico_usb_protrude": 1.3,      # Past rear edge of Pico PCB

    # Removable rear cover & 4x M2.5 CSK bosses
    "cover_clearance": 0.3,        # Perimeter clearance per side
    "cover_yr_min": 5.5,           # Pocket bottom along rear slope (clears inner floor & R3 fillet)
    "cover_yr_max": 74.5,          # Pocket top along rear slope
    "cover_pocket_r": 2.0,
    "cover_boss_x": 48.5,          # Boss center ±X from centerline
    "cover_boss_yr_bot": 12.5,     # Lower boss slant position
    "cover_boss_yr_top": 66.5,     # Upper boss slant position
    "cover_boss_od": 8.0,
    "cover_boss_depth": 5.5,       # Inward past inner face of rear cover
    "cover_pilot_d": 2.2,          # M2.5 self-tapping pilot diameter
    "cover_pilot_depth": 5.0,
    "cover_csk_through_d": 2.8,    # M2.5 clearance hole
    "cover_csk_head_d": 5.2,       # M2.5 90-deg flat-head countersink diameter

    # Rear-bottom horizontal Micro-USB arch cutout (world axes)
    "usb_arch_w": 16.0,
    "usb_arch_z_min": 3.0,         # Flush with inner bottom floor (no thin sliver)
    "usb_arch_z_max": 14.0,        # Plenty of clearance for molded micro-USB plug
    "usb_arch_r": 4.0,

    # GP15 button recess on rear cover
    "btn_yr": 46.0,
    "btn_through_d": 7.2,          # Fits 7 mm panel-mount tactile pushbutton
    "btn_recess_d": 11.0,
    "btn_recess_depth": 1.2,
}


# ---------------------------------------------------------------------------
# Derived geometry & orthonormal planes
# ---------------------------------------------------------------------------
def _compute_frames(p: dict) -> dict:
    h = p["height"]
    d = p["base_depth"]
    a_front = math.radians(p["front_angle_deg"])
    y_ft = h / math.tan(a_front)
    y_rt = y_ft + p["top_ridge_depth"]
    dx_rear = d - y_rt
    if dx_rear <= 5.0:
        raise ValueError(f"Rear slope run too small ({dx_rear:.2f} mm); check height/base_depth/front_angle_deg.")
    a_rear = math.atan2(h, dx_rear)
    front_len = h / math.sin(a_front)
    rear_len = math.hypot(h, dx_rear)

    # Outer polygon vertices in (Y, Z)
    poly_yz = [
        (0.0, 0.0),
        (y_ft, h),
        (y_rt, h),
        (d, 0.0),
    ]

    # Front plane: origin (0,0,0), X=+X, Y=up slope, Z=outward normal
    front_plane = Plane(
        origin=(0.0, 0.0, 0.0),
        x_dir=(1.0, 0.0, 0.0),
        z_dir=(0.0, -math.sin(a_front), math.cos(a_front)),
    )

    # Rear plane: origin (0,D,0), X=-X (right when facing back), Y=up slope, Z=outward normal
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
        "front_len": front_len,
        "rear_len": rear_len,
        "poly_yz": poly_yz,
        "front_plane": front_plane,
        "rear_plane": rear_plane,
    }


def _yz_prism_solid(poly_yz: list[tuple[float, float]], x_width: float, corner_r: float = 0.0) -> Solid:
    """Create a solid extruded symmetrically along X from a 2D (Y, Z) polygon."""
    yz_plane = Plane(origin=(0.0, 0.0, 0.0), x_dir=(0.0, 1.0, 0.0), z_dir=(1.0, 0.0, 0.0))
    with BuildSketch(yz_plane) as sk:
        Polygon(*poly_yz, align=None)
        if corner_r > 0.0:
            fillet(sk.vertices(), radius=corner_r)
    return extrude(sk.sketch, amount=x_width / 2.0, both=True)


def _rounded_rect_arch(width: float, height: float, top_r: float) -> BuildSketch:
    """2D arch profile centered on X=0, flat bottom at Y=0, rounded top at Y=height."""
    hw = width / 2.0
    r = min(top_r, hw - 0.05, height - 0.05)
    with BuildSketch() as sk:
        with BuildLine():
            from build123d import CenterArc, Line
            Line((-hw, 0.0), (hw, 0.0))
            Line((hw, 0.0), (hw, height - r))
            CenterArc((hw - r, height - r), r, 0.0, 90.0)
            Line((hw - r, height), (-hw + r, height))
            CenterArc((-hw + r, height - r), r, 90.0, 90.0)
            Line((-hw, height - r), (-hw, 0.0))
        make_face()
    return sk


def _usb_arch_cutter(p: dict) -> Solid:
    """World-axis horizontal arch cutter through the rear-bottom wall."""
    w = p["usb_arch_w"]
    z0 = p["usb_arch_z_min"]
    z1 = p["usb_arch_z_max"]
    h = z1 - z0
    r = p["usb_arch_r"]
    # x_dir=(-1,0,0), z_dir=(0,1,0) => y_dir = z x x = (0,0,+1) (+Z up!)
    cut_plane = Plane(
        origin=(0.0, p["base_depth"] - 18.0, z0),
        x_dir=(-1.0, 0.0, 0.0),
        z_dir=(0.0, 1.0, 0.0),
    )
    arch_sk = _rounded_rect_arch(w, h, r)
    cutter = extrude(cut_plane * arch_sk.sketch, amount=30.0)
    bb = cutter.bounding_box()
    assert abs(bb.min.Z - z0) < 0.05 and abs(bb.max.Z - z1) < 0.05, (
        f"USB arch cutter Z bounds wrong: {bb.min.Z:.2f}..{bb.max.Z:.2f} (expected {z0}..{z1})"
    )
    return cutter


def _inner_cavity_poly(p: dict, f: dict) -> list[tuple[float, float]]:
    """Compute inner (Y, Z) cavity polygon offset inward from outer walls."""
    w = p["wall"]
    wf = p["front_wall_total"]
    a_f = f["a_front"]
    a_r = f["a_rear"]
    h = p["height"]
    d = p["base_depth"]

    z_bot = w
    z_top = h - w

    # Front inner line: Y = Z / tan(a_f) + wf / sin(a_f)
    y_f_bot = z_bot / math.tan(a_f) + wf / math.sin(a_f)
    y_f_top = z_top / math.tan(a_f) + wf / math.sin(a_f)

    # Extend past outer rear face so rear stays completely open for cover pocket
    y_r_bot = d + 10.0
    y_r_top = d + 10.0
    # Slight trim irrelevant because rear pocket cuts flush
    return [
        (y_f_bot, z_bot),
        (y_f_top, z_top),
        (y_r_top, z_top),
        (y_r_bot, z_bot),
    ]


# ---------------------------------------------------------------------------
# Enclosure part builders
# ---------------------------------------------------------------------------
def build_wedge_shell(p: dict, f: dict) -> Solid:
    w_outer = p["width"]
    w_inner = w_outer - 2.0 * p["wall"]
    fp: Plane = f["front_plane"]
    rp: Plane = f["rear_plane"]

    # 1. Outer trapezoid solid with 2D corner fillets
    outer = _yz_prism_solid(f["poly_yz"], w_outer, corner_r=p["profile_corner_radius"])

    # 2. Apply 3D perimeter fillets on left/right side faces
    if p["side_edge_fillet"] > 0.0:
        side_edges = outer.edges().filter_by(lambda e: abs(e.center().X) > (w_outer / 2.0 - 0.1))
        outer = fillet(side_edges, radius=p["side_edge_fillet"])

    # 3. Cut internal hollow cavity (capped at rear wall inner plane so top/bottom rear rim stays solid)
    inner_poly = _inner_cavity_poly(p, f)
    cavity = _yz_prism_solid(inner_poly, w_inner, corner_r=0.0)
    with BuildPart() as bp_rear_keep:
        with BuildSketch(rp.offset(-p["wall"])):
            with Locations((0.0, 0.5 * f["rear_len"])):
                Rectangle(w_outer + 10.0, f["rear_len"] + 20.0)
        extrude(amount=p["wall"] + 20.0)
    cavity_capped = cavity - bp_rear_keep.part

    # 4. Cut rear stepped cover seat pocket (3.0 mm deep perpendicular to rear face)
    yr_min = p["cover_yr_min"]
    yr_max = p["cover_yr_max"]
    yr_c = 0.5 * (yr_min + yr_max)
    yr_h = yr_max - yr_min
    with BuildPart() as bp_pocket:
        with BuildSketch(rp.offset(-p["wall"])):
            with Locations((0.0, yr_c)):
                RectangleRounded(w_inner, yr_h, radius=p["cover_pocket_r"])
        extrude(amount=p["wall"] + 6.0)
    shell = (outer - cavity_capped) - bp_pocket.part

    # 5. Cut front stepped acrylic pocket + viewing aperture
    ap_yf = p["display_center_yf"]
    pocket_w = p["acrylic_w"] + 2.0 * p["acrylic_clearance"]
    pocket_h = p["acrylic_h"] + 2.0 * p["acrylic_clearance"]
    with BuildPart() as bp_front_cuts:
        with BuildSketch(fp.offset(-p["acrylic_pocket_depth"])):
            with Locations((0.0, ap_yf)):
                RectangleRounded(pocket_w, pocket_h, radius=p["acrylic_pocket_r"])
        extrude(amount=p["acrylic_pocket_depth"] + 2.0)
        with BuildSketch(fp.offset(-(p["front_wall_total"] + 1.5))):
            with Locations((0.0, ap_yf)):
                RectangleRounded(p["aperture_w"], p["aperture_h"], radius=p["aperture_r"])
        extrude(amount=p["front_wall_total"] + 3.0)
    shell = shell - bp_front_cuts.part

    # 6. Add 4x SSD1322 M2.5 corner standoffs (embedded 0.5 mm into front inner wall)
    z_inner_front = -p["front_wall_total"]
    z_oled_seat = z_inner_front - p["oled_standoff_proud"]
    oled_dx = p["oled_hole_dx"] / 2.0
    oled_dy = p["oled_hole_dy"] / 2.0
    oled_pts = [
        (-oled_dx, ap_yf - oled_dy),
        (oled_dx, ap_yf - oled_dy),
        (-oled_dx, ap_yf + oled_dy),
        (oled_dx, ap_yf + oled_dy),
    ]
    with BuildPart() as bp_oled_boss:
        with Locations(fp.offset(z_oled_seat)):
            with Locations(*oled_pts):
                Cylinder(
                    radius=p["oled_standoff_od"] / 2.0,
                    height=p["oled_standoff_proud"] + 0.5,
                    align=(Align.CENTER, Align.CENTER, Align.MIN),
                )
    with BuildPart() as bp_oled_holes:
        with Locations(fp.offset(z_oled_seat - 0.1)):
            with Locations(*oled_pts):
                Cylinder(
                    radius=p["oled_pilot_d"] / 2.0,
                    height=p["oled_pilot_depth"] + 0.1,
                    align=(Align.CENTER, Align.CENTER, Align.MIN),
                )
    shell = (shell + bp_oled_boss.part) - bp_oled_holes.part

    # 7. Add 4x Pico 2 W M2 bottom standoffs (embedded 0.5 mm into inner floor Z=3.0)
    pico_yc = p["pico_y_front"] + p["pico_len"] / 2.0
    pico_dx = p["pico_hole_dx"] / 2.0
    pico_dy = p["pico_hole_dy"] / 2.0
    pico_pts = [
        (-pico_dx, pico_yc - pico_dy),
        (pico_dx, pico_yc - pico_dy),
        (-pico_dx, pico_yc + pico_dy),
        (pico_dx, pico_yc + pico_dy),
    ]
    z_floor = p["wall"]
    z_pico_top = z_floor + p["pico_standoff_h"]
    with BuildPart() as bp_pico_boss:
        with Locations(Pos(0.0, 0.0, z_floor - 0.5)):
            with Locations(*pico_pts):
                Cylinder(
                    radius=p["pico_standoff_od"] / 2.0,
                    height=p["pico_standoff_h"] + 0.5,
                    align=(Align.CENTER, Align.CENTER, Align.MIN),
                )
    with BuildPart() as bp_pico_holes:
        with Locations(Pos(0.0, 0.0, z_pico_top - p["pico_pilot_depth"])):
            with Locations(*pico_pts):
                Cylinder(
                    radius=p["pico_pilot_d"] / 2.0,
                    height=p["pico_pilot_depth"] + 0.1,
                    align=(Align.CENTER, Align.CENTER, Align.MIN),
                )
    shell = (shell + bp_pico_boss.part) - bp_pico_holes.part

    # 8. Add 4x rear cover M2.5 corner screw bosses with integral side-wall gussets
    bx = p["cover_boss_x"]
    by_bot = p["cover_boss_yr_bot"]
    by_top = p["cover_boss_yr_top"]
    boss_r = p["cover_boss_od"] / 2.0
    boss_d = p["cover_boss_depth"]
    boss_z0 = -p["wall"] - boss_d
    boss_pts = [(-bx, by_bot), (bx, by_bot), (-bx, by_top), (bx, by_top)]
    half_inner_w = w_inner / 2.0
    with BuildPart() as bp_rear_boss:
        with Locations(rp.offset(boss_z0)):
            with Locations(*boss_pts):
                Cylinder(
                    radius=boss_r,
                    height=boss_d,
                    align=(Align.CENTER, Align.CENTER, Align.MIN),
                )
            # Integral gusset ribs fusing each boss cleanly into the side wall (+0.6 mm overlap)
            for sx in (-1.0, 1.0):
                cx = sx * 0.5 * (bx + half_inner_w + 0.6)
                rib_w = (half_inner_w + 0.6) - bx
                for by in (by_bot, by_top):
                    with Locations((cx, by)):
                        Box(
                            rib_w,
                            p["cover_boss_od"],
                            boss_d,
                            align=(Align.CENTER, Align.CENTER, Align.MIN),
                        )
    # Trim slight overhang on rear face of bosses to stay strictly at z_r <= -wall
    with BuildPart() as bp_rear_holes:
        with Locations(rp.offset(-p["wall"] - p["cover_pilot_depth"])):
            with Locations(*boss_pts):
                Cylinder(
                    radius=p["cover_pilot_d"] / 2.0,
                    height=p["cover_pilot_depth"] + 0.2,
                    align=(Align.CENTER, Align.CENTER, Align.MIN),
                )
    shell = (shell + bp_rear_boss.part) - bp_rear_holes.part

    # 9. Cut lower-rear Micro-USB entry clearance arch cleanly through bottom lip
    shell = shell - _usb_arch_cutter(p)

    # Extract single largest solid if any artifact exists
    if isinstance(shell, Compound):
        solids = sorted(shell.solids(), key=lambda s: s.volume, reverse=True)
        shell = solids[0]
    shell.label = "wedge_shell"
    shell.color = Color(0.45, 0.47, 0.50, 1.0)
    return shell


def build_rear_cover(p: dict, f: dict) -> Solid:
    rp: Plane = f["rear_plane"]
    w_inner = p["width"] - 2.0 * p["wall"]
    clr = p["cover_clearance"]
    cover_w = w_inner - 2.0 * clr
    yr_min = p["cover_yr_min"] + clr
    yr_max = p["cover_yr_max"] - clr
    yr_c = 0.5 * (yr_min + yr_max)
    yr_h = yr_max - yr_min
    cover_r = max(0.5, p["cover_pocket_r"] - clr)
    t = p["wall"]

    # Base flat cover plate sitting flush at z_r = 0..-wall
    with BuildPart() as bp:
        with BuildSketch(rp.offset(-t)):
            with Locations((0.0, yr_c)):
                RectangleRounded(cover_w, yr_h, radius=cover_r)
        extrude(amount=t)
    cover = bp.part

    # Cut 4x M2.5 flat-head countersunk screw holes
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
        # 90-degree countersink cone on exterior face (z_r = 0)
        from build123d import Cone
        with Locations(rp.offset(-csk_depth)):
            with Locations(*boss_pts):
                Cone(
                    bottom_radius=p["cover_csk_through_d"] / 2.0,
                    top_radius=p["cover_csk_head_d"] / 2.0,
                    height=csk_depth,
                    align=(Align.CENTER, Align.CENTER, Align.MIN),
                )
    cover = cover - bp_csk.part

    # Cut GP15 recessed tactile/panel-mount button cutout on centerline
    btn_pt = (0.0, p["btn_yr"])
    with BuildPart() as bp_btn:
        with Locations(rp.offset(-t - 0.5)):
            with Locations(btn_pt):
                Cylinder(
                    radius=p["btn_through_d"] / 2.0,
                    height=t + 1.0,
                    align=(Align.CENTER, Align.CENTER, Align.MIN),
                )
        with Locations(rp.offset(-p["btn_recess_depth"])):
            with Locations(btn_pt):
                Cylinder(
                    radius=p["btn_recess_d"] / 2.0,
                    height=p["btn_recess_depth"] + 0.5,
                    align=(Align.CENTER, Align.CENTER, Align.MIN),
                )
    cover = cover - bp_btn.part

    # Cut matching world-axis Micro-USB arch notch through bottom center
    cover = cover - _usb_arch_cutter(p)

    if isinstance(cover, Compound):
        solids = sorted(cover.solids(), key=lambda s: s.volume, reverse=True)
        cover = solids[0]
    cover.label = "rear_cover"
    cover.color = Color(0.35, 0.37, 0.40, 1.0)
    return cover


def build_acrylic_faceplate(p: dict, f: dict) -> Solid:
    fp: Plane = f["front_plane"]
    with BuildPart() as bp:
        with BuildSketch(fp.offset(-p["acrylic_pocket_depth"])):
            with Locations((0.0, p["display_center_yf"])):
                RectangleRounded(p["acrylic_w"], p["acrylic_h"], radius=p["acrylic_r"])
        extrude(amount=p["acrylic_t"])
    plate = bp.part
    plate.label = "acrylic_faceplate"
    plate.color = Color(0.08, 0.12, 0.18, 0.55)
    return plate


def build_ssd1322_reference(p: dict, f: dict) -> Solid:
    fp: Plane = f["front_plane"]
    ap_yf = p["display_center_yf"]
    z_pcb_front = -(p["front_wall_total"] + p["oled_standoff_proud"])
    with BuildPart() as bp:
        # PCB
        with Locations(fp.offset(z_pcb_front - p["oled_pcb_t"])):
            with Locations((0.0, ap_yf)):
                Box(
                    p["oled_pcb_w"],
                    p["oled_pcb_h"],
                    p["oled_pcb_t"],
                    align=(Align.CENTER, Align.CENTER, Align.MIN),
                )
        # OLED glass panel on front of PCB
        with Locations(fp.offset(z_pcb_front)):
            with Locations((0.0, ap_yf)):
                Box(
                    p["oled_glass_w"],
                    p["oled_glass_h"],
                    p["oled_glass_t"],
                    align=(Align.CENTER, Align.CENTER, Align.MIN),
                )
        # 7-pin 2.54 mm rear header
        with Locations(fp.offset(z_pcb_front - p["oled_pcb_t"] - p["oled_header_depth"])):
            with Locations((p["oled_header_x"], ap_yf)):
                Box(
                    p["oled_header_w"],
                    p["oled_header_h"],
                    p["oled_header_depth"],
                    align=(Align.CENTER, Align.CENTER, Align.MIN),
                )
    oled = bp.part
    oled.label = "ssd1322_oled_ref"
    oled.color = Color(0.05, 0.25, 0.55, 1.0)
    return oled


def build_pico2w_reference(p: dict) -> Solid:
    z_pcb_bot = p["wall"] + p["pico_standoff_h"]
    y_front = p["pico_y_front"]
    y_rear = y_front + p["pico_len"]
    y_c = 0.5 * (y_front + y_rear)
    with BuildPart() as bp:
        # PCB
        with Locations(Pos(0.0, y_c, z_pcb_bot)):
            Box(
                p["pico_w"],
                p["pico_len"],
                p["pico_t"],
                align=(Align.CENTER, Align.CENTER, Align.MIN),
            )
        # Micro-USB receptacle facing straight out rear-bottom
        usb_y_rear = y_rear + p["pico_usb_protrude"]
        usb_y_c = usb_y_rear - 0.5 * p["pico_usb_len"]
        with Locations(Pos(0.0, usb_y_c, z_pcb_bot + p["pico_t"])):
            Box(
                p["pico_usb_w"],
                p["pico_usb_len"],
                p["pico_usb_h"],
                align=(Align.CENTER, Align.CENTER, Align.MIN),
            )
        # RF shield can on top of Pico 2 W (front end)
        with Locations(Pos(0.0, y_front + 11.0, z_pcb_bot + p["pico_t"])):
            Box(
                12.0,
                11.0,
                2.2,
                align=(Align.CENTER, Align.CENTER, Align.MIN),
            )
    pico = bp.part
    pico.label = "pico_2w_ref"
    pico.color = Color(0.10, 0.52, 0.24, 1.0)
    return pico


# ---------------------------------------------------------------------------
# Build, verify, and export
# ---------------------------------------------------------------------------
def build_all(export_files: bool = True) -> Compound:
    f = _compute_frames(PARAMS)

    wedge_shell = build_wedge_shell(PARAMS, f)
    rear_cover = build_rear_cover(PARAMS, f)
    acrylic = build_acrylic_faceplate(PARAMS, f)
    oled_ref = build_ssd1322_reference(PARAMS, f)
    pico_ref = build_pico2w_reference(PARAMS)

    parts = [wedge_shell, rear_cover, acrylic, oled_ref, pico_ref]

    # 1. Validity checks
    for part in parts:
        assert part.is_valid, f"Invalid B-Rep solid: {part.label}"

    # 2. Verify display aperture vertical height is within 1.0"-1.5" (25.4-38.1 mm)
    ap_bottom_yf = PARAMS["display_center_yf"] - PARAMS["aperture_h"] / 2.0
    ap_bottom_z = ap_bottom_yf * math.sin(f["a_front"])
    ap_top_z = (PARAMS["display_center_yf"] + PARAMS["aperture_h"] / 2.0) * math.sin(f["a_front"])
    assert 25.4 <= ap_bottom_z <= 38.1, (
        f"Aperture bottom Z={ap_bottom_z:.2f} mm outside 25.4-38.1 mm (1.0-1.5 in) target!"
    )

    # 3. Verify zero pairwise boolean interference across all 5 parts
    for i in range(len(parts)):
        for j in range(i + 1, len(parts)):
            inter = parts[i].intersect(parts[j])
            if inter is None:
                vol = 0.0
            elif hasattr(inter, "volume"):
                vol = float(inter.volume)
            else:
                vol = float(sum(s.volume for s in inter))
            assert vol < 1e-4, (
                f"Interference detected between {parts[i].label} and {parts[j].label}: {vol:.4f} mm^3"
            )

    print(
        f"[pico-clock CAD] OK | envelope={PARAMS['width']}x{PARAMS['base_depth']}x{PARAMS['height']} mm | "
        f"front={PARAMS['front_angle_deg']:.1f} deg | rear={math.degrees(f['a_rear']):.1f} deg | "
        f"aperture_Z={ap_bottom_z:.2f}..{ap_top_z:.2f} mm ({ap_bottom_z/25.4:.2f} in above desk)"
    )

    if export_files:
        out_dir = Path(__file__).resolve().parent / "out"
        out_dir.mkdir(parents=True, exist_ok=True)

        export_stl(wedge_shell, str(out_dir / "wedge_shell.stl"))
        export_step(wedge_shell, str(out_dir / "wedge_shell.step"))
        export_stl(rear_cover, str(out_dir / "rear_cover.stl"))
        export_step(rear_cover, str(out_dir / "rear_cover.step"))
        export_stl(acrylic, str(out_dir / "acrylic_faceplate.stl"))

        # Export 2D cutting DXF for the smoked/tinted acrylic faceplate
        with BuildSketch() as sk_dxf:
            RectangleRounded(PARAMS["acrylic_w"], PARAMS["acrylic_h"], radius=PARAMS["acrylic_r"])
        exporter = ExportDXF(unit="mm")
        exporter.add_shape(sk_dxf.sketch)
        exporter.write(str(out_dir / "acrylic_faceplate.dxf"))

        enclosure_asm = Compound(
            label="pico_clock_enclosure",
            children=[wedge_shell, rear_cover, acrylic],
        )
        export_step(enclosure_asm, str(out_dir / "pico_clock_enclosure.step"))

    # Separate copies for fitcheck assembly so anytree parent pointers stay clean
    fitcheck_asm = Compound(label="pico_clock_fitcheck", children=parts)
    if export_files:
        export_step(fitcheck_asm, str(out_dir / "pico_clock_fitcheck.step"))
        print(f"[pico-clock CAD] Exported deliverables to {out_dir}")

    return fitcheck_asm


result = build_all(export_files=True)
part = result

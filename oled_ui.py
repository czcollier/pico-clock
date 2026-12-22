"""Pure-Python 4-bit grayscale OLED canvas, fonts, icons, and clock UI layout.

Runs at C speed on MicroPython using `framebuf.GS4_HMSB` when available, and
falls back to an identical pure-Python GS4_HMSB implementation on CPython so
the entire UI layout can be unit-tested and visually inspected on host.
"""

try:
    import framebuf
except ImportError:
    framebuf = None

import math

import dtformat
import weather

# 4-bit grayscale brightness presets:
# (name, contrast_0_255, master_0_15, precharge_v_0_31, second_precharge_0_15)
BRIGHTNESS_PRESETS = (
    ("Night", 0x30, 0x01, 0x17, 0x04),
    ("Low",   0x50, 0x04, 0x19, 0x05),
    ("Med",   0x80, 0x09, 0x1C, 0x06),
    ("High",  0xBF, 0x0F, 0x1F, 0x08),
)
BRIGHTNESS_MODES = ("Auto", "High", "Med", "Low", "Night")
_MODE_TO_PRESET = {
    "Night": 0,
    "Low": 1,
    "Med": 2,
    "High": 3,
}

# Subtle 3x3 px burn-in mitigation orbit (offsets stay within 0..2 px)
PIXEL_SHIFT_PATH = (
    (1, 1), (2, 1), (2, 2), (1, 2),
    (0, 2), (0, 1), (0, 0), (1, 0), (2, 0),
)

_ASCII_RAMP = " .:-=+*#%@"

# Default unlit 7-segment ghost brightness (0=off, 1=faint, 2=subtle AA)
DEFAULT_GHOST_COLOR = 2
# Default local 24h hour to switch the weather forecast from today to tomorrow
DEFAULT_TOMORROW_HOUR = 12
_CLASSIC_SEG_CACHE = {}


class Canvas:
    """256x64 4-bit grayscale framebuffer matching MicroPython GS4_HMSB.

    Byte layout: index = (x + y * width) >> 1; even x uses high nibble (<< 4),
    odd x uses low nibble (& 0x0F).
    """

    def __init__(self, width=256, height=64):
        if width % 2 != 0:
            raise ValueError("Canvas width must be even for GS4_HMSB")
        self.width = width
        self.height = height
        self.buf = bytearray((width * height) // 2)
        if framebuf is not None:
            self._fb = framebuf.FrameBuffer(
                self.buf, width, height, framebuf.GS4_HMSB
            )
        else:
            self._fb = None

    def clear(self, color=0):
        c = color & 0x0F
        if self._fb is not None:
            self._fb.fill(c)
            return
        fill_byte = (c << 4) | c
        self.buf[:] = bytes((fill_byte,)) * len(self.buf)

    def pixel(self, x, y, color):
        x = int(x)
        y = int(y)
        if x < 0 or y < 0 or x >= self.width or y >= self.height:
            return
        c = color & 0x0F
        if self._fb is not None:
            self._fb.pixel(x, y, c)
            return
        idx = (x + y * self.width) >> 1
        if x & 1:
            self.buf[idx] = (self.buf[idx] & 0xF0) | c
        else:
            self.buf[idx] = (self.buf[idx] & 0x0F) | (c << 4)

    def get_pixel(self, x, y):
        x = int(x)
        y = int(y)
        if x < 0 or y < 0 or x >= self.width or y >= self.height:
            return 0
        if self._fb is not None:
            return self._fb.pixel(x, y)
        idx = (x + y * self.width) >> 1
        if x & 1:
            return self.buf[idx] & 0x0F
        return self.buf[idx] >> 4

    def max_pixel(self, x, y, color):
        x = int(x)
        y = int(y)
        if x < 0 or y < 0 or x >= self.width or y >= self.height:
            return
        c = color & 0x0F
        if c > self.get_pixel(x, y):
            self.pixel(x, y, c)

    def hline(self, x, y, w, color):
        x = int(x)
        y = int(y)
        w = int(w)
        if w <= 0 or y < 0 or y >= self.height:
            return
        x0 = max(0, x)
        x1 = min(self.width, x + w)
        if x1 <= x0:
            return
        c = color & 0x0F
        if self._fb is not None:
            self._fb.hline(x0, y, x1 - x0, c)
            return
        for px in range(x0, x1):
            self.pixel(px, y, c)

    def vline(self, x, y, h, color):
        x = int(x)
        y = int(y)
        h = int(h)
        if h <= 0 or x < 0 or x >= self.width:
            return
        y0 = max(0, y)
        y1 = min(self.height, y + h)
        if y1 <= y0:
            return
        c = color & 0x0F
        if self._fb is not None:
            self._fb.vline(x, y0, y1 - y0, c)
            return
        for py in range(y0, y1):
            self.pixel(x, py, c)

    def fill_rect(self, x, y, w, h, color):
        x = int(x)
        y = int(y)
        w = int(w)
        h = int(h)
        if w <= 0 or h <= 0:
            return
        x0 = max(0, x)
        y0 = max(0, y)
        x1 = min(self.width, x + w)
        y1 = min(self.height, y + h)
        if x1 <= x0 or y1 <= y0:
            return
        c = color & 0x0F
        if self._fb is not None:
            self._fb.fill_rect(x0, y0, x1 - x0, y1 - y0, c)
            return
        for py in range(y0, y1):
            self.hline(x0, py, x1 - x0, c)

    def rect(self, x, y, w, h, color):
        if w <= 0 or h <= 0:
            return
        self.hline(x, y, w, color)
        self.hline(x, y + h - 1, w, color)
        self.vline(x, y, h, color)
        self.vline(x + w - 1, y, h, color)

    def blit_sprite(self, x, y, rows, color_scale=15):
        """Draw a tuple of hex-nibble strings ('0' transparent, '1'..'F' shade)."""
        scale = max(0, min(15, int(color_scale)))
        if scale == 0:
            return
        for dy, row in enumerate(rows):
            py = y + dy
            if py < 0 or py >= self.height:
                continue
            for dx, ch in enumerate(row):
                if ch == "0" or ch == "." or ch == " ":
                    continue
                val = int(ch, 16)
                if val <= 0:
                    continue
                if scale < 15:
                    val = (val * scale + 7) // 15
                    if val < 1:
                        val = 1
                self.pixel(x + dx, py, val)

    def to_ascii(self, step_x=1, step_y=1):
        """Render the framebuffer as multi-line ASCII art for host inspection."""
        lines = []
        max_idx = len(_ASCII_RAMP) - 1
        for y in range(0, self.height, step_y):
            chars = []
            for x in range(0, self.width, step_x):
                v = self.get_pixel(x, y)
                idx = (v * max_idx + 7) // 15
                chars.append(_ASCII_RAMP[idx])
            lines.append("".join(chars))
        return "\n".join(lines)


# Standard 5x7 ASCII bitmap font (columns left-to-right; bit 0 = top row)
FONT_5X7 = {
    " ": (0x00, 0x00, 0x00, 0x00, 0x00),
    "!": (0x00, 0x00, 0x5F, 0x00, 0x00),
    '"': (0x00, 0x07, 0x00, 0x07, 0x00),
    "#": (0x14, 0x7F, 0x14, 0x7F, 0x14),
    "$": (0x24, 0x2A, 0x7F, 0x2A, 0x12),
    "%": (0x23, 0x13, 0x08, 0x64, 0x62),
    "&": (0x36, 0x49, 0x55, 0x22, 0x50),
    "'": (0x00, 0x05, 0x03, 0x00, 0x00),
    "(": (0x00, 0x1C, 0x22, 0x41, 0x00),
    ")": (0x00, 0x41, 0x22, 0x1C, 0x00),
    "*": (0x14, 0x08, 0x3E, 0x08, 0x14),
    "+": (0x08, 0x08, 0x3E, 0x08, 0x08),
    ",": (0x00, 0x50, 0x30, 0x00, 0x00),
    "-": (0x08, 0x08, 0x08, 0x08, 0x08),
    ".": (0x00, 0x60, 0x60, 0x00, 0x00),
    "/": (0x20, 0x10, 0x08, 0x04, 0x02),
    "0": (0x3E, 0x51, 0x49, 0x45, 0x3E),
    "1": (0x00, 0x42, 0x7F, 0x40, 0x00),
    "2": (0x42, 0x61, 0x51, 0x49, 0x46),
    "3": (0x21, 0x41, 0x45, 0x4B, 0x31),
    "4": (0x18, 0x14, 0x12, 0x7F, 0x10),
    "5": (0x27, 0x45, 0x45, 0x45, 0x39),
    "6": (0x3C, 0x4A, 0x49, 0x49, 0x30),
    "7": (0x01, 0x71, 0x09, 0x05, 0x03),
    "8": (0x36, 0x49, 0x49, 0x49, 0x36),
    "9": (0x06, 0x49, 0x49, 0x29, 0x1E),
    ":": (0x00, 0x36, 0x36, 0x00, 0x00),
    ";": (0x00, 0x56, 0x36, 0x00, 0x00),
    "<": (0x08, 0x14, 0x22, 0x41, 0x00),
    "=": (0x14, 0x14, 0x14, 0x14, 0x14),
    ">": (0x00, 0x41, 0x22, 0x14, 0x08),
    "?": (0x02, 0x01, 0x51, 0x09, 0x06),
    "@": (0x32, 0x49, 0x79, 0x41, 0x3E),
    "A": (0x7E, 0x11, 0x11, 0x11, 0x7E),
    "B": (0x7F, 0x49, 0x49, 0x49, 0x36),
    "C": (0x3E, 0x41, 0x41, 0x41, 0x22),
    "D": (0x7F, 0x41, 0x41, 0x22, 0x1C),
    "E": (0x7F, 0x49, 0x49, 0x49, 0x41),
    "F": (0x7F, 0x09, 0x09, 0x09, 0x01),
    "G": (0x3E, 0x41, 0x49, 0x49, 0x7A),
    "H": (0x7F, 0x08, 0x08, 0x08, 0x7F),
    "I": (0x00, 0x41, 0x7F, 0x41, 0x00),
    "J": (0x20, 0x40, 0x41, 0x3F, 0x01),
    "K": (0x7F, 0x08, 0x14, 0x22, 0x41),
    "L": (0x7F, 0x40, 0x40, 0x40, 0x40),
    "M": (0x7F, 0x02, 0x0C, 0x02, 0x7F),
    "N": (0x7F, 0x04, 0x08, 0x10, 0x7F),
    "O": (0x3E, 0x41, 0x41, 0x41, 0x3E),
    "P": (0x7F, 0x09, 0x09, 0x09, 0x06),
    "Q": (0x3E, 0x41, 0x51, 0x21, 0x5E),
    "R": (0x7F, 0x09, 0x19, 0x29, 0x46),
    "S": (0x46, 0x49, 0x49, 0x49, 0x31),
    "T": (0x01, 0x01, 0x7F, 0x01, 0x01),
    "U": (0x3F, 0x40, 0x40, 0x40, 0x3F),
    "V": (0x1F, 0x20, 0x40, 0x20, 0x1F),
    "W": (0x3F, 0x40, 0x38, 0x40, 0x3F),
    "X": (0x63, 0x14, 0x08, 0x14, 0x63),
    "Y": (0x07, 0x08, 0x70, 0x08, 0x07),
    "Z": (0x61, 0x51, 0x49, 0x45, 0x43),
    "[": (0x00, 0x7F, 0x41, 0x41, 0x00),
    "\\": (0x02, 0x04, 0x08, 0x10, 0x20),
    "]": (0x00, 0x41, 0x41, 0x7F, 0x00),
    "^": (0x04, 0x02, 0x01, 0x02, 0x04),
    "_": (0x40, 0x40, 0x40, 0x40, 0x40),
    "`": (0x00, 0x01, 0x02, 0x04, 0x00),
    "a": (0x20, 0x54, 0x54, 0x54, 0x78),
    "b": (0x7F, 0x48, 0x44, 0x44, 0x38),
    "c": (0x38, 0x44, 0x44, 0x44, 0x20),
    "d": (0x38, 0x44, 0x44, 0x48, 0x7F),
    "e": (0x38, 0x54, 0x54, 0x54, 0x18),
    "f": (0x08, 0x7E, 0x09, 0x01, 0x02),
    "g": (0x0C, 0x52, 0x52, 0x52, 0x3E),
    "h": (0x7F, 0x08, 0x04, 0x04, 0x78),
    "i": (0x00, 0x44, 0x7D, 0x40, 0x00),
    "j": (0x20, 0x40, 0x44, 0x3D, 0x00),
    "k": (0x7F, 0x10, 0x28, 0x44, 0x00),
    "l": (0x00, 0x41, 0x7F, 0x40, 0x00),
    "m": (0x7C, 0x04, 0x18, 0x04, 0x78),
    "n": (0x7C, 0x08, 0x04, 0x04, 0x78),
    "o": (0x38, 0x44, 0x44, 0x44, 0x38),
    "p": (0x7C, 0x14, 0x14, 0x14, 0x08),
    "q": (0x08, 0x14, 0x14, 0x18, 0x7C),
    "r": (0x7C, 0x08, 0x04, 0x04, 0x08),
    "s": (0x48, 0x54, 0x54, 0x54, 0x20),
    "t": (0x04, 0x3F, 0x44, 0x40, 0x20),
    "u": (0x3C, 0x40, 0x40, 0x20, 0x7C),
    "v": (0x1C, 0x20, 0x40, 0x20, 0x1C),
    "w": (0x3C, 0x40, 0x30, 0x40, 0x3C),
    "x": (0x44, 0x28, 0x10, 0x28, 0x44),
    "y": (0x0C, 0x50, 0x50, 0x50, 0x3C),
    "z": (0x44, 0x64, 0x54, 0x4C, 0x44),
    "{": (0x00, 0x08, 0x36, 0x41, 0x00),
    "|": (0x00, 0x00, 0x7F, 0x00, 0x00),
    "}": (0x00, 0x41, 0x36, 0x08, 0x00),
    "~": (0x10, 0x08, 0x08, 0x10, 0x08),
}


def measure_text_5x7(text, scale=1, spacing=1):
    """Return pixel width of `text` rendered with FONT_5X7."""
    if not text:
        return 0
    step = 5 * scale + spacing
    return len(text) * step - spacing


def draw_text_5x7(canvas, x, y, text, color=15, scale=1, spacing=1):
    """Render ASCII text using the 5x7 bitmap font."""
    cx = int(x)
    cy = int(y)
    c = color & 0x0F
    for ch in text:
        glyph = FONT_5X7.get(ch, FONT_5X7["?"])
        for col_idx, bits in enumerate(glyph):
            if bits == 0:
                continue
            gx = cx + col_idx * scale
            for row_idx in range(7):
                if bits & (1 << row_idx):
                    if scale == 1:
                        canvas.pixel(gx, cy + row_idx, c)
                    else:
                        canvas.fill_rect(gx, cy + row_idx * scale, scale, scale, c)
        cx += 5 * scale + spacing


def _fit_text_5x7(text, max_width, scale=1, spacing=1):
    if measure_text_5x7(text, scale=scale, spacing=spacing) <= max_width:
        return text
    while text and measure_text_5x7(text, scale=scale, spacing=spacing) > max_width:
        text = text[:-1]
    return text.rstrip()


# 7-segment bit definitions: (A, B, C, D, E, F, G)
_SEG_MAP = {
    "0": (1, 1, 1, 1, 1, 1, 0),
    "1": (0, 1, 1, 0, 0, 0, 0),
    "2": (1, 1, 0, 1, 1, 0, 1),
    "3": (1, 1, 1, 1, 0, 0, 1),
    "4": (0, 1, 1, 0, 0, 1, 1),
    "5": (1, 0, 1, 1, 0, 1, 1),
    "6": (1, 0, 1, 1, 1, 1, 1),
    "7": (1, 1, 1, 0, 0, 0, 0),
    "8": (1, 1, 1, 1, 1, 1, 1),
    "9": (1, 1, 1, 1, 0, 1, 1),
    "-": (0, 0, 0, 0, 0, 0, 1),
}


def _draw_hseg(canvas, x, y, length, thickness, color):
    """Draw a horizontal segment with 1-px chamfered ends when thickness >= 3."""
    if length <= 0 or thickness <= 0:
        return
    if thickness >= 3 and length >= 4:
        dim = max(1, color // 2)
        canvas.hline(x + 1, y, length - 2, color)
        canvas.pixel(x, y, dim)
        canvas.pixel(x + length - 1, y, dim)
        if thickness > 2:
            canvas.fill_rect(x, y + 1, length, thickness - 2, color)
        canvas.hline(x + 1, y + thickness - 1, length - 2, color)
        canvas.pixel(x, y + thickness - 1, dim)
        canvas.pixel(x + length - 1, y + thickness - 1, dim)
    else:
        canvas.fill_rect(x, y, length, thickness, color)


def _draw_vseg(canvas, x, y, length, thickness, color):
    """Draw a vertical segment with 1-px chamfered ends when thickness >= 3."""
    if length <= 0 or thickness <= 0:
        return
    if thickness >= 3 and length >= 4:
        dim = max(1, color // 2)
        canvas.vline(x, y + 1, length - 2, color)
        canvas.pixel(x, y, dim)
        canvas.pixel(x, y + length - 1, dim)
        if thickness > 2:
            canvas.fill_rect(x + 1, y, thickness - 2, length, color)
        canvas.vline(x + thickness - 1, y + 1, length - 2, color)
        canvas.pixel(x + thickness - 1, y, dim)
        canvas.pixel(x + thickness - 1, y + length - 1, dim)
    else:
        canvas.fill_rect(x, y, thickness, length, color)


def _poly_sdf(px, py, verts):
    """Exact signed distance from (px, py) to a CW convex polygon (+x right, +y down)."""
    n = len(verts)
    max_s = -1e9
    min_d = 1e9
    for i in range(n):
        ax, ay = verts[i]
        bx, by = verts[(i + 1) % n]
        ex = bx - ax
        ey = by - ay
        len_sq = ex * ex + ey * ey
        length = math.sqrt(len_sq)
        if length <= 0.0:
            continue
        nx = ey / length
        ny = -ex / length
        dx = px - ax
        dy = py - ay
        s = dx * nx + dy * ny
        if s > max_s:
            max_s = s
        u = (dx * ex + dy * ey) / len_sq
        if u < 0.0:
            u = 0.0
        elif u > 1.0:
            u = 1.0
        cx = px - (ax + u * ex)
        cy = py - (ay + u * ey)
        d_e = math.sqrt(cx * cx + cy * cy)
        if d_e < min_d:
            min_d = d_e
    return max_s if max_s <= 0.0 else min_d


def _lit_glow_intensity(d, core_inner, glow_r):
    """Convert signed distance `d` into normalized 0..1 intensity with soft LED glow."""
    if d <= core_inner:
        return 1.0
    if d <= 0.0:
        return 0.80 + 0.20 * (d / core_inner)
    if d <= 0.5:
        return 0.80 - 0.50 * (d / 0.5)
    if d < glow_r:
        t = (glow_r - d) / (glow_r - 0.5)
        return 0.30 * t * t
    return 0.0


def _classic_seg_params(h):
    """Return SDF geometry parameters scaled for classic slanted 7-segment height."""
    if h >= 32:
        return (1.8, 3.8, 1.15, 0.85, 1.15, -0.9, 0.5, 2.0)
    return (1.25, 2.6, 0.85, 0.65, 0.85, -0.65, 0.35, 1.4)


def _build_classic_seg_sprites(w, h, t):
    """Build and cache anti-aliased slanted 7-segment masks (A..G) for (w, h, t)."""
    key = (w, h, t)
    cached = _CLASSIC_SEG_CACHE.get(key)
    if cached is not None:
        return cached

    glow_r, seg_t, g_end, g_mid_h, g_mid_v, core_inner, waist_taper, _ = (
        _classic_seg_params(h)
    )
    slant_ratio = 0.14
    core_w = w - 2.0 * glow_r
    core_h = h - 2.0
    x_off = (w - core_w) * 0.5
    y_off = (h - core_h) * 0.5
    ht = seg_t * 0.5
    mid = core_h * 0.5
    half_h = (h - 1) * 0.5

    # Base polygons in local [0, core_w] x [0, core_h], all CW in screen coords
    seg_a = (
        (g_end, 0.0),
        (core_w - g_end, 0.0),
        (core_w - seg_t - g_end, seg_t),
        (seg_t + g_end, seg_t),
    )
    seg_d = tuple((u, core_h - v) for u, v in reversed(seg_a))
    seg_g = (
        (seg_t + g_mid_h, mid - ht),
        (core_w - seg_t - g_mid_h, mid - ht),
        (core_w - ht - g_mid_h, mid),
        (core_w - seg_t - g_mid_h, mid + ht),
        (seg_t + g_mid_h, mid + ht),
        (ht + g_mid_h, mid),
    )
    seg_f = (
        (0.0, g_end),
        (seg_t, seg_t + g_end),
        (seg_t, mid - ht - g_mid_v),
        (ht, mid - g_mid_v),
        (0.0, mid - g_mid_v - waist_taper),
    )
    seg_b = tuple((core_w - u, v) for u, v in reversed(seg_f))
    seg_e = tuple((u, core_h - v) for u, v in reversed(seg_f))
    seg_c = tuple((core_w - u, core_h - v) for u, v in seg_f)

    # Order matches _SEG_MAP: (A, B, C, D, E, F, G)
    polys = (seg_a, seg_b, seg_c, seg_d, seg_e, seg_f, seg_g)
    pad = math.ceil(glow_r + 1)
    sprites = []

    for poly in polys:
        sheared = tuple(
            (x_off + u + (half_h - (y_off + v)) * slant_ratio, y_off + v)
            for u, v in poly
        )
        xs = [p[0] for p in sheared]
        ys = [p[1] for p in sheared]
        bx0 = int(math.floor(min(xs))) - pad
        bx1 = int(math.ceil(max(xs))) + pad
        by0 = int(math.floor(min(ys))) - pad
        by1 = int(math.ceil(max(ys))) + pad
        bw = bx1 - bx0 + 1
        bh = by1 - by0 + 1
        lit_map = bytearray(bw * bh)
        ghost_map = bytearray(bw * bh)
        idx = 0
        for py in range(by0, by1 + 1):
            sy = py + 0.5
            for px in range(bx0, bx1 + 1):
                d = _poly_sdf(px + 0.5, sy, sheared)
                lv = _lit_glow_intensity(d, core_inner, glow_r)
                if lv > 0.0:
                    lit_map[idx] = int(lv * 255.0 + 0.5)
                gv = 0.5 - d
                if gv > 0.0:
                    if gv > 1.0:
                        gv = 1.0
                    ghost_map[idx] = int(gv * 255.0 + 0.5)
                idx += 1
        sprites.append((bx0, by0, bw, bh, bytes(lit_map), bytes(ghost_map)))

    sprites = tuple(sprites)
    _CLASSIC_SEG_CACHE[key] = sprites
    return sprites


def _build_classic_colon_sprite(colon_w, h, t):
    """Build and cache an anti-aliased slanted soft-glow colon sprite."""
    key = ("colon", colon_w, h, t)
    cached = _CLASSIC_SEG_CACHE.get(key)
    if cached is not None:
        return cached

    glow_r, _, _, _, _, core_inner, _, dot_r = _classic_seg_params(h)
    slant_ratio = 0.14
    half_h = (h - 1) * 0.5
    y1 = h * 0.34
    cx1 = colon_w * 0.5 + (half_h - y1) * slant_ratio
    y2 = h * 0.66
    cx2 = colon_w * 0.5 + (half_h - y2) * slant_ratio

    pad = math.ceil(dot_r + glow_r + 1)
    bx0 = int(math.floor(min(cx1, cx2))) - pad
    bx1 = int(math.ceil(max(cx1, cx2))) + pad
    by0 = int(math.floor(y1)) - pad
    by1 = int(math.ceil(y2)) + pad
    bw = bx1 - bx0 + 1
    bh = by1 - by0 + 1
    lit_map = bytearray(bw * bh)
    idx = 0
    for py in range(by0, by1 + 1):
        sy = py + 0.5
        for px in range(bx0, bx1 + 1):
            sx = px + 0.5
            d1 = math.sqrt((sx - cx1) * (sx - cx1) + (sy - y1) * (sy - y1)) - dot_r
            d2 = math.sqrt((sx - cx2) * (sx - cx2) + (sy - y2) * (sy - y2)) - dot_r
            d = d1 if d1 < d2 else d2
            lv = _lit_glow_intensity(d, core_inner, glow_r)
            if lv > 0.0:
                lit_map[idx] = int(lv * 255.0 + 0.5)
            idx += 1

    sprite = (bx0, by0, bw, bh, bytes(lit_map))
    _CLASSIC_SEG_CACHE[key] = sprite
    return sprite


def _blit_seg_mask(canvas, ox, oy, bx0, by0, bw, bh, mask, peak_color):
    """Composite a normalized 0..255 coverage mask onto `canvas` using max blend."""
    if peak_color <= 0:
        return
    base_x = int(ox) + bx0
    base_y = int(oy) + by0
    idx = 0
    for dy in range(bh):
        py = base_y + dy
        for dx in range(bw):
            m = mask[idx]
            idx += 1
            if m == 0:
                continue
            val = (m * peak_color + 127) // 255
            if val > 0:
                canvas.max_pixel(base_x + dx, py, val)


def draw_seg_digit(
    canvas, x, y, ch, w, h, t, color=15, ghost_color=DEFAULT_GHOST_COLOR
):
    """Draw a 7-segment character ('0'-'9', '-', ':', ' ').

    Large clock digits (`t >= 3` and `h >= 20`) use cached classic slanted
    anti-aliased SDF sprites with optional unlit ghost segments and soft LED glow.
    Smaller digits (e.g. weather Hi/Lo) use crisp upright bitmap segments.
    """
    if ch == " ":
        return

    if t >= 3 and h >= 20:
        if ch == ":":
            bx0, by0, bw, bh, lit_map = _build_classic_colon_sprite(w, h, t)
            _blit_seg_mask(canvas, x, y, bx0, by0, bw, bh, lit_map, color)
            return

        segs = _SEG_MAP.get(ch)
        if not segs:
            return

        sprites = _build_classic_seg_sprites(w, h, t)
        if ghost_color > 0:
            for flag, sp in zip(segs, sprites):
                if not flag:
                    bx0, by0, bw, bh, _, ghost_map = sp
                    _blit_seg_mask(
                        canvas, x, y, bx0, by0, bw, bh, ghost_map, ghost_color
                    )
        for flag, sp in zip(segs, sprites):
            if flag:
                bx0, by0, bw, bh, lit_map, _ = sp
                _blit_seg_mask(canvas, x, y, bx0, by0, bw, bh, lit_map, color)
        return

    if ch == ":":
        dot = max(2, t)
        dx = x + (w - dot) // 2
        y1 = y + (h // 3) - (dot // 2)
        y2 = y + ((2 * h) // 3) - (dot // 2)
        canvas.fill_rect(dx, y1, dot, dot, color)
        canvas.fill_rect(dx, y2, dot, dot, color)
        return

    segs = _SEG_MAP.get(ch)
    if not segs:
        return

    a, b, c, d, e, f, g = segs
    mid_y = (h - t) // 2

    if t >= 3:
        v_top_y = y + t // 2 + 1
        v_top_len = mid_y - t // 2 - 1
        v_bot_y = y + mid_y + t // 2 + 1
        v_bot_len = h - mid_y - t - 1
        if v_top_len < 2:
            v_top_y = y + 1
            v_top_len = mid_y - 1
        if v_bot_len < 2:
            v_bot_y = y + mid_y + t
            v_bot_len = h - mid_y - t - 1
        hx = x + 1
        hl = w - 2
    else:
        v_top_y = y + 1
        v_top_len = mid_y - 1
        v_bot_y = y + mid_y + t
        v_bot_len = h - mid_y - t - 1
        hx = x + 1 if w > 5 else x
        hl = w - 2 if w > 5 else w

    if a:
        _draw_hseg(canvas, hx, y, hl, t, color)
    if g:
        _draw_hseg(canvas, hx, y + mid_y, hl, t, color)
    if d:
        _draw_hseg(canvas, hx, y + h - t, hl, t, color)
    if f:
        _draw_vseg(canvas, x, v_top_y, v_top_len, t, color)
    if b:
        _draw_vseg(canvas, x + w - t, v_top_y, v_top_len, t, color)
    if e:
        _draw_vseg(canvas, x, v_bot_y, v_bot_len, t, color)
    if c:
        _draw_vseg(canvas, x + w - t, v_bot_y, v_bot_len, t, color)


def measure_seg_text(text, w, gap, colon_w):
    """Return total pixel width of a 7-segment string (':' uses fixed colon_w)."""
    if not text:
        return 0
    total = 0
    for ch in text:
        total += colon_w if ch == ":" else w
    total += gap * (len(text) - 1)
    return total


def draw_seg_text(
    canvas,
    x,
    y,
    text,
    w,
    h,
    t,
    gap,
    colon_w,
    color=15,
    colon_color=12,
    ghost_color=DEFAULT_GHOST_COLOR,
):
    """Draw a string of 7-segment characters with fixed colon slot width."""
    cx = int(x)
    for ch in text:
        if ch == ":":
            draw_seg_digit(
                canvas, cx, y, ch, colon_w, h, t, color=colon_color, ghost_color=0
            )
            cx += colon_w + gap
        else:
            draw_seg_digit(
                canvas, cx, y, ch, w, h, t, color=color, ghost_color=ghost_color
            )
            cx += w + gap


def _draw_seg_with_colon_slots(
    canvas,
    x,
    y,
    text,
    colon_mask,
    w,
    h,
    t,
    gap,
    colon_w,
    color=15,
    colon_color=12,
    ghost_color=DEFAULT_GHOST_COLOR,
):
    """Draw 7-segment text where positions in `colon_mask` use fixed `colon_w`."""
    cx = int(x)
    for idx, ch in enumerate(text):
        is_colon_slot = idx < len(colon_mask) and colon_mask[idx]
        if is_colon_slot:
            if ch == ":":
                draw_seg_digit(
                    canvas, cx, y, ":", colon_w, h, t, color=colon_color, ghost_color=0
                )
            cx += colon_w + gap
        else:
            draw_seg_digit(
                canvas, cx, y, ch, w, h, t, color=color, ghost_color=ghost_color
            )
            cx += w + gap


def _measure_seg_with_colon_slots(text, colon_mask, w, gap, colon_w):
    if not text:
        return 0
    total = 0
    for idx, _ in enumerate(text):
        is_colon_slot = idx < len(colon_mask) and colon_mask[idx]
        total += colon_w if is_colon_slot else w
    total += gap * (len(text) - 1)
    return total


def _draw_degree(canvas, x, y, color=12):
    """Draw a crisp 3x3 hollow degree ring."""
    canvas.pixel(x + 1, y, color)
    canvas.pixel(x, y + 1, color)
    canvas.pixel(x + 2, y + 1, color)
    canvas.pixel(x + 1, y + 2, color)


def _draw_arrow_up(canvas, x, y, color=8):
    """Draw a 5x4 upward triangle arrow."""
    canvas.pixel(x + 2, y, color)
    canvas.hline(x + 1, y + 1, 3, color)
    canvas.hline(x, y + 2, 5, color)
    canvas.hline(x, y + 3, 5, max(1, color // 2))


def _draw_arrow_down(canvas, x, y, color=8):
    """Draw a 5x4 downward triangle arrow."""
    canvas.hline(x, y, 5, max(1, color // 2))
    canvas.hline(x, y + 1, 5, color)
    canvas.hline(x + 1, y + 2, 3, color)
    canvas.pixel(x + 2, y + 3, color)


# 16x16 4-bit grayscale weather icons ('0' transparent, '1'..'F' brightness)
ICON_SUN_16 = (
    "0000000700000000",
    "0400004C40000400",
    "0083006F60038000",
    "003C0000000C3000",
    "000009CDB7000000",
    "00009DFFEC700000",
    "0460CFFFEC906400",
    "7CF0DFFEDB80FC70",
    "0460CEEDC9706400",
    "00008CCB97500000",
    "0000079875000000",
    "003C0000000C3000",
    "0083006F60038000",
    "0400004C40000400",
    "0000000700000000",
    "0000000000000000",
)

ICON_PARTLY_16 = (
    "0000000000900000",
    "0000000000000000",
    "0000000A0CFC0A00",
    "00000000CFFFC000",
    "0000000BFFFFFB00",
    "0000088BFFFFFA0C",
    "0000ACCBFFFFFB00",
    "000BEEEE7CEFC000",
    "00AEEEEEED700A00",
    "07DDDDDDDDDD7000",
    "8CCCCCCCCCCCC800",
    "8BBBBBBBBBBBB800",
    "0799999999997000",
    "0000000000000000",
    "0000000000000000",
    "0000000000000000",
)

ICON_CLOUD_16 = (
    "0000000000000000",
    "0000000000000000",
    "0000007AA7000000",
    "000009CCCC900000",
    "0000ACDDDDCA0000",
    "007ACDDDDDDCA700",
    "09CCDDDDDDDDCC90",
    "ACDDDDDDDDDDDDCA",
    "CDDDDDDDDDDDDDDC",
    "BBBBBBBBBBBBBBBB",
    "9AAAAAAAAAAAAAA9",
    "0788888888888870",
    "0000000000000000",
    "0000000000000000",
    "0000000000000000",
    "0000000000000000",
)

ICON_RAIN_16 = (
    "0000007997000000",
    "000008BBBB800000",
    "00009CCCCCC90000",
    "0079CCCCCCCC9700",
    "08BCCCCCCCCCCB80",
    "9CCCCCCCCCCCCCC9",
    "BAAAAAAAAAAAAAAB",
    "9999999999999999",
    "0788888888888870",
    "0000000000000000",
    "000D000D000D0000",
    "00F000F000F00000",
    "0000000000000000",
    "00000D000D000D00",
    "0000F000F000F000",
    "0000000000000000",
)

ICON_SNOW_16 = (
    "0000007997000000",
    "000008BBBB800000",
    "00009CCCCCC90000",
    "0079CCCCCCCC9700",
    "08BCCCCCCCCCCB80",
    "9CCCCCCCCCCCCCC9",
    "BAAAAAAAAAAAAAAB",
    "9999999999999999",
    "0788888888888870",
    "0000000000000000",
    "00F000E000F00000",
    "0E0E00000E0E0000",
    "000000F000000000",
    "00F00E0E00F00000",
    "000000F000000000",
    "0000000000000000",
)

ICON_BOLT_16 = (
    "0000006886000000",
    "000007AAAA700000",
    "00008BBBBBB80000",
    "0068BBBBBBBB8600",
    "07ABBBBBBBBBBA70",
    "8BBBBBBBBBBBBBB8",
    "A99999999999999A",
    "8888888EE8888888",
    "067777EFF0777760",
    "00000EFF00000000",
    "0000EFFFFFF00000",
    "0000000EFF000000",
    "000000EFF0000000",
    "00000EF000000000",
    "0000F00000000000",
    "0000000000000000",
)

# 9x9 sunrise / sunset icons
ICON_SUNRISE_9 = (
    "0000C0000",
    "000CCC000",
    "0000C0000",
    "000000000",
    "000EEE000",
    "00EFFEE00",
    "0EFFFFFE0",
    "AAAAAAAAA",
    "000000000",
)

ICON_SUNSET_9 = (
    "000000000",
    "000EEE000",
    "00EFFEE00",
    "0EFFFFFE0",
    "AAAAAAAAA",
    "0000C0000",
    "000CCC000",
    "0000C0000",
    "000000000",
)

# 9x7 offline Wi-Fi indicator
ICON_WIFI_OFF_9X7 = (
    "008888800",
    "080000080",
    "800666008",
    "006000600",
    "0000F0000",
    "000000000",
    "000000000",
)

# 9x9 framed [T] badge indicating tomorrow's weather forecast
ICON_TOMORROW_9 = (
    "057777750",
    "500000005",
    "70DDDDD07",
    "7000F0007",
    "7000F0007",
    "7000E0007",
    "7000D0007",
    "500000005",
    "057777750",
)

WEATHER_ICONS_16 = {
    weather.CH_SUN: ICON_SUN_16,
    weather.CH_PARTLY: ICON_PARTLY_16,
    weather.CH_CLOUD: ICON_CLOUD_16,
    weather.CH_RAIN: ICON_RAIN_16,
    weather.CH_SNOW: ICON_SNOW_16,
    weather.CH_BOLT: ICON_BOLT_16,
}


def is_night_hour(hour, night_start=22, night_end=7):
    """Return True if 24h `hour` falls within the night dimming window."""
    if night_start == night_end:
        return False
    h = int(hour) % 24
    ns = int(night_start) % 24
    ne = int(night_end) % 24
    if ns < ne:
        return ns <= h < ne
    return h >= ns or h < ne


def resolve_brightness(
    mode,
    local_tm,
    night_start=22,
    night_end=7,
    day_preset=3,
    night_preset=0,
):
    """Return `(preset_name, contrast, master, precharge_v, second_precharge)`."""
    if mode in _MODE_TO_PRESET:
        return BRIGHTNESS_PRESETS[_MODE_TO_PRESET[mode]]

    # Auto mode: dim between night_start and night_end once clock is synced
    if local_tm is not None and is_night_hour(local_tm[3], night_start, night_end):
        idx = max(0, min(len(BRIGHTNESS_PRESETS) - 1, int(night_preset)))
    else:
        idx = max(0, min(len(BRIGHTNESS_PRESETS) - 1, int(day_preset)))
    return BRIGHTNESS_PRESETS[idx]


def get_pixel_shift(step):
    """Return `(ox, oy)` pixel-shift offset in 0..2 for burn-in mitigation."""
    return PIXEL_SHIFT_PATH[int(step) % len(PIXEL_SHIFT_PATH)]


def _short_hour_12(hour_24):
    h = int(hour_24) % 12
    return 12 if h == 0 else h


def format_period_labels(period_hours, period_labels=None):
    """Return short display labels matching `period_hours`."""
    count = len(period_hours)
    if period_labels is not None and len(period_labels) == count:
        return tuple(str(lbl) for lbl in period_labels)
    if tuple(period_hours) == weather.DEFAULT_PERIODS:
        return ("AM", "MID", "EVE")
    out = []
    for start_h, end_h in period_hours:
        out.append("{}-{}".format(_short_hour_12(start_h), _short_hour_12(end_h)))
    return tuple(out)


def _format_sun_short(tm, use_24h=False):
    if use_24h:
        return dtformat.format_datetime(tm, "HH:mm")
    suffix = "a" if tm[3] < 12 else "p"
    return dtformat.format_datetime(tm, "h:mm") + suffix


def _split_time_meridiem(time_str):
    """Split trailing ' AM'/' PM' off a purely numeric/colon time string."""
    upper = time_str.upper()
    if upper.endswith(" AM") or upper.endswith(" PM"):
        prefix = time_str[:-3]
        meridiem = upper[-2:]
        if prefix and all(ch in "0123456789: " for ch in prefix):
            return prefix, meridiem
    return time_str, ""


def _draw_clock_zone(
    canvas,
    ox,
    oy,
    tm,
    time_format,
    blink_colon,
    weather_data,
    use_24h,
    wifi_ok,
    hud_text,
    ghost_color=DEFAULT_GHOST_COLOR,
):
    zone_x = ox + 1
    zone_w = 142  # ends at ox + 142 (divider is at ox + 145)

    if not wifi_ok:
        canvas.blit_sprite(ox + 2, oy + 1, ICON_WIFI_OFF_9X7, color_scale=9)

    if tm is None:
        # Unsynced placeholder clock
        seg_w, seg_h, seg_t, gap, colon_w = 22, 38, 4, 5, 8
        placeholder = "--:--"
        mask = (False, False, True, False, False)
        total_w = _measure_seg_with_colon_slots(
            placeholder, mask, seg_w, gap, colon_w
        )
        tx = zone_x + (zone_w - total_w) // 2
        _draw_seg_with_colon_slots(
            canvas, tx, oy + 4, placeholder, mask,
            seg_w, seg_h, seg_t, gap, colon_w,
            color=6, colon_color=6, ghost_color=min(1, ghost_color),
        )
        if not hud_text:
            msg = "Syncing clock..."
            mw = measure_text_5x7(msg)
            draw_text_5x7(canvas, zone_x + (zone_w - mw) // 2, oy + 50, msg, color=8)
    else:
        raw_time = dtformat.format_datetime(tm, time_format, blink_colon=blink_colon)
        solid_time = dtformat.format_datetime(tm, time_format, blink_colon=True)
        digits_part, meridiem = _split_time_meridiem(raw_time)
        solid_digits, _ = _split_time_meridiem(solid_time)

        is_seg_chars = bool(digits_part) and all(
            ch in "0123456789-: " for ch in digits_part
        )
        colon_mask = tuple(ch == ":" for ch in solid_digits)

        mer_w = (4 + measure_text_5x7(meridiem)) if meridiem else 0

        drew = False
        if is_seg_chars:
            for seg_w, seg_h, seg_t, gap, colon_w in (
                (22, 38, 4, 5, 8),
                (14, 26, 3, 3, 6),
            ):
                dw = _measure_seg_with_colon_slots(
                    digits_part, colon_mask, seg_w, gap, colon_w
                )
                if dw + mer_w <= zone_w - 2:
                    total_w = dw + mer_w
                    tx = zone_x + (zone_w - total_w) // 2
                    ty = oy + 4 + (38 - seg_h) // 2
                    _draw_seg_with_colon_slots(
                        canvas, tx, ty, digits_part, colon_mask,
                        seg_w, seg_h, seg_t, gap, colon_w,
                        color=15, colon_color=12, ghost_color=ghost_color,
                    )
                    if meridiem:
                        my = ty + seg_h - 8
                        draw_text_5x7(canvas, tx + dw + 4, my, meridiem, color=8)
                    drew = True
                    break

        if not drew:
            # Fallback for wide custom DateTimeFormatter patterns (e.g. "EEE h:mm a")
            for scale in (2, 1):
                tw = measure_text_5x7(raw_time, scale=scale)
                if tw <= zone_w - 4:
                    tx = zone_x + (zone_w - tw) // 2
                    ty = oy + 4 + (38 - 7 * scale) // 2
                    draw_text_5x7(canvas, tx, ty, raw_time, color=15, scale=scale)
                    drew = True
                    break
            if not drew:
                clipped = _fit_text_5x7(raw_time, zone_w - 4)
                tw = measure_text_5x7(clipped)
                draw_text_5x7(
                    canvas, zone_x + (zone_w - tw) // 2, oy + 20, clipped, color=15
                )

    # Bottom-left sub-row: HUD toast takes temporary priority over sunrise/sunset
    if hud_text:
        msg = _fit_text_5x7(str(hud_text), zone_w - 14)
        mw = measure_text_5x7(msg)
        pill_w = mw + 10
        pill_h = 11
        px = zone_x + (zone_w - pill_w) // 2
        py = oy + 49
        canvas.rect(px, py, pill_w, pill_h, 5)
        draw_text_5x7(canvas, px + 5, py + 2, msg, color=12)
    elif weather_data is not None:
        sr_tm = weather_data.get("sunrise_tm")
        ss_tm = weather_data.get("sunset_tm")
        if sr_tm is not None and ss_tm is not None:
            sr_str = _format_sun_short(sr_tm, use_24h=use_24h)
            ss_str = _format_sun_short(ss_tm, use_24h=use_24h)
            icon_w = 9
            icon_gap = 2
            pair_gap = 8
            sr_w = icon_w + icon_gap + measure_text_5x7(sr_str)
            ss_w = icon_w + icon_gap + measure_text_5x7(ss_str)
            total_w = sr_w + pair_gap + ss_w
            sx = zone_x + (zone_w - total_w) // 2
            sy = oy + 49
            canvas.blit_sprite(sx, sy - 1, ICON_SUNRISE_9, color_scale=9)
            draw_text_5x7(canvas, sx + icon_w + icon_gap, sy, sr_str, color=10)
            sx2 = sx + sr_w + pair_gap
            canvas.blit_sprite(sx2, sy - 1, ICON_SUNSET_9, color_scale=9)
            draw_text_5x7(canvas, sx2 + icon_w + icon_gap, sy, ss_str, color=10)


def _measure_temp_group(temp_val, seg_w=7, gap=2):
    text = str(int(temp_val))
    arrow_w = 5 + 2
    num_w = measure_seg_text(text, seg_w, gap, seg_w)
    deg_w = 1 + 3
    return arrow_w + num_w + deg_w


def _draw_temp_group(canvas, x, y, temp_val, is_high, num_color):
    text = str(int(temp_val))
    if is_high:
        _draw_arrow_up(canvas, x, y + 4, color=7)
    else:
        _draw_arrow_down(canvas, x, y + 4, color=7)
    nx = x + 7
    draw_seg_text(canvas, nx, y, text, 7, 11, 2, 2, 7, color=num_color)
    nw = measure_seg_text(text, 7, 2, 7)
    _draw_degree(canvas, nx + nw + 1, y, color=max(6, num_color - 3))


def _draw_weather_zone(
    canvas,
    ox,
    oy,
    tm,
    weather_data,
    date_format,
    period_hours,
    period_labels,
    day_offset=0,
):
    zone_x = ox + 149
    zone_w = 104  # ox + 149 .. ox + 252

    # Date line (top right)
    if tm is not None:
        date_str = _fit_text_5x7(dtformat.format_datetime(tm, date_format), zone_w)
        dw = measure_text_5x7(date_str)
        draw_text_5x7(canvas, zone_x + (zone_w - dw) // 2, oy + 2, date_str, color=10)

    if weather_data is None:
        msg = "Weather pending"
        mw = measure_text_5x7(msg)
        draw_text_5x7(canvas, zone_x + (zone_w - mw) // 2, oy + 28, msg, color=7)
        return

    # Tomorrow badge tucked cleanly at top-right above the rightmost weather icon
    if day_offset > 0:
        canvas.blit_sprite(zone_x + zone_w - 9, oy + 20, ICON_TOMORROW_9, color_scale=15)

    # Daily Hi / Lo row
    hi_val = weather_data["hi"]
    lo_val = weather_data["lo"]
    hi_w = _measure_temp_group(hi_val)
    lo_w = _measure_temp_group(lo_val)
    pair_gap = 10 if (hi_w + lo_w + 10 <= zone_w) else 4
    total_w = hi_w + pair_gap + lo_w
    hx = zone_x + (zone_w - total_w) // 2
    hy = oy + 13
    _draw_temp_group(canvas, hx, hy, hi_val, True, num_color=15)
    _draw_temp_group(canvas, hx + hi_w + pair_gap, hy, lo_val, False, num_color=9)

    # Period icons + labels
    icons = weather_data.get("period_icons") or ()
    count = len(icons)
    if count <= 0:
        return
    labels = format_period_labels(period_hours[:count], period_labels=period_labels)
    col_w = zone_w // count
    for idx, icon_ch in enumerate(icons):
        col_x = zone_x + idx * col_w
        sprite = WEATHER_ICONS_16.get(icon_ch, ICON_CLOUD_16)
        ix = col_x + (col_w - 16) // 2
        canvas.blit_sprite(ix, oy + 30, sprite, color_scale=15)

        if idx < len(labels):
            lbl = _fit_text_5x7(labels[idx], col_w - 1)
            lw = measure_text_5x7(lbl)
            draw_text_5x7(canvas, col_x + (col_w - lw) // 2, oy + 50, lbl, color=7)


def render_clock_screen(
    canvas,
    tm,
    weather_data,
    time_format="h:mm a",
    date_format="EEE, MMM d",
    use_24h=False,
    blink_colon=True,
    period_hours=weather.DEFAULT_PERIODS,
    period_labels=None,
    shift=(1, 1),
    wifi_ok=True,
    hud_text=None,
    ghost_color=DEFAULT_GHOST_COLOR,
    tomorrow_hour=DEFAULT_TOMORROW_HOUR,
    day_offset=None,
):
    """Render the full simultaneous clock, sun, date, Hi/Lo, and icon UI."""
    canvas.clear(0)
    ox = max(0, min(2, int(shift[0])))
    oy = max(0, min(2, int(shift[1])))

    active_weather, active_offset = weather.select_forecast_day(
        weather_data, tm=tm, flip_hour=tomorrow_hour, day_offset=day_offset
    )

    _draw_clock_zone(
        canvas, ox, oy, tm, time_format, blink_colon,
        active_weather, use_24h, wifi_ok, hud_text,
        ghost_color=ghost_color,
    )

    # Dotted vertical divider between clock zone and weather zone
    div_x = ox + 145
    for dy in range(oy + 3, oy + 59, 2):
        canvas.pixel(div_x, dy, 3)

    _draw_weather_zone(
        canvas, ox, oy, tm, active_weather,
        date_format, period_hours, period_labels,
        day_offset=active_offset,
    )


def render_status_screen(canvas, title, subtitle="", progress_dots=0):
    """Render a centered boot/status message screen with subtle accent lines."""
    canvas.clear(0)
    canvas.hline(12, 6, canvas.width - 24, 3)
    canvas.hline(12, canvas.height - 7, canvas.width - 24, 3)

    dots = "." * max(0, min(3, int(progress_dots)))
    full_title = str(title) + dots
    title_fit = _fit_text_5x7(full_title, canvas.width - 20)
    tw = measure_text_5x7(title_fit)
    ty = 20 if subtitle else 28
    draw_text_5x7(canvas, (canvas.width - tw) // 2, ty, title_fit, color=14)

    if subtitle:
        sub_fit = _fit_text_5x7(str(subtitle), canvas.width - 20)
        sw = measure_text_5x7(sub_fit)
        draw_text_5x7(canvas, (canvas.width - sw) // 2, 36, sub_fit, color=9)

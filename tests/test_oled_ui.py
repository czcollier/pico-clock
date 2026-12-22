"""Host unit tests for oled_ui and SSD1322 SPI driver logic."""

import unittest

import oled_ui
from ssd1322 import SSD1322
import weather


class _MockPin:
    def __init__(self, value=0):
        self.val = value
        self.history = [value]

    def __call__(self, val):
        self.val = val
        self.history.append(val)


class _MockSPI:
    def __init__(self, dc_pin, cs_pin):
        self.dc_pin = dc_pin
        self.cs_pin = cs_pin
        self.transactions = []  # list of (is_data, bytes_obj)

    def write(self, data):
        self.transactions.append((bool(self.dc_pin.val), bytes(data)))


def _sample_weather(hi=54, lo=37):
    return {
        "hi": hi,
        "lo": lo,
        "period_icons": [weather.CH_SUN, weather.CH_PARTLY, weather.CH_RAIN],
        "sunrise_tm": (2026, 12, 18, 7, 14, 0, 4, 352),
        "sunset_tm": (2026, 12, 18, 16, 32, 0, 4, 352),
        "utc_offset_s": -18000,
    }


def _lit_bbox(canvas, x0=0, y0=0, x1=None, y1=None):
    x1 = canvas.width if x1 is None else x1
    y1 = canvas.height if y1 is None else y1
    min_x, min_y = x1, y1
    max_x, max_y = -1, -1
    for y in range(y0, y1):
        for x in range(x0, x1):
            if canvas.get_pixel(x, y) > 0:
                if x < min_x:
                    min_x = x
                if x > max_x:
                    max_x = x
                if y < min_y:
                    min_y = y
                if y > max_y:
                    max_y = y
    if max_x < 0:
        return None
    return (min_x, min_y, max_x, max_y)


class TestCanvasGS4HMSB(unittest.TestCase):
    def test_nibble_packing_and_clipping(self):
        c = oled_ui.Canvas(256, 64)
        self.assertEqual(len(c.buf), 8192)
        c.pixel(0, 0, 0xA)
        c.pixel(1, 0, 0x5)
        self.assertEqual(c.buf[0], 0xA5)
        self.assertEqual(c.get_pixel(0, 0), 0xA)
        self.assertEqual(c.get_pixel(1, 0), 0x5)

        # Updating odd pixel does not clobber even pixel
        c.pixel(1, 0, 0xF)
        self.assertEqual(c.buf[0], 0xAF)

        # Out-of-bounds writes safely ignored
        c.pixel(-1, 0, 15)
        c.pixel(256, 0, 15)
        c.pixel(0, -1, 15)
        c.pixel(0, 64, 15)
        self.assertEqual(c.get_pixel(-1, 0), 0)
        self.assertEqual(c.get_pixel(256, 64), 0)

        # Fill, hline, vline, rect, fill_rect
        c.clear(0x3)
        self.assertEqual(c.buf[0], 0x33)
        self.assertEqual(c.buf[-1], 0x33)
        c.clear(0)
        c.rect(10, 10, 6, 4, 12)
        self.assertEqual(c.get_pixel(10, 10), 12)
        self.assertEqual(c.get_pixel(15, 13), 12)
        self.assertEqual(c.get_pixel(12, 11), 0)
        c.fill_rect(20, 20, 4, 3, 9)
        self.assertEqual(c.get_pixel(23, 22), 9)
        self.assertEqual(c.get_pixel(24, 22), 0)
        c.hline(0, 5, 5, 7)
        c.vline(2, 3, 5, 14)
        self.assertEqual(c.get_pixel(4, 5), 7)
        self.assertEqual(c.get_pixel(2, 7), 14)


class TestSprites(unittest.TestCase):
    def test_weather_and_sun_sprite_dimensions(self):
        self.assertEqual(len(oled_ui.WEATHER_ICONS_16), 6)
        for key, sprite in oled_ui.WEATHER_ICONS_16.items():
            self.assertEqual(len(sprite), 16, msg="icon {!r} rows".format(key))
            for row in sprite:
                self.assertEqual(len(row), 16, msg="icon {!r} width".format(key))
                for ch in row:
                    self.assertIn(ch, "0123456789ABCDEFabcdef")

        for sprite in (oled_ui.ICON_SUNRISE_9, oled_ui.ICON_SUNSET_9):
            self.assertEqual(len(sprite), 9)
            for row in sprite:
                self.assertEqual(len(row), 9)
                for ch in row:
                    self.assertIn(ch, "0123456789ABCDEFabcdef")

        self.assertEqual(len(oled_ui.ICON_WIFI_OFF_9X7), 7)
        for row in oled_ui.ICON_WIFI_OFF_9X7:
            self.assertEqual(len(row), 9)

        self.assertEqual(len(oled_ui.ICON_TOMORROW_9), 9)
        for row in oled_ui.ICON_TOMORROW_9:
            self.assertEqual(len(row), 9)
            for ch in row:
                self.assertIn(ch, "0123456789ABCDEFabcdef")

    def test_sun_icon_has_grayscale_relief(self):
        grid = [[int(ch, 16) for ch in row] for row in oled_ui.ICON_SUN_16]
        nonzero = {v for row in grid for v in row if v > 0}
        self.assertGreaterEqual(len(nonzero), 6, msg=str(sorted(nonzero)))
        self.assertTrue(any(v >= 14 for v in nonzero), msg=str(sorted(nonzero)))
        self.assertTrue(any(8 <= v <= 13 for v in nonzero), msg=str(sorted(nonzero)))
        self.assertTrue(any(3 <= v <= 7 for v in nonzero), msg=str(sorted(nonzero)))

        # Upper-left quadrant of the central orb should be brighter than lower-right
        ul = [grid[r][c] for r in range(4, 7) for c in range(4, 7)]
        lr = [grid[r][c] for r in range(8, 11) for c in range(8, 11)]
        self.assertGreater(sum(ul) / len(ul), sum(lr) / len(lr))


class TestBrightnessAndShift(unittest.TestCase):
    def test_is_night_hour(self):
        self.assertTrue(oled_ui.is_night_hour(22, 22, 7))
        self.assertTrue(oled_ui.is_night_hour(23, 22, 7))
        self.assertTrue(oled_ui.is_night_hour(0, 22, 7))
        self.assertTrue(oled_ui.is_night_hour(6, 22, 7))
        self.assertFalse(oled_ui.is_night_hour(7, 22, 7))
        self.assertFalse(oled_ui.is_night_hour(12, 22, 7))
        self.assertFalse(oled_ui.is_night_hour(21, 22, 7))

        # Daytime range
        self.assertTrue(oled_ui.is_night_hour(10, 8, 12))
        self.assertFalse(oled_ui.is_night_hour(12, 8, 12))

        # Disabled when start == end
        self.assertFalse(oled_ui.is_night_hour(0, 22, 22))
        self.assertFalse(oled_ui.is_night_hour(22, 22, 22))

    def test_resolve_brightness(self):
        tm_night = (2026, 12, 18, 23, 15, 0, 4, 352)
        tm_day = (2026, 12, 18, 12, 15, 0, 4, 352)
        self.assertEqual(
            oled_ui.resolve_brightness("Auto", tm_night, 22, 7, 3, 0)[0],
            "Night",
        )
        self.assertEqual(
            oled_ui.resolve_brightness("Auto", tm_day, 22, 7, 3, 0)[0],
            "High",
        )
        self.assertEqual(
            oled_ui.resolve_brightness("Auto", None, 22, 7, 3, 0)[0],
            "High",
        )
        for mode in ("High", "Med", "Low", "Night"):
            self.assertEqual(oled_ui.resolve_brightness(mode, tm_night)[0], mode)
            self.assertEqual(oled_ui.resolve_brightness(mode, tm_day)[0], mode)

        # Verify 5-tuple ranges and strictly ascending Night < Low < Med < High
        prev = None
        for preset in oled_ui.BRIGHTNESS_PRESETS:
            self.assertEqual(len(preset), 5)
            _, contrast, master, precharge_v, second_precharge = preset
            self.assertTrue(0 <= contrast <= 0xFF)
            self.assertTrue(0 <= master <= 0x0F)
            self.assertTrue(0 <= precharge_v <= 0x1F)
            self.assertTrue(0 <= second_precharge <= 0x0F)
            if prev is not None:
                self.assertLess(prev[1], contrast)
                self.assertLess(prev[2], master)
                self.assertLess(prev[3], precharge_v)
                self.assertLess(prev[4], second_precharge)
            prev = preset

    def test_period_labels(self):
        self.assertEqual(
            oled_ui.format_period_labels(weather.DEFAULT_PERIODS),
            ("AM", "MID", "EVE"),
        )
        self.assertEqual(
            oled_ui.format_period_labels(((6, 11), (11, 16), (16, 21))),
            ("6-11", "11-4", "4-9"),
        )
        self.assertEqual(
            oled_ui.format_period_labels(weather.DEFAULT_PERIODS, ("MRN", "AFT", "PM")),
            ("MRN", "AFT", "PM"),
        )


class TestClockAndStatusRendering(unittest.TestCase):
    def test_blink_colon_zero_horizontal_jitter(self):
        tm = (2026, 12, 18, 18, 32, 45, 4, 352)
        wdata = _sample_weather()
        for fmt in ("h:mm a", "HH:mm", "h:mm:ss a"):
            c_on = oled_ui.Canvas()
            c_off = oled_ui.Canvas()
            oled_ui.render_clock_screen(
                c_on, tm, wdata, time_format=fmt, blink_colon=True
            )
            oled_ui.render_clock_screen(
                c_off, tm, wdata, time_format=fmt, blink_colon=False
            )
            # Only pixels inside the colon region can differ; every lit pixel in
            # off-frame must be identical in on-frame (exact same digit positions).
            for y in range(64):
                for x in range(256):
                    off_px = c_off.get_pixel(x, y)
                    on_px = c_on.get_pixel(x, y)
                    if off_px != 0:
                        self.assertEqual(
                            off_px, on_px, msg="jitter for {} at ({},{})".format(fmt, x, y)
                        )
            # And on-frame must actually draw the colon pixels
            self.assertNotEqual(c_on.buf, c_off.buf)

    def test_pixel_shifts_and_zone_separation(self):
        tm = (2026, 12, 18, 12, 34, 56, 4, 352)
        wdata = _sample_weather(hi=105, lo=-18)
        for ox, oy in oled_ui.PIXEL_SHIFT_PATH:
            c = oled_ui.Canvas()
            oled_ui.render_clock_screen(
                c, tm, wdata, time_format="h:mm a", date_format="Wed, Dec 18",
                shift=(ox, oy), wifi_ok=False, hud_text="Bright: High",
            )
            div_x = ox + 145
            # Guard columns immediately adjacent to divider must stay blank
            for y in range(64):
                self.assertEqual(
                    c.get_pixel(div_x - 1, y), 0,
                    msg="left bleed at shift=({},{}), y={}".format(ox, oy, y),
                )
                self.assertEqual(
                    c.get_pixel(div_x + 1, y), 0,
                    msg="right bleed at shift=({},{}), y={}".format(ox, oy, y),
                )
                self.assertEqual(
                    c.get_pixel(div_x + 2, y), 0,
                    msg="right bleed+2 at shift=({},{}), y={}".format(ox, oy, y),
                )
            left_bb = _lit_bbox(c, 0, 0, div_x, 64)
            right_bb = _lit_bbox(c, div_x + 1, 0, 256, 64)
            self.assertIsNotNone(left_bb)
            self.assertIsNotNone(right_bb)
            self.assertLessEqual(left_bb[2], ox + 143)
            self.assertGreaterEqual(right_bb[0], ox + 149)

    def test_missing_time_and_weather_and_custom_format(self):
        c1 = oled_ui.Canvas()
        oled_ui.render_clock_screen(c1, None, None)
        self.assertIsNotNone(_lit_bbox(c1, 0, 0, 145, 64))
        self.assertIsNotNone(_lit_bbox(c1, 148, 0, 256, 64))

        c2 = oled_ui.Canvas()
        tm = (2026, 12, 18, 18, 32, 0, 4, 352)
        oled_ui.render_clock_screen(
            c2, tm, _sample_weather(-5, -18),
            time_format="EEE h:mm a", date_format="EEEE, MMM d",
            use_24h=True, hud_text="Refreshing...",
        )
        self.assertIsNotNone(_lit_bbox(c2))

    def test_status_screen(self):
        c = oled_ui.Canvas()
        oled_ui.render_status_screen(c, "Connecting WiFi", "HomeNet", progress_dots=2)
        self.assertIsNotNone(_lit_bbox(c))

    def test_weather_flips_to_tomorrow_at_noon_with_badge(self):
        d0 = {
            "date": "2026-12-18",
            "hi": 54,
            "lo": 37,
            "period_icons": [weather.CH_SUN, weather.CH_PARTLY, weather.CH_RAIN],
            "sunrise_tm": (2026, 12, 18, 7, 14, 0, 4, 352),
            "sunset_tm": (2026, 12, 18, 16, 32, 0, 4, 352),
        }
        d1 = {
            "date": "2026-12-19",
            "hi": 68,
            "lo": 49,
            "period_icons": [weather.CH_CLOUD, weather.CH_SUN, weather.CH_SNOW],
            "sunrise_tm": (2026, 12, 19, 7, 15, 0, 5, 353),
            "sunset_tm": (2026, 12, 19, 16, 33, 0, 5, 353),
        }
        wdata = dict(d0)
        wdata["utc_offset_s"] = -18000
        wdata["days"] = [d0, d1]

        ox, oy = 1, 1
        bx0 = ox + 244
        by0 = oy + 20

        c_am = oled_ui.Canvas()
        c_noon = oled_ui.Canvas()
        c_pm = oled_ui.Canvas()
        oled_ui.render_clock_screen(
            c_am, (2026, 12, 18, 11, 59, 0, 4, 352), wdata, shift=(ox, oy)
        )
        oled_ui.render_clock_screen(
            c_noon, (2026, 12, 18, 12, 0, 0, 4, 352), wdata, shift=(ox, oy)
        )
        oled_ui.render_clock_screen(
            c_pm, (2026, 12, 18, 20, 30, 0, 4, 352), wdata, shift=(ox, oy)
        )

        # Badge corner is blank at 11:59 AM and lit at 12:00 PM and 8:30 PM
        self.assertIsNone(_lit_bbox(c_am, bx0, by0, bx0 + 9, by0 + 9))
        self.assertIsNotNone(_lit_bbox(c_noon, bx0, by0, bx0 + 9, by0 + 9))
        self.assertIsNotNone(_lit_bbox(c_pm, bx0, by0, bx0 + 9, by0 + 9))

        # Weather zone content differs (tomorrow's forecast shown at noon)
        am_weather = [
            c_am.get_pixel(x, y)
            for y in range(oy + 13, oy + 50)
            for x in range(ox + 149, ox + 240)
        ]
        noon_weather = [
            c_noon.get_pixel(x, y)
            for y in range(oy + 13, oy + 50)
            for x in range(ox + 149, ox + 240)
        ]
        self.assertNotEqual(am_weather, noon_weather)

        # Extreme temps + [T] badge fit cleanly across all pixel shifts
        d1_ext = dict(d1, hi=105, lo=-18)
        wdata_ext = dict(d0, utc_offset_s=-18000, days=[d0, d1_ext])
        for sx, sy in oled_ui.PIXEL_SHIFT_PATH:
            c = oled_ui.Canvas()
            oled_ui.render_clock_screen(
                c, (2026, 12, 18, 12, 34, 0, 4, 352), wdata_ext,
                shift=(sx, sy), date_format="Wed, Dec 18",
            )
            div_x = sx + 145
            self.assertIsNone(_lit_bbox(c, div_x + 1, 0, sx + 149, 64))
            right_bb = _lit_bbox(c, sx + 149, 0, 256, 64)
            self.assertIsNotNone(right_bb)
            self.assertLessEqual(right_bb[2], sx + 252)
            # Confirm [T] badge is present inside bounds
            self.assertIsNotNone(
                _lit_bbox(c, sx + 244, sy + 20, sx + 253, sy + 29)
            )


class TestClassicSlantedSevenSeg(unittest.TestCase):
    def _mean_x(self, canvas, x0, y0, x1, y1, min_val=8):
        xs = []
        for y in range(y0, y1):
            for x in range(x0, x1):
                if canvas.get_pixel(x, y) >= min_val:
                    xs.append(x)
        self.assertTrue(xs, "expected lit pixels in region")
        return sum(xs) / len(xs)

    def test_italic_slant_direction(self):
        c = oled_ui.Canvas()
        oled_ui.draw_seg_digit(c, 20, 10, "8", 22, 38, 4, color=15, ghost_color=0)
        top_mean_x = self._mean_x(c, 16, 10, 50, 20, min_val=8)
        bot_mean_x = self._mean_x(c, 16, 38, 50, 48, min_val=8)
        delta = top_mean_x - bot_mean_x
        self.assertGreater(delta, 2.5)
        self.assertLess(delta, 6.5)

    def test_antialiasing_and_soft_led_glow_levels(self):
        c = oled_ui.Canvas()
        oled_ui.draw_seg_digit(c, 20, 10, "8", 22, 38, 4, color=15, ghost_color=0)
        levels = set()
        for y in range(64):
            for x in range(64):
                v = c.get_pixel(x, y)
                if v > 0:
                    levels.add(v)
        self.assertIn(15, levels)
        self.assertTrue(any(6 <= v <= 14 for v in levels), msg=str(sorted(levels)))
        self.assertTrue(any(1 <= v <= 5 for v in levels), msg=str(sorted(levels)))

    def test_ghost_segments_on_and_off(self):
        c_ghost = oled_ui.Canvas()
        c_noghost = oled_ui.Canvas()
        oled_ui.draw_seg_digit(
            c_ghost, 20, 10, "1", 22, 38, 4, color=15, ghost_color=2
        )
        oled_ui.draw_seg_digit(
            c_noghost, 20, 10, "1", 22, 38, 4, color=15, ghost_color=0
        )
        # Unlit left side of "1" (segments F and E) should contain only subtle 1..2 ghost pixels
        ghost_vals = set()
        for y in range(18, 40):
            for x in range(18, 28):
                self.assertEqual(
                    c_noghost.get_pixel(x, y), 0,
                    msg="unexpected pixel without ghost at ({},{})".format(x, y),
                )
                v = c_ghost.get_pixel(x, y)
                if v > 0:
                    ghost_vals.add(v)
        self.assertTrue(ghost_vals, "expected ghost pixels on unlit side of '1'")
        self.assertTrue(ghost_vals.issubset({1, 2}), msg=str(sorted(ghost_vals)))

    def test_miter_gaps_between_segments(self):
        c = oled_ui.Canvas()
        oled_ui.draw_seg_digit(c, 20, 10, "8", 22, 38, 4, color=15, ghost_color=0)
        # Scan near the inner top-left corner and upper waist where F meets A / G
        lit_count = 0
        dark_between = 0
        for y in range(12, 30):
            for x in range(22, 32):
                v = c.get_pixel(x, y)
                if v == 15:
                    lit_count += 1
                elif v <= 6:
                    # Check if a bright pixel exists both above and below, or left and right
                    up = any(c.get_pixel(x, yy) >= 12 for yy in range(max(0, y - 4), y))
                    dn = any(c.get_pixel(x, yy) >= 12 for yy in range(y + 1, min(64, y + 5)))
                    lf = any(c.get_pixel(xx, y) >= 12 for xx in range(max(0, x - 4), x))
                    rt = any(c.get_pixel(xx, y) >= 12 for xx in range(x + 1, min(64, x + 5)))
                    if (up and dn) or (lf and rt):
                        dark_between += 1
        self.assertGreater(lit_count, 0)
        self.assertGreater(dark_between, 0, "expected darker miter gap pixels between segments")

    def test_compact_clock_slanted_and_tiny_temp_upright_no_ghost(self):
        # Compact clock "12:34:56 PM" uses 14x26 (t=3) slanted AA digits
        c_compact = oled_ui.Canvas()
        tm = (2026, 12, 18, 12, 34, 56, 4, 352)
        oled_ui.render_clock_screen(
            c_compact, tm, _sample_weather(), time_format="h:mm:ss a", ghost_color=2
        )
        levels = {
            c_compact.get_pixel(x, y)
            for y in range(10, 40)
            for x in range(10, 130)
            if c_compact.get_pixel(x, y) > 0
        }
        self.assertIn(15, levels)
        self.assertTrue(any(1 <= v <= 5 for v in levels))
        self.assertTrue(any(6 <= v <= 14 for v in levels))

        # Check compact single digit slant directly
        c_cd = oled_ui.Canvas()
        oled_ui.draw_seg_digit(c_cd, 20, 10, "8", 14, 26, 3, color=15, ghost_color=0)
        self.assertGreater(
            self._mean_x(c_cd, 16, 10, 40, 17, min_val=8),
            self._mean_x(c_cd, 16, 29, 40, 36, min_val=8) + 1.5,
        )

        # Tiny 7x11 weather temp digit stays upright and has no ghost pixels on "1"
        c_tiny_1 = oled_ui.Canvas()
        oled_ui.draw_seg_digit(c_tiny_1, 10, 10, "1", 7, 11, 2, color=15, ghost_color=2)
        for y in range(10, 21):
            for x in range(10, 15):
                self.assertEqual(c_tiny_1.get_pixel(x, y), 0)

        c_tiny_8 = oled_ui.Canvas()
        oled_ui.draw_seg_digit(c_tiny_8, 10, 10, "8", 7, 11, 2, color=15, ghost_color=2)
        tiny_top_x = self._mean_x(c_tiny_8, 10, 10, 17, 13, min_val=1)
        tiny_bot_x = self._mean_x(c_tiny_8, 10, 18, 17, 21, min_val=1)
        self.assertAlmostEqual(tiny_top_x, tiny_bot_x, places=2)


class TestSSD1322Driver(unittest.TestCase):
    def _make_driver(self, rotate_180=False):
        cs = _MockPin(1)
        dc = _MockPin(0)
        res = _MockPin(1)
        spi = _MockSPI(dc, cs)
        drv = SSD1322(spi, cs, dc, res, rotate_180=rotate_180)
        return drv, spi, cs, dc, res

    def test_init_sequence_and_rotation(self):
        _, spi, _, _, res = self._make_driver(rotate_180=False)
        # Hardware reset toggled high -> low -> high
        self.assertIn(0, res.history)
        self.assertEqual(res.history[-1], 1)

        # Extract command+data pairs
        tx = spi.transactions
        self.assertIn((False, b"\xFD"), tx)
        self.assertIn((False, b"\xA0"), tx)
        idx_a0 = tx.index((False, b"\xA0"))
        self.assertEqual(tx[idx_a0 + 1], (True, bytes((0x14, 0x11))))

        # Column and row window set during initial clear
        idx_col = tx.index((False, b"\x15"))
        self.assertEqual(tx[idx_col + 1], (True, bytes((0x1C, 0x5B))))
        idx_row = tx.index((False, b"\x75"))
        self.assertEqual(tx[idx_row + 1], (True, bytes((0x00, 0x3F))))

        # Rotated 180 uses 0x06
        _, spi_rot, _, _, _ = self._make_driver(rotate_180=True)
        idx_rot = spi_rot.transactions.index((False, b"\xA0"))
        self.assertEqual(spi_rot.transactions[idx_rot + 1], (True, bytes((0x06, 0x11))))

    def test_contrast_caching_and_show_validation(self):
        drv, spi, _, _, _ = self._make_driver()
        spi.transactions.clear()

        # Same values -> no SPI traffic
        drv.set_contrast(0x9F, 0x0F)
        self.assertEqual(len(spi.transactions), 0)

        # Changed contrast only -> only 0xC1 emitted
        drv.set_contrast(0x10, 0x0F)
        self.assertEqual(
            spi.transactions,
            [(False, b"\xC1"), (True, bytes((0x10,)))],
        )

        # Changed master only -> only 0xC7 emitted
        spi.transactions.clear()
        drv.set_contrast(0x10, 0x01)
        self.assertEqual(
            spi.transactions,
            [(False, b"\xC7"), (True, bytes((0x01,)))],
        )

        # Valid show writes column, row, 0x5C, and 8192 bytes
        spi.transactions.clear()
        buf = bytearray(8192)
        buf[0] = 0xAB
        drv.show(buf)
        self.assertEqual(spi.transactions[-2], (False, b"\x5C"))
        self.assertEqual(spi.transactions[-1][0], True)
        self.assertEqual(len(spi.transactions[-1][1]), 8192)
        self.assertEqual(spi.transactions[-1][1][0], 0xAB)

        # Wrong buffer size raises ValueError
        with self.assertRaises(ValueError):
            drv.show(bytearray(100))

    def test_grayscale_table_gamma_and_validation(self):
        # Default init loads GAMMA_GRAYSCALE_TABLE via 0xB8 and enables with 0x00
        drv, spi, _, _, _ = self._make_driver()
        tx = spi.transactions
        self.assertIn((False, b"\xB8"), tx)
        self.assertNotIn((False, b"\xB9"), tx)
        idx_b8 = tx.index((False, b"\xB8"))
        self.assertEqual(tx[idx_b8 + 1], (True, bytes(SSD1322.GAMMA_GRAYSCALE_TABLE)))
        self.assertEqual(tx[idx_b8 + 2], (False, b"\x00"))

        # Explicit grayscale_table=None selects linear default (0xB9)
        cs = _MockPin(1)
        dc = _MockPin(0)
        res = _MockPin(1)
        spi_lin = _MockSPI(dc, cs)
        SSD1322(spi_lin, cs, dc, res, grayscale_table=None)
        self.assertIn((False, b"\xB9"), spi_lin.transactions)
        self.assertNotIn((False, b"\xB8"), spi_lin.transactions)

        # Runtime switch back to linear default sends only 0xB9
        spi.transactions.clear()
        drv.set_grayscale_table(None)
        self.assertEqual(spi.transactions, [(False, b"\xB9")])

        # Validation rejects wrong length, out-of-range, and non-ascending tables
        with self.assertRaises(ValueError):
            drv.set_grayscale_table(tuple(range(14)))
        with self.assertRaises(ValueError):
            drv.set_grayscale_table(tuple(range(16)))
        with self.assertRaises(ValueError):
            drv.set_grayscale_table((-1,) + tuple(range(1, 15)))
        with self.assertRaises(ValueError):
            drv.set_grayscale_table(tuple(range(14)) + (181,))
        with self.assertRaises(ValueError):
            drv.set_grayscale_table((0, 1, 1) + tuple(range(3, 15)))
        with self.assertRaises(ValueError):
            drv.set_grayscale_table((0, 5, 4) + tuple(range(6, 18)))

    def test_precharge_caching_and_clamping(self):
        drv, spi, _, _, _ = self._make_driver()
        spi.transactions.clear()

        # Same init values -> no SPI traffic
        drv.set_precharge(0x1F, 0x08)
        self.assertEqual(len(spi.transactions), 0)

        # Changed voltage only -> only 0xBB emitted (clamped to 0..0x1F)
        drv.set_precharge(-5, 0x08)
        self.assertEqual(
            spi.transactions,
            [(False, b"\xBB"), (True, bytes((0x00,)))],
        )

        # Changed second period only -> only 0xB6 emitted (clamped to 0..0x0F)
        spi.transactions.clear()
        drv.set_precharge(0x00, 99)
        self.assertEqual(
            spi.transactions,
            [(False, b"\xB6"), (True, bytes((0x0F,)))],
        )

        # Changed both -> 0xBB then 0xB6
        spi.transactions.clear()
        drv.set_precharge(0x40, 0x01)
        self.assertEqual(
            spi.transactions,
            [
                (False, b"\xBB"),
                (True, bytes((0x1F,))),
                (False, b"\xB6"),
                (True, bytes((0x01,))),
            ],
        )


if __name__ == "__main__":
    unittest.main()

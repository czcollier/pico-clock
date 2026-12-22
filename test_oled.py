"""Standalone 3.12" SSD1322 (256x64) SPI OLED bring-up test (no Wi-Fi required)."""

import time

import oled_ui
from ssd1322 import SSD1322
import weather

try:
    import config
except ImportError:
    config = None


def _cfg(name, default):
    if config is None:
        return default
    return getattr(config, name, default)


def _draw_stage1_diagnostics(canvas):
    """Draw border, corner ticks, title, and 16-level grayscale ramp."""
    canvas.clear(0)
    canvas.rect(0, 0, canvas.width, canvas.height, 8)
    # Bright corner ticks to confirm exact 256x64 windowing (0x1C..0x5B)
    for cx, cy in ((0, 0), (252, 0), (0, 60), (252, 60)):
        canvas.fill_rect(cx, cy, 4, 4, 15)

    title = "SSD1322 256x64 SPI OK"
    tw = oled_ui.measure_text_5x7(title)
    oled_ui.draw_text_5x7(canvas, (canvas.width - tw) // 2, 10, title, color=15)

    sub = "0..15 GRAYSCALE RAMP"
    sw = oled_ui.measure_text_5x7(sub)
    oled_ui.draw_text_5x7(canvas, (canvas.width - sw) // 2, 22, sub, color=10)

    # 16 grayscale blocks (14 px wide * 16 = 224 px, centered)
    bar_x = 16
    bar_y = 34
    bar_w = 14
    bar_h = 18
    for level in range(16):
        canvas.fill_rect(bar_x + level * bar_w, bar_y, bar_w, bar_h, level)
    canvas.rect(bar_x - 1, bar_y - 1, 16 * bar_w + 2, bar_h + 2, 6)


def _draw_stage2_icons(canvas):
    """Display all 6 weather icons plus sunrise and sunset sprites."""
    canvas.clear(0)
    title = "WEATHER & SUN ICONS"
    tw = oled_ui.measure_text_5x7(title)
    oled_ui.draw_text_5x7(canvas, (canvas.width - tw) // 2, 4, title, color=12)

    items = (
        (oled_ui.ICON_SUN_16, "SUN"),
        (oled_ui.ICON_PARTLY_16, "PRT"),
        (oled_ui.ICON_CLOUD_16, "CLD"),
        (oled_ui.ICON_RAIN_16, "RN"),
        (oled_ui.ICON_SNOW_16, "SNW"),
        (oled_ui.ICON_BOLT_16, "STM"),
    )
    col_w = 32
    start_x = 6
    for idx, (sprite, label) in enumerate(items):
        cx = start_x + idx * col_w
        canvas.blit_sprite(cx + (col_w - 16) // 2, 18, sprite, color_scale=15)
        lw = oled_ui.measure_text_5x7(label)
        oled_ui.draw_text_5x7(canvas, cx + (col_w - lw) // 2, 40, label, color=9)

    canvas.blit_sprite(210, 20, oled_ui.ICON_SUNRISE_9, color_scale=12)
    oled_ui.draw_text_5x7(canvas, 223, 21, "SR", color=10)
    canvas.blit_sprite(210, 36, oled_ui.ICON_SUNSET_9, color_scale=12)
    oled_ui.draw_text_5x7(canvas, 223, 37, "SS", color=10)


def main():
    oled = SSD1322.from_pins(
        spi_id=_cfg("OLED_SPI_ID", 0),
        cs=_cfg("PIN_OLED_CS", 17),
        sck=_cfg("PIN_OLED_SCK", 18),
        mosi=_cfg("PIN_OLED_MOSI", 19),
        res=_cfg("PIN_OLED_RES", 20),
        dc=_cfg("PIN_OLED_DC", 21),
        baudrate=_cfg("OLED_SPI_BAUDRATE", 4000000),
        rotate_180=_cfg("OLED_ROTATE_180", False),
    )
    canvas = oled_ui.Canvas(SSD1322.WIDTH, SSD1322.HEIGHT)

    # Stage 1: border, title, grayscale ramp
    _draw_stage1_diagnostics(canvas)
    oled.show(canvas.buf)
    time.sleep(3)

    # Stage 2: weather and sun icon gallery
    _draw_stage2_icons(canvas)
    oled.show(canvas.buf)
    time.sleep(3)

    # Stage 3: live mock clock cycling brightness presets High -> Med -> Low -> Night
    mock_today = {
        "date": "2026-12-18",
        "hi": 54,
        "lo": 37,
        "period_icons": [weather.CH_SUN, weather.CH_PARTLY, weather.CH_RAIN],
        "sunrise_tm": (2026, 12, 18, 7, 14, 0, 4, 352),
        "sunset_tm": (2026, 12, 18, 16, 32, 0, 4, 352),
    }
    mock_tomorrow = {
        "date": "2026-12-19",
        "hi": 62,
        "lo": 44,
        "period_icons": [weather.CH_SUN, weather.CH_SUN, weather.CH_PARTLY],
        "sunrise_tm": (2026, 12, 19, 7, 15, 0, 5, 353),
        "sunset_tm": (2026, 12, 19, 16, 32, 0, 5, 353),
    }
    mock_weather = {
        "hi": mock_today["hi"],
        "lo": mock_today["lo"],
        "period_icons": mock_today["period_icons"],
        "sunrise_tm": mock_today["sunrise_tm"],
        "sunset_tm": mock_today["sunset_tm"],
        "utc_offset_s": -18000,
        "days": [mock_today, mock_tomorrow],
    }
    cycle_order = ("High", "Med", "Low", "Night")
    ticks = 0
    while True:
        preset_name = cycle_order[(ticks // 5) % len(cycle_order)]
        name, contrast, master, precharge_v, second_precharge = (
            oled_ui.resolve_brightness(preset_name, None)
        )
        oled.set_contrast(contrast, master)
        oled.set_precharge(precharge_v, second_precharge)

        sec = ticks % 60
        minute = 32 + (ticks // 60) % 28
        mock_tm = (2026, 12, 18, 18, minute, sec, 4, 352)
        hud = "Bright: {}".format(name) if (ticks % 5) < 2 else None
        shift = oled_ui.get_pixel_shift(ticks // 10)

        oled_ui.render_clock_screen(
            canvas,
            mock_tm,
            mock_weather,
            time_format=_cfg("TIME_FORMAT", "h:mm a"),
            date_format=_cfg("DATE_FORMAT", "EEE, MMM d"),
            use_24h=_cfg("USE_24_HOUR", False),
            blink_colon=(ticks % 2 == 0),
            period_hours=_cfg("PERIOD_HOURS", weather.DEFAULT_PERIODS),
            period_labels=_cfg("PERIOD_LABELS", None),
            shift=shift,
            wifi_ok=True,
            hud_text=hud,
            ghost_color=_cfg("CLOCK_GHOST_LEVEL", oled_ui.DEFAULT_GHOST_COLOR),
            tomorrow_hour=_cfg("WEATHER_TOMORROW_HOUR", oled_ui.DEFAULT_TOMORROW_HOUR),
        )
        oled.show(canvas.buf)
        ticks += 1
        time.sleep(1)


if __name__ == "__main__":
    main()

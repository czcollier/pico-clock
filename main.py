"""Raspberry Pi Pico 2 W Internet Clock & Weather (SSD1322 OLED or 16x2 LCD)."""

import time
import network
import ntptime
from machine import Pin

import oled_ui
from weather import (
    CH_WIFI,
    DEFAULT_PERIODS,
    fetch_weather,
    format_time_line,
    format_weather_lines,
)


def sync_ntp(host):
    """Synchronize the Pico RTC to UTC via NTP."""
    try:
        ntptime.host = host
        ntptime.settime()
        return True
    except Exception as exc:
        print("NTP sync failed:", exc)
        return False


def connect_wifi_oled(oled, canvas, wlan, ssid, password, timeout_s=20):
    """Connect `wlan` to Wi-Fi while showing status on the SSD1322 OLED."""
    wlan.active(True)
    if wlan.isconnected():
        return True

    wlan.connect(ssid, password)
    deadline = time.ticks_add(time.ticks_ms(), timeout_s * 1000)
    dots = 0
    while not wlan.isconnected():
        if time.ticks_diff(deadline, time.ticks_ms()) <= 0:
            oled_ui.render_status_screen(
                canvas, "WiFi timeout", "Retrying in 30s"
            )
            oled.show(canvas.buf)
            return False
        dots = (dots + 1) % 4
        oled_ui.render_status_screen(
            canvas, "Connecting WiFi", ssid, progress_dots=dots
        )
        oled.show(canvas.buf)
        time.sleep_ms(400)

    ip = wlan.ifconfig()[0]
    oled_ui.render_status_screen(canvas, "WiFi connected", ip)
    oled.show(canvas.buf)
    time.sleep_ms(1200)
    return True


def connect_wifi_lcd(lcd, wlan, ssid, password, timeout_s=20):
    """Connect `wlan` to Wi-Fi while showing progress on the 16x2 LCD."""
    wlan.active(True)
    if wlan.isconnected():
        return True

    wlan.connect(ssid, password)
    deadline = time.ticks_add(time.ticks_ms(), timeout_s * 1000)
    dots = 0
    while not wlan.isconnected():
        if time.ticks_diff(deadline, time.ticks_ms()) <= 0:
            lcd.write_line(0, "WiFi timeout")
            lcd.write_line(1, "Retrying soon...")
            return False
        dots = (dots + 1) % 4
        lcd.write_line(0, CH_WIFI + " WiFi connect" + ("." * dots))
        lcd.write_line(1, ssid[:16])
        time.sleep_ms(400)

    ip = wlan.ifconfig()[0]
    lcd.write_line(0, CH_WIFI + " WiFi OK")
    lcd.write_line(1, ip)
    time.sleep_ms(1200)
    return True


def _run_oled(config):
    from ssd1322 import SSD1322

    oled = SSD1322.from_pins(
        spi_id=getattr(config, "OLED_SPI_ID", 0),
        cs=getattr(config, "PIN_OLED_CS", 17),
        sck=getattr(config, "PIN_OLED_SCK", 18),
        mosi=getattr(config, "PIN_OLED_MOSI", 19),
        res=getattr(config, "PIN_OLED_RES", 20),
        dc=getattr(config, "PIN_OLED_DC", 21),
        baudrate=getattr(config, "OLED_SPI_BAUDRATE", 4000000),
        rotate_180=getattr(config, "OLED_ROTATE_180", False),
    )
    canvas = oled_ui.Canvas(SSD1322.WIDTH, SSD1322.HEIGHT)

    btn_pin = getattr(config, "PIN_BUTTON", 15)
    button = Pin(btn_pin, Pin.IN, Pin.PULL_UP) if btn_pin is not None else None
    btn2_pin = getattr(config, "PIN_BUTTON_2", None)
    button2 = Pin(btn2_pin, Pin.IN, Pin.PULL_UP) if btn2_pin is not None else None

    btn_prev = 1
    btn_down_ms = None
    btn_long_fired = False
    btn_last_edge_ms = 0

    btn2_prev = 1
    btn2_last_edge_ms = 0

    utc_offset_s = getattr(config, "FALLBACK_UTC_OFFSET_S", 0)
    ntp_host = getattr(config, "NTP_HOST", "pool.ntp.org")
    ntp_interval_ms = getattr(config, "NTP_SYNC_INTERVAL_S", 6 * 3600) * 1000
    weather_interval_ms = getattr(config, "WEATHER_INTERVAL_S", 600) * 1000
    retry_ms = 60 * 1000

    temp_unit = getattr(config, "TEMP_UNIT", "F")
    use_24h = getattr(config, "USE_24_HOUR", False)
    time_format = getattr(
        config, "TIME_FORMAT", "HH:mm" if use_24h else "h:mm a"
    )
    date_format = getattr(config, "DATE_FORMAT", "EEE, MMM d")
    blink_colon_enabled = getattr(config, "BLINK_COLON", True)
    periods = getattr(config, "PERIOD_HOURS", DEFAULT_PERIODS)
    period_labels = getattr(config, "PERIOD_LABELS", None)

    night_start = getattr(config, "NIGHT_START_HOUR", 22)
    night_end = getattr(config, "NIGHT_END_HOUR", 7)
    day_preset = getattr(config, "DAY_BRIGHTNESS", 3)
    night_preset = getattr(config, "NIGHT_BRIGHTNESS", 0)
    shift_interval_ms = getattr(config, "PIXEL_SHIFT_INTERVAL_S", 900) * 1000
    clock_ghost_level = getattr(
        config, "CLOCK_GHOST_LEVEL", oled_ui.DEFAULT_GHOST_COLOR
    )
    tomorrow_hour = getattr(
        config, "WEATHER_TOMORROW_HOUR", oled_ui.DEFAULT_TOMORROW_HOUR
    )

    # Apply initial brightness before boot status messages
    b_mode_idx = 0  # "Auto"
    _, init_contrast, init_master, init_precharge_v, init_second_precharge = (
        oled_ui.resolve_brightness(
            oled_ui.BRIGHTNESS_MODES[b_mode_idx],
            None,
            night_start=night_start,
            night_end=night_end,
            day_preset=day_preset,
            night_preset=night_preset,
        )
    )
    oled.set_contrast(init_contrast, init_master)
    oled.set_precharge(init_precharge_v, init_second_precharge)

    wlan = network.WLAN(network.STA_IF)
    connect_wifi_oled(oled, canvas, wlan, config.WIFI_SSID, config.WIFI_PASSWORD)

    weather_data = None
    weather_rev = 0
    ntp_synced = False

    now = time.ticks_ms()
    next_ntp_ms = now
    next_weather_ms = now
    next_shift_ms = time.ticks_add(now, shift_interval_ms)
    last_wifi_retry_ms = now

    shift_step = 0
    hud_text = None
    hud_until_ms = now
    last_render_key = None

    while True:
        now = time.ticks_ms()

        # Reconnect Wi-Fi if dropped (throttled to every 30 s)
        wifi_ok = wlan.isconnected()
        if not wifi_ok and time.ticks_diff(now, last_wifi_retry_ms) >= 30000:
            last_wifi_retry_ms = now
            connect_wifi_oled(
                oled, canvas, wlan, config.WIFI_SSID, config.WIFI_PASSWORD, timeout_s=15
            )
            wifi_ok = wlan.isconnected()
            last_render_key = None

        # Periodic / retry NTP sync
        if wifi_ok and time.ticks_diff(now, next_ntp_ms) >= 0:
            if not ntp_synced:
                oled_ui.render_status_screen(
                    canvas, "Syncing clock", ntp_host
                )
                oled.show(canvas.buf)
            if sync_ntp(ntp_host):
                ntp_synced = True
                next_ntp_ms = time.ticks_add(time.ticks_ms(), ntp_interval_ms)
                last_render_key = None
            else:
                next_ntp_ms = time.ticks_add(time.ticks_ms(), retry_ms)

        # Periodic / retry Open-Meteo weather fetch
        if wifi_ok and time.ticks_diff(now, next_weather_ms) >= 0:
            try:
                if weather_data is None:
                    oled_ui.render_status_screen(
                        canvas, "Loading weather", "Open-Meteo"
                    )
                    oled.show(canvas.buf)
                fresh = fetch_weather(
                    config.LATITUDE,
                    config.LONGITUDE,
                    temp_unit,
                    periods=periods,
                )
                weather_data = fresh
                weather_rev += 1
                utc_offset_s = fresh["utc_offset_s"]
                next_weather_ms = time.ticks_add(time.ticks_ms(), weather_interval_ms)
            except Exception as exc:
                print("Weather fetch failed:", exc)
                next_weather_ms = time.ticks_add(time.ticks_ms(), retry_ms)

        # Button 1 (GP15): short press cycles brightness; long press (>=800 ms) refreshes
        now = time.ticks_ms()
        if button is not None:
            cur = button.value()
            if btn_prev == 1 and cur == 0:
                if time.ticks_diff(now, btn_last_edge_ms) >= 200:
                    btn_down_ms = now
                    btn_long_fired = False
                    btn_last_edge_ms = now
            elif cur == 0 and btn_down_ms is not None and not btn_long_fired:
                if time.ticks_diff(now, btn_down_ms) >= 800:
                    btn_long_fired = True
                    next_ntp_ms = now
                    next_weather_ms = now
                    hud_text = "Refreshing..."
                    hud_until_ms = time.ticks_add(now, 2000)
            elif btn_prev == 0 and cur == 1:
                if btn_down_ms is not None and not btn_long_fired:
                    b_mode_idx = (b_mode_idx + 1) % len(oled_ui.BRIGHTNESS_MODES)
                    mode_name = oled_ui.BRIGHTNESS_MODES[b_mode_idx]
                    hud_text = "Bright: {}".format(mode_name)
                    hud_until_ms = time.ticks_add(now, 2000)
                btn_down_ms = None
                btn_long_fired = False
                btn_last_edge_ms = now
            btn_prev = cur

        # Optional Button 2 (e.g. GP14): falling edge forces immediate refresh
        if button2 is not None:
            cur2 = button2.value()
            if btn2_prev == 1 and cur2 == 0:
                if time.ticks_diff(now, btn2_last_edge_ms) >= 250:
                    next_ntp_ms = now
                    next_weather_ms = now
                    hud_text = "Refreshing..."
                    hud_until_ms = time.ticks_add(now, 2000)
                    btn2_last_edge_ms = now
            btn2_prev = cur2

        if hud_text is not None and time.ticks_diff(now, hud_until_ms) >= 0:
            hud_text = None

        if shift_interval_ms > 0 and time.ticks_diff(now, next_shift_ms) >= 0:
            shift_step = (shift_step + 1) % len(oled_ui.PIXEL_SHIFT_PATH)
            next_shift_ms = time.ticks_add(now, shift_interval_ms)

        sec = time.time()
        local_tm = time.gmtime(sec + utc_offset_s) if ntp_synced else None

        b_mode = oled_ui.BRIGHTNESS_MODES[b_mode_idx]
        _, contrast, master, precharge_v, second_precharge = oled_ui.resolve_brightness(
            b_mode,
            local_tm,
            night_start=night_start,
            night_end=night_end,
            day_preset=day_preset,
            night_preset=night_preset,
        )
        oled.set_contrast(contrast, master)
        oled.set_precharge(precharge_v, second_precharge)

        shift = oled_ui.get_pixel_shift(shift_step)
        render_key = (sec, ntp_synced, weather_rev, shift_step, wifi_ok, hud_text)
        if render_key != last_render_key:
            last_render_key = render_key
            blink_colon = (not blink_colon_enabled) or (sec % 2 == 0)
            oled_ui.render_clock_screen(
                canvas,
                local_tm,
                weather_data,
                time_format=time_format,
                date_format=date_format,
                use_24h=use_24h,
                blink_colon=blink_colon,
                period_hours=periods,
                period_labels=period_labels,
                shift=shift,
                wifi_ok=wifi_ok,
                hud_text=hud_text,
                ghost_color=clock_ghost_level,
                tomorrow_hour=tomorrow_hour,
            )
            oled.show(canvas.buf)

        time.sleep_ms(100)


def _run_lcd(config):
    from lcd1602 import LCD1602

    lcd = LCD1602(
        config.PIN_RS,
        config.PIN_E,
        config.PIN_D4,
        config.PIN_D5,
        config.PIN_D6,
        config.PIN_D7,
    )
    lcd.load_default_icons()

    btn_pin = getattr(config, "PIN_BUTTON", None)
    button = Pin(btn_pin, Pin.IN, Pin.PULL_UP) if btn_pin is not None else None
    prev_btn = 1
    last_btn_ms = 0

    wlan = network.WLAN(network.STA_IF)
    connect_wifi_lcd(lcd, wlan, config.WIFI_SSID, config.WIFI_PASSWORD)

    utc_offset_s = getattr(config, "FALLBACK_UTC_OFFSET_S", 0)
    ntp_host = getattr(config, "NTP_HOST", "pool.ntp.org")
    ntp_interval_ms = getattr(config, "NTP_SYNC_INTERVAL_S", 6 * 3600) * 1000
    weather_interval_ms = getattr(config, "WEATHER_INTERVAL_S", 600) * 1000
    cycle_ms = getattr(config, "DISPLAY_CYCLE_S", 6) * 1000
    retry_ms = 60 * 1000

    temp_unit = getattr(config, "TEMP_UNIT", "F")
    use_24h = getattr(config, "USE_24_HOUR", False)
    time_format = getattr(
        config, "TIME_FORMAT", "HH:mm" if use_24h else "h:mm a"
    )
    date_format = getattr(config, "DATE_FORMAT", "EEE, MMM d")
    blink_colon_enabled = getattr(config, "BLINK_COLON", True)
    periods = getattr(config, "PERIOD_HOURS", DEFAULT_PERIODS)

    weather_data = None
    view_idx = 0
    ntp_synced = False

    now = time.ticks_ms()
    next_ntp_ms = now
    next_weather_ms = now
    next_cycle_ms = time.ticks_add(now, cycle_ms)
    last_second = -1
    last_wifi_retry_ms = now

    while True:
        now = time.ticks_ms()

        # Reconnect Wi-Fi if dropped (throttled to every 30 s)
        if not wlan.isconnected() and time.ticks_diff(now, last_wifi_retry_ms) >= 30000:
            last_wifi_retry_ms = now
            connect_wifi_lcd(
                lcd, wlan, config.WIFI_SSID, config.WIFI_PASSWORD, timeout_s=15
            )

        # Periodic / retry NTP sync
        if wlan.isconnected() and time.ticks_diff(now, next_ntp_ms) >= 0:
            if not ntp_synced:
                lcd.write_line(1, "Syncing clock...")
            if sync_ntp(ntp_host):
                ntp_synced = True
                next_ntp_ms = time.ticks_add(time.ticks_ms(), ntp_interval_ms)
            else:
                next_ntp_ms = time.ticks_add(time.ticks_ms(), retry_ms)

        # Periodic / retry Open-Meteo weather fetch
        if wlan.isconnected() and time.ticks_diff(now, next_weather_ms) >= 0:
            try:
                if weather_data is None:
                    lcd.write_line(1, "Loading weather ")
                fresh = fetch_weather(
                    config.LATITUDE,
                    config.LONGITUDE,
                    temp_unit,
                    periods=periods,
                )
                weather_data = fresh
                utc_offset_s = fresh["utc_offset_s"]
                next_weather_ms = time.ticks_add(time.ticks_ms(), weather_interval_ms)
            except Exception as exc:
                print("Weather fetch failed:", exc)
                next_weather_ms = time.ticks_add(time.ticks_ms(), retry_ms)

        # Button handling (falling edge with 250 ms debounce)
        advance_view = False
        if button is not None:
            cur_btn = button.value()
            if prev_btn == 1 and cur_btn == 0:
                if time.ticks_diff(now, last_btn_ms) >= 250:
                    advance_view = True
                    last_btn_ms = now
            prev_btn = cur_btn

        if time.ticks_diff(now, next_cycle_ms) >= 0:
            advance_view = True

        sec = time.time()
        local_tm = time.gmtime(sec + utc_offset_s) if ntp_synced else None

        views = format_weather_lines(
            weather_data,
            tm=local_tm,
            date_format=date_format,
            use_24h=use_24h,
        )
        if advance_view:
            view_idx = (view_idx + 1) % len(views)
            next_cycle_ms = time.ticks_add(now, cycle_ms)
        elif view_idx >= len(views):
            view_idx = 0

        if sec != last_second:
            last_second = sec
            if local_tm is not None:
                blink_colon = (not blink_colon_enabled) or (sec % 2 == 0)
                time_row = format_time_line(
                    local_tm,
                    time_format=time_format,
                    use_24h=use_24h,
                    blink_colon=blink_colon,
                )
            else:
                time_row = "Clock sync wait "
            lcd.write_line(0, time_row)

        lcd.write_line(1, views[view_idx])
        time.sleep_ms(100)


def main():
    try:
        import config
    except ImportError:
        from ssd1322 import SSD1322

        oled = SSD1322.from_pins()
        canvas = oled_ui.Canvas(SSD1322.WIDTH, SSD1322.HEIGHT)
        oled_ui.render_status_screen(
            canvas, "Missing config.py", "Copy config.example.py"
        )
        oled.show(canvas.buf)
        return

    display_type = str(getattr(config, "DISPLAY_TYPE", "ssd1322")).lower()
    if display_type == "lcd1602":
        _run_lcd(config)
    else:
        _run_oled(config)


if __name__ == "__main__":
    main()

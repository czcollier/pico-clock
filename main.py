"""Raspberry Pi Pico 2 W Internet Clock & Weather on a 16x2 LCD."""

import time
import network
import ntptime
from machine import Pin

from lcd1602 import LCD1602
from weather import (
    CH_WIFI,
    DEFAULT_PERIODS,
    fetch_weather,
    format_time_line,
    format_weather_lines,
)


def connect_wifi(lcd, wlan, ssid, password, timeout_s=20):
    """Connect `wlan` to Wi-Fi while showing progress on the LCD."""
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


def sync_ntp(host):
    """Synchronize the Pico RTC to UTC via NTP."""
    try:
        ntptime.host = host
        ntptime.settime()
        return True
    except Exception as exc:
        print("NTP sync failed:", exc)
        return False


def main():
    try:
        import config
    except ImportError:
        lcd = LCD1602(16, 17, 18, 19, 20, 21)
        lcd.write_line(0, "Missing config")
        lcd.write_line(1, "Copy example.py")
        return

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
    connect_wifi(lcd, wlan, config.WIFI_SSID, config.WIFI_PASSWORD)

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
            connect_wifi(lcd, wlan, config.WIFI_SSID, config.WIFI_PASSWORD, timeout_s=15)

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

        # Refresh LCD Row 0 once per second, Row 1 via cached write_line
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


if __name__ == "__main__":
    main()

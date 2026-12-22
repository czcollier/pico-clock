"""Template configuration for the Pico 2 W clock & weather display.

Copy this file to `config.py` and edit with your Wi-Fi credentials and location.
"""

WIFI_SSID = "your-wifi-ssid"
WIFI_PASSWORD = "your-wifi-password"

# Coordinates used by Open-Meteo for local weather and automatic timezone/DST.
LATITUDE = 40.7128
LONGITUDE = -74.0060

# Active display backend: "ssd1322" (3.12" 256x64 SPI OLED) or "lcd1602" (16x2 LCD)
DISPLAY_TYPE = "ssd1322"

# Display units and Java DateTimeFormatter-style patterns
TEMP_UNIT = "F"                  # "F" or "C"
USE_24_HOUR = False              # Used for sunrise/sunset and TIME_FORMAT fallback
TIME_FORMAT = "h:mm a"           # e.g. "HH:mm", "h:mm:ss a", "EEE h:mm a"
DATE_FORMAT = "EEE, MMM d"       # e.g. "yyyy-MM-dd", "EEEE, MMM d"
BLINK_COLON = True               # Blink ":" every second in TIME_FORMAT

# Daytime windows (start_hour, end_hour) in 24h local time:
# Morning (5-10am), Mid-afternoon (10am-3pm), Late-afternoon (3-8pm)
PERIOD_HOURS = ((5, 10), (10, 15), (15, 20))
PERIOD_LABELS = ("AM", "MID", "EVE")  # Optional; set None to auto-derive from PERIOD_HOURS
WEATHER_TOMORROW_HOUR = 12       # Local 24h hour to switch forecast to tomorrow (None disables)

# Refresh intervals (seconds)
NTP_HOST = "pool.ntp.org"
NTP_SYNC_INTERVAL_S = 6 * 3600
WEATHER_INTERVAL_S = 600

# Fallback UTC offset before the first weather fetch succeeds (e.g., EST = -5h)
FALLBACK_UTC_OFFSET_S = -5 * 3600

# Phase 2: 3.12" SSD1322 (256x64) 4-wire SPI0 OLED pinout & options
OLED_SPI_ID = 0
PIN_OLED_CS = 17                 # Chip Select
PIN_OLED_SCK = 18                # Module silkscreen: SCL
PIN_OLED_MOSI = 19               # Module silkscreen: SDA
PIN_OLED_RES = 20                # Active-low Reset
PIN_OLED_DC = 21                 # Data / Command
OLED_SPI_BAUDRATE = 4000000      # 4 MHz (raise to 8-10 MHz after breadboard check)
OLED_ROTATE_180 = False          # Set True if mounting the OLED upside down
CLOCK_GHOST_LEVEL = 2            # Unlit 7-seg ghost brightness: 0=off, 1=faint, 2=subtle AA

# OLED safeguards: automatic night dimming & burn-in pixel shift
# Presets: 0=Night, 1=Low, 2=Med, 3=High
NIGHT_START_HOUR = 22            # 24h local hour to begin dimming (equal to end disables)
NIGHT_END_HOUR = 7               # 24h local hour to restore daytime brightness
DAY_BRIGHTNESS = 3               # Preset index during daytime (default High)
NIGHT_BRIGHTNESS = 0             # Preset index at night (default Night)
PIXEL_SHIFT_INTERVAL_S = 900     # Shift static elements 1 px every 15 min (0 disables)

# Pushbuttons (active-low to GND using internal pull-ups)
PIN_BUTTON = 15                  # OLED: short=brightness, long(>=0.8s)=refresh; LCD: next view
PIN_BUTTON_2 = None              # Optional OLED button (e.g. 14) for dedicated manual refresh

# Phase 1 legacy: 16x2 HD44780 LCD (used only when DISPLAY_TYPE = "lcd1602")
DISPLAY_CYCLE_S = 6
PIN_RS = 16
PIN_E = 17
PIN_D4 = 18
PIN_D5 = 19
PIN_D6 = 20
PIN_D7 = 21

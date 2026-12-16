"""Template configuration for the Pico 2 W 16x2 LCD clock & weather display.

Copy this file to `config.py` and edit with your Wi-Fi credentials and location.
"""

WIFI_SSID = "your-wifi-ssid"
WIFI_PASSWORD = "your-wifi-password"

# Coordinates used by Open-Meteo for local weather and automatic timezone/DST.
LATITUDE = 40.7128
LONGITUDE = -74.0060

# Display units and Java DateTimeFormatter-style patterns (max 16 chars per row)
TEMP_UNIT = "F"                  # "F" or "C"
USE_24_HOUR = False              # Used for sunrise/sunset and TIME_FORMAT fallback
TIME_FORMAT = "h:mm a"           # e.g. "HH:mm", "h:mm:ss a", "EEE h:mm a"
DATE_FORMAT = "EEE, MMM d"       # e.g. "yyyy-MM-dd", "EEEE, MMM d"
BLINK_COLON = True               # Blink ":" every second in TIME_FORMAT

# Daytime windows (start_hour, end_hour) in 24h local time:
# Morning (5-10am), Mid-afternoon (10am-3pm), Late-afternoon (3-8pm)
PERIOD_HOURS = ((5, 10), (10, 15), (15, 20))

# Refresh intervals (seconds)
NTP_HOST = "pool.ntp.org"
NTP_SYNC_INTERVAL_S = 6 * 3600
WEATHER_INTERVAL_S = 600
DISPLAY_CYCLE_S = 6

# Fallback UTC offset before the first weather fetch succeeds (e.g., EST = -5h)
FALLBACK_UTC_OFFSET_S = -5 * 3600

# Pico 2 W GPIO pin mapping (4-bit parallel HD44780 mode, RW tied to GND)
PIN_RS = 16
PIN_E = 17
PIN_D4 = 18
PIN_D5 = 19
PIN_D6 = 20
PIN_D7 = 21

# Optional momentary pushbutton wired between GP15 and GND
PIN_BUTTON = 15

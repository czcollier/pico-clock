"""Standalone 16x2 LCD hardware wiring test (no Wi-Fi required)."""

import time
from lcd1602 import LCD1602

try:
    import config

    PIN_RS = config.PIN_RS
    PIN_E = config.PIN_E
    PIN_D4 = config.PIN_D4
    PIN_D5 = config.PIN_D5
    PIN_D6 = config.PIN_D6
    PIN_D7 = config.PIN_D7
except ImportError:
    PIN_RS = 16
    PIN_E = 17
    PIN_D4 = 18
    PIN_D5 = 19
    PIN_D6 = 20
    PIN_D7 = 21


def main():
    lcd = LCD1602(PIN_RS, PIN_E, PIN_D4, PIN_D5, PIN_D6, PIN_D7)
    lcd.load_default_icons()

    lcd.write_line(0, "Pico 2 W Clock")
    lcd.write_line(1, "LCD 4-bit OK!")
    time.sleep(2)

    icons = "".join(chr(i) for i in range(8))
    lcd.write_line(0, "Icons: " + icons)

    seconds = 0
    while True:
        lcd.write_line(1, "Up: {:05d}s  OK".format(seconds))
        seconds += 1
        time.sleep(1)


if __name__ == "__main__":
    main()

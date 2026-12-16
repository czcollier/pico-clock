"""Pure MicroPython 4-bit HD44780 driver for 16x2 (1602A) character LCDs."""

import time
from machine import Pin

# Custom 5x8 CGRAM glyphs (slots 0-7)
ICON_DEGREE = (0x06, 0x09, 0x09, 0x06, 0x00, 0x00, 0x00, 0x00)
ICON_SUN = (0x04, 0x15, 0x0E, 0x1F, 0x0E, 0x15, 0x04, 0x00)
ICON_PARTLY = (0x0A, 0x1C, 0x0A, 0x07, 0x0F, 0x1F, 0x0E, 0x00)
ICON_CLOUD = (0x00, 0x00, 0x0C, 0x1E, 0x1F, 0x1F, 0x0E, 0x00)
ICON_RAIN = (0x0C, 0x1E, 0x1F, 0x00, 0x15, 0x0A, 0x15, 0x00)
ICON_SNOW = (0x0A, 0x04, 0x1F, 0x04, 0x0A, 0x00, 0x11, 0x00)
ICON_BOLT = (0x06, 0x0C, 0x1F, 0x06, 0x0C, 0x18, 0x10, 0x00)
ICON_WIFI = (0x00, 0x0E, 0x11, 0x04, 0x0A, 0x00, 0x04, 0x00)

DEFAULT_ICONS = (
    ICON_DEGREE,
    ICON_SUN,
    ICON_PARTLY,
    ICON_CLOUD,
    ICON_RAIN,
    ICON_SNOW,
    ICON_BOLT,
    ICON_WIFI,
)

# HD44780 commands
_CMD_CLEAR = 0x01
_CMD_HOME = 0x02
_CMD_ENTRY_MODE = 0x06
_CMD_DISPLAY_OFF = 0x08
_CMD_DISPLAY_ON = 0x0C
_CMD_FUNCTION_4BIT_2LINE = 0x28
_CMD_SET_CGRAM = 0x40
_CMD_SET_DDRAM = 0x80

_ROW_OFFSETS = (0x00, 0x40, 0x14, 0x54)


def _as_out_pin(pin_or_num):
    if isinstance(pin_or_num, int):
        return Pin(pin_or_num, Pin.OUT, value=0)
    pin_or_num.init(Pin.OUT, value=0)
    return pin_or_num


class LCD1602:
    """HD44780 character LCD driver operating in write-only 4-bit parallel mode."""

    def __init__(self, rs, e, d4, d5, d6, d7, cols=16, rows=2):
        self.cols = cols
        self.rows = rows
        self._rs = _as_out_pin(rs)
        self._e = _as_out_pin(e)
        self._data = (
            _as_out_pin(d4),
            _as_out_pin(d5),
            _as_out_pin(d6),
            _as_out_pin(d7),
        )
        self._line_cache = [None] * rows
        self._init_display()

    def _pulse_enable(self, long_delay=False):
        self._e.value(1)
        time.sleep_us(2)
        self._e.value(0)
        if long_delay:
            time.sleep_ms(2)
        else:
            time.sleep_us(50)

    def _write_nibble(self, nibble, long_delay=False):
        for bit in range(4):
            self._data[bit].value((nibble >> bit) & 1)
        self._pulse_enable(long_delay=long_delay)

    def _send(self, value, rs_mode):
        self._rs.value(rs_mode)
        self._write_nibble((value >> 4) & 0x0F, long_delay=False)
        long_cmd = rs_mode == 0 and value in (_CMD_CLEAR, _CMD_HOME)
        self._write_nibble(value & 0x0F, long_delay=long_cmd)

    def _cmd(self, cmd):
        self._send(cmd, 0)

    def _data_byte(self, byte):
        self._send(byte, 1)

    def _init_display(self):
        # Datasheet 4-bit initialization sequence
        time.sleep_ms(50)
        self._rs.value(0)
        self._e.value(0)

        self._write_nibble(0x03)
        time.sleep_ms(5)
        self._write_nibble(0x03)
        time.sleep_ms(1)
        self._write_nibble(0x03)
        time.sleep_ms(1)
        self._write_nibble(0x02)
        time.sleep_ms(1)

        self._cmd(_CMD_FUNCTION_4BIT_2LINE)
        self._cmd(_CMD_DISPLAY_OFF)
        self.clear()
        self._cmd(_CMD_ENTRY_MODE)
        self.display_on()

    def clear(self):
        """Clear display contents and reset cursor to (0, 0)."""
        self._cmd(_CMD_CLEAR)
        self._line_cache = [None] * self.rows

    def home(self):
        """Return cursor to (0, 0) without clearing DDRAM."""
        self._cmd(_CMD_HOME)

    def display_on(self):
        """Turn the LCD segments on (cursor hidden)."""
        self._cmd(_CMD_DISPLAY_ON)

    def display_off(self):
        """Turn the LCD segments off while keeping DDRAM intact."""
        self._cmd(_CMD_DISPLAY_OFF)

    def move_to(self, col, row):
        """Move cursor to column `col` and row `row` (0-indexed)."""
        if row < 0:
            row = 0
        elif row >= self.rows:
            row = self.rows - 1
        if col < 0:
            col = 0
        elif col >= self.cols:
            col = self.cols - 1
        self._cmd(_CMD_SET_DDRAM | (_ROW_OFFSETS[row] + col))

    def putstr(self, text):
        """Write characters starting at the current cursor position."""
        for ch in text:
            self._data_byte(ord(ch) & 0xFF)

    def write_line(self, row, text):
        """Pad or truncate `text` to `self.cols` and write it to `row` if changed."""
        if row < 0 or row >= self.rows:
            return
        if len(text) >= self.cols:
            line = text[: self.cols]
        else:
            line = text + (" " * (self.cols - len(text)))
        if self._line_cache[row] == line:
            return
        self.move_to(0, row)
        self.putstr(line)
        self._line_cache[row] = line

    def create_char(self, location, charmap):
        """Program a 5x8 custom character into CGRAM slot `location` (0-7)."""
        loc = location & 0x07
        self._cmd(_CMD_SET_CGRAM | (loc << 3))
        for i in range(8):
            row_bits = charmap[i] if i < len(charmap) else 0
            self._data_byte(row_bits & 0x1F)
        self.move_to(0, 0)

    def load_default_icons(self):
        """Load the built-in degree and weather icons into CGRAM slots 0-7."""
        for idx, glyph in enumerate(DEFAULT_ICONS):
            self.create_char(idx, glyph)

"""MicroPython 4-wire SPI driver for 3.12" SSD1322 (256x64, 4-bit grayscale) OLED.

Kept free of top-level `machine` imports so driver logic can be unit-tested
on CPython with mock SPI and Pin objects.
"""

import time


def _sleep_ms(ms):
    if hasattr(time, "sleep_ms"):
        time.sleep_ms(ms)
    else:
        time.sleep(ms / 1000.0)


class SSD1322:
    """Driver for a 256x64 SSD1322 OLED over 4-wire SPI (GS4_HMSB packed)."""

    WIDTH = 256
    HEIGHT = 64
    BUF_SIZE = 8192  # 256 * 64 // 2 bytes (2 pixels per byte)

    # Physical 256x64 panel window inside SSD1322's 480-column GDDRAM
    COL_START = 0x1C  # 28
    COL_END = 0x5B    # 91  (64 column addresses * 4 px = 256 px)
    ROW_START = 0x00
    ROW_END = 0x3F    # 63  (64 rows)

    # Perceptually linear (~gamma 2.5) pulse widths (DCLKs, 0..180) for GS1..GS15.
    # Replaces the flat-looking default linear table (0xB9) so low levels (1..2)
    # stay subtle and mid-tones (7..12) separate cleanly from peak brightness (15).
    GAMMA_GRAYSCALE_TABLE = (
        0, 1, 3, 6, 11, 18, 27, 38, 50, 66, 84, 104, 127, 152, 180
    )

    def __init__(
        self,
        spi,
        cs,
        dc,
        res,
        rotate_180=False,
        contrast=0x9F,
        master=0x0F,
        grayscale_table=GAMMA_GRAYSCALE_TABLE,
        precharge_v=0x1F,
        second_precharge=0x08,
    ):
        self.spi = spi
        self.cs = cs
        self.dc = dc
        self.res = res
        self._rotate_180 = bool(rotate_180)
        self._init_contrast = contrast
        self._init_master = master
        self._grayscale_table = grayscale_table
        self._init_precharge_v = precharge_v
        self._init_second_precharge = second_precharge
        self._last_contrast = None
        self._last_master = None
        self._last_precharge_v = None
        self._last_second_precharge = None

        self.cs(1)
        self.dc(0)
        self.res(1)
        self.init()

    @classmethod
    def from_pins(
        cls,
        spi_id=0,
        cs=17,
        sck=18,
        mosi=19,
        res=20,
        dc=21,
        baudrate=4000000,
        rotate_180=False,
        contrast=0x9F,
        master=0x0F,
        grayscale_table=GAMMA_GRAYSCALE_TABLE,
        precharge_v=0x1F,
        second_precharge=0x08,
    ):
        """Construct an SSD1322 instance from Pico 2 W GPIO pin numbers."""
        from machine import Pin, SPI

        spi = SPI(
            spi_id,
            baudrate=baudrate,
            polarity=0,
            phase=0,
            bits=8,
            firstbit=SPI.MSB,
            sck=Pin(sck),
            mosi=Pin(mosi),
        )
        cs_pin = Pin(cs, Pin.OUT, value=1)
        dc_pin = Pin(dc, Pin.OUT, value=0)
        res_pin = Pin(res, Pin.OUT, value=1)
        return cls(
            spi,
            cs_pin,
            dc_pin,
            res_pin,
            rotate_180=rotate_180,
            contrast=contrast,
            master=master,
            grayscale_table=grayscale_table,
            precharge_v=precharge_v,
            second_precharge=second_precharge,
        )

    def write_cmd(self, cmd, data=None):
        """Send a command byte followed by optional parameter bytes."""
        self.cs(0)
        self.dc(0)
        self.spi.write(bytes((cmd,)))
        if data is not None:
            self.dc(1)
            self.spi.write(bytes(data))
        self.cs(1)

    def reset(self):
        """Perform an active-low hardware reset sequence."""
        self.res(1)
        _sleep_ms(1)
        self.res(0)
        _sleep_ms(20)
        self.res(1)
        _sleep_ms(100)

    def init(self):
        """Initialize the SSD1322 controller for a 256x64 4-bit grayscale OLED."""
        self.reset()
        self._last_contrast = None
        self._last_master = None
        self._last_precharge_v = None
        self._last_second_precharge = None

        self.write_cmd(0xFD, (0x12,))        # Unlock command IC
        self.write_cmd(0xAE)                 # Display OFF (sleep mode ON)
        self.write_cmd(0xB3, (0x91,))        # Clock divider=2, oscillator freq=9
        self.write_cmd(0xCA, (0x3F,))        # Multiplex ratio = 64 (1/64 duty)
        self.write_cmd(0xA2, (0x00,))        # Display offset = 0
        self.write_cmd(0xA1, (0x00,))        # Display start line = 0
        self.set_rotation(self._rotate_180)  # Re-map & Dual COM line mode
        self.write_cmd(0xB5, (0x00,))        # Disable GPIO pins
        self.write_cmd(0xAB, (0x01,))        # Enable internal VDD regulator
        self.write_cmd(0xB4, (0xA0, 0xFD))   # Display Enhancement A (ext VSL, low GS)
        self.set_contrast(self._init_contrast, self._init_master)
        self.set_grayscale_table(self._grayscale_table)
        self.write_cmd(0xB1, (0xE2,))        # Phase length (P1=5 DCLK, P2=14 DCLK)
        self.write_cmd(0xD1, (0xA2, 0x20))   # Display Enhancement B (normal)
        self.set_precharge(self._init_precharge_v, self._init_second_precharge)
        self.write_cmd(0xBE, (0x07,))        # VCOMH deselect level (~0.86 * VCC)
        self.write_cmd(0xA6)                 # Normal display (not inverted)
        self.write_cmd(0xA9)                 # Exit partial display

        # Clear GDDRAM before enabling the panel to avoid power-on snow
        self.show(bytearray(self.BUF_SIZE))
        self.write_cmd(0xAF)                 # Display ON (sleep mode OFF)

    def set_rotation(self, rotate_180):
        """Configure orientation via Re-map & Dual COM Line Mode (0xA0).

        Uses A[2]=1 nibble remap so byte packing matches MicroPython GS4_HMSB
        (even X in high nibble, odd X in low nibble), and 0x11 for Dual COM.
        """
        self._rotate_180 = bool(rotate_180)
        remap_a = 0x06 if self._rotate_180 else 0x14
        self.write_cmd(0xA0, (remap_a, 0x11))

    def set_contrast(self, contrast, master=None):
        """Set contrast current (0..255) and optional master current (0..15).

        Caches the last sent values to avoid redundant SPI commands.
        """
        c = max(0, min(255, int(contrast)))
        if c != self._last_contrast:
            self.write_cmd(0xC1, (c,))
            self._last_contrast = c

        if master is not None:
            m = max(0, min(15, int(master)))
            if m != self._last_master:
                self.write_cmd(0xC7, (m,))
                self._last_master = m

    def set_precharge(self, voltage, second_period=None):
        """Set pre-charge voltage (0..31) and optional second period (0..15 DCLKs).

        Caches the last sent values to avoid redundant SPI commands.
        """
        v = max(0, min(0x1F, int(voltage)))
        if v != self._last_precharge_v:
            self.write_cmd(0xBB, (v,))
            self._last_precharge_v = v

        if second_period is not None:
            p = max(0, min(0x0F, int(second_period)))
            if p != self._last_second_precharge:
                self.write_cmd(0xB6, (p,))
                self._last_second_precharge = p

    def set_grayscale_table(self, table=None):
        """Set a custom 15-entry grayscale LUT (GS1..GS15, 0..180) or linear default.

        Passing `None` restores the controller's built-in linear ramp (0xB9).
        """
        if table is None:
            self._grayscale_table = None
            self.write_cmd(0xB9)
            return

        vals = tuple(int(v) for v in table)
        if len(vals) != 15:
            raise ValueError(
                "Grayscale table must have 15 entries (GS1..GS15), got {}".format(
                    len(vals)
                )
            )
        for i, v in enumerate(vals):
            if v < 0 or v > 180:
                raise ValueError(
                    "Grayscale table entry {} out of range 0..180: {}".format(i + 1, v)
                )
            if i > 0 and vals[i - 1] >= v:
                raise ValueError(
                    "Grayscale table must be strictly ascending: {} >= {} at index {}".format(
                        vals[i - 1], v, i
                    )
                )

        self._grayscale_table = vals
        self.write_cmd(0xB8, vals)
        self.write_cmd(0x00)                 # Enable Gray Scale Table

    def poweroff(self):
        """Put the display into low-power sleep mode."""
        self.write_cmd(0xAE)

    def poweron(self):
        """Wake the display from sleep mode."""
        self.write_cmd(0xAF)

    def invert(self, flag):
        """Invert display pixels when `flag` is truthy."""
        self.write_cmd(0xA7 if flag else 0xA6)

    def show(self, buf):
        """Flush an 8192-byte GS4_HMSB framebuffer to the SSD1322 GDDRAM."""
        if len(buf) != self.BUF_SIZE:
            raise ValueError(
                "Expected {} byte buffer, got {}".format(self.BUF_SIZE, len(buf))
            )
        self.write_cmd(0x15, (self.COL_START, self.COL_END))
        self.write_cmd(0x75, (self.ROW_START, self.ROW_END))
        self.cs(0)
        self.dc(0)
        self.spi.write(b"\x5C")
        self.dc(1)
        self.spi.write(buf)
        self.cs(1)

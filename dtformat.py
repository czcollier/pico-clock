"""Java DateTimeFormatter-style date/time formatting for MicroPython and CPython."""

_MONTHS_SHORT = (
    "Jan", "Feb", "Mar", "Apr", "May", "Jun",
    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
)
_MONTHS_FULL = (
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
)
_DAYS_SHORT = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
_DAYS_FULL = (
    "Monday", "Tuesday", "Wednesday", "Thursday",
    "Friday", "Saturday", "Sunday",
)
_TOKENS = ("y", "M", "d", "E", "H", "h", "k", "K", "m", "s", "a")


def _zero_pad(value, width):
    s = str(value)
    if len(s) >= width:
        return s
    return ("0" * (width - len(s))) + s


def _format_token(tm, ch, count):
    year = tm[0]
    month = tm[1]
    day = tm[2]
    hour = tm[3]
    minute = tm[4]
    second = tm[5]
    weekday = tm[6] % 7

    if ch == "y":
        if count == 2:
            return _zero_pad(year % 100, 2)
        if count >= 4:
            return _zero_pad(year, count)
        return str(year)

    if ch == "M":
        idx = (month - 1) % 12
        if count >= 4:
            return _MONTHS_FULL[idx]
        if count == 3:
            return _MONTHS_SHORT[idx]
        if count == 2:
            return _zero_pad(month, 2)
        return str(month)

    if ch == "d":
        return _zero_pad(day, 2) if count >= 2 else str(day)

    if ch == "E":
        return _DAYS_FULL[weekday] if count >= 4 else _DAYS_SHORT[weekday]

    if ch == "H":
        return _zero_pad(hour, 2) if count >= 2 else str(hour)

    if ch == "h":
        hr12 = hour % 12
        if hr12 == 0:
            hr12 = 12
        return _zero_pad(hr12, 2) if count >= 2 else str(hr12)

    if ch == "k":
        hr24 = 24 if hour == 0 else hour
        return _zero_pad(hr24, 2) if count >= 2 else str(hr24)

    if ch == "K":
        hr011 = hour % 12
        return _zero_pad(hr011, 2) if count >= 2 else str(hr011)

    if ch == "m":
        return _zero_pad(minute, 2) if count >= 2 else str(minute)

    if ch == "s":
        return _zero_pad(second, 2) if count >= 2 else str(second)

    if ch == "a":
        return "AM" if hour < 12 else "PM"

    return ch * count


def format_datetime(tm, pattern, blink_colon=True):
    """Format an 8-tuple `tm` using a Java DateTimeFormatter-style pattern."""
    out = []
    n = len(pattern)
    i = 0
    while i < n:
        ch = pattern[i]
        if ch == "'":
            if i + 1 < n and pattern[i + 1] == "'":
                out.append("'")
                i += 2
            else:
                i += 1
                while i < n:
                    if pattern[i] == "'":
                        if i + 1 < n and pattern[i + 1] == "'":
                            out.append("'")
                            i += 2
                        else:
                            i += 1
                            break
                    else:
                        out.append(pattern[i])
                        i += 1
        elif ch in _TOKENS:
            j = i + 1
            while j < n and pattern[j] == ch:
                j += 1
            out.append(_format_token(tm, ch, j - i))
            i = j
        else:
            if ch == ":" and not blink_colon:
                out.append(" ")
            else:
                out.append(ch)
            i += 1
    return "".join(out)


def parse_iso_local(iso_str):
    """Parse an Open-Meteo local ISO timestamp (e.g. '2026-12-16T07:12') to an 8-tuple."""
    date_part, time_part = iso_str.split("T", 1)
    y_str, m_str, d_str = date_part.split("-", 2)
    t_parts = time_part.split(":")
    hour = int(t_parts[0])
    minute = int(t_parts[1])
    second = int(t_parts[2][:2]) if len(t_parts) > 2 else 0
    return (int(y_str), int(m_str), int(d_str), hour, minute, second, 0, 0)

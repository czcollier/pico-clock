"""Open-Meteo HTTP/JSON client and 16x2 LCD formatting helpers.

Kept free of `machine` / `network` imports at module top level so pure
formatting and HTTP parsing functions can be unit-tested on CPython.
"""

import gc
import json
import socket
import ssl

import dtformat

# CGRAM character slots matching lcd1602.DEFAULT_ICONS
CH_DEGREE = "\x00"
CH_SUN = "\x01"
CH_PARTLY = "\x02"
CH_CLOUD = "\x03"
CH_RAIN = "\x04"
CH_SNOW = "\x05"
CH_BOLT = "\x06"
CH_WIFI = "\x07"

DEFAULT_PERIODS = ((5, 10), (10, 15), (15, 20))

_THUNDER_CODES = (95, 96, 99)
_SNOW_CODES = (56, 57, 66, 67, 71, 73, 75, 77, 85, 86)
_RAIN_CODES = (51, 53, 55, 61, 63, 65, 80, 81, 82)

_WMO_CODES = {
    0: ("Clear", CH_SUN),
    1: ("Mstly Clr", CH_SUN),
    2: ("Prtly Cld", CH_PARTLY),
    3: ("Overcast", CH_CLOUD),
    45: ("Fog", CH_CLOUD),
    48: ("Rime Fog", CH_CLOUD),
    51: ("Lt Driz", CH_RAIN),
    53: ("Drizzle", CH_RAIN),
    55: ("Hvy Driz", CH_RAIN),
    56: ("Frz Driz", CH_SNOW),
    57: ("Frz Driz", CH_SNOW),
    61: ("Lt Rain", CH_RAIN),
    63: ("Rain", CH_RAIN),
    65: ("Hvy Rain", CH_RAIN),
    66: ("Frz Rain", CH_SNOW),
    67: ("Frz Rain", CH_SNOW),
    71: ("Lt Snow", CH_SNOW),
    73: ("Snow", CH_SNOW),
    75: ("Hvy Snow", CH_SNOW),
    77: ("Snow Grn", CH_SNOW),
    80: ("Showers", CH_RAIN),
    81: ("Showers", CH_RAIN),
    82: ("Hvy Shwr", CH_RAIN),
    85: ("Snw Shwr", CH_SNOW),
    86: ("Snw Shwr", CH_SNOW),
    95: ("T-Storm", CH_BOLT),
    96: ("T-Strm Hl", CH_BOLT),
    99: ("T-Strm Hl", CH_BOLT),
}


def _center16(text):
    if len(text) >= 16:
        return text[:16]
    pad = 16 - len(text)
    left = pad // 2
    right = pad - left
    return (" " * left) + text + (" " * right)


def decode_wmo(code):
    """Map an Open-Meteo WMO weather code to `(short_label, icon_char)`."""
    try:
        key = int(code)
    except (TypeError, ValueError):
        return ("Unknown", CH_CLOUD)
    return _WMO_CODES.get(key, ("Unknown", CH_CLOUD))


def summarize_period_codes(codes):
    """Pick the representative icon for a commute/daytime hour window.

    Precipitation overrides dry hours so an afternoon shower or storm is never
    hidden by clear hours in the same window. Dry windows pick the most common
    sky icon, breaking ties toward cloudier conditions.
    """
    if not codes:
        return CH_CLOUD

    for code in codes:
        if code in _THUNDER_CODES:
            return CH_BOLT
    for code in codes:
        if code in _SNOW_CODES:
            return CH_SNOW
    for code in codes:
        if code in _RAIN_CODES:
            return CH_RAIN

    counts = {CH_CLOUD: 0, CH_PARTLY: 0, CH_SUN: 0}
    for code in codes:
        _, icon = decode_wmo(code)
        if icon in counts:
            counts[icon] += 1
        else:
            counts[CH_CLOUD] += 1

    best_icon = CH_CLOUD
    best_count = -1
    for icon in (CH_CLOUD, CH_PARTLY, CH_SUN):
        if counts[icon] > best_count:
            best_count = counts[icon]
            best_icon = icon
    return best_icon


def decode_chunked(data):
    """Decode an HTTP/1.1 `Transfer-Encoding: chunked` payload."""
    out = bytearray()
    pos = 0
    length = len(data)
    while pos < length:
        line_end = data.find(b"\r\n", pos)
        if line_end == -1:
            raise ValueError("Incomplete chunk header")
        size_line = data[pos:line_end].split(b";", 1)[0].strip()
        if not size_line:
            raise ValueError("Empty chunk size")
        chunk_size = int(size_line, 16)
        pos = line_end + 2
        if chunk_size == 0:
            break
        if pos + chunk_size > length:
            raise ValueError("Truncated chunk payload")
        out.extend(data[pos : pos + chunk_size])
        pos += chunk_size
        if data[pos : pos + 2] != b"\r\n":
            raise ValueError("Missing CRLF after chunk")
        pos += 2
    return bytes(out)


def parse_http_response(raw_bytes):
    """Parse raw HTTP/1.1 response bytes into a JSON object."""
    sep_idx = raw_bytes.find(b"\r\n\r\n")
    if sep_idx == -1:
        raise ValueError("Malformed HTTP response")

    header_block = raw_bytes[:sep_idx].decode("iso-8859-1")
    body = raw_bytes[sep_idx + 4 :]

    lines = header_block.split("\r\n")
    status_parts = lines[0].split(" ", 2)
    if len(status_parts) < 2:
        raise ValueError("Malformed HTTP status line")
    status_code = int(status_parts[1])
    if status_code != 200:
        raise RuntimeError("HTTP error {}".format(status_code))

    is_chunked = False
    for line in lines[1:]:
        if ":" in line:
            name, val = line.split(":", 1)
            if name.strip().lower() == "transfer-encoding" and "chunked" in val.lower():
                is_chunked = True

    if is_chunked:
        body = decode_chunked(body)

    return json.loads(body.decode("utf-8"))


def http_get_json(host, path, port=443, use_tls=True, timeout_s=10):
    """Perform an HTTPS/HTTP GET request and return parsed JSON."""
    gc.collect()
    addr = socket.getaddrinfo(host, port)[0][-1]
    sock = socket.socket()
    sock.settimeout(timeout_s)
    try:
        sock.connect(addr)
        if use_tls:
            sock = ssl.wrap_socket(sock, server_hostname=host)
        request = (
            "GET {path} HTTP/1.1\r\n"
            "Host: {host}\r\n"
            "User-Agent: pico2w-clock/1.0\r\n"
            "Accept: application/json\r\n"
            "Connection: close\r\n\r\n"
        ).format(path=path, host=host).encode("ascii")
        sock.write(request)

        chunks = []
        while True:
            chunk = sock.read(1024)
            if not chunk:
                break
            chunks.append(chunk)
        return parse_http_response(b"".join(chunks))
    finally:
        sock.close()


def parse_open_meteo(payload, periods=DEFAULT_PERIODS):
    """Normalize an Open-Meteo `/v1/forecast` JSON response."""
    daily = payload["daily"]
    hi = round(daily["temperature_2m_max"][0])
    lo = round(daily["temperature_2m_min"][0])

    sunrise_list = daily.get("sunrise") or []
    sunset_list = daily.get("sunset") or []
    sunrise_tm = (
        dtformat.parse_iso_local(sunrise_list[0])
        if sunrise_list and sunrise_list[0]
        else None
    )
    sunset_tm = (
        dtformat.parse_iso_local(sunset_list[0])
        if sunset_list and sunset_list[0]
        else None
    )

    hourly = payload.get("hourly") or {}
    times = hourly.get("time") or []
    codes = hourly.get("weather_code") or []

    buckets = [[] for _ in periods]
    for ts, code in zip(times, codes):
        hr = int(ts[11:13])
        for idx, (start_h, end_h) in enumerate(periods):
            if start_h <= hr < end_h:
                buckets[idx].append(int(code))

    period_icons = [summarize_period_codes(bucket) for bucket in buckets]

    return {
        "hi": hi,
        "lo": lo,
        "period_icons": period_icons,
        "sunrise_tm": sunrise_tm,
        "sunset_tm": sunset_tm,
        "utc_offset_s": int(payload.get("utc_offset_seconds", 0)),
    }


def fetch_weather(lat, lon, temp_unit="F", periods=DEFAULT_PERIODS):
    """Fetch daily hi/lo, sunrise/sunset, and hourly codes from Open-Meteo."""
    is_celsius = str(temp_unit).upper() == "C"
    t_unit = "celsius" if is_celsius else "fahrenheit"
    path = (
        "/v1/forecast?latitude={lat}&longitude={lon}"
        "&hourly=weather_code"
        "&daily=temperature_2m_max,temperature_2m_min,sunrise,sunset"
        "&temperature_unit={t_unit}"
        "&timezone=auto&forecast_days=1"
    ).format(lat=lat, lon=lon, t_unit=t_unit)

    payload = http_get_json("api.open-meteo.com", path, port=443, use_tls=True)
    return parse_open_meteo(payload, periods=periods)


def format_time_line(tm, time_format=None, use_24h=False, blink_colon=True):
    """Format a `time.gmtime()` tuple into a centered 16-char LCD row."""
    if time_format is None:
        time_format = "HH:mm" if use_24h else "h:mm a"
    text = dtformat.format_datetime(tm, time_format, blink_colon=blink_colon)
    return _center16(text)


def format_date_line(tm, date_format="EEE, MMM d"):
    """Format a `time.gmtime()` tuple into a centered 16-char date row."""
    return _center16(dtformat.format_datetime(tm, date_format))


def format_day_summary_line(weather_data):
    """Format `H/L  icon1 icon2 icon3` centered on a 16-char LCD row."""
    if weather_data is None:
        return _center16("Loading weather")
    icons = " ".join(weather_data["period_icons"])
    text = "{hi}/{lo}  {icons}".format(
        hi=weather_data["hi"],
        lo=weather_data["lo"],
        icons=icons,
    )
    return _center16(text)


def format_sun_line(weather_data, use_24h=False):
    """Format sunrise/sunset times centered on a 16-char LCD row, or None."""
    if weather_data is None:
        return None
    sr_tm = weather_data.get("sunrise_tm")
    ss_tm = weather_data.get("sunset_tm")
    if sr_tm is None or ss_tm is None:
        return None

    if use_24h:
        sr = dtformat.format_datetime(sr_tm, "HH:mm")
        ss = dtformat.format_datetime(ss_tm, "HH:mm")
    else:
        sr = dtformat.format_datetime(sr_tm, "h:mm") + ("a" if sr_tm[3] < 12 else "p")
        ss = dtformat.format_datetime(ss_tm, "h:mm") + ("a" if ss_tm[3] < 12 else "p")

    line = "^{sr}  v{ss}".format(sr=sr, ss=ss)
    if len(line) > 16:
        line = "^{sr} v{ss}".format(sr=sr, ss=ss)
    return _center16(line)


def format_weather_lines(
    weather_data,
    tm=None,
    date_format="EEE, MMM d",
    use_24h=False,
):
    """Build the rotating 16-char views for LCD Row 1."""
    if weather_data is None:
        views = [_center16("Weather pending")]
        if tm is not None:
            views.append(format_date_line(tm, date_format))
        return views

    views = [format_day_summary_line(weather_data)]
    if tm is not None:
        views.append(format_date_line(tm, date_format))
    sun_line = format_sun_line(weather_data, use_24h=use_24h)
    if sun_line is not None:
        views.append(sun_line)
    return views

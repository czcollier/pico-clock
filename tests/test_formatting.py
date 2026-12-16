"""Host unit tests for dtformat, weather aggregation, and 16-char LCD formatting."""

import json
import unittest

import dtformat
import weather


class TestDateTimeFormat(unittest.TestCase):
    def test_all_tokens_and_literals(self):
        # 2026-12-16 00:05:09 (Wed, weekday=2)
        tm_mid = (2026, 12, 16, 0, 5, 9, 2, 350)
        self.assertEqual(dtformat.format_datetime(tm_mid, "yyyy-yy"), "2026-26")
        self.assertEqual(
            dtformat.format_datetime(tm_mid, "MMMM MMM MM M"),
            "December Dec 12 12",
        )
        # Single-digit month/day and EEEE/EEE/E
        tm_jan = (2026, 1, 5, 13, 4, 2, 0, 5)
        self.assertEqual(
            dtformat.format_datetime(tm_jan, "M MM d dd E EEE EEEE"),
            "1 01 5 05 Mon Mon Monday",
        )
        # Hour variants at midnight (00) and 1 PM (13)
        self.assertEqual(
            dtformat.format_datetime(tm_mid, "HH H hh h kk k KK K a"),
            "00 0 12 12 24 24 00 0 AM",
        )
        self.assertEqual(
            dtformat.format_datetime(tm_jan, "HH H hh h kk k KK K mm m ss s a"),
            "13 13 01 1 13 13 01 1 04 4 02 2 PM",
        )
        # Quoted literals, escaped quotes, and blink_colon
        self.assertEqual(
            dtformat.format_datetime(tm_jan, "h:mm':'ss 'o''clock' ''", blink_colon=False),
            "1 04:02 o'clock '",
        )

    def test_parse_iso_local(self):
        tm = dtformat.parse_iso_local("2026-12-16T07:12")
        self.assertEqual(tm, (2026, 12, 16, 7, 12, 0, 0, 0))
        self.assertEqual(dtformat.format_datetime(tm, "h:mm a"), "7:12 AM")


class TestPeriodAggregation(unittest.TestCase):
    def test_precipitation_overrides_dry_hours(self):
        # 4 clear hours + 1 rain hour -> Rain
        self.assertEqual(
            weather.summarize_period_codes([0, 0, 1, 0, 61]),
            weather.CH_RAIN,
        )
        # Rain + thunderstorm -> Bolt
        self.assertEqual(
            weather.summarize_period_codes([61, 63, 95, 0]),
            weather.CH_BOLT,
        )
        # Rain + snow -> Snow
        self.assertEqual(
            weather.summarize_period_codes([61, 73, 0]),
            weather.CH_SNOW,
        )

    def test_dry_majority_and_tiebreak(self):
        # 3 clear + 2 overcast -> Sun
        self.assertEqual(
            weather.summarize_period_codes([0, 1, 0, 3, 3]),
            weather.CH_SUN,
        )
        # Tie between sun and cloud -> cloudier wins
        self.assertEqual(
            weather.summarize_period_codes([0, 3]),
            weather.CH_CLOUD,
        )
        # Tie between sun and partly cloudy -> partly cloudy wins
        self.assertEqual(
            weather.summarize_period_codes([0, 2]),
            weather.CH_PARTLY,
        )
        # Empty -> Cloud
        self.assertEqual(weather.summarize_period_codes([]), weather.CH_CLOUD)


class TestLcdRowFormatting(unittest.TestCase):
    def test_centered_time_line(self):
        tm_pm = (2026, 12, 16, 18, 32, 0, 2, 350)
        on = weather.format_time_line(tm_pm, time_format="h:mm a", blink_colon=True)
        off = weather.format_time_line(tm_pm, time_format="h:mm a", blink_colon=False)
        self.assertEqual(len(on), 16)
        self.assertEqual(len(off), 16)
        self.assertEqual(on, "    6:32 PM     ")
        self.assertEqual(off, "    6 32 PM     ")

        # Fallback to 24h when time_format=None
        row24 = weather.format_time_line(tm_pm, use_24h=True, blink_colon=True)
        self.assertEqual(len(row24), 16)
        self.assertEqual(row24, "     18:32      ")

    def test_centered_date_and_weather_lines(self):
        tm_wed = (2026, 12, 16, 11, 1, 0, 2, 350)
        date_row = weather.format_date_line(tm_wed, "EEE, MMM d")
        self.assertEqual(len(date_row), 16)
        self.assertEqual(date_row, "  Wed, Dec 16   ")

        # None weather
        pending = weather.format_weather_lines(None, tm=tm_wed)
        self.assertEqual(len(pending), 2)
        self.assertEqual(pending[0], "Weather pending ")
        self.assertEqual(pending[1], "  Wed, Dec 16   ")

        # Populated weather (typical, negative, triple-digit)
        for hi, lo in ((78, 61), (-5, -18), (105, 84)):
            data = {
                "hi": hi,
                "lo": lo,
                "period_icons": [weather.CH_SUN, weather.CH_PARTLY, weather.CH_RAIN],
                "sunrise_tm": (2026, 12, 16, 7, 12, 0, 0, 0),
                "sunset_tm": (2026, 12, 16, 16, 31, 0, 0, 0),
                "utc_offset_s": -18000,
            }
            views_12 = weather.format_weather_lines(
                data, tm=tm_wed, date_format="EEE, MMM d", use_24h=False
            )
            views_24 = weather.format_weather_lines(
                data, tm=tm_wed, date_format="EEE, MMM d", use_24h=True
            )
            self.assertEqual(len(views_12), 3)
            self.assertEqual(len(views_24), 3)
            for v in views_12 + views_24:
                self.assertEqual(len(v), 16)
            self.assertIn("{}/{}".format(hi, lo), views_12[0])
            self.assertEqual(views_12[2], " ^7:12a  v4:31p ")
            self.assertEqual(views_24[2], " ^07:12  v16:31 ")


class TestWmoAndHttpParsing(unittest.TestCase):
    def test_decode_wmo(self):
        self.assertEqual(weather.decode_wmo(0), ("Clear", weather.CH_SUN))
        self.assertEqual(weather.decode_wmo(2), ("Prtly Cld", weather.CH_PARTLY))
        self.assertEqual(weather.decode_wmo(63), ("Rain", weather.CH_RAIN))
        self.assertEqual(weather.decode_wmo(75), ("Hvy Snow", weather.CH_SNOW))
        self.assertEqual(weather.decode_wmo(95), ("T-Storm", weather.CH_BOLT))
        self.assertEqual(weather.decode_wmo(999), ("Unknown", weather.CH_CLOUD))

    def test_parse_http_content_length_and_chunked(self):
        body = json.dumps({"ok": True, "val": 42}).encode("utf-8")
        raw = (
            b"HTTP/1.1 200 OK\r\n"
            b"Content-Type: application/json\r\n"
            + "Content-Length: {}\r\n\r\n".format(len(body)).encode("ascii")
            + body
        )
        self.assertEqual(weather.parse_http_response(raw), {"ok": True, "val": 42})

        part1 = b'{"utc_offset_seconds":'
        part2 = b'-18000}'
        chunked = (
            "{:x}\r\n".format(len(part1)).encode("ascii")
            + part1
            + b"\r\n"
            + "{:x}\r\n".format(len(part2)).encode("ascii")
            + part2
            + b"\r\n0\r\n\r\n"
        )
        raw_chunked = (
            b"HTTP/1.1 200 OK\r\n"
            b"Transfer-Encoding: chunked\r\n\r\n"
            + chunked
        )
        self.assertEqual(
            weather.parse_http_response(raw_chunked),
            {"utc_offset_seconds": -18000},
        )

    def test_parse_open_meteo_24h(self):
        times = ["2026-12-16T{:02d}:00".format(h) for h in range(24)]
        # Morning (5-9): clear/partly -> SUN
        # Mid-afternoon (10-14): mostly partly cloudy -> PARTLY
        # Late-afternoon (15-19): mostly clear + 1 rain hour (17) -> RAIN
        codes = [0] * 24
        codes[6] = 2
        for h in range(10, 14):
            codes[h] = 2
        codes[17] = 61

        payload = {
            "utc_offset_seconds": -18000,
            "hourly": {
                "time": times,
                "weather_code": codes,
            },
            "daily": {
                "temperature_2m_max": [54.6],
                "temperature_2m_min": [37.2],
                "sunrise": ["2026-12-16T07:12"],
                "sunset": ["2026-12-16T16:31"],
            },
        }
        parsed = weather.parse_open_meteo(payload)
        self.assertEqual(parsed["hi"], 55)
        self.assertEqual(parsed["lo"], 37)
        self.assertEqual(
            parsed["period_icons"],
            [weather.CH_SUN, weather.CH_PARTLY, weather.CH_RAIN],
        )
        self.assertEqual(parsed["sunrise_tm"], (2026, 12, 16, 7, 12, 0, 0, 0))
        self.assertEqual(parsed["sunset_tm"], (2026, 12, 16, 16, 31, 0, 0, 0))
        self.assertEqual(parsed["utc_offset_s"], -18000)


if __name__ == "__main__":
    unittest.main()

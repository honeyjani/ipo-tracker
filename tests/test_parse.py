from datetime import date
from ipotracker.parse import strip_html, to_float, normalise_name, parse_gmp_field, parse_day_month


def test_strip_html():
    assert strip_html('<a href="x">Lalbaba Engineering Ltd.</a> <span>O</span>') == "Lalbaba Engineering Ltd. O"


def test_to_float_values():
    assert to_float("0.16x") == 0.16
    assert to_float("2,59,831") == 259831.0
    assert to_float("&#8377;3000.00 Cr") == 3000.0
    assert to_float(23.19) == 23.19


def test_to_float_blanks():
    for v in ["", "--", "-", None, "&#8377;<b>--</b>"]:
        assert to_float(v) is None


def test_normalise_name():
    assert normalise_name("Mehta Hitech Industries Ltd.") == "mehta hitech industries"
    assert normalise_name("Lalbaba Engineering Limited") == "lalbaba engineering"


def test_parse_gmp_field():
    s = '&#8377;72 (17.06%)<br><small><b>29 ↓ / 72 ↑</b></small>'
    assert parse_gmp_field(s) == (72.0, 17.06)
    assert parse_gmp_field('&#8377;<b>--</b> (-%)<br>') == (None, None)


def test_parse_day_month_same_year():
    assert parse_day_month('10-Dec<br><small><b>GMP: 72</b></small>', date(2026, 12, 10)) == date(2026, 12, 10)
    assert parse_day_month("", date(2026, 12, 10)) is None


def test_parse_day_month_crosses_year():
    assert parse_day_month("2-Jan", date(2026, 12, 30)) == date(2027, 1, 2)
    assert parse_day_month("29-Dec", date(2027, 1, 3)) == date(2026, 12, 29)

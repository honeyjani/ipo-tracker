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


import json
from pathlib import Path
from ipotracker.parse import parse_live_rows, merge_subscription, join_listed

F = Path(__file__).parent / "fixtures"


def load(n):
    return json.loads((F / n).read_text())["reportTableData"]


def test_parse_live_rows_fixture():
    ipos = parse_live_rows(load("gmp_live_2026-12-10.json"), date(2026, 12, 10))
    lal = next(i for i in ipos if i.name == "Lalbaba Engineering")
    assert (lal.category, lal.status, lal.price, lal.lot) == ("IPO", "O", 422.0, 35)
    assert lal.close_date == date(2026, 12, 14) and lal.gmp == 72.0


def test_merge_subscription_fixture():
    ipos = merge_subscription(parse_live_rows(load("gmp_live_2026-12-10.json"), date(2026, 12, 10)), load("r21_2026.json"))
    lal = next(i for i in ipos if i.name == "Lalbaba Engineering")
    assert lal.qib == 0 and lal.total is not None


def test_join_listed_reproduces_backtest_count():
    assert len(join_listed(load("r21_2026.json"), load("r236_2026.json"))) == 114


def test_merge_matches_shortened_name():
    from ipotracker.models import Ipo
    ipo = Ipo("Mehta Hitech", "IPO", "CT", None, date(2026, 12, 10), 240.0, 60, None, None)
    sub = [{"Company": '<a href="x">Mehta Hitech Industries Ltd.</a> <span>CT</span>', "~Issue_Close_Date": "2026-12-10", "QIB (x)": 1.69,
            "NII (x)": 3, "Retail (x)": 15.83, "Total (x)": 24.2},
           {"Company": '<a href="y">Mehtab Foods Ltd.</a>', "~Issue_Close_Date": "2026-12-10", "QIB (x)": 50, "NII (x)": 1, "Retail (x)": 1, "Total (x)": 50}]
    assert merge_subscription([ipo], sub)[0].qib == 1.69


def test_merge_ambiguous_prefix_matches_nothing():
    from ipotracker.models import Ipo
    ipo = Ipo("Mehta", "IPO", "O", None, date(2026, 12, 10), 1.0, 1, None, None)
    sub = [{"Company": "<a>Mehta Hitech Ltd.</a>", "~Issue_Close_Date": "2026-12-10", "QIB (x)": 1, "NII (x)": 1, "Retail (x)": 1, "Total (x)": 1},
           {"Company": "<a>Mehta Foods Ltd.</a>", "~Issue_Close_Date": "2026-12-10", "QIB (x)": 9, "NII (x)": 9, "Retail (x)": 9, "Total (x)": 9}]
    assert merge_subscription([ipo], sub)[0].qib is None


def test_merge_ignores_rows_with_other_close_date():
    from ipotracker.models import Ipo
    ipo = Ipo("Mehta Hitech", "IPO", "CT", None, date(2026, 12, 10), 240.0, 60, None, None)
    old = [{"Company": "<a>Mehta Hitech Industries Ltd.</a>", "~Issue_Close_Date": "2026-03-05",
            "QIB (x)": 80, "NII (x)": 1, "Retail (x)": 1, "Total (x)": 50}]
    assert merge_subscription([ipo], old)[0].qib is None


def test_merge_without_close_date_needs_exact_name():
    from ipotracker.models import Ipo
    ipo = Ipo("Mehta Hitech", "IPO", "O", None, None, 240.0, 60, None, None)
    rows = [{"Company": "<a>Mehta Hitech Industries Ltd.</a>", "~Issue_Close_Date": "2026-12-10",
             "QIB (x)": 80, "NII (x)": 1, "Retail (x)": 1, "Total (x)": 50}]
    assert merge_subscription([ipo], rows)[0].qib is None

from datetime import date, datetime

from ipotracker.models import ListedIpo, Stats, Verdict
from ipotracker.report import render, rupees
from tests.test_verdict import mk

NOW = datetime(2026, 12, 10, 15, 5)


def _items():
    return [
        (mk(name="Alpha", price=422.0, lot=35, retail=28.4, gmp=72.0, gmp_pct=17.06),
         Verdict("green", False, "Big institutions bid 64x their share.", as_of="15:05")),
        (mk(name="Beta", close_date=date(2026, 12, 14)), Verdict("wait", False, "Wait, decide on the last day (14 Dec)")),
        (mk(name="Gamma", category="SME"), Verdict("none", False, "SME: higher risk, not analysed")),
        (mk(name="Delta", status="LP"), Verdict("green", True, "x")),
    ]


def test_render_sections_and_disclaimer():
    hist = [ListedIpo(1, "Old Co", date(2026, 12, 4), 30.0, 15.0, 12.0, 25.0)]
    stats = {"green": Stats(55, 50, 30.86, -8.95)}
    html = render(_items(), hist, stats, NOW, [])
    for text in ["Last day today", "Open", "provisional, as of 15:05", "₹14,770", "about 1 in 28",
                 "This is not financial advice.", "SME IPOs (not analysed)", "Gamma", "Beta",
                 "50 of 55 listed in profit", "Old Co", "How to read this", "data as of 10 Dec, 15:05",
                 "GMP ₹72 (+17.1%)"]:
        assert text in html, text
    assert "Delta" not in html


def test_render_handles_missing_numbers():
    item = (mk(name="Nil", price=None, lot=None, gmp=None, gmp_pct=None, retail=None),
            Verdict("green", False, "r", as_of="15:05"))
    html = render([item], [], {}, NOW, [])
    assert "Nil" in html and "—" in html


def test_render_live_unavailable():
    html = render(None, [], {}, datetime(2026, 12, 10, 15), ["Live IPO list: timeout"])
    assert "Live IPO data unavailable" in html and "Live IPO list: timeout" in html and "🟢 Apply" not in html


def test_render_escapes_names():
    item = (mk(name="<b>A&B</b>"), Verdict("green", False, "r", as_of="15:05"))
    assert "&lt;b&gt;A&amp;B&lt;/b&gt;" in render([item], [], {}, NOW, [])


def test_rupees_indian_grouping():
    assert rupees(14770.0) == "₹14,770"
    assert rupees(1234567.0) == "₹12,34,567"
    assert rupees(None) == "—"

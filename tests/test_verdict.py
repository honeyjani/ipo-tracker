from collections import Counter
from datetime import date, datetime

from ipotracker.models import Ipo, Stats
from ipotracker.parse import join_listed
from ipotracker.verdict import rule, verdict_for, allotment_text, lot_cost
from tests.test_parse import load


def mk(**kw):
    base = dict(name="X", category="IPO", status="O", open_date=date(2026, 12, 8), close_date=date(2026, 12, 10),
                price=100.0, lot=150, gmp=None, gmp_pct=None, qib=30.0, nii=5.0, retail=12.0, total=15.0)
    base.update(kw)
    return Ipo(**base)


def test_rule_boundaries():
    assert rule(20, 10) == "green"
    assert rule(19.9, 50) == "yellow"
    assert rule(1.99, 50) == "red" and rule(50, 1.99) == "red"
    assert rule(2, 2) == "yellow"


def test_rule_reproduces_backtest():
    c = Counter(rule(x.qib, x.total) for x in join_listed(load("r21_2026.json"), load("r236_2026.json")))
    assert c == {"green": 55, "yellow": 29, "red": 30}


def test_sme_gets_no_verdict():
    assert verdict_for(mk(category="SME"), datetime(2026, 12, 10, 15)).label == "none"


def test_before_last_day_waits():
    v = verdict_for(mk(close_date=date(2026, 12, 14)), datetime(2026, 12, 10, 15))
    assert v.label == "wait" and "14 Dec" in v.reason


def test_upcoming_waits():
    assert verdict_for(mk(status="U", close_date=None), datetime(2026, 12, 10, 15)).label == "wait"


def test_last_day_afternoon_is_provisional():
    v = verdict_for(mk(), datetime(2026, 12, 10, 15, 5))
    assert (v.label, v.final, v.as_of) == ("green", False, "15:05")


def test_last_day_morning_green_is_leaning():
    assert verdict_for(mk(), datetime(2026, 12, 10, 11, 0)).label == "leaning_green"


def test_after_close_time_on_last_day_is_final():
    v = verdict_for(mk(status="CT", qib=1.0), datetime(2026, 12, 10, 18, 0))
    assert (v.label, v.final) == ("red", True)


def test_closed_is_final():
    v = verdict_for(mk(status="C", close_date=date(2026, 12, 9)), datetime(2026, 12, 10, 9))
    assert (v.label, v.final) == ("green", True)


def test_missing_subscription_is_wait_not_red():
    v = verdict_for(mk(qib=None, total=None), datetime(2026, 12, 10, 15))
    assert v.label == "wait" and "not found" in v.reason


def test_reason_quotes_numbers_and_stats():
    v = verdict_for(mk(qib=64.0, total=120.0), datetime(2026, 12, 10, 15), {"green": Stats(55, 50, 30.9, -9.0)})
    assert "64x" in v.reason and "50 of 55" in v.reason


def test_allotment_text():
    assert allotment_text(28.4) == "about 1 in 28"
    assert allotment_text(0.8) == "very likely"
    assert allotment_text(None) == "unknown"


def test_lot_cost():
    assert lot_cost(422.0, 35) == 14770.0 and lot_cost(None, 35) is None


def test_reason_does_not_round_across_threshold():
    v = verdict_for(mk(qib=1.98, total=3.5), datetime(2026, 12, 10, 15))
    assert v.label == "red" and "1.98x" in v.reason


def test_reason_never_displays_above_threshold():
    v = verdict_for(mk(qib=19.96, total=50), datetime(2026, 12, 10, 15))
    assert v.label == "yellow" and "19.9x" in v.reason and "20x" not in v.reason


def test_number_display_survives_float_error():
    v = verdict_for(mk(qib=0.29, total=1.15), datetime(2026, 12, 10, 15))
    assert "0.29x" in v.reason and "1.15x" in v.reason


def test_morning_provisional_red_says_check_after_3pm():
    v = verdict_for(mk(qib=1.0, total=1.5), datetime(2026, 12, 10, 10, 30))
    assert v.label == "red" and not v.final and "after 3 pm" in v.reason


def test_late_afternoon_provisional_has_no_recheck_advice():
    v = verdict_for(mk(qib=1.0, total=1.5), datetime(2026, 12, 10, 15, 30))
    assert "after 3 pm" not in v.reason


def test_yellow_with_moderate_qib_says_moderate():
    v = verdict_for(mk(qib=14.6, total=47.5), datetime(2026, 12, 10, 15, 30))
    assert v.label == "yellow" and "moderate support" in v.reason and "aren't strongly" not in v.reason


def test_why_has_explanation_without_numbers():
    v = verdict_for(mk(qib=64.0, total=120.0), datetime(2026, 12, 10, 15), {"green": Stats(55, 50, 30.9, -9.0)})
    assert v.why.startswith("Strong backing") and "64x" not in v.why and "50 of 55" in v.why

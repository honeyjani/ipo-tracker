from datetime import date, datetime

from ipotracker.alerts import load_state, plan_alerts, save_state
from ipotracker.models import Verdict
from tests.test_verdict import mk

TODAY = date(2026, 12, 10)


def closing(name="Mehta Hitech", label="green", **kw):
    ipo = mk(name=name, close_date=TODAY, price=240.0, lot=60, retail=23.0, gmp=19.0, gmp_pct=7.9, **kw)
    return ipo, Verdict(label, False, "Big institutions bid 24x their share.", as_of="15:10")


def opening(name="Atomberg"):
    return mk(name=name, status="O", open_date=TODAY, close_date=date(2026, 12, 15)), Verdict("wait", False, "Wait")


def test_morning_brief_lists_closing_and_opening_today():
    msgs, state = plan_alerts([closing(label="red"), opening()], datetime(2026, 12, 10, 9, 35), {}, [])
    assert len(msgs) == 1
    assert "Mehta Hitech" in msgs[0] and "Atomberg" in msgs[0] and "3 pm" in msgs[0]
    assert state["morning"] == "2026-12-10"


def test_morning_brief_sent_when_run_starts_early():
    # GitHub fired the 9:30 run at 8:59 IST on 11 Dec 2026; the brief must still go out.
    msgs, _ = plan_alerts([closing(label="red"), opening()], datetime(2026, 12, 10, 8, 59), {}, [])
    assert any("IPO plan for today" in m for m in msgs)


def test_morning_brief_once_per_day():
    _, state = plan_alerts([closing()], datetime(2026, 12, 10, 9, 35), {}, [])
    msgs, _ = plan_alerts([closing()], datetime(2026, 12, 10, 12, 35), state, [])
    assert msgs == []


def test_no_morning_brief_when_nothing_happens():
    msgs, state = plan_alerts([], datetime(2026, 12, 10, 9, 35), {}, [])
    assert msgs == [] and state["morning"] == "2026-12-10"


def test_no_morning_brief_in_afternoon():
    msgs, _ = plan_alerts([closing(label="red"), opening()], datetime(2026, 12, 10, 14, 50), {}, [])
    assert not any("IPO plan for today" in m for m in msgs)


def test_no_verdict_alert_before_afternoon():
    msgs, _ = plan_alerts([closing()], datetime(2026, 12, 10, 12, 35), {"morning": "2026-12-10"}, [])
    assert msgs == []


def test_verdict_alert_green_has_apply_steps():
    msgs, state = plan_alerts([closing()], datetime(2026, 12, 10, 15, 10), {"morning": "2026-12-10"}, [])
    assert len(msgs) == 1
    m = msgs[0]
    for text in ["APPLY", "Mehta Hitech", "Apply by 4 pm", "1 lot", "cut-off price", "UPI", "₹14,400",
                 "about 1 in 23", "Not financial advice."]:
        assert text in m, text
    assert state["sent"]["2026-12-10"]["Mehta Hitech"] == "green"


def test_verdict_alert_only_on_change():
    _, state = plan_alerts([closing(label="yellow")], datetime(2026, 12, 10, 14, 50), {"morning": "2026-12-10"}, [])
    again, state = plan_alerts([closing(label="yellow")], datetime(2026, 12, 10, 15, 10), state, [])
    assert again == []
    changed, _ = plan_alerts([closing(label="green")], datetime(2026, 12, 10, 15, 30), state, [])
    assert len(changed) == 1 and "Update: now" in changed[0].split("\n")[0] and "APPLY" in changed[0]


def test_no_verdict_alert_after_close():
    msgs, _ = plan_alerts([closing()], datetime(2026, 12, 10, 17, 5), {"morning": "2026-12-10"}, [])
    assert msgs == []


def test_sme_and_not_last_day_never_alerted():
    items = [opening(), closing(name="Small", label="none", category="SME")]
    msgs, _ = plan_alerts(items, datetime(2026, 12, 10, 15, 10), {"morning": "2026-12-10"}, [])
    assert msgs == []


def test_same_data_problem_alert_once_per_day():
    msgs, state = plan_alerts(None, datetime(2026, 12, 10, 15, 10), {"morning": "2026-12-10"}, ["Live IPO list: timeout"])
    assert len(msgs) == 1 and "Live IPO list: timeout" in msgs[0]
    again, _ = plan_alerts(None, datetime(2026, 12, 10, 15, 30), state, ["Live IPO list: timeout"])
    assert again == []


def test_old_sent_days_pruned():
    state = {"morning": "2026-12-10", "sent": {"2026-12-09": {"Old": "red"}}, "pinned_id": 7}
    _, state = plan_alerts([closing()], datetime(2026, 12, 10, 15, 10), state, [])
    assert list(state["sent"]) == ["2026-12-10"] and state["pinned_id"] == 7


def test_names_are_html_escaped():
    msgs, _ = plan_alerts([closing(name="A&B <Ltd>")], datetime(2026, 12, 10, 15, 10), {"morning": "2026-12-10"}, [])
    assert "A&amp;B &lt;Ltd&gt;" in msgs[0]


def test_state_round_trip_and_corrupt_file(tmp_path):
    p = tmp_path / "d" / "alerts.json"
    assert load_state(p) == {}
    save_state(p, {"morning": "2026-12-10"})
    assert load_state(p) == {"morning": "2026-12-10"}
    p.write_text("{not json")
    assert load_state(p) == {}


def test_missing_verdict_alerted_once_on_last_day():
    item = closing(label="wait")
    msgs, state = plan_alerts([item], datetime(2026, 12, 10, 15, 10), {"morning": "2026-12-10"}, [])
    assert len(msgs) == 1 and "No verdict" in msgs[0] and "Mehta Hitech" in msgs[0]
    again, state = plan_alerts([item], datetime(2026, 12, 10, 15, 30), state, [])
    assert again == []
    later, _ = plan_alerts([closing(label="green")], datetime(2026, 12, 10, 15, 50), state, [])
    assert len(later) == 1 and "APPLY" in later[0]


def test_each_distinct_data_problem_alerted():
    _, state = plan_alerts([], datetime(2026, 12, 10, 9, 35), {}, ["Listing results: timeout"])
    msgs, _ = plan_alerts([], datetime(2026, 12, 10, 15, 10), state, ["Subscription numbers: timeout"])
    assert len(msgs) == 1 and "Subscription numbers: timeout" in msgs[0]


def test_green_after_4pm_says_apply_now():
    msgs, _ = plan_alerts([closing()], datetime(2026, 12, 10, 16, 10), {"morning": "2026-12-10"}, [])
    assert "Apply by 4 pm" not in msgs[0] and "right now" in msgs[0]


def test_each_alert_carries_state_after_it():
    msgs, _ = plan_alerts([closing(), closing(name="Other", label="red")], datetime(2026, 12, 10, 15, 10),
                          {"morning": "2026-12-10"}, [])
    assert msgs[0].state["sent"]["2026-12-10"] == {"Mehta Hitech": "green"}
    assert msgs[1].state["sent"]["2026-12-10"] == {"Mehta Hitech": "green", "Other": "red"}


def test_verdict_alert_is_one_fact_per_line():
    msgs, _ = plan_alerts([closing()], datetime(2026, 12, 10, 15, 10), {"morning": "2026-12-10"}, [])
    lines = msgs[0].split("\n")
    assert any(l.startswith("💰 1 lot: ₹14,400") for l in lines)
    assert any(l.startswith("🎟 Allotment chance: about 1 in 23") for l in lines)
    assert any(l.startswith("Why:") for l in lines)
    assert max(len(l) for l in lines) < 120

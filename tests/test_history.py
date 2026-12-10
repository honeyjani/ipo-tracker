from ipotracker.history import update_history, summarise
from ipotracker.models import ListedIpo


def test_seed_then_summary_matches_backtest(tmp_path):
    rows = update_history(tmp_path / "h.csv", [])
    s = summarise(rows)
    assert len(rows) == 114
    assert (s["green"].n, s["green"].profit) == (55, 50)
    assert (s["yellow"].n, s["red"].n) == (29, 30)
    assert round(s["green"].avg_gain, 1) == 30.9 and s["green"].worst == -8.95


def test_new_rows_dedupe(tmp_path):
    p = tmp_path / "h.csv"
    first = update_history(p, [])
    again = update_history(p, [ListedIpo(first[0].id, "Renamed", first[0].close_date, 1.0, 1.0, None, -5.0)])
    assert len(again) == 114
    assert next(r for r in again if r.id == first[0].id).name == "Renamed"


def test_history_round_trips_from_saved_file(tmp_path):
    p = tmp_path / "sub" / "h.csv"
    first = update_history(p, [])
    assert update_history(p, []) == first

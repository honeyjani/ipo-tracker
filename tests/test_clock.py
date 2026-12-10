from datetime import datetime, timezone

from ipotracker.clock import now_ist


def test_now_ist_converts_from_utc():
    assert now_ist(datetime(2026, 12, 10, 9, 30, tzinfo=timezone.utc)) == datetime(2026, 12, 10, 15, 0)

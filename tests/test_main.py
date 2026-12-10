from datetime import datetime

import ipo
from ipotracker import fetch
from ipotracker.fetch import DataUnavailable
from tests.test_parse import load

NOW = datetime(2026, 12, 10, 15, 0)


def _patch(monkeypatch, live=None):
    monkeypatch.setattr(fetch, "fetch_live", live or (lambda today: load("gmp_live_2026-12-10.json")))
    monkeypatch.setattr(fetch, "fetch_subscription", lambda today: load("r21_2026.json"))
    monkeypatch.setattr(fetch, "fetch_listings", lambda today: load("r236_2026.json"))


def test_main_writes_page_from_fixtures(tmp_path, monkeypatch):
    _patch(monkeypatch)
    out = ipo.main(["--no-open"], now=NOW, out=tmp_path / "r.html", history_path=tmp_path / "h.csv")
    html = out.read_text()
    assert "Mehta Hitech" in html and "Last day today" in html and (tmp_path / "h.csv").exists()
    assert "Data problem" not in html


def test_main_live_source_down_shows_banner_not_verdicts(tmp_path, monkeypatch):
    def boom(today):
        raise DataUnavailable("Live IPO list: timeout")
    _patch(monkeypatch, live=boom)
    html = ipo.main(["--no-open"], now=NOW, out=tmp_path / "r.html", history_path=tmp_path / "h.csv").read_text()
    assert "Live IPO list: timeout" in html and "Live IPO data unavailable" in html and "🟢 Apply" not in html


def test_main_subscription_down_means_wait(tmp_path, monkeypatch):
    _patch(monkeypatch)
    def boom(today):
        raise DataUnavailable("Subscription numbers: timeout")
    monkeypatch.setattr(fetch, "fetch_subscription", boom)
    html = ipo.main(["--no-open"], now=NOW, out=tmp_path / "r.html", history_path=tmp_path / "h.csv").read_text()
    assert "Subscription numbers: timeout" in html and "🔴 Skip" not in html and "🟢 Apply" not in html


def test_main_live_bad_format_shows_banner(tmp_path, monkeypatch):
    _patch(monkeypatch, live=lambda today: [{"unexpected": 1}])
    html = ipo.main(["--no-open"], now=NOW, out=tmp_path / "r.html", history_path=tmp_path / "h.csv").read_text()
    assert "Live IPO list: unexpected data format" in html and "Live IPO data unavailable" in html

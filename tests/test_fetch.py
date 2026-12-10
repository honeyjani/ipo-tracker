from datetime import date

import pytest
import requests

from ipotracker import fetch
from ipotracker.fetch import DataUnavailable, financial_year


class FakeResp:
    def __init__(self, status, data):
        self.status_code, self._data = status, data

    def json(self):
        return self._data


def fake_get(responses, calls):
    def _get(url, headers=None, timeout=None):
        calls.append((url, headers, timeout))
        r = responses.pop(0)
        if isinstance(r, Exception):
            raise r
        return r
    return _get


def test_financial_year():
    assert financial_year(date(2026, 12, 10)) == "2026-27" and financial_year(date(2027, 3, 31)) == "2026-27"
    assert financial_year(date(2027, 4, 1)) == "2027-28"


def test_fetch_subscription_builds_url_and_returns_rows(monkeypatch):
    calls = []
    monkeypatch.setattr(requests, "get", fake_get([FakeResp(200, {"msg": 1, "reportTableData": [{"a": 1}]})], calls))
    assert fetch.fetch_subscription(date(2026, 12, 10)) == [{"a": 1}]
    url, headers, timeout = calls[0]
    assert "webnodejs.chittorgarh.com" in url and "/21/1/12/2026/2026-27/0/mainboard/0" in url
    assert headers["User-Agent"] == "Mozilla/5.0" and headers["Referer"] == "https://www.chittorgarh.com/"
    assert timeout == 20


def test_fetch_raises_on_msg_minus_one(monkeypatch):
    monkeypatch.setattr(requests, "get", fake_get([FakeResp(200, {"msg": -1, "error": "x"})], []))
    with pytest.raises(DataUnavailable):
        fetch.fetch_listings(date(2026, 12, 10))


def test_fetch_raises_on_bad_status(monkeypatch):
    monkeypatch.setattr(requests, "get", fake_get([FakeResp(503, {})], []))
    with pytest.raises(DataUnavailable):
        fetch.fetch_listings(date(2026, 12, 10))


def test_fetch_raises_on_network_error(monkeypatch):
    monkeypatch.setattr(requests, "get", fake_get([requests.ConnectionError("down")], []))
    with pytest.raises(DataUnavailable, match="Live IPO list"):
        fetch.fetch_live(date(2026, 12, 10))


def test_fetch_live_january_fetches_previous_year(monkeypatch):
    calls = []
    ok = lambda rows: FakeResp(200, {"msg": 1, "reportTableData": rows})
    monkeypatch.setattr(requests, "get", fake_get([ok([{"a": 1}]), ok([{"b": 2}])], calls))
    assert fetch.fetch_live(date(2027, 1, 5)) == [{"a": 1}, {"b": 2}]
    assert len(calls) == 2 and "/12/2026/2026-27/" in calls[1][0]
    assert "investorgain" in calls[0][0] and calls[0][1]["Referer"] == "https://www.investorgain.com/"

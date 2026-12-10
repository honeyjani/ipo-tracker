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


def test_main_renamed_subscription_column_shows_banner(tmp_path, monkeypatch):
    _patch(monkeypatch)
    rows = [{("QIB-x" if k == "QIB (x)" else k): v for k, v in r.items()} for r in load("r21_2026.json")]
    monkeypatch.setattr(fetch, "fetch_subscription", lambda today: rows)
    html = ipo.main(["--no-open"], now=NOW, out=tmp_path / "r.html", history_path=tmp_path / "h.csv").read_text()
    assert "Subscription numbers: unexpected data format" in html


def test_main_renamed_listing_column_shows_banner(tmp_path, monkeypatch):
    _patch(monkeypatch)
    rows = [{("Gain" if k == "Listing Day Gain (%)" else k): v for k, v in r.items()} for r in load("r236_2026.json")]
    monkeypatch.setattr(fetch, "fetch_listings", lambda today: rows)
    html = ipo.main(["--no-open"], now=NOW, out=tmp_path / "r.html", history_path=tmp_path / "h.csv").read_text()
    assert "Listing results: unexpected data format" in html


def test_main_unparseable_close_date_shows_banner(tmp_path, monkeypatch):
    rows = load("gmp_live_2026-12-10.json")
    for r in rows:
        if r["~ipo_name"] == "Lalbaba Engineering":
            r["Close"] = "2026/12/14"
    _patch(monkeypatch, live=lambda today: rows)
    html = ipo.main(["--no-open"], now=NOW, out=tmp_path / "r.html", history_path=tmp_path / "h.csv").read_text()
    assert "Live IPO list: unexpected date format" in html


from ipotracker import telegram as tg


def _run(tmp_path, argv, env, now=NOW):
    return ipo.main(argv, now=now, out=tmp_path / "r.html", history_path=tmp_path / "h.csv",
                    alerts_path=tmp_path / "alerts.json", env=env)


def test_main_site_writes_index(tmp_path, monkeypatch):
    _patch(monkeypatch)
    _run(tmp_path, ["--no-open", "--site", str(tmp_path / "site")], {})
    assert "Mehta Hitech" in (tmp_path / "site" / "index.html").read_text()


def test_main_notify_sends_and_saves_state(tmp_path, monkeypatch):
    _patch(monkeypatch)
    sent = []
    monkeypatch.setattr(tg, "send", lambda token, chat, text, url: sent.append((token, chat, text, url)) or len(sent))
    monkeypatch.setattr(tg, "pin", lambda token, chat, mid: None)
    env = {"TELEGRAM_BOT_TOKEN": "t", "TELEGRAM_CHAT_ID": "c", "DASHBOARD_URL": "https://example.test/"}
    _run(tmp_path, ["--no-open", "--notify"], env)
    texts = [s[2] for s in sent]
    assert any("Mehta Hitech" in t for t in texts)  # last-day verdict at 15:00
    assert any("IPO dashboard" in t for t in texts)  # pinned message created
    assert all(s[3] == "https://example.test/" for s in sent)
    state = __import__("json").loads((tmp_path / "alerts.json").read_text())
    assert state["pinned_id"] and "Mehta Hitech" in state["sent"]["2026-12-10"]
    sent.clear()
    monkeypatch.setattr(tg, "edit", lambda token, chat, mid, text, url: None)
    _run(tmp_path, ["--no-open", "--notify"], env)
    assert sent == []  # second run: no duplicate alerts, pinned message edited not re-sent


def test_main_notify_without_secrets_skips(tmp_path, monkeypatch, capsys):
    _patch(monkeypatch)
    monkeypatch.setattr(tg, "send", lambda *a: (_ for _ in ()).throw(AssertionError("must not send")))
    _run(tmp_path, ["--no-open", "--notify"], {})
    assert "Telegram not configured" in capsys.readouterr().out


def test_main_telegram_failure_still_writes_page(tmp_path, monkeypatch):
    _patch(monkeypatch)
    def boom(*a):
        raise tg.TelegramError("sendMessage: chat not found")
    monkeypatch.setattr(tg, "send", boom)
    out = _run(tmp_path, ["--no-open", "--notify"], {"TELEGRAM_BOT_TOKEN": "t", "TELEGRAM_CHAT_ID": "c"})
    assert out.exists()


def _env():
    return {"TELEGRAM_BOT_TOKEN": "t", "TELEGRAM_CHAT_ID": "c"}


def test_partial_send_failure_keeps_sent_alerts_recorded(tmp_path, monkeypatch):
    _patch(monkeypatch)
    sent = []
    def flaky(token, chat, text, url):
        if sent:
            raise tg.TelegramError("sendMessage: flood")
        sent.append(text)
        return 1
    monkeypatch.setattr(tg, "send", flaky)
    _run(tmp_path, ["--no-open", "--notify"], _env())
    state = __import__("json").loads((tmp_path / "alerts.json").read_text())
    assert len(state["sent"]["2026-12-10"]) == 1  # first alert recorded, the failed one will retry


def test_pin_failure_does_not_roll_back_alerts(tmp_path, monkeypatch):
    _patch(monkeypatch)
    texts = []
    def send(token, chat, text, url):
        if "IPO dashboard" in text:
            raise tg.TelegramError("sendMessage: pin step failed")
        texts.append(text)
        return 1
    monkeypatch.setattr(tg, "send", send)
    _run(tmp_path, ["--no-open", "--notify"], _env())
    first = len(texts)
    _run(tmp_path, ["--no-open", "--notify"], _env())
    assert first >= 1 and len(texts) == first  # no repeats on the next run

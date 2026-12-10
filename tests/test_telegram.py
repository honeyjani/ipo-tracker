import pytest
import requests

from ipotracker import telegram
from ipotracker.telegram import TelegramError, send, update_pinned

TOKEN = "123:SECRET"
URL = "https://honeyjani.github.io/ipo-tracker/"


class Resp:
    def __init__(self, data):
        self._data = data

    def json(self):
        return self._data


def fake_post(replies, calls):
    def _post(url, json=None, timeout=None):
        calls.append((url, json, timeout))
        r = replies.pop(0)
        if isinstance(r, Exception):
            raise r
        return Resp(r)
    return _post


def test_send_posts_html_with_button(monkeypatch):
    calls = []
    monkeypatch.setattr(requests, "post", fake_post([{"ok": True, "result": {"message_id": 42}}], calls))
    assert send(TOKEN, "99", "<b>hi</b>", URL) == 42
    url, body, timeout = calls[0]
    assert url == f"https://api.telegram.org/bot{TOKEN}/sendMessage" and timeout == 20
    assert body["chat_id"] == "99" and body["parse_mode"] == "HTML" and body["disable_web_page_preview"] is True
    assert body["reply_markup"] == {"inline_keyboard": [[{"text": "📊 Open dashboard", "url": URL}]]}


def test_error_raises_without_token_in_message(monkeypatch):
    monkeypatch.setattr(requests, "post", fake_post([requests.ConnectionError(f"bad url bot{TOKEN}")], []))
    with pytest.raises(TelegramError) as e:
        send(TOKEN, "99", "x", URL)
    assert "SECRET" not in str(e.value)
    monkeypatch.setattr(requests, "post", fake_post([{"ok": False, "description": "chat not found"}], []))
    with pytest.raises(TelegramError, match="chat not found"):
        send(TOKEN, "99", "x", URL)


def test_pinned_created_first_time(monkeypatch):
    calls = []
    monkeypatch.setattr(requests, "post", fake_post(
        [{"ok": True, "result": {"message_id": 5}}, {"ok": True, "result": True}], calls))
    state = update_pinned(TOKEN, "99", {}, "📊 updated", URL)
    assert state["pinned_id"] == 5
    assert [c[0].rsplit("/", 1)[1] for c in calls] == ["sendMessage", "pinChatMessage"]


def test_pinned_edited_when_present(monkeypatch):
    calls = []
    monkeypatch.setattr(requests, "post", fake_post([{"ok": True, "result": {"message_id": 5}}], calls))
    state = update_pinned(TOKEN, "99", {"pinned_id": 5}, "📊 updated", URL)
    assert state["pinned_id"] == 5 and calls[0][0].endswith("/editMessageText") and calls[0][1]["message_id"] == 5


def test_pin_recreated_when_edit_fails(monkeypatch):
    calls = []
    monkeypatch.setattr(requests, "post", fake_post([
        {"ok": False, "description": "Bad Request: message to edit not found"},
        {"ok": True, "result": {"message_id": 8}}, {"ok": True, "result": True}], calls))
    state = update_pinned(TOKEN, "99", {"pinned_id": 5}, "📊 updated", URL)
    assert state["pinned_id"] == 8 and len(calls) == 3 and calls[1][1]["text"] == "📊 updated"


def test_pin_not_modified_is_fine(monkeypatch):
    calls = []
    monkeypatch.setattr(requests, "post", fake_post(
        [{"ok": False, "description": "Bad Request: message is not modified"}], calls))
    assert update_pinned(TOKEN, "99", {"pinned_id": 5}, "same", URL)["pinned_id"] == 5 and len(calls) == 1


def test_pin_not_recreated_on_other_errors(monkeypatch):
    calls = []
    monkeypatch.setattr(requests, "post", fake_post([requests.ConnectionError("blip")], calls))
    with pytest.raises(TelegramError):
        update_pinned(TOKEN, "99", {"pinned_id": 5}, "x", URL)
    assert len(calls) == 1

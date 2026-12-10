"""Minimal Telegram Bot API client. The bot token is never included in errors or output."""
import requests


class TelegramError(Exception):
    pass


def _call(token: str, method: str, payload: dict) -> dict:
    try:
        r = requests.post(f"https://api.telegram.org/bot{token}/{method}", json=payload, timeout=20)
        data = r.json()
    except (requests.RequestException, ValueError) as e:
        raise TelegramError(f"{method}: could not reach Telegram ({e.__class__.__name__})") from None
    if not data.get("ok"):
        raise TelegramError(f"{method}: {data.get('description', 'unknown error')}")
    return data.get("result")


def _payload(chat_id: str, text: str, url: str) -> dict:
    return {"chat_id": chat_id, "text": text, "parse_mode": "HTML", "disable_web_page_preview": True,
            "reply_markup": {"inline_keyboard": [[{"text": "📊 Open dashboard", "url": url}]]}}


def send(token: str, chat_id: str, text: str, url: str) -> int:
    return _call(token, "sendMessage", _payload(chat_id, text, url))["message_id"]


def edit(token: str, chat_id: str, message_id: int, text: str, url: str) -> None:
    _call(token, "editMessageText", {**_payload(chat_id, text, url), "message_id": message_id})


def pin(token: str, chat_id: str, message_id: int) -> None:
    _call(token, "pinChatMessage", {"chat_id": chat_id, "message_id": message_id, "disable_notification": True})


def update_pinned(token: str, chat_id: str, state: dict, text: str, url: str) -> dict:
    state = dict(state)
    if state.get("pinned_id"):
        try:
            edit(token, chat_id, state["pinned_id"], text, url)
            return state
        except TelegramError as e:
            err = str(e).lower()
            if "not modified" in err:
                return state
            if not any(k in err for k in ("not found", "can't be edited", "message_id_invalid")):
                raise
    state["pinned_id"] = send(token, chat_id, text, url)
    pin(token, chat_id, state["pinned_id"])
    return state

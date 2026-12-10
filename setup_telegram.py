"""One-time setup: store your Telegram bot token and chat id as GitHub secrets.

Run:  python3 setup_telegram.py
It asks for the token without showing it, finds your chat id from the message you sent your bot,
saves both as secrets of the GitHub repo, and sends a test message. The token is never printed or saved to disk.
"""
import getpass
import subprocess
import sys

import requests

REPO = "honeyjani/ipo-tracker"


def main() -> None:
    token = getpass.getpass("Paste your bot token from BotFather (hidden), then press Enter: ").strip()
    if ":" not in token:
        sys.exit("That doesn't look like a bot token (it should contain a ':'). Nothing was saved.")
    try:
        data = requests.get(f"https://api.telegram.org/bot{token}/getUpdates", timeout=20).json()
    except Exception:  # never show the exception: its text can include the URL with the token
        sys.exit("Couldn't reach Telegram. Check your internet connection. Nothing was saved.")
    if not data.get("ok"):
        sys.exit("Telegram rejected the token. Copy it again from BotFather. Nothing was saved.")
    chats = [u["message"]["chat"] for u in data.get("result", [])
             if "message" in u and u["message"]["chat"].get("type") == "private"]
    if not chats:
        sys.exit("No message found. Open your bot in Telegram, press Start or send 'hi', then run this again.")
    chat = chats[-1]
    answer = input(f"Found a chat with '{chat.get('first_name', '?')}'. Is that you? (y/n): ").strip().lower()
    if answer != "y":
        sys.exit("Okay, nothing was saved. Send 'hi' to your bot from your own account and run this again.")
    chat_id = str(chat["id"])
    for name, value in (("TELEGRAM_BOT_TOKEN", token), ("TELEGRAM_CHAT_ID", chat_id)):
        r = subprocess.run(["gh", "secret", "set", name, "--repo", REPO], input=value, text=True,
                           capture_output=True)
        if r.returncode != 0:
            sys.exit(f"Couldn't save {name} to GitHub: {r.stderr.strip()}")
    print("Saved both secrets to GitHub. ✅")
    try:
        ok = requests.post(f"https://api.telegram.org/bot{token}/sendMessage", timeout=20,
                           json={"chat_id": chat_id, "text": "✅ IPO alerts connected. You'll get messages here."}
                           ).json().get("ok")
    except Exception:
        ok = False
    print("Sent a test message to your Telegram. ✅" if ok else "Couldn't send the test message, but the secrets are saved.")


if __name__ == "__main__":
    main()

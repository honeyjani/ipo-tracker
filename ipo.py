"""IPO Tracker: run `python3 ipo.py` to fetch today's IPOs and open the report.

Options: --no-open (don't open a browser), --site DIR (also write DIR/index.html for the online dashboard),
--notify (send Telegram alerts; needs TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID in the environment).
"""
import argparse
import os
import sys
import webbrowser
from datetime import datetime
from pathlib import Path

from ipotracker import fetch
from ipotracker import telegram as tg
from ipotracker.alerts import load_state, plan_alerts, save_state
from ipotracker.clock import now_ist
from ipotracker.history import summarise, update_history
from ipotracker.parse import join_listed, merge_subscription, parse_live_rows
from ipotracker.report import render
from ipotracker.verdict import verdict_for

HERE = Path(__file__).parent
DEFAULT_DASHBOARD = "https://honeyjani.github.io/ipo-tracker/"


def _try(errors: list[str], source: str, fn, *args):
    try:
        return fn(*args)
    except fetch.DataUnavailable as e:
        errors.append(str(e))
    except (KeyError, TypeError, ValueError, AttributeError):
        errors.append(f"{source}: unexpected data format")
    return None


def _notify(items, now: datetime, errors: list[str], alerts_path: Path, env) -> None:
    token, chat_id = env.get("TELEGRAM_BOT_TOKEN"), env.get("TELEGRAM_CHAT_ID")
    if not token or not chat_id:
        print("Telegram not configured (TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID missing), skipping alerts.")
        return
    url = env.get("DASHBOARD_URL") or DEFAULT_DASHBOARD
    old = load_state(alerts_path)
    alerts, final = plan_alerts(items, now, old, errors)
    state, sent = old, 0
    for alert in alerts:
        try:
            tg.send(token, chat_id, alert, url)
        except tg.TelegramError as e:
            print(f"  Telegram problem: {e} (unsent alerts will be retried next run)")
            break
        state, sent = alert.state, sent + 1
    else:
        state = final
    try:
        state = tg.update_pinned(token, chat_id, state,
                                 f"📊 <b>IPO dashboard</b>\nUpdated {now.day} {now:%b}, {now:%H:%M} IST. Tap below to open.",
                                 url)
    except tg.TelegramError as e:
        print(f"  Telegram problem with the pinned message: {e}")
    save_state(alerts_path, state)
    print(f"Telegram: sent {sent} of {len(alerts)} alert(s).")


def main(argv: list[str] | None = None, now: datetime | None = None, out: Path = HERE / "ipo_report.html",
         history_path: Path = HERE / "data/history.csv", alerts_path: Path = HERE / "data/alerts.json",
         env=None) -> Path:
    parser = argparse.ArgumentParser(description="IPO Tracker")
    parser.add_argument("--no-open", action="store_true")
    parser.add_argument("--site", type=Path)
    parser.add_argument("--notify", action="store_true")
    args = parser.parse_args(sys.argv[1:] if argv is None else argv)
    env = os.environ if env is None else env
    now = now or now_ist()
    today = now.date()
    errors: list[str] = []

    live_rows = _try(errors, "Live IPO list", fetch.fetch_live, today)
    sub_rows = _try(errors, "Subscription numbers", fetch.fetch_subscription, today)
    listing_rows = _try(errors, "Listing results", fetch.fetch_listings, today)

    ipos = _try(errors, "Live IPO list", parse_live_rows, live_rows, today) if live_rows is not None else None
    if ipos is not None and any(i.status in ("O", "CT") and i.close_date is None for i in ipos):
        errors.append("Live IPO list: unexpected date format")
    if ipos is not None and sub_rows is not None:
        merged = _try(errors, "Subscription numbers", merge_subscription, ipos, sub_rows)
        ipos = merged if merged is not None else ipos

    new_listed = []
    if sub_rows is not None and listing_rows is not None:
        new_listed = _try(errors, "Listing results", join_listed, sub_rows, listing_rows) or []
    history = update_history(history_path, new_listed)
    stats = summarise(history)

    items = [(i, verdict_for(i, now, stats)) for i in ipos] if ipos is not None else None
    page = render(items, history, stats, now, errors)
    out.write_text(page, encoding="utf-8")
    print(f"Report written to {out}")
    if args.site:
        args.site.mkdir(parents=True, exist_ok=True)
        (args.site / "index.html").write_text(page, encoding="utf-8")
    for e in errors:
        print(f"  Data problem: {e}")
    if args.notify:
        _notify(items, now, errors, alerts_path, env)
    if not args.no_open:
        webbrowser.open(out.resolve().as_uri())
    return out


if __name__ == "__main__":
    main()

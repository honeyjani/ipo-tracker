# Phone Alerts Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans. Steps use checkbox (`- [ ]`) syntax.

**Goal:** Run the IPO Tracker on GitHub Actions, publish the dashboard to GitHub Pages, and send Telegram alerts.

**Architecture:** Pure alert logic in `ipotracker/alerts.py` (state in → messages + new state out), a thin Telegram HTTP client in `ipotracker/telegram.py`, `ipo.py` gains `--site DIR` and `--notify`, and a workflow file runs it on a schedule.

**Tech Stack:** Python 3.10+ (`zoneinfo`), `requests`, pytest, GitHub Actions and Pages, Telegram Bot API.

**Spec:** `docs/superpowers/specs/2026-12-10-phone-alerts-design.md`

## Global Constraints
- All times in `Asia/Kolkata`. Morning brief only between 09:00 and 14:45. Verdict alerts only from 14:45 to before 17:00. Mainboard only.
- Secrets come only from env `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID`. Never print the token.
- Every Telegram message has an inline URL button "📊 Open dashboard" → `DASHBOARD_URL` (default `https://honeyjani.github.io/ipo-tracker/`). Every alert ends with "Not financial advice."
- A Telegram failure never stops the page from being built.

## Review Focus
1. Several runs in one afternoon → no duplicate alerts; a new message only when the label changes. (`test_verdict_alert_only_on_change`)
2. The first run of the day comes late (after 14:45) → no stale morning brief. (`test_no_morning_brief_in_afternoon`)
3. The pinned message was deleted by the user → a new one is sent and pinned. (`test_pin_recreated_when_edit_fails`)
4. Live data unavailable → one warning a day, not one every run. (`test_data_problem_alert_once_per_day`)
5. Runner clock in UTC → verdict times still in IST. (`test_now_ist_converts_from_utc`)

### Task 1: IST clock + yellow wording + phone CSS
- Test `test_now_ist_converts_from_utc`: `now_ist(datetime(2026,12,10,9,30,tzinfo=timezone.utc)) == datetime(2026,12,10,15,0)`. Implement `now_ist(utc: datetime | None = None) -> datetime` (naive IST) in `ipotracker/clock.py`. `ipo.main` uses it as the default.
- Test `test_yellow_with_moderate_qib_says_moderate`: QIB 14.6, total 47.5 → reason contains "moderate support". Below 5x QIB, keep the current wording.
- Report CSS: single column, base font 16px, at most 640px wide, a sticky header with the update time. Existing report tests stay green.

### Task 2: alert logic (`ipotracker/alerts.py`)
- `plan_alerts(items: list[tuple[Ipo, Verdict]] | None, now: datetime, state: dict, errors: list[str]) -> tuple[list[str], dict]`. Messages are Telegram-HTML strings. State keys: `morning` (ISO date), `sent` ({ISO date: {name: label}}, only today kept), `error_day` (ISO date), `pinned_id` (int, untouched here).
- Tests: `test_morning_brief_lists_closing_and_opening_today`, `test_morning_brief_once_per_day`, `test_no_morning_brief_when_nothing_happens`, `test_no_morning_brief_in_afternoon`, `test_verdict_alert_green_has_apply_steps` (contains "Apply by 4 pm", "1 lot", "cut-off price", "UPI"), `test_verdict_alert_only_on_change` (2nd run same label → none; label changes → one message starting "Update"), `test_wait_and_sme_never_alerted`, `test_data_problem_alert_once_per_day`, `test_old_sent_days_pruned`.
- `load_state(path) -> dict` and `save_state(path, state)` (JSON; a missing or corrupt file gives `{}`).

### Task 3: Telegram client (`ipotracker/telegram.py`)
- `class TelegramError(Exception)`. `send(token, chat_id, text, url) -> int` (message_id), `edit(token, chat_id, message_id, text, url) -> None`, `pin(token, chat_id, message_id) -> None`. HTML parse mode, link previews off, `reply_markup` inline keyboard with one URL button. `timeout=20`. Raise `TelegramError` when `ok` is false or on a network error. The message must not contain the token.
- `update_pinned(token, chat_id, state, text, url) -> dict`: edit `state["pinned_id"]`. On a `TelegramError` other than "message is not modified", send a new message and pin it.
- Tests use a monkeypatched `requests.post`: `test_send_posts_html_with_button`, `test_error_raises_without_token_in_message`, `test_pin_recreated_when_edit_fails`, `test_pinned_created_first_time`.

### Task 4: wire into `ipo.py` + workflow + setup helper
- `main(..., site_dir: Path | None = None, alerts_path: Path = HERE/"data/alerts.json", env: dict = os.environ)`, with flags `--site DIR` (also writes DIR/index.html) and `--notify`. Tests: `test_main_site_writes_index`, `test_main_notify_sends_and_saves_state` (fake telegram), `test_main_notify_without_secrets_skips`.
- `.gitignore`: stop ignoring `data/`; ignore `site/`.
- `.github/workflows/ipo.yml`: crons for 04:00, 07:00, 09:20, 09:40, 10:00 and 10:20 UTC Mon–Fri, plus `workflow_dispatch`. Steps: checkout, set up Python 3.11, `pip install requests pytest`, `pytest -q`, `python ipo.py --no-open --site site --notify`, commit `data/` with `[skip ci]` if changed, then upload and deploy to Pages. Permissions: `contents: write, pages: write, id-token: write`. A concurrency group stops runs overlapping.
- `setup_telegram.py`: asks for the token with `getpass`, calls `getUpdates`, finds the chat id from the latest message, and runs `gh secret set` for both secrets (value passed on stdin). Prints only the chat id and "saved". No unit test (interactive helper); checked by hand.

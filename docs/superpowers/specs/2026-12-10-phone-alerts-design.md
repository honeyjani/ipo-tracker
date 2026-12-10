# Phone alerts + online dashboard — Design

Date: 2026-12-10
Status: approved in conversation ("public is fine, go ahead")

## Why

The user mostly uses their phone, and their laptop isn't always on. They want Telegram notifications saying which IPO to apply for and when, plus a good-looking dashboard they can open from Telegram. It builds on the laptop IPO Tracker (`ipo.py`, `ipotracker/`).

## Goals

1. Run automatically on weekdays without the laptop: GitHub Actions on a schedule.
2. Publish the dashboard as a phone-friendly web page on GitHub Pages (public, market data only).
3. Send Telegram alerts:
   - **Morning brief** (first run after 09:00 IST, once a day): which mainboard IPOs have their last day today ("verdict around 3 pm"), and which open today. Not sent if there's nothing to say.
   - **Last-day verdict** (runs from 14:45 to 17:00 IST): for each mainboard IPO closing today, one message with the verdict. Green says: "Apply by 4 pm · 1 lot · cut-off price · approve UPI". A new message is sent **only if the label changes** later that afternoon (e.g. yellow → green).
   - Every message has an "📊 Open dashboard" button linking to the page.
4. A **pinned message** with the dashboard button and the time of the last update. It's edited on every run, not re-sent.

## Non-goals

- Applying in Groww, allotment-status alerts, listing-day alerts (possible later).
- SME alerts.
- Private dashboard (the user chose public).

## Constraints / decisions

- **Time zone:** GitHub's servers use UTC, so all logic uses `Asia/Kolkata` explicitly. This was a deferred minor issue in the laptop version; online it would be a bug.
- **Schedule (IST, Mon–Fri):** 09:30, 12:30, 14:50, 15:10, 15:30, 15:50. Converted to UTC cron. GitHub may run these 5–20 minutes late, hence several afternoon runs.
- **State between runs:** `data/history.csv` and `data/alerts.json` (what was sent: morning brief date, the last label per IPO per day, the pinned message id) are committed back to the repo by the workflow with `[skip ci]`.
- **Secrets:** `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` are kept as GitHub Actions secrets, never in the code. Without them, the run still builds the page and skips Telegram.
- **Telegram API:** plain HTTPS calls with `requests` (`sendMessage`, `editMessageText`, `pinChatMessage`) and an inline keyboard URL button. No new libraries.
- **Repo is public** (needed for free GitHub Pages). Commits use the GitHub no-reply email, never the user's work email.
- **Risk:** the IPO websites might block GitHub's servers. The first online run checks this. If blocked, the page shows its normal "data unavailable" banner, and we revisit the approach.
- Yellow wording fix: "aren't strongly behind it" becomes "moderate support from big institutions" when QIB ≥ 5x.

## Approaches considered

- A: everything in Telegram (pinned text or image dashboard). Private, but limited looks.
- **B: Telegram alerts + public web dashboard (chosen by the user)**: best looking, one tap from Telegram.
- C: ntfy app: plainer, no dashboard message.

## Left to the builder

Dashboard styling for phones (single column, large tap targets, sticky header), message wording within the content above, and code structure.

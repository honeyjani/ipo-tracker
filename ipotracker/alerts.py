"""Decide which Telegram alerts to send this run. Pure logic: state in, messages and new state out."""
import json
from datetime import datetime, time
from html import escape
from pathlib import Path

from .models import Ipo, Verdict
from .report import rupees
from .verdict import CLOSE_TIME, _x, allotment_text, lot_cost

MORNING_FROM = time(9, 0)
VERDICT_FROM = time(14, 45)
FOOTER = "\n\n<i>Not financial advice.</i>"

HEADINGS = {
    "green": "🟢 <b>APPLY: {}</b>",
    "leaning_green": "🟢 <b>LEANING APPLY: {}</b>",
    "yellow": "🟡 <b>YOUR CALL: {}</b>",
    "red": "🔴 <b>SKIP: {}</b>",
}
ACTIONS = {
    "green": "Last day today. <b>Apply by 4 pm</b> · 1 lot · cut-off price · approve the UPI request straight away.",
    "leaning_green": "Last day today. Looking good so far. Check the next update, then <b>Apply by 4 pm</b> · 1 lot · "
                     "cut-off price · approve the UPI request.",
    "yellow": "Last day today. Apply only if you're happy with a modest, less certain gain. If you do: by 4 pm · "
              "1 lot · cut-off price · approve the UPI request.",
    "red": "Last day today. Don't apply.",
}


def _mainboard_live(items):
    return [(i, v) for i, v in items if i.category != "SME" and i.status not in ("C", "LP", "LN")]


def _morning(items, now) -> str | None:
    today = now.date()
    live = _mainboard_live(items)
    closing = [i for i, _ in live if i.close_date == today]
    opening = [i for i, _ in live if i.open_date == today and i.close_date != today]
    if not closing and not opening:
        return None
    parts = [f"☀️ <b>IPO plan for today ({today.day} {today:%b})</b>"]
    if closing:
        parts.append("🔔 <b>Last day today</b>. Verdict around 3 pm:\n" + "\n".join(f"• {escape(i.name)}" for i in closing))
    if opening:
        parts.append("🆕 <b>Opening today</b>. Decide on its last day:\n" + "\n".join(
            f"• {escape(i.name)}" + (f" (closes {i.close_date.day} {i.close_date:%b})" if i.close_date else "")
            for i in opening))
    return "\n\n".join(parts) + FOOTER


def _verdict_message(ipo: Ipo, v: Verdict, update: bool) -> str:
    lines = [("Update: now " if update else "") + HEADINGS[v.label].format(escape(ipo.name)), ACTIONS[v.label], ""]
    numbers = []
    if ipo.qib is not None and ipo.total is not None:
        numbers.append(f"QIB {_x(ipo.qib)} · Total {_x(ipo.total)}")
    if ipo.gmp_pct is not None:
        numbers.append(f"GMP {ipo.gmp_pct:+.1f}%")
    if numbers:
        lines.append(" · ".join(numbers))
    lines.append(f"1 lot {rupees(lot_cost(ipo.price, ipo.lot))} · allotment chance {allotment_text(ipo.retail)}")
    lines.append(escape(v.reason))
    if not v.final and v.as_of:
        lines.append(f"<i>Provisional, as of {v.as_of} IST.</i>")
    return "\n".join(lines) + FOOTER


def plan_alerts(items: list[tuple[Ipo, Verdict]] | None, now: datetime, state: dict,
                errors: list[str]) -> tuple[list[str], dict]:
    state = dict(state)
    today = now.date().isoformat()
    sent_today = dict(state.get("sent", {}).get(today, {}))
    messages = []

    if errors and state.get("error_day") != today:
        messages.append("⚠️ <b>IPO data problem</b>\n" + "\n".join(f"• {escape(e)}" for e in errors)
                        + "\nThe dashboard may be missing verdicts today. I'll try again at the next check.")
        state["error_day"] = today

    if items is not None and now.time() >= MORNING_FROM and state.get("morning") != today:
        state["morning"] = today
        if now.time() < VERDICT_FROM:
            brief = _morning(items, now)
            if brief:
                messages.append(brief)

    if items is not None and VERDICT_FROM <= now.time() < CLOSE_TIME:
        for ipo, v in _mainboard_live(items):
            if ipo.close_date != now.date() or v.label not in HEADINGS:
                continue
            previous = sent_today.get(ipo.name)
            if previous == v.label:
                continue
            messages.append(_verdict_message(ipo, v, update=previous is not None))
            sent_today[ipo.name] = v.label

    state["sent"] = {today: sent_today}
    return messages, state


def load_state(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save_state(path: Path, state: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, indent=2, sort_keys=True), encoding="utf-8")

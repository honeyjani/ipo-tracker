"""Decide which Telegram alerts to send this run. Pure logic: state in, messages and new state out."""
import copy
import json
from datetime import datetime, time
from html import escape
from pathlib import Path

from .models import Ipo, Verdict
from .report import rupees
from .verdict import CLOSE_TIME, _x, allotment_text, lot_cost

MORNING_FROM = time(8, 0)  # GitHub's scheduler can fire the 9:30 run early
VERDICT_FROM = time(14, 45)
APPLY_BY = time(16, 0)
FOOTER = "\n\n<i>Not financial advice.</i>"

HEADINGS = {
    "green": "🟢 <b>APPLY: {}</b>",
    "leaning_green": "🟢 <b>LEANING APPLY: {}</b>",
    "yellow": "🟡 <b>YOUR CALL: {}</b>",
    "red": "🔴 <b>SKIP: {}</b>",
}
ACTIONS = {
    "green": "⏰ Last day today. <b>Apply by 4 pm</b>.",
    "leaning_green": "⏰ Last day today. Looking good so far. Wait for the next update, then <b>Apply by 4 pm</b>.",
    "yellow": "⏰ Last day today. Apply only if you're happy with a modest, less certain gain.",
    "red": "⏰ Last day today. <b>Don't apply.</b>",
}
LATE_GREEN = "⏰ Past 4 pm. <b>Apply right now</b> if your app still allows it (bidding closes around 5 pm)."
HOW = "✅ How: 1 lot · cut-off price · approve the UPI request straight away"
DIVIDER = "────────────"


class Alert(str):
    """A message's text, plus the alert state to save once that message has been sent."""
    state: dict

    def __new__(cls, text: str, state: dict):
        obj = super().__new__(cls, text)
        obj.state = copy.deepcopy(state)
        return obj


def _mainboard_live(items):
    return [(i, v) for i, v in items if i.category != "SME" and i.status not in ("C", "LP", "LN")]


def _morning(items, now) -> str | None:
    today = now.date()
    live = _mainboard_live(items)
    closing = [i for i, _ in live if i.close_date == today]
    opening = [i for i, _ in live if i.open_date == today and i.close_date != today]
    if not closing and not opening:
        return None
    parts = [f"☀️ <b>IPO plan for today · {today.day} {today:%b}</b>", DIVIDER]
    if closing:
        parts += ["", "🔔 <b>Last day today</b>", "<i>Verdict around 3 pm</i>"] + [f"  • {escape(i.name)}" for i in closing]
    if opening:
        parts += ["", "🆕 <b>Opening today</b>", "<i>Decide on the last day</i>"] + [
            f"  • {escape(i.name)}" + (f": last day {i.close_date.day} {i.close_date:%b}" if i.close_date else "")
            for i in opening]
    return "\n".join(parts) + FOOTER


def _verdict_message(ipo: Ipo, v: Verdict, update: bool, now: datetime) -> str:
    action = LATE_GREEN if v.label == "green" and now.time() >= APPLY_BY else ACTIONS[v.label]
    lines = [("🔄 Update: now " if update else "") + HEADINGS[v.label].format(escape(ipo.name)), DIVIDER, action, ""]
    if ipo.qib is not None:
        lines.append(f"🏦 Big institutions (QIB): <b>{_x(ipo.qib)}</b>")
    if ipo.total is not None:
        lines.append(f"👥 Total demand: <b>{_x(ipo.total)}</b>")
    if ipo.gmp_pct is not None:
        lines.append(f"💹 GMP (hint): {ipo.gmp_pct:+.1f}%")
    lines += ["", f"💰 1 lot: {rupees(lot_cost(ipo.price, ipo.lot))}",
              f"🎟 Allotment chance: {allotment_text(ipo.retail)}"]
    if v.label in ("green", "leaning_green", "yellow"):
        lines += ["", HOW]
    lines += ["", f"Why: {escape(v.why or v.reason)}"]
    if not v.final and v.as_of:
        lines.append(f"<i>Provisional, as of {v.as_of} IST</i>")
    return "\n".join(lines) + FOOTER


def _missing_message(ipo: Ipo, v: Verdict) -> str:
    return "\n".join([f"⚠️ <b>No verdict yet: {escape(ipo.name)}</b>", DIVIDER,
                      "Last day today, but the numbers aren't available.",
                      "", "👉 Check the dashboard or Groww yourself and decide before 4 pm.",
                      "I'll send an update if the numbers arrive."]) + FOOTER


def plan_alerts(items: list[tuple[Ipo, Verdict]] | None, now: datetime, state: dict,
                errors: list[str]) -> tuple[list[Alert], dict]:
    """Return the alerts to send (each carrying the state to save once it's sent) and the final state."""
    today = now.date().isoformat()
    state = copy.deepcopy(state)
    state["sent"] = {today: dict(state.get("sent", {}).get(today, {}))}
    sent_today = state["sent"][today]
    if state.get("error_day") != today:
        state["error_day"], state["errors_sent"] = today, []
    errors_sent = state.setdefault("errors_sent", [])
    alerts: list[Alert] = []

    new_errors = [e for e in errors if e not in errors_sent]
    if new_errors:
        errors_sent.extend(new_errors)
        alerts.append(Alert("\n".join(["⚠️ <b>IPO data problem</b>", DIVIDER] + [f"  • {escape(e)}" for e in new_errors]
                                      + ["", "The dashboard may be missing verdicts. I'll try again at the next check."]),
                            state))

    if items is not None and now.time() >= MORNING_FROM and state.get("morning") != today:
        state["morning"] = today
        if now.time() < VERDICT_FROM:
            brief = _morning(items, now)
            if brief:
                alerts.append(Alert(brief, state))

    if items is not None and VERDICT_FROM <= now.time() < CLOSE_TIME:
        for ipo, v in _mainboard_live(items):
            if ipo.close_date != now.date():
                continue
            previous = sent_today.get(ipo.name)
            if v.label in HEADINGS:
                if previous == v.label:
                    continue
                text = _verdict_message(ipo, v, update=previous not in (None, "missing"), now=now)
                sent_today[ipo.name] = v.label
            elif v.label == "wait" and previous is None:
                text = _missing_message(ipo, v)
                sent_today[ipo.name] = "missing"
            else:
                continue
            alerts.append(Alert(text, state))

    return alerts, state


def load_state(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save_state(path: Path, state: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, indent=2, sort_keys=True), encoding="utf-8")

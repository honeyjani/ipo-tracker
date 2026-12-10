"""The backtested apply/skip rule and its plain-language wording."""
import math
from datetime import datetime, time

from .models import Ipo, Stats, Verdict

QIB_GREEN = 20
TOTAL_GREEN = 10
RED_BELOW = 2
CLOSE_TIME = time(17, 0)
EARLY_CUTOFF = time(12, 0)
RECHECK_AFTER = time(15, 0)


def rule(qib: float, total: float) -> str:
    if qib < RED_BELOW or total < RED_BELOW:
        return "red"
    if qib >= QIB_GREEN and total >= TOTAL_GREEN:
        return "green"
    return "yellow"


def _x(v: float) -> str:
    # Truncate, never round up, so a number never looks like it reached a threshold it missed.
    digits = 1 if v >= 10 else 2
    cut = math.floor(v * 10 ** digits + 1e-9) / 10 ** digits
    return f"{cut:.{digits}f}".rstrip("0").rstrip(".") + "x"


def _why(label: str, qib: float, stats: dict[str, Stats] | None) -> str:
    if label == "green":
        text = "Strong backing from the experts."
    elif label == "red":
        text = "Too little demand, especially from big institutions."
    elif qib >= 5:
        text = "Good overall demand with moderate support from big institutions, so not a clear green."
    else:
        text = "Some demand, but big institutions aren't strongly behind it."
    s = (stats or {}).get(label)
    if s and s.n:
        text += f" This year {s.profit} of {s.n} such IPOs listed in profit."
    return text


def _reason(label: str, qib: float, total: float, stats: dict[str, Stats] | None) -> str:
    return f"Big institutions bid {_x(qib)} their share, total {_x(total)}. " + _why(label, qib, stats)


def verdict_for(ipo: Ipo, now: datetime, stats: dict[str, Stats] | None = None) -> Verdict:
    if ipo.category == "SME":
        return Verdict("none", False, "SME: higher risk, not analysed")
    today = now.date()
    if ipo.status == "U" or ipo.close_date is None or ipo.close_date > today:
        when = f" ({ipo.close_date.day} {ipo.close_date:%b})" if ipo.close_date else ""
        return Verdict("wait", False, f"Wait, decide on the last day{when}")
    if ipo.qib is None or ipo.total is None:
        return Verdict("wait", False, "Subscription numbers not found")
    label = rule(ipo.qib, ipo.total)
    reason = _reason(label, ipo.qib, ipo.total, stats)
    why = _why(label, ipo.qib, stats)
    closed = ipo.status == "C" or ipo.close_date < today or now.time() >= CLOSE_TIME
    if closed:
        return Verdict(label, True, reason, why=why)
    if label == "green" and now.time() < EARLY_CUTOFF:
        label = "leaning_green"
    if now.time() < RECHECK_AFTER:
        late = " Big institutions usually bid late on the last day, so check again after 3 pm."
        reason, why = reason + late, why + late
    return Verdict(label, False, reason, as_of=now.strftime("%H:%M"), why=why)


def allotment_text(retail: float | None) -> str:
    if retail is None:
        return "unknown"
    if retail <= 1:
        return "very likely"
    return f"about 1 in {round(retail)}"


def lot_cost(price: float | None, lot: int | None) -> float | None:
    if price is None or lot is None:
        return None
    return price * lot

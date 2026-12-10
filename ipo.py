"""IPO Tracker: run `python3 ipo.py` to fetch today's IPOs and open the report."""
import sys
import webbrowser
from datetime import datetime
from pathlib import Path

from ipotracker import fetch
from ipotracker.clock import now_ist
from ipotracker.history import summarise, update_history
from ipotracker.parse import join_listed, merge_subscription, parse_live_rows
from ipotracker.report import render
from ipotracker.verdict import verdict_for

HERE = Path(__file__).parent


def _try(errors: list[str], source: str, fn, *args):
    try:
        return fn(*args)
    except fetch.DataUnavailable as e:
        errors.append(str(e))
    except (KeyError, TypeError, ValueError, AttributeError):
        errors.append(f"{source}: unexpected data format")
    return None


def main(argv: list[str] | None = None, now: datetime | None = None, out: Path = HERE / "ipo_report.html",
         history_path: Path = HERE / "data/history.csv") -> Path:
    argv = sys.argv[1:] if argv is None else argv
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
    out.write_text(render(items, history, stats, now, errors), encoding="utf-8")
    print(f"Report written to {out}")
    for e in errors:
        print(f"  Data problem: {e}")
    if "--no-open" not in argv:
        webbrowser.open(out.resolve().as_uri())
    return out


if __name__ == "__main__":
    main()

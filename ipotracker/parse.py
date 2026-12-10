"""Clean the raw rows that the IPO websites return and turn them into models."""
import html
import re
from datetime import date

from .models import Ipo, ListedIpo

_TAG = re.compile(r"<[^>]+>")
_NUMBER = re.compile(r"-?\d[\d,]*\.?\d*")
_DAY_MONTH = re.compile(r"(\d{1,2})-([A-Za-z]{3})")
_MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], start=1)}


def strip_html(s: str) -> str:
    text = html.unescape(_TAG.sub(" ", s or ""))
    return " ".join(text.split())


def to_float(s) -> float | None:
    if s is None:
        return None
    if isinstance(s, (int, float)):
        return float(s)
    m = _NUMBER.search(strip_html(str(s)))
    if not m:
        return None
    try:
        return float(m.group().replace(",", ""))
    except ValueError:
        return None


def normalise_name(s: str) -> str:
    words = re.sub(r"[^a-z0-9 ]", " ", strip_html(s).lower()).split()
    while words and words[-1] in ("ltd", "limited"):
        words.pop()
    return " ".join(words)


def parse_gmp_field(s: str) -> tuple[float | None, float | None]:
    text = strip_html(s)
    m = re.match(r"₹\s*(-?[\d.,]+)\s*\(\s*(-?[\d.]+)%\)", text)
    if not m:
        return None, None
    return float(m.group(1).replace(",", "")), float(m.group(2))


def parse_day_month(s: str, today: date) -> date | None:
    m = _DAY_MONTH.match(strip_html(s or ""))
    if not m or m.group(2).lower() not in _MONTHS:
        return None
    day, month = int(m.group(1)), _MONTHS[m.group(2).lower()]
    candidates = []
    for year in (today.year - 1, today.year, today.year + 1):
        try:
            candidates.append(date(year, month, day))
        except ValueError:
            pass
    return min(candidates, key=lambda d: abs((d - today).days)) if candidates else None


_LIVE_KEYS = ("~ipo_name", "~IPO_Category", "~ipo_status1", "Open", "Close", "Price (₹)", "Lot", "GMP")
_FIRST_LINK = re.compile(r"<a\b[^>]*>(.*?)</a>", re.S)


def _company_name(cell: str) -> str:
    m = _FIRST_LINK.search(cell or "")
    return strip_html(m.group(1) if m else cell)


def parse_live_rows(rows: list[dict], today: date) -> list[Ipo]:
    ipos = []
    for r in rows:
        missing = [k for k in _LIVE_KEYS if k not in r]
        if missing:
            raise KeyError(missing[0])
        gmp, gmp_pct = parse_gmp_field(r["GMP"])
        lot = to_float(r["Lot"])
        ipos.append(Ipo(
            name=strip_html(r["~ipo_name"]),
            category=strip_html(r["~IPO_Category"]),
            status=strip_html(r["~ipo_status1"]),
            open_date=parse_day_month(r["Open"], today),
            close_date=parse_day_month(r["Close"], today),
            price=to_float(r["Price (₹)"]),
            lot=int(lot) if lot is not None else None,
            gmp=gmp,
            gmp_pct=gmp_pct,
        ))
    return ipos


def _require(rows: list[dict], keys: tuple[str, ...]) -> None:
    for r in rows:
        missing = [k for k in keys if k not in r]
        if missing:
            raise KeyError(missing[0])


_SUB_KEYS = ("Company", "QIB (x)", "Total (x)", "~Issue_Close_Date")


def _find(ipo: Ipo, sub_rows: list[dict]) -> dict | None:
    """Match on the same close date: exact name first, else the one name that is a word-prefix of the other.
    Without a close date only an exact name match counts, so an old IPO's numbers are never attached."""
    key = normalise_name(ipo.name)
    words = key.split()
    named = [(normalise_name(_company_name(r["Company"])), r) for r in sub_rows]
    if ipo.close_date is None:
        exact = [r for name, r in named if name == key]
        return exact[0] if len(exact) == 1 else None
    same_day = [(name, r) for name, r in named if str(r["~Issue_Close_Date"])[:10] == ipo.close_date.isoformat()]
    exact = [r for name, r in same_day if name == key]
    if exact:
        return exact[0]
    if not words:
        return None
    hits = [r for name, r in same_day
            if (n := name.split()) and (n[:len(words)] == words or words[:len(n)] == n)]
    return hits[0] if len(hits) == 1 else None


def merge_subscription(ipos: list[Ipo], sub_rows: list[dict]) -> list[Ipo]:
    _require(sub_rows, _SUB_KEYS)
    for ipo in ipos:
        r = _find(ipo, sub_rows)
        if r is None:
            continue
        ipo.qib = to_float(r.get("QIB (x)"))
        ipo.nii = to_float(r.get("NII (x)"))
        ipo.retail = to_float(r.get("Retail (x)"))
        ipo.total = to_float(r.get("Total (x)"))
    return ipos


def join_listed(sub_rows: list[dict], listing_rows: list[dict]) -> list[ListedIpo]:
    _require(sub_rows, _SUB_KEYS + ("~id",))
    _require(listing_rows, ("~id", "Listing Day Gain (%)"))
    gains = {r["~id"]: to_float(r["Listing Day Gain (%)"]) for r in listing_rows}
    out = []
    for r in sub_rows:
        gain = gains.get(r["~id"])
        qib, total = to_float(r.get("QIB (x)")), to_float(r.get("Total (x)"))
        if gain is None or qib is None or total is None:
            continue
        out.append(ListedIpo(
            id=int(r["~id"]),
            name=_company_name(r.get("Company", "")),
            close_date=date.fromisoformat(r["~Issue_Close_Date"][:10]),
            qib=qib,
            total=total,
            retail=to_float(r.get("Retail (x)")),
            gain=gain,
        ))
    return out

"""Clean the raw rows that the IPO websites return and turn them into models."""
import html
import re
from datetime import date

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

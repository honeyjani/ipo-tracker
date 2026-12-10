from dataclasses import dataclass
from datetime import date


@dataclass
class Ipo:
    name: str
    category: str  # "IPO" or "SME"
    status: str  # U, O, CT, C, LP, LN
    open_date: date | None
    close_date: date | None
    price: float | None
    lot: int | None
    gmp: float | None
    gmp_pct: float | None
    qib: float | None = None
    nii: float | None = None
    retail: float | None = None
    total: float | None = None


@dataclass
class ListedIpo:
    id: int
    name: str
    close_date: date
    qib: float
    total: float
    retail: float | None
    gain: float


@dataclass
class Verdict:
    label: str  # green, leaning_green, yellow, red, wait, none
    final: bool
    reason: str
    as_of: str | None = None
    why: str = ""  # the explanation without the numbers, for compact layouts


@dataclass
class Stats:
    n: int
    profit: int
    avg_gain: float
    worst: float

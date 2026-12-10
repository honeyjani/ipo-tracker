"""Local archive of listed IPOs (data/history.csv) and the track-record numbers."""
import csv
from datetime import date
from pathlib import Path

from .models import ListedIpo, Stats
from .parse import _company_name, to_float
from .verdict import rule

SEED_CSV = Path(__file__).parent.parent / "tests/fixtures/backtest_2026.csv"
_FIELDS = ["id", "name", "close_date", "qib", "total", "retail", "gain"]


def _read_seed(seed_csv: Path) -> list[ListedIpo]:
    rows = []
    with open(seed_csv, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            rows.append(ListedIpo(
                id=int(r["id"]),
                name=_company_name(r["Company"]),
                close_date=date.fromisoformat(r["~Issue_Close_Date"][:10]),
                qib=float(r["QIB (x)"]),
                total=float(r["Total (x)"]),
                retail=to_float(r["Retail (x)"]),
                gain=float(r["gain"]),
            ))
    return rows


def _read(path: Path) -> list[ListedIpo]:
    with open(path, newline="", encoding="utf-8") as f:
        return [ListedIpo(
            id=int(r["id"]),
            name=r["name"],
            close_date=date.fromisoformat(r["close_date"]),
            qib=float(r["qib"]),
            total=float(r["total"]),
            retail=to_float(r["retail"]),
            gain=float(r["gain"]),
        ) for r in csv.DictReader(f)]


def update_history(path: Path, new: list[ListedIpo], seed_csv: Path = SEED_CSV) -> list[ListedIpo]:
    existing = _read(path) if path.exists() else _read_seed(seed_csv)
    merged = {r.id: r for r in existing}
    for r in new:
        merged[r.id] = r
    rows = sorted(merged.values(), key=lambda r: (r.close_date, r.id), reverse=True)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=_FIELDS)
        w.writeheader()
        for r in rows:
            w.writerow({"id": r.id, "name": r.name, "close_date": r.close_date.isoformat(), "qib": r.qib,
                        "total": r.total, "retail": "" if r.retail is None else r.retail, "gain": r.gain})
    return rows


def summarise(rows: list[ListedIpo]) -> dict[str, Stats]:
    out = {}
    for label in ("green", "yellow", "red"):
        gains = [r.gain for r in rows if rule(r.qib, r.total) == label]
        if gains:
            out[label] = Stats(len(gains), sum(g > 0 for g in gains), sum(gains) / len(gains), min(gains))
    return out

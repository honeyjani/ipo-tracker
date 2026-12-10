"""The three unofficial JSON endpoints. One request each per run."""
from datetime import date

import requests


class DataUnavailable(Exception):
    pass


CHITTORGARH = "https://www.chittorgarh.com/"
INVESTORGAIN = "https://www.investorgain.com/"


def financial_year(d: date) -> str:
    start = d.year if d.month >= 4 else d.year - 1
    return f"{start}-{(start + 1) % 100:02d}"


def _get(source: str, url: str, referer: str) -> list[dict]:
    try:
        r = requests.get(url, headers={"User-Agent": "Mozilla/5.0", "Referer": referer}, timeout=20)
    except requests.RequestException as e:
        raise DataUnavailable(f"{source}: could not connect ({e.__class__.__name__})") from e
    if r.status_code != 200:
        raise DataUnavailable(f"{source}: website returned status {r.status_code}")
    try:
        data = r.json()
    except ValueError as e:
        raise DataUnavailable(f"{source}: unexpected data format") from e
    if not isinstance(data, dict) or data.get("msg") != 1 or not isinstance(data.get("reportTableData"), list):
        raise DataUnavailable(f"{source}: unexpected data format")
    return data["reportTableData"]


def _segment(d: date) -> str:
    return f"{d.month}/{d.year}/{financial_year(d)}"


def fetch_live(today: date) -> list[dict]:
    def one(d: date) -> list[dict]:
        url = f"https://webnodejs.investorgain.com/cloud/v2/report/data-read/331/1/{_segment(d)}/0/all?search=&v=12-49"
        return _get("Live IPO list", url, INVESTORGAIN)
    rows = one(today)
    if today.month == 1:
        rows = rows + one(date(today.year - 1, 12, 1))
    return rows


def fetch_subscription(today: date) -> list[dict]:
    url = f"https://webnodejs.chittorgarh.com/cloud/report/data-read/21/1/{_segment(today)}/0/mainboard/0?search=&v=11-02"
    return _get("Subscription numbers", url, CHITTORGARH)


def fetch_listings(today: date) -> list[dict]:
    url = f"https://webnodejs.chittorgarh.com/cloud/report/data-read/236/1/{_segment(today)}/0/mainboard/0?search=&v=23-45"
    return _get("Listing results", url, CHITTORGARH)

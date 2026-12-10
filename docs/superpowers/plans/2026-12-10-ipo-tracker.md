# IPO Tracker Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A one-command Python tool that fetches current Indian mainboard IPOs, gives each a green/yellow/red "apply?" verdict using the backtested subscription rule, and writes a plain-language HTML page with a track record.

**Architecture:** Small package `ipotracker/` with one module per job: fetch (HTTP), parse (clean and join raw rows), verdict (rule and wording), history (local CSV archive and track-record stats), report (HTML). `ipo.py` runs them in order, writes `ipo_report.html`, and opens it in the browser.

**Tech Stack:** Python 3.10, standard library + `requests`; pytest 9 for tests.

**Spec:** `docs/superpowers/specs/2026-12-10-ipo-tracker-design.md`

## Global Constraints

- Python 3.10; dependencies: standard library + `requests` only (pytest for tests only).
- Verdict rule, exactly: Green = QIB ≥ 20× **and** Total ≥ 10×; Red = QIB < 2× **or** Total < 2×; Yellow = everything else. GMP never affects the verdict.
- No green/red before the last day: show "Wait, decide on the last day". On the last day, show a provisional verdict "provisional, as of HH:MM". Before 12:00 on the last day, green shows as "leaning green, check again later". Once the IPO has closed, the verdict is final.
- SME IPOs are listed with "SME: higher risk, not analysed" and get no verdict.
- One request per endpoint per run (3 in total). In January, also one extra request for the previous year's live list.
- Requests send `User-Agent: Mozilla/5.0` and a `Referer` of the matching site (`https://www.chittorgarh.com/` or `https://www.investorgain.com/`).
- If a source fails or its rows lack expected keys, the page says "data unavailable" for what depends on it. It never shows stale or empty verdicts as current.
- Page shows the fetch time and the line "This is not financial advice."
- "Profit" = listing-day gain > 0%.
- Tests make no live network calls; they use `tests/fixtures/`.

## Review Focus

1. **A data source is down or has changed shape.** A banner names the source, and no verdicts are shown from missing data. → test in Task 6 (`test_main_live_source_down_shows_banner_not_verdicts`).
2. **An open IPO in the live list isn't found in the subscription data** (name mismatch). It shows "Subscription numbers not found" with label `wait`, never red. → test in Task 3 (`test_missing_subscription_is_wait_not_red`).
3. **An IPO opens in December and closes in January.** The close date gets the right year. → test in Task 1 (`test_parse_day_month_crosses_year`).
4. **Price, lot or GMP is missing** (`""`, `--`, `-`). These show as "—" without crashing, and the lot cost is `None`. → tests in Task 1 (`test_to_float_blanks`) and Task 5 (`test_render_handles_missing_numbers`).
5. **The tool runs after 17:00 on the last day while the status is still `O`/`CT`.** The verdict is final, not "provisional". → test in Task 3 (`test_after_close_time_on_last_day_is_final`).

---

## File Structure

```
ipo.py                      # entry point: python3 ipo.py [--no-open]
ipotracker/__init__.py
ipotracker/models.py        # dataclasses Ipo, ListedIpo, Verdict, Stats
ipotracker/parse.py         # HTML/number cleaning, row → model, joins
ipotracker/verdict.py       # rule, verdict_for, allotment_text, lot_cost
ipotracker/history.py       # data/history.csv archive, summarise
ipotracker/fetch.py         # the 3 HTTP endpoints, DataUnavailable
ipotracker/report.py        # HTML page
tests/test_parse.py  tests/test_verdict.py  tests/test_history.py
tests/test_fetch.py  tests/test_report.py   tests/test_main.py
tests/fixtures/             # already present: r21_2026.json, r236_2026.json,
                            # gmp_live_2026-12-10.json, backtest_2026.csv
data/history.csv            # created at runtime (git-ignored)
```

---

### Task 1: Project setup, models and cleaning helpers

**Files:**
- Create: `ipotracker/__init__.py`, `ipotracker/models.py`, `ipotracker/parse.py`, `tests/test_parse.py`, `.gitignore`, `pytest.ini`

**Interfaces:**
- Produces (`models.py`, all `@dataclass`):
  - `Ipo(name: str, category: str, status: str, open_date: date|None, close_date: date|None, price: float|None, lot: int|None, gmp: float|None, gmp_pct: float|None, qib: float|None=None, nii: float|None=None, retail: float|None=None, total: float|None=None)`. `category` is `"IPO"` or `"SME"`. `status` is one of `U, O, CT, C, LP, LN`.
  - `ListedIpo(id: int, name: str, close_date: date, qib: float, total: float, retail: float|None, gain: float)`
  - `Verdict(label: str, final: bool, reason: str, as_of: str|None=None)`. `label` is one of `green, leaning_green, yellow, red, wait, none`.
  - `Stats(n: int, profit: int, avg_gain: float, worst: float)`
- Produces (`parse.py`): `strip_html(s: str) -> str`, `to_float(s) -> float|None`, `normalise_name(s: str) -> str`, `parse_gmp_field(s: str) -> tuple[float|None, float|None]`, `parse_day_month(s: str, today: date) -> date|None`

- [ ] **Step 1: Initialise.** Run `git init` in `/home/honey/ip`. Create `.gitignore` with `data/`, `ipo_report.html`, `__pycache__/`, `.pytest_cache/`. Create `pytest.ini` with `[pytest]\ntestpaths = tests`.

- [ ] **Step 2: Write failing tests** in `tests/test_parse.py`:

```python
from datetime import date
from ipotracker.parse import strip_html, to_float, normalise_name, parse_gmp_field, parse_day_month

def test_strip_html():
    assert strip_html('<a href="x">Lalbaba Engineering Ltd.</a> <span>O</span>') == "Lalbaba Engineering Ltd. O"

def test_to_float_values():
    assert to_float("0.16x") == 0.16
    assert to_float("2,59,831") == 259831.0
    assert to_float("&#8377;3000.00 Cr") == 3000.0
    assert to_float(23.19) == 23.19

def test_to_float_blanks():
    for v in ["", "--", "-", None, "&#8377;<b>--</b>"]:
        assert to_float(v) is None

def test_normalise_name():
    assert normalise_name("Mehta Hitech Industries Ltd.") == "mehta hitech industries"
    assert normalise_name("Lalbaba Engineering Limited") == "lalbaba engineering"

def test_parse_gmp_field():
    s = '&#8377;72 (17.06%)<br><small><b>29 ↓ / 72 ↑</b></small>'
    assert parse_gmp_field(s) == (72.0, 17.06)
    assert parse_gmp_field('&#8377;<b>--</b> (-%)<br>') == (None, None)

def test_parse_day_month_same_year():
    assert parse_day_month('10-Dec<br><small><b>GMP: 72</b></small>', date(2026, 12, 10)) == date(2026, 12, 10)
    assert parse_day_month("", date(2026, 12, 10)) is None

def test_parse_day_month_crosses_year():
    assert parse_day_month("2-Jan", date(2026, 12, 30)) == date(2027, 1, 2)
    assert parse_day_month("29-Dec", date(2027, 1, 3)) == date(2026, 12, 29)
```

- [ ] **Step 3: Run** `python3 -m pytest tests/test_parse.py -v`. Expected: FAIL (ImportError).

- [ ] **Step 4: Implement** the models and the five helpers.
  - `strip_html`: remove tags, unescape entities (`html.unescape`), collapse whitespace.
  - `to_float`: numbers pass through. For strings, take the first `-?\d[\d,]*\.?\d*` after `strip_html`, remove commas, else `None`.
  - `normalise_name`: lower case, drop punctuation, drop trailing tokens `ltd`, `limited`.
  - `parse_day_month`: read the leading `D-Mon` from the stripped text, then pick the year from `today.year - 1`, `today.year` and `today.year + 1` whose date is closest to `today`.

- [ ] **Step 5: Run** `python3 -m pytest tests/test_parse.py -v`. Expected: 7 passed.

- [ ] **Step 6: Commit.** `git add -A && git commit -m "feat: models and parsing helpers"`

---

### Task 2: Turn raw rows into models and join them

**Files:**
- Modify: `ipotracker/parse.py`
- Test: `tests/test_parse.py`

**Interfaces:**
- Consumes: Task 1 helpers and models.
- Produces:
  - `parse_live_rows(rows: list[dict], today: date) -> list[Ipo]`: from investorgain report 331. Keys: `~ipo_name`, `~IPO_Category`, `~ipo_status1`, `Open`, `Close`, `Price (₹)`, `Lot`, `GMP`. Raises `KeyError` if a row lacks any of these.
  - `merge_subscription(ipos: list[Ipo], sub_rows: list[dict]) -> list[Ipo]`: fills `qib/nii/retail/total` from chittorgarh report 21 (`Company`, `QIB (x)`, `NII (x)`, `Retail (x)`, `Total (x)`), matching `normalise_name(strip_html(Company))`. The `Company` cell has a trailing status badge, so match on the text of the first `<a>` element. Unmatched IPOs keep `None`.
  - `join_listed(sub_rows: list[dict], listing_rows: list[dict]) -> list[ListedIpo]`: joins report 21 and report 236 on `~id` and keeps rows where both `Listing Day Gain (%)` and `QIB (x)` are numbers. `close_date` comes from `~Issue_Close_Date` (ISO).

- [ ] **Step 1: Write failing tests:**

```python
import json
from pathlib import Path
F = Path(__file__).parent / "fixtures"
def load(n): return json.loads((F / n).read_text())["reportTableData"]

def test_parse_live_rows_fixture():
    ipos = parse_live_rows(load("gmp_live_2026-12-10.json"), date(2026, 12, 10))
    lal = next(i for i in ipos if i.name == "Lalbaba Engineering")
    assert (lal.category, lal.status, lal.price, lal.lot) == ("IPO", "O", 422.0, 35)
    assert lal.close_date == date(2026, 12, 14) and lal.gmp == 72.0

def test_merge_subscription_fixture():
    ipos = merge_subscription(parse_live_rows(load("gmp_live_2026-12-10.json"), date(2026, 12, 10)), load("r21_2026.json"))
    lal = next(i for i in ipos if i.name == "Lalbaba Engineering")
    assert lal.qib == 0 and lal.total is not None

def test_join_listed_reproduces_backtest_count():
    assert len(join_listed(load("r21_2026.json"), load("r236_2026.json"))) == 114
```

- [ ] **Step 2: Run** `python3 -m pytest tests/test_parse.py -v`. Expected: the 3 new tests FAIL.
- [ ] **Step 3: Implement** the three functions as specified in Interfaces.
- [ ] **Step 4: Run** `python3 -m pytest tests/test_parse.py -v`. Expected: 10 passed. If the merge test fails because the `Lalbaba` values in the fixture differ, use the value in `r21_2026.json`, not the test's guess, and fix the assertion.
- [ ] **Step 5: Commit.** `git commit -am "feat: parse and join IPO rows"`

---

### Task 3: Verdict rule and wording

**Files:**
- Create: `ipotracker/verdict.py`, `tests/test_verdict.py`

**Interfaces:**
- Consumes: `Ipo`, `Verdict`, `Stats`, `join_listed`.
- Produces:
  - Constants `QIB_GREEN = 20`, `TOTAL_GREEN = 10`, `RED_BELOW = 2`, `CLOSE_TIME = time(17, 0)`, `EARLY_CUTOFF = time(12, 0)`.
  - `rule(qib: float, total: float) -> str` returning `"green" | "yellow" | "red"`.
  - `verdict_for(ipo: Ipo, now: datetime, stats: dict[str, Stats] | None = None) -> Verdict`
  - `allotment_text(retail: float | None) -> str`
  - `lot_cost(price: float | None, lot: int | None) -> float | None`

`verdict_for` decision order:
1. `category == "SME"` → `none`, reason `"SME: higher risk, not analysed"`.
2. Status `U`, or the last day hasn't arrived yet (`close_date > now.date()`) → `wait`, reason `"Wait, decide on the last day (<close date as '14 Dec'>)"`.
3. `qib` or `total` is `None` → `wait`, reason `"Subscription numbers not found"`.
4. Closed (status `C`, or `close_date < now.date()`, or (`close_date == now.date()` and `now.time() >= CLOSE_TIME`)) → `rule(...)` with `final=True`.
5. Otherwise it's the last day before 17:00 → `rule(...)` with `final=False` and `as_of=now.strftime("%H:%M")`. Green before `EARLY_CUTOFF` becomes `leaning_green`.

The reason must quote the QIB and Total numbers (one decimal place under 10×, else a whole number) and, when `stats` has the label, the share that listed in profit, e.g. `"Big institutions bid 64x their share, total 120x. This year 50 of 55 such IPOs listed in profit."`. Exact wording is left to the builder; it must stay plain language with no jargon beyond "big institutions".

- [ ] **Step 1: Write failing tests:**

```python
from datetime import date, datetime
from ipotracker.models import Ipo, Stats
from ipotracker.verdict import rule, verdict_for, allotment_text, lot_cost

def mk(**kw):
    base = dict(name="X", category="IPO", status="O", open_date=date(2026,12,8), close_date=date(2026,12,10),
                price=100.0, lot=150, gmp=None, gmp_pct=None, qib=30.0, nii=5.0, retail=12.0, total=15.0)
    base.update(kw); return Ipo(**base)

def test_rule_boundaries():
    assert rule(20, 10) == "green"
    assert rule(19.9, 50) == "yellow"
    assert rule(1.99, 50) == "red" and rule(50, 1.99) == "red"
    assert rule(2, 2) == "yellow"

def test_rule_reproduces_backtest():
    from tests.test_parse import load
    from ipotracker.parse import join_listed
    from collections import Counter
    c = Counter(rule(x.qib, x.total) for x in join_listed(load("r21_2026.json"), load("r236_2026.json")))
    assert c == {"green": 55, "yellow": 29, "red": 30}

def test_sme_gets_no_verdict():
    assert verdict_for(mk(category="SME"), datetime(2026,12,10,15)).label == "none"

def test_before_last_day_waits():
    v = verdict_for(mk(close_date=date(2026,12,14)), datetime(2026,12,10,15))
    assert v.label == "wait" and "14 Dec" in v.reason

def test_last_day_afternoon_is_provisional():
    v = verdict_for(mk(), datetime(2026,12,10,15,5))
    assert (v.label, v.final, v.as_of) == ("green", False, "15:05")

def test_last_day_morning_green_is_leaning():
    assert verdict_for(mk(), datetime(2026,12,10,11,0)).label == "leaning_green"

def test_after_close_time_on_last_day_is_final():
    v = verdict_for(mk(status="CT", qib=1.0), datetime(2026,12,10,18,0))
    assert (v.label, v.final) == ("red", True)

def test_missing_subscription_is_wait_not_red():
    v = verdict_for(mk(qib=None, total=None), datetime(2026,12,10,15))
    assert v.label == "wait" and "not found" in v.reason

def test_reason_quotes_numbers_and_stats():
    v = verdict_for(mk(qib=64.0, total=120.0), datetime(2026,12,10,15), {"green": Stats(55, 50, 30.9, -9.0)})
    assert "64x" in v.reason and "50 of 55" in v.reason

def test_allotment_text():
    assert allotment_text(28.4) == "about 1 in 28"
    assert allotment_text(0.8) == "very likely"
    assert allotment_text(None) == "unknown"

def test_lot_cost():
    assert lot_cost(422.0, 35) == 14770.0 and lot_cost(None, 35) is None
```

Add an empty `tests/__init__.py` so `from tests.test_parse import load` works.

- [ ] **Step 2: Run** `python3 -m pytest tests/test_verdict.py -v`. Expected: FAIL (ImportError).
- [ ] **Step 3: Implement** `verdict.py` per Interfaces.
- [ ] **Step 4: Run** `python3 -m pytest -v`. Expected: all pass, including `test_rule_reproduces_backtest`.
- [ ] **Step 5: Commit.** `git add -A && git commit -m "feat: verdict rule and wording"`

---

### Task 4: History archive and track record

**Files:**
- Create: `ipotracker/history.py`, `tests/test_history.py`

**Interfaces:**
- Consumes: `ListedIpo`, `Stats`, `rule`.
- Produces:
  - `SEED_CSV = Path(__file__).parent.parent / "tests/fixtures/backtest_2026.csv"`
  - `update_history(path: Path, new: list[ListedIpo], seed_csv: Path = SEED_CSV) -> list[ListedIpo]`. If `path` is missing, seed it from `seed_csv`. Columns used: `id`, `Company` (HTML, use `strip_html` of the first `<a>`), `~Issue_Close_Date`, `QIB (x)`, `Total (x)`, `Retail (x)`, `gain`. Then add the `new` rows, de-duplicate on `id` (newest wins), write `path` with columns `id,name,close_date,qib,total,retail,gain`, and return all rows sorted by `close_date` descending. Use the `csv` module, not pandas.
  - `summarise(rows: list[ListedIpo]) -> dict[str, Stats]` keyed `green/yellow/red`, using `rule(qib, total)`.

- [ ] **Step 1: Write failing tests** (use pytest's `tmp_path`):

```python
def test_seed_then_summary_matches_backtest(tmp_path):
    rows = update_history(tmp_path / "h.csv", [])
    s = summarise(rows)
    assert len(rows) == 114
    assert (s["green"].n, s["green"].profit) == (55, 50)
    assert (s["yellow"].n, s["red"].n) == (29, 30)
    assert round(s["green"].avg_gain, 1) == 30.9 and round(s["green"].worst, 1) == -9.0

def test_new_rows_dedupe(tmp_path):
    p = tmp_path / "h.csv"
    first = update_history(p, [])
    again = update_history(p, [ListedIpo(first[0].id, "Renamed", first[0].close_date, 1.0, 1.0, None, -5.0)])
    assert len(again) == 114
    assert next(r for r in again if r.id == first[0].id).name == "Renamed"
```

- [ ] **Step 2: Run** `python3 -m pytest tests/test_history.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement** `history.py`. Create the parent folder of `path` if it doesn't exist.
- [ ] **Step 4: Run** `python3 -m pytest -v`. Expected: all pass.
- [ ] **Step 5: Commit.** `git add -A && git commit -m "feat: history archive and track record"`

---

### Task 5: HTML report

**Files:**
- Create: `ipotracker/report.py`, `tests/test_report.py`

**Interfaces:**
- Consumes: `Ipo`, `Verdict`, `Stats`, `ListedIpo`, `allotment_text`, `lot_cost`, `rule`.
- Produces: `render(items: list[tuple[Ipo, Verdict]] | None, history: list[ListedIpo], stats: dict[str, Stats], now: datetime, errors: list[str]) -> str`. `items=None` means the live data is unavailable.

The page is one self-contained HTML document with inline CSS, no JavaScript, and readable at laptop width. Order:
1. Header with "data as of DD Mon, HH:MM" and "This is not financial advice."
2. `errors`, each shown as a visible red banner.
3. Mainboard sections: **Last day today**, **Open**, **Upcoming**, **Closed, waiting to list**. Each IPO card shows the verdict badge (🟢 Apply / 🟢 Leaning green / 🟡 Your call / 🔴 Skip / ⏳ Wait), "provisional, as of HH:MM" or "final", the reason, the money for one lot (₹ with Indian grouping, e.g. ₹14,770), the allotment text, and GMP as "GMP ₹72 (+17.1%) — early hint, not part of the verdict". Missing values show as "—". If `items is None`, replace these sections with "Live IPO data unavailable, so no verdicts are shown."
4. **SME IPOs (not analysed)**: names and dates only.
5. **How its calls have done**: the three `Stats` lines ("🟢 50 of 55 listed in profit, average +30.9%, worst −9.0%"), then a table of the 30 most recent `history` rows: name, close date, verdict, listing gain, ✓/✗.
6. **How to read this**: plain-language explanations of QIB ("big institutions such as mutual funds"), total subscription, GMP and the allotment lottery. **Tips**: apply from family members' own accounts, the shareholder quota, bid at cut-off price, apply for one lot, check around 3 pm on the last day, apply by 3:30–4 pm and approve the UPI request immediately (cut-off about 5 pm).

Listed statuses (`LP`, `LN`) don't appear in live sections. Escape all names with `html.escape`.

- [ ] **Step 1: Write failing tests:**

```python
def test_render_sections_and_disclaimer(): ...
    # build 3 items: last-day green (provisional 15:05), open wait, SME none
    # assert "Last day today" in html and "provisional, as of 15:05" in html
    # assert "₹14,770" in html and "about 1 in 28" in html
    # assert "This is not financial advice." in html and "SME" in html

def test_render_handles_missing_numbers():
    # Ipo with price=None, lot=None, gmp=None, retail=None renders without error, contains "—"

def test_render_live_unavailable():
    html = render(None, [], {}, datetime(2026,12,10,15), ["Live IPO list: timeout"])
    assert "Live IPO data unavailable" in html and "Live IPO list: timeout" in html and "🟢 Apply" not in html

def test_render_escapes_names():
    # Ipo name "<b>A&B</b>" appears as "&lt;b&gt;A&amp;B&lt;/b&gt;"
```

Write the bodies of the first two tests from the comments, using `mk()` from `tests/test_verdict.py`.

- [ ] **Step 2: Run** `python3 -m pytest tests/test_report.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement** `render`.
- [ ] **Step 4: Run** `python3 -m pytest -v`. Expected: all pass.
- [ ] **Step 5: Commit.** `git add -A && git commit -m "feat: HTML report"`

---

### Task 6: Fetching and the `ipo.py` command

**Files:**
- Create: `ipotracker/fetch.py`, `ipo.py`, `tests/test_fetch.py`, `tests/test_main.py`

**Interfaces:**
- Produces (`fetch.py`):
  - `class DataUnavailable(Exception)`
  - `financial_year(d: date) -> str`. Indian financial year: `"2026-27"` for 2026-04-01..2027-03-31.
  - `fetch_live(today: date) -> list[dict]`: `https://webnodejs.investorgain.com/cloud/v2/report/data-read/331/1/{month}/{year}/{fy}/0/all?search=&v=12-49`. In January, also fetch December of the previous year and concatenate.
  - `fetch_subscription(today: date) -> list[dict]`: `https://webnodejs.chittorgarh.com/cloud/report/data-read/21/1/{month}/{year}/{fy}/0/mainboard/0?search=&v=11-02`
  - `fetch_listings(today: date) -> list[dict]`: `https://webnodejs.chittorgarh.com/cloud/report/data-read/236/1/{month}/{year}/{fy}/0/mainboard/0?search=&v=23-45`
  - All use `requests.get(url, headers=..., timeout=20)` and return `json["reportTableData"]`. Raise `DataUnavailable("<source name>: <reason>")` on a network error, a non-200 status, `msg != 1`, or a missing key.
- Produces (`ipo.py`): `main(argv: list[str] | None = None, now: datetime | None = None, out: Path = Path(__file__).parent / "ipo_report.html", history_path: Path = Path(__file__).parent / "data/history.csv") -> Path`. It:
  1. fetches the 3 sources, each in its own `try`, collecting the `DataUnavailable` messages (and `KeyError` from parsing, as `"<source>: unexpected data format"`);
  2. parses the live list and merges subscription (if subscription failed, every IPO keeps `None` numbers, so it's `wait`);
  3. joins and updates history (if listings failed, uses the existing archive);
  4. computes stats and verdicts;
  5. writes the page;
  6. opens it with `webbrowser.open` unless `--no-open` is given;
  7. prints the path.

- [ ] **Step 1: Write failing tests:**

```python
# tests/test_fetch.py — monkeypatch requests.get with a fake returning (status, json)
def test_financial_year():
    assert financial_year(date(2026,12,10)) == "2026-27" and financial_year(date(2027,3,31)) == "2026-27"
    assert financial_year(date(2027,4,1)) == "2027-28"
def test_fetch_subscription_builds_url_and_returns_rows(monkeypatch): ...   # assert "/21/1/12/2026/2026-27/0/mainboard/0" in called url; rows returned
def test_fetch_raises_on_msg_minus_one(monkeypatch): ...                    # {"msg":-1,"error":"x"} → DataUnavailable
def test_fetch_raises_on_network_error(monkeypatch): ...                    # requests.ConnectionError → DataUnavailable
def test_fetch_live_january_fetches_previous_year(monkeypatch): ...        # today=2027-01-05 → 2 calls, second has "/12/2026/"

# tests/test_main.py — monkeypatch the three fetch functions to return fixtures
def test_main_writes_page_from_fixtures(tmp_path, monkeypatch):
    # now=datetime(2026,12,10,15,0); out=tmp_path/"r.html"; history_path=tmp_path/"h.csv"
    # assert "Mehta Hitech" in html and "Last day today" in html and (tmp_path/"h.csv").exists()
def test_main_live_source_down_shows_banner_not_verdicts(tmp_path, monkeypatch):
    # fetch_live raises DataUnavailable("Live IPO list: timeout")
    # assert "Live IPO list: timeout" in html and "Live IPO data unavailable" in html
```

Write the elided bodies from the comments.

- [ ] **Step 2: Run** `python3 -m pytest tests/test_fetch.py tests/test_main.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement** `fetch.py` and `ipo.py`.
- [ ] **Step 4: Run** `python3 -m pytest -v`. Expected: all pass.
- [ ] **Step 5: Live smoke run.** `python3 ipo.py --no-open`. Expected: prints the path to `ipo_report.html`, no error banners, and the page lists today's open mainboard IPOs (on 2026-12-10: Mehta Hitech, Milestone Gears, InCred Holdings, Veritas Finance, Lalbaba Engineering, Social Worth Technologies). Open it and check by eye that every section in Task 5 is present.
- [ ] **Step 6: Commit.** `git add -A && git commit -m "feat: fetch live data and ipo.py command"`

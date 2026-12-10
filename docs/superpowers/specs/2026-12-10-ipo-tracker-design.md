# IPO Tracker — Design

Date: 2026-12-10
Status: approved by user 2026-12-10

## Why

The user is a beginner retail investor in India who applies for IPOs in the IPO section of the Groww app. They currently pick IPOs without a clear method. They want a tool that watches new IPOs and says in plain language whether to apply, with the aim of a profit on listing day.

A backtest on 114 mainboard IPOs listed in 2026 showed that subscription data predicts listing-day results well:

| Verdict | IPOs | Listed at a profit | Average listing gain | Worst |
|---|---|---|---|---|
| Green | 55 | 91% | +31% | −9% |
| Yellow | 29 | 59% | +1% | −29% |
| Red | 30 | 40% | −3% | −21% |
| All IPOs | 114 | 69% | +14% | −29% |

The user has also missed allotment in 2–3 IPOs. Allotment is a lottery, and the tool must make that clear so missing out isn't read as a wrong call.

## Goals

1. List the current mainboard IPOs: upcoming, open, and recently closed but not yet listed.
2. Give each one a verdict (green, yellow or red) using the rule tested in the backtest, with a one- or two-line plain-language reason.
3. Show the rough chance of allotment and the money needed for one lot.
4. Show an honest track record: the rule applied to this year's already-listed IPOs, compared with how they actually listed.
5. Teach as it goes: short plain-language explanations of QIB, GMP, subscription and allotment, written for a beginner.

## Non-goals

- Placing applications. Groww has no public API, so the user applies in the app.
- Advice on holding shares long term. The tool is about listing day only.
- Analysis of SME IPOs. They're listed, but marked "SME: higher risk, not analysed" with no verdict.
- Company fundamentals or financial-statement analysis.
- Phone alerts and hosting in the cloud. These are possible later, not now.

## Anti-goals (failure even if it works)

- Sounding certain. Every verdict is a probability based on history, and the page says so. A visible line says this is not financial advice.
- Giving a verdict too early. Before the last day, subscription numbers are incomplete. The tool must not show green or red from partial data as if it were final.
- Failing silently. If a data source breaks or changes shape, the page must say "data unavailable" instead of showing stale or empty verdicts as current.

## Constraints

- Runs on the user's Linux laptop with Python 3.10. `requests` is already installed. Keep dependencies to the standard library plus `requests`.
- Data comes from unofficial JSON endpoints used by public IPO websites (below). They can change without notice. Keep it to personal, low-volume use: one request per endpoint per run, three in total. For the current year, these endpoints return the whole year regardless of the month segment (checked 2026-12-10). In January, also fetch the previous year's live list once, so December IPOs that list in January aren't missed.
- The user is a beginner, so running it must take one command.

## Data sources (found and checked on 2026-12-10)

- **Live IPO list + GMP:** `https://webnodejs.investorgain.com/cloud/v2/report/data-read/331/1/{month}/{year}/{fy}/0/all?search=&v=12-49`
  Gives name, category (IPO or SME), status (U = upcoming, O = open, C = closed, CT = closing today, LP/LN = listed), open and close dates, price, lot size, GMP and GMP %, and live total subscription. The fields contain HTML, so strip tags.
- **Subscription by category (QIB / NII / Retail / Total):** `https://webnodejs.chittorgarh.com/cloud/report/data-read/21/1/{month}/{year}/{fy}/0/mainboard/0?search=&v=11-02`
  Works for the current year (all rows). Past years return only 5 rows.
- **Listing results (issue price, listing-day gain %):** `https://webnodejs.chittorgarh.com/cloud/report/data-read/236/1/{month}/{year}/{fy}/0/mainboard/0?search=&v=23-45`
- Send `User-Agent: Mozilla/5.0` and a `Referer` matching the site. The `v` value and the month/financial-year segments came from the sites' own pages. If they stop working, re-read them from the report page HTML.
- Join subscription and listing data on the shared `~id`. Join the investorgain list by company name, normalised: lower case, without "Ltd", "Limited" or punctuation.

## The verdict rule (as backtested, not tuned)

Applied only once the IPO is on its **last day or closed**:

- **Green, "Apply":** QIB ≥ 20× **and** Total ≥ 10×
- **Red, "Skip":** QIB < 2× **or** Total < 2×
- **Yellow, "Your call":** everything else

Before the last day: **"Wait, decide on the last day"**, with today's partial subscription and GMP shown as early hints, labelled as not yet reliable.

**On the last day itself (Claude's call):** the user must apply before bidding closes (retail UPI cut-off is about 5 pm), so final numbers never exist while they can still act. On the last day the tool shows a **provisional verdict** using the same rule on the latest numbers, labelled "provisional, as of HH:MM". It also advises checking after about 3 pm, when most institutional bids are in. Before 12 noon on the last day, green is downgraded to "leaning green, check again later". Red and yellow show as provisional. Once the IPO closes, the verdict becomes **final**.

Reasons are generated from the numbers, for example: "Big institutions bid 64× their share — historically 9 in 10 such IPOs listed in profit."

GMP is shown but is **not** part of the verdict, because it wasn't backtested.

## Other numbers shown

- **Money for one lot:** price × lot size.
- **Rough allotment chance:** about 1 in (retail subscription ×), shown as "about 1 in N". If retail is at or below 1×, show "very likely".
- **Track record:** a table of this year's listed mainboard IPOs with the verdict, actual listing gain and a tick or cross, plus the summary numbers for green, yellow and red. Verdicts here use final subscription data, so they match what the user would have seen at close. "Profit" means listing-day gain > 0%.
  - **Period (Claude's call):** the current calendar year from the API. The past years' endpoints return only 5 rows, so each run also appends listed IPOs to a local archive, `data/history.csv`, de-duplicated on `~id`. The track record reads from that archive, so it keeps growing past January. On first run, seed the archive from `tests/fixtures/backtest_2026.csv`.
  - **Check against the backtest:** `tests/fixtures/` holds the raw 2026 JSON (`r21_2026.json`, `r236_2026.json`) and the joined backtest result (`backtest_2026.csv`, 114 IPOs, with a `light` column). A test runs the tool's join and rule on the raw fixtures. It must give exactly 114 matched IPOs and 55 green / 29 yellow / 30 red.

## How it runs

`python3 ipo.py` fetches the data, writes `ipo_report.html` next to the script, and opens it in the browser. One HTML file with inline CSS and no JavaScript frameworks, readable on a laptop screen. The page shows the time the data was fetched.

Page order: (1) IPOs on their last day today, (2) other open IPOs, (3) upcoming, (4) closed and waiting to list, (5) track record, (6) "How to read this" explainer, plus tips for better allotment odds (family PANs, shareholder quota, cut-off price, one lot).

## Approaches considered

1. **Local Python script that writes an HTML page (chosen).** Simple and free, with nothing to host. The user runs it when they open Groww. Downside: laptop only, and they must remember to run it.
2. **A hosted web page that fetches data in the browser.** Would work on a phone, but the data sites block cross-site browser requests, so it needs a server or proxy. Too much setup for a first version.
3. **A scheduled cloud job with Telegram alerts.** Most convenient, but needs accounts, secrets and hosting. A good second step once the logic is proven.

The user said "anything is fine", so approach 1 is Claude's call. It keeps everything on the laptop and can be extended to 3 later.

## Left to the builder

- Code structure, the HTML/CSS look, name matching details, error handling style.
- Tests: unit tests for the verdict rule, allotment maths and name normalisation, using saved sample JSON. No live network calls in tests.

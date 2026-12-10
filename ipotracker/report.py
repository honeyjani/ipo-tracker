"""Build the self-contained HTML page."""
from datetime import datetime
from html import escape

from .models import Ipo, ListedIpo, Stats, Verdict
from .verdict import _x, allotment_text, lot_cost, rule

BADGES = {
    "green": ("🟢 Apply", "green"),
    "leaning_green": ("🟢 Leaning green", "green"),
    "yellow": ("🟡 Your call", "yellow"),
    "red": ("🔴 Skip", "red"),
    "wait": ("⏳ Wait", "wait"),
    "none": ("— Not analysed", "wait"),
}
LIGHT_ICON = {"green": "🟢", "yellow": "🟡", "red": "🔴"}

CSS = """
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%}
body{font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;margin:0;background:#f2f4f8;color:#1b2330;line-height:1.45;font-size:16px;overflow-wrap:anywhere}
header{position:sticky;top:0;z-index:5;background:#14213d;color:#fff;padding:12px 16px}
header h1{font-size:19px;margin:0}header p{color:#c9d3e6;font-size:13px;margin:2px 0 0}
main{max-width:560px;margin:0 auto;padding:8px 14px 40px}
h2{font-size:13px;margin:24px 2px 8px;color:#5b6573;text-transform:uppercase;letter-spacing:.06em}
.banner{background:#fde8e8;border:1px solid #f5b5b5;color:#8a1c1c;padding:12px 14px;border-radius:12px;margin:12px 0;font-weight:600}
.empty{color:#7a8492;font-size:14px;margin:4px 2px}
.card{background:#fff;border-radius:16px;padding:16px;margin:10px 0;box-shadow:0 1px 3px rgba(20,33,61,.08)}
.card .head{display:flex;justify-content:space-between;align-items:center;gap:10px}
.card .name{font-weight:700;font-size:19px;min-width:0}
.pill{flex:none;font-weight:700;font-size:14px;padding:5px 12px;border-radius:999px;color:#fff}
.pill.green{background:#1f9d55}.pill.yellow{background:#c98f00}.pill.red{background:#d64545}.pill.wait{background:#8a94a3}
.card.green{border-top:5px solid #1f9d55}.card.yellow{border-top:5px solid #c98f00}.card.red{border-top:5px solid #d64545}
.action{font-weight:600;margin:10px 0 12px;font-size:16px}
.chips{display:grid;grid-template-columns:repeat(3,1fr);gap:8px}
.chip{background:#f2f4f8;border-radius:12px;padding:8px 6px;text-align:center}
.chip b{display:block;font-size:18px}.chip small{color:#5b6573;font-size:12px}
.meta{display:flex;justify-content:space-between;flex-wrap:wrap;gap:4px 12px;font-size:14px;color:#39424e;margin-top:12px}
.why{font-size:14px;color:#39424e;margin:10px 0 0}
.when{font-size:12px;color:#7a8492;margin-top:8px}
.list{background:#fff;border-radius:16px;box-shadow:0 1px 3px rgba(20,33,61,.08);overflow:hidden}
.row{display:flex;justify-content:space-between;align-items:center;gap:10px;padding:12px 16px;border-bottom:1px solid #eef0f4}
.row:last-child{border-bottom:none}
.row .n{font-weight:600;min-width:0}.row .d{font-size:13px;color:#5b6573}
.row .r{flex:none;text-align:right;font-size:13px;color:#39424e}
.tiles{display:grid;grid-template-columns:repeat(3,1fr);gap:8px}
.tile{background:#fff;border-radius:14px;padding:10px 6px;text-align:center;box-shadow:0 1px 3px rgba(20,33,61,.08)}
.tile b{display:block;font-size:20px}.tile small{font-size:12px;color:#5b6573}
details{background:#fff;border-radius:14px;margin:10px 0;box-shadow:0 1px 3px rgba(20,33,61,.08)}
summary{cursor:pointer;padding:14px 16px;font-weight:600;list-style:none}
summary::-webkit-details-marker{display:none}summary::after{content:" ▾";color:#7a8492}
details[open] summary::after{content:" ▴"}
details>div{padding:0 16px 14px}
table{border-collapse:collapse;width:100%;font-size:14px}
th,td{border-bottom:1px solid #eef0f4;padding:8px 4px;text-align:left}th{font-size:12px;color:#5b6573;text-transform:uppercase}
dt{font-weight:700;margin-top:10px}dd{margin:2px 0 0;font-size:15px}
ul.tips{padding-left:20px;margin:0}ul.tips li{margin:6px 0}
"""


def rupees(v: float | None) -> str:
    if v is None:
        return "—"
    s = str(int(round(v)))
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        s = ",".join(parts + [tail])
    return "₹" + s


def _date(d) -> str:
    return f"{d.day} {d:%b}" if d else "—"


def _pct(v: float) -> str:
    return f"{'+' if v >= 0 else '−'}{abs(v):.1f}%"


ACTION = {
    "green": "Apply by 4 pm · 1 lot · cut-off price",
    "leaning_green": "Looking good, check again after 3 pm",
    "yellow": "Your call: modest, less certain gain",
    "red": "Don't apply",
}


def _chip(value: str, label: str) -> str:
    return f'<div class="chip"><b>{value}</b><small>{label}</small></div>'


def _x_or_dash(v: float | None) -> str:
    return _x(v) if v is not None else "—"


def _gmp(ipo: Ipo) -> str:
    return _pct(ipo.gmp_pct) if ipo.gmp_pct is not None else "—"


def _card(ipo: Ipo, v: Verdict) -> str:
    """Big card for an IPO you need to decide on now."""
    text, cls = BADGES.get(v.label, BADGES["wait"])
    action = ACTION.get(v.label, escape(v.reason))
    when = "final" if v.final else (f"provisional, as of {v.as_of}" if v.as_of else "")
    gmp_full = f"GMP ₹{ipo.gmp:g} ({_pct(ipo.gmp_pct)})" if ipo.gmp is not None and ipo.gmp_pct is not None else "GMP —"
    return f"""<div class="card {cls}">
<div class="head"><span class="name">{escape(ipo.name)}</span><span class="pill {cls}">{text}</span></div>
<p class="action">{action}</p>
<div class="chips">{_chip(_x_or_dash(ipo.qib), "Big institutions")}{_chip(_x_or_dash(ipo.total), "Total")}{_chip(_gmp(ipo), "GMP (hint)")}</div>
<div class="meta"><span>💰 1 lot: {rupees(lot_cost(ipo.price, ipo.lot))}</span><span>🎟 Allotment chance: {allotment_text(ipo.retail)}</span></div>
<p class="why">{escape(v.why or v.reason)}</p>
<p class="when">{when}{" · " if when else ""}{gmp_full} is an early hint, not part of the verdict.</p>
</div>"""


def _row(name: str, detail: str, right: str = "") -> str:
    return f'<div class="row"><div><div class="n">{escape(name)}</div><div class="d">{detail}</div></div><div class="r">{right}</div></div>'


def _list(rows: list[str], empty: str) -> str:
    return f'<div class="list">{"".join(rows)}</div>' if rows else f'<p class="empty">{empty}</p>'


def _live_sections(items: list[tuple[Ipo, Verdict]], now: datetime) -> str:
    today = now.date()
    last, open_, upcoming, closed, sme = [], [], [], [], []
    for ipo, v in items:
        if ipo.status in ("LP", "LN"):
            continue
        if ipo.category == "SME":
            sme.append(_row(ipo.name, f"{_date(ipo.open_date)} – {_date(ipo.close_date)}"))
        elif ipo.close_date == today and ipo.status != "C":
            last.append(_card(ipo, v))
        elif ipo.status == "U":
            upcoming.append(_row(ipo.name, f"Opens {_date(ipo.open_date)} · last day {_date(ipo.close_date)}",
                                 f"GMP {_gmp(ipo)}"))
        elif ipo.status == "C" or (ipo.close_date and ipo.close_date < today):
            text, _ = BADGES.get(v.label, BADGES["wait"])
            closed.append(_row(ipo.name, f"Closed {_date(ipo.close_date)} · waiting to list", text))
        else:
            open_.append(_row(ipo.name, f"Last day {_date(ipo.close_date)} · decide then",
                              f"QIB {_x_or_dash(ipo.qib)} so far<br>GMP {_gmp(ipo)}"))
    out = [
        "<h2>Last day today: decide now</h2>" + ("\n".join(last) if last else '<p class="empty">No mainboard IPO closes today.</p>'),
        "<h2>Open: decide on the last day</h2>" + _list(open_, "No other open mainboard IPOs."),
        "<h2>Upcoming</h2>" + _list(upcoming, "No upcoming mainboard IPOs announced."),
        "<h2>Closed, waiting to list</h2>" + _list(closed, "None."),
        f"<details><summary>SME IPOs (not analysed) · {len(sme)}</summary><div><p class='empty'>Smaller companies. "
        f"Higher risk, and not part of the tested rule.</p>{_list(sme, 'None.')}</div></details>",
    ]
    return "\n".join(out)


def _track_record(history: list[ListedIpo], stats: dict[str, Stats]) -> str:
    tiles = []
    for label in ("green", "yellow", "red"):
        st = stats.get(label)
        if st:
            tiles.append(f'<div class="tile">{LIGHT_ICON[label]}<b>{st.profit}/{st.n}</b><small>in profit<br>avg {_pct(st.avg_gain)}</small></div>')
    summary = ("<div class='tiles'>" + "".join(tiles) + "</div>"
               + "<p class='empty'>Worst listing day: " + " · ".join(
                   f"{LIGHT_ICON[l]} {_pct(stats[l].worst)}" for l in ("green", "yellow", "red") if l in stats) + "</p>"
               ) if tiles else '<p class="empty">No history yet.</p>'
    rows = []
    for r in history[:30]:
        light = rule(r.qib, r.total)
        rows.append(f"<tr><td>{escape(r.name)}</td><td>{LIGHT_ICON[light]}</td><td>{_pct(r.gain)} {'✓' if r.gain > 0 else '✗'}</td></tr>")
    table = ("<table><tr><th>IPO</th><th>Verdict</th><th>Listing day</th></tr>" + "".join(rows) + "</table>") if rows \
        else '<p class="empty">No history yet.</p>'
    return ("<h2>How its calls have done</h2>" + summary
            + f"<details><summary>Recent IPOs · {min(len(history), 30)}</summary><div>{table}</div></details>")


EXPLAIN = """<h2>Help</h2>
<details><summary>How to read this</summary><div><dl class="explain">
<dt>QIB (big institutions)</dt><dd>Mutual funds, insurance companies and banks. They study the company carefully, so when they bid many times the shares set aside for them, it's the strongest sign the IPO will list well.</dd>
<dt>Total subscription</dt><dd>How many times the shares on offer were applied for, across everyone. 10x means ten times more demand than shares.</dd>
<dt>GMP (grey market premium)</dt><dd>An unofficial guess at the listing price from informal trading. Shown as an early hint only. It's not used in the verdict because it wasn't tested.</dd>
<dt>Allotment is a lottery</dt><dd>When retail demand is higher than the shares on offer, small investors get one lot by random draw. "About 1 in 28" means roughly a 1-in-28 chance. Missing out says nothing about whether the pick was good.</dd>
<dt>The rule</dt><dd>Green (apply) means QIB 20x or more <b>and</b> total 10x or more. Red (skip) means QIB under 2x <b>or</b> total under 2x. Yellow is everything else. Based on 114 mainboard IPOs listed in 2026, so it shows what usually happened, not a guarantee.</dd>
</dl></div></details>
<details><summary>Tips for applying</summary><div><ul class="tips">
<li>Check around <b>3 pm on the last day</b>, when most big-institution bids are in.</li>
<li>Apply by about <b>3:30–4 pm</b> and approve the <b>UPI request straight away</b>. The cut-off is about 5 pm.</li>
<li>Apply for <b>one lot</b> only. More lots don't improve your lottery chance.</li>
<li>Bid at the <b>cut-off price</b>, so your application isn't rejected.</li>
<li>Family members applying from <b>their own accounts</b> each get a separate lottery chance.</li>
<li>If you hold shares of the parent company, check whether there's a <b>shareholder quota</b>. It's an extra chance.</li>
</ul></div></details>"""


def render(items: list[tuple[Ipo, Verdict]] | None, history: list[ListedIpo], stats: dict[str, Stats],
           now: datetime, errors: list[str]) -> str:
    banners = "".join(f'<div class="banner">Data problem: {escape(e)}</div>' for e in errors)
    if items is None:
        live = '<div class="banner">Live IPO data unavailable, so no verdicts are shown.</div>'
    else:
        live = _live_sections(items, now)
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>IPO Tracker</title><style>{CSS}</style></head>
<body><header>
<h1>📊 IPO Tracker</h1>
<p>data as of {now.day} {now:%b}, {now:%H:%M} IST · This is not financial advice.</p>
</header><main>
{banners}
{live}
{_track_record(history, stats)}
{EXPLAIN}
</main></body></html>"""

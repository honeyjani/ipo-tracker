"""Build the self-contained HTML page."""
from datetime import datetime
from html import escape

from .models import Ipo, ListedIpo, Stats, Verdict
from .verdict import allotment_text, lot_cost, rule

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
body{font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;margin:0;background:#f3f4f7;color:#1d232b;line-height:1.5;font-size:16px;-webkit-text-size-adjust:100%}
header{position:sticky;top:0;z-index:5;background:#14213d;color:#fff;padding:12px 16px;box-shadow:0 2px 8px rgba(0,0,0,.15)}
header h1{font-size:20px;margin:0}header .sub{color:#c9d3e6;font-size:13px;margin:2px 0 0}
main{max-width:640px;margin:0 auto;padding:12px 12px 48px}
h2{font-size:17px;margin:26px 4px 8px;color:#14213d;text-transform:uppercase;letter-spacing:.04em}
.sub{color:#5b6573;font-size:14px}
.banner{background:#fde8e8;border:1px solid #f5b5b5;color:#8a1c1c;padding:12px 14px;border-radius:12px;margin:12px 0;font-weight:600}
.card{background:#fff;border-radius:14px;padding:14px 16px;margin:10px 0;box-shadow:0 1px 3px rgba(20,33,61,.08);border-left:6px solid #c9ced6}
.card.green{border-left-color:#1f9d55;background:#f3fbf6}.card.yellow{border-left-color:#d4a106;background:#fffbea}.card.red{border-left-color:#d64545;background:#fff5f5}
.top{display:flex;justify-content:space-between;gap:8px;flex-wrap:wrap;align-items:center}
.name{font-weight:700;font-size:18px}.badge{font-weight:700;font-size:15px;white-space:nowrap}.when{display:block;color:#5b6573;font-size:12px;text-align:right}
.reason{margin:8px 0;font-size:15px}
.facts{display:grid;grid-template-columns:1fr 1fr;gap:6px 12px;font-size:14px;color:#39424e}
.facts span:last-child{grid-column:1/-1}
.hint{color:#5b6573;font-size:12px}.empty{color:#5b6573;font-style:italic;margin:4px}
table{border-collapse:collapse;width:100%;background:#fff;font-size:14px;border-radius:12px;overflow:hidden}
th,td{border-bottom:1px solid #eceef2;padding:8px 6px;text-align:left} th{background:#eef0f4;font-size:12px;text-transform:uppercase}
.stats{background:#fff;border-radius:12px;padding:10px 14px}.stats p{margin:4px 0;font-size:15px}
.explain{background:#fff;border-radius:12px;padding:6px 14px 12px}.explain dt{font-weight:700;margin-top:10px}.explain dd{margin:2px 0 0 0;font-size:15px}
ul.tips{background:#fff;border-radius:12px;padding:10px 14px 10px 32px}ul.tips li{margin:6px 0}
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


def _card(ipo: Ipo, v: Verdict) -> str:
    text, cls = BADGES.get(v.label, BADGES["wait"])
    if v.label in ("wait", "none"):
        when = ""
    elif v.final:
        when = "final"
    else:
        when = f"provisional, as of {v.as_of}"
    if ipo.gmp is not None and ipo.gmp_pct is not None:
        gmp = f"GMP ₹{ipo.gmp:g} ({_pct(ipo.gmp_pct)}) <span class='hint'>— early hint, not part of the verdict</span>"
    else:
        gmp = "GMP —"
    return f"""<div class="card {cls}">
<div class="top"><span class="name">{escape(ipo.name)}</span><span><span class="badge">{text}</span> <span class="when">{when}</span></span></div>
<p class="reason">{escape(v.reason)}</p>
<div class="facts"><span>Closes: {_date(ipo.close_date)}</span><span>1 lot: {rupees(lot_cost(ipo.price, ipo.lot))}</span>
<span>Allotment chance: {allotment_text(ipo.retail)}</span><span>{gmp}</span></div>
</div>"""


def _section(title: str, cards: list[str], empty: str) -> str:
    body = "\n".join(cards) if cards else f'<p class="empty">{empty}</p>'
    return f"<h2>{title}</h2>\n{body}"


def _live_sections(items: list[tuple[Ipo, Verdict]], now: datetime) -> str:
    today = now.date()
    groups = {"last": [], "open": [], "upcoming": [], "closed": []}
    sme = []
    for ipo, v in items:
        if ipo.status in ("LP", "LN"):
            continue
        if ipo.category == "SME":
            sme.append(f"<tr><td>{escape(ipo.name)}</td><td>{_date(ipo.open_date)}</td><td>{_date(ipo.close_date)}</td></tr>")
            continue
        if ipo.close_date == today and ipo.status != "C":
            groups["last"].append(_card(ipo, v))
        elif ipo.status == "U":
            groups["upcoming"].append(_card(ipo, v))
        elif ipo.status == "C" or (ipo.close_date and ipo.close_date < today):
            groups["closed"].append(_card(ipo, v))
        else:
            groups["open"].append(_card(ipo, v))
    out = [
        _section("Last day today", groups["last"], "No mainboard IPO closes today."),
        _section("Open", groups["open"], "No other open mainboard IPOs."),
        _section("Upcoming", groups["upcoming"], "No upcoming mainboard IPOs announced."),
        _section("Closed, waiting to list", groups["closed"], "None."),
    ]
    sme_body = ("<table><tr><th>Name</th><th>Opens</th><th>Closes</th></tr>" + "".join(sme) + "</table>") if sme \
        else '<p class="empty">None.</p>'
    out.append("<h2>SME IPOs (not analysed)</h2><p class='sub'>Smaller companies. Higher risk, and not part of the tested rule.</p>" + sme_body)
    return "\n".join(out)


def _track_record(history: list[ListedIpo], stats: dict[str, Stats]) -> str:
    lines = []
    for label in ("green", "yellow", "red"):
        s = stats.get(label)
        if s:
            lines.append(f"<p>{LIGHT_ICON[label]} {s.profit} of {s.n} listed in profit, average {_pct(s.avg_gain)}, worst {_pct(s.worst)}</p>")
    rows = []
    for r in history[:30]:
        light = rule(r.qib, r.total)
        rows.append(f"<tr><td>{escape(r.name)}</td><td>{_date(r.close_date)}</td><td>{LIGHT_ICON[light]}</td>"
                    f"<td>{_pct(r.gain)}</td><td>{'✓' if r.gain > 0 else '✗'}</td></tr>")
    table = ("<table><tr><th>IPO</th><th>Closed</th><th>Verdict</th><th>Listing-day gain</th><th>Profit?</th></tr>"
             + "".join(rows) + "</table>") if rows else '<p class="empty">No history yet.</p>'
    return ("<h2>How its calls have done</h2><div class='stats'>" + ("".join(lines) or '<p class="empty">No history yet.</p>')
            + "</div><p class='sub'>Verdicts use the final subscription numbers. Most recent 30 shown.</p>" + table)


EXPLAIN = """<h2>How to read this</h2>
<dl class="explain">
<dt>QIB (big institutions)</dt><dd>Mutual funds, insurance companies and banks. They study the company carefully, so when they bid many times the shares set aside for them, it's the strongest sign the IPO will list well.</dd>
<dt>Total subscription</dt><dd>How many times the shares on offer were applied for, across everyone. 10x means ten times more demand than shares.</dd>
<dt>GMP (grey market premium)</dt><dd>An unofficial guess at the listing price from informal trading. Shown as an early hint only. It's not used in the verdict because it wasn't tested.</dd>
<dt>Allotment is a lottery</dt><dd>When retail demand is higher than the shares on offer, small investors get one lot by random draw. "About 1 in 28" means roughly a 1-in-28 chance. Missing out says nothing about whether the pick was good.</dd>
<dt>The rule</dt><dd>Green (apply) means QIB 20x or more <b>and</b> total 10x or more. Red (skip) means QIB under 2x <b>or</b> total under 2x. Yellow is everything else. Based on 114 mainboard IPOs listed in 2026, so it shows what usually happened, not a guarantee.</dd>
</dl>
<h2>Tips</h2>
<ul class="tips">
<li>Check around <b>3 pm on the last day</b>, when most big-institution bids are in.</li>
<li>Apply by about <b>3:30–4 pm</b> and approve the <b>UPI request straight away</b>. The cut-off is about 5 pm.</li>
<li>Apply for <b>one lot</b> only. More lots don't improve your lottery chance.</li>
<li>Bid at the <b>cut-off price</b>, so your application isn't rejected.</li>
<li>Family members applying from <b>their own accounts</b> each get a separate lottery chance.</li>
<li>If you hold shares of the parent company, check whether there's a <b>shareholder quota</b>. It's an extra chance.</li>
</ul>"""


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
<p class="sub">data as of {now.day} {now:%b}, {now:%H:%M} IST · This is not financial advice.</p>
</header><main>
{banners}
{live}
{_track_record(history, stats)}
{EXPLAIN}
</main></body></html>"""

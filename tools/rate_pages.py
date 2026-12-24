#!/usr/bin/env python3
"""Build https://clearcellpower.com/insights/commercial-electricity-rates and one page for each state in tools/rate_notes.json.

   python3 tools/update_prices.py && python3 tools/rate_pages.py

Every price, rank and date comes from site/insights/site-check-prices/index.html, the same file behind Site Check,
so run this right after update_prices.py each month. It rewrites the pages, their sitemap dates, the card on the
Insights page and the lines in llms.txt. Running it twice changes nothing.

A state gets a page only when rate_notes.json holds rules checked at the source for that state. Don't add one that only
swaps the state's name: Google treats those as doorway pages. The pages never show what gas would cost on site or what
is left after fuel, only the rank. Each state's 'case' line is tied to a range of ranks (case_rank), and the script stops if the
state moves out of it.
"""
import datetime, html, json, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SITE = HERE.parent / "site"
BASE = "https://clearcellpower.com"
FOLDER = "/insights/commercial-electricity-rates"
TEMPLATE = SITE / "insights" / "air-permits-for-onsite-power" / "index.html"
SHARE = BASE + "/assets/rates-share.jpg"         # uploaded by hand in cPanel, like the other files under /assets. It carries no numbers, so it never goes stale
EIA_POWER = "https://www.eia.gov/electricity/monthly/epm_table_grapher.php?t=epmt_5_6_b"
EIA_GAS = "https://www.eia.gov/dnav/ng/ng_pri_sum_a_EPG0_PIN_DMcf_a.htm"
BANNED = ["\u2014", "Tesla", "Doosan", "PureCell", "Bloom Energy", "New York-based", "Florida-based"]
PRIVATE = HERE / "banned_private.txt"            # confidential names, gitignored, never committed. Checked too when the file is there
if PRIVATE.exists(): BANNED += [l.strip() for l in PRIVATE.read_text(encoding="utf-8").splitlines() if l.strip()]
POS = ("AK 1 1,ME 11 1,WI 6 2,VT 10 2,NH 11 2,WA 1 3,ID 2 3,MT 3 3,ND 4 3,MN 5 3,IL 6 3,MI 7 3,NY 9 3,MA 10 3,OR 1 4,NV 2 4,WY 3 4,"
       "SD 4 4,IA 5 4,IN 6 4,OH 7 4,PA 8 4,NJ 9 4,CT 10 4,RI 11 4,CA 1 5,UT 2 5,CO 3 5,NE 4 5,MO 5 5,KY 6 5,WV 7 5,VA 8 5,MD 9 5,"
       "DE 10 5,AZ 2 6,NM 3 6,KS 4 6,AR 5 6,TN 6 6,NC 7 6,SC 8 6,OK 4 7,LA 5 7,MS 6 7,AL 7 7,GA 8 7,HI 1 8,TX 4 8,FL 9 8")
STEPS = [10, 12, 14, 18, 24]                     # cents; a tile gets class s0 (under 10) to s5 (24 and up)

e = html.escape
c2 = lambda v: f"{v:.2f}¢"
nth = lambda n: str(n) + ("th" if 10 < n % 100 < 14 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th"))
step = lambda v: sum(v >= s for s in STEPS)
def pct(v): return "about the same" if abs(v) < .5 else f"{'up' if v > 0 else 'down'} {abs(v):.0f}%"
def sign(v): return "0%" if abs(v) < .5 else f"{'+' if v > 0 else '−'}{abs(v):.0f}%"
def words(a): return a[0] if len(a) == 1 else ", ".join(a[:-1]) + " and " + a[-1]
def day(s): return datetime.date.fromisoformat(s).strftime("%B %-d, %Y")
# each March the figures start over at one month, so "from January to October 2026, against the same months" becomes "in January 2027, against the same month"
many = lambda d: " to " in d["power_period"]
def when(d): return ("from " if many(d) else "in ") + d["power_period"]
def same(d): return "the same months" if many(d) else "the same month"
def own(N): return N + ("'" if N.endswith("s") else "'s")     # Ohio's, Massachusetts'


def data():
    raw = (SITE / "insights/site-check-prices/index.html").read_text(encoding="utf-8")
    d = json.loads(raw.split('id="prices">')[1].split("</script>")[0])
    if "us" not in d: sys.exit("STOPPED: the price file has no U.S. averages yet. Run tools/update_prices.py first.")
    S = d["states"]; assert len(S) == 50
    fuel = lambda r: r["gas"] / d["heat_content"] * d["heat_rate"] / 1e4
    for r in S + [d["us"]]:
        r["cu"] = (r["com"] / r["com_prev"] - 1) * 100; r["iu"] = (r["ind"] / r["ind_prev"] - 1) * 100
    for k, o in (("com", "rc"), ("ind", "ri")):
        for i, r in enumerate(sorted(S, key=lambda r: -(r[k] - fuel(r)))): r[o] = i + 1
    return d, S, {r["st"]: r for r in S}


CSS = """
.rt{--yard:#112619;--rule:#2b4836;--green:#1f7a3a;--live:#5fb87a;--paper:#eff4ee;--ink:#0a1f12;--ink2:#3f5347;--soft:#c6d4cb;color:#fff;font-size:17px;line-height:1.65}
.rt *{box-sizing:border-box;min-width:0}.rt p,.rt h1,.rt h2,.rt h3,.rt dl,.rt dd,.rt dt{margin:0}
.rt h1,.rt h2,.rt .big{font-family:'Playfair Display',Georgia,serif;font-weight:400;letter-spacing:-.01em;line-height:1.1;text-wrap:balance;font-variant-numeric:lining-nums}
.rt h1{font-size:clamp(35px,4.2vw,56px)}.rt h2{font-size:clamp(27px,2.9vw,38px)}.rt h3{font-size:18.5px;font-weight:600;line-height:1.35}
.rt .w{max-width:1240px;margin:0 auto;padding-inline:clamp(18px,3.2vw,40px)}
.rt a{color:var(--live);text-decoration:underline;text-underline-offset:3px}.rt a:hover{color:#8fdca6}
.rt .num{font-variant-numeric:lining-nums tabular-nums}
.rt :focus-visible{outline:3px solid var(--live);outline-offset:3px}
.rt .btn{display:inline-flex;align-items:center;min-height:50px;padding:0 26px;border-radius:3px;background:var(--green);color:#fff;font-weight:600;text-decoration:none}.rt .btn:hover{background:#27914a;color:#fff}
.rt .top{padding-block:124px clamp(36px,5vw,64px)}
.rt .top>.w{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.12fr);gap:36px 60px;align-items:center}
.rt .crumb{grid-column:1/-1;color:#a9bfb1;font-size:14.5px}.rt .crumb a{color:#c6d4cb}
.rt .lede{color:#dbe6df;font-size:18.5px;margin-top:20px;max-width:34em}
.rt .key{display:grid;gap:0;margin-top:28px}.rt .key div{display:grid;grid-template-columns:auto minmax(0,1fr);gap:4px 18px;align-items:baseline;padding:13px 0;border-top:1px solid var(--rule)}
.rt .key .big{font-size:36px;min-width:3.6em}.rt .key dt{color:var(--soft);font-size:16px;line-height:1.4}
.rt .map{display:grid;grid-template-columns:repeat(11,minmax(0,1fr));gap:4px}
.rt .map a{aspect-ratio:1;display:grid;place-content:center;text-align:center;border-radius:3px;text-decoration:none;line-height:1.15;font-size:clamp(11px,1.1vw,14px)}
.rt .map b{font-weight:700}.rt .map i{font-style:normal;font-size:.94em}
.rt .map a:hover{box-shadow:0 0 0 2px #fff;position:relative}
.rt .s0{background:#173123;color:#b7cfc0}.rt .s1{background:#1e4630;color:#d9ebdf}.rt .s2{background:#27603e;color:#eef7f1}.rt .s3{background:#2f7a4c;color:#fff}.rt .s4{background:#5fb87a;color:#0a1f12}.rt .s5{background:#c3f0cf;color:#0a1f12}
.rt .cap{display:flex;flex-wrap:wrap;gap:10px 22px;align-items:center;margin-top:16px;color:#a9bfb1;font-size:14.5px;line-height:1.45}
.rt .note{margin-top:14px!important;color:#a9bfb1;font-size:14.5px;line-height:1.5}
.rt .ramp{display:flex;align-items:center;gap:3px}.rt .ramp i{width:20px;height:14px;border-radius:2px}.rt .ramp span{padding-inline:5px}
.rt .seg{display:inline-flex;border:1px solid #4a6856;border-radius:3px;overflow:hidden}
.rt .seg button{min-height:44px;padding:0 16px;border:0;background:none;color:var(--soft);font:inherit;font-size:15px;font-weight:500;cursor:pointer}.rt .seg button+button{border-left:1px solid #4a6856}
.rt .seg button[aria-pressed=true]{background:var(--green);color:#fff}
.rt .light{background:var(--paper);color:var(--ink);padding-block:clamp(48px,6vw,84px)}
.rt .light .sub{color:var(--ink2);max-width:62ch;margin-top:12px}.rt .light a{color:#17632e}.rt .light a:hover{color:var(--ink)}
.rt .light .seg,.rt .light .seg button+button{border-color:#a9bdaf}.rt .light .seg button{color:var(--ink2)}.rt .light .seg button[aria-pressed=true]{color:#fff}
.rt .three{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:34px 48px;margin-top:30px}
.rt .row{display:grid;grid-template-columns:minmax(0,8.6em) minmax(0,1fr) 4em;gap:12px;align-items:center;min-height:36px;font-size:16px;line-height:1.25}
.rt .row u{display:block;height:14px;text-decoration:none}.rt .row u i{display:block;height:100%;background:var(--green);border-radius:0 3px 3px 0}.rt .row b{text-align:right;font-weight:600}
.rt .three h3{min-height:2.7em;display:flex;align-items:end;margin-bottom:10px}
.rt .sort{margin-top:26px;flex-wrap:wrap}.rt table{width:100%;border-collapse:collapse;margin-top:18px;font-size:16px;line-height:1.35}
.rt th,.rt td{padding:9px 10px;text-align:right;border-top:1px solid #d0dcd3}.rt th{border-top:0;font-size:14px;font-weight:600;color:var(--ink2);vertical-align:bottom}
.rt thead tr:first-child th{color:var(--ink);font-size:15px;padding-bottom:0}.rt th:first-child,.rt td:first-child{text-align:left;padding-left:0;font-weight:500}
.rt td:nth-child(3),.rt td:nth-child(5){color:var(--ink2);padding-left:0}.rt tr[id]{scroll-margin-top:110px}.rt tr:target td{background:#cfe6d5}
.rt .part{border-top:1px solid var(--rule);padding-block:clamp(34px,4.2vw,54px)}.rt .part>.w{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.5fr);gap:14px 60px}
.rt .part p{color:var(--soft);max-width:66ch}.rt .part p+p{margin-top:16px}
.rt .cmp{display:grid;gap:9px}.rt .cmp h2{font-size:22px;margin-bottom:12px;font-family:inherit;font-weight:600;letter-spacing:0;line-height:1.3}
.rt .cmp .row{grid-template-columns:minmax(0,7.6em) minmax(0,1fr) 4em;min-height:42px;color:var(--soft)}
.rt .cmp u{position:relative;height:26px;background:#112619}.rt .cmp u i{background:#3d6b50}.rt .cmp u s{position:absolute;inset-block:-4px;width:2px;background:#fff}
.rt .cmp .me{color:#fff;font-weight:600}.rt .cmp .me u i{background:var(--live)}.rt .cmp .us u i{background:#6d8276}
.rt .go{background:var(--yard);border-block:1px solid var(--rule);padding-block:clamp(44px,5.4vw,76px)}.rt .go>.w{display:grid;grid-template-columns:minmax(0,1.25fr) minmax(0,1fr);gap:28px 60px;align-items:center}
.rt .go p{color:#d5dfd8;margin-top:14px;max-width:36em}.rt .go .btn{margin-top:24px}
.rt .go dl{display:grid;gap:0}.rt .go dl div{padding:14px 0;border-top:1px solid var(--rule)}.rt .go dl div:first-child{border-top:0}.rt .go dd{font-size:42px}.rt .go dt{color:var(--soft);font-size:16px}
.rt .qa{padding-block:clamp(44px,5.4vw,76px)}.rt .qs{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:28px 60px;margin-top:28px}.rt .qs p{color:var(--soft);margin-top:6px}
.rt .src{border-top:1px solid var(--rule);background:#07150d;padding-block:36px 44px;color:#b4c6ba;font-size:14.5px;line-height:1.6}.rt .src h2{font-family:inherit;font-size:17px;font-weight:600;letter-spacing:0;color:#fff}.rt .src p{margin-top:8px;max-width:100ch}.rt .src a{color:#b4c6ba}
@media(max-width:960px){.rt .top>.w,.rt .go>.w,.rt .part>.w{grid-template-columns:minmax(0,1fr)}.rt .three{grid-template-columns:minmax(0,1fr);gap:30px}.rt .three h3{min-height:0}}
@media(max-width:760px){.rt .qs{grid-template-columns:minmax(0,1fr)}.rt .top{padding-top:108px}}
@media(max-width:600px){.rt .map{gap:3px}.rt .map i{display:none}.rt .map a{font-size:11.5px}.rt table{font-size:14px}.rt th,.rt td{padding:9px 4px}.rt th{font-size:12px}.rt thead tr:first-child th{font-size:13px}.rt .key .big{font-size:30px}.rt .seg button{padding:0 12px}.rt .sort{gap:1px;background:#a9bdaf}.rt .sort button{flex:1 1 44%;background:var(--paper);border:0!important}.rt .row{grid-template-columns:minmax(0,7.6em) minmax(0,1fr) 3.9em}.rt .cmp .row{grid-template-columns:minmax(0,6.4em) minmax(0,1fr) 3.8em}}
@media(prefers-reduced-motion:no-preference){html{scroll-behavior:smooth}}
"""

JS = """<script>(function(){var q=function(s){return [].slice.call(document.querySelectorAll(s))};
var press=function(b){[].slice.call(b.parentNode.children).forEach(function(x){x.setAttribute('aria-pressed',x===b)})};
q('[data-map]').forEach(function(b){b.onclick=function(){var k=b.dataset.map,S=%s;press(b);q('.rt .map a').forEach(function(a){var v=+a.dataset[k];a.className='s'+S.filter(function(s){return v>=s}).length;a.lastChild.textContent=v.toFixed(1)});document.getElementById('mapsay').textContent=k==='c'?'Average commercial price, cents per kilowatt-hour.':'Average industrial price, cents per kilowatt-hour.'}});
q('[data-sort]').forEach(function(b){b.onclick=function(){var k=b.dataset.sort,t=document.getElementById('all'),R=[].slice.call(t.rows);press(b);R.sort(function(x,y){return k==='n'?x.cells[0].textContent.localeCompare(y.cells[0].textContent):k==='r'?x.dataset.r-y.dataset.r:y.dataset[k]-x.dataset[k]}).forEach(function(r){t.appendChild(r)})}})})();</script>""" % STEPS


def bars(rows, value, label, top=None):
    top = top or max(abs(value(r)) for r in rows)
    return "".join(f'<div class="row num"><span>{e(r["name"])}</span><u><i style="width:{abs(value(r)) / top * 100:.1f}%"></i></u><b>{label(r)}</b></div>' for r in rows)


def qa(items):
    return '<div class="qs">' + "".join(f"<div><h3>{e(q)}</h3><p>{a}</p></div>" for q, a in items) + "</div>"


def plain(s): return html.unescape(re.sub("<[^>]+>", "", s))


def page(path, title, desc, h1, crumbs, items, main, d, extra):
    t = TEMPLATE.read_text(encoding="utf-8"); url = BASE + path
    def put(pat, rep):
        nonlocal t; t, n = re.subn(pat, lambda m: rep, t, count=1, flags=re.S)
        if n != 1: sys.exit("STOPPED: the page template changed near " + pat)
    if len(desc) > 165: sys.exit(f"STOPPED: the description for {path} is {len(desc)} characters")
    put(r"<title>.*?</title>", f"<title>{e(title)}</title>")
    for a, b in (("name", "description"), ("property", "og:description"), ("name", "twitter:description")): put(f'<meta {a}="{b}" content="[^"]*">', f'<meta {a}="{b}" content="{e(desc)}">')
    for a, b in (("property", "og:title"), ("name", "twitter:title")): put(f'<meta {a}="{b}" content="[^"]*">', f'<meta {a}="{b}" content="{e(title)}">')
    for a, b in (("property", "og:image"), ("name", "twitter:image")): put(f'<meta {a}="{b}" content="[^"]*">', f'<meta {a}="{b}" content="{SHARE}">')
    put(r'<link rel="canonical" href="[^"]*">', f'<link rel="canonical" href="{url}">'); put(r'<meta property="og:url" content="[^"]*">', f'<meta property="og:url" content="{url}">')
    org = {"@type": "Organization", "@id": BASE + "/#organization", "name": "ClearCell Power", "url": BASE}
    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": "WebPage", "@id": url, "url": url, "name": h1, "description": desc, "dateModified": d["updated"], "publisher": org}, extra(url, org),
        {"@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n, "item": BASE + u} for i, (n, u) in enumerate([("Home", "/")] + crumbs + [(h1, path)])]},
        {"@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": plain(a)}} for q, a in items]}]}
    put(r'<script type="application/ld\+json">.*?</script>', '<script type="application/ld+json">' + json.dumps(ld, ensure_ascii=False) + "</script>")
    put(r'<main class="ccp-wrap">.*?</main>', main)
    for b in BANNED:
        if b in main + title + desc: sys.exit(f"STOPPED: banned text on {path}: {b!r}")
    out = SITE / path.strip("/") / "index.html"; out.parent.mkdir(parents=True, exist_ok=True); out.write_text(t, encoding="utf-8")
    return url


def dataset(d, name, desc, place):
    m = {n: i + 1 for i, n in enumerate("January February March April May June July August September October November December".split())}
    p = re.findall("[A-Z][a-z]+", d["power_period"]); y = d["power_period"][-4:]
    return lambda url, org: {"@type": "Dataset", "name": name, "description": desc, "url": url, "creator": org, "isBasedOn": EIA_POWER, "isAccessibleForFree": True, "dateModified": d["updated"],
        "temporalCoverage": f"{y}-{m[p[0]]:02d}/{y}-{m[p[-1]]:02d}", "spatialCoverage": place, "variableMeasured": ["Average commercial electricity price, cents per kilowatt-hour", "Average industrial electricity price, cents per kilowatt-hour"]}


def hub(d, S, by, notes):
    us = d["us"]; per = d["power_period"]; low48 = [r for r in S if r["st"] not in ("AK", "HI")]
    hi = sorted(S, key=lambda r: -r["com"])[:5]; lo = sorted(S, key=lambda r: r["com"])[:5]; up = sorted(low48, key=lambda r: -r["cu"])[:5]; li = sorted(S, key=lambda r: r["ind"])[:3]
    top48 = max(low48, key=lambda r: r["com"]); link = lambda r: f'<a href="{FOLDER}/{notes[r["st"]]["slug"]}">{e(r["name"])}</a>' if r["st"] in notes else e(r["name"])
    tiles = "".join(f'<a href="{FOLDER + "/" + notes[c]["slug"] if c in notes else "#" + c.lower()}" class="s{step(by[c]["com"])}" style="grid-column:{x};grid-row:{y}" data-c="{by[c]["com"]}" data-i="{by[c]["ind"]}" aria-label="{e(by[c]["name"])}"><b>{c}</b><i>{by[c]["com"]:.1f}</i></a>' for c, x, y in (p.split() for p in POS.split(",")))
    rows = "".join(f'<tr id="{r["st"].lower()}" data-c="{r["com"]}" data-u="{r["cu"]:.2f}" data-i="{r["ind"]}" data-r="{r["rc"]}"><td>{link(r)}</td><td>{r["com"]:.2f}</td><td>{sign(r["cu"])}</td><td>{r["ind"]:.2f}</td><td>{sign(r["iu"])}</td><td>{r["rc"]}</td></tr>' for r in S)
    items = [("What is the average commercial electricity rate in the U.S.?", f"{c2(us['com'])} a kilowatt-hour for {per}, {pct(us['cu'])} from {same(d)} of {d['power_prev']}. The industrial average is {c2(us['ind'])}, {pct(us['iu'])}."),
        ("Which state has the highest commercial electricity rate?", f"{hi[0]['name']}, at {c2(hi[0]['com'])}. In the lower 48 it's {top48['name']}, at {c2(top48['com'])}."),
        ("Which state has the cheapest commercial electricity?", f"{lo[0]['name']}, at {c2(lo[0]['com'])}, then {lo[1]['name']} at {c2(lo[1]['com'])} and {lo[2]['name']} at {c2(lo[2]['com'])}."),
        ("Which state has the cheapest industrial electricity?", f"{li[0]['name']}, at {c2(li[0]['ind'])}, then {li[1]['name']} at {c2(li[1]['ind'])} and {li[2]['name']} at {c2(li[2]['ind'])}."),
        ("Where are business electricity prices rising fastest?", f"In the lower 48, {words([r['name'] for r in up[:3]])}. Their commercial prices are up {up[0]['cu']:.0f}%, {up[1]['cu']:.0f}% and {up[2]['cu']:.0f}% from {same(d)} of {d['power_prev']}."),
        ("How often is this page updated?", f"Once a month, when the U.S. Energy Information Administration puts out new figures. The next ones are due {d['next_release']}.")]
    first = sorted(notes, key=lambda k: by[k]["name"]); names = words([f'<a href="{FOLDER}/{notes[k]["slug"]}">{by[k]["name"]}</a>' for k in first])
    main = f"""<main class="rt"><style>{CSS}</style>
<section class="top"><div class="w"><p class="crumb"><a href="/insights">Insights</a> / Electricity rates by state</p>
<div><h1>Commercial and Industrial Electricity Rates by State</h1><p class="lede">What businesses pay for grid power in all 50 states, and how far it moved in a year. These are federal averages for {per}. We refresh them when new ones come out each month.</p>
<dl class="key num"><div><dd class="big">{c2(us["com"])}</dd><dt>U.S. commercial average, {pct(us["cu"])} in a year</dt></div><div><dd class="big">{c2(us["ind"])}</dd><dt>U.S. industrial average, {pct(us["iu"])} in a year</dt></div></dl></div>
<div><div class="map num" role="group" aria-label="Map of the 50 states">{tiles}</div>
<div class="cap"><div class="seg" role="group" aria-label="Which price"><button type="button" data-map="c" aria-pressed="true">Commercial</button><button type="button" data-map="i" aria-pressed="false">Industrial</button></div><div class="ramp num"><span>Under {STEPS[0]}¢</span>{"".join(f'<i class="s{i}"></i>' for i in range(6))}<span>{STEPS[-1]}¢ and up</span></div><p id="mapsay">Average commercial price, cents per kilowatt-hour.</p></div></div></div></section>
<section class="light"><div class="w"><h2>{words([r["name"] for r in up[:3]])} lead the climb in the lower 48</h2><p class="sub">Commercial prices, {per}, against {same(d)} of {d["power_prev"]}.</p>
<div class="three"><div><h3>Rising fastest, lower 48</h3>{bars(up, lambda r: r["cu"], lambda r: sign(r["cu"]))}</div><div><h3>Highest price</h3>{bars(hi, lambda r: r["com"], lambda r: c2(r["com"]))}</div><div><h3>Lowest price</h3>{bars(lo, lambda r: r["com"], lambda r: c2(r["com"]), hi[0]["com"])}</div></div></div></section>
<section class="light" style="padding-top:0" id="states"><div class="w"><h2>All 50 states, side by side</h2><p class="sub">Commercial covers offices, stores, hospitals and data centers. Industrial covers factories. The last column is ours: where each state ranks for room to save if a building or data center made its own power on site.</p>
<div class="seg sort" role="group" aria-label="Sort the table"><button type="button" data-sort="n" aria-pressed="true">A to Z</button><button type="button" data-sort="c" aria-pressed="false">Commercial price</button><button type="button" data-sort="u" aria-pressed="false">Rising fastest</button><button type="button" data-sort="i" aria-pressed="false">Industrial price</button><button type="button" data-sort="r" aria-pressed="false">Room to save</button></div>
<table class="num"><thead><tr><th scope="col">State</th><th scope="colgroup" colspan="2">Commercial</th><th scope="colgroup" colspan="2">Industrial</th><th scope="col">Room to save</th></tr><tr><th></th><th>¢ per kWh</th><th>In a year</th><th>¢ per kWh</th><th>In a year</th><th>Rank</th></tr></thead><tbody id="all">{rows}</tbody></table></div></section>
<section class="part" style="border-top:0"><div class="w"><h2>Your price won't match the average</h2><div><p>An average folds in every customer in the state, small shops and big plants alike, and everything on the bill: energy, delivery and demand charges. Yours depends on your tariff, your peak and how steady your load is.</p><p>The rank takes the grid price and subtracts what gas would cost to make the same power on your own site, on state averages. A high rank means more room to pay for a plant. It doesn't mean there's gas at your street, so that's the first thing we check.</p></div></div></section>
<section class="part"><div class="w"><h2>The rules change at the state line too</h2><div><p>What a big new load has to sign, and what it takes to get your own plant approved, depends on the state. We've written up {names} so far, with the sources. More are on the way.</p></div></div></section>
<section class="go"><div class="w"><div><h2>What would your own plant take?</h2><p>Type your address or pick a state. You'll see the power plant, the ground it needs and where the state ranks. It's free.</p><a class="btn" href="/site-check">Check your site</a></div><dl class="num"><div><dd class="big">{sorted(S, key=lambda r: r["rc"])[0]["name"]}</dd><dt>has the most room to save, for buildings and data centers</dt></div><div><dd class="big">{sorted(low48, key=lambda r: r["rc"])[0]["name"]}</dd><dt>has the most in the lower 48</dt></div></dl></div></section>
<section class="qa"><div class="w"><h2>Quick answers</h2>{qa(items)}</div></section>
<section class="src"><div class="w"><h2>Where the numbers come from</h2><p>Prices: U.S. Energy Information Administration, <a href="{EIA_POWER}">Electric Power Monthly, Table 5.6.B</a>, released {d["power_released"]}. Average price to commercial and industrial customers, {per}, compared with {same(d)} of {d["power_prev"]}. EIA calls its {per[-4:]} figures preliminary. The rank is ClearCell Power's, using <a href="{EIA_GAS}">EIA industrial gas prices</a> for {d["gas_period"]}.</p><p>Writing about power prices? You're welcome to use the map and the table. Please credit ClearCell Power and link to this page.</p><p>State averages, for early planning. Not a quote or a promise of savings. ClearCell Power isn't affiliated with the EIA. Last updated {day(d["updated"])}.</p></div></section>
{JS}</main>"""
    y = per[-4:]
    title = f"Commercial Electricity Rates by State, {y} | ClearCell Power"
    desc = f"What businesses pay for electricity in all 50 states: commercial and industrial rates for {per}, the change in a year, and a map. Updated monthly."
    return page(FOLDER, title, desc, "Commercial and Industrial Electricity Rates by State", [("Insights", "/insights")], items, main, d, dataset(d, f"Commercial and industrial electricity rates by state, {per}", desc, "United States"))


def state(d, S, by, k, n):
    r = by[k]; us = d["us"]; per = d["power_period"]; N = r["name"]; low48 = sorted([x for x in S if x["st"] not in ("AK", "HI")], key=lambda x: -x["cu"]); pos = low48.index(r) + 1 if r in low48 else 99
    # one range of ranks (case_on, case_rank), or one for each kind of site when the sentence speaks about both (case_ranks)
    for key, (lo, hi) in (n.get("case_ranks") or {n["case_on"]: n["case_rank"]}).items():
        if not lo <= r[key] <= hi: sys.exit(f"STOPPED: {N} now ranks {r[key]} for {'factories' if key == 'ri' else 'buildings and data centers'}, so the sentence under 'case' in rate_notes.json may no longer be true. Reread it, then change {'case_ranks' if 'case_ranks' in n else 'case_rank'}.")
    how = {1: ", the fastest rise in the lower 48", 2: ", the second-fastest rise in the lower 48", 3: ", the third-fastest rise in the lower 48"}.get(pos, "") if r["cu"] > 0 else ", the biggest drop of any state" if r["cu"] < -.5 and r["cu"] == min(x["cu"] for x in S) else ""
    lede = f"Businesses in {N} paid an average of {c2(r['com'])} a kilowatt-hour {when(d)}. That's {pct(r['cu'])} from {same(d)} of {d['power_prev']}{how}. Factories paid {c2(r['ind'])}, {pct(r['iu'])}."
    group = [r] + sorted((by[c] for c in n["near"]), key=lambda x: -x["com"]); top = max(max(x["com"], x["com_prev"]) for x in group + [us]) * 1.02
    def line(x, cls, name): return f'<div class="row num {cls}"><span>{e(name)}</span><u><i style="width:{x["com"] / top * 100:.1f}%"></i><s style="left:{x["com_prev"] / top * 100:.1f}%"></s></u><b>{c2(x["com"])}</b></div>'
    chart = line(r, "me", N) + "".join(line(x, "", x["name"]) for x in group[1:]) + line(us, "us", "U.S. average")
    vs = lambda a, b: f"The U.S. average is {c2(b)}."
    items = [(f"What is the average commercial electricity rate in {N}?", f"{c2(r['com'])} a kilowatt-hour for {per}, {pct(r['cu'])} in a year. {vs(0, us['com'])}"),
        (f"What is the average industrial electricity rate in {N}?", f"{c2(r['ind'])} a kilowatt-hour for {per}, {pct(r['iu'])} in a year. {vs(0, us['ind'])}"), (n["can_q"], n["can_a"]), *(tuple(x) for x in n.get("more", [])),
        (f"Is {N} a good state for on-site power?", f"On state averages it ranks {nth(r['rc'])} of 50 for room to save for buildings and data centers, and {nth(r['ri'])} for factories. Your own tariff and gas price can change that, so <a href=\"/site-check?state={k}&amp;type=datacenter&amp;mw=5\">check the site itself</a>.")]
    part = lambda t, ps: f'<section class="part"><div class="w"><h2>{e(t)}</h2><div>{"".join(f"<p>{p}</p>" for p in ps)}</div></div></section>'
    src = "".join(f'<p><a href="{e(u)}">{e(l)}</a></p>' for l, u in n["sources"])
    others = "" if k == "" else f'<a href="{FOLDER}#states">all 50 states</a>'
    main = f"""<main class="rt"><style>{CSS}</style>
<section class="top"><div class="w"><p class="crumb"><a href="/insights">Insights</a> / <a href="{FOLDER}">Electricity rates by state</a> / {N}</p>
<div><h1>{N} Commercial and Industrial Electricity Rates</h1><p class="lede">{lede}</p>
<dl class="key num"><div><dd class="big">{c2(r["com"])}</dd><dt>Commercial, {pct(r["cu"])} in a year</dt></div><div><dd class="big">{c2(r["ind"])}</dd><dt>Industrial, {pct(r["iu"])} in a year</dt></div></dl></div>
<div class="cmp"><h2>Commercial price, {N} and its neighbors</h2>{chart}<p class="note">Cents per kilowatt-hour, {per}. The white line marks {same(d)} of {d["power_prev"]}. Compare {others}.</p></div></div></section>
{part(n["why_title"], n["why"])}{part(n["load_title"], n["load"])}{part(n["own_title"], n["own"] + [n.get("air") or 'The air permit comes first, before you order equipment. <a href="/insights/air-permits-for-onsite-power">Here\'s what to ask</a>.'])}
<section class="go"><div class="w"><div><h2>What would a plant take on your {N} site?</h2><p>{e(n["case"])} Your own tariff and gas price can change that, so check the site, not just the state.</p><a class="btn" href="/site-check?state={k}&amp;type=datacenter&amp;mw=5">Check your {N} site</a></div>
<dl class="num"><div><dd class="big">{nth(r["rc"])} of 50</dd><dt>{own(N)} rank for room to save, buildings and data centers</dt></div><div><dd class="big">{nth(r["ri"])} of 50</dd><dt>and for factories</dt></div></dl></div></section>
<section class="qa"><div class="w"><h2>Quick answers</h2>{qa(items)}</div></section>
<section class="src"><div class="w"><h2>Sources</h2><p>Prices: U.S. Energy Information Administration, <a href="{EIA_POWER}">Electric Power Monthly, Table 5.6.B</a>, released {d["power_released"]}. EIA calls its {per[-4:]} figures preliminary. The rank is ClearCell Power's, using <a href="{EIA_GAS}">EIA industrial gas prices</a> for {d["gas_period"]}.</p>{src}<p>Rules checked {day(n["checked"])}. They change, so confirm them before you commit. State averages, for early planning. Not a quote, a promise of savings or legal advice.</p></div></section></main>"""
    y = per[-4:]; move = f": {pct(r['cu']).capitalize()} in a Year" if abs(r["cu"]) >= 5 else ": Prices and Rules"
    title = f"{N} Commercial Electricity Rates, {y}{move}"
    desc = f"{own(N)} average commercial electricity rate is {c2(r['com'])} per kWh, {pct(r['cu'])} in a year. Industrial: {c2(r['ind'])}. Why it moved, and the rules for big loads and on-site power."
    if len(desc) > 165: desc = f"{own(N)} average commercial electricity rate is {c2(r['com'])} per kWh, {pct(r['cu'])} in a year. Why it moved, and the rules for big loads and on-site power."
    return page(f"{FOLDER}/{n['slug']}", title, desc, f"{N} Commercial and Industrial Electricity Rates", [("Insights", "/insights"), ("Electricity rates by state", FOLDER)], items, main, d, dataset(d, f"{N} commercial and industrial electricity rates, {per}", desc, N + ", United States"))


def listings(d, urls, by, notes):
    today = max([d["updated"]] + [n["checked"] for n in notes.values()])
    p = SITE / "sitemap.xml"; sm = p.read_text(encoding="utf-8")
    for u in urls:
        entry = f"  <url>\n    <loc>{u}</loc>\n    <lastmod>{today}</lastmod>\n    <changefreq>monthly</changefreq>\n    <priority>0.8</priority>\n  </url>\n"
        sm = re.sub(rf"  <url>\s*<loc>{re.escape(u)}</loc>.*?</url>\n", "", sm, flags=re.S).replace("</urlset>", entry + "</urlset>")
    p.write_text(sm, encoding="utf-8")
    p = SITE / "insights/index.html"; t = p.read_text(encoding="utf-8")
    card = f'<a class="ccp-card" href="{FOLDER}"><span>Updated monthly</span><h2>Commercial and Industrial Electricity Rates by State</h2><p>What businesses pay for grid power in all 50 states, how far it moved in a year, and the rules for big loads and on-site plants in the states we cover.</p><span>See the rates &rarr;</span></a>'
    t = re.sub(rf'<a class="ccp-card" href="{FOLDER}">.*?</a>', "", t, flags=re.S).replace('<div class="ccp-grid">', '<div class="ccp-grid">' + card, 1); p.write_text(t, encoding="utf-8")
    p = SITE / "llms.txt"; ll = re.sub(r"\n+## Electricity rates by state\n.*?(?=\n## |\Z)", "\n", p.read_text(encoding="utf-8"), flags=re.S).rstrip("\n")
    block = f"\n\n## Electricity rates by state\n\n- [Commercial and industrial electricity rates by state]({urls[0]}): average commercial and industrial price in all 50 states for {d['power_period']}, the change from {d['power_prev']}, and a rank for on-site power. From EIA data, refreshed monthly.\n"
    for u, k in zip(urls[1:], notes): block += f"- [{by[k]['name']} electricity rates]({u}): commercial {c2(by[k]['com'])} ({sign(by[k]['cu'])}), industrial {c2(by[k]['ind'])} ({sign(by[k]['iu'])}), why it moved, and the rules for large loads and on-site plants.\n"
    # before "## Insights", because new_article.py adds its lines at the end of the file
    if ll.count("\n## Insights\n") != 1: sys.exit("STOPPED: llms.txt has no single Insights section")
    p.write_text(ll.replace("\n\n## Insights\n", block + "\n## Insights\n") + "\n", encoding="utf-8")


def tell_site_check(notes):
    """Site Check links each state's name to its page. It reads the list from the price file, so a new state needs no upload there."""
    p = SITE / "insights/site-check-prices/index.html"; t = re.sub(r'"pages": \{[^}]*\}, ', "", p.read_text(encoding="utf-8"))
    if t.count('"states":[') != 1: sys.exit("STOPPED: the price file changed shape")
    p.write_text(t.replace('"states":[', '"pages": ' + json.dumps({k: n["slug"] for k, n in notes.items()}) + ', "states":['), encoding="utf-8")


def main():
    d, S, by = data(); notes = json.loads((HERE / "rate_notes.json").read_text(encoding="utf-8"))
    urls = [hub(d, S, by, notes)] + [state(d, S, by, k, n) for k, n in notes.items()]
    listings(d, urls, by, notes); tell_site_check(notes); print(*urls, sep="\n")


if __name__ == "__main__":
    main()

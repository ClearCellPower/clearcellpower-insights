#!/usr/bin/env python3
"""Refresh the prices behind https://clearcellpower.com/site-check from the two federal tables.
   python3 tools/update_prices.py            read the EIA tables, check them, write the price page, print what changed
   python3 tools/update_prices.py --dry      same, without writing
   python3 tools/update_prices.py --set CT grid_com=21.9 gas=8.10     type a figure in by hand
The prices live in one file, site/insights/site-check-prices/index.html (a small unlisted page with the figures inside).
Merging that file to main puts it live within about 15 minutes, because the web server copies Insights pages from main.
Every number, date and ranking on the Site Check page follows it, so nothing else has to change there.
The electricity rates pages follow it too: run tools/rate_pages.py right after this to rebuild them.
Victor sees and approves every price update before it is merged."""
import json,re,sys,html,subprocess,datetime,os
ELEC="https://www.eia.gov/electricity/monthly/epm_table_grapher.php?t=epmt_5_6_b"
GAS="https://www.eia.gov/dnav/ng/ng_pri_sum_a_EPG0_PIN_DMcf_a.htm"
OUT=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),"site","insights","site-check-prices","index.html")
PAGE='''<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="robots" content="noindex">
<title>Prices behind the Site Check | ClearCell Power</title><style>body{margin:0;padding:12vh 24px;background:#0a1f12;color:#d5dfd8;font:18px/1.6 system-ui,sans-serif;text-align:center}a{color:#5fb87a}</style></head>
<body><p>These are the state power and gas prices behind the <a href="/site-check">ClearCell Site Check</a>.</p>
<script type="application/json" id="prices">
%s
</script></body></html>
'''
def load(): return json.loads(open(OUT,encoding="utf-8").read().split('id="prices">')[1].split("</script>")[0])
def save(d):
    os.makedirs(os.path.dirname(OUT),exist_ok=True);rows=",\n".join(json.dumps(r,separators=(",",":")) for r in d["states"]);top=json.dumps({k:v for k,v in d.items() if k!="states"})[:-1]
    open(OUT,"w",encoding="utf-8").write(PAGE%(top+', "states":[\n'+rows+"\n]}"))
ST=dict(zip("Alabama,Alaska,Arizona,Arkansas,California,Colorado,Connecticut,Delaware,Florida,Georgia,Hawaii,Idaho,Illinois,Indiana,Iowa,Kansas,Kentucky,Louisiana,Maine,Maryland,Massachusetts,Michigan,Minnesota,Mississippi,Missouri,Montana,Nebraska,Nevada,New Hampshire,New Jersey,New Mexico,New York,North Carolina,North Dakota,Ohio,Oklahoma,Oregon,Pennsylvania,Rhode Island,South Carolina,South Dakota,Tennessee,Texas,Utah,Vermont,Virginia,Washington,West Virginia,Wisconsin,Wyoming".split(","),"AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY".split()))
KEYS=("com","com_prev","ind","ind_prev","gas")
def rows(url):
    r=subprocess.run(["curl","-sS","-f","-m","60",url],capture_output=True)
    if r.returncode: raise SystemExit(f"STOPPED, nothing written: could not read {url} ({r.stderr.decode().strip()})")
    t=r.stdout.decode("utf-8","replace")
    cell=lambda c:re.sub(r"\s+"," ",html.unescape(re.sub(r"(?s)<[^>]+>"," ",c))).strip()
    return t,[[cell(c) for c in re.findall(r"(?is)<t[dh][^>]*>(.*?)</t[dh]>",r)] for r in re.findall(r"(?is)<tr[^>]*>(.*?)</tr>",t)]
def num(x):
    x=x.replace(",","")
    return float(x) if re.fullmatch(r"\d+(\.\d+)?",x) else None
def read():
    t,R=rows(ELEC);txt=html.unescape(re.sub(r"(?s)<[^>]+>"," ",t));m=re.search(r"([A-Z][a-z]+) (20\d\d) YTD",txt);month,year=m.group(1),int(m.group(2))
    rel=re.search(r"Release Date:\s*([A-Z][a-z]+ \d+, 20\d\d)",txt);nxt=re.search(r"Next Release Date:\s*([A-Z][a-z]+ \d+, 20\d\d)",txt)
    assert re.search(rf"{month} {year-1} YTD",txt),"the electricity table no longer compares with last year"
    el={}
    for r in R:
        if r and r[0] in ST and len(r)>=7 and r[0] not in el: el[r[0]]=[num(c) for c in r[3:7]]   # after residential x2: commercial, last year, industrial, last year
    us=next([num(c) for c in r[3:7]] for r in R if r and r[0]=="U.S. Total" and len(r)>=7);assert all(us),"no U.S. average in the electricity table"
    g,_=rows(GAS);years=re.findall(r'class="Series5">\s*(20\d\d)\s*<',g);gas={};assert years==sorted(years) and len(years)>=4,"the gas table has a new layout"
    for part in re.split(r'<tr class="DataRow">',g)[1:]:
        n=re.search(r'class="DataStub1">\s*(?:<B>)?([^<]+)',part);n=n and html.unescape(n.group(1)).strip()
        v=[num(html.unescape(x).strip()) for x in re.findall(r'class="(?:DataB|Current2?)">([^<]*)<',part)]
        if n in ST and n not in gas: gas[n]=v[-1] if len(v)==len(years) else None
    return dict(month=month,year=year,released=rel and rel.group(1),next=nxt and nxt.group(1),gas_year=int(years[-1]),us=us),el,gas
def main():
    old=load() if os.path.exists(OUT) else None;was={r["st"]:r for r in old["states"]} if old else {}
    if "--set" in sys.argv:
        a=sys.argv[sys.argv.index("--set")+1:];r=was[a[0].upper()]
        for kv in a[1:]:
            k,v=kv.split("=");k={"grid_com":"com","grid_ind":"ind"}.get(k,k);assert k in KEYS,k;print(f"{r['name']} {k}: {r[k]} -> {float(v)}");r[k]=float(v);r["manual"]=True
        old["updated"]=datetime.date.today().isoformat();save(old);return
    p,el,gas=read();out=[];flag=[]
    for n,c in ST.items():
        v=(el.get(n) or [None]*4)+[gas.get(n)];r={"st":c,"name":n}
        for k,x in zip(KEYS,v):
            b=was.get(c,{}).get(k)
            if x is None: flag.append(f"{n}: no {k} figure in the table"+(f", kept {b}" if b is not None else ""));x=b
            elif b and abs(x/b-1)>.40: flag.append(f"{n}: {k} moved {round((x/b-1)*100)}% ({b} to {x}), check it")
            if x is None or not (.5<x<120): raise SystemExit(f"STOPPED, nothing written: {n} {k} = {x}")
            r[k]=x
        out.append(r)
    assert len(out)==50
    d={"updated":datetime.date.today().isoformat(),"power_period":f"January to {p['month']} {p['year']}" if p["month"]!="January" else f"January {p['year']}","power_prev":str(p["year"]-1),"power_released":p["released"],"next_release":p["next"],"gas_period":str(p["gas_year"]),
       "heat_content":1.037,"heat_rate":8028,"block_mw":2.5,"acres_per_mw_tight":round(1/33,5),"acres_per_mw_built":round(1.5/14.9,5),"us":dict(zip(KEYS,p["us"])),"states":out}
    print(f"Electricity: {d['power_period']} (released {d['power_released']}, next {d['next_release']}). Gas: {d['gas_period']}.")
    if was:
        ch=[(r["name"],k,was[r["st"]][k],r[k]) for r in out for k in KEYS if r["st"] in was and was[r["st"]][k]!=r[k]];print(f"{len(ch)} of {50*len(KEYS)} figures changed.")
        gap=lambda q,g:q["com"]-q["gas"]/1.037*8028/1e4;A=sorted(was.values(),key=lambda q:-gap(q,0));B=sorted(out,key=lambda q:-gap(q,0));print("Top five before:",", ".join(q["name"] for q in A[:5]));print("Top five now:   ",", ".join(q["name"] for q in B[:5]))
    print("Look at these:" if flag else "Nothing odd in the figures.",*flag,sep="\n  " if flag else " ")
    if "--dry" not in sys.argv: save(d);print("Wrote",OUT)
if __name__=="__main__": main()

#!/usr/bin/env python3
"""Add a new ClearCell Power Insights article to the site folder.

Usage: python3 tools/new_article.py path/to/article.json [--date YYYY-MM-DD]

The JSON spec needs these keys:
  slug, title (without " | ClearCell Power"), description, h1, keywords,
  read_minutes, card, lede, body_html, cta_title, cta_text,
  sources: [[label, url], ...]

It writes site/insights/<slug>/index.html from the existing article template,
adds a card and JSON-LD entry to site/insights/index.html, adds the URL to
site/sitemap.xml and adds a line to site/llms.txt. It refuses to run if the
text breaks the ClearCell brand rules (em dashes, banned names).
"""
import datetime
import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "site"
TEMPLATE = ROOT / "insights" / "fuel-cells-for-data-centers" / "index.html"
BASE = "https://clearcellpower.com"
BANNED = ["—", "Tesla", "Doosan", "PureCell", "Bloom Energy",
          "New York-based", "Florida-based"]
# Confidential names are kept out of this public repo. They live in
# tools/banned_private.txt (one per line, gitignored) and are required to run.
PRIVATE_BANNED = Path(__file__).resolve().parent / "banned_private.txt"
REQUIRED = ["slug", "title", "description", "h1", "keywords", "read_minutes", "card",
            "lede", "body_html", "cta_title", "cta_text", "sources"]


def fail(msg):
    sys.exit("ERROR: " + msg)


def attr(s):
    return html.escape(s, quote=True)


def main():
    if len(sys.argv) < 2:
        fail("usage: new_article.py spec.json [--date YYYY-MM-DD]")
    spec = json.loads(Path(sys.argv[1]).read_text())
    date = datetime.date.today().isoformat()
    if "--date" in sys.argv:
        date = sys.argv[sys.argv.index("--date") + 1]
    for k in REQUIRED:
        if not spec.get(k):
            fail(f"missing field: {k}")
    slug = spec["slug"]
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", slug):
        fail("slug must be lowercase words joined by hyphens")
    out_dir = ROOT / "insights" / slug
    if out_dir.exists():
        fail(f"article already exists: {slug}")
    if len(spec["description"]) > 165:
        fail("description is longer than 165 characters")
    if not PRIVATE_BANNED.exists():
        fail("tools/banned_private.txt is missing; ask Victor for the private banned-names list")
    private = [l.strip() for l in PRIVATE_BANNED.read_text().splitlines() if l.strip()]
    blob = json.dumps(spec, ensure_ascii=False)
    for b in BANNED + private:
        if b in blob:
            fail(f"banned text found: {b!r}")
    if re.search(r"<(ul|ol|li)\b", spec["body_html"]):
        fail("no bullet lists in articles")

    title = spec["title"].rstrip() + " | ClearCell Power"
    desc = spec["description"]
    url = f"{BASE}/insights/{slug}"
    pretty_date = datetime.date.fromisoformat(date).strftime("%B %-d, %Y")

    t = TEMPLATE.read_text()
    t = re.sub(r"<title>.*?</title>", f"<title>{html.escape(title)}</title>", t, count=1, flags=re.S)
    t = re.sub(r'<meta name="description" content="[^"]*">', f'<meta name="description" content="{attr(desc)}">', t, count=1)
    t = re.sub(r'<link rel="canonical" href="[^"]*">', f'<link rel="canonical" href="{url}">', t, count=1)
    t = re.sub(r'<meta property="og:title" content="[^"]*">', f'<meta property="og:title" content="{attr(title)}">', t, count=1)
    t = re.sub(r'<meta property="og:description" content="[^"]*">', f'<meta property="og:description" content="{attr(desc)}">', t, count=1)
    t = re.sub(r'<meta property="og:url" content="[^"]*">', f'<meta property="og:url" content="{url}">', t, count=1)
    t = re.sub(r'<meta name="twitter:title" content="[^"]*">', f'<meta name="twitter:title" content="{attr(title)}">', t, count=1)
    t = re.sub(r'<meta name="twitter:description" content="[^"]*">', f'<meta name="twitter:description" content="{attr(desc)}">', t, count=1)

    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": "Article", "headline": spec["h1"], "description": desc,
         "datePublished": date, "dateModified": date,
         "author": {"@type": "Person", "name": "Victor Mezh", "jobTitle": "President",
                    "worksFor": {"@id": f"{BASE}/#organization"}},
         "publisher": {"@type": "Organization", "@id": f"{BASE}/#organization", "name": "ClearCell Power",
                       "logo": {"@type": "ImageObject", "url": f"{BASE}/clearcell-logo.png"}},
         "mainEntityOfPage": url, "image": f"{BASE}/clearcell-logo.png", "keywords": spec["keywords"]},
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": f"{BASE}/"},
            {"@type": "ListItem", "position": 2, "name": "Insights", "item": f"{BASE}/insights"},
            {"@type": "ListItem", "position": 3, "name": spec["h1"], "item": url}]}]}
    t = re.sub(r'<script type="application/ld\+json">.*?</script>',
               lambda m: '<script type="application/ld+json">' + json.dumps(ld, ensure_ascii=False) + "</script>",
               t, count=1, flags=re.S)

    sources = "".join(f'<p><a href="{attr(u)}" target="_blank" rel="noopener">{html.escape(l)}</a></p>'
                      for l, u in spec["sources"])
    main_html = (f'<main class="ccp-wrap"><div class="ccp-eyebrow">Insights</div><h1>{html.escape(spec["h1"])}</h1>'
                 f'<div class="ccp-meta">By Victor Mezh, President, ClearCell Power &middot; {pretty_date} &middot; '
                 f'{int(spec["read_minutes"])} min read</div>'
                 f'<div class="ccp-body"><p class="ccp-lede">{spec["lede"]}</p>{spec["body_html"]}</div>'
                 f'<div class="ccp-cta"><h3>{html.escape(spec["cta_title"])}</h3><p>{spec["cta_text"]}</p>'
                 f'<a class="ccp-btn" href="/contact">Talk to ClearCell Power</a></div>'
                 f'<div class="ccp-sources"><h4>Sources</h4>{sources}</div></main>')
    t, n = re.subn(r'<main class="ccp-wrap">.*?</main>', lambda m: main_html, t, count=1, flags=re.S)
    if n != 1:
        fail("template <main> not found")
    out_dir.mkdir(parents=True)
    (out_dir / "index.html").write_text(t)

    # Insights index: card at top of grid + JSON-LD hasPart
    idx_path = ROOT / "insights" / "index.html"
    idx = idx_path.read_text()
    card = (f'<a class="ccp-card" href="/insights/{slug}"><span>Insights</span><h2>{html.escape(spec["h1"])}</h2>'
            f'<p>{html.escape(spec["card"])}</p><span>Read article &rarr;</span></a>')
    if '<div class="ccp-grid">' not in idx:
        fail("insights index grid not found")
    idx = idx.replace('<div class="ccp-grid">', '<div class="ccp-grid">' + card, 1)
    m = re.search(r'<script type="application/ld\+json">(.*?)</script>', idx, re.S)
    data = json.loads(m.group(1))
    for node in data["@graph"]:
        if node.get("@type") == "CollectionPage":
            node.setdefault("hasPart", []).insert(0, {"@type": "Article", "headline": spec["h1"],
                                                      "url": url, "datePublished": date})
    idx = idx[:m.start(1)] + json.dumps(data, ensure_ascii=False) + idx[m.end(1):]
    idx_path.write_text(idx)

    # Sitemap
    sm_path = ROOT / "sitemap.xml"
    sm = sm_path.read_text()
    sm = re.sub(r"(<loc>https://clearcellpower\.com/insights</loc>\s*<lastmod>)[^<]*(</lastmod>)",
                lambda m: m.group(1) + date + m.group(2), sm)
    entry = (f"  <url>\n    <loc>{url}</loc>\n    <lastmod>{date}</lastmod>\n"
             f"    <changefreq>monthly</changefreq>\n    <priority>0.7</priority>\n  </url>\n")
    sm = sm.replace("</urlset>", entry + "</urlset>")
    sm_path.write_text(sm)

    # llms.txt
    ll_path = ROOT / "llms.txt"
    ll = ll_path.read_text().rstrip("\n")
    if "## Insights" not in ll:
        ll += "\n\n## Insights\n"
    ll += f"\n- [{spec['h1']}]({url}): {spec['card']}\n"
    ll_path.write_text(ll)

    print(f"OK: {url}")


if __name__ == "__main__":
    main()

# ClearCell Power Insights

Source for the Insights articles on https://clearcellpower.com/insights.

`site/` mirrors the matching files in the website's `public_html`:
`site/insights/` (index page and one folder per article), `site/sitemap.xml` and `site/llms.txt`.
A cron job on the GoDaddy cPanel account runs `deploy/sync.sh` every 15 minutes. It downloads
this repository and copies only those files to the live site, so whatever is on `main` goes live
within about 15 minutes. Because the sync overwrites `sitemap.xml` and `llms.txt`, edit those two
files here, never directly on the server.

`site/certifications/index.html` is kept here for reference only. `deploy/sync.sh` does not copy it, so
upload changes to it by hand in cPanel (`public_html/certifications/index.html`).

Every page carries the Google Analytics tag (G-1QXH367SZR) just before `</head>`. New articles inherit it from
the article template. Main-site pages are edited in cPanel and need the same tag.

## Publishing a new article

1. Write a JSON spec (see the docstring in `tools/new_article.py` for the fields).
2. Run `python3 tools/new_article.py spec.json --date YYYY-MM-DD`.
3. Commit and push to `main`.
4. Ping IndexNow for the new URL and `/insights` (key file: `/bc9e318290016eed291347417a630497.txt`).

Brand rules are enforced by the script: no em dashes, no banned names, no bullet lists. Confidential banned names go in tools/banned_private.txt, which is gitignored and must never be committed.

## Electricity rates pages

`site/insights/commercial-electricity-rates/` holds one page for all 50 states and one for each state in
`tools/rate_notes.json`. Every price, rank and date comes from `site/insights/site-check-prices/index.html`, so after
`python3 tools/update_prices.py` run `python3 tools/rate_pages.py` and commit what both of them changed. A state gets a
page only when `rate_notes.json` holds rules checked at the source for it. The share picture is `media/rates-share.jpg`,
uploaded by hand to `/assets/rates-share.jpg`; it carries no numbers. The script also writes the list
of states with a page into the price file, which is where Site Check gets its links to them.

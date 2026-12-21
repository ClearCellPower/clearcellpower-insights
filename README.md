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

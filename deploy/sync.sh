#!/bin/bash
# Runs from cron on the GoDaddy cPanel account (copy lives at ~/insights-sync/sync.sh).
# Downloads this repository and copies ONLY the Insights pages, sitemap.xml and
# llms.txt into public_html. Nothing else on the site can be changed by the repo.
BASE=/home/clearcellpower/insights-sync
WEB=/home/clearcellpower/public_html
URL=https://codeload.github.com/ClearCellPower/clearcellpower-insights/tar.gz/refs/heads/main
LOG=$BASE/deploy.log
TMP=$BASE/tmp
mkdir -p "$TMP"
rm -rf "$TMP"/*
if ! curl -fsSL --max-time 60 "$URL" -o "$BASE/main.tar.gz"; then
  echo "$(date -u +%FT%TZ) download failed" > "$LOG"; exit 1
fi
tar -xzf "$BASE/main.tar.gz" -C "$TMP" || { echo "$(date -u +%FT%TZ) extract failed" > "$LOG"; exit 1; }
SRC="$(find "$TMP" -mindepth 1 -maxdepth 1 -type d | head -1)/site"
if [ ! -f "$SRC/sitemap.xml" ] || [ ! -f "$SRC/llms.txt" ] || [ ! -f "$SRC/insights/index.html" ]; then
  echo "$(date -u +%FT%TZ) repo missing required files, nothing copied" > "$LOG"; exit 1
fi
changed=0
copy() {
  if ! cmp -s "$1" "$2"; then
    mkdir -p "$(dirname "$2")"
    cp "$1" "$2.tmp" && mv "$2.tmp" "$2" && changed=$((changed+1))
  fi
}
copy "$SRC/sitemap.xml" "$WEB/sitemap.xml"
copy "$SRC/llms.txt" "$WEB/llms.txt"
# Plain list file, not "< <(find ...)": /dev/fd is not available to cron on this host.
LIST=$BASE/files.txt
find "$SRC/insights" -type f -name 'index.html' > "$LIST"
if [ ! -s "$LIST" ]; then
  echo "$(date -u +%FT%TZ) could not list Insights pages" > "$LOG"; exit 1
fi
while IFS= read -r f; do
  copy "$f" "$WEB/${f#$SRC/}"
done < "$LIST"
echo "$(date -u +%FT%TZ) ok, files changed: $changed" > "$LOG"

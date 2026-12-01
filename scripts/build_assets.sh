#!/usr/bin/env bash
# Build offline dashboard assets: fonts, Cytoscape, Tailwind CSS.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
API="$ROOT/src/xray/api"
STATIC="$API/static"

mkdir -p "$STATIC/vendor" "$STATIC/fonts"

cp "$ROOT/node_modules/cytoscape/dist/cytoscape.min.js" "$STATIC/vendor/cytoscape.min.js"

copy_font() {
  local src="$1" dest="$2"
  cp "$ROOT/node_modules/@fontsource/$src" "$STATIC/fonts/$dest"
}

copy_font ibm-plex-sans/files/ibm-plex-sans-latin-400-normal.woff2 plex-sans-400.woff2
copy_font ibm-plex-sans/files/ibm-plex-sans-latin-600-normal.woff2 plex-sans-600.woff2
copy_font ibm-plex-serif/files/ibm-plex-serif-latin-400-normal.woff2 plex-serif-400.woff2
copy_font ibm-plex-serif/files/ibm-plex-serif-latin-600-normal.woff2 plex-serif-600.woff2
copy_font ibm-plex-mono/files/ibm-plex-mono-latin-400-normal.woff2 plex-mono-400.woff2

"$ROOT/node_modules/.bin/tailwindcss" \
  -i "$API/tailwind.css" \
  -o "$STATIC/app.css" \
  --minify

echo "assets: ok css=$(wc -c < "$STATIC/app.css") bytes cy=$(wc -c < "$STATIC/vendor/cytoscape.min.js") bytes"

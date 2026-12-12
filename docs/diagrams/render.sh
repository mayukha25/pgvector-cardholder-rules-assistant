#!/usr/bin/env bash
# Renders each Mermaid source in this folder to a PNG beside it (used by the PDF builders).
# Needs the Mermaid CLI: npm install -g @mermaid-js/mermaid-cli
# mermaid-config.json sets the shared spacing and font size for every diagram.
# Optional: MMDC_PUPPETEER_CONFIG=/path/to/puppeteer.json to choose the Chrome to use.
set -euo pipefail
cd "$(dirname "$0")"
args=(-c mermaid-config.json)
if [ -n "${MMDC_PUPPETEER_CONFIG:-}" ]; then args+=(-p "$MMDC_PUPPETEER_CONFIG"); fi
for src in [0-9][0-9]-*.mmd; do
  out="${src%.mmd}.png"
  mmdc "${args[@]}" -i "$src" -o "$out" -b white -s 2 -w 3000
  echo "rendered $out"
done

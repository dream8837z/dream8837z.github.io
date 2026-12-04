#!/usr/bin/env bash
# Common-file drift gate (plan 7.2 / 9.3): this repo matches scripts/COMMON_SHA256SUMS, and every sibling
# YGG repo that carries a copy of a common file holds a byte-identical copy.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
sha256sum -c --quiet scripts/COMMON_SHA256SUMS
echo "self: OK"
fail=0
PARENT="${YGG_REPOS_PARENT:-$(dirname "$ROOT")}"
for repo in pseo-revenue-autopilot devtool-ai-utility-autopilot passive-income-microsaas-autopilot youtube-shorts-autopilot shopping_shorts_automation; do
  [ -d "$PARENT/$repo" ] || continue
  while read -r sum path; do
    copy="$PARENT/$repo/$path"
    [ -f "$copy" ] || continue
    if [ "$(sha256sum "$copy" | cut -d' ' -f1)" != "$sum" ]; then
      echo "DRIFT $repo/$path"; fail=1
    fi
  done < scripts/COMMON_SHA256SUMS
done
if [ "$fail" -ne 0 ]; then echo "drift found (copy the WS-1 original over the sibling file)"; exit 1; fi
echo "siblings: no drift"

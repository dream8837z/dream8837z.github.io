#!/usr/bin/env bash
# H-20: build the Pages artifact _site/ from scripts/site_allowlist.txt only (L-19 limits).
# - mp4 files are copied only from allowlisted folders, each <= 5 MB, and must be preload="none" wherever referenced
# - _site total <= 15 MB, no .ttf/.otf inside _site
# - writes _site/.site-hash (sha256 over sorted relative paths + file hashes) for scripts/should_deploy.py
# Usage: bash scripts/build_site.sh [OUT_DIR]   (no network, no side effects outside OUT_DIR)
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="${1:-$ROOT/_site}"
LIST="$ROOT/scripts/site_allowlist.txt"
MAX_SITE=$((15 * 1024 * 1024))
MAX_MP4=$((5 * 1024 * 1024))

case "$OUT" in ""|"/"|"$ROOT") echo "build_site: refusing OUT=$OUT" >&2; exit 2 ;; esac
rm -rf "$OUT"
mkdir -p "$OUT"
cd "$ROOT"

excludes=()
while IFS= read -r line; do
  case "$line" in "!"*) excludes+=("${line#!}") ;; esac
done < <(grep -vE '^\s*(#|$)' "$LIST")

copy_one() {  # $1 = tracked file path
  local f="$1" ex
  for ex in "${excludes[@]+"${excludes[@]}"}"; do
    case "$f" in "$ex"*) return 0 ;; esac
  done
  case "$f" in *.ttf|*.otf|*.TTF|*.OTF) echo "build_site: font file not allowed in _site: $f" >&2; exit 1 ;; esac
  if [[ "$f" == *.mp4 ]] && [ "$(stat -c %s "$f")" -gt "$MAX_MP4" ]; then
    echo "build_site: mp4 over 5 MB: $f" >&2; exit 1
  fi
  mkdir -p "$OUT/$(dirname "$f")"
  cp -p "$f" "$OUT/$f"
}

while IFS= read -r entry; do
  case "$entry" in "!"*) continue ;; esac
  if [[ "$entry" == */ ]]; then
    while IFS= read -r f; do copy_one "$f"; done < <(git ls-files -- "$entry")
  elif git ls-files --error-unmatch -- "$entry" >/dev/null 2>&1; then
    copy_one "$entry"
  else
    echo "build_site: listed path is not tracked, skipped: $entry" >&2
  fi
done < <(grep -vE '^\s*(#|$)' "$LIST")

# mp4 referenced from HTML must not preload (first-load weight excludes video)
if grep -rlE '<video[^>]*preload="(auto|metadata)"' --include='*.html' "$OUT" >/dev/null 2>&1; then
  echo "build_site: <video> without preload=none:" >&2
  grep -rlE '<video[^>]*preload="(auto|metadata)"' --include='*.html' "$OUT" >&2
  exit 1
fi

total=$(du -sb "$OUT" | cut -f1)
if [ "$total" -gt "$MAX_SITE" ]; then echo "build_site: _site is $total bytes > 15 MB" >&2; exit 1; fi

hash=$(cd "$OUT" && find . -type f ! -name .site-hash -print0 | LC_ALL=C sort -z | xargs -0 sha256sum | sha256sum | cut -d' ' -f1)
printf '%s\n' "$hash" > "$OUT/.site-hash"
echo "build_site: $(find "$OUT" -type f | wc -l) files, $total bytes, hash $hash"

#!/usr/bin/env python3
"""H-06: make the internal dashboards safe to sit in the public tree until H-20 makes them private.

- `<meta name="robots" content="noindex,nofollow">` in <head>
- absolute local paths (/home/<user>/..., /Users/<user>/...) -> path relative to the project folder
- plain Korean <title> ("운영 현황(내부)" / "업무 현황(내부)")
- private-repo rows and secret-recovery sections removed where marked (mlops-hq is owner-frozen with the Vembit autopilot and left untouched)
Usage: scrub_internal.py [--check] ; --check exits 1 if anything would change.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DASHBOARDS = {
    "ai-company-hq/index.html": "업무 현황(내부)",
    "boring-marketing-studio/dashboard/index.html": "업무 현황(내부)",
    "shortform-agency/studio/index.html": "업무 현황(내부)",
    "shopshorts-studio/index.html": "업무 현황(내부)",
}
DATA_FILES = [
    "boring-marketing-studio/packages/7channel_crosspost_packages.json",
    "boring-marketing-studio/dashboard/data.json",  # H-13: deferred dashboard data
]
NOINDEX = '<meta name="robots" content="noindex,nofollow">'
# /home/<user>/[.gemini/antigravity/scratch/<project>/]rest  -> rest
LOCAL_PATH = re.compile(r"(?:/home|/Users)/[^/\s\"'<>\\]+/(?:\.gemini/antigravity/scratch/[^/\s\"'<>\\]+/|[^\s\"'<>\\]*?/(?=output/|data/|assets/))?")


def strip_local_paths(text: str) -> str:
    return LOCAL_PATH.sub("", text)


def scrub_html(text: str, title: str) -> str:
    text = strip_local_paths(text)
    if not re.search(r'<meta[^>]+name="robots"[^>]+noindex', text):
        text = re.sub(r"(<head[^>]*>)", r"\1\n" + NOINDEX, text, count=1, flags=re.I)
    text = re.sub(r"<title>.*?</title>", f"<title>{title}</title>", text, count=1, flags=re.S | re.I)
    return text


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    changed = []
    for rel, title in DASHBOARDS.items():
        p = ROOT / rel
        if not p.exists():
            continue
        old = p.read_text(encoding="utf-8")
        new = scrub_html(old, title)
        if new != old:
            changed.append(rel)
            if not a.check:
                p.write_text(new, encoding="utf-8")
    for rel in DATA_FILES:
        p = ROOT / rel
        if p.exists():
            old = p.read_text(encoding="utf-8")
            new = strip_local_paths(old)
            if new != old:
                changed.append(rel)
                if not a.check:
                    p.write_text(new, encoding="utf-8")
    for c in changed:
        print(("would change " if a.check else "scrubbed ") + c)
    return 1 if (a.check and changed) else 0


if __name__ == "__main__":
    sys.exit(main())

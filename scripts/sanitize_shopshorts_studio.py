#!/usr/bin/env python3
"""H-05: strip fabricated data from the shopshorts studio snapshot (generator lives in WS-5 vendor code).

- example.* placeholder links removed
- review-count claims ("12,480건", "실제 구매자 …", "작성자 … 리뷰") removed sentence by sentence
- visible "샘플 데이터" note; noindex is added by scrub_internal.py (H-06)
Usage: sanitize_shopshorts_studio.py [PATH] (default shopshorts-studio/index.html). Idempotent.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXAMPLE_URL = re.compile(r"https?://[^\s\"'<>]*example[^\s\"'<>]*", re.I)
CLAIM = re.compile(r"\d{1,3}(?:,\d{3})+\s*(?:건|개|명)|실제 구매자|작성자\s+\S+\s*리뷰|누적 리뷰\s*\d")
SENT = re.compile(r"(?<=[.!?。])\s+|(?<=다\.)\s*")
NOTE = ('<p class="sample-note" role="note" style="margin:0;padding:12px 16px;font-size:14px;">'
        "샘플 데이터: 이 화면의 상품·수치는 예시이며 실제 판매·리뷰 데이터가 아니에요.</p>")


def clean_str(s: str) -> str:
    s = EXAMPLE_URL.sub("", s)
    out_lines = []
    for line in s.split("\n"):
        if not CLAIM.search(line):
            out_lines.append(line)
            continue
        kept = [x for x in SENT.split(line) if x and not CLAIM.search(x)]
        if kept:
            out_lines.append(" ".join(kept))
    return "\n".join(out_lines)


def clean(o):
    if isinstance(o, dict):
        return {k: clean(v) for k, v in o.items()}
    if isinstance(o, list):
        return [clean(v) for v in o]
    if isinstance(o, str):
        return clean_str(o)
    return o


def sanitize(html: str) -> str:
    lines = html.split("\n")
    for i, line in enumerate(lines):
        m = re.match(r"^(const (?:RECORDS|ARCH_RECORDS|FLYWHEEL) = )(.*?)(;?)\s*$", line)
        if m:
            data = clean(json.loads(m.group(2)))
            lines[i] = m.group(1) + json.dumps(data, ensure_ascii=False) + ";"
    html = "\n".join(lines)
    html = EXAMPLE_URL.sub("", html)
    if 'class="sample-note"' not in html:
        html = re.sub(r"(<body[^>]*>)", r"\1\n" + NOTE, html, count=1)
    return html


def main(argv=None) -> int:
    path = Path((argv or sys.argv[1:] or [str(ROOT / "shopshorts-studio/index.html")])[0])
    old = path.read_text(encoding="utf-8")
    new = sanitize(old)
    if new != old:
        path.write_text(new, encoding="utf-8")
        print(f"sanitized {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""H-05: strip fabricated data from the shopshorts studio snapshot (generator lives in WS-5 vendor code).

- example.* placeholder links removed
- review-count claims ("12,480건", "실제 구매자 …", "작성자 … 리뷰") removed sentence by sentence
- visible "샘플 데이터" note; noindex is added by scrub_internal.py (H-06)
- ARCH_RECORDS topics keep identity fields only; figures survive only when data/shopshorts_arch_sources.json
  carries them with a cited source (total_budget, target_year, source). Storyboard cuts, hooks, titles and
  any other sentence with a number + unit (조·억·만·원·년·㎡·m·톤·개·명·%·층) are removed.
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
NUM_FACT = re.compile(r"\d[\d,.]*\s*(?:조|억|만|천|원|년|㎡|m\b|미터|톤|개|명|%|층|배)")
ARCH_KEEP = ("topic_id", "slug", "short_name", "location", "accent_hex", "twist_fact")
ARCH_SOURCED = ("total_budget", "target_year", "source")
ARCH_SOURCES = ROOT / "data/shopshorts_arch_sources.json"
NOTE = ('<p class="sample-note" role="note" style="margin:0;padding:12px 16px;font-size:14px;">'
        "샘플 데이터: 이 화면의 상품·수치는 예시이며 실제 판매·리뷰 데이터가 아니에요.</p>")


# Card line in the snapshot template: sourced figures with their source, nothing when absent.
# D3: the <br/> only separates a non-empty twist_fact from the sourced figures line (no leading blank line).
ARCH_FACT_JS = ("${a.topic.twist_fact || ''}${a.topic.source ? `${a.topic.twist_fact ? '<br/>' : ''}총 사업비 "
                "${a.topic.total_budget || '-'} · ${a.topic.target_year || '-'} (출처: ${a.topic.source})` : ''}")
ARCH_FACT_JS_V1 = ("${a.topic.twist_fact || ''}${a.topic.source ? `<br/>총 사업비 ${a.topic.total_budget || '-'} · "
                   "${a.topic.target_year || '-'} (출처: ${a.topic.source})` : ''}")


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


def drop_numeric_sentences(s: str) -> str:
    return " ".join(x for x in SENT.split(s) if x and not NUM_FACT.search(x)).strip()


def clean_arch_topic(topic: dict, sources: dict) -> dict:
    """Same rule as the WS-5 generator (studio_builder.clean_arch_topic): no unsourced figures."""
    out = {k: topic[k] for k in ARCH_KEEP if k in topic}
    if "short_name" in out:
        out["short_name"] = re.sub(r"\s*\([^)]*\d[^)]*\)", "", out["short_name"]).strip()
    out["twist_fact"] = drop_numeric_sentences(out.get("twist_fact", ""))
    src = sources.get(topic.get("topic_id"), {}) or (topic if topic.get("source") else {})
    if src.get("source"):
        out.update({k: src[k] for k in ARCH_SOURCED if src.get(k)})
    return out


def load_arch_sources(path: Path = ARCH_SOURCES) -> dict:
    return json.loads(path.read_text(encoding="utf-8")).get("topics", {}) if path.exists() else {}


def sanitize(html: str, arch_sources: dict | None = None) -> str:
    arch_sources = load_arch_sources() if arch_sources is None else arch_sources
    lines = html.split("\n")
    for i, line in enumerate(lines):
        m = re.match(r"^(const (?:RECORDS|ARCH_RECORDS|FLYWHEEL) = )(.*?)(;?)\s*$", line)
        if m:
            data = clean(json.loads(m.group(2)))
            if m.group(1).startswith("const ARCH_RECORDS"):
                data = [dict(a, topic=clean_arch_topic(a.get("topic", {}), arch_sources)) for a in data]
            lines[i] = m.group(1) + json.dumps(data, ensure_ascii=False) + ";"
    html = "\n".join(lines)
    html = EXAMPLE_URL.sub("", html)
    html = html.replace("${a.topic.twist_fact}</div>", ARCH_FACT_JS + "</div>")
    html = html.replace(ARCH_FACT_JS_V1, ARCH_FACT_JS)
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

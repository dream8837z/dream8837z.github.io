"""7-Day Omnichannel Promotion Pack Generator (Threads + YouTube Community + Naver Blog SEO + LinkedIn) with UTM Attribution."""

from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any, Dict, List

from agency_engine.config import AgencyConfig, ClientBrief
from agency_engine.hooks_library import HooksLibrary

BASE_PUBLIC_URL = "https://dream8837z.github.io/shortform-agency/"

# Plan 4.1/4.2: no hype, no unsourced numbers (F2: SLA numbers only via data/sla.json, which is empty), no emoji,
# no em dash, 합니다체 for B2B copy. Topics follow the shortform guides in data/topic_matrix.json.
DAY_PLANS: List[Dict[str, str]] = [
    {"day": "1", "industry_slug": "clinic", "industry_ko": "병원·클리닉", "topic": "환자 질문으로 시작하는 병원 숏폼", "a": "설명형 영상", "b": "홍보형 영상", "naver_kw": "병원 숏폼 제작"},
    {"day": "2", "industry_slug": "lawyer", "industry_ko": "법률·세무", "topic": "광고 규정 안에서 만드는 법률 숏폼", "a": "일반 정보 영상", "b": "사례 홍보 영상", "naver_kw": "변호사 숏폼 제작"},
    {"day": "3", "industry_slug": "clinic", "industry_ko": "치과", "topic": "원장님이 진료실에서 찍는 치과 숏폼", "a": "진료실 촬영", "b": "스튜디오 촬영", "naver_kw": "치과 숏폼 제작"},
    {"day": "4", "industry_slug": "instructor", "industry_ko": "교육·강의", "topic": "오답 하나로 시작하는 강의 숏폼", "a": "무료 강의 안내", "b": "유료 광고", "naver_kw": "강의 숏폼 편집"},
    {"day": "5", "industry_slug": "local", "industry_ko": "로컬 매장", "topic": "대표 메뉴와 위치를 담는 매장 숏폼", "a": "직접 편집", "b": "편집 맡기기", "naver_kw": "매장 숏폼 편집"},
    {"day": "6", "industry_slug": "clinic", "industry_ko": "병원·클리닉", "topic": "의료광고 기준을 지키는 설명형 숏폼", "a": "설명형 대본", "b": "후기형 대본", "naver_kw": "의료광고 기준 숏폼"},
    {"day": "7", "industry_slug": "lawyer", "industry_ko": "전문직", "topic": "상담 문의로 이어지는 전문직 숏폼", "a": "월 단위 제작", "b": "건별 제작", "naver_kw": "전문직 숏폼 제작"},
]


class OmnichannelPromoAutopilot:
    """Generates a ready-to-post 7-day multi-channel promotion calendar with per-channel UTM tracking links."""

    def __init__(self, config: AgencyConfig) -> None:
        self.config = config
        self.promo_dir = self.config.output_dir / "promo_pack"
        self.promo_dir.mkdir(parents=True, exist_ok=True)

    def generate_7day_pack(self, run_date: str) -> Dict[str, Any]:
        hooks_lib = HooksLibrary()
        days_out: List[Dict[str, Any]] = []

        for plan in DAY_PLANS:
            brief = ClientBrief(
                client_id=f"day{plan['day']}_{plan['industry_slug']}",
                client_name=plan["industry_ko"],
                industry=plan["industry_ko"],
                topic=plan["topic"],
                compare_a=plan["a"],
                compare_b=plan["b"],
                cta_action="댓글에 '체크리스트' 남기기",
            )
            # Only hooks that pass the shared copy rules (plan 4.1) are used; otherwise the topic line stands in.
            from agency_engine.site_templates import _lint_module

            lint = _lint_module()
            clean = [h["rendered_hook"] for h in hooks_lib.match_for_brief(brief, top_k=10)
                     if not lint.lint_text(h["rendered_hook"]) and "—" not in h["rendered_hook"]]
            h2 = clean[0] if clean else plan["topic"]

            d = plan["day"]
            slug = plan["industry_slug"]
            u_threads = f"{BASE_PUBLIC_URL}?industry={slug}&utm_source=threads&utm_medium=organic_social&utm_campaign=7day_sprint&utm_content=day{d}"
            u_yt = f"{BASE_PUBLIC_URL}?industry={slug}&utm_source=youtube_community&utm_medium=organic_social&utm_campaign=7day_sprint&utm_content=day{d}"
            u_naver = f"{BASE_PUBLIC_URL}?industry={slug}&utm_source=naver_blog&utm_medium=seo&utm_campaign=7day_sprint&utm_content=day{d}"
            u_li = f"{BASE_PUBLIC_URL}?industry={slug}&utm_source=linkedin&utm_medium=b2b_social&utm_campaign=7day_sprint&utm_content=day{d}"

            channels = {
                "threads": {
                    "utm_url": u_threads,
                    "copy": (
                        f"{plan['topic']}\n\n"
                        f"{plan['industry_ko']} 대표님이 휴대폰으로 촬영해 보내 주시면 대본, 자막, 편집, 업로드 문구는 숏폼랩이 준비합니다.\n"
                        "업종별 촬영 전 점검표와 진행 과정은 아래 페이지에 정리해 두었습니다.\n"
                        f"{u_threads}"
                    ),
                },
                "youtube_community": {
                    "utm_url": u_yt,
                    "copy": (
                        f"[투표] {plan['industry_ko']} 숏폼을 만들 때 가장 어려운 부분은 무엇인가요?\n"
                        "1) 첫 문장 정하기\n"
                        "2) 편집과 자막 작업\n"
                        "3) 영상을 본 분이 문의로 이어지게 하기\n\n"
                        f"업종별 점검표 보기: {u_yt}"
                    ),
                },
                "naver_blog_seo": {
                    "target_keyword": plan["naver_kw"],
                    "utm_url": u_naver,
                    "copy": (
                        f"# {plan['naver_kw']}, 촬영 전에 정할 세 가지\n\n"
                        f"> {h2}\n\n"
                        f"## {plan['a']}과 {plan['b']} 중 무엇이 맞을까\n"
                        "보는 사람이 실제로 궁금해하는 질문 하나를 골라 답하는 영상이 끝까지 보는 비율이 높습니다. 업종마다 광고 규정이 달라 결과를 약속하는 표현은 대본 단계에서 뺍니다.\n\n"
                        "## 대표님이 하실 일\n"
                        "- 휴대폰으로 세로 촬영해 보내 주시기\n"
                        "- 대본 초안과 편집본을 확인하고 수정할 부분 알려 주시기\n\n"
                        "## 숏폼랩이 준비하는 것\n"
                        "- 대본 초안, 자막, 편집, 업로드용 제목과 설명 초안\n\n"
                        f"[업종별 점검표와 진행 과정 보기]({u_naver})"
                    ),
                },
                "linkedin": {
                    "utm_url": u_li,
                    "copy": (
                        f"{plan['industry_ko']} 대표님과 마케팅 담당자분께 공유합니다.\n\n"
                        f"{plan['topic']}을 준비할 때는 촬영보다 주제 선정과 광고 규정 확인에 시간이 더 듭니다. "
                        "숏폼랩은 업종별 점검표로 주제와 표현을 먼저 정리한 뒤 대본, 편집, 자막을 맡습니다.\n\n"
                        f"진행 과정과 점검표: {u_li}"
                    ),
                },
            }

            day_entry = {
                "day": int(d),
                "industry": plan["industry_ko"],
                "industry_slug": slug,
                "naver_keyword": plan["naver_kw"],
                "channels": channels,
            }
            days_out.append(day_entry)

            # Write individual day markdown
            md_parts = [f"# {d}회차 게시 문구 ({plan['industry_ko']}, {run_date})", ""]
            for ch_name, ch_data in channels.items():
                md_parts.append(f"## {ch_name.upper()}\n- UTM: `{ch_data['utm_url']}`\n\n```text\n{ch_data['copy']}\n```\n")
            (self.promo_dir / f"day{d}.md").write_text("\n".join(md_parts), encoding="utf-8")

        json_path = self.promo_dir / "7day_omnichannel_pack.json"
        json_path.write_text(json.dumps({"run_date": run_date, "days": days_out}, ensure_ascii=False, indent=2), encoding="utf-8")

        dash_path = self.promo_dir / "copy_paste_dashboard.html"
        dash_path.write_text(self._build_dashboard_html(days_out, run_date), encoding="utf-8")

        return {
            "json_path": str(json_path),
            "dashboard_html": str(dash_path),
            "total_days": len(days_out),
            "total_posts": len(days_out) * 4,
        }

    def _build_dashboard_html(self, days: List[Dict[str, Any]], run_date: str) -> str:
        blocks = []
        for d in days:
            cards = []
            for ch_k, ch_v in d["channels"].items():
                el_id = f"d{d['day']}_{ch_k}"
                cards.append(
                    f"<div class='card'><div class='hd'><strong>{html.escape(ch_k.upper())}</strong>"
                    f"<button onclick=\"navigator.clipboard.writeText(document.getElementById('{el_id}').textContent)\">복사</button></div>"
                    f"<pre id='{el_id}'>{html.escape(ch_v['copy'])}</pre></div>"
                )
            blocks.append(f"<h2>{d['day']}회차 · {html.escape(d['industry'])} (SEO: {html.escape(d['naver_keyword'])})</h2><div class='grid'>{''.join(cards)}</div>")

        return f"""<!DOCTYPE html><html lang="ko"><head><meta charset="UTF-8"><meta name="robots" content="noindex,nofollow"><title>숏폼랩 게시 문구 모음(내부)</title>
<style>body{{margin:0;background:#09090b;color:#fafafa;font-family:-apple-system,sans-serif;padding:28px;max-width:1200px;margin:0 auto;}}
h1{{margin:0 0 8px;}}h2{{margin:28px 0 12px;color:#f5c451;font-size:17px;}}.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(270px,1fr));gap:12px;}}
.card{{background:#111114;border:1px solid #27272a;border-radius:10px;padding:14px;}}.hd{{display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;}}
button{{background:#fafafa;color:#09090b;border:none;padding:5px 10px;border-radius:6px;font-weight:700;cursor:pointer;}}
pre{{white-space:pre-wrap;font-size:12px;color:#d4d4d8;background:#09090b;padding:10px;border-radius:8px;max-height:220px;overflow-y:auto;margin:0;}}</style></head>
<body><h1>채널별 게시 문구 ({run_date})</h1><p style="color:#a1a1aa">Threads, YouTube 커뮤니티, 네이버 블로그, LinkedIn용 초안입니다. 링크마다 채널별 UTM이 붙어 있습니다.</p>{''.join(blocks)}</body></html>"""

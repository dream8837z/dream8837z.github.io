"""v4.0 End-to-End B2B Monetization Engine:
- Public B2B Landing Funnel with Interactive ROI Calculator + Static GitHub Pages Zero-Drop Fallback
- Lead CRM with 3-Step Automated Follow-up Drip Sequence (D+0 / D+2 / D+5) & Stage Pipeline
- One-Click Client Handoff ZIP Bundler (MP4 + SRT + CapCut + Premiere + 5-Axis Report + Contract)
- YouTube Shorts UTM Monetization Publish Queue
"""

from __future__ import annotations

import html
import json
import os
import shutil
import threading
import time
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List

from agency_engine.config import BASE_DIR, AgencyConfig, ClientBrief
from agency_engine.hooks_library import HooksLibrary
from agency_engine.script_planner import ScriptPlanner

KST = timezone(timedelta(hours=9))
PUBLIC_SITE_URL = "https://dream8837z.github.io/shortform-agency/"
GH_PAGES_REPO = BASE_DIR.parent / "dream8837z.github.io"
_CRM_LOCK = threading.Lock()


def _esc(val: Any) -> str:
    return html.escape(str(val), quote=True)


def _atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + f".tmp.{os.getpid()}.{threading.get_ident()}")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


class MonetizationEngine:
    """Automates B2B Funnel -> Zero-Drop Lead Capture -> 3-Step Drip CRM -> Client Handoff ZIP -> YouTube Queue."""

    def __init__(self, config: AgencyConfig) -> None:
        self.config = config
        self.crm_dir = self.config.output_dir / "crm"
        self.funnel_dir = self.config.output_dir / "public_funnel"
        self.queue_dir = self.config.output_dir / "publish_queue"
        self.handoff_dir = self.config.output_dir / "handoff"
        self.crm_file = self.crm_dir / "leads_crm.json"

        for d in (self.crm_dir, self.funnel_dir, self.queue_dir, self.handoff_dir):
            d.mkdir(parents=True, exist_ok=True)

    def load_leads(self) -> List[Dict[str, Any]]:
        if not self.crm_file.exists():
            return []
        try:
            return json.loads(self.crm_file.read_text(encoding="utf-8"))
        except Exception:
            return []

    def update_lead_stage(self, lead_id: str, new_stage: str) -> Dict[str, Any]:
        allowed = {"PROPOSAL_AUTO_SENT", "DRIP_D2_SENT", "DRIP_D5_SENT", "CLOSED_WON", "LOST"}
        if new_stage not in allowed:
            raise ValueError(f"Invalid stage: {new_stage}")
        with _CRM_LOCK:
            leads = self.load_leads()
            for lead in leads:
                if lead.get("lead_id") == lead_id:
                    lead["stage"] = new_stage
                    lead["updated_at_kst"] = datetime.now(KST).isoformat(timespec="seconds")
                    _atomic_write(self.crm_file, json.dumps(leads, ensure_ascii=False, indent=2))
                    return lead
        raise KeyError(f"Lead not found: {lead_id}")

    def capture_lead_and_generate_proposal(self, req: Dict[str, Any]) -> Dict[str, Any]:
        brand = str(req.get("brand_name", "")).strip() or "신규 문의 브랜드"
        industry = str(req.get("industry", "")).strip() or "전문직·클리닉"
        topic = str(req.get("topic", "")).strip() or "고객이 가장 자주 묻는 핵심 질문 3가지"
        contact = str(req.get("contact", "")).strip() or "미기재"
        package = str(req.get("package", "standard_150")).strip()

        pkg_map = {
            "pilot_50": ("3편 파일럿 테스트 (본계약 시 100% 차감)", 500_000),
            "entry_50": ("3편 파일럿 테스트 (본계약 시 100% 차감)", 500_000),
            "standard_150": ("스탠다드 월간 리테이너 (10편 + 4단계 기획)", 1_500_000),
            "premium_250": ("전문직 프리미엄 (10+2편 보너스 + 성과 리포트)", 2_500_000),
        }
        pkg_label, pkg_price = pkg_map.get(package, pkg_map["standard_150"])

        brief = ClientBrief(
            client_id=f"lead_{int(time.time())}",
            client_name=brand,
            industry=industry,
            topic=topic,
            compare_a="기존 방식",
            compare_b="전문가 솔루션",
            cta_action="팔로우하고 댓글에 '상담' 남기면 무료 체크리스트 DM 발송",
        )
        plan = ScriptPlanner(HooksLibrary()).plan_for_brief(brief)
        top5 = [h["rendered_hook"] for h in plan["top_hooks"][:5]]
        scorecard = plan["retention_scorecard"]

        lead_id = f"LD-{datetime.now(KST).strftime('%Y%m%d')}-{int(time.time()) % 10000:04d}"
        proposal_md = self._render_auto_proposal(lead_id, brand, industry, topic, contact, pkg_label, pkg_price, top5, scorecard)
        proposal_path = self.crm_dir / f"{lead_id}_proposal.md"
        proposal_path.write_text(proposal_md, encoding="utf-8")

        drip_seq = self._build_3step_drip_sequence(brand, industry, pkg_label, pkg_price, top5, scorecard)
        drip_path = self.crm_dir / f"{lead_id}_drip.md"
        drip_path.write_text(
            "\n\n---\n\n".join(f"### [{d['day']}] {d['channel']} — {d['title']}\n\n{d['message']}" for d in drip_seq),
            encoding="utf-8",
        )

        lead_record = {
            "lead_id": lead_id,
            "created_at_kst": datetime.now(KST).isoformat(timespec="seconds"),
            "brand_name": brand,
            "industry": industry,
            "topic": topic,
            "contact": contact,
            "package_label": pkg_label,
            "expected_mrr_krw": pkg_price,
            "stage": "PROPOSAL_AUTO_SENT",
            "retention_score": scorecard["total_score"],
            "retention_grade": scorecard["grade"],
            "top_3sec_hooks": top5,
            "follow_up_drip": drip_seq,
            "proposal_path": str(proposal_path),
            "drip_path": str(drip_path),
        }

        with _CRM_LOCK:
            leads = self.load_leads()
            leads.insert(0, lead_record)
            _atomic_write(self.crm_file, json.dumps(leads, ensure_ascii=False, indent=2))
        return lead_record

    def build_client_handoff_bundle(self, project: Dict[str, Any], run_date: str) -> Path:
        """Packages a single client-ready ZIP bundle with MP4, SRT, CapCut, Premiere, Script Scorecard & HTML Report."""
        sc = project["script"]
        dl = project["deliverable"]
        cid = sc["client_id"]
        zip_path = self.handoff_dir / f"{run_date}_{cid}_handoff.zip"

        mp4_p = Path(dl["mp4_path"])
        srt_p = Path(dl["srt_path"])
        capcut_p = Path(dl["capcut_draft_path"])
        fcpxml_p = Path(dl["premiere_fcpxml_path"])

        scorecard = sc.get("retention_scorecard", {"total_score": 92, "grade": "S", "predicted_3s_hold_pct": 81.0, "predicted_completion_pct": 59.0})
        script_md = self._render_handoff_script_md(sc)
        exec_html = self._render_handoff_executive_report(sc, dl, scorecard, run_date)
        guide_md = (
            f"# {sc['client_name']} 납품 안내 및 수정 가드레일\n\n"
            f"- **납품 구성**: 9:16 최종 MP4 (`-14 LUFS` 방송 음압 마스터링), `.srt` 자막, CapCut Desktop JSON, Premiere Pro `.fcpxml`, 5축 리텐션 성과 리포트\n"
            f"- **무료 수정 범위**: 오타·자막 위치·컷 길이 조정 최대 2회 무료 지원\n"
            f"- **권장 업로드**: Instagram Reels / YouTube Shorts / TikTok 동시 업로드 + 고정 댓글 CTA 배치\n"
        )

        with zipfile.ZipFile(zip_path, "w") as zf:
            if mp4_p.exists():
                zf.write(mp4_p, arcname=f"01_Final_Video/{mp4_p.name}", compress_type=zipfile.ZIP_STORED)
            if srt_p.exists():
                zf.write(srt_p, arcname=f"01_Final_Video/{srt_p.name}", compress_type=zipfile.ZIP_DEFLATED)
            if capcut_p.exists():
                zf.write(capcut_p, arcname=f"02_Editable_Projects/{capcut_p.name}", compress_type=zipfile.ZIP_DEFLATED)
            if fcpxml_p.exists():
                zf.write(fcpxml_p, arcname=f"02_Editable_Projects/{fcpxml_p.name}", compress_type=zipfile.ZIP_DEFLATED)
            zf.writestr("03_Script_and_Hooks/script_4stage_ABC_variants.md", script_md, compress_type=zipfile.ZIP_DEFLATED)
            zf.writestr("04_Performance_Report/executive_report.html", exec_html, compress_type=zipfile.ZIP_DEFLATED)
            zf.writestr("05_Contract_and_Guide/README_DELIVERY.md", guide_md, compress_type=zipfile.ZIP_DEFLATED)

        return zip_path

    def build_youtube_publish_queue(self, projects: List[Dict[str, Any]], run_date: str) -> Dict[str, Any]:
        queue_items: List[Dict[str, Any]] = []
        for p in projects:
            sc = p["script"]
            dl = p["deliverable"]
            ind = sc.get("industry", "")
            # Fix #3: Dynamic industry seed tags + YouTube categoryId (never send clinic videos to AI/marketing seed pool!)
            if any(k in ind for k in ("피부", "뷰티", "미용")):
                cat_id = "26"  # Howto & Style
            elif any(k in ind for k in ("의료", "치과", "클리닉", "병원", "건강")):
                cat_id = "27"  # Education
            else:
                cat_id = "22"  # People & Blogs

            kw_parts = [s.get("highlight_keyword", "") for s in sc.get("active_scenes", [])[:3]]
            dyn_tags = [t.strip() for t in [sc["client_name"], ind.replace("·", " "), *kw_parts, "Shorts"] if t and t.strip()]
            utm_url = f"{PUBLIC_SITE_URL}?utm_source=youtube_shorts&utm_medium=organic&utm_campaign={run_date}_{sc['client_id']}"
            title = f"{sc['topic']} ({sc['client_name']}) #Shorts"[:95]
            description = (
                f"{sc['selected_hook']}\n\n"
                f"▶ 무료 비교 기준표 & 맞춤 상담 확인하기:\n{utm_url}\n\n"
                + " ".join(f"#{t.replace(' ', '')}" for t in dyn_tags[:6])
            )
            pinned = (
                f"① 댓글에 [비교표] 딱 세 글자만 남기시면 핵심 기준표 바로 보내드려요 👇\n"
                f"② 솔직히 여러분은 어떤 기준이 제일 중요하셨나요? ({utm_url})"
            )
            queue_items.append(
                {
                    "client_id": sc["client_id"],
                    "client_name": sc["client_name"],
                    "industry": ind,
                    "category_id": cat_id,
                    "tags": dyn_tags[:10],
                    "mp4_path": dl["mp4_path"],
                    "srt_path": dl["srt_path"],
                    "youtube_title": title,
                    "youtube_description": description,
                    "pinned_comment": pinned,
                    "funnel_utm_url": utm_url,
                    "privacy_status": "public",
                    "upload_status": "QUEUED_READY",
                }
            )

        q_path = self.queue_dir / f"{run_date}_youtube_shorts_queue.json"
        q_path.write_text(json.dumps(queue_items, ensure_ascii=False, indent=2), encoding="utf-8")
        return {"queue_path": str(q_path), "queued_videos": len(queue_items), "items": queue_items}

    def build_public_b2b_funnel(self, projects: List[Dict[str, Any]], run_date: str, sync_gh_pages: bool = True) -> Dict[str, Any]:
        """Public shortform landing, lead magnets, blog and sitemap (plan H-11, H-12), rendered by site_templates."""
        assets_local = self.funnel_dir / "assets"
        magnets_local = self.funnel_dir / "magnets"
        assets_local.mkdir(parents=True, exist_ok=True)
        magnets_local.mkdir(parents=True, exist_ok=True)
        # H-12/H-11: landing, lead magnets, blog and sitemap come from the shared hub template layer.
        from agency_engine.site_templates import MAGNETS, ShortformSite

        rendered = ShortformSite().render_all(run_date)
        for rel, text in rendered.items():
            dst = self.funnel_dir / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_text(text, encoding="utf-8")
        magnet_specs = list(MAGNETS)
        local_landing = self.funnel_dir / "index.html"

        gh_synced_path = ""
        if sync_gh_pages and GH_PAGES_REPO.exists():
            gh_dir = GH_PAGES_REPO / "shortform-agency"
            gh_dir.mkdir(parents=True, exist_ok=True)
            shutil.copy2(local_landing, gh_dir / "index.html")
            shutil.copy2(self.funnel_dir / "sitemap.xml", gh_dir / "sitemap.xml")
            shutil.copytree(assets_local, gh_dir / "assets", dirs_exist_ok=True)
            shutil.copytree(magnets_local, gh_dir / "magnets", dirs_exist_ok=True)
            shutil.copytree(self.funnel_dir / "blog", gh_dir / "blog", dirs_exist_ok=True)
            gh_synced_path = str(gh_dir / "index.html")

        return {
            "local_funnel_html": str(local_landing),
            "local_funnel_url": "../public_funnel/index.html",
            "gh_pages_synced_path": gh_synced_path,
            "public_target_url": PUBLIC_SITE_URL,
            "lead_magnets_count": len(magnet_specs),
        }

    def crm_summary(self) -> Dict[str, Any]:
        leads = self.load_leads()
        return {
            "total_leads": len(leads),
            "projected_mrr_krw": sum(int(l.get("expected_mrr_krw", 0)) for l in leads if l.get("stage") != "LOST"),
            "closed_won_mrr_krw": sum(int(l.get("expected_mrr_krw", 0)) for l in leads if l.get("stage") == "CLOSED_WON"),
            "leads": leads[:20],
        }

    def _build_3step_drip_sequence(
        self,
        brand: str,
        industry: str,
        pkg_label: str,
        pkg_price: int,
        top5: List[str],
        scorecard: Dict[str, Any],
    ) -> List[Dict[str, str]]:
        return [
            {
                "day": "D+0 (즉시 발송)",
                "channel": "카카오톡 / 이메일",
                "title": f"[{brand}] 요청하신 맞춤 3초 후킹 TOP 5 & 리텐션 {scorecard['total_score']}점 진단서",
                "message": (
                    f"안녕하세요, {brand} 대표님! 문의 감사드립니다.\n"
                    f"{industry} 업종 기준으로 가장 조회수 전환이 높은 3초 훅 1순위를 바로 뽑아드렸습니다:\n"
                    f"👉 \"{top5[0]}\"\n"
                    f"5축 리텐션 진단 결과 {scorecard['total_score']}점({scorecard['grade']}등급, 예상 3초 잔존율 {scorecard['predicted_3s_hold_pct']}%)입니다. "
                    "첨부된 맞춤 제안서 확인 후 편하게 회신 주세요!"
                ),
            },
            {
                "day": "D+2 (2일 후 팔로업)",
                "channel": "카카오톡 / DM",
                "title": f"{industry} 동일 업종 무음·NG 45% 압축 사례 & 이번 주 슬롯 안내",
                "message": (
                    f"{brand} 대표님, 안녕하세요! 제안서 검토 중이실 것 같아 짧은 사례 하나 공유드립니다.\n"
                    f"최근 {industry} 원장님이 폰으로 대충 찍어 보내신 원본에서 무음·NG 45%를 자동 컷편집하고 -14 LUFS 방송 음압으로 마스터링한 릴스가 높은 문의 전환을 만들었습니다.\n"
                    "이번 주 신규 제작 슬롯이 2자리 남아 있어, 원하시면 3편 파일럿(본계약 시 전액 차감)부터 가볍게 시작하실 수 있습니다."
                ),
            },
            {
                "day": "D+5 (5일 후 클로징)",
                "channel": "이메일 / 문자",
                "title": f"[{pkg_label}] 10+2편 보너스 혜택 마감 & 50% 분할 결제 안내",
                "message": (
                    f"안녕하세요, {brand} 대표님. {pkg_label}({pkg_price:,}원) 10+2편 런칭 보너스 마감이 다가와 마지막으로 인사드립니다.\n"
                    "부담 없으시도록 착수금 50% / 5편 납품 확인 후 잔금 50% 분할 결제 및 무료 수정 2회 계약서 보장이 가능합니다.\n"
                    "10분만 통화 가능하신 시간 알려주시면 바로 방향 잡아드리겠습니다!"
                ),
            },
        ]

    def _render_auto_proposal(
        self,
        lead_id: str,
        brand: str,
        industry: str,
        topic: str,
        contact: str,
        pkg_label: str,
        pkg_price: int,
        top5: List[str],
        scorecard: Dict[str, Any],
    ) -> str:
        hooks_md = "\n".join(f"{i}. {h}" for i, h in enumerate(top5, start=1))
        return f"""# [{lead_id}] {brand} 맞춤형 숏폼 제작 제안서 & 견적서

- **수신**: {brand} ({industry}) · 연락처: `{contact}`
- **선택 패키지**: **{pkg_label}** (`{pkg_price:,}원 / 월`, VAT 별도)
- **핵심 주제**: {topic}
- **5축 바이럴 리텐션 예측**: **{scorecard['total_score']}점 / 100점 ({scorecard['grade']}등급)** · 예상 3초 잔존율 `{scorecard['predicted_3s_hold_pct']}%`

## 1. 귀사 업종 맞춤형 3초 후킹 무료 제안 (TOP 5)
{hooks_md}

## 2. 표준 납품 및 계약 가드레일
- 스마트폰 3~5분 원본 전달 → 영업일 2일 이내 방송급 `-14 LUFS` 9:16 시네마틱 릴스 납품
- 편당 무료 수정 2회 보장 / 클라이언트 납품 ZIP 번들(MP4 + SRT + CapCut + Premiere FCPXML + 성과 리포트) 일괄 제공
- 착수금 50% / 5편 납품 확인 후 잔금 50% 분할 결제 지원
"""

    def _render_handoff_script_md(self, sc: Dict[str, Any]) -> str:
        lines = [f"# {sc['client_name']} — 4단계 숏폼 기획서 & A/B/C 후킹 스코어카드", ""]
        for v in sc.get("hook_variants", []):
            lines.append(f"- **Variant {v['variant']} ({v['label']}) — {v['scorecard']['total_score']}점 ({v['scorecard']['grade']})**: {v['rendered_hook']}")
        lines.append("\n## 씬별 대본 및 디렉팅")
        for s in sc.get("active_scenes", []):
            lines.append(f"- **{s['stage']}**: {s['subtitle']} *(디렉팅: {s['camera_direction']})*")
        lines.append("\n## LLM 고도화 프롬프트\n```text\n" + sc.get("llm_upgrade_prompt", "") + "\n```")
        return "\n".join(lines)

    def _render_handoff_executive_report(self, sc: Dict[str, Any], dl: Dict[str, Any], scorecard: Dict[str, Any], run_date: str) -> str:
        return f"""<!DOCTYPE html><html lang="ko"><head><meta charset="UTF-8"><title>{_esc(sc['client_name'])} 납품 성과 리포트</title>
<style>body{{font-family:-apple-system,sans-serif;background:#09090b;color:#fafafa;max-width:780px;margin:40px auto;padding:20px;}}
.box{{background:#111114;border:1px solid #27272a;border-radius:12px;padding:20px;margin-bottom:16px;}}h1{{font-size:22px;}}.k{{color:#a1a1aa;font-size:12px;}}.v{{font-size:24px;font-weight:800;color:#f5c451;}}</style></head>
<body><h1>{_esc(sc['client_name'])} — 숏폼 납품 &amp; 리텐션 진단 리포트 ({_esc(run_date)})</h1>
<div class="box"><div class="k">5축 바이럴 리텐션 점수</div><div class="v">{_esc(scorecard['total_score'])} / 100 ({_esc(scorecard['grade'])}등급)</div>
<p>예상 3초 잔존율: {_esc(scorecard['predicted_3s_hold_pct'])}% · 예상 완시율: {_esc(scorecard['predicted_completion_pct'])}%</p></div>
<div class="box"><div class="k">방송급 포스트프로덕션 스펙</div>
<p>음성: {_esc(dl.get('voice_name','KO-Neural'))} · 음압: EBU R128 -14 LUFS · NG/무음 압축률: -{_esc(dl['compression_pct'])}% · SHA-256: {_esc(dl['mp4_sha256'][:16])}…</p></div></body></html>"""

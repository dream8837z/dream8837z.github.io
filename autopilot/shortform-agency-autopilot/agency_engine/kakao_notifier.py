"""Daily shortform summary text (step summary only). Kakao sending moved to WS-4 unified report (H-16a)."""

from __future__ import annotations

import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict

from agency_engine.config import BASE_DIR, AgencyConfig
from agency_engine.evolution_engine import load_learned_policy

KST = timezone(timedelta(hours=9))
PUBLIC_URL = "https://dream8837z.github.io/shortform-agency/"


def build_daily_kakao_summary(config: AgencyConfig | None = None, run_date: str | None = None) -> str:
    cfg = config or AgencyConfig()
    date_str = run_date or datetime.now(KST).strftime("%Y-%m-%d")
    policy = load_learned_policy()

    # 1. Shortform Agency manifest metrics
    proj_count = 0
    avg_comp = 0.0
    manifests = sorted(cfg.output_dir.glob("*_agency_manifest.json"))
    if manifests:
        try:
            m = json.loads(manifests[-1].read_text(encoding="utf-8"))
            proj_count = len(m.get("projects", []))
            avg_comp = float(m.get("avg_compression_pct", 0.0))
        except Exception:
            pass

    # 2. CRM leads & projected MRR
    leads_count = 0
    mrr = 0
    crm_file = cfg.output_dir / "crm" / "leads_crm.json"
    if crm_file.exists():
        try:
            leads = json.loads(crm_file.read_text(encoding="utf-8"))
            leads_count = len(leads)
            mrr = sum(int(l.get("expected_mrr_krw", 0)) for l in leads if l.get("stage") != "LOST")
        except Exception:
            pass

    # 3. YouTube Shorts publish result
    yt_status = "대기"
    yt_log = cfg.output_dir / "publish_queue" / "last_publish_result.json"
    if yt_log.exists():
        try:
            yl = json.loads(yt_log.read_text(encoding="utf-8"))
            yt_status = yl.get("mode", "확인완료")
        except Exception:
            pass

    # 4. Daily SEO blog status
    blog_url = f"{PUBLIC_URL}blog/"
    dispatch_logs = sorted((cfg.output_dir / "promo_pack").glob("*_dispatch_log.json"))
    if dispatch_logs:
        try:
            dl = json.loads(dispatch_logs[-1].read_text(encoding="utf-8"))
            blog_url = dl.get("seo_blog_published", {}).get("public_url", blog_url)
        except Exception:
            pass

    return (
        f"[오후 6시 무인 자동화 일일 리포트 · {date_str}]\n\n"
        f"▶ 숏폼 에이전시 (Gen #{policy.get('generation', 0)} · v{policy.get('policy_version', 1)})\n"
        f"• 렌더링 릴스: {proj_count}편 (무음·NG -{avg_comp}%)\n"
        f"• YouTube 배포: {yt_status}\n"
        f"• CRM 리드: {leads_count}건 (예상 MRR {mrr:,}원)\n"
        f"• 학습 정책: TTS +{policy.get('tts_rate_pct', 14)}% / DM '{policy.get('dm_trigger_keyword', '비교표')}'\n\n"
        f"▶ 오늘의 SEO 블로그:\n{blog_url}"
    )


def write_summary(dry_run: bool = False) -> Dict[str, Any]:
    """H-16a: no Kakao call here. Kakao delivery and token rotation belong to WS-4's unified report (M-01);
    this module only writes the daily summary to the GitHub step summary."""
    text = build_daily_kakao_summary()
    path = os.getenv("GITHUB_STEP_SUMMARY")
    if path and not dry_run:
        with open(path, "a", encoding="utf-8") as fh:
            fh.write("### 숏폼 일일 요약\n\n" + text + "\n")
    return {"ok": True, "mode": "STEP_SUMMARY", "message_preview": text}


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser(description="Write the daily shortform summary to the GitHub step summary (no Kakao)")
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()
    print(json.dumps(write_summary(dry_run=args.dry_run), ensure_ascii=False, indent=2))

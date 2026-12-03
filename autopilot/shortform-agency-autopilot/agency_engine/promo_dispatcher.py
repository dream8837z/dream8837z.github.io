"""v7.0 Full-Automation Omnichannel Promotion Dispatcher:
1. Auto-publishes daily compounding Korean B2B SEO/GEO Case-Study Blog Articles into `shortform-agency/blog/` + updates `sitemap.xml` ($0, zero API keys needed!).
2. Auto-submits URLs to IndexNow (Naver / Bing / Yandex instant search indexing).
3. Auto-publishes to Threads Graph API (when `THREADS_USER_ID` & `THREADS_ACCESS_TOKEN` are set) and/or Slack/Discord/Telegram Webhook (`PROMO_WEBHOOK_URL`).
"""

from __future__ import annotations

import html
import json
import os
import shutil
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List

from agency_engine.config import BASE_DIR, AgencyConfig
from agency_engine.promo_autopilot import BASE_PUBLIC_URL, DAY_PLANS, OmnichannelPromoAutopilot

KST = timezone(timedelta(hours=9))
GH_PAGES_REPO = BASE_DIR.parent / "dream8837z.github.io"


class FullAutoPromoDispatcher:
    """Zero-touch daily promotion engine: Compounding SEO/GEO Blog + IndexNow Ping + Threads API + Webhook."""

    def __init__(self, config: AgencyConfig | None = None) -> None:
        self.config = config or AgencyConfig()
        self.promo_dir = self.config.output_dir / "promo_pack"
        self.blog_local_dir = self.config.output_dir / "public_funnel" / "blog"
        self.promo_dir.mkdir(parents=True, exist_ok=True)
        self.blog_local_dir.mkdir(parents=True, exist_ok=True)

    def run_daily_promotion(self, run_date: str | None = None, sync_gh_pages: bool = True) -> Dict[str, Any]:
        date_str = run_date or datetime.now(KST).strftime("%Y-%m-%d")
        dt = datetime.strptime(date_str, "%Y-%m-%d")
        day_idx = (dt.timetuple().tm_yday % len(DAY_PLANS))  # 0..6 deterministic daily rotation

        # Ensure 7-day promo pack exists
        pack_info = OmnichannelPromoAutopilot(self.config).generate_7day_pack(date_str)
        pack_data = json.loads(Path(pack_info["json_path"]).read_text(encoding="utf-8"))
        today_plan = pack_data["days"][day_idx]

        # 1. Auto-Publish Daily SEO/GEO Case-Study Blog Post (Compounding Organic Traffic — $0, 100% Autonomous!)
        blog_res = self._publish_daily_seo_blog(today_plan, date_str, sync_gh_pages=sync_gh_pages)

        # 2. Auto-Ping IndexNow (Naver / Bing instant crawl notification)
        urls_to_ping = [
            BASE_PUBLIC_URL,
            blog_res["public_url"],
            f"{BASE_PUBLIC_URL}magnets/{today_plan['industry_slug']}-hooks-kit.html",
        ]
        indexnow_res = self._ping_indexnow(urls_to_ping)

        # 3. Auto-Publish to Threads Graph API (if credentials configured in env/Secrets)
        threads_res = self._dispatch_threads_api(today_plan["channels"]["threads"]["copy"])

        # 4. Auto-Notify via Webhook (Slack / Discord / Telegram if PROMO_WEBHOOK_URL set)
        webhook_res = self._dispatch_webhook(today_plan, blog_res["public_url"], date_str)

        report = {
            "ok": True,
            "run_date": date_str,
            "day_slot": today_plan["day"],
            "industry": today_plan["industry"],
            "seo_blog_published": blog_res,
            "indexnow_ping": indexnow_res,
            "threads_api": threads_res,
            "webhook_notify": webhook_res,
        }
        log_path = self.promo_dir / f"{date_str}_dispatch_log.json"
        log_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        return report

    def _publish_daily_seo_blog(self, day_plan: Dict[str, Any], run_date: str, sync_gh_pages: bool) -> Dict[str, Any]:
        """H-11: render the industry guides from agency_engine/data/topic_matrix.json (R-20 gates inside).

        Only topics with a written body are published; nothing new is generated from promo copy. The output is
        deterministic, so an unchanged matrix produces no commit.
        """
        from agency_engine.site_templates import MAGNETS, ShortformSite

        site = ShortformSite()
        rendered = site.render_all(run_date)
        funnel = self.blog_local_dir.parent
        for rel, text in rendered.items():
            if rel.startswith("blog/") or rel == "sitemap.xml":
                dst = funnel / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                dst.write_text(text, encoding="utf-8")
        topic = next((t for t in site.matrix.get("topics", []) if t.get("sections")
                      and t.get("industry") == day_plan.get("industry_slug")), None)
        public_url = (site.hub.origin + site.topic_url(topic["slug"])) if topic else BASE_PUBLIC_URL
        gh_article = ""
        if sync_gh_pages and GH_PAGES_REPO.exists():
            gh_blog = GH_PAGES_REPO / "shortform-agency" / "blog"
            shutil.copytree(funnel / "blog", gh_blog, dirs_exist_ok=True)
            shutil.copy2(funnel / "sitemap.xml", GH_PAGES_REPO / "shortform-agency" / "sitemap.xml")
            gh_article = str(gh_blog)
        status = "published" if topic else "no_topic_for_industry"
        return {"status": status, "local_path": str(funnel / "blog"), "gh_pages_path": gh_article, "public_url": public_url,
                "magnets": len(MAGNETS)}

    def _ping_indexnow(self, urls: List[str]) -> Dict[str, Any]:
        """Submits updated URLs to IndexNow only when ENABLE_INDEXNOW=true and not DRY_RUN (R-16)."""
        if os.getenv("ENABLE_INDEXNOW", "").strip().lower() != "true" or os.getenv("DRY_RUN", "").strip().lower() == "true":
            return {"status": "SKIPPED", "reason": "ENABLE_INDEXNOW is not true or DRY_RUN"}
        key = os.getenv("INDEXNOW_KEY", "shortformstudiopro2026indexnowkey").strip()
        payload = json.dumps(
            {
                "host": "dream8837z.github.io",
                "key": key,
                "urlList": urls,
            }
        ).encode("utf-8")
        try:
            req = urllib.request.Request(
                "https://api.indexnow.org/indexnow",
                data=payload,
                headers={"Content-Type": "application/json; charset=utf-8"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=8) as r:
                return {"status": "PINGED", "http_code": r.status, "urls_submitted": len(urls)}
        except Exception as exc:
            return {"status": "QUEUED_OFFLINE", "note": str(exc)[:120], "urls_submitted": len(urls)}

    def _dispatch_threads_api(self, text: str) -> Dict[str, Any]:
        if os.getenv("DRY_RUN", "").strip().lower() == "true":
            return {"status": "SKIPPED", "reason": "DRY_RUN"}
        uid = os.getenv("THREADS_USER_ID", "").strip()
        tok = os.getenv("THREADS_ACCESS_TOKEN", "").strip()
        if not uid or not tok:
            return {"status": "AWAITING_THREADS_TOKEN", "note": "Set THREADS_USER_ID & THREADS_ACCESS_TOKEN in GitHub Secrets for auto-posting"}
        try:
            # Step 1: Create Threads media container
            c_url = f"https://graph.threads.net/v1.0/{uid}/threads"
            c_data = urllib.parse.urlencode({"media_type": "TEXT", "text": text[:500], "access_token": tok}).encode("utf-8")
            with urllib.request.urlopen(urllib.request.Request(c_url, data=c_data, method="POST"), timeout=15) as r:
                cid = json.loads(r.read().decode("utf-8")).get("id", "")
            # Step 2: Publish container
            p_url = f"https://graph.threads.net/v1.0/{uid}/threads_publish"
            p_data = urllib.parse.urlencode({"creation_id": cid, "access_token": tok}).encode("utf-8")
            with urllib.request.urlopen(urllib.request.Request(p_url, data=p_data, method="POST"), timeout=15) as r:
                pub = json.loads(r.read().decode("utf-8"))
            return {"status": "PUBLISHED", "thread_id": pub.get("id", "")}
        except Exception as exc:
            return {"status": "ERROR", "error": str(exc)[:160]}

    def _dispatch_webhook(self, day_plan: Dict[str, Any], blog_url: str, run_date: str) -> Dict[str, Any]:
        if os.getenv("DRY_RUN", "").strip().lower() == "true":
            return {"status": "SKIPPED", "reason": "DRY_RUN"}
        hook_url = os.getenv("PROMO_WEBHOOK_URL", "").strip()
        if not hook_url:
            return {"status": "AWAITING_WEBHOOK_URL", "note": "Optional: set PROMO_WEBHOOK_URL (Slack/Discord) for daily push"}
        msg = (
            f"[Shortform Auto-Promo · {run_date}] Day {day_plan['day']} ({day_plan['industry']})\n"
            f"• SEO 블로그 자동 발행 완료: {blog_url}\n"
            f"• Threads 추천글:\n{day_plan['channels']['threads']['copy']}"
        )
        try:
            body = json.dumps({"content": msg, "text": msg}, ensure_ascii=False).encode("utf-8")
            req = urllib.request.Request(hook_url, data=body, headers={"Content-Type": "application/json"}, method="POST")
            with urllib.request.urlopen(req, timeout=10) as r:
                return {"status": "NOTIFIED", "http_code": r.status}
        except Exception as exc:
            return {"status": "ERROR", "error": str(exc)[:120]}


if __name__ == "__main__":
    out = FullAutoPromoDispatcher().run_daily_promotion()
    print(json.dumps(out, ensure_ascii=False, indent=2))

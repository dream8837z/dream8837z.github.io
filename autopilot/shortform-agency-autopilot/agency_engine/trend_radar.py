"""Live Trend Radar & Modernized Template Playbook Sync for Shortform Agency Autopilot."""

from __future__ import annotations

import json
import os
import threading
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List

from agency_engine.config import BASE_DIR

KST = timezone(timedelta(hours=9))
TRENDS_PATH = BASE_DIR / "data" / "live_trends.json"
GOOGLE_TRENDS_KR_RSS = "https://trends.google.com/trending/rss?geo=KR"
_LOCK = threading.Lock()

CURATED_MODERN_PLAYBOOKS: List[Dict[str, Any]] = [
    {
        "id": "MOD-2026-01",
        "pattern": "손실회피 + 숫자 3가지 완결형",
        "hook_template": "지금 이것 모르면 돈과 시간 그대로 날립니다.",
        "pacing": "1.14x~1.16x · 2줄 균형 자막 · 첫 0.3초 즉시 발화",
    },
    {
        "id": "MOD-2026-02",
        "pattern": "A vs B 목적 비교 + 실제 데이터 검증",
        "hook_template": "가격만 보고 고르면 90% 후회합니다. 목적부터 비교하세요.",
        "pacing": "비교 배지 + 3초 컷 전환 + 단일 DM 키워드 통일",
    },
    {
        "id": "MOD-2026-03",
        "pattern": "체크리스트 1장 압축 + 원클릭 댓글 DM",
        "hook_template": "현장에서 검증된 핵심 기준표 3가지만 30초에 정리했습니다.",
        "pacing": "고아 단어 없는 균형 줄바꿈 + 고대비 배너",
    },
]


def parse_google_trends_rss(xml_text: str, max_items: int = 8) -> List[Dict[str, Any]]:
    """Parse Google Trends RSS XML into structured trend items."""
    root = ET.fromstring(xml_text)
    items: List[Dict[str, Any]] = []
    for item in root.findall(".//item")[:max_items]:
        title = (item.findtext("title") or "").strip()
        if not title:
            continue
        traffic = ""
        for child in item:
            if child.tag.endswith("approx_traffic") and child.text:
                traffic = child.text.strip()
        pub_date = (item.findtext("pubDate") or "").strip()
        items.append({"keyword": title, "approx_traffic": traffic or "trending", "pub_date": pub_date})
    return items


class TrendRadar:
    """Fetches live Korean trend signals with safe offline fallback and persists to data/live_trends.json."""

    def __init__(self, trends_path: Path = TRENDS_PATH) -> None:
        self.trends_path = trends_path

    def refresh_live_trends(self, max_items: int = 8, timeout_sec: int = 6) -> Dict[str, Any]:
        source = "CURATED_FALLBACK"
        live_items: List[Dict[str, Any]] = []
        error_msg = ""

        try:
            req = urllib.request.Request(
                GOOGLE_TRENDS_KR_RSS,
                headers={"User-Agent": "Mozilla/5.0 (compatible; AgencyTrendRadar/2.0)"},
            )
            with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
                xml_text = resp.read().decode("utf-8", errors="replace")
            live_items = parse_google_trends_rss(xml_text, max_items=max_items)
            if live_items:
                source = "GOOGLE_TRENDS_KR_RSS"
        except Exception as exc:
            error_msg = str(exc)[:160]

        snapshot = {
            "updated_at_kst": datetime.now(KST).isoformat(timespec="seconds"),
            "source": source,
            "live_keywords": live_items,
            "modern_playbooks": CURATED_MODERN_PLAYBOOKS,
            "error": error_msg,
        }
        self._save(snapshot)
        return snapshot

    def load_cached(self) -> Dict[str, Any]:
        if self.trends_path.exists():
            try:
                return json.loads(self.trends_path.read_text(encoding="utf-8"))
            except Exception:
                pass
        return {
            "updated_at_kst": datetime.now(KST).isoformat(timespec="seconds"),
            "source": "CURATED_FALLBACK",
            "live_keywords": [],
            "modern_playbooks": CURATED_MODERN_PLAYBOOKS,
            "error": "",
        }

    def _save(self, snapshot: Dict[str, Any]) -> None:
        with _LOCK:
            self.trends_path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.trends_path.with_suffix(f".tmp.{os.getpid()}.{threading.get_ident()}")
            tmp.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2), encoding="utf-8")
            os.replace(tmp, self.trends_path)

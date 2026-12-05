"""Pre-Render Integrity Guard & Self-Healing Auto-Repair Engine for Shortform Agency Autopilot."""

from __future__ import annotations

import hashlib
import json
import os
import re
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple

from agency_engine.config import BASE_DIR

KST = timezone(timedelta(hours=9))
AUDIT_PATH = BASE_DIR / "data" / "integrity_audit.json"
_LOCK = threading.Lock()

DIALECT_REPAIRS: List[Tuple[str, str]] = [
    ("끝까지 한번 들어 보이소", "끝까지 한번 들어보세요"),
    ("체크해 보이소", "체크해 보세요"),
    ("보이소", "보세요"),
    ("보셔야 됩니더", "확인하셔야 합니다"),
    ("됩니더", "됩니다"),
    ("있심더", "있습니다"),
]

DANGLING_TAIL_PATTERNS: List[str] = [
    r"\s*그래서\s+우리가\s+꼭\s+먼저\s+봐야\s+할\s+게[,.\s]*$",
]


def _has_hangul_batchim(word: str) -> bool | None:
    cleaned = (word or "").strip().rstrip(".,!?)'\"”’]")
    if not cleaned:
        return None
    code = ord(cleaned[-1])
    if 0xAC00 <= code <= 0xD7A3:
        return ((code - 0xAC00) % 28) != 0
    return None


def _repair_korean_particles(text: str) -> Tuple[str, List[str]]:
    """Auto-repair common batchim + wrong particle typos (e.g., 외주편집는 -> 외주편집은)."""
    repairs: List[str] = []
    # Targeted repair for compound nouns followed by 는/와 where batchim requires 은/과
    fixed_pairs = [
        ("편집는", "편집은"),
        ("편집와", "편집과"),
        ("방식는", "방식은"),
        ("방식와", "방식과"),
        ("기준는", "기준은"),
        ("기준와", "기준과"),
        ("방법는", "방법은"),
        ("방법와", "방법과"),
        ("상담는", "상담은"),
        ("상담와", "상담과"),
        ("시술는", "시술은"),
        ("시술와", "시술과"),
        ("비용는", "비용은"),
        ("비용와", "비용과"),
    ]
    out = text
    for bad, good in fixed_pairs:
        if bad in out:
            out = out.replace(bad, good)
            repairs.append(f"조사 자동수리: {bad} -> {good}")
    return out, repairs


class IntegrityGuard:
    """Validates and auto-repairs script plans for grammar, tone, structure, and CTA consistency."""

    def __init__(self, audit_path: Path = AUDIT_PATH) -> None:
        self.audit_path = audit_path

    def audit_and_repair_plan(
        self,
        script_plan: Dict[str, Any],
        dm_kw: str | None = None,
    ) -> Dict[str, Any]:
        from agency_engine.evolution_engine import load_learned_policy

        active_dm_kw = (
            (dm_kw or "").strip()
            or str(script_plan.get("dm_trigger_keyword", "")).strip()
            or str(load_learned_policy().get("dm_trigger_keyword", "비교표")).strip()
            or "비교표"
        )
        scenes: List[Dict[str, Any]] = script_plan.get("active_scenes") or []
        repairs: List[str] = []
        warnings: List[str] = []

        repaired_scenes: List[Dict[str, Any]] = []
        for idx, sc in enumerate(scenes):
            sc_copy = dict(sc)
            sub = str(sc_copy.get("subtitle", "")).strip()

            # 1. Dialect / tone normalization
            for bad, good in DIALECT_REPAIRS:
                if bad in sub:
                    sub = sub.replace(bad, good)
                    repairs.append(f"scene[{idx}] 사투리 표준화: {bad} -> {good}")

            # 2. Korean particle auto-repair
            sub, p_repairs = _repair_korean_particles(sub)
            for r in p_repairs:
                repairs.append(f"scene[{idx}] {r}")

            # 3. Strip dangling loop fragments or trailing commas on final scene
            if idx == len(scenes) - 1:
                for pat in DANGLING_TAIL_PATTERNS:
                    if re.search(pat, sub):
                        sub = re.sub(pat, "", sub).strip()
                        repairs.append(f"scene[{idx}] 끊긴 루프 꼬리 문장 제거")
                if sub.endswith(","):
                    sub = sub.rstrip(",").strip() + "."
                    repairs.append(f"scene[{idx}] 미완성 쉼표 종결 수리")
                # 4. Sync CTA keyword in final scene subtitle & highlight_keyword
                if "댓글" in sub and f"'{active_dm_kw}'" not in sub and f"[{active_dm_kw}]" not in sub:
                    sub = f"지금 바로 댓글에 '{active_dm_kw}' 남기시면 무료 기준표를 바로 보내드릴게요."
                    repairs.append(f"scene[{idx}] CTA 키워드 '{active_dm_kw}' 통일")
                kw_hl = str(sc_copy.get("highlight_keyword", ""))
                if "댓글" in kw_hl and active_dm_kw not in kw_hl:
                    sc_copy["highlight_keyword"] = f"댓글 '{active_dm_kw}' → DM"
                    repairs.append(f"scene[{idx}] 배지 키워드 '{active_dm_kw}' 동기화")

            sc_copy["subtitle"] = sub
            repaired_scenes.append(sc_copy)

        # 5. Structural completeness check: if topic says "3가지", ensure 첫째/둘째/셋째 all exist
        topic = str(script_plan.get("topic", ""))
        joined = " ".join(s.get("subtitle", "") for s in repaired_scenes)
        if "3가지" in topic and "첫째" in joined and "둘째" in joined and "셋째" not in joined:
            insert_idx = max(1, len(repaired_scenes) - 1)
            repaired_scenes.insert(
                insert_idx,
                {
                    "stage": "3단계 · 알려주기 ③ (자동 보강 핵심 결론)",
                    "duration_sec": 4.5,
                    "subtitle": "셋째, 내 조건에 맞는 명확한 기준표 하나만 정하면 시행착오를 절반 이하로 줄일 수 있습니다.",
                    "highlight_keyword": "시행착오 절반",
                    "camera_direction": "핵심 문구 골드 하이라이트 필 배지",
                },
            )
            repairs.append("구조 자동수리: '3가지' 제목 대비 누락된 '셋째' 씬 자동 보강")

        # 6. Check title length hygiene
        if len(topic.strip()) > 30:
            warnings.append(f"제목 길이 주의 ({len(topic.strip())}자 > 30자)")

        script_plan["active_scenes"] = repaired_scenes
        script_plan["dm_trigger_keyword"] = active_dm_kw

        canonical = json.dumps(
            {
                "client_id": script_plan.get("client_id"),
                "topic": topic,
                "dm_trigger_keyword": active_dm_kw,
                "subtitles": [s.get("subtitle", "") for s in repaired_scenes],
            },
            ensure_ascii=False,
            sort_keys=True,
        )
        content_hash = hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16]
        score = max(60, 100 - len(warnings) * 5)

        report = {
            "checked_at_kst": datetime.now(KST).isoformat(timespec="seconds"),
            "client_id": script_plan.get("client_id", "unknown"),
            "dm_trigger_keyword": active_dm_kw,
            "scene_count": len(repaired_scenes),
            "repairs_count": len(repairs),
            "repairs_applied": repairs,
            "warnings": warnings,
            "integrity_score": score,
            "content_hash": content_hash,
            "passed": True,
        }
        script_plan["integrity_report"] = report
        self._append_audit(report)
        return report

    def _append_audit(self, report: Dict[str, Any]) -> None:
        with _LOCK:
            self.audit_path.parent.mkdir(parents=True, exist_ok=True)
            entries: List[Dict[str, Any]] = []
            if self.audit_path.exists():
                try:
                    entries = json.loads(self.audit_path.read_text(encoding="utf-8"))
                    if not isinstance(entries, list):
                        entries = []
                except Exception:
                    entries = []
            entries.insert(0, report)
            entries = entries[:50]
            tmp = self.audit_path.with_suffix(f".tmp.{os.getpid()}.{threading.get_ident()}")
            tmp.write_text(json.dumps(entries, ensure_ascii=False, indent=2), encoding="utf-8")
            os.replace(tmp, self.audit_path)

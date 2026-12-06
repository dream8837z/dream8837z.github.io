#!/usr/bin/env python3
"""Tier-2 Domain-Wide AdSense Approval Guardian Sentinel for FinToolLab (dream8837z.github.io).

Evaluates all 4 properties under dream8837z.github.io across 3 modes:
  - static:    built _site/ (pre-deploy gate in pages_artifact_deploy.yml)
  - workspace: hub + local sibling repositories (CSS SHA-256 parity & standalone gates)
  - live:      deployed production URLs (scheduled AdSense readiness monitor + auto GitHub alert issue)

Zero third-party dependencies (Python 3.12 standard library only).
"""

from __future__ import annotations

import argparse
import hashlib
import html as html_lib
import importlib.util
import json
import os
import re
import sys
import tempfile
import urllib.error
import urllib.request
import urllib.robotparser
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

BASE_URL = "https://dream8837z.github.io"
PUBLISHER_LINE = "google.com, pub-9014872001634608, DIRECT, f08c47fec0942fa0"
ISSUE_TITLE = "autopilot-alert: adsense-guardian"
ISSUE_LABEL = "autopilot-alert"
API_BASE = "https://api.github.com"

FORBIDDEN_LEGACY_BRANDS: tuple[str, ...] = (
    "WealthStack",
    "ToolForge",
    "숏폼랩",
    "MoneyPilot",
    "devtool-ai-utility-autopilot",
    "passive-income-microsaas-autopilot",
)

HUB_AD_RE = re.compile(r"adsbygoogle|pagead2\.googlesyndication\.com|data-ad-client|kakao_ad_area|t1\.daumcdn\.net/kas", re.I)
REVIEW_AFF_RE = re.compile(r'class="aff-box|coupang\.com', re.I)
STYLE_NON_INS_RE = re.compile(r"<(?!ins\b)[a-zA-Z0-9:-]+\b[^>]*\sstyle=", re.I)
ROBOTS_META_RE = re.compile(r'<meta\s+name="robots"\s+content="([^"]*)"', re.I)
CANONICAL_RE = re.compile(r'<link\s+rel="canonical"\s+href="([^"]*)"', re.I)
LOC_RE = re.compile(r"<loc>(.*?)</loc>", re.S | re.I)
MAIN_RE = re.compile(r"<main\b[^>]*>(.*?)</main>", re.S | re.I)
SCRIPT_RE = re.compile(r"<script\b.*?</script>", re.S | re.I)
STYLE_TAG_RE = re.compile(r"<style\b.*?</style>", re.S | re.I)
TAG_RE = re.compile(r"<[^>]+>")
OUT_VALUE_RE = re.compile(r'<[^>]*(?:data-out|class="[^"]*result__value[^"]*")[^>]*>(.*?)</[^>]+>', re.S)

FLEET_POLICY_BOUNDS: dict[str, tuple[float | int, float | int]] = {
    "readiness_threshold": (88.0, 99.0),
    "required_green_streak": (2, 14),
    "max_pseo_sitemap_urls": (45, 75),
    "min_pseo_sitemap_urls": (30, 50),
    "min_hub_chars": (2000, 4000),
    "live_sample_size": (4, 16),
}

FLEET_HARD_INVARIANTS: tuple[str, ...] = (
    "enforce_single_brand",
    "forbid_hub_ads",
    "forbid_review_affiliate",
    "enforce_satellite_noindex",
)

DEFAULT_FLEET_POLICY: dict[str, Any] = {
    "schema_version": 1,
    "policy_version": 1,
    "generation": 0,
    "updated_at_utc": "2026-12-06T00:00:00Z",
    "readiness_threshold": 94.0,
    "required_green_streak": 3,
    "max_pseo_sitemap_urls": 65,
    "min_pseo_sitemap_urls": 40,
    "min_hub_chars": 2500,
    "live_sample_size": 6,
    "enforce_single_brand": True,
    "forbid_hub_ads": True,
    "forbid_review_affiliate": True,
    "enforce_satellite_noindex": True,
    "green_streak": 0,
    "ema_score": 100.0,
    "rejection_history": [],
    "last_rationale": "초기 도메인 전수(FinToolLab 4개 저장소) 승인 방어 베이스라인",
}

REJECTION_ADJUSTMENTS: dict[str, dict[str, Any]] = {
    "low_value_content": {
        "deltas": {"min_hub_chars": 200, "readiness_threshold": 1.5, "required_green_streak": 1, "live_sample_size": 2},
        "summary": "허브 최소 본문 분량·심사 통과 점수 및 라이브 샘플 범위를 상향합니다.",
    },
    "scaled_content": {
        "deltas": {"max_pseo_sitemap_urls": -5, "readiness_threshold": 1.5, "required_green_streak": 2},
        "summary": "pSEO 사이트맵 상한과 연속 안정 횟수를 강화합니다.",
    },
    "navigation_issue": {
        "deltas": {"readiness_threshold": 1.5, "live_sample_size": 2, "required_green_streak": 1},
        "summary": "탐색 경로·robots·sitemap 검증 샘플 범위를 확대합니다.",
    },
    "policy_violation": {
        "deltas": {"readiness_threshold": 2.0, "required_green_streak": 2},
        "summary": "ads.txt·제휴 차단·위성 noindex 정책 경계 기준을 상향합니다.",
    },
    "language_mismatch": {
        "deltas": {"max_pseo_sitemap_urls": -5, "required_green_streak": 1},
        "summary": "한국어 단일 브랜드 색인 외 영문/위성 유입 차단 임계치를 강화합니다.",
    },
}


@dataclass
class FleetFinding:
    code: str
    scope: str  # hub | shortform | pseo | satellite | workspace | common
    severity: str  # critical | warning
    target: str
    message: str


@dataclass
class FleetReport:
    mode: str
    verdict: str  # READY_FOR_ADSENSE_SUBMISSION | MONITOR_HOLD | BLOCK_SUBMISSION_REMEDIATE
    readiness_score: float
    green_streak: int
    required_green_streak: int
    generation: int
    policy_version: int
    checked_targets: int
    findings: list[FleetFinding] = field(default_factory=list)
    metrics: dict[str, Any] = field(default_factory=dict)
    rationale: str = ""
    issue_action: str = "none"

    @property
    def critical_findings(self) -> list[FleetFinding]:
        return [f for f in self.findings if f.severity == "critical"]

    @property
    def warning_findings(self) -> list[FleetFinding]:
        return [f for f in self.findings if f.severity == "warning"]


def _clamp(val: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, val))


def _atomic_write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
        os.replace(tmp_name, path)
    finally:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)


def verify_fleet_policy_bounds(policy: dict[str, Any]) -> None:
    for key, (lo, hi) in FLEET_POLICY_BOUNDS.items():
        val = policy.get(key)
        if val is None or not isinstance(val, (int, float)) or isinstance(val, bool) or not (lo <= val <= hi):
            raise ValueError(f"Fleet policy parameter {key}={val!r} out of bounds [{lo}, {hi}]")
    if int(policy["min_pseo_sitemap_urls"]) >= int(policy["max_pseo_sitemap_urls"]):
        raise ValueError("min_pseo_sitemap_urls must be strictly less than max_pseo_sitemap_urls")
    for inv in FLEET_HARD_INVARIANTS:
        if policy.get(inv) is not True:
            raise ValueError(f"Fleet hard invariant '{inv}' must remain True")


def load_fleet_policy(data_dir: Path) -> dict[str, Any]:
    path = data_dir / "adsense_fleet_policy.json"
    policy = json.loads(json.dumps(DEFAULT_FLEET_POLICY))
    if path.exists():
        try:
            loaded = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                policy.update(loaded)
        except (OSError, json.JSONDecodeError):
            policy = json.loads(json.dumps(DEFAULT_FLEET_POLICY))
    verify_fleet_policy_bounds(policy)
    return policy


def save_fleet_policy(data_dir: Path, policy: dict[str, Any]) -> Path:
    verify_fleet_policy_bounds(policy)
    path = data_dir / "adsense_fleet_policy.json"
    _atomic_write_json(path, policy)
    return path


def load_fleet_ledger(data_dir: Path) -> list[dict[str, Any]]:
    path = data_dir / "adsense_fleet_ledger.json"
    if not path.exists():
        return []
    try:
        loaded = json.loads(path.read_text(encoding="utf-8"))
        return loaded if isinstance(loaded, list) else []
    except (OSError, json.JSONDecodeError):
        return []


def append_fleet_ledger(data_dir: Path, entry: dict[str, Any], *, max_entries: int = 60) -> Path:
    ledger = load_fleet_ledger(data_dir)
    ledger.insert(0, entry)
    ledger = ledger[:max_entries]
    path = data_dir / "adsense_fleet_ledger.json"
    _atomic_write_json(path, ledger)
    return path


def classify_fleet_rejection(reason_text: str) -> str:
    txt = (reason_text or "").strip().lower()
    if any(k in txt for k in ("대량", "scaled", "중복", "duplicate")):
        return "scaled_content"
    if any(k in txt for k in ("탐색", "navigation", "메뉴", "404")):
        return "navigation_issue"
    if any(k in txt for k in ("언어", "language", "영문")):
        return "language_mismatch"
    if any(k in txt for k in ("정책", "policy", "ads.txt", "위반")):
        return "policy_violation"
    return "low_value_content"


def learn_from_rejection(data_dir: Path, reason_text: str) -> dict[str, Any]:
    policy = load_fleet_policy(data_dir)
    code = classify_fleet_rejection(reason_text)
    spec = REJECTION_ADJUSTMENTS[code]
    for key, delta in spec["deltas"].items():
        lo, hi = FLEET_POLICY_BOUNDS[key]
        clamped = _clamp(float(policy[key]) + float(delta), float(lo), float(hi))
        policy[key] = int(round(clamped)) if isinstance(lo, int) and isinstance(hi, int) else round(clamped, 4)
    if int(policy["min_pseo_sitemap_urls"]) >= int(policy["max_pseo_sitemap_urls"]):
        lo_m, hi_m = FLEET_POLICY_BOUNDS["min_pseo_sitemap_urls"]
        policy["min_pseo_sitemap_urls"] = int(_clamp(int(policy["max_pseo_sitemap_urls"]) - 10, lo_m, hi_m))

    now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    policy["green_streak"] = 0
    history = list(policy.get("rejection_history") or [])
    history.insert(0, {"timestamp_utc": now_utc, "classified_code": code, "raw_reason": reason_text})
    policy["rejection_history"] = history[:20]
    policy["generation"] = int(policy.get("generation", 0)) + 1
    policy["policy_version"] = int(policy.get("policy_version", 1)) + 1
    policy["updated_at_utc"] = now_utc
    policy["last_rationale"] = f"반려 피드백 학습({code}): {spec['summary']}"
    save_fleet_policy(data_dir, policy)
    append_fleet_ledger(
        data_dir,
        {
            "event": "rejection_feedback",
            "classified_code": code,
            "raw_reason": reason_text,
            "generation": policy["generation"],
            "policy_version": policy["policy_version"],
            "timestamp_utc": now_utc,
            "rationale": policy["last_rationale"],
            "policy_snapshot": policy,
        },
    )
    return {
        "ok": True,
        "classified_code": code,
        "summary": spec["summary"],
        "generation": policy["generation"],
        "policy_version": policy["policy_version"],
    }


def rollback_fleet_policy(data_dir: Path, target_generation: int) -> dict[str, Any]:
    if int(target_generation) == 0:
        restored = json.loads(json.dumps(DEFAULT_FLEET_POLICY))
    else:
        ledger = load_fleet_ledger(data_dir)
        match = next(
            (e for e in ledger if int(e.get("generation", -1)) == int(target_generation) and isinstance(e.get("policy_snapshot"), dict)),
            None,
        )
        if match is None:
            raise KeyError(f"세대 {target_generation} 도메인 정책 스냅샷을 찾을 수 없습니다.")
        restored = json.loads(json.dumps(match["policy_snapshot"]))
    now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    restored["updated_at_utc"] = now_utc
    restored["last_rationale"] = f"[롤백] Generation #{target_generation} 도메인 정책으로 안전 복원"
    save_fleet_policy(data_dir, restored)
    append_fleet_ledger(
        data_dir,
        {
            "event": "rollback",
            "target_generation": int(target_generation),
            "generation": restored["generation"],
            "policy_version": restored["policy_version"],
            "timestamp_utc": now_utc,
            "rationale": restored["last_rationale"],
            "policy_snapshot": restored,
        },
    )
    return {"ok": True, "restored_generation": int(target_generation), "policy": restored}


def _extract_main_text(page_html: str) -> str:
    m = MAIN_RE.search(page_html)
    chunk = m.group(1) if m else page_html
    chunk = SCRIPT_RE.sub(" ", chunk)
    chunk = STYLE_TAG_RE.sub(" ", chunk)
    return re.sub(r"\s+", " ", html_lib.unescape(TAG_RE.sub(" ", chunk))).strip()


def _check_self_canonical(canon: str, rel: str, base_url: str) -> bool:
    clean_base = base_url.rstrip("/")
    clean_rel = rel.lstrip("/")
    candidates = {f"{clean_base}/{clean_rel}"}
    if clean_rel == "index.html":
        candidates.add(f"{clean_base}/")
    elif clean_rel.endswith("/index.html"):
        candidates.add(f"{clean_base}/{clean_rel[:-len('index.html')]}")
    return canon in candidates


def _check_robots_content(
    robots_txt: str,
    base_url: str,
    findings: list[FleetFinding],
    *,
    score_deduct: Callable[[str, float], None],
) -> None:
    sitemaps = [l.split(": ", 1)[1].strip() for l in robots_txt.splitlines() if l.startswith("Sitemap:")]
    expected_sitemaps = [
        f"{base_url}/sitemap.xml",
        f"{base_url}/sitemap-hub.xml",
        f"{base_url}/pseo-revenue-autopilot/sitemap.xml",
    ]
    if sitemaps != expected_sitemaps:
        findings.append(
            FleetFinding(
                code="robots_sitemaps_mismatch",
                scope="hub",
                severity="critical",
                target="robots.txt",
                message=f"robots.txt Sitemap 라인 불일치: {sitemaps}",
            )
        )
        score_deduct("critical", 25.0)
    rp = urllib.robotparser.RobotFileParser()
    rp.parse(robots_txt.splitlines())
    for disallowed in ("/design-review/mock-hub.html", "/mlops-hq/", "/shortform-agency/studio/"):
        if rp.can_fetch("Googlebot", base_url + disallowed):
            findings.append(
                FleetFinding(
                    code="robots_allows_internal_path",
                    scope="hub",
                    severity="critical",
                    target="robots.txt",
                    message=f"robots.txt가 내부/실험 경로({disallowed})를 차단하지 않았습니다.",
                )
            )
            score_deduct("critical", 20.0)
    for allowed in ("/", "/pseo-revenue-autopilot/", "/shortform-agency/"):
        if not rp.can_fetch("Googlebot", base_url + allowed):
            findings.append(
                FleetFinding(
                    code="robots_blocks_public_path",
                    scope="hub",
                    severity="critical",
                    target="robots.txt",
                    message=f"robots.txt가 공개 경로({allowed}) 크롤링을 차단하고 있습니다.",
                )
            )
            score_deduct("critical", 30.0)


def _evaluate_static(
    site_dir: Path,
    *,
    repo_root: Path | None,
    policy: dict[str, Any],
    monetization_mode: str,
    base_url: str,
) -> tuple[list[FleetFinding], float, int, dict[str, Any]]:
    findings: list[FleetFinding] = []
    score = 100.0
    checked = 0

    def deduct(_sev: str, pts: float) -> None:
        nonlocal score
        score = max(0.0, score - pts)

    required = (
        "index.html",
        "about.html",
        "contact.html",
        "privacy.html",
        "404.html",
        "robots.txt",
        "sitemap.xml",
        "sitemap-hub.xml",
        "ads.txt",
        "llms.txt",
        "llms-full.txt",
        "assets/ds/hub-search-index.json",
    )
    for rel in required:
        checked += 1
        if not (site_dir / rel).exists():
            findings.append(
                FleetFinding(
                    code="missing_hub_file",
                    scope="hub",
                    severity="critical",
                    target=rel,
                    message=f"필수 허브 파일 누락: {rel}",
                )
            )
            deduct("critical", 25.0)

    brand_targets = ("index.html", "about.html", "contact.html", "llms.txt", "llms-full.txt", "assets/ds/hub-search-index.json", "sitemap.xml")
    for rel in brand_targets:
        p = site_dir / rel
        if not p.exists():
            continue
        checked += 1
        txt = p.read_text(encoding="utf-8", errors="replace")
        for legacy in FORBIDDEN_LEGACY_BRANDS:
            if legacy.lower() in txt.lower():
                findings.append(
                    FleetFinding(
                        code="legacy_brand_leak",
                        scope="hub",
                        severity="critical",
                        target=rel,
                        message=f"{rel}에 분리 대상 구 브랜드/서브사이트 문자열('{legacy}')이 남아 있습니다.",
                    )
                )
                deduct("critical", 30.0)

    hub_html_pages = ("index.html", "about.html", "contact.html", "privacy.html", "404.html")
    for rel in hub_html_pages:
        p = site_dir / rel
        if not p.exists():
            continue
        checked += 1
        doc = p.read_text(encoding="utf-8", errors="replace")
        if HUB_AD_RE.search(doc):
            findings.append(
                FleetFinding(
                    code="hub_ad_script_detected",
                    scope="hub",
                    severity="critical",
                    target=rel,
                    message=f"허브 페이지({rel})에 광고 스크립트 또는 광고 슬롯이 존재합니다.",
                )
            )
            deduct("critical", 40.0)
        if monetization_mode == "adsense_review" and REVIEW_AFF_RE.search(doc):
            findings.append(
                FleetFinding(
                    code="hub_affiliate_in_review",
                    scope="hub",
                    severity="critical",
                    target=rel,
                    message=f"adsense_review 모드 허브 페이지({rel})에 제휴 박스 또는 쿠팡 링크가 존재합니다.",
                )
            )
            deduct("critical", 40.0)
        if STYLE_NON_INS_RE.search(doc):
            findings.append(
                FleetFinding(
                    code="hub_inline_style",
                    scope="hub",
                    severity="critical",
                    target=rel,
                    message=f"허브 페이지({rel})에 비-<ins> 인라인 style= 속성이 존재합니다.",
                )
            )
            deduct("critical", 20.0)

    idx_path = site_dir / "index.html"
    hub_chars = 0
    guide_cards = 0
    if idx_path.exists():
        idx_html = idx_path.read_text(encoding="utf-8", errors="replace")
        hub_chars = len(_extract_main_text(idx_html))
        if hub_chars < int(policy["min_hub_chars"]):
            findings.append(
                FleetFinding(
                    code="hub_index_thin_text",
                    scope="hub",
                    severity="critical",
                    target="index.html",
                    message=f"허브 index.html 본문({hub_chars}자)이 기준({policy['min_hub_chars']}자) 미만입니다.",
                )
            )
            deduct("critical", 25.0)
        if 'id="sec-guides"' not in idx_html:
            findings.append(
                FleetFinding(
                    code="hub_missing_sec_guides",
                    scope="hub",
                    severity="critical",
                    target="index.html",
                    message="허브 첫 화면에 #sec-guides 심층 가이드 섹션이 없습니다.",
                )
            )
            deduct("critical", 25.0)
        else:
            sec = idx_html.split('id="sec-guides"', 1)[1].split("</section>", 1)[0]
            guide_cards = sec.count('class="card')
            if guide_cards < 6:
                findings.append(
                    FleetFinding(
                        code="hub_sec_guides_too_few",
                        scope="hub",
                        severity="critical",
                        target="index.html",
                        message=f"#sec-guides 카드 수({guide_cards})가 최소 6개 미만입니다.",
                    )
                )
                deduct("critical", 20.0)

    ads_txt_path = site_dir / "ads.txt"
    if ads_txt_path.exists():
        checked += 1
        if PUBLISHER_LINE not in ads_txt_path.read_text(encoding="utf-8", errors="replace"):
            findings.append(
                FleetFinding(
                    code="hub_ads_txt_mismatch",
                    scope="hub",
                    severity="critical",
                    target="ads.txt",
                    message=f"ads.txt에 필수 게시자 라인({PUBLISHER_LINE})이 누락되었습니다.",
                )
            )
            deduct("critical", 35.0)

    robots_path = site_dir / "robots.txt"
    if robots_path.exists():
        checked += 1
        _check_robots_content(robots_path.read_text(encoding="utf-8", errors="replace"), base_url, findings, score_deduct=deduct)

    sm_path = site_dir / "sitemap.xml"
    if sm_path.exists():
        checked += 1
        sm_locs = [html_lib.unescape(u.strip()) for u in LOC_RE.findall(sm_path.read_text(encoding="utf-8", errors="replace"))]
        expected = [f"{base_url}/sitemap-hub.xml", f"{base_url}/pseo-revenue-autopilot/sitemap.xml"]
        if sm_locs != expected:
            findings.append(
                FleetFinding(
                    code="root_sitemap_bloated",
                    scope="hub",
                    severity="critical",
                    target="sitemap.xml",
                    message=f"루트 sitemap.xml 목록 불일치: {sm_locs}",
                )
            )
            deduct("critical", 30.0)

    sm_hub_path = site_dir / "sitemap-hub.xml"
    if sm_hub_path.exists():
        checked += 1
        hub_locs = [html_lib.unescape(u.strip()) for u in LOC_RE.findall(sm_hub_path.read_text(encoding="utf-8", errors="replace"))]
        if len(hub_locs) != 4:
            findings.append(
                FleetFinding(
                    code="hub_sitemap_count_mismatch",
                    scope="hub",
                    severity="critical",
                    target="sitemap-hub.xml",
                    message=f"sitemap-hub.xml URL 수({len(hub_locs)})가 기대값(4)과 다릅니다.",
                )
            )
            deduct("critical", 25.0)

    sf_dir = site_dir / "shortform-agency"
    sf_checked = 0
    if sf_dir.exists():
        for p in sorted(sf_dir.rglob("*.html")):
            rel = p.relative_to(site_dir).as_posix()
            if rel.startswith("shortform-agency/studio/"):
                continue
            sf_checked += 1
            checked += 1
            doc = p.read_text(encoding="utf-8", errors="replace")
            rm = ROBOTS_META_RE.search(doc)
            robots_val = rm.group(1).strip().lower() if rm else ""
            if "noindex" not in robots_val or "follow" not in robots_val:
                findings.append(
                    FleetFinding(
                        code="shortform_public_page_indexed",
                        scope="shortform",
                        severity="critical",
                        target=rel,
                        message=f"shortform-agency 공개 페이지({rel})가 noindex, follow가 아닙니다: {robots_val!r}",
                    )
                )
                deduct("critical", 25.0)
            cm = CANONICAL_RE.search(doc)
            canon_val = cm.group(1).strip() if cm else ""
            if not _check_self_canonical(canon_val, rel, base_url):
                findings.append(
                    FleetFinding(
                        code="shortform_canonical_mismatch",
                        scope="shortform",
                        severity="critical",
                        target=rel,
                        message=f"shortform-agency 페이지({rel}) canonical 불일치: {canon_val!r}",
                    )
                )
                deduct("critical", 15.0)
            if HUB_AD_RE.search(doc):
                findings.append(
                    FleetFinding(
                        code="shortform_ad_script_detected",
                        scope="shortform",
                        severity="critical",
                        target=rel,
                        message=f"shortform-agency 페이지({rel})에 광고 코드가 존재합니다.",
                    )
                )
                deduct("critical", 30.0)

    common_ok = True
    if repo_root is not None:
        sums_file = repo_root / "scripts" / "COMMON_SHA256SUMS"
        if sums_file.exists():
            for line in sums_file.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if not line:
                    continue
                expected_sha, rel_path = line.split(None, 1)
                target_file = repo_root / rel_path
                checked += 1
                if not target_file.exists():
                    common_ok = False
                    findings.append(
                        FleetFinding(
                            code="common_file_missing",
                            scope="common",
                            severity="critical",
                            target=rel_path,
                            message=f"공통 보호 파일 누락: {rel_path}",
                        )
                    )
                    deduct("critical", 30.0)
                else:
                    actual_sha = hashlib.sha256(target_file.read_bytes()).hexdigest()
                    if actual_sha != expected_sha:
                        common_ok = False
                        findings.append(
                            FleetFinding(
                                code="common_file_drift",
                                scope="common",
                                severity="critical",
                                target=rel_path,
                                message=f"동결 공통 파일 변조/드리프트 감지: {rel_path}",
                            )
                        )
                        deduct("critical", 40.0)

    metrics = {
        "hub_chars": hub_chars,
        "hub_guide_cards": guide_cards,
        "shortform_checked": sf_checked,
        "common_sha256_ok": common_ok,
    }
    return findings, round(score, 2), checked, metrics


def _load_resolve_standalone(config_py: Path) -> Callable[[str, dict[str, str]], bool] | None:
    spec = importlib.util.spec_from_file_location(f"_cfg_{hashlib.md5(str(config_py).encode()).hexdigest()[:8]}", config_py)
    if spec is None or spec.loader is None:
        return None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    try:
        spec.loader.exec_module(mod)
        return getattr(mod, "resolve_standalone_domain", None)
    finally:
        sys.modules.pop(spec.name, None)


def _evaluate_workspace(
    site_dir: Path,
    *,
    repo_root: Path,
    policy: dict[str, Any],
    monetization_mode: str,
    base_url: str,
) -> tuple[list[FleetFinding], float, int, dict[str, Any]]:
    findings, score, checked, metrics = _evaluate_static(
        site_dir,
        repo_root=repo_root,
        policy=policy,
        monetization_mode=monetization_mode,
        base_url=base_url,
    )

    def deduct(pts: float) -> None:
        nonlocal score
        score = max(0.0, score - pts)

    parent = repo_root.parent
    css_paths = {
        "hub": repo_root / "assets" / "ds" / "site.css",
        "pseo": parent / "pseo-revenue-autopilot" / "pseo_engine" / "web" / "ds" / "site.css",
        "microsaas": parent / "passive-income-microsaas-autopilot" / "microsaas_engine" / "web" / "ds" / "site.css",
        "devtool": parent / "devtool-ai-utility-autopilot" / "toolforge_engine" / "web" / "ds" / "site.css",
    }
    css_hashes: dict[str, str] = {}
    for name, path in css_paths.items():
        if path.exists():
            checked += 1
            css_hashes[name] = hashlib.sha256(path.read_bytes()).hexdigest()
    unique_hashes = set(css_hashes.values())
    if len(unique_hashes) > 1:
        findings.append(
            FleetFinding(
                code="site_css_cross_repo_drift",
                scope="workspace",
                severity="critical",
                target="assets/ds/site.css",
                message=f"4개 저장소 간 site.css SHA-256 불일치 감지: {css_hashes}",
            )
        )
        deduct(30.0)

    # Check satellite standalone gates default False under dream8837z.github.io
    satellites = (
        ("microsaas", parent / "passive-income-microsaas-autopilot" / "microsaas_engine" / "config.py", f"{base_url}/passive-income-microsaas-autopilot"),
        ("devtool", parent / "devtool-ai-utility-autopilot" / "toolforge_engine" / "config.py", f"{base_url}/devtool-ai-utility-autopilot"),
    )
    standalone_defaults: dict[str, bool] = {}
    for label, cfg_path, sat_url in satellites:
        if cfg_path.exists():
            checked += 1
            fn = _load_resolve_standalone(cfg_path)
            if fn is None or fn(sat_url, {}) is not False:
                standalone_defaults[label] = True
                findings.append(
                    FleetFinding(
                        code="satellite_standalone_gate_open",
                        scope="satellite",
                        severity="critical",
                        target=str(cfg_path.name),
                        message=f"{label} 저장소가 dream8837z.github.io 하위에서도 STANDALONE_DOMAIN=False로 잠기지 않았습니다.",
                    )
                )
                deduct(40.0)
            else:
                standalone_defaults[label] = False

    # Inspect latest Tier-1 pSEO report if present
    pseo_rep_path = parent / "pseo-revenue-autopilot" / "data" / "adsense_guardian_report.json"
    pseo_verdict = "unavailable"
    if pseo_rep_path.exists():
        checked += 1
        try:
            rep = json.loads(pseo_rep_path.read_text(encoding="utf-8"))
            pseo_verdict = str(rep.get("verdict") or "unknown")
            if pseo_verdict == "BLOCK_DEPLOY":
                findings.append(
                    FleetFinding(
                        code="pseo_tier1_blocked",
                        scope="pseo",
                        severity="critical",
                        target="pseo-revenue-autopilot/data/adsense_guardian_report.json",
                        message=f"Tier-1 pSEO 자율판단 상태가 BLOCK_DEPLOY입니다 (score={rep.get('readiness_score')}).",
                    )
                )
                deduct(40.0)
        except (OSError, json.JSONDecodeError):
            pseo_verdict = "unreadable"

    metrics.update(
        {
            "css_sha_unique_count": len(unique_hashes),
            "css_repos_checked": sorted(css_hashes),
            "standalone_defaults": standalone_defaults,
            "pseo_tier1_verdict": pseo_verdict,
        }
    )
    return findings, round(score, 2), checked, metrics


def _default_fetcher(url: str, timeout: int = 12) -> tuple[int, str, str]:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0 (compatible; FinToolLab-AdSenseGuardian/2.0)"},
        method="GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return int(resp.status), resp.read().decode("utf-8", "replace"), ""
    except urllib.error.HTTPError as exc:
        return int(exc.code), "", f"HTTP {exc.code}"
    except Exception as exc:  # noqa: BLE001
        return 0, "", str(exc)[:120]


def _evaluate_live(
    base_url: str,
    *,
    policy: dict[str, Any],
    monetization_mode: str,
    fetcher: Callable[[str], tuple[int, str, str]] | None = None,
) -> tuple[list[FleetFinding], float, int, dict[str, Any]]:
    fetch = fetcher or _default_fetcher
    base = base_url.rstrip("/")
    findings: list[FleetFinding] = []
    score = 100.0
    checked = 0

    def deduct(pts: float) -> None:
        nonlocal score
        score = max(0.0, score - pts)

    def get_ok(path: str, scope: str) -> str | None:
        nonlocal checked
        checked += 1
        url = f"{base}{path}"
        status, body, err = fetch(url)
        if status != 200 or err:
            findings.append(
                FleetFinding(
                    code="live_http_failure",
                    scope=scope,
                    severity="critical",
                    target=url,
                    message=f"라이브 URL 응답 실패: {url} (status={status}, err={err})",
                )
            )
            deduct(25.0)
            return None
        return body

    # 1) Hub & shortform noindex verification
    hub_home = get_ok("/", "hub")
    if hub_home is not None:
        for legacy in FORBIDDEN_LEGACY_BRANDS:
            if legacy.lower() in hub_home.lower():
                findings.append(
                    FleetFinding(
                        code="live_legacy_brand_leak",
                        scope="hub",
                        severity="critical",
                        target="/",
                        message=f"라이브 허브 첫 화면에 금지 구 브랜드('{legacy}')가 노출되었습니다.",
                    )
                )
                deduct(35.0)
        if HUB_AD_RE.search(hub_home):
            findings.append(
                FleetFinding(
                    code="live_hub_ad_leak",
                    scope="hub",
                    severity="critical",
                    target="/",
                    message="라이브 허브 첫 화면에 광고 스크립트가 포함되었습니다.",
                )
            )
            deduct(40.0)
        if monetization_mode == "adsense_review" and REVIEW_AFF_RE.search(hub_home):
            findings.append(
                FleetFinding(
                    code="live_hub_affiliate_in_review",
                    scope="hub",
                    severity="critical",
                    target="/",
                    message="라이브 허브가 adsense_review 모드에서 제휴 박스를 노출하고 있습니다.",
                )
            )
            deduct(35.0)

    for p in ("/about.html", "/contact.html", "/privacy.html"):
        body = get_ok(p, "hub")
        if body is not None and HUB_AD_RE.search(body):
            findings.append(
                FleetFinding(
                    code="live_hub_ad_leak",
                    scope="hub",
                    severity="critical",
                    target=p,
                    message=f"라이브 허브 정책 페이지({p})에 광고 코드가 노출되었습니다.",
                )
            )
            deduct(30.0)

    ads_txt = get_ok("/ads.txt", "hub")
    if ads_txt is not None and PUBLISHER_LINE not in ads_txt:
        findings.append(
            FleetFinding(
                code="live_ads_txt_mismatch",
                scope="hub",
                severity="critical",
                target="/ads.txt",
                message="라이브 /ads.txt에 필수 게시자 라인이 없습니다.",
            )
        )
        deduct(35.0)

    robots_txt = get_ok("/robots.txt", "hub")
    if robots_txt is not None:
        _check_robots_content(robots_txt, base, findings, score_deduct=lambda _s, pts: deduct(pts))

    root_sm = get_ok("/sitemap.xml", "hub")
    if root_sm is not None:
        locs = [html_lib.unescape(u.strip()) for u in LOC_RE.findall(root_sm)]
        if locs != [f"{base}/sitemap-hub.xml", f"{base}/pseo-revenue-autopilot/sitemap.xml"]:
            findings.append(
                FleetFinding(
                    code="live_root_sitemap_mismatch",
                    scope="hub",
                    severity="critical",
                    target="/sitemap.xml",
                    message=f"라이브 루트 /sitemap.xml 불일치: {locs}",
                )
            )
            deduct(30.0)

    hub_sm = get_ok("/sitemap-hub.xml", "hub")
    if hub_sm is not None and len(LOC_RE.findall(hub_sm)) != 4:
        findings.append(
            FleetFinding(
                code="live_hub_sitemap_count",
                scope="hub",
                severity="critical",
                target="/sitemap-hub.xml",
                message="라이브 /sitemap-hub.xml 항목 수가 4개가 아닙니다.",
            )
        )
        deduct(20.0)

    get_ok("/llms.txt", "hub")

    sf_body = get_ok("/shortform-agency/index.html", "shortform")
    if sf_body is not None:
        rm = ROBOTS_META_RE.search(sf_body)
        if not rm or "noindex" not in rm.group(1).lower():
            findings.append(
                FleetFinding(
                    code="live_shortform_indexed",
                    scope="shortform",
                    severity="critical",
                    target="/shortform-agency/index.html",
                    message="라이브 /shortform-agency/index.html이 noindex 상태가 아닙니다.",
                )
            )
            deduct(30.0)
        if HUB_AD_RE.search(sf_body):
            findings.append(
                FleetFinding(
                    code="live_shortform_ad_leak",
                    scope="shortform",
                    severity="critical",
                    target="/shortform-agency/index.html",
                    message="라이브 /shortform-agency/index.html에 광고 코드가 있습니다.",
                )
            )
            deduct(30.0)

    # 2) pSEO sitemap + sampled indexed URLs + noindex isolation verification
    pseo_locs: list[str] = []
    pseo_sm = get_ok("/pseo-revenue-autopilot/sitemap.xml", "pseo")
    if pseo_sm is not None:
        pseo_locs = [html_lib.unescape(u.strip()) for u in LOC_RE.findall(pseo_sm)]
        if not (int(policy["min_pseo_sitemap_urls"]) <= len(pseo_locs) <= int(policy["max_pseo_sitemap_urls"])):
            findings.append(
                FleetFinding(
                    code="live_pseo_sitemap_out_of_range",
                    scope="pseo",
                    severity="critical",
                    target="/pseo-revenue-autopilot/sitemap.xml",
                    message=(
                        f"라이브 pSEO sitemap URL 수({len(pseo_locs)})가 "
                        f"[{policy['min_pseo_sitemap_urls']}, {policy['max_pseo_sitemap_urls']}] 범위를 벗어났습니다."
                    ),
                )
            )
            deduct(30.0)

        # Deterministic representative sample covering home, guides, and tool pages
        sample_limit = int(policy["live_sample_size"])
        prioritized: list[str] = []
        for pattern in ("/pseo-revenue-autopilot/index.html", "/pseo-revenue-autopilot/guides/index.html", "/guides/", "/deposit/", "/loan/", "/salary/", "/tax/"):
            match = next((u for u in pseo_locs if pattern in u and u not in prioritized), None)
            if match:
                prioritized.append(match)
        for u in pseo_locs:
            if len(prioritized) >= sample_limit:
                break
            if u not in prioritized:
                prioritized.append(u)

        for sample_url in prioritized[:sample_limit]:
            checked += 1
            st, body, err = fetch(sample_url)
            if st != 200 or err:
                findings.append(
                    FleetFinding(
                        code="live_pseo_sample_http_failure",
                        scope="pseo",
                        severity="critical",
                        target=sample_url,
                        message=f"pSEO 색인 샘플 응답 실패: {sample_url} (status={st}, err={err})",
                    )
                )
                deduct(20.0)
                continue
            if 'name="robots" content="noindex' in body.lower():
                findings.append(
                    FleetFinding(
                        code="live_pseo_sitemap_url_is_noindex",
                        scope="pseo",
                        severity="critical",
                        target=sample_url,
                        message=f"sitemap.xml 등록 URL에 noindex 메타가 감지되었습니다: {sample_url}",
                    )
                )
                deduct(25.0)
            if "ymyl-disclaimer" not in body:
                findings.append(
                    FleetFinding(
                        code="live_pseo_missing_ymyl",
                        scope="pseo",
                        severity="critical",
                        target=sample_url,
                        message=f"라이브 pSEO 페이지에 YMYL 면책 고지가 없습니다: {sample_url}",
                    )
                )
                deduct(20.0)
            for raw_val in OUT_VALUE_RE.findall(body):
                val = re.sub(r"<[^>]+>", "", raw_val).strip()
                if val == "-" or "계산 중" in val:
                    findings.append(
                        FleetFinding(
                            code="live_pseo_static_placeholder",
                            scope="pseo",
                            severity="critical",
                            target=sample_url,
                            message=f"라이브 pSEO 위젯 초기값 placeholder 감지: {sample_url}",
                        )
                    )
                    deduct(20.0)
                    break
            if monetization_mode == "adsense_review" and REVIEW_AFF_RE.search(body):
                findings.append(
                    FleetFinding(
                        code="live_pseo_affiliate_in_review",
                        scope="pseo",
                        severity="critical",
                        target=sample_url,
                        message=f"adsense_review 모드 라이브 pSEO 페이지에 제휴 노출: {sample_url}",
                    )
                )
                deduct(35.0)

    for noindex_probe in ("/pseo-revenue-autopilot/en/index.html", "/pseo-revenue-autopilot/deposit/deposit-1000man-12m.html"):
        body = get_ok(noindex_probe, "pseo")
        if body is not None:
            rm = ROBOTS_META_RE.search(body)
            if not rm or "noindex" not in rm.group(1).lower():
                findings.append(
                    FleetFinding(
                        code="live_pseo_variant_indexed",
                        scope="pseo",
                        severity="critical",
                        target=noindex_probe,
                        message=f"비대표/영문 파생 URL({noindex_probe})이 noindex가 아닙니다.",
                    )
                )
                deduct(30.0)
            if HUB_AD_RE.search(body):
                findings.append(
                    FleetFinding(
                        code="live_pseo_ads_on_noindex",
                        scope="pseo",
                        severity="critical",
                        target=noindex_probe,
                        message=f"noindex pSEO 페이지({noindex_probe})에 광고 코드가 남아 있습니다.",
                    )
                )
                deduct(35.0)

    # 3) Standalone satellite isolation verification (WealthStack & ToolForge)
    for sat_slug in ("passive-income-microsaas-autopilot", "devtool-ai-utility-autopilot"):
        sm_body = get_ok(f"/{sat_slug}/sitemap.xml", "satellite")
        if sm_body is not None and len(LOC_RE.findall(sm_body)) > 0:
            findings.append(
                FleetFinding(
                    code="live_satellite_sitemap_not_empty",
                    scope="satellite",
                    severity="critical",
                    target=f"/{sat_slug}/sitemap.xml",
                    message=f"위성 저장소({sat_slug}) sitemap.xml이 비어 있지 않습니다.",
                )
            )
            deduct(35.0)
        idx_body = get_ok(f"/{sat_slug}/index.html", "satellite")
        if idx_body is not None:
            rm = ROBOTS_META_RE.search(idx_body)
            if not rm or "noindex" not in rm.group(1).lower():
                findings.append(
                    FleetFinding(
                        code="live_satellite_indexed",
                        scope="satellite",
                        severity="critical",
                        target=f"/{sat_slug}/index.html",
                        message=f"위성 저장소({sat_slug}) index.html이 noindex 상태가 아닙니다.",
                    )
                )
                deduct(40.0)
            if HUB_AD_RE.search(idx_body):
                findings.append(
                    FleetFinding(
                        code="live_satellite_ad_leak",
                        scope="satellite",
                        severity="critical",
                        target=f"/{sat_slug}/index.html",
                        message=f"위성 저장소({sat_slug}) noindex 페이지에 광고 스크립트가 남아 있습니다.",
                    )
                )
                deduct(40.0)

    metrics = {"pseo_sitemap_urls": len(pseo_locs), "sample_limit": int(policy["live_sample_size"])}
    return findings, round(score, 2), checked, metrics


def evolve_fleet_policy(
    data_dir: Path,
    policy: dict[str, Any],
    *,
    score: float,
    critical_count: int,
    warning_count: int,
    mode: str,
) -> tuple[dict[str, Any], str]:
    updated = json.loads(json.dumps(policy))
    updated["ema_score"] = round(0.3 * score + 0.7 * float(updated.get("ema_score", score)), 2)

    threshold = float(updated["readiness_threshold"])
    if critical_count == 0 and warning_count == 0 and score >= threshold and mode in ("live", "workspace", "static"):
        updated["green_streak"] = int(updated.get("green_streak", 0)) + 1
        rationale = f"{mode} 모드 무결점 {score:.1f}점 통과 (연속 {updated['green_streak']}회)"
    else:
        updated["green_streak"] = 0
        rationale = f"{mode} 모드 결함/경고 감지로 연속 녹색 스트릭 초기화 (critical={critical_count}, warning={warning_count})"

    now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    updated["generation"] = int(updated.get("generation", 0)) + 1
    updated["policy_version"] = int(updated.get("policy_version", 1)) + 1
    updated["updated_at_utc"] = now_utc
    updated["last_rationale"] = rationale

    save_fleet_policy(data_dir, updated)
    append_fleet_ledger(
        data_dir,
        {
            "event": "fleet_audit",
            "mode": mode,
            "generation": updated["generation"],
            "policy_version": updated["policy_version"],
            "timestamp_utc": now_utc,
            "score": score,
            "critical_count": critical_count,
            "warning_count": warning_count,
            "green_streak": updated["green_streak"],
            "rationale": rationale,
            "policy_snapshot": updated,
        },
    )
    return updated, rationale


class GitHubAlertClient:
    """Minimal GitHub REST client for autopilot-alert issue lifecycle."""

    def __init__(self, token: str, repo: str) -> None:
        self.token = token
        self.repo = repo

    def _req(self, method: str, path: str, body: dict[str, Any] | None = None) -> Any:
        url = path if path.startswith("http") else f"{API_BASE}/repos/{self.repo}{path}"
        data = json.dumps(body).encode("utf-8") if body is not None else None
        req = urllib.request.Request(
            url,
            data=data,
            method=method,
            headers={
                "Authorization": f"Bearer {self.token}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
                "User-Agent": "FinToolLab-AdSenseGuardian/2.0",
            },
        )
        with urllib.request.urlopen(req, timeout=20) as resp:
            raw = resp.read().decode("utf-8") or "null"
            return json.loads(raw)

    def get(self, path: str) -> Any:
        return self._req("GET", path)

    def post(self, path: str, body: dict[str, Any]) -> Any:
        return self._req("POST", path, body)

    def patch(self, path: str, body: dict[str, Any]) -> Any:
        return self._req("PATCH", path, body)


def upsert_or_close_alert_issue(
    gh: Any,
    *,
    verdict: str,
    markdown_body: str,
    critical_count: int,
    dry_run: bool = False,
) -> str:
    """Open/comment on `autopilot-alert: adsense-guardian` when blocked; auto-close once recovered."""
    if dry_run:
        return "dry_run"
    issues = gh.get(f"/issues?state=open&labels={ISSUE_LABEL}&per_page=50") or []
    existing = next((it for it in issues if it.get("title") == ISSUE_TITLE and "pull_request" not in it), None)

    if critical_count > 0 or verdict == "BLOCK_SUBMISSION_REMEDIATE":
        if existing is not None:
            gh.post(f"/issues/{existing['number']}/comments", {"body": markdown_body})
            return "commented"
        gh.post("/issues", {"title": ISSUE_TITLE, "body": markdown_body, "labels": [ISSUE_LABEL]})
        return "created"

    if existing is not None:
        gh.post(
            f"/issues/{existing['number']}/comments",
            {"body": f"### 회복 확인 완료 (`{verdict}`)\n\n치명 결함이 0건으로 해소되어 이슈를 자동 종료합니다.\n\n" + markdown_body},
        )
        gh.patch(f"/issues/{existing['number']}", {"state": "closed"})
        return "closed"
    return "none"


def render_fleet_markdown(report: FleetReport) -> str:
    lines = [
        f"## FinToolLab AdSense Fleet Guardian ({report.mode})",
        "",
        f"- **verdict**: `{report.verdict}`",
        f"- **readiness_score**: `{report.readiness_score:.2f} / 100` (streak `{report.green_streak}/{report.required_green_streak}`)",
        f"- **policy**: gen `{report.generation}` (v`{report.policy_version}`)",
        f"- **checked_targets**: `{report.checked_targets}` | **critical**: `{len(report.critical_findings)}` | **warning**: `{len(report.warning_findings)}`",
        f"- **rationale**: {report.rationale}",
    ]
    if report.metrics:
        lines.append(f"- **metrics**: `{json.dumps(report.metrics, ensure_ascii=False)}`")
    if report.findings:
        lines += ["", "### Findings"]
        for f in report.findings[:30]:
            lines.append(f"- **[{f.severity.upper()}] `{f.code}`** (`{f.scope}:{f.target}`): {f.message}")
    return "\n".join(lines) + "\n"


def run_fleet_audit(
    *,
    mode: str,
    site_dir: Path | None = None,
    repo_root: Path | None = None,
    data_dir: Path | None = None,
    base_url: str = BASE_URL,
    monetization_mode: str = "adsense_review",
    persist_learning: bool = True,
    fetcher: Callable[[str], tuple[int, str, str]] | None = None,
) -> FleetReport:
    if data_dir is not None:
        policy = load_fleet_policy(data_dir)
    else:
        policy = json.loads(json.dumps(DEFAULT_FLEET_POLICY))

    if mode == "static":
        if site_dir is None:
            raise ValueError("--site-dir is required for static mode")
        findings, score, checked, metrics = _evaluate_static(
            site_dir,
            repo_root=repo_root,
            policy=policy,
            monetization_mode=monetization_mode,
            base_url=base_url.rstrip("/"),
        )
    elif mode == "workspace":
        if repo_root is None:
            raise ValueError("--repo-root is required for workspace mode")
        findings, score, checked, metrics = _evaluate_workspace(
            site_dir or repo_root,
            repo_root=repo_root,
            policy=policy,
            monetization_mode=monetization_mode,
            base_url=base_url.rstrip("/"),
        )
    elif mode == "live":
        findings, score, checked, metrics = _evaluate_live(
            base_url.rstrip("/"),
            policy=policy,
            monetization_mode=monetization_mode,
            fetcher=fetcher,
        )
    else:
        raise ValueError(f"Unsupported mode: {mode}")

    crit_cnt = sum(1 for f in findings if f.severity == "critical")
    warn_cnt = sum(1 for f in findings if f.severity == "warning")

    rationale = str(policy.get("last_rationale", ""))
    if persist_learning and data_dir is not None:
        policy, rationale = evolve_fleet_policy(
            data_dir,
            policy,
            score=score,
            critical_count=crit_cnt,
            warning_count=warn_cnt,
            mode=mode,
        )

    streak = int(policy.get("green_streak", 0))
    req_streak = int(policy["required_green_streak"])
    threshold = float(policy["readiness_threshold"])

    if crit_cnt > 0:
        verdict = "BLOCK_SUBMISSION_REMEDIATE"
    elif score >= threshold and (streak >= req_streak or not persist_learning) and warn_cnt == 0:
        verdict = "READY_FOR_ADSENSE_SUBMISSION"
    else:
        verdict = "MONITOR_HOLD"

    report = FleetReport(
        mode=mode,
        verdict=verdict,
        readiness_score=score,
        green_streak=streak,
        required_green_streak=req_streak,
        generation=int(policy["generation"]),
        policy_version=int(policy["policy_version"]),
        checked_targets=checked,
        findings=findings,
        metrics=metrics,
        rationale=rationale,
    )
    if persist_learning and data_dir is not None:
        _atomic_write_json(
            data_dir / "adsense_fleet_report.json",
            {
                "checked_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                **asdict(report),
            },
        )
    return report


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="FinToolLab Domain-Wide AdSense Guardian Sentinel")
    ap.add_argument("--mode", choices=("static", "workspace", "live"), default="static")
    ap.add_argument("--site-dir", default=".", help="Static built directory (e.g., _site or .)")
    ap.add_argument("--repo-root", default=".", help="Hub repository root for COMMON_SHA256SUMS and sibling check")
    ap.add_argument("--data-dir", default="", help="Optional state directory for persistent fleet learning")
    ap.add_argument("--base-url", default=BASE_URL)
    ap.add_argument("--monetization-mode", default="")
    ap.add_argument("--fail-on-block", action="store_true")
    ap.add_argument("--open-issue", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--learn-rejection", default="")
    ap.add_argument("--rollback-gen", type=int, default=None)
    ap.add_argument("--json-out", default="")
    args = ap.parse_args(argv)

    repo_root = Path(args.repo_root).resolve() if args.repo_root else None
    site_dir = Path(args.site_dir).resolve() if args.site_dir else None
    data_dir = Path(args.data_dir).resolve() if args.data_dir else None

    if args.learn_rejection:
        if data_dir is None:
            data_dir = (repo_root / "data") if repo_root else Path("data")
        res = learn_from_rejection(data_dir, args.learn_rejection)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        if not args.open_issue and not args.fail_on_block and args.rollback_gen is None and args.mode == "static":
            return 0

    if args.rollback_gen is not None:
        if data_dir is None:
            data_dir = (repo_root / "data") if repo_root else Path("data")
        res = rollback_fleet_policy(data_dir, args.rollback_gen)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    raw_mode = (args.monetization_mode or os.environ.get("MONETIZATION_MODE", "adsense_review")).strip().lower()
    mon_mode = "monetize" if raw_mode == "monetize" else "adsense_review"
    dry_run = args.dry_run or (os.environ.get("DRY_RUN", "false").strip().lower() == "true")

    report = run_fleet_audit(
        mode=args.mode,
        site_dir=site_dir,
        repo_root=repo_root,
        data_dir=data_dir,
        base_url=args.base_url,
        monetization_mode=mon_mode,
        persist_learning=data_dir is not None,
    )

    md = render_fleet_markdown(report)
    if args.open_issue and report.mode == "live":
        token = os.environ.get("GITHUB_TOKEN", "").strip()
        repo = os.environ.get("GITHUB_REPOSITORY", "").strip()
        if token and repo:
            report.issue_action = upsert_or_close_alert_issue(
                GitHubAlertClient(token, repo),
                verdict=report.verdict,
                markdown_body=md,
                critical_count=len(report.critical_findings),
                dry_run=dry_run,
            )

    summary_path = os.environ.get("GITHUB_STEP_SUMMARY", "")
    if summary_path:
        with open(summary_path, "a", encoding="utf-8") as fh:
            fh.write(md)

    if args.json_out:
        _atomic_write_json(Path(args.json_out), asdict(report))

    print(md)
    if args.fail_on_block and report.verdict == "BLOCK_SUBMISSION_REMEDIATE":
        print(f"::error title=adsense_guardian_fleet_block::critical={len(report.critical_findings)}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

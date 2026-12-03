"""Live GitHub fleet telemetry, job-level timeline, HTTP deployment checks, and revenue collector."""

from __future__ import annotations

import concurrent.futures
import json
import os
import shutil
import subprocess
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

KST = timezone(timedelta(hours=9))
DEFAULT_OWNER = "dream8837z"

ENGINE_DIR = Path(__file__).resolve().parent.parent
SITE_ROOT = ENGINE_DIR.parent.parent
DATA_DIR = ENGINE_DIR / "data"

ACTIVE_REVENUE_REPOS: Dict[str, Dict[str, Any]] = {
    "dream8837z.github.io": {
        "display_name": "FinToolLab 허브 · B2B 숏폼",
        "role": "메인 수익 허브 · AI 컴퍼니 · B2B 에이전시 · 운영 현황",
        "revenue_tags": ["AdSense", "Coupang", "B2B Shortform"],
        "deploy_url": "https://dream8837z.github.io/",
    },
    "pseo-revenue-autopilot": {
        "display_name": "핀툴랩 (FinToolLab) 505종 pSEO",
        "role": "6대 공공 API 연동 금융·부동산·청약·세금 계산기 505종 자동 빌드/배포",
        "revenue_tags": ["AdSense", "Coupang", "GA4", "IndexNow"],
        "deploy_url": "https://dream8837z.github.io/pseo-revenue-autopilot/",
    },
    "passive-income-microsaas-autopilot": {
        "display_name": "WealthStack Studio 113종",
        "role": "글로벌/미국 고단가(High-CPC) 금융 Micro-SaaS 113페이지 자동화",
        "revenue_tags": ["US AdSense", "High-CPC Affiliate"],
        "deploy_url": "https://dream8837z.github.io/passive-income-microsaas-autopilot/",
    },
    "devtool-ai-utility-autopilot": {
        "display_name": "ToolForge Pro 95종",
        "role": "클라이언트 사이드 개발자 도구 · AI 프롬프트 유틸리티 95종 포털",
        "revenue_tags": ["AdSense", "AI/Cloud Affiliate", "IndexNow"],
        "deploy_url": "https://dream8837z.github.io/devtool-ai-utility-autopilot/",
    },
    "youtube-shorts-autopilot": {
        "display_name": "유튜브 쇼츠 30fps 자동제작",
        "role": "Remotion 30fps + 자가진화(Gen 19) 금융·보조금 쇼츠 일일 자동 업로드",
        "revenue_tags": ["YouTube RPM", "Finlife/Coupang CTA"],
        "deploy_url": "https://github.com/dream8837z/youtube-shorts-autopilot/actions",
    },
    "shopping_shorts_automation": {
        "display_name": "쿠팡 쇼핑 쇼츠 밴딧",
        "role": "쿠팡 파트너스 8대 카테고리 UCB1 밴딧 학습 · 쇼츠 자동 제작",
        "revenue_tags": ["Coupang Partners", "YouTube Shorts"],
        "deploy_url": "https://github.com/dream8837z/shopping_shorts_automation/actions",
    },
    "hallelujah": {
        "display_name": "할렐루야 찬양대 웹앱",
        "role": "Cloudflare Pages 자동 배포 실시간 연습/악보 웹앱",
        "revenue_tags": ["Cloudflare Pages"],
        "deploy_url": "https://hallelujah.hanbin.space/",
    },
}

DEPLOYMENT_TARGETS: List[Dict[str, Any]] = [
    {
        "name": "핀툴랩 (FinToolLab) 메인 허브",
        "url": "https://dream8837z.github.io/",
        "repo": "dream8837z.github.io",
        "revenue_tags": ["AdSense", "Coupang AF9272027", "GA4"],
    },
    {
        "name": "핀툴랩 505종 공공API 계산기",
        "url": "https://dream8837z.github.io/pseo-revenue-autopilot/",
        "repo": "pseo-revenue-autopilot",
        "revenue_tags": ["AdSense", "Coupang", "IndexNow"],
    },
    {
        "name": "ToolForge Pro 95종 DevTools",
        "url": "https://dream8837z.github.io/devtool-ai-utility-autopilot/",
        "repo": "devtool-ai-utility-autopilot",
        "revenue_tags": ["AdSense", "AI/Cloud Affiliate"],
    },
    {
        "name": "WealthStack Studio 113종 (EN)",
        "url": "https://dream8837z.github.io/passive-income-microsaas-autopilot/",
        "repo": "passive-income-microsaas-autopilot",
        "revenue_tags": ["US High-CPC AdSense", "Affiliate"],
    },
    {
        "name": "B2B 숏폼 무인 에이전시",
        "url": "https://dream8837z.github.io/shortform-agency/",
        "repo": "dream8837z.github.io",
        "revenue_tags": ["B2B Inbound", "SEO/GEO Blog"],
    },
    {
        "name": "무소음 복리 스튜디오",
        "url": "https://dream8837z.github.io/boring-marketing-studio/dashboard/",
        "repo": "dream8837z.github.io",
        "revenue_tags": ["Attribution Funnel"],
    },
    {
        "name": "KAIRA 88일 리추얼 OS",
        "url": "https://kaira-admath.pages.dev/",
        "repo": "dream8837z.github.io",
        "revenue_tags": ["SaaS", "Cloudflare Pages"],
    },
    {
        "name": "할렐루야 찬양대 라이브 앱",
        "url": "https://hallelujah.hanbin.space/",
        "repo": "hallelujah",
        "revenue_tags": ["Cloudflare Pages"],
    },
]

KNOWN_REMEDIATIONS: Dict[str, Dict[str, Any]] = {
    "dream8837z.github.io": {
        "secret_name": "YOUTUBE_REFRESH_TOKEN",
        "severity": "warn",
        "category": "DEGRADED_AUTH",
        "summary": "유튜브 OAuth2 Refresh Token 점검 필요. 블로그·SEO·Vembit·MLOps는 정상 격리 동작.",
        "action": "GitHub Secrets의 YOUTUBE_REFRESH_TOKEN 유효성 확인",
        "secrets_url": "https://github.com/dream8837z/dream8837z.github.io/settings/secrets/actions",
    },
    "youtube-shorts-autopilot": {
        "secret_name": "YOUTUBE_REFRESH_TOKEN / LLM_API",
        "severity": "warn",
        "category": "DEGRADED_AUTH",
        "summary": "클라우드 쇼츠 업로드 단계에서 OAuth 또는 외부 API 오류 발생.",
        "action": "YOUTUBE_REFRESH_TOKEN 및 API 키 유효성 점검",
        "secrets_url": "https://github.com/dream8837z/youtube-shorts-autopilot/settings/secrets/actions",
    },
    "shopping_shorts_automation": {
        "secret_name": "AUTOPILOT_ENV",
        "severity": "danger",
        "category": "DEGRADED_NETWORK",
        "summary": "LLM 제공자 또는 YouTube 인증 점검 필요.",
        "action": "AUTOPILOT_ENV 내 GROQ_MODEL / API 키 및 YT 토큰 확인",
        "secrets_url": "https://github.com/dream8837z/shopping_shorts_automation/settings/secrets/actions",
    },
}



VEMBIT_STALE_HOURS = 3


def vembit_public_status(state: Any, now: Optional[datetime] = None) -> Dict[str, Any]:
    """H-04b: public telemetry carries only ok/degraded; no price, balance, signal or account fields."""
    if not isinstance(state, dict):
        return {"status": "degraded", "reason": "no_state"}
    ts_raw = str(state.get("updated_at_utc") or "")
    try:
        ts = datetime.fromisoformat(ts_raw.replace("Z", "+00:00"))
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)
    except ValueError:
        return {"status": "degraded", "reason": "bad_timestamp"}
    age_h = ((now or datetime.now(timezone.utc)) - ts).total_seconds() / 3600.0
    if age_h > VEMBIT_STALE_HOURS:
        return {"status": "degraded", "reason": "stale", "updated_at_utc": ts.isoformat(timespec="seconds")}
    if state.get("execution_mode") in ("BLOCKED", "REJECTED"):
        return {"status": "degraded", "reason": "guard", "updated_at_utc": ts.isoformat(timespec="seconds")}
    return {"status": "ok", "updated_at_utc": ts.isoformat(timespec="seconds")}

def _find_gh_bin() -> Optional[str]:
    found = shutil.which("gh")
    if found:
        return found
    local_gh = Path.home() / ".local" / "bin" / "gh"
    if local_gh.exists():
        return str(local_gh)
    return None


def _gh_api_json(path: str, token: Optional[str] = None) -> Any:
    gh_bin = _find_gh_bin()
    if gh_bin and not os.getenv("GITHUB_ACTIONS"):
        proc = subprocess.run(
            [gh_bin, "api", path],
            capture_output=True,
            text=True,
            timeout=20,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            return json.loads(proc.stdout)

    url = f"https://api.github.com{path}"
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "mlops-fleet-engine/2.0",
    }
    tok = token or os.getenv("GH_TOKEN") or os.getenv("GITHUB_TOKEN") or ""
    if tok:
        headers["Authorization"] = f"Bearer {tok}"
    req = urllib.request.Request(url, headers=headers, method="GET")
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def classify_repo_status(
    runs: List[Dict[str, Any]],
    repo_name: str,
    diagnose_text: str = "",
    publish_result: Optional[Dict[str, Any]] = None,
) -> str:
    """Classify a repository's operational health across the latest run of each workflow."""
    if not runs:
        return "STATIC_OR_LOCAL"

    latest_by_workflow: Dict[str, Dict[str, Any]] = {}
    for run in runs:
        wf_key = run.get("name") or "default"
        if wf_key not in latest_by_workflow:
            latest_by_workflow[wf_key] = run

    failed_workflows = [
        run
        for run in latest_by_workflow.values()
        if (run.get("conclusion") or "").lower() in ("failure", "timed_out", "cancelled")
    ]

    if failed_workflows:
        lower_diag = diagnose_text.lower()
        if "cloudflare" in lower_diag or "403" in lower_diag:
            return "DEGRADED_NETWORK"
        if repo_name in KNOWN_REMEDIATIONS:
            return str(KNOWN_REMEDIATIONS[repo_name]["category"])
        return "FAILING"

    if publish_result and publish_result.get("mode") == "OAUTH_REFRESH_FAILED":
        return "DEGRADED_AUTH"

    return "HEALTHY"


def _read_json_safe(path: Path) -> Any:
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def _collect_local_learning_artifacts() -> Dict[str, Any]:
    shortform_policy = _read_json_safe(
        SITE_ROOT / "autopilot" / "shortform-agency-autopilot" / "data" / "learned_policy.json"
    )
    shortform_history = _read_json_safe(
        SITE_ROOT / "autopilot" / "shortform-agency-autopilot" / "data" / "evolution_history.json"
    )
    shortform_pub = _read_json_safe(
        SITE_ROOT / "autopilot" / "shortform-agency-autopilot" / "output" / "publish_queue" / "last_publish_result.json"
    )
    vembit_state = _read_json_safe(
        SITE_ROOT / "autopilot" / "vembit-btc-autopilot" / "data" / "vembit_state.json"
    )

    projects_root = SITE_ROOT.parent
    yt_state = _read_json_safe(
        projects_root / "youtube-shorts-autopilot" / "output" / "learning" / "evolution_state.json"
    )
    shop_diag_path = projects_root / "shopping_shorts_automation" / "data" / "diagnose.md"
    shop_diag = shop_diag_path.read_text(encoding="utf-8", errors="ignore") if shop_diag_path.exists() else ""

    return {
        "shortform_policy": shortform_policy if isinstance(shortform_policy, dict) else {},
        "shortform_history_count": len(shortform_history) if isinstance(shortform_history, list) else 0,
        "shortform_publish_result": shortform_pub if isinstance(shortform_pub, dict) else None,
        "vembit_btc": vembit_public_status(vembit_state),
        "youtube_shorts_generation": yt_state.get("generation") if isinstance(yt_state, dict) else None,
        "youtube_shorts_variant_stats": yt_state.get("variant_stats") if isinstance(yt_state, dict) else {},
        "youtube_shorts_topic_stats": yt_state.get("topic_stats") if isinstance(yt_state, dict) else {},
        "shopping_diagnose_text": shop_diag,
    }


def _fetch_repos_list(owner: str, token: Optional[str]) -> List[Dict[str, Any]]:
    try:
        user_repos = _gh_api_json("/user/repos?per_page=100&affiliation=owner", token=token)
        if isinstance(user_repos, list) and user_repos:
            return user_repos
    except Exception:
        pass

    pub_repos = _gh_api_json(f"/users/{owner}/repos?per_page=100", token=token)
    return pub_repos if isinstance(pub_repos, list) else []


def _fetch_run_jobs(full_name: str, run_id: Any, token: Optional[str]) -> List[Dict[str, Any]]:
    if not run_id:
        return []
    try:
        data = _gh_api_json(f"/repos/{full_name}/actions/runs/{run_id}/jobs?per_page=10", token=token)
        jobs = []
        for j in (data.get("jobs") or [])[:6]:
            started = j.get("started_at") or ""
            completed = j.get("completed_at") or ""
            dur_sec = None
            if started and completed:
                try:
                    t0 = datetime.fromisoformat(started.replace("Z", "+00:00"))
                    t1 = datetime.fromisoformat(completed.replace("Z", "+00:00"))
                    dur_sec = max(0, int((t1 - t0).total_seconds()))
                except Exception:
                    dur_sec = None
            failed_step = ""
            for st in j.get("steps") or []:
                if (st.get("conclusion") or "").lower() == "failure":
                    failed_step = st.get("name") or ""
                    break
            jobs.append(
                {
                    "name": j.get("name") or "job",
                    "status": j.get("status") or "",
                    "conclusion": j.get("conclusion") or "",
                    "duration_sec": dur_sec,
                    "failed_step": failed_step,
                }
            )
        return jobs
    except Exception:
        return []


def _fetch_workflow_runs(full_name: str, token: Optional[str]) -> List[Dict[str, Any]]:
    try:
        data = _gh_api_json(f"/repos/{full_name}/actions/runs?per_page=8", token=token)
        runs = data.get("workflow_runs") or []
        simplified: List[Dict[str, Any]] = []
        seen_wf_jobs = set()
        for r in runs[:8]:
            wf_name = r.get("name") or "workflow"
            rid = r.get("id")
            jobs: List[Dict[str, Any]] = []
            if wf_name not in seen_wf_jobs and len(seen_wf_jobs) < 3:
                seen_wf_jobs.add(wf_name)
                jobs = _fetch_run_jobs(full_name, rid, token)
            simplified.append(
                {
                    "id": rid,
                    "name": wf_name,
                    "status": r.get("status") or "",
                    "conclusion": r.get("conclusion") or "",
                    "event": r.get("event") or "",
                    "created_at": r.get("created_at") or "",
                    "html_url": r.get("html_url") or "",
                    "jobs": jobs,
                }
            )
        return simplified
    except Exception:
        return []


def _probe_single_url(target: Dict[str, Any]) -> Dict[str, Any]:
    url = target["url"]
    t0 = time.monotonic()
    status_code = 0
    ok = False
    err_msg = ""
    for method in ("HEAD", "GET"):
        try:
            req = urllib.request.Request(
                url,
                headers={"User-Agent": "mlops-fleet-healthcheck/2.0"},
                method=method,
            )
            with urllib.request.urlopen(req, timeout=6) as resp:
                status_code = int(getattr(resp, "status", 200))
                ok = 200 <= status_code < 400
                break
        except urllib.error.HTTPError as exc:
            status_code = int(exc.code)
            if method == "HEAD" and status_code in (403, 405):
                continue
            err_msg = f"HTTP {status_code}"
            break
        except Exception as exc:
            err_msg = str(exc)[:80]
            if method == "GET":
                break
    latency_ms = int((time.monotonic() - t0) * 1000)
    return {
        **target,
        "status_code": status_code,
        "ok": ok,
        "latency_ms": latency_ms,
        "error": err_msg,
        "checked_at_kst": datetime.now(KST).isoformat(timespec="seconds"),
    }


def check_deployments(offline: bool = False, previous_deployments: Optional[List[Dict[str, Any]]] = None) -> List[Dict[str, Any]]:
    """Probe all deployed revenue websites concurrently for live HTTP status and latency."""
    if offline:
        if previous_deployments:
            return previous_deployments
        return [
            {
                **t,
                "status_code": 200,
                "ok": True,
                "latency_ms": 0,
                "error": "",
                "checked_at_kst": datetime.now(KST).isoformat(timespec="seconds"),
            }
            for t in DEPLOYMENT_TARGETS
        ]

    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        return list(pool.map(_probe_single_url, DEPLOYMENT_TARGETS))


def _build_diagnostics(repos_out: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    diagnostics: List[Dict[str, Any]] = []
    for repo in repos_out:
        runs = repo.get("recent_runs") or []
        latest_by_wf: Dict[str, Dict[str, Any]] = {}
        for r in runs:
            wn = r.get("name") or "workflow"
            if wn not in latest_by_wf:
                latest_by_wf[wn] = r

        failed_wf = next(
            (r for r in latest_by_wf.values() if (r.get("conclusion") or "").lower() in ("failure", "timed_out", "cancelled")),
            None,
        )
        if failed_wf:
            failed_job = next(
                (j for j in (failed_wf.get("jobs") or []) if (j.get("conclusion") or "").lower() == "failure"),
                None,
            )
            failed_step = (failed_job or {}).get("failed_step") or "Run step"
            rem = KNOWN_REMEDIATIONS.get(repo["name"], {})
            diagnostics.append(
                {
                    "repo": repo["name"],
                    "display_name": repo.get("display_name") or repo["name"],
                    "status": "ACTION_NEEDED",
                    "workflow": failed_wf.get("name") or "",
                    "failed_step": f"{(failed_job or {}).get('name', 'job')} → {failed_step}",
                    "root_cause": rem.get("summary") or "최근 워크플로우 실행이 실패 상태로 종료됨",
                    "remediation": rem.get("action") or "GitHub Actions 로그 확인 필요",
                    "actions_url": failed_wf.get("html_url") or f"{repo.get('html_url', '')}/actions",
                }
            )
        else:
            latest = runs[0] if runs else {}
            diagnostics.append(
                {
                    "repo": repo["name"],
                    "display_name": repo.get("display_name") or repo["name"],
                    "status": "OK",
                    "workflow": latest.get("name") or "All workflows",
                    "failed_step": "—",
                    "root_cause": "최근 모든 워크플로우 및 배포 파이프라인 정상 통과",
                    "remediation": "자동 스케줄 유지",
                    "actions_url": latest.get("html_url") or f"{repo.get('html_url', '')}/actions",
                }
            )
    return diagnostics


def _extract_kakao_reports(repos_out: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    reports: List[Dict[str, Any]] = []
    for repo in repos_out:
        for run in repo.get("recent_runs") or []:
            nm = run.get("name") or ""
            if "kakao" in nm.lower() or "카카오" in nm:
                reports.append(
                    {
                        "repo": repo["name"],
                        "workflow": nm,
                        "conclusion": run.get("conclusion") or run.get("status") or "unknown",
                        "created_at": run.get("created_at") or "",
                        "html_url": run.get("html_url") or "",
                    }
                )
                break
    return reports


def collect_fleet_telemetry(
    owner: str = DEFAULT_OWNER,
    previous_path: Optional[Path] = None,
    output_path: Optional[Path] = None,
    offline: bool = False,
) -> Dict[str, Any]:
    """Collect active revenue pipelines, job timelines, HTTP deployments, and self-evolution telemetry."""
    prev_file = previous_path or (DATA_DIR / "fleet_telemetry.json")
    out_file = output_path or (DATA_DIR / "fleet_telemetry.json")
    prev_data = _read_json_safe(prev_file) or {}
    prev_by_name: Dict[str, Dict[str, Any]] = {
        r["name"]: r for r in prev_data.get("repos", []) if isinstance(r, dict) and "name" in r
    }

    artifacts = _collect_local_learning_artifacts()
    token = os.getenv("GH_TOKEN") or os.getenv("GITHUB_TOKEN")
    now_utc = datetime.now(timezone.utc)
    now_kst = now_utc.astimezone(KST)

    raw_repos: List[Dict[str, Any]] = []
    api_ok = False
    if not offline:
        try:
            raw_repos = _fetch_repos_list(owner, token)
            api_ok = len(raw_repos) > 0
        except Exception:
            api_ok = False

    repos_out: List[Dict[str, Any]] = []
    seen_names = set()
    filtered_out_static_count = 0

    if api_ok:
        for r in raw_repos:
            name = r["name"]
            if name not in ACTIVE_REVENUE_REPOS:
                filtered_out_static_count += 1
                continue
            full_name = r["full_name"]
            seen_names.add(name)
            meta = ACTIVE_REVENUE_REPOS[name]
            runs = _fetch_workflow_runs(full_name, token)
            diag_text = artifacts["shopping_diagnose_text"] if name == "shopping_shorts_automation" else ""
            pub_res = artifacts["shortform_publish_result"] if name == "dream8837z.github.io" else None
            health = classify_repo_status(runs, name, diagnose_text=diag_text, publish_result=pub_res)

            success_count = sum(1 for x in runs if x.get("conclusion") == "success")
            pass_rate = round((success_count / len(runs)) * 100.0, 1) if runs else None

            repos_out.append(
                {
                    "name": name,
                    "display_name": meta["display_name"],
                    "role": meta["role"],
                    "revenue_tags": meta["revenue_tags"],
                    "deploy_url": meta["deploy_url"],
                    "full_name": full_name,
                    "private": bool(r.get("private")),
                    "default_branch": r.get("default_branch") or "main",
                    "pushed_at": r.get("pushed_at") or "",
                    "html_url": r.get("html_url") or f"https://github.com/{full_name}",
                    "description": r.get("description") or meta["role"],
                    "health": health,
                    "pass_rate_recent_pct": pass_rate,
                    "latest_run": runs[0] if runs else None,
                    "recent_runs": runs,
                    "telemetry_source": "live_api",
                }
            )

        for prev_name, prev_repo in prev_by_name.items():
            if prev_name in ACTIVE_REVENUE_REPOS and prev_name not in seen_names and prev_repo.get("private"):
                preserved = dict(prev_repo)
                meta = ACTIVE_REVENUE_REPOS[prev_name]
                preserved.setdefault("display_name", meta["display_name"])
                preserved.setdefault("role", meta["role"])
                preserved.setdefault("revenue_tags", meta["revenue_tags"])
                preserved.setdefault("deploy_url", meta["deploy_url"])
                preserved["telemetry_source"] = "cached_private_snapshot"
                repos_out.append(preserved)
    else:
        repos_out = [r for r in prev_by_name.values() if r.get("name") in ACTIVE_REVENUE_REPOS]

    repos_out.sort(key=lambda x: x.get("pushed_at") or "", reverse=True)

    remediations: List[Dict[str, Any]] = []
    for repo in repos_out:
        if repo.get("health") in ("DEGRADED_AUTH", "DEGRADED_NETWORK", "FAILING"):
            info = KNOWN_REMEDIATIONS.get(repo["name"])
            if info:
                remediations.append({"repo": repo["name"], **info})
            else:
                remediations.append(
                    {
                        "repo": repo["name"],
                        "secret_name": "Workflow Check",
                        "severity": "danger",
                        "category": repo.get("health"),
                        "summary": f"최근 워크플로우({(repo.get('latest_run') or {}).get('name', 'CI')})가 실패 상태로 종료됨.",
                        "action": "GitHub Actions 로그 확인 및 재실행",
                        "secrets_url": f"https://github.com/{repo['full_name']}/actions",
                    }
                )

    deployments = check_deployments(offline=offline, previous_deployments=prev_data.get("deployments"))
    diagnostics = _build_diagnostics(repos_out)
    kakao_reports = _extract_kakao_reports(repos_out)

    yt_variants = artifacts.get("youtube_shorts_variant_stats") or {}
    yt_total_views = sum(int(v.get("live_views", 0)) for v in yt_variants.values() if isinstance(v, dict))

    telemetry = {
        "owner": owner,
        "collected_at_utc": now_utc.isoformat(timespec="seconds"),
        "collected_at_kst": now_kst.isoformat(timespec="seconds"),
        "api_mode": "live" if api_ok else "cached_offline",
        "total_repos": len(repos_out),
        "filtered_out_static_count": filtered_out_static_count,
        "repos": repos_out,
        "deployments": deployments,
        "diagnostics": diagnostics,
        "kakao_reports": kakao_reports,
        "remediations": remediations,
        "revenue_summary": {
            "total_pseo_pages": 713,
            "adsense_pub_id": "ca-pub-9014872001634608",
            "ga4_id": "G-J0Z7NXJMWJ",
            "coupang_id": "AF9272027",
            "youtube_live_views": yt_total_views,
        },
        "learning_artifacts": {
            "shortform_policy": artifacts["shortform_policy"],
            "shortform_history_count": artifacts["shortform_history_count"],
            "youtube_shorts_generation": artifacts["youtube_shorts_generation"],
            "youtube_shorts_variant_stats": yt_variants,
            "youtube_shorts_topic_stats": artifacts["youtube_shorts_topic_stats"],
            "vembit_btc": artifacts["vembit_btc"],
        },
    }

    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(json.dumps(telemetry, ensure_ascii=False, indent=2), encoding="utf-8")
    return telemetry

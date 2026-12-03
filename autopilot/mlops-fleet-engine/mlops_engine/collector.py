"""Live GitHub fleet telemetry & local self-evolution artifact collector."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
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

KNOWN_REMEDIATIONS: Dict[str, Dict[str, Any]] = {
    "dream8837z.github.io": {
        "secret_name": "YOUTUBE_REFRESH_TOKEN",
        "severity": "warn",
        "category": "DEGRADED_AUTH",
        "summary": "유튜브 OAuth2 Refresh Token 만료(HTTP 400). 블로그·SEO 배포는 정상 동작하도록 격리됨.",
        "action": "Google OAuth Playground 또는 로컬 oauth_setup으로 새 YOUTUBE_REFRESH_TOKEN 발급 후 Secret 갱신",
        "secrets_url": "https://github.com/dream8837z/dream8837z.github.io/settings/secrets/actions",
    },
    "youtube-shorts-autopilot": {
        "secret_name": "YOUTUBE_REFRESH_TOKEN / LLM_API",
        "severity": "warn",
        "category": "DEGRADED_AUTH",
        "summary": "클라우드 쇼츠 업로드 단계에서 OAuth 또는 외부 API 오류가 간헐적으로 발생함.",
        "action": "YOUTUBE_REFRESH_TOKEN 및 API 키 유효성 점검 후 GitHub Secrets 업데이트",
        "secrets_url": "https://github.com/dream8837z/youtube-shorts-autopilot/settings/secrets/actions",
    },
    "shopping_shorts_automation": {
        "secret_name": "AUTOPILOT_ENV",
        "severity": "danger",
        "category": "DEGRADED_NETWORK",
        "summary": "GitHub Actions 러너 IP가 프록시 LLM 엔드포인트(Cloudflare 403)에서 차단되고 YT_REFRESH_TOKEN이 만료됨.",
        "action": "공식 Anthropic/OpenAI 엔드포인트 또는 허용된 API 키와 새 YT_REFRESH_TOKEN으로 AUTOPILOT_ENV 갱신",
        "secrets_url": "https://github.com/dream8837z/shopping_shorts_automation/settings/secrets/actions",
    },
}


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
        "User-Agent": "mlops-fleet-engine/1.0",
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
        "vembit_btc": vembit_state if isinstance(vembit_state, dict) else None,
        "youtube_shorts_generation": yt_state.get("generation") if isinstance(yt_state, dict) else None,
        "youtube_shorts_variant_stats": yt_state.get("variant_stats") if isinstance(yt_state, dict) else {},
        "shopping_diagnose_text": shop_diag,
    }


def _fetch_repos_list(owner: str, token: Optional[str]) -> List[Dict[str, Any]]:
    # In local `gh` or full-PAT mode `/user/repos` returns private + public repos.
    try:
        user_repos = _gh_api_json("/user/repos?per_page=100&affiliation=owner", token=token)
        if isinstance(user_repos, list) and user_repos:
            return user_repos
    except Exception:
        pass

    pub_repos = _gh_api_json(f"/users/{owner}/repos?per_page=100", token=token)
    return pub_repos if isinstance(pub_repos, list) else []


def _fetch_workflow_runs(full_name: str, token: Optional[str]) -> List[Dict[str, Any]]:
    try:
        data = _gh_api_json(f"/repos/{full_name}/actions/runs?per_page=5", token=token)
        runs = data.get("workflow_runs") or []
        simplified = []
        for r in runs[:5]:
            simplified.append(
                {
                    "id": r.get("id"),
                    "name": r.get("name") or "workflow",
                    "status": r.get("status") or "",
                    "conclusion": r.get("conclusion") or "",
                    "event": r.get("event") or "",
                    "created_at": r.get("created_at") or "",
                    "html_url": r.get("html_url") or "",
                }
            )
        return simplified
    except Exception:
        return []


def collect_fleet_telemetry(
    owner: str = DEFAULT_OWNER,
    previous_path: Optional[Path] = None,
    output_path: Optional[Path] = None,
    offline: bool = False,
) -> Dict[str, Any]:
    """Collect GitHub Actions + local MLOps telemetry across the entire repository fleet."""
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

    if api_ok:
        for r in raw_repos:
            name = r["name"]
            full_name = r["full_name"]
            seen_names.add(name)
            runs = _fetch_workflow_runs(full_name, token)
            diag_text = artifacts["shopping_diagnose_text"] if name == "shopping_shorts_automation" else ""
            pub_res = artifacts["shortform_publish_result"] if name == "dream8837z.github.io" else None
            health = classify_repo_status(runs, name, diagnose_text=diag_text, publish_result=pub_res)

            success_count = sum(1 for x in runs if x.get("conclusion") == "success")
            pass_rate = round((success_count / len(runs)) * 100.0, 1) if runs else None

            repos_out.append(
                {
                    "name": name,
                    "full_name": full_name,
                    "private": bool(r.get("private")),
                    "fork": bool(r.get("fork")),
                    "default_branch": r.get("default_branch") or "main",
                    "pushed_at": r.get("pushed_at") or "",
                    "html_url": r.get("html_url") or f"https://github.com/{full_name}",
                    "description": r.get("description") or "",
                    "health": health,
                    "pass_rate_recent_pct": pass_rate,
                    "latest_run": runs[0] if runs else None,
                    "recent_runs": runs,
                    "telemetry_source": "live_api",
                }
            )

        # Preserve private repos from previous snapshot when running in public-only GITHUB_TOKEN mode
        for prev_name, prev_repo in prev_by_name.items():
            if prev_name not in seen_names and prev_repo.get("private"):
                preserved = dict(prev_repo)
                preserved["telemetry_source"] = "cached_private_snapshot"
                repos_out.append(preserved)
    else:
        repos_out = list(prev_by_name.values())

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

    telemetry = {
        "owner": owner,
        "collected_at_utc": now_utc.isoformat(timespec="seconds"),
        "collected_at_kst": now_kst.isoformat(timespec="seconds"),
        "api_mode": "live" if api_ok else "cached_offline",
        "total_repos": len(repos_out),
        "repos": repos_out,
        "remediations": remediations,
        "learning_artifacts": {
            "shortform_policy": artifacts["shortform_policy"],
            "shortform_history_count": artifacts["shortform_history_count"],
            "youtube_shorts_generation": artifacts["youtube_shorts_generation"],
            "youtube_shorts_variant_stats": artifacts["youtube_shorts_variant_stats"],
            "vembit_btc": artifacts["vembit_btc"],
        },
    }

    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(json.dumps(telemetry, ensure_ascii=False, indent=2), encoding="utf-8")
    return telemetry

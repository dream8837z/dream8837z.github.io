#!/usr/bin/env python3
"""Hub ops report (H-16a): step summary + one `autopilot-alert` issue. No Kakao here (owner: WS-4 M-01).

Reads, per workflow, the last *completed* run (current run excluded), its jobs/steps (promo outcome),
check-run annotations (needs_reauth, safe_push_dropped) and the `token_health` artifact of the daily
workflow. Missing, expired or cancelled data -> status "unknown" (never "ok").
When anything needs attention it opens the fixed-title issue labelled `autopilot-alert`, or comments on it
when it is already open. Env: GITHUB_TOKEN, GITHUB_REPOSITORY, GITHUB_RUN_ID, GITHUB_STEP_SUMMARY, DRY_RUN.
"""
from __future__ import annotations

import io
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from typing import Any, Dict, List, Optional

API = "https://api.github.com"
ISSUE_TITLE = "autopilot-alert: dream8837z.github.io"
LABEL = "autopilot-alert"
WORKFLOWS = [
    "daily_autopilot_cloud.yml",
    "weekly_expert_evolution.yml",
    "mlops_fleet_evolution.yml",
    "vembit_btc_autopilot.yml",
]
TOKEN_WORKFLOW = "daily_autopilot_cloud.yml"


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req: Any, fp: Any, code: int, msg: str, headers: Any, newurl: str) -> None:
        return None


class GitHub:
    def __init__(self, token: str, repo: str) -> None:
        self.token, self.repo = token, repo

    def _req(self, method: str, url: str, body: Optional[dict] = None, raw: bool = False) -> Any:
        if not url.startswith("http"):
            url = f"{API}/repos/{self.repo}{url}"
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(url, data=data, method=method, headers={
            "Authorization": f"Bearer {self.token}", "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "ygg-ops-report"})
        with urllib.request.urlopen(req, timeout=20) as r:
            payload = r.read()
        return payload if raw else json.loads(payload.decode() or "null")

    def get(self, path: str) -> Any:
        return self._req("GET", path)

    def post(self, path: str, body: dict) -> Any:
        return self._req("POST", path, body)

    def patch(self, path: str, body: dict) -> Any:
        return self._req("PATCH", path, body)

    def download(self, url: str) -> bytes:
        opener = urllib.request.build_opener(_NoRedirect())
        cur = url
        for _ in range(4):
            req = urllib.request.Request(cur, method="GET", headers={
                "Authorization": f"Bearer {self.token}", "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "ygg-ops-report"})
            try:
                with opener.open(req, timeout=20) as r:
                    return r.read()
            except urllib.error.HTTPError as exc:
                if exc.code in (301, 302, 303, 307, 308):
                    loc = exc.headers.get("Location") if exc.headers else None
                    if not loc:
                        raise
                    target = urllib.parse.urljoin(cur, loc)
                    if urllib.parse.urlsplit(target).netloc == urllib.parse.urlsplit(cur).netloc:
                        cur = target
                        continue
                    blob_req = urllib.request.Request(target, method="GET", headers={"User-Agent": "ygg-ops-report"})
                    with urllib.request.urlopen(blob_req, timeout=20) as br:
                        return br.read()
                raise
        raise RuntimeError("too_many_redirects")


def last_completed_run(gh: Any, wf: str, current_run_id: str) -> Optional[Dict[str, Any]]:
    try:
        runs = gh.get(f"/actions/workflows/{wf}/runs?status=completed&per_page=5").get("workflow_runs", [])
    except Exception:
        return None
    for run in runs:
        if str(run.get("id")) != str(current_run_id):
            return run
    return None


def annotations(gh: Any, run: Dict[str, Any]) -> Optional[List[Dict[str, Any]]]:
    out: List[Dict[str, Any]] = []
    try:
        jobs = gh.get(f"/actions/runs/{run['id']}/jobs").get("jobs", [])
        for job in jobs:
            out += gh.get(f"/check-runs/{job['id']}/annotations") or []
    except Exception:
        return None
    return out


def token_health(gh: Any, run: Optional[Dict[str, Any]]) -> Dict[str, str]:
    if not run:
        return {"status": "unknown", "reason": "no_completed_run"}
    if run.get("conclusion") == "cancelled":
        return {"status": "unknown", "reason": "run_cancelled"}
    try:
        arts = gh.get(f"/actions/runs/{run['id']}/artifacts").get("artifacts", [])
        art = next((a for a in arts if a.get("name") == "token_health"), None)
        if art is None:
            return {"status": "unknown", "reason": "artifact_missing"}
        if art.get("expired"):
            return {"status": "unknown", "reason": "artifact_expired"}
        blob = gh.download(art["archive_download_url"])
        with zipfile.ZipFile(io.BytesIO(blob)) as z:
            data = json.loads(z.read("token_health.json").decode())
        status = str(data.get("status") or "unknown")
        return {"status": status, "reason": str(data.get("reason") or "")}
    except urllib.error.HTTPError as exc:
        return {"status": "unknown", "reason": f"artifact_unreadable:http_{exc.code}"}
    except Exception:
        return {"status": "unknown", "reason": "artifact_unreadable"}


def promo_outcome(gh: Any, run: Optional[Dict[str, Any]]) -> str:
    if not run:
        return "unknown"
    try:
        for job in gh.get(f"/actions/runs/{run['id']}/jobs").get("jobs", []):
            for step in job.get("steps") or []:
                if str(step.get("name", "")).lower().startswith("promo"):
                    return str(step.get("conclusion") or "unknown")
    except Exception:
        return "unknown"
    return "unknown"


def collect(gh: Any, current_run_id: str) -> Dict[str, Any]:
    report: Dict[str, Any] = {"workflows": {}, "safe_push_dropped": 0, "needs_reauth_annotations": 0}
    for wf in WORKFLOWS:
        run = last_completed_run(gh, wf, current_run_id)
        if run is None:
            report["workflows"][wf] = {"status": "unknown"}
            continue
        concl = run.get("conclusion") or "unknown"
        entry = {"status": "unknown" if concl == "cancelled" else concl, "run_id": run.get("id"),
                 "updated_at": run.get("updated_at"), "url": run.get("html_url")}
        anns = annotations(gh, run)
        if anns is None:
            entry["annotations"] = "unknown"
        else:
            titles = [str(a.get("title") or "") for a in anns]
            report["safe_push_dropped"] += sum(t == "safe_push_dropped" for t in titles)
            report["needs_reauth_annotations"] += sum(t == "needs_reauth" for t in titles)
        report["workflows"][wf] = entry
        if wf == TOKEN_WORKFLOW:
            report["token_health"] = token_health(gh, run)
            report["promo"] = promo_outcome(gh, run)
    report.setdefault("token_health", {"status": "unknown", "reason": "no_completed_run"})
    report.setdefault("promo", "unknown")
    return report


def problems(report: Dict[str, Any]) -> List[str]:
    out = []
    th = report["token_health"]
    if th["status"] == "needs_reauth":
        out.append(f"YouTube 토큰 재인증 필요 ({th['reason']})")
    elif th["status"] != "ok":
        out.append(f"토큰 상태 확인 불가 ({th['reason'] or th['status']})")
    for wf, e in report["workflows"].items():
        if e["status"] not in ("success", "skipped"):
            out.append(f"{wf}: {e['status']}")
    if report["safe_push_dropped"]:
        out.append(f"safe_push_dropped {report['safe_push_dropped']}건")
    if report["promo"] not in ("success", "skipped"):
        out.append(f"promo: {report['promo']}")
    return out


def render(report: Dict[str, Any]) -> str:
    lines = ["### 허브 운영 현황", "", "| 워크플로 | 마지막 완료 실행 | 시각(UTC) |", "|---|---|---|"]
    for wf, e in report["workflows"].items():
        lines.append(f"| {wf} | {e['status']} | {e.get('updated_at') or '-'} |")
    th = report["token_health"]
    lines += ["", f"- token_health: {th['status']} {th['reason']}".rstrip(), f"- promo: {report['promo']}",
              f"- safe_push_dropped: {report['safe_push_dropped']}"]
    return "\n".join(lines) + "\n"


def upsert_issue(gh: Any, body: str) -> str:
    issues = gh.get(f"/issues?state=open&labels={LABEL}&per_page=50") or []
    for it in issues:
        if it.get("title") == ISSUE_TITLE and "pull_request" not in it:
            gh.post(f"/issues/{it['number']}/comments", {"body": body})
            return "commented"
    gh.post("/issues", {"title": ISSUE_TITLE, "body": body, "labels": [LABEL]})
    return "created"


def close_resolved_issue(gh: Any, body: str) -> str:
    if not hasattr(gh, "patch"):
        return "none"
    issues = gh.get(f"/issues?state=open&labels={LABEL}&per_page=50") or []
    for it in issues:
        if it.get("title") == ISSUE_TITLE and "pull_request" not in it:
            gh.post(f"/issues/{it['number']}/comments", {"body": "### 회복 확인 완료\n\n" + body})
            gh.patch(f"/issues/{it['number']}", {"state": "closed"})
            return "closed"
    return "none"


def run(gh: Any, current_run_id: str, dry_run: bool = False, summary_path: Optional[str] = None) -> Dict[str, Any]:
    report = collect(gh, current_run_id)
    text = render(report)
    probs = problems(report)
    if summary_path:
        with open(summary_path, "a", encoding="utf-8") as fh:
            fh.write(text)
    report["problems"] = probs
    report["issue"] = "none"
    if probs:
        for p in probs:
            print(f"::warning title=autopilot-alert::{p}")
        if not dry_run:
            report["issue"] = upsert_issue(gh, text + "\n확인 필요:\n" + "\n".join(f"- {p}" for p in probs))
        else:
            report["issue"] = "dry_run"
    elif not dry_run and hasattr(gh, "patch"):
        report["issue"] = close_resolved_issue(gh, text)
    return report


def main() -> int:
    token, repo = os.getenv("GITHUB_TOKEN", ""), os.getenv("GITHUB_REPOSITORY", "")
    if not token or not repo:
        print("::warning title=ops_report::GITHUB_TOKEN/GITHUB_REPOSITORY missing; status unknown")
        return 0
    rep = run(GitHub(token, repo), os.getenv("GITHUB_RUN_ID", ""), os.getenv("DRY_RUN", "false") == "true",
              os.getenv("GITHUB_STEP_SUMMARY"))
    print(json.dumps({"problems": rep["problems"], "issue": rep["issue"]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())

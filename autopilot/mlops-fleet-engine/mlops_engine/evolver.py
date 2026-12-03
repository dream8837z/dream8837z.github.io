"""Bounded MLOps self-evolution policy updater and verification gate."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

KST = timezone(timedelta(hours=9))
ENGINE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ENGINE_DIR / "data"

POLICY_BOUNDS = {
    "retry_backoff_sec": (30, 300),
    "stale_threshold_hours": (6, 24),
    "health_target_pct": (75.0, 99.0),
    "evolution_cadence_hours": (4, 12),
}


def compute_fleet_metrics(telemetry: Dict[str, Any]) -> Dict[str, Any]:
    """Compute fleet-wide health score, pass rate, and status breakdown."""
    repos = telemetry.get("repos") or []
    cloud_repos = [r for r in repos if r.get("health") != "STATIC_OR_LOCAL"]
    healthy_repos = [r for r in cloud_repos if r.get("health") == "HEALTHY"]
    attention_repos = [
        r for r in repos if r.get("health") in ("DEGRADED_AUTH", "DEGRADED_NETWORK", "FAILING")
    ]

    run_total = 0
    run_success = 0
    for r in cloud_repos:
        for run in r.get("recent_runs") or []:
            run_total += 1
            if (run.get("conclusion") or "").lower() == "success":
                run_success += 1

    pass_rate = round((run_success / run_total) * 100.0, 1) if run_total else 100.0
    repo_ratio = (len(healthy_repos) / len(cloud_repos)) * 100.0 if cloud_repos else 100.0
    health_score = round((0.6 * pass_rate) + (0.4 * repo_ratio), 1)

    return {
        "total_repos": len(repos),
        "active_cloud_pipelines": len(cloud_repos),
        "healthy_pipelines": len(healthy_repos),
        "attention_count": len(attention_repos),
        "static_or_local_count": len(repos) - len(cloud_repos),
        "pass_rate_recent_pct": pass_rate,
        "fleet_health_score": health_score,
        "total_recent_runs_sampled": run_total,
    }


def verify_evolution_bounds(policy: Dict[str, Any], telemetry: Dict[str, Any]) -> None:
    """Verification Gate: reject any evolved policy violating hard safety bounds."""
    for key, (lo, hi) in POLICY_BOUNDS.items():
        val = policy.get(key)
        if val is None or not (lo <= val <= hi):
            raise ValueError(f"Policy parameter {key}={val} out of bounds [{lo}, {hi}]")

    if not policy.get("auto_degrade_on_oauth_error", False):
        raise ValueError("auto_degrade_on_oauth_error must remain enabled")

    if telemetry.get("total_repos", 0) < 0:
        raise ValueError("Invalid negative total_repos in telemetry")


def evolve_mlops_policy(
    telemetry: Dict[str, Any],
    policy_path: Optional[Path] = None,
    ledger_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Run one bounded MLOps self-evolution cycle and append to the evolution ledger."""
    p_file = policy_path or (DATA_DIR / "mlops_policy.json")
    l_file = ledger_path or (DATA_DIR / "mlops_evolution_ledger.json")

    current: Dict[str, Any] = {}
    if p_file.exists():
        try:
            current = json.loads(p_file.read_text(encoding="utf-8"))
        except Exception:
            current = {}

    ledger: List[Dict[str, Any]] = []
    if l_file.exists():
        try:
            loaded = json.loads(l_file.read_text(encoding="utf-8"))
            if isinstance(loaded, list):
                ledger = loaded
        except Exception:
            ledger = []

    metrics = compute_fleet_metrics(telemetry)
    prev_gen = int(current.get("generation", 0))
    prev_ver = int(current.get("policy_version", 0))
    backoff = int(current.get("retry_backoff_sec", 60))
    stale_hrs = int(current.get("stale_threshold_hours", 12))
    cadence_hrs = int(current.get("evolution_cadence_hours", 6))
    health_target = float(current.get("health_target_pct", 85.0))

    # Bounded self-tuning rules
    rationale: List[str] = []
    if metrics["attention_count"] > 0:
        backoff = min(300, backoff + 15)
        cadence_hrs = max(4, cadence_hrs)
        rationale.append(
            f"{metrics['attention_count']}개 파이프라인 경고 감지 → 재시도 백오프 {backoff}s로 상향, 감시 주기 {cadence_hrs}h 유지"
        )
    else:
        backoff = max(30, backoff - 10)
        health_target = min(99.0, round(health_target + 0.5, 1))
        rationale.append(
            f"전체 클라우드 파이프라인 정상 → 백오프 {backoff}s 최적화 및 목표 건강도 {health_target}% 상향"
        )

    priority_order = sorted(
        [r["repo"] for r in telemetry.get("remediations") or []],
        key=lambda name: 0 if "shopping" in name or "github.io" in name else 1,
    )

    now_kst = datetime.now(KST).isoformat(timespec="seconds")
    new_policy = {
        "policy_version": prev_ver + 1,
        "generation": prev_gen + 1,
        "updated_at_kst": now_kst,
        "retry_backoff_sec": backoff,
        "stale_threshold_hours": stale_hrs,
        "health_target_pct": health_target,
        "evolution_cadence_hours": cadence_hrs,
        "auto_degrade_on_oauth_error": True,
        "priority_remediation_order": priority_order,
        "last_metrics": metrics,
        "last_rationale": " ".join(rationale),
    }

    verify_evolution_bounds(new_policy, telemetry)

    entry = {
        "generation": new_policy["generation"],
        "policy_version": new_policy["policy_version"],
        "evolved_at_kst": now_kst,
        "fleet_health_score": metrics["fleet_health_score"],
        "pass_rate_recent_pct": metrics["pass_rate_recent_pct"],
        "attention_count": metrics["attention_count"],
        "rationale": new_policy["last_rationale"],
    }
    ledger.insert(0, entry)
    ledger = ledger[:30]

    p_file.parent.mkdir(parents=True, exist_ok=True)
    p_file.write_text(json.dumps(new_policy, ensure_ascii=False, indent=2), encoding="utf-8")
    l_file.write_text(json.dumps(ledger, ensure_ascii=False, indent=2), encoding="utf-8")
    return new_policy

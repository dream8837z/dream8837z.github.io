"""CLI entrypoint for the Unified MLOps Fleet Engine."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict

from mlops_engine.collector import DATA_DIR, collect_fleet_telemetry
from mlops_engine.dashboard_builder import DEFAULT_OUTPUT_HTML, build_dashboard
from mlops_engine.evolver import evolve_mlops_policy


def _load_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def run_all(offline: bool = False) -> Dict[str, Any]:
    telemetry = collect_fleet_telemetry(offline=offline)
    policy = evolve_mlops_policy(telemetry)
    ledger = _load_json(DATA_DIR / "mlops_evolution_ledger.json", [])
    html_path = build_dashboard(telemetry, policy, ledger, output_html=DEFAULT_OUTPUT_HTML)
    return {
        "ok": True,
        "total_repos": telemetry["total_repos"],
        "fleet_health_score": policy["last_metrics"]["fleet_health_score"],
        "generation": policy["generation"],
        "dashboard_html": str(html_path),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Unified MLOps Fleet Engine")
    parser.add_argument("cmd", choices=["collect", "evolve", "build-ui", "run"], default="run", nargs="?")
    parser.add_argument("--offline", action="store_true", help="Use cached telemetry instead of live GitHub API")
    args = parser.parse_args()

    if args.cmd == "collect":
        out = collect_fleet_telemetry(offline=args.offline)
        print(json.dumps({"ok": True, "total_repos": out["total_repos"], "api_mode": out["api_mode"]}, ensure_ascii=False))
    elif args.cmd == "evolve":
        telemetry = _load_json(DATA_DIR / "fleet_telemetry.json", {"repos": [], "remediations": [], "total_repos": 0})
        pol = evolve_mlops_policy(telemetry)
        print(json.dumps(pol, ensure_ascii=False, indent=2))
    elif args.cmd == "build-ui":
        telemetry = _load_json(DATA_DIR / "fleet_telemetry.json", {"repos": [], "remediations": [], "total_repos": 0})
        policy = _load_json(DATA_DIR / "mlops_policy.json", {"generation": 0, "last_metrics": {}})
        ledger = _load_json(DATA_DIR / "mlops_evolution_ledger.json", [])
        path = build_dashboard(telemetry, policy, ledger)
        print(json.dumps({"ok": True, "dashboard_html": str(path)}, ensure_ascii=False))
    else:
        res = run_all(offline=args.offline)
        print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

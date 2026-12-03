"""Unit tests for MLOps Fleet Engine collector, bounded evolver, and Operations HUD."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ENGINE_ROOT = Path(__file__).resolve().parent.parent
if str(ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(ENGINE_ROOT))

from mlops_engine import collector, dashboard_builder, evolver  # noqa: E402


class TestMLOpsFleetEngine(unittest.TestCase):
    def test_classify_repo_status_variants(self) -> None:
        self.assertEqual(collector.classify_repo_status([], "Claude-Main-Skill"), "STATIC_OR_LOCAL")
        self.assertEqual(
            collector.classify_repo_status([{"conclusion": "success"}], "pseo-revenue-autopilot"),
            "HEALTHY",
        )
        self.assertEqual(
            collector.classify_repo_status(
                [{"conclusion": "success"}],
                "dream8837z.github.io",
                publish_result={"mode": "OAUTH_REFRESH_FAILED"},
            ),
            "DEGRADED_AUTH",
        )
        self.assertEqual(
            collector.classify_repo_status(
                [{"conclusion": "failure"}],
                "shopping_shorts_automation",
                diagnose_text="PermissionDeniedError: Cloudflare 403 Just a moment",
            ),
            "DEGRADED_NETWORK",
        )
        self.assertEqual(
            collector.classify_repo_status([{"conclusion": "failure"}], "unknown-repo"),
            "FAILING",
        )
        self.assertEqual(
            collector.classify_repo_status(
                [
                    {"name": "Daily Kakao Report", "conclusion": "success"},
                    {"name": "Daily Shorts Autopilot", "conclusion": "failure"},
                ],
                "youtube-shorts-autopilot",
            ),
            "DEGRADED_AUTH",
        )

    def test_bounded_evolution_and_verification_gate(self) -> None:
        telemetry = {
            "total_repos": 3,
            "repos": [
                {"name": "a", "health": "HEALTHY", "recent_runs": [{"conclusion": "success"}]},
                {"name": "b", "health": "DEGRADED_AUTH", "recent_runs": [{"conclusion": "failure"}]},
                {"name": "c", "health": "STATIC_OR_LOCAL", "recent_runs": []},
            ],
            "remediations": [{"repo": "b"}],
        }
        with tempfile.TemporaryDirectory() as tmp:
            p_path = Path(tmp) / "policy.json"
            l_path = Path(tmp) / "ledger.json"
            pol = evolver.evolve_mlops_policy(telemetry, policy_path=p_path, ledger_path=l_path)
            self.assertEqual(pol["generation"], 1)
            self.assertTrue(30 <= pol["retry_backoff_sec"] <= 300)
            self.assertTrue(6 <= pol["stale_threshold_hours"] <= 24)
            self.assertTrue(pol["auto_degrade_on_oauth_error"])

            bad_pol = dict(pol)
            bad_pol["retry_backoff_sec"] = 9999
            with self.assertRaises(ValueError):
                evolver.verify_evolution_bounds(bad_pol, telemetry)

    def test_preserves_private_repos_in_public_token_mode(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            prev_file = tmp_dir / "prev.json"
            out_file = tmp_dir / "out.json"
            prev_file.write_text(
                json.dumps(
                    {
                        "repos": [
                            {
                                "name": "secret-private-repo",
                                "full_name": "dream8837z/secret-private-repo",
                                "private": True,
                                "health": "HEALTHY",
                                "pushed_at": "2026-12-03T10:00:00Z",
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )
            public_only = [
                {
                    "name": "public-repo",
                    "full_name": "dream8837z/public-repo",
                    "private": False,
                    "fork": False,
                    "default_branch": "main",
                    "pushed_at": "2026-12-03T12:00:00Z",
                    "html_url": "https://github.com/dream8837z/public-repo",
                    "description": "Public automation",
                }
            ]
            with patch.object(collector, "_fetch_repos_list", return_value=public_only):
                with patch.object(collector, "_fetch_workflow_runs", return_value=[{"conclusion": "success", "name": "CI"}]):
                    tel = collector.collect_fleet_telemetry(previous_path=prev_file, output_path=out_file)

            names = {r["name"]: r for r in tel["repos"]}
            self.assertIn("public-repo", names)
            self.assertIn("secret-private-repo", names)
            self.assertEqual(names["secret-private-repo"]["telemetry_source"], "cached_private_snapshot")

    def test_dashboard_html_craft_and_accessibility(self) -> None:
        telemetry = {
            "collected_at_utc": "2026-12-03T15:00:00+00:00",
            "collected_at_kst": "2026-12-04T00:00:00+09:00",
            "repos": [
                {
                    "name": "pseo-revenue-autopilot",
                    "full_name": "dream8837z/pseo-revenue-autopilot",
                    "private": False,
                    "default_branch": "main",
                    "pushed_at": "2026-12-03T10:00:00Z",
                    "html_url": "https://github.com/dream8837z/pseo-revenue-autopilot",
                    "description": "pSEO hub",
                    "health": "HEALTHY",
                    "pass_rate_recent_pct": 100.0,
                    "latest_run": {"name": "Daily pSEO", "conclusion": "success", "created_at": "2026-12-03T08:38:00Z"},
                }
            ],
            "remediations": [],
            "learning_artifacts": {
                "shortform_policy": {
                    "policy_version": 14,
                    "hook_category_weights": {"comparison": 1.35, "loss_warning": 1.27},
                    "last_expert_summary": "Summary",
                }
            },
        }
        policy = {
            "generation": 1,
            "health_target_pct": 85.0,
            "evolution_cadence_hours": 6,
            "stale_threshold_hours": 12,
            "last_rationale": "All healthy",
            "last_metrics": {
                "fleet_health_score": 100.0,
                "active_cloud_pipelines": 1,
                "healthy_pipelines": 1,
                "static_or_local_count": 0,
                "pass_rate_recent_pct": 100.0,
                "total_recent_runs_sampled": 1,
                "attention_count": 0,
            },
        }
        with tempfile.TemporaryDirectory() as tmp:
            out_html = Path(tmp) / "index.html"
            dashboard_builder.build_dashboard(telemetry, policy, [], output_html=out_html)
            content = out_html.read_text(encoding="utf-8")
            self.assertIn("<svg", content)
            self.assertIn("prefers-reduced-motion", content)
            self.assertIn(":focus-visible", content)
            self.assertIn("2026-12-03T15:00:00+00:00", content)
            self.assertIn("pseo-revenue-autopilot", content)


if __name__ == "__main__":
    unittest.main()

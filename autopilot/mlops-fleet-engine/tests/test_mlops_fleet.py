"""Unit tests for Revenue & MLOps Fleet Engine collector, evolver, and Command Center UI."""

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
            "total_repos": 2,
            "repos": [
                {"name": "pseo-revenue-autopilot", "health": "HEALTHY", "recent_runs": [{"conclusion": "success"}]},
                {"name": "shopping_shorts_automation", "health": "DEGRADED_AUTH", "recent_runs": [{"conclusion": "failure"}]},
            ],
            "remediations": [{"repo": "shopping_shorts_automation"}],
        }
        with tempfile.TemporaryDirectory() as tmp:
            p_path = Path(tmp) / "policy.json"
            l_path = Path(tmp) / "ledger.json"
            pol = evolver.evolve_mlops_policy(telemetry, policy_path=p_path, ledger_path=l_path)
            self.assertEqual(pol["generation"], 1)
            self.assertTrue(30 <= pol["retry_backoff_sec"] <= 300)
            self.assertTrue(6 <= pol["stale_threshold_hours"] <= 24)
            self.assertTrue(pol["auto_degrade_on_oauth_error"])

            bad_pol = dict(pol, retry_backoff_sec=9999)
            with self.assertRaises(ValueError):
                evolver.verify_evolution_bounds(bad_pol, telemetry)

    def test_excludes_static_repos_and_preserves_private_active_repos(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            prev_file = tmp_dir / "prev.json"
            out_file = tmp_dir / "out.json"
            prev_file.write_text(
                json.dumps(
                    {
                        "repos": [
                            {
                                "name": "youtube-shorts-autopilot",
                                "full_name": "dream8837z/youtube-shorts-autopilot",
                                "private": True,
                                "health": "HEALTHY",
                                "pushed_at": "2026-12-03T10:00:00Z",
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )
            mock_api_repos = [
                {
                    "name": "pseo-revenue-autopilot",
                    "full_name": "dream8837z/pseo-revenue-autopilot",
                    "private": False,
                    "default_branch": "main",
                    "pushed_at": "2026-12-03T12:00:00Z",
                    "html_url": "https://github.com/dream8837z/pseo-revenue-autopilot",
                    "description": "pSEO hub",
                },
                {
                    "name": "Claude-Main-Skill",
                    "full_name": "dream8837z/Claude-Main-Skill",
                    "private": False,
                    "default_branch": "main",
                    "pushed_at": "2026-10-04T00:00:00Z",
                    "html_url": "https://github.com/dream8837z/Claude-Main-Skill",
                    "description": "Static skill repo",
                },
            ]
            with patch.object(collector, "_fetch_repos_list", return_value=mock_api_repos):
                with patch.object(collector, "_fetch_workflow_runs", return_value=[{"conclusion": "success", "name": "CI", "jobs": []}]):
                    with patch.object(collector, "check_deployments", return_value=collector.check_deployments(offline=True)):
                        tel = collector.collect_fleet_telemetry(previous_path=prev_file, output_path=out_file)

            names = {r["name"]: r for r in tel["repos"]}
            self.assertIn("pseo-revenue-autopilot", names)
            self.assertIn("youtube-shorts-autopilot", names)
            self.assertNotIn("Claude-Main-Skill", names)
            self.assertEqual(tel["filtered_out_static_count"], 1)
            self.assertEqual(names["youtube-shorts-autopilot"]["telemetry_source"], "cached_private_snapshot")

    def test_dashboard_html_command_center_craft(self) -> None:
        telemetry = {
            "collected_at_utc": "2026-12-03T15:00:00+00:00",
            "collected_at_kst": "2026-12-04T00:00:00+09:00",
            "repos": [
                {
                    "name": "pseo-revenue-autopilot",
                    "display_name": "핀툴랩 505종 pSEO",
                    "role": "금융·부동산·청약·세금 계산기",
                    "revenue_tags": ["AdSense", "Coupang"],
                    "deploy_url": "https://dream8837z.github.io/pseo-revenue-autopilot/",
                    "full_name": "dream8837z/pseo-revenue-autopilot",
                    "private": False,
                    "default_branch": "main",
                    "pushed_at": "2026-12-03T10:00:00Z",
                    "html_url": "https://github.com/dream8837z/pseo-revenue-autopilot",
                    "description": "pSEO hub",
                    "health": "HEALTHY",
                    "pass_rate_recent_pct": 100.0,
                    "recent_runs": [
                        {
                            "name": "Daily pSEO",
                            "conclusion": "success",
                            "created_at": "2026-12-03T08:38:00Z",
                            "jobs": [{"name": "build-and-audit", "conclusion": "success", "duration_sec": 18}],
                        }
                    ],
                }
            ],
            "deployments": collector.check_deployments(offline=True),
            "diagnostics": [{"repo": "pseo-revenue-autopilot", "status": "OK", "workflow": "Daily pSEO", "failed_step": "—", "root_cause": "정상", "remediation": "유지", "actions_url": "#"}],
            "kakao_reports": [],
            "remediations": [],
            "revenue_summary": {"total_pseo_pages": 713, "adsense_pub_id": "ca-pub-9014872001634608", "ga4_id": "G-J0Z7NXJMWJ", "coupang_id": "AF9272027", "youtube_live_views": 40},
            "learning_artifacts": {
                "shortform_policy": {"policy_version": 14, "hook_category_weights": {"comparison": 1.35}, "last_expert_summary": "Summary"},
                "youtube_shorts_generation": 19,
                "youtube_shorts_variant_stats": {"empathetic_chat": {"runs": 6, "avg_score": 93.4, "live_views": 40}},
            },
        }
        policy = {
            "generation": 1,
            "stale_threshold_hours": 12,
            "last_rationale": "All healthy",
            "last_metrics": {"fleet_health_score": 100.0, "active_cloud_pipelines": 1, "healthy_pipelines": 1, "pass_rate_recent_pct": 100.0, "attention_count": 0},
        }
        with tempfile.TemporaryDirectory() as tmp:
            out_html = Path(tmp) / "index.html"
            dashboard_builder.build_dashboard(telemetry, policy, [], output_html=out_html)
            content = out_html.read_text(encoding="utf-8")
            for marker in ("tab-revenue", "tab-deployments", "tab-workflows", "tab-bitcoin", "tab-evolution", "mlops_hq_theme", "sim-krw", "<svg", "prefers-reduced-motion", ":focus-visible"):
                self.assertIn(marker, content)
            self.assertNotIn("Claude-Main-Skill", content)


if __name__ == "__main__":
    unittest.main()

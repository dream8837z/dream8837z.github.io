import sys
import tempfile
import unittest
from pathlib import Path

AGENCY_ROOT = Path(__file__).resolve().parents[1] / "autopilot" / "shortform-agency-autopilot"
if str(AGENCY_ROOT) not in sys.path:
    sys.path.insert(0, str(AGENCY_ROOT))

from agency_engine.evolution_engine import AutonomousEvolutionEngine
from agency_engine.integrity_guard import IntegrityGuard
from agency_engine.trend_radar import TrendRadar, parse_google_trends_rss


class TestAgencyIntegrityAndEvolution(unittest.TestCase):
    def test_integrity_guard_auto_repairs_typos_dialect_missing_third_and_cta(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            guard = IntegrityGuard(audit_path=Path(td) / "integrity_audit.json")
            broken_plan = {
                "client_id": "agency_shortform",
                "topic": "숏폼 조회수 망치는 치명적 실수 3가지",
                "active_scenes": [
                    {"stage": "1", "subtitle": "잠깐만요! 끝까지 한번 들어 보이소.", "highlight_keyword": "AI 자동편집"},
                    {"stage": "2", "subtitle": "첫째, AI 자동편집와 수동 외주편집는 목적부터 다릅니다.", "highlight_keyword": "비교"},
                    {"stage": "3", "subtitle": "둘째, 데이터를 꼭 체크해 보이소.", "highlight_keyword": "데이터"},
                    {
                        "stage": "4",
                        "subtitle": "댓글에 '비교표' 남기시면 바로 보내드릴게요. 그래서 우리가 꼭 먼저 봐야 할 게,",
                        "highlight_keyword": "댓글 '비교표' → DM",
                    },
                ],
            }
            rep = guard.audit_and_repair_plan(broken_plan, dm_kw="가이드")
            self.assertTrue(rep["passed"])
            self.assertGreaterEqual(rep["repairs_count"], 5)
            joined = " ".join(s["subtitle"] for s in broken_plan["active_scenes"])
            self.assertNotIn("보이소", joined)
            self.assertNotIn("외주편집는", joined)
            self.assertIn("외주편집은", joined)
            self.assertIn("셋째", joined)
            self.assertNotIn("먼저 봐야 할 게", joined)
            self.assertIn("'가이드'", broken_plan["active_scenes"][-1]["subtitle"])
            self.assertEqual(broken_plan["active_scenes"][-1]["highlight_keyword"], "댓글 '가이드' → DM")

    def test_trend_radar_parses_rss_and_evolution_syncs_playbooks(self) -> None:
        sample_rss = """<?xml version="1.0" encoding="UTF-8"?>
        <rss version="2.0" xmlns:ht="https://trends.google.com/trending/rss">
          <channel>
            <item>
              <title>AI 숏폼 자동화</title>
              <ht:approx_traffic>50,000+</ht:approx_traffic>
              <pubDate>Sat, 05 Dec 2026 09:00:00 +0900</pubDate>
            </item>
          </channel>
        </rss>"""
        parsed = parse_google_trends_rss(sample_rss, max_items=5)
        self.assertEqual(len(parsed), 1)
        self.assertEqual(parsed[0]["keyword"], "AI 숏폼 자동화")

        with tempfile.TemporaryDirectory() as td:
            eng = AutonomousEvolutionEngine(
                policy_path=Path(td) / "policy.json",
                history_path=Path(td) / "history.json",
            )
            res = eng.sync_live_trends_into_policy(max_items=5)
            self.assertIn("손실회피 + 숫자 3가지 완결형", res["policy"]["active_trend_playbooks"])
            self.assertIn(res["trends"]["source"], ("GOOGLE_TRENDS_KR_RSS", "CURATED_FALLBACK"))


if __name__ == "__main__":
    unittest.main()

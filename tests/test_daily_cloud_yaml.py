"""H-01: daily cloud workflow structure."""
import re
import unittest

from tests._wf import WF_DIR, load


class TestDailyCloudYaml(unittest.TestCase):
    def setUp(self):
        self.text = (WF_DIR / "daily_autopilot_cloud.yml").read_text(encoding="utf-8")
        self.wf = load("daily_autopilot_cloud.yml")
        self.steps = self.wf["jobs"]["shortform-agency-and-promo"]["steps"]

    def _step(self, name_prefix):
        for i, s in enumerate(self.steps):
            if str(s.get("name", "")).startswith(name_prefix):
                return i, s
        self.fail(name_prefix)

    def test_no_or_true(self):
        self.assertNotRegex(self.text, r"\|\|\s*true")
        self.assertNotIn("git pull", self.text)

    def test_three_way_split(self):
        _, eng = self._step("Shortform engine")
        _, promo = self._step("Promo dispatch")
        _, yt = self._step("YouTube publish")
        self.assertNotIn("continue-on-error", eng)
        self.assertTrue(promo["continue-on-error"])
        self.assertTrue(yt["continue-on-error"])
        self.assertNotIn("YOUTUBE_REFRESH_TOKEN", str(promo.get("env")))

    def test_report_always_with_fallback(self):
        i, rep = self._step("Report")
        self.assertEqual(rep["if"], "always()")
        self.assertIn('"publisher_crashed"', rep["run"])
        self.assertIn("GITHUB_STEP_SUMMARY", rep["run"])
        self.assertIn("::warning", rep["run"])
        self.assertGreater(i, self._step("YouTube publish")[0])

    def test_token_health_artifact(self):
        arts = [s for s in self.steps if "upload-artifact" in str(s.get("uses"))]
        th = [a for a in arts if a["with"]["name"] == "token_health"]
        self.assertEqual(len(th), 1)
        self.assertEqual(th[0]["if"], "always()")

    def test_publish_uses_safe_push(self):
        _, pub = self._step("Publish blog")
        run = pub["run"]
        self.assertIn("발행 없음(정상)", run)
        self.assertLess(run.index("git add"), run.index("git commit"))
        self.assertLess(run.index("git commit"), run.index("scripts/safe_push.sh"))
        self.assertNotRegex(run, r"git push")
        co = self.steps[0]
        self.assertEqual(co["with"]["fetch-depth"], 0)


if __name__ == "__main__":
    unittest.main()

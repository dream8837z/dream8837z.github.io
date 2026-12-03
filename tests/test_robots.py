"""R-06 / H-07: root robots.txt judged with urllib.robotparser for GPTBot and Googlebot; .nojekyll present."""
import unittest
import urllib.robotparser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://dream8837z.github.io"
BLOCKED = ["/autopilot/vembit-btc-autopilot/data/x.json", "/design/2026-11-23_card_news/a.png", "/assets/ds/reference.html",
           "/pseo-revenue-autopilot/status.html", "/scripts/safe_push.sh"]
ALLOWED = ["/", "/shortform-agency/", "/pseo-revenue-autopilot/", "/devtool-ai-utility-autopilot/", "/assets/ds/tokens.css",
           "/mlops-hq/"]  # dashboards: noindex first, Disallow later


class TestRobots(unittest.TestCase):
    def setUp(self):
        self.text = (ROOT / "robots.txt").read_text(encoding="utf-8")
        self.rp = urllib.robotparser.RobotFileParser()
        self.rp.parse(self.text.splitlines())

    def test_blocked_and_allowed(self):
        for ua in ("GPTBot", "Googlebot", "Yeti", "ClaudeBot"):
            for p in BLOCKED:
                self.assertFalse(self.rp.can_fetch(ua, BASE + p), f"{ua} {p}")
            for p in ALLOWED:
                self.assertTrue(self.rp.can_fetch(ua, BASE + p), f"{ua} {p}")

    def test_every_group_has_same_disallow(self):
        groups = [g for g in self.text.split("\n\n") if "User-agent:" in g]
        blocks = {tuple(l for l in g.splitlines() if l.startswith("Disallow:")) for g in groups}
        self.assertEqual(len(blocks), 1)
        self.assertGreaterEqual(len(groups), 8)

    def test_sitemaps(self):
        sm = [l.split(": ", 1)[1] for l in self.text.splitlines() if l.startswith("Sitemap:")]
        self.assertGreaterEqual(len(sm), 5)  # 6th (sitemap-hub.xml, H-10) lands with bundle C
        self.assertTrue(all(u.startswith(BASE + "/") for u in sm))

    def test_nojekyll(self):
        self.assertTrue((ROOT / ".nojekyll").exists())


if __name__ == "__main__":
    unittest.main()

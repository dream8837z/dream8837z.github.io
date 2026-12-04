"""H-05, H-06 public-tree gates (Vembit autopilot and mlops-hq are owner-frozen and excluded)."""
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LEAK = "/home/" + "dream8837"
sys.path.insert(0, str(ROOT / "scripts"))
import scrub_internal  # noqa: E402


def _public_files(exts=(".html", ".json")):
    for p in ROOT.rglob("*"):
        if p.suffix in exts and ".git" not in p.parts and "node_modules" not in p.parts:
            yield p


class TestInternalDashboards(unittest.TestCase):
    def test_noindex_and_titles(self):
        for rel, title in scrub_internal.DASHBOARDS.items():
            html = (ROOT / rel).read_text(encoding="utf-8")
            self.assertRegex(html, r'<meta name="robots" content="noindex,nofollow">', rel)
            self.assertIn(f"<title>{title}</title>", html, rel)

    def test_no_local_paths(self):
        hits = [str(p.relative_to(ROOT)) for p in _public_files() if LEAK in p.read_text(encoding="utf-8", errors="ignore")]
        self.assertEqual(hits, [])

    def test_scrub_idempotent(self):
        r = subprocess.run([sys.executable, str(ROOT / "scripts/scrub_internal.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_shopshorts_no_fake_data(self):
        html = (ROOT / "shopshorts-studio/index.html").read_text(encoding="utf-8")
        self.assertEqual(len([l for l in html.splitlines() if re.search(r"example|12,480", l, re.I)]), 0)
        self.assertIn("샘플 데이터", html)

    def test_boring_dashboard_data_deferred(self):  # H-13
        import json

        d = ROOT / "boring-marketing-studio/dashboard"
        html = (d / "index.html").read_text(encoding="utf-8")
        self.assertNotRegex(html, r"const DATA\s*=\s*\{")
        self.assertIn("fetch('data.json'", html)
        self.assertGreaterEqual(html.count('class="table-wrap"'), 3)
        self.assertLessEqual(len(html.encode("utf-8")), 60 * 1024)  # 2.3 dashboard HTML budget (raw, gzip is smaller)
        data = json.loads((d / "data.json").read_text(encoding="utf-8"))
        for key in ("chapter_audit", "hooks", "pov_videos", "expert_scorecard"):
            self.assertIn(key, data)


if __name__ == "__main__":
    unittest.main()

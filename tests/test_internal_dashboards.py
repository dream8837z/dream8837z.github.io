"""H-04b, H-05, H-06 public-tree gates."""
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

    def test_mlops_hq_no_trading_or_private(self):
        for p in (ROOT / "mlops-hq").glob("*"):
            t = p.read_text(encoding="utf-8", errors="ignore")
            self.assertEqual(len(re.findall(r"upbit|binance|quant\.hanbin", t, re.I)), 0, p.name)
            self.assertNotIn("Private", t)

    def test_vembit_tracked_data_has_no_account_fields(self):
        out = subprocess.run(["git", "ls-files", "autopilot/vembit-btc-autopilot/data"], cwd=ROOT, capture_output=True, text=True).stdout.split()
        for f in out:
            t = (ROOT / f).read_text(encoding="utf-8")
            self.assertNotRegex(t, r"apiKeyName|scopes", f)


if __name__ == "__main__":
    unittest.main()

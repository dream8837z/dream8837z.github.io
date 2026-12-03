"""Plan 3.2: contrast maths and current tokens PASS."""
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import check_contrast as cc  # noqa: E402


class TestContrast(unittest.TestCase):
    def test_extremes(self):
        self.assertEqual(cc.contrast("#fff", "#000"), 21.0)

    def test_grey_777(self):
        self.assertAlmostEqual(cc.contrast("#777", "#fff"), 4.48, places=2)

    def test_tokens_pass(self):
        tokens = cc.parse_tokens((ROOT / "assets/ds/tokens.css").read_text(encoding="utf-8"))
        fails = [r for r in cc.check(tokens) if not r["ok"]]
        self.assertEqual(fails, [])

    def test_all_sites_and_oklch(self):
        rc = subprocess.run([sys.executable, str(ROOT / "scripts/check_contrast.py"), "--site", "all", "--oklch"], capture_output=True)
        self.assertEqual(rc.returncode, 0, rc.stdout.decode())

    def test_dark_block_mismatch_fails(self):
        css = (ROOT / "assets/ds/tokens.css").read_text(encoding="utf-8")
        broken = css.replace(':root[data-theme="dark"]{--bg:#0f1115', ':root[data-theme="dark"]{--bg:#0f1116')
        self.assertNotEqual(css, broken)
        fails = [r for r in cc.check(cc.parse_tokens(broken)) if not r["ok"]]
        self.assertTrue(any("@media" in r["pair"] for r in fails))

    def test_low_contrast_detected(self):
        css = (ROOT / "assets/ds/tokens.css").read_text(encoding="utf-8").replace("--text-3:#5f6774", "--text-3:#9aa0a8", 1)
        fails = [r for r in cc.check(cc.parse_tokens(css)) if not r["ok"]]
        self.assertTrue(any(r["pair"].startswith("text-3") and r["mode"] == "light" for r in fails))


if __name__ == "__main__":
    unittest.main()

"""H-14 / H-15 kaira mirror gates: no third-party fonts or ads, self-hosted subset fonts, images under the caps."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
K = ROOT / "kaira-admath-autopilot"
PAGES = sorted(K.glob("*.html"))


class TestKairaMirror(unittest.TestCase):
    def test_no_third_party_fonts_or_ads(self):
        for p in PAGES:
            t = p.read_text(encoding="utf-8")
            self.assertEqual(len(re.findall(r"fonts\.googleapis|fonts\.gstatic|jsdelivr|googlesyndication|adsbygoogle", t)), 0, p.name)
            self.assertRegex(t, r'<meta name="robots" content="noindex', p.name)

    def test_self_hosted_fonts(self):
        files = sorted((K / "fonts").glob("*"))
        woff2 = [f for f in files if f.suffix == ".woff2"]
        self.assertTrue(woff2)
        self.assertLessEqual(len({f.name.split("-")[0] for f in woff2}), 2)  # families
        self.assertLessEqual(len(woff2), 4)
        self.assertEqual([f for f in K.rglob("*") if f.suffix.lower() in (".ttf", ".otf")], [])
        self.assertLessEqual(sum(f.stat().st_size for f in woff2), 120 * 1024)
        for p in PAGES:
            t = p.read_text(encoding="utf-8")
            self.assertEqual(t.count('rel="preload"'), 1, p.name)
            self.assertIn("font-display:swap", t, p.name)

    def test_images(self):
        for f in K.rglob("*"):
            if f.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp"):
                cap = 150 if f.name.startswith("og-") else 200
                self.assertLessEqual(f.stat().st_size, cap * 1024, f.name)
        idx = (K / "index.html").read_text(encoding="utf-8")
        self.assertIn("-400.webp", idx)
        self.assertIn('loading="lazy"', idx)
        self.assertNotIn("onboarding/${g.id}.jpg", idx)
        self.assertNotIn('preload="metadata"', (K / "studio.html").read_text(encoding="utf-8"))

    def test_public_tree_image_cap(self):  # H-15
        big = [f for f in ROOT.rglob("*") if f.is_file() and f.stat().st_size > 200 * 1024
               and not {".git", "autopilot", "node_modules"} & set(f.relative_to(ROOT).parts)
               and f.suffix.lower() not in (".mp4", ".mp3")]
        self.assertEqual(big, [])


if __name__ == "__main__":
    unittest.main()

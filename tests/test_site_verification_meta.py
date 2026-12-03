"""R-17: Naver/Daum ownership meta only when the env value exists (plan 6, spec-sync name; 10 default = none)."""
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import build_hub  # noqa: E402

KEYS = ("NAVER_SITE_VERIFICATION", "DAUM_SITE_VERIFICATION")


class TestSiteVerificationMeta(unittest.TestCase):
    def setUp(self):
        self.saved = {k: os.environ.pop(k, None) for k in KEYS}

    def tearDown(self):
        for k, v in self.saved.items():
            os.environ.pop(k, None)
            if v is not None:
                os.environ[k] = v

    def test_absent_without_env(self):
        for page, html in build_hub.render_all().items():
            self.assertEqual(html.count("site-verification"), 0, page)
        for page in ("index.html", "about.html", "404.html"):
            self.assertEqual((ROOT / page).read_text(encoding="utf-8").count("site-verification"), 0, page)

    def test_present_with_env(self):
        os.environ["NAVER_SITE_VERIFICATION"] = "nv123"
        os.environ["DAUM_SITE_VERIFICATION"] = "dm456"
        html = build_hub.render_all()["index.html"]
        self.assertIn('name="naver-site-verification" content="nv123"', html)
        self.assertIn('name="daum-site-verification" content="dm456"', html)


if __name__ == "__main__":
    unittest.main()

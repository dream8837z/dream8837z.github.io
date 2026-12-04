"""R-10: no ad scripts on the hub index or anywhere under shortform-agency/ (plan 6, spec-sync name)."""
import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# google-adsense-account meta is site ownership, not an ad, so it is allowed.
AD = re.compile(r"adsbygoogle|googlesyndication|pagead2|data-ad-client|kakao_ad_area|t1\.daumcdn\.net/kas", re.I)


class TestNoAdsHub(unittest.TestCase):
    def test_hub_and_shortform_have_no_ads(self):
        files = ["index.html"] + subprocess.run(
            ["git", "ls-files", "shortform-agency/"], cwd=ROOT, capture_output=True, text=True, check=True
        ).stdout.split()
        pages = [f for f in files if f.endswith((".html", ".js"))]
        self.assertGreater(len(pages), 5)
        hits = [f for f in pages if (ROOT / f).is_file() and AD.search((ROOT / f).read_text("utf-8", "replace"))]
        self.assertEqual(hits, [])


if __name__ == "__main__":
    unittest.main()

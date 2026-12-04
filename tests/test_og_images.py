"""V8: 7 OG images, <= 150 KB each, 360px thumbnails pairwise pHash Hamming distance >= 10; pages reference them."""
import itertools
import re
import subprocess
import sys
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
N = 32
DCT = np.array([[np.cos(np.pi * (2 * j + 1) * i / (2 * N)) for j in range(N)] for i in range(N)])


def phash(p: Path) -> np.ndarray:
    im = Image.open(p).convert("L")
    im = im.resize((360, round(360 * im.height / im.width)), Image.LANCZOS).resize((N, N), Image.LANCZOS)
    c = (DCT @ np.asarray(im, dtype=float) @ DCT.T)[:8, :8].flatten()
    return c > np.median(c[1:])


class TestOgImages(unittest.TestCase):
    def test_build_up_to_date(self):
        r = subprocess.run([sys.executable, str(ROOT / "scripts/build_og.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_seven_distinct(self):
        files = sorted((ROOT / "assets/og").glob("*.jpg"))
        self.assertEqual(len(files), 7)
        for f in files:
            self.assertLessEqual(f.stat().st_size, 150 * 1024, f.name)
            self.assertEqual(Image.open(f).size, (1200, 630))
        hs = {f.stem: phash(f) for f in files}
        for a, b in itertools.combinations(hs, 2):
            self.assertGreaterEqual(int((hs[a] != hs[b]).sum()), 10, (a, b))

    def test_pages_reference_existing_images(self):
        pages = [ROOT / p for p in ("index.html", "about.html", "contact.html", "privacy.html")]
        pages += [p for p in (ROOT / "shortform-agency").rglob("*.html") if "/studio/" not in str(p)]
        for p in pages:
            h = p.read_text(encoding="utf-8")
            if 'name="robots" content="noindex' in h:
                continue
            m = re.search(r'<meta property="og:image" content="https://dream8837z\.github\.io/(assets/og/[\w-]+\.jpg)">', h)
            self.assertIsNotNone(m, p.name)
            self.assertTrue((ROOT / m.group(1)).exists(), m.group(1))


if __name__ == "__main__":
    unittest.main()

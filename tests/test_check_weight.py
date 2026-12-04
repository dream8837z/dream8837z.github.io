"""H-09: scripts/check_weight.py file caps and 2.3 breakdown on a synthetic built tree."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import check_weight  # noqa: E402

HUB = """<!doctype html><html><head><link rel="stylesheet" href="/assets/ds/site.css">
<script src="/assets/ds/search.js" defer></script></head><body><h1>t</h1>
<img src="hero.webp" width="10" height="10"><img src="late.webp" loading="lazy">
<script async src="https://www.googletagmanager.com/gtag/js?id=G-X"></script></body></html>"""


def write(root: Path, rel: str, data: bytes):
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data)


class TestCheckWeight(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        write(self.root, "index.html", HUB.encode())
        write(self.root, "assets/ds/site.css", "".join(f".c{i}{{margin:{i}px}}\n" for i in range(800)).encode())
        write(self.root, "assets/ds/search.js", "".join(f"var v{i}={i*7919%1000};\n" for i in range(800)).encode())
        write(self.root, "hero.webp", b"\0" * 5000)
        write(self.root, "late.webp", b"\0" * 150_000)

    def tearDown(self):
        self.tmp.cleanup()

    def test_clean_tree_passes_and_breakdown_skips_deferred(self):
        res = check_weight.check(self.root, "hub")
        self.assertTrue(res["ok"], res)
        page = res["pages"][0]
        self.assertEqual(page["profile"], "hub_index")
        self.assertAlmostEqual(page["image"], round(5000 / 1024, 1))  # lazy image and third-party gtag not counted
        self.assertGreater(page["css"], 0)
        self.assertGreater(page["js"], 0)

    def test_file_caps(self):
        write(self.root, "big.jpg", os.urandom(201 * 1024))
        write(self.root, "assets/og/card.png", os.urandom(151 * 1024))
        write(self.root, "fonts/x.woff2", b"w")
        write(self.root, "kaira-admath-autopilot/fonts/k.woff2", b"w")
        write(self.root, "x.ttf", b"t")
        write(self.root, "app.js", os.urandom(21 * 1024))
        write(self.root, "search-index.json", os.urandom(31 * 1024))
        rules = {(e["file"], e["rule"]) for e in check_weight.check(self.root, "hub")["file_errors"]}
        self.assertEqual(rules, {
            ("big.jpg", "public_image"), ("assets/og/card.png", "og_image"), ("fonts/x.woff2", "webfont_outside_kaira"),
            ("x.ttf", "font_format"), ("app.js", "page_js"), ("search-index.json", "search_index")})

    def test_pseo_app_js_cap_is_18(self):
        write(self.root, "app.js", os.urandom(19 * 1024))
        self.assertTrue(check_weight.check(self.root, "hub")["ok"])
        self.assertEqual([e["rule"] for e in check_weight.check(self.root, "pseo")["file_errors"]], ["page_js"])

    def test_breakdown_component_over_limit_fails(self):
        write(self.root, "hero.webp", os.urandom(30 * 1024))  # hub image budget 20 KB
        errs = check_weight.check(self.root, "hub")["page_errors"]
        self.assertEqual([(e["path"], e["component"]) for e in errs], [("index.html", "image")])

    def test_non_index_calculator_page_uses_calc_tool(self):
        # SITE_PAGES fallback: a calculator page that is not index.html still gets the calc_tool breakdown
        heavy = "<!doctype html><html><head></head><body>" + "".join(
            f"<p id=p{i}>{os.urandom(24).hex()}</p>" for i in range(3000)) + "</body></html>"
        for site in ("pseo", "devtool", "microsaas"):
            with self.subTest(site=site):
                with tempfile.TemporaryDirectory() as d:
                    root = Path(d)
                    write(root, "index.html", b"<!doctype html><p>home</p>")
                    write(root, "salary/salary-5000man.html", heavy.encode())
                    write(root, "loan/loan-1eok.html", b"<!doctype html><p>light</p>")
                    write(root, "about.html", heavy.encode())
                    write(root, "privacy.html", heavy.encode())
                    write(root, "terms.html", heavy.encode())
                    res = check_weight.check(root, site)
                    profiles = {p["path"]: p["profile"] for p in res["pages"]}
                    self.assertEqual(profiles["salary/salary-5000man.html"], "calc_tool")
                    self.assertEqual(profiles["loan/loan-1eok.html"], "calc_tool")
                    for static in ("about.html", "privacy.html", "terms.html"):
                        self.assertNotIn(static, profiles)  # static policy pages carry no breakdown profile
                    self.assertFalse(res["ok"])
                    self.assertIn(("salary/salary-5000man.html", "html"),
                                  {(e["path"], e["component"]) for e in res["page_errors"]})
                    self.assertTrue(all(e["path"] == "salary/salary-5000man.html" for e in res["page_errors"]))
                    r = subprocess.run([sys.executable, str(ROOT / "scripts/check_weight.py"), "--site", site, d],
                                       capture_output=True, text=True)
                    self.assertEqual(r.returncode, 1)
                    self.assertIn("FAIL page salary/salary-5000man.html: html", r.stdout)

    def test_cli_exit_codes(self):
        cmd = [sys.executable, str(ROOT / "scripts/check_weight.py")]
        self.assertEqual(subprocess.run(cmd + [str(self.root)], capture_output=True).returncode, 0)
        write(self.root, "big.png", os.urandom(300 * 1024))
        r = subprocess.run(cmd + [str(self.root)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)
        self.assertIn("FAIL file big.png", r.stdout)
        self.assertEqual(subprocess.run(cmd + [str(self.root / "nope")], capture_output=True).returncode, 2)


if __name__ == "__main__":
    unittest.main()

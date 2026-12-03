"""H-20: deploy decision (3 branches) and the _site allowlist build."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import should_deploy as sd  # noqa: E402


def boom():
    raise sd.LookupFailed("api 502")


class TestShouldDeploy(unittest.TestCase):
    def test_skip_same_head(self):
        deploy, reason = sd.decide("abc123", "h1", lambda: "abc123", lambda: "other")
        self.assertFalse(deploy, reason)

    def test_skip_same_content_hash(self):
        deploy, reason = sd.decide("abc123", "h1", lambda: "old999", lambda: "h1")
        self.assertFalse(deploy, reason)

    def test_deploy_when_different(self):
        self.assertTrue(sd.decide("abc123", "h2", lambda: "old999", lambda: "h1")[0])

    def test_deploy_on_api_failure(self):
        self.assertTrue(sd.decide("abc123", "h1", boom, lambda: "h1")[0])
        self.assertTrue(sd.decide("abc123", "h1", lambda: "old", boom)[0])

    def test_deployments_schema_error_deploys(self):
        self.assertTrue(sd.decide("abc", "h", lambda: sd.last_deployed_sha(get=lambda *a, **k: b"{}"), None)[0])

    def test_cli_writes_github_output(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / ".site-hash").write_text("h1\n")
            out = Path(d) / "out.txt"
            r = subprocess.run([sys.executable, str(ROOT / "scripts/should_deploy.py"), "--head", "abc", "--site", d,
                                "--last-sha", "old", "--live-hash", "h1"], capture_output=True, text=True,
                               env={**os.environ, "GITHUB_OUTPUT": str(out)})
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("deploy=false", out.read_text())


class TestBuildSite(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.site = Path(cls.tmp.name) / "_site"
        cls.r = subprocess.run(["bash", str(ROOT / "scripts/build_site.sh"), str(cls.site)], capture_output=True, text=True)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_build_ok_and_allowlist_only(self):
        self.assertEqual(self.r.returncode, 0, self.r.stderr)
        for p in ("autopilot", "scripts", "tests", "templates", "data", "design", "design-review", "ai-company-hq",
                  "shopshorts-studio", "boring-marketing-studio/dashboard", "shortform-agency/studio"):
            self.assertFalse((self.site / p).exists(), p)
        for p in ("index.html", "404.html", "robots.txt", "ads.txt", ".nojekyll", "shortform-agency/index.html",
                  "kaira-admath-autopilot/index.html", "assets/css/hub.css", "assets/og/hub.jpg", "mlops-hq/index.html", ".site-hash"):
            self.assertTrue((self.site / p).exists(), p)

    def test_limits(self):  # L-19
        files = [f for f in self.site.rglob("*") if f.is_file()]
        self.assertLessEqual(sum(f.stat().st_size for f in files), 15 * 1024 * 1024)
        self.assertEqual([f for f in files if f.suffix.lower() in (".ttf", ".otf")], [])
        self.assertTrue(all(f.stat().st_size <= 5 * 1024 * 1024 for f in files if f.suffix == ".mp4"))

    def test_hash_stable(self):
        with tempfile.TemporaryDirectory() as d:
            subprocess.run(["bash", str(ROOT / "scripts/build_site.sh"), d + "/s"], check=True, capture_output=True)
            self.assertEqual((Path(d) / "s/.site-hash").read_text(), (self.site / ".site-hash").read_text())


if __name__ == "__main__":
    unittest.main()

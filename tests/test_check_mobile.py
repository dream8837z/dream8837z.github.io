"""check_mobile.py against fixture pages served by serve_gzip.py (node Playwright)."""
import json
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIX = ROOT / "tests" / "fixtures" / "mobile"


def _port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p


@unittest.skipUnless(shutil.which("node"), "node not available")
class TestCheckMobile(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.port = _port()
        cls.srv = subprocess.Popen([sys.executable, str(ROOT / "scripts/serve_gzip.py"), str(FIX), str(cls.port)], stdout=subprocess.DEVNULL)
        time.sleep(0.8)

    @classmethod
    def tearDownClass(cls):
        cls.srv.terminate()

    def _run(self, path):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "r.json"
            r = subprocess.run([sys.executable, str(ROOT / "scripts/check_mobile.py"), "--base", f"http://127.0.0.1:{self.port}", "--out", str(out), path], capture_output=True, text=True, timeout=300)
            return r.returncode, json.loads(out.read_text()) if out.exists() else [], r.stdout + r.stderr

    def test_good_passes(self):
        rc, res, log = self._run("/good.html")
        self.assertEqual(rc, 0, log)
        self.assertGreater(res[0]["first_party"], 0)
        self.assertEqual(res[0]["third_party"], 0)

    def test_bad_fails_each_rule(self):
        rc, res, log = self._run("/bad.html")
        self.assertEqual(rc, 1, log)
        joined = " ".join(res[0]["fails"])
        for rule in ("L-05", "L-06", "L-07", "L-15"):
            self.assertIn(rule, joined)

    def test_vitals_after_schema(self):
        with tempfile.TemporaryDirectory() as d:
            after = Path(d) / "after.json"
            r = subprocess.run([sys.executable, str(ROOT / "scripts/check_mobile.py"), "--base", f"http://127.0.0.1:{self.port}",
                                "--vitals", "1", "--after", str(after), "/good.html"], capture_output=True, text=True, timeout=300)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            row = json.loads(after.read_text())[0]
        for k in ("path", "transfer", "first_party", "third_party", "third_party_hosts", "requests", "render_blocking",
                  "lcp_ms", "lcp_element", "lcp_image_bytes", "image_bytes_total", "font_bytes", "dom_nodes", "cls",
                  "tbt_ms", "inp_ms", "height_390"):
            self.assertIn(k, row)
        self.assertGreater(row["lcp_ms"], 0)
        self.assertEqual(row["third_party_before_paint"], [])

    def test_404_status(self):
        rc, res, log = self._run("/no-such-page/")
        self.assertEqual(res[0]["status"], 404, log)


if __name__ == "__main__":
    unittest.main()

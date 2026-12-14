"""R-13 hub events: aff_click, nav_click, card_click, search, search_no_result (dataLayer), no gtag without env.

Renders the hub with a test GA4 id into a temp dir, serves it next to the real assets, aborts every request to
googletagmanager.com (no network side effects) and reads the dataLayer after real clicks and typing.
"""
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import build_hub  # noqa: E402

JS = r"""
const { chromium } = require('playwright');
const base = process.argv[2];
(async () => {
  const b = await chromium.launch(); const out = {};
  const ctx = await b.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 1 });
  const page = await ctx.newPage(); const gtm = [];
  await page.route(/googletagmanager\.com|google-analytics\.com/, r => { gtm.push(r.request().url()); r.abort(); });
  const events = () => page.evaluate(() => (window.dataLayer || []).filter(a => a && a[0] === 'event')
    .map(a => ({ name: a[1], params: a[2] })));
  const stopNav = () => page.evaluate(() => window.addEventListener('click', e => e.preventDefault()));
  await page.goto(base + '/ga4/index.html', { waitUntil: 'load' }); await stopNav();
  await page.click('.ygg-nav a'); await page.click('a.card'); await page.click('.aff-box a');
  await page.click('.ygg-footer a');
  const inp = page.locator('.ygg-search__input').first();
  await inp.focus(); await inp.type('zzqx 2026'); await page.waitForTimeout(1500);
  await inp.type('a'); await page.waitForTimeout(1500);
  out.events = await events(); out.gtm_with_env = gtm.length;
  await page.goto(base + '/plain/index.html', { waitUntil: 'load' }); await page.waitForTimeout(300);
  out.gtm_total = gtm.length;
  out.gtag_without_env = await page.evaluate(() => typeof window.gtag);
  await b.close(); console.log(JSON.stringify(out));
})().catch(e => { console.error(e); process.exit(2); });
"""


def _port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p


@unittest.skipUnless(shutil.which("node"), "node not available")
class TestGa4Events(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp())
        saved = os.environ.get("GA4_MEASUREMENT_ID")
        saved_mode = os.environ.get("MONETIZATION_MODE")
        try:
            os.environ["GA4_MEASUREMENT_ID"] = "G-TEST1234"
            os.environ["MONETIZATION_MODE"] = "monetize"
            (cls.tmp / "ga4").mkdir()
            (cls.tmp / "ga4/index.html").write_text(build_hub.render_all()["index.html"], encoding="utf-8")
            os.environ.pop("GA4_MEASUREMENT_ID")
            os.environ.pop("MONETIZATION_MODE")
            (cls.tmp / "plain").mkdir()
            (cls.tmp / "plain/index.html").write_text(build_hub.render_all()["index.html"], encoding="utf-8")
        finally:
            if saved is not None:
                os.environ["GA4_MEASUREMENT_ID"] = saved
            if saved_mode is not None:
                os.environ["MONETIZATION_MODE"] = saved_mode
        port = _port()
        srv = subprocess.Popen([sys.executable, str(ROOT / "scripts/serve_gzip.py"), str(ROOT), str(port),
                                "--mount", f"/ga4/={cls.tmp / 'ga4'}", "--mount", f"/plain/={cls.tmp / 'plain'}"],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            time.sleep(0.6)
            js = cls.tmp / "run.js"
            js.write_text(JS, encoding="utf-8")
            env = {**os.environ, "NODE_PATH": subprocess.run(["npm", "root", "-g"], capture_output=True, text=True).stdout.strip()}
            r = subprocess.run(["node", str(js), f"http://127.0.0.1:{port}"], capture_output=True, text=True, timeout=120, env=env)
            if r.returncode:
                raise RuntimeError(r.stderr[-2000:])
            cls.out = json.loads(r.stdout.strip().splitlines()[-1])
        finally:
            srv.terminate()
            shutil.rmtree(cls.tmp, ignore_errors=True)

    def names(self, name):
        return [e["params"] for e in self.out["events"] if e["name"] == name]

    def test_click_events(self):
        nav = self.names("nav_click")
        self.assertEqual({n["area"] for n in nav}, {"header", "footer"}, nav)
        self.assertTrue(all(n["label"] for n in nav))
        self.assertTrue(self.names("card_click")[0]["slug"])
        self.assertEqual(self.names("aff_click"), [{"placement": "hub_bottom", "category": "life", "page_type": "hub"}])

    def test_search_events(self):
        s = self.names("search")
        self.assertEqual(len(s), 2, s)  # once per settled query
        self.assertEqual(s[0], {"q_len": 9, "results": 0})
        nr = self.names("search_no_result")
        self.assertEqual(nr[0]["q"], "zzqx ####")  # digits masked
        self.assertTrue(all(len(x["q"]) <= 30 for x in nr))

    def test_no_gtag_without_env(self):
        self.assertEqual(self.out["gtag_without_env"], "undefined")
        self.assertEqual(self.out["gtm_total"], self.out["gtm_with_env"])  # plain page adds 0 gtag requests


if __name__ == "__main__":
    unittest.main()

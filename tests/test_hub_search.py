"""F-03 (usability review): hub search finds the service entrances, and a no-result list offers '다른 서비스'.

The hub index (assets/ds/hub-search-index.json) loads only where a page sets data-hub-index (hub pages from
scripts/build_hub.py). Pages without it (sibling sites, reference.html) keep the plan 3.5 behaviour.
Also F-06 (hero subtitle names the other services) and F-09 (shortform-agency shows its mail address as text).
"""
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HUB_INDEX = "/assets/ds/hub-search-index.json"
SERVICES = {"/shortform-agency/", "/devtool-ai-utility-autopilot/", "/passive-income-microsaas-autopilot/"}

JS = r"""
const { chromium } = require('playwright');
const base = process.argv[2]; const queries = JSON.parse(process.argv[3]);
const opts = p => p.$$eval('[role=option]:not(.ygg-search__all)', os => os.map(o => o.getAttribute('data-url')));
(async () => {
  const b = await chromium.launch(); const out = { hub: {}, ref: {} };
  const ctx = await b.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 1, hasTouch: true });
  for (const [key, path, sel] of [['hub', '/', '#hub-q'], ['ref', '/assets/ds/reference.html', '#ref-q']]) {
    const page = await ctx.newPage(); const reqs = [];
    page.on('request', r => reqs.push(r.url()));
    await page.goto(base + path, { waitUntil: 'load' }); await page.waitForTimeout(200);
    const o = out[key];
    o.first_load_hub_index = reqs.filter(u => u.includes('hub-search-index')).length;
    const inp = page.locator(sel);
    o.cases = {};
    for (const q of queries) { await inp.fill(''); await inp.type(q); await page.waitForTimeout(120); o.cases[q] = await opts(page); }
    await inp.fill(''); await inp.type('zzqx'); await page.waitForTimeout(120);
    o.empty = await page.$eval('.ygg-search__empty', e => e.textContent).catch(() => null);
    o.empty_opts = await opts(page);
    o.empty_groups = await page.$$eval('.ygg-search [role=group]', gs => gs.map(g => g.getAttribute('aria-label')));
    o.empty_all = await page.$$eval('.ygg-search__all', a => a.map(x => x.getAttribute('data-url')));
    o.live = await page.$eval('.ygg-search [aria-live]', e => e.textContent);
    o.hub_index_requests = reqs.filter(u => u.includes('hub-search-index')).length;
    await page.close();
  }
  await b.close(); console.log(JSON.stringify(out));
})().catch(e => { console.error(e); process.exit(2); });
"""
QUERIES = ["숏폼", "영상 제작", "제작 대행", "숏폼 제작 문의", "문의", "WealthStack", "ToolForge", "계산기 홈"]


def _port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p


class TestHubSearchStatic(unittest.TestCase):
    def test_index_schema(self):
        items = json.loads((ROOT / HUB_INDEX.lstrip("/")).read_text(encoding="utf-8"))
        urls = {it["u"] for it in items}
        self.assertTrue(SERVICES | {"/pseo-revenue-autopilot/"} <= urls, urls)
        for it in items:
            self.assertTrue(set(it) <= {"t", "u", "c", "site", "lang", "k", "svc"}, it)
            self.assertEqual((it["site"], it["c"]), ("hub", "다른 서비스"))
            self.assertTrue(it["u"].startswith("/"))
        self.assertEqual({it["u"] for it in items if it.get("svc")}, SERVICES)

    def test_synonyms(self):
        syn = json.loads((ROOT / "assets/ds/search_synonyms.json").read_text(encoding="utf-8"))
        self.assertTrue({"영상 제작", "제작 대행"} <= set(syn["숏폼"]))
        self.assertIn("문의", syn)

    def test_hub_index_only_on_hub_pages(self):
        for p in ("index.html", "404.html"):
            self.assertIn(f'data-hub-index="{HUB_INDEX}"', (ROOT / p).read_text(encoding="utf-8"), p)
        self.assertNotIn("data-hub-index", (ROOT / "assets/ds/reference.html").read_text(encoding="utf-8"))
        js = (ROOT / "assets/ds/search.js").read_text(encoding="utf-8")
        default = re.search(r"var DEFAULT_INDEX = \[(.*?)\];", js, re.S).group(1)
        self.assertNotIn("hub-search-index", default)  # sibling sites never load it

    def test_hero_subtitle_names_services(self):  # F-06
        idx = (ROOT / "index.html").read_text(encoding="utf-8")
        sub = re.search(r'<p class="hero__sub">(.*?)</p>', idx, re.S).group(1)
        text = re.sub(r"<[^>]+>", "", sub)
        self.assertTrue(text.startswith("금액만 넣으면 결과가 나오고, 계산에 쓴 공공데이터의 기준일과 출처를 함께 보여 드려요."))
        for name in ("숏폼랩", "WealthStack", "ToolForge", "다른 서비스"):
            self.assertIn(name, text)
        self.assertNotIn("<a ", sub)  # no small inline tap targets in the hero (L-07)

    def test_shortform_mail_as_text(self):  # F-09
        h = (ROOT / "shortform-agency/index.html").read_text(encoding="utf-8")
        addrs = set(re.findall(r'href="mailto:([^"?]+)', h))
        self.assertEqual(len(addrs), 1, addrs)
        text = re.sub(r"<[^>]+>", " ", re.sub(r'href="[^"]*"', "", h))
        self.assertGreaterEqual(text.count(addrs.pop()), 2)  # hero and order section


@unittest.skipUnless(shutil.which("node"), "node not available")
class TestHubSearchBrowser(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        port = _port()
        srv = subprocess.Popen([sys.executable, str(ROOT / "scripts/serve_gzip.py"), str(ROOT), str(port)], stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL)
        time.sleep(0.8)
        try:
            with tempfile.TemporaryDirectory() as d:
                js = Path(d) / "t.js"; js.write_text(JS, encoding="utf-8")
                env = dict(os.environ)
                if shutil.which("npm"):
                    env["NODE_PATH"] = subprocess.run(["npm", "root", "-g"], capture_output=True, text=True).stdout.strip()
                r = subprocess.run(["node", str(js), f"http://127.0.0.1:{port}", json.dumps(QUERIES, ensure_ascii=False)],
                                   capture_output=True, text=True, env=env, timeout=180)
            if r.returncode:
                raise RuntimeError(r.stderr[-1500:])
            cls.o = json.loads(r.stdout.strip().splitlines()[-1])
        finally:
            srv.terminate()

    def test_lazy(self):
        self.assertEqual(self.o["hub"]["first_load_hub_index"], 0)
        self.assertGreaterEqual(self.o["hub"]["hub_index_requests"], 1)

    def test_service_queries(self):
        c = self.o["hub"]["cases"]
        for q in ("숏폼", "영상 제작", "제작 대행", "숏폼 제작 문의"):
            self.assertTrue(c[q], q)
            self.assertEqual(c[q][0], "/shortform-agency/", (q, c[q]))
        self.assertIn("/shortform-agency/", c["문의"])
        self.assertEqual(c["WealthStack"][0], "/passive-income-microsaas-autopilot/")
        self.assertEqual(c["ToolForge"][0], "/devtool-ai-utility-autopilot/")
        self.assertIn("/pseo-revenue-autopilot/", c["계산기 홈"])

    def test_empty_state_offers_other_services(self):
        h = self.o["hub"]
        self.assertEqual(h["empty"], "검색 결과가 없어요. '연봉'이나 '전세대출'로 찾아보세요.")
        self.assertEqual(set(h["empty_opts"]), SERVICES)
        self.assertEqual(h["empty_groups"], ["다른 서비스"])
        self.assertEqual(h["empty_all"], ["/pseo-revenue-autopilot/"])
        self.assertEqual(h["live"], "결과 0개")

    def test_pages_without_hub_index_unchanged(self):
        r = self.o["ref"]
        self.assertEqual(r["hub_index_requests"], 0)
        self.assertEqual(r["empty_opts"], [])
        self.assertEqual(r["empty_groups"], [])
        self.assertEqual(r["cases"]["숏폼"], [])


if __name__ == "__main__":
    unittest.main()

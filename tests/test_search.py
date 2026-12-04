"""Plan 3.5 search combobox behaviour (node Playwright against assets/ds/reference.html)."""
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

JS = r"""
const { chromium } = require('playwright');
const base = process.argv[2]; const cases = JSON.parse(require('fs').readFileSync(process.argv[3], 'utf8'));
(async () => {
  const b = await chromium.launch(); const out = {};
  const ctx = await b.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 1, hasTouch: true });
  const page = await ctx.newPage(); const reqs = [];
  page.on('request', r => reqs.push(r.url()));
  await page.goto(base + '/assets/ds/reference.html', { waitUntil: 'load' });
  await page.waitForTimeout(200);
  out.first_load_index_requests = reqs.filter(u => /index\.json/.test(u)).length;
  const inp = page.locator('#ref-q');
  out.attrs = await inp.evaluate(e => ({ role: e.getAttribute('role'), expanded: e.getAttribute('aria-expanded'),
    controls: e.getAttribute('aria-controls'), auto: e.getAttribute('aria-autocomplete'), fs: getComputedStyle(e).fontSize,
    ph: e.getAttribute('placeholder') }));
  out.listbox_role = await page.evaluate(id => document.getElementById(id).getAttribute('role'), out.attrs.controls);
  await inp.focus(); await inp.type('대출'); await page.waitForTimeout(200);
  out.expanded_after_type = await inp.getAttribute('aria-expanded');
  out.option_heights = await page.$$eval('[role=option]', os => os.map(o => o.getBoundingClientRect().height));
  out.groups = await page.$$eval('[role=group]', gs => gs.map(g => g.getAttribute('aria-label')));
  await page.keyboard.press('ArrowDown'); await page.keyboard.press('ArrowDown');
  out.activedesc = await inp.getAttribute('aria-activedescendant');
  out.selected = await page.$$eval('[aria-selected=true]', s => s.map(x => x.textContent));
  await page.keyboard.press('Escape');
  out.esc1 = { expanded: await inp.getAttribute('aria-expanded'), value: await inp.inputValue() };
  await page.keyboard.press('Escape');
  out.esc2_value = await inp.inputValue();
  await inp.type('적금'); await page.waitForTimeout(100);
  await page.mouse.click(10, 800); await page.waitForTimeout(100);
  out.outside = { expanded: await inp.getAttribute('aria-expanded'), value: await inp.inputValue() };
  // visualViewport mock: 500px tall keyboard-open viewport
  await inp.fill(''); await inp.evaluate(e => e.scrollIntoView({ block: 'start' }));
  await page.evaluate(() => { Object.defineProperty(window.visualViewport, 'height', { get: () => 500 }); });
  await inp.type('계산기'); await page.waitForTimeout(100);
  await page.evaluate(() => window.visualViewport.dispatchEvent(new Event('resize')));
  out.listbox_bottom = await page.$eval('[role=listbox]', l => l.getBoundingClientRect().bottom);
  // empty state
  await inp.fill(''); await inp.type('zzqx'); await page.waitForTimeout(100);
  out.empty = await page.$eval('.ygg-search__empty', e => e.textContent).catch(() => null);
  out.live = await page.$eval('.ygg-search [aria-live]', e => e.textContent);
  // cases
  out.cases = {};
  for (const q of cases.queries) {
    await inp.fill(''); await inp.type(q); await page.waitForTimeout(80);
    out.cases[q] = await page.$$eval('[role=option]:not(.ygg-search__all)', os => os.map(o => o.getAttribute('data-url')));
  }
  // Enter navigates to the active option
  await inp.fill(''); await inp.type('퇴직금'); await page.waitForTimeout(80);
  await page.keyboard.press('ArrowDown');
  const [nav] = await Promise.all([page.waitForNavigation({ timeout: 3000 }).catch(() => null), page.keyboard.press('Enter')]);
  out.enter_url = page.url();
  await b.close(); console.log(JSON.stringify(out));
})().catch(e => { console.error(e); process.exit(2); });
"""


def _port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p


@unittest.skipUnless(shutil.which("node"), "node not available")
class TestSearch(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        port = _port()
        srv = subprocess.Popen([sys.executable, str(ROOT / "scripts/serve_gzip.py"), str(ROOT), str(port)], stdout=subprocess.DEVNULL)
        time.sleep(0.8)
        try:
            with tempfile.TemporaryDirectory() as d:
                js = Path(d) / "t.js"; js.write_text(JS, encoding="utf-8")
                env = dict(os.environ)
                if shutil.which("npm"):
                    env["NODE_PATH"] = subprocess.run(["npm", "root", "-g"], capture_output=True, text=True).stdout.strip()
                r = subprocess.run(["node", str(js), f"http://127.0.0.1:{port}", str(ROOT / "tests/search_cases.json")], capture_output=True, text=True, env=env, timeout=180)
            if r.returncode:
                raise RuntimeError(r.stderr[-1500:])
            cls.o = json.loads(r.stdout.strip().splitlines()[-1])
        finally:
            srv.terminate()
        cls.cases = json.loads((ROOT / "tests/search_cases.json").read_text(encoding="utf-8"))

    def test_aria(self):
        a = self.o["attrs"]
        self.assertEqual((a["role"], a["expanded"], a["auto"]), ("combobox", "false", "list"))
        self.assertTrue(a["controls"])
        self.assertEqual(self.o["listbox_role"], "listbox")
        self.assertEqual(a["fs"], "16px")
        self.assertEqual(a["ph"], "예: 연봉 실수령액, 전세대출")

    def test_no_index_on_first_load(self):
        self.assertEqual(self.o["first_load_index_requests"], 0)

    def test_open_groups_heights(self):
        self.assertEqual(self.o["expanded_after_type"], "true")
        self.assertTrue(all(h >= 44 for h in self.o["option_heights"]), self.o["option_heights"])
        self.assertIn("대출", self.o["groups"])
        self.assertLessEqual(len(self.o["option_heights"]), 8)

    def test_keyboard(self):
        self.assertTrue(self.o["activedesc"])
        self.assertEqual(len(self.o["selected"]), 1)
        self.assertEqual(self.o["esc1"], {"expanded": "false", "value": "대출"})
        self.assertEqual(self.o["esc2_value"], "")
        self.assertEqual(self.o["outside"], {"expanded": "false", "value": "적금"})
        self.assertTrue(self.o["enter_url"].endswith("/pseo-revenue-autopilot/severance/"), self.o["enter_url"])

    def test_visual_viewport_fit(self):
        self.assertLessEqual(self.o["listbox_bottom"], 500)

    def test_empty_state(self):
        self.assertEqual(self.o["empty"], "검색 결과가 없어요. '연봉'이나 '전세대출'로 찾아보세요.")
        self.assertTrue(self.o["live"].startswith("결과 "))

    def test_cases(self):
        for q, want in self.cases["sample"].items():
            got = self.o["cases"][q]
            self.assertTrue(got, q)
            self.assertEqual(got[0], want, q)


if __name__ == "__main__":
    unittest.main()

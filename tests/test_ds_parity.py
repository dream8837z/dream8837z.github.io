"""V11 / plan 3.6: hub and shortform pages match the DS reference (assets/ds/reference_styles.json).

For every DS selector present on a built page, the computed padding, font-size, font-weight, border-radius,
border-color, background-color, color (and height for fixed-height controls) of its first match must equal the
reference value exported from assets/ds/reference.html for that site (390px, light).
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
REF = json.loads((ROOT / "assets/ds/reference_styles.json").read_text(encoding="utf-8"))
FIXED_HEIGHT = {".ygg-header", ".ygg-nav a", ".ygg-subnav a", ".btn-primary", ".btn-secondary", ".btn-ghost", ".chip",
                ".field input", ".ygg-search__input"}
PAGES = {"/": "hub", "/about.html": "hub", "/design-review/mock-calc.html": "hub", "/shortform-agency/": "shortform",
         "/shortform-agency/blog/local-store-basics.html": "shortform"}

JS = r"""
const { chromium } = require('playwright');
const [base, cfg] = [process.argv[2], JSON.parse(require('fs').readFileSync(process.argv[3], 'utf8'))];
(async () => {
  const b = await chromium.launch(); const out = {};
  const ctx = await b.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 1, colorScheme: 'light' });
  const page = await ctx.newPage();
  for (const [path, sels] of Object.entries(cfg.pages)) {
    await page.goto(base + path, { waitUntil: 'load' });
    out[path] = await page.evaluate(([sels, props]) => {
      const r = {};
      // the reference's first nav link is the current one, so compare against the current link only
      const q = { '.ygg-nav a': '.ygg-nav a[aria-current]', '.ygg-subnav a': '.ygg-subnav a[aria-current]' };
      for (const s of sels) { const e = document.querySelector(q[s] || s); if (!e) continue; const cs = getComputedStyle(e);
        r[s] = Object.fromEntries(props.map(p => [p, cs.getPropertyValue(p)])); }
      return r;
    }, [sels, cfg.props]);
  }
  await b.close(); console.log(JSON.stringify(out));
})().catch(e => { console.error(e); process.exit(2); });
"""


def _port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p


@unittest.skipUnless(shutil.which("node"), "node not available")
class TestDsParity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        props = sorted({p for site in REF.values() for v in site.values() for p in v})
        cfg = {"props": props, "pages": {path: sorted(REF[site]) for path, site in PAGES.items()}}
        port = _port()
        srv = subprocess.Popen([sys.executable, str(ROOT / "scripts/serve_gzip.py"), str(ROOT), str(port)],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        with tempfile.TemporaryDirectory() as d:
            try:
                time.sleep(0.6)
                (Path(d) / "run.js").write_text(JS, encoding="utf-8")
                (Path(d) / "cfg.json").write_text(json.dumps(cfg), encoding="utf-8")
                env = {**os.environ, "NODE_PATH": subprocess.run(["npm", "root", "-g"], capture_output=True, text=True).stdout.strip()}
                r = subprocess.run(["node", str(Path(d) / "run.js"), f"http://127.0.0.1:{port}", str(Path(d) / "cfg.json")],
                                   capture_output=True, text=True, timeout=120, env=env)
                if r.returncode:
                    raise RuntimeError(r.stderr[-2000:])
                cls.out = json.loads(r.stdout.strip().splitlines()[-1])
            finally:
                srv.terminate()

    def test_parity(self):
        diffs, checked = [], 0
        for path, site in PAGES.items():
            for sel, got in self.out[path].items():
                for prop, want in REF[site][sel].items():
                    if prop == "height" and sel not in FIXED_HEIGHT:
                        continue
                    checked += 1
                    if got.get(prop) != want:
                        diffs.append(f"{path} {sel} {prop}: {got.get(prop)} != {want}")
        self.assertGreater(checked, 50)
        self.assertEqual(diffs, [], "\n".join(diffs))


if __name__ == "__main__":
    unittest.main()

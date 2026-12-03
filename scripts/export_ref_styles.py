#!/usr/bin/env python3
"""Export computed styles of DS selectors from assets/ds/reference.html (plan 3.6).

Usage: export_ref_styles.py [--base URL] [--out assets/ds/reference_styles.json]
Without --base it serves the repo root with serve_gzip.py on a free port. Output:
{site: {selector: {prop: value}}} for sites hub, microsaas, devtool, shortform (390px, light).
WS-2..4 tests/test_ds_parity.py compare their own pages against this file.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SELECTORS = [".ygg-header", ".ygg-nav a", ".ygg-subnav a", ".ygg-breadcrumb", ".card", ".card__title", ".card__desc", ".tag",
             ".btn-primary", ".btn-secondary", ".btn-ghost", ".chip", ".field input", ".field .hint", ".field .err",
             ".result__main", ".aff-box", ".aff-title", ".aff-disc", ".ad-slot", ".ygg-search__input", ".ygg-footer", ".ygg-footer a"]
PROPS = ["padding", "font-size", "font-weight", "border-radius", "border-color", "background-color", "color", "height"]
JS = r"""
const { chromium } = require('playwright');
const [base, sels, props] = [process.argv[2], JSON.parse(process.argv[3]), JSON.parse(process.argv[4])];
(async () => { const b = await chromium.launch(); const out = {};
  for (const site of ['hub', 'microsaas', 'devtool', 'shortform']) {
    const p = await b.newPage({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 1, colorScheme: 'light' });
    await p.goto(base + '/assets/ds/reference.html?theme=light&site=' + site, { waitUntil: 'load' });
    out[site] = await p.evaluate(([sels, props]) => { const o = {};
      for (const s of sels) { const el = document.querySelector(s); if (!el) continue; const cs = getComputedStyle(el);
        o[s] = Object.fromEntries(props.map(k => [k, cs.getPropertyValue(k)])); } return o; }, [sels, props]);
    await p.close(); }
  await b.close(); console.log(JSON.stringify(out)); })().catch(e => { console.error(e); process.exit(2); });
"""


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base")
    ap.add_argument("--out", default=str(ROOT / "assets/ds/reference_styles.json"))
    a = ap.parse_args(argv)
    srv = None
    base = a.base
    if not base:
        s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()
        srv = subprocess.Popen([sys.executable, str(ROOT / "scripts/serve_gzip.py"), str(ROOT), str(port)], stdout=subprocess.DEVNULL)
        time.sleep(0.8)
        base = f"http://127.0.0.1:{port}"
    try:
        with tempfile.TemporaryDirectory() as d:
            js = Path(d) / "x.js"; js.write_text(JS, encoding="utf-8")
            env = dict(os.environ)
            if shutil.which("npm"):
                env["NODE_PATH"] = subprocess.run(["npm", "root", "-g"], capture_output=True, text=True).stdout.strip()
            r = subprocess.run(["node", str(js), base, json.dumps(SELECTORS), json.dumps(PROPS)], capture_output=True, text=True, env=env, timeout=180)
    finally:
        if srv:
            srv.terminate()
    if r.returncode:
        print(r.stderr[-1000:], file=sys.stderr)
        return 1
    data = json.loads(r.stdout.strip().splitlines()[-1])
    Path(a.out).write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"export_ref_styles: {sum(len(v) for v in data.values())} selector rows -> {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

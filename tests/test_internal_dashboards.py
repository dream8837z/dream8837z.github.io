"""H-05, H-06 public-tree gates (Vembit autopilot and mlops-hq are owner-frozen and excluded)."""
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LEAK = "/home/" + "dream8837"
sys.path.insert(0, str(ROOT / "scripts"))
import scrub_internal  # noqa: E402


def _public_files(exts=(".html", ".json")):
    for p in ROOT.rglob("*"):
        if p.suffix in exts and ".git" not in p.parts and "node_modules" not in p.parts:
            yield p


class TestInternalDashboards(unittest.TestCase):
    def test_noindex_and_titles(self):
        for rel, title in scrub_internal.DASHBOARDS.items():
            html = (ROOT / rel).read_text(encoding="utf-8")
            self.assertRegex(html, r'<meta name="robots" content="noindex,nofollow">', rel)
            self.assertIn(f"<title>{title}</title>", html, rel)

    def test_no_local_paths(self):
        hits = [str(p.relative_to(ROOT)) for p in _public_files() if LEAK in p.read_text(encoding="utf-8", errors="ignore")]
        self.assertEqual(hits, [])

    def test_scrub_idempotent(self):
        r = subprocess.run([sys.executable, str(ROOT / "scripts/scrub_internal.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_shopshorts_no_fake_data(self):
        html = (ROOT / "shopshorts-studio/index.html").read_text(encoding="utf-8")
        self.assertEqual(len([l for l in html.splitlines() if re.search(r"example|12,480", l, re.I)]), 0)
        self.assertIn("샘플 데이터", html)

    def test_shopshorts_arch_records_sourced_only(self):  # H-05: no unsourced figures in ARCH_RECORDS
        import json

        html = (ROOT / "shopshorts-studio/index.html").read_text(encoding="utf-8")
        for stale in ("2조 41억", "2032년", "2,700억", "8.4만", "9,200만", "191만", "106개"):
            self.assertNotIn(stale, html)
        line = next(l for l in html.splitlines() if l.startswith("const ARCH_RECORDS = "))
        recs = json.loads(line[len("const ARCH_RECORDS = "):].rstrip(";"))
        sources = json.loads((ROOT / "data/shopshorts_arch_sources.json").read_text(encoding="utf-8"))["topics"]
        self.assertEqual(len(recs), 2)
        num = re.compile(r"\d[\d,.]*\s*(?:조|억|만|천|원|년|㎡|m\b|미터|톤|개|명|%|층|배)")
        for a in recs:
            t = a["topic"]
            self.assertNotIn("cuts", t)
            src = sources[t["topic_id"]]
            for k, v in t.items():
                if k in ("total_budget", "target_year", "source"):
                    self.assertEqual(v, src[k])
                else:
                    self.assertIsNone(num.search(str(v)), f"{k}: {v}")
            self.assertTrue(a["render"]["video_rel"].startswith("../videos/"))  # public video URLs kept

    def test_shopshorts_sanitizer_arch_rule(self):
        sys.path.insert(0, str(ROOT / "scripts"))
        try:
            import sanitize_shopshorts_studio as s
        finally:
            sys.path.pop(0)
        topic = {"topic_id": "x", "short_name": "어느 지구 (3조 5억)", "title": "3조 원짜리 비밀",
                 "total_budget": "3조 5억 원", "target_year": "2040년", "area_size": "10만 ㎡",
                 "twist_fact": "공장 이전이 난제였습니다. 10만 명이 일합니다.", "cuts": [{"kpi_value": "5개"}]}
        self.assertEqual(s.clean_arch_topic(topic, {}), {"topic_id": "x", "short_name": "어느 지구",
                                                         "twist_fact": "공장 이전이 난제였습니다."})
        got = s.clean_arch_topic(topic, {"x": {"total_budget": "3조 원", "target_year": "2041년", "source": "시보"}})
        self.assertEqual((got["total_budget"], got["target_year"], got["source"]), ("3조 원", "2041년", "시보"))
        html = (ROOT / "shopshorts-studio/index.html").read_text(encoding="utf-8")
        self.assertEqual(s.sanitize(html), html)  # idempotent on the committed snapshot
        # D3: no leading <br/> (blank line) when twist_fact is empty; the old template is migrated.
        self.assertIn(s.ARCH_FACT_JS + "</div>", html)
        self.assertNotIn("`<br/>총 사업비", html)
        self.assertIn("${a.topic.twist_fact ? '<br/>' : ''}", s.ARCH_FACT_JS)
        self.assertIn(s.ARCH_FACT_JS + "</div>", s.sanitize("<body>" + s.ARCH_FACT_JS_V1 + "</div>"))

    def test_boring_dashboard_data_deferred(self):  # H-13
        import json

        d = ROOT / "boring-marketing-studio/dashboard"
        html = (d / "index.html").read_text(encoding="utf-8")
        self.assertNotRegex(html, r"const DATA\s*=\s*\{")
        self.assertIn("fetch('data.json'", html)
        self.assertGreaterEqual(html.count('class="table-wrap"'), 3)
        self.assertLessEqual(len(html.encode("utf-8")), 60 * 1024)  # 2.3 dashboard HTML budget (raw, gzip is smaller)
        data = json.loads((d / "data.json").read_text(encoding="utf-8"))
        for key in ("chapter_audit", "hooks", "pov_videos", "expert_scorecard"):
            self.assertIn(key, data)


if __name__ == "__main__":
    unittest.main()

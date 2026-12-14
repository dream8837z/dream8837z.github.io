"""H-08, H-25, H-09 pages, R-10, R-13, R-14, R-17: hub pages rendered by scripts/build_hub.py."""
import json
import os
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import build_hub  # noqa: E402

PAGES = ["index.html", "404.html", "about.html", "contact.html", "privacy.html"]
EMOJI = re.compile("[\U0001F300-\U0001FAFF☀-➿]")


def text_of(html: str, tag: str = "main") -> str:
    m = re.search(rf"<{tag}\b[^>]*>(.*)</{tag}>", html, re.S)
    body = re.sub(r"<script.*?</script>|<style.*?</style>", "", m.group(1) if m else "", flags=re.S)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", body)).strip()


class TestHubPages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = {p: (ROOT / p).read_text(encoding="utf-8") for p in PAGES}

    def test_committed_matches_render(self):
        r = subprocess.run([sys.executable, str(ROOT / "scripts/build_hub.py"), "--check"], capture_output=True, text=True,
                           env={**os.environ, "GA4_MEASUREMENT_ID": "", "AFF_LINK_HUB": "", "AFF_LINK_HUB_BOTTOM": "",
                                "NAVER_SITE_VERIFICATION": "", "DAUM_SITE_VERIFICATION": ""})
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_final_copy(self):
        idx = self.files["index.html"]
        self.assertIn("<title>생활 금융 계산기 모음 | 핀툴랩</title>", idx)
        self.assertIn("<h1 id=\"hub-h1\">예금 이자, 대출 상환액, 연봉 실수령액을 바로 계산해요</h1>", idx)
        self.assertIn('content="예금 이자, 대출 월 상환액, 연봉 실수령액을 바로 계산해요. 계산 기준일과 출처를 함께 보여 드려요."', idx)
        nf = self.files["404.html"]
        self.assertIn("<h1>페이지를 찾을 수 없어요</h1>", nf)
        self.assertIn("주소가 바뀌었을 수 있어요. 아래에서 계산기를 찾아보세요.", nf)
        self.assertIn('name="robots" content="noindex', nf)

    def test_footer_disclosure_exact(self):
        review_line = '<p class="ft-meta">계산 결과는 공공데이터 기준 추정치입니다. <a href="/about.html#disclaimer">면책 안내</a></p>'
        for p, h in self.files.items():
            foot = h.split("<footer", 1)[1]
            self.assertIn(review_line, foot, p)
            self.assertNotIn("제휴 링크 안내", h, p)
        saved = os.environ.get("MONETIZATION_MODE")
        os.environ["MONETIZATION_MODE"] = "monetize"
        try:
            m_idx = build_hub.render_all()["index.html"]
            m_line = '<p class="ft-meta">일부 링크는 제휴 링크이며 수수료를 받을 수 있습니다. <a href="/about.html#affiliate">자세히 보기</a></p>'
            self.assertIn(m_line, m_idx.split("<footer", 1)[1])
        finally:
            if saved is None:
                os.environ.pop("MONETIZATION_MODE", None)
            else:
                os.environ["MONETIZATION_MODE"] = saved

    def test_guide_data_and_limits(self):  # plan 4.4 (3): agency >= 1 and 'YYYY-MM-DD 기준' in these sections
        idx = self.files["index.html"]
        content = json.loads((ROOT / "data/hub_content.json").read_text(encoding="utf-8"))
        self.assertRegex(content["rates_date"], r"^\d{4}-\d{2}-\d{2}$")

        def sec(slug):
            return text_of(idx.split(f'id="sec-{slug}"', 1)[1].split("</section>", 1)[0], "details")

        salary = sec("salary-tax")
        self.assertIn(f'{content["rates_date"]} 기준', salary)
        self.assertRegex(salary, r"보건복지부|고용노동부|국세청")
        conv = sec("convert-tools")
        self.assertIn("국가기술표준원", conv)
        self.assertIn("법정계량단위", conv)
        self.assertIn(f'{content["data_date"]} 기준', conv)
        self.assertNotIn("{", salary + conv)

    def test_structure(self):
        for p, h in self.files.items():
            self.assertTrue(h.split("<body>", 1)[1].lstrip().startswith('<a class="skip-link" href="#main">'), p)
            self.assertIn('<main id="main"', h, p)
            self.assertNotRegex(h, r'\sstyle="', p)  # V3 inline style 0
            self.assertIsNone(EMOJI.search(text_of(h, "body")), p)
            self.assertNotRegex(h, r"<a\b[^>]*>(?:(?!</a>).)*<a\b", p)  # nested links 0
            self.assertEqual(len(re.findall(r'<link rel="stylesheet"', h)), 1, p)  # L-15
            self.assertNotIn("—", re.sub(r"<script.*?</script>", "", h, flags=re.S), p)
        self.assertGreaterEqual(len(text_of(self.files["index.html"])), 2500)
        self.assertEqual(self.files["index.html"].count('card--featured"'), 1)

    def test_404_links_absolute(self):
        hrefs = re.findall(r'href="([^"]+)"', self.files["404.html"])
        self.assertTrue(all(h.startswith(("/", "https://", "#")) for h in hrefs), hrefs)
        nav = json.loads((ROOT / "assets/ds/nav_links_ko.json").read_text(encoding="utf-8"))
        main = self.files["404.html"].split('<main', 1)[1]
        for n in nav:
            self.assertIn(f'href="{n["href"]}"', main)

    def test_no_ads_on_hub(self):  # R-10
        for p in PAGES:
            self.assertNotIn("adsbygoogle", self.files[p], p)
            self.assertNotIn("pagead2.googlesyndication.com", self.files[p], p)

    def test_affiliate_box(self):  # R-11 + V2 MONETIZATION_MODE gate
        idx = self.files["index.html"]
        self.assertNotIn('<aside class="aff-box', idx)
        self.assertNotIn("coupang.com", idx)
        saved = os.environ.get("MONETIZATION_MODE")
        os.environ["MONETIZATION_MODE"] = "monetize"
        try:
            m_idx = build_hub.render_all()["index.html"]
        finally:
            if saved is None:
                os.environ.pop("MONETIZATION_MODE", None)
            else:
                os.environ["MONETIZATION_MODE"] = saved
        box = m_idx.split('<aside class="aff-box', 1)[1].split("</aside>", 1)[0]
        self.assertLess(box.index("쿠팡 파트너스 활동의 일환"), box.index('class="btn btn-secondary"'))
        self.assertIn(">쿠팡에서 가계부·생활용품 보기</a>", box)
        self.assertNotIn("AF9272027", m_idx)
        for w in ("특가", "골드박스", "오늘의"):
            self.assertNotIn(w, m_idx)
        self.assertLess(m_idx.index('id="sec-guides"'), m_idx.index('<aside class="aff-box'))
        self.assertLess(m_idx.index('<aside class="aff-box'), m_idx.index('<footer'))

    def test_schema(self):  # R-14
        blocks = [json.loads(b) for b in re.findall(r'<script type="application/ld\+json">(.*?)</script>', self.files["index.html"])]
        types = {b["@type"] for b in blocks}
        self.assertEqual(types, {"WebSite", "Organization"})
        org = next(b for b in blocks if b["@type"] == "Organization")
        self.assertTrue(org["@id"].endswith("/#org"))
        for b in blocks:
            self.assertNotRegex(json.dumps(b, ensure_ascii=False), r"(?i)pseo|autopilot|microsaas|devtool")
        self.assertNotIn("FAQPage", self.files["index.html"])

    def test_ga4_only_with_env(self):  # R-13
        os.environ.pop("GA4_MEASUREMENT_ID", None)
        self.assertNotIn("googletagmanager", build_hub.render_all()["index.html"])
        os.environ["GA4_MEASUREMENT_ID"] = "G-TEST1234"
        try:
            h = build_hub.render_all()["index.html"]
        finally:
            del os.environ["GA4_MEASUREMENT_ID"]
        self.assertIn("gtag/js?id=G-TEST1234", h)
        self.assertIn("'consent','default'", h)
        self.assertLess(h.index("gtag/js"), h.index("</head>"))

    def test_verification_meta_env(self):  # R-17
        os.environ["DAUM_SITE_VERIFICATION"] = "abc123"
        try:
            h = build_hub.render_all()["index.html"]
        finally:
            del os.environ["DAUM_SITE_VERIFICATION"]
        self.assertIn('name="daum-site-verification" content="abc123"', h)
        self.assertNotIn("site-verification", self.files["404.html"])

    def test_verification_meta_absent_without_env(self):  # R-17, plan 10 default: no data -> no Naver meta
        saved = {k: os.environ.pop(k, None) for k in ("NAVER_SITE_VERIFICATION", "DAUM_SITE_VERIFICATION")}
        try:
            self.assertFalse((ROOT / "data/site_verification.json").exists())  # no file fallback
            rendered = build_hub.render_all()
            for p, h in rendered.items():
                self.assertEqual(h.count("site-verification"), 0, p)
            os.environ["NAVER_SITE_VERIFICATION"] = "nv123"
            self.assertIn('name="naver-site-verification" content="nv123"', build_hub.render_all()["index.html"])
        finally:
            os.environ.pop("NAVER_SITE_VERIFICATION", None)
            for k, v in saved.items():
                if v is not None:
                    os.environ[k] = v
        hub_pages = list(PAGES) + [str(p.relative_to(ROOT)) for p in (ROOT / "shortform-agency").rglob("*.html")]
        for p in hub_pages:  # committed output, built with no env
            self.assertEqual((ROOT / p).read_text(encoding="utf-8").count("site-verification"), 0, p)

    def test_about_eeat(self):  # H-09
        a = self.files["about.html"]
        for anchor in ("operator", "data", "review", "correction", "affiliate", "disclaimer"):
            self.assertIn(f'id="{anchor}"', a)
        self.assertIn("7일", a)
        self.assertIn("최종 검토일", a)


if __name__ == "__main__":
    unittest.main()

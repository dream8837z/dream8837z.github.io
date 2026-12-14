"""R-20 / H-11 / H-12: shortform blog gates and landing render (agency_engine.site_templates)."""
import datetime as dt
import re
import unittest
from collections import Counter

from agency_engine import site_templates as st


class TestBlogGates(unittest.TestCase):
    def test_blocked_phrases(self):
        self.assertTrue(any(p.startswith("blocked:") for p in st.blog_gate("시술 효과 보장 안내", "clinic")))
        self.assertTrue(any(p.startswith("blocked:") for p in st.blog_gate("승소 보장 상담", "lawyer")))
        self.assertEqual(st.blog_gate("상담 때 확인할 서류를 정리했습니다.", "lawyer"), [])

    def test_copy_rules_and_duplicates(self):
        self.assertTrue(any(p.startswith("K1") for p in st.blog_gate("무조건 이득인 촬영법", "local")))
        text = "동네 가게 숏폼은 대표 메뉴 장면을 먼저 보여 주고 찾아오는 길을 짧게 이어 붙입니다."
        self.assertIn("duplicate:J>=0.5", st.blog_gate(text, "local", previous=text))

    def test_matrix_is_4x4(self):  # H-11: 4 industries x 4 topics, every cell written
        m = st.ShortformSite().matrix
        cells = {(t["industry"], t["topic"]) for t in m["topics"] if t.get("sections")}
        self.assertEqual(len(m["topics"]), 16)
        self.assertEqual(cells, {(i, k) for i in m["industries"] for k in m["topic_keys"]})
        for t in m["topics"]:
            self.assertLessEqual(len(t["title"] + " | 숏폼랩"), 30, t["slug"])  # L-10
            self.assertLessEqual(len(t["description"]), 80, t["slug"])

    def test_cadence_one_or_two_per_week(self):  # R-20
        m = st.ShortformSite().matrix
        later = [t for t in m["topics"] if t["publish_on"] > m["updated"]]
        weeks = Counter(dt.date.fromisoformat(t["publish_on"]).isocalendar()[:2] for t in later)
        self.assertTrue(all(1 <= n <= 2 for n in weeks.values()), weeks)

    def test_schedule_gates_publication(self):
        site = st.ShortformSite()
        now = site.render_all("2026-12-03")
        self.assertNotIn("blog/clinic-script.html", now)
        self.assertIn("blog/clinic-script.html", site.render_all("2026-12-07"))
        self.assertEqual(sum(k.startswith("blog/") and k != "blog/index.html" and not k.startswith("blog/2026-")
                             for k in site.render_all("2099-01-01")), 16)
        self.assertIn("<lastmod>2026-12-07</lastmod>", site.render_all("2026-12-08")["sitemap.xml"])

    def test_matrix_articles_pass_and_are_distinct(self):
        site = st.ShortformSite()
        files = site.render_all("2099-01-01")  # every scheduled topic, R-20 gate runs inside render_all
        topics = site.published("2099-01-01")
        self.assertEqual(len(topics), 16)
        bodies = [re.sub(r"<[^>]+>", " ", files[f"blog/{t['slug']}.html"].split("<article", 1)[1].split("</article>", 1)[0]) for t in topics]
        for i in range(len(bodies)):
            for j in range(i + 1, len(bodies)):
                self.assertLess(st.jaccard(bodies[i], bodies[j]), 0.5)

    def test_legacy_and_public_pages_noindex_self_canonical(self):
        site = st.ShortformSite()
        files = site.render_all()
        html_rels = [rel for rel in files if rel.endswith(".html")]
        self.assertGreaterEqual(len(html_rels), 18)
        for rel in html_rels:
            h = files[rel]
            want_path = rel[:-len("index.html")] if rel.endswith("index.html") else rel
            self.assertIn('<meta name="robots" content="noindex, follow">', h, rel)
            self.assertIn(f'<link rel="canonical" href="{site.hub.origin}/shortform-agency/{want_path}">', h, rel)

    def test_output_stable(self):
        a = st.ShortformSite().render_all("2026-12-03")
        b = st.ShortformSite().render_all("2026-12-06")  # no topic scheduled in between
        self.assertEqual(a, b)


class TestLandingRender(unittest.TestCase):
    def test_empty_portfolio_hides_section(self):
        site = st.ShortformSite()
        site.portfolio = []
        h = site.landing()
        self.assertNotIn('id="portfolio"', h)
        self.assertEqual(h.count('class="sf-steps"'), 1)
        self.assertNotRegex(h, r"무인|에이전시|Studio Pro")
        self.assertIn("<title>병원·법률·로컬 숏폼 제작 대행 | 숏폼랩</title>", h)
        self.assertIn("촬영부터 납품까지, 대표님이 하실 일만 정리해 드립니다</h1>", h)
        self.assertNotIn("adsbygoogle", h)  # R-10

    def test_portfolio_renders_when_present(self):
        site = st.ShortformSite()
        site.portfolio = [{"title": "자체 제작 예시", "url": "https://example.org/v"}]
        self.assertIn('id="portfolio"', site.landing())

    def test_vertical_honorifics_only_in_vertical_sections(self):
        h = st.ShortformSite().landing()
        outside = re.sub(r'<section class="sf-vert" data-vertical=.*?</section>', "", h, flags=re.S)
        for hon in ("원장님", "변호사님", "사장님", "강사님"):
            self.assertNotIn(hon, outside)



class TestPrePublishHtml(unittest.TestCase):  # H-22: HTML check before anything is written
    GOOD = ('<!doctype html><html lang="ko"><head><title>t</title><meta name="description" content="d">'
            '<link rel="canonical" href="https://dream8837z.github.io/x/"></head><body><h1>제목</h1><p>본문</body></html>')

    def test_good_page_passes(self):
        self.assertEqual(st.html_problems(self.GOOD), [])

    def test_each_defect_is_reported(self):
        cases = {
            "unclosed <div>": self.GOOD.replace("<h1>", "<div><h1>"),
            "h1 count 2": self.GOOD.replace("<p>", "<h1>둘</h1><p>"),
            "nested <a>": self.GOOD.replace("<p>본문", '<p><a href="/a">x<a href="/b">y</a></a>'),
            "canonical missing": self.GOOD.replace('<link rel="canonical" href="https://dream8837z.github.io/x/">', ""),
            "template leftovers": self.GOOD.replace("본문", "가격 {price} 원"),
            "meta description": self.GOOD.replace('<meta name="description" content="d">', ""),
            "missing doctype": self.GOOD.replace("<!doctype html>", ""),
        }
        for want, html in cases.items():
            probs = " | ".join(st.html_problems(html))
            self.assertIn(want, probs, want)

    def test_noindex_needs_no_canonical(self):
        html = self.GOOD.replace('<link rel="canonical" href="https://dream8837z.github.io/x/">',
                                 '<meta name="robots" content="noindex,follow">')
        self.assertEqual(st.html_problems(html), [])

    def test_rendered_site_passes_and_bad_page_blocks_publish(self):
        site = st.ShortformSite()
        out = site.render_all("2026-12-03")
        for rel, text in out.items():
            self.assertEqual(st.xml_problems(text) if rel.endswith(".xml") else st.html_problems(text), [], rel)
        orig = site.blog_index
        site.blog_index = lambda cutoff="": orig(cutoff).replace("</main>", "", 1)
        with self.assertRaises(ValueError):
            site.render_all("2026-12-03")


if __name__ == "__main__":
    unittest.main()

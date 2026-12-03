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

    def test_legacy_posts_canonical_to_guide(self):
        site = st.ShortformSite()
        files = site.render_all()
        for old, slug in site.matrix["legacy_posts"].items():
            if old.startswith("_"):
                continue
            h = files[f"blog/{old}.html"]
            self.assertIn(f'<link rel="canonical" href="{site.hub.origin}/shortform-agency/blog/{slug}.html">', h)
            self.assertNotIn("noindex", h)  # R-01: never noindex together with a foreign canonical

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


if __name__ == "__main__":
    unittest.main()

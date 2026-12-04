"""Plan 5.1 / H-08: hub h2 = 7 nav_label in order + '다른 서비스', service card titles = plan 4.3 set."""
import json
import re
import unittest
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class Collect(HTMLParser):
    """Collects the text of every <h2> inside <main>."""

    def __init__(self):
        super().__init__()
        self.h2, self.in_main, self._buf = [], 0, None

    def handle_starttag(self, tag, attrs):
        if tag == "main":
            self.in_main += 1
        if tag == "h2" and self.in_main:
            self._buf = []

    def handle_endtag(self, tag):
        if tag == "main":
            self.in_main -= 1
        if tag == "h2" and self._buf is not None:
            self.h2.append("".join(self._buf).strip())
            self._buf = None

    def handle_data(self, data):
        if self._buf is not None:
            self._buf.append(data)


class TestHubTaxonomy(unittest.TestCase):
    def setUp(self):
        self.nav = json.loads((ROOT / "assets/ds/nav_links_ko.json").read_text(encoding="utf-8"))
        self.html = (ROOT / "index.html").read_text(encoding="utf-8")
        self.c = Collect()
        self.c.feed(self.html)

    def test_h2_order(self):
        self.assertEqual(len(self.c.h2), 8, self.c.h2)
        self.assertEqual(self.c.h2[:7], [n["nav_label"] for n in self.nav])
        self.assertEqual(self.c.h2[7], "다른 서비스")

    def test_service_cards(self):
        svc = self.html.split('id="sec-services"', 1)[1].split("</section>", 1)[0]
        titles = set(re.sub(r"<[^>]+>|\(새 창\)", "", t).strip() for t in re.findall(r'class="card__title"[^>]*>(.*?)</span>(?=<span class="card__desc")', svc))
        self.assertEqual(titles, {"WealthStack", "ToolForge", "숏폼랩", "KAIRA 습관 기록"})
        self.assertEqual(len(re.findall(r'class="card__title"[^>]*lang="en"', svc)), 2)
        self.assertIn('>외부 서비스<', svc)

    def test_header_nav_labels(self):
        nav = self.html.split('class="ygg-nav"', 1)[1].split("</nav>", 1)[0]
        self.assertEqual(re.findall(r">([^<>]+)</a>", nav), [n["nav_label"] for n in self.nav])
        for n in self.nav:
            self.assertIn(f'href="{n["href"]}"', nav)


if __name__ == "__main__":
    unittest.main()

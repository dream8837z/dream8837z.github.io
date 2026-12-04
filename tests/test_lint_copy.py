"""Plan 4.1 lint_copy self-test: >= 12 positive and >= 12 negative examples."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import lint_copy as lc  # noqa: E402

POSITIVE = [
    ("K1", "무조건 이득"),
    ("K2", "연 5% 확정 이자"),
    ("K3", "원금 보장 고수익"),
    ("K4", "100% 당첨 전략"),
    ("K5", "실시간 금리 비교"),
    ("K6", "숏폼 무인 제작"),
    ("K6", "무인 제작 에이전시"),
    ("K6", "AI가 자동으로 만든 리포트"),
    ("K6", "Autopilot 대시보드"),
    ("K7", "505종"),
    ("K7", "99.1/100"),
    ("E1", "ToolForge Pro"),
    ("E1", "Vibe-Coded tools"),
    ("K1", "아직도 손으로 계산하세요"),
]
NEGATIVE = [
    "당첨자 확정일",
    "보험 보장 내용",
    "LTV 100%는 불가",
    "자동이체 날짜 계산",
    "무인도 여행 경비",
    "/pseo-revenue-autopilot/",
    "https://dream8837z.github.io/pseo-revenue-autopilot/deposit/",
    "ROAS 3배(예시 가정)",
    "Product",
    "Prompt",
    "예금 이자를 바로 계산해요",
    "이자소득세 15.4%를 뺀 세후 금액",
    "출처 비율 100% 입력",
]


class TestLintCopy(unittest.TestCase):
    def test_positive(self):
        self.assertGreaterEqual(len(POSITIVE), 12)
        for rule, text in POSITIVE:
            rules = {r for r, _ in lc.lint_text(text)}
            self.assertIn(rule, rules, text)

    def test_negative(self):
        self.assertGreaterEqual(len(NEGATIVE), 12)
        for text in NEGATIVE:
            self.assertEqual(lc.lint_text(text), [], text)

    def test_k5_data_live_excluded(self):
        html = '<html lang="ko"><body><span data-live="true">실시간 시세</span><p>실시간 금리</p></body></html>'
        hits = [r for _, r, _ in lc.lint_html("x.html", html)]
        self.assertEqual(hits.count("K5"), 1)

    def test_href_src_ignored(self):
        html = '<html lang="ko"><body><a href="/pseo-revenue-autopilot/">계산기 홈</a><img src="autopilot.png" alt=""></body></html>'
        self.assertEqual(lc.lint_html("x.html", html), [])

    def test_title_length_and_emdash(self):
        html = '<html lang="ko"><head><title>아주 긴 제목 ' + "가" * 30 + "</title></head><body><h2>제목 — 부제</h2></body></html>"
        rules = [r for _, r, _ in lc.lint_html("x.html", html)]
        self.assertGreaterEqual(rules.count("F1"), 2)

    def test_emoji_in_chrome(self):
        html = '<html lang="ko"><body><nav><a href="/">홈 \U0001F680</a></nav></body></html>'
        self.assertIn("F1", [r for _, r, _ in lc.lint_html("x.html", html)])

    def test_f2_sla_requires_ref(self):
        html = '<html lang="ko"><body><p>48시간 안에 납품</p><p data-sla-ref="delivery">48시간</p></body></html>'
        hits = [r for _, r, _ in lc.lint_html("shortform-agency/index.html", html)]
        self.assertEqual(hits.count("F2"), 1)

    def test_cards_lengths(self):
        html = ('<html lang="ko"><body><div class="card-grid--compact"><a class="card" aria-labelledby="c-t" aria-describedby="c-d">'
                '<span id="c-t">아주아주아주긴카드제목입니다</span><span id="c-d">설명</span>'
                '<span class="tag">a</span><span class="tag">b</span></a></div></body></html>')
        rules = [w for _, r, w in lc.lint_html("x.html", html, cards=True) if r == "L09"]
        self.assertEqual(len(rules), 2)

    def test_allow_requires_reason_and_cli_exit(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "p.html"
            f.write_text('<html lang="ko"><body><p>무조건 이득</p></body></html>', encoding="utf-8")
            allow = Path(d) / "allow.txt"
            allow.write_text("p.html:K1:\n", encoding="utf-8")  # empty reason -> invalid
            r = subprocess.run([sys.executable, str(ROOT / "scripts/lint_copy.py"), "--allow", str(allow), str(f)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 1)
            self.assertRegex(r.stdout, r"p\.html:1:K1:무조건")
            allow.write_text("p.html:K1:test fixture\n", encoding="utf-8")
            r = subprocess.run([sys.executable, str(ROOT / "scripts/lint_copy.py"), "--allow", str(allow), str(f)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout)

    def test_f2_only_under_shortform_agency_dir(self):
        html = '<html lang="ko"><body><p>48시간 안에 납품</p></body></html>'
        self.assertNotIn("F2", [r for _, r, _ in lc.lint_html("autopilot/shortform-agency-autopilot/x.html", html)])
        self.assertIn("F2", [r for _, r, _ in lc.lint_html("site/shortform-agency/blog/x.html", html)])

    def test_allow_never_covers_title(self):  # plan 4.1: titles stay lint targets on allow-listed pages
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "dash.html"
            f.write_text('<html lang="ko"><head><title>무인 관제 대시보드</title></head><body><p>무조건 이득</p></body></html>',
                         encoding="utf-8")
            allow = Path(d) / "allow.txt"
            allow.write_text("dash.html:*:internal dashboard fixture\n", encoding="utf-8")
            r = subprocess.run([sys.executable, str(ROOT / "scripts/lint_copy.py"), "--allow", str(allow), str(f)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 1)
            self.assertRegex(r.stdout, r"dash\.html:1:K6:무인")
            self.assertNotIn("K1", r.stdout)  # body hit stays allowed
            allow.write_text("dash.html:FROZEN:owner-frozen fixture\n", encoding="utf-8")
            r = subprocess.run([sys.executable, str(ROOT / "scripts/lint_copy.py"), "--allow", str(allow), str(f)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout)

    def test_repo_allow_list_scope(self):  # plan 4.1: only internal dashboards and the kaira mirror
        globs = [g for g, _ in lc.load_allow(ROOT / "scripts/lint_copy_allow.txt")]
        self.assertFalse(any(g.startswith("autopilot") for g in globs), globs)
        r = subprocess.run([sys.executable, str(ROOT / "scripts/lint_copy.py"), str(ROOT)], capture_output=True, text=True, cwd=ROOT)
        self.assertEqual(r.returncode, 0, r.stdout[-3000:])

    def test_guides(self):
        body = "정기예금에 넣을지 고민될 때는 두 계산기를 같은 금액으로 돌려 보세요. " * 10
        html = f'<html lang="ko"><body><section data-guide><p>{body}</p></section><section data-guide><p>{body}</p></section></body></html>'
        rules = [w for _, r, w in lc.lint_html("x.html", html, guides=True) if r == "F3"]
        self.assertTrue(any("5-gram" in w for w in rules))


if __name__ == "__main__":
    unittest.main()

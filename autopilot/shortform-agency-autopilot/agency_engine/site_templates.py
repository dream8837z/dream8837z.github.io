"""Shortform landing, lead magnets and blog rendered with the shared hub template layer (plan H-11, H-12, 3.3, 4.3).

Header, footer, theme and stylesheet come from the repository's `scripts/build_hub.py` so the shortform pages stay
identical to the hub chrome; only the accent tokens (plan 3.4 shortform row) are overridden here.

CLI (no network, no side effects beyond writing HTML):
    DRY_RUN=true python -m agency_engine.site_templates --publish-root <repo root>
"""
from __future__ import annotations

import argparse
import html
import json
import os
import re
import sys
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional

ENGINE_DIR = Path(__file__).resolve().parent
REPO_ROOT = ENGINE_DIR.parents[2]
DATA_DIR = ENGINE_DIR / "data"
SITE_DIR = "shortform-agency"
PUBLIC_PATH = "/shortform-agency/"
E = html.escape

ACCENT_STYLE = ('<style>:root{--accent:#b93d0b;--accent-ink:#ffffff;--accent-weak:#fdece3}'
                '@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){--accent:#fb923c;--accent-ink:#0b1020;--accent-weak:#2b190d}}'
                ':root[data-theme="dark"]{--accent:#fb923c;--accent-ink:#0b1020;--accent-weak:#2b190d}'
                '.sf-steps{margin:0;padding-left:var(--s5)}.sf-steps li{margin-bottom:var(--s3)}'
                '.sf-sec{margin-top:var(--s7)}.sf-sec>h2{margin:0 0 var(--s4)}'
                '.sf-vert{padding:var(--s4);border:1px solid var(--border-input);border-radius:var(--radius);background:var(--surface)}'
                '.sf-vert h3{margin:0 0 var(--s2)}.sf-vert p{margin:0 0 var(--s2)}'
                '.sf-cta{display:flex;flex-wrap:wrap;gap:var(--s2);margin-top:var(--s4)}'
                '.sf-faq details{border-bottom:1px solid var(--border)}'
                '.sf-faq summary{display:flex;align-items:center;min-height:44px;font-weight:600;cursor:pointer}'
                '.sf-faq p{margin:0 0 var(--s3);color:var(--text-2)}'
                '.sf-article h2{margin:var(--s6) 0 var(--s3)}.sf-list{margin:0;padding:0;list-style:none}'
                '.sf-list li{border-bottom:1px solid var(--border)}.sf-list a{display:flex;align-items:center;min-height:44px}'
                '.sf-check li{margin-bottom:var(--s2)}.sf-link{display:inline-flex;align-items:center;min-height:44px}@media (min-width:1080px){.sf-verts{grid-template-columns:1fr 1fr}}</style>')
OPERATOR_NOTE = "숏폼랩 운영: 핀툴랩"
CONTACT_ADDR = "dream8837z@gmail.com"  # F-09: same address as the mailto links, shown as text too
CONTACT_MAIL = f"mailto:{CONTACT_ADDR}?subject=%EC%88%8F%ED%8F%BC%20%EC%A0%9C%EC%9E%91%20%EB%AC%B8%EC%9D%98"
LEAD_SCRIPT = ("<script>document.addEventListener('click',function(e){var a=e.target.closest&&e.target.closest('[data-cta]');"
               "if(!a||typeof gtag!=='function')return;gtag('event','cta_click',{cta:a.getAttribute('data-cta')});"
               "if(a.getAttribute('data-lead'))gtag('event','generate_lead',{source:'shortform-agency',channel:a.getAttribute('data-lead')});});</script>")

VERTICALS = [
    ("clinic", "병원·클리닉", "원장님",
     "원장님이 진료실에서 자주 받는 질문 하나를 골라 설명하는 영상으로 만듭니다. 치료 효과를 약속하거나 다른 병원과 비교하는 표현은 대본 단계에서 빼고, 게시 전 의료광고 심의 대상인지 확인하는 순서를 함께 안내합니다."),
    ("lawyer", "법률·세무", "변호사님",
     "변호사님과 세무사님이 상담에서 반복해 설명하는 내용을 일반 정보 영상으로 바꿉니다. 결과를 약속하지 않고, 조항과 판례 근거는 자막에 남겨 광고 규정 안에서 신뢰를 쌓도록 구성합니다."),
    ("local", "로컬 매장", "사장님",
     "사장님이 휴대폰으로 찍은 대표 메뉴와 매장 모습을 받아 자막과 편집을 맡습니다. 메뉴 이름, 실제 판매가, 찾아오는 길이 한 번에 보이도록 장면 순서를 정리합니다."),
    ("instructor", "교육·강의", "강사님",
     "강사님의 수업에서 수강생이 가장 자주 틀리는 개념 하나를 짧은 영상으로 만듭니다. 설명란에는 무료 강의 신청 링크 하나만 두어 문의 경로를 단순하게 유지합니다."),
]

MAGNETS = {
    "clinic": ("병원 숏폼 촬영 전 점검표", [
        "환자가 실제로 묻는 질문 하나를 영상 주제로 정했나요",
        "치료 효과를 단정하거나 다른 병원과 비교하는 문장을 뺐나요",
        "환자 얼굴, 차트, 후기 화면이 영상에 나오지 않나요",
        "회복 과정과 주의할 점을 장점과 같은 비중으로 말하나요",
        "게시할 매체가 의료광고 자율심의 대상인지 확인했나요",
    ]),
    "lawyer": ("법률 숏폼 촬영 전 점검표", [
        "승소나 결과를 약속하는 표현을 뺐나요",
        "사건 당사자를 알아볼 수 있는 정보를 모두 지웠나요",
        "인용한 법 조항과 판례 번호를 자막에 적었나요",
        "전문분야 등록 없이 '전문'이라는 말을 쓰지 않았나요",
        "소속 지방변호사회의 광고 안내를 확인했나요",
    ]),
    "instructor": ("강의 숏폼 촬영 전 점검표", [
        "영상 하나에 개념 하나만 담았나요",
        "수강생이 틀리는 이유와 바로잡는 방법을 순서대로 말하나요",
        "설명란과 고정 댓글에 신청 링크를 하나만 두었나요",
        "판서나 수업 화면을 짧게 넣을 준비가 됐나요",
        "얼굴이 밝게 보이는 자리에서 세로로 촬영하나요",
    ]),
    "local": ("매장 숏폼 촬영 전 점검표", [
        "첫 장면에 대표 메뉴나 상품이 화면을 채우나요",
        "가격은 촬영 당일 실제 판매가로 적었나요",
        "간판, 근처 큰길, 입구가 차례로 나오나요",
        "영업시간과 휴무일을 마지막 장면과 설명란에 같게 적었나요",
        "매주 이어 갈 소재를 두세 가지 정해 두었나요",
    ]),
}

# R-20 gates: phrases blocked by medical-ad (의료법 제56조) and lawyer-ad rules, plus the shared copy linter.
BLOCKED = {
    "clinic": ["효과 보장", "부작용 없", "완치", "최고의", "1위", "100% 만족", "전후 사진", "비포 애프터"],
    "lawyer": ["승소 보장", "무조건 승소", "승소율", "최고의 변호사", "100% 해결"],
    "instructor": ["합격 보장", "100% 합격"],
    "local": ["최저가 보장"],
}


def _hub_module():
    scripts = REPO_ROOT / "scripts"
    if str(scripts) not in sys.path:
        sys.path.insert(0, str(scripts))
    import build_hub  # type: ignore

    return build_hub


def _lint_module():
    _hub_module()
    import lint_copy  # type: ignore

    return lint_copy


def load_json(path: Path, default: Any) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def _grams(text: str, n: int = 5) -> set:
    t = re.sub(r"\s+", "", text)
    return {t[i:i + n] for i in range(max(0, len(t) - n + 1))}


def jaccard(a: str, b: str) -> float:
    x, y = _grams(a), _grams(b)
    return len(x & y) / len(x | y) if x | y else 0.0


def blog_gate(text: str, industry: str, previous: Optional[str] = None) -> List[str]:
    """R-20: blocked phrases, shared copy rules, 5-gram J < 0.5 against the previous post. Empty list = pass."""
    problems = [f"blocked:{w}" for w in BLOCKED.get(industry, []) if w in text]
    lc = _lint_module()
    problems += [f"{rule}:{word}" for rule, word in lc.lint_text(text)]
    if previous is not None and jaccard(text, previous) >= 0.5:
        problems.append("duplicate:J>=0.5")
    return problems


VOID_TAGS = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr", "path",
             "circle", "rect", "line", "polyline", "polygon", "use"}
OPTIONAL_END = {"p", "li", "dt", "dd", "tr", "td", "th", "option", "thead", "tbody", "tfoot"}
LEFTOVER = re.compile(r"\{\{|\}\}|\{[a-z_]+\}|\bNone\b|\bundefined\b|\bNaN\b|\[object Object\]")


class _HtmlCheck(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack: List[str] = []
        self.problems: List[str] = []
        self.h1 = 0
        self.title = ""
        self.in_title = False
        self.skip = 0
        self.meta: Dict[str, str] = {}
        self.canonical = False
        self.lang = ""
        self.text: List[str] = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "html":
            self.lang = a.get("lang") or ""
        if tag == "a" and "a" in self.stack:
            self.problems.append("nested <a>")
        if tag == "h1":
            self.h1 += 1
        if tag == "title":
            self.in_title = True
        if tag in ("script", "style"):
            self.skip += 1
        if tag == "meta" and a.get("name"):
            self.meta[a["name"]] = a.get("content") or ""
        if tag == "link" and a.get("rel") == "canonical" and a.get("href", "").startswith("https://"):
            self.canonical = True
        if tag not in VOID_TAGS:
            self.stack.append(tag)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID_TAGS and self.stack and self.stack[-1] == tag:
            self.stack.pop()

    def handle_endtag(self, tag):
        if tag in VOID_TAGS:
            return
        if tag == "title":
            self.in_title = False
        if tag in ("script", "style"):
            self.skip = max(0, self.skip - 1)
        if tag not in self.stack:
            self.problems.append(f"stray </{tag}>")
            return
        while self.stack:
            top = self.stack.pop()
            if top == tag:
                break
            if top not in OPTIONAL_END:
                self.problems.append(f"unclosed <{top}> before </{tag}>")

    def handle_data(self, data):
        if self.in_title:
            self.title += data
        elif not self.skip:
            self.text.append(data)


def html_problems(text: str) -> List[str]:
    """H-22 pre-publish HTML check: structure, head essentials, no template leftovers. Empty list = publishable."""
    c = _HtmlCheck()
    c.feed(text)
    c.close()
    problems = list(c.problems)
    if not text.lstrip().lower().startswith("<!doctype html>"):
        problems.append("missing doctype")
    problems += [f"unclosed <{t}>" for t in c.stack if t not in OPTIONAL_END]
    if not c.lang:
        problems.append("html lang missing")
    if not c.title.strip():
        problems.append("empty title")
    if c.h1 != 1:
        problems.append(f"h1 count {c.h1}")
    if not c.meta.get("description", "").strip():
        problems.append("meta description missing")
    if not c.canonical and "noindex" not in c.meta.get("robots", ""):
        problems.append("canonical missing on indexable page")
    left = LEFTOVER.findall(" ".join(c.text) + " " + c.title)
    if left:
        problems.append(f"template leftovers {sorted(set(left))[:3]}")
    return problems


def xml_problems(text: str) -> List[str]:
    try:
        ET.fromstring(text.encode("utf-8"))
    except ET.ParseError as exc:
        return [f"xml: {exc}"]
    return []


class ShortformSite:
    def __init__(self, repo_root: Path = REPO_ROOT):
        bh = _hub_module()
        self.bh = bh
        self.hub = bh.Hub(bh.load("data/hub_content.json"), bh.load("assets/ds/nav_links_ko.json"))
        self.repo_root = repo_root
        self.matrix = load_json(DATA_DIR / "topic_matrix.json", {"industries": {}, "topics": [], "legacy_posts": {}})
        self.sla = load_json(DATA_DIR / "sla.json", {"items": []})
        self.portfolio = load_json(DATA_DIR / "portfolio.json", [])

    # -- helpers -----------------------------------------------------------------------------------------------
    def _page(self, title: str, desc: str, path: str, body: str, noindex: bool = True, jsonld: Optional[list] = None,
              og_type: str = "website", canonical: Optional[str] = None) -> str:
        head = self.hub.head(title, desc, path, noindex=True, jsonld=jsonld, extra_head=ACCENT_STYLE, og_type=og_type)
        canon_url = f"{self.hub.origin}{path}"
        head = re.sub(r'<meta name="robots" content="[^"]*">', '<meta name="robots" content="noindex, follow">', head, count=1)
        if '<link rel="canonical"' not in head:
            head = head.replace("</head>", f'<link rel="canonical" href="{E(canon_url)}">\n</head>', 1)
        return self.hub.page(head, body, footer_note=OPERATOR_NOTE, scripts=LEAD_SCRIPT)

    def _crumb(self, items: List[tuple]) -> str:
        li = "".join(f'<li><a href="{E(h)}" data-hit>{E(t)}</a></li>' for t, h in items[:-1])
        li += f'<li aria-current="page">{E(items[-1][0])}</li>'
        up_t, up_h = items[-2]
        return (f'<nav class="ygg-breadcrumb" aria-label="현재 위치"><ol>{li}</ol>'
                f'<a class="bc-mobile" href="{E(up_h)}" data-hit>&lsaquo; {E(up_t)}</a></nav>')

    def published(self, cutoff: str = "") -> List[Dict[str, Any]]:
        """H-11: topics with a body whose publish_on is on or before cutoff (default: matrix `updated`), oldest first."""
        cutoff = cutoff or self.matrix.get("updated") or ""
        topics = [t for t in self.matrix.get("topics", []) if t.get("sections") and t.get("publish_on", "") <= cutoff]
        return sorted(topics, key=lambda t: t.get("publish_on", ""))

    def topic_url(self, slug: str) -> str:
        return f"{PUBLIC_PATH}blog/{slug}.html"

    # -- landing (H-12) ----------------------------------------------------------------------------------------
    def landing(self, cutoff: str = "") -> str:
        verts = "".join(
            f'<section class="sf-vert" data-vertical="{k}" aria-labelledby="v-{k}"><h3 id="v-{k}">{E(label)}</h3>'
            f'<p>{E(text)}</p><p><a class="sf-link" href="magnets/{k}-hooks-kit.html">{E(MAGNETS[k][0])} 보기</a></p></section>'
            for k, label, _hon, text in VERTICALS)
        portfolio = ""
        if self.portfolio:
            items = "".join(f'<li><a href="{E(p["url"])}">{E(p["title"])}</a></li>' for p in self.portfolio if p.get("url"))
            portfolio = (f'<section class="sf-sec" id="portfolio" aria-labelledby="pf-h"><h2 id="pf-h">제작 사례</h2>'
                         f'<ul class="sf-list">{items}</ul></section>')
        guides = "".join(f'<li><a href="{E(self.topic_url(t["slug"]))}">{E(t["title"])}</a></li>'
                         for t in self.published(cutoff)[-4:])
        body = f"""<main id="main" class="wrap">
{self._crumb([("핀툴랩", "/"), ("숏폼랩", PUBLIC_PATH)])}
<section class="hero" aria-labelledby="sf-h1">
<h1 id="sf-h1">촬영부터 납품까지, 대표님이 하실 일만 정리해 드립니다</h1>
<p class="hero__sub">숏폼랩은 병원, 법률 사무소, 동네 가게의 짧은 세로 영상을 기획하고 편집합니다. 대표님은 휴대폰으로 촬영만 하시면 대본, 자막, 편집, 업로드 문구는 저희가 준비합니다.</p>
<div class="sf-cta"><a class="btn btn-primary" href="{CONTACT_MAIL}" data-cta="hero_mail" data-lead="email">이메일로 제작 상담하기</a><a class="btn btn-secondary" href="#process" data-cta="hero_process">진행 과정 보기</a></div>
<p class="sf-mail">메일 앱이 열리지 않으면 <strong>{CONTACT_ADDR}</strong>으로 보내 주셔도 됩니다.</p>
</section>
<section class="sf-sec" id="process" aria-labelledby="pr-h"><h2 id="pr-h">진행 과정</h2>
<ol class="sf-steps">
<li><strong>상담</strong>: 업종, 알리고 싶은 내용, 올릴 채널을 듣고 주제 후보를 정리합니다.</li>
<li><strong>대본</strong>: 주제마다 첫 문장과 장면 순서를 담은 대본 초안을 드립니다.</li>
<li><strong>촬영</strong>: 대표님이 휴대폰으로 세로 촬영해 보내 주시면 됩니다. 촬영 요령은 점검표로 안내합니다.</li>
<li><strong>편집</strong>: 군더더기를 덜어 내고 자막, 음량, 화면 비율을 맞춥니다.</li>
<li><strong>검수와 납품</strong>: 수정 요청을 반영한 최종 영상과 자막 파일, 편집 원본, 업로드용 제목과 설명 초안을 함께 드립니다.</li>
</ol></section>
<section class="sf-sec" aria-labelledby="vt-h"><h2 id="vt-h">업종별 진행 방식</h2>
<div class="card-grid sf-verts">{verts}</div></section>
{portfolio}
<section class="sf-sec" aria-labelledby="gd-h"><h2 id="gd-h">업종별 가이드</h2>
<ul class="sf-list">{guides}</ul>
<p><a class="sf-link" href="blog/">가이드 전체 보기</a></p></section>
<section class="sf-sec sf-faq" aria-labelledby="fq-h"><h2 id="fq-h">자주 묻는 질문</h2>
<details><summary>촬영 장비가 따로 필요한가요?</summary><p>최근 휴대폰이면 충분합니다. 조용한 공간과 밝은 창가 자리만 준비해 주세요.</p></details>
<details><summary>비용과 일정은 어떻게 정하나요?</summary><p>업종, 영상 길이, 월 제작 분량에 따라 달라서 상담 후 견적과 일정을 함께 안내합니다.</p></details>
<details><summary>광고 규정 검토도 해 주나요?</summary><p>대본 단계에서 업종별로 문제가 될 수 있는 표현을 덜어 냅니다. 최종 심의와 게시 판단은 대표님 쪽에서 해당 기관 안내를 확인해 주셔야 합니다.</p></details>
</section>
<section class="sf-sec" id="order" aria-labelledby="od-h"><h2 id="od-h">제작 상담</h2>
<p>업종, 올릴 채널, 알리고 싶은 내용을 이메일로 보내 주시면 진행 방식과 견적을 안내해 드립니다.</p>
<div class="sf-cta"><a class="btn btn-secondary" href="{CONTACT_MAIL}" data-cta="order_mail" data-lead="email">이메일 보내기</a></div>
<p class="sf-mail">이메일 주소: <strong>{CONTACT_ADDR}</strong></p>
</section>
</main>"""
        org = {"@context": "https://schema.org", "@type": "Service", "name": "숏폼랩 숏폼 제작 대행",
               "serviceType": "숏폼 영상 기획·편집", "areaServed": "KR",
               "provider": {"@id": self.hub.origin + "/#org"}, "url": self.hub.origin + PUBLIC_PATH}
        return self._page("병원·법률·로컬 숏폼 제작 대행 | 숏폼랩",
                          "병원, 법률 사무소, 동네 가게의 세로 영상을 기획하고 편집해요. 촬영만 하시면 나머지는 숏폼랩이 준비합니다.",
                          PUBLIC_PATH, body, jsonld=[org])

    # -- magnets -----------------------------------------------------------------------------------------------
    def magnet(self, key: str) -> str:
        title, items = MAGNETS[key]
        label = next(v[1] for v in VERTICALS if v[0] == key)
        li = "".join(f"<li>{E(x)}</li>" for x in items)
        body = f"""<main id="main" class="wrap page">
{self._crumb([("핀툴랩", "/"), ("숏폼랩", PUBLIC_PATH), (title, "")])}
<h1>{E(title)}</h1>
<section data-vertical="{key}" aria-label="{E(label)}">
<p class="lead">{E(label)} 숏폼을 찍기 전에 아래 항목을 하나씩 확인해 보세요. 인쇄해서 촬영 자리 옆에 두셔도 좋습니다.</p>
<ol class="sf-check">{li}</ol>
</section>
<div class="sf-cta"><a class="btn btn-secondary" href="../#order" data-cta="magnet_{key}">제작 상담 안내 보기</a></div>
</main>"""
        return self._page(f"{title} | 숏폼랩", f"{label} 숏폼 촬영 전에 확인할 항목을 정리한 점검표입니다.",
                          f"{PUBLIC_PATH}magnets/{key}-hooks-kit.html", body)

    # -- blog (H-11) -------------------------------------------------------------------------------------------
    def article(self, t: Dict[str, Any]) -> str:
        ind = self.matrix["industries"].get(t["industry"], {"label": ""})
        secs = "".join(f"<h2>{E(h)}</h2><p>{E(p)}</p>" for h, p in t["sections"])
        url = self.hub.origin + self.topic_url(t["slug"])
        body = f"""<main id="main" class="wrap page">
{self._crumb([("핀툴랩", "/"), ("숏폼랩", PUBLIC_PATH), ("가이드", PUBLIC_PATH + "blog/"), (t["title"], "")])}
<article class="sf-article" data-vertical="{E(t["industry"])}">
<h1>{E(t["title"])}</h1>
<p class="lead">{E(t["description"])}</p>
{secs}
<p class="review-note">분류: {E(ind["label"])} · 작성: 숏폼랩 편집팀</p>
</article>
<div class="sf-cta"><a class="btn btn-secondary" href="../#order" data-cta="blog_{E(t["slug"])}">제작 상담 안내 보기</a></div>
</main>"""
        art = {"@context": "https://schema.org", "@type": "Article", "headline": t["title"], "inLanguage": "ko",
               "author": {"@id": self.hub.origin + "/#org"}, "publisher": {"@id": self.hub.origin + "/#org"},
               "mainEntityOfPage": url}
        return self._page(f"{t['title']} | 숏폼랩", t["description"], self.topic_url(t["slug"]), body, jsonld=[art],
                          og_type="article")

    def legacy(self, old_slug: str, topic: Dict[str, Any]) -> str:
        target = self.topic_url(topic["slug"])
        body = f"""<main id="main" class="wrap page">
<h1>이 글은 새 가이드로 옮겼어요</h1>
<p class="lead">같은 업종의 내용을 한 편으로 묶어 고쳐 썼습니다.</p>
<p><a class="btn btn-secondary" href="{E(target)}">{E(topic["title"])} 읽기</a></p>
</main>"""
        return self._page(f"{topic['title']} | 숏폼랩", topic["description"], f"{PUBLIC_PATH}blog/{old_slug}.html", body,
                          canonical=self.hub.origin + target)

    def blog_index(self, cutoff: str = "") -> str:
        items = "".join(f'<li><a href="{E(t["slug"])}.html">{E(t["title"])}</a></li>'
                        for t in reversed(self.published(cutoff)))
        body = f"""<main id="main" class="wrap page">
{self._crumb([("핀툴랩", "/"), ("숏폼랩", PUBLIC_PATH), ("가이드", "")])}
<h1>업종별 숏폼 가이드</h1>
<p class="lead">병원, 법률, 강의, 동네 가게가 숏폼을 만들 때 확인할 내용을 업종별로 정리했어요.</p>
<ul class="sf-list">{items}</ul>
</main>"""
        return self._page("업종별 숏폼 가이드 | 숏폼랩", "병원, 법률, 강의, 동네 가게 숏폼을 만들 때 확인할 내용을 업종별로 모았어요.",
                          f"{PUBLIC_PATH}blog/", body)

    def sitemap(self, cutoff: str = "") -> str:
        """R-16: lastmod per URL is a content date (topic publish_on, matrix `updated`), never the run date."""
        pub = self.published(cutoff)
        base = self.matrix.get("updated") or ""
        newest = max([base] + [t.get("publish_on", "") for t in pub])
        urls = [(PUBLIC_PATH, newest), (PUBLIC_PATH + "blog/", newest)]
        urls += [(self.topic_url(t["slug"]), max(base, t.get("publish_on", ""))) for t in pub]
        urls += [(f"{PUBLIC_PATH}magnets/{k}-hooks-kit.html", base) for k in MAGNETS]
        rows = "\n".join(f"  <url><loc>{E(self.hub.origin + u)}</loc><lastmod>{E(lm)}</lastmod></url>" for u, lm in urls)
        return ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                + rows + "\n</urlset>\n")

    def render_all(self, run_date: str = "") -> Dict[str, str]:
        """run_date only decides which scheduled topics are out (publish_on <= run_date, R-20 cadence). Output depends on
        the matrix and that set alone, so two runs on days with the same published set are byte-identical (R-16)."""
        cutoff = max(run_date or "", self.matrix.get("updated") or "")
        out = {"index.html": self.landing(cutoff), "blog/index.html": self.blog_index(cutoff), "sitemap.xml": self.sitemap(cutoff)}
        for k in MAGNETS:
            out[f"magnets/{k}-hooks-kit.html"] = self.magnet(k)
        topics = {t["slug"]: t for t in self.published(cutoff)}
        prev = None
        for slug, t in topics.items():
            text = " ".join([t["title"], t["description"]] + [h + " " + p for h, p in t["sections"]])
            problems = blog_gate(text, t["industry"], prev)
            if problems:
                raise ValueError(f"R-20 gate failed for {slug}: {problems}")
            prev = text
            out[f"blog/{slug}.html"] = self.article(t)
        for old, slug in self.matrix.get("legacy_posts", {}).items():
            if old.startswith("_") or slug not in topics:
                continue
            out[f"blog/{old}.html"] = self.legacy(old, topics[slug])
        bad = {rel: (xml_problems(t) if rel.endswith(".xml") else html_problems(t)) for rel, t in out.items()}
        bad = {rel: p for rel, p in bad.items() if p}
        if bad:  # H-22: nothing is written or copied to the public tree when any page fails
            raise ValueError(f"pre-publish HTML check failed: {bad}")
        return out


def publish(root: Path, lastmod: str) -> List[str]:
    files = ShortformSite(root).render_all(lastmod)
    written = []
    for rel, text in files.items():
        p = root / SITE_DIR / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
        written.append(str(p.relative_to(root)))
    return written


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--publish-root", default=str(REPO_ROOT))
    ap.add_argument("--lastmod", default="2026-12-03")
    a = ap.parse_args(argv)
    written = publish(Path(a.publish_root), a.lastmod)
    dry = (os.environ.get("DRY_RUN") or "").lower() == "true"
    print(f"site_templates: wrote {len(written)} files (DRY_RUN={'true' if dry else 'false'}, no network calls)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

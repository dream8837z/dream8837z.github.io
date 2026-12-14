#!/usr/bin/env python3
"""Hub template layer (plan H-08, H-25, H-09 pages, H-26 mocks).

Renders the hub's public pages from one set of partials so header, footer, theme and search stay identical:
  index.html, 404.html, about.html, contact.html, privacy.html, design-review/mock-hub.html, design-review/mock-calc.html
and writes the single hub stylesheet assets/css/hub.css = assets/ds/tokens.css + assets/ds/site.css + templates/hub/hub.css.

Inputs: data/hub_content.json (copy), assets/ds/nav_links_ko.json (taxonomy copy, plan 5.1),
optional env GA4_MEASUREMENT_ID (R-13), NAVER_SITE_VERIFICATION / DAUM_SITE_VERIFICATION (R-17: env only, no file
fallback; with no env the meta is not written, plan 10 default), AFF_LINK_HUB_BOTTOM -> AFF_LINK_HUB -> fallback (R-11 order).
No network, no side effects: DRY_RUN only changes the log line.
Usage: DRY_RUN=true python3 scripts/build_hub.py [--out DIR] [--check]
"""
from __future__ import annotations

import argparse
import html
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
E = html.escape

DISCLOSURE_KO = ("이 링크는 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다. "
                 "구매가 이 사이트 운영에 도움이 되며, 가격에는 영향이 없습니다.")
EEA = ["AT", "BE", "BG", "HR", "CY", "CZ", "DK", "EE", "FI", "FR", "DE", "GR", "HU", "IS", "IE", "IT", "LV", "LI", "LT",
       "LU", "MT", "NL", "NO", "PL", "PT", "RO", "SK", "SI", "ES", "SE", "GB", "CH"]

ICON_MOON = ('<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" '
             'aria-hidden="true"><path d="M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z"/></svg>')
ICON_EXT = ('<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" '
            'aria-hidden="true"><path d="M15 3h6v6M10 14 21 3M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/></svg>')
ICON_WARN = ('<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" '
             'aria-hidden="true"><path d="M12 9v4M12 17h.01M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0Z"/></svg>')

THEME_INIT = ("<script>(function(){try{var o=localStorage.getItem('mpl-theme');"
              "if(o&&!localStorage.getItem('ygg-theme')){localStorage.setItem('ygg-theme',o);localStorage.removeItem('mpl-theme');}"
              "var s=localStorage.getItem('ygg-theme');if(s==='dark'||s==='light')document.documentElement.setAttribute('data-theme',s);"
              "}catch(e){}})();</script>")
UI_SCRIPT = ("<script>(function(){var b=document.querySelector('.theme-toggle');var s=null;try{s=localStorage.getItem('ygg-theme');}catch(e){}"
             "var cur=s||(matchMedia('(prefers-color-scheme:dark)').matches?'dark':'light');b.setAttribute('aria-pressed',String(cur==='dark'));"
             "b.addEventListener('click',function(){cur=cur==='dark'?'light':'dark';document.documentElement.setAttribute('data-theme',cur);"
             "b.setAttribute('aria-pressed',String(cur==='dark'));try{localStorage.setItem('ygg-theme',cur);}catch(e){}});"
             "var n=document.querySelector('.ygg-nav');var c=n.querySelector('[aria-current]');"
             "if(c&&c.scrollIntoView)c.scrollIntoView({inline:'center',block:'nearest'});"
             "var e=function(){n.classList.toggle('is-end',n.scrollLeft+n.clientWidth>=n.scrollWidth-2);};"
             "n.addEventListener('scroll',e,{passive:true});e();})();</script>")
HUB_INDEX = "/assets/ds/hub-search-index.json"  # F-03: hub pages only; sibling sites keep their own data-index
HUB_SUB = ("금액만 넣으면 결과가 나오고, 계산에 쓴 공공데이터의 기준일과 출처를 함께 보여 드려요. "
           "예적금·대출·연봉·세금·부동산·정부지원·생활 계산기와 심층 가이드를 한곳에서 찾을 수 있어요.")
DETAILS_OPEN = ("<script>if(matchMedia('(min-width:1080px)').matches)"
                "document.currentScript.previousElementSibling.open=true</script>")


def load(rel: str):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def env(name: str) -> str:
    return (os.environ.get(name) or "").strip()


def monetization_mode() -> str:
    return "monetize" if env("MONETIZATION_MODE").lower() == "monetize" else "adsense_review"


def verification() -> dict:
    """R-17: ownership meta only when the env var is set (values live in repo vars, U-6)."""
    vals = {key: env(name) for key, name in (("naver", "NAVER_SITE_VERIFICATION"), ("daum", "DAUM_SITE_VERIFICATION"))}
    return {k: v for k, v in vals.items() if v}


def ga4_block(mid: str) -> str:
    if not re.fullmatch(r"G-[A-Z0-9]{4,12}", mid or ""):
        return ""
    return (f'<script>window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments);}}'
            f"gtag('consent','default',{{ad_storage:'denied',analytics_storage:'denied',ad_user_data:'denied',"
            f"ad_personalization:'denied',region:{json.dumps(EEA)}}});gtag('js',new Date());gtag('config','{mid}');"
            "document.addEventListener('click',function(e){var a=e.target.closest&&e.target.closest('a');if(!a)return;"
            "if(a.closest('.ygg-nav'))gtag('event','nav_click',{label:a.textContent.trim(),area:'header'});"
            "else if(a.closest('.ygg-footer'))gtag('event','nav_click',{label:a.textContent.trim(),area:'footer'});"
            "else if(a.classList.contains('card'))gtag('event','card_click',{slug:a.getAttribute('data-slug')||''});"
            "else if(a.closest('.aff-box'))gtag('event','aff_click',{placement:'hub_bottom',category:'life',page_type:'hub'});"
            "});"
            # R-13 search{q_len,results} once per settled query; search_no_result{q} with digits masked, 30 chars max
            "var st,lq='';document.addEventListener('input',function(e){var i=e.target;"
            "if(!i.classList||!i.classList.contains('ygg-search__input'))return;clearTimeout(st);st=setTimeout(function(){"
            "var q=i.value.trim();if(!q||q===lq)return;lq=q;var b=i.closest('[data-ygg-search]');"
            # F-03: the no-result list shows '다른 서비스' options under .ygg-search__empty; those are not results
            "var n=b&&!b.querySelector('.ygg-search__empty')?b.querySelectorAll('.ygg-search__opt:not(.ygg-search__all)').length:0;"
            "gtag('event','search',{q_len:q.length,results:n});"
            "if(!n)gtag('event','search_no_result',{q:q.replace(/[0-9]/g,'#').slice(0,30)});},1000);});"
            "</script>"
            f'<script async src="https://www.googletagmanager.com/gtag/js?id={mid}"></script>')


def og_key(path: str) -> str:
    """V8: one of the 7 OG images from scripts/build_og.py per page type."""
    fixed = {"/": "hub", "/about.html": "about", "/contact.html": "contact", "/privacy.html": "privacy",
             "/shortform-agency/": "shortform", "/shortform-agency/blog/": "shortform-blog"}
    if path in fixed:
        return fixed[path]
    return "shortform-guide" if path.startswith("/shortform-agency/") else "hub"


def aff_href(fallback: str) -> str:
    for name in ("AFF_LINK_HUB_BOTTOM", "AFF_LINK_HUB"):
        v = env(name)
        if v.startswith("https://link.coupang.com/"):
            return v
    return fallback


class Hub:
    def __init__(self, content: dict, nav: list[dict]):
        self.c = content
        self.nav = nav
        self.origin = content["site_origin"]
        self.css_href = "/assets/css/hub.css"

    # ---- partials -------------------------------------------------------------------------------------------
    def head(self, title: str, desc: str, path: str, noindex: bool = False, jsonld: list | None = None,
             adsense_meta: bool = False, extra_head: str = "", og_type: str = "website") -> str:
        out = ['<!doctype html>', '<html lang="ko">', '<head>', '<meta charset="utf-8">',
               '<meta name="viewport" content="width=device-width,initial-scale=1">',
               f"<title>{E(title)}</title>", f'<meta name="description" content="{E(desc)}">']
        if noindex:
            out.append('<meta name="robots" content="noindex,follow">')
        else:
            url = self.origin + path
            out += [f'<link rel="canonical" href="{url}">', f'<meta property="og:type" content="{og_type}">',
                    '<meta property="og:site_name" content="핀툴랩">', '<meta property="og:locale" content="ko_KR">',
                    f'<meta property="og:title" content="{E(title)}">', f'<meta property="og:description" content="{E(desc)}">',
                    f'<meta property="og:url" content="{url}">',
                    f'<meta property="og:image" content="{self.origin}/assets/og/{og_key(path)}.jpg">',
                    '<meta property="og:image:width" content="1200">', '<meta property="og:image:height" content="630">',
                    '<meta name="twitter:card" content="summary_large_image">']
            v = verification()
            if v.get("naver"):
                out.append(f'<meta name="naver-site-verification" content="{E(v["naver"])}">')
            if v.get("daum"):
                out.append(f'<meta name="daum-site-verification" content="{E(v["daum"])}">')
        if adsense_meta:
            out.append('<meta name="google-adsense-account" content="ca-pub-9014872001634608">')
        out += ['<link rel="icon" href="/favicon.svg" type="image/svg+xml">', THEME_INIT,
                f'<link rel="stylesheet" href="{self.css_href}">', extra_head]
        for block in jsonld or []:
            out.append('<script type="application/ld+json">' + json.dumps(block, ensure_ascii=False, separators=(",", ":"))
                       + "</script>")
        out.append(ga4_block(env("GA4_MEASUREMENT_ID")))
        out.append("</head>")
        return "\n".join(x for x in out if x)

    def header(self, current: str | None = None) -> str:
        items = []
        for n in self.nav:
            cur = ' aria-current="page"' if n["slug"] == current else ""
            items.append(f'<li><a href="{n["href"]}"{cur}>{E(n["nav_label"])}</a></li>')
        return ('<a class="skip-link" href="#main">본문 바로가기</a>\n<header class="ygg-header">\n'
                '<a class="ygg-logo" href="/">핀툴랩</a>\n'
                '<nav class="ygg-nav" aria-label="주요 카테고리"><ul role="list">' + "".join(items) + "</ul></nav>\n"
                f'<button type="button" class="theme-toggle" aria-label="다크 모드" aria-pressed="false">{ICON_MOON}</button>\n'
                "</header>")

    def footer(self, note: str = "") -> str:
        svc = "".join(f'<li><a href="{n["href"]}">{E(n["nav_label"])}</a></li>' for n in self.nav)
        svc += '<li><a href="/pseo-revenue-autopilot/guides/index.html">심층 가이드</a></li>'
        meta_line = (
            '<p class="ft-meta">일부 링크는 제휴 링크이며 수수료를 받을 수 있습니다. <a href="/about.html#affiliate">자세히 보기</a></p>\n'
            if monetization_mode() == "monetize"
            else '<p class="ft-meta">계산 결과는 공공데이터 기준 추정치입니다. <a href="/about.html#disclaimer">면책 안내</a></p>\n'
        )
        return ('<footer class="ygg-footer">\n'
                f'<nav aria-labelledby="ft-svc"><h2 id="ft-svc">서비스</h2><ul>{svc}</ul></nav>\n'
                '<nav class="ft-info" aria-labelledby="ft-info"><h2 id="ft-info">사이트 정보</h2><ul>'
                '<li><a href="/about.html">소개</a></li><li><a href="/contact.html">문의</a></li>'
                '<li><a href="/privacy.html">개인정보처리방침</a></li><li><a href="/about.html#disclaimer">면책</a></li></ul></nav>\n'
                + meta_line
                + (f"<p>{E(note)}</p>\n" if note else f'<p>출처: 금융감독원, 국토교통부, 국세청 · 기준일 {E(self.c["data_date"])}</p>\n')
                + "</footer>")

    def search(self, sid: str, label: str = "계산기 검색") -> str:
        return (f'<div class="ygg-search" data-ygg-search data-hub-index="{HUB_INDEX}"><label for="{sid}" class="sr-only">{E(label)}</label>'
                f'<input id="{sid}" class="ygg-search__input" type="text"></div>')

    def page(self, head: str, body: str, current: str | None = None, search: bool = False, footer_note: str = "",
             scripts: str = "") -> str:
        tail = [self.footer(footer_note), UI_SCRIPT, scripts]
        if search:
            tail.append('<script src="/assets/ds/search.js" defer></script>')
        return "\n".join(x for x in [head, "<body>", self.header(current), body, *tail, "</body>", "</html>"] if x) + "\n"

    # ---- components -----------------------------------------------------------------------------------------
    @staticmethod
    def card(cid: str, title: str, desc: str, href: str, tag: str | None = None, kind: str = "tool",
             lang: str | None = None, slug: str | None = None) -> str:
        la = f' lang="{lang}"' if lang else ""
        ext = kind == "external"
        attrs = ' target="_blank" rel="noopener"' if ext else ""
        ds = f' data-slug="{E(slug)}"' if slug else ""
        title_html = E(title) + (f" {ICON_EXT}<span class=\"sr-only\">(새 창)</span>" if ext else "")
        tag_html = f'<span class="tag">{E(tag)}</span>' if tag else ""
        return (f'<a class="card card--{kind}" href="{E(href)}"{attrs}{ds}>'
                f'<span class="card__title" id="{cid}-t"{la}>{title_html}</span>'
                f'<span class="card__desc" id="{cid}-d"{la}>{E(desc)}</span>{tag_html}</a>')

    def fmt(self, s: str) -> str:
        return s.replace("{data_date}", self.c["data_date"]).replace("{rates_date}", self.c["rates_date"])

    # ---- pages ----------------------------------------------------------------------------------------------
    def index(self, noindex: bool = False) -> str:
        c = self.c
        title = "생활 금융 계산기 모음 | 핀툴랩"
        desc = "예금 이자, 대출 월 상환액, 연봉 실수령액을 바로 계산해요. 계산 기준일과 출처를 함께 보여 드려요."
        org = {"@context": "https://schema.org", "@type": "Organization", "@id": self.origin + "/#org", "name": "핀툴랩",
               "alternateName": "FinToolLab", "url": self.origin + "/"}
        site = {"@context": "https://schema.org", "@type": "WebSite", "@id": self.origin + "/#website", "name": "핀툴랩",
                "url": self.origin + "/", "inLanguage": "ko", "publisher": {"@id": self.origin + "/#org"}}
        head = self.head(title, desc, "/", noindex=noindex, jsonld=[site, org], adsense_meta=not noindex)
        navmap = {n["slug"]: n for n in self.nav}
        parts = ['<main id="main" class="wrap">',
                 '<section class="hero" aria-labelledby="hub-h1">',
                 '<h1 id="hub-h1">예금 이자, 대출 상환액, 연봉 실수령액을 바로 계산해요</h1>',
                 f'<p class="hero__sub">{HUB_SUB}</p>',
                 self.search("hub-q"), "</section>"]
        for i, sec in enumerate(c["sections"]):
            n = navmap[sec["slug"]]
            sid = f"sec-{sec['slug']}"
            cards = []
            f = c["featured"]
            if f["slug"] == sec["slug"]:
                cards.append(f'<a class="card card--featured" href="{E(f["href"])}" data-slug="{sec["slug"]}">'
                             f'<span class="card__title" id="{sid}-f-t">{E(f["title"])}</span>'
                             f'<span class="card__preview" id="{sid}-f-d">{E(f["preview"])}</span>'
                             f'<span class="card__meta">{E(f["meta"])}</span></a>')
            for j, (t, d, href) in enumerate(sec["cards"], 1):
                cards.append(self.card(f"{sid}-{j}", t, d, href, tag=n["nav_label"], slug=sec["slug"]))
            parts += [f'<section class="hub-sec" id="{sid}" aria-labelledby="{sid}-h" data-guide>',
                      f'<h2 id="{sid}-h"><a href="{n["href"]}">{E(n["nav_label"])}</a></h2>',
                      '<div class="card-grid card-grid--compact">' + "".join(cards) + "</div>",
                      f'<p class="guide-summary">{E(self.fmt(sec["summary"]))}</p>',
                      f'<details class="guide-more"><summary>{E(n["nav_label"])} 계산 기준 더 보기</summary>'
                      f'<p>{E(self.fmt(sec["more"]))}</p></details>' + DETAILS_OPEN,
                      "</section>"]
        guide_cards = []
        for k, g in enumerate(c["guides"], 1):
            guide_cards.append(self.card(f"gd-{k}", g["title"], g["desc"], g["href"], tag=g.get("tag"), kind="guide",
                                         slug=g.get("slug")))
        parts += ['<section class="hub-sec" id="sec-guides" aria-labelledby="sec-guides-h">',
                  '<h2 id="sec-guides-h"><a href="/pseo-revenue-autopilot/guides/index.html">금융·절세 심층 가이드</a></h2>',
                  '<div class="guides-grid">' + "".join(guide_cards) + "</div>",
                  '<p><a class="more-link" href="/pseo-revenue-autopilot/guides/index.html">심층 가이드 전체 보기</a></p>',
                  "</section>"]
        if monetization_mode() == "monetize":
            a = c["affiliate"]
            parts += ['<aside class="aff-box hub-aff" aria-label="제휴 상품">', f'<p class="aff-title">{E(a["title"])}</p>',
                      f'<p class="aff-disc">{E(DISCLOSURE_KO)}</p>',
                      f'<a class="btn btn-secondary" href="{E(aff_href(a["fallback_href"]))}" target="_blank" '
                      f'rel="sponsored nofollow noopener">{E(a["button"])}</a>', "</aside>"]
        parts.append("</main>")
        return self.page(head, "\n".join(parts), search=True)

    def not_found(self) -> str:
        head = self.head("페이지를 찾을 수 없어요 | 핀툴랩", "주소가 바뀌었을 수 있어요. 검색이나 카테고리에서 계산기를 찾아보세요.",
                         "/404.html", noindex=True)
        links = "".join(f'<li><a href="{n["href"]}">{E(n["nav_label"])}</a></li>' for n in self.nav)
        body = ('<main id="main" class="wrap page">\n<h1>페이지를 찾을 수 없어요</h1>\n'
                '<p class="lead">주소가 바뀌었을 수 있어요. 아래에서 계산기를 찾아보세요.</p>\n'
                + self.search("nf-q") +
                '\n<h2>카테고리에서 찾기</h2>\n<ul class="nf-links">' + links + '</ul>\n'
                '<p><a class="btn btn-ghost" href="/">핀툴랩 첫 화면으로</a></p>\n</main>')
        return self.page(head, body, search=True)

    def about(self) -> str:
        d = E(self.c["review_date"])
        head = self.head("핀툴랩 소개와 운영 원칙 | 핀툴랩", "핀툴랩을 누가 어떻게 만드는지, 데이터 출처와 검토 절차, 정정 정책과 제휴 원칙을 안내해요.",
                         "/about.html")
        body = f"""<main id="main" class="wrap page">
<h1>핀툴랩 소개</h1>
<p class="lead">핀툴랩은 예금 이자, 대출 상환액, 연봉 실수령액처럼 생활에서 자주 하는 금융 계산을 공공데이터 기준으로 바로 해 볼 수 있게 만든 계산기 모음이에요.</p>
<h2 id="operator">운영 주체</h2>
<p>핀툴랩은 개인 개발자가 활동명 '핀툴랩 편집팀'으로 운영합니다. 금융회사나 정부 기관과 제휴한 공식 서비스가 아니며, 계산 결과는 참고용 정보입니다.</p>
<h2 id="data">데이터 출처와 갱신 주기</h2>
<dl>
<dt>예적금·대출 금리</dt><dd>금융감독원 금융상품통합비교공시 공시. 사이트를 다시 빌드할 때마다 새로 받아요.</dd>
<dt>아파트 실거래가</dt><dd>국토교통부 실거래가 공개시스템. 신고 기한(계약 후 30일) 때문에 최근 거래가 늦게 반영될 수 있어요.</dd>
<dt>청약 일정</dt><dd>한국부동산원 청약홈 분양 공고.</dd>
<dt>정부지원금·창업 공고</dt><dd>행정안전부 보조금24, 창업진흥원 K-Startup.</dd>
<dt>비급여 진료비</dt><dd>건강보험심사평가원 비급여 진료비 정보.</dd>
<dt>세율·보험료율</dt><dd>국세청, 보건복지부, 고용노동부 고시. 시행일이 바뀌면 계산기 아래 요율표의 출처와 시행일을 함께 고쳐요.</dd>
</dl>
<p>각 계산기 아래에는 기준일과 출처 기관을 적어 두어요. 고정값을 쓴 예시는 '예시 가정'이라고 표시합니다.</p>
<h2 id="review">검토 절차</h2>
<p>새 계산기나 요율을 바꿀 때는 공식 고시 문서의 표와 계산 결과를 표본 금액 3개 이상으로 맞춰 보고 나서 공개해요. 검토 기록은 계산기마다 '최종 검토일'로 남깁니다.</p>
<h2 id="correction">정정 정책</h2>
<p>계산 오류나 오래된 정보를 알려 주시면 확인 후 7일 안에 고치거나 답변을 남겨요. 고친 내용은 해당 계산기의 검토일과 변경 이력에 공개합니다.</p>
<h2 id="affiliate">편집과 광고의 분리</h2>
<p>일부 페이지에는 쿠팡 파트너스 링크와 광고가 있습니다. 쿠팡 파트너스 링크로 구매하면 일정액의 수수료를 받을 수 있지만 가격에는 영향이 없습니다. 제휴 여부는 계산 방식, 결과, 추천 순서에 영향을 주지 않으며 금리·대출·보험 상품을 광고 대가로 추천하지 않습니다. 제휴 링크 바로 위에는 공시 문구를 둡니다.</p>
<h2 id="disclaimer">면책</h2>
<p>핀툴랩의 계산 결과는 입력값과 공개된 기준에 따른 추정치이며, 실제 금리·세금·지원 자격은 금융회사와 소관 기관의 심사에 따라 달라질 수 있습니다. 중요한 금융 결정을 내리기 전에는 해당 기관의 공식 안내를 확인해 주시기 바랍니다.</p>
<p class="review-note">최종 검토일 {d} · 문의는 <a href="/contact.html">문의 페이지</a>에서 받아요.</p>
</main>"""
        return self.page(head, body)

    def contact(self) -> str:
        head = self.head("문의와 정정 요청 | 핀툴랩", "계산 오류 제보, 정정 요청, 제휴 문의를 받는 곳과 답변 기간을 안내해요.", "/contact.html")
        body = """<main id="main" class="wrap page">
<h1>문의와 정정 요청</h1>
<p class="lead">계산 결과가 이상하거나 기준이 바뀐 것을 발견하셨다면 알려 주세요. 확인 후 7일 안에 답변을 남겨요.</p>
<h2>문의 방법</h2>
<p><a class="btn btn-secondary" href="https://github.com/dream8837z/dream8837z.github.io/issues" target="_blank" rel="noopener">GitHub 이슈로 문의하기</a></p>
<p>이슈를 작성하실 때 아래 세 가지를 함께 적어 주시면 빠르게 확인할 수 있어요.</p>
<ul>
<li>문제가 있는 계산기 주소</li>
<li>입력한 값과 기대한 결과</li>
<li>참고한 공식 자료(있다면 링크)</li>
</ul>
<h2>개인정보</h2>
<p>문의에 개인정보나 계좌 정보를 적지 마세요. 공개 이슈는 누구나 볼 수 있습니다. 자세한 내용은 <a href="/privacy.html">개인정보처리방침</a>을 확인해 주세요.</p>
</main>"""
        return self.page(head, body)

    def privacy(self) -> str:
        d = E(self.c["review_date"])
        head = self.head("개인정보처리방침 | 핀툴랩", "핀툴랩이 수집하는 정보와 쿠키, 광고·분석 도구 사용, 보관 기간과 문의 방법을 안내합니다.",
                         "/privacy.html")
        body = f"""<main id="main" class="wrap page">
<h1>개인정보처리방침</h1>
<p class="lead">핀툴랩은 회원 가입 없이 쓰는 계산기 사이트이며, 이름·연락처·주민등록번호 같은 개인정보를 직접 수집하지 않습니다.</p>
<h2>계산에 입력한 값</h2>
<p>계산기에 입력한 금액과 기간은 사용자의 브라우저 안에서만 계산되며 서버로 전송하거나 저장하지 않습니다.</p>
<h2>브라우저 저장소</h2>
<p>화면 테마(라이트·다크) 선택을 기억하기 위해 브라우저 저장소에 'ygg-theme' 값 하나를 저장합니다. 브라우저 설정에서 언제든 지울 수 있습니다.</p>
<h2>광고와 분석 도구</h2>
<p>일부 계산기 페이지에는 Google AdSense 광고가 표시되며, Google은 쿠키를 사용해 광고를 제공할 수 있습니다. 방문 통계를 위해 Google Analytics를 쓰는 경우 IP 주소 일부, 브라우저 종류, 방문 페이지 같은 정보가 Google에 전송될 수 있습니다. 맞춤 광고는 Google 광고 설정에서 끌 수 있습니다.</p>
<h2>제휴 링크</h2>
<p>쿠팡 파트너스 링크를 누르면 쿠팡의 개인정보처리방침이 적용됩니다. 핀툴랩은 구매자 정보를 받지 않습니다.</p>
<h2>문의</h2>
<p>개인정보 관련 문의는 <a href="/contact.html">문의 페이지</a>에 안내한 방법으로 보내 주시기 바랍니다.</p>
<p class="review-note">시행일 {d}</p>
</main>"""
        return self.page(head, body)

    def mock_calc(self) -> str:
        head = self.head("계산기 목업(내부) | 핀툴랩", "디자인 리뷰용 계산기 목업입니다.", "/design-review/mock-calc.html", noindex=True)
        aff_html = (
            f'<aside class="aff-box" aria-label="제휴 상품"><p class="aff-title">생활비 줄이는 데 도움 되는 상품</p><p class="aff-disc">{E(DISCLOSURE_KO)}</p><a class="btn btn-secondary" href="#" rel="sponsored nofollow noopener">쿠팡에서 생활용품 할인 상품 보기</a></aside>\n'
            if monetization_mode() == "monetize"
            else ""
        )
        body = f"""<main id="main" class="wrap">
<nav class="ygg-breadcrumb" aria-label="현재 위치">
<ol><li><a href="/" data-hit>핀툴랩</a></li><li><a href="/pseo-revenue-autopilot/" data-hit>계산기 홈</a></li><li><a href="/pseo-revenue-autopilot/category/savings/" data-hit>예적금·투자</a></li><li aria-current="page">예금 이자 계산기</li></ol>
<a class="bc-mobile" href="/pseo-revenue-autopilot/category/savings/" data-hit>&lsaquo; 예적금·투자</a>
</nav>
<h1>예금 이자 계산기</h1>
<form class="calc" onsubmit="return false">
<div class="field"><label for="amt">예치 금액</label><input id="amt" type="text" inputmode="numeric" enterkeyhint="done" autocomplete="off" value="100,000,000" aria-describedby="amt-hint"><span class="hint" id="amt-hint">원 단위로 입력해요</span></div>
<div class="chips"><button type="button" class="chip">1천만</button><button type="button" class="chip">5천만</button><button type="button" class="chip">1억</button></div>
<div class="field"><label for="term">기간</label><input id="term" type="text" inputmode="numeric" enterkeyhint="done" autocomplete="off" value="12"><span class="hint">개월</span></div>
<div class="field"><label for="rate">연 금리</label><input id="rate" type="text" inputmode="decimal" enterkeyhint="done" autocomplete="off" value="0" aria-invalid="true" aria-describedby="rate-err"><span class="err" id="rate-err">{ICON_WARN}0보다 큰 금리를 입력해 주세요</span></div>
<button type="button" class="btn btn-primary">계산하기</button>
</form>
<section class="result" aria-label="계산 결과">
<div class="result__main">세후 이자 2,538,000원</div>
<div class="table-wrap" tabindex="0" role="region" aria-label="이자 내역"><table><caption>1억 원, 12개월, 연 3.0% 기준(예시 가정)</caption>
<thead><tr><th scope="col">항목</th><th scope="col" class="num">금액</th></tr></thead>
<tbody><tr><td>세전 이자</td><td class="num">3,000,000원</td></tr><tr><td>이자소득세 15.4%</td><td class="num">462,000원</td></tr><tr><td>세후 이자</td><td class="num">2,538,000원</td></tr></tbody></table></div>
<p class="source-note">기준일: 2026-12-01 · 출처: 금융감독원 금융상품통합비교공시</p>
<p class="review-note">검토: 핀툴랩 편집팀 · 최종 검토일 {E(self.c["review_date"])} · <a href="#method">계산 방법 보기</a></p>
</section>
<div class="ad-slot"><span class="ad-label">광고</span><ul class="related" aria-label="관련 도구"><li><a href="/pseo-revenue-autopilot/saving/saving-100man-12m.html">적금 이자 계산기</a></li><li><a href="/pseo-revenue-autopilot/salary/salary-5000man.html">연봉 실수령액 계산기</a></li><li><a href="/pseo-revenue-autopilot/loan/mortgage-3eok-30y.html">대출 상환액 계산기</a></li></ul></div>
{aff_html}<h2 id="method">계산 방법</h2>
<p>세전 이자 = 예치 금액 × 연 금리 × 기간(개월) ÷ 12, 세후 이자 = 세전 이자 × (1 − 0.154).</p>
</main>"""
        return self.page(head, body, current="savings")


def sitemap_hub(content: dict) -> str:
    """H-10: hub urlset (index pages only; dashboards, kaira mirror, design and noindex pages excluded).
    lastmod is the content review date (R-16), never the build date. Shortform pages have their own sitemap."""
    origin, lastmod = content["site_origin"], content["review_date"]
    rows = [("/", "1.0"), ("/about.html", "0.5"), ("/contact.html", "0.3"), ("/privacy.html", "0.3")]
    body = "\n".join(f"  <url><loc>{origin}{u}</loc><lastmod>{lastmod}</lastmod><priority>{pr}</priority></url>"
                     for u, pr in rows)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            + body + "\n</urlset>\n")


def build_css() -> str:
    parts = [(ROOT / "assets/ds/tokens.css").read_text(encoding="utf-8"), (ROOT / "assets/ds/site.css").read_text(encoding="utf-8"),
             (ROOT / "templates/hub/hub.css").read_text(encoding="utf-8")]
    return "\n".join(p.rstrip() for p in parts) + "\n"


def render_all() -> dict[str, str]:
    hub = Hub(load("data/hub_content.json"), load("assets/ds/nav_links_ko.json"))
    out = {"index.html": hub.index(), "404.html": hub.not_found(), "about.html": hub.about(), "contact.html": hub.contact(),
           "privacy.html": hub.privacy(), "design-review/mock-hub.html": hub.index(noindex=True),
           "design-review/mock-calc.html": hub.mock_calc(), "assets/css/hub.css": build_css(),
           "sitemap-hub.xml": sitemap_hub(load("data/hub_content.json"))}
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT))
    ap.add_argument("--check", action="store_true", help="exit 1 if committed files differ from a fresh render")
    a = ap.parse_args(argv)
    dry = env("DRY_RUN").lower() == "true"
    files = render_all()
    stale = []
    for rel, text in files.items():
        p = Path(a.out) / rel
        if a.check:
            if not p.exists() or p.read_text(encoding="utf-8") != text:
                stale.append(rel)
            continue
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    if a.check:
        print("build_hub: stale " + ", ".join(stale) if stale else "build_hub: up to date")
        return 1 if stale else 0
    print(f"build_hub: wrote {len(files)} files to {a.out} (DRY_RUN={'true' if dry else 'false'}, no network calls)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""OG images for hub and shortform pages (plan V8, R-14 og:image; OG JPEG <= 150 KB per 2.3).

Writes assets/og/<key>.jpg (1200x630) for the 7 page types in OG below. Each layout differs (accent block position,
shape and rows) so 360px thumbnails stay apart (pHash Hamming distance >= 10, tests/test_og_images.py).
Deterministic: same inputs -> same bytes. No network. Font: NotoSansKR-Bold from the shortform engine assets
(build input only; it is never copied to _site).
Usage: python3 scripts/build_og.py [--check]
"""
from __future__ import annotations

import argparse
import io
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
FONT = ROOT / "autopilot/shortform-agency-autopilot/assets/fonts/NotoSansKR-Bold.ttf"
OUT = ROOT / "assets/og"
W, H = 1200, 630
INK, SUB, BG, SURF = (20, 23, 28), (74, 82, 96), (255, 255, 255), (246, 247, 249)
HUB, SF = (26, 79, 224), (185, 61, 11)

# key: (brand, accent, title lines, subtitle, layout)
OG = {
    "hub": ("핀툴랩", HUB, ["예금 이자, 대출 상환액,", "연봉 실수령액 계산기"], "기준일과 출처를 함께 보여 드려요", "left-bar"),
    "about": ("핀툴랩", HUB, ["핀툴랩 소개와", "운영 원칙"], "데이터 출처, 검토 절차, 정정 정책", "top-band"),
    "contact": ("핀툴랩", HUB, ["문의와", "정정 요청"], "계산 오류 제보와 제휴 문의", "right-block"),
    "privacy": ("핀툴랩", HUB, ["개인정보", "처리방침"], "수집 정보, 쿠키, 보관 기간", "bottom-band"),
    "shortform": ("숏폼랩", SF, ["병원·법률·로컬", "숏폼 제작 대행"], "촬영만 하시면 나머지는 준비합니다", "left-bar"),
    "shortform-blog": ("숏폼랩", SF, ["업종별", "숏폼 가이드"], "병원, 법률, 강의, 동네 가게", "grid"),
    "shortform-guide": ("숏폼랩", SF, ["숏폼 가이드"], "광고 기준, 대본, 촬영, 업로드", "circle"),
}


def font(size: int, weight: int = 700) -> ImageFont.FreeTypeFont:
    f = ImageFont.truetype(str(FONT), size)
    try:
        f.set_variation_by_axes([weight])  # the shipped file is a variable font (default Thin)
    except (OSError, AttributeError):
        pass
    return f


def render(key: str) -> Image.Image:
    brand, acc, lines, sub, layout = OG[key]
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    x0, y0 = 96, 150
    if layout == "left-bar":
        d.rectangle([0, 0, 40, H], fill=acc)
    elif layout == "top-band":
        d.rectangle([0, 0, W, 120], fill=acc)
        y0 = 210
    elif layout == "right-block":
        d.rectangle([W - 360, 0, W, H], fill=acc)
    elif layout == "bottom-band":
        d.rectangle([0, H - 150, W, H], fill=acc)
        y0 = 110
    elif layout == "grid":
        for i in range(3):
            for j in range(3):
                d.rectangle([W - 330 + j * 100, 150 + i * 100, W - 250 + j * 100, 230 + i * 100], fill=acc if (i + j) % 2 == 0 else SURF)
    elif layout == "circle":
        d.ellipse([W - 470, -120, W + 130, 480], fill=acc)
        y0 = 230
    d.text((x0, y0 - 80), brand, font=font(40), fill=acc if layout not in ("top-band",) else INK)
    y = y0
    for line in lines:
        d.text((x0, y), line, font=font(72), fill=INK)
        y += 96
    d.text((x0, y + 24), sub, font=font(36, 500), fill=SUB)
    return im


def encode(im: Image.Image) -> bytes:
    for q in range(85, 40, -5):
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=q, optimize=True)
        if buf.tell() <= 150 * 1024:
            return buf.getvalue()
    return buf.getvalue()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    OUT.mkdir(parents=True, exist_ok=True)
    stale = []
    for key in OG:
        data = encode(render(key))
        p = OUT / f"{key}.jpg"
        if a.check:
            if not p.exists() or p.read_bytes() != data:
                stale.append(p.name)
            continue
        p.write_bytes(data)
    if a.check:
        print("build_og: stale " + ", ".join(stale) if stale else "build_og: up to date")
        return 1 if stale else 0
    print(f"build_og: wrote {len(OG)} images to {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

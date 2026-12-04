#!/usr/bin/env python3
"""WebP/JPEG image profiles (plan H-15: the only definition of these parameters).

Profiles:
  default           max width 800, WebP q 75                    -> NAME.webp
  kaira-onboarding  400w and 800w, WebP q 70                    -> NAME-400.webp, NAME-800.webp
  text              max width 800, WebP from q 85, raised by 5 up to 90 until SSIM >= 0.95 against the source
  og                JPEG (allowed for OG), max width 1200, quality lowered from 85 by 5 until <= 150 KB
  jpeg-inplace      re-encode an existing JPEG at the same path (URL kept), max width 800, quality from 80 down by 5
                    until <= 200 KB (public image cap, plan 2.3)

Usage: to_webp.py PROFILE FILE... [--out DIR]   (no network, deterministic output)
"""
from __future__ import annotations

import argparse
import io
import sys
from pathlib import Path

from PIL import Image

IMG_CAP = 200 * 1024
OG_CAP = 150 * 1024


def _resize(im: Image.Image, width: int) -> Image.Image:
    if im.width <= width:
        return im.copy()
    h = round(im.height * width / im.width)
    return im.resize((width, h), Image.LANCZOS)


def _encode(im: Image.Image, fmt: str, q: int) -> bytes:
    buf = io.BytesIO()
    if fmt == "WEBP":
        im.save(buf, "WEBP", quality=q, method=6)
    else:
        im.convert("RGB").save(buf, "JPEG", quality=q, optimize=True, progressive=True)
    return buf.getvalue()


def ssim(a: Image.Image, b: Image.Image) -> float:
    """Mean SSIM over 8x8 luminance blocks (numpy only)."""
    import numpy as np

    x = np.asarray(a.convert("L"), dtype=np.float64)
    y = np.asarray(b.convert("L").resize(a.size), dtype=np.float64)
    h, w = (x.shape[0] // 8) * 8, (x.shape[1] // 8) * 8
    x = x[:h, :w].reshape(h // 8, 8, w // 8, 8).swapaxes(1, 2)
    y = y[:h, :w].reshape(h // 8, 8, w // 8, 8).swapaxes(1, 2)
    mx, my = x.mean((2, 3)), y.mean((2, 3))
    vx, vy = x.var((2, 3)), y.var((2, 3))
    cov = ((x - mx[..., None, None]) * (y - my[..., None, None])).mean((2, 3))
    c1, c2 = (0.01 * 255) ** 2, (0.03 * 255) ** 2
    s = ((2 * mx * my + c1) * (2 * cov + c2)) / ((mx ** 2 + my ** 2 + c1) * (vx + vy + c2))
    return float(s.mean())


def convert(profile: str, src: Path, out_dir: Path | None = None) -> list[tuple[Path, int]]:
    im = Image.open(src)
    im.load()
    if im.mode not in ("RGB", "RGBA"):
        im = im.convert("RGB")
    out_dir = out_dir or src.parent
    written: list[tuple[Path, bytes]] = []
    if profile == "default":
        written.append((out_dir / f"{src.stem}.webp", _encode(_resize(im, 800), "WEBP", 75)))
    elif profile == "kaira-onboarding":
        for w in (400, 800):
            written.append((out_dir / f"{src.stem}-{w}.webp", _encode(_resize(im, w), "WEBP", 70)))
    elif profile == "text":
        base = _resize(im, 800)
        q, data = 85, b""
        while q <= 90:
            data = _encode(base, "WEBP", q)
            if ssim(base, Image.open(io.BytesIO(data))) >= 0.95:
                break
            q += 5
        written.append((out_dir / f"{src.stem}.webp", data))
    elif profile == "og":
        base = _resize(im, 1200)
        q, data = 85, _encode(base, "JPEG", 85)
        while len(data) > OG_CAP and q > 40:
            q -= 5
            data = _encode(base, "JPEG", q)
        written.append((out_dir / src.name, data))
    elif profile == "jpeg-inplace":
        base = _resize(im, 800)
        q, data = 80, _encode(base, "JPEG", 80)
        while len(data) > IMG_CAP and q > 40:
            q -= 5
            data = _encode(base, "JPEG", q)
        written.append((out_dir / src.name, data))
    else:
        raise SystemExit(f"unknown profile {profile}")
    for p, data in written:
        p.write_bytes(data)
    return [(p, len(d)) for p, d in written]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("profile", choices=["default", "kaira-onboarding", "text", "og", "jpeg-inplace"])
    ap.add_argument("files", nargs="+")
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    for f in a.files:
        for p, n in convert(a.profile, Path(f), Path(a.out) if a.out else None):
            print(f"{p} {n // 1024}KB")
    return 0


if __name__ == "__main__":
    sys.exit(main())

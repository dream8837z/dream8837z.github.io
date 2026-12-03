# KAIRA mirror notes

This folder mirrors the external KAIRA app (canonical home: kaira-admath.pages.dev). Changes made only in the mirror:

- 2026-12-03: every HTML page carries `noindex,follow` so the mirror does not compete with the external site (plan H-14, R-01). The hub links to the external app through one external card.
- 2026-12-03 (H-14): AdSense removed from guide pages; Google Fonts, preconnects and the jsdelivr Pretendard CSS removed.
  Headings use a self-hosted Latin subset of Instrument Serif (`fonts/`, regular and italic woff2, OFL, one preload);
  body text uses the system font stack. Onboarding images are WebP 400w/800w with srcset, lazy loading and fixed
  size; ad images have WebP copies; every JPEG was re-encoded in place under 200 KB (URLs unchanged,
  `scripts/to_webp.py`). Studio videos use `preload="none"` with the poster image. Text under 13px was raised to 13px
  and header pill buttons are 44x44 (L-06, L-07).
- 2026-12-03 (stage 3, L-15): worker calls (monetization config, entitlement, onboarding step events) wait for the
  first-contentful-paint entry (4 s fallback), so no third-party request starts before first paint.

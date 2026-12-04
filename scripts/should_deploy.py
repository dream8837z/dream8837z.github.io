#!/usr/bin/env python3
"""H-20 deploy decision for the Pages artifact workflow.

skip   when HEAD equals the last deployed commit, or the built _site hash equals the live site's hash
deploy when either differs, and also whenever a lookup fails (an API or network error never blocks a deploy)

Inputs: --head SHA, --site DIR (reads DIR/.site-hash from scripts/build_site.sh); the last deployed SHA comes from
--last-sha or the GitHub deployments API (environment github-pages, GITHUB_TOKEN, read only); the live hash comes
from --live-hash or GET {SITE_ORIGIN}/.site-hash. Writes `deploy=true|false` and `reason=...` to $GITHUB_OUTPUT when set
and prints them. Read-only: no POST, no writes outside $GITHUB_OUTPUT.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.request
from pathlib import Path
from typing import Callable, Optional

SITE_ORIGIN = "https://dream8837z.github.io"
REPO = "dream8837z/dream8837z.github.io"


class LookupFailed(Exception):
    pass


def _get(url: str, headers: dict | None = None, timeout: float = 10.0) -> bytes:
    req = urllib.request.Request(url, headers=headers or {}, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:  # noqa: S310 (fixed https URLs)
            return r.read()
    except Exception as e:  # any failure -> caller deploys
        raise LookupFailed(f"{url}: {e.__class__.__name__}") from e


def last_deployed_sha(repo: str = REPO, get: Callable[..., bytes] = _get) -> str:
    headers = {"Accept": "application/vnd.github+json"}
    tok = os.environ.get("GITHUB_TOKEN", "").strip()
    if tok:
        headers["Authorization"] = f"Bearer {tok}"
    body = get(f"https://api.github.com/repos/{repo}/deployments?environment=github-pages&per_page=1", headers)
    try:
        rows = json.loads(body)
        return rows[0]["sha"]
    except Exception as e:
        raise LookupFailed(f"deployments schema: {e.__class__.__name__}") from e


def live_site_hash(origin: str = SITE_ORIGIN, get: Callable[..., bytes] = _get) -> str:
    return get(f"{origin}/.site-hash").decode("utf-8", "replace").strip()


def decide(head: str, site_hash: str, last_sha: Optional[Callable[[], str]] = None,
           live_hash: Optional[Callable[[], str]] = None) -> tuple[bool, str]:
    """Return (deploy, reason)."""
    try:
        prev = last_sha() if last_sha else ""
        if prev and prev == head:
            return False, f"skip: HEAD {head[:12]} is the last deployed commit"
        live = live_hash() if live_hash else ""
        if live and site_hash and live == site_hash:
            return False, "skip: _site content hash equals the live site"
        return True, "deploy: commit and content differ from the live site"
    except LookupFailed as e:
        return True, f"deploy: lookup failed ({e})"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--head", required=True)
    ap.add_argument("--site", default="_site")
    ap.add_argument("--last-sha")
    ap.add_argument("--live-hash")
    ap.add_argument("--repo", default=os.environ.get("GITHUB_REPOSITORY", REPO))
    a = ap.parse_args(argv)
    hp = Path(a.site) / ".site-hash"
    site_hash = hp.read_text(encoding="utf-8").strip() if hp.exists() else ""
    last = (lambda: a.last_sha) if a.last_sha is not None else (lambda: last_deployed_sha(a.repo))
    live = (lambda: a.live_hash) if a.live_hash is not None else (lambda: live_site_hash())
    deploy, reason = decide(a.head, site_hash, last, live)
    out = f"deploy={'true' if deploy else 'false'}\nreason={reason}\n"
    print(out, end="")
    gh = os.environ.get("GITHUB_OUTPUT")
    if gh:
        with open(gh, "a", encoding="utf-8") as f:
            f.write(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())

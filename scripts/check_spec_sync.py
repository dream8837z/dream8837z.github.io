#!/usr/bin/env python3
"""YGG spec-to-test sync gate (plan 7.5, 9.6). WS-1 original; copies byte-identical.

Usage:
  check_spec_sync.py PLAN.md REPO_DIR... [--json out.json]
Reads the plan's 6 R table ("테스트" + "소유" columns) and every 8 WS table ("검증" column), extracts the
test file names `test_<name>.(py|sh)` with their owner WS, and reports for each given repo the names it
owns but does not carry (searched anywhere under the repo, .git/node_modules/venv skipped).
Rows whose work IDs the plan's 0 rules mark as cancelled ("... 취소된 항목") are not required.
Exit 1 when any repo misses at least one test, 0 when none is missing.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

TEST_RE = re.compile(r"\btest_\w+\.(?:py|sh)\b")
WS_REPOS = {
    1: "dream8837z.github.io",
    2: "pseo-revenue-autopilot",
    3: "devtool-ai-utility-autopilot",
    4: "passive-income-microsaas-autopilot",
    5: "youtube-shorts-autopilot",
    6: "shopping_shorts_automation",
}
SKIP_DIRS = {".git", "node_modules", "venv", ".venv", "__pycache__", "_site", "dist"}


def _cells(line: str) -> list[str]:
    # split a markdown table row on unescaped pipes
    body = line.strip().strip("|")
    return [c.strip() for c in re.split(r"(?<!\\)\|", body)]


def _section(lines: list[str], start_re: str) -> list[str]:
    out, inside, level = [], False, 0
    for line in lines:
        m = re.match(r"^(#+)\s", line)
        if inside and m and len(m.group(1)) <= level:
            break
        if not inside and re.match(start_re, line):
            inside, level = True, len(m.group(1)) if m else 2
            continue
        if inside:
            out.append(line)
    return out


ID_RE = re.compile(r"\b([A-Z])-(\d+[a-z]?)((?:·\d+[a-z]?)*)")


def row_ids(cell: str) -> set[str]:
    """'H-04·04b' -> {'H-04', 'H-04b'}; 'H-10·17' -> {'H-10', 'H-17'}."""
    ids = set()
    for letter, first, rest in ID_RE.findall(cell):
        ids.add(f"{letter}-{first}")
        ids |= {f"{letter}-{n}" for n in rest.split("·") if n}
    return ids


def cancelled_ids(plan_text: str) -> set[str]:
    ids = set()
    for line in plan_text.splitlines():
        if "취소된 항목" in line:
            head = line.split("취소된 항목")[0]
            head = head[head.rfind(".") + 1:] if "." in head else head
            ids |= row_ids(head)
    return ids


def extract(plan_text: str) -> dict[int, set[str]]:
    """Return {ws_number: {test file names}}."""
    lines = plan_text.splitlines()
    cancelled = cancelled_ids(plan_text)
    owned: dict[int, set[str]] = {n: set() for n in WS_REPOS}

    # 6 R table: header "| ID | 최종값 | 테스트(...) | 소유 |"
    sec6 = _section(lines, r"^##\s+6\.")
    header = None
    for line in sec6:
        if not line.startswith("|"):
            header = None if not line.strip() else header
            continue
        cells = _cells(line)
        if header is None:
            header = cells
            continue
        if set("".join(cells)) <= set("-: "):
            continue
        t_idx = next((i for i, h in enumerate(header) if h.startswith("테스트")), None)
        o_idx = next((i for i, h in enumerate(header) if h.startswith("소유")), None)
        if t_idx is None or o_idx is None or len(cells) <= max(t_idx, o_idx):
            continue
        names = set(TEST_RE.findall(cells[t_idx]))
        for ws in re.findall(r"\d", cells[o_idx].replace("WS-", "")):
            if int(ws) in owned:
                owned[int(ws)] |= names

    # 8 WS tables: "### WS-n ..." then a table whose header has "검증"
    sec8 = _section(lines, r"^##\s+8\.")
    ws, v_idx, header = None, None, None
    for line in sec8:
        m = re.match(r"^###\s+WS-(\d)", line)
        if m:
            ws, v_idx, header = int(m.group(1)), None, None
            continue
        if ws is None or not line.startswith("|"):
            continue
        cells = _cells(line)
        if header is None:
            header = cells
            v_idx = next((i for i, h in enumerate(header) if h.startswith("검증")), None)
            continue
        if v_idx is None or set("".join(cells)) <= set("-: ") or len(cells) <= v_idx:
            continue
        if row_ids(cells[0]) & cancelled:
            continue
        owned[ws] |= set(TEST_RE.findall(cells[v_idx]))
    return owned


def present(repo: Path) -> set[str]:
    found = set()
    stack = [repo]
    while stack:
        d = stack.pop()
        try:
            entries = list(d.iterdir())
        except OSError:
            continue
        for e in entries:
            if e.is_dir():
                if e.name not in SKIP_DIRS:
                    stack.append(e)
            elif TEST_RE.fullmatch(e.name):
                found.add(e.name)
    return found


def ws_of(repo: Path) -> int | None:
    name = repo.resolve().name
    for n, r in WS_REPOS.items():
        if r == name:
            return n
    return None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("plan")
    ap.add_argument("repos", nargs="+")
    ap.add_argument("--json", dest="json_out")
    args = ap.parse_args(argv)
    owned = extract(Path(args.plan).read_text(encoding="utf-8"))
    report, missing_total = {}, 0
    for r in args.repos:
        repo = Path(r)
        n = ws_of(repo)
        if n is None or not repo.is_dir():
            print(f"check_spec_sync: {r}: not a known YGG repo directory", file=sys.stderr)
            return 2
        missing = sorted(owned[n] - present(repo))
        missing_total += len(missing)
        report[WS_REPOS[n]] = {"ws": n, "expected": sorted(owned[n]), "missing": missing}
        print(f"WS-{n} {WS_REPOS[n]}: {len(owned[n])} expected, {len(missing)} missing"
              + (": " + ", ".join(missing) if missing else ""))
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print("check_spec_sync: " + ("OK" if missing_total == 0 else f"FAIL ({missing_total} missing)"))
    return 0 if missing_total == 0 else 1


if __name__ == "__main__":
    sys.exit(main())

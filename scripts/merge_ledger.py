#!/usr/bin/env python3
"""Merge two versions of a single-file JSON ledger (plan section 7.2, category 3).

Usage: merge_ledger.py OURS THEIRS OUT
- object ledgers: key union; on the same key keep the entry with the earlier timestamp
- list ledgers: items keyed by id/key/ref (or their canonical JSON); same rule
Exit 1 when the two files are not the same JSON shape.
"""
from __future__ import annotations

import json
import sys
from typing import Any

TS_KEYS = ("timestamp", "ts", "sent_at", "created_at", "time", "date", "run_date")
ID_KEYS = ("id", "key", "ref", "run_id")


def _ts(entry: Any) -> str:
    if isinstance(entry, dict):
        for k in TS_KEYS:
            if entry.get(k) is not None:
                return str(entry[k])
    return "~"  # sorts after any ISO timestamp: entries without ts lose ties


def _pick(a: Any, b: Any) -> Any:
    return a if _ts(a) <= _ts(b) else b


def _key(item: Any) -> str:
    if isinstance(item, dict):
        for k in ID_KEYS:
            if item.get(k) is not None:
                return f"{k}={item[k]}"
    return json.dumps(item, sort_keys=True, ensure_ascii=False)


def merge(ours: Any, theirs: Any) -> Any:
    if isinstance(ours, dict) and isinstance(theirs, dict):
        out = dict(theirs)
        for k, v in ours.items():
            out[k] = _pick(v, out[k]) if k in out else v
        return dict(sorted(out.items(), key=lambda kv: (_ts(kv[1]), kv[0])))
    if isinstance(ours, list) and isinstance(theirs, list):
        merged: dict[str, Any] = {}
        for item in list(theirs) + list(ours):
            k = _key(item)
            merged[k] = _pick(item, merged[k]) if k in merged else item
        return sorted(merged.values(), key=lambda it: (_ts(it), _key(it)))
    raise ValueError("ledger shapes differ")


def main(argv: list[str]) -> int:
    if len(argv) != 4:
        print(__doc__, file=sys.stderr)
        return 2
    with open(argv[1], encoding="utf-8") as f:
        ours = json.load(f)
    with open(argv[2], encoding="utf-8") as f:
        theirs = json.load(f)
    try:
        out = merge(ours, theirs)
    except ValueError as exc:
        print(f"merge_ledger: {exc}", file=sys.stderr)
        return 1
    with open(argv[3], "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
        f.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))

#!/usr/bin/env python3
"""Summarize failure labels across replay JSONL files.

Reads replays/*.jsonl, counts failure_label values per competition, and prints
the top failure labels. Handles missing/empty replay files gracefully.

Usage:
    python scripts/summarize_failures.py [--top N]
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPLAYS_DIR = ROOT / "replays"


def summarize(top: int) -> int:
    if not REPLAYS_DIR.exists():
        print(f"No replays directory at {REPLAYS_DIR}. Nothing to summarize.")
        return 0

    files = sorted(REPLAYS_DIR.glob("*.jsonl"))
    if not files:
        print("No replay files found. Nothing to summarize.")
        return 0

    per_comp: dict[str, Counter] = defaultdict(Counter)
    overall = Counter()
    total_steps = 0
    total_failures = 0

    for path in files:
        comp = path.stem
        for line in path.read_text().splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                print(f"  warning: skipping malformed line in {path.name}")
                continue
            total_steps += 1
            label = rec.get("failure_label")
            if label:
                per_comp[comp][label] += 1
                overall[label] += 1
                total_failures += 1

    print(f"Scanned {len(files)} replay file(s), {total_steps} step(s), "
          f"{total_failures} labeled failure(s).\n")

    if not overall:
        print("No failure labels recorded yet.")
        return 0

    for comp in sorted(per_comp):
        print(f"[{comp}]")
        for label, count in per_comp[comp].most_common(top):
            print(f"  {count:>4}  {label}")
        print()

    print("[top failure labels overall]")
    for label, count in overall.most_common(top):
        print(f"  {count:>4}  {label}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--top", type=int, default=10, help="show top N labels")
    args = parser.parse_args(argv)
    return summarize(args.top)


if __name__ == "__main__":
    sys.exit(main())

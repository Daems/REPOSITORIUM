#!/usr/bin/env python3
"""Append a validated replay record to replays/{competition_id}.jsonl.

Usage:
    python scripts/log_replay.py \
        --competition-id orbit_wars --run-id r1 --episode-id e1 --step 0 \
        --action "send_fleet target=3" \
        --observation-summary "3 reachable targets, fuel=100" \
        [--legal/--illegal] [--reward 0.5] [--terminal] \
        [--failure-label arrival-misprediction] [--notes "..."]
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parent.parent
REPLAYS_DIR = ROOT / "replays"
SCHEMA_PATH = ROOT / "arena_schema" / "replay_record.schema.json"


def build_record(args: argparse.Namespace) -> dict:
    return {
        "competition_id": args.competition_id,
        "run_id": args.run_id,
        "episode_id": args.episode_id,
        "step": args.step,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "observation_summary": args.observation_summary,
        "action": args.action,
        "legal": args.legal,
        "reward_or_score_delta": args.reward,
        "terminal": args.terminal,
        "failure_label": args.failure_label,
        "notes": args.notes,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--competition-id", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--episode-id", required=True)
    parser.add_argument("--step", type=int, required=True)
    parser.add_argument("--action", required=True)
    parser.add_argument("--observation-summary", required=True)
    parser.add_argument("--legal", dest="legal", action="store_true", default=True)
    parser.add_argument("--illegal", dest="legal", action="store_false")
    parser.add_argument("--reward", type=float, default=None)
    parser.add_argument("--terminal", action="store_true")
    parser.add_argument("--failure-label", default=None)
    parser.add_argument("--notes", default=None)
    args = parser.parse_args(argv)

    record = build_record(args)

    schema = json.loads(SCHEMA_PATH.read_text())
    validator = Draft202012Validator(schema)
    errors = sorted(validator.iter_errors(record), key=lambda e: str(e.path))
    if errors:
        print("Replay record failed validation:")
        for err in errors:
            loc = "/".join(str(p) for p in err.path) or "<root>"
            print(f"  {loc}: {err.message}")
        return 1

    REPLAYS_DIR.mkdir(parents=True, exist_ok=True)
    out_path = REPLAYS_DIR / f"{args.competition_id}.jsonl"
    with out_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record) + "\n")

    print(f"Appended replay record to {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

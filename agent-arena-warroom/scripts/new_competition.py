#!/usr/bin/env python3
"""Create a new competition manifest from a template.

Usage:
    python scripts/new_competition.py --id my_comp --name "My Comp" \
        --category simulation --priority gym [--force]

Refuses to overwrite an existing manifest unless --force is passed.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
MANIFESTS_DIR = ROOT / "manifests"

CATEGORIES = [
    "simulation",
    "prediction",
    "security",
    "skill-lift",
    "strategy",
    "llm-game",
    "hybrid",
]
PRIORITIES = ["sprint", "main-campaign", "secondary-campaign", "gym", "archive"]

ID_RE = re.compile(r"^[a-z0-9_]+$")


def template(comp_id: str, name: str, category: str, priority: str) -> dict:
    return {
        "id": comp_id,
        "name": name,
        "platform": "kaggle",
        "status": "upcoming",
        "category": category,
        "deadline_utc": None,
        "priority": priority,
        "submission_format": None,
        "leaderboard_type": None,
        "local_eval_available": False,
        "starter_code_available": False,
        "identity_verification_required": False,
        "metric": "TODO",
        "risk_level": "low",
        "learning_requirements": [],
        "baseline_policy": "TODO: describe the first legal baseline policy.",
        "failure_families": [],
        "notes": "TODO: orientation. First baseline goal, evidence to collect, what not to overbuild.",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--id", required=True, help="snake_case stable id")
    parser.add_argument("--name", required=True, help="human-readable name")
    parser.add_argument("--category", required=True, choices=CATEGORIES)
    parser.add_argument("--priority", required=True, choices=PRIORITIES)
    parser.add_argument("--force", action="store_true", help="overwrite if exists")
    args = parser.parse_args(argv)

    if not ID_RE.match(args.id):
        print(f"Invalid id '{args.id}': use lowercase letters, digits, underscores.")
        return 2

    MANIFESTS_DIR.mkdir(parents=True, exist_ok=True)
    out_path = MANIFESTS_DIR / f"{args.id}.yaml"
    if out_path.exists() and not args.force:
        print(f"Refusing to overwrite existing manifest: {out_path} (use --force)")
        return 1

    data = template(args.id, args.name, args.category, args.priority)
    out_path.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True))
    print(f"Created {out_path}")
    print("Next: fill in the TODOs, then run scripts/validate_manifests.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())

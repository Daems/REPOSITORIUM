#!/usr/bin/env python3
"""Validate all YAML manifests against manifest.schema.json.

Prints a compact pass/fail report and exits nonzero on any validation failure.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parent.parent
MANIFESTS_DIR = ROOT / "manifests"
SCHEMA_PATH = ROOT / "arena_schema" / "manifest.schema.json"


def load_schema() -> dict:
    return json.loads(SCHEMA_PATH.read_text())


def validate_all() -> int:
    schema = load_schema()
    validator = Draft202012Validator(schema)

    manifest_files = sorted(MANIFESTS_DIR.glob("*.yaml")) + sorted(
        MANIFESTS_DIR.glob("*.yml")
    )
    if not manifest_files:
        print("No manifest files found in", MANIFESTS_DIR)
        return 1

    failures = 0
    for path in manifest_files:
        try:
            data = yaml.safe_load(path.read_text())
        except yaml.YAMLError as exc:
            print(f"FAIL  {path.name}: YAML parse error: {exc}")
            failures += 1
            continue

        errors = sorted(validator.iter_errors(data), key=lambda e: e.path)
        if errors:
            failures += 1
            print(f"FAIL  {path.name}")
            for err in errors:
                loc = "/".join(str(p) for p in err.path) or "<root>"
                print(f"        {loc}: {err.message}")
        else:
            # Sanity: filename stem should match id.
            stem = path.stem
            if isinstance(data, dict) and data.get("id") != stem:
                failures += 1
                print(f"FAIL  {path.name}: id '{data.get('id')}' != filename stem '{stem}'")
            else:
                print(f"PASS  {path.name}")

    total = len(manifest_files)
    print(f"\n{total - failures}/{total} manifests valid.")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(validate_all())

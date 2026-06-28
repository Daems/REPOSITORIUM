"""Validate that every manifest YAML file conforms to manifest.schema.json."""
from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parent.parent
MANIFESTS_DIR = ROOT / "manifests"
SCHEMA_PATH = ROOT / "arena_schema" / "manifest.schema.json"

EXPECTED_IDS = {
    "orbit_wars",
    "ai_agent_security",
    "benchflow_skill_lift",
    "ptcg_strategy",
    "lux_ai_s3",
    "lux_ai_s2",
    "llm_20_questions",
    "spooky_author_id",
}


def manifest_paths() -> list[Path]:
    return sorted(MANIFESTS_DIR.glob("*.yaml"))


@pytest.fixture(scope="module")
def validator() -> Draft202012Validator:
    schema = json.loads(SCHEMA_PATH.read_text())
    return Draft202012Validator(schema)


def test_expected_manifests_present():
    found = {p.stem for p in manifest_paths()}
    missing = EXPECTED_IDS - found
    assert not missing, f"missing manifests: {missing}"


@pytest.mark.parametrize("path", manifest_paths(), ids=lambda p: p.stem)
def test_manifest_validates(path: Path, validator: Draft202012Validator):
    data = yaml.safe_load(path.read_text())
    errors = sorted(validator.iter_errors(data), key=lambda e: str(e.path))
    assert not errors, "; ".join(f"{list(e.path)}: {e.message}" for e in errors)


@pytest.mark.parametrize("path", manifest_paths(), ids=lambda p: p.stem)
def test_manifest_id_matches_filename(path: Path):
    data = yaml.safe_load(path.read_text())
    assert data["id"] == path.stem

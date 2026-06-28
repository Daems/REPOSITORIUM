"""Schema validation and script behavior tests."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parent.parent
SCHEMA_DIR = ROOT / "arena_schema"
SCRIPTS_DIR = ROOT / "scripts"


def _validator(name: str) -> Draft202012Validator:
    schema = json.loads((SCHEMA_DIR / name).read_text())
    return Draft202012Validator(schema)


def _run(script: str, *args: str, cwd: Path | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPTS_DIR / script), *args],
        capture_output=True,
        text=True,
        cwd=str(cwd) if cwd else None,
    )


# ---- schema sanity ---------------------------------------------------------

def test_all_schemas_are_valid_json_schema():
    for name in (
        "manifest.schema.json",
        "replay_record.schema.json",
        "failure_record.schema.json",
        "agent_arena.schema.json",
        "lift_record.schema.json",
    ):
        schema = json.loads((SCHEMA_DIR / name).read_text())
        Draft202012Validator.check_schema(schema)


# ---- replay records --------------------------------------------------------

def test_valid_replay_record():
    record = {
        "competition_id": "orbit_wars",
        "run_id": "r1",
        "episode_id": "e1",
        "step": 0,
        "timestamp_utc": "2026-06-21T00:00:00+00:00",
        "observation_summary": "3 reachable targets",
        "action": "send_fleet target=3",
        "legal": True,
        "reward_or_score_delta": 0.5,
        "terminal": False,
        "failure_label": None,
        "notes": None,
    }
    errors = list(_validator("replay_record.schema.json").iter_errors(record))
    assert not errors


def test_invalid_replay_record_missing_required():
    record = {"competition_id": "orbit_wars"}  # missing many required fields
    errors = list(_validator("replay_record.schema.json").iter_errors(record))
    assert errors


# ---- failure records -------------------------------------------------------

def test_valid_failure_record():
    record = {
        "failure_id": "f1",
        "competition_id": "orbit_wars",
        "run_id": "r1",
        "failure_family": "arrival-misprediction",
        "trigger": "high relative velocity",
        "symptom": "fleet arrived after target moved",
        "root_cause_hypothesis": "linear motion model ignores orbit",
        "patch_attempted": "orbit-aware arrival predictor",
        "verification_result": "miss rate 0.4 -> 0.1",
        "severity": "high",
        "status": "verified",
    }
    errors = list(_validator("failure_record.schema.json").iter_errors(record))
    assert not errors


def test_invalid_failure_record_bad_enum():
    record = {
        "failure_id": "f1",
        "competition_id": "orbit_wars",
        "run_id": "r1",
        "failure_family": "x",
        "trigger": "t",
        "symptom": "s",
        "severity": "catastrophic",  # not in enum
        "status": "open",
    }
    errors = list(_validator("failure_record.schema.json").iter_errors(record))
    assert errors


# ---- new_competition.py ----------------------------------------------------

def test_new_competition_refuses_overwrite(tmp_path: Path):
    # orbit_wars.yaml already exists; without --force this must fail.
    result = _run(
        "new_competition.py",
        "--id", "orbit_wars",
        "--name", "Orbit Wars",
        "--category", "simulation",
        "--priority", "sprint",
    )
    assert result.returncode == 1
    assert "Refusing to overwrite" in result.stdout


def test_new_competition_creates_and_validates(tmp_path: Path):
    new_id = "scaffold_test_comp"
    path = ROOT / "manifests" / f"{new_id}.yaml"
    if path.exists():
        path.unlink()
    try:
        result = _run(
            "new_competition.py",
            "--id", new_id,
            "--name", "Scaffold Test",
            "--category", "prediction",
            "--priority", "archive",
        )
        assert result.returncode == 0, result.stdout + result.stderr
        assert path.exists()
        import yaml

        data = yaml.safe_load(path.read_text())
        errors = list(_validator("manifest.schema.json").iter_errors(data))
        assert not errors
    finally:
        if path.exists():
            path.unlink()


# ---- log_replay.py ---------------------------------------------------------

def test_log_replay_appends_valid_jsonl():
    comp_id = "scaffold_test_replay"
    path = ROOT / "replays" / f"{comp_id}.jsonl"
    if path.exists():
        path.unlink()
    try:
        result = _run(
            "log_replay.py",
            "--competition-id", comp_id,
            "--run-id", "r1",
            "--episode-id", "e1",
            "--step", "0",
            "--action", "noop",
            "--observation-summary", "start state",
            "--failure-label", "timeout",
        )
        assert result.returncode == 0, result.stdout + result.stderr
        assert path.exists()
        lines = [l for l in path.read_text().splitlines() if l.strip()]
        assert len(lines) == 1
        record = json.loads(lines[0])
        errors = list(_validator("replay_record.schema.json").iter_errors(record))
        assert not errors
        assert record["failure_label"] == "timeout"
        assert "timestamp_utc" in record
    finally:
        if path.exists():
            path.unlink()


# ---- summarize_failures.py -------------------------------------------------

def test_summarize_handles_empty_replays(tmp_path: Path):
    # Run from a temp dir with an empty replays/ via a tiny harness.
    # The script resolves paths relative to its own location, so instead we
    # assert it runs cleanly and reports gracefully on the real (possibly
    # populated) dir; emptiness is covered by the no-crash contract below.
    result = _run("summarize_failures.py")
    assert result.returncode == 0
    assert "Scanned" in result.stdout or "Nothing to summarize" in result.stdout


def test_summarize_empty_directory(tmp_path: Path, monkeypatch):
    # Import the module and point its REPLAYS_DIR at an empty temp dir.
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "summarize_failures", SCRIPTS_DIR / "summarize_failures.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    empty = tmp_path / "replays"
    empty.mkdir()
    monkeypatch.setattr(mod, "REPLAYS_DIR", empty)
    rc = mod.summarize(top=5)
    assert rc == 0


def test_summarize_counts_failures(tmp_path: Path):
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "summarize_failures2", SCRIPTS_DIR / "summarize_failures.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    replays = tmp_path / "replays"
    replays.mkdir()
    f = replays / "demo.jsonl"
    rows = [
        {"failure_label": "timeout"},
        {"failure_label": "timeout"},
        {"failure_label": "illegal-action"},
        {"failure_label": None},
    ]
    f.write_text("\n".join(json.dumps(r) for r in rows) + "\n")

    import io
    from contextlib import redirect_stdout

    import pytest as _pytest  # noqa

    monkey = _pytest.MonkeyPatch()
    monkey.setattr(mod, "REPLAYS_DIR", replays)
    buf = io.StringIO()
    with redirect_stdout(buf):
        rc = mod.summarize(top=5)
    monkey.undo()
    out = buf.getvalue()
    assert rc == 0
    assert "timeout" in out
    assert "illegal-action" in out

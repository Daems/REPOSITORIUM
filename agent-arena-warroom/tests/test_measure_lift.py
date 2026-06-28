"""Tests for the skill-lift measurement harness."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "measure_lift.py"
SCHEMA_PATH = ROOT / "arena_schema" / "lift_record.schema.json"
DEMO = ROOT / "tasksets" / "okf_skill_lift_demo.yaml"


def load_module():
    spec = importlib.util.spec_from_file_location("measure_lift", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(SCRIPT), *args],
                          capture_output=True, text=True)


def test_records_validate_against_schema():
    mod = load_module()
    import yaml

    taskset = yaml.safe_load(DEMO.read_text())
    records = mod.evaluate(taskset, mod.recorded_runner, 1e-9)
    validator = Draft202012Validator(json.loads(SCHEMA_PATH.read_text()))
    for rec in records:
        errors = list(validator.iter_errors(rec))
        assert not errors, f"{rec['task_id']}: {[e.message for e in errors]}"


def test_lift_orientation_higher_is_better():
    mod = load_module()
    taskset = {
        "suite_id": "s", "competition_id": "benchflow_skill_lift", "skill": "k",
        "metric": "score", "higher_is_better": True,
        "tasks": [{"task_id": "t", "baseline_score": 0.4, "with_skill_score": 0.7}],
    }
    rec = mod.evaluate(taskset, mod.recorded_runner, 1e-9)[0]
    assert abs(rec["lift"] - 0.3) < 1e-9
    assert rec["improved"] and not rec["regressed"]


def test_lift_orientation_lower_is_better():
    """For metrics like logloss, a lower with-skill score is an improvement."""
    mod = load_module()
    taskset = {
        "suite_id": "s", "competition_id": "spooky_author_id", "skill": "k",
        "metric": "logloss", "higher_is_better": False,
        "tasks": [{"task_id": "t", "baseline_score": 0.90, "with_skill_score": 0.60}],
    }
    rec = mod.evaluate(taskset, mod.recorded_runner, 1e-9)[0]
    assert abs(rec["lift"] - 0.30) < 1e-9  # 0.90 - 0.60, oriented positive = better
    assert rec["improved"]


def test_summarize_counts_wins_ties_regressions():
    mod = load_module()
    import yaml

    taskset = yaml.safe_load(DEMO.read_text())
    records = mod.evaluate(taskset, mod.recorded_runner, 1e-9)
    s = mod.summarize(records)
    assert s["n"] == 5
    assert s["wins"] == 3
    assert s["ties"] == 1
    assert s["regressions"] == ["minimal_routing_only"]
    assert s["mean_lift"] > 0


def test_cli_writes_ledger(tmp_path: Path):
    out = tmp_path / "lift"
    res = _run("--taskset", str(DEMO), "--out", str(out))
    assert res.returncode == 0, res.stdout + res.stderr
    ledger = out / "okf_skill_lift_demo.jsonl"
    assert ledger.exists()
    lines = [l for l in ledger.read_text().splitlines() if l.strip()]
    assert len(lines) == 5
    rec = json.loads(lines[0])
    validator = Draft202012Validator(json.loads(SCHEMA_PATH.read_text()))
    assert not list(validator.iter_errors(rec))


def test_gate_fails_on_regression_with_zero_tolerance():
    res = _run("--taskset", str(DEMO), "--no-write", "--gate", "--max-regressions", "0")
    assert res.returncode == 1
    assert "gate: FAIL" in res.stdout


def test_gate_passes_when_regressions_within_tolerance():
    res = _run("--taskset", str(DEMO), "--no-write", "--gate", "--max-regressions", "1")
    assert res.returncode == 0
    assert "gate: PASS" in res.stdout


def test_custom_runner_module(tmp_path: Path):
    runner = tmp_path / "myrunner.py"
    runner.write_text(
        "def run_task(task, condition):\n"
        "    return 1.0 if condition == 'with_skill' else 0.0\n"
    )
    taskset = tmp_path / "ts.yaml"
    taskset.write_text(
        "suite_id: custom\n"
        "competition_id: benchflow_skill_lift\n"
        "skill: k\n"
        "metric: score\n"
        "higher_is_better: true\n"
        "tasks:\n"
        "  - task_id: a\n"
    )
    res = _run("--taskset", str(taskset), "--out", str(tmp_path / "l"),
               "--runner-module", f"{runner}::run_task")
    assert res.returncode == 0, res.stdout + res.stderr
    assert "mean lift       +1.0000" in res.stdout

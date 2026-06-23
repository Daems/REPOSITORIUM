#!/usr/bin/env python3
"""Measure skill lift: run a task set baseline-vs-with-skill and report the delta.

Reads a task-set YAML, scores each task under two conditions ("baseline" without
the skill and "with_skill"), computes per-task and aggregate lift (oriented so
positive always means better), validates each result against lift_record.schema
.json, appends a JSONL ledger under reports/lift/{suite_id}.jsonl, and prints a
compact summary with wins / ties / regressions.

Runners
-------
By default the built-in "recorded" runner reads `baseline_score` and
`with_skill_score` straight from the task set, so this is fully runnable offline
with no LLM and no network. To wire a live agent, pass:

    --runner-module path/to/runner.py::run_task

where `run_task(task: dict, condition: str) -> float` returns a score for the
given task under condition "baseline" or "with_skill".

Usage:
    python scripts/measure_lift.py --taskset tasksets/okf_skill_lift_demo.yaml
    python scripts/measure_lift.py --taskset ts.yaml --gate --max-regressions 0
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

import yaml
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parent.parent
SCHEMA_PATH = ROOT / "arena_schema" / "lift_record.schema.json"
DEFAULT_OUT = ROOT / "reports" / "lift"

Runner = Callable[[dict, str], float]


def recorded_runner(task: dict, condition: str) -> float:
    """Read a pre-recorded score from the task definition."""
    key = "baseline_score" if condition == "baseline" else "with_skill_score"
    if key not in task:
        raise KeyError(f"task {task.get('task_id')!r} missing '{key}' for recorded runner")
    return float(task[key])


def load_runner_module(spec: str) -> Runner:
    """Load `path.py::func` as a runner callable."""
    if "::" not in spec:
        raise ValueError("runner-module must be 'path/to/file.py::function_name'")
    path_str, func_name = spec.split("::", 1)
    path = Path(path_str)
    mod_spec = importlib.util.spec_from_file_location(path.stem, path)
    if mod_spec is None or mod_spec.loader is None:
        raise ImportError(f"cannot load runner module from {path}")
    module = importlib.util.module_from_spec(mod_spec)
    mod_spec.loader.exec_module(module)
    func = getattr(module, func_name)
    return func  # type: ignore[return-value]


def evaluate(taskset: dict, runner: Runner, tie_epsilon: float) -> list[dict]:
    suite_id = taskset["suite_id"]
    competition_id = taskset["competition_id"]
    skill = taskset["skill"]
    metric = taskset.get("metric", "score")
    higher_is_better = bool(taskset.get("higher_is_better", True))
    now = datetime.now(timezone.utc).isoformat()

    records: list[dict] = []
    for task in taskset["tasks"]:
        base = runner(task, "baseline")
        with_skill = runner(task, "with_skill")
        # Orient so positive lift always means "better".
        lift = (with_skill - base) if higher_is_better else (base - with_skill)
        records.append(
            {
                "suite_id": suite_id,
                "competition_id": competition_id,
                "skill": skill,
                "task_id": task["task_id"],
                "metric": metric,
                "higher_is_better": higher_is_better,
                "baseline_score": base,
                "with_skill_score": with_skill,
                "lift": lift,
                "improved": lift > tie_epsilon,
                "regressed": lift < -tie_epsilon,
                "timestamp_utc": now,
                "notes": task.get("notes"),
            }
        )
    return records


def summarize(records: list[dict]) -> dict:
    n = len(records)
    wins = sum(1 for r in records if r["improved"])
    regressions = [r["task_id"] for r in records if r["regressed"]]
    ties = n - wins - len(regressions)
    mean_lift = sum(r["lift"] for r in records) / n if n else 0.0
    mean_base = sum(r["baseline_score"] for r in records) / n if n else 0.0
    mean_with = sum(r["with_skill_score"] for r in records) / n if n else 0.0
    return {
        "n": n,
        "wins": wins,
        "ties": ties,
        "regressions": regressions,
        "mean_baseline": mean_base,
        "mean_with_skill": mean_with,
        "mean_lift": mean_lift,
    }


def print_summary(taskset: dict, records: list[dict], s: dict) -> None:
    print(f"skill-lift: {taskset['skill']}  (suite {taskset['suite_id']}, "
          f"competition {taskset['competition_id']})")
    print(f"  metric={records[0]['metric']} higher_is_better={records[0]['higher_is_better']}")
    print(f"  tasks={s['n']}  wins={s['wins']}  ties={s['ties']}  "
          f"regressions={len(s['regressions'])}")
    print(f"  mean baseline   {s['mean_baseline']:+.4f}")
    print(f"  mean with-skill {s['mean_with_skill']:+.4f}")
    print(f"  mean lift       {s['mean_lift']:+.4f}")
    for r in records:
        tag = "win " if r["improved"] else ("REGR" if r["regressed"] else "tie ")
        print(f"    [{tag}] {r['task_id']:<28} {r['lift']:+.4f}")
    if s["regressions"]:
        print(f"  regressions: {', '.join(s['regressions'])}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--taskset", required=True, help="path to a task-set YAML")
    parser.add_argument("--out", default=str(DEFAULT_OUT),
                        help="directory for the JSONL ledger (default reports/lift)")
    parser.add_argument("--runner-module", default=None,
                        help="custom runner as 'file.py::func'; default is recorded")
    parser.add_argument("--tie-epsilon", type=float, default=1e-9,
                        help="abs lift <= this counts as a tie")
    parser.add_argument("--gate", action="store_true",
                        help="exit nonzero unless mean lift > 0 and regressions <= --max-regressions")
    parser.add_argument("--max-regressions", type=int, default=0,
                        help="max regressions allowed when --gate is set (default 0)")
    parser.add_argument("--no-write", action="store_true",
                        help="compute and print but do not write the ledger")
    args = parser.parse_args(argv)

    taskset = yaml.safe_load(Path(args.taskset).read_text())
    if not taskset or not taskset.get("tasks"):
        print(f"Task set {args.taskset} has no tasks.")
        return 2

    runner = load_runner_module(args.runner_module) if args.runner_module else recorded_runner
    records = evaluate(taskset, runner, args.tie_epsilon)

    # Validate every record before writing — a malformed ledger is worthless.
    validator = Draft202012Validator(json.loads(SCHEMA_PATH.read_text()))
    for rec in records:
        errors = sorted(validator.iter_errors(rec), key=lambda e: str(e.path))
        if errors:
            print(f"Lift record for task {rec['task_id']} failed validation:")
            for err in errors:
                loc = "/".join(str(p) for p in err.path) or "<root>"
                print(f"  {loc}: {err.message}")
            return 1

    if not args.no_write:
        out_dir = Path(args.out)
        out_dir.mkdir(parents=True, exist_ok=True)
        out_path = out_dir / f"{taskset['suite_id']}.jsonl"
        with out_path.open("a", encoding="utf-8") as fh:
            for rec in records:
                fh.write(json.dumps(rec) + "\n")
        print(f"Wrote {len(records)} lift record(s) to {out_path}\n")

    s = summarize(records)
    print_summary(taskset, records, s)

    if args.gate:
        ok = s["mean_lift"] > 0 and len(s["regressions"]) <= args.max_regressions
        verdict = "PASS" if ok else "FAIL"
        print(f"\ngate: {verdict} (mean_lift>{0}? {s['mean_lift'] > 0}; "
              f"regressions {len(s['regressions'])}<={args.max_regressions}? "
              f"{len(s['regressions']) <= args.max_regressions})")
        return 0 if ok else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

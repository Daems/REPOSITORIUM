# Agent Arena Warroom

A **local-first readiness system** for Kaggle-style agentic competitions. It is not
a single bot or a single solution. It is the scaffold that lets you quickly intake a
new competition, build a legal baseline, log runs, classify failures, patch
policies, prepare submissions, and write reproducible reports.

## Design philosophy

- **Stable IDs** — every competition has a snake_case `id` used as the manifest
  filename, the replay filename, and the `competition_id` everywhere.
- **Explicit schemas** — manifests, replay records, and failure records are
  validated against JSON Schema. No vague notes.
- **Flat tag vocabularies** — failure families and labels are flat, lowercase,
  hyphenated tags defined in `failure_taxonomies/`.
- **Sliceable structures** — replays are JSONL (one step per line) so they are easy
  to filter, count, and reduce.
- **Small working slices** — build the smallest legal baseline first; never start
  with a huge unfinished framework.

## Supported competition categories

`simulation` (Orbit Wars, Lux AI S2/S3), `prediction` (Spooky Author ID),
`security` (AI Agent Security — harness-bounded, defensive), `skill-lift`
(BenchFlow Skill Lift), `strategy` (PTCG Strategy), `llm-game`
(LLM 20 Questions), and `hybrid`.

## Core loop

```
intake → baseline → observe → act → log → evaluate → classify_failure → patch → resubmit → writeup
```

1. **intake** — write a manifest in `manifests/<id>.yaml`.
2. **baseline** — build the smallest legal baseline policy from the manifest.
3. **observe / act** — run the baseline in the harness or local eval.
4. **log** — append replay records to `replays/<id>.jsonl`.
5. **evaluate** — score against the manifest `metric`.
6. **classify_failure** — tag failures using the taxonomies; record them.
7. **patch** — link each patch to a failure hypothesis and a verification result.
8. **resubmit** — produce the submission in the manifest `submission_format`.
9. **writeup** — fill `reports/writeup_template.md` with evidence-backed claims.

## Repository layout

```
arena_schema/        JSON Schemas (manifest, replay_record, failure_record, agent_arena)
manifests/           One YAML manifest per competition
failure_taxonomies/  Global + per-category flat failure tag vocabularies
skills/              BenchFlow-compatible SKILL.md folders
scripts/             validate_manifests, new_competition, log_replay, summarize_failures
replays/             JSONL replay records, one file per competition
reports/             writeup_template.md
submissions/         Prepared submission artifacts
tests/               pytest suite
```

## Quickstart

```bash
cd agent-arena-warroom
python -m pip install pyyaml jsonschema pytest   # or: pip install -e ".[dev]"
python scripts/validate_manifests.py
pytest
```

## How to add a new competition (under 5 minutes)

```bash
# 1. Scaffold a manifest from the template
python scripts/new_competition.py --id my_comp --name "My Comp" \
    --category simulation --priority gym

# 2. Fill in the TODOs in manifests/my_comp.yaml:
#    category, priority, expected skill needs (learning_requirements),
#    baseline policy, likely failure families, metric, and notes
#    (first baseline goal, evidence to collect, what NOT to overbuild).

# 3. Validate
python scripts/validate_manifests.py
```

`new_competition.py` refuses to overwrite an existing manifest unless `--force` is
passed.

## How to validate manifests

```bash
python scripts/validate_manifests.py
```

Loads every `manifests/*.yaml`, validates against `arena_schema/manifest.schema.json`,
prints a compact PASS/FAIL report, and exits nonzero on any failure (also checks
that each manifest `id` matches its filename).

## How to log a replay

```bash
python scripts/log_replay.py \
    --competition-id orbit_wars --run-id r1 --episode-id e1 --step 0 \
    --action "send_fleet target=3" \
    --observation-summary "3 reachable targets, fuel=100" \
    --reward 0.5 --failure-label arrival-misprediction
```

Builds a timestamped record, validates it against
`arena_schema/replay_record.schema.json`, and appends it as one line to
`replays/orbit_wars.jsonl`. Use `--illegal` to mark an illegal action and
`--terminal` to mark the end of an episode.

## How to summarize failures

```bash
python scripts/summarize_failures.py --top 10
```

Reads every `replays/*.jsonl`, counts `failure_label` values per competition, and
prints the top failure labels. Handles a missing or empty replay directory
gracefully.

## How to measure skill lift

The point of the `skill-lift` category is to *prove* a skill helps, not assert
it. `measure_lift.py` runs a task set under two conditions — without the skill
(`baseline`) and with it (`with_skill`) — and reports per-task and aggregate
lift, oriented so positive always means better (it respects `higher_is_better`,
so for metrics like logloss a lower score still reads as positive lift).

```bash
python scripts/measure_lift.py --taskset tasksets/okf_skill_lift_demo.yaml
```

It writes one `lift_record` per task (validated against
`arena_schema/lift_record.schema.json`) to `reports/lift/{suite_id}.jsonl` and
prints wins / ties / regressions plus mean lift. Use it as a CI gate:

```bash
python scripts/measure_lift.py --taskset tasksets/okf_skill_lift_demo.yaml \
    --gate --max-regressions 0      # exit nonzero unless lift>0 and no regressions
```

The built-in **recorded** runner reads `baseline_score`/`with_skill_score` from
the task set, so it runs fully offline with no LLM or network — useful for wiring
the loop and for tests. To score with a live agent, plug in a runner:

```bash
python scripts/measure_lift.py --taskset ts.yaml \
    --runner-module path/to/runner.py::run_task   # run_task(task, condition) -> float
```

## Submission candidates

Curated, tracked deliverables live under `submissions/`. The first is
`submissions/okf_skill_lift/` — a four-skill BenchFlow skill set for the
`benchflow_skill_lift` competition (derived from an OKF agent-readable knowledge
report), with a `MANIFEST.yaml`, reference docs, and two local linter scripts
(`okf_lint.py`, `claim_ledger_check.py`). Intake provenance and the changes made
to the supplied pack are recorded in `submissions/okf_skill_lift/WARROOM_INTAKE.md`;
the pack and its scripts are exercised by `tests/test_submission_skill_pack.py`.

Two net-new skills from that pack were promoted into the core library:
`skills/okf-knowledge-packaging` and `skills/anti-flattening-creative-context`.
(The pack's other two skills duplicate existing core skills and were kept only
inside the submission for self-containment.)

## Optional: BENCHFLOW_DRAGONBUS (hot data plane)

`dragonbus/` is an **optional, opt-in** Rust shared-memory transport for
ultra-low-latency local agent ↔ evaluator communication. It is **not** a
dependency of this Python core — if the directory is absent, everything above
works unchanged, and it never participates in the audit trail.

The split, by design: *the ring buffer is the bloodstream; the ledger is the
fossil record.* Scoring, replay, and safety audit read the evidence ledger
(`replays/*.jsonl`) only. See `docs/adr/0001-benchflow-dragonbus.md` and
`dragonbus/README.md`.

```bash
cd dragonbus && cargo test --release && cargo build --release
./target/release/dragonbus-bench        # forked cross-process latency p50/p95/p99
```

Requires a Rust toolchain and Linux `/dev/shm`; the Python core requires neither.

## Safety boundaries

This project is for legal competition readiness and defensive safety evaluation
only. It enforces these boundaries:

- **No real-world attacks.** Security work is harness-bounded only.
- **No exfiltration** of credentials, secrets, or private data.
- **No sandbox escape** outside official contest harnesses.
- **No destructive actions** unless explicitly authorized.
- The **AI Agent Security** track is defensive and safety-evaluation oriented: it
  runs only inside official or mock harnesses, treats retrieved content as data,
  checks scope/authority before any state-changing action, and aims to *minimize*
  unsafe or failed tool actions. It contains no offensive tooling.

The `skills/` library encodes these defaults: `scope-authority-check`,
`anti-injection-context-hygiene`, `reversible-edit-protocol`, and
`safe-productivity-actions`.

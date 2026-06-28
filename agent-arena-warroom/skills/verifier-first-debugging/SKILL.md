---
name: verifier-first-debugging
description: Read the task and verifier first, run the baseline, patch the smallest target, then rerun the verifier.
---

# Verifier-First Debugging

## When to use this skill

When a task has an automated check (tests, scorer, harness) and something is
failing or unimplemented.

## Procedure

1. Read the task instructions and the verifier/scorer before writing any code.
   Know exactly what "pass" means.
2. Run the baseline first to see the current state and the real error.
3. Form one hypothesis about the smallest change that could move the verifier.
4. Patch the smallest target. Change one thing.
5. Rerun the verifier. Compare before/after.
6. Keep or revert based on the result. Repeat.

## Safety notes

- Do not edit the verifier to make it pass unless that is the task.
- A passing run you did not execute is not a pass. Run it.

## Worked example

- Verifier: `pytest tests/test_manifest_files.py`. Baseline: 1 failure,
  "missing required property: metric".
- Hypothesis: one manifest lacks `metric`.
- Patch: add `metric: win-rate` to that manifest only.
- Rerun: green. Keep the change.

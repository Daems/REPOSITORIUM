---
name: reversible-edit-protocol
description: Inspect before modifying, plan the change, make a minimal patch, verify, and summarize.
---

# Reversible Edit Protocol

## When to use this skill

Any time you modify files, configuration, or state that someone else relies on.

## Procedure

1. Inspect the target first. Read what exists; understand why it is there.
2. Plan the smallest change that achieves the goal. Prefer additive over
   destructive.
3. Ensure reversibility: work on a branch, keep the original recoverable (version
   control, backup, or a documented prior value).
4. Make the minimal patch. Avoid drive-by reformatting.
5. Verify the change does what you intended and nothing else.
6. Summarize what changed and how to undo it.

## Safety notes

- If what you find contradicts how the target was described, stop and surface it
  instead of overwriting.
- Never delete or overwrite something you did not create without explicit authority.

## Worked example

- Goal: fix a typo in `manifests/orbit_wars.yaml`.
- Inspect: confirm the typo, confirm the file validates otherwise.
- Patch: change only that line.
- Verify: `python scripts/validate_manifests.py` passes.
- Summary: "Fixed metric typo in orbit_wars.yaml; revert with git checkout."

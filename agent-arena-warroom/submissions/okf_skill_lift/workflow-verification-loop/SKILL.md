---
name: workflow-verification-loop
description: Plan, execute incrementally, and verify generated artifacts against the requested end state before claiming success.
---

# Workflow Verification Loop

Use this skill when a task has multiple steps, generated files, structured output, code, data transformation, or deterministic pass/fail criteria.

## Loop

1. Parse the requested end state.
   - Required files
   - Required fields
   - Required calculations
   - Forbidden shortcuts
   - Time/date anchors

2. Draft a tiny execution plan.
   - Prefer 3-7 steps.
   - Identify dependencies and validation checks.
   - Do not over-plan if the task is simple.

3. Execute incrementally.
   - Make small changes.
   - Use scripts for repeatable transformations.
   - Keep generated outputs in requested locations.

4. Verify with independent checks.
   - Re-open generated files.
   - Recompute key totals.
   - Validate schemas.
   - Run tests when available.

5. Repair only observed failures.
   - Do not rewrite everything blindly.
   - Preserve working artifacts.
   - Stop when verifier-facing requirements are satisfied.

6. Final response.
   - State what was produced.
   - Mention unresolved uncertainty.
   - Avoid claiming success without checks.

## Anti-loop rules

- Do not repeat identical failed commands more than twice.
- If a tool is missing, use a pinned lightweight alternative or explain the limitation.
- If tests fail, read the failure before editing.
- If output criteria conflict, satisfy explicit task instructions first.

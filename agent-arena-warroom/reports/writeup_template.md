# Writeup: <competition_id> — <run_id>

> Reproducible report. Every claim links to a record (replay/failure id, file:line,
> or metric). Keep it concrete.

## 1. Summary

- Competition: `<id>` (<category>, priority <priority>)
- Run: `<run_id>`
- Headline result: <metric before> → <metric after>
- Status: <draft | submitted | archived>

## 2. Setup

- Baseline policy used: <one line; link to manifest `baseline_policy`>
- Environment / harness: <official | mock | local-eval>
- Config: <key knobs>

## 3. What happened (evidence)

| Claim | Evidence | Confidence |
| --- | --- | --- |
| <claim> | `replays/<id>.jsonl` run `<run_id>` … | low/med/high |

## 4. Failures classified

| failure_id | family | trigger | symptom | severity | status |
| --- | --- | --- | --- | --- | --- |
| <id> | <family> | <trigger> | <symptom> | <sev> | <status> |

## 5. Patches and verification

| Patch | Linked failure | Hypothesis | Verification result |
| --- | --- | --- | --- |
| <patch> | <failure_id> | <hypothesis> | <before → after> |

## 6. Reproduce

```bash
python scripts/validate_manifests.py
# log / replay commands used for this run
python scripts/summarize_failures.py
```

## 7. Next slice

- <smallest next improvement, with the metric it should move>

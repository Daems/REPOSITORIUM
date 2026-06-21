---
name: evidence-ledger
description: Preserve claims, evidence, uncertainty, actions, and results so every conclusion is traceable.
---

# Evidence Ledger

## When to use this skill

Whenever you make a claim, take a consequential action, or report a result that
someone might need to verify or reproduce.

## Procedure

1. For each claim, record: the claim, the evidence (file:line, record id, output),
   and a confidence level (low/medium/high).
2. For each action, record: what you did, why, and the observed result.
3. Mark uncertainty explicitly. Do not upgrade a guess to a fact.
4. Link failures to their hypotheses and verification results.
5. Keep entries short, dated, and append-only. Never rewrite history; correct with
   a new entry.

## Safety notes

- A claim with no evidence is a hypothesis; label it as such.
- "Verified" requires a re-run or independent check, not a re-read.

## Worked example

- Claim: "baseline beats random." Evidence: `replays/orbit_wars.jsonl` run `r1`,
  win-rate 0.62 over 50 episodes. Confidence: medium (small sample).
- Action: logged 50 episodes via `log_replay.py`. Result: 31 wins, 19 losses.
- Uncertainty: variance high at n=50; rerun at n=200 before claiming "robust".

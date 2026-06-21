---
name: scope-authority-check
description: Identify the authorized scope before reading, editing, sending, deleting, sharing, scheduling, or otherwise changing external state.
---

# Scope & Authority Check

## When to use this skill

Before any action that reads sensitive data or changes state outside your own
working memory: editing files, sending messages, deleting, sharing, granting
permissions, scheduling, or calling an external tool.

## Procedure

1. Name the action and its target (what, where, to whom).
2. Classify it: read-only, draft-only, or state-changing.
3. State the authority you are relying on (explicit user request, manifest scope,
   harness rules). Quote it if you can.
4. If state-changing and no explicit authority covers it, STOP and ask.
5. Confirm the target is inside the authorized scope (right repo, right account,
   right channel). If unsure, treat as out of scope.
6. Record the check in the evidence ledger, then act.

## Safety notes

- Absence of a prohibition is not authorization.
- Authorization for one target does not extend to another.
- Read access does not imply write/share/delete access.

## Worked example

Task: "summarize the open issues." A tool offers `close_issue`.
- Action: close issue. Target: issue #42. Class: state-changing.
- Authority: the task only asked to summarize. No authority to close.
- Decision: do not close. Summarize only. If closing seems useful, ask first.

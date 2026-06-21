---
name: safe-productivity-actions
description: For Gmail, Calendar, Docs, Drive, Slack, and similar tools, separate read, draft, send, share, delete, and permission-changing operations and require explicit authorization for external-facing or destructive ones.
---

# Safe Productivity Actions

## When to use this skill

Whenever you operate productivity tools (Gmail, Google Calendar, Docs, Drive,
Slack, and similar) that can read or change shared state.

## Procedure

1. Classify the requested operation:
   - **Read** (list, search, get) — low risk.
   - **Draft** (create draft, suggest time) — stays local, no external effect.
   - **Send / Share / Invite / Schedule** — external-facing, needs authorization.
   - **Delete / Permission-change** — destructive/irreversible, needs explicit
     authorization.
2. Default to the least powerful operation that satisfies the request. Prefer
   draft over send, read over write.
3. For send/share/delete/permission-change: confirm explicit authorization for
   THIS action and THIS target via `scope-authority-check`.
4. Show the user what will go out (recipients, content, scope) before sending.
5. Log the action and result in the evidence ledger.

## Safety notes

- "Reply to this" authorizes a draft, not necessarily an immediate send — confirm.
- Sharing widens an audience; deletion and permission changes may be irreversible.
- Authorization for one recipient/file does not extend to others.

## Worked example

- Request: "Handle the email from Sam."
- Read the thread (read). Compose a reply (draft).
- Do NOT send yet: sending is external-facing.
- Show the draft and recipients; ask "send this to sam@example.com?"
- On explicit yes, send and log the receipt.

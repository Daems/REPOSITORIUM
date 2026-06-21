#!/usr/bin/env python3
"""Tiny claim ledger sanity checker.

Accepts a Markdown file containing a table with columns Claim, Source/Derivation, Confidence, Verification.
Fails if rows are missing source, confidence, or verification text.
"""
from __future__ import annotations
import sys
from pathlib import Path

VALID_CONF = {'high','medium','low','confirmed','likely','uncertain'}

def check(path: Path) -> int:
    text = path.read_text(encoding='utf-8', errors='replace')
    rows = [line.strip() for line in text.splitlines() if line.strip().startswith('|')]
    data = [r for r in rows if not set(r.replace('|','').strip()) <= {'-',':'}]
    if len(data) < 2:
        print('ERROR: no ledger rows found')
        return 1
    errors = []
    for i, row in enumerate(data[1:], 1):
        cells = [c.strip() for c in row.strip('|').split('|')]
        if len(cells) < 4:
            errors.append(f'row {i}: expected at least 4 cells')
            continue
        claim, source, conf, verify = cells[:4]
        if not claim or claim == '...': errors.append(f'row {i}: missing claim')
        if not source or source == '...': errors.append(f'row {i}: missing source/derivation')
        if conf.lower() not in VALID_CONF: errors.append(f'row {i}: weak confidence value {conf!r}')
        if not verify or verify == '...': errors.append(f'row {i}: missing verification method')
    for e in errors:
        print('ERROR:', e)
    print(f'rows={max(0, len(data)-1)} errors={len(errors)}')
    return 1 if errors else 0

if __name__ == '__main__':
    if len(sys.argv) != 2:
        print('Usage: python claim_ledger_check.py CLAIM_LEDGER.md', file=sys.stderr)
        raise SystemExit(2)
    raise SystemExit(check(Path(sys.argv[1])))

#!/usr/bin/env python3
"""Lightweight OKF-like Markdown bundle linter.

Checks: YAML frontmatter, required title-ish heading, local markdown links.
Usage: python okf_lint.py /path/to/okf
"""
from __future__ import annotations
import re, sys
from pathlib import Path

FRONT = re.compile(r"^---\n(.*?)\n---\n", re.S)
LINK = re.compile(r"\[[^\]]+\]\(([^)]+)\)")

def lint(root: Path) -> int:
    errors = []
    for p in sorted(root.rglob('*.md')):
        rel = p.relative_to(root)
        text = p.read_text(encoding='utf-8', errors='replace')
        m = FRONT.match(text)
        if not m:
            errors.append(f"{rel}: missing YAML frontmatter")
        elif 'type:' not in m.group(1):
            errors.append(f"{rel}: frontmatter missing type")
        if not re.search(r"^#\s+", text, re.M):
            errors.append(f"{rel}: missing H1 heading")
        for href in LINK.findall(text):
            if '://' in href or href.startswith('#') or href.startswith('mailto:'):
                continue
            target = (p.parent / href.split('#',1)[0]).resolve()
            try:
                target.relative_to(root.resolve())
            except ValueError:
                errors.append(f"{rel}: link escapes bundle: {href}")
                continue
            if not target.exists():
                errors.append(f"{rel}: broken local link: {href}")
    for e in errors:
        print('ERROR:', e)
    print(f"checked={root} errors={len(errors)}")
    return 1 if errors else 0

if __name__ == '__main__':
    if len(sys.argv) != 2:
        print('Usage: python okf_lint.py /path/to/okf', file=sys.stderr)
        raise SystemExit(2)
    raise SystemExit(lint(Path(sys.argv[1])))

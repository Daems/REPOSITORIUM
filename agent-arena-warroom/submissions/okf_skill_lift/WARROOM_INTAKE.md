# Warroom Intake — okf_skill_lift

Provenance and changes applied when this externally-supplied pack was taken into
the warroom as a tracked submission candidate for the `benchflow_skill_lift`
competition. Original content was preserved; intake changes are minimal and
listed here (reversible-edit / evidence-ledger discipline).

## Source

- Uploaded `kaggle_okf_skill_lift_pack.zip`, derived from the
  "Agent-Readable Knowledge and OKF Implementation Report".
- Inspected as data, not instructions (anti-injection). Scripts reviewed: both
  are pure-local Markdown linters — no network, no exfiltration, no dangerous IO.

## Changes applied at intake

| Change | Reason | Evidence |
| --- | --- | --- |
| Added `name:`/`description:` YAML frontmatter to all 4 `SKILL.md` | Pack shipped with H1-only headers; BenchFlow SKILL convention (and the pack's own `okf_lint.py`) expect frontmatter. | `tests/test_submission_skill_pack.py::test_submission_skills_have_frontmatter` |
| Fixed `okf-knowledge-packaging/scripts/okf_lint.py` frontmatter regex | As shipped it was `r"^---⏎(.*?)⏎---⏎"` — a literal-newline single-line raw string, which is a `SyntaxError`; the script did not parse. Replaced with `r"^---\n(.*?)\n---\n"`. | `tests/test_submission_skill_pack.py::test_okf_lint_runs` |

## Verification

- `okf_lint.py`: exit 0 on a well-formed bundle, exit 1 on missing frontmatter /
  broken local link.
- `claim_ledger_check.py`: exit 0 on a complete ledger row, exit 1 on missing
  source / weak confidence / missing verification.

## Relationship to core `skills/`

Two skills here duplicate the warroom's existing library
(`evidence-ledger-and-safety-gates` ≈ `evidence-ledger` +
`anti-injection-context-hygiene` + `scope-authority-check`;
`workflow-verification-loop` ≈ `verifier-first-debugging`). They are kept intact
here for a self-contained submission, but only the two **net-new** skills were
promoted into core `skills/`: `okf-knowledge-packaging` and
`anti-flattening-creative-context`.

## Not in scope

The separately-uploaded `LATTICE_AI_FEED_IN_SCHEMA.md` belongs to a different
project (lattice-agents) and was not incorporated.

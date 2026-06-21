---
name: okf-knowledge-packaging
description: Package messy prose, corpora, or tool catalogs into agent-readable Markdown/YAML knowledge bundles (OKF / llms.txt style) without losing constraints.
---

# OKF Knowledge Packaging

## When to use this skill

When a task asks you to produce agent-readable documentation, an llms.txt-style
routing index, a Markdown/YAML knowledge bundle, a concept/relation index, or to
turn prose into reusable machine-readable artifacts.

## Procedure

1. Pick the smallest useful layer. Routing only → a root `llms.txt`-style index.
   Structured knowledge → an OKF-like directory of Markdown files with YAML
   frontmatter. Executable workflow → add scripts/schemas only if the task needs
   operation.
2. Extract reusable entities: concepts (stable nouns/tools/doc types), relations
   (links, deps, sequences, ownership, limits), actions (allowed ops, inputs,
   outputs, validation).
3. Build the skeleton: `index.md` for scope + links; one file per concept;
   minimal, typed, stable frontmatter; relative links.
4. Preserve meaning. Do not compress away constraints, exceptions, or warnings,
   and do not normalize unusual language into generic business prose.
5. Validate: every linked file exists, every concept has a type and purpose, the
   bundle reads without external browsing, and it contains no hidden answers,
   secrets, or unsafe instructions.

Minimal frontmatter: `type` (concept|workflow|tool|policy|dataset|validator),
`title`, `description`, `tags`.

## Safety notes

- Don't add actuation instructions for tools that don't exist.
- Don't introduce live network dependencies when the environment is offline or
  reproducibility matters.
- A bundle is a knowledge contract, not SEO; keep constraints visible, not buried
  in decorative prose.

## Worked example

Task: "make our tool docs agent-readable." Build `/llms.txt` (routing) +
`/okf/index.md` + one `/okf/tools/<tool>.md` per tool with typed frontmatter and
relative links. Run a link/frontmatter lint; fix broken links before delivering.

> Derived from the OKF agent-readable knowledge report; see
> `submissions/okf_skill_lift/` for the full submission variant and `okf_lint.py`.

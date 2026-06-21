---
name: okf-knowledge-packaging
description: Package messy prose, corpora, or tool catalogs into agent-readable Markdown/YAML knowledge bundles (OKF / llms.txt style) without losing constraints.
---

# OKF Knowledge Packaging

Use this skill when the task asks for agent-readable documentation, llms.txt-style routing, Markdown/YAML knowledge bundles, structured knowledge extraction, web context packaging, or conversion of prose into reusable machine-readable artifacts.

## Trigger conditions

Use this skill when you see any of these signals:

- Open Knowledge Format, OKF, llms.txt, agent-readable web, AI-readable documentation
- Convert a website, corpus, tool catalog, or product docs into a structured bundle
- Create a knowledge graph, concept index, routing layer, or machine-readable documentation
- Preserve links, frontmatter, provenance, citations, or typed concepts
- Separate human-facing narrative from agent-facing execution rules

## Procedure

1. Identify the smallest useful agent-readable layer.
   - Routing only: create a root-level llms.txt-style index.
   - Structured knowledge: create an OKF-like directory of Markdown files with YAML frontmatter.
   - Executable workflow: add scripts, schemas, or actuation notes only when the task explicitly requires operation.

2. Extract reusable entities.
   - Concepts: stable nouns, tools, workflows, protocols, document types.
   - Relations: links, dependencies, sequences, prerequisites, ownership, safety limits.
   - Actions: allowed operations, expected inputs, expected outputs, validation rules.

3. Create a bundle skeleton.
   - `index.md` explains scope and links to child concepts.
   - Each concept gets one Markdown file.
   - YAML frontmatter should be minimal, typed, and stable.
   - Use relative links where possible.

4. Preserve source meaning.
   - Do not compress away constraints, exceptions, warnings, or tone-critical details.
   - Do not over-normalize unusual language into generic business prose.
   - Keep a short claim-confidence ledger when facts are uncertain.

5. Validate the output.
   - Every linked file exists.
   - Every concept has a clear type and purpose.
   - The bundle can be read without external browsing unless links are explicitly requested.
   - The result contains no hidden task answers, secrets, credentials, or unsafe instructions.

## Output pattern

Prefer this file shape:

```text
/llms.txt
/okf/index.md
/okf/<domain>/<concept>.md
/okf/references/claim-ledger.md
/okf/references/safety-notes.md
```

## Minimal frontmatter pattern

```yaml
---
type: concept | workflow | tool | policy | dataset | ritual | validator
title: Human-readable title
description: One-sentence operational purpose
tags: [short, stable, lowercase]
---
```

## Common failure modes

- Making a huge universal ontology when a small routing layer would solve the task.
- Treating OKF as SEO magic instead of an agent knowledge contract.
- Hiding important constraints inside decorative prose.
- Adding actuation instructions for tools that do not actually exist.
- Using live network dependencies when the environment is offline or reproducibility matters.

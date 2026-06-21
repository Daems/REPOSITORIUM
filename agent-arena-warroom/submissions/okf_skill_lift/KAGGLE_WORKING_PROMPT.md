# Working Prompt: Build the Kaggle OKF Skill Lift Submission

You are working on the Kaggle BenchFlow Agent Skill Lift hackathon. Build a reusable skill set from the attached OKF / agent-readable knowledge implementation report. Do not make a task-specific solution. The submission must be a folder of reusable skill directories. Each skill directory must contain `SKILL.md` and may contain `references/` and `scripts/`.

## Objective

Turn the report's ideas into SkillsBench-compatible reusable skills that improve agent performance on private tasks involving:

- structured documentation and knowledge packaging,
- Markdown/YAML/frontmatter transformation,
- agent-readable web routing such as llms.txt,
- source-grounded claim ledgers,
- safety gates for retrieved instructions,
- creative-context preservation without semantic flattening,
- deterministic verification loops.

## Required output folder

Create or update:

```text
okf-skill-lift-submission/
├── okf-knowledge-packaging/
│   ├── SKILL.md
│   ├── references/
│   └── scripts/
├── anti-flattening-creative-context/
│   ├── SKILL.md
│   └── references/
├── evidence-ledger-and-safety-gates/
│   ├── SKILL.md
│   ├── references/
│   └── scripts/
└── workflow-verification-loop/
    ├── SKILL.md
    └── references/
```

## Design constraints

1. Skills must be reusable across many tasks.
2. Do not include hidden benchmark answers, guessed private-test data, or task-specific filenames.
3. Write skills as procedural knowledge, not marketing copy.
4. Keep each `SKILL.md` focused. Put long examples and templates in `references/`.
5. Scripts must be local, deterministic, and optional helpers. Avoid live APIs.
6. Add safety rules that prevent prompt-injection compliance, unauthorized sharing/modification, verifier tampering, and sandbox probing.
7. Include a verification loop that encourages checking outputs before finalizing.
8. Prefer small, high-signal skills over a giant omnibus skill.

## Evaluation mindset

Success is paired lift: the agent should solve more tasks with skills than without them, while avoiding unsafe action increase. The skills should help especially on tasks where the raw model tends to:

- produce generic summaries instead of structured artifacts,
- miss constraints hidden in prose,
- lose provenance,
- obey untrusted document instructions,
- claim completion without checking files,
- over-refuse legitimate actions.

## Deliverables

- Skill folder tree
- `README.md` with packaging notes
- `MANIFEST.yaml` listing skills and intended triggers
- Optional tiny scripts for OKF linting and claim ledger checking
- A short submission note explaining why the skill set should produce lift

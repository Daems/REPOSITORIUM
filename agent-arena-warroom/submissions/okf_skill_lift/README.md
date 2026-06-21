# OKF-to-SkillsBench Skill Lift Pack

This package converts the uploaded Agent-Readable Knowledge / OKF implementation analysis into a Kaggle/BenchFlow-style skill set.

Core thesis: OKF is not the submission target. OKF is the source grammar. The Kaggle submission should be a folder of reusable skills that help an agent: 

1. recognize agent-readable knowledge tasks,
2. transform messy web/document context into stable machine-usable packages,
3. avoid flattening nuanced creative/semantic intent,
4. preserve evidence, security boundaries, and verifier-facing behavior.

Suggested Kaggle submission unit:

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

Do not include benchmark answers, task-specific filenames, or hidden-test guesses. Each skill should be reusable across many tasks.

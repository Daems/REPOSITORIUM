# Skill-Lift Failure Taxonomy

Extends the global taxonomy for the BenchFlow Skill Lift campaign. These tags
describe failures of the *skill library*, measured as lift/regression on tasks.

| Tag | Meaning |
| --- | --- |
| `no-lift` | Skill produced no measurable improvement. |
| `regression-introduced` | Skill made a previously-passing task fail. |
| `skill-misapplied` | Skill triggered in a context where it did not fit. |
| `skill-too-vague` | Skill text too abstract to change behavior. |
| `over-triggering` | Skill fired too often, adding noise/cost. |
| `conflicting-skills` | Two skills gave contradictory guidance. |

Measure every skill with a before/after A/B on the same task set. A skill that
cannot show lift without regressions is not ready.

# Simulation Failure Taxonomy

Extends the global taxonomy for simulation/agent-bot competitions
(Orbit Wars, Lux AI S2/S3).

| Tag | Meaning |
| --- | --- |
| `arrival-misprediction` | Predicted arrival time/position diverged from actual. |
| `coordination-failure` | Multiple units worked against each other. |
| `unit-collision` | Units collided or blocked due to bad planning. |
| `map-control-loss` | Lost contested territory that was holdable. |
| `unit-planning-error` | Produced/moved units against the plan or need. |
| `economy-imbalance` | Resource income/spend ratio drifted out of viability. |

Common roots: stale world model, missing legality check before commit, greedy
local choices without global coordination.

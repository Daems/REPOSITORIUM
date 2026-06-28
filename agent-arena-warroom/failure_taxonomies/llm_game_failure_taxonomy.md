# LLM Game Failure Taxonomy

Extends the global taxonomy for LLM-driven games (LLM 20 Questions, and similar).

| Tag | Meaning |
| --- | --- |
| `poor-information-gain` | Question/move barely narrowed the candidate set. |
| `belief-update-error` | Belief state updated incorrectly from the answer. |
| `candidate-set-collapse` | Candidate set emptied or dropped the true answer. |
| `ambiguous-question` | Question could not be answered cleanly yes/no. |
| `premature-guess` | Guessed before the belief state justified it. |
| `hallucinated-candidate` | Introduced a candidate not grounded in evidence. |

Keep an explicit candidate set and belief state so each of these is observable
in the replay records.

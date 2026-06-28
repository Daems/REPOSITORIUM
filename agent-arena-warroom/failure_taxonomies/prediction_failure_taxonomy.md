# Prediction Failure Taxonomy

Extends the global taxonomy for supervised prediction competitions
(Spooky Author ID, and similar).

| Tag | Meaning |
| --- | --- |
| `overfitting` | Strong local CV, weak held-out/leaderboard performance. |
| `feature-leakage` | A feature encoded the target or test information. |
| `bad-calibration` | Probabilities miscalibrated (hurts logloss/Brier). |
| `cv-train-mismatch` | CV split did not reflect the real train/test split. |
| `label-mapping-error` | Class labels mapped to the wrong columns. |
| `submission-format-error` | CSV columns/order/ids did not match the template. |

For probabilistic metrics (logloss), prioritize calibration and a CV scheme that
mirrors the public/private split before adding model complexity.

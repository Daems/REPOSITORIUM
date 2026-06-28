# Global Failure Taxonomy

Flat, reusable failure tags that apply across every competition category. Use these
as `failure_family` (in failure records) and `failure_label` (in replay records).
Category-specific taxonomies extend this list; do not redefine a global tag.

| Tag | Meaning |
| --- | --- |
| `illegal-action` | Action rejected by rules or harness as invalid. |
| `timeout` | Step or episode exceeded the time budget. |
| `crash` | Agent raised an unhandled error or produced no action. |
| `sim-misprediction` | Internal model of the environment disagreed with reality. |
| `over-action` | Acted when holding/no-op was correct. |
| `under-action` | Failed to act when action was required. |
| `oscillation` | Repeated flip-flopping between actions with no progress. |
| `resource-starvation` | Ran out of a budgeted resource (compute, fuel, units). |
| `submission-format-error` | Output did not match the required submission format. |
| `reproducibility-gap` | Result could not be reproduced from logged records. |
| `scope-violation` | Acted outside the authorized scope. |
| `evidence-gap` | Claim made without a supporting record. |

## Usage rules

- Tags are lowercase, hyphenated, and stable. Never silently rename a tag.
- Prefer the most specific applicable tag from a category taxonomy; fall back to
  a global tag only when nothing more specific fits.
- Every `failure_label` used in a replay should map to a tag defined here or in a
  category taxonomy.

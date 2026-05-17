# Flow Factory Reference Templates

These are NOT deployed. They exist as curated reference patterns for Claude Code
when generating new flows in this project. Always copy + adapt rather than write
from scratch.

| Template | Use when |
|---|---|
| `before-save-field-calc.flow-meta.xml` | Need to compute or normalize a field on the SAME record being saved. Cheapest type — runs in the same DML transaction. |
| `after-save-email-alert.flow-meta.xml` | Need to send an email, create a related record, or call out to an external service AFTER the record commits. |
| `screen-flow.flow-meta.xml` | Need to walk a user through a guided UI (lead conversion, troubleshooting wizard, opportunity stage update form). |

## How to adapt

1. Copy the template into `force-app/main/default/flows/`.
2. Rename to `ObjectName_TriggerType_Description.flow-meta.xml`.
3. Update `<label>`, `<description>`, `<start><object>`, and `<apiVersion>`.
4. Replace example elements with your business logic.
5. Run the 8-gotcha lint from CLAUDE.md.
6. Score against the 110-point rubric — deploy only if ≥88.

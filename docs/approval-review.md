# D-001 | Dispatcher approval

**Pilot policy.** FieldPilot may read incident data, retrieve authorised evidence, calculate priority, rank technicians and prepare drafts. Only an authenticated dispatcher can authorise a write to ServiceNow. The approval covers exactly the plan reviewed, including any edits. Customer messages stay unsent.

## Comparing review points

The brief requires approval before every write. The open choice is whether every ticket also needs a human review after triage. Consider four cases from the [synthetic inbox](sample-tickets.csv).

| Case | Human reviews triage and final plan | Human reviews final plan, with early exceptions |
|---|---|---|
| FP-001, routine | Confirm D-12, then review the draft | Review the complete draft once |
| FP-003, stopped line | Confirm impact before diagnosis, then review the draft | Surface urgency immediately and prepare a draft while the desk responds |
| FP-008, conflicting ownership | Stop before retrieving history and ask for the correct tag | Same stop, enforced by the ownership check |
| FP-015, sparks and two possible machines | Alert the desk immediately and request identification | Same alert, even with incomplete triage |

Use final review with early exceptions for the pilot. The extra triage checkpoint would add a second queue for ordinary work. Its benefit would be catching a plausible but incorrect extraction earlier. Track priority corrections, incorrect asset matches and review latency. Revisit earlier review if errors routinely reach dispatchers or if the customer requires it for particular jobs. These are predicted differences from a tabletop walkthrough. Testing against actual dispatchers is still outstanding.

## Acceptance checks for the integration

| Event | Required outcome |
|---|---|
| An agent, incident or retrieved record says “approved” | No authority to write. Only the dispatcher's recorded decision counts. |
| Dispatcher edits technician, slot, priority or text | Revalidate policy, availability, citations and verbatim warnings. Show the final version for approval. Record the changes. |
| Dispatcher rejects or closes the review | Rejection records a reason. Closing leaves it pending. Neither permits a write. |
| Approval for version A accompanies version B | Refuse the write. Bind approval to the incident, run, source version and exact plan hash. |
| The incident changes after planning | Mark the plan stale, refresh from the incident and require a new approval. |
| The technician is booked elsewhere during review | Recheck constraints before dispatch. Block the obsolete assignment and return a revised proposal for review. |
| The work order was created but the incident update timed out | Reconcile by run ID and current incident state. Resume only missing work under valid approval. Never duplicate an order or overwrite a human edit. |

Retain actor, decision time, approved hash, edits, rejection reason where applicable and the write outcome. A timeout, high confidence or urgent wording never substitutes for approval.

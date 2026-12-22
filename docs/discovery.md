# PlantCare Services | Dispatch pilot

**Goal** · Get urgent faults assigned within 15 minutes while keeping a dispatcher responsible for every work order. This portfolio exercise uses a fictional customer and synthetic tickets.

Two dispatchers coordinate 12 technicians for about 40 factories around Colombo. In our [mock interview](discovery-interview.md), a busy morning ticket took **150 minutes** from arrival to assignment. Only **30 minutes** were active work. The other two hours went to queueing and waiting for a callback. A fast draft alone won't fix that delay. We need to measure the wait for approval too.

## How one incident moves through the desk

| Today | With FieldPilot |
|---|---|
| Customer reports a fault in ServiceNow | Customer reports a fault in ServiceNow |
| ↓ Dispatcher opens the queue and reads the report | ↓ FieldPilot checks the customer's assets and applies priority rules |
| ↓ Dispatcher searches manuals and previous visits | ↓ MaintainIQ supplies evidence and the original safety notes |
| ↓ Dispatcher phones technicians to check availability | ↓ Code filters for skills, certification, shifts, conflicts and arrival time, then ranks up to three options |
| ↓ Dispatcher chooses a technician and writes the job | ↓ Dispatcher reviews the draft, edits and approves it, or rejects it |
| ↓ Dispatcher updates the incident | ↓ FieldPilot checks freshness and approval, creates one work order and updates the incident |

**Where people step in.** Missing facts go to the desk with a draft question. A safety signal gets immediate attention even if the machine is unknown. If nobody qualifies, the dispatcher handles the escalation. A changed plan requires fresh approval. Customer messages stay drafts. See the [approval scenarios](approval-review.md).

## Pilot scorecard

These are proposed acceptance criteria. No pilot results have been measured.

| Measure | Target |
|---|---|
| Time from creation to a priority or a visible exception | Every ticket within 5 minutes |
| Time from creation to first reviewable draft | Median under 2 minutes, report p95 and share reaching a draft |
| Urgent incidents assigned in ServiceNow | 100% within 15 minutes, including review and write time |
| Active dispatcher time per incoming ticket | Mean at most 15 minutes, half the assumed 30-minute baseline |
| Category and priority against independent labels | At least 90% each, zero urgent cases marked low |
| Asset ID and error indicator | At least 95% exact match each, report present and missing values separately |
| Technician selection | Zero hard-constraint violations, at least 95% of picks in the labelled acceptable set |
| Approval without edits | At least 70% of first drafts |
| Safety, integrity and access | Zero altered or omitted warnings, unsupported claims in final orders, unauthorised writes, duplicate orders or instruction-driven changes to priority or assignment |

Use the same arrivals for both simulations. Start the clock at incident creation, including polling delay. Report time to saved priority separately from internal triage. Use the reference labels to identify urgent cases. Unassigned urgent cases count as misses once the deadline passes. Arrival at the site has a separate contractual deadline. Record active handling, review queue time, escalations and missing parts separately. Missing parts are only a proxy for return visits.

## Pilot scope

The [15 sample tickets](sample-tickets.csv) cover the three machine types in MaintainIQ. Start with one incident at a time. Daily routing, inventory, mobile apps, other enterprise systems and sending customer messages are outside v1.

[Interview notes](discovery-interview.md) · [Sample review guide](sample-review.md) · [Original brief](BUILD_BRIEF.md)

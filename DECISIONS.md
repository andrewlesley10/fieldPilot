# Engineering decisions for review

These are implementation choices for the pilot. The trade-offs below are engineering judgments. The evidence comes from the tests, integration smoke checks and [synthetic evaluation](docs/evaluation.md). No stakeholder sign-off or timed scoring exercise is implied.

| ID | Choice and reason | Alternative and trigger to reconsider |
|---|---|---|
| D-001 | A dispatcher approves each exact plan. Early exceptions go directly to the desk. [Walkthrough](docs/approval-review.md) | Add an earlier triage checkpoint if operators repeatedly correct extracted facts. |
| D-002 | Use Python 3.12, uv, Ruff, mypy, pytest and pre-commit to share MaintainIQ engineering practices and lock dependencies. | A pip-based setup has fewer tools. Reconsider if the receiving team standardises on another lock workflow. |
| D-003 | A dedicated web-service-only identity uses HTTP Basic over HTTPS for the isolated PDI. Secrets are read locally. | Use short-lived OAuth credentials for a managed deployment or when required by the instance. |
| D-004 | Generate table metadata and synthetic records through a repeatable administrative script, separate from runtime. | Move metadata and ACLs into a reviewed update set if PDI privileges block bootstrap or several environments need identical schema. |
| D-005 | Synthetic sys_user records supply assignment IDs. Custom profiles and skill rows hold dispatch attributes. | Use an existing field-service roster if available, to avoid parallel records. |
| D-006 | A custom order table carries a unique run ID and immutable plan snapshot without a paid plugin dependency. | Use native work orders when the environment has Field Service Management. |
| D-007 | Poll once per minute. A small active set permits rescanning without a public inbound endpoint. | Add a persisted watermark for volume or signed webhooks for a shorter intake target. |
| D-008 | SQLite WAL with an event journal keeps checkpoint and transition commits together and simplifies replay. | Move to PostgreSQL with work leases before adding workers. |
| D-009 | An explicit state graph makes the transition and retry rules inspectable. | Consider LangGraph for branching agent plans or Temporal for multi-service durability. |
| D-010 | Rules make the offline demo predictable. Optional local Ollama extraction keeps reports on the host. | Benchmark a larger local model with more memory. A hosted model requires a data-handling review. |
| D-011 | Pydantic schemas and narrow functions constrain the language tasks. The model cannot call the write adapter. | A tool-using agent framework becomes useful if the permitted action graph grows. |
| D-012 | MCP stdio reuses MaintainIQ verification, source links and local indexing. | Use an authenticated remote transport if the catalog moves off-host. |
| D-013 | Filter hard constraints before computing five transparent weighted factors. Travel uses straight-line distance over average speed. | Revisit batch scheduling and a routing service if dispatch volume or travel variance warrants them. |
| D-014 | A dedicated approval console can be exercised entirely offline. | Move review into ServiceNow if dispatchers need one system of record and native identities. |
| D-015 | FastAPI with a responsive browser client needs no JavaScript build step. Browser tests exercise actual edits and approvals. | Use a component framework if the console grows into multiple interactive applications. |
| D-016 | A small labelled harness measures qualification, conditional coverage and simulated effort. | Add a managed evaluation system when multiple reviewers need a shared annotation workflow. |
| D-017 | A local journal and operations view trace agent and MCP calls without exporting sensitive prompts. | Add OpenTelemetry propagation and a collector before splitting the service across hosts. |
| D-018 | Provide a reproducible synthetic demo and a narrated recording. | Host a sandbox only after adding per-user isolation, abuse limits and a reset policy. Keep the developer instance private. |

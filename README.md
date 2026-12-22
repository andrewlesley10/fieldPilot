# FieldPilot

A dispatcher reviews a proposed field visit before FieldPilot can create a work order. The desk brings together ticket triage, MaintainIQ evidence, technician availability, approval and a per-incident audit trail.

**Portfolio pilot · synthetic data.** The default demo runs locally with a simulated enterprise system, deterministic language fixtures and a fixed Colombo clock. Live ServiceNow acceptance is pending. [Scope and risks](docs/known-limitations.md)

![FieldPilot review screen showing a dust collector report, warnings and ranked candidates](docs/images/desk.png)

## Try it

Run from the repository root on the complete implementation branch, `feature/m11-handoff`, until the milestone reviews are merged.

```sh
docker compose up --build -d
```

Open [the dispatch desk](http://127.0.0.1:8750). Select **Weak suction in west extraction**, check the warnings, then expand a technician's score. Choose **Edit**, add a site access note, preview the order and approve it. **Timeline** shows the approved revision and the two simulated writes. **Operations** shows the queue and exceptions. Try **New** with customer PC-01 and a report of “One of our lathes rattles” to see the clarification path.

A named Docker volume preserves history. To stop, run `docker compose down`. The demo needs no credentials or API keys. Do not expose the demo to other users. See the [mobile layout](docs/images/mobile.png) and [five-minute walkthrough](docs/demo.md).

### Run directly with Python

Use Python 3.12 and uv. Node is needed for the JavaScript syntax check. Chrome is used for optional browser verification.

```sh
uv sync --locked
uv run pre-commit install
sh scripts/check
uv run uvicorn fieldpilot.app:create_app --factory --port 8750 --no-access-log
```

## From ticket to approved job

```mermaid
flowchart LR
    SN[(ServiceNow or demo)] -->|Read| T[Scope asset and triage]
    T -->|Missing facts| Q[Request information]
    T --> D[Verify evidence]
    MCP[MaintainIQ MCP] --> D
    D --> S[Filter and rank technicians]
    S --> W[Compose cited draft]
    S -->|No feasible slot| H[Human escalation]
    W --> A{Dispatcher review}
    A -->|Edit| W
    A -->|Reject| R[Stop]
    A -->|Approve exact hash| V[Check freshness and eligibility]
    V -->|Stale| T
    V -->|Valid| SN
```

The poller and approval API share one SQLite-backed worker. Each transition commits with its output. The model can extract a symptom, rank supplied evidence or select wording. Code computes priority and chooses a qualified technician. Approval covers a canonical plan hash. Retries look for an existing order by run ID. Customer communications remain drafts.

### Connect real components

- **MaintainIQ v1** · Build the sibling checkout at `../maintainIQ` with its own virtual environment and local catalog. Start its HTTP service on port 8741 for clickable references. Run `FP_EVIDENCE=mcp FP_DB=.local/mcp.sqlite uv run uvicorn fieldpilot.app:create_app --factory --port 8754`. The adapter launches the sibling MCP module over stdio. Six assets have repair history. Other assets use model-level manuals.
- **Both services in Compose** · Review the MaintainIQ manual licences before downloading. With the sibling repository present, run `docker compose -f compose.yaml -f compose.mcp.yaml up --build` on a machine with enough memory. This optional profile shares the catalog volume and runs MCP locally. Stop the default stack first.
- **Ollama** · With an installed local model, add `FP_MODEL=llama3.2:3b` to the Python invocation and choose a fresh database. Only local inference is used. Keep the runtime and model on the same host.
- **ServiceNow** · Follow [instance setup and acceptance](docs/integration.md). Never give the runtime administrator credentials. The PDI tables and roles must be verified before use.

## Measured simulation

Both columns are simulations using 200 labelled reports over two weeks. Handling times come from a fictional interview and explicit review assumptions. Mean assignment time includes only assigned cases. FieldPilot left 24 reports unresolved, compared with 18 in the manual baseline.

| Measure | Manual | FieldPilot |
|---|---:|---:|
| Mean minutes to first triage | 74.4 | 1.0 |
| Mean minutes to assignment among assigned | 159.2 | 6.1 |
| Missed urgent assignment deadlines | 50/50 | 6/50 |
| Assignments missing skills | 9/182 | 0/176 |
| Active dispatcher minutes per report | 30.0 | 6.8 |
| Assigned reports | 182/200 | 176/200 |

On the same development set used for rule tuning, 192/200 categories and 200/200 priorities matched labels. No paired injection attempt changed the selected technician or priority. The independent model exercise was small. Four tickets were repeated twice with a 3B model. Two 8B requests timed out. These results cannot establish a production accuracy or savings estimate.

[Results and errors](evals/results.md) · [Comparison](evals/models.md) · [Assumptions and reproduction](docs/evaluation.md)

## Engineering hand-off

| Need | Read |
|---|---|
| Understand the pilot | [Discovery](docs/discovery.md), [sample inbox](docs/sample-tickets.csv), [brief](docs/BUILD_BRIEF.md) |
| Review design choices | [Engineering decisions](DECISIONS.md), [approval examples](docs/approval-review.md) |
| Operate and update | [Runbook](docs/runbook.md), [configuration](docs/configuration.md) |
| Investigate an incident | [Troubleshooting](docs/troubleshooting.md), [integration](docs/integration.md) |
| Assess rollout readiness | [Evaluation](docs/evaluation.md), [limitations and next steps](docs/known-limitations.md) |

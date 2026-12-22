# Troubleshooting

| Symptom | Check | Action |
|---|---|---|
| Empty queue | Operations polling failures and correct profile | Check PDI availability and the read-only smoke test. Demo seeds only a fresh store. |
| Stuck in review | Timeline age, changed shifts, competing assignments | Review incident updates and use Replan. A refreshed plan needs a new approval. |
| Needs info | Customer ownership, conflicting tags, missing symptom | Obtain one asset tag and an observable fault. Update the source incident. Polling resumes on a changed version. |
| No candidate | Arrival deadline, actual shift, certification through job end and existing orders | Escalate to a dispatcher. Never skip a hard constraint. |
| 401 or 403 | Distinguish local console authentication from Table API errors | Check credentials, web-service access and ACLs using the integration identity. Never use an administrator for the worker. |
| 4xx during write | Look for the order by run ID and inspect the failure record | Correct the mapping or permissions. Reconcile manually before any new dispatch. |
| Timeout after create | Compare remote order hash and incident run ID | The worker retries with reconciliation. Handle conflicting records manually. |
| MCP unavailable | Check checkout path, Python environment, built index and model | Run MaintainIQ locally, test D-12, then replay. Never substitute fixture warnings for live evidence. |
| Missing model | Check `ollama list` and service on loopback | Start Ollama or use rules with a fresh local profile. |
| Database profile mismatch | Path already belongs to another backend | Use a different file. Never repurpose a demo database as a live ledger. |

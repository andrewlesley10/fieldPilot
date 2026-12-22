# Configuration reference

Copy `.env.example` into a private, ignored `.env` for local Python. Set `FP_ENV` to read a different file. Explicit process variables win. Standard Compose runs the isolated demo and does not forward host secrets. Restart to apply changes.

| Variable | Meaning |
|---|---|
| FP_MODE | demo by default. servicenow enables the PDI adapter only with live safeguards. |
| FP_DB | SQLite file, default .local/demo.sqlite. Isolate every instance and profile. |
| FP_USER, FP_PASSWORD | Single HTTP Basic dispatcher identity. Optional only in local demo. Use at least 16 random characters for the password. Bind only to loopback. |
| SN_URL, SN_USER, SN_PASSWORD | Developer instance origin and dedicated fieldpilot.api credentials. See [integration](integration.md). |
| FP_MODEL | rules for no inference or an installed local Ollama model tag, e.g. llama3.2:3b. The endpoint is loopback port 11434. |
| FP_EVIDENCE | fixture uses training text, mcp runs MaintainIQ over stdio. |
| MAINTAINIQ_PATH | MaintainIQ checkout with its own .venv and built index. Default ../maintainIQ. |

## Policy

Edit [policy.toml](../fieldpilot/policy.toml) through review. Rows are impacts 1–3 and columns are urgencies 1–3. The cells contain priorities 1–5. A safety report forces P1, and a stopped line forces impact 1. The current heuristics use urgency 1 for a stopped line, 3 with a workaround, otherwise 2. A dispatcher may increase severity, subject to a feasible arrival. Verify any ServiceNow priority business rules in the PDI before relying on overrides.

Arrival budgets are 90, 180, 480, 1440 and 2880 minutes. The separate urgent assignment target is 15 minutes. Travel uses great-circle distance divided by 30 km/h, rounded up. A ten-minute review allowance precedes travel. Job starts round up to a quarter hour. Slack under 30 minutes is flagged. The weights for travel, load, experience, continuity and slack sum to 100. Ties break by arrival then technician ID.

Each equipment model maps to a base skill. Hydraulics requires its additional skill. Electrical, readout and safety cases require electrical skill and certification. All require a valid machine certificate. Low confidence adds diagnostics. Credentials must be valid through the end of the shift slot. Duration is 60 minutes, or 90 for hydraulic and electrical work. See [diagnosis](../fieldpilot/diagnosis.py) and [planner](../fieldpilot/dispatch.py).

Change one rule at a time, update tests and compare evaluation results with the previous version. Never loosen a constraint solely to improve coverage. Replan outstanding drafts after changing policies.

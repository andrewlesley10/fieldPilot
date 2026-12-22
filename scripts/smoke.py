"""Read-only PDI smoke test."""

from fieldpilot.adapter import ServiceNow
from fieldpilot.config import settings
from fieldpilot.store import Store

cfg = settings()
if cfg.mode != "servicenow":
    raise SystemExit("Select a configured ServiceNow profile")
remote = ServiceNow(Store(":memory:"), cfg)
tickets = remote.get_new_tickets()
assert tickets and remote.get_ticket(tickets[0].id) == tickets[0]
assert remote.get_assets(tickets[0].customer)
assert len(remote.get_technicians()) == 12
print("Incident, inventory and roster read successfully")

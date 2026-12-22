"""Compute metrics from durable events, without exporting ticket text."""

from collections import Counter, defaultdict
from datetime import datetime, timedelta
from statistics import mean

from .domain import now
from .store import GRAPH, Data, Store


def metrics(store: Store) -> Data:
    rows = store.all()
    states = Counter(r["state"] for r in rows)
    agents: dict[str, list[Data]] = defaultdict(list)
    spent: dict[str, list[float]] = defaultdict(list)
    approvals = []
    alerts = []
    failures = 0
    stamp = now()
    for row in rows:
        if GRAPH[row["state"]] and stamp - datetime.fromisoformat(row["updated"]) > timedelta(
            minutes=15
        ):
            alerts.append(dict(run=row["id"], reason="Waiting over 15 minutes in " + row["state"]))
        previous = None
        errors = 0
        for record in store.trace(row["id"]):
            data = record["data"]
            if record["kind"] == "transition":
                at = datetime.fromisoformat(record["at"])
                if previous:
                    spent[data["previous"]].append((at - previous).total_seconds())
                previous = at
            if record["kind"] == "agent":
                agents[data["agent"]].append(data)
            if record["kind"] == "approval":
                approvals.append((record["at"], data))
            if record["kind"] == "write_failure":
                errors += 1
        failures += errors
        if errors >= 2:
            alerts.append(dict(run=row["id"], reason="Repeated write failures"))
    decisions = [a for _, a in sorted(approvals, key=lambda a: a[0])]
    if len(decisions) >= 5 and sum(a["decision"] == "reject" for a in decisions[-5:]) >= 3:
        alerts.append(dict(run="", reason="Three or more rejections in the last five decisions"))
    approved = [a for a in decisions if a["decision"] == "approve"]
    rejected = Counter(a["reason"] for a in decisions if a["decision"] == "reject")
    return dict(
        runs=len(rows),
        states=states,
        seconds={k: round(mean(v), 2) for k, v in spent.items()},
        agents={
            k: dict(
                count=len(v),
                ms=round(mean(a["ms"] for a in v), 2),
                tokens=sum(a["tokens"] for a in v),
            )
            for k, v in agents.items()
        },
        approval_rate=round(len(approved) / len(decisions), 3) if decisions else None,
        edit_rate=round(sum(bool(a["diff"]) for a in approved) / len(approved), 3)
        if approved
        else None,
        escalation_rate=round(states["ESCALATED"] / len(rows), 3) if rows else None,
        rejections=rejected,
        failures=failures,
        alerts=alerts,
        poll_failures=len(store.trace("system")),
    )

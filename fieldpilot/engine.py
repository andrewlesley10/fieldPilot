"""Single-worker workflow. Persist each step before starting the next."""

import time
from collections.abc import Callable
from datetime import datetime, timedelta
from threading import RLock
from typing import Literal

import httpx
from pydantic import Field

from .adapter import Adapter, RemoteError, Stale
from .config import Settings, event
from .diagnosis import Diagnosis, diagnose
from .dispatch import Candidate, candidate, deadline, rank
from .domain import Record, Ticket, now
from .language import Language
from .store import GRAPH, Conflict, Data, digest
from .triage import Triage, triage
from .writer import Edits, compose, draft, validate


class Decision(Record):
    decision: Literal["approve", "reject"]
    hash: str = Field(pattern="^[a-f0-9]{64}$")
    reason: str = Field(default="", max_length=500)
    edits: Edits = Field(default_factory=Edits)


class Engine:
    def __init__(
        self, adapter: Adapter, cfg: Settings, clock: Callable[[], datetime] = now
    ) -> None:
        self.adapter = adapter
        self.store = adapter.store
        self.cfg = cfg
        self.clock = clock
        self.lock = RLock()

    def poll(self) -> None:
        with self.lock:
            try:
                for ticket in self.adapter.get_new_tickets():
                    self.store.receive(ticket)
            except Exception as exc:
                event("poll_failed", detail=type(exc).__name__)
                self.store.record("system", "poll_failed", error=type(exc).__name__)
            for row in self.store.all():
                if GRAPH[row["state"]]:
                    self.advance(row["id"])

    def advance(self, uid: str) -> Data:
        with self.lock:
            for _ in range(12):
                row = self.store.get(uid)
                state = row["state"]
                data = row["data"]
                if not GRAPH[state]:
                    return row
                try:
                    ticket = Ticket.model_validate(data["ticket"])
                    if state in ("AWAITING_APPROVAL", "NEEDS_INFO", "STALE"):
                        fresh = self.adapter.get_ticket(ticket.id)
                        if state != "STALE" and fresh == ticket:
                            return row
                        if not fresh.active or fresh.applied:
                            raise Conflict("Incident already handled")
                        if state == "AWAITING_APPROVAL":
                            raise Stale()
                        self.store.move(
                            row,
                            "RECEIVED",
                            "poller",
                            "Fresh incident snapshot",
                            dict(ticket=fresh.model_dump(mode="json")),
                        )
                    elif state == "WRITE_FAILED":
                        time.sleep(0.15 * 2 ** data["failures"])
                        self.store.move(row, "APPROVED", "system", "Retry approved plan", data)
                    elif state == "APPROVED":
                        self.write(row)
                    else:
                        self.step(row, ticket)
                except Stale:
                    self.store.move(
                        row, "STALE", "system", "Incident or availability changed", data
                    )
                except Exception as exc:
                    if isinstance(exc, RemoteError):
                        self.store.record(uid, "remote_error", status=exc.status, body=exc.body)
                        if state == "APPROVED" and exc.retryable and data.get("failures", 0) < 2:
                            data["failures"] = data.get("failures", 0) + 1
                            self.store.move(row, "WRITE_FAILED", "adapter", str(exc), data)
                            continue
                    reason = (
                        str(exc) if isinstance(exc, (Conflict, RemoteError)) else type(exc).__name__
                    )
                    self.store.move(row, "ESCALATED", "system", reason, {**data, "error": reason})
                    return self.store.get(uid)
            row = self.store.get(uid)
            if GRAPH[row["state"]]:
                self.store.move(row, "ESCALATED", "system", "Too many state changes", row["data"])
            return self.store.get(uid)

    def step(self, row: Data, ticket: Ticket) -> None:
        data = row["data"]
        uid = row["id"]
        state = row["state"]
        start = time.perf_counter()
        calls: list[Data] = []
        language = Language(self.cfg.model)
        inputs = {
            k: v for k, v in data.items() if k in ("ticket", "triage", "diagnosis", "dispatch")
        }
        for attempt in range(2):
            try:
                if state == "RECEIVED":
                    inventory = self.adapter.get_assets(ticket.customer)
                    inputs["inventory"] = [a.model_dump(mode="json") for a in inventory]
                    t = triage(ticket, inventory, language)
                    key = "triage"
                    target = "NEEDS_INFO" if t.question else "TRIAGED"
                    result = t.model_dump(mode="json")
                else:
                    t = Triage.model_validate(data["triage"])
                    if not t.asset:
                        raise Conflict("Missing verified asset")
                    if state == "TRIAGED":
                        key, target = "diagnosis", "DIAGNOSED"
                        result = diagnose(t, self.cfg, language, calls).model_dump(mode="json")
                    else:
                        d = Diagnosis.model_validate(data["diagnosis"])
                        if state == "DIAGNOSED":
                            key, target = "dispatch", "PLANNED"
                            due = deadline(ticket.created, t.priority)
                            roster = self.adapter.get_technicians()
                            inputs["roster"] = [tech.model_dump(mode="json") for tech in roster]
                            options = rank(
                                roster,
                                t.asset,
                                d,
                                self.clock() + timedelta(minutes=10),
                                due,
                            )
                            result = dict(
                                candidates=[c.model_dump(mode="json") for c in options],
                                due=due.isoformat(),
                            )
                            if not options:
                                target = "ESCALATED"
                                data["error"] = (
                                    "No qualified technician can arrive by the deadline."
                                )
                        else:
                            key, target = "plan", "AWAITING_APPROVAL"
                            c = Candidate.model_validate(data["dispatch"]["candidates"][0])
                            result = draft(uid, ticket, t, d, c, language)
                            validate(result, uid, ticket, t, d, c)
                            data["hash"] = digest(result)
                break
            except (ValueError, TimeoutError, ExceptionGroup, httpx.TransportError) as exc:
                self.store.record(
                    uid, "invalid_step", error=type(exc).__name__, attempt=attempt + 1
                )
                if attempt:
                    raise
        record = dict(
            agent=key,
            input_state=state,
            inputs=inputs,
            output=result,
            model="code" if key == "dispatch" else language.name,
            prompt="v1",
            tokens=sum(c["tokens"] for c in language.calls),
            ms=round((time.perf_counter() - start) * 1000, 2),
            calls=calls + language.calls,
        )
        self.store.move(
            row,
            target,
            key,
            data.get("error", "Validated " + key),
            {**data, key: result},
            [("agent", record)],
        )

    def choice(self, data: Data, edits: Edits) -> Candidate:
        t = Triage.model_validate(data["triage"])
        d = Diagnosis.model_validate(data["diagnosis"])
        ticket = Ticket.model_validate(data["ticket"])
        if not t.asset or t.asset not in self.adapter.get_assets(ticket.customer):
            raise Conflict("Asset changed. Replan against current inventory.")
        options = data["dispatch"]["candidates"]
        key = edits.technician or options[0]["id"]
        chosen = next((o for o in options if o["id"] == key), None)
        tech = next((tech for tech in self.adapter.get_technicians() if tech.id == key), None)
        if not tech or not chosen:
            raise Conflict("Choose an eligible technician")
        when = edits.slot or datetime.fromisoformat(chosen["start"])
        c = candidate(
            tech,
            t.asset,
            d,
            self.clock(),
            deadline(ticket.created, edits.priority or t.priority),
            when,
        )
        if not c:
            raise Conflict("Slot no longer feasible. Refresh or choose another slot.")
        return c

    def preview(self, uid: str, edits: Edits) -> Data:
        row = self.store.get(uid)
        if row["state"] != "AWAITING_APPROVAL":
            raise Conflict("Run is not waiting for review")
        data = row["data"]
        if data["hash"] != digest(data["plan"]):
            raise Conflict("Stored draft has changed")
        ticket = Ticket.model_validate(data["ticket"])
        t = Triage.model_validate(data["triage"])
        d = Diagnosis.model_validate(data["diagnosis"])
        choice = self.choice(data, edits)
        result = compose(uid, ticket, t, d, choice, edits, data["plan"]["verb"])
        validate(result, uid, ticket, t, d, choice)
        return dict(plan=result, hash=digest(result))

    def decide(self, uid: str, decision: Decision, actor: str) -> Data:
        with self.lock:
            row = self.store.get(uid)
            data = row["data"]
            if row["state"] != "AWAITING_APPROVAL":
                raise Conflict("Already handled")
            if self.adapter.get_ticket(row["incident"]) != Ticket.model_validate(data["ticket"]):
                self.store.move(row, "STALE", "system", "Updated during review", data)
                self.advance(uid)
                raise Conflict("Ticket changed. Review the fresh proposal.")
            before = data["plan"]
            if decision.decision == "reject":
                if not decision.reason.strip():
                    raise Conflict("Rejection needs a reason")
                result = dict(plan=before, hash=digest(before))
                state = "REJECTED"
            else:
                result = self.preview(uid, decision.edits)
                state = "APPROVED"
            if result["hash"] != decision.hash:
                raise Conflict("Preview and approve this exact revision")
            diff = {k: [before[k], v] for k, v in result["plan"].items() if before[k] != v}
            audit = dict(
                actor=actor,
                decision=decision.decision,
                hash=decision.hash,
                reason=decision.reason,
                diff=diff,
                seconds=(now() - datetime.fromisoformat(row["updated"])).total_seconds(),
            )
            self.store.move(
                row,
                state,
                actor,
                decision.reason or decision.decision,
                {**data, **result},
                [("approval", audit)],
            )
            return self.advance(uid)

    def write(self, row: Data) -> None:
        uid = row["id"]
        data = row["data"]
        plan = data["plan"]
        if not self.store.authorized(uid, plan):
            raise Conflict("Invalid approval")
        current = self.adapter.get_ticket(row["incident"])
        existing = self.adapter.order(uid)
        if current.applied != uid and current != Ticket.model_validate(plan["ticket"]):
            if existing:
                raise Conflict("Incident changed after order creation. Reconcile manually.")
            raise Stale()
        if not existing:
            if current.applied:
                raise Conflict("Missing linked work order")
            try:
                c = self.choice(data, Edits.model_validate(plan["edits"]))
            except Conflict as exc:
                raise Stale() from exc
            validate(
                plan,
                uid,
                current,
                Triage.model_validate(data["triage"]),
                Diagnosis.model_validate(data["diagnosis"]),
                c,
            )
        number = self.adapter.create_work_order(plan)
        try:
            self.adapter.update_ticket(plan)
        except Stale as exc:
            raise Conflict("Order created. Reconcile the changed incident manually.") from exc
        self.store.move(
            row, "WRITTEN_BACK", "adapter", "Order and incident saved", {**data, "order": number}
        )

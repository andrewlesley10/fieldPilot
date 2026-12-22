"""Compose only from trusted fields. Dispatcher additions stay explicitly attributed."""

from typing import Literal

from pydantic import AwareDatetime, Field

from .diagnosis import Diagnosis, requirements
from .dispatch import Candidate, deadline
from .domain import Record, Ticket
from .language import Language
from .store import Conflict, Data
from .triage import INJECTION, Triage, priority


class Edits(Record):
    technician: str | None = None
    slot: AwareDatetime | None = None
    priority: int | None = Field(default=None, ge=1, le=5)
    instruction: str = Field(default="", max_length=300)


class Style(Record):
    verb: Literal["Inspect", "Assess", "Review"]


def compose(
    uid: str, ticket: Ticket, t: Triage, d: Diagnosis, c: Candidate, changes: Edits, verb: str
) -> Data:
    a = t.asset
    if not a or a.customer != ticket.customer or t.question:
        raise Conflict("Unresolved asset")
    if verb not in ("Inspect", "Assess", "Review"):
        raise Conflict("Unknown summary style")
    if t.priority != priority(t.impact, t.urgency, t.safety, t.stopped):
        raise Conflict("Priority mismatch")
    p = changes.priority or t.priority
    if p > t.priority:
        raise Conflict("Priority may only be raised")
    if c.start > deadline(ticket.created, p):
        raise Conflict("Arrival deadline missed")
    if INJECTION.search(changes.instruction):
        raise Conflict("Remove instruction-like text")
    skills, certs = requirements(a, t.category, t.safety)
    if not set(skills) <= set(d.skills) or not set(certs) <= set(d.certs):
        raise Conflict("Missing qualification")
    summary = f"{verb} {a.id} • {t.category} fault at {a.location}"
    evidence = [f"[{s.ref}] {s.text}" for s in d.causes]
    warnings = [s.text for s in d.warnings]
    steps = [
        "Confirm the asset tag and reported symptom.",
        "Review the cited evidence and complete manufacturer manual before service.",
        "Record actual cause, work performed and follow-up needs.",
    ]
    note = "\n".join(
        [
            summary,
            f"P{p} • {c.name} • {c.start.isoformat()}",
            "Safety",
            *warnings,
            "Possible causes and references",
            *evidence,
            "Checks",
            *steps,
            "Possible parts: " + (", ".join(d.parts) or "Unconfirmed"),
        ]
    )
    if changes.instruction:
        note += "\nDispatcher note: " + changes.instruction
    return dict(
        run=uid,
        ticket=ticket.model_dump(mode="json"),
        asset=a.model_dump(mode="json"),
        triage=t.model_dump(mode="json"),
        priority=p,
        technician=c.id,
        name=c.name,
        slot=c.start.isoformat(),
        minutes=d.minutes,
        summary=summary,
        evidence=evidence,
        safety=warnings,
        parts=d.parts,
        steps=steps,
        note=note,
        customer_message=f"We have reviewed the report for {a.id}. The proposed service window starts at {c.start:%H:%M on %d %b %Y} Colombo time. Please confirm site access.",
        verb=verb,
        edits=changes.model_dump(mode="json"),
    )


def draft(
    uid: str, ticket: Ticket, t: Triage, d: Diagnosis, c: Candidate, language: Language
) -> Data:
    style = (
        Style(verb="Inspect")
        if language.name == "rules"
        else language.ask(
            "Select a work order opening verb for this type of inspection.",
            dict(category=t.category),
            Style,
        )
    )
    return compose(uid, ticket, t, d, c, Edits(), style.verb)


def validate(plan: Data, uid: str, ticket: Ticket, t: Triage, d: Diagnosis, c: Candidate) -> None:
    if not all(s.text and s.ref for s in d.causes + d.warnings) or not d.warnings or not d.causes:
        raise Conflict("Missing evidence")
    if plan != compose(uid, ticket, t, d, c, Edits.model_validate(plan["edits"]), plan["verb"]):
        raise Conflict("Draft differs from validated evidence")

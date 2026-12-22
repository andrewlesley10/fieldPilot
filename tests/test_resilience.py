import csv
from pathlib import Path

from fieldpilot.adapter import Fake
from fieldpilot.app import DEMO_TIME, seed_demo
from fieldpilot.config import Settings
from fieldpilot.domain import Ticket
from fieldpilot.engine import Engine
from fieldpilot.language import Language
from fieldpilot.seed import assets
from fieldpilot.store import Store
from fieldpilot.triage import triage


def test_original_discovery_cases():
    rows = list(csv.DictReader(Path("docs/sample-tickets.csv").open()))
    assert len(rows) == 15
    facts = {}
    for r in rows:
        ticket = Ticket(
            id=r["ticket_id"],
            number=r["ticket_id"],
            customer=r["customer_id"],
            title=r["short_description"],
            description=r["description"],
            created=r["reported_at"],
            version="1",
        )
        facts[ticket.id] = triage(ticket, assets(), Language())
    for index in (6, 7, 8, 9, 15):
        assert facts[f"FP-{index:03}"].question
    assert facts["FP-005"].asset.id == "L-01"
    assert facts["FP-003"].impact == 1
    assert facts["FP-004"].priority == facts["FP-015"].priority == 1
    assert facts["FP-008"].asset is None
    assert facts["FP-010"].code == "-"
    assert facts["FP-011"].priority == facts["FP-012"].priority
    assert "Possible prompt injection" in facts["FP-012"].flags


def test_invalid_model_output(monkeypatch):
    calls = []

    def malformed(*args):
        calls.append(1)
        raise ValueError("bad response")

    monkeypatch.setattr(Language, "ask", malformed)
    fake = Fake(Store(":memory:"))
    seed_demo(fake)
    engine = Engine(fake, Settings(model="stub"), lambda: DEMO_TIME)
    uid = fake.store.receive(fake.get_ticket("demo-5"))
    assert engine.advance(uid)["state"] == "ESCALATED"
    assert len(calls) == 2 and not fake.order(uid)


def test_needs_info_resume(tmp_path):
    path = str(tmp_path / "checkpoint.sqlite")
    fake = Fake(Store(path))
    seed_demo(fake)
    e = Engine(fake, Settings(), lambda: DEMO_TIME)
    t = fake.get_ticket("demo-0")
    uid = e.store.receive(t)
    assert e.advance(uid)["state"] == "NEEDS_INFO"
    fake.store.db.close()
    fake = Fake(Store(path))
    t.description = "L-01 rattles on startup."
    t.version = "2"
    fake.put(t)
    restored = Engine(fake, Settings(), lambda: DEMO_TIME)
    assert restored.advance(uid)["state"] == "AWAITING_APPROVAL"
    assert restored.advance(uid)["state"] == "AWAITING_APPROVAL"
    assert (
        len(
            [
                r
                for r in fake.store.trace(uid)
                if r["kind"] == "agent" and r["data"]["agent"] == "plan"
            ]
        )
        == 1
    )
    assert not fake.order(uid)


def test_fully_booked_techs(monkeypatch):
    fake = Fake(Store(":memory:"))
    seed_demo(fake)
    monkeypatch.setattr(fake, "get_technicians", lambda: [])
    e = Engine(fake, Settings(), lambda: DEMO_TIME)
    uid = e.store.receive(fake.get_ticket("demo-5"))
    result = e.advance(uid)
    assert result["state"] == "ESCALATED"
    assert "No qualified" in result["data"]["error"]
    assert not fake.order(uid)

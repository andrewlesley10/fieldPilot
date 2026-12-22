import asyncio

import httpx
import pytest

from fieldpilot.adapter import Fake, RemoteError
from fieldpilot.app import DEMO_TIME, create_app, seed_demo
from fieldpilot.config import Settings
from fieldpilot.engine import Decision, Engine
from fieldpilot.store import Conflict, Store
from fieldpilot.writer import Edits


def start():
    f = Fake(Store(":memory:"))
    seed_demo(f)
    e = Engine(f, Settings(), lambda: DEMO_TIME)
    uid = e.store.receive(f.get_ticket("demo-5"))
    row = e.advance(uid)
    assert row["state"] == "AWAITING_APPROVAL", row
    return e, f, uid, row["data"]


def test_review():
    e, f, uid, data = start()
    with pytest.raises(Conflict):
        f.create_work_order(data["plan"])
    with pytest.raises(Conflict):
        e.decide(uid, Decision(decision="approve", hash="a" * 64), "desk")
    assert not f.order(uid)
    edits = Edits(instruction="Check in at reception.")
    preview = e.preview(uid, edits)
    assert preview["hash"] != data["hash"]
    decision = Decision(decision="approve", hash=preview["hash"], edits=edits)
    assert e.decide(uid, decision, "desk")["state"] == "WRITTEN_BACK"
    with pytest.raises(Conflict):
        e.decide(uid, decision, "desk")
    assert len(f.rows("u_fp_order")) == 1
    assert f.get_ticket("demo-5").applied == uid


def test_stale_and_reject():
    e, f, uid, data = start()
    t = f.get_ticket("demo-5")
    t.version = "2"
    f.put(t)
    with pytest.raises(Conflict):
        e.decide(uid, Decision(decision="approve", hash=data["hash"]), "desk")
    row = e.store.get(uid)
    assert row["data"]["hash"] != data["hash"]
    assert (
        e.decide(
            uid, Decision(decision="reject", hash=row["data"]["hash"], reason="duplicate"), "desk"
        )["state"]
        == "REJECTED"
    )
    assert not f.order(uid)


@pytest.mark.parametrize("status,final,count", [(503, "WRITTEN_BACK", 2), (400, "ESCALATED", 1)])
def test_partial_failure(monkeypatch, status, final, count):
    e, f, uid, data = start()
    original = f.update_ticket
    calls = []

    def fail(plan):
        calls.append(1)
        if len(calls) == 1:
            raise RemoteError(status, "failed")
        return original(plan)

    monkeypatch.setattr(f, "update_ticket", fail)
    assert e.decide(uid, Decision(decision="approve", hash=data["hash"]), "desk")["state"] == final
    assert len(f.rows("u_fp_order")) == 1 and len(calls) == count


def test_http():
    app = create_app(Settings(db=":memory:", password="test"))
    app.state.engine.poll()

    async def check():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://testserver"
        ) as c:
            assert (await c.get("/api/runs")).status_code == 401
            c.auth = ("dispatcher", "test")
            assert len((await c.get("/api/runs")).json()["rows"]) == 6
            assert (await c.post("/api/demo", json={})).status_code == 403
            assert (await c.get("/api/operations")).json()["runs"] == 6

    asyncio.run(check())

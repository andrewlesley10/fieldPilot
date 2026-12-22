import httpx
import pytest

from fieldpilot.adapter import RemoteError, ServiceNow, fields
from fieldpilot.config import Settings
from fieldpilot.domain import Ticket, now
from fieldpilot.store import GRAPH, Conflict, Store


def test_transitions(tmp_path):
    path = str(tmp_path / "runs.sqlite")
    s = Store(path)
    t = Ticket(
        id="a", number="1", title="a", customer="b", description="", created=now(), version="1"
    )
    uid = s.receive(t)
    assert s.receive(t) == uid
    before = s.get(uid)
    s.move(before, "TRIAGED", "agent", "ready", {})
    with pytest.raises(Conflict):
        s.move(before, "NEEDS_INFO", "agent", "", {})
    s.db.close()
    s = Store(path)
    assert s.get(uid)["state"] == "TRIAGED"
    for old in GRAPH:
        for new in GRAPH:
            with s.db:
                s.db.execute("UPDATE runs SET state=? WHERE id=?", (old, uid))
            if new in GRAPH[old]:
                s.move(s.get(uid), new, "test", "ok", {})
                assert s.get(uid)["state"] == new
            else:
                with pytest.raises(Conflict):
                    s.move(s.get(uid), new, "test", "", {})


def remote(handler):
    return ServiceNow(
        Store(":memory:"),
        Settings(sn_url="https://dev12.service-now.com"),
        httpx.Client(base_url="https://example.org/", transport=httpx.MockTransport(handler)),
    )


@pytest.mark.parametrize("status,attempts", [(403, 1), (503, 3), (422, 1)])
def test_backoff(status, attempts, monkeypatch):
    monkeypatch.setattr("time.sleep", lambda _: None)
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(status, text="error")

    with pytest.raises(RemoteError):
        remote(handler).get_new_tickets()
    assert len(calls) == attempts and "sysparm_fields" in calls[0].url.params
    with pytest.raises(Conflict):
        fields("incident", {"assigned_to": "x", "admin": True})


def test_reject_unscoped_assets():
    from fieldpilot.seed import assets

    def handler(request):
        return httpx.Response(
            200,
            json={
                "result": [
                    {
                        "u_customer": "PC-01",
                        "u_code": "L-01",
                        "u_data": assets()[0].model_dump_json(),
                    }
                ]
            },
        )

    with pytest.raises(Conflict):
        remote(handler).get_assets("PC-02")

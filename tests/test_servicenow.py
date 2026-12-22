"""Exercise the actual HTTP mapping and checkpoint sequence without a PDI."""

import json

import httpx

from fieldpilot.adapter import ALLOWED, ServiceNow
from fieldpilot.app import DEMO_TIME
from fieldpilot.config import Settings
from fieldpilot.engine import Decision, Engine
from fieldpilot.seed import assets, technicians
from fieldpilot.store import Store
from scripts.rebuild_instance import provision


def test_pdi_contract():
    incident = dict(
        sys_id="a" * 32,
        number="INC123",
        short_description="D-12 weak suction",
        description="We have a spare.",
        u_fp_customer="PC-01",
        u_fp_run="",
        sys_created_on="2026-12-08 02:40:00",
        sys_updated_on="2026-12-08 02:40:00",
        sys_mod_count="1",
        active="true",
    )
    a = next(a for a in assets() if a.id == "D-12")
    tech = technicians()[2]
    tables = {
        "incident": [incident],
        "u_fp_order": [],
        "u_fp_asset": [dict(u_code=a.id, u_customer=a.customer, u_data=a.model_dump_json())],
        "u_fp_tech": [dict(u_code=tech.id, u_user="b" * 32, u_data=tech.model_dump_json())],
        "u_fp_skill": [
            dict(u_tech=tech.id, u_skill=s, u_expires="2031-01-01")
            for s in [*tech.skills, "cert.machine"]
        ],
    }
    writes = []

    def handler(request):
        table = request.url.path.split("/")[1]
        assert request.url.params["sysparm_fields"]
        if request.method == "GET":
            return httpx.Response(200, json=dict(result=tables[table]))
        payload = json.loads(request.content)
        assert set(payload) == ALLOWED[table]
        writes.append(request.method)
        if table == "u_fp_order":
            tables[table].append(dict(payload, sys_id="c" * 32))
            # Simulate a lost acknowledgement after a committed POST.
            raise httpx.ReadTimeout("lost response")
        assert payload["assigned_to"] == "b" * 32
        incident.update(payload)
        return httpx.Response(200, json=dict(result=incident))

    remote = ServiceNow(
        Store(":memory:"),
        Settings(sn_url="https://dev1.service-now.com"),
        httpx.Client(base_url="https://example.org/", transport=httpx.MockTransport(handler)),
    )
    e = Engine(remote, Settings(), lambda: DEMO_TIME)
    e.poll()
    row = e.store.all()[0]
    assert not writes
    assert (
        e.decide(row["id"], Decision(decision="approve", hash=row["data"]["hash"]), "dispatcher")[
            "state"
        ]
        == "WRITTEN_BACK"
    )
    assert writes == ["POST", "PATCH"] and len(tables["u_fp_order"]) == 1
    assert incident["u_fp_run"] == row["id"]


def test_setup_rerun(monkeypatch):
    monkeypatch.setenv("SN_PASSWORD", "example")
    db = {}

    def handler(request):
        rows = db.setdefault(request.url.path, [])
        if request.method == "GET":
            conditions = dict(
                item.split("=", 1) for item in request.url.params["sysparm_query"].split("^")
            )
            return httpx.Response(
                200,
                json=dict(
                    result=[r for r in rows if all(r.get(k) == v for k, v in conditions.items())]
                ),
            )
        row = dict(json.loads(request.content), sys_id=str(len(rows) + 1))
        rows.append(row)
        return httpx.Response(201, json=dict(result=row))

    with httpx.Client(base_url="https://example.org/", transport=httpx.MockTransport(handler)) as c:
        provision(c)
        before = {k: len(v) for k, v in db.items()}
        provision(c)
        assert before == {k: len(v) for k, v in db.items()}
        assert before["/u_fp_asset"] == 120 and before["/u_fp_customer"] == 40

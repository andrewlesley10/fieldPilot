"""Remote boundary. Writes require a durable approval and are reconciled on retry."""

import json
import re
import time
from abc import ABC, abstractmethod
from datetime import UTC, date, datetime, timedelta

import httpx

from .config import Settings
from .domain import Asset, Job, Tech, Ticket
from .seed import assets, technicians
from .store import Conflict, Data, Store, digest, dump


class Stale(Exception):
    pass


class RemoteError(Exception):
    def __init__(self, status: int, body: str) -> None:
        self.status = status
        self.body = body[:2000]
        super().__init__(f"Table API status {status}")

    @property
    def retryable(self) -> bool:
        return self.status == 0 or self.status >= 500


ALLOWED = {
    "u_fp_order": set(
        "u_run u_incident u_asset u_technician u_start u_duration u_summary u_plan_hash u_data".split()
    ),
    "incident": set(
        "priority impact urgency category assigned_to state work_notes u_fp_run".split()
    ),
}


def fields(table: str, payload: Data) -> None:
    if table not in ALLOWED or set(payload) != ALLOWED[table]:
        raise Conflict("Unexpected outbound fields")


def job(plan: Data) -> Job:
    start = datetime.fromisoformat(plan["slot"])
    a = Asset.model_validate(plan["asset"])
    return Job(
        start=start,
        end=start + timedelta(minutes=plan["minutes"]),
        site=a.site,
        asset=a.id,
        model=a.model,
        customer=a.customer,
    )


class Adapter(ABC):
    def __init__(self, store: Store) -> None:
        self.store = store

    @abstractmethod
    def get_new_tickets(self) -> list[Ticket]: ...
    @abstractmethod
    def get_ticket(self, key: str) -> Ticket: ...
    @abstractmethod
    def get_assets(self, customer: str) -> list[Asset]: ...
    @abstractmethod
    def get_technicians(self) -> list[Tech]: ...
    @abstractmethod
    def order(self, run: str) -> Data | None: ...
    @abstractmethod
    def _send(self, table: str, key: str, payload: Data) -> str: ...
    def _write(self, table: str, plan: Data, payload: Data) -> str:
        uid = plan["run"]
        fields(table, payload)
        if not self.store.authorized(uid, plan):
            raise Conflict("Missing matching approval")
        ticket = self.get_ticket(plan["ticket"]["id"])
        if ticket.applied == uid and table == "incident":
            return ticket.id
        if ticket.version != plan["ticket"]["version"] or not ticket.active or ticket.applied:
            raise Stale()
        self.store.record(uid, "write_request", table=table, payload=payload)
        try:
            result = self._send(table, ticket.id, payload)
        except RemoteError as err:
            self.store.record(uid, "write_failure", table=table, status=err.status, body=err.body)
            raise
        self.store.record(uid, "write_success", table=table, id=result)
        return result

    def create_work_order(self, plan: Data) -> str:
        existing = self.order(plan["run"])
        if existing:
            if existing["u_plan_hash"] != digest(plan):
                raise Conflict("Existing order differs. Reconcile manually.")
            return str(existing["sys_id"])
        return self._write(
            "u_fp_order",
            plan,
            dict(
                u_run=plan["run"],
                u_incident=plan["ticket"]["id"],
                u_asset=plan["asset"]["id"],
                u_technician=plan["technician"],
                u_start=plan["slot"],
                u_duration=str(plan["minutes"]),
                u_summary=plan["summary"],
                u_plan_hash=digest(plan),
                u_data=dump(plan),
            ),
        )

    def update_ticket(self, plan: Data) -> str:
        triage = plan["triage"]
        return self._write(
            "incident",
            plan,
            dict(
                priority=str(plan["priority"]),
                impact=str(triage["impact"]),
                urgency=str(triage["urgency"]),
                category="hardware",
                assigned_to=plan["technician"],
                state="2",
                work_notes=plan["note"],
                u_fp_run=plan["run"],
            ),
        )


class Fake(Adapter):
    """In memory with Store(':memory:'). Also supports persistent local demos."""

    def put(self, t: Ticket) -> None:
        with self.store.lock, self.store.db:
            self.store.db.execute(
                "INSERT OR REPLACE INTO simulated VALUES('incident',?,?)",
                (t.id, t.model_dump_json()),
            )

    def rows(self, kind: str) -> list[Data]:
        with self.store.lock:
            return [
                json.loads(r[0])
                for r in self.store.db.execute("SELECT data FROM simulated WHERE kind=?", (kind,))
            ]

    def get_new_tickets(self) -> list[Ticket]:
        return [
            Ticket.model_validate(r)
            for r in self.rows("incident")
            if not r["applied"] and r["active"]
        ]

    def get_ticket(self, key: str) -> Ticket:
        return next(Ticket.model_validate(r) for r in self.rows("incident") if r["id"] == key)

    def get_assets(self, customer: str) -> list[Asset]:
        return [a for a in assets() if a.customer == customer]

    def get_technicians(self) -> list[Tech]:
        techs = technicians()
        assignments(techs, self.rows("u_fp_order"))
        return techs

    def order(self, run: str) -> Data | None:
        return next((r for r in self.rows("u_fp_order") if r["u_run"] == run), None)

    def _send(self, table: str, key: str, payload: Data) -> str:
        with self.store.lock, self.store.db:
            if table == "incident":
                ticket = self.get_ticket(key)
                ticket.applied = payload["u_fp_run"]
                ticket.version += ".1"
                self.put(ticket)
                return key
            uid = payload["u_run"]
            number = f"WO-{len(self.rows(table)) + 1:04}"
            self.store.db.execute(
                "INSERT INTO simulated VALUES(?,?,?)",
                (table, uid, dump(dict(**payload, sys_id=number))),
            )
            return number


def assignments(techs: list[Tech], orders: list[Data]) -> None:
    by_id = {t.id: t for t in techs}
    for o in orders:
        plan = json.loads(o["u_data"])
        if digest(plan) != o["u_plan_hash"]:
            raise Conflict("Order data mismatch")
        by_id[plan["technician"]].jobs.append(job(plan))


INCIDENT = "sys_id,number,short_description,description,u_fp_customer,u_fp_run,sys_created_on,sys_updated_on,sys_mod_count,active"


def identifier(value: str) -> str:
    if not re.fullmatch("[a-f0-9]{32}", value):
        raise Conflict("Invalid record identifier")
    return value


class ServiceNow(Adapter):
    def __init__(
        self, store: Store, settings: Settings, client: httpx.Client | None = None
    ) -> None:
        super().__init__(store)
        host = settings.sn_url.rstrip("/")
        if not re.fullmatch(r"https://dev[0-9]+\.service-now\.com", host):
            raise ValueError("PDI origin required")
        self.client = client or httpx.Client(
            base_url=host + "/api/now/table/",
            auth=(settings.sn_user, settings.sn_password.get_secret_value()),
            timeout=15,
            trust_env=False,
        )

    def _request(self, method: str, path: str, params: Data, body: Data | None = None) -> Data:
        if method != "GET":
            if method not in {"PATCH", "POST"} or not body:
                raise Conflict("Unsupported write")
            fields(path.split("/")[0], body)
        for attempt in range(3):
            try:
                r = self.client.request(method, path, params=params, json=body)
                if r.is_success:
                    return dict(r.json())
                err = RemoteError(r.status_code, r.text)
            except httpx.TransportError as exc:
                err = RemoteError(0, type(exc).__name__)
            if method != "GET" or not err.retryable or attempt == 2:
                raise err
            time.sleep(0.2 * 2**attempt)
        raise AssertionError()

    def rows(self, table: str, columns: str, query: str = "") -> list[Data]:
        result: list[Data] = []
        while True:
            page = self._request(
                "GET",
                table,
                dict(
                    sysparm_fields=columns,
                    sysparm_query=(query + "^" if query else "") + "ORDERBYsys_id",
                    sysparm_limit=100,
                    sysparm_offset=len(result),
                    sysparm_exclude_reference_link="true",
                ),
            )["result"]
            if any(set(columns.split(",")) - set(row) for row in page):
                raise Conflict("Missing fields. Check PDI ACLs.")
            result.extend(page)
            if len(page) < 100:
                return result

    def ticket(self, r: Data) -> Ticket:
        if not re.fullmatch("PC-[0-9]{2}", r["u_fp_customer"]):
            raise Conflict("Invalid tenant")
        return Ticket(
            id=identifier(r["sys_id"]),
            number=r["number"],
            customer=r["u_fp_customer"],
            title=r["short_description"],
            description=r["description"],
            created=datetime.fromisoformat(r["sys_created_on"]).replace(tzinfo=UTC),
            version=r["sys_updated_on"] + "/" + r["sys_mod_count"],
            applied=r["u_fp_run"],
            active=r["active"] == "true",
        )

    def get_ticket(self, key: str) -> Ticket:
        rows = self.rows("incident", INCIDENT, "sys_id=" + identifier(key))
        if len(rows) != 1 or rows[0]["sys_id"] != key:
            raise Conflict("Incident mismatch")
        return self.ticket(rows[0])

    def get_new_tickets(self) -> list[Ticket]:
        return [
            self.ticket(r)
            for r in self.rows(
                "incident", INCIDENT, "active=true^u_fp_customerISNOTEMPTY^u_fp_runISEMPTY"
            )
            if r["active"] == "true" and r["u_fp_customer"] and not r["u_fp_run"]
        ]

    def get_assets(self, customer: str) -> list[Asset]:
        if not re.fullmatch("PC-[0-9]{2}", customer):
            raise Conflict("Bad customer")
        rows = self.rows("u_fp_asset", "u_code,u_customer,u_data", "u_customer=" + customer)
        items = []
        for r in rows:
            a = Asset.model_validate_json(r["u_data"])
            if a.customer != customer or r["u_customer"] != customer or a.id != r["u_code"]:
                raise Conflict("Asset mismatch")
            items.append(a)
        return items

    def get_technicians(self) -> list[Tech]:
        skills = self.rows("u_fp_skill", "u_tech,u_skill,u_expires")
        techs = []
        for r in self.rows("u_fp_tech", "u_code,u_user,u_data"):
            tech = Tech.model_validate_json(r["u_data"])
            if tech.id != r["u_code"]:
                raise Conflict("Profile mismatch")
            tech.id = identifier(r["u_user"])
            tech.skills = []
            tech.certs = {}
            for s in skills:
                if s["u_tech"] != r["u_code"]:
                    continue
                if s["u_skill"].startswith("cert."):
                    tech.certs[s["u_skill"][5:]] = date.fromisoformat(s["u_expires"])
                else:
                    tech.skills.append(s["u_skill"])
            techs.append(tech)
        assignments(techs, self.rows("u_fp_order", "u_data,u_plan_hash"))
        return techs

    def order(self, run: str) -> Data | None:
        found = self.rows("u_fp_order", "sys_id,u_run,u_plan_hash", "u_run=" + identifier(run))
        if not found:
            return None
        if len(found) != 1 or found[0]["u_run"] != run:
            raise Conflict("Run mismatch")
        return found[0]

    def _send(self, table: str, key: str, payload: Data) -> str:
        fields(table, payload)
        method, path = (
            ("PATCH", "incident/" + identifier(key)) if table == "incident" else ("POST", table)
        )
        marker = "u_fp_run" if table == "incident" else "u_run"
        if table == "u_fp_order" and len(payload["u_data"]) > 32000:
            raise Conflict("Work order exceeds storage limit")
        verify = ["sys_id", marker] + (
            ["priority", "assigned_to", "state"]
            if table == "incident"
            else ["u_plan_hash", "u_data"]
        )
        row = self._request(
            method,
            path,
            {"sysparm_fields": ",".join(verify), "sysparm_exclude_reference_link": "true"},
            payload,
        )["result"]
        if any(row.get(k) != payload[k] for k in verify[1:]):
            raise Conflict("ServiceNow returned different saved fields. Reconcile manually.")
        if table == "incident" and row["sys_id"] != key:
            raise Conflict("Incident response mismatch")
        return identifier(row["sys_id"])

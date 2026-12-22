"""Idempotent provisioning for an isolated PDI. Never used by the runtime."""

import argparse
import json
import os
import re
from typing import Any

import httpx

from fieldpilot.seed import assets, technicians

TABLES = {
    "u_fp_customer": "code name",
    "u_fp_asset": "code customer data",
    "u_fp_tech": "code user data",
    "u_fp_skill": "code tech skill expires",
    "u_fp_order": "run incident asset technician start duration summary plan_hash data",
}
EXTRA = "fp_customer fp_run"
INCIDENT_WRITES = "priority impact urgency category assigned_to state work_notes u_fp_run"


def provision(client: httpx.Client) -> None:
    def ensure(table: str, keys: dict[str, str], **values: Any) -> str:
        query = "^".join(f"{k}={v}" for k, v in keys.items())
        response = client.get(
            table,
            params={
                "sysparm_query": query,
                "sysparm_fields": ",".join(["sys_id", *keys]),
                "sysparm_exclude_reference_link": "true",
                "sysparm_limit": 2,
            },
        )
        response.raise_for_status()
        rows = response.json()["result"]
        if rows:
            if len(rows) != 1 or any(rows[0].get(k) != v for k, v in keys.items()):
                raise ValueError("Unexpected existing record in " + table)
            return str(rows[0]["sys_id"])
        result = client.post(table, params={"sysparm_fields": "sys_id"}, json={**keys, **values})
        result.raise_for_status()
        return str(result.json()["result"]["sys_id"])

    role = ensure(
        "sys_user_role", {"name": "u_fieldpilot_api"}, description="PlantCare synthetic dispatch"
    )
    for table, fields in {**TABLES, "incident": EXTRA}.items():
        if table != "incident":
            ensure(
                "sys_db_object",
                {"name": table},
                label=table.replace("_", " ").title(),
                is_extendable=False,
                access="public",
                web_service_access=True,
            )
        for field in fields.split():
            ensure(
                "sys_dictionary",
                {"name": table, "element": "u_" + field},
                column_label=field.replace("_", " ").title(),
                internal_type="string",
                max_length=32000 if field == "data" else 512 if field == "summary" else 80,
                unique=field in ("code", "run"),
            )

    def grant(name: str, op: str, script: str = "") -> None:
        acl = ensure(
            "sys_security_acl",
            {
                "name": name,
                "operation": op,
                "type": "record",
                "description": "FieldPilot pilot ACL",
            },
            active=True,
            advanced=bool(script),
            script=script,
        )
        ensure("sys_security_acl_role", {"sys_security_acl": acl, "sys_user_role": role})

    for table in TABLES:
        grant(table, "read")
    grant("u_fp_order", "create")
    for op in ("read", "write"):
        grant("incident", op, "answer = !gs.nil(current.u_fp_customer);")
    for field in INCIDENT_WRITES.split():
        grant("incident." + field, "write", "answer = !gs.nil(current.u_fp_customer);")
    for i in range(1, 41):
        ensure("u_fp_customer", {"u_code": f"PC-{i:02}"}, u_name=f"PlantCare Factory {i:02}")
    for asset in assets():
        ensure(
            "u_fp_asset",
            {"u_code": asset.id},
            u_customer=asset.customer,
            u_data=asset.model_dump_json(),
        )
    for tech in technicians():
        uid = ensure(
            "sys_user",
            {"user_name": "fp.tech." + tech.id},
            first_name=tech.name,
            last_name="PlantCare",
            locked_out=True,
        )
        ensure("u_fp_tech", {"u_code": tech.id}, u_user=uid, u_data=tech.model_dump_json())
        for skill in tech.skills + ["cert." + x for x in tech.certs]:
            expiry = (
                tech.certs.get(skill.removeprefix("cert.")) if skill.startswith("cert.") else None
            )
            ensure(
                "u_fp_skill",
                {"u_code": tech.id + "." + skill},
                u_tech=tech.id,
                u_skill=skill,
                u_expires=str(expiry or ""),
            )
    ensure(
        "incident",
        {"short_description": "FieldPilot pilot — weak suction D-12", "u_fp_customer": "PC-01"},
        description="D-12 has weak suction. A spare is available.",
    )
    user = ensure(
        "sys_user",
        {"user_name": "fieldpilot.api"},
        web_service_access_only=True,
        user_password=os.environ["SN_PASSWORD"],
        last_name="FieldPilot",
    )
    ensure("sys_user_has_role", {"user": user, "role": role})


if __name__ == "__main__":
    from dotenv import load_dotenv

    load_dotenv(os.getenv("FP_ENV", ".env"), interpolate=False)
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    if not parser.parse_args().apply:
        print(
            json.dumps(
                {
                    "tables": TABLES,
                    "customers": 40,
                    "assets": len(assets()),
                    "technicians": len(technicians()),
                }
            )
        )
    else:
        host = os.environ["SN_URL"].rstrip("/")
        if not re.fullmatch(r"https://dev[0-9]+\.service-now\.com", host) or not os.environ.get(
            "SN_PASSWORD"
        ):
            raise SystemExit("Require synthetic dev PDI host and integration password")
        import getpass

        setup_user = os.getenv("SN_SETUP_USER") or input(
            "Provisioning account for this developer instance: "
        )
        setup_password = os.getenv("SN_SETUP_PASSWORD") or getpass.getpass(
            "Provisioning password (not saved): "
        )
        with httpx.Client(
            base_url=host + "/api/now/table/",
            auth=(setup_user, setup_password),
            timeout=30,
            trust_env=False,
        ) as client:
            provision(client)

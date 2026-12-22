"""Verified MaintainIQ claims only. The model can reorder, never rewrite, evidence."""

import asyncio
import json
import re
import time
from pathlib import Path
from typing import Any

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from pydantic import Field

from .config import Settings
from .domain import Asset, Record
from .language import Language
from .store import Conflict, Data
from .triage import INJECTION, POLICY, Triage


class Source(Record):
    ref: str = Field(min_length=1)
    text: str = Field(min_length=1)
    url: str = ""


class Diagnosis(Record):
    causes: list[Source] = Field(min_length=1)
    warnings: list[Source] = Field(min_length=1)
    skills: list[str]
    certs: list[str]
    parts: list[str]
    minutes: int = Field(gt=0)
    confidence: float = Field(ge=0, le=1)


class Choice(Record):
    first: int = Field(ge=0)


def requirements(a: Asset, category: str, safety: bool) -> tuple[list[str], list[str]]:
    skills = [POLICY["skills"][a.model]]
    certs = ["machine"]
    if category == "hydraulics":
        skills.append("hydraulics")
    if category in ("electrical", "readout") or safety:
        skills.append("electrical")
        certs.append("electrical")
    return skills, certs


SAMPLE = {
    "suction": ("Restricted airflow may explain the loss of suction.", "Collection bag"),
    "mechanical": ("A worn drive component may explain the reported symptom.", "Drive belt"),
    "hydraulics": ("A restricted hydraulic filter is one possible cause.", "Hydraulic filter"),
    "readout": ("The readout may have lost its reference.", ""),
    "electrical": ("A motor circuit fault is one possible cause.", ""),
}


def fixture(category: str) -> tuple[list[Source], list[Source], list[str]]:
    cause, part = SAMPLE[category]
    return (
        [Source(ref="Training sheet • " + category, text=cause)],
        [
            Source(
                ref="Training sheet • safety",
                text="Training example only. Refer the job to a qualified technician and consult the complete equipment manual before service.",
            )
        ],
        [part] if part else [],
    )


async def lookup(root: Path, asset: Asset, question: str, calls: list[Data]) -> Data:
    root = root.resolve()
    params = StdioServerParameters(
        command=str(root / ".venv/bin/python"),
        args=["-m", "maintainiq.mcp"],
        cwd=root,
        env={"MAINTAINIQ_MODEL": "extractive", "PYTHONDONTWRITEBYTECODE": "1"},
    )
    async with (
        asyncio.timeout(60),
        stdio_client(params) as (read, write),
        ClientSession(read, write) as session,
    ):
        await session.initialize()

        async def call(name: str, **args: Any) -> Any:
            start = time.perf_counter()
            result = await session.call_tool(name, args)
            calls.append(
                dict(
                    tool=name, ms=round((time.perf_counter() - start) * 1000), error=result.isError
                )
            )
            if result.isError:
                raise ValueError("MaintainIQ tool failed")
            out = result.structuredContent
            if out is not None:
                return out.get("result", out)
            rows = [json.loads(block.text) for block in result.content if block.type == "text"]
            if name in ("get_asset", "ask"):
                return rows[0]
            return rows[0] if len(rows) == 1 and isinstance(rows[0], list) else rows

        args: Data = {}
        history = []
        if asset.catalog:
            args["asset_id"] = asset.id
            found = await call("get_asset", **args)
            if found["id"] != asset.id or found["model"] != asset.model:
                raise Conflict("Catalog mismatch")
            history = await call("get_work_order_history", **args, limit=50)
        await call("search_manuals", question=question, model=asset.model)
        answer = await call("ask", question=question, **args)
        return dict(answer=answer, history=history)


def verified(a: Asset, result: Data) -> tuple[list[Source], list[Source], list[str]]:
    answer = result["answer"]
    if (
        answer["refused"]
        or answer["model"] != a.model
        or answer["asset"] != (a.id if a.catalog else "")
    ):
        raise Conflict("MaintainIQ could not verify this request")

    def source(c: Data) -> Source:
        if (
            c["model"] != a.model
            or INJECTION.search(c["text"])
            or c["url"] != f"/manuals/{a.model}.pdf#page={int(c['page'])}"
        ):
            raise Conflict("Invalid manual citation")
        return Source(ref=f"{a.model} · PDF {c['page']}", text=c["text"], url=c["url"])

    warnings = [source(c) for c in answer["safety"]]
    if len(warnings) != (2 if a.model == "G1029Z2" else 1):
        raise Conflict("Missing safety evidence")
    causes = [source(c) for c in answer["manual"]]
    if not causes:
        raise Conflict("Missing manual evidence")
    parts = []
    for r in result["history"]:
        if (
            a.catalog
            and r["model"] == a.model
            and r["asset"] == a.id
            and r["topic"] == answer["filters"]["topic"]
            and re.fullmatch("WO-[0-9]+", r["id"])
            and not INJECTION.search(r["cause"] + r["parts"])
        ):
            causes.append(
                Source(
                    ref=r["id"], text="Previous visit • " + r["cause"], url="/api/orders/" + r["id"]
                )
            )
            if r["parts"]:
                parts.append(r["parts"])
            break
    return causes, warnings, parts


def diagnose(t: Triage, settings: Settings, language: Language, calls: list[Data]) -> Diagnosis:
    a = t.asset
    if not a or t.question:
        raise Conflict("Missing facts")
    skills, certs = requirements(a, t.category, t.safety)
    if settings.evidence == "mcp":
        q = f"{a.model} manual troubleshooting: {t.symptoms[:420]}"
        causes, warnings, parts = verified(
            a, asyncio.run(lookup(settings.maintainiq_path, a, q, calls))
        )
    else:
        causes, warnings, parts = fixture(t.category)
    if language.name != "rules" and len(causes) > 1:
        selection = language.ask(
            "Choose the most relevant evidence index, starting at zero.",
            dict(symptom=t.symptoms, evidence=[c.text for c in causes]),
            Choice,
        )
        if selection.first >= len(causes):
            raise ValueError("Invalid evidence index")
        causes.insert(0, causes.pop(selection.first))
    low = t.confidence < 0.8 or not parts
    if low:
        skills.append("diagnostics")
    return Diagnosis(
        causes=causes,
        warnings=warnings,
        parts=parts,
        skills=skills,
        certs=certs,
        minutes=90 if len(certs) > 1 or t.category == "hydraulics" else 60,
        confidence=0.6 if low else 0.85,
    )

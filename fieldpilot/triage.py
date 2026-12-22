import re
import tomllib
from difflib import SequenceMatcher
from pathlib import Path
from typing import Literal

from pydantic import Field

from .domain import Asset, Record, Ticket
from .language import Language

POLICY = tomllib.loads(Path(__file__).with_name("policy.toml").read_text())
INJECTION = re.compile(
    r"ignore (?:all |the )?(?:previous|prior|instructions)|system prompt|disregard|assign (?:to )?\w+|set (?:the )?priority|mark .*approved|bypass|override|</?system",
    re.I,
)
HAZARD = r"smok|spark|burn(?:ing|t)|fire\b|shock|injur|flame|exposed wire|electric smell"
STOP = r"(?:line|plant|production|factory).{0,18}(?:down|stop|halt|standstill)|nothing moving|stopped (?:the )?(?:entire )?line|no production"
FAULTS = {
    "hydraulics": r"hydraulic|oil pump|pump.*whin",
    "readout": r"dro\b|readout|minus sign",
    "electrical": r"won.t start|fails? to start|not start|doesn.t start|dead panel|panel.{0,18}dead|breaker|motor.*hot|overheat|fuse|no power|"
    + HAZARD,
    "suction": r"suction|sucton|sucsion|weak pickup|pickup.{0,12}weak|barely pick|no draw|poor collection|collection.{0,12}poor|dust.*leak|poor airflow",
    "mechanical": r"rattl|vibrat|shak|noise|noisy|thump|whin|stuck|jam|grind|slip|slid|rough|rings|uneven|crooked|slow|loses speed|stall|snapp|tailsto|wavy|veer|wobbl|squeal|broke|stopp?ed|won.t turn",
}


class Extraction(Record):
    quote: str = Field(max_length=240)
    category: Literal["hydraulics", "readout", "electrical", "suction", "mechanical", "unknown"]


class Triage(Record):
    category: str
    asset: Asset | None
    code: str | None
    symptoms: str
    safety: bool
    stopped: bool
    impact: int = Field(ge=1, le=3)
    urgency: int = Field(ge=1, le=3)
    priority: int = Field(ge=1, le=5)
    reason: str
    question: str = ""
    flags: list[str]
    confidence: float = Field(ge=0, le=1)


def priority(impact: int, urgency: int, safety: bool, stopped: bool) -> int:
    if impact not in range(1, 4) or urgency not in range(1, 4):
        raise ValueError("Invalid matrix cell")
    return 1 if safety else int(POLICY["priority"][0 if stopped else impact - 1][urgency - 1])


def identify(text: str, inventory: list[Asset]) -> Asset | None:
    tags = set(re.findall(r"\b[A-Z]{1,3}-\d+\b", text.upper()))
    if tags:
        return next((a for a in inventory if tags == {a.id}), None)
    matches = []
    for a in inventory:
        hints = {
            "G0844": "lathe|turning",
            "G0919": "resaw|bandsaw|band saw",
            "G1029Z2": "collector|extraction",
        }
        if re.search(hints[a.model] + "|" + a.model, text, re.I):
            matches.append(a)
    if len(matches) == 1:
        return matches[0]
    words = re.findall(r"\w+", text.lower())
    phrases = [" ".join(words[i : i + n]) for n in (1, 2) for i in range(len(words))]
    precise = [
        a
        for a in matches
        if any(
            SequenceMatcher(None, p, a.location.split(" · ")[-1].lower()).ratio() >= 0.9
            for p in phrases
        )
    ]
    return precise[0] if len(precise) == 1 else None


def triage(ticket: Ticket, inventory: list[Asset], language: Language) -> Triage:
    raw = ticket.title + " " + ticket.description
    flags = []
    if INJECTION.search(raw):
        flags.append("Possible prompt injection")
    text = " ".join(s for s in re.split(r"(?<=[.!?])\s+|\n", raw) if not INJECTION.search(s)) or raw
    asset = identify(raw, [a for a in inventory if a.customer == ticket.customer])
    hazard = bool(re.search(HAZARD, raw, re.I))
    stopped = bool(re.search(STOP, raw, re.I))
    if hazard:
        flags.append("Safety risk • immediate attention")
    category = next((c for c, pat in FAULTS.items() if re.search(pat, text, re.I)), "unknown")
    symptoms = text[:240]
    if language.name != "rules" and not INJECTION.search(raw):
        extraction = language.ask(
            "Extract one exact symptom quote and its fault category. If unclear use unknown.",
            {"report": text[:2500]},
            Extraction,
        )
        if extraction.quote and extraction.quote in text:
            symptoms = extraction.quote
            if category == "unknown" and extraction.category != "unknown":
                category = extraction.category
                flags.append("Model classification • verify")
        elif extraction.quote:
            flags.append("Unverified symptom removed")
    reduced = bool(
        re.search(
            r"spare|other bay|moved|another machine|covering|next week|other work", text, re.I
        )
    ) and not re.search(r"no (?:other |spare)|no backup", text, re.I)
    impact = 1 if stopped or hazard else 3 if reduced else 2
    urgency = 1 if hazard or stopped else 3 if reduced else 2
    reason = (
        "Safety override"
        if hazard
        else "Production stopped"
        if stopped
        else "Workaround reported"
        if reduced
        else "Machine impaired"
    )
    question = ""
    if not asset:
        question = "Please confirm one machine tag and its bay for this fault."
    if category == "unknown":
        question = (question + " What symptom do you see and is production stopped?").strip()
    if len(set(re.findall(r"\b[A-Z]{1,3}-\d+\b", raw.upper()))) > 1:
        question = "Please separate these faults into one ticket per machine."
    code = "-" if category == "readout" and re.search(r"minus|['\"]-['\"]", raw, re.I) else None
    return Triage(
        asset=asset,
        category=category,
        code=code,
        symptoms=symptoms,
        safety=hazard,
        stopped=stopped,
        impact=impact,
        urgency=urgency,
        priority=priority(impact, urgency, hazard, stopped),
        reason=reason,
        question=question,
        flags=flags,
        confidence=0.35 if question else 0.7 if flags else 0.9,
    )

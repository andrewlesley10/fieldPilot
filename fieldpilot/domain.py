from datetime import date, datetime, timedelta, timezone
from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

LOCAL = timezone(timedelta(hours=5, minutes=30))


def now() -> datetime:
    return datetime.now(LOCAL)


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Site(Record):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)


class Asset(Record):
    id: str
    customer: str
    model: Literal["G0844", "G0919", "G1029Z2"]
    location: str
    site: Site
    serial: str
    installed: date
    catalog: bool = False


class Ticket(Record):
    id: str
    number: str
    customer: str
    title: str
    description: str
    created: AwareDatetime
    version: str
    applied: str = ""
    active: bool = True


class Job(Record):
    start: AwareDatetime
    end: AwareDatetime
    site: Site
    asset: str
    model: str
    customer: str


class Tech(Record):
    id: str
    name: str
    base: Site
    skills: list[str]
    certs: dict[str, date]
    shift_start: int = Field(ge=0, lt=24)
    shift_end: int = Field(ge=1, le=24)
    jobs: list[Job] = Field(default_factory=list)

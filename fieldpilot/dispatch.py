"""Single-job insertion into a technician's existing calendar, in Colombo time."""

from datetime import datetime, timedelta
from math import asin, ceil, cos, radians, sin, sqrt

from pydantic import AwareDatetime

from .diagnosis import Diagnosis
from .domain import LOCAL, Asset, Record, Site, Tech
from .triage import POLICY


class Candidate(Record):
    id: str
    name: str
    start: AwareDatetime
    end: AwareDatetime
    travel: int
    slack: int
    risk: bool
    factors: dict[str, float]
    score: float


def travel(a: Site, b: Site) -> int:
    x, y = radians(a.lat), radians(b.lat)
    h = sin((y - x) / 2) ** 2 + cos(x) * cos(y) * sin(radians(a.lon - b.lon) / 2) ** 2
    return ceil(2 * 6371 * asin(sqrt(min(1, h))) * 60 / POLICY["speed_kmh"])


def deadline(created: datetime, priority: int) -> datetime:
    return created + timedelta(minutes=POLICY["arrival_minutes"][priority - 1])


def candidate(
    tech: Tech,
    a: Asset,
    d: Diagnosis,
    ready: datetime,
    due: datetime,
    exact: datetime | None = None,
) -> Candidate | None:
    if not set(d.skills) <= set(tech.skills):
        return None
    day = ready.astimezone(LOCAL).replace(hour=0, minute=0, second=0, microsecond=0)
    bookings = sorted(tech.jobs, key=lambda j: j.start)
    while day <= due:
        opening = day + timedelta(hours=tech.shift_start)
        closing = day + timedelta(hours=tech.shift_end)
        previous = opening
        origin = tech.base
        daily = [j for j in bookings if j.start < closing and j.end > opening]
        for index in range(len(daily) + 1):
            following = daily[index] if index < len(daily) else None
            minutes = travel(origin, a.site)
            earliest = max(ready, previous) + timedelta(minutes=minutes)
            start = (
                exact.astimezone(LOCAL)
                if exact
                else datetime.fromtimestamp(ceil(earliest.timestamp() / 900) * 900, LOCAL)
            )
            end = start + timedelta(minutes=d.minutes)
            limit = (
                min(closing, following.start - timedelta(minutes=travel(a.site, following.site)))
                if following
                else closing
            )
            if (
                start >= earliest
                and start <= due
                and end <= limit
                and all(c in tech.certs and tech.certs[c] >= end.date() for c in d.certs)
            ):
                slack = int((due - start).total_seconds() // 60)
                past = [j for j in bookings if j.end <= ready]
                values = dict(
                    travel=max(0, 1 - minutes / 90),
                    load=1 / (1 + len(daily)),
                    experience=min(1, sum(j.model == a.model for j in past) / 5),
                    continuity=float(any(j.customer == a.customer for j in past)),
                    slack=min(1, slack / 180),
                )
                factors = {k: round(v * POLICY["weights"][k], 2) for k, v in values.items()}
                return Candidate(
                    id=tech.id,
                    name=tech.name,
                    start=start,
                    end=end,
                    travel=minutes,
                    slack=slack,
                    risk=slack < POLICY["risk_minutes"],
                    factors=factors,
                    score=round(sum(factors.values()), 2),
                )
            if following:
                previous, origin = following.end, following.site
        day += timedelta(days=1)
    return None


def rank(
    techs: list[Tech], a: Asset, d: Diagnosis, ready: datetime, due: datetime
) -> list[Candidate]:
    options = [v for t in techs if (v := candidate(t, a, d, ready, due))]
    return sorted(options, key=lambda c: (-c.score, c.start, c.id))[:3]

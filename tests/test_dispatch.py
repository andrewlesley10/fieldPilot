from datetime import datetime, timedelta

from test_triage import read

from fieldpilot.config import Settings
from fieldpilot.diagnosis import diagnose
from fieldpilot.dispatch import candidate, rank
from fieldpilot.domain import LOCAL, Job
from fieldpilot.language import Language
from fieldpilot.seed import technicians


def test_constraints_and_ties():
    triage = read("D-12 weak suction")
    a = triage.asset
    d = diagnose(triage, Settings(), Language(), [])
    tech = technicians()[2]
    ready = datetime(2026, 12, 1, 8, tzinfo=LOCAL)
    due = ready + timedelta(minutes=60)

    def check(**changes):
        return candidate(tech.model_copy(update=changes), a, d, ready, due)

    c = check()
    assert c and c.score == round(sum(c.factors.values()), 2)
    assert not check(skills=[])
    assert not check(certs={})
    assert not check(certs={"machine": ready.date() - timedelta(days=1)})
    assert not check(shift_start=10)
    assert not check(shift_end=8)
    assert not check(
        jobs=[
            Job(
                start=ready,
                end=due + timedelta(minutes=60),
                site=a.site,
                model=a.model,
                asset=a.id,
                customer=a.customer,
            )
        ]
    )
    assert candidate(tech, a, d, ready, ready) is None
    assert not candidate(tech, a, d, ready, due, exact=ready - timedelta(minutes=1))
    assert rank([], a, d, ready, due) == []
    tied = [tech.model_copy(update={"id": x}) for x in "DCBA"]
    assert [r.id for r in rank(tied, a, d, ready, due)] == list("ABC")

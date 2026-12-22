import pytest
from test_triage import read

from fieldpilot.config import Settings
from fieldpilot.diagnosis import diagnose, verified
from fieldpilot.language import Language
from fieldpilot.store import Conflict


def test_evidence():
    t = read("D-12 weak suction")
    result = diagnose(t, Settings(), Language(), [])
    assert result.causes[0].ref and result.warnings
    assert "extraction" in result.skills
    with pytest.raises(Conflict):
        verified(t.asset, {"answer": {"refused": True}})
    assert "diagnostics" in diagnose(read("B-07 minus sign"), Settings(), Language(), []).skills

from test_engine import start

from fieldpilot.engine import Decision
from fieldpilot.operations import metrics
from fieldpilot.replay import replay


def test_metrics_and_replay():
    e, f, uid, data = start()
    old = e.decide(uid, Decision(decision="approve", hash=data["hash"]), "desk")
    result = replay(old, "rules")
    assert result["after"]["state"] == "AWAITING_APPROVAL"
    assert result["before"]["priority"] == result["after"]["priority"]
    assert len(f.rows("u_fp_order")) == 1
    report = metrics(e.store)
    assert report["approval_rate"] == 1
    assert report["edit_rate"] == 0 and report["failures"] == 0
    assert report["agents"]["dispatch"]["count"] == 1

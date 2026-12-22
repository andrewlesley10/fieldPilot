from fieldpilot.seed import assets, technicians


def test_inventory():
    rows = assets()
    assert len({a.id for a in rows}) == len(rows) == 120
    assert len({a.customer for a in rows}) == 40
    assert sum(a.catalog for a in rows) == 6
    assert len({t.id for t in technicians()}) == 12

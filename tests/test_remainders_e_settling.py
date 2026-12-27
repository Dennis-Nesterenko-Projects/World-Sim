"""Lane E fiscal reader (register 6317): fixed/subsidy payee-absent
uncredited named, wage shadow, floor breaches named, town asymmetry
filed. Trace-only, no flow/dial change."""
from world_sim.country_registry import FIRST_ENTRY
from world_sim.governments import STATE_ID, GovernmentsWorld


def _world(off=False, days=5):
    w = GovernmentsWorld(seed=20261024)
    w._lane_e_off = off
    w.run(days)
    return w


def test_fixed_trace_identity_and_levels():
    w = _world()
    tr = w.lane_e_trace()
    assert tr["proved"]
    assert tr["fixed_rows"] == 7 * 5
    for lvl, rows in (("country", 5), ("state", 5),
                      ("county", 10), ("town", 15)):
        assert tr["fixed_by_level"][lvl]["rows"] == rows
    assert tr["fixed_by_level"]["town"]["total"] == 15 * 30.0
    assert tr["fixed_by_level"]["county"]["total"] == 10 * 120.0
    assert tr["uncredited_named_total"] == tr["fixed_total"]
    assert tr["credited_shadow_total"] == tr["wage_total"]


def test_subsidy_and_wage_rows():
    w = _world(days=15)
    tr = w.lane_e_trace()
    assert tr["proved"]
    # Subsidy day1 + days12-15 in standalone fiscal step pattern:
    # at minimum subsidy rows exist or are absent consistently.
    country_rows = [r for r in w.lane_e_rows
                    if r["link"] == "fixed" and r["level"] == "country"]
    assert tr["subsidy_days"] == sum(
        1 for r in country_rows if r["subsidy_nominal"] > 0)
    assert abs(tr["subsidy_paid"] - sum(
        r["subsidy_paid"] for r in country_rows)) <= 1e-6
    wage_rows = [r for r in w.lane_e_rows if r["link"] == "wage"]
    assert tr["wage_rows"] == len(wage_rows) > 0
    assert all(r["payee"] == "households_shadow" for r in wage_rows)
    wages_total = sum(g.wages_total for g in w.governments.values())
    assert abs(tr["wage_total"] - wages_total) <= 1e-6


def test_austerity_and_town_asymmetry_filed():
    w = GovernmentsWorld(seed=20261024)
    # Force negative treasuries: country/state/county halve, town not.
    for gov in w.governments.values():
        gov.add_spending(gov.treasury + 1000.0)
    w.run(1)
    tr = w.lane_e_trace()
    assert tr["proved"]
    by = tr["fixed_by_level"]
    assert by["country"]["austerity_rows"] == 1
    assert by["state"]["austerity_rows"] == 1
    assert by["county"]["austerity_rows"] == 2
    assert by["town"]["austerity_rows"] == 0
    assert by["town"]["total"] == 90.0
    assert by["town"]["neg_before_rows"] == 3
    assert by["state"]["total"] == 125.0
    assert by["county"]["total"] == 120.0


def test_floor_snapshot_named():
    w = GovernmentsWorld(seed=20261024)
    town = [g for g in w.governments.values() if g.level == "town"][0]
    town.add_spending(town.treasury + 500.0)
    w.run(2)
    tr = w.lane_e_trace()
    floor = tr["gov_floor"][town.entity_id]
    assert floor["days"] == 2 and floor["neg_days"] >= 1
    assert floor["min"] < 0
    assert len(tr["gov_floor"]) == 7


def test_off_parent_exact_no_rows():
    on = _world(days=5)
    off = _world(off=True, days=5)
    assert off.lane_e_rows == [] and off.lane_e_snapshots == []
    assert not off.lane_e_trace()["proved"]
    for gid in on.governments:
        a, b = on.governments[gid], off.governments[gid]
        assert a.treasury == b.treasury
        assert a.spending_total == b.spending_total
        assert a.revenue_total == b.revenue_total


def test_tampers_red_and_validate_gap():
    w = _world()
    assert w.lane_e_trace()["proved"]
    fixed = [r for r in w.lane_e_rows if r["link"] == "fixed"][0]
    # Mint payee credit / absorb debit.
    fixed["credited_shadow"] += 1.0
    assert not w.lane_e_trace()["proved"]
    fixed["credited_shadow"] -= 1.0
    fixed["uncredited_named"] -= 1.0
    assert not w.lane_e_trace()["proved"]
    fixed["uncredited_named"] += 1.0
    # Invented recipient / pool holder.
    fixed["payee"] = "pool_holder"
    assert not w.lane_e_trace()["proved"]
    fixed["payee"] = "absent_uncredited"
    # Town halving unruled.
    town_row = [r for r in w.lane_e_rows
                if r["link"] == "fixed" and r["level"] == "town"][0]
    town_row["amount"] = 15.0
    town_row["uncredited_named"] = 15.0
    assert not w.lane_e_trace()["proved"]
    town_row["amount"] = 30.0
    town_row["uncredited_named"] = 30.0
    assert w.lane_e_trace()["proved"]
    # Subsidy recipient invented: paid leg without decomposition.
    country_row = [r for r in w.lane_e_rows
                   if r["link"] == "fixed"
                   and r["level"] == "country"][0]
    country_row["subsidy_paid"] += 400.0
    assert not w.lane_e_trace()["proved"]
    country_row["subsidy_paid"] -= 400.0
    # Shadow double-count: wage credited twice.
    wage_row = [r for r in w.lane_e_rows if r["link"] == "wage"][0]
    wage_row["credited_shadow"] += wage_row["amount"]
    assert not w.lane_e_trace()["proved"]
    wage_row["credited_shadow"] -= wage_row["amount"]
    assert w.lane_e_trace()["proved"]
    # Floor clamp: snapshots clamped at 0 hide negative treasury.
    w2 = GovernmentsWorld(seed=20261024)
    for gov in w2.governments.values():
        gov.add_spending(gov.treasury + 1000.0)
    w2.run(2)
    assert w2.lane_e_trace()["proved"]
    for snap in w2.lane_e_snapshots:
        snap["treasury"] = max(0.0, snap["treasury"])
    assert not w2.lane_e_trace()["proved"]
    _, _, gaps = w2.validate()
    assert any("lane_e" in g for g in gaps)

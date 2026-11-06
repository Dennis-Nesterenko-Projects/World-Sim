"""Tests for the infrastructure layer (rail / air / ports /
intra-town transit / postal), on top of the environment backbone."""

from world_sim.infrastructure import (
    Facility, InfrastructureWorld, SEED_CASH,
)


def test_formation_and_staff_targets():
    w = InfrastructureWorld(seed=20261024)
    w.run(10)
    tot = w.totals()
    assert tot["rail_operating"] == 3.0
    assert tot["air_operating"] == 3.0
    assert tot["airport_operating"] == 3.0
    assert tot["port_operating"] == 3.0
    assert tot["transit_operating"] == 3.0
    assert tot["postal_operating"] == 3.0
    for fac in w.facilities.values():
        if fac.status == "operating":
            assert fac.staff_total() <= fac.target + 1e-6


def test_cash_identity_and_validation():
    w = InfrastructureWorld(seed=20261024)
    w.run(10)
    passed, _checks, gaps = w.validate()
    assert passed and gaps == []
    for fac in w.facilities.values():
        assert abs(fac.cash - (SEED_CASH + fac.revenue - fac.costs)) < 1.0


def test_capacity_limits_rail_goods():
    w = InfrastructureWorld(seed=20261024)
    w.run(15)
    rail = [f for f in w.facilities.values() if f.kind == "rail"]
    assert rail
    # Largest pair demand exceeds capacity, so a queue exists;
    # delivered never exceeds generated.
    assert sum(f.goods_delivered for f in rail) > 0
    assert sum(f.goods_queue for f in rail) > 0
    for f in rail:
        assert f.goods_delivered <= f.goods_generated + 1e-6
        assert f.pax_delivered <= f.pax_generated + 1e-6


def test_transit_unmet_and_labour_access():
    w = InfrastructureWorld(seed=20261024)
    w.run(15)
    tot = w.totals()
    # the iron town demand (360/day) exceeds trained capacity (~306),
    # so some rides are unmet and the labour-access index is < 1.
    assert tot["transit_unmet"] > 0
    assert 0.0 < tot["labour_access_avg"] < 1.0


def test_postal_flow_and_expiry():
    # SCRUB RE-BASELINE (2026-11-05): was a 30-day run. The scrub
    # renamed the towns, and postal quality derives from
    # md5("infra-quality:<facility-key>") while the weather factor
    # derives from md5(name), so the queue builds slower under the
    # new names: first expiry lands on day 31 (25.7 expired), not
    # inside 30 days. The run is 45 days so expiry is exercised
    # with margin (595.3 expired); the mechanism is unchanged.
    w = InfrastructureWorld(seed=20261024)
    w.run(45)
    tot = w.totals()
    assert tot["mail_generated"] > 0
    assert tot["mail_delivered"] > 0
    # Flow identity: generated == delivered + expired + queued.
    assert abs(tot["mail_generated"] - tot["mail_delivered"]
               - tot["mail_expired"] - tot["mail_queued"]) < 1.0
    assert tot["mail_avg_delay_days"] >= 1.0
    # the iron town mail demand exceeds capacity, so some mail expires
    # after the 7-day limit in a 45-day run.
    assert tot["mail_expired"] > 0


def test_port_goods_queue():
    w = InfrastructureWorld(seed=20261024)
    w.run(15)
    tot = w.totals()
    assert tot["port_goods_delivered"] > 0
    # the iron town demand (120/day) exceeds port capacity (80 x eff),
    # so a port queue exists.
    assert tot["port_goods_queued"] > 0


def test_distress_closure_branch():
    w = InfrastructureWorld(seed=20261024)
    w.run(10)
    fac = next(f for f in w.facilities.values()
               if f.kind == "transit" and f.status == "operating")
    # One more negative-cash day through the real step logic
    # must close a facility already at 29 distress days.
    fac.cash = -10000.0
    fac.distress_days = 29
    w.step()
    assert fac.status == "closed"


def test_md5_determinism():
    a = InfrastructureWorld(seed=20261024).run(10).totals()
    b = InfrastructureWorld(seed=20261024).run(10).totals()
    assert a == b


def test_full_world_validation_10_days():
    w = InfrastructureWorld(seed=20261024)
    w.run(10)
    passed, _checks, gaps = w.validate()
    assert passed and gaps == []
    assert w.totals()["rail_operating"] == 3.0

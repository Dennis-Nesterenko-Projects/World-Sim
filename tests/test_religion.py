"""Tests for world_sim/religion.py — religion/culture institutions."""
from world_sim.neutral_gen import (
    TOWN_GRAIN,
    TOWN_IRON,
    TOWN_TIMBER,
    COUNTY_GRAIN_NAME,
    COUNTY_IRON_NAME,
)

from world_sim.religion import Org, ReligionCultureWorld


def _world(days=10):
    world = ReligionCultureWorld(seed=20261024)
    world.run(days)
    return world


def test_formation_and_budget_identity():
    world = _world(10)
    # One religious + one cultural organisation per original town.
    for town in (TOWN_IRON, TOWN_GRAIN, TOWN_TIMBER):
        for kind in ("religious", "cultural"):
            assert any(o.town == town and o.kind == kind
                       for o in world.orgs.values())
    for org in world.orgs.values():
        assert org.cash_identity_ok(), org.org_id
    assert world.totals()["orgs_operating"] >= 6


def test_emergence_from_conditions():
    world = ReligionCultureWorld(seed=20261024)
    # Formation demand is population + grievance + unplaced need,
    # and clears the threshold in every original town.
    for town in (TOWN_IRON, TOWN_GRAIN, TOWN_TIMBER):
        assert world._formation_demand(town) >= 20.0
    world.run(3)
    assert all(o.status == "operating" for o in world.operating())


def test_growth_split_exact_accounting():
    world = ReligionCultureWorld(seed=20261024)
    org = Org(org_id="org_test", town=TOWN_IRON, kind="religious",
              capacity=400.0, status="operating", members=390.0,
              leaders_trained=4.0, leaders_target=4.0,
              cash=1000.0, seed=1000.0)
    world.orgs[org.org_id] = org
    new = world._split_org(org)
    assert new is not None
    assert org.members == 195.0 and new.members == 195.0
    # RULE CHANGE 2026-10-25: a split DIVIDES capacity. Both
    # halves get half the parent's previous capacity (200),
    # so the member/capacity ratio stays 0.975 — above the
    # 0.90 split threshold — and only the 90-day split
    # cooldown stops an immediate re-split.
    assert org.capacity == 200.0 and new.capacity == 200.0
    assert org.leaders_target == 2.0 and new.leaders_target == 2.0
    assert org.leaders_trained == 2.0 and new.leaders_trained == 2.0
    assert org.last_split_day == 0 and new.last_split_day == 0
    assert world._split_org(org) is None
    assert world._split_org(new) is None
    assert org.cash == 500.0 and new.cash == 500.0
    assert org.cash_identity_ok() and new.cash_identity_ok()
    assert world.totals()["splits"] == 1.0


def test_merge_and_dissolution():
    world = ReligionCultureWorld(seed=20261024)
    a = Org(org_id="org_a", town=TOWN_GRAIN, kind="cultural",
            capacity=400.0, status="operating", members=40.0,
            leaders_trained=2.0, cash=300.0, seed=300.0)
    b = Org(org_id="org_b", town=TOWN_GRAIN, kind="cultural",
            capacity=400.0, status="operating", members=30.0,
            leaders_trained=1.0, cash=200.0, seed=200.0)
    world.orgs[a.org_id] = a
    world.orgs[b.org_id] = b
    assert world.merge_orgs("org_a", "org_b") is True
    assert a.members == 70.0 and a.cash == 500.0
    assert b.status == "merged"
    assert a.cash_identity_ok()
    # Different kind or town must not merge.
    c = Org(org_id="org_c", town=TOWN_GRAIN, kind="religious",
            capacity=400.0, status="operating", members=10.0, cash=50.0)
    world.orgs[c.org_id] = c
    assert world.merge_orgs("org_a", "org_c") is False
    # Distress: 10th consecutive negative-cash day closes it.
    d = Org(org_id="org_d", town=TOWN_GRAIN, kind="religious",
            capacity=20.0, status="operating", members=0.0,
            leaders_trained=0.0, leaders_target=1.0,
            cash=-10.0, seed=0.0, distress_days=9)
    world.orgs[d.org_id] = d
    world.day = 5
    world._advance_org(d)
    assert d.status == "closed"
    assert world.totals()["dissolutions"] == 1.0


def test_event_effects_on_indices():
    world = _world(15)
    assert world.totals()["events_total"] > 0
    for town in (TOWN_IRON, TOWN_GRAIN, TOWN_TIMBER):
        # Cohesion rises above its 0.50 base once members exist.
        assert world.cohesion_by_town[town] > 0.50
        # Layer grievance never exceeds the backbone read.
        assert (world.grievance_layer_by_town[town]
                <= world.grievance_backbone_by_town[town] + 1e-9)
        assert world.trust_layer_by_town[town] >= 0.60


def test_leader_shortage_lowers_growth():
    world = ReligionCultureWorld(seed=20261024)
    full = Org(org_id="org_full", town=TOWN_IRON, kind="religious",
               capacity=1000.0, status="operating", members=0.0,
               leaders_trained=10.0, leaders_target=10.0,
               leaders_quality_total=10.0, leaders_graduates=10,
               cash=2000.0, seed=2000.0)
    empty = Org(org_id="org_empty", town=TOWN_IRON, kind="religious",
                capacity=1000.0, status="operating", members=0.0,
                leaders_trained=0.0, leaders_target=10.0,
                cash=2000.0, seed=2000.0)
    world.day = 10
    world._advance_org(full)
    world._advance_org(empty)
    # Full leaders: effectiveness 1.0 -> growth 0.08*1000 + 1 = 81.
    # No leaders: effectiveness 0 -> growth 0.08*0.5*1000 + 1 = 41.
    assert full.members > empty.members
    assert abs(full.members - 81.0) < 1e-6
    assert abs(empty.members - 41.0) < 1e-6


def test_settlement_formation_honest_zero():
    # DEMOGRAPHIC PACKAGE UPDATE (ranks 3-5, 2026-10-25):
    # the grain county no longer forms. Rank 4 education drives
    # unplaced children to ~0, and formation demand is
    # pop*0.01 + grievance*pop*0.01 + unplaced*0.05, so
    # the grain county demand falls 24.71 -> 16.44, below the
    # unchanged threshold 20. the iron county's demand is 13.22,
    # also below 20, so it forms neither. The threshold was
    # not tuned away; the demand itself moved.
    world = _world(75)
    assert not any(o.town == f"{COUNTY_GRAIN_NAME} New Town 1"
                   and o.status == "operating" for o in world.orgs.values())
    assert not any(o.town == f"{COUNTY_IRON_NAME} New Town 2"
                   for o in world.orgs.values())
    # GRIEVANCE-TRUTH AUDIT UPDATE (D8 step 4, Class R,
    # 2026-10-26): settlement grievance is NO LONGER the
    # documented 0.50 fallback. the iron county New Town 2
    # never forms, so it is in no hook dict, and the fallback
    # is now 0.0 WITH a flag -- the 0.50 fallback was deleted
    # precisely because it sat on decision thresholds and
    # manufactured pressure in unmeasured layers.
    assert world.grievance_backbone_by_town[
        f"{COUNTY_IRON_NAME} New Town 2"] == 0.0
    assert world.grievance_fallback_used is True
    assert f"{COUNTY_IRON_NAME} New Town 2" in \
        world.grievance_fallback_towns


def test_md5_determinism():
    a = _world(10)
    b = _world(10)
    assert a.totals() == b.totals()


def test_full_world_validation_10_days():
    world = _world(10)
    passed, checks, gaps = world.validate()
    assert passed, gaps
    assert checks

"""Tests for world_sim/religion.py — religion/culture institutions."""
from world_sim.neutral_gen import (
    TOWN_GRAIN,
    TOWN_IRON,
    TOWN_TIMBER,
)

from world_sim.religion import (
    FORMATION_DEMAND_THRESHOLD, Org, ReligionCultureWorld,
)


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
    # GATE 643 CONVERSION (register 6187): this node used to
    # construct a generated settlement's name from a county
    # constant plus an ordinal. The second settlement's
    # dominant origin moved under L3b, its name followed, and
    # the fixture KeyErrored while the claim itself held; its
    # old comments (demands 16.44/13.22, a settlement that
    # "never forms") were already false on the parent, where
    # that settlement operated at 880.0. Settlements now come
    # from the run itself -- places() minus the original
    # towns, records keyed by settlement_id -- with no county,
    # ordinal, generated name, founding day or population
    # literal. The count is filed in the proof, not barred
    # here: expansion owns the count, and count/days/population
    # are trajectory.
    #
    # Merge-time tripwire, not an eternal truth (6186): small
    # settlements carry no orgs and no measured grievance
    # today. When Step 3 gives settlements jobs and they grow
    # past demand 20, or settlement grievance gets measured
    # instead of falling back, this fails loud and a panel
    # reclassifies it. The threshold was not tuned; nobody
    # lowers it to force a form.
    assert FORMATION_DEMAND_THRESHOLD == 20.0
    originals = (TOWN_IRON, TOWN_GRAIN, TOWN_TIMBER)
    world = ReligionCultureWorld(seed=20261024)
    exp = world._find_attr("exp")
    assert exp is not None
    track = {}
    for _ in range(75):
        world.step()
        # Snapshot fallback before this test reads any demand:
        # _formation_demand calls _grievance, so a later read
        # could manufacture the flag the node claims
        # production set.
        fallback = list(world.grievance_fallback_towns)
        places = world.places()
        for s in exp.settlements:
            if s.status != "operating":
                continue
            row = track.setdefault(s.settlement_id, {
                "eligible": 0, "in_places": 0, "fallback": 0,
                "max_demand": 0.0})
            row["eligible"] += 1
            row["in_places"] += s.name in places
            row["fallback"] += s.name in fallback
            row["max_demand"] = max(
                row["max_demand"], world._formation_demand(s.name))
    settlements = [s for s in exp.settlements
                   if s.status == "operating"]
    # Look-counter first: an empty loop would pass every zero
    # below, and so would settlements quietly falling out of
    # places() where formation never looks at them.
    assert len(settlements) > 0, track
    assert [s.name for s in settlements] == [
        p for p in world.places() if p not in originals], track
    filed = {"count": len(settlements),
             "ids": sorted(track),
             "track": track,
             "populations": {s.settlement_id: s.population
                             for s in settlements}}
    for s in settlements:
        row = track[s.settlement_id]
        assert row["eligible"] > 0, filed
        assert row["in_places"] == row["eligible"], filed
        assert row["fallback"] == row["eligible"], filed
        # Demand and zero together: orgs 0 alone can't tell
        # "below threshold" from "formation wiring is dead".
        assert row["max_demand"] < FORMATION_DEMAND_THRESHOLD, filed
        assert not any(o.town == s.name
                       for o in world.orgs.values()), filed
        # D8: unmeasured settlement grievance is 0.0 WITH a
        # flag, never the deleted 0.50 fallback. Subscript,
        # never .get(name, 0.0) -- a default would turn a
        # missing hook into the claimed zero.
        assert world.grievance_backbone_by_town[s.name] == 0.0, filed
        assert s.name in world.grievance_fallback_towns, filed
    assert world.grievance_fallback_used is True
    assert world.grievance_fallback_towns
    assert set(world.grievance_fallback_towns) <= {
        s.name for s in settlements}, filed
    # Positive control, same run: formation plainly works
    # where demand clears the line.
    for town in originals:
        for kind in ("religious", "cultural"):
            assert any(o.town == town and o.kind == kind
                       for o in world.orgs.values())
    # Real-path scenario (6187): canonical settlement demand
    # never reaches 20, so the half above can't see settlement
    # formation die -- skipping settlements in _ensure_orgs
    # would pass it. Fill the first operating settlement the
    # run made to a literal 2500.0 (never derived from the
    # constant under test) through a real flow row from a real
    # origin, step once, and both kinds must appear. Honest
    # limit: this does not pin the demand coefficients, since
    # unplaced children scale with population and could clear
    # 20 on that term alone if the population coefficient
    # were gutted.
    world2 = ReligionCultureWorld(seed=20261024)
    exp2 = world2._find_attr("exp")
    filled = None
    for _ in range(75):
        world2.step()
        ops = [s for s in exp2.settlements
               if s.status == "operating"]
        if ops:
            filled = ops[0]
            break
    assert filled is not None, "no settlement opened to fill"
    assert not any(o.town == filled.name
                   for o in world2.orgs.values())
    exp2._move_migrants(
        filled, {TOWN_IRON: 2500.0 - filled.population},
        kind="initial")
    assert filled.population == 2500.0
    world2.step()
    kinds = sorted(o.kind for o in world2.orgs.values()
                   if o.town == filled.name)
    assert kinds == ["cultural", "religious"], (filled.settlement_id, kinds)

def test_md5_determinism():
    a = _world(10)
    b = _world(10)
    assert a.totals() == b.totals()


def test_full_world_validation_10_days():
    world = _world(10)
    passed, checks, gaps = world.validate()
    assert passed, gaps
    assert checks

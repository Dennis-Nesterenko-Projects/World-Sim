"""Split-rule change tests for world_sim/religion.py.

RULE CHANGE 2026-10-25, approved by Dennis as the most
human-faithful option: on split, capacity is HALVED for
both parent and daughter (a splinter group does not get a
second full-size premises for free), leaders_target is
recomputed from the new capacity (capacity/100), and
neither half may split again for SPLIT_COOLDOWN_DAYS
(90 days, one sim season), with the daughter inheriting
the split day.  Merge, dissolution, growth, donation,
wage, maintenance, and formation rules are unchanged.
"""
from world_sim.neutral_gen import (
    TOWN_GRAIN,
    TOWN_IRON,
    TOWN_TIMBER,
)

from world_sim.religion import (
    FORMATION_DEMAND_THRESHOLD, Org, ReligionCultureWorld,
    SPLIT_COOLDOWN_DAYS,
)


def _org(org_id, capacity=1000.0, members=950.0, leaders=10.0,
         cash=2000.0):
    return Org(org_id=org_id, town=TOWN_IRON, kind="religious",
               capacity=capacity, status="operating", members=members,
               leaders_trained=leaders, leaders_target=capacity / 100.0,
               cash=cash, seed=cash)


def test_split_halves_capacity_and_recomputes_leader_target():
    assert SPLIT_COOLDOWN_DAYS == 90
    world = ReligionCultureWorld(seed=20261024)
    world.day = 20
    org = _org("org_split")
    world.orgs[org.org_id] = org
    new = world._split_org(org)
    assert new is not None
    # Members, cash, leaders halved exactly as before.
    assert org.members == 475.0 and new.members == 475.0
    assert org.cash == 1000.0 and new.cash == 1000.0
    assert org.leaders_trained == 5.0 and new.leaders_trained == 5.0
    # Capacity halved for BOTH halves, not duplicated.
    assert org.capacity == 500.0 and new.capacity == 500.0
    # Leader target recomputed from the new capacity.
    assert org.leaders_target == 5.0 and new.leaders_target == 5.0
    # Leader ratio is continuous across the split.
    assert org.leader_ratio() == 1.0 and new.leader_ratio() == 1.0
    assert org.cash_identity_ok() and new.cash_identity_ok()


def test_cooldown_blocks_immediate_resplit_and_daughter_inherits_it():
    world = ReligionCultureWorld(seed=20261024)
    world.day = 20
    org = _org("org_parent")
    world.orgs[org.org_id] = org
    new = world._split_org(org)
    assert new is not None
    # Ratio is still 0.95, above the 0.90 threshold, and
    # members (475) clear the 200 minimum — only the
    # cooldown stops a re-split, for both halves.
    assert org.members / org.capacity == 0.95
    assert org.last_split_day == 20
    assert new.last_split_day == 20  # daughter inherits it
    assert world._split_org(org) is None
    assert world._split_org(new) is None
    # One day before the cooldown ends, still blocked.
    world.day = 20 + SPLIT_COOLDOWN_DAYS - 1
    assert world._split_org(org) is None
    assert world._split_org(new) is None
    assert world.totals()["splits"] == 1.0


def test_cooldown_expiry_allows_later_split():
    world = ReligionCultureWorld(seed=20261024)
    world.day = 20
    org = _org("org_parent")
    world.orgs[org.org_id] = org
    world._split_org(org)
    world.day = 20 + SPLIT_COOLDOWN_DAYS  # exactly 90 days later
    second = world._split_org(org)
    assert second is not None
    assert org.capacity == 250.0 and second.capacity == 250.0
    assert org.members == 237.5 and second.members == 237.5
    assert org.last_split_day == 110 and second.last_split_day == 110
    assert world.totals()["splits"] == 2.0


def test_running_totals_reconcile_after_split():
    world = ReligionCultureWorld(seed=20261024)
    world.day = 20
    org = _org("org_parent")
    world.orgs[org.org_id] = org
    world._split_org(org)
    t = world.totals()
    ops = [o for o in world.orgs.values() if o.status == "operating"]
    assert len(ops) == 2
    assert abs(t["members_total"] - sum(o.members for o in ops)) < 1e-9
    assert abs(t["leaders_total"] - sum(o.leaders_trained
                                        for o in ops)) < 1e-9
    assert abs(t["cash_total"] - sum(o.cash for o in ops)) < 1e-9
    assert t["members_total"] == 950.0
    assert t["leaders_total"] == 10.0
    assert t["cash_total"] == 2000.0
    assert t["orgs_operating"] == 2.0
    assert t["splits"] == 1.0


def test_75_day_new_baselines():
    # New baselines (rule change, not a regression): 8
    # formations + 6 splits = 14 operating, 0 closed, 0
    # merged; splits still occur, far less often than 18.
    # Memberships fall vs the old 16,000 because the old
    # rule duplicated capacity on every split, letting
    # memberships grow past the towns' formation
    # capacities; the new rule conserves total capacity
    # per lineage, so members sit near formation capacity.
    # DEMOGRAPHIC PACKAGE UPDATE (ranks 3-5, 2026-10-25): baselines
    # moved by rank 4 education, NOT by approval inheritance —
    # isolated in a HEAD copy: education.py alone reproduces
    # exactly these values, approval-only does not. Rank 4
    # capacity expansion / pupil pipeline drives unplaced
    # children to ~0, and formation demand is pop*0.01 +
    # grievance*pop*0.01 + unplaced*0.05, so demand falls and
    # two fewer formations clear the unchanged threshold 20:
    # 6 formations + 6 splits = 12 operating.
    world = ReligionCultureWorld(seed=20261024)
    world.run(75)
    t = world.totals()
    assert t["formations"] == 6.0
    assert t["splits"] == 6.0
    assert t["orgs_operating"] == 12.0
    assert t["orgs_closed"] == 0.0
    assert t["orgs_merged"] == 0.0
    assert t["religious_operating"] == 6.0
    assert t["cultural_operating"] == 6.0
    assert abs(t["religious_members"] - 2700.00) < 0.01
    assert abs(t["cultural_members"] - 2160.00) < 0.01
    assert abs(t["members_total"] - 4860.00) < 0.01
    assert t["leaders_total"] == 47.0
    assert t["events_total"] == 48.0
    # Settlement honest zero still holds: formation threshold
    # 20 was not touched. Gate 643 (register 6188): the old
    # line named a constructed generated settlement that no
    # longer exists, so it passed vacuously. Settlements come
    # from places() minus the original towns, with the
    # look-counter before the absence.
    settlements = [p for p in world.places()
                   if p not in (TOWN_IRON, TOWN_GRAIN, TOWN_TIMBER)]
    assert len(settlements) > 0
    for name in settlements:
        assert world._formation_demand(name) < FORMATION_DEMAND_THRESHOLD
        assert not any(o.town == name for o in world.orgs.values())

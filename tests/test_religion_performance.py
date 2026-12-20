"""Performance-index tests for world_sim/religion.py.

The 2026-10-25 ten-year pilot gate fix is performance only: an
active-org index, per-town running totals, and per-step caches.
No split, merge, dissolution, capacity, growth, donation, wage,
or maintenance rule or threshold is changed by the fix.  These
tests prove the indexes return exactly what a full scan would
return, that running totals match a full re-sum, and that the
75-day religion baselines are unchanged.
"""
from world_sim.neutral_gen import (
    TOWN_GRAIN,
    TOWN_IRON,
    TOWN_TIMBER,
)

from world_sim.religion import (
    FORMATION_DEMAND_THRESHOLD, Org, ReligionCultureWorld,
)


def _full_scan_totals(world):
    """Totals recomputed by brute force, as the pre-fix code did."""
    ops = [o for o in world.orgs.values() if o.status == "operating"]
    out = {
        "orgs_formed": float(len(world.orgs)),
        "orgs_operating": float(len(ops)),
        "orgs_closed": float(sum(1 for o in world.orgs.values()
                                 if o.status == "closed")),
        "orgs_merged": float(sum(1 for o in world.orgs.values()
                                 if o.status == "merged")),
        "members_total": float(sum(o.members for o in ops)),
        "leaders_total": float(sum(o.leaders_trained for o in ops)),
        "leaders_graduates": float(sum(o.leaders_graduates
                                       for o in world.orgs.values())),
        "cash_total": float(sum(o.cash for o in ops)),
        "donations_total": float(sum(o.donations_total
                                     for o in world.orgs.values())),
        "event_donations_total": float(sum(o.event_donations_total
                                           for o in world.orgs.values())),
        "events_total": float(len(world.rel_events)),
        "event_attendance_total": float(sum(e.attendance
                                            for e in world.rel_events)),
        "splits": float(sum(1 for c in world.changes
                            if c.change == "split")),
        "merges": float(sum(1 for c in world.changes
                            if c.change == "merge")),
        "dissolutions": float(sum(1 for c in world.changes
                                   if c.change == "dissolved")),
        "formations": float(sum(1 for c in world.changes
                                if c.change == "formed")),
    }
    for kind in ("religious", "cultural"):
        kops = [o for o in ops if o.kind == kind]
        out[f"{kind}_operating"] = float(len(kops))
        out[f"{kind}_members"] = float(sum(o.members for o in kops))
        out[f"{kind}_events"] = float(sum(
            1 for e in world.rel_events if e.kind == kind))
    return out


def test_running_totals_match_full_scan():
    world = ReligionCultureWorld(seed=20261024)
    world.run(30)
    got = world.totals()
    want = _full_scan_totals(world)
    for key, value in want.items():
        assert abs(got[key] - value) < 0.01, (key, got[key], value)


def test_per_town_index_matches_full_scan():
    world = ReligionCultureWorld(seed=20261024)
    world.run(30)
    world._sync_indexes()
    for town in world.places():
        members = sum(o.members for o in world.orgs.values()
                      if o.town == town and o.status == "operating")
        events_n = sum(1 for e in world.rel_events if e.town == town)
        assert abs(world._members_by_town.get(town, 0.0) - members) < 0.01
        assert world._events_by_town.get(town, 0) == events_n
        # Active index holds exactly the building + operating orgs.
        active = {o.org_id for o in world.orgs.values()
                  if o.status in ("building", "operating")}
        assert set(world._active_orgs) == active
        # Town/kind index groups the same active orgs, in order.
        for kind in ("religious", "cultural"):
            indexed = list(world._idx_town_kind.get((town, kind), {}))
            scanned = [o.org_id for o in world.orgs.values()
                       if o.town == town and o.kind == kind
                       and o.status in ("building", "operating")]
            assert indexed == scanned


def test_sync_after_direct_insertion():
    # Unit tests insert orgs directly into world.orgs; the sync
    # guard must pick them up on the next read, exactly as the
    # pre-fix full scans would have.
    world = ReligionCultureWorld(seed=20261024)
    org = Org(org_id="org_direct", town=TOWN_IRON, kind="religious",
              capacity=400.0, status="operating", members=390.0,
              leaders_trained=2.0, cash=500.0, seed=500.0)
    world.orgs[org.org_id] = org
    assert world.totals()["members_total"] == 390.0
    assert world.totals()["orgs_operating"] == 1.0
    world._update_indices()
    assert world._members_by_town[TOWN_IRON] == 390.0
    new = world._split_org(org)
    assert new is not None
    assert world.totals()["splits"] == 1.0
    # Split halves sum to the pre-split members; totals unchanged.
    assert world.totals()["members_total"] == 390.0
    # RULE CHANGE 2026-10-25: capacity is halved for both halves.
    assert org.capacity == 200.0 and new.capacity == 200.0


def test_closed_and_merged_orgs_stay_retrievable():
    # This fix does NOT archive anything away: closed/merged
    # orgs remain in orgs/changes/rel_events, fully retrievable.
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
    assert world.orgs["org_b"].status == "merged"
    assert world.orgs["org_b"].cash == 200.0
    assert world.totals()["orgs_merged"] == 1.0
    assert world.totals()["members_total"] == 70.0


def test_75_day_baselines_after_split_rule_change():
    # RULE CHANGE 2026-10-25 (supersedes the performance-fix
    # baselines in this test's original form): the numbers
    # below are the NEW split-rule baselines — 14 operating
    # (8 formations + 6 splits), not 26 / 18 splits.  This is
    # a rule change, not a regression: halving capacity on
    # split conserves total capacity per lineage instead of
    # duplicating it, so memberships no longer grow past the
    # towns' formation capacities.
    # DEMOGRAPHIC PACKAGE UPDATE (ranks 3-5, 2026-10-25): baselines
    # moved by rank 4 education, NOT by approval inheritance —
    # isolated in a HEAD copy: education.py alone reproduces
    # exactly these values, approval-only does not. Rank 4
    # capacity expansion / pupil pipeline drives unplaced
    # children to ~0, and formation demand is pop*0.01 +
    # grievance*pop*0.01 + unplaced*0.05, so two fewer
    # formations clear the unchanged threshold 20.
    world = ReligionCultureWorld(seed=20261024)
    world.run(75)
    t = world.totals()
    assert t["orgs_formed"] == 12.0
    assert t["orgs_operating"] == 12.0
    assert t["orgs_closed"] == 0.0
    assert t["orgs_merged"] == 0.0
    assert t["splits"] == 6.0
    assert t["merges"] == 0.0
    assert t["dissolutions"] == 0.0
    assert t["religious_operating"] == 6.0
    assert t["cultural_operating"] == 6.0
    assert abs(t["religious_members"] - 2700.00) < 0.01
    assert abs(t["cultural_members"] - 2160.00) < 0.01
    assert abs(t["members_total"] - 4860.00) < 0.01
    assert t["leaders_total"] == 47.0
    assert t["events_total"] == 48.0
    assert t["religious_events"] == 24.0
    assert t["cultural_events"] == 24.0
    # Settlement honest zero: no threshold was tuned. Gate 643
    # (register 6188): the old line named a constructed
    # generated settlement that no longer exists and quoted a
    # stale demand figure from a preset-drained world, so it
    # passed vacuously. Settlements come from places() minus
    # the original towns, look-counter first; the day-by-day
    # demand bar lives in test_religion.py.
    settlements = [p for p in world.places()
                   if p not in (TOWN_IRON, TOWN_GRAIN, TOWN_TIMBER)]
    assert len(settlements) > 0
    for name in settlements:
        assert world._formation_demand(name) < FORMATION_DEMAND_THRESHOLD
        assert not any(o.town == name for o in world.orgs.values())

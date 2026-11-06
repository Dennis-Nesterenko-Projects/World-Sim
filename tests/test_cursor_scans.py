"""Tier A item 6: cursor scans over ever-growing lists.

Both cursors must reproduce the old full scan exactly on every run
path. Tests:
1. Companies refuse-stall scan: each step's newly appended ids equal
   the full-scan result for that day, on a live run.
2. Companies cursor with manual appends between scans: a next-day
   refuse entry appended between steps is picked up; a backdated
   refuse entry and a next-day non-refuse entry are not — exactly
   as a full scan would treat them.
3. Families signals drift: after each step, every family's
   trust_signal equals the full-scan last faction signal for its
   town on that day (or stays 0.0 when there is none).
4. Pickle round-trip: a world resumed from pickle reproduces the
   uninterrupted run's refuse list and family signals.
5. Pre-cursor checkpoint: a world whose cursor attributes are
   deleted (simulating a checkpoint written before item 6) steps
   on to reproduce the uninterrupted run exactly.
"""
from world_sim.neutral_gen import (
    TOWN_IRON,
)
import pickle

from world_sim.bail_prison import BailPrisonWorld
from world_sim.companies import CompaniesWorld
from world_sim.emergent_generation import LogEntry
from world_sim.families import FamiliesWorld


def _full_scan_refuse(world):
    cw = world.cw
    return [e.entity_id for e in cw.timeline
            if getattr(e, "day", None) == world.day
            and "refuse" in getattr(e, "reason", "")]


def test_companies_cursor_matches_full_scan_live():
    world = CompaniesWorld(seed=20261024)
    for _ in range(15):
        before = len(world.refuse_stalled_sites)
        world.step()
        assert world.refuse_stalled_sites[before:] == _full_scan_refuse(world)


def test_companies_cursor_manual_appends_between_scans():
    world = CompaniesWorld(seed=20261024)
    world.run(5)
    next_day = world.day + 1
    # Appended between scans, dated at the day the next step will
    # advance to: must be picked up.
    world.cw.timeline.append(LogEntry(
        next_day, "construction_stalled", "manual refuse site",
        "stalled: refuse stock high", "manual_refuse_1", TOWN_IRON))
    # Backdated refuse entry: full scan would not match it either.
    world.cw.timeline.append(LogEntry(
        world.day, "construction_stalled", "old refuse site",
        "stalled: refuse stock high", "manual_refuse_old", TOWN_IRON))
    # Next-day entry without a refuse reason: must not match.
    world.cw.timeline.append(LogEntry(
        next_day, "construction_stalled", "manual other site",
        "stalled: capital short", "manual_other_1", TOWN_IRON))
    before = len(world.refuse_stalled_sites)
    world.step()
    assert world.day == next_day
    new = world.refuse_stalled_sites[before:]
    assert "manual_refuse_1" in new
    assert "manual_refuse_old" not in new
    assert "manual_other_1" not in new
    assert new == _full_scan_refuse(world)


def _full_scan_faction_map(fam_world):
    today = {}
    for sig in fam_world.comm.signals_delivered:
        if sig.kind == "faction" and sig.day_delivered == fam_world.day:
            today[sig.to_town] = sig.value
    return today


def test_families_cursor_matches_full_scan_live():
    world = FamiliesWorld(seed=20261024)
    for _ in range(20):
        before = {fid: f.trust_signal for fid, f in world.families.items()}
        world.step()
        today = _full_scan_faction_map(world)
        for fid, fam in world.families.items():
            if fam.formed_day >= world.day:
                continue  # formed during this step; drift has not run on it
            if fam.town in today:
                assert fam.trust_signal == today[fam.town]
            else:
                # No signal for this town today: the full scan
                # leaves the signal untouched.
                assert fam.trust_signal == before[fid]


def test_families_cursor_sees_between_step_appends():
    # Regression for the first families-cursor design (record len
    # before comm.step()), which missed signals appended directly
    # to signals_delivered between steps — the pattern used by
    # test_founder_drifts_after_succession. The persistent cursor
    # (end of previous scan) sees them.
    from world_sim.communication import DelayedSignal
    world = FamiliesWorld(seed=20261024)
    for _ in range(10):
        world.step()
    fam = next(iter(world.families.values()))
    before = {m.person_id: m.relationship for m in fam.members}
    next_day = world.day + 1
    orig_comm_step = world.comm.step
    world.comm.step = lambda day: None
    try:
        world.comm.signals_delivered.append(DelayedSignal(
            day_sent=world.day, day_delivered=next_day,
            from_town=fam.town, to_town=fam.town,
            kind="faction", value=0.0))
        world.step()
    finally:
        world.comm.step = orig_comm_step
    assert world.day == next_day
    assert fam.trust_signal == 0.0
    for m in fam.members:
        if m.person_id == fam.head_person_id:
            assert m.relationship == before[m.person_id]
        else:
            assert m.relationship == max(0.0, before[m.person_id] - 0.005)


def _bail_state(world):
    comp = world._find_obj("CompaniesWorld")
    fam = world._find_obj("FamiliesWorld")
    return {
        "refuse": list(comp.refuse_stalled_sites),
        "families": {
            fid: (f.trust_signal, tuple(m.relationship for m in f.members))
            for fid, f in fam.families.items()
        },
    }


def test_cursor_state_round_trips_through_pickle():
    world = BailPrisonWorld(seed=20261024)
    for _ in range(20):
        world.step()
    resumed = pickle.loads(pickle.dumps(world))
    control = BailPrisonWorld(seed=20261024)
    for _ in range(25):
        control.step()
    for _ in range(5):
        resumed.step()
    assert _bail_state(resumed) == _bail_state(control)


def test_pre_cursor_checkpoint_loads_and_reproduces():
    # Simulate a checkpoint written before item 6: strip the cursor
    # attributes from every layer object that carries them.
    world = BailPrisonWorld(seed=20261024)
    for _ in range(20):
        world.step()
    resumed = pickle.loads(pickle.dumps(world))
    seen = set()
    stack = [resumed]
    while stack:
        obj = stack.pop()
        if id(obj) in seen:
            continue
        seen.add(id(obj))
        for attr in ("_timeline_cursor", "_timeline_cursor_start",
                     "_timeline_cursor_day", "_signals_cursor",
                     "_signals_cursor_start",
                     "_signals_cursor_day"):
            if attr in getattr(obj, "__dict__", {}):
                delattr(obj, attr)
        for val in list(getattr(obj, "__dict__", {}).values()):
            if hasattr(val, "__dict__"):
                stack.append(val)
        base = getattr(obj, "base", None)
        if base is not None:
            stack.append(base)
    control = BailPrisonWorld(seed=20261024)
    for _ in range(25):
        control.step()
    for _ in range(5):
        resumed.step()
    assert _bail_state(resumed) == _bail_state(control)

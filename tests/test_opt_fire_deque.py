"""Tests for optimisation Tier A item 10 (first part): dead-code
deletion in construction.try_form_site, and the fire-pricing
30-day window deque in missing_gaps.

Gate rule for both: pure engineering, no behaviour change. The
deque must return exactly the window the old full scan returned
(count and damage total), including window-boundary days, and
must fall back to a full rebuild whenever its incremental state
is inconsistent. The 75-day BailPrisonWorld P0 gate (exact diff
against the bail baseline) is checked by the build's gate script,
not here; these tests pin the deque semantics directly.
"""
from world_sim.neutral_gen import (
    TOWN_GRAIN,
    TOWN_IRON,
    TOWN_TIMBER,
)

import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from world_sim.missing_gaps import FIRE_WINDOW, MissingGapsWorld, fire_price


def _rec(day, damage):
    return SimpleNamespace(day=day, damage=damage)


def _window(records, day):
    """The old full-scan window: records with day > day - FIRE_WINDOW."""
    win = [r for r in records if r.day > day - FIRE_WINDOW]
    return len(win), sum(r.damage for r in win)


def test_fire_window_matches_full_scan_including_boundaries():
    w = MissingGapsWorld(seed=20261024)
    town = TOWN_IRON
    records = []
    # Fires on scattered days, several on one day, then a long gap
    # so the window empties by pruning alone.
    arrivals = {
        1: [100.0, 50.0],
        5: [200.0],
        30: [10.0],
        31: [20.0],
        32: [30.0],
        60: [400.0],
    }
    for day in range(1, 71):
        for dmg in arrivals.get(day, []):
            records.append(_rec(day, dmg))
        count, total = w._fire_window_for(town, records, day)
        exp_count, exp_total = _window(records, day)
        assert count == exp_count, f"day {day}: count {count} != {exp_count}"
        assert total == exp_total, f"day {day}: total {total} != {exp_total}"
        if day == 61:
            # Boundary semantics, checked in the forward pass (the
            # deque only ever moves forward, like the step path):
            # on day 61 the window is day > 31, so the day-31
            # record is OUT and day-32 is IN.
            assert (count, total) == (2, 430.0)
    # After day 90 the window is empty (last fire day 60, 60 > 90-30 false).
    count, total = w._fire_window_for(town, records, 91)
    assert (count, total) == (0, 0.0)


def test_fire_window_fallback_rebuilds():
    w = MissingGapsWorld(seed=20261024)
    town = TOWN_GRAIN
    records = [_rec(10, 100.0), _rec(12, 200.0), _rec(20, 50.0)]
    assert w._fire_window_for(town, records, 25) == _window(records, 25)
    # Corrupt the deque state three ways; each must rebuild, not drift.
    del w._fire_window[town]
    assert w._fire_window_for(town, records, 26) == _window(records, 26)
    w._fire_window_seen[town] = 999  # seen beyond the record list
    assert w._fire_window_for(town, records, 27) == _window(records, 27)
    # Out-of-order new record (day below the greatest consumed day).
    records.append(_rec(15, 75.0))
    assert w._fire_window_for(town, records, 28) == _window(records, 28)
    # And the deque stays correct on the following day after a rebuild.
    records.append(_rec(29, 25.0))
    assert w._fire_window_for(town, records, 29) == _window(records, 29)


def test_fire_window_empty_and_single_record():
    w = MissingGapsWorld(seed=20261024)
    assert w._fire_window_for(TOWN_TIMBER, [], 10) == (0, 0.0)
    records = [_rec(10, 123.5)]
    assert w._fire_window_for(TOWN_TIMBER, records, 10) == (1, 123.5)
    # Window slides past the single record: day 40 window is day > 10.
    assert w._fire_window_for(TOWN_TIMBER, records, 40) == (0, 0.0)


def test_fire_pricing_in_run_matches_full_scan_recomputation():
    w = MissingGapsWorld(seed=20261024)
    for _ in range(75):
        w.step()
    passed, _checks, gaps = w.validate()
    assert passed, gaps
    emerg = w._find_obj("EmergencyWorld")
    history = getattr(emerg, "fire_history", []) or []
    for town, spec in w.fire_pricing.items():
        win = [r for r in history if r.town == town and r.day > w.day - FIRE_WINDOW]
        recomputed = fire_price(len(win), sum(r.damage for r in win),
                                 w._holders(town))
        assert recomputed is not None
        assert recomputed["premium_day"] == spec["premium_day"]
        assert recomputed["coverage"] == spec["coverage"]
        assert recomputed["deductible"] == spec["deductible"]


def test_fire_state_deleted_mid_run_recovers_identically():
    """A world whose deque state is deleted mid-run (the old-pickle
    case) must converge to exactly the same fire totals as an
    untouched world stepped the same number of days."""
    a = MissingGapsWorld(seed=20261024)
    b = MissingGapsWorld(seed=20261024)
    for _ in range(15):
        a.step()
        b.step()
    for attr in ("_fire_records_by_town", "_fire_history_seen", "_fire_window",
                 "_fire_window_total", "_fire_window_seen", "_fire_window_last_day"):
        delattr(b, attr)
    for _ in range(30):
        a.step()
        b.step()
    ta, tb = a.totals(), b.totals()
    for key in ("fire_policies", "fire_premiums", "fire_claims",
                "fire_claims_paid", "fire_funds", "fire_shortfall_days"):
        assert ta[key] == tb[key], f"{key}: {ta[key]} != {tb[key]}"
    assert a.fire_pricing == b.fire_pricing


def test_dead_remaining_computation_removed():
    """The dead `remaining` scan in try_form_site must not come back:
    no assignment to `remaining` from country_supply may remain in
    that method (the variable was local and its result was never used)."""
    import inspect

    from world_sim.construction import ConstructionWorld

    src = inspect.getsource(ConstructionWorld.try_form_site)
    assert "remaining = self.country_supply" not in src
    assert "remaining < capacity" not in src

"""Tests for media audience choice (D8 step 6): the people of a
town choose among its outlets; no system-level "best outlet"
pick is read by any rule."""
from world_sim.neutral_gen import (
    TOWN_GRAIN,
    TOWN_IRON,
)

import re
from pathlib import Path

from world_sim.media import (
    MediaCompany, MediaWorld, audience_closure_due, audience_split,
    price_factor, stance_affinity, unserved_niches,
)
from world_sim.services import TOWNS


def _world_with_outlets(specs):
    """MediaWorld with forced operating outlets, following the
    tests/test_media.py pattern (no full backbone steps)."""
    from world_sim.companies import Company
    w = MediaWorld(seed=20261024)
    made = []
    for town, medium, stance, cred in specs:
        comp = Company(
            entity_id=w.registry._next_id("company"),
            name=f"{town} {medium.capitalize()} News",
            town=town, kind="media", sector="media",
            cash=500.0, cash_start=500.0, formed_day=1)
        w.registry.add(comp)
        m = MediaCompany(company_id=comp.entity_id, town=town, medium=medium,
                         stance_faction=stance, status="operating",
                         formed_day=1, seed_capital=500.0, credibility=cred)
        comp.staff = 5.0
        comp.staff_lab = 3.5
        comp.staff_skilled = 1.5
        w.companies.append(m)
        made.append((w, m, comp))
    w.day = 1
    return w, made


def test_audience_split_sums_to_addressable():
    split = audience_split(1000.0, {"a": 0.6, "b": 0.3, "c": 0.1})
    assert abs(sum(split.values()) - 1000.0) < 1e-9
    assert abs(split["a"] - 600.0) < 1e-9
    assert abs(split["c"] - 100.0) < 1e-9
    # Zero weights invent no readers.
    assert audience_split(1000.0, {"a": 0.0, "b": 0.0}) == {"a": 0.0, "b": 0.0}


def test_price_factor_bounds_and_ordering():
    assert price_factor(0.0, 2.0) == 1.0
    # Dearest medium is dragged hardest, but never below 0.50.
    assert price_factor(0.05, 2.0) < price_factor(0.01, 2.0)
    assert price_factor(0.05, 2.0) >= 0.50
    assert price_factor(0.05, 0.0) == 1.0  # no wage known: no drag


def test_stance_affinity_floor_and_no_data():
    assert stance_affinity(0.0, True) == 0.20
    assert stance_affinity(1.0, True) == 1.0
    assert abs(stance_affinity(0.5, True) - 0.60) < 1e-9
    assert stance_affinity(0.0, False) == 1.0  # nothing contradicts it


def test_unserved_niches_only_unfilled_and_strong():
    affs = {"faction_green": 0.40, "faction_industrial": 0.90,
            "faction_fiscal": 0.10}
    out = unserved_niches(affs, {"faction_industrial"})
    assert out == ["faction_green"]  # strong + unserved only
    assert unserved_niches(affs, {"faction_industrial", "faction_green"}) == []


def test_audience_closure_predicate():
    assert audience_closure_due(0.09, 14) is True
    assert audience_closure_due(0.09, 13) is False  # grace not met
    assert audience_closure_due(0.10, 30) is False  # at threshold: safe


def test_single_outlet_keeps_flat_audience_and_delta():
    w, made = _world_with_outlets([(TOWN_IRON, "print", "faction_green", 0.60)])
    _, m, comp = made[0]
    w._step_media()
    assert abs(m.audience_today - 12000 * 0.08) < 1e-6
    assert abs(m.audience_share - 1.0) < 1e-9
    # Faction delta is the old flat value at share 1.0, at the
    # outlet's post-step credibility (credibility moves before
    # the delta in the loop, as before).
    assert abs(w.faction_delta_by_faction["faction_green"]
               - 0.001 * m.credibility) < 1e-9


def test_two_outlets_split_by_weight_and_delta_scales():
    w, made = _world_with_outlets([
        (TOWN_IRON, "print", "faction_green", 0.90),
        (TOWN_IRON, "print", "faction_green", 0.30)])
    _, m1, _ = made[0]
    _, m2, _ = made[1]
    w._step_media()
    # Same medium, same stance, same price: shares follow
    # credibility 3:1, and sum to the flat addressable.
    assert abs(m1.audience_today + m2.audience_today - 12000 * 0.08) < 1e-6
    assert abs(m1.audience_share - 0.75) < 1e-9
    assert abs(m2.audience_share - 0.25) < 1e-9
    # Combined faction delta is one outlet's worth at the
    # share-weighted credibility, not two flat deltas
    # (post-step credibilities, as in the loop order).
    combined = w.faction_delta_by_faction["faction_green"]
    expected = 0.001 * (m1.credibility * 0.75 + m2.credibility * 0.25)
    assert abs(combined - expected) < 1e-9


def test_leader_only_files_news():
    w, made = _world_with_outlets([
        (TOWN_IRON, "print", "faction_green", 0.90),
        (TOWN_IRON, "print", "faction_green", 0.30)])
    w.gov.town_grievance = lambda town: 0.80 if town == TOWN_IRON else 0.10
    w.fam.comm.delay_days = {t: 1 for t in TOWNS}
    w.day = 1
    w._step_media()
    # One filing town, one leader: 2 signals (to the other
    # towns), not 4 from two outlets.
    assert len(w.news_queued) == 2
    # Both outlets still gain credibility for covering.
    assert all(m.credibility > 0.30 for _, m, _ in made)


def test_audience_closure_fires_after_grace():
    w, made = _world_with_outlets([
        (TOWN_IRON, "print", "faction_green", 0.95),
        (TOWN_IRON, "print", "faction_green", 0.30)])
    _, weak, _ = made[1]
    # Force the weak outlet's share below threshold every day
    # by stubbing the share computation for its town.
    orig = w._audience_shares

    def stub(town):
        addr, split, frac = orig(town)
        if town == TOWN_IRON:
            # Weak outlet holds 5% of the addressable audience.
            ids = list(split)
            strong, weak_id = ids[0], ids[1]
            split = {strong: addr * 0.95, weak_id: addr * 0.05}
            frac = {strong: 0.95, weak_id: 0.05}
        return addr, split, frac

    w._audience_shares = stub
    for day in range(2, 20):
        w.day = day
        w._step_media()
        if weak.status == "closed":
            break
    assert weak.status == "closed"
    assert weak.close_reason == "audience"
    assert weak.failed_day is not None


def test_best_outlet_helper_is_gone_and_ranking_unread():
    src = Path("world_sim/media.py").read_text()
    # The old best-outlet helper name must not appear at all
    # (the production comment was worded to avoid it).
    assert "media_for_town" not in src
    # The reporting ranking exists but no production step
    # reads it: its only occurrence is its definition.
    assert src.count("ranked_outlets_for_town") == 1


def test_unserved_audience_gate():
    w, _ = _world_with_outlets([(TOWN_IRON, "print", "faction_green", 0.60)])
    # Print reach 0.08 leaves 92% unserved: gate passes.
    assert w._unserved_audience(TOWN_IRON) == 12000 * 0.92
    w2, _ = _world_with_outlets([])
    assert w2._unserved_audience(TOWN_GRAIN) == 9000.0

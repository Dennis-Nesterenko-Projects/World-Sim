"""Tests for the TC1 tool-chain restock fix (re-rule register 4888-4901; re-rule #2 register 4902-4915 adds B1 market-absent defer-disable and the staged bar; re-rule #3 register 4916-4927 adds the C1 per-world defer counter and the C2 re-anchored control).

Market-absent residual-transfer warehouse seeding: on worlds with no
MarketWorld attached, ConstructionWorld seeds warehouse stock from
the post-_t16 residual (lumber/metal, transferred out of
_input_stock) and eff * fulfillment (tools/housing_material); on
market-attached worlds the seeding is a no-op (flag set by
MarketWorld.__init__). No test touches the main tree, no test
commits anything, and no threshold is tuned to force a firing.
"""
import os

import pytest

from world_sim.f5_world import F5World
from world_sim.household_cash import HouseholdCashWorld
from world_sim.neutral_gen import TOWN_IRON
from world_sim.towns_capital import TownsCapitalWorld

SEED = 20261024
TOL = 1e-6


GOODS = ("lumber", "metal", "tools", "housing_material")


def _pilot(days=360, seed=SEED):
    """TownsCapitalWorld pilot, same world/seed/day-22 coal event as
    runners/run_ten_year.py --pilot-only. Returns (world, samples,
    diag) with ops counts at days 30/60/360 and B1 diagnostics:
    sites_stalled_days at 60/360, deferred total, site snapshots
    (entity_id -> town/progress/stalled_days) at 60/360, warehouse
    stock per town/good at 360."""
    world = TownsCapitalWorld(seed=seed, expansion_mode="population_growth",
                              capital_town=TOWN_IRON)
    samples = {}
    diag = {"stalled_days": {}, "sites": {}, "stock": {}}
    for day in range(1, days + 1):
        if day == 22:
            try:
                world.cw.towns[TOWN_IRON].resources["coal"] = 100
            except Exception:
                pass
        world.step()
        if day in (30, 60, 360):
            samples[day] = len(world.cw.operations)
        if day in (60, 360):
            diag["stalled_days"][day] = int(world.cw.sites_stalled_days)
            diag["sites"][day] = {
                s.entity_id: {
                    "town": s.town, "progress": s.progress,
                    "stalled_days": s.stalled_days}
                for s in world.cw.sites.values()}
    diag["stock"] = {
        t: {g: float(world.cw.warehouse_stock_in_town(t, g)) for g in GOODS}
        for t in sorted(world.cw.towns)}
    diag["deferred"] = int(
        (world.cw._warehouse_retry_stats or {}).get("deferred", 0))
    # Shared total stays a diagnostic only (8 worlds); the B1 proof
    # reads the per-world counter (C1, re-rule #3).
    diag["deferred_by_world"] = dict(
        (world.cw._warehouse_retry_stats or {}).get(
            "deferred_by_world", {}))
    return world, samples, diag


def test_pilot_acceptance_ops():
    # Ruled bar, Stage 1 (re-rule #2, register 4902-4915): d60 ops >
    # 30 AND d360 ops > 60 AND toolmakers >= 10 at d360 AND the
    # defer freeze broken (no site at progress 0 with stalled_days 0
    # for 300 days while warehouse stock > 0 for a short good).
    # Build-tree measurement (seed 20261024): d60 73, d360 73, 16
    # toolmakers. The d360 > 300 bound lives in the mine lane's bar
    # now (Stage 2); this lane closes as the tools-link partial.
    # The prior d360 > 300 assertion is REPLACED by the Stage 1
    # assertions below, not deleted without replacement.
    world, samples, diag = _pilot()
    cw = world.cw
    assert samples[60] > 30
    assert samples[360] > 60
    toolmakers = sum(
        1 for o in cw.operations.values()
        if getattr(o, "output", "") == "tools")
    assert toolmakers >= 10
    # B1 proof (C1, re-rule #3): zero ConstructionWorld defers on
    # the market-absent pilot (per-world counter; the shared total
    # aggregates 8 worlds), and the stall counter strictly
    # increases while shorts persist.
    assert cw._warehouse_retry_stats["deferred_by_world"].get(
        "ConstructionWorld", 0) == 0
    assert diag["stalled_days"][360] > diag["stalled_days"][60]
    # Defer-freeze check: no site present at day 60 and day 360
    # with progress 0 and stalled_days 0 at both, while its town
    # holds warehouse stock > 0 for a short good at day 360.
    frozen = []
    for eid, s0 in diag["sites"][60].items():
        s1 = diag["sites"][360].get(eid)
        if s1 is None:
            continue
        if (s0["progress"] == 0 and (s0["stalled_days"] or 0) == 0
                and s1["progress"] == 0
                and (s1["stalled_days"] or 0) == 0):
            stocked = [g for g in GOODS
                       if diag["stock"][s1["town"]].get(g, 0.0) > 0]
            if stocked:
                frozen.append((eid, s1["town"], stocked))
    assert frozen == []
    # N1: seeding ran and landed stock on the pilot.
    totals = cw.tc1_seeding_totals()
    assert totals["seeded_tools"] > 0.0
    assert totals["seeded_lumber"] > 0.0
    assert totals["seeded_metal"] > 0.0
    assert totals["seeded_housing_material"] > 0.0
    # N3: the lumber/metal transfer never exceeds production -- the
    # seeded qty is bounded by the _t16 production record, so the
    # seeding creates no stock.
    production = {}
    for rec in cw._t16_draw_day().values():
        for (town, good), qty in (rec.get("production", {}) or {}).items():
            if good in ("lumber", "metal"):
                production[good] = production.get(good, 0.0) + float(qty)
    assert totals["seeded_lumber"] <= production.get("lumber", 0.0) + TOL
    assert totals["seeded_metal"] <= production.get("metal", 0.0) + TOL
    # N4: the pool is untouched on the pilot chain.
    assert cw.tools_pool_draw_total == 0.0
    assert all(float(cw.pool_stock(c).get("tools", 0.0)) == 0.0
               for c in cw.capital_by_country)
    # The validate alarm stays silent.
    assert cw.validate().passed


def test_seeding_disabled_control_reproduces_baseline(
        monkeypatch):
    # Control run (seeding disabled, B1 on): reproduces the B1-on
    # baseline exactly -- ops 21/21/21, capital $901,017.76, no
    # seeding (C2, re-rule #3 register 4916-4927).
    monkeypatch.setenv("TC1_DISABLE_SEEDING", "1")
    world, samples, _diag = _pilot()
    cw = world.cw
    assert samples[30] == 21
    assert samples[60] == 21
    assert samples[360] == 21
    assert cw.capital == pytest.approx(901017.76, abs=0.01)
    totals = cw.tc1_seeding_totals()
    assert all(v == 0.0 for v in totals.values())
    assert cw.validate().passed


def test_canonical_flag_and_n1():
    # N2: the flag reads True on the canonical chain at construction
    # and at day 360; N1: the seeded counter is 0.0 every day, all
    # goods, all towns. The canonical md5 itself is verified by the
    # gate (runners/run_dist_contracts.py --label A/B).
    f5 = F5World(seed=SEED)
    world = HouseholdCashWorld(base=f5)
    cw = f5.fertility.cw
    assert f5.market.cw is cw
    assert cw._tc1_market_present is True
    for day in range(1, 361):
        if day == 22:
            try:
                world.base.fertility.cw.towns[TOWN_IRON].resources["coal"] = 100
            except Exception:
                pass
        world.step()
    assert cw._tc1_market_present is True
    totals = cw.tc1_seeding_totals()
    assert all(v == 0.0 for v in totals.values())
    assert cw.tools_pool_draw_total == 0.0
    assert cw.validate().passed

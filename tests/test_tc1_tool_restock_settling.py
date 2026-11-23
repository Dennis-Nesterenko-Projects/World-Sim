"""Tests for the TC1 tool-chain restock fix (re-rule register 4888-4901).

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


def _pilot(days=360, seed=SEED):
    """TownsCapitalWorld pilot, same world/seed/day-22 coal event as
    runners/run_ten_year.py --pilot-only. Returns (world, samples)
    with ops counts at days 30/60/360."""
    world = TownsCapitalWorld(seed=seed, expansion_mode="population_growth",
                              capital_town=TOWN_IRON)
    samples = {}
    for day in range(1, days + 1):
        if day == 22:
            try:
                world.cw.towns[TOWN_IRON].resources["coal"] = 100
            except Exception:
                pass
        world.step()
        if day in (30, 60, 360):
            samples[day] = len(world.cw.operations)
    return world, samples


def test_pilot_acceptance_ops():
    # Ruled bar (re-rule 4888-4901): d360 ops > 300 AND d60 ops > 30.
    # Build-tree measurement (seed 20261024): d60 79 (PASS), d360 79
    # (FAIL). The seeding unblocks tools (21 -> 79 ops, 23
    # toolmakers) but the metal residual is zero after day 60
    # (transform draws consume all metal/lumber eff daily) and
    # pending sites defer to the market-step retry, which never runs
    # without a market. Build STOP 2026-11-23; see
    # hidden_files/tc1-build-evidence/tc1-build-report.md. The
    # d360 assertion below fails on this tree by design: it encodes
    # the ruled bar, not the measured value.
    world, samples = _pilot()
    cw = world.cw
    assert samples[60] > 30
    assert samples[360] > 300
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
    # Control run (seeding disabled): reproduces the step-0 baseline
    # exactly -- ops 21/21/21, capital $802,330.52, no seeding.
    monkeypatch.setenv("TC1_DISABLE_SEEDING", "1")
    world, samples = _pilot()
    cw = world.cw
    assert samples[30] == 21
    assert samples[60] == 21
    assert samples[360] == 21
    assert cw.capital == pytest.approx(802330.52, abs=0.01)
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

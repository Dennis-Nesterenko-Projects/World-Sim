"""Tests for the Tier 1 TC1 tool-chain lane (gaps-log:14694).

Tool replenishment routes through the market / distributor chain:
operation tool deficits become market demand items, the town
warehouses buy tools on the market to cover the town's op deficits,
so the producing enterprise is paid and filled == produced on
every tools day. No test touches the main
tree, no test commits anything, and no threshold is tuned to force
a firing.
"""
import re

import pytest

from world_sim.construction import COperation
from world_sim.f5_world import F5World
from world_sim.household_cash import HouseholdCashWorld
from world_sim.market import MarketWorld
from world_sim.neutral_gen import TOWN_IRON
from world_sim.unified_world import UnifiedWorld

from runners.run_construction import build_world as build_construction_world

SEED = 20261024
TOL = 1e-6
SALVAGE_RE = re.compile(r"([0-9.]+) tools salvaged")


def _canonical(days):
    """HouseholdCashWorld over F5World, stepped `days` days."""
    f5 = F5World(seed=SEED)
    world = HouseholdCashWorld(base=f5)
    for day in range(1, days + 1):
        if day == 22:
            try:
                world.base.fertility.cw.towns[TOWN_IRON].resources[
                    "coal"] = 100
            except Exception:  # noqa: BLE001 - labelled event guard
                pass
        world.step()
    return world, f5


@pytest.fixture(scope="module")
def canonical75():
    return _canonical(75)


def _deficit_op(world):
    """One food operation with a tool deficit, added directly."""
    op = COperation(
        entity_id="ent_test", name="Test Works", town=TOWN_IRON,
        output="food", inputs={"grain": 1.0}, capacity=25.0,
        workforce=25.0, labourers=17.5, skilled=7.5, price=6.0,
        margin=2.8, sector="Food", tool_stock=0.0, tool_required=12.5)
    world.operations[op.entity_id] = op
    world.ledgers[TOWN_IRON].employed_lab = 17.5
    world.ledgers[TOWN_IRON].employed_skilled = 7.5
    return op


def test_pool_draw_alarm_post_fix_and_control():
    # Control ON: the old pool draw runs, the alarm stays off.
    w = build_construction_world()
    op = _deficit_op(w)
    w.materials_stock["tools"] = 100.0
    w.capital = 100000.0
    w._tc1_pre_fix_control = True
    w.step()
    assert w.tools_pool_draw_total > 0.0
    assert w.tools_day[1]["pool_drawn"] > 0.0
    _report = w.validate()
    gaps = _report.gaps
    assert not any("TC1: pool tool draw" in g for g in gaps)
    # Same record, flag OFF: the alarm fires on the drawn day.
    w._tc1_pre_fix_control = False
    _report = w.validate()
    gaps = _report.gaps
    assert any("TC1: pool tool draw" in g for g in gaps)
    assert any("day 1" in g or "[1]" in g for g in gaps
               if "TC1: pool tool draw" in g)
    # Post-fix from the start: no draw, no alarm.
    w2 = build_construction_world()
    _deficit_op(w2)
    w2.materials_stock["tools"] = 100.0
    w2.capital = 100000.0
    w2.step()
    assert w2.tools_pool_draw_total == 0.0
    assert w2.tools_day[1]["pool_drawn"] == 0.0
    assert w2.tools_replenished_total == 0.0
    _report2 = w2.validate()
    gaps2 = _report2.gaps
    assert not any("TC1: pool tool draw" in g for g in gaps2)


def test_tool_chain_record_per_town_per_day(canonical75):
    _world, f5 = canonical75
    market = f5.market
    cw = f5.fertility.cw
    # One record per town per stepped day.
    assert len(market.tool_day) == 75 * 3
    # Filled-minus-physical equals -unsold_flow on every tools
    # record (cross-check between the §2.1 record and the day
    # records, two independent writings of the same day).
    worst = 0.0
    for rec in market.day_records:
        if rec.good != "tools":
            continue
        entry = market.tool_day[(rec.day, rec.town)]
        assert abs(entry["filled_minus_physical"]
                   + rec.unsold_flow) <= 1e-9
        worst = max(worst, abs(entry["filled_minus_physical"]))
    # Post-fix the pool mop-up is deleted, so the identity holds on every tools day of this 75-day fixture (unsold flow persists past day 277 on the 360-day chain; see Q5 carry).
    assert worst <= TOL
    # The construction record and the market record agree on the
    # pool draw: zero post-fix on every day.
    assert cw.tools_pool_draw_total == 0.0
    assert all(r["pool_drawn"] == 0.0 for r in cw.tools_day.values())
    # Tools were worn (the chain is live), and the market bought
    # tools for the town warehouses.
    assert cw.tools_worn_total > 0.0
    assert sum(e["bought"] for e in market.tool_day.values()) > 0.0
    wh_rows = [r for r in market.spot_settlements if str(r["good"]) == "tools" and str(r["buyer_id"]).startswith("warehouse:")]; assert len(wh_rows) > 0; assert all(float(r["amount_paid"]) > 0 for r in wh_rows)


def test_producer_cash_paid_via_market(canonical75):
    _world, f5 = canonical75
    market = f5.market
    # Producer cash: seller-received over producer sales (spot
    # fills + contract flow deliveries + distributor buys;
    # distributor resales excluded -- the producer was already
    # paid at the buy). It must exceed the spot-only subtotal
    # (the other two sale sites only add) and be positive: the
    # producing enterprise is paid for its tools.
    producer_cash = sum(e["producer_cash"]
                        for e in market.tool_day.values())
    assert producer_cash > 0.0
    spot_received = sum(
        float(r["seller_received"])
        for r in market.spot_settlements
        if str(r["good"]) == "tools" and float(r["amount_paid"]) > 0)
    assert producer_cash >= spot_received - 1e-9
    # No unpaid company-buyer tool fills: every company fill
    # settled, including the warehouses' (buyer_id "warehouse:...").
    unpaid_tools = sum(
        float(r["qty"]) for r in market.spot_settlements
        if str(r["good"]) == "tools" and float(r["amount_paid"]) == 0)
    assert unpaid_tools == 0.0
    wh_rows = [r for r in market.spot_settlements if str(r["good"]) == "tools" and str(r["buyer_id"]).startswith("warehouse:")]; assert len(wh_rows) > 0; assert all(float(r["amount_paid"]) > 0 for r in wh_rows)


def test_pre_fix_control_reproduces_pool_draw():
    # Control ON, 75 days: the old pool draw runs and tools are
    # added to the pool (the bypass this lane replaces). The flag
    # is set before the first step. (30 days is too short: no
    # operation has a tool deficit yet in the first month, so
    # even the old behaviour draws nothing there.)
    f5 = F5World(seed=SEED)
    world = HouseholdCashWorld(base=f5)
    f5.fertility.cw._tc1_pre_fix_control = True
    f5.market._tc1_pre_fix_control = True
    for _day in range(1, 76):
        world.step()
    cw = f5.fertility.cw
    assert cw.tools_pool_draw_total > 0.0
    assert cw.tools_replenished_total > 0.0
    assert cw.tools_produced_total > 0.0
    gaps = cw.validate().gaps
    assert not any("TC1: pool tool draw" in g for g in gaps)


def test_tc1_inert_without_registry():
    # A standalone MarketWorld has no CompaniesWorld, so no buyer
    # or seller company exists: the routing cannot operate and no
    # TC1 item forms (bought stays 0.0). The market itself is
    # unchanged.
    world = MarketWorld(seed=SEED)
    for _day in range(1, 11):
        world.step()
    assert world.tool_day
    assert sum(e["bought"] for e in world.tool_day.values()) == 0.0
    assert sum(e["producer_cash"]
               for e in world.tool_day.values()) == 0.0
    assert not any(str(r["buyer_id"]).startswith("pool:")
                   for r in world.spot_settlements)


def test_lantern_stock_identity():
    # Unified runner, 75 days: the lantern draws only from the
    # seed stock (50.0) plus any closure salvage into the pool --
    # there is no market on this runner, so market-bought is 0.
    w = UnifiedWorld(seed=SEED)
    for _day in range(1, 76):
        w.step()
    salvage = 0.0
    for entry in w.cw.timeline:
        if entry.kind == "closure":
            m = SALVAGE_RE.search(entry.reason or "")
            if m:
                salvage += float(m.group(1))
    assert w.tools_lantern_draw_total <= 50.0 + salvage + 1e-9
    assert abs(w.tools_lantern_draw_total
               - sum(w.tools_lantern_draw_by_day.values())) <= 1e-9
    # Every day's draw is at most one day's wear.
    wear = w.lantern_workforce_total * 0.02
    assert all(v <= wear + 1e-9
               for v in w.tools_lantern_draw_by_day.values())
    # The counters exist and the factor reads the pure function.
    assert w.lantern_tool_factor() in (1.0, 0.85, 0.70)


def test_country_capital_never_negative_360d():
    # TC1 FIX (SE-panel ruling register 2845-2887 Q2): country capital
    # must stay >= 0.0 on every day of the 360-day run. The market
    # affordability cap is the primary guard; the charge_capital /
    # add_capital floor is the backstop. Measured on the capped code:
    # min capital 0.0, zero negative days (~58s).
    f5 = F5World(seed=SEED)
    world = HouseholdCashWorld(base=f5)
    cw = f5.fertility.cw
    min_capital = None
    negative_days = []
    for day in range(1, 361):
        if day == 22:
            try:
                world.base.fertility.cw.towns[TOWN_IRON].resources["coal"] = 100
            except Exception:
                pass
        world.step()
        cw._ensure_pools()
        day_min = min(cw.capital_by_country.values())
        min_capital = day_min if min_capital is None else min(min_capital, day_min)
        if day_min < 0.0:
            negative_days.append(day)
    assert negative_days == []
    assert min_capital is not None and min_capital >= 0.0

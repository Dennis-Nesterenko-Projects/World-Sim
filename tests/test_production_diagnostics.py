"""Tests for production-scaling step 0: the diagnostic publisher.

Step 0 adds no behaviour: the publisher is read-only, the grain-stock
tracker re-derives the food layer's own recurrence, water-block
counters sit beside _blocked_log, and grace_until_day is a record
with no reader yet. No threshold, price, or formula moves here.
"""
from world_sim.neutral_gen import (
    TOWN_GRAIN,
    TOWN_IRON,
    TOWN_TIMBER,
)

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from world_sim import production_diagnostics as pub
from world_sim.construction import (
    COVER_DAYS, GRAIN_SPOILAGE_PER_DAY, STARVATION_GRACE_FLOOR_DAYS,
    CSite, ConstructionWorld,
)
from world_sim.emergent_generation import Town
from world_sim.food_chain import (
    GRAIN_SPOILAGE_PER_DAY as FOOD_SPOILAGE, FoodChainWorld,
)


def _world():
    towns = [
        Town(TOWN_IRON, 12000,
             {"iron_ore": 400, "coal": 300, "timber": 50, "grain": 30,
              "herbs": 0, "fibre": 20}, water_supply=400),
        Town(TOWN_GRAIN, 9000,
             {"iron_ore": 20, "coal": 20, "timber": 100, "grain": 400,
              "herbs": 20, "fibre": 80}, water_supply=600),
        Town(TOWN_TIMBER, 6000,
             {"iron_ore": 50, "coal": 50, "timber": 300, "grain": 200,
              "herbs": 100, "fibre": 50}, water_supply=400),
    ]
    return ConstructionWorld(
        towns, seed=20261024,
        distances={(TOWN_IRON, TOWN_GRAIN): 2.0,
                   (TOWN_IRON, TOWN_TIMBER): 3.0,
                   (TOWN_GRAIN, TOWN_TIMBER): 2.0},
        import_enabled=False)


def test_spoilage_mirror_matches_food_chain():
    assert GRAIN_SPOILAGE_PER_DAY == FOOD_SPOILAGE == 0.005


def test_grain_stock_estimate_matches_food_town_state():
    w = FoodChainWorld(seed=20261024)
    w.run(30)
    con = w._construction()
    # Fold the last published day (day 30 actuals, published by the
    # day-30 food step, applied on the next construction step or here).
    con._update_grain_stock_estimate()
    for town, st in w.town_state.items():
        if town in con.towns:
            assert abs(con.grain_stock_estimate(town) - st.grain_stock) < 1e-9


def test_grain_stock_estimate_idempotent_and_zero_without_food_layer():
    cw = _world()
    assert cw.grain_stock_estimate(TOWN_IRON) == 0.0
    cw.food_actual_prev = {"nope": 5.0}
    cw._update_grain_stock_estimate()
    assert cw.grain_stock_estimate(TOWN_IRON) == 0.0
    cw._update_grain_stock_estimate()
    assert cw.grain_stock_estimate(TOWN_IRON) == 0.0


def test_publisher_is_read_only():
    w = FoodChainWorld(seed=20261024)
    w.run(10)
    con = w._construction()
    before = (len(con.operations), len(con.sites), len(con.permits),
              len(con._blocked_log), float(con.capital),
              {t: con.towns[t].population for t in con.towns},
              {t: con.towns[t].water_supply for t in con.towns})
    snap = pub.collect_day(con, w.day, food=w)
    assert snap["day"] == 10
    assert len(snap["formation_signals"]) == len(con.towns)
    after = (len(con.operations), len(con.sites), len(con.permits),
             len(con._blocked_log), float(con.capital),
             {t: con.towns[t].population for t in con.towns},
             {t: con.towns[t].water_supply for t in con.towns})
    assert before == after


def test_formation_signals_use_end_demand():
    w = FoodChainWorld(seed=20261024)
    w.run(5)
    con = w._construction()
    rows = {r["town"]: r for r in pub.formation_signals(con)}
    for town, row in rows.items():
        assert row["population_food_need"] == con.final_demand(town, "food")
        assert row["effective_supply"] == (
            row["farm_supply"] + row["stock_cover_term"])
        assert row["stock_cover_term"] == (
            row["grain_stock_estimate"] / COVER_DAYS)


def test_blocked_counts_parse_log_and_water_counters():
    cw = _world()
    cw._blocked_log = [
        f"day 3: food in {TOWN_IRON} blocked: water capacity",
        f"day 3: food in {TOWN_IRON} blocked: water capacity",
        f"day 4: metal in {TOWN_GRAIN} blocked: margin -1.0 <= 0",
    ]
    cw._water_blocks_today = {TOWN_IRON: 2}
    cw._water_blocks_total = {TOWN_IRON: 2}
    out = pub.blocked_counts(cw)
    assert out["total"]["water capacity"] == 2
    assert out["per_town"][TOWN_IRON]["water capacity"] == 2
    assert out["water_blocks_today"] == {TOWN_IRON: 2}
    assert out["blocked_log_entries"] == 3


def test_water_block_counter_increments_on_farm_block():
    w = FoodChainWorld(seed=20261024)
    con = w._construction()
    con.towns[TOWN_IRON].water_supply = 0.0
    # Force a water-blockable farm attempt: demand exists (no farms
    # yet, bootstrap population need) and capacity would exceed 0.
    con._water_blocks_today = {}
    con._water_blocks_total = {}
    before = len(con._blocked_log)
    con.try_form_farm(TOWN_IRON)
    assert any("water capacity" in e for e in con._blocked_log[before:])
    assert con._water_blocks_total.get(TOWN_IRON, 0) >= 1


def test_grace_until_day_set_for_food_processors_only(tmp_path):
    cw = _world()
    site = CSite(
        entity_id="site_x1", name="X Food Construction Site",
        town=TOWN_IRON, output="food", planned_capacity=10.0,
        planned_workforce=10.0, labourers=7.0, skilled=3.0,
        price=6.0, margin=1.0, sector="Food", suppliers={},
        transport="", materials_required={}, duration=4)
    cw.sites[site.entity_id] = site
    cw._open_site(site)
    op = cw.operations["ent_x1"]
    assert op.grace_until_day == cw.day + max(4, STARVATION_GRACE_FLOOR_DAYS)
    assert op.opened_day == cw.day
    site2 = CSite(
        entity_id="site_x2", name="X Metal Construction Site",
        town=TOWN_IRON, output="metal", planned_capacity=10.0,
        planned_workforce=10.0, labourers=7.0, skilled=3.0,
        price=8.0, margin=1.0, sector="Metal", suppliers={},
        transport="", materials_required={}, duration=4)
    cw.sites[site2.entity_id] = site2
    cw._open_site(site2)
    assert cw.operations["ent_x2"].grace_until_day == 0


def test_factor_snapshot_reports_live_factors():
    w = FoodChainWorld(seed=20261024)
    w.run(20)
    rows = pub.factor_snapshot(w)
    assert rows, "factor snapshot must not be empty on a food world"
    for row in rows:
        assert row["soil_factor"] == 1.0
        assert 0.0 <= row["water_factor"] <= 1.0
        assert 0.5 <= row["skill_factor"] <= 1.0
        assert row["implied_yield_per_workforce_day"] >= 0.0
    assert pub.factor_snapshot(None) == []


def test_subsidy_split_keys_present_without_companies():
    w = FoodChainWorld(seed=20261024)
    w.run(10)
    out = pub.subsidy_split(w._construction())
    assert out["combined_subsidy_total"] is None
    assert out["split_residual_vs_combined"] is None
    assert out["capital_total"] >= 0.0
    # operations_count excludes generators/distributors by definition
    # (production_diagnostics.py subsidy_split); the gate lets relief
    # paths open first, so count the non-relief operations.
    assert out["operations_count"] == len(
        [op for op in w._construction().operations.values()
         if op.kind not in ("generator", "distributor")])


# --- steps 2-4 mechanism tests -------------------------------------------

def test_scaled_capacity_step_respects_brakes():
    import random

    from world_sim.construction import _scaled_capacity_for
    rng = random.Random(1)
    assert 98.0 <= _scaled_capacity_for(1000.0, rng, 10**9, 10**9) <= 102.0
    assert _scaled_capacity_for(1000.0, rng, 50.0, 10**9) == 50.0
    assert _scaled_capacity_for(1000.0, rng, 10**9, 20.0) == 20.0
    assert _scaled_capacity_for(1000.0, rng, 10**9, 10**9,
                                 land_ceiling=30.0) == 30.0
    assert _scaled_capacity_for(5.0, rng, 10**9, 10**9) == 6.0


def test_anchor_reads_population_need_not_processor_capacity():
    from world_sim.construction import COperation
    cw = _world()
    farm = COperation(
        entity_id="e_farm", name="Farm", town=TOWN_IRON, output="grain",
        inputs={}, capacity=50.0, workforce=50.0, labourers=35.0,
        skilled=15.0, price=1.0, margin=-1.1, sector="Food", kind="farm",
        resource="grain", training_factor=1.0, tool_required=0.0)
    food = COperation(
        entity_id="e_food", name="Food", town=TOWN_IRON, output="food",
        inputs={"grain": 1.0}, capacity=10.0, workforce=10.0,
        labourers=7.0, skilled=3.0, price=6.0, margin=1.0, sector="Food",
        kind="enterprise", training_factor=1.0, tool_required=0.0)
    cw.operations[farm.entity_id] = farm
    cw.operations[food.entity_id] = food
    # Old rule: demand 10 - supply 50 < 10 -> no farm. Anchor:
    # demand max(10, 1200) - (50 + 0) = 1150 -> farm forms.
    app = cw.try_form_farm(TOWN_IRON)
    assert app is not None
    assert app.capacity == 30.0  # land ceiling (grain potential 30)


def test_stock_aware_gate_reads_grain_stock():
    from world_sim.construction import COperation
    cw = _world()
    cw.food_layer_active = True
    farm = COperation(
        entity_id="e_farm", name="Farm", town=TOWN_IRON, output="grain",
        inputs={}, capacity=10.0, workforce=10.0, labourers=7.0,
        skilled=3.0, price=1.0, margin=-1.1, sector="Food", kind="farm",
        resource="grain", training_factor=1.0, tool_required=0.0)
    food = COperation(
        entity_id="e_food", name="Food", town=TOWN_IRON, output="food",
        inputs={"grain": 1.0}, capacity=100.0, workforce=100.0,
        labourers=70.0, skilled=30.0, price=6.0, margin=1.0, sector="Food",
        kind="enterprise", training_factor=1.0, tool_required=0.0)
    cw.operations[farm.entity_id] = farm
    cw.operations[food.entity_id] = food
    cw.food_actual_prev = {"e_farm": 30000.0, "e_food": 0.0}
    assert abs(cw._resource_stock_cover("grain") - 29850.0 / 30.0) < 1e-9
    assert cw._resource_stock_cover("coal") == 0.0
    # Without the stock term the gate blocks (100 + ~192 > 10 farm
    # capacity); with it, formation proceeds past the gate.
    assert cw.try_form_site(TOWN_GRAIN, "food", "test") is not None


def test_water_writer_expands_only_on_blocks_and_charges_capital():
    cw = _world()
    cw.set_capital(TOWN_IRON, 10000.0)
    before = cw.towns[TOWN_IRON].water_supply
    cw._water_blocks_today = {}
    cw._expand_water_supply()
    assert cw.towns[TOWN_IRON].water_supply == before
    cw._water_blocks_today = {TOWN_IRON: 3}
    cw._expand_water_supply()
    assert cw.towns[TOWN_IRON].water_supply == before + 300.0
    assert cw.water_expansion_by_town[TOWN_IRON] == 300.0
    assert len(cw.water_expansion_log) == 1
    assert cw.water_expansion_log[0]["cost"] == 30.0
    assert cw.pool_capital(cw._country_of_town(TOWN_IRON)) == 10000.0 - 30.0
    # Broke: no capital, no expansion.
    cw.set_capital(TOWN_IRON, 0.0)
    cw._water_blocks_today = {TOWN_IRON: 1}
    cw._expand_water_supply()
    assert cw.towns[TOWN_IRON].water_supply == before + 300.0


def test_tc3_water_draw_decrements_supply_and_records():
    # TC3 CAP-DRAW (panel register 4527-4531): the pending delivery
    # is drawn from Town.water_supply on the next construction step;
    # the record captures stock_before/stock_after per town.
    cw = _world()
    cw.day = 2
    cw.towns[TOWN_IRON].water_supply = 100.0
    cw._tc3_pending_water_draw = {TOWN_IRON: (1, 30.0, 0.5)}
    cw._tc3_apply_water_draw()
    assert cw.towns[TOWN_IRON].water_supply == 70.0
    rec = cw._tc3_water_day()[1]
    assert rec["deliveries"][TOWN_IRON]["delivered"] == 30.0
    assert rec["deliveries"][TOWN_IRON]["drawn"] == 30.0
    assert rec["deliveries"][TOWN_IRON]["stock_before"] == 100.0
    assert rec["deliveries"][TOWN_IRON]["stock_after"] == 70.0
    assert rec["deliveries"][TOWN_IRON]["price"] == 0.5
    assert rec["deliveries"][TOWN_IRON]["billed"] == 15.0
    assert rec["tc3_water_delivered"] == 30.0
    assert rec["tc3_water_drawn"] == 30.0
    # Pending is consumed: a second call draws nothing.
    cw._tc3_apply_water_draw()
    assert cw.towns[TOWN_IRON].water_supply == 70.0
    # Stale entry (delivery day not yesterday) is skipped, never drawn.
    cw.day = 5
    cw._tc3_pending_water_draw = {TOWN_IRON: (1, 30.0, 0.5)}
    cw._tc3_apply_water_draw()
    assert cw.towns[TOWN_IRON].water_supply == 70.0
    assert cw._tc3_water_day()[1]["tc3_water_drawn"] == 30.0
    assert cw._tc3_pending_water_draw == {}

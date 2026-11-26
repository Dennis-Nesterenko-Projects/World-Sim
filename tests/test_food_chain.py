"""Tests for the food chain (D8 step 11a).

Farm formation, grain consumption 1:1, stock spoilage/capacity,
the reader switch (grievance), conjured-inflow deletion, the
fertility re-validation (food factor unpinned), determinism
(hashseed), and checkpoint/resume exactness.

No numbers are invented here: run numbers come from the worlds
actually stepped below, and synthetic operations use the real
construction dataclasses with the real food step.
"""
from world_sim.neutral_gen import (
    TOWN_GRAIN,
    TOWN_IRON,
)

import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from world_sim.construction import COperation
from world_sim.food_chain import FoodChainWorld, TownFood


def _op(eid, town, output, kind, capacity, workforce, margin, sector="Food"):
    return COperation(
        entity_id=eid, name=f"{town} {output} test", town=town,
        output=output, inputs={}, capacity=capacity,
        workforce=workforce, labourers=workforce * 0.7,
        skilled=workforce * 0.3, price=1.0 if output == "grain" else 6.0,
        margin=margin, sector=sector, kind=kind, resource="grain" if kind == "farm" else "")


def test_farm_formation_requires_potential_and_caps_by_it():
    w = FoodChainWorld(seed=20261024)
    w.step()  # day 1: formation already applied one farm permit per town
    con = w._construction()
    # Zero-potential town cannot form farms.
    con.towns[TOWN_GRAIN].resources["grain"] = 0.0
    assert con.try_form_farm(TOWN_GRAIN) is None
    # the iron town (potential 30) forms, capped by the land ceiling.
    app = con.try_form_farm(TOWN_IRON)
    assert app is not None
    assert app.capacity <= 30.0
    assert app.capacity >= 6.0
    assert "grain demand" in app.reason
    assert app.kind == "farm"
    assert app.output == "grain"


def test_grain_consumption_one_to_one_and_farm_produces():
    w = FoodChainWorld(seed=20261024)
    w.step()  # day 1: base chain stepped, no farms/food ops yet
    con = w._construction()
    farm = _op("test_farm_1", TOWN_IRON, "grain", "farm", 10.0, 10.0, -1.1)
    food = _op("test_food_1", TOWN_IRON, "food", "enterprise", 10.0, 10.0, 2.9)
    con.operations[farm.entity_id] = farm
    con.operations[food.entity_id] = food
    st = w.town_state[TOWN_IRON]
    st.grain_stock = 100.0
    st.food_stock = 0.0
    w._food_step()
    # Farm produced grain (workforce x base yield x factors > 0).
    assert st.grain_produced_cum > 0.0
    assert con.food_actual_prev.get(farm.entity_id, 0.0) > 0.0
    # Processor converted grain to food exactly 1:1.
    assert st.grain_consumed_cum == st.food_produced_cum
    assert st.grain_consumed_cum == 10.0  # eff capacity 10, grain available
    assert con.food_actual_prev.get(food.entity_id) == 10.0


def test_stock_spoilage_and_capacity_refusal():
    # Grain spoilage (0.5%/day) on a backbone town with no farms.
    w = FoodChainWorld(seed=20261024)
    st = w.town_state[TOWN_IRON]
    st.grain_stock = 100.0
    w._food_step()
    assert abs(st.grain_stock - 99.5) < 1e-9
    # Food spoilage (2%/day) on a zero-population place (no consumption).
    st2 = w.town_state.setdefault("Testville", TownFood(town="Testville"))
    st2.food_stock = 1000.0
    w._food_step()
    assert abs(st2.food_stock - 980.0) < 1e-9
    # Capacity refusal: one farm -> 500 grain capacity; stock at 460
    # (>= 90% of 500) refuses all inflow; throttled yield is counted.
    w2 = FoodChainWorld(seed=20261024)
    con2 = w2._construction()
    farm = _op("test_farm_2", TOWN_IRON, "grain", "farm", 10.0, 10.0, -1.1)
    con2.operations[farm.entity_id] = farm
    st3 = w2.town_state[TOWN_IRON]
    st3.grain_stock = 460.0
    w2._food_step()
    # No harvest entered the stock (refusal), but spoilage still applies.
    assert st3.grain_produced_cum == 0.0
    assert st3.grain_overflow_cum > 0.0
    assert abs(st3.grain_stock - 460.0 * 0.995) < 1e-9


def test_processor_starvation_closure():
    w = FoodChainWorld(seed=20261024)
    w.step()
    con = w._construction()
    # A zero-workforce farm exists (supply infrastructure present)
    # but harvests nothing, so the processor starves.
    farm = _op("test_farm_3", TOWN_IRON, "grain", "farm", 10.0, 0.0, -1.1)
    food = _op("test_food_3", TOWN_IRON, "food", "enterprise", 10.0, 10.0, 2.9)
    con.operations[farm.entity_id] = farm
    con.operations[food.entity_id] = food
    w.town_state[TOWN_IRON].grain_stock = 0.0
    for _ in range(3):
        w._food_step()
    assert food.entity_id not in con.operations
    assert any(c["entity_id"] == food.entity_id for c in w.closures)


def test_grievance_reads_delivered_supply_and_formula_frozen():
    # Formula guard: the exact frozen coefficients must be present
    # in construction.town_grievance source.
    src = Path(__file__).resolve().parent.parent.joinpath(
        "world_sim", "construction.py").read_text()
    for frag in ("food_share * 0.5", "disp_share * 0.3", "+ 0.1",
                 "app_griev * 0.2", "short_share * 0.3"):
        assert frag in src
    # Reader switch: with the food layer, day-1 delivered supply
    # (seed stock covers need) drops grievance below the
    # capacity-flow value of the layer-off control.
    from world_sim.transport_leg import TransportLegWorld
    w = FoodChainWorld(seed=20261024)
    w.step()
    c = TransportLegWorld(seed=20261024)
    c.step()
    g_food = w._construction().town_grievance(TOWN_IRON)
    g_ctrl = c.cw.town_grievance(TOWN_IRON)
    assert g_food < g_ctrl
    assert g_ctrl >= 0.6  # capacity-flow food_share 1.0 + 0.1 baseline


def test_derived_view_lags_one_day_and_no_conjured_inflow():
    w = FoodChainWorld(seed=20261024)
    w.step()
    day1_stock = w.town_state[TOWN_IRON].food_stock
    w.step()
    mg = w._missing_gaps()
    # After 2 steps, the derived view shows the food layer's day-1
    # published state (one-day lag), not day-2 state.
    ft = mg.food[TOWN_IRON]
    assert not hasattr(ft, "inflow_factor")
    assert not hasattr(ft, "inflow_cum")
    assert abs(ft.stock - day1_stock) < 1e-9


def test_fertility_food_factor_unpins_from_floor():
    # Seed stock cover (12 days at NEEDS scale) drives insecurity
    # to 0 and the food factor to its 1.15 ceiling -- the opposite
    # of the old stock-0 world, where the factor sat pinned at the
    # 0.85 floor.  Day 1 still reads the 0.50 fallback (fertility
    # measures before the first base step, when mg.food is empty
    # -- pre-existing measure-before-step behaviour, same as the
    # cohesion fallback); the unpinning shows from day 2, once the
    # derived view carries the seed stock.
    from world_sim.fertility import FertilityWorld
    w = FertilityWorld(seed=20261024, base=FoodChainWorld(seed=20261024))
    for _ in range(10):
        w.step()
    assert w.history[0].signals["food"] == 0.50  # pre-step fallback
    second = w.history[1]
    assert second.signals["food"] == 0.0
    assert second.factors["food"] == 1.15
    assert all(r.factors["food"] > 0.85 for r in w.history[1:6])


def test_health_multiplier_wiring_published():
    # The food layer publishes yesterday's hunger share on cw, and
    # health reads exactly that attribute (grep guard on the read
    # site); standalone chains publish nothing and read 1.0.
    src = Path(__file__).resolve().parent.parent.joinpath(
        "world_sim", "health.py").read_text()
    assert "food_hunger_share_prev" in src
    assert "0.20 * hunger_share" in src
    w = FoodChainWorld(seed=20261024)
    for _ in range(15):
        w.step()
    share = w.cw.food_hunger_share_prev.get(TOWN_IRON, 0.0)
    assert 0.0 <= share <= 1.0
    # After the seed drains (day ~13), the iron town hunger is real.
    assert share > 0.0


def test_determinism_across_hashseeds():
    probe = (
        "from world_sim.food_chain import FoodChainWorld\n"
        "import json\n"
        "w = FoodChainWorld(seed=20261024)\n"
        "w.run(10)\n"
        "print(json.dumps(w.totals(), sort_keys=True, default=str))\n"
    )
    root = str(Path(__file__).resolve().parent.parent)
    outs = []
    for seed in ("0", "42"):
        import os
        env = dict(os.environ)
        env["PYTHONHASHSEED"] = seed
        env["PYTHONPATH"] = root
        r = subprocess.run([sys.executable, "-c", probe], capture_output=True,
                           text=True, env=env, cwd=root, timeout=300)
        assert r.returncode == 0, r.stderr[-500:]
        outs.append(r.stdout)
    assert outs[0] == outs[1]


def test_checkpoint_resume_exact():
    from world_sim.checkpoint import (
        load_checkpoint,
        resolve_resume_path,
        save_checkpoint,
        verify_config,
    )
    import tempfile
    w = FoodChainWorld(seed=20261024)
    w.run(10)
    with tempfile.TemporaryDirectory() as td:
        save_checkpoint(Path(td), w, {"run": "food_chain_test"})
        w.run(10)
        totals_a = json.dumps(w.totals(), sort_keys=True, default=str)
        pkl = resolve_resume_path(Path(td))
        w2, _h, meta = load_checkpoint(pkl)
        verify_config(meta, seed=20261024,
                      expansion_mode="population_growth",
                      capital_town=TOWN_IRON)
        assert w2.day == 10
        w2.run(10)
        totals_b = json.dumps(w2.totals(), sort_keys=True, default=str)
    assert totals_a == totals_b


def test_main_run_top_is_fertility_world():
    # Panel G3: the main-run top is FertilityWorld over
    # FoodChainWorld; the bare FoodChainWorld top is gone.
    from runners import run_foodchain
    src = Path(run_foodchain.__file__).read_text()
    assert ("world = FertilityWorld(seed=SEED, base=FoodChainWorld(seed=SEED))"
            in src)
    assert "world = FoodChainWorld(seed=SEED)" not in src


def test_wired_main_run_publishes_fertility_logs(tmp_path):
    # 3-day wired run: Entities/fertility.md rows, figures.json
    # fertility totals, validation passed (panel G5).
    from runners import run_foodchain
    vault = tmp_path / "Wired_Vault"
    world, figures = run_foodchain.run(3, vault)
    assert figures["validation_passed"] is True
    assert figures["fertility"]["history_days"] == 3
    assert 0.70 <= figures["fertility"]["fertility_combined"] <= 1.30
    assert figures["fertility"]["fertility_births"] > 0
    lines = (vault / "Entities" / "fertility.md").read_text().splitlines()
    rows = [ln for ln in lines if ln.startswith("- Day ")]
    assert len(rows) == 3
    assert "factors " in rows[0] and "signals " in rows[0]
    row_births = sum(float(r.split("births ")[1].split(",")[0])
                     for r in rows)
    assert abs(row_births - figures["fertility"]["fertility_births"]) < 0.02
    assert len(world.history) == 3


def test_inter_town_food_transfer_identity():
    # FT lane Q1/Q3: a leg food_transfer row (spot source,
    # household-drain landing) moves qty from the origin town
    # stock to the destination town stock, and the backbone food
    # identity still holds exactly (the origin reserve covers the
    # part the origin store did not debit -- here there is no
    # origin store, so the reserve covers the full qty; the
    # destination pantry takes the household-drain share).
    w = FoodChainWorld(seed=20261024)
    w.step()  # day 1
    towns = w._backbone_towns()
    origin, dest = towns[0], towns[1]
    assert origin != dest
    st_o = w.town_state[origin]
    st_d = w.town_state[dest]
    stock_o_before = st_o.food_stock
    stock_d_before = st_d.food_stock
    assert stock_o_before >= 1.0
    day = w.day + 1
    w.base.transfers.append({
        "day": day, "kind": "food_transfer", "shipper": "ship",
        "operator": "household", "shipment": "s1", "gross": 6.50,
        "tax": 0.0, "net": 6.50, "origin": origin, "dest": dest,
        "good": "food", "qty": 1.0, "source": "unsold_flow",
        "origin_debited": 0.0})
    w.step()  # day 2: section 1 reads the row, section 4 applies it
    assert st_o.food_transfer_inter_town_out_cum == 1.0
    assert st_d.food_transfer_inter_town_in_cum == 1.0
    assert st_o.food_stock < stock_o_before
    # The destination stock is NOT asserted above its day-1
    # value: the day's household consumption (~1.4k) swamps
    # the 1.0 transfer credit. The in_cum + identity below
    # are the exact checks.
    # Backbone food identity holds per town (0.01 tolerance).
    for town, st in w.town_state.items():
        if town not in w._backbone_towns():
            continue
        mkt = w._market()
        d_now = 0.0
        if mkt is not None:
            d_now = sum(float(d.stock) for d in mkt.distributors.values()
                        if d.town == town and d.good == "food")
        lhs = (st.food_produced_cum + st.seed_food
               + st.food_transfer_inter_town_in_cum)
        rhs = (st.food_consumed_hh_cum + st.food_consumed_inst_cum
               + st.food_spoiled_cum + st.food_dist_spoiled_cum
               + st.food_transfer_out_cum
               + st.food_transfer_inter_town_out_cum
               + st.food_stock + d_now)
        assert abs(lhs - rhs) <= 0.01, (town, lhs, rhs)
    # No inter-town out-debit shortfall was recorded.
    assert w._ft_out_shortfalls == []
    # The holders balance holds too (origin reserve covered the
    # out-debit; destination pantry took the household share).
    hpassed, _hc, hgaps = w.holders.validate(cw=w.cw)
    assert hpassed, hgaps

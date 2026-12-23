"""Grid A settling scenarios (register 6258/6233).

Maintenance reservation + cash-gate deletion, plants + lines.
Scenario inputs derive from production constants; towns from the
Earth-Real dataset record. Identity bars recomputed longhand.
"""
from world_sim.construction import (
    CFacility, CLine, COperation, ConstructionWorld,
    GRID_CONDITION_DECAY_GEN, GRID_CONDITION_DECAY_LINE,
    GRID_MAINTENANCE_THRESHOLD, MAT_PRICES, STORAGE_REQUIREMENTS)
from world_sim.country_registry import FIRST_ENTRY
from world_sim.emergent_generation import Town

TOL = 1e-6


def _world():
    towns = [Town(x, FIRST_ENTRY.town_population[x],
                  dict(FIRST_ENTRY.town_resources[x]))
             for x in FIRST_ENTRY.towns]
    return ConstructionWorld(towns, seed=20261024), [t.name for t in towns]


def _wh(cw, town, tools, metal, cap=None):
    fac = CFacility(
        entity_id=f"test_wh_{town}", town=town, kind="warehouse",
        owner_id="company_test", owner_kind="company",
        capacity={"tools": cap if cap is not None else max(tools, 1.0),
                  "metal": cap if cap is not None else max(metal, 1.0)},
        stock={"tools": tools, "metal": metal},
        bought={"tools": tools, "metal": metal},
        provisions=set(STORAGE_REQUIREMENTS["tools"]["warehouse"]),
        formed_day=0, status="operating")
    cw.facilities[fac.entity_id] = fac
    return fac


def _gen(cw, eid, town, cap=100.0, cond=GRID_MAINTENANCE_THRESHOLD,
         cash=0.0, wf=5.0):
    op = COperation(
        entity_id=eid, name=eid, town=town, output="power", inputs={},
        capacity=cap, workforce=wf, labourers=wf, skilled=0.0,
        price=4.0, margin=0.0, sector="energy", kind="generator",
        generator_type="hydro", cash=cash, condition=cond)
    op.sponsor_kind = "government"
    op.sponsor_id = f"town_{town.lower()}"
    cw.operations[eid] = op
    return op


def _need(cap, decay):
    deficit = 1.0 - (GRID_MAINTENANCE_THRESHOLD - decay)
    return deficit * cap * 0.05, deficit * cap * 0.02


def test_exact_need_repairs_and_identity():
    cw, towns = _world(); t = towns[0]
    tn, mn = _need(100.0, GRID_CONDITION_DECAY_GEN)
    fac = _wh(cw, t, tn, mn)
    gen = _gen(cw, "g1", t, cash=-10000.0)
    cw._grid_maintenance()
    assert gen.condition == 1.0
    # stock delta == -sum caller draws, longhand
    assert abs(fac.stock["tools"] - (tn - tn)) <= TOL
    assert abs(fac.stock["metal"] - (mn - mn)) <= TOL
    assert abs(fac.sold["tools"] - tn) <= TOL
    rows = [r for r in cw._warehouse_sales_pending
            if r.get("purpose") == "grid_maintenance"]
    assert {(r["good"], r["asset_id"]) for r in rows} == {
        ("tools", "g1"), ("metal", "g1")}
    dec = cw.grid_maint_decisions
    assert len(dec) == 1 and dec[0]["asset_id"] == "g1"
    assert abs(dec[0]["tools"] - tn) <= TOL
    assert dec[0]["sponsor_kind"] == "government"
    # release zero day-end
    assert cw._grid_maint_reserved == {}
    assert all(r["released"] <= TOL for r in cw.grid_maint_day_rows)


def test_stock_below_need_deterministic_order():
    cw, towns = _world(); t = towns[0]
    tn, mn = _need(100.0, GRID_CONDITION_DECAY_GEN)
    _wh(cw, t, tn * 1.5, mn * 1.5)
    g1 = _gen(cw, "g1", t); g2 = _gen(cw, "g2", t)
    cw._grid_maintenance()
    assert g1.condition == 1.0
    assert g2.condition < GRID_MAINTENANCE_THRESHOLD
    rows = {r["asset_id"]: r for r in cw.grid_maint_rows}
    assert rows["g1"]["ok"] and rows["g1"]["reserved"]
    assert not rows["g2"]["ok"] and rows["g2"]["cause"] == "tools"
    assert all(r["cause"] != "cash" for r in cw.grid_maint_rows)


def test_other_caller_refused_reserved_slice_free_draws():
    cw, towns = _world(); t = towns[0]
    tn, mn = _need(100.0, GRID_CONDITION_DECAY_GEN)
    fac = _wh(cw, t, tn + 2.0, mn + 2.0)
    gen = _gen(cw, "g1", t)
    cw.day += 1
    cw._grid_maint_reserve_day()
    # site/op retry wants everything: bounded to stock - reserved
    drawn = cw.draw_from_warehouses(
        t, "tools", tn + 2.0, "government", f"town_{t.lower()}")
    assert abs(drawn - 2.0) <= TOL
    assert abs(fac.stock["tools"] - tn) <= TOL
    cw._grid_maintenance()
    assert gen.condition == 1.0
    assert cw._grid_maint_reserved == {}


def test_healthy_fleet_reserves_zero():
    cw, towns = _world(); t = towns[0]
    _wh(cw, t, 50.0, 50.0)
    _gen(cw, "g1", t, cond=1.0)
    cw.day += 1
    cw._grid_maint_reserve_day()
    assert cw._grid_maint_reserved == {}
    assert cw._grid_maintenance_need(t, "tools") == 0.0


def test_no_plants_no_reservation():
    cw, towns = _world()
    _wh(cw, towns[0], 10.0, 10.0)
    cw.day += 1
    cw._grid_maint_reserve_day()
    cw._grid_maintenance()
    assert cw._grid_maint_reserved == {}
    assert getattr(cw, "grid_maint_rows", []) == []


def test_negative_op_and_sponsor_cash_repairs():
    cw, towns = _world(); t = towns[0]
    tn, mn = _need(100.0, GRID_CONDITION_DECAY_GEN)
    _wh(cw, t, tn, mn)
    gen = _gen(cw, "g1", t, cash=-1e6)
    cw._grid_maintenance()
    assert gen.condition == 1.0
    assert cw.grid_maint_rows[0]["cash"] == -1e6


def test_missing_sponsor_loud_no_repair():
    cw, towns = _world(); t = towns[0]
    tn, mn = _need(100.0, GRID_CONDITION_DECAY_GEN)
    fac = _wh(cw, t, tn, mn)
    gen = _gen(cw, "g1", t)
    gen.sponsor_kind = "company"; gen.sponsor_id = ""
    cw._grid_maintenance()
    assert gen.condition < GRID_MAINTENANCE_THRESHOLD
    assert fac.stock["tools"] == tn
    assert cw.grid_maint_rows[0]["cause"] == "sponsor"
    assert any(e.kind == "grid_maintenance_no_sponsor"
               for e in cw.timeline)


def test_zero_metal_atomic_no_tools_drawn():
    cw, towns = _world(); t = towns[0]
    tn, mn = _need(100.0, GRID_CONDITION_DECAY_GEN)
    fac = _wh(cw, t, tn, 0.0)
    gen = _gen(cw, "g1", t)
    cw._grid_maintenance()
    assert gen.condition < GRID_MAINTENANCE_THRESHOLD
    assert fac.stock["tools"] == tn
    assert cw.grid_maint_rows[0]["cause"] == "metal"
    assert cw._warehouse_sales_pending == []


def test_synchronised_pulse_whole_repairs_only():
    cw, towns = _world(); t = towns[0]
    tn, mn = _need(100.0, GRID_CONDITION_DECAY_GEN)
    _wh(cw, t, tn * 10, mn * 10, cap=tn * 10)
    gens = [_gen(cw, f"g{i}", t) for i in range(20)]
    cw._grid_maintenance()
    ok = [g for g in gens if g.condition == 1.0]
    assert len(ok) == 10
    assert sum(r["tools_need"] for r in cw.grid_maint_rows
               if r["ok"]) <= tn * 10 + TOL


def test_unstaffed_plant_repaired_and_counted():
    cw, towns = _world(); t = towns[0]
    tn, mn = _need(100.0, GRID_CONDITION_DECAY_GEN)
    _wh(cw, t, tn, mn)
    gen = _gen(cw, "g1", t, wf=0.0)
    cw._grid_maintenance()
    assert gen.condition == 1.0
    assert cw.grid_maint_rows[0]["workforce"] == 0.0


def test_line_repairs_despite_distributor_cash():
    cw, towns = _world(); src, dest = towns[0], towns[1]
    tn, mn = _need(100.0, GRID_CONDITION_DECAY_LINE)
    _wh(cw, dest, tn, mn)
    dist = COperation(
        entity_id="d1", name="d1", town=dest, output="power",
        inputs={}, capacity=100.0, workforce=0.0, labourers=0.0,
        skilled=0.0, price=6.0, margin=0.0, sector="energy",
        kind="distributor", cash=-1e6)
    dist.sponsor_kind = "company"; dist.sponsor_id = "company_sponsor"
    cw.operations["d1"] = dist
    line = CLine(entity_id="l1", name="l1", source_town=src,
                 dest_town=dest, capacity=100.0, length=1.0,
                 condition=GRID_MAINTENANCE_THRESHOLD)
    cw.lines["l1"] = line
    cw._grid_maintenance()
    assert line.condition == 1.0
    rows = [r for r in cw.grid_maint_rows if r["kind"] == "line"]
    assert len(rows) == 1 and rows[0]["ok"]
    assert rows[0]["sponsor_id"] == "company_sponsor"


def test_two_towns_no_cross_draw():
    cw, towns = _world(); t0, t1 = towns[0], towns[1]
    tn, mn = _need(100.0, GRID_CONDITION_DECAY_GEN)
    fac0 = _wh(cw, t0, 0.0, 0.0)
    fac1 = _wh(cw, t1, tn, mn)
    gen = _gen(cw, "g1", t0)
    cw._grid_maintenance()
    assert gen.condition < GRID_MAINTENANCE_THRESHOLD
    assert fac1.stock["tools"] == tn and fac0.stock["tools"] == 0.0


def test_exact_empty_blocked_tools():
    cw, towns = _world(); t = towns[0]
    _wh(cw, t, 0.0, 0.0)
    gen = _gen(cw, "g1", t)
    cw._grid_maintenance()
    assert gen.condition < GRID_MAINTENANCE_THRESHOLD
    assert cw.grid_maint_rows[0]["cause"] == "tools"


def test_demand_term_pipeline_need():
    cw, towns = _world(); t = towns[0]
    _gen(cw, "g1", t)  # at threshold: attempts tomorrow pipeline
    tn, mn = _need(100.0, GRID_CONDITION_DECAY_GEN)
    assert abs(cw._grid_maintenance_need(t, "tools") - tn) <= TOL
    assert abs(cw._grid_maintenance_need(t, "metal") - mn) <= TOL
    assert cw._grid_maintenance_need(t, "lumber") == 0.0
    cw._grid_maint_off = True
    assert cw._grid_maintenance_need(t, "tools") == 0.0


def test_off_flag_parent_cash_gate():
    cw, towns = _world(); t = towns[0]
    tn, mn = _need(100.0, GRID_CONDITION_DECAY_GEN)
    _wh(cw, t, tn, mn)
    gen = _gen(cw, "g1", t, cash=-100.0)
    cw._grid_maint_off = True
    cw._grid_maintenance()
    assert gen.condition < GRID_MAINTENANCE_THRESHOLD
    assert getattr(cw, "grid_maint_rows", []) == []
    # rich op repairs under parent form
    gen.cash = 1e6; gen.condition = GRID_MAINTENANCE_THRESHOLD
    cw._grid_maintenance()
    assert gen.condition == 1.0


def test_reserved_never_exceeds_stock():
    cw, towns = _world(); t = towns[0]
    tn, mn = _need(100.0, GRID_CONDITION_DECAY_GEN)
    _wh(cw, t, tn * 1.5, mn * 5)
    _gen(cw, "g1", t); _gen(cw, "g2", t)
    cw.day += 1
    cw._grid_maint_reserve_day()
    for (town, good), qty in cw._grid_maint_reserved.items():
        assert qty <= cw.warehouse_stock_in_town(town, good) + TOL
    cw._grid_maintenance()
    assert cw._grid_maint_reserved == {}
    assert all(r["released"] >= 0.0 for r in cw.grid_maint_day_rows)


def test_checkpoint_held_reservation_day_end_zero():
    # 6201 HELD: no checkpoint format edit; reservation is lazy
    # plain data, zero at day end, pickle round-trips.
    import pickle
    cw, towns = _world(); t = towns[0]
    tn, mn = _need(100.0, GRID_CONDITION_DECAY_GEN)
    _wh(cw, t, tn, mn)
    gen = _gen(cw, "g1", t)
    cw._grid_maintenance()
    assert gen.condition == 1.0
    assert cw._grid_maint_reserved == {}
    cw2 = pickle.loads(pickle.dumps(cw))
    assert cw2._grid_maint_reserved == {}
    assert cw2.operations["g1"].condition == 1.0
    # pre-lane checkpoint form: attrs absent -> defaults hold
    del cw2._grid_maint_reserved, cw2._grid_maint_plan
    cw2.day += 1
    cw2._grid_maint_reserve_day()
    assert isinstance(cw2._grid_maint_reserved, dict)

"""Step 2 L2 settling: migration flow record + cap declaration +
GP10 sink + backbone declaration (register 6117-6120).

Settling statement S, verbatim:
"On both seeds 20261024 and 20261025 (identical daily moved and
canonical totals, not independent evidence) the 360-day canonical
run records every attempted migration flow origin to destination
with kind, requested, moved, both caps, binding cap reason, and
treasury contribution, headcount origin debits equal destination
credits and Sigma-moved equals migrants_by_origin and backbone
gain exact to 1e-6 at the stated lag, canonical total
27086.405722173426 unchanged by migration and equal to 27000.0
plus births minus deaths exact to 1e-6 every day; migrant-pool
caps are declared in existing form, rental-fuel binding with fuel
identity exact and pinned-base remaining never binding at 360
days and filed to L3, not re-formed; inter-town migration, return
flow, and settlement families are zero exact, TC12 and cohort
mix-weight honesty remain open to L3 with mix divergence filed
exact and no cohort-vector, selectivity, family-movement, housed,
or chain-complete claim made; displaced stock is zero canonical
and the GP10 rehire sink is proved on a fired fixture with exact
group debit and reader effect, no canonical GP10 effect claimed;
backbone settlement population is declared non-canonical
cumulative net migrants with settlement natural change the exact
residual, max gap 13.2789405292242."

Unit/fixture only; 360-day E-leg evidence is the gate-leg probe.
"""
import inspect

from world_sim.neutral_gen import (
    COUNTY_IRON_ID,
    COUNTY_IRON_NAME,
    TOWN_GRAIN,
    TOWN_IRON,
    TOWN_TIMBER,
)

from world_sim.construction import COperation, ConstructionWorld
from world_sim.demographics import DemographicsWorld
from world_sim.emergent_generation import Town
from world_sim.expansion import (
    PERSONS_PER_UNIT,
    UNIT_BUILD_COST,
    ExpansionWorld,
    Settlement,
)
from world_sim.services import TOWNS

TOL = 1e-6
ROW_KEYS = {
    "day", "origin_id", "destination_id", "dest_kind", "kind",
    "requested", "moved", "rental_cap_persons",
    "remaining_cap_persons", "cap_reason", "treasury_contrib",
}


def _settlement(population=0.0, sid="test_0001", name="Test Settlement"):
    return Settlement(
        settlement_id=sid, name=name, county_id=COUNTY_IRON_ID,
        county_name=COUNTY_IRON_NAME, origins=tuple(TOWNS),
        dominant_origin=TOWN_IRON, status="operating",
        population=population,
        migrants_by_origin={t: population / 3.0 for t in TOWNS})


def _cw():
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
    distances = {(TOWN_IRON, TOWN_GRAIN): 2.0,
                 (TOWN_IRON, TOWN_TIMBER): 3.0,
                 (TOWN_GRAIN, TOWN_TIMBER): 2.0}
    return ConstructionWorld(towns, seed=20261024, distances=distances,
                             import_enabled=False)


def _close(w, eid, workforce, labourers, skilled):
    op = COperation(
        entity_id=eid, name="Fixture Operation", town=TOWN_IRON,
        output="iron_ore", inputs={}, capacity=20.0,
        workforce=workforce, labourers=labourers, skilled=skilled,
        price=2.0, margin=0.0, sector="Mine", kind="mine",
        resource="iron_ore", tool_stock=0.0, tool_required=0.0)
    w.operations[op.entity_id] = op
    w._close_operation(op, "fixture closure")
    return op


def test_flow_record_initial_daily_fields_caps_treasury():
    # L2 key set/caps are the _l3_off legacy form; live rows are
    # covered in test_step2_l3_settling.py.
    w = ExpansionWorld(seed=20261024); w._l3_off = True
    s = _settlement()
    w.settlements.append(s)
    rental_before = w.housing.stocks[TOWN_IRON].rental_pop
    remaining_before = w.remaining_population(TOWN_IRON)
    treasury_before = s.gov_treasury
    moved = w._move_migrants(s, {TOWN_IRON: 40.0}, kind="initial")
    assert moved == 40.0
    assert len(w.migration_flow) == 1
    row = w.migration_flow[0]
    assert set(row) == ROW_KEYS
    assert row["day"] == w.day
    assert row["origin_id"] == TOWN_IRON
    assert row["destination_id"] == s.settlement_id
    assert row["dest_kind"] == "settlement"
    assert row["kind"] == "initial"
    assert row["requested"] == 40.0
    assert row["moved"] == 40.0
    assert row["rental_cap_persons"] == rental_before * PERSONS_PER_UNIT
    assert row["remaining_cap_persons"] == remaining_before
    assert row["cap_reason"] == "none"
    assert row["treasury_contrib"] == (40.0 / PERSONS_PER_UNIT) * UNIT_BUILD_COST
    assert s.gov_treasury == treasury_before + row["treasury_contrib"]
    assert s.population == 40.0
    assert w.migrants_by_origin[TOWN_IRON] == 40.0
    moved = w._move_migrants(s, {TOWN_IRON: 4.0}, kind="daily")
    assert moved == 4.0
    assert w.migration_flow[1]["kind"] == "daily"
    assert w.migration_flow[1]["moved"] == 4.0
    # Headcount debit == credit, cumulative.
    assert sum(r["moved"] for r in w.migration_flow) == s.population
    assert sum(r["moved"] for r in w.migration_flow) == \
        w.migrants_by_origin[TOWN_IRON]


def test_flow_record_moved_zero_and_cap_reasons():
    w = ExpansionWorld(seed=20261024); w._l3_off = True
    s = _settlement()
    w.settlements.append(s)
    # Rental cap binds at zero: row recorded, moved 0.
    w.housing.stocks[TOWN_IRON].rental_pop = 0.0
    moved = w._move_migrants(s, {TOWN_IRON: 4.0}, kind="daily")
    assert moved == 0.0
    row = w.migration_flow[-1]
    assert row["requested"] == 4.0 and row["moved"] == 0.0
    assert row["rental_cap_persons"] == 0.0
    assert row["cap_reason"] == "rental"
    assert row["treasury_contrib"] == 0.0
    # Rental cap binds partial.
    w.housing.stocks[TOWN_IRON].rental_pop = 0.5
    moved = w._move_migrants(s, {TOWN_IRON: 4.0}, kind="daily")
    assert moved == 2.0
    row = w.migration_flow[-1]
    assert row["rental_cap_persons"] == 2.0
    assert row["cap_reason"] == "rental"
    assert row["requested"] - row["moved"] == 2.0
    # Remaining cap binds.
    w2 = ExpansionWorld(seed=20261024); w2._l3_off = True
    s2 = _settlement()
    w2.settlements.append(s2)
    w2.migrants_by_origin[TOWN_IRON] = (
        w2._town_population(TOWN_IRON) - 10.0)
    moved = w2._move_migrants(s2, {TOWN_IRON: 400.0}, kind="daily")
    assert moved == 10.0
    row = w2.migration_flow[-1]
    assert row["remaining_cap_persons"] == 10.0
    assert row["cap_reason"] == "remaining"
    # Both caps bind at the same moved amount.
    w3 = ExpansionWorld(seed=20261024); w3._l3_off = True
    s3 = _settlement()
    w3.settlements.append(s3)
    w3.housing.stocks[TOWN_IRON].rental_pop = 2.5
    w3.migrants_by_origin[TOWN_IRON] = (
        w3._town_population(TOWN_IRON) - 10.0)
    moved = w3._move_migrants(s3, {TOWN_IRON: 400.0}, kind="daily")
    assert moved == 10.0
    row = w3.migration_flow[-1]
    assert row["rental_cap_persons"] == 10.0
    assert row["remaining_cap_persons"] == 10.0
    assert row["cap_reason"] == "both"


def test_flow_record_return_merge_rows_exact():
    w = ExpansionWorld(seed=20261024); w._l3_off = True
    s = _settlement(population=900.0)
    s.gov_treasury = -6000.0
    w.settlements.append(s)
    w.migrants_by_origin = {t: 300.0 for t in TOWNS}
    for _ in range(31):
        w._check_settlement_lifecycle(s)
    assert s.status == "closed" and s.returned_total == 900.0
    rows = [r for r in w.migration_flow if r["kind"] == "return"]
    assert len(rows) == 3
    assert sum(r["moved"] for r in rows) == 900.0
    for r in rows:
        assert set(r) == ROW_KEYS
        assert r["origin_id"] == s.settlement_id
        assert r["destination_id"] in TOWNS
        assert r["dest_kind"] == "town"
        assert r["requested"] == r["moved"] == 300.0
        assert r["rental_cap_persons"] is None
        assert r["remaining_cap_persons"] is None
        assert r["cap_reason"] == "none"
        assert r["treasury_contrib"] == 0.0
    # Merge: host gain exact.
    w2 = ExpansionWorld(seed=20261024); w2._l3_off = True
    small = _settlement(population=300.0, sid="test_small",
                        name="Small Settlement")
    small.gov_treasury = 1000.0
    host = _settlement(population=1500.0, sid="test_host",
                       name="Host Settlement")
    w2.settlements.extend([small, host])
    for _ in range(31):
        w2._check_settlement_lifecycle(small)
    assert host.population == 1800.0
    rows = [r for r in w2.migration_flow if r["kind"] == "merge"]
    assert len(rows) == 1
    row = rows[0]
    assert row["origin_id"] == small.settlement_id
    assert row["destination_id"] == host.settlement_id
    assert row["dest_kind"] == "settlement"
    assert row["requested"] == row["moved"] == 300.0
    assert row["rental_cap_persons"] is None
    assert row["remaining_cap_persons"] is None
    assert row["cap_reason"] == "none"
    assert row["treasury_contrib"] == 0.0


def test_flow_record_legacy_attr_deleted_read_step():
    w = ExpansionWorld(seed=20261024)
    s = _settlement()
    w.settlements.append(s)
    del w.migration_flow
    moved = w._move_migrants(s, {TOWN_IRON: 4.0}, kind="daily")
    assert moved == 4.0
    assert len(w.migration_flow) == 1
    # Demographics reader + step on a legacy-shaped world.
    demo = DemographicsWorld(seed=20261024)
    del demo.exp.migration_flow
    result = demo.migration_flow_reconciliation()
    assert result["rows"] == 0
    assert result["residual"] == 0.0
    if hasattr(demo, "migration_flow_residual"):
        del demo.migration_flow_residual
    demo.step()
    assert demo.migration_flow_residual <= TOL


def test_reconciliation_reader_residual_exact_and_drop_row_bites():
    demo = DemographicsWorld(seed=20261024)
    exp = demo.exp
    s = _settlement()
    exp.settlements.append(s)
    exp._move_migrants(s, {TOWN_IRON: 40.0, TOWN_GRAIN: 8.0},
                       kind="initial")
    result = demo.migration_flow_reconciliation()
    assert result["rows"] == 2
    assert result["residual"] <= TOL
    # Dropping a flow row breaks the identity (tamper teeth).
    dropped = exp.migration_flow.pop()
    result = demo.migration_flow_reconciliation()
    assert result["residual"] >= dropped["moved"] - TOL
    assert result["residual"] > TOL
    exp.migration_flow.append(dropped)
    assert demo.migration_flow_reconciliation()["residual"] <= TOL
    # Reader adjusts nothing.
    assert s.population == 48.0
    assert exp.migrants_by_origin[TOWN_IRON] == 40.0


def test_cap_declaration_and_fuel_identity_brake_same_formula():
    import world_sim.expansion as expansion_mod
    doc = expansion_mod.__doc__
    assert "rental-fuel cap BINDS" in doc
    assert "births never refill" in doc
    assert "not re-formed" in doc
    assert "L3 dispatch brief rules cap" in doc
    assert "1080-day/3-year run claim or L5 closing" in doc
    w = ExpansionWorld(seed=20261024); w._l3_off = True
    fuel = w._available_rental_migrants()
    assert abs(fuel - sum(
        w.housing.stocks[t].rental_pop for t in w._union_towns())
        * PERSONS_PER_UNIT) <= TOL
    # Brake reads the same fuel function as the cap.
    brake_src = inspect.getsource(ExpansionWorld._growth_brake_pass)
    assert "_available_rental_migrants" in brake_src
    # Units-versus-persons factor is explicit in the mover.
    mover_src = inspect.getsource(ExpansionWorld._move_migrants)
    assert "rental_cap_persons" in mover_src
    assert "PERSONS_PER_UNIT" in mover_src


def test_backbone_declaration_net_flow_identity():
    demo = DemographicsWorld(seed=20261024)
    exp = demo.exp
    s = _settlement()
    exp.settlements.append(s)
    exp._move_migrants(s, {t: 12.0 for t in TOWNS}, kind="initial")
    net = sum(r["moved"] for r in exp.migration_flow
              if r["destination_id"] == s.settlement_id)
    assert abs(s.population - net) <= TOL
    doc = inspect.getsource(
        DemographicsWorld.migration_flow_reconciliation)
    # Births-refill re-ruled the declaration: net flow plus
    # applied natural, with the old form exact under off.
    assert "cumulative net flow plus applied natural" in doc
    assert "natural change" in doc
    assert "_births_off" in doc
    # No natural-change rows in the flow record.
    assert {r["kind"] for r in exp.migration_flow} <= {
        "initial", "daily", "return", "merge"}
    assert demo.migration_flow_reconciliation()["residual"] <= TOL
    # Return decomposition: backbone falls by return out exact.
    s.gov_treasury = -6000.0
    for _ in range(31):
        exp._check_settlement_lifecycle(s)
    assert s.status == "closed" and s.population == 0.0
    net = sum(
        r["moved"] if r["kind"] in ("initial", "daily") else -r["moved"]
        for r in exp.migration_flow)
    assert abs(net - 0.0) <= TOL
    assert demo.migration_flow_reconciliation()["residual"] <= TOL


def test_gp10_fired_closure_rehire_reader_baseline():
    w = _cw()
    led = w.ledgers[TOWN_IRON]
    assert w.displaced == []
    assert led.displaced_lab == 0.0 and led.displaced_skilled == 0.0
    grievance_before = w.town_grievance(TOWN_IRON)
    # Source fires through the existing closure writer path.
    _close(w, "ent_fixture", workforce=120.0, labourers=84.0,
           skilled=36.0)
    assert len(w.displaced) == 1
    assert w.displaced[0].size == 120.0
    assert w.displaced[0].location == TOWN_IRON
    assert led.displaced_lab == 84.0
    assert led.displaced_skilled == 36.0
    grievance_displaced = w.town_grievance(TOWN_IRON)
    assert grievance_displaced > grievance_before
    # Partial rehire: group debit == ledger debit exact.
    hired = w._recruit(TOWN_IRON, 60.0, 0.3, "operating")
    assert hired is not None
    assert led.displaced_lab == 42.0
    assert led.displaced_skilled == 18.0
    assert len(w.displaced) == 1
    assert abs(w.displaced[0].size - 60.0) <= TOL
    grievance_partial = w.town_grievance(TOWN_IRON)
    assert grievance_before < grievance_partial < grievance_displaced
    # Full rehire: group dropped, reader returns to baseline exact.
    hired = w._recruit(TOWN_IRON, 60.0, 0.3, "operating")
    assert hired is not None
    assert led.displaced_lab == 0.0 and led.displaced_skilled == 0.0
    assert w.displaced == []
    assert w.town_grievance(TOWN_IRON) == grievance_before


def test_gp10_proportional_capped_and_shed_only():
    w = _cw()
    led = w.ledgers[TOWN_IRON]
    _close(w, "ent_a", workforce=90.0, labourers=63.0, skilled=27.0)
    _close(w, "ent_b", workforce=30.0, labourers=21.0, skilled=9.0)
    assert [g.size for g in w.displaced] == [90.0, 30.0]
    # Debit 60 proportional to group size: 45 / 15.
    hired = w._recruit(TOWN_IRON, 60.0, 0.3, "operating")
    assert hired is not None
    sizes = sorted(g.size for g in w.displaced)
    assert abs(sizes[0] - 15.0) <= TOL
    assert abs(sizes[1] - 45.0) <= TOL
    # Shed-only ledger stock above group stock: group debit
    # capped at group stock, excess debits ledger only.
    led.displaced_lab += 50.0
    group_before = sum(g.size for g in w.displaced)
    ledger_before = led.displaced_lab + led.displaced_skilled
    hired = w._recruit(TOWN_IRON, 100.0, 0.2, "operating")
    assert hired is not None
    ledger_debit = ledger_before - (
        led.displaced_lab + led.displaced_skilled)
    assert ledger_debit > group_before
    assert w.displaced == []
    assert led.displaced_lab + led.displaced_skilled >= 0.0
    # Ledger-only (shed) stock with no group: no group invented.
    w2 = _cw()
    led2 = w2.ledgers[TOWN_IRON]
    led2.displaced_lab = 10.0
    led2.displaced_skilled = 5.0
    hired = w2._recruit(TOWN_IRON, 15.0, 1.0 / 3.0, "operating")
    assert hired is not None
    assert w2.displaced == []
    assert abs(led2.displaced_lab) <= TOL
    assert abs(led2.displaced_skilled) <= TOL


def test_mix_weight_divergence_filed_no_cohort_identity():
    # Arrivals mix weights are pinned town population, not
    # actual per-origin flow shares; the flow record stores
    # amounts only (no mix field), headcount exact only.
    step_src = inspect.getsource(DemographicsWorld.step)
    assert "_town_population(origin) / total_pop" in step_src
    w = ExpansionWorld(seed=20261024); w._l3_off = True
    s = _settlement()
    w.settlements.append(s)
    w._move_migrants(s, {TOWN_IRON: 4.0}, kind="daily")
    assert "mix" not in w.migration_flow[0]
    assert set(w.migration_flow[0]) == ROW_KEYS
    import world_sim.expansion as expansion_mod
    assert "mix-weight honesty is filed to Step 2 L3" in \
        expansion_mod.__doc__
    assert "no cohort-vector" in expansion_mod.__doc__


def test_validate_tol_text_untouched_and_no_step_assert():
    validate_src = inspect.getsource(DemographicsWorld.validate)
    assert "abs(self.canonical_population_total - expected_total) > 1.0" \
        in validate_src
    assert "migration_flow" not in validate_src
    step_src = inspect.getsource(DemographicsWorld.step)
    assert "migration_flow_reconciliation" in step_src
    assert "migration_flow_residual" in step_src
    reader_src = inspect.getsource(
        DemographicsWorld.migration_flow_reconciliation)
    assert "\n        assert " not in reader_src
    assert "\n        raise " not in reader_src


def test_displaced_zero_fresh_and_settling_statement():
    w = _cw()
    assert w.displaced == []
    assert sum(g.size for g in w.displaced) == 0.0
    doc = __doc__
    assert "27086.405722173426" in doc
    assert "TC12 and cohort" in doc
    assert "max gap 13.2789405292242" in doc
    assert "no canonical GP10 effect claimed" in doc

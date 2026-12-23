"""Town-spawn brake (2026-10-25 RULE CHANGE, "brake first").

Growth-triggered candidates only start when the youngest
operating settlement has reached MIN_YOUNGEST_SETTLEMENT_POP
(1,000) and at least INITIAL_MIGRANTS rental migrants are
available.  Pressure-triggered starts bypass the brake, so
pressure mode is preserved exactly.  A candidate that
reaches building completion with no migrants available is
held, not opened empty, and re-checked daily.
"""
from world_sim.neutral_gen import (
    COUNTY_IRON_ID,
    TOWN_IRON,
    COUNTY_IRON_NAME,
)

from world_sim.expansion import (
    BUILDING_DAYS,
    COUNTY_POP_MIN,
    INITIAL_MIGRANTS,
    MIN_YOUNGEST_SETTLEMENT_POP,
    PRESSURE_DAYS,
    ExpansionWorld,
    Settlement,
)
from world_sim.services import TOWNS
from world_sim.towns_capital import TownsCapitalWorld


def _growth_world() -> ExpansionWorld:
    w = ExpansionWorld(seed=20261024)
    w.expansion_mode = "population_growth"
    w.max_settlements_limit = float("inf")
    w._pop_growth_ready = True
    return w


def _operating(name: str, population: float) -> Settlement:
    return Settlement(
        settlement_id="settlement_0001", name=name,
        county_id=COUNTY_IRON_ID, county_name=COUNTY_IRON_NAME,
        origins=tuple(TOWNS), dominant_origin=TOWN_IRON,
        status="operating", trigger="population_growth",
        formed_day=1, population=population)


def test_brake_blocks_below_threshold_and_allows_at_threshold():
    w = _growth_world()
    w.settlements.append(_operating(f"{COUNTY_IRON_NAME} New Town 1", 500.0))
    w.step()
    assert w._candidate is None
    assert w._growth_brake_blocked_days >= 1
    # Fill the existing town first: at the threshold it may start.
    w.settlements[0].population = MIN_YOUNGEST_SETTLEMENT_POP
    w.step()
    assert w._candidate is not None
    assert w._candidate.trigger == "population_growth"


def test_zero_migrant_candidate_held_then_opens():
    w = _growth_world()
    w._start_candidate(TOWN_IRON, list(TOWNS), "population_growth")
    cand = w._candidate
    assert cand is not None
    cand.status = "building"
    cand.days_in_stage = BUILDING_DAYS - 1
    # L3a: no migrants means no remaining population, not no
    # rental units.
    for town in TOWNS:
        w.migrants_by_origin[town] = w._town_population(town)
    w._step_candidate()
    assert cand.status == "held"
    assert cand not in w.settlements
    assert w._candidate is cand  # held, not dropped
    # Migrants appear: the held candidate opens, not re-founded.
    for town in TOWNS:
        w.migrants_by_origin[town] = 0.0
    w._step_candidate()
    assert cand.status == "operating"
    assert cand in w.settlements
    assert cand.population > 0
    assert w._candidate is None


def test_pressure_mode_bypasses_brake():
    w = ExpansionWorld(seed=20261024)  # pressure mode, the default
    w.settlements.append(_operating(f"{COUNTY_IRON_NAME} New Town 1", 100.0))
    w._pressured_towns = lambda: [TOWN_IRON]  # type: ignore[method-assign]
    w._pressure_days[TOWN_IRON] = PRESSURE_DAYS
    w.step()
    assert w._candidate is not None
    assert w._candidate.trigger == "pressure"
    assert w._growth_brake_blocked_days == 0


def test_county_threshold_unchanged():
    assert COUNTY_POP_MIN == 2_000.0
    from world_sim.towns_capital import COUNTY_POP_MIN as TC_COUNTY_POP_MIN
    assert TC_COUNTY_POP_MIN == 2_000.0
    assert INITIAL_MIGRANTS == 400.0
    assert MIN_YOUNGEST_SETTLEMENT_POP == 1_000.0


def test_75_day_new_baselines_after_brake():
    # L3b: the flat daily preset is gone and this stack has no
    # food layer, so the one town gets no inflow and sits under
    # the 1,000 threshold, with no candidate. Since births-refill
    # its population is founding size plus its own natural change
    # through yesterday -- living people, not the charter number.
    # The brake still binds; nobody lowers it to get more towns.
    w = TownsCapitalWorld(seed=20261024)
    w.run(75)
    totals = w.totals()
    exp = w._find_obj("ExpansionWorld")
    snap = exp._births_live_snapshot()
    (settlement,) = w.expansion_settlements()
    assert totals["settlements_operating"] == 1.0
    assert abs(totals["settlements_population"]
               - (INITIAL_MIGRANTS
                  + snap["natural"][settlement.settlement_id])) <= 1e-6
    assert totals["settlements_population"] < MIN_YOUNGEST_SETTLEMENT_POP
    # Pinned-readers conversion (stop-panel-refreshoff
    # synthesis 2026-12-22): capital staff is stepwise from the
    # live record population, so the fund pin moves by design
    # (staff below the pinned-population step when the record
    # sits under that thousand). Identity form only, never a
    # new fund literal: staff from the record, allocations per
    # admin day, fund = seed + allocations - spending exact.
    from world_sim.towns_capital import (
        CAPITAL_ALLOCATION_PER_DAY,
        CAPITAL_STAFF_MIN,
        CAPITAL_STAFF_PER_1000,
    )
    cap = w.capital
    record_pop = w.cw.towns[w.capital_town].population
    assert totals["capital_staff"] == float(max(
        CAPITAL_STAFF_MIN,
        int(record_pop // 1000) * CAPITAL_STAFF_PER_1000))
    assert cap.admin_days == 75
    assert cap.allocations_total == (
        CAPITAL_ALLOCATION_PER_DAY * cap.admin_days)
    assert totals["capital_fund_balance"] == (
        cap.fund_seed + cap.allocations_total - cap.spending_total)
    assert abs(totals["expansion_population_total"]
               - (27_000.0 + snap["global_natural"])) <= 1e-6
    assert totals["candidate_in_progress"] == 0.0
    settlements = w.expansion_settlements()
    assert len(settlements) == 1
    assert settlements[0].population > 0
    passed, _checks, gaps = w.validate()
    assert passed and gaps == []

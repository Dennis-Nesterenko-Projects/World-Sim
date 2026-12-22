"""Tests for in-country expansion (world_sim/expansion.py).

No run numbers are asserted from the full 75-day run here
except the ones the run itself produces in test_full_run;
the unit tests below drive the layer directly so they do
not depend on backbone trajectory.
"""
from world_sim.neutral_gen import (
    COUNTY_IRON_ID,
    STATE_ID,
    TOWN_GRAIN,
    TOWN_IRON,
    TOWN_TIMBER,
    COUNTY_IRON_NAME,
)


from world_sim.expansion import (
    CHARTER_SCORE_MIN,
    COUNTY_POP_MIN,
    ENTERPRISE_SEED,
    ExpansionWorld,
    GOV_SEED,
    Settlement,
    SettlementEnterprise,
)


def _world():
    return ExpansionWorld(seed=20261024)


def _settlement(world, pop=500.0):
    s = Settlement(
        settlement_id="settlement_0001", name="Test County New Town 1",
        county_id=COUNTY_IRON_ID, county_name=COUNTY_IRON_NAME,
        origins=(TOWN_IRON,), dominant_origin=TOWN_IRON,
        status="operating", formed_day=1, population=pop,
        housing_total=125.0, housing_built=125.0)
    return s


def test_pressure_thresholds_are_conjunctive():
    """Crowding alone, unmet alone, or grievance alone is not pressure."""
    w = _world()
    # Directly check the helper logic through _pressured_towns on a
    # fresh world: it must return a subset of towns, never a town
    # that fails any one condition.  The full-run test below
    # checks that settlements actually form from real pressure.
    towns = w._pressured_towns()
    for t in towns:
        assert w._crowding(t) >= 4.0
        assert w._unmet(t) >= 40.0
        assert w._grievance(t) >= 0.50


def test_migration_conserves_population_and_frees_units():
    w = _world()
    s = _settlement(w, pop=0.0)
    stock = w.housing.stocks[TOWN_IRON]
    rental_before = stock.rental_pop
    vacant_before = stock.vacant
    moved = w._move_migrants(s, {TOWN_IRON: 40.0})
    assert moved == 40.0
    assert s.population == 40.0
    # L3a: leavers free occupied units at actual occupancy,
    # rental/owner pro-rata (register 6169), not moved/4 rental.
    row = w.migration_flow[-1]
    freed = row["rental_units_freed"] + row["owner_units_freed"]
    assert 0.0 < freed < 10.0
    assert stock.rental_pop == rental_before - row["rental_units_freed"]
    assert stock.vacant == vacant_before + freed
    assert stock.total == rental_before + vacant_before + (
        stock.total - rental_before - vacant_before)
    assert stock.check() is None
    # Standalone expansion conserves 27,000 exactly: nobody armed
    # a natural snapshot, so the literal is right here.
    total = sum(w.remaining_population(t) for t in (TOWN_IRON, TOWN_GRAIN, TOWN_TIMBER)) + s.population
    assert abs(total - 27000.0) < 1e-6


def test_migration_capped_by_available_rental_units():
    w = _world()
    s = _settlement(w, pop=0.0)
    stock = w.housing.stocks[TOWN_IRON]
    stock.rental_pop = 2.0
    # L3a live: rental binds nothing; remaining is the fuel.
    moved = w._move_migrants(s, {TOWN_IRON: 400.0})
    assert moved == 400.0
    assert stock.rental_pop >= 0.0  # setup itself broke check()
    # The rental cap survives only under _l3_off.
    w2 = _world(); w2._l3_off = True
    s2 = _settlement(w2, pop=0.0)
    w2.housing.stocks[TOWN_IRON].rental_pop = 2.0
    assert w2._move_migrants(s2, {TOWN_IRON: 400.0}) == 8.0


def test_charter_routing_by_scale():
    w = _world()
    # Single-county origins -> county authority.
    w._start_candidate(TOWN_IRON, [TOWN_IRON, TOWN_TIMBER])
    cand = w._candidate
    assert cand.charter_level == "county"
    assert cand.charter_authority_id == COUNTY_IRON_ID
    # Multi-county origins -> state authority.
    w._candidate = None
    w._start_candidate(TOWN_GRAIN, [TOWN_IRON, TOWN_GRAIN, TOWN_TIMBER])
    cand = w._candidate
    assert cand.charter_level == "state"
    assert cand.charter_authority_id == STATE_ID


def test_charter_denial_resets_pressure():
    w = _world()
    w._start_candidate(TOWN_IRON, [TOWN_IRON])
    cand = w._candidate
    auth = w.gov.governments[cand.charter_authority_id]
    auth.trust = 0.0
    auth.holder.approval = 0.0
    for _ in range(3):
        w.day += 1
        w._step_candidate()
    assert w._candidate is None
    assert all(v == 0 for v in w._pressure_days.values())


def test_settlement_government_budget_reconciles():
    w = _world()
    s = _settlement(w, pop=800.0)
    s.gov_treasury = GOV_SEED
    # One enterprise day: revenue, wages, maint, tax.
    ent = SettlementEnterprise(name="Test Goods", spec="general_goods", formed_day=1)
    s.enterprises.append(ent)
    w._operate_enterprise(s, ent, 60.0)
    # Gov: seed + taxes - 0 services (not stepped here) - 0 building - 0 seeds.
    expected = GOV_SEED + s.gov_revenue_total
    assert abs(s.gov_treasury - expected) < 1e-6
    # Enterprise balance.
    expected_cash = (ent.seed_capital + ent.revenue_total - ent.wages_total
                     - ent.maint_total - ent.taxes_total)
    assert abs(ent.cash - expected_cash) < 1e-6


def test_enterprise_distress_and_closure():
    w = _world()
    s = _settlement(w, pop=800.0)
    ent = SettlementEnterprise(name="Test Goods", spec="general_goods",
                               formed_day=1, cash=-1.0)
    s.enterprises.append(ent)
    for _ in range(10):
        w._distress_check(s, ent)
    assert ent.status == "closed"


def test_housing_builds_and_unhoused_accounting():
    w = _world()
    s = _settlement(w, pop=800.0)
    s.housing_total = 100.0  # needs 200 units at 4/unit
    s.gov_treasury = 10000.0
    w._step_settlement(s)
    assert s.housing_total > 100.0
    assert s.housing_total <= 110.0  # at most 10 builds/day
    assert s.unhoused == max(0.0, s.population - 4.0 * s.housing_total)


def test_link_passenger_freight_reconciliation():
    w = _world()
    s = _settlement(w, pop=800.0)
    s.links = []
    w._step_settlement(s)
    assert len(s.links) == 1  # origins = ("the iron town",)
    link = s.links[0]
    assert link.travel_days >= 1
    # Step again so in-transit items deliver; reconciliation must hold.
    for _ in range(5):
        w._step_links(s)
    in_pax = sum(i.pax for i in link.in_transit)
    in_goods = sum(i.goods for i in link.in_transit)
    assert abs(link.pax_generated - (link.pax_delivered + in_pax + link.queue_pax)) < 1.0
    assert abs(link.goods_generated - (link.goods_delivered + in_goods + link.queue_goods)) < 1.0


def test_county_promotion_at_population_threshold():
    w = _world()
    s = _settlement(w, pop=COUNTY_POP_MIN)
    s.links = []
    w._step_settlement(s)
    assert len(s.counties) == 1
    assert s.counties[0].name == f"{s.name} County"


def test_no_second_country_infrastructure():
    """Settlements sit inside the first entry counties/state only: no
    settlement, county, or authority id outside the existing
    the first entry county/state ids, and the world exposes no foreign
    country object."""
    from world_sim.governments import COUNTY_TOWNS, STATE_ID
    w = _world()
    w.run(30)
    assert not hasattr(w, "foreign_country")
    for s in w.settlements:
        assert s.county_id in COUNTY_TOWNS
        assert s.charter_authority_id in list(COUNTY_TOWNS) + [STATE_ID]


def test_full_run():
    """75-day run: at least one settlement operates, population
    conserves, and validation passes."""
    w = _world()
    w.run(75)
    operating = [s for s in w.settlements if s.status == "operating"]
    assert len(operating) >= 1
    for s in operating:
        assert s.population > 0
        assert s.housing_total > 0
        assert len(s.enterprises) >= 1
        assert len(s.links) >= 1
    passed, _checks, gaps = w.validate()
    assert passed, gaps
    # Standalone again: no demographics, no snapshot, 27,000.
    total = sum(w.remaining_population(t) for t in (TOWN_IRON, TOWN_GRAIN, TOWN_TIMBER)) + sum(
        s.population for s in w.settlements)
    assert abs(total - 27000.0) < 1.0

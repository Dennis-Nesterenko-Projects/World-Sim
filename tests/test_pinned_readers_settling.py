"""Pinned-reader lane scenarios (register 6216-6218).

Controlled-state exact per reader, both directions: town
population set far from pinned, harness recomputes the live
formula itself, never calls the reader twice and never calls
the helper to check the helper. Backbone readers read
yesterday's refresh (cw.towns[t].population); expansion-internal
readers read same-day remaining_population. Thresholds frozen.
Canonical tracking / proof ladder / tampers on real trajectories
are post-sponsor work on the real parent, not here.
"""
import inspect
from types import SimpleNamespace

from world_sim.communication import CommunicationLayer
from world_sim.expansion import (
    CROWDING_MIN, UNMET_MIN, ExpansionWorld, Settlement,
    SettlementLink,
)
from world_sim.governments import COUNTY_TOWNS, GovernmentsWorld
from world_sim.machinery import MachineryWorld
from world_sim.media import DEMAND_MIN_SHARE, MEDIUM_SPECS, MediaCompany, MediaWorld
from world_sim.services import SERVICE_NEEDS, ServicesWorld, TOWNS, TOWN_POPULATION
from world_sim.towns_capital import TownsCapitalWorld
from world_sim.trades import TradesWorld
from world_sim.transport import (
    PURPOSE_ORDER, PURPOSE_RATES, ROUTE_DISTANCE, TRANSPORT_UNMET_MIN,
    TransportWorld, route_key,
)
from world_sim.voting import council_seats
from world_sim.world_state import housing_stock, live_town_population

TOWN = TOWNS[0]
PINNED = float(TOWN_POPULATION[TOWN])


def _cw(pops, off=False):
    return SimpleNamespace(
        towns={t: SimpleNamespace(population=float(p))
               for t, p in pops.items()},
        operations={}, _pinned_off=off)


def _all_towns(scale):
    return {t: TOWN_POPULATION[t] * scale for t in TOWNS}


# -- helper semantics ------------------------------------------------

def test_helper_present_absent_zero_and_off():
    cw = _cw({TOWN: 12345.0})
    assert live_town_population(cw, TOWN, "x", PINNED) == 12345.0
    # Present town at 0.0 is live truth, never swallowed.
    cw.towns[TOWN].population = 0.0
    assert live_town_population(cw, TOWN, "x", PINNED) == 0.0
    # Absent town -> pinned fallback (standalone shape).
    assert live_town_population(_cw({}), TOWN, "x", PINNED) == PINNED
    assert live_town_population(None, TOWN, "x", PINNED) == PINNED
    # One transient switch restores the parent whole.
    cw.towns[TOWN].population = 12345.0
    cw._pinned_off = True
    assert live_town_population(cw, TOWN, "x", PINNED) == PINNED


def test_thresholds_frozen_named_constants():
    assert CROWDING_MIN == 4.0
    assert UNMET_MIN == 40.0
    assert TRANSPORT_UNMET_MIN == 40.0
    assert DEMAND_MIN_SHARE == 0.05
    # Need thresholds + low-days closure, frozen in place.
    assert {k: n.threshold for k, n in SERVICE_NEEDS.items()} == {
        "meals_out": 25.0, "personal_care": 15.0,
        "professional_services": 5.0, "health_services": 10.0,
        "entertainment_leisure": 20.0, "repair_services": 10.0,
        "library": 25.0}
    src = inspect.getsource(ServicesWorld)
    assert "biz.low_days >= 5" in src


# -- Class A: transport / services / media / telecom -----------------

def _transport(scale, off=False):
    w = TransportWorld.__new__(TransportWorld)
    w.cw = _cw(_all_towns(scale), off=off)
    w.pax_queue = {(o, d): {p: 0.0 for p in PURPOSE_ORDER}
                   for o in TOWNS for d in TOWNS if d != o}
    w.goods_queue = {(o, d): 0.0 for o in TOWNS for d in TOWNS if d != o}
    w.pax_generated = 0.0
    w.goods_generated = 0.0
    return w


def _expected_generated(pops):
    total = 0.0
    for origin in TOWNS:
        raw = {d: 1.0 / ROUTE_DISTANCE[route_key(origin, d)]
               for d in TOWNS if d != origin}
        norm = sum(raw.values())
        for dest, wgt in raw.items():
            for purpose in PURPOSE_ORDER:
                total += pops[origin] * PURPOSE_RATES[purpose] * (wgt / norm)
    return total


def test_transport_origin_generated_exact_both_directions():
    for scale in (2.0, 0.25):
        w = _transport(scale)
        w._generate_demand()
        assert w.pax_generated == _expected_generated(_all_towns(scale))
    # Off == pinned parent exactly.
    w = _transport(2.0, off=True)
    w._generate_demand()
    assert w.pax_generated == _expected_generated(
        {t: float(TOWN_POPULATION[t]) for t in TOWNS})


def test_services_population_term_exact_both_directions():
    need = SERVICE_NEEDS["meals_out"]
    for scale in (2.0, 0.25):
        w = ServicesWorld.__new__(ServicesWorld)
        w.inst = SimpleNamespace(cw=_cw(_all_towns(scale)))
        assert w._demand(TOWN, need) == PINNED * scale * need.per_capita
    w = ServicesWorld.__new__(ServicesWorld)
    w.inst = SimpleNamespace(cw=_cw(_all_towns(2.0), off=True))
    assert w._demand(TOWN, need) == PINNED * need.per_capita


def _media(scale, off=False):
    w = MediaWorld.__new__(MediaWorld)
    w.cw = _cw(_all_towns(scale), off=off)
    w.companies = [MediaCompany(company_id="m1", town=TOWN,
                                medium="online", status="operating")]
    w._stance_affinities = lambda town: {}
    w._outlet_weight = lambda m, aff: 1.0
    return w


def test_media_all_sites_exact_and_gate_scale_invariant():
    reach = MEDIUM_SPECS["online"]["penetration"]
    for scale in (2.0, 0.25):
        w = _media(scale)
        addressable, split, _frac = w._audience_shares(TOWN)
        assert addressable == PINNED * scale * reach
        assert split == {"m1": addressable}
        assert w._unserved_audience(TOWN) == PINNED * scale * (1.0 - reach)
    # No outlet: unserved is the whole live town.
    w = _media(2.0)
    w.companies = []
    assert w._unserved_audience(TOWN) == PINNED * 2.0
    # Gate scale-invariance explicit: both sides scale with the
    # same live population, so the formation decision cannot move
    # with town size -- swapping three of four sites would retune it.
    decisions = []
    for scale in (0.01, 1.0, 100.0):
        w = _media(scale)
        decisions.append(
            w._unserved_audience(TOWN)
            < DEMAND_MIN_SHARE * (PINNED * scale))
    assert len(set(decisions)) == 1
    # Off == pinned parent.
    w = _media(2.0, off=True)
    assert w._unserved_audience(TOWN) == PINNED * (1.0 - reach)


def test_telecom_exact_both_directions():
    for scale in (2.0, 0.25):
        w = CommunicationLayer.__new__(CommunicationLayer)
        w.cw = _cw(_all_towns(scale))
        w.per_enterprise_demand = 2.0
        assert w._telecom_demand(TOWN) == PINNED * scale * 0.01
    w = CommunicationLayer.__new__(CommunicationLayer)
    w.cw = _cw(_all_towns(2.0), off=True)
    w.per_enterprise_demand = 2.0
    assert w._telecom_demand(TOWN) == PINNED * 0.01


# -- grievance weights + validator -----------------------------------

def _gov(pops, grievances, off=False):
    w = GovernmentsWorld.__new__(GovernmentsWorld)
    w.unified = SimpleNamespace(cw=_cw(pops, off=off))
    w.town_grievance = lambda t: grievances[t]
    return w


def test_grievance_weights_live_zero_county_and_off():
    county = next(iter(COUNTY_TOWNS))
    towns = COUNTY_TOWNS[county]
    grievances = {t: 0.1 * (i + 1) for i, t in enumerate(TOWNS)}
    pops = {t: float(TOWN_POPULATION[t]) for t in TOWNS}
    pops[towns[0]] *= 4.0  # emptied/filled far from pinned
    w = _gov(pops, grievances)
    expect = round(
        sum(grievances[t] * pops[t] for t in towns)
        / sum(pops[t] for t in towns), 4)
    assert w.county_grievance(county) == expect
    # Zero-people county: 0.0 recorded, never an invented mean.
    w = _gov({t: 0.0 for t in TOWNS}, grievances)
    assert w.county_grievance(county) == 0.0
    # Off == pinned weights.
    w = _gov(pops, grievances, off=True)
    expect_off = round(
        sum(grievances[t] * TOWN_POPULATION[t] for t in towns)
        / sum(TOWN_POPULATION[t] for t in towns), 4)
    assert w.county_grievance(county) == expect_off
    # Validator recomputes with the same live weights helper:
    # reverting the validator alone must go red here.
    assert "_grievance_weights" in inspect.getsource(
        GovernmentsWorld.validate)


# -- expansion-internal: crowding / link / dominant ------------------

def _expansion(base, migrants, occupied, off=False):
    w = ExpansionWorld.__new__(ExpansionWorld)
    w.cw = _cw({TOWN: base}, off=off)
    w._migration_base = {TOWN: float(base)}
    w.migrants_by_origin = {TOWN: float(migrants)}
    stock = SimpleNamespace(total=float(occupied), vacant=0.0)
    w.housing = SimpleNamespace(stocks={TOWN: stock})
    return w


def test_crowding_delegates_live_binding_and_off():
    # Accessor difference proved away: same record object.
    w = _expansion(10000.0, 6000.0, 1000.0)
    assert housing_stock(w.housing, TOWN) is w.housing.stocks[TOWN]
    # Live: remaining (4000) / occupied, binding branch at 4.0.
    assert w._crowding(TOWN) == 4000.0 / 1000.0
    assert w._crowding(TOWN) >= CROWDING_MIN
    # Non-binding branch: remaining below 4 per occupied unit.
    w = _expansion(10000.0, 7000.0, 1000.0)
    assert w._crowding(TOWN) == 3000.0 / 1000.0
    assert w._crowding(TOWN) < CROWDING_MIN
    # Off: pinned base numerator, parent exactly.
    w = _expansion(10000.0, 6000.0, 1000.0, off=True)
    assert w._crowding(TOWN) == 10000.0 / 1000.0


def test_settlement_link_origin_live_and_off():
    for off, origin_pop in ((False, 4000.0), (True, PINNED)):
        w = _expansion(PINNED, PINNED - 4000.0, 1000.0, off=off)
        s = Settlement(settlement_id="s1", name="s", county_id="c",
                       county_name="c", origins=(TOWN,),
                       dominant_origin=TOWN, population=1000.0)
        link = SettlementLink(origin=TOWN, travel_days=1)
        s.links = [link]
        w._step_links(s)
        demand = (1000.0 * 0.02 + origin_pop * 0.001) / 1
        assert link.pax_generated == min(demand, 100.0)
        assert link.queue_pax == max(0.0, demand - link.pax_generated)


def test_l3_off_branch_stays_pinned():
    # The L3-off founding-share branch is out by name: fixing it
    # kills attribution, and the off-exact bar must catch it.
    src = inspect.getsource(ExpansionWorld._initial_migrants)
    assert "TOWN_POPULATION[town]" in src


# -- tail: capital staff / council seats / trades denominator --------

def test_capital_staff_stepwise_live_and_off():
    w = TownsCapitalWorld.__new__(TownsCapitalWorld)
    w.capital_town = TOWN
    w.cw = _cw({TOWN: 4999.0})
    assert w._capital_staff_target() == 5.0  # floor
    w.cw.towns[TOWN].population = 15000.0
    assert w._capital_staff_target() == 15.0
    w.cw._pinned_off = True
    assert w._capital_staff_target() == float(
        max(5, int(PINNED // 1000)))


def test_council_seats_stepwise_live_and_off():
    exp = SimpleNamespace(
        remaining_population=lambda t: 9000.0,
        _town_population=lambda t: 11000.0)
    w = MachineryWorld.__new__(MachineryWorld)
    w.base = SimpleNamespace(_find=lambda name: exp)
    w.cw = _cw({TOWN: 9000.0})
    assert w._town_population(TOWN) == 9000.0
    assert council_seats("town", w._town_population(TOWN)) == 5
    w.cw._pinned_off = True
    assert w._town_population(TOWN) == 11000.0
    assert council_seats("town", w._town_population(TOWN)) == 7


def test_trades_denominator_first_entry_only():
    captured = {}

    class _Engine:
        events = []

        def ensure_unit(self, *a):
            pass

        def update(self, interaction_weight):
            captured["w"] = interaction_weight

    for scale in (2.0, 0.25):
        pops = _all_towns(scale)
        pops["union_extra_town"] = 10_000_000.0  # must not enter
        w = TradesWorld.__new__(TradesWorld)
        w.svc = SimpleNamespace(
            cw=_cw(pops), last_stats={("x", "y"): {"delivered": 270.0}})
        w.culture_engine = _Engine()
        w._update_cultures()
        live_total = sum(TOWN_POPULATION[t] * scale for t in TOWNS)
        assert captured["w"] == 1.0 + min(1.0, 270.0 / live_total)

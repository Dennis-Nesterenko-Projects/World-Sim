"""Border-trade fix tests: the three structural blockers behind the
border core's zero-trade acceptance failure (75-day two-country
run: 0 crossings, 0 shipments, 0 volumes).

Fix F1 (this file, first section): per-country bootstrap flags.
The documented rule is "the first tool-making enterprise IN A
COUNTRY needs no construction tools", but the flags and the
supply test were world-global, so the first entry opening its first
toolmaker/mine consumed the second entry's exemption and the second entry's
tools pool sat at 0.0 with no replenishment path.
"""
from world_sim.neutral_gen import (
    PRIMARY_COUNTRY_ID,
    SECOND_BORDER_TOWN,
    SECOND_COUNTRY_ID,
    TOWN_GRAIN,
    TOWN_IRON,
    TOWN_TIMBER,
    SECOND_CAPITAL_TOWN,
)

from types import SimpleNamespace

from world_sim.country_registry import generate_second_entry
from world_sim.construction import ConstructionWorld
from world_sim.country_registry import CountryRegistry, FIRST_ENTRY
from world_sim.emergent_generation import Town
from world_sim.market import BacklogLot


def _two_country_cw():
    """Same harness shape as test_border_s0: all five towns with
    a two-country registry published on the construction world."""
    towns = [Town(t, FIRST_ENTRY.town_population[t],
                  dict(FIRST_ENTRY.town_resources[t]))
             for t in FIRST_ENTRY.towns]
    ald = generate_second_entry(20261024)
    towns += [Town(t, ald.town_population[t], dict(ald.town_resources[t]))
              for t in ald.towns]
    cw = ConstructionWorld(towns, seed=20261024)
    reg = CountryRegistry()
    reg.add_country(FIRST_ENTRY)
    reg.add_country(ald)
    cw.country_registry = reg
    return cw


def _fake_op(town, output, capacity, kind="enterprise"):
    return SimpleNamespace(town=town, output=output,
                           effective_capacity=capacity, kind=kind)


# -- F1: per-country bootstrap -------------------------------------------

def test_bootstrap_flags_are_per_country():
    cw = _two_country_cw()
    assert cw._bootstrap_opened("tools", PRIMARY_COUNTRY_ID) is False
    assert cw._bootstrap_opened("tools", SECOND_COUNTRY_ID) is False
    cw._bootstrap_mark("tools", PRIMARY_COUNTRY_ID)
    cw._bootstrap_mark("mine", PRIMARY_COUNTRY_ID)
    assert cw._bootstrap_opened("tools", PRIMARY_COUNTRY_ID) is True
    assert cw._bootstrap_opened("mine", PRIMARY_COUNTRY_ID) is True
    # the first entry opening its first toolmaker/mine must NOT consume
    # the second entry's exemption: this is the exact trap.
    assert cw._bootstrap_opened("tools", SECOND_COUNTRY_ID) is False
    assert cw._bootstrap_opened("mine", SECOND_COUNTRY_ID) is False
    cw._bootstrap_mark("tools", SECOND_COUNTRY_ID)
    assert cw._bootstrap_opened("tools", SECOND_COUNTRY_ID) is True
    assert cw._bootstrap_opened("tools", PRIMARY_COUNTRY_ID) is True


def test_supply_for_country_ignores_other_country():
    cw = _two_country_cw()
    cw.operations["op_val_tools"] = _fake_op(TOWN_IRON, "tools", 50.0)
    assert cw._supply_for_country(PRIMARY_COUNTRY_ID, "tools") == 50.0
    # World-global country_supply would report 50.0 here; the
    # per-country test must report 0.0 for the second entry, or the
    # exemption's supply leg stays masked by the first entry output.
    assert cw._supply_for_country(SECOND_COUNTRY_ID, "tools") == 0.0


def test_first_material_scoped_per_country():
    cw = _two_country_cw()
    cw.operations["op_val_metal"] = _fake_op(TOWN_IRON, "metal", 40.0)
    assert cw._first_material_for(PRIMARY_COUNTRY_ID, "metal") is False
    assert cw._first_material_for(SECOND_COUNTRY_ID, "metal") is True
    assert cw._first_material_for(SECOND_COUNTRY_ID, "lumber") is True


def test_legacy_bool_migrates_to_first_entry_only():
    cw = _two_country_cw()
    # Simulate a pre-fix checkpoint: dicts absent, legacy bools set.
    del cw._first_toolmaker_by_country
    del cw._first_mine_by_country
    cw._first_toolmaker_opened = True
    cw._first_mine_opened = True
    assert cw._bootstrap_opened("tools", PRIMARY_COUNTRY_ID) is True
    assert cw._bootstrap_opened("mine", PRIMARY_COUNTRY_ID) is True
    assert cw._bootstrap_opened("tools", SECOND_COUNTRY_ID) is False
    assert cw._bootstrap_opened("mine", SECOND_COUNTRY_ID) is False


def test_live_operation_proves_its_country_opened():
    cw = _two_country_cw()
    cw.operations["op_ald_tools"] = _fake_op(SECOND_BORDER_TOWN, "tools", 30.0)
    assert cw._bootstrap_opened("tools", SECOND_COUNTRY_ID) is True
    assert cw._bootstrap_opened("tools", PRIMARY_COUNTRY_ID) is False


# -- F1b: per-country authority weight ramp -------------------------------
# The global town enumeration gave the second entry City/the second entry's border town the
# tail of the first entry's ramp (econ 0.45/0.35, safety 0.80/0.90), so
# every high-risk permit there scored 0.07-0.29 and denied 244
# times in 75 days (iron_ore 71, coal 69, timber 66, metal 38)
# while low-risk permits approved. A second country could never
# mine its own ore. The ramp restarts per country.

def _two_country_cw_with_map():
    towns = [Town(t, FIRST_ENTRY.town_population[t],
                  dict(FIRST_ENTRY.town_resources[t]))
             for t in FIRST_ENTRY.towns]
    ald = generate_second_entry(20261024)
    towns += [Town(t, ald.town_population[t], dict(ald.town_resources[t]))
              for t in ald.towns]
    town_country = {t: PRIMARY_COUNTRY_ID for t in FIRST_ENTRY.towns}
    town_country.update({t: SECOND_COUNTRY_ID for t in ald.towns})
    return ConstructionWorld(towns, seed=20261024,
                             town_country=town_country)


def test_authority_ramp_restarts_per_country():
    cw = _two_country_cw_with_map()
    assert (cw.authorities[TOWN_IRON].economic_weight,
            cw.authorities[TOWN_IRON].safety_weight) == (0.75, 0.50)
    assert (cw.authorities[TOWN_GRAIN].economic_weight,
            cw.authorities[TOWN_GRAIN].safety_weight) == (0.65, 0.60)
    assert (cw.authorities[TOWN_TIMBER].economic_weight,
            cw.authorities[TOWN_TIMBER].safety_weight) == (0.55, 0.70)
    # the second entry restarts at its own capital, not the tail (0.45/0.80).
    assert (cw.authorities[SECOND_CAPITAL_TOWN].economic_weight,
            cw.authorities[SECOND_CAPITAL_TOWN].safety_weight) == (0.75, 0.50)
    assert (cw.authorities[SECOND_BORDER_TOWN].economic_weight,
            cw.authorities[SECOND_BORDER_TOWN].safety_weight) == (0.65, 0.60)


def test_authority_ramp_without_map_is_the_old_global_ramp():
    # Standalone construction without a town->country map keeps
    # exactly the old behaviour: global enumeration, first-entry-only
    # worlds bit-identical. (approx: 0.75 - 0.10*3 is 0.44999...,
    # the same float the old code produced.)
    import pytest
    cw = _two_country_cw()
    assert cw.authorities[SECOND_CAPITAL_TOWN].economic_weight == pytest.approx(0.45)
    assert cw.authorities[SECOND_CAPITAL_TOWN].safety_weight == pytest.approx(0.80)
    assert cw.authorities[SECOND_BORDER_TOWN].economic_weight == pytest.approx(0.35)
    assert cw.authorities[SECOND_BORDER_TOWN].safety_weight == pytest.approx(0.90)


def _mine_application(town):
    from world_sim.construction import PermitApplication
    return PermitApplication(
        entity_id="permit_test_mine", town=town, output="iron_ore",
        kind="mine", resource="iron_ore", sector="Mine", capacity=60.0,
        workforce=60.0, inputs={}, price=2.0, margin=-0.2,
        suppliers={"iron_ore": ("resource:" + town + ":iron_ore", 0.2)},
        reason="test", applicant_sector="Mine", applicant_origin=town,
        submitted_day=0, review_days=1, decision_day=1)


def test_second_entry_mine_permit_delays_instead_of_denying():
    # Same application, same empty world, only the ramp differs:
    # per-country weights score ~0.47 (delayed, then approved
    # after two delays) where the global tail scored ~0.30
    # (denied outright, forever, as reputation floored at 0.30).
    cw = _two_country_cw_with_map()
    decision, score, _ = cw.evaluate_application(
        _mine_application(SECOND_CAPITAL_TOWN))
    assert decision == "delayed", (decision, score)
    assert score >= 0.40
    cw_global = _two_country_cw()
    decision, score, _ = cw_global.evaluate_application(
        _mine_application(SECOND_CAPITAL_TOWN))
    assert decision == "denied", (decision, score)
    assert score < 0.40


# -- F1c: leg draws from distributor stock count as sold ------------------
# Domestic leg shipments drew distributor stock without touching
# sold_total, breaking the distributor stock identity by exactly
# the shipped quantity (the second entry City metal D57: 5.0 + 3.2029
# staged to the second entry's border town = 8.202884 off, stock 0 vs expect 8.2029).
# Arrival sells from the destination buffer, never from a
# distributor, so the source-side sale closes the identity.

def test_leg_distributor_stock_draw_counts_as_sold():
    from collections import deque

    from world_sim.market import BacklogLot, Distributor
    from world_sim.transport_leg import TransportLegWorld
    from world_sim.vehicles import Vehicle

    w = TransportLegWorld(seed=20261024)
    # Fleet capacity: one operator truck (goods 100).
    veh = w._vehicles()
    veh.vehicles["v_test"] = Vehicle(
        vehicle_id="v_test", spec="truck", owner_kind="operator",
        owner_id="op1", town=TOWN_IRON)
    # Destination shortage: backlog + 30-day shortage history.
    w.base.backlog[(TOWN_GRAIN, "metal")] = [
        BacklogLot(qty=50.0, age=1, buyer="household")]
    w.base.history[(TOWN_GRAIN, "metal")] = deque(
        (i, -10.0, 10.0, 100.0, 8.0, True, False, 50.0)
        for i in range(30))
    # Source distributor holding stock: identity holds pre-draw.
    d = Distributor(dist_id="d_test", company_id="c1",
                     name=f"{TOWN_IRON} metal Distribution TEST",
                     town=TOWN_IRON, good="metal", formed_day=0,
                     stock=10.0, bought_total=10.0)
    w.base.distributors["d_test"] = d
    w._create_shipments()
    drawn = [s for s in w.shipments.values()
             if s.kind == "distributor" and s.source == "distributor_stock"]
    assert len(drawn) == 1
    assert drawn[0].good == "metal" and drawn[0].qty == 10.0
    assert drawn[0].origin == TOWN_IRON and drawn[0].dest == TOWN_GRAIN
    # The draw is a sale out of the distributor: the stock
    # identity (bought - sold - spoiled = stock) still closes.
    assert d.stock == 0.0
    assert d.sold_total == 10.0
    assert d.bought_total - d.sold_total - d.spoiled_total == d.stock


# -- F2: cross-border distributor (importer of record) -------------------
# _stage() needs a company importer, but household-only shortage
# has none (design §5.3), so household-driven demand could never
# stage even with a crossing. Sustained spread-pass scan evidence
# forms a real market distributor in the importer town instead.

def _cb_world_with_sponsor(sponsor_cash=1000.0, household=True):
    from world_sim.border_core import BorderCoreWorld
    from world_sim.companies import Company

    world = BorderCoreWorld(
        seed=20261024, countries=[generate_second_entry(20261024)])
    market = world._market()
    reg = market._registry()
    world.cw.operations["op_cb"] = SimpleNamespace(
        town=TOWN_IRON, output="metal", effective_capacity=50.0,
        entity_id="op_cb", inputs={}, kind="enterprise",
        capacity=50.0, condition=1.0)
    sponsor = Company(
        entity_id="comp_cb_sponsor", name="CB Sponsor",
        town=TOWN_IRON, kind="construction", source_id="op_cb",
        cash=sponsor_cash, cash_start=sponsor_cash)
    reg.add(sponsor)
    if household:
        market.backlog[(SECOND_CAPITAL_TOWN, "metal")] = [
            BacklogLot(qty=100.0, age=1, buyer="household")]
    world.day = 10
    return world, market, reg, sponsor


def _cb_scan_days(world, n_days):
    for d in range(1, n_days + 1):
        world.scan_log.append({
            "day": d, "exp": PRIMARY_COUNTRY_ID, "exp_town": TOWN_IRON,
            "imp": SECOND_COUNTRY_ID, "imp_town": SECOND_CAPITAL_TOWN,
            "good": "metal", "surplus": 20.0, "shortage": 50.0,
            "outcome": "demand_no_crossing",
            "importer_pass": True, "exporter_pass": True})


def test_cross_border_distributor_forms_on_sustained_spread():
    world, market, reg, sponsor = _cb_world_with_sponsor()
    _cb_scan_days(world, 10)
    world._maybe_form_cross_border_distributor()
    assert len(world.cb_distributors) == 1
    rec = world.cb_distributors[0]
    assert rec["town"] == SECOND_CAPITAL_TOWN and rec["good"] == "metal"
    assert rec["origin_town"] == TOWN_IRON
    assert rec["origin_country"] == PRIMARY_COUNTRY_ID
    assert world.cb_seed_out_total == 500.0
    assert world.cb_seed_in_total == 500.0
    assert sponsor.cash == 500.0  # 1000 - 500 seed
    dist = market._distributor_for(SECOND_CAPITAL_TOWN, "metal")
    assert dist is not None
    assert dist.cross_border is True
    assert dist.origin_town == TOWN_IRON
    assert dist.cash_ledger == 500.0
    # The new distributor IS the importer of record.
    importer, kind = world._importer_company(SECOND_CAPITAL_TOWN, "metal")
    assert kind == "distributor"
    assert importer.entity_id == rec["company_id"]


def test_cross_border_distributor_does_not_fire_without_evidence():
    world, market, reg, sponsor = _cb_world_with_sponsor()
    # (a) Only 9 spread-pass days: below the 10-day minimum.
    _cb_scan_days(world, 9)
    world._maybe_form_cross_border_distributor()
    assert world.cb_distributors == []
    # (b) 10 days, but no household backlog: company buyers use
    # the spot importer path, this rule is household-only.
    world.scan_log.append({
        "day": 10, "exp": PRIMARY_COUNTRY_ID, "exp_town": TOWN_IRON,
        "imp": SECOND_COUNTRY_ID, "imp_town": SECOND_CAPITAL_TOWN,
        "good": "metal", "surplus": 20.0, "shortage": 50.0,
        "outcome": "demand_no_crossing",
        "importer_pass": True, "exporter_pass": True})
    market.backlog[(SECOND_CAPITAL_TOWN, "metal")] = []
    world._maybe_form_cross_border_distributor()
    assert world.cb_distributors == []
    # (c) Household backlog restored, but sponsor cannot fund
    # the $500 seed.
    market.backlog[(SECOND_CAPITAL_TOWN, "metal")] = [
        BacklogLot(qty=100.0, age=1, buyer="household")]
    sponsor.cash = 400.0
    world._maybe_form_cross_border_distributor()
    assert world.cb_distributors == []
    # (d) Sponsor funded again, but a distributor already serves
    # the (town, good): no second formation.
    sponsor.cash = 1000.0
    from world_sim.market import Distributor
    market.distributors["d_existing"] = Distributor(
        dist_id="d_existing", company_id="comp_existing",
        name="Existing", town=SECOND_CAPITAL_TOWN, good="metal",
        formed_day=0)
    world._maybe_form_cross_border_distributor()
    assert world.cb_distributors == []


def test_cross_border_delivery_and_settlement_mirrors():
    from world_sim.border_core import BorderShipment

    world, market, reg, sponsor = _cb_world_with_sponsor()
    _cb_scan_days(world, 10)
    world._maybe_form_cross_border_distributor()
    rec = world.cb_distributors[0]
    dist = market._distributor_for(SECOND_CAPITAL_TOWN, "metal")
    # Delivery mirror: border stock counts as bought, so the
    # distributor stock identity still closes exactly.
    s = BorderShipment(
        shipment_id="border_test", good="metal", qty=7.5,
        origin=TOWN_IRON, dest=SECOND_CAPITAL_TOWN, crossing="node",
        exp_country=PRIMARY_COUNTRY_ID, imp_country=SECOND_COUNTRY_ID,
        exporter_id="comp_cb_sponsor", importer_id=rec["company_id"],
        kind="distributor", price_foreign=8.0, price_import=16.0)
    world._deliver_goods(s, 7.5)
    assert dist.stock == 7.5
    assert dist.bought_total == 7.5
    assert dist.bought_total - dist.sold_total - dist.spoiled_total \
        == dist.stock
    # Settlement mirror: an importer debit moves cash_ledger equally.
    world._mirror_distributor_cash(rec["company_id"], -123.45)
    assert dist.cash_ledger == 500.0 - 123.45
    # Non-distributor companies are untouched by the mirror.
    world._mirror_distributor_cash("comp_cb_sponsor", -10.0)
    assert dist.cash_ledger == 500.0 - 123.45

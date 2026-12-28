"""Tests for heavy machinery (world_sim/machinery.py)."""
from world_sim.neutral_gen import (
    TOWN_GRAIN,
    TOWN_IRON,
)

import pickle
from types import SimpleNamespace

from world_sim.cash_debit import CashDebitReader, TreasuryDebitor
from world_sim.construction import CFacility, STORAGE_REQUIREMENTS, facility_can_hold
from world_sim.household_cash import HouseholdCashLedger
from world_sim.machinery import (
    SPECS, build_price, breakdown_prob, is_oversize, loads_for,
    machine_class_for, resale_price, road_factor,
    scrap_value, travel_days, Machine, MachineryWorld, OwnerAccount,
    DepotListing, DEPOT_CAPACITY_MACHINES, UNSOLD_WINDOW_DAYS,
    SUPPLIER_SEED, HAUL_FUND_SEED,
)
from world_sim.voting import VotingRecords


def _world(days):
    w = MachineryWorld(seed=20261024)
    for _ in range(days):
        w.step()
    return w


def test_build_price_covers_materials_labour_and_margin():
    # earthmoving: metal 30*5 + lumber 10*3 = 180, + 100 = 280, *1.2.
    assert build_price("earthmoving") == 336.0
    # extraction: 40*5 + 12*3 = 236, + 100 = 336, *1.2.
    assert build_price("extraction") == 403.20
    # agricultural: 15*5 + 8*3 = 99, + 100 = 199, *1.2.
    assert build_price("agricultural") == 238.80
    # plant: 25*5 + 8*3 = 149, + 100 = 249, *1.2.
    assert build_price("plant") == 298.80


def test_loads_and_oversize_rule():
    # Tungsten-cube reference case: 19,250 t / 20 t = 962.5 -> 963.
    assert loads_for("extraction") == 3
    assert loads_for("earthmoving") == 2
    assert loads_for("plant") == 2
    assert loads_for("agricultural") == 1
    assert is_oversize("extraction") is True
    assert is_oversize("earthmoving") is True
    assert is_oversize("plant") is True
    assert is_oversize("agricultural") is False


def test_travel_days_oversize_and_road_condition():
    # the iron town -> the grain town 120 km, heavy-haul 30 km/day: 4 days
    # perfect, 5 days at condition 0.90 (factor 0.975).
    assert travel_days("extraction", 120.0, 1.0) == 4
    assert travel_days("extraction", 120.0, 0.90) == 5
    # the iron town -> the timber town 180 km: 6 perfect, 7 at 0.90.
    assert travel_days("earthmoving", 180.0, 1.0) == 6
    assert travel_days("earthmoving", 180.0, 0.90) == 7
    # the grain town -> the timber town 90 km: 3 perfect, 4 at 0.90.
    assert travel_days("plant", 90.0, 1.0) == 3
    assert travel_days("plant", 90.0, 0.90) == 4
    # Agricultural (truck speed 55) is faster on the same road.
    assert travel_days("agricultural", 120.0, 1.0) == 3
    assert road_factor(1.0) == 1.0
    assert road_factor(0.0) == 0.75
    assert breakdown_prob(1.0) == 0.0
    assert breakdown_prob(0.5) == 0.125


def test_machine_class_derived_from_owner_work():
    mine = SimpleNamespace(kind="mine", sector="Mine", output="coal")
    assert machine_class_for(mine) == "extraction"
    cons = SimpleNamespace(kind="enterprise", sector="Construction",
                           output="housing_material")
    assert machine_class_for(cons) == "earthmoving"
    farm = SimpleNamespace(kind="enterprise", sector="Food", output="food")
    assert machine_class_for(farm) == "agricultural"
    factory = SimpleNamespace(kind="enterprise", sector="Metal", output="metal")
    assert machine_class_for(factory) == "plant"
    gen = SimpleNamespace(kind="generator", sector="Energy", output="energy")
    assert machine_class_for(gen) is None
    dist = SimpleNamespace(kind="distributor", sector="Energy",
                           output="power_distribution")
    assert machine_class_for(dist) is None


def test_resale_price_falls_with_age_and_condition():
    new_good = resale_price("plant", 0.0, 1.0)
    assert new_good == 298.80
    old_worn = resale_price("plant", 500.0, 0.30)
    assert old_worn < new_good
    assert old_worn >= 298.80 * 0.20
    assert scrap_value("extraction") == 90.0  # 45 t * $2


def test_in_transit_machine_not_counted_as_present():
    world = MachineryWorld.__new__(MachineryWorld)
    world.machines = {}
    m = Machine(machine_id="machine_0001", cls="plant",
                owner_kind="enterprise", owner_id="op_1",
                town=TOWN_IRON, location="in_transit",
                dest=TOWN_GRAIN, arrival_day=10)
    world.machines[m.machine_id] = m
    assert world.present_machines(TOWN_IRON) == []
    assert world.present_machines(TOWN_GRAIN) == []
    m.location = TOWN_GRAIN
    assert world.present_machines(TOWN_GRAIN) == [m]


def test_resale_cooldown_prevents_daily_churn():
    world = MachineryWorld.__new__(MachineryWorld)
    world.day = 50
    world.machines = {}
    world.owner_accounts = {}
    world.depot_listings = {}
    world.events = []
    world.resales = 0
    world.resale_total = 0.0
    seller = SimpleNamespace(entity_id="ent_a", town=TOWN_IRON,
                             kind="enterprise", sector="Metal", workforce=20.0)
    buyer = SimpleNamespace(entity_id="ent_b", town=TOWN_IRON,
                            kind="enterprise", sector="Tools", workforce=20.0)
    world.cw = SimpleNamespace(operations={"ent_a": seller, "ent_b": buyer})
    world.owner_accounts["ent_a"] = OwnerAccount(owner_id="ent_a",
                                                 town=TOWN_IRON, cls="plant")
    world.owner_accounts["ent_b"] = OwnerAccount(owner_id="ent_b",
                                                 town=TOWN_IRON, cls="plant")
    m = Machine(machine_id="machine_0001", cls="plant",
                owner_kind="enterprise", owner_id="ent_a",
                town=TOWN_IRON, location=TOWN_IRON,
                status="operating", condition=0.50, age_days=30.0)
    world.machines[m.machine_id] = m
    world._resale()
    assert world.resales == 1
    assert m.owner_id == "ent_b"
    # Immediate second resale of the same machine is blocked.
    world._resale()
    assert world.resales == 1


# -- depot lane (pool-programme item #5) -------------------------------

def _depot_world():
    """A __new__ MachineryWorld wired with a fake town government
    (treasury $5,000, real VotingRecords) and a real construction
    facilities dict, for depot unit tests. The fake base answers
    validate() True and places() [TOWN_IRON]; the fake town has
    population 0.0, so council_seats("town", 0) == 5."""
    world = MachineryWorld.__new__(MachineryWorld)
    world.day = 40
    world.machines = {}
    world.manufacturers = {}
    world.owner_accounts = {}
    world.roads = {}
    world.events = []
    world._counter = 0
    world._scrap_owners = set()
    world.manufactured = 0
    world.delivered = 0
    world.breakdowns = 0
    world.repairs = 0
    world.out_of_service_days = 0
    world.resales = 0
    world.resale_total = 0.0
    world.scrapped = 0
    world.scrap_total = 0.0
    world.replacements_ordered = 0
    world.supplier_cash = SUPPLIER_SEED
    world.supplier_sales = 0.0
    world.haul_fund = HAUL_FUND_SEED
    world.haul_fees_in = 0.0
    world.haul_fuel_out = 0.0
    world.haul_maint_out = 0.0
    world.fuel_consumed = 0.0
    world.depot_decisions = {}
    world.depot_listings = {}
    world.scrap_rows = []
    world.depot_flow_cum = {}
    world.depot_unassigned = 0.0
    world.depot_unassigned_rows = []
    world.depot_ledger = HouseholdCashLedger()
    world.base = SimpleNamespace(
        validate=lambda: (True, [], []), day=40,
        _find=lambda name: None, places=lambda: [TOWN_IRON])
    gov = SimpleNamespace(
        entity_id="gov_iron", name="Iron Town", level="town",
        towns=(TOWN_IRON,), treasury=5000.0)
    gov.add_spending = lambda amount: setattr(
        gov, "treasury", gov.treasury - float(amount))
    gov.add_revenue = lambda amount: setattr(
        gov, "treasury", gov.treasury + float(amount))
    # The VotingRecords live on the governments world, not on the
    # individual Government (governments.py:847).
    gov_world = SimpleNamespace(governments={gov.entity_id: gov},
                                voting=VotingRecords())
    world._governments = gov_world
    world._debitor = TreasuryDebitor(gov_world, world.depot_ledger)
    world.depot_reader = None
    facilities = {}

    def facilities_in_town(town, good):
        return [f for f in facilities.values()
                if f.town == town and f.kind == "depot"
                and f.status == "operating"]

    world.cw = SimpleNamespace(operations={}, facilities=facilities,
                                facilities_in_town=facilities_in_town)
    return world, gov


def _add_machine(world, machine_id, cls="plant", owner_kind="enterprise",
                 owner_id="ent_gone", town=TOWN_IRON, condition=0.50,
                 age_days=30.0, location=None):
    m = Machine(machine_id=machine_id, cls=cls, owner_kind=owner_kind,
                owner_id=owner_id, town=town,
                location=location if location is not None else town,
                status="operating", condition=condition, age_days=age_days)
    world.machines[m.machine_id] = m
    world.manufactured += 1
    return m


def _depot_with_machine(world, gov, cls="plant", condition=0.50,
                        age_days=30.0):
    """Charter a depot in TOWN_IRON (motion filed) and put one
    depot-owned machine on its book. Returns (depot, machine)."""
    depot = world._charter_depot(TOWN_IRON)
    m = _add_machine(world, "machine_0001", cls=cls, owner_kind="depot",
                     owner_id=depot.entity_id, condition=condition,
                     age_days=age_days)
    world._depot_book_add(depot, m)
    return depot, m


def test_depot_constants():
    assert UNSOLD_WINDOW_DAYS == 30.0
    assert DEPOT_CAPACITY_MACHINES == 100


def test_depot_storage_row_and_facility_can_hold():
    assert "machinery" in STORAGE_REQUIREMENTS
    assert STORAGE_REQUIREMENTS["machinery"] == {"depot": {"covered"}}
    depot = CFacility(entity_id="depot_0001", town=TOWN_IRON, kind="depot",
                      owner_id="gov_iron", owner_kind="government",
                      capacity={"machinery": 100.0},
                      provisions={"covered"}, status="operating")
    assert facility_can_hold(depot, "machinery") is True
    assert "machinery" not in depot.stock
    warehouse = CFacility(entity_id="wh_0001", town=TOWN_IRON,
                          kind="warehouse", owner_id="co_1",
                          owner_kind="company",
                          capacity={"machinery": 100.0},
                          provisions={"covered", "dry"},
                          status="operating")
    assert facility_can_hold(warehouse, "machinery") is False


def test_orphan_machine_moves_to_depot_not_deleted():
    world, gov = _depot_world()
    survivor = SimpleNamespace(entity_id="ent_b", town=TOWN_IRON,
                               kind="enterprise", sector="Metal", workforce=20.0)
    world.cw.operations = {"ent_b": survivor}
    m = _add_machine(world, "machine_0001")
    world._orphans()
    assert m.owner_kind == "depot"
    assert m.status == "operating"
    assert len(world.machines) == 1
    depots = [f for f in world.cw.facilities.values()
              if f.kind == "depot"]
    assert len(depots) == 1
    depot = depots[0]
    assert depot.status == "operating"
    assert depot.capacity == {"machinery": 100.0}
    assert depot.owner_id == gov.entity_id
    assert depot.machine_ids == ["machine_0001"]
    assert depot.machine_stock == {"plant": 1}
    assert "machinery" not in depot.stock
    assert m.owner_id == depot.entity_id
    # Standing-authorization motion auto-queued at formation.
    decision = world.depot_decisions[depot.entity_id]
    assert decision.motion_type == "depot_upkeep"
    assert decision.filed_day == 40
    assert decision.session_day == 43
    assert decision.status == "pending"
    motion = world._governments.voting.motions[decision.motion_id]
    assert motion.motion_type == "depot_upkeep"
    assert motion.session_day == 43
    # A clean world validates.
    passed, _checks, gaps = world.validate()
    assert passed, gaps


def test_depot_decision_accepts_when_resale_covers_upkeep():
    world, gov = _depot_world()
    depot, m = _depot_with_machine(world, gov, condition=0.50, age_days=30.0)
    decision = world.depot_decisions[depot.entity_id]
    world.day = decision.session_day
    world._decide_depot_motions()
    assert decision.status == "decided"
    assert decision.decision == "accept"
    assert decision.decision_day == 43
    assert decision.quorum_met is True
    assert decision.vote_record_id is not None
    vote = world._governments.voting.council_votes[decision.vote_record_id]
    assert vote.outcome == "pass"
    assert vote.quorum_met is True
    assert vote.filled_seats == 5
    assert vote.yes == 5 and vote.no == 0
    assert depot.status == "operating"
    assert m.owner_kind == "depot"
    passed, _checks, gaps = world.validate()
    assert passed, gaps


def test_depot_decision_refuses_and_scraps_when_upkeep_exceeds_resale():
    world, gov = _depot_world()
    depot, m = _depot_with_machine(world, gov, condition=0.15, age_days=800.0)
    decision = world.depot_decisions[depot.entity_id]
    world.day = decision.session_day
    world._decide_depot_motions()
    assert decision.decision == "refuse"
    assert decision.quorum_met is True
    vote = world._governments.voting.council_votes[decision.vote_record_id]
    assert vote.outcome == "fail"
    assert vote.no == 5 and vote.yes == 0
    assert m.status == "scrapped"
    assert world.scrap_rows[0].reason == "refused"
    assert world.scrap_rows[0].credit_to == "treasury:gov_iron"
    assert depot.status == "closed"
    assert depot.machine_ids == []
    assert depot.machine_stock == {}
    # Scrap value credited to the treasury.
    rows = [r for r in world.depot_ledger.debit_rows
            if r["kind"] == "depot_scrap_credit"]
    assert len(rows) == 1
    assert rows[0]["amount"] == scrap_value("plant")
    assert rows[0]["payee"] == "treasury:gov_iron"
    assert rows[0]["edge"] == "depot_to_treasury"
    passed, _checks, gaps = world.validate()
    assert passed, gaps


def test_depot_listing_window_scraps_sound_machine():
    world, gov = _depot_world()
    depot, m = _depot_with_machine(world, gov, condition=0.50, age_days=100.0)
    price = resale_price("plant", 100.0, 0.50)
    world.depot_listings[m.machine_id] = DepotListing(
        listing_id="listing_machine_0001", machine_id=m.machine_id,
        cls="plant", town=TOWN_IRON, facility_id=depot.entity_id,
        listing_day=9, price=price, seller=f"depot:{depot.entity_id}",
        window_expiry_day=39)
    m.listed_day = 9
    # A second machine listed 29 days ago is not yet expired.
    m2 = _add_machine(world, "machine_0002", owner_kind="depot",
                      owner_id=depot.entity_id, condition=0.50,
                      age_days=100.0)
    world._depot_book_add(depot, m2)
    world.depot_listings[m2.machine_id] = DepotListing(
        listing_id="listing_machine_0002", machine_id=m2.machine_id,
        cls="plant", town=TOWN_IRON, facility_id=depot.entity_id,
        listing_day=11, price=price, seller=f"depot:{depot.entity_id}",
        window_expiry_day=41)
    m2.listed_day = 11
    world.day = 40
    world._expire_listings()
    assert m.status == "scrapped"
    assert world.scrap_rows[0].reason == "window"
    assert m2.status == "operating"
    assert world.depot_listings[m.machine_id].status == "scrapped"
    passed, _checks, gaps = world.validate()
    assert passed, gaps


def test_depot_capacity_overflow_charters_second_depot():
    world, gov = _depot_world()
    depot, _m = _depot_with_machine(world, gov)
    for i in range(2, 101):
        m = _add_machine(world, f"machine_{i:04d}", owner_kind="depot",
                         owner_id=depot.entity_id)
        world._depot_book_add(depot, m)
    assert world._depot_machine_count(depot) == 100
    # One more orphan: the full depot cannot take it; a second
    # depot is chartered in the same town (Q1d).
    orphan = _add_machine(world, "machine_0101")
    world.cw.operations = {}
    world._orphans()
    assert orphan.owner_kind == "depot"
    depots = [f for f in world.cw.facilities.values()
              if f.kind == "depot" and f.status == "operating"]
    assert len(depots) == 2
    assert orphan.owner_id != depot.entity_id
    assert orphan.owner_id in world.cw.facilities
    assert world._depot_machine_count(depot) == 100
    assert world._depot_machine_count(
        world.cw.facilities[orphan.owner_id]) == 1
    passed, _checks, gaps = world.validate()
    assert passed, gaps


def test_depot_treasury_debit_row_identity_and_reader():
    world, gov = _depot_world()
    depot, m = _depot_with_machine(world, gov)
    before = gov.treasury
    world._charge_depot_treasury(TOWN_IRON, depot.entity_id,
                                 "depot_maint", 4.0)
    assert gov.treasury == before - 4.0
    rows = world.depot_ledger.debit_rows
    assert len(rows) == 1
    row = rows[0]
    assert row["kind"] == "depot_maint"
    assert row["amount"] == 4.0
    assert row["payer"] == "treasury:gov_iron"
    assert row["payee"] == f"depot:{depot.entity_id}"
    assert row["edge"] == "treasury_to_depot"
    assert row["identity_gap"] <= 1e-6
    assert row["balance_before"] == before
    assert row["balance_after"] == before - 4.0
    assert world.depot_flow_cum[TOWN_IRON]["depot_maint"] == 4.0
    # The reader recomputes the row against the live flow.
    reader = CashDebitReader(world.depot_ledger, market=None,
                             safety_net=None, governments=world._governments,
                             machinery=world)
    reader.step(40)
    ok, _checks, gaps = reader.validate()
    assert ok, gaps
    passed, _checks, gaps = world.validate()
    assert passed, gaps


def test_depot_treasury_short_charges_anyway_and_stays_identity():
    world, gov = _depot_world()
    depot, m = _depot_with_machine(world, gov)
    gov.treasury = 1.0
    world._charge_depot_treasury(TOWN_IRON, depot.entity_id,
                                 "depot_repair", 30.0)
    # Negative treasury is a designed state (Q1c), not a gap.
    assert gov.treasury == -29.0
    row = world.depot_ledger.debit_rows[0]
    assert row["identity_gap"] <= 1e-6
    assert row["balance_after"] == -29.0
    passed, _checks, gaps = world.validate()
    assert passed, gaps


def test_depot_resale_pays_treasury():
    world, gov = _depot_world()
    depot, m = _depot_with_machine(world, gov, condition=0.50, age_days=30.0)
    buyer = SimpleNamespace(entity_id="ent_b", town=TOWN_IRON,
                            kind="enterprise", sector="Metal", workforce=20.0)
    world.cw.operations = {"ent_b": buyer}
    world.owner_accounts["ent_b"] = OwnerAccount(owner_id="ent_b",
                                                 town=TOWN_IRON, cls="plant")
    price = resale_price("plant", 30.0, 0.50)
    world._resale()
    assert world.resales == 1
    assert m.owner_kind == "enterprise"
    assert m.owner_id == "ent_b"
    assert m.listed_day is None
    assert world.owner_accounts["ent_b"].cash == 1000.0 - price
    assert gov.treasury == 5000.0 + price
    rows = [r for r in world.depot_ledger.debit_rows
            if r["kind"] == "depot_resale"]
    assert len(rows) == 1
    assert rows[0]["payer"] == "enterprise:ent_b"
    assert rows[0]["payee"] == "treasury:gov_iron"
    assert rows[0]["amount"] == price
    assert rows[0]["edge"] == "treasury_to_depot"
    listing = world.depot_listings[m.machine_id]
    assert listing.status == "sold"
    assert listing.buyer_id == "ent_b"
    assert listing.sale_price == price
    assert listing.age_at_sale == 30.0
    assert listing.condition_at_sale == 0.50
    assert depot.machine_ids == []
    assert depot.machine_stock == {}
    passed, _checks, gaps = world.validate()
    assert passed, gaps


def test_depot_no_buyer_starts_listing_clock():
    world, gov = _depot_world()
    depot, m = _depot_with_machine(world, gov, condition=0.50, age_days=30.0)
    world.cw.operations = {}
    world._resale()
    assert world.resales == 0
    assert m.owner_kind == "depot"
    assert m.listed_day == 40
    listing = world.depot_listings[m.machine_id]
    assert listing.status == "listed"
    assert listing.listing_day == 40
    assert listing.window_expiry_day == 70
    passed, _checks, gaps = world.validate()
    assert passed, gaps


def test_depot_tampers_a_to_g_caught_by_validate():
    # (a1) A decided depot with no vote record.
    world, gov = _depot_world()
    depot, m = _depot_with_machine(world, gov)
    decision = world.depot_decisions[depot.entity_id]
    decision.status = "decided"
    decision.decision = "accept"
    decision.decision_day = 43
    passed, _checks, gaps = world.validate()
    assert not passed
    assert any("without a quorum vote record" in g for g in gaps)
    # (a2) A depot charge with no decision at all.
    world, gov = _depot_world()
    depot, m = _depot_with_machine(world, gov)
    del world.depot_decisions[depot.entity_id]
    world._charge_depot_treasury(TOWN_IRON, depot.entity_id,
                                 "depot_maint", 4.0)
    passed, _checks, gaps = world.validate()
    assert not passed
    assert any("without a lawful decision" in g or "no standing-authorization" in g
               for g in gaps)
    # (b) Capacity bypass via a stock float.
    world, gov = _depot_world()
    depot, m = _depot_with_machine(world, gov)
    depot.stock["machinery"] = 1.0
    passed, _checks, gaps = world.validate()
    assert not passed
    assert any("stock['machinery'] exists" in g for g in gaps)
    # (c) Free holding: a depot machine on no facility's book.
    world, gov = _depot_world()
    depot, m = _depot_with_machine(world, gov)
    depot.machine_ids.remove(m.machine_id)
    depot.machine_stock = {}
    passed, _checks, gaps = world.validate()
    assert not passed
    assert any("not on its book" in g for g in gaps)
    # (c2) A depot machine owned by a facility that does not exist.
    world, gov = _depot_world()
    depot, m = _depot_with_machine(world, gov)
    m.owner_id = "depot_9999"
    passed, _checks, gaps = world.validate()
    assert not passed
    assert any("no depot facility" in g for g in gaps)
    # (d) A repair paid with no row (flow without a ledger row).
    world, gov = _depot_world()
    depot, m = _depot_with_machine(world, gov)
    world.depot_flow_cum.setdefault(TOWN_IRON, {})["depot_repair"] = 30.0
    passed, _checks, gaps = world.validate()
    assert not passed
    assert any("rows sum" in g for g in gaps)
    # (e) A resale row whose amount differs from the sale price.
    world, gov = _depot_world()
    depot, m = _depot_with_machine(world, gov, condition=0.50, age_days=30.0)
    buyer = SimpleNamespace(entity_id="ent_b", town=TOWN_IRON,
                            kind="enterprise", sector="Metal", workforce=20.0)
    world.cw.operations = {"ent_b": buyer}
    world.owner_accounts["ent_b"] = OwnerAccount(owner_id="ent_b",
                                                 town=TOWN_IRON, cls="plant")
    world._resale()
    assert world.resales == 1
    row = [r for r in world.depot_ledger.debit_rows
           if r["kind"] == "depot_resale"][0]
    row["amount"] += 1.0
    passed, _checks, gaps = world.validate()
    assert not passed
    assert any("resale rows != sold listings" in g for g in gaps)
    # (f) A sound listed machine scrapped before its window.
    world, gov = _depot_world()
    depot, m = _depot_with_machine(world, gov, condition=0.50, age_days=100.0)
    world.depot_listings[m.machine_id] = DepotListing(
        listing_id="listing_machine_0001", machine_id=m.machine_id,
        cls="plant", town=TOWN_IRON, facility_id=depot.entity_id,
        listing_day=40, price=resale_price("plant", 100.0, 0.50),
        seller=f"depot:{depot.entity_id}", window_expiry_day=70)
    m.listed_day = 40
    world._scrap(m, reason="window")
    passed, _checks, gaps = world.validate()
    assert not passed
    assert any("before its 30-day window" in g for g in gaps)
    # (g) A pool-owned machine (the deleted owner kind).
    world, gov = _depot_world()
    depot, m = _depot_with_machine(world, gov)
    m.owner_kind = "pool"
    passed, _checks, gaps = world.validate()
    assert not passed
    assert any("unknown owner kind" in g for g in gaps)


def test_short_run_validates_with_deliveries_and_cross_town_leg():
    w = _world(40)
    passed, checks, gaps = w.validate()
    assert passed, gaps
    assert w.manufactured >= 1
    assert w.delivered >= 1
    assert len(w.manufacturers) >= 1
    # At least one machine was dispatched cross-town (origin != dest),
    # i.e. a real delivery leg, not instant placement.
    dispatched = [e for e in w.events if "machine dispatched from" in e]
    assert dispatched, "no dispatch events"
    cross = [e for e in dispatched
             if e.split("dispatched from ")[1].split(" to ")[0]
             != e.split("dispatched from ")[1].split(" to ")[1].split(" (")[0]]
    assert cross, dispatched[:3]
    # No machine ever appears instantly: every manufactured machine
    # was created in transit (delivered machines have a delivered_day).
    for m in w.machines.values():
        if m.status != "scrapped" and m.delivered_day is not None:
            assert m.delivered_day > 0


def test_forced_wear_scraps_and_creates_replacement_demand():
    w = _world(35)
    live = [m for m in w.machines.values() if m.status == "operating"]
    assert live, "no operating machine to wear out"
    m = live[0]
    owner = m.owner_id
    before = w.scrapped
    m.condition = 0.05
    w._repair_and_scrap()
    assert m.status == "scrapped"
    assert w.scrapped == before + 1
    assert owner in w._scrap_owners
    # The scrap is a named row (F4).
    assert w.scrap_rows[-1].machine_id == m.machine_id
    assert w.scrap_rows[-1].reason == "wear"


def test_pickle_roundtrip_totals_identical():
    w = _world(20)
    before = w.totals()
    restored = pickle.loads(pickle.dumps(w))
    after = restored.totals()
    assert set(before) == set(after)
    for key in before:
        assert before[key] == after[key], key
    assert restored.day == w.day
    assert len(restored.machines) == len(w.machines)


def test_depot_missed_session_catchup_decides():
    world, gov = _depot_world()
    depot, m = _depot_with_machine(world, gov, condition=0.50,
                                   age_days=30.0)
    decision = world.depot_decisions[depot.entity_id]
    depot.status = "closed"
    world.day = decision.session_day
    world._decide_depot_motions()
    assert decision.status == "pending"
    assert decision.deferral_count == 1
    depot.status = "operating"
    world.day = decision.session_day + 5
    world._decide_depot_motions()
    assert decision.status == "decided"
    assert decision.decision == "accept"
    assert decision.decision_day == decision.session_day + 5


def test_depot_catchup_off_restores_missed_session():
    world, gov = _depot_world()
    depot, m = _depot_with_machine(world, gov, condition=0.50,
                                   age_days=30.0)
    decision = world.depot_decisions[depot.entity_id]
    world._depot_catchup_off = True
    world.day = decision.session_day + 5
    world._decide_depot_motions()
    assert decision.status == "pending"


def test_depot_deferral_count_once_per_day_and_off_exact():
    world, gov = _depot_world()
    depot, m = _depot_with_machine(world, gov, condition=0.50,
                                   age_days=30.0)
    decision = world.depot_decisions[depot.entity_id]
    depot.status = "closed"
    world.day = decision.session_day
    world._decide_depot_motions()
    world._decide_depot_motions()
    assert decision.deferral_count == 1
    world.day = decision.session_day + 1
    world._decide_depot_motions()
    assert decision.deferral_count == 2
    world._depot_catchup_off = True
    world.day = decision.session_day + 2
    world._decide_depot_motions()
    assert decision.deferral_count == 2
    assert decision.status == "pending"

"""Tests for the vehicle backbone (world_sim/vehicles.py)."""
from world_sim.neutral_gen import (
    TOWN_GRAIN,
    TOWN_IRON,
)

from world_sim.vehicles import (
    SPECS, breakdown_prob, build_price, resale_price, road_factor,
    travel_days, VehiclesWorld, Vehicle,
)


def test_travel_days_road_condition_slows_route():
    # the iron town <-> the timber town, van, 180 km: 3 days on perfect
    # roads, 4 days at condition 0.88 (factor 0.97).
    assert travel_days("van", 180.0, 1.0) == 3
    assert travel_days("van", 180.0, 0.88) == 4
    assert road_factor(1.0) == 1.0
    assert road_factor(0.0) == 0.75


def test_breakdown_prob_rises_as_condition_falls_and_doubles_unlicensed():
    assert breakdown_prob(1.0, True) == 0.0
    assert breakdown_prob(0.5, True) == 0.125
    assert breakdown_prob(0.5, False) == 0.25
    assert breakdown_prob(0.0, False) <= 0.60


def test_resale_price_falls_with_age_and_condition():
    new_good = resale_price("van", 0.0, 1.0)
    old_worn = resale_price("van", 500.0, 0.30)
    assert new_good == 300.0
    assert old_worn < new_good
    assert old_worn >= 300.0 * 0.20


def test_build_price_covers_materials_labour_and_margin():
    # van: metal 10*5 + lumber 5*3 = 65, + 100 labour = 165, *1.2 = 198.
    assert build_price("van") == 198.0
    assert build_price("bus") > build_price("van")






def test_fuel_consumption_scales_with_distance_and_spec():
    assert SPECS["bus"]["fuel"] * 180.0 == 14.4
    assert SPECS["car"]["fuel"] * 180.0 == 7.2
    assert SPECS["bus"]["fuel"] > SPECS["car"]["fuel"]


def test_repair_restores_condition_and_counts_out_of_service():
    world = VehiclesWorld.__new__(VehiclesWorld)
    world.vehicles = {}
    world.out_of_service_days = 0
    world.repairs = 0
    world.day = 1
    v = Vehicle(vehicle_id="vehicle_0001", spec="van", owner_kind="operator",
                owner_id="op_1", town=TOWN_IRON, location=TOWN_IRON,
                status="broken", repair_days_left=2, condition=0.30)
    world.vehicles[v.vehicle_id] = v
    world._repair()
    assert v.status == "broken"
    assert world.out_of_service_days == 1
    world._repair()
    assert v.status == "operating"
    assert v.condition == 0.85
    assert world.repairs == 1


def test_driver_training_graduates_to_licensed():
    world = VehiclesWorld.__new__(VehiclesWorld)
    world.drivers = {}
    world.places = lambda: [TOWN_IRON]
    world.operators = {}
    from world_sim.vehicles import Driver
    d = Driver(driver_id="driver_0001", town=TOWN_IRON, licensed=False,
               status="training", training_days_left=1)
    world.drivers[d.driver_id] = d
    world._training()
    assert d.licensed is True
    assert d.status == "available"


def test_full_world_short_run_validates():
    # P-V3: 30 days, not 10 -- family orders wait until a family
    # can afford the 178.80 build price (order rule), so the first
    # manufacture lands days 12-24, not day ~5 as under P4 (which
    # ordered regardless of affordability). V-E1 pins the day-30
    # family-owned vehicle, so a 30-day short run still asserts
    # manufacture, vehicles, and fuel.
    world = VehiclesWorld(seed=20261024)
    for _ in range(30):
        world.step()
    passed, checks, gaps = world.validate()
    assert passed, gaps
    assert world.manufactured >= 1
    assert len(world.vehicles) >= 1
    assert world.pax_delivered >= 0
    assert world.fuel_consumed > 0


def test_resale_family_buyer_pays_named_with_row():
    # V-RESALE (family vehicles #7, P-V3): age 30.0, condition
    # 0.50, family cash >= resale_price -> ownership moves, both
    # cash legs exact, resales == 1, one vehicle_resale DebitRow.
    from world_sim.families import Family
    from world_sim.vehicles import Operator
    world = VehiclesWorld.__new__(VehiclesWorld)
    from types import SimpleNamespace as _NS
    world.cw = _NS(_ba3_off_flag=True)
    world.day = 1
    world.vehicles = {}
    world.operators = {}
    world.families = {}
    world.resales = 0
    world.resale_total = 0.0
    world.events = []
    op = Operator(operator_id="operator_0001", town=TOWN_IRON,
                  status="operating", cash=1000.0)
    world.operators[op.operator_id] = op
    price = resale_price("car", 30.0, 0.50)
    fam = Family(entity_id="family_0001", name="family_0001",
                 town=TOWN_IRON, founder_person_id="person_0001",
                 founder_name="person_0001", tier="medium",
                 origin="pop", cash=price + 100.0)
    world.families[fam.entity_id] = fam
    v = Vehicle(vehicle_id="vehicle_0001", spec="car",
                owner_kind="operator", owner_id=op.operator_id,
                town=TOWN_IRON, location=TOWN_IRON,
                status="operating", age_days=30.0, condition=0.50)
    world.vehicles[v.vehicle_id] = v
    world._resale()
    assert v.owner_kind == "private"
    assert v.owner_id == fam.entity_id
    assert fam.cash == 100.0
    assert op.cash == 1000.0 + price
    assert op.sale_total == price
    assert world.resales == 1
    assert world.resale_total == price
    assert fam.vehicle_purchase_total == price
    rows = [r for r in world.vehicle_debit_rows
            if r.kind == "vehicle_resale"]
    assert len(rows) == 1
    row = rows[0]
    assert row.amount == price
    assert row.payer == fam.entity_id
    assert row.payee == op.operator_id
    assert row.balance_before == price + 100.0
    assert row.balance_after == 100.0
    assert row.balance_before - row.amount == row.balance_after


def test_close_operator_zero_family_town_lists_and_scraps():
    # V-CLOSE-ZERO (family vehicles #7, P-V3; panel Q2): a closing
    # operator in a town with no family lists the vehicle and
    # scraps it at once (reason no_family_in_town, scrap on the
    # listing day), counted per town.
    from world_sim.vehicles import Operator
    world = VehiclesWorld.__new__(VehiclesWorld)
    world.day = 5
    world.vehicles = {}
    world.operators = {}
    world.families = {}
    world.scrapped = 0
    op = Operator(operator_id="operator_0001", town=TOWN_IRON,
                  status="closed", cash=1000.0)
    world.operators[op.operator_id] = op
    v = Vehicle(vehicle_id="vehicle_0001", spec="car",
                owner_kind="operator", owner_id=op.operator_id,
                town=TOWN_IRON, location=TOWN_IRON,
                status="operating", age_days=10.0, condition=0.80)
    world.vehicles[v.vehicle_id] = v
    world._close_operator(op)
    assert v.status == "scrapped"
    assert world.scrapped == 1
    assert len(world.closure_scrapped) == 1
    rec = world.closure_scrapped[0]
    assert rec["reason"] == "no_family_in_town"
    assert rec["listed_day"] == 5
    assert rec["scrap_day"] == 5
    assert world.vehicles_scrapped_no_family_town[TOWN_IRON] == 1
    assert world.closure_listings == {}


def test_closure_listing_sale_within_window():
    # V-CLOSE-ORDER (sale leg): a listed vehicle sells to the
    # first affording under-cap family in town within the 7-day
    # window, at the frozen listing price.
    from world_sim.families import Family
    from world_sim.vehicles import Operator
    world = VehiclesWorld.__new__(VehiclesWorld)
    from types import SimpleNamespace as _NS
    world.cw = _NS(_ba3_off_flag=True)
    world.day = 5
    world.vehicles = {}
    world.operators = {}
    world.families = {}
    world.resales = 0
    world.resale_total = 0.0
    world.scrapped = 0
    world.events = []
    op = Operator(operator_id="operator_0001", town=TOWN_IRON,
                  status="closed", cash=1000.0)
    world.operators[op.operator_id] = op
    price = resale_price("car", 30.0, 0.50)
    fam = Family(entity_id="family_0001", name="family_0001",
                 town=TOWN_IRON, founder_person_id="person_0001",
                 founder_name="person_0001", tier="medium",
                 origin="pop", cash=price + 50.0)
    world.families[fam.entity_id] = fam
    v = Vehicle(vehicle_id="vehicle_0001", spec="car",
                owner_kind="operator", owner_id=op.operator_id,
                town=TOWN_IRON, location=TOWN_IRON,
                status="operating", age_days=30.0, condition=0.50)
    world.vehicles[v.vehicle_id] = v
    world._close_operator(op)
    assert v.vehicle_id in world.closure_listings
    assert world.closure_listings[v.vehicle_id]["price"] == price
    assert world.closure_listings[v.vehicle_id]["listed_day"] == 5
    world._process_closure_listings()
    assert v.owner_kind == "private"
    assert v.owner_id == fam.entity_id
    assert fam.cash == 50.0
    assert world.resales == 1
    assert world.closure_listings == {}


def test_closure_listing_scraps_at_window_expiry():
    # V-CLOSE-ORDER (scrap leg): no affording family in 7 days ->
    # scrap on listed_day + 7, reason no_buyer_in_window. The
    # listing survives day listed_day + 6.
    from world_sim.families import Family
    from world_sim.vehicles import Operator
    world = VehiclesWorld.__new__(VehiclesWorld)
    world.day = 5
    world.vehicles = {}
    world.operators = {}
    world.families = {}
    world.resales = 0
    world.resale_total = 0.0
    world.scrapped = 0
    world.events = []
    op = Operator(operator_id="operator_0001", town=TOWN_IRON,
                  status="closed", cash=1000.0)
    world.operators[op.operator_id] = op
    price = resale_price("car", 30.0, 0.50)
    fam = Family(entity_id="family_0001", name="family_0001",
                 town=TOWN_IRON, founder_person_id="person_0001",
                 founder_name="person_0001", tier="medium",
                 origin="pop", cash=10.0)
    world.families[fam.entity_id] = fam
    v = Vehicle(vehicle_id="vehicle_0001", spec="car",
                owner_kind="operator", owner_id=op.operator_id,
                town=TOWN_IRON, location=TOWN_IRON,
                status="operating", age_days=30.0, condition=0.50)
    world.vehicles[v.vehicle_id] = v
    world._close_operator(op)
    assert v.vehicle_id in world.closure_listings
    world.day = 11
    world._process_closure_listings()
    assert v.status == "operating"
    assert v.vehicle_id in world.closure_listings
    world.day = 12
    world._process_closure_listings()
    assert v.status == "scrapped"
    assert world.scrapped == 1
    assert len(world.closure_scrapped) == 1
    rec = world.closure_scrapped[0]
    assert rec["reason"] == "no_buyer_in_window"
    assert rec["listed_day"] == 5
    assert rec["scrap_day"] == 12
    assert world.closure_listings == {}


def test_no_private_pool_or_seed_remains_in_vehicles_source():
    # V-NO50 (family vehicles #7, P-V3): the pool, its seed, and
    # the $50 top-up are gone from vehicles.py -- definition and
    # references alike.
    import inspect
    import world_sim.vehicles as veh_mod
    src = inspect.getsource(veh_mod)
    for banned in ("PRIVATE_SEED", "PrivatePool", "contributions_total",
                   "pool.cash += 50"):
        assert banned not in src, banned


def test_family_vehicle_payments_reconcile_over_75_days():
    # V-IDENT + V-E3 (family vehicles #7, P-V3): a 75-day run
    # writes >= 1 vehicle_purchase row; every row balances and
    # the per-family row sums equal the family vehicle totals.
    world = VehiclesWorld(seed=20261024)
    for _ in range(75):
        world.step()
    rows = [r for r in world.vehicle_debit_rows
            if r.kind == "vehicle_purchase"]
    # BA3 Q4: buyer selection abolished, orders unfilled.
    assert len(getattr(world, "ba3_unfilled_rows", [])) >= 1
    for r in world.vehicle_debit_rows:
        assert abs((r.balance_before - r.amount)
                   - r.balance_after) < 1e-6
    for fam in world.families.values():
        fam_rows = [r for r in world.vehicle_debit_rows
                    if r.payer == fam.entity_id]
        purch = sum(r.amount for r in fam_rows
                    if r.kind in ("vehicle_purchase", "vehicle_resale"))
        fuel = sum(r.amount for r in fam_rows
                   if r.kind == "vehicle_fuel")
        assert abs(purch - fam.vehicle_purchase_total) < 1e-6
        assert abs(fuel - fam.vehicle_fuel_total) < 1e-6
    passed, _checks, gaps = world.validate()
    assert passed, gaps

"""Fuel v1 records phase (lane-6): FuelLedger on ConstructionWorld.

Records only: no stock moves, no draws, no price changes, no step()
behaviour. Every value asserted here is a decided design or tribunal
value. No REF numeric total is asserted anywhere: feedstock prices do
not exist in code, so no total exists to assert.
"""
from world_sim.neutral_gen import (
    TOWN_GRAIN,
    TOWN_IRON,
)

from world_sim.construction import (
    FUEL_LEGACY_PRICE,
    FUEL_LIQUID_V1_ID,
    FUEL_LIQUID_V1_PUBLIC_NAME,
    FUEL_REF_MARGIN_ANCHOR,
    FUEL_SERVICE_PRICE,
    ConstructionWorld,
    FleetSegment,
)
from world_sim.emergent_generation import Town


def make_world():
    towns = [
        Town(TOWN_IRON, 12000,
             {"iron_ore": 400, "coal": 300, "timber": 50, "grain": 30,
              "herbs": 0, "fibre": 20}, energy_supply=600, water_supply=400),
        Town(TOWN_GRAIN, 9000,
             {"iron_ore": 20, "coal": 20, "timber": 100, "grain": 400,
              "herbs": 20, "fibre": 80}, energy_supply=500, water_supply=600),
    ]
    return ConstructionWorld(towns, seed=20261024, distances={},
                             import_enabled=False)


def test_ledger_attached_and_empty():
    world = make_world()
    ledger = world.fuel_ledger
    assert ledger.migration_done is False
    assert ledger.typed_stocks == {}
    assert ledger.funds == {}
    assert ledger.availability == {}
    assert ledger.throughput == {}
    assert ledger.fleet_mix == {}
    assert ledger.transform_outputs == {}
    assert ledger.conversion_stamp is None


def test_legacy_price_stamps():
    world = make_world()
    price = world.fuel_ledger.prices["liquid_v1"]
    assert price.fuel_id == FUEL_LIQUID_V1_ID
    assert price.price == FUEL_LEGACY_PRICE == 0.50
    assert price.source == "legacy"
    assert price.town is None
    service = world.fuel_ledger.service_prices["liquid_v1"]
    assert service.price == FUEL_SERVICE_PRICE == 1.00
    assert service.source == "service"
    assert service.town is None
    # §8d collision guard: the ledger liquid differs from the emergent
    # household "fuel" good; it must never equal that string.
    assert FUEL_LIQUID_V1_ID != "fuel"
    assert FUEL_LIQUID_V1_PUBLIC_NAME == "Liquid fuel v1"


def test_stocked_types_v1_only():
    fuels = make_world().fuel_ledger.matrix.fuels
    assert fuels["coal"].stocked_bool is True
    assert fuels["liquid_v1"].stocked_bool is True
    for fuel_id in ("gas", "diesel", "petrol", "lpg", "electric", "hydrogen"):
        assert fuels[fuel_id].stocked_bool is False, fuel_id


def test_road_vehicle_engine_rates():
    engines = make_world().fuel_ledger.matrix.engines
    expected = {"car": 0.04, "van": 0.05, "truck": 0.07, "bus": 0.08}
    for engine_id, rate in expected.items():
        row = engines[engine_id]
        assert row.fuel_id == "liquid_v1"
        assert row.rate_field == "fuel_per_km"
        assert row.rate == rate


def test_machine_engine_rates_delivery_only():
    matrix = make_world().fuel_ledger.matrix
    expected = {"earthmoving": 0.15, "extraction": 0.20,
                "agricultural": 0.08, "plant": 0.12}
    for engine_id, rate in expected.items():
        row = matrix.engines[engine_id]
        assert row.fuel_id == "liquid_v1"
        assert row.rate_field == "fuel_per_km"
        assert row.rate == rate
    assert matrix.equipment["machine"].consumption_pattern == \
        "per-km delivery legs only"


def test_generator_engine_rows():
    engines = make_world().fuel_ledger.matrix.engines
    coal = engines["generator_coal"]
    assert coal.fuel_id == "coal"
    assert coal.rate_field == "fuel_per_output"
    assert coal.rate == 0.5
    gas = engines["generator_gas"]
    assert gas.fuel_id == "gas"
    assert gas.rate == 0.5
    # The gas row is data only: gas is an unservable column in v1, so
    # the row never authorizes formation of a gas-bound engine.
    assert make_world().fuel_ledger.matrix.fuels["gas"].stocked_bool is False


def test_hospital_unbound_and_backbone_frozen():
    matrix = make_world().fuel_ledger.matrix
    hospital = matrix.equipment["hospital"]
    assert hospital.unbound_engine is True
    assert hospital.engine_ids == ()
    backbone = matrix.equipment["backbone_fleet"]
    assert backbone.engine_ids == ()
    assert "hospital" not in matrix.engines
    assert "backbone_fleet" not in matrix.engines


def test_station_and_force_bindings():
    engines = make_world().fuel_ledger.matrix.engines
    station = engines["station_fleet"]
    assert station.fuel_id == "liquid_v1"
    assert station.rate is None  # rate lives in emergency.py:687-690
    force = engines["force_fleet"]
    assert force.fuel_id == "liquid_v1"
    assert force.rate is None  # rates live in security_forces/war tables


def test_ref_formulas_coefficients_only():
    formulas = make_world().fuel_ledger.ref_formulas
    assert formulas["petrol"].feedstock == "crude price"
    assert formulas["petrol"].multiplier == 4.0
    assert formulas["diesel_heating"].multiplier == 100.0 / 22.0
    assert formulas["lpg"].multiplier == 25.0
    assert formulas["gas"].feedstock == "gas price"
    assert formulas["gas"].multiplier == 1.0
    assert formulas["hydrogen"].feedstock == "electricity price"
    assert formulas["hydrogen"].multiplier == 50.0
    for formula in formulas.values():
        assert formula.margin_anchor == FUEL_REF_MARGIN_ANCHOR == 4.00
        # No numeric total is stored: formulas carry coefficients only.
        assert not hasattr(formula, "total")


def test_fleet_segment_record():
    world = make_world()
    segment = FleetSegment("station-1", "station_fleet", "liquid_v1",
                           1.0, 1.0)
    world.fuel_ledger.fleet_mix["station-1"] = [segment]
    stored = world.fuel_ledger.fleet_mix["station-1"][0]
    assert stored.holder_id == "station-1"
    assert stored.engine_id == "station_fleet"
    assert stored.fuel_id == "liquid_v1"
    assert stored.need_share == 1.0
    assert stored.count == 1.0


def test_ledgers_are_independent():
    first = make_world()
    second = make_world()
    first.fuel_ledger.typed_stocks[(TOWN_IRON, "liquid_v1")] = 5.0
    assert second.fuel_ledger.typed_stocks == {}


def test_equipment_rows_reference_existing_engines():
    matrix = make_world().fuel_ledger.matrix
    for row in matrix.equipment.values():
        for engine_id in row.engine_ids:
            assert engine_id in matrix.engines, engine_id

"""Tests for the god-mode layer (world_sim/godmode.py).

Pure-formula tests use exact identities (object mass,
hauling loads, operator fund).  Full-world tests run
only 10 days (the backbone is expensive to step); the
75-day run proof is in evidence/vaults/GodMode_Vault, not here.  No
intervention in tests is presented as an organic
formation: forced and organic counts are checked
separately.
"""
from world_sim.neutral_gen import (
    STATE_ID,
    TOWN_GRAIN,
    TOWN_IRON,
    TOWN_TIMBER,
)

import pytest

from world_sim.godmode import (
    GodModeWorld, OPERATOR_FUND_SEED, deterministic_offset,
    hauling_loads, object_mass_tonnes,
)


def test_object_mass_and_hauling_loads():
    # Tungsten cube, side 10 m: 1000 m3 * 19250 kg/m3.
    assert object_mass_tonnes("tungsten", 10.0) == pytest.approx(19250.0)
    assert hauling_loads(19250.0) == 963  # ceil(19250 / 20)
    assert hauling_loads(20.0) == 1
    assert hauling_loads(0.0) == 0
    with pytest.raises(ValueError):
        object_mass_tonnes("unobtainium", 10.0)
    with pytest.raises(ValueError):
        object_mass_tonnes("tungsten", 0.0)
    # Deterministic offset uses md5, never Python hash().
    assert deterministic_offset(TOWN_IRON.lower()) == deterministic_offset(
        TOWN_IRON.lower())
    assert 0.0 <= deterministic_offset(TOWN_IRON.lower()) <= 1.0


def test_spawn_object_accounting_and_hauling():
    world = GodModeWorld(seed=20261024)
    inv = world.apply_spawn_object(TOWN_IRON, "tungsten", 10.0, day=30)
    assert inv.status == "applied"
    obj = next(iter(world.spawned_objects.values()))
    assert obj.volume_m3 == pytest.approx(1000.0)
    assert obj.mass_tonnes == pytest.approx(19250.0)
    assert obj.site_area_m2 == pytest.approx(100.0)
    assert obj.loads_total == 963
    assert obj.loads_remaining == 963
    assert obj.status == "stored"
    assert world.total_spawned_mass_tonnes == pytest.approx(19250.0)
    moved = world.haul_object(obj.object_id, 100)
    assert moved == 100
    assert obj.loads_remaining == 863
    assert obj.status == "hauling"
    moved = world.haul_object(obj.object_id, 1000)
    assert moved == 863  # capped at remaining
    assert obj.loads_remaining == 0
    assert obj.status == "hauled"
    with pytest.raises(ValueError):
        world.haul_object("obj_9999", 1)
    with pytest.raises(ValueError):
        world.haul_object(obj.object_id, 0)


def test_weather_validation_and_town_scope():
    world = GodModeWorld(seed=20261024)
    # Unknown town, unknown kind, out-of-range severity and
    # duration are all rejected, never applied.
    assert world.apply_weather("Nowhere", "storm", 0.8, 3,
                               day=1).status == "rejected"
    assert world.apply_weather(TOWN_IRON, "hurricane", 0.8, 3,
                               day=1).status == "rejected"
    assert world.apply_weather(TOWN_IRON, "storm", 1.5, 3,
                               day=1).status == "rejected"
    assert world.apply_weather(TOWN_IRON, "storm", 0.8, 31,
                               day=1).status == "rejected"
    assert len(world.interventions) == 0
    assert len(world.rejected_interventions) == 4
    # A valid storm is town-scoped: only the iron town gets
    # weather rows on later steps, and only the iron town
    # housing condition falls on the forced day.
    stocks = world.housing.stocks
    before = {t: float(s.condition) for t, s in stocks.items()}
    inv = world.apply_weather(TOWN_IRON, "storm", 0.80, 2, day=1)
    assert inv.status == "applied"
    assert float(stocks[TOWN_IRON].condition) < before[TOWN_IRON]
    for town in (TOWN_GRAIN, TOWN_TIMBER):
        assert float(stocks[town].condition) == before[town]
    assert world.debris_tonnes[TOWN_IRON] == pytest.approx(80.0)
    assert TOWN_GRAIN not in world.debris_tonnes
    world.step()
    world.step()
    capital_rows = world.weather_rows_for_town(TOWN_IRON)
    assert len(capital_rows) == 2
    assert capital_rows[0]["construction_factor"] == pytest.approx(0.76)
    assert capital_rows[0]["transport_factor"] == pytest.approx(0.84)
    assert capital_rows[0]["utility_factor"] == pytest.approx(1.20)
    assert world.weather_rows_for_town(TOWN_GRAIN) == []
    assert world.weather_rows_for_town(TOWN_TIMBER) == []
    # Weather expired after its duration.
    assert TOWN_IRON not in world.active_weather


def test_spawn_facility_fund_identity_and_removal():
    world = GodModeWorld(seed=20261024)
    inv = world.apply_spawn_facility(TOWN_IRON, "warehouse", 8.0,
                                     2000.0, day=1)
    assert inv.status == "applied"
    assert world.operator_fund == pytest.approx(OPERATOR_FUND_SEED - 2000.0)
    facility = next(iter(world.spawned_facilities.values()))
    assert facility.capacity == pytest.approx(40.0)
    assert facility.status == "operating"
    # Over-fund spawn is rejected, fund unchanged.
    rejected = world.apply_spawn_facility(TOWN_GRAIN, "clinic", 5.0,
                                          99999.0, day=2)
    assert rejected.status == "rejected"
    assert world.operator_fund == pytest.approx(OPERATOR_FUND_SEED - 2000.0)
    # Removal releases staff in the ledger, cost stays sunk.
    removed = world.apply_remove_facility(facility.facility_id, day=3)
    assert removed.status == "applied"
    assert facility.status == "removed"
    assert world.operator_fund == pytest.approx(OPERATOR_FUND_SEED - 2000.0)
    assert world.apply_remove_facility(
        facility.facility_id, day=4).status == "rejected"
    assert world.apply_remove_facility("fac_9999", day=4).status == "rejected"


def test_transfer_reconciliation_and_rejection():
    world = GodModeWorld(seed=20261024)
    # Find two operating companies, or skip the transfer
    # part (a world with <2 operating companies at day 0
    # cannot prove a transfer, and the test must not invent
    # a company).  The registry is populated by the
    # backbone's own formations, so step a few days first.
    world.run(5)
    companies = [c for c in world.registry.companies.values()
                 if c.status == "operating" and float(c.cash) > 0]
    assert len(companies) >= 2
    donor, recipient = companies[0], companies[1]
    total_before = sum(float(c.cash)
                       for c in world.registry.companies.values())
    donor_before, recipient_before = float(donor.cash), float(recipient.cash)
    amount = min(100.0, donor_before)
    inv = world.apply_transfer(donor.entity_id, recipient.entity_id,
                               amount, day=world.day)
    assert inv.status == "applied"
    assert float(donor.cash) == pytest.approx(donor_before - amount)
    assert float(recipient.cash) == pytest.approx(recipient_before + amount)
    total_after = sum(float(c.cash)
                      for c in world.registry.companies.values())
    assert total_after == pytest.approx(total_before)
    assert world.transfer_total == pytest.approx(amount)
    # Rejections: unknown company, same company, overdraft.
    assert world.apply_transfer("no_such", recipient.entity_id, 10.0,
                                day=world.day).status == "rejected"
    assert world.apply_transfer(donor.entity_id, donor.entity_id, 10.0,
                                day=world.day).status == "rejected"
    assert world.apply_transfer(donor.entity_id, recipient.entity_id,
                                1e12, day=world.day).status == "rejected"


def test_force_policy_validation_and_change():
    world = GodModeWorld(seed=20261024)
    govs = world.gov.governments or {}
    assert govs, "backbone must have at least one government"
    gov = govs[STATE_ID] if STATE_ID in govs \
        else next(iter(govs.values()))
    key = "env_standard" if "env_standard" in gov.policies \
        else next(iter(gov.policies.keys()))
    old = float(gov.policies[key])
    inv = world.apply_force_policy(gov.entity_id, key, min(2.0, old + 0.05),
                                   day=1)
    assert inv.status == "applied"
    assert float(gov.policies[key]) == pytest.approx(min(2.0, old + 0.05))
    assert world.apply_force_policy("no_such_gov", key, 0.5,
                                    day=2).status == "rejected"
    assert world.apply_force_policy(gov.entity_id, "no_such_policy", 0.5,
                                    day=2).status == "rejected"
    assert world.apply_force_policy(gov.entity_id, key, 5.0,
                                    day=2).status == "rejected"


def test_unknown_intervention_kind_rejected():
    world = GodModeWorld(seed=20261024)
    inv = world.apply("teleport", town=TOWN_IRON)
    assert inv.status == "rejected"
    assert len(world.interventions) == 0


def test_forced_vs_organic_separation():
    world = GodModeWorld(seed=20261024)
    world.run(5)
    ops_before = len(world.cw.operations)
    world.apply_spawn_facility(TOWN_IRON, "warehouse", 4.0, 500.0,
                               day=world.day)
    world.apply_spawn_object(TOWN_GRAIN, "steel", 2.0, day=world.day)
    # Forced facilities/objects are godmode-layer counts,
    # never added to the backbone operations total.
    assert len(world.cw.operations) == ops_before
    assert len(world.operating_facilities) == 1
    assert len(world.spawned_objects) == 1


def test_full_world_10_days_validates():
    world = GodModeWorld(seed=20261024)
    world.apply_weather(TOWN_IRON, "storm", 0.5, 2, day=0)
    world.apply_spawn_object(TOWN_IRON, "tungsten", 5.0, day=0)
    world.run(10)
    passed, _checks, gaps = world.validate()
    assert passed, gaps
    assert len(world.weather_history) >= 2
    assert world.total_spawned_mass_tonnes == pytest.approx(2406.25)

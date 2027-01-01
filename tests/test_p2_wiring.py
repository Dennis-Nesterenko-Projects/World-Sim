"""Tests for Programme 2 dead-signal and dead-harness wiring fixes.

Covers: GRAIN_PRICE deletion (import check), vehicle repair charging,
hunger health-demand wiring, insurer profit branch, scarcity utility
pricing, environment multiplier publication, and harness threshold
repoints and deletions.
"""
from world_sim.neutral_gen import (
    TOWN_GRAIN,
    TOWN_IRON,
)

import sys
from pathlib import Path
from unittest.mock import MagicMock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from runners.run_long_run import check_thresholds
from world_sim.companies import CompaniesWorld, Company, Utility
from world_sim.environment import EnvironmentWorld
from world_sim.services import SERVICE_NEEDS, ServicesWorld
from world_sim.families import Family
from world_sim.vehicles import (
    Operator,
    Vehicle,
    VehiclesWorld,
    repair_cost,
)


def _sample(**over):
    sample = {
        "debt_defaults": 0.0, "labour_shortage": 0.0,
        "unemployment_expired": 0.0, "patents_expired": 0,
        "counties_promoted": 0.0, "bank_resolutions": 0,
        "economy_dissolutions": 0, "pension_balance": 100.0,
        "unemployment_balance": 100.0, "welfare_balance": 100.0,
        "income_balance": 100.0, "fire_funds": 100.0,
        "care_closed": 0, "hospital_turned_away": 0.0,
        "religion_merges": 0.0, "religion_dissolutions": 0.0,
        "landlord_sales": 0, "academia_stage": 0.0,
    }
    sample.update(over)
    return sample


def _check(sample, initial=0.0):
    thresholds = {}
    log = []
    check_thresholds(sample, 10, thresholds, log, MagicMock(), MagicMock(),
                     set(), {}, initial)
    return thresholds


def test_grain_price_deleted():
    import world_sim.food_chain as food_chain

    assert not hasattr(food_chain, "GRAIN_PRICE")


def test_vehicle_repair_charges_operator():
    world = VehiclesWorld.__new__(VehiclesWorld)
    world.vehicles = {}
    world.operators = {}
    world.out_of_service_days = 0
    world.repairs = 0
    op = Operator(operator_id="op_1", town=TOWN_IRON, cash=1000.0)
    world.operators["op_1"] = op
    v = Vehicle(vehicle_id="vehicle_0001", spec="van", owner_kind="operator",
                owner_id="op_1", town=TOWN_IRON, location=TOWN_IRON,
                status="broken", repair_days_left=1)
    world.vehicles[v.vehicle_id] = v
    assert repair_cost("van") == 20.0
    world._repair()
    assert v.status == "operating"
    assert v.condition == 0.85
    assert op.cash == 980.0
    assert op.repair_total == 20.0


def test_vehicle_repair_charges_owner_family():
    world = VehiclesWorld.__new__(VehiclesWorld)
    world.vehicles = {}
    world.operators = {}
    world.out_of_service_days = 0
    world.repairs = 0
    fam = Family(entity_id="family_0001", name="Tamper family",
                 town=TOWN_IRON, founder_person_id="person_0001",
                 founder_name="Tamper Founder", tier="medium", origin="pop",
                 cash=500.0)
    world.families = {"family_0001": fam}
    v = Vehicle(vehicle_id="vehicle_0002", spec="car", owner_kind="private",
                owner_id="family_0001", town=TOWN_IRON, location=TOWN_IRON,
                status="broken", repair_days_left=1)
    world.vehicles[v.vehicle_id] = v
    assert repair_cost("car") == 15.0
    world._repair()
    assert v.status == "operating"
    assert v.condition == 0.85
    # 6432 obsolete sink form: Q5 payable-unpaid, cash unchanged,
    # payable outstanding=amount, counter recorded.
    assert fam.cash == 500.0
    from world_sim.entity_purse import get_payables
    _rows = get_payables(world).to_rows()
    assert len(_rows) == 1
    assert _rows[0]["paid"] == 0.0
    assert _rows[0]["outstanding"] == 15.0
    assert world.ba3_remedy_counters["vehicle_own_cost_payable"] == 15.0


def test_hunger_share_raises_health_services_demand():
    world = ServicesWorld(seed=20261024)
    need = SERVICE_NEEDS["health_services"]
    base = world._demand(TOWN_IRON, need)
    world.cw.food_hunger_share_prev = {TOWN_IRON: 0.5}
    hungry = world._demand(TOWN_IRON, need)
    assert hungry == base * 1.10


def test_insurer_cash_delta_not_profit_total():
    world = CompaniesWorld(seed=20261024)
    comp = Company(entity_id="company_ins_1", name=f"{TOWN_IRON} Insurance",
                   town=TOWN_IRON, kind="insurance", cash=1000.0)
    world.registry.add(comp)
    world._snapshot()
    comp.cash += 100.0 - 10.0
    comp.wages_total += 10.0
    world._merge_day()
    assert comp.profit_total == 0.0
    assert comp.tax_paid_total == 0.0


def test_utility_price_rises_with_water_scarcity():
    world = CompaniesWorld(seed=20261024)
    comp = Company(entity_id="company_util_1", name=f"{TOWN_GRAIN} Water",
                   town=TOWN_GRAIN, kind="utility_water", cash=1000.0,
                   staff=5.0, capacity=150.0)
    world.registry.add(comp)
    util = Utility(company_id=comp.entity_id, kind="water",
                   town=TOWN_GRAIN, status="operating")
    world.utilities.append(util)
    world._step_utilities()
    plain_revenue = comp.revenue_total
    assert plain_revenue > 0.0
    world.cw.env_utility_multiplier_by_town = {TOWN_GRAIN: 2.0}
    world._step_utilities()
    scarce_revenue = comp.revenue_total - plain_revenue
    assert scarce_revenue == 2.0 * plain_revenue


def test_environment_step_publishes_scarcity_multipliers():
    world = EnvironmentWorld(seed=20261024)
    world.run(1)
    published = getattr(world.cw, "env_utility_multiplier_by_town", None)
    assert published is not None
    assert published[TOWN_IRON] >= 1.0
    assert world.cw.env_construction_multiplier_by_town[TOWN_IRON] >= 1.0


def test_fund_exhaustion_fires_at_zero_with_beneficiaries():
    thresholds = _check(_sample(pension_balance=0.0, pensioners=100.0))
    assert thresholds["fund_exhaustion"]["identity"] == "fund=pension"


def test_fund_exhaustion_ignores_unformed_zero_fund():
    thresholds = _check(_sample(pension_balance=0.0))
    assert "fund_exhaustion" not in thresholds


def test_academia_top_stage_repoints_at_stage_four():
    thresholds = _check(_sample(academia_stage=4.0), initial=0.0)
    assert "academia_top_stage" in thresholds
    assert "academia_stage_5" not in thresholds


def test_academia_top_stage_silent_when_starting_at_top():
    thresholds = _check(_sample(academia_stage=4.0), initial=4.0)
    assert "academia_top_stage" not in thresholds


def test_dead_thresholds_restored():
    thresholds = _check(_sample(care_closed=1, hospital_turned_away=5.0,
                                religion_merges=1.0, landlord_sales=1))
    for name in ("care_closure", "hospital_turned_away",
                 "religion_merge_dissolution", "landlord_sale"):
        assert name in thresholds

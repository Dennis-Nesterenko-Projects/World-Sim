"""Integration tests: one worker, one dollar, one death, one graduate."""

from world_sim.integration import (
    FIRE_CONDITION_CAP,
    FIRE_CONDITION_FLOOR,
    LABOUR_ORDER,
    FundLedger,
    IntegrationWorld,
)


def _world(days=10):
    return IntegrationWorld(seed=20261024).run(days)


def test_labour_allocated_never_exceeds_supply():
    world = _world(10)
    for town, supply in world.labour_supply_by_town.items():
        alloc = sum(world.labour_allocated_by_town[town].values())
        assert alloc <= supply + 1e-6
        claims = sum(world.labour_claims_by_town[town].values())
        assert abs(claims - alloc - world.labour_shortage_by_town[town]) < 1e-6


def test_labour_priority_and_shortage_allocation():
    # Injected claims above supply: backbone employed is allocated
    # first, the last layer (individual landlords) last.
    claims = {layer: 0.0 for layer in LABOUR_ORDER}
    claims["backbone_employed"] = 60.0
    claims["security"] = 50.0
    claims["individual_landlord"] = 10.0
    allocated, shortage = IntegrationWorld._allocate(claims, 100.0)
    assert allocated["backbone_employed"] == 60.0
    assert allocated["security"] == 40.0
    assert allocated["individual_landlord"] == 0.0
    assert shortage == 20.0
    # Claims below supply: everything allocated, no shortage.
    allocated2, shortage2 = IntegrationWorld._allocate(claims, 1000.0)
    assert shortage2 == 0.0
    assert allocated2["individual_landlord"] == 10.0


def test_money_fund_identity_and_seed():
    fund = FundLedger(name="test")
    fund.check(100.0, 40.0, 60.0, seed_net_now=0.0)
    assert fund.max_discrepancy == 0.0
    fund.check(150.0, 90.0, 60.0, seed_net_now=0.0)
    assert fund.max_discrepancy == 0.0
    # Seeded fund: seed derived on first observation, then constant.
    seeded = FundLedger(name="seeded")
    seeded.check(100.0, 40.0, 20060.0, derive_seed=True)
    assert seeded.seed_net == 20000.0
    seeded.check(150.0, 90.0, 20060.0, derive_seed=True)
    assert seeded.max_discrepancy == 0.0


def test_money_funds_reconcile_in_run():
    world = _world(10)
    for name, fund in world.funds.items():
        assert fund.max_discrepancy <= 1.01, (name, fund.max_discrepancy)


def test_death_register_deduplicates_and_sums_to_all_cause():
    world = _world(10)
    for town in world.places():
        reg = (world.deaths_disease_by_town.get(town, 0.0)
               + world.deaths_emergency_by_town.get(town, 0.0)
               + world.deaths_other_by_town.get(town, 0.0))
        assert abs(reg - world.deaths_all_cause_by_town.get(town, 0.0)) < 1e-6
        assert world.deaths_disease_by_town.get(town, 0.0) >= 0.0
        assert world.deaths_emergency_by_town.get(town, 0.0) >= 0.0
    tot = world.totals()
    assert tot["deaths_double_counted_eliminated"] >= 0.0
    assert tot["deaths_naive_total"] >= tot["deaths_all_cause_total"]
    # Emergency incidents are counted once, by id.
    assert len(world._counted_incidents) == len(set(world._counted_incidents))


def test_graduate_feed_matches_education_and_skill_formula():
    world = _world(10)
    edu = world._find_obj("EducationWorld")
    assert edu is not None
    edu_grads = sum(s.graduates_cum for s in edu.schools.values())
    tot = world.totals()
    assert abs(tot["graduates_injected_total"] - edu_grads) < 1e-6
    if edu_grads > 0:
        skill = sum(s.skill_points_cum for s in edu.schools.values())
        assert abs(tot["graduates_skill_index"] - skill / edu_grads) < 1e-6
        assert tot["skilled_workforce_with_feed"] >= tot["skilled_workforce_without_feed"]


def test_fire_applied_bounded_and_floored():
    world = _world(10)
    for town, applied in world.fire_applied_by_town.items():
        assert applied <= FIRE_CONDITION_CAP + 1e-9
    housing = world._find_obj("HousingWorld")
    if housing is not None:
        for stock in housing.stocks.values():
            assert stock.condition >= FIRE_CONDITION_FLOOR - 1e-9


def test_pollution_risk_is_base_times_health_factor():
    world = _world(10)
    env = world._find_obj("EnvironmentWorld")
    assert env is not None
    for town in world.places():
        te = env.env.get(town)
        if te is None:
            continue
        base = world.disease_risk_base_by_town.get(town, 0.0)
        assert abs(world.disease_risk_by_town.get(town, 0.0)
                   - base * float(te.health_factor)) < 1e-6


def test_debt_treasury_identity():
    world = _world(10)
    for _gov_id, v in world.debt_treasury_by_gov.items():
        assert abs(v["integrated_cash"] - (v["backbone_treasury"] + v["principal"])) < 1e-6
        assert abs(v["integrated_net"] - (v["backbone_treasury"] - v["interest_due"])) < 1e-6


def test_settlement_grievance_is_bounded():
    world = _world(10)
    for _town, value in world.settlement_grievance_by_town.items():
        assert 0.0 <= value <= 1.0


def test_md5_determinism():
    a = _world(10).totals()
    b = _world(10).totals()
    assert a == b


def test_full_world_validation_10_days():
    world = _world(10)
    passed, _checks, gaps = world.validate()
    assert passed, gaps

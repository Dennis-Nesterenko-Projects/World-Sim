"""Tier A item 10 part B (integration fusion) tests.

The fusion must be provably identical, not merely close:
fused aggregates are compared against independently recomputed
full scans over the same layer objects, step order is pinned
(fire_housing stays after graduates, before pollution), caches
are discarded after every step, and worlds without the cache
attributes (pre-index checkpoints) still run via fallbacks.
"""

from world_sim.integration import IntegrationWorld


def _world(days=30):
    return IntegrationWorld(seed=20261024).run(days)


def test_step_caches_discarded_after_step():
    world = _world(5)
    assert world._step_places is None
    assert world._step_schools is None
    assert world._step_outbreaks is None


def test_step_caches_discarded_after_exception():
    world = IntegrationWorld(seed=20261024)

    def _boom():
        raise RuntimeError("injected")

    world._update_money = _boom
    try:
        world.step()
    except RuntimeError:
        pass
    else:  # pragma: no cover - the patched updater must raise
        raise AssertionError("expected injected error")
    assert world._step_places is None
    assert world._step_schools is None
    assert world._step_outbreaks is None


def test_updater_order_fire_housing_position_pinned():
    world = IntegrationWorld(seed=20261024)
    order = []

    def _rec(name):
        def _fn():
            order.append(name)
        return _fn

    for name in ("_update_labour", "_update_money", "_update_deaths",
                 "_update_graduates", "_update_fire_housing",
                 "_update_pollution_risk", "_update_debt_treasury",
                 "_update_settlement_grievance"):
        setattr(world, name, _rec(name))
    world.step()
    assert order == ["_update_labour", "_update_money", "_update_deaths",
                     "_update_graduates", "_update_fire_housing",
                     "_update_pollution_risk", "_update_debt_treasury",
                     "_update_settlement_grievance"]


def _layer(world, type_name):
    for obj in world._walk():
        if type(obj).__name__ == type_name:
            return obj
    return None


def test_fused_schools_outbreaks_match_full_scans():
    world = _world(30)
    edu = _layer(world, "EducationWorld")
    health = _layer(world, "HealthWorld")
    assert edu is not None and health is not None
    # Full-scan recomputation, original loops, no fusion involved.
    grads, skill, unplaced, edu_claim = {}, {}, {}, {}
    for (town, _band), school in edu.schools.items():
        grads[town] = grads.get(town, 0.0) + float(school.graduates_cum)
        skill[town] = skill.get(town, 0.0) + float(school.skill_points_cum)
        unplaced[town] = unplaced.get(town, 0.0) + float(
            getattr(school, "unplaced_today", 0.0))
        if getattr(school, "status", "") == "operating":
            trained = sum((getattr(school, "trained", {}) or {}).values())
            trainees = sum(c.count for c in getattr(school, "trainees", []))
            edu_claim[town] = edu_claim.get(town, 0.0) + float(trained + trainees)
    for town in world.places():
        assert world.graduates_injected_by_town[town] == grads.get(town, 0.0)
        assert world.skill_weighted_by_town[town] == skill.get(town, 0.0)
        assert world.labour_claims_by_town[town]["education"] == \
            edu_claim.get(town, 0.0)
    deaths, cases = {}, {}
    for (town, _strain), ob in health.outbreaks.items():
        deaths[town] = deaths.get(town, 0.0) + float(ob.deaths_cum)
        cases[town] = cases.get(town, 0.0) + float(ob.cases_cum)
    for town in world.places():
        # Deaths register attributes disease only up to the
        # all-cause envelope; compare the raw scan against the
        # envelope-capped value only where the cap does not bind.
        assert world.deaths_disease_by_town[town] == \
            min(deaths.get(town, 0.0), world.deaths_all_cause_by_town[town])
        pop = world._place_population(town)
        base_rate = (cases.get(town, 0.0) / pop * 1000.0) if pop > 0 else 0.0
        assert world.disease_risk_base_by_town[town] == base_rate


def test_fused_money_matches_full_scans():
    world = _world(30)
    safety = _layer(world, "SafetyNetWorld")
    econ = _layer(world, "EconomyWorld")
    assert safety is not None and econ is not None
    wfunds = getattr(safety, "welfare_funds", {}) or {}
    assert world.funds["welfare"].in_total == \
        sum(float(f.allocations_total) for f in wfunds.values())
    assert world.funds["welfare"].out_total == \
        sum(float(f.payments_total) for f in wfunds.values())
    assert world.funds["welfare"].balance == \
        sum(float(f.balance) for f in wfunds.values())
    debts = getattr(econ, "debts", {}) or {}
    assert world.funds["debt"].in_total == \
        sum(float(d.issued_total) for d in debts.values())
    assert world.funds["debt"].out_total == \
        sum(float(d.repaid_total) + float(d.written_off_total)
            for d in debts.values())
    assert world.funds["debt"].balance == \
        sum(float(d.principal) for d in debts.values())
    landlords = list(world.base.landlords.values())
    assert world.funds["landlord"].in_total == \
        sum(l.rent_total for l in landlords)
    assert world.funds["landlord"].balance == \
        sum(l.cash for l in landlords)
    assert world.duplicate_records_eliminated == \
        sum(t.rent_paid_total for t in world.base.tenants.values())
    innov = _layer(world, "InnovationWorld")
    if innov is not None:
        assert world.royalties_total == float(sum(
            p.royalties_total for p in innov.patents.values()))


def test_direct_updaters_without_cache_match_step():
    # No step cache (as on a pre-index checkpoint, where the
    # attributes are absent): direct _update_* calls fall back
    # to the original scans and must reproduce a stepped world.
    direct = IntegrationWorld(seed=20261024)
    direct.base.step()
    direct.day = direct.base.day
    direct._update_labour()
    direct._update_money()
    direct._update_deaths()
    direct._update_graduates()
    direct._update_fire_housing()
    direct._update_pollution_risk()
    direct._update_debt_treasury()
    direct._update_settlement_grievance()
    stepped = IntegrationWorld(seed=20261024).run(1)
    for town in stepped.places():
        assert direct.labour_claims_by_town[town] == \
            stepped.labour_claims_by_town[town]
        assert direct.labour_allocated_by_town[town] == \
            stepped.labour_allocated_by_town[town]
        assert direct.deaths_all_cause_by_town[town] == \
            stepped.deaths_all_cause_by_town[town]
        assert direct.graduates_injected_by_town[town] == \
            stepped.graduates_injected_by_town[town]
        assert direct.disease_risk_by_town[town] == \
            stepped.disease_risk_by_town[town]
        assert direct.settlement_grievance_by_town[town] == \
            stepped.settlement_grievance_by_town[town]
    for name in stepped.funds:
        assert direct.funds[name].in_total == stepped.funds[name].in_total
        assert direct.funds[name].out_total == stepped.funds[name].out_total
        assert direct.funds[name].balance == stepped.funds[name].balance


def test_pre_index_checkpoint_attributes_missing():
    # Simulate an old pickle: attributes deleted entirely.
    world = IntegrationWorld(seed=20261024)
    del world._step_places
    del world._step_schools
    del world._step_outbreaks
    world.run(3)
    assert world.day == 3
    assert world._step_places is None
    assert world._step_schools is None
    assert world._step_outbreaks is None

"""Tests for the demographics layer (world_sim/demographics.py).

Cohort counts are floats and flows are rates, so the pure
engine tests use exact identities (conservation, shares,
labour formulas) rather than whole-person counts.  Full-world
tests run only 10 days (the backbone is expensive to step);
long-horizon ageing is proved on the pure engine over
thousands of days and labelled as such.
"""
from world_sim.neutral_gen import (
    TOWN_GRAIN,
    TOWN_IRON,
    TOWN_TIMBER,
)

import pytest

from world_sim.demographics import (
    COHORTS, DemographicsWorld, TownCohorts, INITIAL_SHARES,
)
from world_sim.services import TOWN_POPULATION


def _town(total=10000.0):
    tc = TownCohorts(name="TestTown")
    for cohort in COHORTS:
        tc.counts[cohort] = total * INITIAL_SHARES[cohort]
    return tc


def test_initial_shares_sum_to_one_and_to_town_population():
    assert abs(sum(INITIAL_SHARES.values()) - 1.0) < 1e-9
    w = DemographicsWorld(seed=20261024)
    for town, pop in TOWN_POPULATION.items():
        assert abs(w.cohorts[town].total - pop) < 1.0


def test_cohort_conservation_pure_engine():
    tc = _town()
    for _ in range(360):
        tc.step_day()
    expected = 10000.0 + tc.births_total - tc.deaths_total
    assert abs(tc.total - expected) < 1e-6
    assert tc.births_total > 0
    assert tc.deaths_total > 0


def test_ageing_moves_children_into_working_age():
    tc = _town()
    children_before = tc.counts["children"]
    young_before = tc.counts["young_working"]
    for _ in range(360):
        tc.step_day()
    # One sim year: children flow out, young workers flow in
    # (and out to prime) — children must fall, and the
    # working-age total must not collapse.
    assert tc.counts["children"] < children_before
    assert tc.working_age > 0
    assert tc.counts["elderly"] > 0


def test_long_horizon_ageing_through_cohorts():
    # 3,600 days = 10 sim years, pure engine: a cohort ages
    # through.  Children after 10 years are mostly births
    # plus the tail of the original children (18-year band),
    # and retirements must be large and positive.
    tc = _town()
    for _ in range(3600):
        tc.step_day()
    assert tc.retirements_total > 1000.0
    assert tc.total > 0
    assert abs(tc.total - (10000.0 + tc.births_total - tc.deaths_total)) < 1e-4


def test_deaths_hit_elderly_hardest():
    tc = _town()
    for _ in range(360):
        tc.step_day()
    # Elderly mortality (0.045/yr) dwarfs the other cohorts'.
    assert tc.deaths_by_cohort["elderly"] > tc.deaths_by_cohort["children"]
    assert tc.deaths_by_cohort["elderly"] > tc.deaths_by_cohort["prime_working"]


def test_labour_supply_counts_working_age_only():
    tc = _town()
    expected = (tc.counts["young_working"] * 0.65
                + tc.counts["prime_working"] * 0.80
                + tc.counts["older_working"] * 0.60)
    assert abs(tc.labour_supply - expected) < 1e-6
    # Children and elderly contribute nothing by construction.
    tc2 = TownCohorts(name="OnlyOld")
    tc2.counts["elderly"] = 1000.0
    tc2.counts["children"] = 1000.0
    assert tc2.labour_supply == 0.0
    assert tc2.dependency_ratio == 0.0  # no working-age denominator


def test_dependency_ratio_formula():
    tc = _town()
    expected = ((tc.counts["children"] + tc.counts["elderly"])
                / tc.working_age)
    assert abs(tc.dependency_ratio - expected) < 1e-9


def test_school_demand_index_is_children():
    tc = _town()
    assert tc.school_demand_index == tc.counts["children"]
    doubled = _town()
    doubled.counts["children"] *= 2.0
    assert doubled.school_demand_index == 2 * tc.school_demand_index


def test_health_factor_moves_with_elderly_share():
    tc = _town()
    assert abs(tc.health_factor - 1.0) < 1e-9  # at baseline 0.14
    aged = _town()
    aged.counts["elderly"] *= 2.0
    assert aged.health_factor > 1.0
    young = _town()
    young.counts["elderly"] = 0.0
    assert young.health_factor < 1.0
    assert 0.80 <= aged.health_factor <= 1.50
    assert 0.80 <= young.health_factor <= 1.50


def test_migration_rescaling_preserves_shares_and_target():
    tc = _town()
    shares_before = {c: tc.counts[c] / tc.total for c in COHORTS}
    net = tc.apply_migration(8000.0)
    assert net == pytest.approx(-2000.0)
    assert abs(tc.total - 8000.0) < 1e-6
    for cohort in COHORTS:
        assert abs(tc.counts[cohort] / tc.total - shares_before[cohort]) < 1e-9
    # A brand-new place seeds at initial shares.
    fresh = TownCohorts(name="NewTown")
    net = fresh.apply_migration(400.0)
    assert net == 400.0
    assert abs(fresh.total - 400.0) < 1e-6


def test_full_world_10_days_validates_and_conserves():
    w = DemographicsWorld(seed=20261024)
    w.run(10)
    passed, checks, gaps = w.validate()
    assert gaps == [], gaps
    assert passed
    assert w.total_births > 0
    assert w.total_deaths > 0
    assert w.total_retirements > 0
    assert abs(w.total_population
               - (27000.0 + w.total_births - w.total_deaths)) < 1.0
    # Health factor hook is set for the next backbone day.
    for town in (TOWN_IRON, TOWN_GRAIN, TOWN_TIMBER):
        assert town in w.svc.demographic_health_factor_by_town
        assert 0.80 <= w.svc.demographic_health_factor_by_town[town] <= 1.50


def test_ageing_death_succession_mechanism():
    w = DemographicsWorld(seed=20261024)
    w.run(5)
    families = list(w.fam.families.values())
    assert families, "no families formed in 5 days"
    target = families[0]
    town = target.town
    head_before = target.head_name
    assert len(target.members) > 1
    w.trigger_ageing_death(town)
    w.step()  # families layer consumes the pending death
    assert target.head_name != head_before
    assert any("ageing death" in r for r in target.succession_history)
    assert len(w.ageing_death_successions()) >= 1
    counts = w.succession_counts_by_trigger()
    assert counts["ageing_death"] >= 1


def test_ageing_population_without_births_shrinks_labour():
    # A population with no births ages: absolute labour
    # supply falls and the elderly share rises over 10 sim
    # years.  (Labour SHARE need not fall in the first
    # decade — elderly mortality removes elderly faster
    # than children drain at first — so the test asserts
    # the absolute supply and the elderly share, not the
    # share.)  Pure engine, births suppressed by
    # monkeypatching the rate constant.
    import world_sim.demographics as demo
    old_rate = demo.BIRTH_RATE_ANNUAL
    demo.BIRTH_RATE_ANNUAL = 0.0
    try:
        tc = _town()
        start_labour = tc.labour_supply
        start_elderly_share = tc.elderly_share
        for _ in range(3600):
            tc.step_day()
        assert tc.labour_supply < start_labour
        assert tc.elderly_share > start_elderly_share
        assert tc.retirements_total > 1000.0
    finally:
        demo.BIRTH_RATE_ANNUAL = old_rate

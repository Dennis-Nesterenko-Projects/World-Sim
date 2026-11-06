"""Tests for the primary/secondary school layer (world_sim/education.py)."""
from world_sim.neutral_gen import (
    TOWN_GRAIN,
    TOWN_IRON,
    TOWN_TIMBER,
)

from world_sim.education import EducationWorld, School, PROGRAMME_DAYS


def test_budget_identity_short_run():
    world = EducationWorld(seed=20261024).run(10)
    for school in world.schools.values():
        assert school.cash_identity_ok(), school.town


def test_teacher_pipeline_graduates():
    world = EducationWorld(seed=20261024).run(20)
    assert world.totals()["teacher_graduates"] > 0
    assert world.totals()["teachers"] > 0


def test_capacity_limits_enrolment_and_unplaced_exists():
    world = EducationWorld(seed=20261024).run(20)
    for school in world.schools.values():
        if school.status == "operating":
            assert school.enrolled() <= school.capacity + 0.01
    assert world.totals()["unplaced_days_cum"] > 0


def test_teacher_shortage_lowers_skill_factor():
    empty = School(school_id="t1", town=TOWN_IRON, band="primary",
                   capacity=100.0, status="operating",
                   targets={"teacher": 10.0, "support": 5.0},
                   trained={"teacher": 0.0, "support": 0.0},
                   training_quality_total={"teacher": 0.0, "support": 0.0},
                   graduates_total={"teacher": 0, "support": 0})
    full = School(school_id="t2", town=TOWN_IRON, band="primary",
                  capacity=100.0, status="operating",
                  targets={"teacher": 10.0, "support": 5.0},
                  trained={"teacher": 10.0, "support": 5.0},
                  training_quality_total={"teacher": 8.5, "support": 4.0},
                  graduates_total={"teacher": 10, "support": 5})
    assert empty.skill_factor() < full.skill_factor()
    assert 0.0 <= empty.skill_factor() <= 1.0
    assert 0.0 <= full.skill_factor() <= 1.0


def test_primary_graduates_before_secondary():
    world = EducationWorld(seed=20261024).run(40)
    primary = sum(s.graduates_cum for s in world.schools.values()
                  if s.band == "primary")
    secondary = sum(s.graduates_cum for s in world.schools.values()
                    if s.band == "secondary")
    assert primary > 0
    assert secondary == 0  # programme 45 days, schools operate day 3
    world2 = EducationWorld(seed=20261024).run(55)
    secondary2 = sum(s.graduates_cum for s in world2.schools.values()
                     if s.band == "secondary")
    assert secondary2 > 0


def test_child_cohort_is_read_not_written_by_band_demand():
    world = EducationWorld(seed=20261024).run(10)
    for town in (TOWN_IRON, TOWN_GRAIN, TOWN_TIMBER):
        before = world.demo.cohorts[town].counts["children"]
        d1 = world._band_demand(town, "primary")
        d2 = world._band_demand(town, "primary")
        after = world.demo.cohorts[town].counts["children"]
        assert d1 == d2
        assert before == after


def test_distress_closure_branch():
    world = EducationWorld(seed=20261024).run(10)
    school = next(s for s in world.schools.values() if s.status == "operating")
    school.cash = -10000.0
    school.distress_days = 9
    world._daily_costs(school)
    assert school.status == "closed"


def test_public_funding_only_no_fees():
    world = EducationWorld(seed=20261024).run(20)
    for school in world.schools.values():
        assert school.allocations_total > 0
        # No fee field exists on the school ledger by design:
        assert not hasattr(school, "fees_total")


def test_determinism_md5():
    a = EducationWorld(seed=20261024).run(15)
    b = EducationWorld(seed=20261024).run(15)
    assert a.totals() == b.totals()


def test_full_world_validation_short_run():
    world = EducationWorld(seed=20261024).run(10)
    passed, _checks, gaps = world.validate()
    assert passed, gaps

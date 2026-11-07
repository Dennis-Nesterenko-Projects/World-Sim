"""War Stage A, demographic side: war deaths consumed by demographics.

Scope (disjoint contract): this file + world_sim/demographics.py only.
The war module (engagements, gap-7 wiring) is the Government & law
builder's file; this side only consumes the deaths it appends to
DemographicsWorld.pending_war_deaths.

Rules proved here (design §7 as corrected by audit §14):
- War deaths debit working-age cohorts first in REAL cohort names
  (audit C2: the design's "working-age then young-adult" 80/20
  split is incoherent because young_working IS a working cohort;
  the split is dropped and the order is WAR_DEBIT_ORDER).
- War deaths count in deaths_total and deaths_by_cohort, so the
  place + births - deaths identity holds, and
  deaths_total == ageing_deaths + war_deaths (checked loudly).
- A war death is never also an ageing death, migration, or a
  Town.population edit; a serving soldier stays counted in town
  population until killed (recruitment deducts nothing).
- Wounded are explicitly OUT of scope for Stage A: §10 Stage A
  acceptance requires shootouts, skirmishes, war deaths, and the
  identity — no wounded figure — so no wounded input is built
  here (a half-built wounded stock would be a second, unowned
  count). Wounded arrive only if a later stage's acceptance
  requires them.
"""
from world_sim.neutral_gen import (
    TOWN_IRON,
)

import pytest

from world_sim.demographics import (
    COHORTS,
    WAR_DEBIT_ORDER,
    DemographicsWorld,
    TownCohorts,
    WarDeathIdentityError,
)


def _town_with_counts(**counts):
    tc = TownCohorts(name="Test Town")
    for cohort in COHORTS:
        tc.counts[cohort] = float(counts.get(cohort, 0.0))
    return tc


def test_debit_order_uses_real_cohort_names():
    # WAR_DEBIT_ORDER is stated in real cohort names, with
    # young_working inside the working block (audit C2).
    assert WAR_DEBIT_ORDER == (
        "prime_working", "older_working", "young_working",
        "children", "elderly")
    assert set(WAR_DEBIT_ORDER) == set(COHORTS)


def test_working_age_first_then_children_then_elderly_last():
    tc = _town_with_counts(prime_working=100.0, older_working=50.0,
                           young_working=200.0, children=500.0,
                           elderly=100.0)
    breakdown = tc.apply_war_deaths(120.0, day=1, engagement_id="E1")
    assert breakdown == {"prime_working": 100.0, "older_working": 20.0}
    assert tc.counts["young_working"] == pytest.approx(200.0)
    assert tc.counts["children"] == pytest.approx(500.0)
    assert tc.counts["elderly"] == pytest.approx(100.0)
    breakdown = tc.apply_war_deaths(60.0, day=1, engagement_id="E1")
    assert breakdown == {"older_working": 30.0, "young_working": 30.0}
    # Children debit before elderly; elderly is last, never first.
    tc2 = _town_with_counts(children=50.0, elderly=50.0)
    breakdown = tc2.apply_war_deaths(60.0, day=2, engagement_id="E2")
    assert breakdown == {"children": 50.0, "elderly": 10.0}


def test_explicit_cohort_debit_and_over_debit_raises():
    tc = _town_with_counts(prime_working=40.0, young_working=100.0)
    breakdown = tc.apply_war_deaths(15.0, day=1, engagement_id="E3",
                                    cohort="prime_working")
    assert breakdown == {"prime_working": 15.0}
    assert tc.counts["young_working"] == pytest.approx(100.0)
    with pytest.raises(ValueError):
        tc.apply_war_deaths(30.0, day=1, engagement_id="E3",
                            cohort="prime_working")
    with pytest.raises(ValueError):
        tc.apply_war_deaths(200.0, day=1, engagement_id="E3")
    with pytest.raises(ValueError):
        tc.apply_war_deaths(-1.0, day=1, engagement_id="E3")
    with pytest.raises(ValueError):
        tc.apply_war_deaths(1.0, day=1, engagement_id="E3",
                            cohort="not_a_cohort")


def test_deaths_counted_once_in_totals_and_by_cohort():
    tc = _town_with_counts(children=2200.0, young_working=2400.0,
                           prime_working=2600.0, older_working=1400.0,
                           elderly=1400.0)
    initial = tc.total
    flows = tc.step_day()
    ageing = flows["deaths"]
    tc.apply_war_deaths(25.0, day=1, engagement_id="E4")
    assert tc.deaths_total == pytest.approx(ageing + 25.0)
    assert sum(tc.deaths_by_cohort.values()) == pytest.approx(
        tc.deaths_total)
    assert sum(tc.war_deaths_by_cohort.values()) == pytest.approx(25.0)
    assert tc.war_deaths_total == pytest.approx(25.0)
    # Conservation: total == initial + births - deaths, with war
    # deaths inside deaths (not beside them).
    assert tc.total == pytest.approx(initial + flows["births"]
                                    - tc.deaths_total)
    assert all(v >= 0 for v in tc.counts.values())


def test_queue_consumption_via_world_step_and_consumed_once():
    world = DemographicsWorld(seed=20261024)
    town = next(iter(world.cohorts))
    tc = world.cohorts[town]
    assert world.pending_war_deaths == []
    record = world.queue_war_deaths(town, 10.0, day=1,
                                    engagement_id="ENG-1")
    assert record["town"] == town and record["count"] == 10.0
    assert set(record) == {"town", "cohort", "count", "day",
                           "engagement_id"}
    deaths_before = tc.deaths_total
    ageing_before = tc.ageing_deaths_total
    world.step()
    assert world.pending_war_deaths == []
    assert len(world.war_deaths_applied) == 1
    assert world.war_deaths_applied[0]["applied_total"] == pytest.approx(
        10.0)
    assert world.total_war_deaths == pytest.approx(10.0)
    assert world.war_deaths_by_town()[town] == pytest.approx(10.0)
    assert tc.deaths_total - deaths_before == pytest.approx(
        (tc.ageing_deaths_total - ageing_before) + 10.0)
    # A second step consumes nothing new: the record is gone,
    # so the same deaths cannot be counted twice.
    world.step()
    assert world.total_war_deaths == pytest.approx(10.0)
    assert world.pending_war_deaths == []


def test_identity_passes_on_mixed_day_and_fails_loudly_on_tamper():
    world = DemographicsWorld(seed=20261024)
    town = next(iter(world.cohorts))
    tc = world.cohorts[town]
    world.queue_war_deaths(town, 7.0, day=1, engagement_id="ENG-2")
    world.step()  # Mixed ageing + war day: no raise means it holds.
    tc.check_war_death_identity()
    world.check_war_death_identity()
    # Tamper with the total: the next check must fail loudly.
    tc.deaths_total += 5.0
    with pytest.raises(WarDeathIdentityError):
        tc.check_war_death_identity()
    with pytest.raises(WarDeathIdentityError):
        world.check_war_death_identity()
    passed, _checks, gaps = world.validate()
    assert any("war-death identity failed" in g for g in gaps)


def test_identity_fails_on_by_cohort_tamper():
    tc = _town_with_counts(prime_working=500.0, young_working=500.0)
    tc.step_day()
    tc.apply_war_deaths(20.0, day=1, engagement_id="ENG-3")
    tc.check_war_death_identity()
    tc.deaths_by_cohort["prime_working"] += 3.0
    with pytest.raises(WarDeathIdentityError):
        tc.check_war_death_identity()


def test_serving_soldier_counted_until_killed_not_at_recruitment():
    # Recruitment is a roster count on the force side, never a
    # population debit: this stub roster deducts nothing, and
    # the town total is unchanged by "recruiting" from it.
    tc = _town_with_counts(children=2200.0, young_working=2400.0,
                           prime_working=2600.0, older_working=1400.0,
                           elderly=1400.0)
    before = tc.total
    roster = {"recruited": 40, "serving": 40, "killed": 0}
    assert tc.total == pytest.approx(before)
    # Only the killed count debits, exactly once.
    roster["killed"] = 12
    roster["serving"] = 28
    tc.apply_war_deaths(roster["killed"], day=5, engagement_id="ENG-4")
    assert tc.total == pytest.approx(before - 12.0)
    assert tc.war_deaths_total == pytest.approx(12.0)
    assert tc.deaths_total == pytest.approx(12.0)


def test_queue_rejects_bad_records_and_unknown_town_at_consumption():
    world = DemographicsWorld(seed=20261024)
    with pytest.raises(ValueError):
        world.queue_war_deaths(TOWN_IRON, -2.0, day=1,
                               engagement_id="ENG-5")
    with pytest.raises(ValueError):
        world.queue_war_deaths(TOWN_IRON, 1.0, day=1,
                               engagement_id="ENG-5",
                               cohort="not_a_cohort")
    world.queue_war_deaths("No Such Town", 3.0, day=1,
                           engagement_id="ENG-6")
    with pytest.raises(ValueError):
        world.consume_pending_war_deaths()


def test_direct_list_append_also_consumes():
    # The war module may append records directly instead of
    # using queue_war_deaths; consumption handles both shapes.
    world = DemographicsWorld(seed=20261024)
    town = next(iter(world.cohorts))
    world.pending_war_deaths.append(
        {"town": town, "cohort": None, "count": 4.0, "day": 3,
         "engagement_id": "ENG-7"})
    applied = world.consume_pending_war_deaths()
    assert len(applied) == 1
    assert applied[0]["applied_total"] == pytest.approx(4.0)
    assert world.total_war_deaths == pytest.approx(4.0)


def test_consume_clamps_over_population_deaths_and_records_them():
    # Q3 settling check: queued war deaths exceeding a town's
    # live population clamp instead of crashing, and the
    # clamped-away part is recorded, not silently dropped.
    world = DemographicsWorld(seed=20261024)
    town = next(iter(world.cohorts))
    tc = world.cohorts[town]
    live = tc.total
    world.queue_war_deaths(town, live + 50.0, day=1,
                           engagement_id="ENG-Q3-1")
    applied = world.consume_pending_war_deaths()
    assert len(applied) == 1
    assert applied[0]["requested"] == pytest.approx(live + 50.0)
    assert applied[0]["applied_total"] == pytest.approx(live)
    assert applied[0]["clamped"] == pytest.approx(50.0)
    assert tc.total == pytest.approx(0.0)
    assert world.total_war_deaths == pytest.approx(live)
    assert world.total_war_deaths_clamped == pytest.approx(50.0)
    assert len(world.war_deaths_clamped) == 1
    entry = world.war_deaths_clamped[0]
    assert entry["town"] == town
    assert entry["clamped"] == pytest.approx(50.0)
    assert entry["engagement_id"] == "ENG-Q3-1"
    # Identity still holds exactly: only applied deaths enter it.
    tc.check_war_death_identity()
    world.check_war_death_identity()


def test_consume_clamps_zero_population_town_day_1554_shape():
    # Day-1554 shape: war deaths 0.0016 against a town with
    # population 0.0. Previously ValueError at demographics.py:527.
    world = DemographicsWorld(seed=20261024)
    town = next(iter(world.cohorts))
    tc = world.cohorts[town]
    for cohort in COHORTS:
        tc.counts[cohort] = 0.0
    assert tc.total == pytest.approx(0.0)
    world.queue_war_deaths(town, 0.0016, day=1554,
                           engagement_id="eng_2785")
    applied = world.consume_pending_war_deaths()
    assert applied[0]["applied_total"] == pytest.approx(0.0)
    assert applied[0]["clamped"] == pytest.approx(0.0016)
    assert world.total_war_deaths == pytest.approx(0.0)
    assert world.total_war_deaths_clamped == pytest.approx(0.0016)
    tc.check_war_death_identity()


def test_consume_clamps_composing_records_for_one_town():
    # Two records whose sum exceeds the town compose: the
    # second clamps at what the first left alive.
    world = DemographicsWorld(seed=20261024)
    town = next(iter(world.cohorts))
    tc = world.cohorts[town]
    live = tc.total
    world.queue_war_deaths(town, live - 10.0, day=1,
                           engagement_id="ENG-Q3-2a")
    world.queue_war_deaths(town, 50.0, day=1,
                           engagement_id="ENG-Q3-2b")
    applied = world.consume_pending_war_deaths()
    assert applied[0]["applied_total"] == pytest.approx(live - 10.0)
    assert applied[0]["clamped"] == pytest.approx(0.0)
    assert applied[1]["applied_total"] == pytest.approx(10.0)
    assert applied[1]["clamped"] == pytest.approx(40.0)
    assert world.total_war_deaths == pytest.approx(live)
    assert world.total_war_deaths_clamped == pytest.approx(40.0)
    tc.check_war_death_identity()


def test_consume_clamps_named_cohort_at_its_live_count():
    # An explicit-cohort record clamps at that cohort's live
    # count, never at the town total.
    world = DemographicsWorld(seed=20261024)
    town = next(iter(world.cohorts))
    tc = world.cohorts[town]
    tc.counts["prime_working"] = 5.0
    for cohort in COHORTS:
        if cohort != "prime_working":
            tc.counts[cohort] = 100.0
    world.queue_war_deaths(town, 20.0, day=1, engagement_id="ENG-Q3-3",
                           cohort="prime_working")
    applied = world.consume_pending_war_deaths()
    assert applied[0]["applied_total"] == pytest.approx(5.0)
    assert applied[0]["clamped"] == pytest.approx(15.0)
    assert tc.counts["prime_working"] == pytest.approx(0.0)
    assert tc.counts["young_working"] == pytest.approx(100.0)
    tc.check_war_death_identity()

"""Step 2 L1 settling: canonical population total declaration.

Unit/fixture scope only; the 360-day both-seed existence legs
(E1-E5) are gate-leg probe evidence, not collected suite tests.

Settling statement (verbatim, dispatch register 6109-6112):
"On both seeds 20261024 and 20261025 (identical cohort totals, not
independent population evidence) the 360-day canonical run shows one
declared canonical population total, backbone cohorts plus settlement
cohorts, final 27086.405722173426, equal to pinned base 27000.0 plus
births minus deaths exact to 1e-6 every day with zero unexplained
surplus; town-record total reconciles as canonical minus settlement
cohorts minus the stated 1-day natural-change lag exact to 1e-6, and
Town.population refresh is live exact at lag 1; backbone settlement
population is declared non-canonical, decomposition filed, no backbone
identity claimed (max gap 13.440481174460729, residual filed to L2);
displaced stock is zero on all 360 days both seeds, GP10 remains open
deferred to the L2 migration sink, no GP10 effect claimed."
"""
import inspect

import pytest

from world_sim import demographics as demographics_module
from world_sim.demographics import (
    COHORTS,
    INITIAL_SHARES,
    DemographicsWorld,
    TownCohorts,
)

DAYS = 60
TOL = 1e-6


@pytest.fixture(scope="module")
def records():
    demo = DemographicsWorld(seed=20261024)
    towns = list(demo.exp._union_towns())
    prev_natural = sum(demo.natural_change_by_town(t) for t in towns)
    prev_settlement_natural = 0.0
    rows = []
    for _day in range(1, DAYS + 1):
        demo.step()
        cur_natural = sum(demo.natural_change_by_town(t) for t in towns)
        displaced = list(getattr(demo.cw, "displaced", []) or [])
        rows.append({
            "reader": float(demo.canonical_population_total),
            "total": float(demo.total_population),
            "town_cohorts": sum(tc.total for tc in demo.cohorts.values()),
            "settlement_term": sum(
                tc.total for tc in demo.settlement_cohorts.values()),
            "town_record": sum(
                float(demo.exp.cw.towns[t].population) for t in towns),
            "remaining": sum(
                float(demo.exp.remaining_population(t)) for t in towns),
            "pinned": sum(
                float(demo.exp._town_population(t)) for t in towns),
            "births": float(demo.total_births),
            "deaths": float(demo.total_deaths),
            "war_deaths": float(demo.total_war_deaths),
            "cur_natural": cur_natural,
            "prev_natural": prev_natural,
            "backbone_settlement": sum(
                float(s.population) for s in demo.exp.settlements
                if getattr(s, "status", None) == "operating"),
            "settlement_natural": sum(
                tc.births_total - tc.deaths_total
                for tc in demo.settlement_cohorts.values()),
            "prev_settlement_natural": prev_settlement_natural,
            "displaced_groups": len(displaced),
            "displaced_size": sum(float(g.size) for g in displaced),
        })
        prev_natural = cur_natural
        prev_settlement_natural = rows[-1]["settlement_natural"]
    return rows


def test_reader_single_formula_source_and_validate_reads_it():
    src = inspect.getsource(demographics_module)
    # One cohorts-plus-settlement formula in the whole module.
    assert src.count(
        "sum(tc.total for tc in self.settlement_cohorts.values())") == 1
    reader_src = inspect.getsource(
        DemographicsWorld.canonical_population_total.fget)
    assert "settlement_cohorts" in reader_src
    total_src = inspect.getsource(
        DemographicsWorld.total_population.fget)
    assert "return self.canonical_population_total" in total_src
    validate_src = inspect.getsource(DemographicsWorld.validate)
    assert "self.canonical_population_total" in validate_src
    # Validate tolerance untouched by L1.
    assert "abs(self.canonical_population_total - expected_total) > 1.0" \
        in validate_src


def test_reader_equals_total_population_exact_daily(records):
    assert len(records) == DAYS
    for row in records:
        assert row["reader"] == row["total"]


def test_reader_includes_settlement_cohorts_term(records):
    # Settlement term exists and is included, never dropped:
    # reader minus the settlement term is the town cohorts alone.
    assert records[-1]["settlement_term"] > 0.0
    for row in records:
        assert abs((row["reader"] - row["settlement_term"])
                   - row["town_cohorts"]) <= TOL


def test_canonical_surplus_identity_exact_daily(records):
    for row in records:
        assert row["pinned"] == 27000.0
        surplus = row["reader"] - (27000.0 + row["births"] - row["deaths"])
        assert abs(surplus) <= TOL
        assert abs((row["reader"] - row["pinned"])
                   - (row["births"] - row["deaths"])) <= TOL


def test_town_record_lag_identity_exact_daily(records):
    for row in records:
        lag_term = row["cur_natural"] - row["prev_natural"]
        lhs = row["reader"] - row["town_record"] - row["settlement_term"]
        assert abs(lhs - lag_term) <= TOL
        # Refresh is live exact at lag 1: since births-refill the
        # record is live remaining alone, lagged natural inside it.
        assert abs(row["town_record"] - row["remaining"]) <= TOL


def test_backbone_settlement_declared_noncanonical_decomposition(records):
    doc = DemographicsWorld.canonical_population_total.__doc__
    assert "NOT canonical" in doc
    assert "living stock" in doc
    # Decomposition, re-derived by births-refill: backbone stock
    # carries natural change through yesterday, so the gap to the
    # cohorts is today's settlement natural increment alone. The
    # founding day counts too -- its prior natural is zero, and
    # the increment is that day's cohort step.
    for row in records:
        gap = row["settlement_term"] - row["backbone_settlement"]
        increment = (row["settlement_natural"]
                     - row["prev_settlement_natural"])
        assert abs(gap - increment) <= TOL


def test_displaced_zero_filed_gp10_open_no_effect_claim(records):
    doc = DemographicsWorld.canonical_population_total.__doc__
    assert "GP10" in doc and "deferred" in doc
    assert "no GP10 effect" in doc
    for row in records:
        assert row["displaced_groups"] == 0
        assert row["displaced_size"] == 0.0


def test_war_deaths_included_inside_deaths_total():
    tc = TownCohorts(name="fixture-place")
    for cohort in COHORTS:
        tc.counts[cohort] = 10000.0 * INITIAL_SHARES[cohort]
    for _ in range(10):
        tc.step_day()
    before_total = tc.total
    before_deaths = tc.deaths_total
    breakdown = tc.apply_war_deaths(25.0, day=11, engagement_id="fixture")
    applied = sum(breakdown.values())
    assert applied == pytest.approx(25.0, abs=TOL)
    # War deaths debit the total and count inside deaths_total:
    # included in the canonical births-minus-deaths identity,
    # never a separate term.
    assert tc.total == pytest.approx(before_total - applied, abs=TOL)
    assert tc.deaths_total == pytest.approx(
        before_deaths + applied, abs=TOL)
    assert tc.war_deaths_total == pytest.approx(applied, abs=TOL)
    tc.check_war_death_identity()

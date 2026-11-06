"""J1 fixture-cohort wiring: seeded fixture cohorts, hardened assert.

Earth harness only. Fixture towns are generated, never real
Earth towns. No test here names a real place. Every
check runs against real DemographicsWorld construction and
real TownCohorts seeded by seed_fixture_cohorts.
"""
from world_sim.neutral_gen import (
    TOWN_GRAIN,
    TOWN_IRON,
    TOWN_TIMBER,
)

import pytest

from world_sim.demographics import (
    COHORTS,
    INITIAL_SHARES,
    DemographicsWorld,
)
from world_sim.earth_world import (
    a2_town_set,
    assert_cohorts_seeded,
    manifest,
    pinned_populations,
    town_names,
    verify_manifest,
)


def _world():
    return DemographicsWorld(seed=20261024)


def test_fixture_store_exact_32_names():
    demo = _world()
    demo.seed_fixture_cohorts()
    assert list(demo.fixture_cohorts.keys()) == town_names()
    assert len(demo.fixture_cohorts) == 32
    assert set(demo.fixture_cohorts) == set(town_names())


def test_fixture_per_town_total_pinned():
    demo = _world()
    demo.seed_fixture_cohorts()
    pinned = pinned_populations()
    for name, tc in demo.fixture_cohorts.items():
        assert tc.total == pytest.approx(float(pinned[name]), abs=1e-6)
        assert tc.total == pytest.approx(10000.0, abs=1e-6)


def test_fixture_initial_shares_distribution():
    demo = _world()
    demo.seed_fixture_cohorts()
    for name, tc in demo.fixture_cohorts.items():
        for cohort in COHORTS:
            share = tc.counts[cohort] / tc.total
            assert share == pytest.approx(INITIAL_SHARES[cohort], abs=1e-9)


def test_hardened_assert_passes_on_seeded_store():
    demo = _world()
    demo.seed_fixture_cohorts()
    assert_cohorts_seeded(demo.fixture_cohorts)


def test_assert_voids_naming_missing_town():
    demo = _world()
    demo.seed_fixture_cohorts()
    missing = town_names()[0]
    del demo.fixture_cohorts[missing]
    with pytest.raises(ValueError, match=missing):
        assert_cohorts_seeded(demo.fixture_cohorts)


def test_assert_rejects_wrong_total_and_wrong_shares():
    demo = _world()
    demo.seed_fixture_cohorts()
    first = town_names()[0]
    demo.fixture_cohorts[first].counts["children"] *= 2.0
    with pytest.raises(ValueError, match=first):
        assert_cohorts_seeded(demo.fixture_cohorts)
    demo.seed_fixture_cohorts()
    tc = demo.fixture_cohorts[first]
    shift = tc.counts["children"] / 2.0
    tc.counts["children"] -= shift
    tc.counts["elderly"] += shift
    with pytest.raises(ValueError, match=first):
        assert_cohorts_seeded(demo.fixture_cohorts)


def test_fixture_store_separate_from_main_cohorts():
    demo = _world()
    assert demo.fixture_cohorts == {}
    demo.seed_fixture_cohorts()
    assert set(demo.fixture_cohorts).isdisjoint(demo.cohorts)
    assert set(demo.cohorts) == set(demo.exp._union_towns())


def test_a2_exact_set_matches_frozen_manifest():
    verify_manifest(manifest())
    assert town_names() == a2_town_set()
    assert [t["name"] for t in manifest()["towns"]] == town_names()
    assert manifest()["town_count"] == 32


def test_three_day_smoke_stepping_fixture_cohorts():
    demo = _world()
    demo.seed_fixture_cohorts()
    assert_cohorts_seeded(demo.fixture_cohorts)
    before = {name: tc.total for name, tc in demo.fixture_cohorts.items()}
    for _ in range(3):
        demo.step()
    # The assert is construction-time only and stays check-only:
    # no reseed happens here; conservation is checked via validate().
    for name, tc in demo.fixture_cohorts.items():
        expected = before[name] + tc.births_total - tc.deaths_total
        assert tc.total == pytest.approx(expected, abs=1.0)
        assert tc.total > 0.0
    _passed, _checks, gaps = demo.validate()
    fixture_gaps = [g for g in gaps if g.startswith("fixture town")]
    assert fixture_gaps == []


def test_first_entry_guard_default_cohorts_unchanged():
    demo = _world()
    union_before = list(demo.exp._union_towns())
    cohorts_before = list(demo.cohorts.keys())
    totals_before = {name: tc.total for name, tc in demo.cohorts.items()}
    assert union_before == [TOWN_IRON, TOWN_GRAIN, TOWN_TIMBER]
    assert totals_before == {
        TOWN_IRON: 12000.0,
        TOWN_GRAIN: 9000.0,
        TOWN_TIMBER: 6000.0,
    }
    demo.seed_fixture_cohorts()
    assert list(demo.exp._union_towns()) == union_before
    assert list(demo.cohorts.keys()) == cohorts_before
    assert {name: tc.total for name, tc in demo.cohorts.items()} == totals_before
    assert demo.total_population == pytest.approx(27000.0, abs=1e-6)
    assert set(demo.fixture_cohorts).isdisjoint(demo.cohorts)

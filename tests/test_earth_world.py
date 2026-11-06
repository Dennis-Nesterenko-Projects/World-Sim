"""Earth world definition tests: D20 fixture manifest (tribunal T1-T5).

The manifest is frozen published data. Fixture towns are generated,
never real Earth towns. No test here names a real place.
"""
from world_sim.neutral_gen import (
    TOWN_GRAIN,
    TOWN_IRON,
    TOWN_TIMBER,
)

import hashlib

import pytest

from world_sim.demographics import INITIAL_SHARES, TownCohorts
from world_sim.earth_grid import EarthGrid, NCELLS, grid_distance_km
from world_sim.earth_world import (
    CAPITAL,
    MANIFEST_HASH,
    MANIFEST_LABEL,
    POPULATION_PINNED,
    PROVENANCE,
    RULE_VERSION,
    SEED,
    TOWN_COUNT,
    a2_town_set,
    assert_cohorts_seeded,
    compute_manifest_hash,
    manifest,
    pinned_populations,
    town_cells,
    town_list,
    town_names,
    verify_manifest,
)
from world_sim.tier_profiles import d20_harness_definition


def test_manifest_frozen_fields():
    m = manifest()
    assert m["rule_version"] == RULE_VERSION
    assert m["seed"] == SEED
    assert m["capital"] is None
    assert CAPITAL is None
    assert m["town_count"] == TOWN_COUNT
    assert len(m["towns"]) == 32
    assert m["manifest_hash"] == MANIFEST_HASH
    assert compute_manifest_hash(m["towns"]) == MANIFEST_HASH
    assert m["label"] == MANIFEST_LABEL
    verify_manifest(m)


def test_manifest_towns_labelled_generated_fixture():
    towns = town_list()
    assert [t["name"] for t in towns] == town_names()
    for town in towns:
        assert town["name"].startswith("Fixture-Town-")
        assert town["provenance"] == PROVENANCE
        assert town["generated_fixture"] is True
        assert town["label"] == MANIFEST_LABEL
        assert town["population_pinned"] == POPULATION_PINNED
    assert TOWN_IRON not in str(towns)
    assert TOWN_GRAIN not in str(towns)
    assert TOWN_TIMBER not in str(towns)
    assert len({t["cell_id"] for t in towns}) == 32
    assert all(0 <= t["cell_id"] < NCELLS for t in towns)


def test_manifest_town_spacing_and_order():
    towns = town_list()
    keys = [
        hashlib.md5(f"{SEED}:{t['cell_id']}".encode("utf-8")).hexdigest()
        for t in towns
    ]
    assert keys == sorted(keys)
    for i, a in enumerate(towns):
        for b in towns[i + 1:]:
            assert grid_distance_km(a["cell_id"], b["cell_id"]) >= 500.0


def test_manifest_tamper_voids():
    m = manifest()
    m["towns"][0]["population_pinned"] = 9999
    with pytest.raises(ValueError):
        verify_manifest(m)
    m = manifest()
    m["capital"] = TOWN_IRON
    with pytest.raises(ValueError):
        verify_manifest(m)
    m = manifest()
    m["manifest_hash"] = "0" * 32
    with pytest.raises(ValueError):
        verify_manifest(m)


def test_pinned_populations_cover_all_towns():
    pinned = pinned_populations()
    assert set(pinned) == set(town_names())
    assert set(pinned.values()) == {POPULATION_PINNED}


def test_town_cells_attach_by_rule_on_synthetic_grid():
    mask = [0] * NCELLS
    elevation = [None] * NCELLS
    bathymetry = [None] * NCELLS
    coastline = [0] * NCELLS
    for town in town_list():
        mask[town["cell_id"]] = 1
        elevation[town["cell_id"]] = 100.0
    grid = EarthGrid(mask, elevation, bathymetry, coastline, "test-seed-v1")
    cells = town_cells(grid)
    assert len(cells) == 32
    assert {c.provenance for c in cells} == {"rule"}
    assert [c.town_name for c in cells] == town_names()
    assert [c.cell_id for c in cells] == [t["cell_id"] for t in town_list()]


def test_town_cells_reject_non_land_cell():
    mask = [0] * NCELLS
    elevation = [None] * NCELLS
    bathymetry = [None] * NCELLS
    coastline = [0] * NCELLS
    for town in town_list()[1:]:
        mask[town["cell_id"]] = 1
        elevation[town["cell_id"]] = 100.0
    grid = EarthGrid(mask, elevation, bathymetry, coastline, "test-seed-v1")
    with pytest.raises(ValueError):
        town_cells(grid)


def test_cohorts_seeded_check():
    pinned = pinned_populations()
    cohorts = {}
    for name in town_names():
        tc = TownCohorts(name=name)
        for cohort in INITIAL_SHARES:
            tc.counts[cohort] = float(pinned[name]) * INITIAL_SHARES[cohort]
        cohorts[name] = tc
    assert_cohorts_seeded(cohorts)
    del cohorts[town_names()[0]]
    with pytest.raises(ValueError):
        assert_cohorts_seeded(cohorts)


def test_cohorts_seeded_check_rejects_placeholders():
    cohorts = {name: object() for name in town_names()}
    with pytest.raises(ValueError):
        assert_cohorts_seeded(cohorts)


def test_a2_town_set_is_frozen_fixture_only():
    names = a2_town_set()
    assert names == town_names()
    assert len(names) == 32
    with pytest.raises(ValueError):
        a2_town_set(manifest() | {"town_count": 33})


def test_harness_town_set_equals_manifest():
    harness = d20_harness_definition()
    assert harness["town_set"] == town_list()
    assert harness["capital"] is None
    assert harness["ready_for_360_day"] is False
    assert harness["seed"] == SEED

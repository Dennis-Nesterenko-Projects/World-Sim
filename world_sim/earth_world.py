"""Earth world definition for D20 measurement (tribunal rulings T1-T5, 2026-10-29).

This module publishes the D20 fixture town set. It is a measurement
fixture, never a spawn rule and never a real Earth town list.

Builder-published content (tribunal sets no count):
- Rule version: ``earth-fixture-v1``.
- Seed: 20261024 (D20 harness seed, tier_profiles.py).
- Selection criterion: land cells (grid mask == 1) with elevation not None
  and 0 <= elevation <= 2000 metres, and cell-centre latitude within
  [-75, 75] degrees, ordered by md5 hex of ``"<seed>:<cell_id>"`` ascending,
  taken greedily with a minimum spacing of 500 km (grid_distance_km)
  until 32 towns. The rule reads grid fields (mask, elevation) and cell
  geometry only; it names no real place and places no town by hand.
- Town count: 32.
- Population-pinning rule: every fixture town carries a pinned
  creation-time population of 10000. That figure is a fixture constant,
  never a real-world population. The migration base pins at formation to
  the same value. Cohorts seed at init before day 1 from union towns
  (DemographicsWorld seeds cohorts from _union_towns at init); a
  late-forming town must seed cohorts at formation before any
  natural_change step, else the run voids (see assert_cohorts_seeded).
- Capital: None. Checkpoint refusal of any Earth capital stands unchanged
  (world_sim/checkpoint.py:324-326 verify time, :425-428 write time).
- Provenance: ``rule`` for every attachment. ATTACH_PROVENANCES is
  unchanged. Fixture identity lives in the manifest below, outside
  TownCell.
- Manifest hash method: md5 hex of canonical JSON of the town list
  (json.dumps with sort_keys=True and separators (",", ":")).
- Manifest freeze (T5): the manifest freezes before day 1 with rule,
  seed, town list, and hash. A2 enforces exact-set match; mismatch voids
  the run. Post-publication change requires republication under a new
  rule version, never silent edit. The same frozen fixture runs at every
  tier.
- Labelling (binding): every town carries generated_fixture True and the
  label "GENERATED FIXTURE - NOT A REAL EARTH TOWN". Fixture towns are
  generated, never real Earth towns. Generated coordinates must never be
  cited as real places in reports, maps, or exports. A D20 pass must
  never be described as Earth readiness for the 3-year run. No fixture
  town implies recognition, border, or capital status. The real-world
  dataset path stays open for the 3-year run only (T1).

This module never imports world_sim.earth_seed: generation is invoked
through the test or through Step 2's persistence entry point, never by
runtime modules (tests/test_earth_seed.py import-graph leg). The town
list below was generated once from the real grid by the builder and is
frozen here as published data; this module reads no seed artifact.

Earth refresh stays deferred; no second writer exists (T4).
"""

from __future__ import annotations

import copy
import hashlib
import json
from types import SimpleNamespace
from typing import Any, Dict, List, Mapping, Optional

from world_sim.earth_grid import (
    TownCell,
    cell_center,
    cell_for_town,
)

RULE_VERSION = "earth-fixture-v1"
SEED = 20261024
CAPITAL = None
PROVENANCE = "rule"
TOWN_COUNT = 32
POPULATION_PINNED = 10000
MIN_SPACING_KM = 500.0
ELEVATION_MIN_M = 0.0
ELEVATION_MAX_M = 2000.0
LAT_MIN = -75.0
LAT_MAX = 75.0
MANIFEST_LABEL = "GENERATED FIXTURE - NOT A REAL EARTH TOWN"

FROZEN_TOWNS: List[Dict[str, Any]] = [
    {
        "name": "Fixture-Town-001",
        "cell_id": 19925,
        "lat": -34.5,
        "lon": -54.5,
        "population_pinned": 10000,
        "provenance": "rule",
        "generated_fixture": True,
        "label": "GENERATED FIXTURE - NOT A REAL EARTH TOWN"
    },
    {
        "name": "Fixture-Town-002",
        "cell_id": 41668,
        "lat": 25.5,
        "lon": 88.5,
        "population_pinned": 10000,
        "provenance": "rule",
        "generated_fixture": True,
        "label": "GENERATED FIXTURE - NOT A REAL EARTH TOWN"
    },
    {
        "name": "Fixture-Town-003",
        "cell_id": 53831,
        "lat": 59.5,
        "lon": 11.5,
        "population_pinned": 10000,
        "provenance": "rule",
        "generated_fixture": True,
        "label": "GENERATED FIXTURE - NOT A REAL EARTH TOWN"
    },
    {
        "name": "Fixture-Town-004",
        "cell_id": 23354,
        "lat": -25.5,
        "lon": 134.5,
        "population_pinned": 10000,
        "provenance": "rule",
        "generated_fixture": True,
        "label": "GENERATED FIXTURE - NOT A REAL EARTH TOWN"
    },
    {
        "name": "Fixture-Town-005",
        "cell_id": 22789,
        "lat": -26.5,
        "lon": -70.5,
        "population_pinned": 10000,
        "provenance": "rule",
        "generated_fixture": True,
        "label": "GENERATED FIXTURE - NOT A REAL EARTH TOWN"
    },
    {
        "name": "Fixture-Town-006",
        "cell_id": 52841,
        "lat": 56.5,
        "lon": 101.5,
        "population_pinned": 10000,
        "provenance": "rule",
        "generated_fixture": True,
        "label": "GENERATED FIXTURE - NOT A REAL EARTH TOWN"
    },
    {
        "name": "Fixture-Town-007",
        "cell_id": 56459,
        "lat": 66.5,
        "lon": 119.5,
        "population_pinned": 10000,
        "provenance": "rule",
        "generated_fixture": True,
        "label": "GENERATED FIXTURE - NOT A REAL EARTH TOWN"
    },
    {
        "name": "Fixture-Town-008",
        "cell_id": 58193,
        "lat": 71.5,
        "lon": 53.5,
        "population_pinned": 10000,
        "provenance": "rule",
        "generated_fixture": True,
        "label": "GENERATED FIXTURE - NOT A REAL EARTH TOWN"
    },
    {
        "name": "Fixture-Town-009",
        "cell_id": 33689,
        "lat": 3.5,
        "lon": 29.5,
        "population_pinned": 10000,
        "provenance": "rule",
        "generated_fixture": True,
        "label": "GENERATED FIXTURE - NOT A REAL EARTH TOWN"
    },
    {
        "name": "Fixture-Town-010",
        "cell_id": 42754,
        "lat": 28.5,
        "lon": 94.5,
        "population_pinned": 10000,
        "provenance": "rule",
        "generated_fixture": True,
        "label": "GENERATED FIXTURE - NOT A REAL EARTH TOWN"
    },
    {
        "name": "Fixture-Town-011",
        "cell_id": 28932,
        "lat": -9.5,
        "lon": -47.5,
        "population_pinned": 10000,
        "provenance": "rule",
        "generated_fixture": True,
        "label": "GENERATED FIXTURE - NOT A REAL EARTH TOWN"
    },
    {
        "name": "Fixture-Town-012",
        "cell_id": 53141,
        "lat": 57.5,
        "lon": 41.5,
        "population_pinned": 10000,
        "provenance": "rule",
        "generated_fixture": True,
        "label": "GENERATED FIXTURE - NOT A REAL EARTH TOWN"
    },
    {
        "name": "Fixture-Town-013",
        "cell_id": 47383,
        "lat": 41.5,
        "lon": 43.5,
        "population_pinned": 10000,
        "provenance": "rule",
        "generated_fixture": True,
        "label": "GENERATED FIXTURE - NOT A REAL EARTH TOWN"
    },
    {
        "name": "Fixture-Town-014",
        "cell_id": 5681,
        "lat": -74.5,
        "lon": 101.5,
        "population_pinned": 10000,
        "provenance": "rule",
        "generated_fixture": True,
        "label": "GENERATED FIXTURE - NOT A REAL EARTH TOWN"
    },
    {
        "name": "Fixture-Town-015",
        "cell_id": 38803,
        "lat": 17.5,
        "lon": 103.5,
        "population_pinned": 10000,
        "provenance": "rule",
        "generated_fixture": True,
        "label": "GENERATED FIXTURE - NOT A REAL EARTH TOWN"
    },
    {
        "name": "Fixture-Town-016",
        "cell_id": 49869,
        "lat": 48.5,
        "lon": 9.5,
        "population_pinned": 10000,
        "provenance": "rule",
        "generated_fixture": True,
        "label": "GENERATED FIXTURE - NOT A REAL EARTH TOWN"
    },
    {
        "name": "Fixture-Town-017",
        "cell_id": 49916,
        "lat": 48.5,
        "lon": 56.5,
        "population_pinned": 10000,
        "provenance": "rule",
        "generated_fixture": True,
        "label": "GENERATED FIXTURE - NOT A REAL EARTH TOWN"
    },
    {
        "name": "Fixture-Town-018",
        "cell_id": 44867,
        "lat": 34.5,
        "lon": 47.5,
        "population_pinned": 10000,
        "provenance": "rule",
        "generated_fixture": True,
        "label": "GENERATED FIXTURE - NOT A REAL EARTH TOWN"
    },
    {
        "name": "Fixture-Town-019",
        "cell_id": 37243,
        "lat": 13.5,
        "lon": -16.5,
        "population_pinned": 10000,
        "provenance": "rule",
        "generated_fixture": True,
        "label": "GENERATED FIXTURE - NOT A REAL EARTH TOWN"
    },
    {
        "name": "Fixture-Town-020",
        "cell_id": 56151,
        "lat": 65.5,
        "lon": 171.5,
        "population_pinned": 10000,
        "provenance": "rule",
        "generated_fixture": True,
        "label": "GENERATED FIXTURE - NOT A REAL EARTH TOWN"
    },
    {
        "name": "Fixture-Town-021",
        "cell_id": 35494,
        "lat": 8.5,
        "lon": 34.5,
        "population_pinned": 10000,
        "provenance": "rule",
        "generated_fixture": True,
        "label": "GENERATED FIXTURE - NOT A REAL EARTH TOWN"
    },
    {
        "name": "Fixture-Town-022",
        "cell_id": 51433,
        "lat": 52.5,
        "lon": 133.5,
        "population_pinned": 10000,
        "provenance": "rule",
        "generated_fixture": True,
        "label": "GENERATED FIXTURE - NOT A REAL EARTH TOWN"
    },
    {
        "name": "Fixture-Town-023",
        "cell_id": 48718,
        "lat": 45.5,
        "lon": -61.5,
        "population_pinned": 10000,
        "provenance": "rule",
        "generated_fixture": True,
        "label": "GENERATED FIXTURE - NOT A REAL EARTH TOWN"
    },
    {
        "name": "Fixture-Town-024",
        "cell_id": 43624,
        "lat": 31.5,
        "lon": -115.5,
        "population_pinned": 10000,
        "provenance": "rule",
        "generated_fixture": True,
        "label": "GENERATED FIXTURE - NOT A REAL EARTH TOWN"
    },
    {
        "name": "Fixture-Town-025",
        "cell_id": 47713,
        "lat": 42.5,
        "lon": 13.5,
        "population_pinned": 10000,
        "provenance": "rule",
        "generated_fixture": True,
        "label": "GENERATED FIXTURE - NOT A REAL EARTH TOWN"
    },
    {
        "name": "Fixture-Town-026",
        "cell_id": 21368,
        "lat": -30.5,
        "lon": -51.5,
        "population_pinned": 10000,
        "provenance": "rule",
        "generated_fixture": True,
        "label": "GENERATED FIXTURE - NOT A REAL EARTH TOWN"
    },
    {
        "name": "Fixture-Town-027",
        "cell_id": 51900,
        "lat": 54.5,
        "lon": -119.5,
        "population_pinned": 10000,
        "provenance": "rule",
        "generated_fixture": True,
        "label": "GENERATED FIXTURE - NOT A REAL EARTH TOWN"
    },
    {
        "name": "Fixture-Town-028",
        "cell_id": 56162,
        "lat": 66.5,
        "lon": -177.5,
        "population_pinned": 10000,
        "provenance": "rule",
        "generated_fixture": True,
        "label": "GENERATED FIXTURE - NOT A REAL EARTH TOWN"
    },
    {
        "name": "Fixture-Town-029",
        "cell_id": 45782,
        "lat": 37.5,
        "lon": -117.5,
        "population_pinned": 10000,
        "provenance": "rule",
        "generated_fixture": True,
        "label": "GENERATED FIXTURE - NOT A REAL EARTH TOWN"
    },
    {
        "name": "Fixture-Town-030",
        "cell_id": 23155,
        "lat": -25.5,
        "lon": -64.5,
        "population_pinned": 10000,
        "provenance": "rule",
        "generated_fixture": True,
        "label": "GENERATED FIXTURE - NOT A REAL EARTH TOWN"
    },
    {
        "name": "Fixture-Town-031",
        "cell_id": 40529,
        "lat": 22.5,
        "lon": 29.5,
        "population_pinned": 10000,
        "provenance": "rule",
        "generated_fixture": True,
        "label": "GENERATED FIXTURE - NOT A REAL EARTH TOWN"
    },
    {
        "name": "Fixture-Town-032",
        "cell_id": 24971,
        "lat": -20.5,
        "lon": -48.5,
        "population_pinned": 10000,
        "provenance": "rule",
        "generated_fixture": True,
        "label": "GENERATED FIXTURE - NOT A REAL EARTH TOWN"
    }
]

MANIFEST_HASH = "522202a7f84d369d87470316217fd377"

POPULATION_BASIS = (
    "Pinned creation-time population per town: every fixture town carries "
    "10000 at formation, and its migration base pins at formation to the "
    "same value. Cohorts seed at init before day 1 from union towns. "
    "Earth refresh stays deferred; no second writer exists."
)

TOWN_SET_STATUS = (
    "PUBLISHED: formation-rule fixture towns, frozen before day 1 under "
    "rule earth-fixture-v1, seed 20261024. Fixture towns are generated, "
    "never real Earth towns. Real-world dataset path stays open for the "
    "3-year run only."
)


def town_list() -> List[Dict[str, Any]]:
    """Deep copy of the frozen fixture town list."""
    return copy.deepcopy(FROZEN_TOWNS)


def town_names() -> List[str]:
    """Fixture town names, in manifest order."""
    return [town["name"] for town in FROZEN_TOWNS]


def pinned_populations() -> Dict[str, int]:
    """Town name to pinned creation-time population."""
    return {town["name"]: town["population_pinned"] for town in FROZEN_TOWNS}


def compute_manifest_hash(towns: List[Dict[str, Any]]) -> str:
    """Md5 hex of canonical JSON of a town list."""
    canonical = json.dumps(towns, sort_keys=True, separators=(",", ":"))
    return hashlib.md5(canonical.encode("utf-8")).hexdigest()


def manifest() -> Dict[str, Any]:
    """Frozen manifest: rule, seed, capital, town list, hash, label."""
    return {
        "rule_version": RULE_VERSION,
        "seed": SEED,
        "capital": CAPITAL,
        "town_count": TOWN_COUNT,
        "towns": town_list(),
        "manifest_hash": MANIFEST_HASH,
        "label": MANIFEST_LABEL,
    }


def verify_manifest(candidate: Mapping[str, Any]) -> None:
    """Void the run on any manifest mismatch (T5 exact-set rule).

    Raises ValueError naming the first mismatch: rule version, seed,
    capital, town count, town list, hash, provenance, or label.
    """
    if candidate.get("rule_version") != RULE_VERSION:
        raise ValueError(
            f"manifest rule_version {candidate.get('rule_version')!r} "
            f"!= frozen {RULE_VERSION!r}; republication under a new "
            "version is required, never silent edit"
        )
    if candidate.get("seed") != SEED:
        raise ValueError(
            f"manifest seed {candidate.get('seed')!r} != frozen {SEED!r}"
        )
    if candidate.get("capital") is not None:
        raise ValueError(
            f"manifest capital {candidate.get('capital')!r} != None; "
            "Earth carries no single capital"
        )
    if candidate.get("town_count") != TOWN_COUNT:
        raise ValueError(
            f"manifest town_count {candidate.get('town_count')!r} "
            f"!= frozen {TOWN_COUNT}"
        )
    towns = candidate.get("towns")
    if not isinstance(towns, list) or len(towns) != TOWN_COUNT:
        raise ValueError(
            f"manifest town count != frozen {TOWN_COUNT}"
        )
    if towns != FROZEN_TOWNS:
        raise ValueError("manifest town list != frozen town list")
    if candidate.get("manifest_hash") != MANIFEST_HASH:
        raise ValueError("manifest hash != frozen manifest hash")
    if compute_manifest_hash(towns) != MANIFEST_HASH:
        raise ValueError("manifest hash does not match town list")
    for town in towns:
        if town.get("provenance") != PROVENANCE:
            raise ValueError(
                f"town {town.get('name')!r} provenance "
                f"{town.get('provenance')!r} != 'rule'"
            )
        if town.get("generated_fixture") is not True:
            raise ValueError(
                f"town {town.get('name')!r} missing generated_fixture label"
            )
        if town.get("label") != MANIFEST_LABEL:
            raise ValueError(
                f"town {town.get('name')!r} label != fixture label"
            )


def town_cells(grid: Any) -> List[TownCell]:
    """Attach every fixture town to its cell by rule (T3).

    Reads the grid fields for each town's cell (is_land, elevation) and
    attaches through TownCell with provenance "rule". Raises ValueError
    if a town's cell is not land, if its elevation falls outside the
    published band, or if cell_for_town disagrees with the frozen cell.
    """
    cells: List[TownCell] = []
    for town in FROZEN_TOWNS:
        cell_id = town["cell_id"]
        if not grid.is_land(cell_id):
            raise ValueError(
                f"town {town['name']!r} cell {cell_id} is not land"
            )
        elev = grid.elevation_of(cell_id)
        if elev is None or not (ELEVATION_MIN_M <= elev <= ELEVATION_MAX_M):
            raise ValueError(
                f"town {town['name']!r} cell {cell_id} elevation "
                f"{elev!r} outside published band"
            )
        lat, lon = cell_center(cell_id)
        if (lat, lon) != (town["lat"], town["lon"]):
            raise ValueError(
                f"town {town['name']!r} centre {(lat, lon)} != frozen "
                f"({town['lat']}, {town['lon']})"
            )
        probe = SimpleNamespace(lat=lat, lon=lon)
        attached = cell_for_town(grid, probe)
        if attached != cell_id:
            raise ValueError(
                f"town {town['name']!r} attaches to cell {attached!r} "
                f"!= frozen cell {cell_id}"
            )
        cells.append(
            TownCell(
                town_name=town["name"],
                cell_id=cell_id,
                lat=lat,
                lon=lon,
                provenance=PROVENANCE,
            )
        )
    return cells


def assert_cohorts_seeded(cohorts: Mapping[str, Any]) -> None:
    """Void the run if any fixture town lacks seeded cohorts (T4).

    Check-only: seeds nothing. Verifies per-town totals AND
    shares, not presence only, against the frozen pinned
    populations and INITIAL_SHARES. This is a
    construction-time check: call after seeding and before
    day 1, before any natural_change step. Names every
    missing town; names every town whose cohorts are not
    real seeded TownCohorts or whose total or shares
    mismatch. DemographicsWorld itself raises KeyError for
    a town with no cohorts; this check names every missing
    town before any natural_change step.
    """
    from world_sim.demographics import INITIAL_SHARES

    missing = [name for name in town_names() if name not in cohorts]
    if missing:
        raise ValueError(
            f"fixture towns without seeded cohorts: {missing}; "
            "seed cohorts at formation before any natural_change step, "
            "else the run voids"
        )
    pinned = pinned_populations()
    bad: List[str] = []
    for name in town_names():
        tc = cohorts[name]
        try:
            total = float(tc.total)
            counts = tc.counts
        except (AttributeError, TypeError):
            bad.append(
                f"{name}: cohorts value is not seeded TownCohorts")
            continue
        expected_total = float(pinned[name])
        if abs(total - expected_total) > 1e-6:
            bad.append(
                f"{name}: total {total} != pinned {expected_total}")
            continue
        for cohort in INITIAL_SHARES:
            try:
                share = float(counts[cohort]) / total if total > 0 else 0.0
            except (KeyError, TypeError):
                bad.append(f"{name}: cohort {cohort!r} missing")
                break
            if abs(share - INITIAL_SHARES[cohort]) > 1e-9:
                bad.append(
                    f"{name}: cohort {cohort!r} share {share} "
                    f"!= {INITIAL_SHARES[cohort]}")
                break
    if bad:
        raise ValueError(
            "fixture towns with unseeded or mismatched cohorts: "
            f"{bad}; seed cohorts at formation before any "
            "natural_change step, else the run voids"
        )


def a2_town_set(manifest_candidate: Optional[Mapping[str, Any]] = None) -> List[str]:
    """A2 town names for the D20 run: the frozen fixture set only.

    Late-forming towns stay excluded from A2 during D20 (T4, T5).
    """
    candidate = manifest_candidate if manifest_candidate is not None else manifest()
    verify_manifest(candidate)
    return [town["name"] for town in candidate["towns"]]

"""Tests for the BailPrisonWorld._find_obj cache (optimisation
Tier A item 1, pure engineering, no rule change).

The cache must return exactly what the uncached walk returns,
preserve insertion order (dict, never a set of strings), rebuild
when the chain root changes, survive a pickle round-trip, and
not depend on PYTHONHASHSEED.  No existing test is modified.
"""

import json
import os
import pickle
import subprocess
import sys

import pytest

from world_sim.bail_prison import BailPrisonWorld
from world_sim.migration_settlement import MigrationSettlementWorld

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Small inline pilot used by the multi-seed test: build a world,
# run 15 days with the standard day-22 coal event not yet
# reached (so this is a pure determinism check, not a baseline
# run), and print a JSON snapshot of totals + bail summary.
_PILOT = (
    "import json, sys; "
    "sys.path.insert(0, sys.argv[1]); "
    "from world_sim.bail_prison import BailPrisonWorld; "
    "w = BailPrisonWorld(seed=20261024); "
    "w.run(15); "
    "t = w.totals(); s = w.bail_summary(); "
    "print(json.dumps({"
    "'ops': len(w.cw.operations), "
    "'capital': round(w.cw.capital, 2), "
    "'demo': round(t['demo_pkg_total_population'], 4), "
    "'settlements': t['settlements_operating'], "
    "'settlement_pop': t['settlements_population'], "
    "'bail_set': s['bail_set'], 'bail_posted': s['bail_posted'], "
    "'cache_hits': w._find_cache_hits, "
    "'cache_misses': w._find_cache_misses}, sort_keys=True))"
)


def _walk_first(world, type_name):
    for obj in world._walk():
        if type(obj).__name__ == type_name:
            return obj
    return None


def test_cache_hit_miss_and_same_object():
    world = BailPrisonWorld(seed=20261024)
    assert world._find_cache_hits == 0
    assert world._find_cache_misses == 0
    sec = world._find_obj("SecurityForcesWorld")
    assert sec is not None
    assert sec is _walk_first(world, "SecurityForcesWorld")
    assert world._find_cache_misses == 1
    assert world._find_cache_hits == 0
    # Second lookup: a hit, same object, no new walk.
    assert world._find_obj("SecurityForcesWorld") is sec
    assert world._find_cache_hits == 1
    assert world._find_cache_misses == 1


def test_cache_miss_for_absent_type_is_cached_as_none():
    world = BailPrisonWorld(seed=20261024)
    assert world._find_obj("NoSuchWorldXYZ") is None
    assert world._find_cache_misses == 1
    assert world._find_obj("NoSuchWorldXYZ") is None
    assert world._find_cache_hits == 1
    assert world._find_cache_misses == 1


def test_cached_result_equals_uncached_walk_for_all_lookups():
    world = BailPrisonWorld(seed=20261024)
    for name in ("SecurityForcesWorld", "EconomyWorld",
                 "MissingGapsWorld", "MigrationSettlementWorld",
                 "NoSuchWorldXYZ"):
        assert world._find_obj(name) is _walk_first(world, name), name


def test_cache_rebuilds_when_chain_root_replaced():
    world = BailPrisonWorld(seed=20261024)
    old_sec = world._find_obj("SecurityForcesWorld")
    assert old_sec is not None
    misses_before = world._find_cache_misses
    # Replace the chain root (as tests do on fresh worlds):
    # the id(base) key changes, so the cache must rebuild
    # and return the NEW chain's object, not the old one.
    world.base = MigrationSettlementWorld(seed=20261024)
    new_sec = world._find_obj("SecurityForcesWorld")
    assert new_sec is not None
    assert new_sec is not old_sec
    assert new_sec is _walk_first(world, "SecurityForcesWorld")
    assert world._find_cache_misses == misses_before + 1


def test_explicit_invalidation_rebuilds():
    world = BailPrisonWorld(seed=20261024)
    world._find_obj("EconomyWorld")
    assert world._find_cache_misses == 1
    world._invalidate_find_cache()
    assert world._find_cache == {}
    assert world._find_cache_hits == 0
    assert world._find_cache_misses == 0
    econ = world._find_obj("EconomyWorld")
    assert econ is _walk_first(world, "EconomyWorld")
    assert world._find_cache_misses == 1


def test_cache_insertion_order_preserved():
    world = BailPrisonWorld(seed=20261024)
    order = ["EconomyWorld", "SecurityForcesWorld", "MissingGapsWorld"]
    for name in order:
        world._find_obj(name)
    keys = [k[1] for k in world._find_cache.keys()]
    assert keys == order
    # A repeat lookup is a hit and must not reorder the cache.
    world._find_obj("EconomyWorld")
    assert [k[1] for k in world._find_cache.keys()] == order
    # The cache is a dict, never a set of strings.
    assert isinstance(world._find_cache, dict)


def test_cache_survives_pickle_round_trip():
    world = BailPrisonWorld(seed=20261024)
    world.run(5)
    world._find_obj("SecurityForcesWorld")
    blob = pickle.dumps(world)
    loaded = pickle.loads(blob)
    # The loaded world's lookup must return the loaded
    # graph's own layer object (found by a fresh walk of
    # the loaded graph), never the pre-pickle object.
    sec = loaded._find_obj("SecurityForcesWorld")
    assert sec is _walk_first(loaded, "SecurityForcesWorld")
    assert sec is not world._find_obj("SecurityForcesWorld")
    assert loaded._find_obj("EconomyWorld") is \
        _walk_first(loaded, "EconomyWorld")


def test_cache_used_on_step_path():
    world = BailPrisonWorld(seed=20261024)
    world.run(5)
    # step() calls _sec() and _self_post_limit() daily;
    # after day 1 both are cached, so hits must dominate.
    assert world._find_cache_hits > world._find_cache_misses
    assert world._find_cache_hits > 0


def _run_pilot(hashseed):
    env = dict(os.environ)
    env["PYTHONHASHSEED"] = str(hashseed)
    result = subprocess.run(
        [sys.executable, "-c", _PILOT, ROOT],
        capture_output=True, text=True, env=env, timeout=600)
    assert result.returncode == 0, result.stdout + result.stderr
    return json.loads(result.stdout.strip().splitlines()[-1])


def test_multi_seed_determinism():
    # At least two different PYTHONHASHSEED values must
    # reproduce the same snapshot exactly, including the
    # cache hit/miss counts (which are deterministic
    # because the cache is a dict, not a set).
    snap0 = _run_pilot(0)
    snap42 = _run_pilot(42)
    assert snap0 == snap42
    assert snap0["cache_hits"] > 0

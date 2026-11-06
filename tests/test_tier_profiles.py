"""Step 7 tiering tests: profiles, stamp, refusal, A2, A8, harness.

A10 exception, stated: schema pins in existing tests are
re-stamped 7 -> 8 by this build, exactly as Steps 5, 6 and
land ice re-stamped theirs. No other existing assertion
is changed by this build; the verifier adjudicates the pins.
"""
from world_sim.neutral_gen import (
    TOWN_IRON,
)

import json

import pytest

from world_sim.earth_world import manifest as earth_manifest
from world_sim.persistence.checkpoint import (
    CHECKPOINT_SCHEMA_VERSION,
    CheckpointStore,
    schema_refusals,
    validate_tier_stamp,
)
from world_sim.tier_profiles import (
    DEFAULT_TIER,
    FALLBACK_FIRST,
    FALLBACK_NEVER,
    FALLBACK_SECOND,
    NON_COARSENABLE_SUBSYSTEMS,
    PROFILE_VERSION,
    TIER_NAMES,
    TierChangeError,
    TierRun,
    a2_check,
    a8_check,
    aggregate_block,
    check_budget,
    d20_harness_definition,
    downscale,
    get_profile,
    list_profiles,
    sea_level_invariant,
    validate_profile,
)


def test_four_profiles_exact_fields_and_multipliers():
    profiles = list_profiles()
    assert [p["tier_name"] for p in profiles] == ["Max", "High", "Balanced", "Low"]
    assert DEFAULT_TIER == "Max"
    for profile in profiles:
        assert set(profile) == {
            "tier_name", "profile_version", "resolution_multiplier",
            "cadences", "aggregation_rules", "non_coarsenable_subsystems",
        }
        assert profile["profile_version"] == PROFILE_VERSION
        validate_profile(profile)
    multipliers = {p["tier_name"]: p["resolution_multiplier"] for p in profiles}
    assert multipliers == {"Max": 1, "High": 1, "Balanced": 2, "Low": 3}


def test_profiles_cover_all_34_families_and_high_equals_max_cadence():
    for profile in list_profiles():
        assert len(profile["cadences"]) == 34
        assert len(profile["aggregation_rules"]) == 34
    max_p = get_profile("Max")
    high_p = get_profile("High")
    assert high_p["cadences"] == max_p["cadences"]
    assert high_p["aggregation_rules"] == max_p["aggregation_rules"]
    # Filed RQ-2 spot checks: vegetation coarsens, weather does not.
    assert max_p["cadences"]["EC-3 vegetation herbs, fibre, forest"] == "D"
    assert get_profile("Balanced")["cadences"]["EC-3 vegetation herbs, fibre, forest"] == "7R"
    assert get_profile("Low")["cadences"]["EC-3 vegetation herbs, fibre, forest"] == "30R"
    assert get_profile("Low")["cadences"]["EC-1 cloud"] == "D"
    assert get_profile("Low")["cadences"]["DI genesis scans"] == "D"
    assert get_profile("Balanced")["aggregation_rules"]["OC-1 SST"] == "MEAN"


def test_non_coarsenable_list_explicit_and_identical_all_tiers():
    assert len(NON_COARSENABLE_SUBSYSTEMS) == 10
    for profile in list_profiles():
        assert profile["non_coarsenable_subsystems"] == list(NON_COARSENABLE_SUBSYSTEMS)
    assert "Seam, aquifer, geothermal per-site potential" in NON_COARSENABLE_SUBSYSTEMS
    assert "Sea-level thermal plus melt exact invariant" in NON_COARSENABLE_SUBSYSTEMS


def test_get_profile_returns_copy_and_unknown_tier_refused():
    profile = get_profile("Max")
    profile["cadences"]["EC-1 cloud"] = "changed"
    assert get_profile("Max")["cadences"]["EC-1 cloud"] == "D"
    with pytest.raises(ValueError):
        get_profile("Ultra")


def test_downscale_never_mutates_base_and_wrong_block_size_refused():
    base = [1.0, 3.0, 5.0, 7.0]
    assert downscale(base, "Balanced", "MEAN") == 4.0
    assert downscale(base, "Balanced", "SUM") == 16.0
    assert downscale(base, "Balanced", "MAX") == 7.0
    assert downscale(base, "Balanced", "END-OF-PERIOD") == 7.0
    assert base == [1.0, 3.0, 5.0, 7.0]
    assert downscale([2.5], "Max", "MEAN") == 2.5
    with pytest.raises(ValueError):
        downscale([1.0, 2.0], "Balanced", "MEAN")
    with pytest.raises(ValueError):
        downscale([1.0] * 4, "Low", "MEAN")
    assert aggregate_block([2.0, 4.0], "MEAN", weights=[3.0, 1.0]) == 2.5


def test_tier_run_stamp_at_creation_and_mid_run_change_refused():
    run = TierRun("Balanced")
    assert run.day == 0
    assert run.stamp["tier_name"] == "Balanced"
    assert run.stamp["created_before_day_1"] is True
    stamp = run.stamp
    stamp["tier_name"] = "Low"
    assert run.stamp["tier_name"] == "Balanced"
    run.set_tier("Balanced")  # Same tier is a no-op, not a change.
    with pytest.raises(TierChangeError):
        run.set_tier("Low")
    run.advance_day()
    assert run.day == 1
    with pytest.raises(TierChangeError):
        run.set_tier("Max")


def test_checkpoint_schema_8_stamp_carried_and_pre_tier_refused(tmp_path):
    assert CHECKPOINT_SCHEMA_VERSION == 8
    store = CheckpointStore(str(tmp_path))
    run = TierRun()
    path = store.save("stamped", {"world_mode": "earth", "tier_stamp": run.stamp})
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved["schema_version"] == 8
    assert saved["tier_stamp"]["tier_name"] == "Max"
    assert store.load("stamped")["tier_stamp"]["tier_name"] == "Max"
    with pytest.raises(ValueError):
        validate_tier_stamp({"tier_name": "Max"})
    # Pre-tier schemas 1 through 7 are refused, refusal recorded.
    before = len(schema_refusals)
    for old in (1, 4, 7):
        old_path = tmp_path / f"old{old}.json"
        old_path.write_text(json.dumps(
            {"schema_version": old, "checkpoint_id": f"old{old}",
             "world_mode": "earth"}), encoding="utf-8")
        with pytest.raises(ValueError):
            store.load(f"old{old}")
    assert len(schema_refusals) == before + 3
    assert schema_refusals[-1]["schema_version"] == 7


def test_a2_band_80_percent_and_planet_mean_10_percent():
    max_rates = {f"town{i}": 10.0 for i in range(10)}
    lower = {f"town{i}": 12.0 for i in range(10)}  # Inside 25 percent.
    result = a2_check(max_rates, lower)
    assert result["fraction_inside_band"] == 1.0
    assert result["verdict"] is False  # Planet mean up 20 percent, over 10 percent.
    lower2 = dict(lower)
    lower2["town0"] = 20.0  # Outside band: 9 of 10 inside is still 90 percent.
    result2 = a2_check(max_rates, lower2)
    assert result2["fraction_inside_band"] == 0.9
    lower3 = {f"town{i}": 20.0 for i in range(10)}
    assert a2_check(max_rates, lower3)["verdict"] is False
    with pytest.raises(ValueError):
        a2_check({"a": 1.0}, {"b": 1.0})


def test_a8_tolerance_and_small_total_absolute_rule():
    assert a8_check(100.0, 100.9)["verdict"] is True
    assert a8_check(100.0, 101.1)["verdict"] is False
    assert a8_check(0.0, 5e-10)["verdict"] is True  # Below 1e-12: 1e-9 absolute.
    assert a8_check(0.0, 5e-9)["verdict"] is False
    assert sea_level_invariant(2.0, 3.0, 5.0) is True
    assert sea_level_invariant(2.0, 3.0, 5.001) is False


def test_budget_refusal_names_caps():
    assert check_budget(100.0, 50.0)["total_cap_s_per_day"] == 180.0
    with pytest.raises(ValueError, match="180"):
        check_budget(181.0, 50.0)
    with pytest.raises(ValueError, match="60"):
        check_budget(100.0, 61.0)


def test_fallback_order_and_d20_harness_not_ready():
    assert FALLBACK_FIRST == ("deep", "carbon", "reef", "succession")
    assert FALLBACK_SECOND == ("vegetation", "wildlife", "fish", "SST", "ice")
    assert "weather" in FALLBACK_NEVER
    harness = d20_harness_definition()
    assert harness["world_mode"] == "earth"
    assert harness["seed"] == 20261024
    assert harness["tier"] == "Max"
    assert harness["measurement"]["threshold"] == 3.0
    assert harness["field_family_count"] == 34
    assert harness["step_time_definition"] == "wall time of world.step() only"
    assert "checkpoint writes" in harness["excluded_from_step_time"]
    assert harness["ready_for_360_day"] is False
    assert harness["town_set"] == earth_manifest()["towns"]
    assert harness["capital"] is None
    assert not any("S6-X1" in blocker for blocker in harness["blockers"])
    assert any("probe" in blocker for blocker in harness["blockers"])
    # the first entry scaffolding towns are not the D20 target: they must
    # not appear as the harness town set or capital.
    assert harness["town_set"] != TOWN_IRON
    assert TOWN_IRON not in str(harness["town_set"])
    assert TOWN_IRON not in str(harness["capital"])

"""Targeted tests for the D20 harness runner only (run_d20.py).

Serial only, no xdist: the harness reads the shared seed
directory and steps the named chain. Run targeted tests with
PYTHONHASHSEED=0. No full-suite run belongs to this step.
End-to-end smoke runs go through a subprocess with
PYTHONHASHSEED=0 exported, so the F6 labelling assertions
hold in any suite environment. The harness is check-only
wiring: it never re-runs assert_cohorts_seeded daily, never
catches the fixture war-death ValueError, and never touches
world_sim/ production code.
"""

import copy
import csv
import importlib.util
import json
import os
import pathlib
import subprocess
import sys

import pytest

from world_sim.demographics import INITIAL_SHARES

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]


def _load_runner():
    spec = importlib.util.spec_from_file_location(
        "run_d20", REPO_ROOT / "runners" / "run_d20.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


runner = _load_runner()


def test_manifest_matches_frozen():
    manifest = runner.frozen_manifest()
    assert manifest["rule_version"] == "earth-fixture-v1"
    assert manifest["seed"] == 20261024
    assert manifest["capital"] is None
    assert manifest["town_count"] == 32
    assert len(manifest["towns"]) == 32
    assert manifest["manifest_hash"] == "522202a7f84d369d87470316217fd377"
    runner.earth_world.verify_manifest(manifest)


def test_require_deterministic_hashing():
    runner.require_deterministic_hashing(0)
    with pytest.raises(runner.D20Void, match="PYTHONHASHSEED"):
        runner.require_deterministic_hashing(1)


def test_validate_preconditions_rejects_tampered_manifest(monkeypatch):
    # The hashing gate is tested separately above; bypass it here
    # so the manifest checks run in any suite environment.
    monkeypatch.setattr(runner, "require_deterministic_hashing", lambda flag: None)
    manifest = runner.frozen_manifest()
    tampered = copy.deepcopy(manifest)
    tampered["towns"][0]["cell_id"] += 1
    with pytest.raises(runner.D20Void, match="manifest mismatch"):
        runner.validate_preconditions(tampered)
    tampered = copy.deepcopy(manifest)
    tampered["manifest_hash"] = "0" * 32
    with pytest.raises(runner.D20Void, match="manifest mismatch"):
        runner.validate_preconditions(tampered)
    tampered = copy.deepcopy(manifest)
    tampered["seed"] = 20261025
    with pytest.raises(runner.D20Void, match="manifest mismatch"):
        runner.validate_preconditions(tampered)


def test_validate_preconditions_rejects_wrong_schema(monkeypatch):
    monkeypatch.setattr(runner, "require_deterministic_hashing", lambda flag: None)
    monkeypatch.setattr(runner, "CHECKPOINT_SCHEMA_VERSION", 7)
    with pytest.raises(runner.D20Void, match="schema"):
        runner.validate_preconditions(runner.frozen_manifest())


def test_validate_preconditions_accepts_frozen(monkeypatch):
    monkeypatch.setattr(runner, "require_deterministic_hashing", lambda flag: None)
    harness = runner.validate_preconditions(runner.frozen_manifest())
    assert harness["ready_for_360_day"] is False


def test_refuses_nonempty_output_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(runner, "require_deterministic_hashing", lambda flag: None)
    output_dir = tmp_path / "vault"
    output_dir.mkdir()
    (output_dir / "sentinel.txt").write_text("evidence", encoding="utf-8")
    with pytest.raises(runner.D20Void, match="non-empty"):
        runner.run_d20(3, output_dir)
    assert (output_dir / "sentinel.txt").read_text(encoding="utf-8") == "evidence"


def test_build_chain_seeds_fixture_cohorts_and_land_ice():
    """build_chain seeds the fixture store at construction, before day 1."""
    _economy, env, _grid, cells, demo = runner.build_chain()
    assert len(cells) == 32
    assert getattr(env, "land_ice", None) is not None
    names = runner.earth_world.town_names()
    assert sorted(demo.fixture_cohorts) == sorted(names)
    for name in names:
        tc = demo.fixture_cohorts[name]
        assert abs(tc.total - 10000.0) <= 1e-6
        for cohort, share in INITIAL_SHARES.items():
            assert abs(tc.counts[cohort] / tc.total - share) <= 1e-9
    assert runner.check_cohorts(demo) == sorted(names)


def test_check_cohorts_reads_fixture_store_not_cohorts():
    """Emptying fixture_cohorts voids even when demo.cohorts is full."""
    _economy, _env, _grid, _cells, demo = runner.build_chain()
    assert runner.check_cohorts(demo) == sorted(
        runner.earth_world.town_names()
    )
    demo.cohorts = dict(demo.fixture_cohorts)
    demo.fixture_cohorts = {}
    with pytest.raises(runner.D20Void, match="cohort"):
        runner.check_cohorts(demo)


def test_window_means_gate_math():
    """Ratio and gate verdict from fabricated daily rows, no chain."""
    daily = [
        {"day": day, "step_seconds": 1.0 if day <= 15 else 2.0}
        for day in range(1, 361)
    ]
    early, late, ratio, gate = runner.window_means(daily, 360)
    assert early == pytest.approx(1.0)
    assert late == pytest.approx(2.0)
    assert ratio == pytest.approx(2.0)
    assert gate == "PASS"
    daily = [
        {"day": day, "step_seconds": 1.0 if day <= 15 else 4.0}
        for day in range(1, 361)
    ]
    _early, _late, ratio, gate = runner.window_means(daily, 360)
    assert ratio == pytest.approx(4.0)
    assert gate == "FAIL"
    _early, _late, ratio, gate = runner.window_means(daily[:75], 75)
    assert ratio is None
    assert gate == "NOT_MEASURED"


def test_sea_level_invariant_assert_fires_on_tampered_value():
    """The daily assert passes live, then voids on a tampered sea level."""
    economy, env, _grid, _cells, _demo = runner.build_chain()
    economy.step()
    day = economy.day
    diff = runner.check_sea_level_invariant(env, day)
    assert diff <= 1e-12
    ocean = runner.ocean_of(env)
    assert ocean is not None
    assert getattr(env, "land_ice", None) is not None
    ocean.sea_level_m = ocean.sea_level_m + 1.0
    with pytest.raises(runner.D20Void, match="invariant breached"):
        runner.check_sea_level_invariant(env, day)


class _RaisingEconomy:
    """Step raises the Q4 ValueError; nothing may swallow it."""

    day = 1

    def step(self):
        raise ValueError("unknown place: fixture war death routing bug")


def test_step_days_propagates_value_error_uncaught(tmp_path):
    """A step ValueError propagates out of step_days, never swallowed."""
    _economy, _env, grid, cells, demo = runner.build_chain()
    daily, town_rain, timings = [], [], []
    with pytest.raises(ValueError, match="routing bug"):
        runner.step_days(
            _RaisingEconomy(), demo, cells, grid, 3, _env,
            tmp_path / "FixtureConservation.csv", daily, town_rain, timings,
        )
    assert daily == []
    assert town_rain == []
    assert timings == []


def test_run_marks_partial_vault_fail_on_step_error(tmp_path, monkeypatch):
    """Q4: a step error ends the run; the partial vault is marked FAIL."""
    monkeypatch.setattr(runner, "require_deterministic_hashing", lambda flag: None)

    def _raising(*args, **kwargs):
        raise ValueError("unknown place: fixture war death routing bug")

    monkeypatch.setattr(runner, "step_days", _raising)
    output_dir = tmp_path / "vault"
    with pytest.raises(ValueError, match="routing bug"):
        runner.run_d20(3, output_dir)
    record = json.loads((output_dir / "manifest.json").read_text(encoding="utf-8"))
    assert record["verdict"] == "FAIL"
    assert record["days_stepped"] == 0
    assert "routing bug" in (record["reason"] or "")
    summary = (output_dir / "RunSummary.md").read_text(encoding="utf-8")
    assert "Verdict: FAIL." in summary


def test_run_marks_partial_vault_void_on_invariant_breach(tmp_path, monkeypatch):
    """An invariant breach voids; the partial vault is marked VOID."""
    monkeypatch.setattr(runner, "require_deterministic_hashing", lambda flag: None)

    def _voiding(*args, **kwargs):
        raise runner.D20Void("sea-level invariant breached on day 1")

    monkeypatch.setattr(runner, "step_days", _voiding)
    output_dir = tmp_path / "vault"
    with pytest.raises(runner.D20Void, match="invariant breached"):
        runner.run_d20(3, output_dir)
    record = json.loads((output_dir / "manifest.json").read_text(encoding="utf-8"))
    assert record["verdict"] == "VOID"
    assert record["days_stepped"] == 0
    summary = (output_dir / "RunSummary.md").read_text(encoding="utf-8")
    assert "Verdict: VOID." in summary


def test_main_rejects_nonfrozen_seed(tmp_path):
    assert runner.main([
        "--days", "3",
        "--output-dir", str(tmp_path / "vault"),
        "--seed", "20261025",
    ]) == 2
    assert not (tmp_path / "vault").exists()


def _run_smoke_cli(output_dir):
    env = dict(os.environ)
    env["PYTHONHASHSEED"] = "0"
    completed = subprocess.run(
        [sys.executable, str(REPO_ROOT / "runners" / "run_d20.py"),
         "--days", "3", "--output-dir", str(output_dir)],
        cwd=REPO_ROOT, env=env, capture_output=True, text=True, timeout=300,
    )
    assert completed.returncode == 0, completed.stderr
    return completed


def test_d20_smoke_three_days_live(tmp_path):
    """Live 3-day smoke via the CLI: conservation CSV, F6 labels, no stubs."""
    first = tmp_path / "first"
    second = tmp_path / "second"
    _run_smoke_cli(first)
    record = json.loads((first / "manifest.json").read_text(encoding="utf-8"))
    assert record["verdict"] == "SMOKE_OK"
    assert record["days_stepped"] == 3
    assert record["smoke"] is True
    assert record["tier"] == "Max"
    assert record["checkpoint_schema_version"] == 8
    assert record["ready_for_360_day"] is False
    assert record["a2_cross_tier_verdict"] == "NOT_RUN"
    assert record["a8_conservation_verdict"] == "NOT_MEASURED"
    assert record["sea_level_invariant"] == "MEASURED"
    assert record["fixture_conservation_verdict"] == "PASS"
    assert record["d20_ratio"] is None
    assert record["d20_gate_verdict"] == "NOT_MEASURED"
    assert record["early_window_days_1_15_mean_step_seconds"] is None
    assert record["late_window_days_301_360_mean_step_seconds"] is None
    assert not record["hash_randomization"]
    expected_hash = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=REPO_ROOT,
        capture_output=True, text=True, timeout=30,
    ).stdout.strip()
    assert record["commit_hash"] == expected_hash
    assert record["pythonhashseed"] == "0"
    assert record["j1_cohort_check"].startswith("PASS")
    assert "32 cohort towns" in record["j1_cohort_check"]
    assert record["manifest_hash"] == "522202a7f84d369d87470316217fd377"
    daily = (first / "DailyAggregates.csv").read_text(encoding="utf-8").splitlines()
    assert len(daily) == 4  # header + 3 days
    rain = (first / "TownDailyRainfall.csv").read_text(encoding="utf-8").splitlines()
    assert len(rain) == 97  # header + 32 towns x 3 days
    windows = (first / "TownRainfall30d.csv").read_text(encoding="utf-8").splitlines()
    assert len(windows) == 33  # header + 32 towns, one partial window
    assert "False" in windows[1]  # partial window, never scaled
    conservation = (first / "FixtureConservation.csv").read_text(
        encoding="utf-8").splitlines()
    assert len(conservation) == 97  # header + 32 towns x 3 days
    assert conservation[0] == "day,town,total,expected,diff"
    with open(first / "FixtureConservation.csv", encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            assert abs(float(row["diff"])) <= 1e-6
    assert record["population_identity_verdict"] == "PASS"
    identity = (first / "PopulationIdentity.csv").read_text(
        encoding="utf-8").splitlines()
    assert len(identity) == 106  # header + 35 towns x 3 days
    assert identity[0] == (
        "day,kind,town,cohort_sum,expected,town_population,remaining,"
        "natural_change,accounted_change,diff"
    )
    with open(first / "PopulationIdentity.csv", encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            assert abs(float(row["diff"])) <= 1e-6
            assert abs(float(row["cohort_sum"]) - float(row["expected"])) <= 1e-6
            if row["kind"] == "backbone":
                assert row["town_population"] != ""
            else:
                assert row["town_population"] == ""
    timings = (first / "StepTimings.csv").read_text(encoding="utf-8").splitlines()
    assert len(timings) == 4  # header + 3 days
    assert timings[0] == (
        "day,step_seconds,conservation_check_seconds,"
        "sea_level_check_seconds,fixture_conservation_verdict"
    )
    cells = json.loads((first / "town_cells.json").read_text(encoding="utf-8"))
    assert len(cells["town_cells"]) == 32
    assert all(c["provenance"] == "rule" for c in cells["town_cells"])
    summary = (first / "RunSummary.md").read_text(encoding="utf-8")
    assert "GENERATED FIXTURE" in summary
    assert "timing scaling only" in summary
    assert "3-year run" in summary
    assert "Sea-level invariant: MEASURED" in summary
    assert "1e-12" in summary
    assert "Fixture conservation: PASS" in summary
    assert "Population identity (F2): PASS" in summary
    assert "D20 ratio: NOT_MEASURED" in summary
    assert "decomposition" in summary
    assert f"Commit hash: {expected_hash}." in summary
    assert "PYTHONHASHSEED: 0." in summary
    # Determinism: a second identical smoke run is byte-identical
    # except wall-clock step seconds, which are timing, not state.
    _run_smoke_cli(second)
    for name in ("manifest.json", "TownDailyRainfall.csv",
                 "TownRainfall30d.csv", "town_cells.json", "RunSummary.md",
                 "FixtureConservation.csv", "PopulationIdentity.csv"):
        assert (first / name).read_bytes() == (second / name).read_bytes(), name

    def _daily(path):
        with open(path, encoding="utf-8", newline="") as fh:
            return list(csv.DictReader(fh))

    rows_a, rows_b = _daily(first / "DailyAggregates.csv"), _daily(second / "DailyAggregates.csv")
    assert len(rows_a) == len(rows_b) == 3
    for row_a, row_b in zip(rows_a, rows_b):
        assert float(row_a["step_seconds"]) > 0.0
        assert float(row_b["step_seconds"]) > 0.0
        for key in ("day", "population_total", "union_town_count",
                    "fixture_town_count", "rain_mean_fixture_towns"):
            assert row_a[key] == row_b[key], key

"""Forward-only checkpoint / resume for long runs.

These tests prove resume, not rollback: a resumed run
continues forward with the SAME seed/config and must
match an uninterrupted run.  Two live worlds must NOT
be stepped interleaved in one process for this
comparison (that diverged during development for a
shared-state reason that does not affect real resume,
which always runs in a fresh process with one world).
The simulated-kill test therefore uses SEPARATE
subprocesses and compares snapshot FILES, never two
live worlds in one process.

No test runs 360 days in the suite, and no test runs
3,600 days.  Checkpoint cost at pilot length is a
diagnostic for the main agent, not a suite test.
"""
from world_sim.neutral_gen import (
    CAPITAL_TOWN,
    TOWN_GRAIN,
    TOWN_IRON,
)

import csv
import json
import pickle
import subprocess
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from runners.run_long_run import MONTHLY_KEYS, run_long_run
from world_sim.checkpoint import (
    CheckpointConfigError,
    find_latest,
    load_checkpoint,
    metadata_for,
    migrate_checkpoint_v1_to_v2,
    provenance_of,
    save_checkpoint,
    verify_config,
)
from world_sim.population_traits import PopulationTraitsWorld


def _world(days):
    w = PopulationTraitsWorld(seed=20261024, expansion_mode="population_growth",
                              capital_town=CAPITAL_TOWN)
    for day in range(1, days + 1):
        if day == 22:
            try:
                w.cw.towns[TOWN_IRON].resources["coal"] = 100
            except Exception:
                pass
        w.step()
    return w


def _harness_state_for(w):
    # Minimal harness state for a round-trip test: the
    # real harness state is built by run_long_run; here
    # only the fields load/save must preserve are checked.
    return {
        "initial_trade_stock": 0.0,
        "initial_stage": 0.0,
        "monthly_rows": [],
        "year_snaps": [],
        "identity_rows": [],
        "thresholds": {},
        "threshold_log": [],
        "timings": [(w.day, 0.01)],
        "prev_collapsed": set(),
        "prev_settlements": {},
        "acc_sums": {k: 0.0 for k in MONTHLY_KEYS},
        "acc_count": 0,
        "acc_last": None,
    }


def test_checkpoint_save_load_roundtrip(tmp_path):
    w = _world(5)
    info = save_checkpoint(tmp_path / "ckpt", w, _harness_state_for(w))
    assert info["day"] == 5
    assert info["size_bytes"] > 0
    assert Path(info["path"]).exists()
    assert Path(info["sidecar"]).exists()
    meta = metadata_for(Path(info["path"]))
    assert meta["day"] == 5
    assert meta["seed"] == 20261024
    assert meta["expansion_mode"] == "population_growth"
    assert meta["capital_town"] == CAPITAL_TOWN
    verify_config(meta, seed=20261024, expansion_mode="population_growth",
                  capital_town=CAPITAL_TOWN)
    w2, hs, meta2 = load_checkpoint(Path(info["path"]))
    assert w2.day == 5
    assert meta2["day"] == 5
    assert w2.totals() == w.totals()
    assert hs["timings"] == [(5, 0.01)]


def test_checkpoint_provenance_roundtrips(tmp_path):
    w = _world(5)
    info = save_checkpoint(tmp_path / "ckpt", w, _harness_state_for(w),
                           provenance={"commit": "ce44a60deadbeef", "run_id": "run-1"})
    meta = metadata_for(Path(info["path"]))
    assert meta["format_version"] == 2
    assert meta["commit"] == "ce44a60deadbeef"
    assert meta["run_id"] == "run-1"
    assert provenance_of(meta) == {"commit": "ce44a60deadbeef", "run_id": "run-1"}
    verify_config(meta, seed=20261024, expansion_mode="population_growth",
                  capital_town=CAPITAL_TOWN)
    _w2, _hs, meta2 = load_checkpoint(Path(info["path"]))
    assert meta2["commit"] == "ce44a60deadbeef"
    assert meta2["run_id"] == "run-1"
    assert provenance_of(meta2) == {"commit": "ce44a60deadbeef", "run_id": "run-1"}


def test_checkpoint_no_provenance_loads_unchanged(tmp_path):
    w = _world(5)
    info = save_checkpoint(tmp_path / "ckpt", w, _harness_state_for(w))
    meta = metadata_for(Path(info["path"]))
    assert "commit" not in meta
    assert "run_id" not in meta
    assert provenance_of(meta) == {"commit": None, "run_id": None}
    verify_config(meta, seed=20261024, expansion_mode="population_growth",
                  capital_town=CAPITAL_TOWN)
    _w2, _hs, meta2 = load_checkpoint(Path(info["path"]))
    assert "commit" not in meta2
    assert "run_id" not in meta2
    assert provenance_of(meta2) == {"commit": None, "run_id": None}


def test_checkpoint_old_format_sidecar_loads_unchanged(tmp_path):
    # An old-format sidecar carries no provenance keys at
    # all; rewriting one over a fresh save must load
    # exactly as before, with provenance reading None.
    w = _world(5)
    info = save_checkpoint(tmp_path / "ckpt", w, _harness_state_for(w))
    sidecar = Path(info["sidecar"])
    old = {"format_version": 2, "day": 5, "seed": 20261024,
           "expansion_mode": "population_growth",
           "capital_town": CAPITAL_TOWN, "coal_event": "day-22",
           "world_mode": None, "write_seconds": 0.0,
           "size_bytes": info["size_bytes"]}
    sidecar.write_text(json.dumps(old, indent=2, sort_keys=True))
    meta = metadata_for(Path(info["path"]))
    assert meta == old
    assert provenance_of(meta) == {"commit": None, "run_id": None}
    verify_config(meta, seed=20261024, expansion_mode="population_growth",
                  capital_town=CAPITAL_TOWN)
    w2, _hs, meta2 = load_checkpoint(Path(info["path"]))
    assert w2.day == 5
    assert meta2 == old


def test_checkpoint_config_mismatch_refuses(tmp_path):
    w = _world(5)
    info = save_checkpoint(tmp_path / "ckpt", w, _harness_state_for(w))
    meta = metadata_for(Path(info["path"]))
    with pytest.raises(CheckpointConfigError):
        verify_config(meta, seed=99999999, expansion_mode="population_growth",
                      capital_town=CAPITAL_TOWN)
    with pytest.raises(CheckpointConfigError):
        verify_config(meta, seed=20261024, expansion_mode="pressure",
                      capital_town=CAPITAL_TOWN)
    with pytest.raises(CheckpointConfigError):
        verify_config(meta, seed=20261024, expansion_mode="population_growth",
                      capital_town=TOWN_GRAIN)
    # run_long_run resume with a mismatched seed also refuses.
    with pytest.raises(CheckpointConfigError):
        run_long_run(30, tmp_path / "out", progress_path=tmp_path / "prog.log",
                     seed=99999999, verbose=False, resume_from=tmp_path / "ckpt")


def test_verify_config_refuses_format_version_1():
    # Q3 bar: the checkpoint.py:351-353 refusal branch fires
    # on a format-version-1 sidecar even when seed, mode, and
    # capital all match. Version 1 is refused as-is; only the
    # sanctioned migration may carry it to version 2.
    meta = {"format_version": 1, "day": 5, "seed": 20261024,
            "expansion_mode": "population_growth",
            "capital_town": CAPITAL_TOWN, "coal_event": "day-22",
            "world_mode": None, "write_seconds": 0.0, "size_bytes": 0}
    with pytest.raises(CheckpointConfigError):
        verify_config(meta, seed=20261024, expansion_mode="population_growth",
                      capital_town=CAPITAL_TOWN)


def test_migrate_v1_checkpoint_to_v2_roundtrip(tmp_path):
    # Q3: a format-version-1 checkpoint with pre-rename
    # vespera module references migrates to version 2, and
    # the migrated checkpoint passes verify_config and
    # round-trips. The source pair is untouched.
    from world_sim.demographics import TownCohorts
    src = tmp_path / "v1"
    src.mkdir()
    tc = TownCohorts(name="Probe Town")
    tc.day = 5
    # Forge the pre-rename reference: the pickler validates
    # the class module at dump time, so a stub vespera module
    # tree carrying the real class stands in for it, then is
    # removed. The stored bytes reference
    # vespera.demographics.TownCohorts exactly as a real v1
    # checkpoint does.
    import sys
    import types
    old_module = TownCohorts.__module__
    vespera_mod = types.ModuleType("vespera")
    vespera_demo = types.ModuleType("vespera.demographics")
    vespera_demo.TownCohorts = TownCohorts
    vespera_mod.demographics = vespera_demo
    try:
        sys.modules["vespera"] = vespera_mod
        sys.modules["vespera.demographics"] = vespera_demo
        TownCohorts.__module__ = "vespera.demographics"
        payload = {"version": 1, "world": tc, "harness": {"timings": []}}
        pkl = src / "ckpt_day000005.pkl"
        with open(pkl, "wb") as fh:
            pickle.dump(payload, fh, protocol=4)
    finally:
        TownCohorts.__module__ = old_module
        sys.modules.pop("vespera", None)
        sys.modules.pop("vespera.demographics", None)
    sidecar = {"format_version": 1, "day": 5, "seed": 20261024,
               "expansion_mode": "population_growth",
               "capital_town": CAPITAL_TOWN, "coal_event": "day-22",
               "world_mode": None, "write_seconds": 0.0,
               "size_bytes": pkl.stat().st_size}
    (src / "ckpt_day000005.json").write_text(json.dumps(sidecar))
    meta = metadata_for(pkl)
    assert meta["format_version"] == 1
    with pytest.raises(CheckpointConfigError):
        verify_config(meta, seed=20261024, expansion_mode="population_growth",
                      capital_town=CAPITAL_TOWN)
    info = migrate_checkpoint_v1_to_v2(pkl, tmp_path / "v2")
    assert info["day"] == 5
    assert metadata_for(pkl)["format_version"] == 1
    meta2 = metadata_for(Path(info["path"]))
    assert meta2["format_version"] == 2
    verify_config(meta2, seed=20261024, expansion_mode="population_growth",
                  capital_town=CAPITAL_TOWN)
    w2, hs, _meta2 = load_checkpoint(Path(info["path"]))
    assert w2.day == 5
    assert w2.name == "Probe Town"
    assert hs == {"timings": []}


def test_migrate_refuses_non_v1_and_mismatched_config(tmp_path):
    # Migration is version-1-only and checks seed/mode/capital
    # exactly like verify_config; anything else is refused.
    w = _world(5)
    info = save_checkpoint(tmp_path / "ckpt", w, _harness_state_for(w))
    with pytest.raises(CheckpointConfigError):
        migrate_checkpoint_v1_to_v2(Path(info["path"]), tmp_path / "out")
    # A v1 sidecar with the wrong seed is refused, not migrated.
    from world_sim.demographics import TownCohorts
    src = tmp_path / "v1bad"
    src.mkdir()
    tc = TownCohorts(name="Bad Seed Town")
    tc.day = 5
    pkl = src / "ckpt_day000005.pkl"
    with open(pkl, "wb") as fh:
        pickle.dump({"version": 1, "world": tc,
                     "harness": {"timings": []}}, fh, protocol=4)
    sidecar = {"format_version": 1, "day": 5, "seed": 99999999,
               "expansion_mode": "population_growth",
               "capital_town": CAPITAL_TOWN, "coal_event": "day-22",
               "world_mode": None, "write_seconds": 0.0,
               "size_bytes": pkl.stat().st_size}
    (src / "ckpt_day000005.json").write_text(json.dumps(sidecar))
    with pytest.raises(CheckpointConfigError):
        migrate_checkpoint_v1_to_v2(pkl, tmp_path / "out2")


def test_checkpoint_latest_discovery_and_pruning(tmp_path):
    ckpt_dir = tmp_path / "ckpt"
    w = _world(5)
    # Save at day 5, then at day 30 via two separate worlds
    # (the day number comes from world.day, so step the
    # second world further; both are in tmp_path, never
    # evidence/runs/LongRun_Vault).
    save_checkpoint(ckpt_dir, w, _harness_state_for(w))
    w30 = _world(30)
    save_checkpoint(ckpt_dir, w30, _harness_state_for(w30))
    latest = find_latest(ckpt_dir)
    assert latest is not None
    assert metadata_for(latest)["day"] == 30
    # Pruning keeps only the latest two pairs; with two
    # checkpoints both remain, and a third would drop the
    # oldest -- proved by saving a day-60 checkpoint.
    w60 = _world(60)
    save_checkpoint(ckpt_dir, w60, _harness_state_for(w60))
    days = sorted(metadata_for(p)["day"] for p in ckpt_dir.glob("ckpt_day*.pkl"))
    assert days == [30, 60], days
    assert find_latest(ckpt_dir) is not None
    assert metadata_for(find_latest(ckpt_dir))["day"] == 60


def test_checkpoint_write_time_and_size(tmp_path):
    w = _world(30)
    t0 = time.perf_counter()
    info = save_checkpoint(tmp_path / "ckpt", w, _harness_state_for(w))
    dt = time.perf_counter() - t0
    # At day 30 the probe measured 1,309,443 bytes in
    # 0.071 s.  Allow generous bounds for machine variance
    # and for the harness state (which this test omits);
    # the point is that a checkpoint is megabytes, not
    # gigabytes, and sub-second at this length.
    assert 100_000 < info["size_bytes"] < 50_000_000
    assert dt < 10.0
    assert info["write_seconds"] < 10.0


def test_resume_refuses_when_already_at_target(tmp_path):
    result = run_long_run(30, tmp_path / "out", progress_path=tmp_path / "prog.log",
                          verbose=False, checkpoint_dir=tmp_path / "ckpt",
                          checkpoint_every=30)
    assert result["world"].day == 30
    with pytest.raises(ValueError):
        run_long_run(30, tmp_path / "out", progress_path=tmp_path / "prog.log",
                     verbose=False, checkpoint_dir=tmp_path / "ckpt",
                     resume_from=tmp_path / "ckpt")


def _run_cli(args, cwd):
    return subprocess.run([sys.executable, "runners/run_long_run.py"] + args,
                          cwd=str(cwd), capture_output=True, text=True, timeout=600)


def _read_csv(path):
    with open(path, newline="") as fh:
        return list(csv.DictReader(fh))


def test_simulated_kill_resume_matches_uninterrupted(tmp_path):
    """Simulated kill: run 30 days in one subprocess (which
    writes a month-boundary checkpoint), then resume to
    75 days in a NEW subprocess, and compare its monthly
    aggregates and threshold log to an uninterrupted
    75-day run in a third subprocess.  All outputs are
    under tmp_path, never evidence/runs/LongRun_Vault/."""
    root = Path(__file__).resolve().parent.parent
    # Segment 1: 30 days, checkpointing on.
    r1 = _run_cli(["--days", "30", "--output-dir", str(tmp_path / "resumed"),
                   "--progress-path", str(tmp_path / "prog_resumed.log"),
                   "--checkpoint-dir", str(tmp_path / "ckpt"),
                   "--checkpoint-every", "30", "--quiet"], root)
    assert r1.returncode == 0, r1.stdout + r1.stderr
    ckpts = list((tmp_path / "ckpt").glob("ckpt_day*.pkl"))
    assert len(ckpts) >= 1
    assert metadata_for(ckpts[0])["day"] == 30
    # Simulated kill is implicit: segment 1's process has
    # exited.  Segment 2: resume in a NEW process.
    r2 = _run_cli(["--days", "75", "--output-dir", str(tmp_path / "resumed"),
                   "--progress-path", str(tmp_path / "prog_resumed.log"),
                   "--checkpoint-dir", str(tmp_path / "ckpt"),
                   "--checkpoint-every", "30",
                   "--resume-from", str(tmp_path / "ckpt"), "--quiet"], root)
    assert r2.returncode == 0, r2.stdout + r2.stderr
    prog = (tmp_path / "prog_resumed.log").read_text()
    assert "RESUME from checkpoint day 30" in prog
    assert "RUN END" in prog
    # Control: uninterrupted 75 days, no resume.
    r3 = _run_cli(["--days", "75", "--output-dir", str(tmp_path / "control"),
                   "--progress-path", str(tmp_path / "prog_control.log"),
                   "--quiet"], root)
    assert r3.returncode == 0, r3.stdout + r3.stderr
    resumed_months = _read_csv(tmp_path / "resumed" / "MonthlyAggregates.csv")
    control_months = _read_csv(tmp_path / "control" / "MonthlyAggregates.csv")
    # 30 + 30 + 15 partial, with the first month NOT duplicated.
    assert len(resumed_months) == len(control_months) == 3, \
        (len(resumed_months), len(control_months))
    assert [m["month_end_day"] for m in resumed_months] == ["30", "60", "75"]
    for rm, cm in zip(resumed_months, control_months):
        for k in MONTHLY_KEYS:
            for suffix in ("_mean", "_end"):
                hv = float(rm[f"{k}{suffix}"])
                cv = float(cm[f"{k}{suffix}"])
                assert abs(hv - cv) <= 0.011, \
                    f"{k}{suffix}: resumed {hv} != control {cv}"
    resumed_log = _read_csv(tmp_path / "resumed" / "ThresholdLog.csv")
    control_log = _read_csv(tmp_path / "control" / "ThresholdLog.csv")
    # Crossed rows must match exactly (day/name/town/type);
    # still-0 rows are appended at the end in both runs.
    def crossed(rows):
        return sorted((r["day"], r["name"], r["town"], r["type"]) for r in rows
                      if r["status"] == "crossed")
    assert crossed(resumed_log) == crossed(control_log), \
        (crossed(resumed_log), crossed(control_log))

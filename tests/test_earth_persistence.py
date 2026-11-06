"""Earth Step 2: persistence + P-T1 (tribunal Q-1–Q-6 settled).

Covers: mode-conditional capital rule and world_mode stamps
(pickle sidecar + JSON snapshot), JSON schema 1 -> 2 with v1
refused and pickle FORMAT_VERSION is 2, the JSON grid
reference+fingerprint record (never a load path), no tier
stamp anywhere in Step 2, P-T1 archive serialise/restore
with salience preserved verbatim, and the pickle round trip
of a grid-carrying world across separate subprocesses
(the checkpoint header's resume-comparison discipline:
never two live worlds in one process).

PL-3 stamp-first deferred to Step 7; Step 2 schema carries
no tier stamp; pre-tier snapshots must not be cited as
tier-stamped planet figures.
"""
from world_sim.neutral_gen import (
    PRIMARY_COUNTRY_ID,
    TOWN_GRAIN,
    TOWN_IRON,
)
import json
import pickle
import re
import subprocess
import sys
from pathlib import Path

import pytest

from world_sim.checkpoint import (
    FORMAT_VERSION,
    CheckpointConfigError,
    attach_earth_grid,
    grid_of,
    load_checkpoint,
    metadata_for,
    save_checkpoint,
    verify_config,
)
from world_sim.earth_grid import ALL_FIELDS, NCELLS, EarthGrid, field_value
from world_sim.history_gen import (
    SALIENCE,
    HistoryEvent,
    HistorySkeleton,
    HistoryStore,
    seed_archive,
)
from world_sim.persistence.checkpoint import (
    CHECKPOINT_SCHEMA_VERSION,
    CheckpointStore,
    grid_reference_record,
    validate_snapshot_world_mode,
)

WORKTREE = Path(__file__).resolve().parents[1]


# ---------------------------------------------------------------- helpers
def make_grid(seed_version="test-seed-v1"):
    mask = [1 if i % 3 else 0 for i in range(NCELLS)]
    elevation = [100.0 if m else None for m in mask]
    bathymetry = [None if m else -2000.0 for m in mask]
    coastline = [1 if (m and i % 5 == 0) else 0 for i, m in enumerate(mask)]
    return EarthGrid(mask, elevation, bathymetry, coastline, seed_version)


class _Holder:
    """Minimal world stand-in for persistence proofs: only
    ``day`` (checkpoint discipline) and the attached grid."""

    def __init__(self, day, grid=None):
        self.day = day
        self.earth_grid = grid
        self.town_cell = None


def _earth_meta(tmp_path, **kwargs):
    holder = _Holder(30)
    info = save_checkpoint(tmp_path / "ckpt", holder, {"run": "step2"},
                           seed=20261024,
                           expansion_mode="population_growth", **kwargs)
    return metadata_for(Path(info["path"]))


def _history_store():
    event = HistoryEvent(event_id="e1", kind="famine", start_year=-50,
                         end_year=-48, places=(TOWN_IRON,), actors=(),
                         magnitude_band="LOW", effects={}, trace_refs={})
    skeleton = HistorySkeleton(
        seed=20261024, depth_years=100, events=[event],
        base_populations={}, base_resources={}, base_influences={},
        influence_values={}, population_deltas={}, tariff_levels={},
        depletion={}, country_founding_year={})
    chronicle = {"e1": "A famine struck."}
    archive = seed_archive(skeleton, chronicle)
    return HistoryStore(skeleton=skeleton, chronicle=chronicle,
                        report={}, archive=archive)


def _archive_entries(store):
    return [(e["event_id"], e["kind"], e["salience"], e["chronicle_text"])
            for e in store.archive.entries]


# ---------------------------------------------------------------- Q-1 capital
def test_legacy_sidecar_behaviour_unchanged(tmp_path):
    meta = _earth_meta(tmp_path)
    assert meta["capital_town"] == TOWN_IRON
    assert meta["coal_event"] == "day-22"
    assert meta["world_mode"] is None
    verify_config(meta, seed=20261024, expansion_mode="population_growth",
                  capital_town=TOWN_IRON)
    with pytest.raises(CheckpointConfigError):
        verify_config(meta, seed=20261024, expansion_mode="population_growth",
                      capital_town=TOWN_GRAIN)


def test_earth_sidecar_null_capital_and_no_day22(tmp_path):
    meta = _earth_meta(tmp_path, capital_town=None, world_mode="earth")
    assert meta["capital_town"] is None
    assert meta["coal_event"] is None
    assert meta["world_mode"] == "earth"
    verify_config(meta, seed=20261024, expansion_mode="population_growth",
                  capital_town=None, world_mode="earth")
    # (b) any capital string on an earth sidecar is refused
    # before any pickle load.
    bad_capital = dict(meta, capital_town=TOWN_IRON)
    with pytest.raises(CheckpointConfigError):
        verify_config(bad_capital, seed=20261024,
                      expansion_mode="population_growth",
                      capital_town=None, world_mode="earth")
    # (d) a day-22 claim on an earth sidecar is refused.
    bad_coal = dict(meta, coal_event="day-22")
    with pytest.raises(CheckpointConfigError):
        verify_config(bad_coal, seed=20261024,
                      expansion_mode="population_growth",
                      capital_town=None, world_mode="earth")
    # An earth checkpoint with a capital is refused at
    # write time, fail-loud, not at verify time.
    with pytest.raises(CheckpointConfigError):
        _earth_meta(tmp_path, capital_town=TOWN_IRON, world_mode="earth")


def test_generated_sidecar_capital_nullable(tmp_path):
    meta = _earth_meta(tmp_path, capital_town=None, world_mode="generated")
    verify_config(meta, seed=20261024, expansion_mode="population_growth",
                  capital_town=TOWN_IRON, world_mode="generated")
    meta2 = _earth_meta(tmp_path, capital_town=TOWN_IRON,
                        world_mode="generated")
    verify_config(meta2, seed=20261024, expansion_mode="population_growth",
                  capital_town=TOWN_IRON, world_mode="generated")
    with pytest.raises(CheckpointConfigError):
        verify_config(meta2, seed=20261024, expansion_mode="population_growth",
                      capital_town=TOWN_GRAIN, world_mode="generated")


# ---------------------------------------------------------------- Q-2 world_mode
def test_world_mode_unknown_and_case_refused(tmp_path):
    meta = _earth_meta(tmp_path, capital_town=None, world_mode="earth")
    for bad in ("Earth", PRIMARY_COUNTRY_ID, "EARTH", "not_a_world"):
        with pytest.raises(CheckpointConfigError):
            verify_config(dict(meta, world_mode=bad), seed=20261024,
                          expansion_mode="population_growth",
                          capital_town=None, world_mode="earth")
    with pytest.raises(CheckpointConfigError):
        _earth_meta(tmp_path, world_mode="Earth")


def test_world_mode_mismatch_refused(tmp_path):
    meta = _earth_meta(tmp_path, capital_town=None, world_mode="earth")
    with pytest.raises(CheckpointConfigError):
        verify_config(meta, seed=20261024, expansion_mode="population_growth",
                      capital_town=None, world_mode="generated")
    # A legacy caller (world_mode=None, legacy-only)
    # resuming an earth checkpoint is refused outright.
    with pytest.raises(CheckpointConfigError):
        verify_config(meta, seed=20261024, expansion_mode="population_growth",
                      capital_town=TOWN_IRON)


def test_sidecar_and_json_carry_same_world_mode(tmp_path):
    holder = _Holder(30, make_grid())
    info = save_checkpoint(tmp_path / "ckpt", holder, {"run": "step2"},
                           seed=20261024, expansion_mode="population_growth",
                           capital_town=None, world_mode="earth")
    sidecar_mode = metadata_for(Path(info["path"]))["world_mode"]
    store = CheckpointStore(str(tmp_path / "json"))
    record = grid_reference_record(holder.earth_grid, "earth")
    store.save("cp1", {"world_mode": "earth", "grid": record})
    doc = store.load("cp1", expected_world_mode="earth")
    assert sidecar_mode == doc["world_mode"] == doc["grid"]["world_mode"] == "earth"
    with pytest.raises(ValueError):
        store.load("cp1", expected_world_mode="generated")


# ---------------------------------------------------------------- Q-3 versions
def test_json_schema_v2_and_v1_refused(tmp_path):
    # Step 3 tribunal (Q-3/Q-5): schema bumped 2 -> 3 for the
    # planet-stocks reference fields; old versions are refused.
    # Step 5 (R5-11(f)): bumped 4 -> 5; land ice (Q6): 5 -> 6.
    # Step 7: bumped 7 -> 8.
    assert CHECKPOINT_SCHEMA_VERSION == 8
    store = CheckpointStore(str(tmp_path / "json"))
    store.save("new", {"world_mode": "earth", "grid": None})
    doc = store.load("new")
    assert doc["schema_version"] == 8
    # Hand-written schema-1 through schema-6 documents
    # are refused (Step 4 bumped the schema 3 -> 4, Step 5 4 -> 5,
    # land ice 5 -> 6, Step 6 6 -> 7).
    for old_version in (1, 2, 3, 4, 5, 6):
        path = store.path_for(f"old{old_version}")
        path.write_text(json.dumps({"schema_version": old_version,
                                    "checkpoint_id": f"old{old_version}"}))
        with pytest.raises(ValueError):
            store.load(f"old{old_version}")


def test_pickle_payload_keys_and_format_stay_2(tmp_path):
    holder = _Holder(30, make_grid())
    info = save_checkpoint(tmp_path / "ckpt", holder, {"run": "step2"},
                           seed=20261024, expansion_mode="population_growth",
                           capital_town=None, world_mode="earth")
    assert FORMAT_VERSION == 2
    assert metadata_for(Path(info["path"]))["format_version"] == 2
    with open(info["path"], "rb") as fh:
        payload = pickle.load(fh)
    assert set(payload) == {"version", "world", "harness"}
    assert payload["version"] == 2


# ---------------------------------------------------------------- Q-5 grid record
def test_grid_reference_record_shape_and_no_path(tmp_path):
    grid = make_grid()
    grid.step(10)
    record = grid_reference_record(grid, "earth")
    assert set(record) == {"world_mode", "seed_version", "grid_day",
                           "field_snapshot_hash", "land_cells",
                           "coastline_cells"}
    assert record["world_mode"] == "earth"
    assert record["seed_version"] == "test-seed-v1"
    assert record["grid_day"] == 10
    assert record["field_snapshot_hash"] == grid.field_snapshot_hash()
    assert record["land_cells"] == sum(grid.mask)
    assert record["coastline_cells"] == sum(grid.coastline)
    for key, value in record.items():
        assert "path" not in key and "dir" not in key and "location" not in key
        assert not (isinstance(value, str) and "/" in value)
    with pytest.raises(ValueError):
        grid_reference_record(grid, "Earth")


def test_json_snapshot_load_materialises_no_grid(tmp_path):
    grid = make_grid()
    grid.step(10)
    store = CheckpointStore(str(tmp_path / "json"))
    store.save("cp1", {"world_mode": "earth",
                       "grid": grid_reference_record(grid, "earth")})
    doc = store.load("cp1")
    # The load result is a plain record: no grid object is
    # materialised from the reference, and the reference
    # is never dereferenced into a file read.
    assert isinstance(doc["grid"], dict)
    assert doc["grid"]["field_snapshot_hash"] == grid.field_snapshot_hash()
    assert not any(isinstance(v, EarthGrid) for v in doc.values())


def test_gridless_json_snapshot_null_grid(tmp_path):
    store = CheckpointStore(str(tmp_path / "json"))
    store.save("cp1", {"world_mode": "earth", "grid": None})
    doc = store.load("cp1", expected_world_mode="earth")
    assert doc["grid"] is None
    # A snapshot with no world_mode at all and no expected
    # mode still loads (entity snapshots, pre-Step-2 callers).
    store.save("cp2", {"run": {"world_seed": 1}})
    assert store.load("cp2")["run"] == {"world_seed": 1}
    # But an expected mode against a modeless document refuses.
    with pytest.raises(ValueError):
        store.load("cp2", expected_world_mode="earth")


def test_json_unknown_world_mode_refused_at_both_boundaries(tmp_path):
    store = CheckpointStore(str(tmp_path / "json"))
    with pytest.raises(ValueError):
        store.save("bad", {"world_mode": "Earth", "grid": None})
    path = store.path_for("bad2")
    path.write_text(json.dumps({"schema_version": 4, "checkpoint_id": "bad2",
                                "world_mode": PRIMARY_COUNTRY_ID, "grid": None}))
    with pytest.raises(ValueError):
        store.load("bad2")
    with pytest.raises(ValueError):
        validate_snapshot_world_mode({"world_mode": "earth",
                                      "grid": {"world_mode": "generated"}})


# ---------------------------------------------------------------- Q-4 tier stamp
# Step 7 SPENDS the Q-4 premise for one file only: Step 7 lands
# the tier stamp in world_sim/persistence/checkpoint.py (schema 8).
# The guard below is narrowed, not deleted: the stamp must
# still not leak into the pickle path (world_sim/checkpoint.py)
# or history_gen.py, and an unstamped snapshot must still
# carry no tier key. Verifier adjudicates this narrowing.
def test_tier_stamp_step7_only_in_persistence_checkpoint(tmp_path):
    # Scoped to world_sim source, mirroring Leg A's
    # world_sim-only grep scope: this test file itself holds
    # the search strings, as Leg A's test holds its own.
    for name in ("world_sim/checkpoint.py",
                 "world_sim/history_gen.py"):
        text = (WORKTREE / name).read_text()
        assert "tier_stamp" not in text
        assert "tier_profile" not in text
    step7_text = (WORKTREE / "world_sim/persistence/checkpoint.py").read_text()
    assert "TIER_STAMP_FIELD" in step7_text
    assert "CHECKPOINT_SCHEMA_VERSION = 8" in step7_text
    store = CheckpointStore(str(tmp_path / "json"))
    grid = make_grid()
    store.save("cp1", {"world_mode": "earth",
                       "grid": grid_reference_record(grid, "earth")})
    doc = store.load("cp1")

    def _keys(obj):
        if isinstance(obj, dict):
            for key, value in obj.items():
                yield key
                yield from _keys(value)
        elif isinstance(obj, list):
            for item in obj:
                yield from _keys(item)

    assert not any("tier" in str(key) for key in _keys(doc))


def test_no_builtin_hash_in_new_code():
    for name in ("world_sim/checkpoint.py",
                 "world_sim/persistence/checkpoint.py",
                 "world_sim/history_gen.py"):
        text = (WORKTREE / name).read_text()
        assert not re.search(r"(?<![\w.])hash\(", text), name


def test_two_store_rule_in_both_headers():
    for name in ("world_sim/checkpoint.py",
                 "world_sim/persistence/checkpoint.py"):
        text = (WORKTREE / name).read_text()
        assert "two-checkpoint-stores rule" in text


# ---------------------------------------------------------------- P-T1 (Q-6)
def test_history_archive_roundtrip_and_stability():
    store = _history_store()
    blob = store.to_dict()
    assert blob["archive"] is not None
    restored = HistoryStore.from_dict(blob)
    assert _archive_entries(restored) == _archive_entries(store)
    assert restored.chronicle == store.chronicle
    assert restored.skeleton.seed == store.skeleton.seed
    again = HistoryStore.from_dict(restored.to_dict())
    assert _archive_entries(again) == _archive_entries(store)
    # A second restore from the same blob cannot duplicate.
    restored2 = HistoryStore.from_dict(blob)
    assert len(restored2.archive.entries) == len(store.archive.entries)


def test_history_archive_salience_verbatim_and_mapping_change(monkeypatch):
    store = _history_store()
    store.archive.bulk_insert_history([{
        "event_id": "e2", "kind": "famine", "magnitude_band": "LOW",
        "salience": 0.42, "chronicle_text": "A hard winter.",
        "places": [], "actors": []}])
    blob = store.to_dict()
    # The band mapping moves between save and restore: the
    # verbatim salience must survive, not reset to the band.
    monkeypatch.setitem(SALIENCE, "LOW", 0.99)
    restored = HistoryStore.from_dict(blob)
    by_id = {e["event_id"]: e for e in restored.archive.entries}
    assert by_id["e1"]["salience"] == 0.25
    assert by_id["e2"]["salience"] == 0.42
    # An entry with NO salience falls back to the band
    # mapping at restore (legacy fallback, documented).
    store2 = _history_store()
    store2.archive.entries.append({"event_id": "e3", "kind": "plague",
                                   "magnitude_band": "LOW",
                                   "chronicle_text": "No salience stored."})
    restored2 = HistoryStore.from_dict(store2.to_dict())
    by_id2 = {e["event_id"]: e for e in restored2.archive.entries}
    assert by_id2["e3"]["salience"] == 0.99


def test_history_store_without_archive_roundtrips():
    store = _history_store()
    store.archive = None
    blob = store.to_dict()
    assert blob["archive"] is None
    restored = HistoryStore.from_dict(blob)
    assert restored.archive is None


# ---------------------------------------------------------------- A1 + A7 subprocess
_A1_SCRIPT = '''
import json, sys
from pathlib import Path
sys.path.insert(0, r"{worktree}")
from world_sim.checkpoint import (
    load_checkpoint, metadata_for, save_checkpoint, verify_config)
from world_sim.earth_grid import ALL_FIELDS, NCELLS, EarthGrid, field_value

class Holder:
    def __init__(self, day, grid):
        self.day = day
        self.earth_grid = grid
        self.town_cell = None

def make_grid():
    mask = [1 if i % 3 else 0 for i in range(NCELLS)]
    elevation = [100.0 if m else None for m in mask]
    bathymetry = [None if m else -2000.0 for m in mask]
    coastline = [1 if (m and i % 5 == 0) else 0 for i, m in enumerate(mask)]
    return EarthGrid(mask, elevation, bathymetry, coastline, "test-seed-v1")

def sample(grid):
    cells = [0, 1, 100, 1000, 32400, 64799]
    return {{f"{{f}}:{{c}}": field_value(f, c, grid.day)
             for f in ALL_FIELDS for c in cells}}

def dump(grid, town_cell):
    return {{"day": grid.day, "seed_version": grid.seed_version,
             "mask": grid.mask, "elevation": grid.elevation,
             "bathymetry": grid.bathymetry, "coastline": grid.coastline,
             "samples": sample(grid), "town_cell": town_cell}}

mode, ckpt_dir, out_path = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3])
if mode == "save":
    holder = Holder(0, make_grid())
    holder.earth_grid.step(30)
    holder.day = 30
    save_checkpoint(ckpt_dir, holder, {{"run": "step2-a1"}}, seed=20261024,
                    expansion_mode="population_growth", capital_town=None,
                    world_mode="earth")
    out_path.write_text(json.dumps(dump(holder.earth_grid, holder.town_cell)))
else:
    pkl = next(Path(ckpt_dir).glob("ckpt_day*.pkl"))
    meta = metadata_for(pkl)
    verify_config(meta, seed=20261024, expansion_mode="population_growth",
                  capital_town=None, world_mode="earth")
    world, hs, meta2 = load_checkpoint(pkl)
    assert hs == {{"run": "step2-a1"}}
    assert world.day == 30
    grid = world.earth_grid
    out = dump(grid, world.town_cell)
    grid.step(30)
    out["samples_day60"] = sample(grid)
    out_path.write_text(json.dumps(out))
'''


def test_pickle_roundtrip_grid_across_subprocesses(tmp_path):
    script = tmp_path / "a1_script.py"
    script.write_text(_A1_SCRIPT.format(worktree=str(WORKTREE)))
    ckpt_dir = tmp_path / "ckpt"
    before_path = tmp_path / "before.json"
    after_path = tmp_path / "after.json"
    subprocess.run([sys.executable, str(script), "save", str(ckpt_dir),
                    str(before_path)], check=True, cwd=str(WORKTREE))
    subprocess.run([sys.executable, str(script), "resume", str(ckpt_dir),
                    str(after_path)], check=True, cwd=str(WORKTREE))
    before = json.loads(before_path.read_text())
    after = json.loads(after_path.read_text())
    assert after["day"] == 30
    assert after["seed_version"] == before["seed_version"] == "test-seed-v1"
    assert after["mask"] == before["mask"]
    assert after["elevation"] == before["elevation"]
    assert after["bathymetry"] == before["bathymetry"]
    assert after["coastline"] == before["coastline"]
    assert after["samples"] == before["samples"]
    # A7: a None town-cell attachment round-trips as None;
    # the build never fabricates coordinates for it.
    assert before["town_cell"] is None and after["town_cell"] is None
    # Resumed grid stepped to day 60 reproduces the pure
    # field function exactly.
    expected60 = {f"{f}:{c}": field_value(f, c, 60)
                  for f in ALL_FIELDS for c in [0, 1, 100, 1000, 32400, 64799]}
    assert after["samples_day60"] == expected60


def test_attach_earth_grid_helper():
    holder = _Holder(0)
    assert grid_of(holder) is None
    grid = make_grid()
    attach_earth_grid(holder, grid)
    assert grid_of(holder) is grid

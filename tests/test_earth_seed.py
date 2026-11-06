"""Seed-vs-script test (Step 1, tribunal Ruling 4, C-PL-5).

Leg A — sole reader, static + dynamic:
  Static: grep every ``world_sim/**/*.py`` file for the seed directory
  name and the ``EARTH_SEED_DIR`` env var name. The ONLY files allowed
  to contain them are ``world_sim/earth_seed.py`` (the sole reader) and
  this test file itself. Any other hit fails.
  Import graph: no file other than this test may import
  ``world_sim.earth_seed`` — generation is invoked through the test or
  through Step 2's persistence entry point, never by runtime modules.
  Dynamic: generate a grid, step it 30 days with the seed present
  (control hash); generate again, rename the seed directory out of
  reach, step 30 days, hash again. Hashes must be byte-identical —
  stepping reads no seed, so a frozen map cannot hide behind a
  re-read, and a missing seed cannot change a running world.

Leg B — forbiddens (all must hold):
  (a) no climate labels: the generated grid has no baseline attribute
      and no field label carries a climate-zone name;
  (b) no hand-placed towns: every town-cell mapping produced by the
      API carries provenance "rule" or "test-scaffold", never "seed";
      the API rejects any other provenance;
  (c) no frozen fields: time-varying fields change across days;
  (d) no scripted real events: no scripted-event identifier exists
      in ``world_sim/`` (HISTORICAL_EVENTS / SCRIPTED_EVENTS /
      REAL_WORLD_EVENTS — zero hits).

Also asserted: provenance.json completeness (three components with
source/version/retrieval date/licence/native resolution), validation
records present (mask-mismatch list present even if empty, elevation
aggregation check, climate baseline record), derived arrays at full
1-degree length, and the land fraction inside a sanity band
(0.25–0.35; Earth's land fraction is ~0.29 — a wildly different
value means the ingest produced garbage, not Earth).
"""

import json
import os
import pathlib
import re
import shutil

import pytest

from world_sim import earth_seed
from world_sim.earth_grid import (
    ALL_FIELDS,
    ATTACH_PROVENANCES,
    NCELLS,
    attach_town,
    cell_id_for,
    field_value,
)


REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
SEED_DIR = pathlib.Path(earth_seed.seed_dir())
COPY_DIR = SEED_DIR.parent / (SEED_DIR.name + ".copy-for-test")
HIDDEN_DIR = COPY_DIR.parent / (COPY_DIR.name + ".hidden-for-test")


def _world_sim_py_files():
    return sorted((REPO_ROOT / "world_sim").rglob("*.py"))


def test_leg_a_static_sole_reader():
    """Only earth_seed.py (and this test) may name the seed artifact."""
    allowed = {"world_sim/earth_seed.py", "tests/test_earth_seed.py"}
    for path in _world_sim_py_files():
        text = path.read_text(encoding="utf-8")
        for marker in ("earth-seed-v1", "EARTH_SEED_DIR"):
            if marker in text:
                assert path.name == "earth_seed.py", (
                    f"{path.relative_to(REPO_ROOT)} names the seed artifact "
                    f"({marker!r}) but is not the sole reader"
                )


def test_leg_a_import_graph():
    """No runtime module imports the seed reader."""
    import_pattern = re.compile(
        r"^\s*(?:from\s+world_sim\.earth_seed\s+import|from\s+\.earth_seed\s+import"
        r"|import\s+world_sim\.earth_seed|import\s+earth_seed)\b",
        re.MULTILINE,
    )
    for path in _world_sim_py_files():
        if path.name == "earth_seed.py":
            continue
        text = path.read_text(encoding="utf-8")
        assert not import_pattern.search(text), (
            f"{path.relative_to(REPO_ROOT)} imports the seed reader"
        )


def test_seed_artifact_provenance_and_derived_complete():
    provenance = earth_seed.check_provenance_complete(str(SEED_DIR))
    assert provenance["seed_version"] == earth_seed.SEED_VERSION
    derived_path = SEED_DIR / "derived" / "grid_1deg.json"
    assert derived_path.is_file()
    with open(derived_path, encoding="utf-8") as fh:
        data = json.load(fh)
    for name in ("mask", "elevation", "bathymetry", "coastline"):
        assert len(data[name]) == NCELLS, f"derived {name} length"
    # Sanity band on Earth's land fraction (not a tribunal tolerance —
    # a garbage check on the ingest).
    land_fraction = sum(data["mask"]) / NCELLS
    assert 0.25 < land_fraction < 0.35, f"land fraction {land_fraction}"
    # Validation records present (mismatch list present even if empty).
    with open(SEED_DIR / "validation.json", encoding="utf-8") as fh:
        validation = json.load(fh)
    assert isinstance(validation["mask_mismatch_cell_ids"], list)
    assert validation["elevation_aggregation_check"]
    assert validation["climate_baseline_record"]


def test_leg_a_dynamic_seed_rename_byte_identical():
    """30-day run byte-identical with the seed renamed out of reach."""
    if HIDDEN_DIR.exists():
        shutil.rmtree(HIDDEN_DIR)
    if COPY_DIR.exists():
        shutil.rmtree(COPY_DIR)
    control = earth_seed.generate_earth_grid(str(SEED_DIR))
    assert control.seed_version == earth_seed.SEED_VERSION
    control.step(30)
    control_hash = control.field_snapshot_hash()

    # Rename a COPY, never the shared seed directory: renaming the
    # shared dir races concurrent readers under xdist (see gaps-log
    # seed-rename race entry). The trial world is generated from the
    # copy, so the rename-and-restore cycle proves the same property:
    # stepping reads no seed, and a missing seed cannot change a
    # running world.
    shutil.copytree(SEED_DIR, COPY_DIR)
    trial = earth_seed.generate_earth_grid(str(COPY_DIR))
    os.rename(COPY_DIR, HIDDEN_DIR)
    try:
        assert not COPY_DIR.exists(), "copy still reachable during trial"
        assert SEED_DIR.exists(), "shared seed dir moved during trial"
        trial.step(30)
        trial_hash = trial.field_snapshot_hash()
    finally:
        if HIDDEN_DIR.exists():
            os.rename(HIDDEN_DIR, COPY_DIR)
        if COPY_DIR.exists():
            shutil.rmtree(COPY_DIR)
    assert SEED_DIR.exists()
    assert not COPY_DIR.exists()
    assert not HIDDEN_DIR.exists()
    assert trial_hash == control_hash


def test_leg_b_no_climate_labels():
    grid = earth_seed.generate_earth_grid(str(SEED_DIR))
    assert not hasattr(grid, "baseline")
    assert "baseline" not in grid.__dict__
    # Field names are mechanics names only, never climate-zone labels.
    for field in ALL_FIELDS:
        assert field in ("cloud", "temp", "rain", "wind")


def test_step4_ocean_noise_field_removed():
    # Step 4 tribunal ruling 4 (A-OC1-3 item 5): the Step 1 ocean
    # noise field is deleted from the registry and replaced by OC-1
    # physics, not run beside it.
    from world_sim.earth_grid import ALL_FIELDS, FIELD_RANGES

    assert "ocean" not in ALL_FIELDS
    assert "ocean" not in FIELD_RANGES


def test_leg_b_no_hand_placed_towns():
    # API-produced mappings carry only the allowed provenances.
    rec = attach_town("RuleTown", 40.7, -74.0, provenance="rule")
    assert rec.provenance in ATTACH_PROVENANCES
    scaffold = attach_town("ScaffoldTown", 0.0, 0.0, provenance="test-scaffold")
    assert scaffold.provenance in ATTACH_PROVENANCES
    assert "seed" not in ATTACH_PROVENANCES
    # The API cannot produce a seed provenance at all.
    with pytest.raises(ValueError):
        attach_town("BadTown", 0.0, 0.0, provenance="seed")
    with pytest.raises(ValueError):
        attach_town("BadTown", 0.0, 0.0, provenance="seed-placement")
    # Mapping is a pure function of location.
    assert attach_town("A", 51.5, -0.1).cell_id == cell_id_for(51.5, -0.1)


def test_leg_b_no_frozen_fields():
    # Every time-varying field changes across a 30-day window for
    # at least one sampled cell (fields are computed per day, never
    # stored once and frozen).
    for field in ALL_FIELDS:
        changed = any(
            field_value(field, cell, 0) != field_value(field, cell, 29)
            for cell in range(0, NCELLS, 613)
        )
        assert changed, f"field {field} frozen across days"


def test_leg_b_no_scripted_real_events():
    """No scripted-event identifier exists anywhere in world_sim/."""
    forbidden = ("HISTORICAL_EVENTS", "SCRIPTED_EVENTS", "REAL_WORLD_EVENTS")
    hits = []
    for path in _world_sim_py_files():
        text = path.read_text(encoding="utf-8")
        for marker in forbidden:
            if marker in text:
                hits.append(f"{path.relative_to(REPO_ROOT)}: {marker}")
    assert hits == [], f"scripted real-event identifiers found: {hits}"

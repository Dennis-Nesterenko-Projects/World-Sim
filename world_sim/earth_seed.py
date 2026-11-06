"""Earth seed generation module (Step 1, planet programme, choice B).

SOLE READER of the Earth seed artifact. Tribunal Ruling 4 (Leg A)
enforces this: the suite greps ``world_sim/**/*.py`` for the seed
directory name and this module's path constant, and fails on any hit
outside this module and the seed-vs-script test. No other runtime
module may import this module's seed-reading function, and this
module's generation output (an ``EarthGrid``) never carries a
reference back to the artifact — worlds record only the seed
version string.

Artifact layout (``earth-seed-v1/``, default ``~/workspace/earth-seed-v1``,
overridable with ``EARTH_SEED_DIR``):
  native/     downloaded files at native resolution (ETOPO tiles,
              Natural Earth vectors, POWER CSVs) — INGEST INPUT ONLY,
              never read at generation or runtime.
  derived/    1-degree arrays produced by the recorded ingest script
              (``tools/ingest_earth_seed.py``): grid_1deg.json with
              mask, elevation, bathymetry, coastline cells.
  provenance.json  per-component source/version/retrieval date/
              licence/native resolution/ingestion parameters.
  validation.json  mask-mismatch list, elevation-aggregation check,
              climate-baseline record (POWER 1-degree means).

Generation reads derived/ + provenance.json ONLY. Native files are
read by the ingest script (outside ``world_sim/``), never by this
module — re-gridding to another resolution re-runs ingest, it never
re-ingests at runtime and never upscales a coarse grid.

Climate baselines (POWER) are VALIDATION ONLY (tribunal Ruling 1,
component C; Q-B-4 exception NOT invoked): they live in
validation.json, they never initialise fields, and this module never
attaches them to a generated grid. A generated ``EarthGrid`` has no
baseline attribute by construction.
"""

import json
import os
from typing import Any, Dict, Optional

from world_sim.earth_grid import EarthGrid, NCELLS

# Seed artifact identity. The suite greps for this directory name and
# this constant; keep both strings in this module (and the test) only.
SEED_DIR_NAME = "earth-seed-v1"
SEED_VERSION = "earth-seed-v1"
DEFAULT_SEED_DIR = os.path.expanduser("~/workspace/earth-seed-v1")

# Required provenance components (tribunal Ruling 1: three-component
# composite). Each must carry source, version, retrieval_date,
# licence, native_resolution.
REQUIRED_COMPONENTS = ("etopo_2022_bedrock", "natural_earth_10m", "nasa_power_climatology")


def seed_dir(explicit: Optional[str] = None) -> str:
    """Resolve the seed artifact directory.

    Precedence: explicit argument, ``EARTH_SEED_DIR`` env var, then
    the default workspace path. The test's dynamic leg renames this
    directory out of reach after generation.
    """
    if explicit:
        return explicit
    return os.environ.get("EARTH_SEED_DIR", DEFAULT_SEED_DIR)


def _load_json(path: str) -> Dict[str, Any]:
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def check_provenance_complete(directory: str) -> Dict[str, Any]:
    """Validate provenance.json + validation.json completeness.

    Returns the provenance record. Raises ValueError on any missing
    piece (missing file, missing component, missing field, missing
    validation record, absent mismatch list). The seed-vs-script
    test asserts this passes on the real artifact.
    """
    prov_path = os.path.join(directory, "provenance.json")
    val_path = os.path.join(directory, "validation.json")
    if not os.path.isfile(prov_path):
        raise ValueError(f"seed artifact missing provenance.json: {directory}")
    if not os.path.isfile(val_path):
        raise ValueError(f"seed artifact missing validation.json: {directory}")
    provenance = _load_json(prov_path)
    validation = _load_json(val_path)
    if provenance.get("seed_version") != SEED_VERSION:
        raise ValueError("provenance seed_version mismatch")
    components = provenance.get("components", {})
    for name in REQUIRED_COMPONENTS:
        comp = components.get(name)
        if comp is None:
            raise ValueError(f"provenance missing component: {name}")
        for field in ("source", "version", "retrieval_date", "licence", "native_resolution"):
            if not comp.get(field):
                raise ValueError(f"provenance component {name} missing {field}")
    if "mask_mismatch_cell_ids" not in validation:
        raise ValueError("validation.json missing mask_mismatch_cell_ids (must be present, possibly empty)")
    if "elevation_aggregation_check" not in validation:
        raise ValueError("validation.json missing elevation_aggregation_check")
    if "climate_baseline_record" not in validation:
        raise ValueError("validation.json missing climate_baseline_record")
    return provenance


def generate_earth_grid(directory: Optional[str] = None) -> EarthGrid:
    """Generate the runtime grid from the seed artifact (sole read).

    Reads derived/grid_1deg.json + provenance.json + validation.json
    from the artifact directory. Reads NO native file. Returns an
    EarthGrid whose static arrays are plain lists; the grid carries
    no path, no file handle, and no baseline back to the artifact,
    so stepping it after the artifact is renamed away is identical
    to stepping it with the artifact present (Leg A dynamic proof).
    """
    base = seed_dir(directory)
    check_provenance_complete(base)
    derived_path = os.path.join(base, "derived", "grid_1deg.json")
    if not os.path.isfile(derived_path):
        raise ValueError(f"seed artifact missing derived grid: {derived_path}")
    data = _load_json(derived_path)
    mask = data["mask"]
    elevation = data["elevation"]
    bathymetry = data["bathymetry"]
    coastline = data["coastline"]
    for name, arr in (("mask", mask), ("elevation", elevation),
                      ("bathymetry", bathymetry), ("coastline", coastline)):
        if len(arr) != NCELLS:
            raise ValueError(f"derived {name} has {len(arr)} entries, expected {NCELLS}")
    return EarthGrid(mask=mask, elevation=elevation, bathymetry=bathymetry,
                     coastline=coastline, seed_version=SEED_VERSION)


def seed_summary(directory: Optional[str] = None) -> Dict[str, Any]:
    """Provenance summary for a world record (version + components).

    Worlds record the seed version in their provenance (Step 2
    persists it); this is the only seed information a world carries.
    """
    base = seed_dir(directory)
    provenance = check_provenance_complete(base)
    return {
        "seed_version": SEED_VERSION,
        "components": {
            name: {
                "source": comp["source"],
                "version": comp["version"],
                "retrieval_date": comp["retrieval_date"],
                "licence": comp["licence"],
            }
            for name, comp in provenance["components"].items()
        },
    }

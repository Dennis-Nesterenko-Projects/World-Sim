"""Versioned, file-backed snapshots for recoverable World-Sim worlds.

STEP 2 — two-checkpoint-stores rule (stated here and in
``world_sim/checkpoint.py``):
  * Run-resume (forward-only, after system loss) uses
    ``world_sim/checkpoint.py`` — pickle + sidecar JSON.
    The Step 1 grid rides THAT path, inside the world
    graph.
  * THIS module is the inspectable committed-world JSON
    snapshot: the named-fields RECORD of a checkpoint,
    NOT a second resume path (filing decision P1).  Nothing
    here loads a world, and no code path may turn a
    snapshot's grid record into a file read: the record
    is provenance and identity only (tribunal Q-5).
  * ``world_mode`` is a SEPARATE snapshot field, never
    ``expansion_mode`` and never its values.  Values are
    exactly "earth" / "generated", case-sensitive.
    ``validate_snapshot_world_mode`` is the restore-side
    validation layer: ``load`` calls it on every document
    it reads, refusing unknown values and, when the caller
    passes an expected mode, any mismatch or any missing
    value.  A document that carries no ``world_mode`` at
    all (entity snapshots, pre-Step-2 callers) still loads
    when no mode is expected — absence is not a value.
  * Schema version 2 (tribunal Q-3): the snapshot gains
    the named fields (``world_mode`` + the grid record,
    see ``grid_reference_record``).  ``load`` rejects any
    other schema version, so pre-Step-2 schema-1
    documents are UNLOADABLE after Step 2.  No migration
    is built in Step 2; refusal is the policy, and the
    Step 2 evidence pack states this consequence plainly.
    (Step 2 sets the precedent of refusal, not migration;
    a general migration policy is a future decision.)
  * Schema version 3 (Step 3 tribunal, following Q-3/Q-5):
    the snapshot gains named summary/reference fields
    for Step 3 stock families (totals + fingerprint per
    family, see ``planet_stocks_reference_record``),
    NEVER full 64,800-cell arrays.  ``load`` rejects any
    other schema version, so schema-2 documents are
    UNLOADABLE after Step 3 — same refusal policy, stated
    plainly.  No tier stamp (Step 7 owns it, Q-4).
  * PL-3 stamp-first deferred to Step 7; Step 2 schema
    carries no tier stamp; pre-tier snapshots must not
    be cited as tier-stamped planet figures.  No tier
    field, value, or mapping exists in this module.
  * No Step 6 wiring, no RQ-9 coastal move, no Q-B-3
    geometry, no Q-B-4 exception, no map-generator
    dependency, no forcing.  Snapshots record what a
    world carries; they create nothing.
"""
from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any, Dict, Optional


# Step 4 bumped the JSON schema 3 -> 4 (ruling 5: no generic
# schema extension point). Step 5 bumped it 4 -> 5 (R5-11(f)).
# Land ice bumps it 5 -> 6 (Q6 bump-by-one rule: land ice lands
# second, so Step 5's 5 stands; the envelope version versions the
# whole persisted shape, and a new domain's state + record = bump).
# Step 6 bumps it 6 -> 7 (R6-2: Town gains lat/lon fields plus
# the town_cells writer, so the persisted shape changes again).
# Step 7 bumps it 7 -> 8 (R7-1..R7-4 group decision: the
# snapshot gains the tier_stamp field, attached at run
# creation before day 1; the stamp never changes mid-run).
# Old versions are refused on load by the existing version check below.
# Pre-tier schemas 1 through 7 are refused, and every refusal
# is recorded in schema_refusals below; pre-tier data never
# enters D20 measurement. Unstamped planet figures are
# labelled as such, never silently backfilled with a tier.
CHECKPOINT_SCHEMA_VERSION = 8

# Field name for the Step 7 tier stamp inside a snapshot.
TIER_STAMP_FIELD = "tier_stamp"

# Record of schema refusals: one dict per refused load,
# {"schema_version": <int or None>, "checkpoint_id": <str>}.
# Appended by load() before it raises; never cleared by load().
schema_refusals: list = []


def record_schema_refusal(schema_version, checkpoint_id: str) -> None:
    """Record one pre-tier (or otherwise unsupported) refusal."""
    schema_refusals.append(
        {"schema_version": schema_version, "checkpoint_id": checkpoint_id})


def validate_tier_stamp(stamp) -> None:
    """Validate the shape of a tier stamp, nothing more.

    The stamp is a dict with a non-empty tier_name string
    and an integer profile_version. Tier-name membership
    lives in world_sim/tier_profiles.py, not here, so this
    module stays independent of the tier module.
    """
    if not isinstance(stamp, dict):
        raise ValueError(f"tier_stamp must be a dict, got {type(stamp).__name__}")
    if not isinstance(stamp.get("tier_name"), str) or not stamp["tier_name"]:
        raise ValueError("tier_stamp needs a non-empty tier_name string")
    if not isinstance(stamp.get("profile_version"), int):
        raise ValueError("tier_stamp needs an integer profile_version")

# The only world_mode values Step 2 recognises (tribunal
# Q-2).  Anything else — including wrong case — is refused
# at every boundary that reads it.
WORLD_MODES = ("earth", "generated")


def grid_reference_record(grid, world_mode: str) -> Dict[str, Any]:
    """Build the Q-5 JSON grid record for a checkpoint.

    Reference + fingerprint, NOT the full static arrays:
    ``world_mode``, ``seed_version`` (copied at runtime off
    the grid object — never a hardcoded literal, so this
    module never names the seed artifact and never imports
    its reader), grid day, the grid's ``field_snapshot_hash``
    for that day, and land/coastline cell counts.  NO
    filesystem path, NO directory name, NO artifact
    location: the record is provenance and identity only
    and must never be used as a load path.  For a world
    with no grid the caller stores the ``grid`` key with
    value None instead of calling this function — never a
    fabricated reference.  Duck-typed: the grid argument
    only needs ``seed_version``, ``day``, ``mask``,
    ``coastline``, and ``field_snapshot_hash()``.
    """
    if world_mode not in WORLD_MODES:
        raise ValueError(f"unknown world_mode {world_mode!r}")
    return {
        "world_mode": world_mode,
        "seed_version": grid.seed_version,
        "grid_day": int(grid.day),
        "field_snapshot_hash": grid.field_snapshot_hash(),
        "land_cells": sum(1 for v in grid.mask if v == 1),
        "coastline_cells": sum(1 for v in grid.coastline if v == 1),
    }


def planet_stocks_reference_record(planet_stocks) -> Dict[str, Any]:
    """Build the Step 3 Q-5-pattern planet-stocks record.

    Named summary/reference fields ONLY: per-family totals +
    fingerprint from ``planet_stocks.summary_record()``, plus
    the day and seed version. NEVER full cell arrays. For a
    world with no planet stocks the caller stores the
    ``planet_stocks`` key with value None instead of calling
    this function — never a fabricated reference. Duck-typed:
    the argument only needs ``summary_record()``.
    """
    record = planet_stocks.summary_record()
    return {
        "families": record["families"],
        "fingerprint": record["fingerprint"],
    }


def ocean_reference_record(ocean) -> Dict[str, Any]:
    """Build the Step 4 Q-5-pattern ocean record.

    Named summary/reference fields ONLY: the 17 filed fields
    from ``OceanWorld.summary_record()`` + fingerprint.
    NEVER cell arrays. For a world with no ocean the caller
    stores the ``ocean`` key with value None instead of
    calling this function -- never a fabricated reference.
    Duck-typed: the argument only needs ``summary_record()``.
    """
    record = ocean.summary_record()
    fields = {k: v for k, v in record.items() if k != "fingerprint"}
    return {
        "families": fields,
        "fingerprint": record["fingerprint"],
    }


def land_ice_reference_record(land_ice) -> Optional[Dict[str, Any]]:
    """Build the land-ice Q-5-pattern record.

    Named summary/reference fields ONLY: the 7 filed fields
    from ``LandIceWorld.summary_record()`` + fingerprint.
    NEVER cell arrays. Returns None when no land ice is
    attached -- never a fabricated reference. (Differs from
    ``ocean_reference_record`` deliberately: F-LI-4 puts the
    None case inside this wrapper.) Duck-typed: the argument
    only needs ``summary_record()``.
    """
    if land_ice is None:
        return None
    record = land_ice.summary_record()
    fields = {k: v for k, v in record.items() if k != "fingerprint"}
    return {
        "families": fields,
        "fingerprint": record["fingerprint"],
    }


def validate_snapshot_world_mode(document: Dict[str, Any],
                                 expected_world_mode: Optional[str] = None) -> None:
    """The restore-side world_mode validation layer (Q-2).

    Refuses: any present ``world_mode`` value (top-level
    or inside the ``grid`` record) that is not "earth" /
    "generated"; a top-level value that disagrees with the
    grid record's value; and, when ``expected_world_mode``
    is given, a document whose effective mode is missing
    or different.  Called by ``load`` on every document
    and by ``save`` on every payload, so an unknown mode
    cannot be written either.
    """
    if (expected_world_mode is not None
            and expected_world_mode not in WORLD_MODES):
        raise ValueError(f"unknown expected world_mode {expected_world_mode!r}")
    top = document.get("world_mode")
    grid = document.get("grid")
    grid_mode = grid.get("world_mode") if isinstance(grid, dict) else None
    for value in (top, grid_mode):
        if value is not None and value not in WORLD_MODES:
            raise ValueError(f"unknown world_mode {value!r} in snapshot")
    if top is not None and grid_mode is not None and top != grid_mode:
        raise ValueError(
            f"snapshot world_mode {top!r} != grid record world_mode {grid_mode!r}")
    if expected_world_mode is not None:
        effective = top if top is not None else grid_mode
        if effective is None:
            raise ValueError(
                "snapshot carries no world_mode but the caller expects "
                f"{expected_world_mode!r}")
        if effective != expected_world_mode:
            raise ValueError(
                f"snapshot world_mode {effective!r} != expected {expected_world_mode!r}")


class CheckpointStore:
    """Stores complete committed-world snapshots as inspectable JSON files."""

    def __init__(self, directory: str) -> None:
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True)

    def path_for(self, checkpoint_id: str) -> Path:
        if not checkpoint_id or any(char in checkpoint_id for char in "\\/:*?\"<>|"):
            raise ValueError("Checkpoint IDs must be non-empty filename-safe strings.")
        return self.directory / f"{checkpoint_id}.json"

    def save(self, checkpoint_id: str, payload: Dict[str, Any]) -> Path:
        validate_snapshot_world_mode(payload)
        if TIER_STAMP_FIELD in payload:
            validate_tier_stamp(payload[TIER_STAMP_FIELD])
        path = self.path_for(checkpoint_id)
        document = {
            "schema_version": CHECKPOINT_SCHEMA_VERSION,
            "checkpoint_id": checkpoint_id,
            "created_at": datetime.now(timezone.utc).isoformat(),
            **payload,
        }
        path.write_text(json.dumps(document, indent=2, sort_keys=True), encoding="utf-8")
        return path

    def load(self, checkpoint_id: str,
             expected_world_mode: Optional[str] = None) -> Dict[str, Any]:
        path = self.path_for(checkpoint_id)
        if not path.exists():
            raise KeyError(f"Checkpoint '{checkpoint_id}' does not exist.")
        document = json.loads(path.read_text(encoding="utf-8"))
        if document.get("schema_version") != CHECKPOINT_SCHEMA_VERSION:
            record_schema_refusal(document.get("schema_version"), checkpoint_id)
            raise ValueError(f"Unsupported checkpoint schema {document.get('schema_version')}.")
        if TIER_STAMP_FIELD in document:
            validate_tier_stamp(document[TIER_STAMP_FIELD])
        validate_snapshot_world_mode(document, expected_world_mode)
        return document

    def list_ids(self) -> list[str]:
        return sorted(path.stem for path in self.directory.glob("*.json"))

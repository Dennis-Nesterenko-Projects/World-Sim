"""Earth grid field layer (Step 1, planet programme, choice B Earth-literal).

The grid is the sim's first spatial layer: 1-degree cells = regions.
Static base fields (land/ocean mask, elevation, bathymetry, coastline
cells) come from the Earth seed artifact at generation time ONLY
(see ``earth_seed.py``, the sole seed reader). Time-varying fields
(cloud, temperature, rainfall daily; wind, ocean 3-day interpolated)
are pure functions of (field, cell, day) — day-keyed deterministic
noise, never counter-keyed, so a resume never restarts a field.

This module NEVER reads the seed artifact. It receives static arrays
from the generation module and computes fields from them. Any import
of ``earth_seed`` from here would break the seed-vs-script test.

Field values in Step 1 are mechanics-grade noise fields proving
cadence, determinism, and interpolation. They are NOT climate
predictions and carry NO climate labels: no zone names, no baseline
attributes, no seed-derived labels anywhere on the grid object.
EC-1 (Step 3) replaces them with circulation physics. OC-1
(Step 4) replaces the ocean noise field the same way: the
"ocean" entry is deleted from the registry, not kept beside
live SST (tribunal ruling 4, A-OC1-3 item 5).

Design rules (tribunal §5 deliverables):
  (a) deterministic cell-index scheme from (lon, lat);
  (b) attachment rule — a town's cell is the cell containing the
      town's location; for generated towns the location is where
      formation read fields, never a hand placement;
  (c) reader API through accessors (this module's functions),
      never direct field mutation. Fields are computed, not stored,
      so there is nothing to mutate.

Stdlib only: no numpy, no rasterio, no shapely at runtime, so the
suite needs nothing beyond pytest + pydantic. Determinism uses
``hashlib.md5`` only — never the process-seeded builtin hash function.
"""

import hashlib
import math
from typing import Any, Dict, List, Optional, Sequence, Tuple

# Grid geometry (tribunal Ruling 2: 1 degree confirmed).
NLON = 360
NLAT = 180
NCELLS = NLON * NLAT  # 64,800
RESOLUTION_DEG = 1.0

# Time-varying field names. Daily: cloud, temp, rain. 3-day anchors
# with linear interpolation: wind, ocean.
DAILY_FIELDS = ("cloud", "temp", "rain")
INTERPOLATED_FIELDS = ("wind",)
ALL_FIELDS = DAILY_FIELDS + INTERPOLATED_FIELDS

# Stated mechanics ranges for the Step 1 noise fields (NOT climate
# claims — EC-1 replaces these mappings in Step 3).
FIELD_RANGES = {
    "cloud": (0.0, 1.0),
    "temp": (-30.0, 40.0),
    "rain": (0.0, 10.0),
    "wind": (0.0, 25.0),
}

# Town-attachment provenance vocabulary. "rule" = formation read the
# cell's fields. "test-scaffold" = explicitly labelled scaffolding
# mappings for tests/demos. There is NO "seed" provenance: the API
# cannot produce one, and the seed-vs-script test asserts that.
ATTACH_PROVENANCE_RULE = "rule"
ATTACH_PROVENANCE_TEST_SCAFFOLD = "test-scaffold"
ATTACH_PROVENANCES = (ATTACH_PROVENANCE_RULE, ATTACH_PROVENANCE_TEST_SCAFFOLD)

EARTH_RADIUS_KM = 6371.0


# ---------------------------------------------------------------- cell index
def cell_id_for(lat: float, lon: float) -> int:
    """Deterministic cell id for a (lat, lon) point.

    lat in [-90, 90], lon in [-180, 180]. lat == 90 clamps to the
    northernmost band; lon wraps (180 == -180). Cell id =
    lat_idx * 360 + lon_idx, lat_idx 0 (south) .. 179 (north).
    """
    lat_idx = int(math.floor(lat + 90.0))
    if lat_idx < 0:
        lat_idx = 0
    if lat_idx > NLAT - 1:
        lat_idx = NLAT - 1
    lon_idx = int(math.floor(lon + 180.0)) % NLON
    return lat_idx * NLON + lon_idx


def cell_lat_lon(cell_id: int) -> Tuple[int, int]:
    """(lat_idx, lon_idx) for a cell id. Raises ValueError out of range."""
    if not 0 <= cell_id < NCELLS:
        raise ValueError(f"cell_id out of range: {cell_id}")
    return divmod(cell_id, NLON)


def cell_center(cell_id: int) -> Tuple[float, float]:
    """(lat, lon) of the cell centre in degrees."""
    lat_idx, lon_idx = cell_lat_lon(cell_id)
    return (-89.5 + lat_idx, -179.5 + lon_idx)


def cell_bounds(cell_id: int) -> Tuple[float, float, float, float]:
    """(lat_min, lat_max, lon_min, lon_max) of the cell in degrees."""
    lat_idx, lon_idx = cell_lat_lon(cell_id)
    return (-90.0 + lat_idx, -89.0 + lat_idx,
            -180.0 + lon_idx, -179.0 + lon_idx)


def neighbours(cell_id: int) -> List[int]:
    """8-neighbourhood cell ids. Longitude wraps; latitude clamps
    (polar cells have fewer neighbours — no polar wrap)."""
    lat_idx, lon_idx = cell_lat_lon(cell_id)
    out = []
    for dlat in (-1, 0, 1):
        nlat = lat_idx + dlat
        if nlat < 0 or nlat >= NLAT:
            continue
        for dlon in (-1, 0, 1):
            if dlat == 0 and dlon == 0:
                continue
            out.append(nlat * NLON + (lon_idx + dlon) % NLON)
    return out


def grid_distance_km(cell_a: int, cell_b: int) -> float:
    """Great-circle distance between cell centres in km.

    Centre-to-centre only. Terrain / sea-crossing costs are Step 6
    gate work, not part of this distance.
    """
    lat_a, lon_a = cell_center(cell_a)
    lat_b, lon_b = cell_center(cell_b)
    phi_a = math.radians(lat_a)
    phi_b = math.radians(lat_b)
    dphi = math.radians(lat_b - lat_a)
    dlambda = math.radians(lon_b - lon_a)
    a = (math.sin(dphi / 2.0) ** 2
         + math.cos(phi_a) * math.cos(phi_b) * math.sin(dlambda / 2.0) ** 2)
    return 2.0 * EARTH_RADIUS_KM * math.asin(min(1.0, math.sqrt(a)))


# ---------------------------------------------------------------- noise fields
def _noise_unit(field: str, cell_id: int, day: int) -> float:
    """Deterministic unit noise in [0, 1) for (field, cell, day).

    Day-keyed md5 only. Same inputs -> same output on every machine
    and every run; no counter, no process-seeded hash, no clock.
    """
    key = f"{field}:{cell_id}:{day}".encode("utf-8")
    digest = hashlib.md5(key).digest()
    return int.from_bytes(digest[:8], "big") / 2.0 ** 64


def _scaled(field: str, unit: float) -> float:
    lo, hi = FIELD_RANGES[field]
    return lo + (hi - lo) * unit


def field_value(field: str, cell_id: int, day: int) -> float:
    """Time-varying field value for one cell on one day.

    Daily fields (cloud, temp, rain) sample day-keyed noise directly.
    Interpolated fields (wind, ocean) sample 3-day anchors and linearly
    interpolate between them: anchor days are multiples of 3, so a
    resume mid-interval reproduces the same values.
    """
    if field not in ALL_FIELDS:
        raise ValueError(f"unknown field: {field!r}")
    cell_lat_lon(cell_id)  # range check
    if field in DAILY_FIELDS:
        unit = _noise_unit(field, cell_id, day)
        if field == "rain":
            # Skewed: most days dry-ish, rare heavy days.
            unit = unit ** 3
        return _scaled(field, unit)
    anchor = (day // 3) * 3
    frac = (day - anchor) / 3.0
    v0 = _noise_unit(field, cell_id, anchor)
    v1 = _noise_unit(field, cell_id, anchor + 3)
    return _scaled(field, v0 + (v1 - v0) * frac)


# ---------------------------------------------------------------- grid object
class EarthGrid:
    """Runtime grid: static seed-derived arrays + computed fields.

    Constructed ONLY by the generation module (``earth_seed``) or by
    tests from explicit arrays. Never opens the seed artifact itself.
    Static arrays are plain lists (stdlib, picklable) of length
    NCELLS: ``mask`` (1 = land, 0 = ocean), ``elevation`` (metres,
    mean over the cell's land subcells, None where no land subcells),
    ``bathymetry`` (metres, most negative over the cell's ocean
    subcells, None where no ocean subcells), ``coastline`` (1 = cell
    contains both land and ocean subcells). ``seed_version`` records
    which seed artifact generated this grid (world provenance).
    """

    def __init__(self, mask: Sequence[int], elevation: Sequence[Optional[float]],
                 bathymetry: Sequence[Optional[float]],
                 coastline: Sequence[int], seed_version: str) -> None:
        for name, arr in (("mask", mask), ("elevation", elevation),
                          ("bathymetry", bathymetry), ("coastline", coastline)):
            if len(arr) != NCELLS:
                raise ValueError(f"{name} must have {NCELLS} entries, got {len(arr)}")
        self.mask = list(mask)
        self.elevation = list(elevation)
        self.bathymetry = list(bathymetry)
        self.coastline = list(coastline)
        self.seed_version = seed_version
        self._day = 0

    # -- stepping (day counter only; fields are pure functions of day)
    @property
    def day(self) -> int:
        return self._day

    def step(self, days: int = 1) -> None:
        """Advance the grid clock. Fields need no stored state: the
        same (field, cell, day) always yields the same value, so a
        resumed run reproduces an uninterrupted run exactly."""
        if days < 0:
            raise ValueError("cannot step backwards")
        self._day += days

    def field_snapshot_hash(self) -> str:
        """Digest of the current day's full field state (all cells,
        all fields, sampled every cell). Used by the seed-vs-script
        dynamic proof: identical hashes across seed-present and
        seed-absent runs prove stepping reads no seed."""
        h = hashlib.md5()
        h.update(f"day:{self._day}:seed:{self.seed_version}".encode("utf-8"))
        h.update(bytes(self.mask))
        for field in ALL_FIELDS:
            for cell_id in range(NCELLS):
                h.update(f"{field_value(field, cell_id, self._day):.6f}".encode("utf-8"))
        return h.hexdigest()

    # -- static readers
    def is_land(self, cell_id: int) -> bool:
        cell_lat_lon(cell_id)
        return self.mask[cell_id] == 1

    def is_coastline(self, cell_id: int) -> bool:
        cell_lat_lon(cell_id)
        return self.coastline[cell_id] == 1

    def elevation_of(self, cell_id: int) -> Optional[float]:
        cell_lat_lon(cell_id)
        return self.elevation[cell_id]

    def bathymetry_of(self, cell_id: int) -> Optional[float]:
        cell_lat_lon(cell_id)
        return self.bathymetry[cell_id]


# ---------------------------------------------------------------- reader API
# World-state accessor pattern (cf. world_state.py): callers use these
# functions, never grid internals, and never mutate field state
# (fields are computed; static arrays are generation outputs).
def cell_for_town(grid: EarthGrid, town: Any) -> Optional[int]:
    """Cell id for a town-like object with ``lat``/``lon`` attributes.

    Returns None for towns without coordinates (all the first entry towns:
    Step 0 §4 — live Town carries no coordinates, so the first entry towns
    map to NO Earth cell). Earth towns attach at formation by rule.
    """
    lat = getattr(town, "lat", None)
    lon = getattr(town, "lon", None)
    if lat is None or lon is None:
        return None
    return cell_id_for(float(lat), float(lon))


def cell_field(grid: EarthGrid, cell_id: int, field: str, day: int) -> float:
    """Time-varying field value (accessor — never direct mutation)."""
    return field_value(field, cell_id, day)


def cell_static(grid: EarthGrid, cell_id: int) -> Dict[str, Any]:
    """Static seed-derived values for one cell (accessor)."""
    return {
        "cell_id": cell_id,
        "center": cell_center(cell_id),
        "is_land": grid.is_land(cell_id),
        "is_coastline": grid.is_coastline(cell_id),
        "elevation_m": grid.elevation_of(cell_id),
        "bathymetry_m": grid.bathymetry_of(cell_id),
    }


class TownCell:
    """A town's attachment to exactly one cell, with provenance.

    Provenance is "rule" (formation read the cell's fields) or
    "test-scaffold" (explicitly labelled test/demo mapping). Any
    other value raises ValueError — the API cannot produce a
    "seed" provenance, which the seed-vs-script test asserts.
    """

    def __init__(self, town_name: str, cell_id: int, lat: float, lon: float,
                 provenance: str) -> None:
        if provenance not in ATTACH_PROVENANCES:
            raise ValueError(f"unknown town-cell provenance: {provenance!r}")
        cell_lat_lon(cell_id)
        self.town_name = town_name
        self.cell_id = cell_id
        self.lat = lat
        self.lon = lon
        self.provenance = provenance

    def as_dict(self) -> Dict[str, Any]:
        return {"town": self.town_name, "cell_id": self.cell_id,
                "lat": self.lat, "lon": self.lon,
                "provenance": self.provenance}


def attach_town(town_name: str, lat: float, lon: float,
                provenance: str = ATTACH_PROVENANCE_RULE) -> TownCell:
    """Attach a town to the cell containing (lat, lon), by rule.

    The rule is a pure function of location: the cell whose fields
    formation read. For generated towns the location comes from
    formation, never from a hand placement and never from the seed
    artifact (which this module never opens).
    """
    return TownCell(town_name, cell_id_for(lat, lon), lat, lon, provenance)


def land_cell_count(grid: EarthGrid) -> int:
    return sum(1 for v in grid.mask if v == 1)


def coastline_cell_ids(grid: EarthGrid) -> List[int]:
    return [i for i, v in enumerate(grid.coastline) if v == 1]

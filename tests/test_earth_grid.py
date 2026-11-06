"""Unit tests for the Earth grid field layer (Step 1).

No seed artifact needed: grids here are built from explicit synthetic
arrays. Seed-dependent checks live in test_earth_seed.py.
"""

import math
import re

import pytest

from world_sim import earth_grid
from world_sim.earth_grid import (
    ALL_FIELDS,
    DAILY_FIELDS,
    EarthGrid,
    FIELD_RANGES,
    NCELLS,
    NLAT,
    NLON,
    attach_town,
    cell_bounds,
    cell_center,
    cell_for_town,
    cell_id_for,
    cell_lat_lon,
    field_value,
    grid_distance_km,
    neighbours,
    _noise_unit,
)


def _synthetic_grid():
    # Checkerboard-ish synthetic static arrays (NOT Earth data).
    mask = [(i % 3 == 0) for i in range(NCELLS)]
    mask = [1 if v else 0 for v in mask]
    elevation = [float(i % 1000) if m else None for i, m in enumerate(mask)]
    bathymetry = [float(-(i % 5000)) if not m else None for i, m in enumerate(mask)]
    coastline = [1 if (i % 7 == 0) else 0 for i in range(NCELLS)]
    return EarthGrid(mask=mask, elevation=elevation, bathymetry=bathymetry,
                     coastline=coastline, seed_version="test-fixture")


def test_grid_dimensions():
    assert NLON == 360
    assert NLAT == 180
    assert NCELLS == 64800


def test_cell_id_and_center_round_trip():
    cell = cell_id_for(0.0, 0.0)
    assert cell == 90 * 360 + 180
    lat, lon = cell_center(cell)
    assert lat == 0.5 and lon == 0.5
    assert cell_id_for(lat, lon) == cell
    # Spot round-trips across the globe.
    for lat, lon in ((-89.9, -179.9), (89.9, 179.9), (51.5, -0.1),
                     (-33.9, 151.2), (0.0, -180.0), (90.0, 0.0)):
        c = cell_id_for(lat, lon)
        clat, clon = cell_center(c)
        assert cell_id_for(clat, clon) == c


def test_cell_bounds_and_lat_lon():
    assert cell_bounds(0) == (-90.0, -89.0, -180.0, -179.0)
    assert cell_lat_lon(0) == (0, 0)
    assert cell_lat_lon(NCELLS - 1) == (179, 359)
    with pytest.raises(ValueError):
        cell_lat_lon(NCELLS)


def test_neighbours_interior_wrap_and_poles():
    interior = cell_id_for(10.0, 10.0)
    assert len(neighbours(interior)) == 8
    # Longitude wraps: western edge cell neighbours include eastern edge.
    west = cell_id_for(10.0, -179.9)
    east_ids = [c for c in neighbours(west) if cell_lat_lon(c)[1] == 359]
    assert east_ids
    # Polar cells have no south/north row beyond the pole.
    south_pole = cell_id_for(-89.9, 0.0)
    assert len(neighbours(south_pole)) == 5
    north_pole = cell_id_for(89.9, 0.0)
    assert len(neighbours(north_pole)) == 5


def test_grid_distance():
    a = cell_id_for(0.0, 0.0)
    assert grid_distance_km(a, a) == 0.0
    b = cell_id_for(1.0, 0.0)
    # One degree of latitude at the equator ~111.19 km.
    assert abs(grid_distance_km(a, b) - 111.19) < 1.0


def test_field_determinism_and_day_keying():
    # Same inputs -> same output, always.
    assert field_value("cloud", 12345, 7) == field_value("cloud", 12345, 7)
    # Day-keyed: values change across days for at least one cell.
    changed = any(field_value("cloud", c, 0) != field_value("cloud", c, 1)
                  for c in range(0, NCELLS, 997))
    assert changed
    # All fields stay inside their stated ranges.
    for field in ALL_FIELDS:
        lo, hi = FIELD_RANGES[field]
        for day in (0, 1, 5, 30):
            v = field_value(field, 999, day)
            assert lo <= v <= hi


def test_wind_interpolation_anchors():
    cell = 4242
    # Anchor days reproduce the anchor noise exactly.
    for anchor_day in (0, 3, 6, 30):
        lo, hi = FIELD_RANGES["wind"]
        expected = lo + (hi - lo) * _noise_unit("wind", cell, anchor_day)
        assert field_value("wind", cell, anchor_day) == expected
    # Midpoint interpolates linearly between anchors.
    lo, hi = FIELD_RANGES["wind"]
    v0 = _noise_unit("wind", cell, 3)
    v1 = _noise_unit("wind", cell, 6)
    expected = lo + (hi - lo) * (v0 + (v1 - v0) * (1.0 / 3.0))
    assert field_value("wind", cell, 4) == expected


def test_unknown_field_rejected():
    with pytest.raises(ValueError):
        field_value("magma", 1, 1)


def test_grid_static_readers_and_validation():
    grid = _synthetic_grid()
    assert grid.seed_version == "test-fixture"
    assert grid.is_land(0) is True
    assert grid.is_land(1) is False
    assert grid.elevation_of(0) == 0.0
    assert grid.elevation_of(1) is None
    assert grid.bathymetry_of(1) == -1.0
    with pytest.raises(ValueError):
        EarthGrid(mask=[1] * 10, elevation=[None] * NCELLS,
                  bathymetry=[None] * NCELLS, coastline=[0] * NCELLS,
                  seed_version="bad")


def test_grid_step_and_snapshot_hash_deterministic():
    grid = _synthetic_grid()
    grid.step(30)
    assert grid.day == 30
    assert grid.field_snapshot_hash() == grid.field_snapshot_hash()
    with pytest.raises(ValueError):
        grid.step(-1)


def test_attach_town_rule_and_provenance():
    rec = attach_town("Testville", 40.7, -74.0)
    assert rec.cell_id == cell_id_for(40.7, -74.0)
    assert rec.provenance == "rule"
    scaffold = attach_town("Demo", 0.0, 0.0, provenance="test-scaffold")
    assert scaffold.provenance == "test-scaffold"
    with pytest.raises(ValueError):
        attach_town("Bad", 0.0, 0.0, provenance="seed")
    with pytest.raises(ValueError):
        attach_town("Bad", 0.0, 0.0, provenance="seed-placement")


def test_cell_for_town_coordinates_and_none():
    class Town:
        def __init__(self, lat=None, lon=None):
            self.lat = lat
            self.lon = lon

    grid = _synthetic_grid()
    assert cell_for_town(grid, Town(51.5, -0.1)) == cell_id_for(51.5, -0.1)
    # Towns without coordinates (all the first entry towns) map to NO cell.
    assert cell_for_town(grid, Town()) is None
    assert cell_for_town(grid, object()) is None


def test_no_process_seeded_hash_in_grid_modules():
    # Determinism rule: hashlib.md5 only, never builtin hash().
    import pathlib
    repo_root = pathlib.Path(__file__).resolve().parents[1]
    for name in ("earth_grid.py", "earth_seed.py"):
        text = repo_root / "world_sim" / name
        hits = re.findall(r"(?<![\w.])hash\(", text.read_text(encoding="utf-8"))
        assert hits == [], f"{name} uses builtin hash(): {hits}"

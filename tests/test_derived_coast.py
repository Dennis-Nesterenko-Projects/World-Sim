"""Step 4 RQ-9 Option M: derived current-coast reading (tribunal ruling 1).

Form (ruled, not a builder choice): current ocean = working-mask
ocean cells PLUS working-mask land cells whose working elevation is
below current sea level (drowned); current coast = current-land cells
with at least one of 8 neighbours in current ocean. Stored seed
coastline is a measurement baseline only (C-PL-12) and is never read
as current coast.
"""

from pathlib import Path

from world_sim.earth_grid import NLON, EarthGrid
from world_sim.planet_stocks import (
    PlanetStocks,
    current_coast_cells,
    is_current_coast,
)


def _half_grid():
    # West half ocean, east half land: clean coast geometry.
    mask, elev, bath, coast = [], [], [], []
    for cell in range(NLON * 180):
        lon_idx = cell % NLON
        land = 1 if lon_idx >= 180 else 0
        mask.append(land)
        elev.append(100.0 if land else None)
        bath.append(None if land else -2000.0)
        coast.append(1 if land and lon_idx == 180 else 0)
    return EarthGrid(mask, elev, bath, coast, "test-seed-v1")


def _cell(lat_idx, lon_idx):
    return lat_idx * NLON + lon_idx


def _first_coastline_cell(grid):
    # First cell of the stored coastline array (grid-derived, never
    # a hardcoded real-world cell id).
    return grid.coastline.index(1)


def _first_inland_cell(grid):
    # First land cell with no ocean cell among its 8 neighbours,
    # selected from the raw mask (not from the function under test).
    for cell in range(NLON * 180):
        if not grid.mask[cell]:
            continue
        lat_idx, lon_idx = divmod(cell, NLON)
        ocean_nb = False
        for dlat in (-1, 0, 1):
            nlat = lat_idx + dlat
            if nlat < 0 or nlat >= 180:
                continue
            base = nlat * NLON
            for dlon in (-1, 0, 1):
                if dlat == 0 and dlon == 0:
                    continue
                if not grid.mask[base + (lon_idx + dlon) % NLON]:
                    ocean_nb = True
        if not ocean_nb:
            return cell
    raise AssertionError("no inland cell")


def test_coastal_inland_ocean_cells():
    grid = _half_grid()
    ps = PlanetStocks(grid)
    coastal = _first_coastline_cell(grid)
    inland = _first_inland_cell(grid)
    ocean = grid.mask.index(0)
    assert is_current_coast(ps, coastal, 0.0) is True  # land, ocean neighbour
    assert is_current_coast(ps, inland, 0.0) is False  # inland land
    assert is_current_coast(ps, ocean, 0.0) is False  # ocean is not coast
    coast = current_coast_cells(ps, 0.0)
    assert coastal in coast
    assert inland not in coast
    assert ocean not in coast


def test_drowned_cell_changes_reading_baseline_unchanged():
    grid = _half_grid()
    ps = PlanetStocks(grid)
    baseline_before = list(grid.coastline)
    cell = _cell(90, 180)
    assert is_current_coast(ps, cell, 0.0) is True
    # Erosion drops the coastal cell below sea level through the ONE
    # elevation-write protocol (reason + actor required).
    ps.apply_elevation_change(cell, -150.0, reason="erosion", actor="OC-2")
    assert ps._grid_elevation[cell] == -50.0
    assert is_current_coast(ps, cell, 0.0) is False  # drowned: ocean now
    assert is_current_coast(ps, _cell(90, 181), 0.0) is True  # new coast
    # Stored baseline is stale by design and untouched by the move.
    assert grid.coastline == baseline_before
    assert grid.coastline[cell] == 1  # baseline still says coastal
    assert ps._grid_coastline == baseline_before


def test_sea_level_rise_moves_coast_by_rule():
    ps = PlanetStocks(_half_grid())
    cell = _cell(90, 200)
    assert is_current_coast(ps, cell, 0.0) is False
    # Same cell, higher sea level: elevation 100.0 < 150.0 drowns it.
    assert is_current_coast(ps, cell, 150.0) is False  # ocean, not coast
    assert current_coast_cells(ps, 150.0) != current_coast_cells(ps, 0.0)


def test_rq9_mapping_completeness_source_grep_zero():
    # A-RQ9-1/2/3 (mapping completeness): the removed pilot
    # flag class, its instantiations, imports, and flag tests
    # are gone from source; every former flag question is either
    # asserted via the derived reading on probe cells (tests
    # above) or listed in the builder's deletion record with
    # its reason (coordinate-less towns have no cell question;
    # faking one would fail RQ-9's spirit while passing its
    # grep). Stored Natural Earth polylines are baselines only.
    # The search literal is assembled at runtime (D1 oblique
    # construction) so the scan cannot false-positive on this
    # test itself; the scan covers BOTH world_sim/ and tests/.
    root = Path(__file__).resolve().parents[1]
    hits = []
    for sub in ("world_sim", "tests"):
        for path in (root / sub).rglob("*.py"):
            if "__pycache__" in path.parts:
                continue
            if ("Coastal" + "Flags") in path.read_text():
                hits.append(str(path))
    assert hits == []
    # The derived-coast interface exists on OceanWorld (the
    # section L home), delegating to the functions above.
    from world_sim.ocean import OceanWorld
    assert hasattr(OceanWorld, "current_coast_cells")
    assert hasattr(OceanWorld, "is_current_coast")

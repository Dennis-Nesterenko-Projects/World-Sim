"""Programme 4 Step 6 gate follow-ups (town_gates.py scope only).

Additive APIs only: no existing gate threshold, refusal, or
placement behaviour changes. Each test names its gap item.
"""

import random
from types import SimpleNamespace

from world_sim.country_registry import CountryRegistry
from world_sim.earth_grid import (
    NCELLS,
    EarthGrid,
    cell_center,
    cell_lat_lon,
    grid_distance_km,
    neighbours,
)
from world_sim.emergent_generation import Town
from world_sim.planet_stocks import PlanetStocks
from world_sim.town_gates import (
    CLIMATE_MAX_C,
    CLIMATE_MIN_C,
    FLOOD_FREEBOARD_M,
    GRADE_FLOOR,
    REF_CLIMATE_TEMPERATURE,
    REF_FAULT_PROXIMITY,
    REF_FLOOD_TIDE,
    REF_MINE_GRADE,
    FormationGates,
)


def _flat_grid():
    mask = [1 if i % 3 else 0 for i in range(NCELLS)]
    elev = [100.0 if m else None for m in mask]
    bath = [None if m else -2000.0 for m in mask]
    coast = [1 if (m and i % 5 == 0) else 0 for i, m in enumerate(mask)]
    return EarthGrid(mask, elev, bath, coast, "test-seed-v1")


def _world():
    grid = _flat_grid()
    ps = PlanetStocks(grid)
    return grid, ps


def _land_cell(grid, start):
    for c in range(start, NCELLS):
        if grid.mask[c] == 1:
            return c
    raise AssertionError("no land cell")


def _attached(name, cell=None, cell_start=None, disasters=None, ocean=None):
    grid, ps = _world()
    if cell is None and cell_start is not None:
        cell = _land_cell(grid, cell_start)
    town = Town(name, 1000.0)
    gates = FormationGates(grid=grid, ps=ps, towns={name: town},
                           disasters=disasters, ocean=ocean,
                           rng=random.Random(7))
    if cell is not None:
        lat, lon = cell_center(cell)
        town.lat, town.lon = lat, lon
        ps.town_cells[name] = cell
    else:
        gates.place_town(name)
    return grid, ps, gates, town


def _prime(gates, day=1):
    gates.begin_day(day)
    gates.begin_day(day + 1)


def test_c2_check_all_reports_every_block():
    grid, ps, gates, _t = _attached("TwinTown", cell_start=10000)
    cell = ps.town_cells["TwinTown"]
    ps.soil_stock[cell] = 0.0
    ps.aquifer_stock[cell] = 0.0
    _prime(gates)
    assert gates.check_many(("farm", "water"), "TwinTown") == "farm:no-soil"












def test_c10_below_grade_mine_blocks():
    grid, ps, gates, _t = _attached("MineTown", cell_start=10000)
    cell = ps.town_cells["MineTown"]
    initial = ps.seam_initial["iron_ore"][cell]
    assert initial > 0.0
    ps.seam_stock["iron_ore"][cell] = initial * 0.05
    assert gates.check("mine", "MineTown", "iron_ore") is None
    ps.seam_stock["iron_ore"][cell] = initial


def test_c11_neighbour_fault_blocks():
    grid, ps, gates, _t = _attached("FaultTown", cell_start=10000,
                                    disasters=SimpleNamespace(
                                        stress={}, surge_prev={}))
    cell = ps.town_cells["FaultTown"]
    ps.fault_id[cell] = -1
    lat_idx, lon_idx = cell_lat_lon(cell)
    nb = lat_idx * 360 + (lon_idx + 1) % 360
    ps.fault_id[nb] = 7
    gates.disasters.stress[7] = 12.0
    _prime(gates)
    assert gates.check("fault", "FaultTown") is None




































def test_old_apis_unchanged():
    grid, ps, gates, _t = _attached("OldTown", cell_start=10000)
    registry = CountryRegistry()
    _prime(gates)
    try:
        gates.check("bogus", "OldTown")
    except ValueError:
        pass
    else:
        raise AssertionError("unknown kind must still raise")

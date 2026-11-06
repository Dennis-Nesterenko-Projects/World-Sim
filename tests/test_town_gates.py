"""Step 6 formation gates (tribunal R6-1..R6-14).

Gates fire ONLY for attached Earth towns reading D-1 snapshots.
Unattached towns pass every gate; day 1 (no prior day) passes.
"""

import pickle
import random
from types import SimpleNamespace

import pytest

from world_sim.construction import ConstructionWorld
from world_sim.country_registry import CountryRegistry, RouteLeg
from world_sim.earth_grid import (
    NCELLS,
    cell_center,
    cell_for_town,
    cell_id_for,
    grid_distance_km,
)
from world_sim.earth_grid import EarthGrid
from world_sim.emergent_generation import Town
from world_sim.ocean import OceanWorld
from world_sim.persistence.checkpoint import CHECKPOINT_SCHEMA_VERSION
from world_sim.planet_stocks import PlanetStocks
from world_sim.town_gates import (
    CLIMATE_MAX_C,
    CLIMATE_MIN_C,
    FLOOD_FREEBOARD_M,
    INDUSTRY_MAX_RELIEF_M,
    SURGE_BLOCK_M,
    FormationGates,
)


def _flat_grid():
    mask = [1 if i % 3 else 0 for i in range(NCELLS)]
    elev = [100.0 if m else None for m in mask]
    bath = [None if m else -2000.0 for m in mask]
    coast = [1 if (m and i % 5 == 0) else 0 for i, m in enumerate(mask)]
    return EarthGrid(mask, elev, bath, coast, "test-seed-v1")


def _land_cell(grid, start):
    for c in range(start, NCELLS):
        if grid.mask[c] == 1:
            return c
    raise AssertionError("no land cell")


@pytest.fixture
def world():
    grid = _flat_grid()
    ps = PlanetStocks(grid)
    return grid, ps


def _prime(gates, day=1):
    """Two begin_day calls: the second makes prev populated."""
    gates.begin_day(day)
    gates.begin_day(day + 1)


def _attached(world, name, cell=None):
    grid, ps = world
    town = Town(name, 1000.0)
    towns = {name: town}
    gates = FormationGates(grid=grid, ps=ps, towns=towns,
                           rng=random.Random(7))
    if cell is not None:
        lat, lon = cell_center(cell)
        town.lat, town.lon = lat, lon
        ps.town_cells[name] = cell
    else:
        gates.place_town(name)
    return gates, town


def test_schema_is_7():
    assert CHECKPOINT_SCHEMA_VERSION == 8


def test_town_defaults_unattached(world):
    grid, _ps = world
    town = Town("TestTown", 100.0)
    assert town.lat is None and town.lon is None
    assert cell_for_town(grid, town) is None


def test_placement_sets_lat_lon_and_index(world):
    grid, ps = world
    town = Town("NewTown", 1000.0)
    gates = FormationGates(grid=grid, ps=ps, towns={"NewTown": town},
                           rng=random.Random(7))
    cell_obj = gates.place_town("NewTown")
    assert town.lat is not None and town.lon is not None
    assert ps.town_cells["NewTown"] == cell_obj.cell_id
    assert grid.mask[cell_obj.cell_id] == 1
    assert cell_obj.provenance == "rule"
    assert (town.lat, town.lon) == cell_center(cell_obj.cell_id)


def test_placement_skips_occupied_cells(world):
    grid, ps = world
    towns = {n: Town(n, 1000.0) for n in ("A", "B")}
    gates = FormationGates(grid=grid, ps=ps, towns=towns,
                           rng=random.Random(7))
    gates.place_town("A")
    gates.place_town("B")
    assert ps.town_cells["A"] != ps.town_cells["B"]


def test_placement_immutable(world):
    grid, ps = world
    town = Town("Fixed", 1000.0)
    gates = FormationGates(grid=grid, ps=ps, towns={"Fixed": town},
                           rng=random.Random(7))
    first = gates.place_town("Fixed")
    second = gates.place_town("Fixed")
    assert second.cell_id == first.cell_id
    assert ps.town_cells["Fixed"] == first.cell_id
    assert (town.lat, town.lon) == cell_center(first.cell_id)


def test_placement_needs_grid_and_stocks():
    gates = FormationGates(towns={"X": Town("X", 1.0)})
    with pytest.raises(ValueError):
        gates.place_town("X")


def test_rebuild_town_cells_from_town_fields(world):
    grid, ps = world
    gates, town = _attached(world, "Rebuilt")
    original = dict(ps.town_cells)
    ps.town_cells = {}
    rebuilt = gates.rebuild_town_cells()
    assert rebuilt == original
    assert ps.town_cells == original


def test_unattached_town_passes_all_gates(world):
    grid, ps = world
    town = Town("Ghost", 1000.0)
    gates = FormationGates(grid=grid, ps=ps, towns={"Ghost": town})
    _prime(gates)
    for kind in ("fault", "surge", "flood", "climate", "water",
                 "industry", "mine", "farm"):
        assert gates.check(kind, "Ghost", "iron_ore") is None


def test_no_snapshot_passes(world):
    gates, _town = _attached(world, "Fresh")
    for kind in ("fault", "surge", "flood", "climate", "water",
                 "industry", "mine", "farm"):
        assert gates.check(kind, "Fresh", "iron_ore") is None


def test_mine_gate_seam(world):
    grid, ps = world
    cell = _land_cell(grid, 1000)
    gates, _town = _attached(world, "MineTown", cell)
    ps.seam_stock["iron_ore"][cell] = 0.0
    _prime(gates)
    assert gates.check("mine", "MineTown", "iron_ore") == "mine:no-seam"
    ps.seam_stock["iron_ore"][cell] = 50.0
    gates.begin_day(3)
    gates.begin_day(4)
    assert gates.check("mine", "MineTown", "iron_ore") is None


def test_mine_gate_timber_uses_forest(world):
    grid, ps = world
    cell = _land_cell(grid, 2000)
    gates, _town = _attached(world, "TimberTown", cell)
    ps.forest_stock[cell] = 0.0
    _prime(gates)
    assert gates.check("mine", "TimberTown", "timber") == "mine:no-forest"
    ps.forest_stock[cell] = 40.0
    gates.begin_day(3)
    gates.begin_day(4)
    assert gates.check("mine", "TimberTown", "timber") is None


def test_farm_and_water_gates(world):
    grid, ps = world
    cell = _land_cell(grid, 3000)
    gates, _town = _attached(world, "FarmTown", cell)
    ps.soil_stock[cell] = 0.0
    ps.aquifer_stock[cell] = 0.0
    _prime(gates)
    assert gates.check("farm", "FarmTown") == "farm:no-soil"
    assert gates.check("water", "FarmTown") == "water:no-aquifer"
    ps.soil_stock[cell] = 10.0
    ps.aquifer_stock[cell] = 10.0
    gates.begin_day(3)
    gates.begin_day(4)
    assert gates.check("farm", "FarmTown") is None
    assert gates.check("water", "FarmTown") is None


def test_climate_gate_blocks_extreme_cold(world):
    grid, ps = world
    # High, high-latitude cell: mean far below CLIMATE_MIN_C.
    lat_idx = 149  # lat 59.5
    cell = lat_idx * 360 + 10
    assert grid.mask[cell] == 1
    ps._grid_elevation[cell] = 3000.0
    gates, _town = _attached(world, "ColdTown", cell)
    _prime(gates)
    assert gates.check("climate", "ColdTown") == "climate:temperature"


def test_climate_gate_passes_temperate(world):
    grid, ps = world
    # Equatorial land cell: mean near 3 C, inside the band.
    cell = 89 * 360 + 1
    assert grid.mask[cell] == 1
    gates, _town = _attached(world, "MildTown", cell)
    _prime(gates)
    assert gates.check("climate", "MildTown") is None


def test_flood_gate_floodplain_and_exposure(world):
    grid, ps = world
    cell = _land_cell(grid, 5000)
    gates, _town = _attached(world, "FloodTown", cell)
    ocean = OceanWorld(grid, ps)
    ocean.sea_level_m = 0.0
    gates.ocean = ocean
    ps.floodplain[cell] = 1
    _prime(gates)
    assert gates.check("flood", "FloodTown") == "flood:floodplain"
    ps.floodplain[cell] = 0
    ocean.sea_level_m = 100.0 - FLOOD_FREEBOARD_M + 0.5
    gates.begin_day(3)
    gates.begin_day(4)
    assert gates.check("flood", "FloodTown") == "flood:coastal-exposure"
    ocean.sea_level_m = 0.0
    gates.begin_day(5)
    gates.begin_day(6)
    assert gates.check("flood", "FloodTown") is None


def test_fault_gate_uses_filed_threshold(world):
    grid, ps = world
    cell = _land_cell(grid, 6000)
    ps.fault_id[cell] = 3
    stub = SimpleNamespace(stress={3: 10.0}, surge_prev={})
    gates, _town = _attached(world, "FaultTown", cell)
    gates.disasters = stub
    _prime(gates)
    assert gates.check("fault", "FaultTown") == "fault:stress"
    stub.stress = {3: 9.9}
    gates.begin_day(3)
    gates.begin_day(4)
    assert gates.check("fault", "FaultTown") is None


def test_surge_gate_d1_height(world):
    grid, ps = world
    cell = _land_cell(grid, 7000)
    stub = SimpleNamespace(stress={}, surge_prev={cell: SURGE_BLOCK_M + 1.0})
    gates, _town = _attached(world, "SurgeTown", cell)
    gates.disasters = stub
    _prime(gates)
    assert gates.check("surge", "SurgeTown") == "surge:height"
    stub.surge_prev = {cell: SURGE_BLOCK_M - 1.0}
    gates.begin_day(3)
    gates.begin_day(4)
    assert gates.check("surge", "SurgeTown") is None


def test_industry_gate_relief(world):
    grid, ps = world
    cell = _land_cell(grid, 8000)
    gates, _town = _attached(world, "FactoryTown", cell)
    ps._gradient[cell] = INDUSTRY_MAX_RELIEF_M + 100.0
    _prime(gates)
    assert gates.check("industry", "FactoryTown") == "industry:steep-relief"
    ps._gradient[cell] = INDUSTRY_MAX_RELIEF_M - 1.0
    gates.begin_day(3)
    gates.begin_day(4)
    assert gates.check("industry", "FactoryTown") is None


def test_d1_freshness_prev_only(world):
    grid, ps = world
    cell = _land_cell(grid, 9000)
    gates, _town = _attached(world, "FreshTown", cell)
    ps.soil_stock[cell] = 0.0
    gates.begin_day(1)
    gates.begin_day(2)
    assert gates.check("farm", "FreshTown") == "farm:no-soil"
    # Same-day change is invisible until the next capture.
    ps.soil_stock[cell] = 10.0
    assert gates.check("farm", "FreshTown") == "farm:no-soil"
    gates.begin_day(3)
    gates.begin_day(4)
    assert gates.check("farm", "FreshTown") is None


def test_snapshot_round_trip_keeps_outcomes(world):
    grid, ps = world
    cell = _land_cell(grid, 10000)
    gates, _town = _attached(world, "TwinTown", cell)
    ps.soil_stock[cell] = 0.0
    ps.aquifer_stock[cell] = 0.0
    ps.seam_stock["iron_ore"][cell] = 0.0
    _prime(gates)
    kinds = [("farm", None), ("water", None), ("mine", "iron_ore"),
             ("flood", None), ("climate", None), ("industry", None)]
    before = [gates.check(k, "TwinTown", r) for k, r in kinds]
    state = pickle.loads(pickle.dumps(gates.snapshot_state()))
    twin = FormationGates(grid=grid, ps=ps, towns=gates.towns)
    twin.restore_snapshot_state(state)
    after = [twin.check(k, "TwinTown", r) for k, r in kinds]
    assert before == after
    assert before[0] == "farm:no-soil"
    assert before[1] == "water:no-aquifer"
    assert before[2] == "mine:no-seam"


def test_route_km_registry_first_and_none(world):
    reg = CountryRegistry()
    reg.routes[("A", "B")] = RouteLeg("A", "B", 123.0, "X", "X")
    assert FormationGates.route_km(reg, "B", "A") == 123.0
    assert FormationGates.route_km(reg, "A", "C") is None


def test_file_route_rows_never_overrides(world):
    grid, ps = world
    towns = {n: Town(n, 1000.0) for n in ("A", "B", "C")}
    gates = FormationGates(grid=grid, ps=ps, towns=towns,
                           rng=random.Random(7))
    gates.place_all_new_towns()
    reg = CountryRegistry()
    reg.town_country = {"A": "X", "B": "X", "C": "X"}
    reg.routes[("A", "B")] = RouteLeg("A", "B", 999.0, "X", "X")
    filed = gates.file_route_rows(reg)
    assert reg.routes[("A", "B")].km == 999.0
    assert ("A", "B") not in filed and ("B", "A") not in filed
    cell_a = ps.town_cells["A"]
    cell_c = ps.town_cells["C"]
    assert reg.routes[("A", "C")].km == grid_distance_km(cell_a, cell_c)
    assert FormationGates.route_km(reg, "C", "A") == grid_distance_km(cell_a, cell_c)


def test_construction_wiring_blocks_mine_on_gate(world):
    grid, ps = world
    town = Town("MineTown", 1000.0, {"iron_ore": 100.0})
    cw = ConstructionWorld([town])
    gates = FormationGates(grid=grid, ps=ps, towns=cw.towns,
                           rng=random.Random(7))
    gates.place_town("MineTown")
    cell = ps.town_cells["MineTown"]
    ps.seam_stock["iron_ore"][cell] = 0.0
    gates.begin_day(1)
    gates.begin_day(2)
    cw.formation_gates = gates
    assert cw.try_form_mine("MineTown", "iron_ore") is None
    assert any("gate mine:no-seam" in line for line in cw._blocked_log)


def test_construction_without_gates_unchanged(world):
    town = Town("PlainTown", 1000.0, {"iron_ore": 100.0})
    cw = ConstructionWorld([town])
    assert getattr(cw, "formation_gates", None) is None
    # No gates attached: no gate refusal can appear.
    cw.try_form_mine("PlainTown", "iron_ore")
    assert not any("gate " in line for line in cw._blocked_log)


def test_disaster_surge_ledger_shift():
    # Ledger semantics: the step shift moves today's record to
    # previous, and today starts empty.
    from world_sim.disasters import DisasterWorld
    grid = _flat_grid()
    ps = PlanetStocks(grid)
    ocw = OceanWorld(grid, ps)
    dis = DisasterWorld(grid, ps, ocean=ocw)
    dis.surge_today = {42: 4.5}
    dis.surge_prev = {}
    dis.step(day=1)
    assert dis.surge_prev == {42: 4.5}
    assert dis.surge_today == {}

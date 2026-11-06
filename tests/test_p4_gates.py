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
    assert gates.check_all(("farm", "water"), "TwinTown") == [
        "farm:no-soil", "water:no-aquifer"]
    assert gates.check_many(("farm", "water"), "TwinTown") == "farm:no-soil"


def test_c34_steward_record_tracks_checks():
    grid, ps, gates, _t = _attached("TwinTown", cell_start=10000)
    cell = ps.town_cells["TwinTown"]
    ps.soil_stock[cell] = 0.0
    _prime(gates)
    assert gates.check_and_record("farm", "TwinTown") == "farm:no-soil"
    rec = gates.steward_record("TwinTown")
    assert rec["checks"][0]["refusal"] == "farm:no-soil"
    assert gates.steward_record("NoSuchTown")["checks"] == []


def test_c29_failed_history_and_scoring_penalty():
    grid, ps, gates, _t = _attached("TwinTown", cell_start=10000)
    cell = ps.town_cells["TwinTown"]
    before = gates.score_cell(cell)
    gates.record_refusal("TwinTown", "farm:no-soil", day=3)
    assert gates.failed_history("TwinTown")[0]["refusal"] == "farm:no-soil"
    assert gates.cell_failure_count(cell) == 1
    assert gates.score_cell(cell) == before - 2.0


def test_c5_terrain_route_exceeds_great_circle():
    grid, ps, gates, _t = _attached("TwinTown", cell_start=10000)
    cell_a = 100 * 360 + 10
    cell_b = 100 * 360 + 20
    assert grid.mask[cell_a] == 1 and grid.mask[cell_b] == 1
    ps._grid_elevation[100 * 360 + 11] = 5000.0
    plain = grid_distance_km(cell_a, cell_b)
    assert gates.terrain_route_km(cell_a, cell_b) > plain
    assert gates.terrain_route_km(cell_a, cell_a) == 0.0


def test_c5_adjusted_rows_file_and_never_override():
    grid, ps, gates, _t = _attached("Alpha", 100 * 360 + 10)
    _b = Town("Beta", 1000.0)
    gates.towns["Beta"] = _b
    lat, lon = cell_center(100 * 360 + 20)
    _b.lat, _b.lon = lat, lon
    ps.town_cells["Beta"] = 100 * 360 + 20
    ps._grid_elevation[100 * 360 + 11] = 5000.0
    registry = CountryRegistry()
    filed = gates.file_route_rows_adjusted(registry)
    assert len(filed) == 1
    assert filed[0][2] > grid_distance_km(100 * 360 + 10, 100 * 360 + 20)
    assert gates.file_route_rows_adjusted(registry) == []


def test_c9_cycle_verdict_blocks_where_single_day_passes():
    grid, ps, gates, _t = _attached("CycleTown", 32401)
    ps._grid_elevation[32401] = 3860.0
    for day in range(1, 173):
        gates.begin_day(day)
    summary = gates.climate_cycle_summary("CycleTown")
    assert summary["n"] == 172
    assert summary["mean"] < CLIMATE_MIN_C
    assert gates.check("climate", "CycleTown") is None
    assert gates.climate_cycle_verdict("CycleTown") == REF_CLIMATE_TEMPERATURE
    assert len(gates.temp_history("CycleTown")) == 172
    assert len(gates.rain_history("CycleTown")) == 172


def test_c10_below_grade_mine_blocks():
    grid, ps, gates, _t = _attached("MineTown", cell_start=10000)
    cell = ps.town_cells["MineTown"]
    initial = ps.seam_initial["iron_ore"][cell]
    assert initial > 0.0
    ps.seam_stock["iron_ore"][cell] = initial * 0.05
    assert gates.mine_grade("MineTown", "iron_ore") < GRADE_FLOOR
    assert gates.check_mine_grade("MineTown", "iron_ore") == REF_MINE_GRADE
    assert gates.check("mine", "MineTown", "iron_ore") is None
    ps.seam_stock["iron_ore"][cell] = initial
    assert gates.check_mine_grade("MineTown", "iron_ore") is None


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
    assert gates.check_fault_zone("FaultTown") == REF_FAULT_PROXIMITY


def test_c12_tide_adjusted_flood_blocks_and_trend_reads():
    ocean = SimpleNamespace(sea_level_m=0.0,
                            flood_exposure=lambda cell: 0.5,
                            tide_range=lambda cell, day=None: 2.0)
    grid, ps, gates, _t = _attached("TideTown", cell_start=10000,
                                    ocean=ocean)
    gates.begin_day(1)
    ocean.sea_level_m = 2.0
    gates.begin_day(2)
    gates.begin_day(3)
    inputs = gates.flood_inputs("TideTown")
    assert inputs["tide"] == 2.0
    assert inputs["tide_adjusted_exposure"] == -1.5
    assert inputs["tide_adjusted_exposure"] <= FLOOD_FREEBOARD_M
    assert gates.check_flood_tide("TideTown") == REF_FLOOD_TIDE
    assert inputs["sea_level_trend_per_day"] == 1.0


def test_c4_scored_placement_prefers_good_cell():
    grid, ps, gates, _t = _attached("ScoredTown", cell_start=10000)
    ps.soil_stock = [0.0] * NCELLS
    ps.aquifer_stock = [0.0] * NCELLS
    for vals in ps.seam_stock.values():
        for i in range(NCELLS):
            vals[i] = 0.0
    ps.floodplain = [0] * NCELLS
    ps._gradient = [0.0] * NCELLS
    ps.rainfall = [0.0] * NCELLS
    good = _land_cell(grid, 20000)
    ps.soil_stock[good] = 5.0
    ps.aquifer_stock[good] = 5.0
    town = Town("PlacedTown", 1000.0)
    gates.towns["PlacedTown"] = town
    placed = gates.place_town_scored("PlacedTown")
    assert ps.town_cells["PlacedTown"] == good
    assert placed.lat is not None and placed.lon is not None


def test_c35_spacing_penalises_adjacent_cell():
    grid, ps, gates, _t = _attached("SpaceTown", cell_start=10000)
    cell = _land_cell(grid, 30000)
    nb = next(n for n in neighbours(cell) if grid.mask[n] == 1)
    before = gates.score_cell(cell)
    neighbour = Town("Neighbour", 1000.0)
    gates.towns["Neighbour"] = neighbour
    lat, lon = cell_center(nb)
    neighbour.lat, neighbour.lon = lat, lon
    ps.town_cells["Neighbour"] = nb
    assert gates.score_cell(cell) == before - 1.0


def test_c6_variance_request_record_and_bad_action():
    grid, ps, gates, _t = _attached("BlockedTown", cell_start=10000)
    entry = gates.request_variance("BlockedTown", "flood:floodplain",
                                   "appeal")
    assert entry["status"] == "pending"
    assert gates.variance_requests("BlockedTown")[0]["action"] == "appeal"
    try:
        gates.request_variance("BlockedTown", "flood:floodplain", "bribe")
    except ValueError:
        pass
    else:
        raise AssertionError("unknown action must raise")


def test_c8_occupied_recheck_flags_worsening():
    grid, ps, gates, _t = _attached("OldTown", cell_start=10000)
    cell = ps.town_cells["OldTown"]
    ps.floodplain[cell] = 0
    ps.aquifer_stock[cell] = 0.0
    _prime(gates)
    assert gates.recheck_occupied("OldTown") == ["water:no-aquifer"]
    ps.floodplain[cell] = 1
    gates.begin_day(3)
    gates.begin_day(4)
    assert gates.recheck_occupied("OldTown") == [
        "flood:floodplain", "water:no-aquifer"]
    assert len(gates.steward_record("OldTown")["rechecks"]) == 2


def test_c41_lateral_drawdown_lowers_neighbours():
    values = [10.0] * 1000
    cell = 500
    out = FormationGates.apply_lateral_drawdown(values, cell, 9.0)
    assert values[cell] == 10.0
    assert out[cell] < 10.0
    assert any(out[nb] < 10.0 for nb in range(1000) if nb != cell)
    assert abs(sum(values) - sum(out) - 9.0) < 1e-9


def test_c15_c16_c32_facility_cells_and_distances():
    grid, ps, gates, _t = _attached("FacilityTown", cell_start=10000)
    cell_a = 100 * 360 + 10
    cell_b = 100 * 360 + 20
    gates.site_facility("school", "FacilityTown", cell_a)
    gates.site_facility("police_station", "FacilityTown", cell_b)
    gates.site_facility("clinic", "FacilityTown", cell_a)
    assert gates.facility_cell("school", "FacilityTown") == cell_a
    assert gates.facility_cell("police_station", "FacilityTown") == cell_b
    assert gates.facility_cell("hospital", "FacilityTown") is None
    assert gates.response_distance_km(cell_a, cell_b) > 0.0
    assert gates.care_distance_km(cell_a, cell_b) > 0.0
    try:
        gates.site_facility("arena", "FacilityTown", cell_a)
    except ValueError:
        pass
    else:
        raise AssertionError("unknown facility kind must raise")


def test_c33_commute_records_nearest_job():
    grid, ps, gates, _t = _attached("WorkerTown", cell_start=10000)
    cell = ps.town_cells["WorkerTown"]
    near = cell + 3
    far = cell + 3600
    rec = gates.commute_record("WorkerTown", [far, near])
    assert rec["km"] == grid_distance_km(cell, near)
    assert gates.commute_km("WorkerTown", []) is None


def test_c31_notices_and_water_fallback():
    grid, ps, gates, _t = _attached("VoiceTown", cell_start=10000)
    gates.citizen_notice("VoiceTown", "water:no-aquifer", "hearing held")
    gates.household_water_fallback("VoiceTown", "rain barrel")
    assert gates.notices("VoiceTown")[0]["message"] == "hearing held"
    assert gates.water_fallbacks("VoiceTown")[0]["source"] == "rain barrel"


def test_c14_sacred_cells_and_taboo_penalty():
    grid, ps, gates, _t = _attached("SacredTown", cell_start=10000)
    cell = _land_cell(grid, 40000)
    before = gates.score_cell(cell)
    gates.consecrate_cell(cell, name="Grove", taboo=True)
    assert gates.sacred_cell(cell)["name"] == "Grove"
    assert gates.taboo_cells() == [cell]
    assert gates.score_cell(cell) == before - 2.0


def test_c20_refusal_with_informal_fallback():
    grid, ps, gates, _t = _attached("RefusedTown", cell_start=10000)
    rec = gates.refuse_with_fallback("RefusedTown", 250.0)
    assert rec["kind"] == "informal_settlement"
    assert rec["population"] == 250.0
    assert "RefusedTown" in gates.informal_settlements()


def test_c27_child_share_prefers_safe_ground():
    grid, ps, gates, _t = _attached("ChildTown", cell_start=10000)
    cell = _land_cell(grid, 50000)
    assert grid.mask[cell] == 1
    ps.floodplain[cell] = 0
    ps._gradient[cell] = 0.0
    assert gates.score_cell(cell, child_share=0.8) == (
        gates.score_cell(cell, child_share=None) + 0.8)


def test_c28_succession_memory_and_escape():
    grid, ps, gates, _t = _attached("ParentTown", cell_start=10000)
    cell = ps.town_cells["ParentTown"]
    gates.record_refusal("ParentTown", "flood:floodplain", day=5)
    inherited = gates.inherit_refusal_memory("HeirTown", "ParentTown")
    assert inherited[0]["refusal"] == "flood:floodplain"
    heir = Town("HeirTown", 1000.0)
    gates.towns["HeirTown"] = heir
    lat, lon = cell_center(cell)
    heir.lat, heir.lon = lat, lon
    ps.town_cells["HeirTown"] = cell
    verdict = gates.succession_escape("HeirTown")
    assert verdict["failed_history"] is True
    assert verdict["escape"] is False
    assert gates.succession_escape("GhostTown")["escape"] is True


def test_c24_liability_record():
    grid, ps, gates, _t = _attached("LiableTown", cell_start=10000)
    entry = gates.record_liability("LiableTown", "flood",
                                   claim="stranded by rising sea")
    assert entry["status"] == "recorded"
    assert gates.liabilities("LiableTown")[0]["risk"] == "flood"


def test_c18_gate_risk_screen_proportional():
    grid, ps, gates, _t = _attached("RiskTown", cell_start=10000)
    cell = ps.town_cells["RiskTown"]
    ps.aquifer_stock[cell] = 0.0
    ps.floodplain[cell] = 1
    _prime(gates)
    screen = gates.gate_risk_screen("RiskTown")
    assert screen["refusals"] == ["flood:floodplain", "water:no-aquifer"]
    assert screen["risk_factor"] == 2 / 6
    assert screen["suggested_haircut"] == 2 / 6


def test_c19_spillover_shares_sum_to_one():
    grid, ps, gates, _t = _attached("BlockedTown", cell_start=10000)
    shares = gates.spillover_demand("BlockedTown", ["A", "B", "C", "D"])
    assert abs(sum(shares.values()) - 1.0) < 1e-9
    assert shares["A"] == 0.25
    assert gates.spillover_demand("BlockedTown", []) == {}


def test_c23_frontier_weighting_in_score():
    grid, ps, gates, _t = _attached("FrontierTown", cell_start=10000)
    cell = _land_cell(grid, 60000)
    assert gates.score_cell(cell, frontier=True) == (
        gates.score_cell(cell, frontier=False) + 1.0)


def test_old_apis_unchanged():
    grid, ps, gates, _t = _attached("OldTown", cell_start=10000)
    registry = CountryRegistry()
    assert gates.route_km(registry, "OldTown", "NoTown") is None
    _prime(gates)
    try:
        gates.check("bogus", "OldTown")
    except ValueError:
        pass
    else:
        raise AssertionError("unknown kind must still raise")

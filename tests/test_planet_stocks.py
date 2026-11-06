"""Earth Step 3 acceptance tests (A1-A15, measured not asserted).

PlanetStocks generation is ~2s, so a session fixture builds one
base object and each test works on a cheap copy() (~0.03s).
"""
from world_sim.neutral_gen import (
    TOWN_IRON,
)

import math
import pickle
import time

import pytest

from world_sim.earth_grid import EarthGrid, NCELLS, NLON, cell_center, cell_id_for
from world_sim.planet_stocks import (
    DISCOVERY_CAP,
    DISCOVERY_MULTIPLIER,
    DISCOVERY_P0,
    GRADE_FLOOR,
    K_BASE,
    SOIL_BEDROCK_FLOOR,
    SOIL_S_MAX,
    T_GRASS_DAYS,
    PlanetStocks,
    pearson_r,
)
from world_sim.ocean import sst_equilibrium


def _flat_grid():
    mask = [1 if i % 3 else 0 for i in range(NCELLS)]
    elev = [100.0 if m else None for m in mask]
    bath = [None if m else -2000.0 for m in mask]
    coast = [1 if (m and i % 5 == 0) else 0 for i, m in enumerate(mask)]
    return EarthGrid(mask, elev, bath, coast, "test-seed-v1")


def _half_grid():
    # West half ocean, east half land: clean advection geometry.
    mask, elev, bath, coast = [], [], [], []
    for cell in range(NCELLS):
        lon_idx = cell % NLON
        land = 1 if lon_idx >= 180 else 0
        mask.append(land)
        elev.append(100.0 if land else None)
        bath.append(None if land else -2000.0)
        coast.append(1 if land and lon_idx == 180 else 0)
    return EarthGrid(mask, elev, bath, coast, "test-seed-v1")


def _ridge_grid():
    # Elevation rises eastward: gradient + a high ridge band.
    mask, elev, bath, coast = [], [], [], []
    for cell in range(NCELLS):
        lon_idx = cell % NLON
        mask.append(1)
        elev.append(float(lon_idx) * 50.0)
        bath.append(None)
        coast.append(1 if lon_idx == 0 else 0)
    return EarthGrid(mask, elev, bath, coast, "test-seed-v1")


@pytest.fixture(scope="session")
def base_ps():
    return PlanetStocks(_flat_grid())


@pytest.fixture(scope="session")
def half_ps():
    return PlanetStocks(_half_grid())


@pytest.fixture(scope="session")
def ridge_ps():
    return PlanetStocks(_ridge_grid())


def _land_cell(ps):
    for cell in range(NCELLS):
        if ps._grid_mask[cell]:
            return cell
    raise AssertionError("no land cell")


def _ocean_cell(ps):
    for cell in range(NCELLS):
        if not ps._grid_mask[cell]:
            return cell
    raise AssertionError("no ocean cell")


# ---------------------------------------------------------------- A1/A2/A3
def test_a1_seam_depletion_identity(base_ps):
    ps = base_ps.copy()
    cell = _land_cell(ps)
    ps.known["coal"][cell] = True
    before = ps.seam_stock["coal"][cell]
    total_out = 0.0
    for _ in range(10):
        out = ps.mine_output(cell, "coal", 10.0)
        ps.extract_cell_stock(cell, "coal", out, reason="mine output", actor="test-mine")
        total_out += out
    assert ps.seam_stock["coal"][cell] == pytest.approx(before - total_out)
    # Control: an unmined cell does not fall.
    other = cell + 3
    assert ps.seam_stock["coal"][other] == ps.seam_initial["coal"][other]


def test_a1_construction_hook_decrements(base_ps):
    from world_sim.checkpoint import attach_earth_grid, attach_planet_stocks
    from world_sim.construction import COperation, ConstructionWorld
    from world_sim.emergent_generation import Town

    grid = _flat_grid()
    ps = PlanetStocks(grid)
    cell = _land_cell(ps)
    ps.town_cells["Probe"] = cell
    ps.known["coal"][cell] = True
    cw = ConstructionWorld([Town("Probe", 1000.0, {"coal": 5000.0, "iron_ore": 5000.0})])
    attach_earth_grid(cw, grid)
    attach_planet_stocks(cw, ps)
    op = COperation(entity_id="ent_probe_mine", name="Probe Mine", town="Probe",
                    output="coal", inputs={}, capacity=10.0, workforce=10.0,
                    labourers=10.0, skilled=0.0, price=1.0, margin=-1.2,
                    sector="Metal", kind="mine", resource="coal")
    cw.operations[op.entity_id] = op
    before = ps.seam_stock["coal"][cell]
    expected = ps.mine_output(cell, "coal", op.effective_capacity)
    cw.step()
    assert ps.seam_stock["coal"][cell] == pytest.approx(before - expected)


def test_a2_grade_scales_output_and_floor(base_ps):
    ps = base_ps.copy()
    cell = _land_cell(ps)
    ps.seam_initial["iron_ore"][cell] = 1000.0
    ps.seam_stock["iron_ore"][cell] = 500.0
    assert ps.grade(cell, "iron_ore") == pytest.approx(0.5)
    assert ps.mine_output(cell, "iron_ore", 100.0) == pytest.approx(50.0)
    ps.seam_stock["iron_ore"][cell] = 99.0  # grade 0.099 < floor
    assert ps.mine_output(cell, "iron_ore", 100.0) == 0.0


def test_a3_exhaustion_reader_names_seam_exhausted(base_ps):
    ps = base_ps.copy()
    cell = _land_cell(ps)
    ps.known["coal"][cell] = True
    ps.seam_initial["coal"][cell] = 1000.0
    ps.seam_stock["coal"][cell] = 50.0
    assert ps.formation_block_reason(cell, "coal") == "seam exhausted"
    ps.known["coal"][cell] = False
    assert ps.formation_block_reason(cell, "coal") == "deposit unknown — discovery required"


# ---------------------------------------------------------------- A4
def test_a4_discovery_curve_and_known_only(base_ps):
    ps = base_ps.copy()
    cell = _land_cell(ps)
    ps.province[cell] = "high"
    assert ps.discovery_probability(cell, "coal") == pytest.approx(
        min(DISCOVERY_CAP, DISCOVERY_P0 * DISCOVERY_MULTIPLIER["high"]))
    ps.province[cell] = "low"
    assert ps.discovery_probability(cell, "coal") == pytest.approx(
        DISCOVERY_P0 * DISCOVERY_MULTIPLIER["low"])
    # Unknown deposit contributes nothing to mine potential...
    from world_sim.construction import ConstructionWorld
    from world_sim.emergent_generation import Town
    cw = ConstructionWorld([Town("Probe", 1000.0, {"coal": 5000.0})])
    cw.earth_grid = _flat_grid()
    cw.planet_stocks = ps
    ps.town_cells["Probe"] = cell
    ps.known["coal"][cell] = False
    assert cw._planet_mine_potential("coal", ["Probe"]) == 0.0
    # ...until a probe reveals it (draw below the probability).
    assert ps.discover(cell, "coal", 0.0) is True
    assert ps.known["coal"][cell] is True
    assert cw._planet_mine_potential("coal", ["Probe"]) > 0.0
    # A probe that bypasses discovery reads nothing: known is the gate.
    ps2 = base_ps.copy()
    cell2 = _land_cell(ps2)
    assert ps2.formation_block_reason(cell2, "coal") is not None


def test_a4_discovery_cost_not_shipped():
    # Filing rule: the exact discovery cost figure awaits main-agent
    # confirmation, so no discovery-spending code ships in Step 3.
    import re
    from pathlib import Path
    text = (Path(__file__).resolve().parents[1] / "world_sim" / "planet_stocks.py").read_text()
    assert "DISCOVERY_COST" not in text
    assert "discovery_cost" not in text


# ---------------------------------------------------------------- A5
def test_a5_soil_live_stock_floor_and_fallow(base_ps):
    ps = base_ps.copy()
    cell = _land_cell(ps)
    rich, poor = 9000.0, 2000.0
    ps.soil_stock[cell] = rich
    fert_rich = ps.soil_fraction(cell) * ps.rainfall_factor(cell)
    ps.soil_stock[cell] = poor
    fert_poor = ps.soil_fraction(cell) * ps.rainfall_factor(cell)
    assert fert_poor < fert_rich
    # Degradation to the bedrock floor, then fallow recovery at k_f.
    for _ in range(3000):
        ps.degrade_soil(cell, intensive=True)
    assert ps.soil_stock[cell] == SOIL_BEDROCK_FLOOR
    before = ps.soil_stock[cell]
    ps.step()
    assert ps.soil_stock[cell] > before
    assert ps.soil_stock[cell] == pytest.approx(
        before + (SOIL_S_MAX - before) * 0.001, rel=1e-6)


def test_a5_fallow_restores_measurably(base_ps):
    ps = base_ps.copy()
    cell = _land_cell(ps)
    ps.soil_stock[cell] = 5000.0
    before = ps.soil_stock[cell]
    for _ in range(10):
        ps.step()
    assert ps.soil_stock[cell] > before + 40.0  # ~47 over 10 days at k_f


# ---------------------------------------------------------------- A6/A7
def test_a6_aquifer_one_stock_and_refusal(base_ps):
    ps = base_ps.copy()
    cell = _land_cell(ps)
    before = ps.aquifer_stock[cell]
    ps.draw_aquifer(cell, 1000.0, reason="farm irrigation", actor="test")
    assert ps.aquifer_stock[cell] == before - 1000.0
    assert ps.aquifer_drawdown_cum[cell] == 1000.0
    with pytest.raises(ValueError):
        ps.draw_aquifer(cell, before, reason="overdraw", actor="test")
    assert ps.aquifer_stock[cell] == before - 1000.0  # unchanged


def test_a7_scarcity_multipliers_move_with_stocks(base_ps):
    ps = base_ps.copy()
    cell = _land_cell(ps)
    pop = 20000.0  # probe population: aquifer (~7,000-10,000) is scarce at this scale
    m_water_before = ps.utility_multiplier(cell, pop)
    ps.draw_aquifer(cell, 6000.0, reason="drain test", actor="test")
    assert ps.utility_multiplier(cell, pop) > m_water_before
    m_timber_before = ps.construction_multiplier(cell)
    ps.forest_stock[cell] = 0.0
    assert ps.construction_multiplier(cell) > m_timber_before
    # New denominator rule: forest K_base 1,000, not the retired 5,000.
    ps.forest_stock[cell] = 500.0
    assert ps.timber_scarcity(cell) == pytest.approx(0.5)


# ---------------------------------------------------------------- A8
def test_a8_front_advects_and_rains_out(half_ps):
    ps = half_ps.copy()
    # Single-cell cloud pulse on the equator row, ocean side.
    pulse_lon = 178
    pulse = 90 * NLON + pulse_lon
    assert not ps._grid_mask[pulse]
    ps.cloud[pulse] = 1.0
    downwind = 90 * NLON + 179  # ocean cell immediately east of the pulse
    upwind = 90 * NLON + 170
    land_cell = 90 * NLON + 181  # just east of the coast (lon_idx 180)
    assert ps._grid_mask[land_cell]
    rain_series, cloud_series = [], []
    downwind_day1 = None
    for day in range(10):
        ps.step()
        if day == 0:
            downwind_day1 = ps.cloud[downwind]
        rain_series.append(ps.rainfall[land_cell])
        cloud_series.append(ps.cloud[land_cell])
    # Front movement visible in the field: the pulse advects into
    # the downwind cell on day 1, well above the upwind background.
    assert downwind_day1 > 0.5
    assert downwind_day1 > ps.cloud[upwind] + 0.3
    # Downwind land rainfall rises as the bank passes, then falls.
    assert max(rain_series) > 0.5
    assert rain_series[-1] < max(rain_series)
    # Probe rainfall correlates with the overlying cell field.
    assert pearson_r(rain_series, cloud_series) >= 0.7


# ---------------------------------------------------------------- A9
def test_a9_rain_shadow_derived_not_labelled(ridge_ps):
    ps = ridge_ps.copy()
    # High cell whose western (upwind) neighbour is higher still
    # cannot be shadowed under an eastward-rising ridge; build the
    # shadow case explicitly: west neighbour higher than the cell.
    cell = cell_id_for(0.5, 100.5)
    ps._grid_elevation[cell] = 2000.0
    lat_idx, lon_idx = divmod(cell, NLON)
    west = lat_idx * NLON + (lon_idx - 1) % NLON
    ps._grid_elevation[west] = 5000.0
    ps.climate_rain_sum[cell] = 30.0
    ps.climate_days[cell] = 30
    reading = ps.zone_reading(cell)
    assert "rain-shadow" in reading
    # Wet/dry bands come from stepped means, never a latitude table.
    ps.climate_rain_sum[cell] = 150.0
    assert ps.zone_reading(cell).startswith("wet")
    ps.climate_rain_sum[cell] = 15.0
    assert ps.zone_reading(cell).startswith("dry")


# ---------------------------------------------------------------- A10
def test_a10_ecology_propagates_and_succeeds(base_ps):
    ps = base_ps.copy()
    cell = _land_cell(ps)
    ps.forest_stock[cell] = 0.0
    before = ps.wildlife_stock[cell]
    for _ in range(5):
        ps.step()
    assert ps.wildlife_stock[cell] < before
    # Succession: grass -> scrub at the dwell boundary; held land holds.
    ps2 = base_ps.copy()
    cell2 = _land_cell(ps2)
    ps2.succession_stage[cell2] = "grass"
    ps2.succession_age[cell2] = T_GRASS_DAYS - 1
    ps2.step()
    assert ps2.succession_stage[cell2] == "scrub"
    ps3 = base_ps.copy()
    ps3.succession_stage[cell2] = "grass"
    ps3.succession_age[cell2] = T_GRASS_DAYS - 1
    ps3.held_by_use[cell2] = True
    ps3.step()
    assert ps3.succession_stage[cell2] == "grass"


# ---------------------------------------------------------------- A11
def test_a11_river_flow_and_dam_and_recompute(base_ps, ridge_ps):
    ps = base_ps.copy()
    cell = _land_cell(ps)
    target = ps.flow_target[cell]
    # Dam control: identical stocks, one dammed on the inflow cell.
    undammed = ps.copy()
    dammed = ps.copy()
    dammed.set_dam(cell, 1.0)  # full retention on this cell's outflow
    undammed.cloud[cell] = 1.0
    dammed.cloud[cell] = 1.0
    west = divmod(cell, NLON)[0] * NLON + (divmod(cell, NLON)[1] - 1) % NLON
    undammed.cloud[west] = 1.0
    dammed.cloud[west] = 1.0
    undammed.step()
    dammed.step()
    assert undammed.river_flow[target] > 0.0
    assert dammed.river_flow[target] < undammed.river_flow[target]
    # Elevation-write protocol recomputes routing (stated trigger):
    # build an explicit unique valley — cell C at 100, its east
    # neighbour E at 150, every other neighbour of C/E at 500 —
    # so E drains west into C until C is uplifted above E.
    ps_r = ridge_ps.copy()
    rcell = cell_id_for(0.5, 100.5)
    rlat, rlon = divmod(rcell, NLON)
    east = rlat * NLON + (rlon + 1) % NLON
    for c in (rcell, east):
        clat, clon = divmod(c, NLON)
        for dlat in (-1, 0, 1):
            nlat = clat + dlat
            if nlat < 0 or nlat >= 180:
                continue
            for dlon in (-1, 0, 1):
                nb = nlat * NLON + (clon + dlon) % NLON
                if nb not in (rcell, east):
                    ps_r._grid_elevation[nb] = 500.0
    ps_r._grid_elevation[rcell] = 100.0
    ps_r._grid_elevation[east] = 150.0
    # Zero-delta protocol call recomputes routing from the edited
    # working elevations (the Step 1 grid array is untouched).
    ps_r.apply_elevation_change(east, 0.0, reason="recompute", actor="test")
    assert ps_r.flow_target[east] == rcell
    ps_r.apply_elevation_change(rcell, 100000.0, reason="test uplift", actor="test")
    assert ps_r.flow_target[east] != rcell


# ---------------------------------------------------------------- A12
def test_a12_plume_arrives_downwind(base_ps):
    ps = base_ps.copy()
    src = _land_cell(ps)
    lat_idx, lon_idx = divmod(src, NLON)
    downwind = lat_idx * NLON + (lon_idx + 1) % NLON
    ps.plume[src] = 50.0
    assert ps.plume[downwind] == 0.0
    for _ in range(3):
        ps.step()
    assert ps.plume[downwind] > 0.0


# ---------------------------------------------------------------- A13
def test_a13_resume_byte_identical(base_ps):
    uninterrupted = base_ps.copy()
    for _ in range(5):
        uninterrupted.step()
    resumed = base_ps.copy()
    for _ in range(3):
        resumed.step()
    resumed = resumed.copy()  # checkpoint-equivalent state capture
    for _ in range(2):
        resumed.step()
    assert resumed.cloud == uninterrupted.cloud
    assert resumed.rainfall == uninterrupted.rainfall
    assert resumed.seam_stock["coal"] == uninterrupted.seam_stock["coal"]
    assert resumed.soil_stock == uninterrupted.soil_stock
    blob = pickle.dumps(uninterrupted)
    restored = pickle.loads(blob)
    assert restored.seam_stock["coal"] == uninterrupted.seam_stock["coal"]
    assert restored.day == uninterrupted.day


class _EarthHolder:
    """Module-level (picklable) checkpoint holder for path (b)."""

    def __init__(self):
        self.day = 30
        self.planet_stocks = None


def test_a13_path_b_earth_sidecar_explicit_world_mode(tmp_path):
    # Gap #1 (run_long_run.py cannot resume Earth checkpoints)
    # stays open; path (b) proves stocks through a harness that
    # passes world_mode explicitly — verified here at the
    # checkpoint boundary, not through run_long_run.py.
    from world_sim.checkpoint import (
        metadata_for,
        save_checkpoint,
        verify_config,
    )

    info = save_checkpoint(tmp_path / "ckpt", _EarthHolder(), {"run": "step3"},
                           seed=20261024, expansion_mode="population_growth",
                           capital_town=None, world_mode="earth")
    meta = metadata_for(__import__("pathlib").Path(info["path"]))
    assert meta["world_mode"] == "earth"
    assert meta["capital_town"] is None
    verify_config(meta, seed=20261024, expansion_mode="population_growth",
                  capital_town=None, world_mode="earth")  # no raise


# ---------------------------------------------------------------- A14/A15
def test_a14_budget_field_layer_under_cap(base_ps):
    ps = base_ps.copy()
    t0 = time.perf_counter()
    for _ in range(3):
        ps.step()
    per_day = (time.perf_counter() - t0) / 3.0
    assert per_day < 60.0  # tribunal RQ-8 field-layer cap


def test_a15_no_preset_and_generation_rules(base_ps):
    ps = base_ps.copy()
    # Truth exists at generation, knowledge does not: nothing known.
    for resource in ("iron_ore", "coal"):
        assert not any(ps.known[resource])
        assert all(ps.seam_initial[resource][c] > 0.0
                   for c in range(NCELLS) if ps._grid_mask[c])
        assert all(ps.seam_initial[resource][c] == 0.0
                   for c in range(NCELLS) if not ps._grid_mask[c])
    assert ps.town_cells == {}
    # Step 4 (J1): the deleted placeholder's equilibrium
    # calibration lives on under new names in OC-1 SST.
    assert sst_equilibrium(0.0, 80) == pytest.approx(28.0)
    assert sst_equilibrium(90.0, 80) == pytest.approx(1.0)


def test_q5_no_live_consume_inventory_caller():
    # Q5 finding: no daily enterprise consumption point exists
    # for medicine/cloth — consume_inventory has no live caller
    # outside this module and its tests (the logged
    # intermediate-inputs gap owns that build).
    import re
    from pathlib import Path
    root = Path(__file__).resolve().parents[1] / "world_sim"
    callers = []
    for path in root.glob("*.py"):
        if path.name == "planet_stocks.py":
            continue
        # A real call site uses the attribute-call form; the
        # mapping-table prose mention in population_refresh.py
        # (no dot-call) is documentation, not a caller.
        if ".consume_inventory(" in path.read_text():
            callers.append(path.name)
    assert callers == []


def test_mapping_extension_and_timber_removal():
    from world_sim.construction import MINED_RESOURCES
    from world_sim.population_refresh import RESOURCE_MAPPING
    assert "timber" not in MINED_RESOURCES
    assert "gathering" in RESOURCE_MAPPING["herbs"]["depletes"]
    assert "gathering" in RESOURCE_MAPPING["fibre"]["depletes"]
    assert "EC-3 forest" in RESOURCE_MAPPING["timber"]["depletes"]
    assert "EC-3" in RESOURCE_MAPPING["herbs"]["environment_stock"]


def test_json_schema3_planet_record(base_ps):
    from world_sim.persistence.checkpoint import (
        CHECKPOINT_SCHEMA_VERSION,
        CheckpointStore,
        planet_stocks_reference_record,
    )
    assert CHECKPOINT_SCHEMA_VERSION == 8  # Step 7 bumps 7 -> 8
    record = planet_stocks_reference_record(base_ps.copy())
    assert "fingerprint" in record and "families" in record
    assert "seam_total" in record["families"]
    assert "soil_total" in record["families"]
    # No full cell arrays anywhere in the record.
    def _walk(obj):
        if isinstance(obj, dict):
            for v in obj.values():
                yield from _walk(v)
        elif isinstance(obj, list):
            yield len(obj)
    assert all(n != NCELLS for n in _walk(record))
    store = CheckpointStore(str(__import__("tempfile").mkdtemp()))
    store.save("step3", {"world_mode": "earth", "grid": None,
                         "planet_stocks": record})
    doc = store.load("step3")
    assert doc["schema_version"] == 8  # Step 7 bumps 7 -> 8
    assert doc["planet_stocks"]["fingerprint"] == record["fingerprint"]


def test_environment_grid_town_reads_ec1():
    # Grid town reads EC-1 temperature/rainfall + EC-4/EC-3
    # scarcity; the integration health binding reads the plume.
    from world_sim.environment import EnvironmentWorld
    grid = _flat_grid()
    ps = PlanetStocks(grid)
    cell = _land_cell(ps)
    env = EnvironmentWorld()
    env.planet_stocks = ps
    ps.town_cells[TOWN_IRON] = cell
    env.step()
    env.step()
    te = env.env[TOWN_IRON]
    assert te.temperature == pytest.approx(ps.temperature_of(cell, env.day))
    assert te.rainfall == pytest.approx(ps.rainfall_of(cell))
    assert te.utility_multiplier == pytest.approx(
        ps.utility_multiplier(cell, env._place_population(TOWN_IRON)))
    assert te.construction_multiplier == pytest.approx(
        ps.construction_multiplier(cell))
    assert te.pollution == pytest.approx(ps.plume[cell])

"""Land-ice tests (LI, A-LI-1..A-LI-8).

All values are the tribunal-set filed values (land-ice filing
confirmation Q3/Q4/Q6 + F-LI-1..F-LI-10; mask confirmation
O-LI-1 CLOSED). Probe harnesses are test-only; no probe
threshold or probe manipulation is a filed constant (labelled
where it appears).
"""

import math
import pickle
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from world_sim.checkpoint import attach_land_ice, attach_ocean, attach_planet_stocks
from world_sim.earth_grid import EarthGrid, NCELLS, NLON, cell_center
from world_sim.land_ice import (
    DDF_ICE,
    GREENLAND_VALUE,
    ANTARCTICA_VALUE,
    MOUNTAIN_VALUE,
    RAIN_TO_WE,
    LandIceWorld,
    cell_area_km2,
    land_ice_of,
)
from world_sim.ocean import OceanWorld
from world_sim.persistence.checkpoint import (
    CHECKPOINT_SCHEMA_VERSION,
    CheckpointStore,
    land_ice_reference_record,
    ocean_reference_record,
)
from world_sim.planet_stocks import PlanetStocks

# Step 4's filed 17-field ocean record list (unchanged by LI).
OCEAN_FIELDS_17 = [
    "sst_mean", "sst_min", "sst_max", "current_cells", "sea_level_m",
    "ice_cells", "ice_cover_mean", "fish_total", "reef_total", "ph_mean",
    "heat_total", "uptake_total", "emitted_total", "remainder_total",
    "sediment_total", "coast_cells", "day",
]

LAND_ICE_FIELDS_7 = [
    "ice_total_Gt", "ice_total_SLE_m", "cum_snow_Gt", "cum_melt_Gt",
    "cum_drowned_Gt", "land_ice_cells", "day",
]


def _half_grid():
    # West half ocean, east half land (same fixture as
    # test_planet_stocks / test_ocean).
    mask, elev, bath, coast = [], [], [], []
    for cell in range(NCELLS):
        lon_idx = cell % NLON
        land = 1 if lon_idx >= 180 else 0
        mask.append(land)
        elev.append(100.0 if land else None)
        bath.append(None if land else -2000.0)
        coast.append(1 if land and lon_idx == 180 else 0)
    return EarthGrid(mask, elev, bath, coast, "test-seed-v1")


def _land_cells(grid):
    return [c for c in range(NCELLS) if grid.mask[c] == 1]


def _build_half():
    grid = _half_grid()
    ps = PlanetStocks(grid)
    ocw = OceanWorld(grid, ps)
    li = LandIceWorld(grid, ps)
    return grid, ps, ocw, li


def _zero_stock_and_rain(ps, li):
    # Test-only probe override (labelled): isolate melt by
    # removing the initial stock and all snowfall.
    li.ice_we = [0.0] * NCELLS
    ps.rainfall = [0.0] * NCELLS


# ---------------------------------------------------------------- units


def test_filed_constants_units():
    # DDF_ICE is in METRES: writing 8.0 into the metres formula
    # would overstate melt 1000x. The verifier checks this.
    assert DDF_ICE == 0.008
    assert RAIN_TO_WE == 0.001
    assert 12364.0 < cell_area_km2(0.0) < 12365.0
    assert cell_area_km2(60.5) < cell_area_km2(0.0)


# ---------------------------------------------------------------- mask (O-LI-1)


def test_initial_mask_counts_real_grid():
    # Filed mask confirmation, reproduced against the real
    # Step-1 grid: Greenland 620 / Antarctica 6088 / mountain
    # 512, totals 7.400 / 58.009 / 0.357 / 65.767 m SLE.
    # Note (disclosed, not hidden): the Phase 1 mountain box
    # list survives in no filed document; the table in
    # land_ice.py is a reconstruction to these aggregates --
    # count and SLE match exactly, mountain area 2,678,599
    # km2 vs filed 2,678,561 (+38 km2 / 0.0014%). See the
    # builder evidence pack.
    from world_sim import earth_seed
    import pathlib
    seed_dir = pathlib.Path(earth_seed.seed_dir())
    grid = earth_seed.generate_earth_grid(str(seed_dir))
    ps = PlanetStocks(grid)
    li = LandIceWorld(grid, ps)
    counts = {GREENLAND_VALUE: 0, ANTARCTICA_VALUE: 0, MOUNTAIN_VALUE: 0}
    for w in li.ice_we:
        if w in counts:
            counts[w] += 1
    assert counts[GREENLAND_VALUE] == 620
    assert counts[ANTARCTICA_VALUE] == 6088
    assert counts[MOUNTAIN_VALUE] == 512
    assert sum(1 for w in li.ice_we if w > 0.0) == 620 + 6088 + 512
    total_sle = li.ice_total_Gt() / 360000.0
    assert round(total_sle, 3) == 65.767
    rec = li.summary_record()
    assert rec["land_ice_cells"] == 7220
    assert round(rec["ice_total_SLE_m"], 3) == 65.767


# ---------------------------------------------------------------- A-LI-2


def test_melt_raises_sea_level_by_hand_computed_sle():
    grid, ps, ocw, li = _build_half()
    _zero_stock_and_rain(ps, li)
    land = _land_cells(grid)
    probe = land[1000:1003]
    for c in probe:
        li.ice_we[c] = 100.0
    # Hand-computed expected melt from temperatures read via
    # the filed temperature function (Step 3's verified
    # function; this test verifies the melt form, the cap,
    # and the SLE conversion, not the temperature function).
    expected_Gt = 0.0
    for c in probe:
        temp = ps.temperature_of(c, 1)
        melt = min(DDF_ICE * max(0.0, temp), 100.0)
        expected_Gt += melt * cell_area_km2(cell_center(c)[0]) * 0.001
    li.step(day=1)
    ocw.step(day=1)
    expected_sle = expected_Gt / 360000.0
    assert abs(li.meltwater_sle_m_today() - expected_sle) < 1e-9
    assert abs(ocw.melt_sea_level_m - expected_sle) < 1e-9
    # F-LI-6: repeated reads return the same captured value.
    assert li.meltwater_sle_m_today() == li.meltwater_sle_m_today()
    assert ocw.sea_level_m == ocw.thermal_sea_level_m + ocw.melt_sea_level_m


# ---------------------------------------------------------------- A-LI-1


def test_thermal_baseline_preservation():
    # Melt forced to zero (zero stock + zero rainfall) over 30
    # days: the trajectory with land ice attached EXACTLY
    # equals the thermal-only trajectory without it.
    grid_a = _half_grid()
    ps_a = PlanetStocks(grid_a)
    ocw_a = OceanWorld(grid_a, ps_a)
    grid_b = _half_grid()
    ps_b = PlanetStocks(grid_b)
    ocw_b = OceanWorld(grid_b, ps_b)
    li_b = LandIceWorld(grid_b, ps_b)
    _zero_stock_and_rain(ps_b, li_b)
    for day in range(1, 31):
        ocw_a.step(day=day)
        li_b.step(day=day)
        ocw_b.step(day=day)
        assert ocw_b.sea_level_m == ocw_a.sea_level_m
        assert ocw_b.melt_sea_level_m == 0.0
        assert ocw_b.sea_level_m == ocw_b.thermal_sea_level_m


def test_absent_land_ice_guard():
    # F-LI-2: a world without land ice steps exactly as Step 4
    # did; the melt component stays 0.0.
    _grid, ps, ocw, _li = _build_half()
    assert getattr(ps, "land_ice", None) is not None  # attached here
    grid2 = _half_grid()
    ps2 = PlanetStocks(grid2)
    ocw2 = OceanWorld(grid2, ps2)
    assert getattr(ps2, "land_ice", None) is None
    ocw2.step(day=1)
    assert ocw2.melt_sea_level_m == 0.0
    assert ocw2.sea_level_m == ocw2.thermal_sea_level_m


# ---------------------------------------------------------------- A-LI-3


def test_balance_identity_sparse_probe():
    # Literal filed 1e-9 tolerance on a sparse probe (small
    # numbers, so float summation noise cannot mask a leak).
    _grid, ps, ocw, li = _build_half()
    _zero_stock_and_rain(ps, li)
    land = _land_cells(_grid)
    probe = land[500:505]
    for i, c in enumerate(probe):
        li.ice_we[c] = 50.0 * (i + 1)
    initial = li.ice_total_Gt()
    for day in range(1, 11):
        li.step(day=day)
        ocw.step(day=day)
        total = li.ice_total_Gt()
        rhs = initial + li.cum_snow_Gt - li.cum_melt_Gt - li.cum_drowned_Gt
        assert abs(total - rhs) < 1e-9
        assert abs(ocw.melt_sea_level_m
                   - (li.cum_melt_Gt + li.cum_drowned_Gt) / 360000.0) < 1e-9
        assert abs(ocw.sea_level_m
                   - (ocw.thermal_sea_level_m + ocw.melt_sea_level_m)) < 1e-12


def test_balance_identity_full_stock_relative():
    # Full-stock run: the same identity at 23M-Gt scale, where
    # absolute 1e-9 is below float-summation noise, so the
    # filed tolerance is read relatively (1e-9 relative) and
    # the measured absolute deviation is printed for the
    # evidence pack.
    _grid, ps, ocw, li = _build_half()
    for c in _land_cells(_grid):
        li.ice_we[c] = 100.0
    ps.rainfall = [0.0] * NCELLS
    initial = li.ice_total_Gt()
    for day in range(1, 4):
        li.step(day=day)
        ocw.step(day=day)
        total = li.ice_total_Gt()
        rhs = initial + li.cum_snow_Gt - li.cum_melt_Gt - li.cum_drowned_Gt
        print(f"day {day}: balance abs diff {abs(total - rhs):.3e} Gt")
        assert abs(total - rhs) / initial < 1e-9
        assert abs(ocw.melt_sea_level_m
                   - (li.cum_melt_Gt + li.cum_drowned_Gt) / 360000.0) \
            / max(1.0, ocw.melt_sea_level_m) < 1e-9


# ---------------------------------------------------------------- A-LI-4 (F-LI-1)


def test_drowned_conversion_next_step():
    # D+1 semantics: a flip inside day D's ocean step converts
    # on day D+1's ice step, never on day D.
    grid, ps, ocw, li = _build_half()
    _zero_stock_and_rain(ps, li)
    land = _land_cells(grid)
    probe = land[2000:2003]
    for c in probe:
        ps._grid_elevation[c] = 1.0  # test-only probe setup
        li.ice_we[c] = 100.0
    expected_drowned = sum(
        100.0 * cell_area_km2(cell_center(c)[0]) * 0.001 for c in probe)
    li.step(day=1)
    assert all(li.ice_we[c] == 100.0 for c in probe)
    assert li.cum_drowned_Gt == 0.0
    # Force the ocean scalar over the probe cells' elevation
    # (test-only probe setup; invariant kept: scalar ==
    # thermal + melt).
    ocw.thermal_sea_level_m = 5.0
    ocw.melt_sea_level_m = 0.0
    ocw.sea_level_m = 5.0
    ocw.step(day=1)
    assert all(ps._grid_mask[c] == 0 for c in probe)
    # Flip recorded, conversion NOT yet run: stock intact.
    assert all(li.ice_we[c] == 100.0 for c in probe)
    li.step(day=2)
    assert all(li.ice_we[c] == 0.0 for c in probe)
    assert abs(li.cum_drowned_Gt - expected_drowned) < 1e-9
    assert abs(li._drowned_Gt_today - expected_drowned) < 1e-9
    # Meltwater term for day 2 includes the drowned mass.
    assert li.meltwater_sle_m_today() >= expected_drowned / 360000.0 - 1e-12
    # Balance still exact on the sparse probe.
    total = li.ice_total_Gt()
    initial = sum(100.0 * cell_area_km2(cell_center(c)[0]) * 0.001
                  for c in probe)
    assert abs(total - (initial - li.cum_melt_Gt - li.cum_drowned_Gt)) < 1e-9


# ---------------------------------------------------------------- A-LI-5


def test_invariant_and_prohibited_writes():
    grid, ps, ocw, li = _build_half()
    for day in range(1, 6):
        ps.step(day=day)
        li.step(day=day)
        ocw.step(day=day)
        mask = ps._grid_mask
        for c in range(NCELLS):
            assert li.ice_we[c] >= 0.0
            if mask[c] != 1:
                assert li.ice_we[c] == 0.0
    # Greps: the ice module never assigns the ocean scalar,
    # the working mask, or an elevation write; OC-2's
    # sea-level block never reads OC-4 sea ice.
    here = Path(__file__).parent.parent / "world_sim"
    li_src = (here / "land_ice.py").read_text()
    assert "sea_level_m =" not in li_src
    assert "sea_level_m +=" not in li_src
    assert "_grid_mask[c] =" not in li_src
    assert "apply_elevation_change" not in li_src
    oc_src = (here / "ocean.py").read_text().splitlines()
    start = next(i for i, ln in enumerate(oc_src) if "# OC-2: sea level" in ln)
    end = next(i for i, ln in enumerate(oc_src) if "# OC-2: erosion" in ln)
    block = "\n".join(oc_src[start:end])
    assert "ice_cover" not in block


# ---------------------------------------------------------------- A-LI-6


def test_reference_records():
    _grid, _ps, ocw, li = _build_half()
    rec = li.summary_record()
    assert sorted(rec.keys()) == sorted(LAND_ICE_FIELDS_7 + ["fingerprint"])
    wrapped = land_ice_reference_record(li)
    assert sorted(wrapped["families"].keys()) == sorted(LAND_ICE_FIELDS_7)
    assert wrapped["fingerprint"] == rec["fingerprint"]
    assert land_ice_reference_record(None) is None
    # Ocean record EXACTLY unchanged: 17 filed fields + print.
    orec = ocean_reference_record(ocw)
    assert sorted(orec["families"].keys()) == sorted(OCEAN_FIELDS_17)


def test_schema_bump_and_refusal(tmp_path):
    # Q6: land ice bumps 5 -> 6 (Step 5's 5 stands, land ice lands second).
    # Step 7: bumps 7 -> 8.
    assert CHECKPOINT_SCHEMA_VERSION == 8
    store = CheckpointStore(str(tmp_path / "json"))
    store.save("li", {"world_mode": "earth", "grid": None})
    doc = store.load("li")
    assert doc["schema_version"] == 8
    old = tmp_path / "json" / "old.json"
    old.write_text('{"schema_version": 5, "world_mode": "earth"}')
    with pytest.raises(ValueError):
        store.load("old")


# ---------------------------------------------------------------- attach


def test_step4_pickle_migration():
    # A restored Step-4 ocean lacks the component attributes
    # (FORMAT_VERSION is 2; version-1 pickles refuse to load
    # under verify_config): the first step must continue
    # the scalar from its restored value, thermal-only.
    _grid, ps, ocw, li = _build_half()
    _zero_stock_and_rain(ps, li)
    ocw.sea_level_m = 2.5
    del ocw.thermal_sea_level_m
    del ocw.melt_sea_level_m
    li.step(day=1)
    ocw.step(day=1)
    # Restored 2.5 m preserved (thermal term per step is
    # ~0.001 m), not reset to ~0.0.
    assert abs(ocw.sea_level_m - 2.5) < 0.01
    assert ocw.melt_sea_level_m == 0.0
    assert ocw.sea_level_m == ocw.thermal_sea_level_m + ocw.melt_sea_level_m


def test_attach_and_pickle_round_trip():
    _grid, _ps, _ocw, li = _build_half()
    world = SimpleNamespace()
    assert land_ice_of(world) is None
    attach_land_ice(world, li)
    assert land_ice_of(world) is li
    assert world.land_ice is li
    blob = pickle.dumps(li)
    li2 = pickle.loads(blob)
    assert li2.ice_we == li.ice_we
    assert li2.cum_snow_Gt == li.cum_snow_Gt
    assert li2.day == li.day


# ---------------------------------------------------------------- A-LI-7


def _build_chain():
    """Mirror of the D2 harness + land ice attached to the
    inner EnvironmentWorld (construction untimed)."""
    from world_sim import earth_seed
    from world_sim.economy import EconomyWorld
    import pathlib
    economy = EconomyWorld(seed=20261024)
    env = economy.base.base
    seed_dir = pathlib.Path(earth_seed.seed_dir())
    grid = earth_seed.generate_earth_grid(str(seed_dir))
    ps = PlanetStocks(grid)
    ocw = OceanWorld(grid, ps)
    li = LandIceWorld(grid, ps)
    attach_planet_stocks(env, ps)
    attach_ocean(env, ocw)
    attach_land_ice(env, li)
    return economy, env, ps, ocw, li


def test_named_chain_budget_total_with_land_ice():
    economy, env, _ps, _ocw, li = _build_chain()
    economy.step()
    assert li.day == env.day == 1
    t0 = time.perf_counter()
    for _ in range(3):
        economy.step()
    per_day = (time.perf_counter() - t0) / 3.0
    print(f"named chain with land ice: {per_day:.3f} s/day (cap 180.0)")
    assert per_day < 180.0


def test_named_chain_budget_field_layer_with_land_ice():
    _economy, _env, ps, ocw, li = _build_chain()
    t0 = time.perf_counter()
    for _ in range(3):
        ps.step()
        li.step()
        ocw.step()
    per_day = (time.perf_counter() - t0) / 3.0
    print(f"field layer with land ice: {per_day:.3f} s/day (cap 60.0)")
    assert per_day < 60.0

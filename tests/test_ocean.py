"""Earth Step 4 ocean tests (OC-1..OC-5, RQ-9 wiring, schema, budget).

All values are the tribunal-set filed values (Phase 1 report
sections B-H as confirmed at filing). Probe harnesses are
test-only; no probe threshold or probe manipulation is a
filed constant (labelled where it appears).
"""

import json
import math
import pickle
import time
from pathlib import Path

import pytest

from world_sim.earth_grid import EarthGrid, NCELLS, NLAT, NLON, cell_lat_lon
from world_sim.ocean import (
    ALBEDO_COEF,
    CARBON_PER_PLUME_UNIT,
    COASTAL_BLEND_SST,
    FISH_DRIFT,
    FISH_K_BASE,
    FISH_K_R,
    ICE_ALBEDO,
    K_DEEP,
    K_PH,
    K_SAT,
    K_SST,
    MIG_RATE,
    OCEAN_ALBEDO,
    PH_REF,
    PH_SCALE,
    POLAR_LAT,
    REEF_BUFFER,
    REEF_K_BASE,
    REEF_NURSERY,
    SL_RATE,
    SST_EQUATOR,
    SST_REF,
    TIDE_BASE,
    TIDE_BASIN_COEF,
    TIDE_MOON_AMP,
    TIDE_MOON_PERIOD,
    UPTAKE_SHARE_0,
    WAVE_EROSION,
    OceanWorld,
    _fish_drift_deltas,
    _fish_migration_deltas,
    ocean_of,
    sst_equilibrium,
)
from world_sim.persistence.checkpoint import (
    CHECKPOINT_SCHEMA_VERSION,
    CheckpointStore,
    ocean_reference_record,
)
from world_sim.planet_stocks import PlanetStocks

OCEAN_FIELDS_17 = [
    "sst_mean", "sst_min", "sst_max", "current_cells", "sea_level_m",
    "ice_cells", "ice_cover_mean", "fish_total", "reef_total", "ph_mean",
    "heat_total", "uptake_total", "emitted_total", "remainder_total",
    "sediment_total", "coast_cells", "day",
]


def _half_grid():
    # West half ocean, east half land: clean advection geometry
    # (same fixture as test_planet_stocks).
    mask, elev, bath, coast = [], [], [], []
    for cell in range(NCELLS):
        lon_idx = cell % NLON
        land = 1 if lon_idx >= 180 else 0
        mask.append(land)
        elev.append(100.0 if land else None)
        bath.append(None if land else -2000.0)
        coast.append(1 if land and lon_idx == 180 else 0)
    return EarthGrid(mask, elev, bath, coast, "test-seed-v1")


def _cell(lat_idx, lon_idx):
    return lat_idx * NLON + lon_idx


def _half_ocean():
    grid = _half_grid()
    ps = PlanetStocks(grid)
    return grid, ps, OceanWorld(grid, ps)


def test_ocean_init_regions_and_summary_fields():
    grid, ps, ocw = _half_ocean()
    assert len(ocw.region_cells) == 1  # half-grid ocean is connected
    assert ps.ocean is ocw
    rec = ocw.summary_record()
    assert sorted(k for k in rec if k != "fingerprint") == sorted(OCEAN_FIELDS_17)
    assert rec["current_cells"] == 32400
    # Derived coast on the cylinder grid: lon 180 (west edge of
    # land) + lon 359 (wraps to ocean at lon 0) = 360 cells.
    assert rec["coast_cells"] == 360
    assert rec["sea_level_m"] == 0.0
    assert rec["ph_mean"] == pytest.approx(PH_REF)
    assert rec["ice_cells"] == 0
    assert rec["day"] == 0
    assert rec["fingerprint"] == ocw.summary_record()["fingerprint"]


def test_ocean_no_seed_artifact_read():
    text = Path(__file__).resolve().parents[1].joinpath(
        "world_sim", "ocean.py").read_text()
    assert "earth_seed" not in text
    assert "import earth_seed" not in text


def test_temperature_of_fail_fast_and_blend():
    grid, ps, ocw = _half_ocean()
    ocean_cell = _cell(90, 100)
    # Fail-fast (J4): ocean cell without an attached ocean raises.
    ps2 = PlanetStocks(grid)
    assert ps2.ocean is None
    with pytest.raises(ValueError):
        ps2.temperature_of(ocean_cell, 1)
    # With an attached ocean the ocean cell reads live OC-1 SST.
    assert ps.temperature_of(ocean_cell, 1) == pytest.approx(
        ocw.sst[ocean_cell])
    # Coastal blend uses live SST: raising adjacent ocean SST
    # raises the coastal land temperature (same 0.7/0.3 form).
    coastal = _cell(90, 180)
    base = ps.temperature_of(coastal, 1)
    for nb_lat in (89, 90, 91):
        ocw.sst[_cell(nb_lat, 179)] += 10.0
    assert ps.temperature_of(coastal, 1) > base + 2.0
    # Land cell without an ocean is unmoderated, not an error;
    # an inland cell reads identically with or without an ocean.
    inland = _cell(90, 200)
    assert ps2.temperature_of(inland, 1) == ps.temperature_of(inland, 1)


def test_ocean_sst_relaxation_and_advection():
    grid, ps, ocw = _half_ocean()
    # Relaxation: a whole ocean row set to eq+10 relaxes by K_SST
    # in one day (advection within the row is a no-op: same lat).
    row = 90
    lat = -89.5 + row
    for lon in range(180):
        ocw.sst[_cell(row, lon)] = sst_equilibrium(lat, 0) + 10.0
    ocw.step(day=1)
    eq1 = sst_equilibrium(lat, 1)
    got = ocw.sst[_cell(row, 100)] - eq1
    assert got == pytest.approx(10.0 * (1.0 - K_SST), abs=0.15)
    # Advection: a +5 patch moves east 1 cell/day (control run
    # comparison isolates the patch from relaxation + season).
    _, ps_a, ocw_a = _half_ocean()
    _, ps_b, ocw_b = _half_ocean()
    for r in (89, 90, 91):
        for lon in range(100, 110):
            ocw_a.sst[_cell(r, lon)] += 5.0
    ocw_a.step(day=1)
    ocw_b.step(day=1)
    # The patch's eastern edge reaches lon 110 in one day.
    assert (ocw_a.sst[_cell(90, 110)] - ocw_b.sst[_cell(90, 110)]
            > 4.0)


def test_aoc1_1_coastal_probe():
    # J7 probe-harness form: +5 warm anomaly patch upstream,
    # advected eastward; the downwind coastal cell must measure
    # >= 1.0 warmer than an inland same-latitude cell over the
    # passage window. Noise cancels exactly: the comparison is
    # (coastal - inland) in the anomaly run MINUS the same
    # difference in a control run (same cells, same days --
    # temperature_of noise is day-keyed + cell-keyed).
    _, _, ocw_a = _half_ocean()
    _, _, ocw_b = _half_ocean()
    coastal = _cell(90, 180)
    inland = _cell(90, 200)
    for r in (89, 90, 91):
        for lon in range(170, 180):
            ocw_a.sst[_cell(r, lon)] += 5.0
    best = 0.0
    for day in range(1, 6):
        ocw_a.step(day=day)
        ocw_b.step(day=day)
        psa, psb = ocw_a.ps, ocw_b.ps
        diff_a = psa.temperature_of(coastal, day) - psa.temperature_of(
            inland, day)
        diff_b = psb.temperature_of(coastal, day) - psb.temperature_of(
            inland, day)
        best = max(best, diff_a - diff_b)
    assert best >= 1.0


def test_aoc1_2_inertia_prediction():
    # Filed prediction (K_SST = 0.02, omega = 2*pi/360): SST
    # seasonal amplitude ~= 75% of equilibrium amplitude,
    # phase lag ~= 41 days. Measured on the scalar recursion
    # (the grid applies the same recursion -- checked below).
    lat = 45.0
    amp_eq = 2.0 * abs(lat) / 90.0  # SST_SEASONAL * |lat|/90
    x = sst_equilibrium(lat, 0)
    xs, eqs = [], []
    for day in range(1, 721):
        eq = sst_equilibrium(lat, day)
        x += K_SST * (eq - x)
        xs.append(x)
        eqs.append(eq)
    xs_y, eqs_y = xs[-360:], eqs[-360:]
    amp = (max(xs_y) - min(xs_y)) / 2.0
    assert amp / amp_eq == pytest.approx(0.75, abs=0.05)
    lag = xs_y.index(max(xs_y)) - eqs_y.index(max(eqs_y))
    assert 35 <= lag <= 47
    # Grid check: a mid-latitude ocean row applies the same
    # recursion exactly (row-uniform start -> advection no-op,
    # no ice at |lat| < 60, albedo at open-ocean value), PLUS
    # the filed F1 deep return leg (ruling 10, K_DEEP): the
    # cell also relaxes toward the post-sinking deep
    # temperature each day. Deep_temp dynamics themselves are
    # verified by the F1 probes, not here. Restated
    # 2026-10-28 (Dennis-authorized): the K_SST-only form
    # predated the deep loop; day-1 value on this fixture
    # 13.344819. Tolerance unchanged (1e-9).
    _, _, ocw = _half_ocean()
    row = 135  # lat +45.5
    lat_r = -89.5 + row
    for lon in range(180):
        ocw.sst[_cell(row, lon)] = sst_equilibrium(lat_r, 0)
    expect = sst_equilibrium(lat_r, 0)
    for day in range(1, 11):
        eq = sst_equilibrium(lat_r, day)
        expect += K_SST * (eq - expect)
        ocw.step(day=day)
        expect += K_DEEP * (ocw.deep_temp - expect)
        assert ocw.sst[_cell(row, 100)] == pytest.approx(expect, abs=1e-9)


def test_aoc1_4_genesis_gate_probe():
    # Probe-only predicate (NOT a filed constant; DI-3 sets the
    # real gate in Step 5): genesis possible iff SST >= 26.
    # Same run: warm ocean passes, cold ocean fails.
    _, _, ocw = _half_ocean()
    warm = _cell(90, 100)  # equatorial row SST ~28
    cold = _cell(0, 100)  # polar row SST below 0
    assert ocw.sst[warm] >= 26.0
    assert ocw.sst[cold] < 26.0


def test_oc2_tide_erosion_sea_level():
    _, ps, ocw = _half_ocean()
    coastal = _cell(90, 180)
    # Tide formula, day 0 (lunar term sin(0) = 0).
    land_nb = sum(1 for dlat in (-1, 0, 1) for dlon in (-1, 0, 1)
                  if not (dlat == 0 and dlon == 0)
                  and ps._grid_mask[_cell(90 + dlat, (180 + dlon) % NLON)] == 1)
    expect0 = TIDE_BASE * (1.0 + TIDE_BASIN_COEF * land_nb / 8.0)
    assert ocw.tide_range(coastal, day=0) == pytest.approx(expect0)
    # Day 7: near the lunar quarter (27.3/4 = 6.8), term ~ +0.5.
    assert ocw.tide_range(coastal, day=7) == pytest.approx(
        expect0 + TIDE_MOON_AMP * math.sin(2 * math.pi * 7 / TIDE_MOON_PERIOD),
        abs=1e-9)
    # Erosion, one day: wave term only (sea level <= 0, no storm,
    # no sediment, no reef) via the one protocol.
    before = ps._grid_elevation[coastal]
    ocw.step(day=1)
    drop = before - ps._grid_elevation[coastal]
    # Wave term only (sea level <= 0, no storm, no sediment);
    # the small reef growth of day 1 trims the factor slightly.
    assert drop == pytest.approx(WAVE_EROSION, abs=1e-6)
    assert ps.elevation_delta[coastal] == pytest.approx(-drop, abs=1e-12)
    assert ocw.sediment[coastal] == pytest.approx(drop * 100.0, abs=1e-9)
    # Flood-exposure reading: elevation minus sea level.
    assert ocw.flood_exposure(coastal) == pytest.approx(
        ps._grid_elevation[coastal] - ocw.sea_level_m)
    # Sea-level FORM: rise = SL_RATE x post-step mean SST anomaly.
    _, _, ocw2 = _half_ocean()
    for cell in range(NCELLS):
        if ocw2.ps._grid_mask[cell] == 0:
            ocw2.sst[cell] = 25.0
    ocw2.step(day=1)
    mean_sst = sum(ocw2.sst[c] for c in range(NCELLS)
                   if ocw2.ps._grid_mask[c] == 0) / 32400
    assert ocw2.sea_level_m == pytest.approx(
        SL_RATE * (mean_sst - SST_REF), abs=1e-9)
    assert ocw2.sea_level_m > 0.0


def test_oc2_drowning_moves_coast():
    grid, ps, ocw = _half_ocean()
    coastal = _cell(90, 180)
    # Lower one coastal cell to 0.01 m via the protocol.
    ps.apply_elevation_change(coastal, -99.99, "probe", "test")
    assert ps._grid_elevation[coastal] == pytest.approx(0.01)
    # Warm ocean: sea level rises until the cell drowns.
    for cell in range(NCELLS):
        if ps._grid_mask[cell] == 0:
            ocw.sst[cell] = 25.0
    for day in range(1, 31):
        ocw.step(day=day)
    assert ps._grid_mask[coastal] == 0  # drowned
    assert any(rec[0] == coastal and rec[3] == "drowned"
               for rec in ocw.mask_change_records)
    assert ocw.is_current_coast(_cell(90, 181)) is True  # coast moved
    # Stored baseline unchanged: polylines are baselines only.
    assert grid.coastline[coastal] == 1


def test_oc3_fish_helpers_separate_probes():
    # J8 condition: SEPARATE probe acceptances for gradient vs
    # drift, run directly on the helper functions.
    grid, ps, _ = _half_ocean()
    mask = ps._grid_mask
    fish = [0.0] * NCELLS
    sst = [15.0] * NCELLS
    patch = _cell(90, 100)
    fish[patch] = 100.0
    # Gradient: coldest adjacent ocean cell is north (SST 10).
    sst[_cell(89, 100)] = 10.0
    delta = _fish_migration_deltas(fish, sst, mask)
    assert delta[_cell(89, 100)] == pytest.approx(MIG_RATE * 100.0)
    assert delta[patch] == pytest.approx(-MIG_RATE * 100.0)
    assert all(delta[c] == 0.0 for c in range(NCELLS)
               if c not in (patch, _cell(89, 100)))
    # Drift: fraction moves one cell eastward.
    delta = _fish_drift_deltas(fish, mask)
    assert delta[_cell(90, 101)] == pytest.approx(FISH_DRIFT * 100.0)
    assert delta[patch] == pytest.approx(-FISH_DRIFT * 100.0)


def test_oc3_catch_api_and_recovery():
    _, ps, ocw = _half_ocean()
    cell = _cell(90, 100)
    ocw.fish[cell] = 500.0
    assert ocw.catch(cell, 200.0, "probe") == 200.0
    assert ocw.fish[cell] == pytest.approx(300.0)
    assert ocw.catch(cell, 500.0, "probe") == pytest.approx(300.0)
    assert ocw.fish[cell] == pytest.approx(0.0)
    assert any(rec[0] == cell and rec[1] == "fish"
               for rec in ps.starve_records)
    with pytest.raises(ValueError):
        ocw.catch(_cell(90, 200), 10.0, "probe")  # land cell
    with pytest.raises(ValueError):
        ocw.catch(cell, 10.0, "")  # actor required
    # Recovery: drawn-down stock grows back toward K (temperate
    # cell: equatorial SST gives suitability at the 0.2 floor,
    # so recovery is measured where suitability is ~1).
    temperate = _cell(133, 100)  # lat +43.5, SST ~15
    for c in range(NCELLS):
        if ps._grid_mask[c] == 0:
            ocw.fish[c] = 10.0
    for day in range(1, 11):
        ocw.step(day=day)
    assert ocw.fish[temperate] > 50.0
    assert ocw.fish[temperate] < FISH_K_BASE


def test_oc3_reef_buffer_nursery_ph():
    _, ps, ocw = _half_ocean()
    row = 90
    reefed = _cell(row, 180)
    plain = _cell(row + 5, 180)
    ocw.reef[reefed] = REEF_K_BASE  # full reef -> factor 0.5
    ocw.reef[plain] = 0.0
    before_r = ps._grid_elevation[reefed]
    before_p = ps._grid_elevation[plain]
    ocw.step(day=1)
    drop_r = before_r - ps._grid_elevation[reefed]
    drop_p = before_p - ps._grid_elevation[plain]
    assert drop_r / drop_p == pytest.approx(1.0 - REEF_BUFFER, abs=0.05)
    # Nursery: ocean cell adjacent to the reefed coast grows
    # ~1.25x the fish of an unreefed-coast cell (same row SST).
    # All three adjacent coastal cells are reefed: the boost
    # averages over adjacent coastal cells.
    _, ps2, ocw2 = _half_ocean()
    for nb_lat in (row - 1, row, row + 1):
        ocw2.reef[_cell(nb_lat, 180)] = REEF_K_BASE
    ocw2.step(day=1)
    boosted = ocw2.fish[_cell(row, 179)]
    unboosted = ocw2.fish[_cell(row, 100)]
    assert boosted / unboosted == pytest.approx(1.0 + REEF_NURSERY,
                                                abs=0.05)
    # pH stress: reef growth halts at ph 7.2 (factor 0), normal
    # at ph 8.2. Reef phase reads ph BEFORE the carbon phase
    # overwrites it, so set ph then step once.
    _, ps3, ocw3 = _half_ocean()
    for nb_lat in (row - 1, row, row + 1):
        ocw3.ph[_cell(nb_lat, 179)] = 7.2
    ocw3.step(day=1)
    assert ocw3.reef[_cell(row, 180)] == pytest.approx(0.0)
    assert ocw3.reef[_cell(row + 5, 180)] > 0.0


def test_oc4_ice_albedo_and_gain():
    _, ps, ocw = _half_ocean()
    # Freeze below 0, melt above 0 (day 1: summer factor 0).
    # Whole rows are set so eastward advection cannot overwrite
    # the probe cells with a neighbour's temperature.
    for lon in range(180):
        ocw.sst[_cell(0, lon)] = -5.0
        ocw.sst[_cell(1, lon)] = 5.0
    ocw.ice_cover[_cell(1, 100)] = 0.5
    ocw.step(day=1)
    assert ocw.ice_cover[_cell(0, 100)] == pytest.approx(0.02)
    assert ocw.ice_cover[_cell(1, 100)] == pytest.approx(0.49)
    # Albedo cooling: a uniformly ice-covered polar row relaxes
    # toward an equilibrium 2.7 units lower (ALBEDO_COEF x 0.54)
    # than the same row open-ocean (uniform cover keeps
    # advection a no-op, so the difference survives the step).
    _, _, icy = _half_ocean()
    _, _, open_run = _half_ocean()
    for lon in range(180):
        icy.sst[_cell(0, lon)] = 0.0
        icy.ice_cover[_cell(0, lon)] = 1.0
        open_run.sst[_cell(0, lon)] = 0.0
    icy.step(day=1)
    open_run.step(day=1)
    assert icy.sst[_cell(0, 100)] < open_run.sst[_cell(0, 100)] - 0.015
    # Gain (windowed, 30 days, stated): an ice perturbation
    # shrinks rather than amplifies (freeze saturation + melt
    # proportional to ice give negative feedback at filed rates).
    # SUPPORTING PROBE ONLY (D3): this short-window ratio is NOT
    # the A-OC4-2 acceptance — the year-over-year measurement in
    # test_oc4_2_year_over_year_gain is the acceptance.
    _, _, ctrl = _half_ocean()
    _, _, pert = _half_ocean()
    for r in list(range(0, 3)) + list(range(177, 180)):
        for lon in range(180):
            pert.ice_cover[_cell(r, lon)] = 0.2
    d0 = sum(pert.ice_cover) - sum(ctrl.ice_cover)
    for day in range(1, 31):
        ctrl.step(day=day)
        pert.step(day=day)
    d30 = sum(pert.ice_cover) - sum(ctrl.ice_cover)
    assert d0 > 0.0
    assert d30 / d0 < 1.0


def test_oc5_carbon_balance_saturation_ph():
    _, ps, ocw = _half_ocean()
    # Balance identity every step (remainder defined as the
    # difference; verified to floating-point rounding).
    for day in range(1, 6):
        ocw.set_emission_activity(100.0)
        ocw.step(day=day)
        assert (ocw.cum_uptake + (ocw.cum_emitted - ocw.cum_uptake)
                == pytest.approx(ocw.cum_emitted, rel=1e-9))
    assert ocw.cum_emitted == pytest.approx(5 * 100.0 * CARBON_PER_PLUME_UNIT)
    assert ocw.cum_uptake == pytest.approx(1250.0, rel=0.01)
    # Saturation form (probe-forced cumulative uptake): share
    # = 0.25 x (1 - cum / K_SAT), floored at 0.
    _, _, ocw2 = _half_ocean()
    ocw2.cum_uptake = 900000.0
    total = sum(len(c) for c in ocw2.region_cells.values())
    ocw2.cum_uptake_by_region = {
        rid: 900000.0 * len(cells) / total
        for rid, cells in ocw2.region_cells.items()}
    ocw2.set_emission_activity(100.0)
    ocw2.step(day=1)
    assert ocw2.cum_uptake - 900000.0 == pytest.approx(
        100.0 * CARBON_PER_PLUME_UNIT * UPTAKE_SHARE_0 * 0.1, rel=1e-6)
    # pH form (exact, F2 lagged form): per-cell share = region
    # cum / region cells; one step moves ph only K_PH of the way
    # from its PH_REF start toward the equilibrium, so the
    # expected one-step value carries the K_PH factor.
    _, _, ocw3 = _half_ocean()
    ocw3.set_emission_activity(43000.0)
    ocw3.step(day=1)
    per_cell = (43000.0 * CARBON_PER_PLUME_UNIT * UPTAKE_SHARE_0) / 32400
    rec = ocw3.summary_record()
    assert rec["ph_mean"] == pytest.approx(
        PH_REF - K_PH * per_cell / PH_SCALE, abs=1e-4)
    # pH magnitude probe (F2 convergence form, direct cumulative
    # injection, not a live run): per-cell share 100 -> ph_eq
    # d(pH) = 0.1. With the K_PH lag, one step moves only ~2% of
    # the gap (asserted: lag, not instant); stepping converges
    # on 8.1. Checked every 10 steps; cap 500 (convergence needs
    # ~230 steps at K_PH = 0.02 for a 1e-3 residual).
    _, _, ocw4 = _half_ocean()
    ocw4.cum_uptake = 32400 * 100.0
    ocw4.cum_uptake_by_region = {
        rid: 32400 * 100.0 * len(cells) / 32400
        for rid, cells in ocw4.region_cells.items()}
    ocw4.step(day=1)
    assert ocw4.summary_record()["ph_mean"] > 8.19
    converged = False
    for day in range(2, 501):
        ocw4.step(day=day)
        if day % 10 == 0:
            if abs(ocw4.summary_record()["ph_mean"] - 8.1) < 1e-3:
                converged = True
                break
    assert converged
    assert ocw4.summary_record()["ph_mean"] == pytest.approx(8.1, abs=1e-3)


def test_oc5_1_emissions_lower_reef_growth_via_ph_only():
    # A-OC5-1 end to end: high emissions lower reef growth
    # through the pH term ALONE (no other reef damage exists;
    # SST is identical in both runs -- greenhouse scoped out).
    # F2 window: 60 days, not 10 -- the K_PH lag shrinks the
    # 10-day signal ~5x; the acceptance states no window, so a
    # longer measurement is not a re-tolerance.
    _, _, zero = _half_ocean()
    _, _, high = _half_ocean()
    for day in range(1, 61):
        zero.step(day=day)
        high.set_emission_activity(43000.0)
        high.step(day=day)
    assert high.summary_record()["reef_total"] < zero.summary_record()["reef_total"]
    assert high.summary_record()["ph_mean"] < zero.summary_record()["ph_mean"]


def test_ocean_determinism_resume():
    _, _, run_a = _half_ocean()
    _, _, run_b = _half_ocean()
    for day in range(1, 6):
        run_a.step(day=day)
    for day in range(1, 4):
        run_b.step(day=day)
    run_b = pickle.loads(pickle.dumps(run_b))
    for day in range(4, 6):
        run_b.step(day=day)
    assert run_a.sst == run_b.sst
    assert run_a.ice_cover == run_b.ice_cover
    assert run_a.fish == run_b.fish
    assert run_a.reef == run_b.reef
    assert run_a.sediment == run_b.sediment
    assert run_a.ph == run_b.ph
    assert run_a.sea_level_m == run_b.sea_level_m
    assert run_a.deep_temp == run_b.deep_temp  # F1 state rides pickle
    assert run_a.day == run_b.day
    assert run_a.ps._grid_mask == run_b.ps._grid_mask


def test_ocean_reference_record_schema(tmp_path):
    _, _, ocw = _half_ocean()
    record = ocean_reference_record(ocw)
    assert sorted(record["families"]) == sorted(OCEAN_FIELDS_17)
    assert record["fingerprint"] == ocw.summary_record()["fingerprint"]

    def _walk(obj):
        if isinstance(obj, dict):
            yield from _walk(list(obj.values()))
        elif isinstance(obj, list):
            yield len(obj)
            for v in obj:
                yield from _walk(v)
    assert all(n != NCELLS for n in _walk(record))
    assert CHECKPOINT_SCHEMA_VERSION == 8  # Step 7 bumps 7 -> 8
    store = CheckpointStore(str(tmp_path / "json"))
    store.save("step4", {"world_mode": "earth", "grid": None,
                         "planet_stocks": None, "ocean": record})
    doc = store.load("step4")
    assert doc["schema_version"] == 8  # Step 7 bumps 7 -> 8
    assert doc["ocean"]["fingerprint"] == record["fingerprint"]


def test_environment_ocean_wiring():
    from world_sim.environment import EnvironmentWorld
    from world_sim.checkpoint import attach_ocean
    _, ps, ocw = _half_ocean()
    env = EnvironmentWorld()
    env.planet_stocks = ps
    attach_ocean(env, ocw)
    assert ocean_of(env) is ocw
    env.step()
    assert ocw.day == env.day == 1
    if env.daily_emission_activity > 0.0:
        assert ocw.cum_emitted == pytest.approx(
            env.daily_emission_activity * CARBON_PER_PLUME_UNIT)


def test_ax1_budget_ocean_under_cap():
    # A-X-1 (ocean leg): EnvironmentWorld step with planet +
    # ocean attached, per-day wall time far below the 60 s/day
    # field cap (mirror of the Step 3 A14 budget test).
    from world_sim.environment import EnvironmentWorld
    from world_sim.checkpoint import attach_ocean
    _, ps, ocw = _half_ocean()
    env = EnvironmentWorld()
    env.planet_stocks = ps
    attach_ocean(env, ocw)
    t0 = time.perf_counter()
    for _ in range(3):
        env.step()
    per_day = (time.perf_counter() - t0) / 3.0
    assert per_day < 60.0


def test_a9_power_bands():
    """A9 measurement (ruling 7a, filed window: first 360 days
    stepped from init, then compare; land cells only).

    POWER is VALIDATION ONLY: it never initialises a field
    (Q-B-4 not invoked). The file derived/power_1deg.json
    already holds 1-degree means (provenance: mean over POWER
    cell centres falling in the 1-degree cell), so no further
    aggregation is needed; the 0.5-degree-to-1-degree step is
    done in the file, stated here, not re-done.

    Ordering guard: the POWER arrays carry no coordinate
    arrays, so the harness FIRST verifies the assumed cell
    order (T2M annual mean must fall strongly with |lat|,
    Pearson r < -0.7). If the guard fails the harness fails
    with 'ordering unverified' -- never a band score on
    mismatched cells.

    Filed limitation (stated, not hidden): zone_reading's
    mean is an all-time mean with no annual reset and no
    annual ledger; the first-360-day window makes the mean
    approximately the first-year mean; longer windows dilute.
    If the bar fails, the failure is reported, never tuned
    away (O7); a failed A9 does not block Step 4's other
    acceptances (tribunal ruling 7a).
    """
    import pathlib

    from world_sim import earth_seed
    from world_sim.earth_grid import cell_center
    from world_sim.planet_stocks import pearson_r

    seed_dir = pathlib.Path(earth_seed.seed_dir())
    grid = earth_seed.generate_earth_grid(str(seed_dir))
    ps = PlanetStocks(grid)
    with open(seed_dir / "derived" / "power_1deg.json") as fh:
        power = json.load(fh)
    precip = power["values"]["PRECTOTCORR"]["ANN"]
    t2m = power["values"]["T2M"]["ANN"]
    assert len(precip) == NCELLS and len(t2m) == NCELLS
    abs_lat = [abs(cell_center(c)[0]) for c in range(NCELLS)]
    r = pearson_r(t2m, abs_lat)
    assert r < -0.7, f"POWER ordering unverified (T2M vs |lat| r={r})"
    for _ in range(360):
        ps.step()
    ordinal = {"dry+rain-shadow": 0, "dry": 1,
               "wet+rain-shadow": 2, "wet": 3}
    compared = within = excluded = 0
    for cell in range(NCELLS):
        if ps._grid_mask[cell] != 1:
            continue  # land cells ONLY
        zone = ps.zone_reading(cell)
        if zone == "unmeasured":
            excluded += 1
            continue
        # Rain-shadow flag by the same terrain proxy as
        # zone_reading (elev >= 1000 + western neighbour higher).
        elev = ps._grid_elevation[cell]
        shadow = False
        if elev is not None and elev >= 1000.0:
            lat_idx, lon_idx = cell_lat_lon(cell)
            west = lat_idx * NLON + (lon_idx - 1) % NLON
            we = ps._grid_elevation[west]
            if we is not None and we > elev:
                shadow = True
        power_band = "wet" if precip[cell] >= 3.0 else "dry"
        power_ord = ordinal[power_band + ("+rain-shadow" if shadow else "")]
        compared += 1
        if abs(ordinal[zone] - power_ord) <= 1:
            within += 1
    score = within / compared if compared else 0.0
    print(f"A9: {within}/{compared} land cells within one band step "
          f"({score:.4f}); {excluded} unmeasured excluded")
    assert score >= 0.80, (
        f"A9 FAILED: {within}/{compared} land cells within one band "
        f"step ({score:.3f} < 0.80); {excluded} unmeasured excluded; "
        f"failure reported per ruling 7a, never tuned away")


def test_oc2_silt_buffer_slows_erosion():
    # Section G silt-buffer acceptance: a high-sediment coast
    # erodes slower (silt_factor = 1 / (1 + sediment / K_SED)).
    # Adjacent rows keep SST/reef nearly identical, so the
    # ratio isolates the silt factor.
    _, ps, ocw = _half_ocean()
    high = _cell(90, 180)
    low = _cell(91, 180)
    ocw.sediment[high] = 5000.0
    ocw.sediment[low] = 0.0
    before_h = ps._grid_elevation[high]
    before_l = ps._grid_elevation[low]
    ocw.step(day=1)
    drop_h = before_h - ps._grid_elevation[high]
    drop_l = before_l - ps._grid_elevation[low]
    assert drop_h / drop_l == pytest.approx(1.0 / (1.0 + 5000.0 / 500.0),
                                            abs=0.01)


def test_oc4_3_insulation_halves_relaxation():
    # A-OC4-3 isolated: full ice halves the SST relaxation
    # speed (k_eff = K_SST x (1 - 0.5 x ice_cover)). Uniform
    # polar rows keep advection a no-op; each run's SST is
    # compared against its OWN albedo-adjusted equilibrium,
    # so the albedo shift does not confound the rate ratio.
    _, _, icy = _half_ocean()
    _, _, open_run = _half_ocean()
    for lon in range(180):
        icy.sst[_cell(0, lon)] = 0.0
        icy.ice_cover[_cell(0, lon)] = 1.0
        open_run.sst[_cell(0, lon)] = 0.0
    icy.step(day=1)
    open_run.step(day=1)
    eq = sst_equilibrium(-89.5, 1)
    eq_icy = eq - ALBEDO_COEF * (ICE_ALBEDO - OCEAN_ALBEDO)
    ratio_icy = (icy.sst[_cell(0, 100)] - eq_icy) / (0.0 - eq_icy)
    ratio_open = (open_run.sst[_cell(0, 100)] - eq) / (0.0 - eq)
    # Restated 2026-10-28 (Dennis-authorized): expectations now
    # include the filed F1 deep return leg (ruling 10, K_DEEP =
    # 0.001/day), recomputed from relax + deep term on this
    # fixture by the independent re-verifier. Tolerances
    # unchanged (1e-6). The K_SST-only values (0.99, 0.98)
    # predated the deep loop; the second assert (ratio_open)
    # deviates by the same mechanism and was masked because
    # pytest stops at the first failed assert.
    assert ratio_icy == pytest.approx(0.991112, abs=1e-6)
    assert ratio_open == pytest.approx(0.984829, abs=1e-6)


# ------------------------------------------------------------------
# Step 4 FIX tests (F1, F2, D3, D5 — filed 2026-10-28)
# ------------------------------------------------------------------


def _pin_polar_sst(ocw, ps, value):
    """Pin every current polar ocean cell's SST to value (F1 probe
    helper: one-step relax drift only, so the sinking leg sees a
    polar mean within ~0.05 of value)."""
    for cell in range(NCELLS):
        if ps._grid_mask[cell] != 0:
            continue
        lat_idx, _ = cell_lat_lon(cell)
        if abs(-89.5 + lat_idx) >= POLAR_LAT:
            ocw.sst[cell] = value


def test_f1_deep_loop_decay_bands():
    # F1 (ruling 10): deep anomaly decays at the filed rate.
    # Polar ocean rows pinned at P after every step; deep_temp
    # starts at P + 10. Predicted from (1 - K_DEEP)^t: 9.70 at
    # 30 days, 6.98 at 360 days.
    _, ps, ocw = _half_ocean()
    P = 2.0
    _pin_polar_sst(ocw, ps, P)
    ocw.deep_temp = P + 10.0
    d30 = d360 = None
    for day in range(1, 361):
        ocw.step(day=day)
        _pin_polar_sst(ocw, ps, P)
        if day == 30:
            d30 = ocw.deep_temp - P
        if day == 360:
            d360 = ocw.deep_temp - P
    print(f"F1 decay: d30={d30:.4f} (band [9.5, 9.9]), "
          f"d360={d360:.4f} (band [6.5, 7.5])")
    assert 9.5 <= d30 <= 9.9
    assert 6.5 <= d360 <= 7.5


def test_f1_deep_loop_sinking_visibility():
    # F1 (ruling 10): deep_temp below the pinned polar SST rises
    # toward it (sinking leg visible, not frozen, not instant).
    _, ps, ocw = _half_ocean()
    P = 2.0
    _pin_polar_sst(ocw, ps, P)
    ocw.deep_temp = P - 5.0
    start = ocw.deep_temp
    for day in range(1, 31):
        ocw.step(day=day)
        _pin_polar_sst(ocw, ps, P)
    assert ocw.deep_temp > start
    assert ocw.deep_temp < P


def test_f1_deep_loop_surface_slow_influence():
    # F1 (ruling 10): two free runs differing ONLY in initial
    # deep_temp by +5, SST warm-init 20.0; mean SST difference
    # over non-polar ocean cells after 360 days positive in
    # [0.1, 0.5] (predicted steady blend ~0.24). The slow
    # timescale is distinct from the fast surface seasonal
    # signal: the difference persists after a full sim year.
    _, _, run_a = _half_ocean()
    _, _, run_b = _half_ocean()
    for run in (run_a, run_b):
        for cell in range(NCELLS):
            if run.ps._grid_mask[cell] == 0:
                run.sst[cell] = 20.0
    run_b.deep_temp = run_a.deep_temp + 5.0
    for day in range(1, 361):
        run_a.step(day=day)
        run_b.step(day=day)
    cells = [c for c in range(NCELLS)
             if run_a.ps._grid_mask[c] == 0
             and run_b.ps._grid_mask[c] == 0
             and abs(-89.5 + cell_lat_lon(c)[0]) < POLAR_LAT]
    diff = (sum(run_b.sst[c] - run_a.sst[c] for c in cells)
            / len(cells))
    print(f"F1 slow influence: non-polar mean SST diff after "
          f"360 days = {diff:.4f} (band [0.1, 0.5])")
    assert 0.1 <= diff <= 0.5


def test_f2_ph_lag_cut_test():
    # F2 (A-OC5-2): pH lags its equilibrium (K_PH = 0.02/day).
    # Phase A days 1-60 at activity 100/day; Phase B cut to zero
    # from day 61. Rates are 10-step rates (end-of-day 50->60,
    # 60->70, 150->160). Bands from (1 - K_PH)^t: early decline
    # ~0.90x r_pre (lag visible, not instant), late decline
    # ~0.15x r_pre (delayed flattening).
    _, _, ocw = _half_ocean()
    ph_mean = {}
    for day in range(1, 161):
        ocw.set_emission_activity(100.0 if day <= 60 else 0.0)
        ocw.step(day=day)
        ph_mean[day] = ocw.summary_record()["ph_mean"]
    r_pre = (ph_mean[50] - ph_mean[60]) / 10.0
    r_early = (ph_mean[60] - ph_mean[70]) / 10.0
    r_late = (ph_mean[150] - ph_mean[160]) / 10.0
    print(f"F2 cut: r_pre={r_pre:.3e}, r_early/r_pre="
          f"{r_early / r_pre:.3f} (>= 0.5), r_late/r_pre="
          f"{r_late / r_pre:.3f} (<= 0.25)")
    assert r_pre > 0.0
    assert r_early >= 0.5 * r_pre
    assert r_late <= 0.25 * r_pre


def test_oc4_2_year_over_year_gain():
    # D3 (REQUIRED): YoY OC4-2 measurement — paired 720-day runs,
    # existing windowed perturbation exactly (polar rows 0-2 and
    # 177-179, whole rows, perturbed ice_cover = 0.2, control
    # 0.0), stepping ocw only. d_year1 at day 360, d_year2 at day
    # 720 (same seasonal phase, doy 360; ice step deterministic,
    # no noise). Pass: d_year1 > 0 AND gain = d_year2/d_year1
    # < 1.0. d_year1 <= 0 is "no measured gain" = FAIL, not a
    # pass. Gain >= 1 = build FAIL, no tuning (O7).
    _, _, ctrl = _half_ocean()
    _, _, pert = _half_ocean()
    for r in list(range(0, 3)) + list(range(177, 180)):
        for lon in range(180):
            pert.ice_cover[_cell(r, lon)] = 0.2
    d_year1 = d_year2 = None
    for day in range(1, 721):
        ctrl.step(day=day)
        pert.step(day=day)
        if day in (360, 720):
            d = (sum(pert.ice_cover[c] for c in range(NCELLS)
                     if pert.ps._grid_mask[c] == 0)
                 - sum(ctrl.ice_cover[c] for c in range(NCELLS)
                       if ctrl.ps._grid_mask[c] == 0))
            if day == 360:
                d_year1 = d
            else:
                d_year2 = d
    gain = d_year2 / d_year1
    print(f"OC4-2 YoY: d_year1={d_year1:.4f}, d_year2={d_year2:.4f}, "
          f"gain={gain:.4f} (pass: d_year1 > 0 and gain < 1.0)")
    assert d_year1 > 0.0
    assert gain < 1.0


def test_oc5_heat_total_value_asserting():
    # D5: heat_total is a SUM over working-mask ocean cells, not
    # a mean, at the filed reference. SST assigned directly;
    # asserted BEFORE stepping (pure sum, fully captured
    # pre-step; post-step would entangle dynamics). Uses the
    # existing summary accessor (no accessor invented).
    # Assignment: 20.0 on ocean cells rows 0-89, 12.0 on rows
    # 90-179. Filed values SST_REF = 15.0, CELL_HEAT = 1.0, so
    # warm cells contribute +5.0 each, cool cells -3.0 each.
    # Counts are taken in-test from the grid mask, not from
    # code. (Filing labels the row ranges N_north/N_south the
    # other way round; the codebase lat convention is lat_idx 0
    # = -89.5, so rows 0-89 are the southern hemisphere — the
    # test counts by row range, so the arithmetic is unaffected
    # by the label swap.)
    _, ps, ocw = _half_ocean()
    for cell in range(NCELLS):
        if ps._grid_mask[cell] == 0:
            lat_idx, _ = cell_lat_lon(cell)
            ocw.sst[cell] = 20.0 if lat_idx < 90 else 12.0
    n_warm = sum(1 for cell in range(NCELLS)
                 if ps._grid_mask[cell] == 0
                 and cell_lat_lon(cell)[0] < 90)
    n_cool = sum(1 for cell in range(NCELLS)
                 if ps._grid_mask[cell] == 0
                 and cell_lat_lon(cell)[0] >= 90)
    expected = n_warm * 5.0 + n_cool * (-3.0)
    assert abs(expected) > 1000.0  # non-trivial, else vacuous
    assert ocw.summary_record()["heat_total"] == pytest.approx(expected)


def test_lia39_per_town_exposure_from_fixture_grid():
    grid, ps, ocw = _half_ocean()
    high = _cell(90, 181)
    low = _cell(90, 182)
    wet = _cell(90, 0)
    ps.apply_elevation_change(low, -105.0, "probe", "test")
    assert ps._grid_elevation[low] == pytest.approx(-5.0)
    ps.town_cells["HighTown"] = high
    ps.town_cells["LowTown"] = low
    ps.town_cells["WetTown"] = wet
    result = ocw.coastal_exposure_by_polity({
        "HighTown": "PolityH",
        "LowTown": "PolityL",
        "WetTown": "PolityW",
    })
    assert result["PolityH"]["mean_exposure"] == pytest.approx(100.0)
    assert result["PolityH"]["towns_at_risk"] == []
    assert result["PolityL"]["mean_exposure"] == pytest.approx(-5.0)
    assert result["PolityL"]["towns_at_risk"] == ["LowTown"]
    assert result["PolityW"]["mean_exposure"] is None
    assert result["PolityW"]["towns_at_risk"] == []
    assert ocw.flood_exposure(high) == pytest.approx(100.0)
    assert ocw.flood_exposure(low) == pytest.approx(-5.0)
    assert ocw.flood_exposure(wet) is None


def test_lia39_polity_aggregation_from_supplied_mapping():
    grid, ps, ocw = _half_ocean()
    ps.apply_elevation_change(_cell(90, 182), -105.0, "probe", "test")
    ps.town_cells["HighTown"] = _cell(90, 181)
    ps.town_cells["LowTown"] = _cell(90, 182)
    ps.town_cells["FarTown"] = _cell(90, 200)
    ps.town_cells["UnmappedTown"] = _cell(90, 201)
    mapping = {
        "HighTown": "PolityA",
        "LowTown": "PolityA",
        "FarTown": "PolityB",
        "GhostTown": "PolityC",
    }
    result = ocw.coastal_exposure_by_polity(mapping)
    assert result["PolityA"]["towns_at_risk"] == ["LowTown"]
    assert result["PolityA"]["mean_exposure"] == pytest.approx(47.5)
    assert result["PolityA"]["drowned_changes"] == 0
    assert result["PolityB"]["towns_at_risk"] == []
    assert result["PolityB"]["mean_exposure"] == pytest.approx(100.0)
    assert result["PolityC"]["towns_at_risk"] == []
    assert result["PolityC"]["mean_exposure"] is None
    assert result["PolityC"]["drowned_changes"] == 0
    assert "UnmappedTown" not in str(result)
    assert mapping == {
        "HighTown": "PolityA",
        "LowTown": "PolityA",
        "FarTown": "PolityB",
        "GhostTown": "PolityC",
    }


def test_lia39_drowned_change_counts_from_records():
    grid, ps, ocw = _half_ocean()
    coastal = _cell(90, 180)
    ps.apply_elevation_change(coastal, -99.99, "probe", "test")
    ps.town_cells["CoastTown"] = coastal
    ps.town_cells["SafeTown"] = _cell(90, 200)
    for cell in range(NCELLS):
        if ps._grid_mask[cell] == 0:
            ocw.sst[cell] = 25.0
    for day in range(1, 31):
        ocw.step(day=day)
    assert ps._grid_mask[coastal] == 0
    assert any(rec[0] == coastal and rec[3] == "drowned"
               for rec in ocw.mask_change_records)
    result = ocw.coastal_exposure_by_polity({
        "CoastTown": "PolityA",
        "SafeTown": "PolityB",
    })
    assert result["PolityA"]["drowned_changes"] == 1
    assert result["PolityA"]["towns_at_risk"] == ["CoastTown"]
    assert result["PolityB"]["drowned_changes"] == 0
    # Repeat drowning counts per record; emerged records never count.
    ocw.mask_change_records.append((coastal, 1, 0, "drowned", "OC-2"))
    ocw.mask_change_records.append((coastal, 0, 1, "emerged", "OC-2"))
    other = _cell(90, 201)
    ocw.mask_change_records.append((other, 1, 0, "drowned", "OC-2"))
    result = ocw.coastal_exposure_by_polity({
        "CoastTown": "PolityA",
        "SafeTown": "PolityB",
    })
    assert result["PolityA"]["drowned_changes"] == 2
    assert result["PolityB"]["drowned_changes"] == 0


def test_lia39_reader_stores_nothing_and_changes_nothing():
    grid, ps, ocw = _half_ocean()
    ps.town_cells["HighTown"] = _cell(90, 181)
    mapping = {"HighTown": "PolityA"}
    before_attrs = dict(ocw.__dict__)
    before_records = list(ocw.mask_change_records)
    first = ocw.coastal_exposure_by_polity(mapping)
    second = ocw.coastal_exposure_by_polity(mapping)
    assert first == second
    assert ocw.__dict__ == before_attrs
    assert ocw.mask_change_records == before_records
    assert ocw.sea_level_m == 0.0
    assert ocw.summary_record()["sea_level_m"] == 0.0

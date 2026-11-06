"""Analytic phases inside daily steps (tribunal Q3/Q4, 2026-11-02).

Fractions are fixed code constants, version one. No sub-daily
stepping exists anywhere in this build: daily figures integrate
analytically over the phases, with no step-order change and no
new stepping loop.
"""
from world_sim.neutral_gen import (
    TOWN_GRAIN,
    TOWN_IRON,
    TOWN_TIMBER,
)

import math
import pickle

import pytest

from world_sim.construction import COperation, ConstructionWorld
from world_sim.earth_grid import NCELLS, NLON, EarthGrid, cell_center
from world_sim.emergent_generation import Town
from world_sim.land_ice import (
    DDF_ICE,
    GT_PER_M_WE_KM2,
    LandIceWorld,
    cell_area_km2,
    phase_melt,
    phase_melts,
)
from world_sim.ocean import OceanWorld
from world_sim.persistence.checkpoint import CHECKPOINT_SCHEMA_VERSION
from world_sim.planet_stocks import (
    PHASE_DAYLIGHT_FRACTION,
    PHASE_DIURNAL_AMPLITUDE_C,
    PHASE_FRACTIONS,
    PHASE_NAMES,
    PHASE_TEMPERATURE_OFFSETS,
    PlanetStocks,
    phase_temperatures,
)


def _make_world():
    towns = [
        Town(TOWN_IRON, 12000,
             {"iron_ore": 400, "coal": 300, "timber": 50, "grain": 30,
              "herbs": 0, "fibre": 20}, energy_supply=600, water_supply=400),
        Town(TOWN_GRAIN, 9000,
             {"iron_ore": 20, "coal": 20, "timber": 100, "grain": 400,
              "herbs": 20, "fibre": 80}, energy_supply=500, water_supply=600),
        Town(TOWN_TIMBER, 6000,
             {"iron_ore": 50, "coal": 50, "timber": 300, "grain": 200,
              "herbs": 100, "fibre": 50}, energy_supply=400, water_supply=400),
    ]
    distances = {(TOWN_IRON, TOWN_GRAIN): 2.0,
                 (TOWN_IRON, TOWN_TIMBER): 3.0,
                 (TOWN_GRAIN, TOWN_TIMBER): 2.0}
    return ConstructionWorld(towns, seed=20261024, distances=distances,
                             import_enabled=False)


def _gen(town, gtype, capacity=20.0):
    return COperation(
        entity_id=f"gen_{town}_{gtype}", name=f"{town} {gtype} Generator",
        town=town, output="energy", inputs={}, capacity=capacity,
        workforce=capacity, labourers=capacity * 0.7,
        skilled=capacity * 0.3, price=4.0, margin=1.0, sector="Energy",
        kind="generator", generator_type=gtype, training_factor=1.0,
        condition=1.0, cash=1000.0)


def _half_grid():
    mask, elev, bath, coast = [], [], [], []
    for cell in range(NCELLS):
        lon_idx = cell % NLON
        land = 1 if lon_idx >= 180 else 0
        mask.append(land)
        elev.append(100.0 if land else None)
        bath.append(None if land else -2000.0)
        coast.append(1 if land and lon_idx == 180 else 0)
    return EarthGrid(mask, elev, bath, coast, "test-seed-v1")


# ---------------------------------------------------------------- Q3 fractions


def test_fractions_sum_order_and_bounds():
    assert PHASE_NAMES == ("night", "morning", "noon", "evening")
    assert PHASE_FRACTIONS == (0.25, 0.25, 0.25, 0.25)
    assert sum(PHASE_FRACTIONS) == 1.0
    bounds = [0.00, 0.25, 0.50, 0.75, 1.00]
    running = 0.0
    for i, frac in enumerate(PHASE_FRACTIONS):
        running += frac
        assert running == bounds[i + 1]


def test_daylight_fraction_is_day_phase_sum():
    assert PHASE_DAYLIGHT_FRACTION == 0.75
    assert PHASE_DAYLIGHT_FRACTION == sum(PHASE_FRACTIONS[1:])


def test_offsets_sum_zero_and_mean_preserved():
    assert PHASE_TEMPERATURE_OFFSETS == (-0.5, 0.0, 0.5, 0.0)
    assert sum(PHASE_TEMPERATURE_OFFSETS) == 0.0
    assert PHASE_DIURNAL_AMPLITUDE_C == 5.0
    for daily in (-10.0, -2.5, 0.0, 1.0, 12.5, 30.0):
        temps = phase_temperatures(daily)
        assert len(temps) == 4
        assert temps == (daily - 2.5, daily, daily + 2.5, daily)
        mean = math.fsum(f * t for f, t in zip(PHASE_FRACTIONS, temps))
        assert mean == pytest.approx(daily, abs=1e-12)


# ---------------------------------------------------------------- R1 solar


def test_solar_night_zero_and_phase_sum_exact():
    w = _make_world()
    solar = _gen(TOWN_IRON, "solar")
    for day in range(1, 11):
        w.day = day
        phases = w.solar_phase_factors()
        assert phases["night"] == 0.0
        base = min(0.80, 0.55 + 0.25 * math.sin(day * 0.9))
        assert phases["morning"] == base
        assert phases["noon"] == base
        assert phases["evening"] == base
        phase_sum = sum(PHASE_FRACTIONS[i] * phases[name]
                        for i, name in enumerate(PHASE_NAMES))
        assert w.generator_cf(solar) == phase_sum
        assert w.generator_cf(solar) == pytest.approx(
            PHASE_DAYLIGHT_FRACTION * base, abs=1e-12)


def test_solar_floor_gone():
    # Day 5: base 0.55 + 0.25*sin(4.5) is below 0.40, so the
    # daylight-factored factor falls below the old 0.30 floor.
    # The floor is gone for solar ONLY (tribunal R1).
    w = _make_world()
    solar = _gen(TOWN_IRON, "solar")
    w.day = 5
    base = min(0.80, 0.55 + 0.25 * math.sin(5 * 0.9))
    assert base < 0.40
    assert w.generator_cf(solar) < 0.30
    assert w.generator_cf(solar) == pytest.approx(0.75 * base, abs=1e-12)


def test_other_generator_types_unmoved():
    w = _make_world()
    for day in (1, 5, 9):
        w.day = day
        wind = _gen(TOWN_IRON, "wind")
        assert w.generator_cf(wind) == max(
            0.20, min(0.80, 0.50 + 0.30 * math.cos(day * 0.6)))
        coal = _gen(TOWN_IRON, "coal")
        assert w.generator_cf(coal) == 1.0
        hydro = _gen(TOWN_IRON, "hydro")
        base = min(0.90, 0.50 + w.towns[TOWN_IRON].water_supply / 1000.0)
        assert w.generator_cf(hydro) == max(
            0.50, min(0.95, base + 0.10 * math.sin(day * 0.4)))


# ---------------------------------------------------------------- R2 melt


def test_melt_is_fraction_weighted_phase_sum():
    for temp in (-5.0, -3.0, -1.0, 0.0, 0.5, 1.0, 2.0, 5.0, 10.0, 20.0):
        melts = phase_melts(temp)
        assert len(melts) == 4
        for phase_temp, melt in zip(phase_temperatures(temp), melts):
            if phase_temp > 0.0:
                assert melt == DDF_ICE * phase_temp
            else:
                assert melt == 0.0
        weighted = math.fsum(f * m for f, m in zip(PHASE_FRACTIONS, melts))
        assert abs(phase_melt(temp) - weighted) < 1e-15


def test_melt_hand_values():
    assert phase_melt(-3.0) == 0.0
    assert phase_melt(1.0) == pytest.approx(0.011, abs=1e-15)
    assert phase_melt(0.0) == pytest.approx(0.005, abs=1e-15)


def test_melt_cap_applies_to_daily_total():
    grid = _half_grid()
    ps = PlanetStocks(grid)
    OceanWorld(grid, ps)
    li = LandIceWorld(grid, ps)
    li.ice_we = [0.0] * NCELLS
    ps.rainfall = [0.0] * NCELLS
    land = [c for c in range(NCELLS) if grid.mask[c] == 1]
    cell = next(c for c in land if ps.temperature_of(c, 1) > 3.0)
    temp = ps.temperature_of(cell, 1)
    uncapped = phase_melt(temp)
    assert uncapped > 0.0
    li.ice_we[cell] = uncapped / 2.0
    li.step(day=1)
    assert li.ice_we[cell] == 0.0
    lat = cell_center(cell)[0]
    expected_gt = (uncapped / 2.0) * cell_area_km2(lat) * GT_PER_M_WE_KM2
    assert li._melt_Gt_today == pytest.approx(expected_gt, rel=1e-9)
    assert li.cum_melt_Gt == pytest.approx(expected_gt, rel=1e-9)


# ---------------------------------------------------------------- G2/G6


def test_temperature_of_deterministic_across_instances():
    grid = _half_grid()
    ps_a = PlanetStocks(grid)
    OceanWorld(grid, ps_a)
    ps_b = PlanetStocks(grid)
    OceanWorld(grid, ps_b)
    for cell in (0, 1000, 20000, 40000, 64000):
        for day in (1, 30, 200):
            assert ps_a.temperature_of(cell, day) == \
                ps_b.temperature_of(cell, day)


def test_checkpoint_schema_stays_8_and_no_phase_state():
    assert CHECKPOINT_SCHEMA_VERSION == 8
    grid = _half_grid()
    ps = PlanetStocks(grid)
    OceanWorld(grid, ps)
    li = LandIceWorld(grid, ps)
    li.step(day=1)
    assert not any("phase" in key for key in vars(li))
    assert not any("phase" in key for key in vars(ps))
    restored = pickle.loads(pickle.dumps(li))
    assert restored.ice_we == li.ice_we
    assert restored.summary_record() == li.summary_record()

"""Step 5 targeted tests (filing §3 acceptances, each leg gated
separately). Full-suite run is NOT part of this file's claims;
the budget test lives in test_disaster_budget.py.

Fixtures mirror test_ocean._half_grid (west ocean / east land).
Rings are primed directly where a 30-day history is needed
(white-box priming, documented per test) instead of stepping
30 slow full-grid days.
"""
from world_sim.neutral_gen import (
    SECOND_COUNTRY_NAME,
    TOWN_IRON,
)

import math
from types import SimpleNamespace

import pytest

from world_sim import disasters as D
from world_sim.disasters import (
    DisasterWorld, apply_damage, band_multiplier, disasters_of,
    housing_stocks_of, _dryness, _md5_unit, _shear,
    _shoal_factor, _slope_deg, _snowpack_proxy, _surge_m,
    _wave_speed_cells,
)
from world_sim.earth_grid import EarthGrid, NCELLS, NLON
from world_sim.ocean import OceanWorld
from world_sim.planet_stocks import PlanetStocks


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


def _cell(lat_idx, lon_idx):
    return lat_idx * NLON + lon_idx


def _world(fault_cells=(), probe_volcanoes=()):
    grid = _half_grid()
    ps = PlanetStocks(grid)
    ocw = OceanWorld(grid, ps)
    for c in fault_cells:
        ps.fault_id[c] = 0
    dis = DisasterWorld(grid, ps, ocean=ocw,
                        probe_volcano_cells=probe_volcanoes)
    return grid, ps, ocw, dis


def _stock(town="Testown", total=1000.0, vacant=100.0, condition=0.90):
    return SimpleNamespace(town=town, total=total, vacant=vacant,
                           condition=condition)


def _prime_climate(dis, ps, cell, t30=20.0, t365=10.0, r30=30.0):
    """Prime rolling sums + climate means for one cell."""
    dis._temp30_sum[cell] = 30.0 * t30
    dis._rain30_sum[cell] = r30
    dis._ring_days = 30
    ps.climate_temp_sum[cell] = 100.0 * t365
    ps.climate_days[cell] = 100


# ---------------------------------------------------------------- attach
def test_attach_accessor_and_ps_link():
    class W:
        pass
    assert disasters_of(W()) is None
    grid, ps, ocw, dis = _world()
    assert disasters_of(SimpleNamespace(disasters=dis)) is dis
    assert ps.disasters is dis


def test_environment_insertion_steps_disasters():
    from world_sim.checkpoint import attach_ocean, attach_planet_stocks
    from world_sim.environment import EnvironmentWorld
    grid, ps, ocw, dis = _world()
    env = EnvironmentWorld(seed=20261024)
    attach_planet_stocks(env, ps)
    attach_ocean(env, ocw)
    env.disasters = dis
    assert isinstance(housing_stocks_of(env), dict)
    env.step()
    assert dis.day == 1
    assert ocw.day == 1


# ---------------------------------------------------------------- shared path
def test_shared_path_condition_loss_and_floor():
    ps_cell = _cell(100, 200)
    stocks = {"Testown": _stock(condition=0.90)}
    res = apply_damage({ps_cell: "Testown"}, stocks,
                       [(ps_cell, 3.0, "disaster_quake")], "EVT-1", 1)
    # delta = min(0.50, 0.10 x 3.0) x 1.00 = 0.30
    assert stocks["Testown"].condition == pytest.approx(0.60)
    assert res.loss_records[0]["amount"] == pytest.approx(
        0.30 * 1000.0 * 2.50 * 240.0)
    assert res.loss_records[0]["loss_type"] == "disaster_quake"
    assert res.loss_records[0]["source_id"] == "EVT-1"
    # Floor: 0.15 - 0.50 would go below 0.10 -> actual 0.05.
    stocks2 = {"Testown": _stock(condition=0.15)}
    res2 = apply_damage({ps_cell: "Testown"}, stocks2,
                        [(ps_cell, 10.0, "disaster_quake")], "EVT-2", 1)
    assert stocks2["Testown"].condition == pytest.approx(0.10)
    assert res2.condition_deltas["Testown"] == pytest.approx(0.05)


def test_shared_path_bands_and_cells_only():
    assert band_multiplier(0.10) == 1.00
    assert band_multiplier(0.20) == 0.85
    assert band_multiplier(0.30) == 0.70
    assert band_multiplier(0.99) == 1.00
    # Banded delta: 0.10 x 3.0 x 0.70 = 0.21.
    stocks = {"Testown": _stock(condition=0.90)}
    res = apply_damage({_cell(100, 200): "Testown"}, stocks,
                       [(_cell(100, 200), 3.0, "disaster_quake")],
                       "EVT-1", 1, building_code_by_town={"Testown": 0.30})
    assert stocks["Testown"].condition == pytest.approx(0.69)
    # Cells-only: unmapped cell produces no loss, no town hit.
    res2 = apply_damage({}, {"Testown": _stock()},
                        [(_cell(100, 201), 5.0, "disaster_quake")],
                        "EVT-2", 1)
    assert res2.loss_records == [] and res2.towns_hit == []


def test_shared_path_displacement_and_penalty():
    from world_sim.population_groups import PopulationGroup
    cell = _cell(100, 200)
    stocks = {"Testown": _stock(condition=0.90)}
    group = PopulationGroup(entity_id="pop_Testown", name="Testown",
                            size=5000.0, location="Testown")
    res = apply_damage({cell: "Testown"}, stocks,
                       [(cell, 3.0, "disaster_quake")], "EVT-1", 1,
                       source_groups={"Testown": group})
    # displaced = round(900 occupied x 4.0 x 0.30 delta) = 1080
    assert res.displacement_total == 1080
    assert len(res.displaced_groups) == 1
    assert res.displaced_groups[0].size == pytest.approx(1080.0)
    assert res.displaced_groups[0].status == "displaced"
    assert res.output_penalties["Testown"] == pytest.approx(0.25)


def test_boundary_single_person_rejected():
    grid, ps, ocw, dis = _world()
    with pytest.raises(ValueError):
        dis._new_event("accident", 1)
    res = apply_damage({}, {}, [], "EVT-1", 1)
    assert res.loss_records == [] and res.displacement_total == 0


# ---------------------------------------------------------------- DI-1
def test_di1_stress_rupture_cycle_and_residual():
    cell = _cell(100, 300)
    grid, ps, ocw, dis = _world(fault_cells=(cell,))
    dis.stress[0] = 9.99
    dis.step(day=1)
    quakes = [e for e in dis.events if e.kind == "quake"]
    assert len(quakes) == 1
    # released = 10.0 - 1.0 = 9.0 -> MAG = 5 + log10(10) = 6.0
    assert quakes[0].magnitude == pytest.approx(6.0)
    assert dis.stress[0] == pytest.approx(1.0)
    # Second rupture: prime again, cycle repeats. Aftershocks
    # from the first rupture also fire on day 2; count only
    # DI-1-sourced mainshocks.
    dis.stress[0] = 9.99
    dis.step(day=2)
    mains = [e for e in dis.events if e.kind == "quake"
             and e.source_ids == ["DI-1"]]
    assert len(mains) == 2


def test_di1_zero_quakes_without_faults_or_stress():
    grid, ps, ocw, dis = _world()
    dis.step(day=1)
    assert [e for e in dis.events if e.kind == "quake"] == []




def test_di1_damage_to_town_stock():
    cell = _cell(100, 300)
    grid, ps, ocw, dis = _world(fault_cells=(cell,))
    ps.town_cells["Testown"] = cell
    stocks = {"Testown": _stock(condition=0.90)}
    dis.town_stocks = stocks
    dis.stress[0] = 9.99
    dis.step(day=1)
    # Epicentre shaking 6.0 (+0.3 floodplain at most) -> capped
    # delta 0.50 -> condition 0.40.
    assert stocks["Testown"].condition == pytest.approx(0.40)
    quakes = [e for e in dis.events if e.kind == "quake"]
    assert quakes[0].towns_hit == ["Testown"]
    assert quakes[0].loss_records[0]["amount"] == pytest.approx(
        0.50 * 1000.0 * 2.50 * 240.0)


# ---------------------------------------------------------------- DI-2
def test_di2_wave_requires_source_id():
    grid, ps, ocw, dis = _world()
    with pytest.raises(ValueError):
        dis.new_wave(1, "", [_cell(100, 100)], 2.0)
    ev = dis.new_wave(1, "EVT-SRC", [_cell(100, 100)], 2.0)
    assert ev.source_ids == ["EVT-SRC"]


def test_di2_speed_and_shoal_forms():
    assert _wave_speed_cells(2000.0) == pytest.approx(
        math.sqrt(9.81 * 2000.0) * 86400.0 / 111000.0)
    assert _wave_speed_cells(10 ** 9) == 160.0
    assert _shoal_factor(2000.0, 10.0) == pytest.approx(
        (200.0) ** 0.25)
    assert _shoal_factor(2000.0, 1.0) == 4.0


def test_di2_inundation_by_elevation_not_town():
    grid, ps, ocw, dis = _world()
    low = _cell(100, 180)   # coastal land, elev 100
    high = _cell(101, 180)  # coastal land, raised to 200
    ps._grid_elevation[high] = 200.0
    ev = dis.new_wave(1, "EVT-SRC", [_cell(100, 100)], 150.0)
    dis.step(day=2)
    assert low in ev.cells_hit
    assert high not in ev.cells_hit


def test_di2_land_quake_no_wave_and_coastal_quake_wave():
    inland = _cell(100, 300)
    grid, ps, ocw, dis = _world(fault_cells=(inland,))
    dis.stress[0] = 31.6228  # -> MAG ~6.5 after the daily load
    dis.step(day=1)
    assert [e for e in dis.events if e.kind == "tsunami"] == []
    coastal = _cell(100, 181)
    grid2, ps2, ocw2, dis2 = _world(fault_cells=(coastal,))
    dis2.stress[0] = 31.6228
    dis2.step(day=1)
    waves = [e for e in dis2.events if e.kind == "tsunami"]
    assert len(waves) == 1
    quakes = [e for e in dis2.events if e.kind == "quake"]
    assert waves[0].source_ids == [quakes[0].event_id]
    # H0 = 2.0 x (MAG - 6.5) with MAG just above 6.5: tiny, positive.
    assert 0.0 < waves[0].magnitude < 0.01


# ---------------------------------------------------------------- DI-3
def test_di3_no_genesis_over_cold_water():
    grid, ps, ocw, dis = _world()
    for cell in range(NCELLS):
        if not ps._grid_mask[cell]:
            ocw.sst[cell] = 20.0
    dis.step(day=100)
    assert [e for e in dis.events if e.kind == "hurricane"] == []


def test_di3_surge_history_and_landfall():
    grid, ps, ocw, dis = _world()
    for cell in range(NCELLS):
        if not ps._grid_mask[cell]:
            ocw.sst[cell] = 28.0
    assert ocw.storm_history == 0.0
    ocw.record_storm_day(0.0)
    assert ocw.storm_history == 0.0  # zero before the first storm
    seed_cell = _cell(100, 179)  # ocean, adjacent to coast
    ev = dis.force_hurricane_seed(seed_cell, 100)
    dis.step(day=101)
    # Storm moved east onto land: landfall surge written.
    assert ocw.storm_history > 0.0
    dis.step(day=102)
    # Decay is proven directly: a storm-free day multiplies
    # the accumulator by exactly 0.95.
    before = ocw.storm_history
    ocw.record_storm_day(0.0)
    assert ocw.storm_history == pytest.approx(before * 0.95)


def test_di3_surge_form():
    assert _surge_m(10.0, 1.5, 0.0) == pytest.approx(
        0.10 * 10.0 + 0.30 * 1.5 * 1.0)
    assert _surge_m(10.0, 1.5, 200.0) == pytest.approx(
        0.10 * 10.0 + 0.30 * 1.5 * 0.5)


# ---------------------------------------------------------------- DI-4
def test_di4_no_tornado_where_thresholds_unmet():
    grid, ps, ocw, dis = _world()
    dis.step(day=100)
    assert [e for e in dis.events if e.kind == "tornado"] == []


def test_di4_path_length_and_eastward():
    grid, ps, ocw, dis = _world()
    # Day 100 is Summer in the north. Scan inland northern cells
    # for a noise-passing genesis draw (deterministic md5 scan).
    candidates = []
    for c in range(NCELLS):
        lat_idx, lon_idx = divmod(c, NLON)
        if not (90 <= lat_idx <= 130 and 190 <= lon_idx <= 320):
            continue
        if not ps._grid_mask[c]:
            continue
        if _md5_unit(f"disaster:tornado:{c}:100") < D.GENESIS_P_TORNADO:
            candidates.append(c)
    assert candidates
    cell = candidates[0]
    # Craft the shear: neighbours at 10000 m give slope
    # atan(9900/111000) = 5.1 deg (passes suppression) and a
    # large derived shear via lapse + elevation contrast.
    for nb in D._neighbours(cell):
        ps._grid_elevation[nb] = 10000.0
    _prime_climate(dis, ps, cell, t30=20.0, t365=10.0, r30=30.0)
    dis.step(day=100)
    found = [e for e in dis.events if e.kind == "tornado"
             and e.track and e.track[0] == cell]
    assert len(found) == 1
    # instability ~10.5 -> length 1 + 5 = 6, eastward, width 1.
    assert len(found[0].track) == 6
    lat_idx, lon_idx = divmod(cell, NLON)
    assert found[0].track == [lat_idx * NLON + (lon_idx + i) % NLON
                              for i in range(6)]


def test_di4_slope_suppression_and_shear_form():
    elevs = [100.0] * NCELLS
    mask = [1] * NCELLS
    assert _slope_deg(elevs, mask, _cell(100, 200)) == 0.0
    elevs[_cell(100, 200)] = 25000.0
    assert _slope_deg(elevs, mask, _cell(100, 201)) > 10.0
    temps = {c: 20.0 for c in range(NCELLS)}
    temps[_cell(100, 201)] = 25.0
    assert _shear(temps, elevs, mask, _cell(100, 200)) > 0.0


# ---------------------------------------------------------------- DI-5
def test_di5_zero_pressure_never_erupts():
    vent = _cell(100, 200)
    grid, ps, ocw, dis = _world(probe_volcanoes=(vent,))
    dis.step(day=1)
    assert [e for e in dis.events if e.kind == "eruption"] == []


def test_di5_eruption_lava_ash_soil():
    vent = _cell(100, 200)
    grid, ps, ocw, dis = _world(probe_volcanoes=(vent,))
    dis.volcanoes[vent]["pressure"] = 99.99
    dis.step(day=1)
    eruptions = [e for e in dis.events if e.kind == "eruption"]
    assert len(eruptions) == 1
    assert eruptions[0].magnitude == pytest.approx(math.log10(101.0))
    # Ash deposited on the vent cell (land).
    assert ps.ash_day[vent] == 1
    assert ps.ash_load[vent] > 0.0
    # Lava advances on the next step: +50 m, held_by_use cleared.
    before = list(ps._grid_elevation)
    dis.step(day=2)
    lifted = [c for c in range(NCELLS)
              if ps._grid_elevation[c] != before[c]]
    assert lifted
    for c in lifted:
        assert ps._grid_elevation[c] == pytest.approx(before[c] + 50.0)
        assert ps.held_by_use[c] is False


def test_di5_ash_cooling_term_and_soil_delay():
    cell = _cell(100, 300)  # inland: no coastal blend
    grid, ps, ocw, dis = _world()
    ps.ash_day[cell] = -1
    plain = ps.temperature_of(cell, 10)
    ps.ash_load[cell] = 1.0
    ps.ash_day[cell] = 10
    cooled = ps.temperature_of(cell, 10)
    assert plain - cooled == pytest.approx(0.5)
    # Soil enrichment at +720 days, ash clears with it.
    ps.soil_stock[cell] = 0.0
    ps.ash_load[cell] = 2.0
    ps.ash_day[cell] = 10
    dis.step(day=730)
    assert ps.soil_stock[cell] == pytest.approx(200.0)
    assert ps.ash_load[cell] == 0.0 and ps.ash_day[cell] == -1


# ---------------------------------------------------------------- DI-6
def test_di6_subsidence_stepping_and_episode():
    grid, ps, ocw, dis = _world()
    cell = _cell(100, 200)
    ps.aquifer_drawdown_cum[cell] = 5_000_000.0
    ps.step(day=1)
    assert ps.subsidence_m[cell] == pytest.approx(10.0)
    dis._prev_subsidence = [0.0] * NCELLS
    ps.subsidence_m[cell] = 1.5
    dis.step(day=2)
    eps = [e for e in dis.events if e.kind == "subsidence"
           and cell in e.cells_hit]
    assert len(eps) == 1
    assert eps[0].notes.startswith("state-only episode")


def test_di6_slide_river_blockage_and_breach():
    grid, ps, ocw, dis = _world()
    steep = _cell(100, 200)
    ps._grid_elevation[steep] = 25000.0
    # Downhill path: first neighbour (lat-1, lon-1) at elev 100.
    path_second = _cell(99, 199)
    ps.river_flow[path_second] = 5.0
    ev = dis._do_slide(1, steep, "test-trigger")
    assert ev.kind == "slide" and ev.source_ids == ["test-trigger"]
    assert ps.river_blocked[path_second] == 1
    assert ps.blocked_day[path_second] == 1
    # Breach at +30 days: prime the clock, one step clears.
    ps.blocked_day[path_second] = 1
    dis.step(day=31)
    assert ps.river_blocked[path_second] == 0
    assert ps.blocked_day[path_second] == -1


def test_di6_slide_scan_trigger_and_flat_exclusion():
    grid, ps, ocw, dis = _world()
    steep = _cell(100, 200)
    ps._grid_elevation[steep] = 25000.0
    _prime_climate(dis, ps, steep, t30=15.0, t365=15.0, r30=30.0)
    target = None
    for day in range(1, 400):
        if _md5_unit(f"disaster:slide:{steep}:{day}") < D.GENESIS_P_SLIDE:
            target = day
            break
    assert target is not None
    dis.step(day=target)
    slides = [e for e in dis.events if e.kind == "slide"
              and e.track and e.track[0] == steep]
    assert len(slides) == 1
    flat = _cell(100, 250)
    assert not [e for e in dis.events if e.kind == "slide"
                and e.track and e.track[0] == flat]


def test_di6_avalanche_proxy_gates():
    assert _snowpack_proxy(2000.0, -5.0, "Winter") is True
    assert _snowpack_proxy(100.0, -5.0, "Winter") is False
    assert _snowpack_proxy(2000.0, 5.0, "Winter") is False
    assert _snowpack_proxy(2000.0, -5.0, "Summer") is False
    assert _snowpack_proxy(None, -5.0, "Winter") is False


# ---------------------------------------------------------------- DI-7
def test_di7_genesis_needs_dryness_and_fuel():
    cell = _cell(100, 200)
    # Wet + fuelled -> no fire (dryness gate).
    grid, ps, ocw, dis = _world()
    ps.forest_stock[cell] = 500.0
    _prime_climate(dis, ps, cell, t30=10.0, t365=10.0, r30=100.0)
    assert _dryness(0.0, 100.0) < D.DRYNESS_MIN
    dis.step(day=1)
    assert [e for e in dis.events if e.kind == "wildfire"] == []
    # Dry + unfuelled -> no fire (fuel gate).
    grid2, ps2, ocw2, dis2 = _world()
    ps2.forest_stock[cell] = 0.0
    _prime_climate(dis2, ps2, cell, t30=20.0, t365=10.0, r30=0.0)
    assert _dryness(10.0, 0.0) >= D.DRYNESS_MIN
    dis2.step(day=1)
    assert [e for e in dis2.events if e.kind == "wildfire"] == []


def test_di7_genesis_spread_consumption():
    cell = _cell(100, 200)
    east = _cell(100, 201)
    grid, ps, ocw, dis = _world()
    ps.forest_stock[cell] = 500.0
    ps.forest_stock[east] = 500.0
    _prime_climate(dis, ps, cell, t30=20.0, t365=10.0, r30=0.0)
    target = None
    for day in range(1, 400):
        if _md5_unit(f"disaster:fire:{cell}:{day}") < D.GENESIS_P_FIRE:
            target = day
            break
    assert target is not None
    dis.step(day=target)
    fires = [e for e in dis.events if e.kind == "wildfire"
             and e.track and e.track[0] == cell]
    assert len(fires) == 1
    # Consumption via the forestry writer on day 1.
    assert ps.forest_stock[cell] == pytest.approx(450.0)
    # Eastward bias: the east neighbour joins the track.
    assert east in fires[0].track
    # Wildfire record shape differs from town-fire records
    # (track cells + fuel, never town + station + containment).
    assert fires[0].track and "station" not in fires[0].__dict__


# ---------------------------------------------------------------- god-mode
def test_godmode_force_field_event_and_legacy():
    from world_sim.godmode import GodModeWorld
    grid, ps, ocw, dis = _world()
    gm = GodModeWorld(seed=20261024)
    gm.disasters = dis
    cell = _cell(100, 200)
    inv = gm.force_field_event("terrain", day=5, cell=cell, delta_m=25.0)
    assert inv.status == "applied"
    assert ps._grid_elevation[cell] == pytest.approx(125.0)
    bad = gm.force_field_event("quake", day=5, cell=cell, magnitude=6.0)
    assert bad.status == "rejected"  # no fault system at the cell
    assert "LEGACY" in GodModeWorld.apply_weather.__doc__


def test_godmode_apply_dispatches_force_field_event():
    from world_sim.godmode import GodModeWorld
    _, ps_a, _, dis_a = _world()
    gm_a = GodModeWorld(seed=20261024)
    gm_a.disasters = dis_a
    direct = gm_a.force_field_event("terrain", day=5, cell=_cell(100, 200), delta_m=25.0)
    _, ps_b, _, dis_b = _world()
    gm_b = GodModeWorld(seed=20261024)
    gm_b.disasters = dis_b
    via_apply = gm_b.apply("force_field_event", field_kind="terrain", day=5,
                           cell=_cell(100, 200), delta_m=25.0)
    assert (via_apply.status, via_apply.kind, via_apply.day, via_apply.target,
            via_apply.params, via_apply.immediate_change,
            via_apply.intervention_id) == (direct.status, direct.kind, direct.day,
            direct.target, direct.params, direct.immediate_change,
            direct.intervention_id)
    assert ps_b._grid_elevation[_cell(100, 200)] == pytest.approx(125.0)
    missing = gm_b.apply("force_field_event", day=5, cell=_cell(100, 200), delta_m=25.0)
    assert missing.status == "rejected"
    assert "field_kind" in missing.immediate_change


def test_godmode_forced_quake_depletes_exactly():
    cell = _cell(100, 300)
    grid, ps, ocw, dis = _world(fault_cells=(cell,))
    dis.stress[0] = 50.0
    ev, released = dis.force_quake(cell, 6.0, 5)
    # claimed = 10^(6-5) - 1 = 9.0; before - after == released.
    assert released == pytest.approx(9.0)
    assert dis.stress[0] == pytest.approx(41.0)
    assert ev.magnitude == pytest.approx(6.0)
    with pytest.raises(ValueError):
        dis.force_quake(_cell(100, 200), 6.0, 5)


# ---------------------------------------------------------------- history + schema
def test_history_skeleton_kinds_supplied():
    import world_sim.history_gen as hg
    from world_sim.history_gen import WorldPrimitives
    prim = WorldPrimitives(
        towns={TOWN_IRON: 12000.0},
        town_resources={TOWN_IRON: {}},
        factions=(), faction_influences={}, countries=(SECOND_COUNTRY_NAME,),
        town_country={TOWN_IRON: SECOND_COUNTRY_NAME})
    builder = hg._Builder(prim, 20261024, 100)
    kinds = ["flood", "quake", "fire", "tsunami", "hurricane",
             "tornado", "volcano", "wildfire"]
    queue = list(kinds)
    builder.rng = SimpleNamespace(
        random=lambda: 0.5,
        choice=lambda xs: queue.pop(0) if queue else xs[0],
        randint=lambda a, b: a)
    for i, _kind in enumerate(kinds):
        builder._disaster(-100 - i, TOWN_IRON)
    # Builder events are dicts (skeleton objects form at finalise).
    got = [ev["effects"]["disaster_kind"] for ev in builder.events
           if ev["kind"] == "H-DISASTER"]
    assert got == kinds


def test_schema_bump_and_old_refusal(tmp_path):
    from world_sim.persistence.checkpoint import (
        CHECKPOINT_SCHEMA_VERSION, CheckpointStore)
    assert CHECKPOINT_SCHEMA_VERSION == 8  # Step 7 re-stamps 7 -> 8
    store = CheckpointStore(str(tmp_path))
    store.save("new", {"world_mode": "earth"})
    assert store.load("new")["schema_version"] == 8
    import json
    doc = {"schema_version": 4, "checkpoint_id": "old",
           "world_mode": "earth"}
    (tmp_path / "old.json").write_text(json.dumps(doc))
    with pytest.raises(ValueError):
        store.load("old")



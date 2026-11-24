"""S6-X1 live formation-gate wiring (tribunal confirmation 2026-10-29).

Step 6 gates were inert on live chains: no live code imported
FormationGates or set formation_gates. This file proves the fix
on live chains only: attach, identity, every gated path blocks
and logs, generator/line/distributor stay ungated, unattached
worlds are behaviour-identical, day-1 pass and day-2 gate,
and resume rebuilds gates fresh. No gate threshold changes.
Checkpoint.py is untouched by this fix.
"""

import random
from types import SimpleNamespace

from world_sim.checkpoint import (
    attach_earth_grid,
    attach_ocean,
    attach_planet_stocks,
)
from world_sim.construction import ConstructionWorld
from world_sim.earth_grid import NCELLS, EarthGrid
from world_sim.emergent_generation import Town
from world_sim.environment import EnvironmentWorld
from world_sim.ocean import OceanWorld
from world_sim.planet_stocks import PlanetStocks
from world_sim.town_gates import FormationGates, attach_formation_gates


def _flat_grid():
    mask = [1 if i % 3 else 0 for i in range(NCELLS)]
    elev = [100.0 if m else None for m in mask]
    bath = [None if m else -2000.0 for m in mask]
    coast = [1 if (m and i % 5 == 0) else 0 for i, m in enumerate(mask)]
    return EarthGrid(mask, elev, bath, coast, "test-seed-v1")


def _earth():
    grid = _flat_grid()
    ps = PlanetStocks(grid)
    ocw = OceanWorld(grid, ps)
    return grid, ps, ocw


def _world(cw, grid=None, ps=None, ocw=None):
    holder = SimpleNamespace(cw=cw)
    if grid is not None:
        holder.earth_grid = grid
    if ps is not None:
        holder.planet_stocks = ps
    if ocw is not None:
        holder.ocean = ocw
    return holder


def _prime(gates, day=1):
    gates.begin_day(day)
    gates.begin_day(day + 1)


def test_attach_sets_live_gates_and_identity():
    grid, ps, ocw = _earth()
    cw = ConstructionWorld([Town("MineTown", 1000.0, {"iron_ore": 100.0})])
    gates = attach_formation_gates(_world(cw, grid, ps, ocw))
    assert gates is not None
    assert cw.formation_gates is gates
    assert isinstance(gates, FormationGates)
    assert gates.towns["MineTown"] is cw.towns["MineTown"]
    assert cw.towns["MineTown"].lat is not None
    assert cw.towns["MineTown"].lon is not None
    assert ps.town_cells["MineTown"] is not None
    assert grid.mask[ps.town_cells["MineTown"]] == 1
    # Idempotent: a second attach returns the same object, no re-place.
    lat, lon = cw.towns["MineTown"].lat, cw.towns["MineTown"].lon
    assert attach_formation_gates(_world(cw, grid, ps, ocw)) is gates
    assert (cw.towns["MineTown"].lat, cw.towns["MineTown"].lon) == (lat, lon)


def test_attach_skips_without_earth_layers():
    cw = ConstructionWorld([Town("PlainTown", 1000.0, {"iron_ore": 100.0})])
    assert attach_formation_gates(_world(cw)) is None
    assert getattr(cw, "formation_gates", None) is None


def test_attach_never_uses_world_disasters():
    grid, ps, ocw = _earth()
    cw = ConstructionWorld([Town("FaultTown", 1000.0, {"iron_ore": 100.0})])
    holder = _world(cw, grid, ps, ocw)
    # world.disasters set, ps.disasters absent: only ps counts.
    holder.disasters = SimpleNamespace(stress={}, surge_prev={})
    gates = attach_formation_gates(holder)
    assert gates is not None
    assert gates.disasters is None
    _prime(gates)
    assert gates.check("fault", "FaultTown") is None
    assert gates.check("surge", "FaultTown") is None


def test_every_gated_path_blocks_and_logs():
    grid, ps, ocw = _earth()
    # Mine: zero seam blocks.
    cw = ConstructionWorld([Town("MineTown", 1000.0, {"iron_ore": 100.0})])
    gates = attach_formation_gates(_world(cw, grid, ps, ocw))
    cell = ps.town_cells["MineTown"]
    # First blocking gate wins, so clear the earlier flood gate.
    ps.floodplain[cell] = 0
    ps.seam_stock["iron_ore"][cell] = 0.0
    _prime(gates)
    assert cw.try_form_mine("MineTown", "iron_ore") is None
    assert any("gate mine:no-seam" in line for line in cw._blocked_log)
    # Farm: zero soil blocks.
    cw = ConstructionWorld([Town("FarmTown", 1000.0, {"grain": 100.0})])
    gates = attach_formation_gates(_world(cw, grid, ps, ocw))
    cell = ps.town_cells["FarmTown"]
    ps.floodplain[cell] = 0
    ps.soil_stock[cell] = 0.0
    _prime(gates)
    assert cw.try_form_farm("FarmTown") is None
    assert any("gate farm:no-soil" in line for line in cw._blocked_log)
    # Site: floodplain blocks.
    cw = ConstructionWorld([Town("SiteTown", 1000.0, {"iron_ore": 100.0})])
    gates = attach_formation_gates(_world(cw, grid, ps, ocw))
    cell = ps.town_cells["SiteTown"]
    ps.floodplain[cell] = 1
    _prime(gates)
    assert cw.try_form_site("SiteTown", "metal", "test") is None
    assert any("gate flood:floodplain" in line for line in cw._blocked_log)


def test_generator_line_distributor_stay_ungated():
    grid, ps, ocw = _earth()
    cw = ConstructionWorld([
        Town("GridTown", 1000.0, {"iron_ore": 100.0}),
        Town("OtherTown", 1000.0, {"iron_ore": 100.0}),
    ])
    gates = attach_formation_gates(_world(cw, grid, ps, ocw))
    cell = ps.town_cells["GridTown"]
    ps.floodplain[cell] = 1
    _prime(gates)
    # A site would block here; grid paths must not log any gate.
    cw.try_form_generator("GridTown")
    cw.try_form_line("GridTown", "OtherTown")
    cw.try_form_distributor("GridTown")
    assert not any("gate " in line for line in cw._blocked_log)


def test_unattached_world_behaviour_identical():
    cw = ConstructionWorld([Town("PlainTown", 1000.0, {"iron_ore": 100.0})])
    assert attach_formation_gates(_world(cw)) is None
    cw.try_form_mine("PlainTown", "iron_ore")
    assert not any("gate " in line for line in cw._blocked_log)


def test_day1_pass_day2_gate_on_live_step():
    grid, ps, ocw = _earth()
    cw = ConstructionWorld([Town("MineTown", 1000.0, {"iron_ore": 100.0})])
    attach_formation_gates(_world(cw, grid, ps, ocw))
    cell = ps.town_cells["MineTown"]
    # First blocking gate wins, so clear the earlier flood gate.
    ps.floodplain[cell] = 0
    ps.seam_stock["iron_ore"][cell] = 0.0
    cw.step()
    assert not any("gate mine:no-seam" in line for line in cw._blocked_log)
    # Permit pending after day 1 (measured: pending == 1, gate False);
    # it clears DURING the day-2 step, so pending == 1 is asserted here,
    # before day 2 — asserting it after day 2 reads 0.
    assert cw._pending_town_resource_kind("MineTown", "iron_ore", "mine") == 1
    cw.step()
    assert not any("gate mine:no-seam" in line for line in cw._blocked_log)
    # Ruled cap (>= 1) short-circuits day-2 try_form_mine while the day-1
    # permit is still pending at the start of day 2: the gate is never
    # reached, so the gate cannot fire on day 2. The permit's final
    # decision lands during the day-2 step; wait until pending clears,
    # then the next formation attempt reaches the gate.
    for _ in range(30):
        if cw._pending_town_resource_kind("MineTown", "iron_ore", "mine") == 0:
            break
        cw.step()
    assert cw._pending_town_resource_kind("MineTown", "iron_ore", "mine") == 0
    cw.step()
    assert any("gate mine:no-seam" in line for line in cw._blocked_log)


def test_sync_adds_later_town_and_places_it():
    grid, ps, ocw = _earth()
    cw = ConstructionWorld([Town("FirstTown", 1000.0, {"iron_ore": 100.0})])
    gates = attach_formation_gates(_world(cw, grid, ps, ocw))
    cw.towns["LaterTown"] = Town("LaterTown", 1000.0, {"iron_ore": 100.0})
    assert gates.sync_towns(cw.towns) == ["LaterTown"]
    assert gates.towns["LaterTown"] is cw.towns["LaterTown"]
    assert cw.towns["LaterTown"].lat is not None
    assert ps.town_cells["LaterTown"] is not None
    assert gates.sync_towns(cw.towns) == []


def test_resume_rebuild_fresh_day1_pass():
    grid, ps, ocw = _earth()
    cw = ConstructionWorld([Town("MineTown", 1000.0, {"iron_ore": 100.0})])
    holder = _world(cw, grid, ps, ocw)
    gates = attach_formation_gates(holder)
    cell = ps.town_cells["MineTown"]
    lat, lon = cw.towns["MineTown"].lat, cw.towns["MineTown"].lon
    ps.seam_stock["iron_ore"][cell] = 0.0
    _prime(gates)
    assert gates.check("mine", "MineTown", "iron_ore") == "mine:no-seam"
    fresh = attach_formation_gates(holder, cw=cw, rebuild=True)
    assert fresh is not gates
    assert fresh is cw.formation_gates
    assert fresh.towns["MineTown"] is cw.towns["MineTown"]
    assert (cw.towns["MineTown"].lat, cw.towns["MineTown"].lon) == (lat, lon)
    assert ps.town_cells["MineTown"] == cell
    # First day after resume passes; gates bite from day 2.
    assert fresh.check("mine", "MineTown", "iron_ore") is None
    _prime(fresh)
    assert fresh.check("mine", "MineTown", "iron_ore") == "mine:no-seam"


def test_environment_step_attaches_live_and_skips_first_entry():
    env = EnvironmentWorld(seed=20261024)
    env.step()
    assert getattr(env.cw, "formation_gates", None) is None
    grid, ps, ocw = _earth()
    attach_earth_grid(env, grid)
    attach_planet_stocks(env, ps)
    attach_ocean(env, ocw)
    env.step()
    gates = env.cw.formation_gates
    assert gates is not None
    for name, town in env.cw.towns.items():
        assert gates.towns[name] is town
        assert town.lat is not None and town.lon is not None
    assert not any("gate " in line for line in env.cw._blocked_log)

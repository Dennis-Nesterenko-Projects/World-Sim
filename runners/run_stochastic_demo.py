"""Generate the canonical World-Sim demo vault from one simulation world."""
from __future__ import annotations
import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parent.parent))
from world_sim.paths import EVIDENCE_ROOT, REPO_ROOT, RUNS_ROOT, VAULTS_ROOT

import argparse
import math
import random
from pathlib import Path

from world_sim.core.events import SimulationEvent, StateMutation
from world_sim.world_factory import WorldFactory

VAULT = VAULTS_ROOT / "WorldSim_Vault"
WORLD_SEED = 20261024


def moving_cloud_cover(x: float, y: float, day: int, seed: int = WORLD_SEED) -> float:
    """Deterministic wrapped Voronoi-like storm field with mixed velocities."""
    nearest, intensity = float("inf"), 0.0
    for index in range(9):
        rng = random.Random(seed + index * 104729)
        ox, oy = rng.uniform(-30, 30), rng.uniform(-30, 30)
        vx, vy = rng.uniform(-1, 1), rng.uniform(-1, 1)
        if abs(vx) + abs(vy) < .45:
            vx += .55 if index % 2 else -.55
        sx, sy = ((ox + vx * day + 40) % 80) - 40, ((oy + vy * day + 40) % 80) - 40
        distance = math.hypot(x - sx, y - sy)
        if distance < nearest:
            nearest = distance
            intensity = rng.uniform(.5, 1) * (.72 + .28 * math.sin(day * rng.uniform(.25, .8) + index))
    return round(max(0, min(1, intensity * (1 - nearest / 18))), 3)


def weather_balance(cloud: float, day: int) -> tuple[float, float]:
    evaporation = 2.2 * (.9 + .1 * math.sin(day * math.tau / 30)) * (1 - .62 * cloud)
    precipitation = max(0, (cloud - .58) * 13)
    return round(precipitation, 3), round(evaporation, 3)


def put(world, entity_id: str, component: str, attribute: str, value: float, day: int, reason: str) -> None:
    world.state_store.apply_mutation(
        StateMutation(entity_id=entity_id, component_type=component, attribute=attribute, target_value=value, reason=reason),
        f"background_weather_day_{day:04d}", float(day),
    )


def simulate_day(world, day: int, drought_active: bool, seed: int = WORLD_SEED) -> bool:
    ids = WorldFactory.ids
    get = world.entity_manager.get_required
    # Region field → county local sample → city → facility weather.
    region = get(ids.region).get_component("geography")
    county = get(ids.county).get_component("geography")
    region_cloud = moving_cloud_cover(region.get("x"), region.get("y"), day, seed)
    county_cloud = round(max(0, min(1, .8 * region_cloud + .2 * moving_cloud_cover(county.get("x"), county.get("y"), day, seed + 77))), 3)
    for entity_id, cloud in ((ids.region, region_cloud), (ids.county, county_cloud), (ids.city, county_cloud), (ids.reservoir, county_cloud), (ids.farm, county_cloud)):
        put(world, entity_id, "weather", "cloud_cover", cloud, day, "routine weather summary")
    precipitation, evaporation = weather_balance(county_cloud, day)
    for entity_id in (ids.region, ids.county, ids.city):
        put(world, entity_id, "weather", "precipitation", precipitation, day, "routine precipitation summary")
        put(world, entity_id, "weather", "evaporation", evaporation, day, "routine evaporation summary")
    storage = get(ids.reservoir).get_component("hydrology").get("storage")
    storage = max(0, min(100, storage + precipitation - evaporation))
    put(world, ids.reservoir, "hydrology", "daily_water_balance", precipitation - evaporation, day, "daily precipitation minus evaporation")
    put(world, ids.reservoir, "hydrology", "storage", storage, day, "routine precipitation and evaporation water balance")
    irrigation, yield_tons = min(1, storage / 50), round(100 * min(1, storage / 50), 2)
    put(world, ids.farm, "agriculture", "irrigation_available", irrigation, day, "reservoir storage constrains irrigation")
    put(world, ids.farm, "agriculture", "crop_yield", yield_tons, day, "irrigation constrains farm yield")
    for entity_id in (ids.city, ids.county, ids.state, ids.country, ids.region, ids.continent):
        put(world, entity_id, "production", "crop_production", yield_tons, day, "farm production rollup")
    if not drought_active and storage < 35:
        world.schedule_event(SimulationEvent(
            event_id=f"drought_onset_{day:04d}", time=float(day), event_type="drought_onset",
            name="Drought Onset in County A", source="system", significance=.8,
            description="Reservoir storage crossed below 35 mcm after the local daily water balance; irrigation and country production are constrained.",
            affected_entities=[ids.county, ids.reservoir, ids.farm, ids.country],
        ))
        world.step()
        return True
    return drought_active


def write_summaries(world, days: int, drought_active: bool) -> None:
    ids = WorldFactory.ids
    reservoir = world.entity_manager.get_required(ids.reservoir).get_component("hydrology").get("storage")
    yield_tons = world.entity_manager.get_required(ids.farm).get_component("agriculture").get("crop_yield")
    (VAULT / "Weather Conditions.md").write_text(
        "# Weather Conditions\n\nRoutine daily weather is summarized here and in weekly/monthly reports; it does not create event notes.\n\n"
        f"- **Reservoir storage**: `{reservoir:.2f} mcm`\n- **Farm yield**: `{yield_tons:.2f} tons`\n- **Simulation days**: `{days}`\n\n"
        "## Spatial Model\n\nRegion storm cells are deterministic, mixed-direction, and wrapped. County samples the regional field with local variation; city and facilities inherit county weather. Dense clouds create precipitation and cloud cover lowers evaporation.\n",
        encoding="utf-8",
    )
    drought_events = [event for event in world.committed_history if event.event_type == "drought_onset"]
    if drought_events:
        event = drought_events[-1]
        event_note = f"[[Events/Day_{int(event.time):04d}_{event.name.replace(' ', '_')}|the drought event]]"
        drought = f"A threshold crossing, rather than each dry day, created {event_note}."
    else:
        drought = "No drought-storage threshold was crossed in this run."
    (VAULT / "Drought Impact Summary.md").write_text(f"# Drought Impact Summary\n\n{drought} See [[Weather Conditions]].\n", encoding="utf-8")
    (VAULT / "Year 1 Summary.md").write_text(f"# Demo Summary\n\nThis {days}-day demo is one canonical world: [[Entities/Continent A/Continent A Overview|Continent A]]. Material events: `{len(world.committed_history)}`.\n", encoding="utf-8")


def run(days: int = 90, seed: int = WORLD_SEED) -> None:
    world = WorldFactory(vault_path=str(VAULT), world_seed=seed).build_demo_world()
    # This named demo vault has historically been generator-owned.  The flag
    # performs a one-time migration from pre-marker generated artifacts.
    world.vault_exporter.prepare_generated_vault(reset_legacy_generated=True)
    drought_active = False
    for day in range(days):
        world.clock.current_time = float(day)
        drought_active = simulate_day(world, day, drought_active, seed)
    world.sync_to_obsidian()
    world.vault_exporter.export_rollups(world.committed_history, world.state_store, days=days)
    write_summaries(world, days, drought_active)
    print(f"Exported canonical vault to {VAULT}")


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="Generate the canonical World-Sim demo vault.")
    parser.add_argument("--seed", type=int, default=WORLD_SEED,
                        help="World seed for the demo run (default: %(default)s).")
    return parser.parse_args(argv)


if __name__ == "__main__":
    run(seed=parse_args().seed)

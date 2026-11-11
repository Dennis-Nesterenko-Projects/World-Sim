"""Canonical small-world factory used by demos and integration tests.

The factory intentionally owns the entity identifiers and containment graph.
Consumers receive the one returned ``LegacyDemoOrchestrator``; they must not construct a
parallel presentation or simulation world.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from world_sim.core.envelope import Component, EntityEnvelope
from world_sim.core.relationships import Directionality, Relationship
from world_sim.core.types import scalar_val
from world_sim.simulation import LegacyDemoOrchestrator


@dataclass(frozen=True)
class CanonicalIds:
    continent: str = "continent_a"
    region: str = "region_a"
    country: str = "country_a"
    state: str = "state_a"
    county: str = "county_a"
    city: str = "city_a"
    farm: str = "farm_a"
    reservoir: str = "reservoir_a"


class WorldFactory:
    """Build a single, nested World-Sim demo world from one entity registry."""

    ids = CanonicalIds()

    def __init__(self, vault_path: str | None = None, world_seed: int = 20261024) -> None:
        self.vault_path = vault_path
        self.world_seed = world_seed

    def build_demo_world(self) -> LegacyDemoOrchestrator:
        world = LegacyDemoOrchestrator(vault_path=self.vault_path, world_seed=self.world_seed)
        geography = (
            (self.ids.continent, "continent", "Continent A", None, (0.0, 0.0)),
            (self.ids.region, "region", "Region A", self.ids.continent, (4.0, 7.0)),
            (self.ids.country, "country", "Country A", self.ids.region, (5.0, 7.0)),
            (self.ids.state, "state", "State A", self.ids.country, (5.5, 7.5)),
            (self.ids.county, "county", "County A", self.ids.state, (6.0, 8.0)),
            (self.ids.city, "city", "City A", self.ids.county, (6.4, 8.2)),
        )
        for entity_id, kind, name, parent, coordinates in geography:
            entity = EntityEnvelope(entity_id=entity_id, entity_type=kind, name=name, parent_entity=parent)
            entity.attach_component(Component(component_type="geography", attributes={
                "x": scalar_val(coordinates[0], unit="degrees"),
                "y": scalar_val(coordinates[1], unit="degrees"),
            }))
            entity.attach_component(Component(component_type="weather", attributes={
                "cloud_cover": scalar_val(0.0, unit="fraction", min_val=0.0, max_val=1.0),
                "precipitation": scalar_val(0.0, unit="mcm", min_val=0.0),
                "evaporation": scalar_val(0.0, unit="mcm", min_val=0.0),
            }))
            entity.attach_component(Component(component_type="production", attributes={"crop_production": scalar_val(0.0, unit="tons", min_val=0.0)}))
            world.add_entity(entity)

        reservoir = EntityEnvelope(entity_id=self.ids.reservoir, entity_type="reservoir", name="Reservoir A", parent_entity=self.ids.city)
        reservoir.attach_component(Component(component_type="geography", attributes={"x": scalar_val(6.1, unit="degrees"), "y": scalar_val(8.0, unit="degrees")}))
        reservoir.attach_component(Component(component_type="hydrology", attributes={
            "storage": scalar_val(100.0, unit="mcm", min_val=0.0, max_val=100.0),
            "daily_water_balance": scalar_val(0.0, unit="mcm"),
        }))
        reservoir.attach_component(Component(component_type="weather", attributes={"cloud_cover": scalar_val(0.0, unit="fraction", min_val=0.0, max_val=1.0)}))
        farm = EntityEnvelope(entity_id=self.ids.farm, entity_type="farm", name="Farm A", parent_entity=self.ids.city)
        farm.attach_component(Component(component_type="geography", attributes={"x": scalar_val(6.7, unit="degrees"), "y": scalar_val(8.4, unit="degrees")}))
        farm.attach_component(Component(component_type="agriculture", attributes={
            "irrigation_available": scalar_val(1.0, unit="fraction", min_val=0.0, max_val=1.0),
            "crop_yield": scalar_val(100.0, unit="tons", min_val=0.0, max_val=100.0),
        }))
        farm.attach_component(Component(component_type="weather", attributes={"cloud_cover": scalar_val(0.0, unit="fraction", min_val=0.0, max_val=1.0)}))
        world.add_entity(reservoir)
        world.add_entity(farm)
        world.add_relationship(Relationship(relationship_id="reservoir_irrigates_farm", relationship_type="irrigation_supply", source=self.ids.reservoir, target=self.ids.farm, directionality=Directionality.DIRECTED))
        return world

    @classmethod
    def hierarchy_ids(cls) -> Iterable[str]:
        return (cls.ids.continent, cls.ids.region, cls.ids.country, cls.ids.state, cls.ids.county, cls.ids.city, cls.ids.farm, cls.ids.reservoir)

from __future__ import annotations
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field
from world_sim.core.types import Provenance, TypedValue


class Component(BaseModel):
    """
    Base class for entity domain components.
    Components are independently versioned state domains.
    """
    component_type: str
    version: int = 1
    attributes: Dict[str, TypedValue] = Field(default_factory=dict)

    def get(self, key: str, default: Any = None) -> Any:
        if key in self.attributes:
            return self.attributes[key].value
        return default

    def get_typed(self, key: str) -> Optional[TypedValue]:
        return self.attributes.get(key)

    def set(self, key: str, value: TypedValue) -> None:
        self.attributes[key] = value
        self.version += 1


class EntityEnvelope(BaseModel):
    """
    Universal Entity Envelope following Section 2 of the
    Entity & Relationship Schemas Blueprint:
    entity_id, entity_type, name, aliases, status, created_at, destroyed_at,
    parent_entity, location, tags, importance, simulation_resolution,
    components, relationship_refs, event_refs, provenance, version.
    """
    entity_id: str
    entity_type: str
    name: str
    aliases: List[str] = Field(default_factory=list)
    status: str = "active"
    created_at: float = 0.0
    destroyed_at: Optional[float] = None
    parent_entity: Optional[str] = None
    location: Optional[str] = None
    tags: List[str] = Field(default_factory=list)
    importance: float = Field(default=0.5, ge=0.0, le=1.0)
    simulation_resolution: str = "standard"
    components: Dict[str, Component] = Field(default_factory=dict)
    relationship_refs: List[str] = Field(default_factory=list)
    event_refs: List[str] = Field(default_factory=list)
    provenance: Optional[Provenance] = None
    version: int = 1

    def attach_component(self, component: Component) -> None:
        self.components[component.component_type] = component
        self.version += 1

    def get_component(self, component_type: str) -> Optional[Component]:
        return self.components.get(component_type)

    def has_component(self, component_type: str) -> bool:
        return component_type in self.components


class EntityManager:
    """In-memory entity registry."""
    def __init__(self) -> None:
        self._entities: Dict[str, EntityEnvelope] = {}

    def register_entity(self, entity: EntityEnvelope) -> EntityEnvelope:
        if entity.entity_id in self._entities:
            raise ValueError(f"Entity with ID '{entity.entity_id}' already exists.")
        self._entities[entity.entity_id] = entity
        return entity

    def get_entity(self, entity_id: str) -> Optional[EntityEnvelope]:
        return self._entities.get(entity_id)

    def get_required(self, entity_id: str) -> EntityEnvelope:
        entity = self.get_entity(entity_id)
        if not entity:
            raise KeyError(f"Entity '{entity_id}' not found in registry.")
        return entity

    def update_entity(self, entity: EntityEnvelope) -> None:
        if entity.entity_id not in self._entities:
            raise KeyError(f"Entity '{entity.entity_id}' not registered.")
        entity.version += 1
        self._entities[entity.entity_id] = entity

    def list_entities(self, entity_type: Optional[str] = None) -> List[EntityEnvelope]:
        if entity_type:
            return [e for e in self._entities.values() if e.entity_type == entity_type]
        return list(self._entities.values())

    def exists(self, entity_id: str) -> bool:
        return entity_id in self._entities

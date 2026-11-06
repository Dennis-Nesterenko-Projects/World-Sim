"""Actor-scoped context assembly with explicit provenance and knowledge bounds."""
from __future__ import annotations

import hashlib
import json
from typing import Any, Iterable, List

from world_sim.core.envelope import EntityManager
from world_sim.core.events import SimulationEvent
from world_sim.core.graphs import GraphManager


class ContextRetriever:
    """Builds compact packets without leaking global canonical state to actors."""

    def __init__(self, entity_manager: EntityManager, graph_manager: GraphManager) -> None:
        self.entity_manager = entity_manager
        self.graph_manager = graph_manager

    def build(
        self,
        actor_id: str,
        simulation_time: float,
        history: Iterable[SimulationEvent],
        limit: int = 8,
    ) -> dict[str, Any]:
        actor = self.entity_manager.get_required(actor_id)
        relationships = self.graph_manager.entity_graph.get_relationships_for_entity(actor_id)
        beliefs = self.graph_manager.information_graph.get_all_beliefs(actor_id)
        recent_events = [
            self._event_summary(event)
            for event in history
            if actor_id in event.affected_entities or event.actor_id == actor_id
        ][-limit:]
        packet = {
            "actor": self._entity_snapshot(actor),
            "relationships": [
                {
                    "relationship_id": relationship.relationship_id,
                    "type": relationship.relationship_type,
                    "counterparty_id": relationship.target if relationship.source == actor_id else relationship.source,
                    "strength": relationship.strength,
                    "dimensions": relationship.dimensions,
                }
                for relationship in relationships
                if relationship.is_active()
            ],
            "beliefs": [
                {
                    "target_entity_id": belief.target_entity_id,
                    "component": belief.target_component,
                    "attribute": belief.target_attribute,
                    "believed_value": belief.believed_value,
                    "confidence": belief.confidence,
                    "recorded_at": belief.recorded_at,
                }
                for belief in beliefs
            ],
            "recent_events": recent_events,
            "simulation_time": simulation_time,
            "knowledge_boundary": "Actor state, direct relationship metadata, actor beliefs, and events involving this actor only.",
        }
        canonical = json.dumps(packet, sort_keys=True, default=str, separators=(",", ":"))
        packet["context_hash"] = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        return packet

    @staticmethod
    def _entity_snapshot(entity) -> dict[str, Any]:
        return {
            "entity_id": entity.entity_id,
            "name": entity.name,
            "entity_type": entity.entity_type,
            "components": {
                component_name: {
                    attribute: {"value": typed.value, "unit": typed.unit, "confidence": typed.confidence}
                    for attribute, typed in component.attributes.items()
                }
                for component_name, component in entity.components.items()
            },
        }

    @staticmethod
    def _event_summary(event: SimulationEvent) -> dict[str, Any]:
        return {
            "event_id": event.event_id,
            "time": event.time,
            "type": event.event_type,
            "source": event.source,
            "description": event.description,
        }

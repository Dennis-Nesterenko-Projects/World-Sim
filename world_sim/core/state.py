from __future__ import annotations
from typing import Any, Dict, List, Optional
import copy
import time
from pydantic import BaseModel, Field
from world_sim.core.envelope import EntityManager, EntityEnvelope, Component
from world_sim.core.types import TypedValue, Provenance, ProvenanceSource
from world_sim.core.events import StateMutation
import logging
logger = logging.getLogger(__name__)


class StateTransitionRecord(BaseModel):
    """
    Immutable audit record of a state transition following Section 8 of
    Event, State & History Schemas Blueprint:
    transition_id: unique transition id
    entity_id: entity modified
    component_type: domain component
    attribute: variable changed
    old_value: prior value
    new_value: subsequent value
    source_event_id: causal event that caused this transition
    simulation_time: valid time in simulation
    processing_time: engine execution timestamp
    forced: whether this change was forced by user override
    """
    transition_id: str
    entity_id: str
    component_type: str
    attribute: str
    old_value: Any
    new_value: Any
    source_event_id: str
    simulation_time: float
    processing_time: float = Field(default_factory=time.time)
    forced: bool = False
    reason: Optional[str] = None


class StateStore:
    """
    Authoritative Canonical State Store.
    Maintains current materialized reality, state transition history,
    snapshots, and transactional rollback support.
    """
    def __init__(self, entity_manager: EntityManager) -> None:
        self.entity_manager = entity_manager
        self._history: List[StateTransitionRecord] = []
        self._transition_counter: int = 0
        self._snapshots: Dict[str, Dict[str, Any]] = {}

    def apply_mutation(
        self,
        mutation: StateMutation,
        source_event_id: str,
        simulation_time: float,
        forced: bool = False
    ) -> Optional[StateTransitionRecord]:
        entity = self.entity_manager.get_entity(mutation.entity_id)
        if not entity:
            raise KeyError(f"Entity '{mutation.entity_id}' does not exist.")

        component = entity.get_component(mutation.component_type)
        if not component:
            raise KeyError(f"Entity '{mutation.entity_id}' has no component '{mutation.component_type}'.")

        old_typed = component.get_typed(mutation.attribute)
        old_val = old_typed.value if old_typed else None

        if mutation.target_value is not None:
            new_val = mutation.target_value
        elif mutation.delta is not None and old_typed is not None:
            new_val = old_typed.as_float() + mutation.delta
        else:
            new_val = mutation.delta

        # Update or create TypedValue
        if old_typed:
            updated_typed = old_typed.model_copy(deep=True)
            updated_typed.value = new_val
            updated_typed.last_changed_by = source_event_id
            updated_typed.clamp()
            component.set(mutation.attribute, updated_typed)
            final_val = updated_typed.value
        else:
            new_typed = TypedValue(
                value=new_val,
                last_changed_by=source_event_id,
                provenance=Provenance(
                    source=ProvenanceSource.USER_FORCE if forced else ProvenanceSource.DETERMINISTIC_RULE,
                    event_id=source_event_id,
                    timestamp=simulation_time
                )
            )
            component.set(mutation.attribute, new_typed)
            final_val = new_val

        self._transition_counter += 1
        record = StateTransitionRecord(
            transition_id=f"trans_{self._transition_counter:08d}",
            entity_id=mutation.entity_id,
            component_type=mutation.component_type,
            attribute=mutation.attribute,
            old_value=old_val,
            new_value=final_val,
            source_event_id=source_event_id,
            simulation_time=simulation_time,
            forced=forced
            ,reason=mutation.reason
        )
        self._history.append(record)
        return record

    def get_history(self, entity_id: Optional[str] = None) -> List[StateTransitionRecord]:
        if entity_id:
            return [r for r in self._history if r.entity_id == entity_id]
        return list(self._history)

    def create_snapshot(self, snapshot_id: str) -> None:
        """Stores a deep copy of all entities and current transition count."""
        serialized = {}
        for entity in self.entity_manager.list_entities():
            serialized[entity.entity_id] = entity.model_dump(mode="python")
        self._snapshots[snapshot_id] = {
            "entities": serialized,
            "history_count": len(self._history)
        }

    def restore_snapshot(self, snapshot_id: str) -> None:
        if snapshot_id not in self._snapshots:
            raise KeyError(f"Snapshot '{snapshot_id}' not found.")
        snap = self._snapshots[snapshot_id]
        # Restore entities
        self.entity_manager._entities.clear()
        for eid, edata in snap["entities"].items():
            self.entity_manager._entities[eid] = EntityEnvelope.model_validate(edata)
        # Truncate history past snapshot point
        hcount = snap["history_count"]
        self._history = self._history[:hcount]

    def snapshot(self) -> dict:
        """Return canonical state and immutable transition history for persistence."""
        return {
            "entities": {
                entity.entity_id: entity.model_dump(mode="json")
                for entity in self.entity_manager.list_entities()
            },
            "history": [record.model_dump(mode="json") for record in self._history],
            "transition_counter": self._transition_counter,
        }

    def restore(self, snapshot: dict) -> None:
        """Replace canonical entities and history from a persisted checkpoint."""
        self.entity_manager._entities.clear()
        for entity_id, entity_data in snapshot["entities"].items():
            self.entity_manager._entities[entity_id] = EntityEnvelope.model_validate(entity_data)
        self._history = [StateTransitionRecord.model_validate(record) for record in snapshot.get("history", [])]
        self._transition_counter = int(snapshot.get("transition_counter", len(self._history)))

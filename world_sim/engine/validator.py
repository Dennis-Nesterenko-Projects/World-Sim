from __future__ import annotations
from typing import Dict, List, Optional
from pydantic import BaseModel, Field
from world_sim.core.envelope import EntityManager
from world_sim.core.events import SimulationEvent, StateMutation


class ValidationResult(BaseModel):
    is_valid: bool = True
    errors: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)

    def add_error(self, err: str) -> None:
        self.is_valid = False
        self.errors.append(err)

    def add_warning(self, warn: str) -> None:
        self.warnings.append(warn)


class Validator:
    """
    Deterministic reality validator. Enforces the boundary between
    agent proposals / state mutations and canonical physical/legal reality.
    """
    def __init__(self, entity_manager: EntityManager) -> None:
        self.entity_manager = entity_manager

    def validate_event(self, event: SimulationEvent) -> ValidationResult:
        result = ValidationResult()

        # If user explicitly forced the event, bypass ordinary constraints
        if event.forced:
            result.add_warning(f"Event '{event.event_id}' has forced=True. Bypassing physical/policy validation.")
            return result

        # 1. Structural check: affected entities must exist
        for eid in event.affected_entities:
            if not self.entity_manager.exists(eid):
                result.add_error(f"Event references non-existent entity '{eid}'.")

        # 2. Validate all immediate effects
        for mutation in event.immediate_effects:
            mutation_res = self.validate_mutation(mutation, event.actor_id)
            if not mutation_res.is_valid:
                result.is_valid = False
                result.errors.extend(mutation_res.errors)
            result.warnings.extend(mutation_res.warnings)

        return result

    def validate_mutation(self, mutation: StateMutation, actor_id: Optional[str] = None) -> ValidationResult:
        result = ValidationResult()
        entity = self.entity_manager.get_entity(mutation.entity_id)
        if not entity:
            result.add_error(f"Target entity '{mutation.entity_id}' not found.")
            return result

        component = entity.get_component(mutation.component_type)
        if not component:
            result.add_error(f"Target entity '{mutation.entity_id}' has no component '{mutation.component_type}'.")
            return result

        typed_val = component.get_typed(mutation.attribute)
        if typed_val is not None:
            # Check range bounds (min_val, max_val)
            prospective_val = typed_val.value
            if mutation.target_value is not None:
                prospective_val = mutation.target_value
            elif mutation.delta is not None and isinstance(typed_val.value, (int, float)):
                prospective_val = typed_val.value + mutation.delta

            if isinstance(prospective_val, (int, float)):
                if typed_val.min_val is not None and prospective_val < typed_val.min_val:
                    result.add_error(
                        f"Mutation on {mutation.entity_id}.{mutation.attribute} violates lower bound: "
                        f"{prospective_val} < min {typed_val.min_val}"
                    )
                if typed_val.max_val is not None and prospective_val > typed_val.max_val:
                    result.add_error(
                        f"Mutation on {mutation.entity_id}.{mutation.attribute} violates upper bound: "
                        f"{prospective_val} > max {typed_val.max_val}"
                    )

        return result

"""Versioned simulation rules kept separate from evolving world state."""
from __future__ import annotations

from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class RuleScope(str, Enum):
    GLOBAL = "global"
    ENTITY = "entity"


class RuleParameter(BaseModel):
    parameter_id: str
    value: Any
    unit: str = ""
    scope: RuleScope = RuleScope.GLOBAL
    entity_id: Optional[str] = None
    valid_from: float = 0.0
    valid_to: Optional[float] = None
    source: str = "scenario"
    model_version: str = "1"
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    modifiable_by: List[str] = Field(default_factory=lambda: ["user"])

    def applies_to(self, entity_id: Optional[str], simulation_time: float) -> bool:
        if simulation_time < self.valid_from:
            return False
        if self.valid_to is not None and simulation_time >= self.valid_to:
            return False
        return self.scope == RuleScope.GLOBAL or self.entity_id == entity_id


class RuleChange(BaseModel):
    parameter_id: str
    previous_value: Any
    new_value: Any
    simulation_time: float
    actor: str
    reason: str = ""
    forced: bool = False


class RuleSet:
    """Resolves global defaults plus explicit entity-scoped overrides."""

    def __init__(self, version: str = "1") -> None:
        self.version = version
        self._parameters: Dict[str, RuleParameter] = {}
        self._changes: List[RuleChange] = []

    @staticmethod
    def _key(parameter: RuleParameter) -> str:
        return f"{parameter.parameter_id}:{parameter.scope.value}:{parameter.entity_id or ''}"

    def register(self, parameter: RuleParameter) -> None:
        if parameter.scope == RuleScope.ENTITY and not parameter.entity_id:
            raise ValueError("Entity-scoped rules require entity_id.")
        key = self._key(parameter)
        if key in self._parameters:
            raise ValueError(f"Rule '{key}' is already registered.")
        self._parameters[key] = parameter

    def resolve(self, parameter_id: str, simulation_time: float, entity_id: Optional[str] = None) -> RuleParameter:
        candidates = [
            parameter for parameter in self._parameters.values()
            if parameter.parameter_id == parameter_id and parameter.applies_to(entity_id, simulation_time)
        ]
        if not candidates:
            raise KeyError(f"No active rule '{parameter_id}' for entity '{entity_id}' at time {simulation_time}.")
        candidates.sort(key=lambda parameter: (parameter.scope == RuleScope.ENTITY, parameter.valid_from), reverse=True)
        return candidates[0].model_copy(deep=True)

    def override(self, parameter_id: str, value: Any, simulation_time: float, actor: str = "user", reason: str = "", entity_id: Optional[str] = None) -> RuleChange:
        parameter = self.resolve(parameter_id, simulation_time, entity_id=entity_id)
        if actor not in parameter.modifiable_by:
            raise PermissionError(f"Actor '{actor}' cannot modify rule '{parameter_id}'.")
        previous_value = parameter.value
        key = self._key(parameter)
        self._parameters[key] = parameter.model_copy(update={"value": value, "source": f"override:{actor}"})
        change = RuleChange(
            parameter_id=parameter_id,
            previous_value=previous_value,
            new_value=value,
            simulation_time=simulation_time,
            actor=actor,
            reason=reason,
            forced=actor == "user",
        )
        self._changes.append(change)
        return change

    def list_parameters(self) -> List[RuleParameter]:
        return sorted((rule.model_copy(deep=True) for rule in self._parameters.values()), key=self._key)

    def history(self) -> List[RuleChange]:
        return [change.model_copy(deep=True) for change in self._changes]

    def snapshot(self) -> dict:
        return {
            "version": self.version,
            "parameters": [parameter.model_dump(mode="json") for parameter in self.list_parameters()],
            "changes": [change.model_dump(mode="json") for change in self._changes],
        }

    def restore(self, snapshot: dict) -> None:
        self.version = snapshot["version"]
        self._parameters.clear()
        for parameter_data in snapshot.get("parameters", []):
            self.register(RuleParameter.model_validate(parameter_data))
        self._changes = [RuleChange.model_validate(change) for change in snapshot.get("changes", [])]

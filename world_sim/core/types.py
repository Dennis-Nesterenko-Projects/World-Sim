from __future__ import annotations
from enum import Enum
from typing import Any, Optional, Union
from pydantic import BaseModel, Field


class ValueType(str, Enum):
    SCALAR = "scalar"
    RANGE = "range"
    DISTRIBUTION = "distribution"
    CATEGORICAL = "categorical"
    TEXT = "text"


class ProvenanceSource(str, Enum):
    SYSTEM = "system"
    DETERMINISTIC_RULE = "deterministic_rule"
    AGENT_PROPOSAL = "agent_proposal"
    USER_FORCE = "user_force"
    OBSERVATION = "observation"


class Provenance(BaseModel):
    source: ProvenanceSource = ProvenanceSource.SYSTEM
    author_id: Optional[str] = None
    timestamp: float = 0.0  # simulation clock time
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    event_id: Optional[str] = None
    notes: Optional[str] = None


class TypedValue(BaseModel):
    """
    Typed State Value following World-Sim Entity & Relationship Schemas Blueprint:
    value, unit, value_type, min, max, confidence, valid_from, valid_to,
    last_changed_by, derived_from, provenance.
    """
    value: Any
    unit: str = ""
    value_type: ValueType = ValueType.SCALAR
    min_val: Optional[float] = None
    max_val: Optional[float] = None
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    valid_from: Optional[float] = None
    valid_to: Optional[float] = None
    last_changed_by: Optional[str] = None
    derived_from: list[str] = Field(default_factory=list)
    provenance: Optional[Provenance] = None

    def as_float(self) -> float:
        if isinstance(self.value, (int, float)):
            return float(self.value)
        try:
            return float(self.value)
        except (ValueError, TypeError):
            raise ValueError(f"Value {self.value} cannot be cast to float")

    def clamp(self) -> TypedValue:
        if isinstance(self.value, (int, float)):
            val = float(self.value)
            if self.min_val is not None and val < self.min_val:
                val = self.min_val
            if self.max_val is not None and val > self.max_val:
                val = self.max_val
            self.value = val
        return self


def scalar_val(value: float, unit: str = "", min_val: Optional[float] = None, max_val: Optional[float] = None) -> TypedValue:
    return TypedValue(
        value=value,
        unit=unit,
        value_type=ValueType.SCALAR,
        min_val=min_val,
        max_val=max_val,
        confidence=1.0
    )

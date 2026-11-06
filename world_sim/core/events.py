from __future__ import annotations
from enum import Enum
from typing import Any, Dict, List, Optional
import time as _time
from pydantic import BaseModel, Field
from world_sim.core.types import Provenance


class EventStatus(str, Enum):
    PROPOSED = "proposed"
    VALIDATED = "validated"
    COMMITTED = "committed"
    REJECTED = "rejected"


class EffectTiming(str, Enum):
    IMMEDIATE = "immediate"
    DELAYED = "delayed"
    CONDITIONAL = "conditional"


class StateMutation(BaseModel):
    """Specific atomic mutation to an entity's component state."""
    entity_id: str
    component_type: str
    attribute: str
    delta: Optional[float] = None
    target_value: Optional[Any] = None
    condition: Optional[str] = None
    reason: Optional[str] = None


class EventEffect(BaseModel):
    """Specification of an effect caused by an event."""
    timing: EffectTiming = EffectTiming.IMMEDIATE
    delay_time: float = 0.0  # relative offset from event execution time
    mutations: List[StateMutation] = Field(default_factory=list)
    condition: Optional[str] = None
    description: str = ""


class StochasticMetadata(BaseModel):
    """Audit data for an event selected by the stochastic event engine."""
    world_seed: int
    event_seed: int
    distribution: str
    sampled_value: float
    model_version: str
    conditions: Dict[str, Any] = Field(default_factory=dict)


class SimulationEvent(BaseModel):
    """
    Primary Historical Unit following Event, State & History Schemas Blueprint:
    event_id, time, processing_time, event_type, name, description, source,
    actor_id, causal_parents, causal_confidence, affected_entities, effects,
    status, forced, significance, provenance.
    """
    event_id: str
    time: float = 0.0  # Simulation / valid time
    processing_time: float = Field(default_factory=_time.time)  # Wall clock timestamp
    event_type: str
    name: str = ""
    description: str = ""
    source: str = "deterministic"  # "user", "agent", "deterministic", "hazard", "system"
    actor_id: Optional[str] = None
    causal_parents: List[str] = Field(default_factory=list)
    causal_confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    affected_entities: List[str] = Field(default_factory=list)
    immediate_effects: List[StateMutation] = Field(default_factory=list)
    delayed_effects: List[EventEffect] = Field(default_factory=list)
    status: EventStatus = EventStatus.PROPOSED
    forced: bool = False  # Set to True when user commanded intervention
    significance: float = Field(default=0.5, ge=0.0, le=1.0)
    provenance: Optional[Provenance] = None
    stochastic_metadata: Optional[StochasticMetadata] = None

    def equivalence_key(self) -> tuple:
        """Stable key used to merge equivalent proposals at the same simulation time."""
        return (
            self.time,
            self.event_type,
            self.actor_id,
            tuple(sorted(self.affected_entities)),
            tuple((m.entity_id, m.component_type, m.attribute, m.delta, str(m.target_value)) for m in self.immediate_effects),
        )

    def mark_committed(self) -> None:
        self.status = EventStatus.COMMITTED

    def mark_rejected(self, reason: str = "") -> None:
        self.status = EventStatus.REJECTED
        if self.description:
            self.description += f" [Rejected: {reason}]"
        else:
            self.description = f"Rejected: {reason}"

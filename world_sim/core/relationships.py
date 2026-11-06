from __future__ import annotations
from enum import Enum
from typing import Dict, List, Optional
from pydantic import BaseModel, Field
from world_sim.core.types import Provenance


class RelationshipStatus(str, Enum):
    PROPOSED = "proposed"
    ACTIVE = "active"
    WEAKENED = "weakened"
    SUSPENDED = "suspended"
    RESTORED = "restored"
    ENDED = "ended"


class Directionality(str, Enum):
    DIRECTED = "directed"
    UNDIRECTED = "undirected"
    BIDIRECTIONAL = "bidirectional"


class Relationship(BaseModel):
    """
    Persistent Relationship Object following Section 10 of the
    Entity & Relationship Schemas Blueprint:
    relationship_id, relationship_type, source, target, directionality,
    status, created_at, ended_at, strength, dimensions, conditions,
    history_refs, provenance, confidence, last_updated.
    """
    relationship_id: str
    relationship_type: str
    source: str
    target: str
    directionality: Directionality = Directionality.BIDIRECTIONAL
    status: RelationshipStatus = RelationshipStatus.ACTIVE
    created_at: float = 0.0
    ended_at: Optional[float] = None
    strength: float = Field(default=1.0, ge=0.0, le=1.0)
    dimensions: Dict[str, float] = Field(default_factory=dict)
    conditions: List[str] = Field(default_factory=list)
    history_refs: List[str] = Field(default_factory=list)
    provenance: Optional[Provenance] = None
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    last_updated: float = 0.0

    def is_active(self) -> bool:
        return self.status in (RelationshipStatus.ACTIVE, RelationshipStatus.RESTORED, RelationshipStatus.WEAKENED)

    def set_dimension(self, key: str, value: float) -> None:
        self.dimensions[key] = max(0.0, min(1.0, value))

    def get_dimension(self, key: str, default: float = 0.0) -> float:
        return self.dimensions.get(key, default)

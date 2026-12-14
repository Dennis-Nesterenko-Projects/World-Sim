from __future__ import annotations
from typing import Any, Dict, List, Optional, Set
from collections import defaultdict
from pydantic import BaseModel, Field
from world_sim.core.relationships import Relationship


class EntityGraph:
    """
    Graph 1: Social, organizational, jurisdictional, and territorial connections.
    Supports bidirectional queries and relationship attribute queries.
    """
    def __init__(self) -> None:
        self._relationships: Dict[str, Relationship] = {}
        self._adjacency: Dict[str, Set[str]] = defaultdict(set)
        self._entity_relationships: Dict[str, Set[str]] = defaultdict(set)

    def add_relationship(self, rel: Relationship) -> None:
        self._relationships[rel.relationship_id] = rel
        self._adjacency[rel.source].add(rel.target)
        if rel.directionality.value in ("undirected", "bidirectional"):
            self._adjacency[rel.target].add(rel.source)
        self._entity_relationships[rel.source].add(rel.relationship_id)
        self._entity_relationships[rel.target].add(rel.relationship_id)

    def get_neighbors(self, entity_id: str) -> Set[str]:
        return set(self._adjacency.get(entity_id, set()))

    def get_relationships_for_entity(self, entity_id: str) -> List[Relationship]:
        rel_ids = self._entity_relationships.get(entity_id, set())
        return [self._relationships[rid] for rid in rel_ids if rid in self._relationships]

    def get_relationship(self, rel_id: str) -> Optional[Relationship]:
        return self._relationships.get(rel_id)


class DependencyGraph:
    """
    Graph 2: Mathematical / Systemic variable dependencies.
    Tells the deterministic engine what must be recalculated when a variable changes.
    Example: fuel_price -> electricity_price -> industrial_cost -> production.
    """
    def __init__(self) -> None:
        # key = variable_key, value = set of dependent variable_keys
        self._dependents: Dict[str, Set[str]] = defaultdict(set)
        # key = variable_key, value = set of variables it depends on
        self._dependencies: Dict[str, Set[str]] = defaultdict(set)

    def add_dependency(self, target_var: str, depends_on_var: str) -> None:
        """Indicates that target_var depends on depends_on_var."""
        self._dependents[depends_on_var].add(target_var)
        self._dependencies[target_var].add(depends_on_var)




class CausalGraph:
    """
    Graph 3: Event ancestry and causal links.
    What events caused other events or state changes.
    """
    def __init__(self) -> None:
        self._parents: Dict[str, Set[str]] = defaultdict(set)
        self._children: Dict[str, Set[str]] = defaultdict(set)

    def record_causality(self, child_event_id: str, parent_event_id: str) -> None:
        self._parents[child_event_id].add(parent_event_id)
        self._children[parent_event_id].add(child_event_id)





class ObservationRecord(BaseModel):
    observer_id: str
    target_entity_id: str
    target_component: str
    target_attribute: str
    believed_value: Any
    confidence: float = 1.0
    recorded_at: float = 0.0
    is_accurate: bool = True  # Comparison flag against canonical reality


class PrivateTypeRecord(BaseModel):
    """GP5-r (register 6060-6062): one actor's true projected-power
    share against one counterpart, in [0, 1]. Owner-held: stored
    outside _beliefs, so get_all_beliefs and the context packet
    never carry it; the counterpart reads only its own prior about
    the owner, never this record. Projected capability share, not
    a fought battle outcome."""
    actor_id: str
    counterpart_id: str
    value: float
    day: float = 0.0


class InformationGraph:
    """
    Graph 4: Who knows, believes, observes, or communicates what.
    Protects the invariant: Objective World != Actor Knowledge != Statements/Media.
    """
    def __init__(self) -> None:
        # actor_id -> dict of (entity_id, component, attribute) -> ObservationRecord
        self._beliefs: Dict[str, Dict[str, ObservationRecord]] = defaultdict(dict)
        # GP5-r: (actor_id, counterpart_id) -> PrivateTypeRecord.
        # Separate store: private types are not beliefs and never
        # enter get_all_beliefs or any actor packet.
        self._private_types: Dict[Any, PrivateTypeRecord] = {}

    def record_belief(self, record: ObservationRecord) -> None:
        key = f"{record.target_entity_id}:{record.target_component}:{record.target_attribute}"
        self._beliefs[record.observer_id][key] = record

    def get_belief(self, observer_id: str, target_entity_id: str,
                   target_component: str,
                   target_attribute: str) -> Optional[ObservationRecord]:
        key = f"{target_entity_id}:{target_component}:{target_attribute}"
        return self._beliefs.get(observer_id, {}).get(key)

    def record_private_type(self, record: PrivateTypeRecord) -> None:
        self._private_types[(record.actor_id,
                             record.counterpart_id)] = record

    def get_private_type(self, actor_id: str,
                         counterpart_id: str) -> Optional[PrivateTypeRecord]:
        return self._private_types.get((actor_id, counterpart_id))


    def get_all_beliefs(self, actor_id: str) -> List[ObservationRecord]:
        return list(self._beliefs.get(actor_id, {}).values())


class GraphManager:
    """Coordinates the Four Graphs of World-Sim."""
    def __init__(self) -> None:
        self.entity_graph = EntityGraph()
        self.dependency_graph = DependencyGraph()
        self.causal_graph = CausalGraph()
        self.information_graph = InformationGraph()

    def snapshot(self) -> dict:
        """Serialize the four graph layers without exposing implementation details to callers."""
        return {
            "relationships": [rel.model_dump(mode="json") for rel in self.entity_graph._relationships.values()],
            "dependencies": {
                key: sorted(values) for key, values in self.dependency_graph._dependencies.items()
            },
            "causal_parents": {
                key: sorted(values) for key, values in self.causal_graph._parents.items()
            },
            "beliefs": [
                record.model_dump(mode="json")
                for records in self.information_graph._beliefs.values()
                for record in records.values()
            ],
            "private_types": [
                record.model_dump(mode="json")
                for record in
                self.information_graph._private_types.values()
            ],
        }

    def restore(self, snapshot: dict) -> None:
        """Replace all graph layers from a serialized checkpoint."""
        self.__init__()
        for relationship in snapshot.get("relationships", []):
            self.entity_graph.add_relationship(Relationship.model_validate(relationship))
        for target, dependencies in snapshot.get("dependencies", {}).items():
            for dependency in dependencies:
                self.dependency_graph.add_dependency(target, dependency)
        for child, parents in snapshot.get("causal_parents", {}).items():
            for parent in parents:
                self.causal_graph.record_causality(child, parent)
        for belief in snapshot.get("beliefs", []):
            self.information_graph.record_belief(ObservationRecord.model_validate(belief))
        for private_type in snapshot.get("private_types", []):
            self.information_graph.record_private_type(
                PrivateTypeRecord.model_validate(private_type))

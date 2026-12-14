"""Actor-scoped context assembly with explicit provenance and knowledge bounds."""
from __future__ import annotations

import hashlib
import json
import re
from typing import Any, Iterable, List

from world_sim.core.envelope import EntityManager
from world_sim.core.events import SimulationEvent
from world_sim.core.graphs import GraphManager, ObservationRecord


# GP-C (GP5/GP6/GP7/GP8): the analyst writes. Panel-ruled
# provenance -> [0, 1] confidence scale (GP-C Q7): a direct
# observation of a live entity attribute is 0.90; a delayed
# inter-town signal loses 0.10 per day of delay from the same
# 0.90 base, floored at 0.30; anything else is 0.50. No
# writer-produced record carries the 1.0 field default
# (graphs.py:80): confidence always varies with provenance.
DIRECT_CONFIDENCE = 0.90
SIGNAL_DELAY_PENALTY = 0.10
SIGNAL_CONFIDENCE_FLOOR = 0.30
UNKNOWN_PROVENANCE_CONFIDENCE = 0.50


def confidence_for_provenance(provenance: str) -> float:
    """Confidence for one provenance string, on the panel-ruled scale.

    "direct" -> 0.90. "CommunicationLayer:{town}:{day}:delay={d}"
    -> max(0.30, 0.90 - 0.10 * d). Anything else -> 0.50.
    Pure function: the same provenance always yields the same
    confidence, and no provenance yields 1.0."""
    if provenance == "direct":
        return DIRECT_CONFIDENCE
    if provenance.startswith("CommunicationLayer:"):
        match = re.search(r"delay=(\d+)", provenance)
        delay = int(match.group(1)) if match else 0
        return max(SIGNAL_CONFIDENCE_FLOOR,
                   DIRECT_CONFIDENCE - SIGNAL_DELAY_PENALTY * delay)
    return UNKNOWN_PROVENANCE_CONFIDENCE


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

    # -- GP-C: the analyst WRITES (Q8) -------------------------------
    def observe(self, actor_id: str,
                simulation_time: float) -> List[ObservationRecord]:
        """GP6 observation log (GP-C Q1/Q8): the analyst observes the
        live attributes of the actor's active relationship
        counterparties and records one belief per observed
        attribute, confidence from the provenance scale
        ("direct" -> 0.90). Signal-path only (GP-C Q2):
        engagements and battle outcomes are never read here.
        Deterministic order: relationships, components, and
        attributes all sorted, so the same world writes the
        same beliefs under any PYTHONHASHSEED."""
        written: List[ObservationRecord] = []
        relationships = sorted(
            (r for r in self.graph_manager.entity_graph
             .get_relationships_for_entity(actor_id) if r.is_active()),
            key=lambda r: r.relationship_id)
        for rel in relationships:
            counterparty_id = (rel.target if rel.source == actor_id
                               else rel.source)
            counterparty = self.entity_manager.get_entity(counterparty_id)
            if counterparty is None:
                continue
            for component_name in sorted(counterparty.components):
                component = counterparty.components[component_name]
                for attribute in sorted(component.attributes):
                    typed = component.attributes[attribute]
                    record = ObservationRecord(
                        observer_id=actor_id,
                        target_entity_id=counterparty_id,
                        target_component=component_name,
                        target_attribute=attribute,
                        believed_value=typed.value,
                        confidence=DIRECT_CONFIDENCE,
                        recorded_at=float(simulation_time),
                        is_accurate=True)
                    self.graph_manager.information_graph.record_belief(record)
                    written.append(record)
        return written

    def observe_signal(self, actor_id: str, signal,
                       simulation_time: float) -> ObservationRecord:
        """GP5 signal path (GP-C Q2): one delayed inter-town signal
        becomes one belief about the sending town's signal value,
        confidence from the signal's provenance (delay). The
        signal is duck-typed (DelayedSignal: from_town, kind,
        value, provenance)."""
        record = ObservationRecord(
            observer_id=actor_id,
            target_entity_id=signal.from_town,
            target_component="signal",
            target_attribute=signal.kind,
            believed_value=signal.value,
            confidence=confidence_for_provenance(signal.provenance),
            recorded_at=float(simulation_time),
            is_accurate=True)
        self.graph_manager.information_graph.record_belief(record)
        return record

    def observe_all_actors(self, simulation_time: float
                           ) -> List[ObservationRecord]:
        """Daily reader (GP-C Q1): observe for every entity, in
        sorted entity-id order. Called by the orchestrator's daily
        process in Simulation.step; writes beliefs only, moves no
        figure, enqueues no event."""
        written: List[ObservationRecord] = []
        for entity in sorted(self.entity_manager.list_entities(),
                             key=lambda e: e.entity_id):
            written.extend(self.observe(entity.entity_id, simulation_time))
        return written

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


# -- GP5-r: private-type prior seed + signal update writer --------
# Register 6060-6062 majority form. The prior is one actor's belief
# about a counterpart's true projected-power share (the private
# type, core/graphs.py PrivateTypeRecord), held as an
# ObservationRecord component "private_type", attribute "share".
# Evidence is a delivered faction-kind DelayedSignal: its value is
# the global mean faction influence (climate evidence attributed
# to the sender, not a sender measurement; the actor can be
# wrong). Zero new scalars: seed 0.5 (dyad symmetry, the existing
# share fallback) at UNKNOWN_PROVENANCE_CONFIDENCE, evidence
# confidence from confidence_for_provenance unchanged.
PRIVATE_TYPE_COMPONENT = "private_type"
PRIVATE_TYPE_ATTRIBUTE = "share"


def seed_private_type_prior(graph, observer_id: str, target_id: str,
                            day: float) -> bool:
    """Seed prior(observer -> target) = 0.5 @ 0.50 if absent.
    Returns True when a seed was written. is_accurate=False: the
    writer cannot verify against the target's private type."""
    if graph.get_belief(observer_id, target_id,
                        PRIVATE_TYPE_COMPONENT,
                        PRIVATE_TYPE_ATTRIBUTE) is not None:
        return False
    graph.record_belief(ObservationRecord(
        observer_id=observer_id,
        target_entity_id=target_id,
        target_component=PRIVATE_TYPE_COMPONENT,
        target_attribute=PRIVATE_TYPE_ATTRIBUTE,
        believed_value=0.5,
        confidence=UNKNOWN_PROVENANCE_CONFIDENCE,
        recorded_at=float(day),
        is_accurate=False))
    return True


def update_private_type_prior(graph, observer_id: str, target_id: str,
                              evidence_value: float, provenance: str,
                              day: float) -> ObservationRecord:
    """One signal updates the prior: v' = (c*v + e*x) / (c + e),
    c' = c + (1 - c)*e, e = confidence_for_provenance(provenance),
    x clamped to the [0, 1] share domain. Seeds first if absent.
    is_accurate=False on every posterior (unverifiable by writer)."""
    seed_private_type_prior(graph, observer_id, target_id, day)
    prior = graph.get_belief(observer_id, target_id,
                             PRIVATE_TYPE_COMPONENT,
                             PRIVATE_TYPE_ATTRIBUTE)
    c = float(prior.confidence)
    v = float(prior.believed_value)
    e = confidence_for_provenance(provenance)
    x = min(1.0, max(0.0, float(evidence_value)))
    record = ObservationRecord(
        observer_id=observer_id,
        target_entity_id=target_id,
        target_component=PRIVATE_TYPE_COMPONENT,
        target_attribute=PRIVATE_TYPE_ATTRIBUTE,
        believed_value=(c * v + e * x) / (c + e),
        confidence=c + (1.0 - c) * e,
        recorded_at=float(day),
        is_accurate=False)
    graph.record_belief(record)
    return record

from __future__ import annotations
from typing import Any, Callable, Dict, List, Optional, Set
import logging
from world_sim.core.envelope import EntityManager
from world_sim.core.events import SimulationEvent, EventStatus, StateMutation, EffectTiming
from world_sim.core.graphs import GraphManager
from world_sim.core.state import StateStore
from world_sim.engine.clock import SimulationClock
from world_sim.engine.event_queue import EventQueue
from world_sim.engine.dirty_queue import DirtyQueue, DirtyItem
from world_sim.engine.validator import Validator
from world_sim.agents.contracts import AgentGateway, RequestContract, ResponseContract, validate_response

logger = logging.getLogger("World-Sim.Propagation")


class PropagationStepLog:
    def __init__(self, step_name: str, details: Dict[str, Any]) -> None:
        self.step_name = step_name
        self.details = details

    def __repr__(self) -> str:
        return f"<StepLog: {self.step_name} -> {self.details}>"


class PropagationEngine:
    """
    Implements the 13-step Propagation Engine loop following Section 2 of
    Propagation & Time Engine Blueprint v0.2.
    """
    def __init__(
        self,
        clock: SimulationClock,
        event_queue: EventQueue,
        dirty_queue: DirtyQueue,
        entity_manager: EntityManager,
        state_store: StateStore,
        graph_manager: GraphManager,
        validator: Validator,
        agent_gateway: Optional[AgentGateway] = None,
        context_builder: Optional[Callable[[str, float], Dict[str, Any]]] = None,
        max_propagation_iterations: int = 50
    ) -> None:
        self.clock = clock
        self.event_queue = event_queue
        self.dirty_queue = dirty_queue
        self.entity_manager = entity_manager
        self.state_store = state_store
        self.graph_manager = graph_manager
        self.validator = validator
        self.agent_gateway = agent_gateway
        self.context_builder = context_builder
        self.max_iterations = max_propagation_iterations

        # System recalculation models: dict of variable_or_component -> list of callback functions
        self._deterministic_models: List[Callable[[EntityManager, StateStore, GraphManager, DirtyItem, float], List[StateMutation]]] = []

        # Agent decision hooks
        self._agent_decision_providers: Dict[str, Callable[[str, float], Optional[RequestContract]]] = {}

    def register_deterministic_model(
        self,
        model_fn: Callable[[EntityManager, StateStore, GraphManager, DirtyItem, float], List[StateMutation]]
    ) -> None:
        self._deterministic_models.append(model_fn)

    def register_agent_evaluator(
        self,
        actor_id: str,
        eval_fn: Callable[[str, float], Optional[RequestContract]]
    ) -> None:
        self._agent_decision_providers[actor_id] = eval_fn

    def step(self) -> List[SimulationEvent]:
        """
        Executes one full cycle of the 13-step propagation loop.
        Returns all events that were committed during this cycle.
        """
        committed_events: List[SimulationEvent] = []

        # 1. Select next relevant event
        event = self.event_queue.pop()
        if not event:
            # Advance clock if no immediate event
            self.clock.advance()
            return committed_events

        # 2. Execute event
        event.time = max(event.time, self.clock.current_time)
        self.clock.current_time = event.time
        event.mark_committed()
        committed_events.append(event)
        for parent_id in event.causal_parents:
            self.graph_manager.causal_graph.record_causality(event.event_id, parent_id)

        # 3. Apply deterministic immediate effects
        for mutation in event.immediate_effects:
            self.state_store.apply_mutation(
                mutation=mutation,
                source_event_id=event.event_id,
                simulation_time=self.clock.current_time,
                forced=event.forced
            )

        # 4. Mark affected entities dirty
        for eid in event.affected_entities:
            self.dirty_queue.mark_dirty(
                entity_id=eid,
                reason=f"direct_effect_of_{event.event_type}",
                source_event_id=event.event_id,
                propagation_depth=0,
                magnitude=event.significance,
                temporal_urgency=1.0
            )

        # 11. Loop until propagation stabilizes
        iteration = 0
        while not self.dirty_queue.is_empty() and iteration < self.max_iterations:
            iteration += 1
            dirty_item = self.dirty_queue.pop()
            if not dirty_item:
                break

            current_depth = dirty_item.propagation_depth

            # 5. Traverse dependencies and relationships
            # Find downstream entities via EntityGraph and DependencyGraph
            connected_entities = self.graph_manager.entity_graph.get_neighbors(dirty_item.entity_id)

            # 6. Recalculate affected deterministic systems
            recalc_mutations: List[StateMutation] = []
            for model_fn in self._deterministic_models:
                muts = model_fn(
                    self.entity_manager,
                    self.state_store,
                    self.graph_manager,
                    dirty_item,
                    self.clock.current_time
                )
                if muts:
                    recalc_mutations.extend(muts)

            for mut in recalc_mutations:
                self.state_store.apply_mutation(
                    mutation=mut,
                    source_event_id=dirty_item.source_event_id,
                    simulation_time=self.clock.current_time,
                    forced=False
                )
                # Enqueue the mutated entity if not already processed
                self.dirty_queue.mark_dirty(
                    entity_id=mut.entity_id,
                    reason=f"recalculation_{mut.attribute}",
                    source_event_id=dirty_item.source_event_id,
                    propagation_depth=current_depth + 1,
                    magnitude=dirty_item.impact_estimate * 0.85
                )



            # 7. Activate agents where choices matter
            if self.agent_gateway and dirty_item.entity_id in self._agent_decision_providers:
                req_fn = self._agent_decision_providers[dirty_item.entity_id]
                request_contract = req_fn(dirty_item.source_event_id, self.clock.current_time)

                if request_contract:
                    if self.context_builder:
                        request_contract = request_contract.model_copy(update={
                            "context_packet": self.context_builder(request_contract.actor_id, self.clock.current_time),
                        })
                    response_contract: ResponseContract = self.agent_gateway.evaluate(request_contract)

                    response_errors = validate_response(request_contract, response_contract)
                    if response_errors:
                        logger.warning("Rejected agent response: %s", response_errors)
                        continue

                    if response_contract.expected_effects:
                        # Construct candidate event from proposal
                        proposal_event = SimulationEvent(
                            event_id=f"agent_evt_{response_contract.request_id}",
                            time=self.clock.current_time,
                            event_type=f"agent_action_{response_contract.selected_action}",
                            name=f"Decision by {response_contract.actor_id}: {response_contract.selected_action}",
                            description=response_contract.rationale_summary,
                            source="agent",
                            actor_id=response_contract.actor_id,
                            causal_parents=[dirty_item.source_event_id],
                            affected_entities=[m.entity_id for m in response_contract.expected_effects],
                            immediate_effects=response_contract.expected_effects,
                            status=EventStatus.PROPOSED,
                            significance=0.7
                        )

                        # 8. Validate proposals
                        validation_res = self.validator.validate_event(proposal_event)
                        if validation_res.is_valid:
                            # 9. Commit resulting events/state changes
                            proposal_event.mark_committed()
                            self.graph_manager.causal_graph.record_causality(
                                proposal_event.event_id, dirty_item.source_event_id
                            )
                            committed_events.append(proposal_event)

                            for pmut in proposal_event.immediate_effects:
                                self.state_store.apply_mutation(
                                    mutation=pmut,
                                    source_event_id=proposal_event.event_id,
                                    simulation_time=self.clock.current_time,
                                    forced=False,
                                )
                                # 10. Add newly affected entities
                                self.dirty_queue.mark_dirty(
                                    entity_id=pmut.entity_id,
                                    reason=f"agent_decision_{response_contract.selected_action}",
                                    source_event_id=proposal_event.event_id,
                                    propagation_depth=current_depth + 1,
                                    magnitude=0.7,
                                )
                            # Skip further neighbor propagation for this dirty item to avoid re-triggering agents
                            continue
                        else:
                            proposal_event.mark_rejected("; ".join(validation_res.errors))
                            logger.warning(f"Proposal rejected: {validation_res.errors}")

            # Also propagate through direct entity connections if impact is sufficient
            for neighbor_id in connected_entities:
                self.dirty_queue.mark_dirty(
                    entity_id=neighbor_id,
                    reason=f"relationship_cascade_from_{dirty_item.entity_id}",
                    source_event_id=dirty_item.source_event_id,
                    propagation_depth=current_depth + 1,
                    magnitude=dirty_item.impact_estimate * 0.7
                )

        # 12. Schedule delayed effects
        for delayed_eff in event.delayed_effects:
            future_time = self.clock.current_time + delayed_eff.delay_time
            future_event = SimulationEvent(
                event_id=f"delayed_{event.event_id}_{int(future_time)}",
                time=future_time,
                event_type=f"{event.event_type}_delayed_consequence",
                name=f"Consequence of {event.name}",
                description=delayed_eff.description,
                source="deterministic",
                causal_parents=[event.event_id],
                affected_entities=[m.entity_id for m in delayed_eff.mutations],
                immediate_effects=delayed_eff.mutations,
                status=EventStatus.PROPOSED
            )
            self.event_queue.enqueue(future_event, priority=0.8)

        # 13. Advance simulation clock to next scheduled point or step size
        next_event = self.event_queue.peek()
        if next_event and next_event.time > self.clock.current_time:
            self.clock.advance_to(next_event.time)
        elif not next_event:
            self.clock.advance()
        # If another event is already due at the current time, leave the clock
        # in place so its valid-time timestamp is not rewritten into the future.

        return committed_events

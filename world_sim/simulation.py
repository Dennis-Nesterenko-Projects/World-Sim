from pathlib import Path
import shutil
from typing import Callable, List, Optional
from world_sim.core.envelope import EntityManager, EntityEnvelope, Component
from world_sim.core.relationships import Relationship
from world_sim.core.events import SimulationEvent, StateMutation, EventStatus
from world_sim.core.types import scalar_val
from world_sim.core.graphs import GraphManager
from world_sim.core.rules import RuleChange, RuleParameter, RuleSet
from world_sim.core.climate import ClimateCell, SpatialWeatherField
from world_sim.core.state import StateStore
from world_sim.engine.clock import SimulationClock, TimeResolution
from world_sim.engine.event_queue import EventQueue
from world_sim.engine.dirty_queue import DirtyQueue
from world_sim.engine.validator import Validator
from world_sim.engine.propagation import PropagationEngine
from world_sim.engine.stochastic import StochasticEventGenerator, StochasticEventTemplate
from world_sim.agents.contracts import AgentGateway, RuleBasedAgentGateway, RequestContract
from world_sim.agents.memory import ContextRetriever
from world_sim.persistence.obsidian import ObsidianVaultExporter
from world_sim.persistence.checkpoint import CheckpointStore
from world_sim.persistence.injections import load_injections
from world_sim.engine.operations import RunMetrics


class LegacyDemoOrchestrator:
    """
    Unified simulation orchestrator bridging state, queues, graphs,
    agents, validation, and the 13-step propagation loop.
    """
    def __init__(
        self,
        vault_path: Optional[str] = None,
        agent_gateway: Optional[AgentGateway] = None,
        clock_resolution: TimeResolution = TimeResolution.DAILY,
        world_seed: Optional[int] = None,
        checkpoint_path: Optional[str] = None,
    ) -> None:
        self.entity_manager = EntityManager()
        self.graph_manager = GraphManager()
        self.state_store = StateStore(self.entity_manager)
        self.rules = RuleSet()
        self.weather_field = SpatialWeatherField()
        self.context_retriever = ContextRetriever(self.entity_manager, self.graph_manager)
        self.metrics = RunMetrics()
        self._ingested_injections = set()
        self._daily_processes: list[Callable[[float], Optional[SimulationEvent]]] = []
        self._daily_process_ticks: set[float] = set()
        # GP-C (GP6/Q1): the analyst observation reader runs daily.
        self._daily_processes.append(self._analyst_observation_process)
        self.clock = SimulationClock()
        self.clock.set_resolution(clock_resolution)
        self.event_queue = EventQueue()
        self.dirty_queue = DirtyQueue()
        self.validator = Validator(self.entity_manager)
        self.agent_gateway = agent_gateway or RuleBasedAgentGateway()
        self.propagation_engine = PropagationEngine(
            clock=self.clock,
            event_queue=self.event_queue,
            dirty_queue=self.dirty_queue,
            entity_manager=self.entity_manager,
            state_store=self.state_store,
            graph_manager=self.graph_manager,
            validator=self.validator,
            agent_gateway=self.agent_gateway,
            context_builder=lambda actor_id, sim_time: self.build_context_packet(actor_id, sim_time),
        )
        self.vault_path = vault_path
        self.vault_exporter = ObsidianVaultExporter(vault_path) if vault_path else None
        default_checkpoint_path = str(Path(vault_path) / ".world_sim" / "checkpoints") if vault_path else None
        store_path = checkpoint_path or default_checkpoint_path
        self.checkpoint_store = CheckpointStore(store_path) if store_path else None
        self.committed_history = []
        self.world_seed = world_seed if world_seed is not None else 0
        self.stochastic_events = StochasticEventGenerator(world_seed=self.world_seed)



    def add_entity(self, entity: EntityEnvelope) -> EntityEnvelope:
        registered = self.entity_manager.register_entity(entity)
        return registered

    def add_climate_cell(self, cell: ClimateCell) -> None:
        """Register a spatial cell and its containment/exposure metadata."""
        self.weather_field.add_cell(cell)
        entity = EntityEnvelope(
            entity_id=cell.cell_id,
            entity_type="climate_cell",
            name=cell.name,
            location=cell.region_id,
            parent_entity=cell.host_entity_ids[0] if cell.host_entity_ids else cell.region_id,
        )
        entity.attach_component(Component(component_type="climate", attributes={
            "temperature_c": scalar_val(15.0, unit="celsius"),
            "humidity": scalar_val(0.5, unit="fraction", min_val=0.0, max_val=1.0),
        }))
        self.add_entity(entity)

    def connect_climate_cells(self, first: str, second: str) -> None:
        self.weather_field.connect(first, second)

    def _containment_ancestors(self, entity_id: str) -> list[str]:
        """Follow explicit parent_entity links from local place to country."""
        ancestors = []
        current = self.entity_manager.get_entity(entity_id)
        seen = set()
        while current and current.parent_entity and current.parent_entity not in seen:
            seen.add(current.parent_entity)
            ancestors.append(current.parent_entity)
            current = self.entity_manager.get_entity(current.parent_entity)
        return ancestors

    def force_temperature_shock(self, event_id: str, source_cell_id: str, delta_c: float, radius: float, description: str = "") -> SimulationEvent:
        """Create a bounded user weather force with geometric falloff."""
        mutations = []
        affected = []
        for cell, falloff in self.weather_field.affected_cells(source_cell_id, radius):
            affected.append(cell.cell_id)
            mutations.append(StateMutation(
                entity_id=cell.cell_id,
                component_type="climate",
                attribute="temperature_c",
                delta=delta_c * falloff,
                reason=f"spatial temperature shock from {source_cell_id}",
            ))
            exposure_ids = []
            for host_id in cell.host_entity_ids:
                exposure_ids.extend([host_id, *self._containment_ancestors(host_id)])
            for host_id in dict.fromkeys(exposure_ids):
                host = self.entity_manager.get_entity(host_id)
                if host and host.has_component("climate"):
                    mutations.append(StateMutation(
                        entity_id=host_id,
                        component_type="climate",
                        attribute="temperature_c",
                        delta=delta_c * falloff,
                        reason=f"spatial temperature shock propagated from {source_cell_id}",
                    ))
        event = self.force_event(
            event_id=event_id,
            event_type="temperature_shock",
            affected_entities=affected,
            immediate_effects=mutations,
            name=f"Temperature Shock at {source_cell_id}",
            description=description or f"User-forced temperature change of {delta_c} C at {source_cell_id} with radius {radius}.",
            significance=1.0,
        )
        return event

    def add_relationship(self, relationship: Relationship) -> None:
        self.graph_manager.entity_graph.add_relationship(relationship)
        # Add backlink references to entities
        source_ent = self.entity_manager.get_entity(relationship.source)
        if source_ent and relationship.relationship_id not in source_ent.relationship_refs:
            source_ent.relationship_refs.append(relationship.relationship_id)
        target_ent = self.entity_manager.get_entity(relationship.target)
        if target_ent and relationship.relationship_id not in target_ent.relationship_refs:
            target_ent.relationship_refs.append(relationship.relationship_id)

    def add_dependency(self, target_variable: str, depends_on_variable: str) -> None:
        self.graph_manager.dependency_graph.add_dependency(target_variable, depends_on_variable)

    def register_rule(self, parameter: RuleParameter) -> None:
        """Add a versioned behavior rule, separate from canonical entity state."""
        self.rules.register(parameter)
        if self.vault_exporter:
            self.vault_exporter.export_rules(self.rules)

    def override_rule(self, parameter_id: str, value, reason: str = "", entity_id: Optional[str] = None) -> RuleChange:
        """Apply a logged user override affecting future simulation behavior."""
        change = self.rules.override(parameter_id, value, self.clock.current_time, reason=reason, entity_id=entity_id)
        if self.vault_exporter:
            self.vault_exporter.export_rules(self.rules)
        return change

    def build_context_packet(self, actor_id: str, simulation_time: Optional[float] = None) -> dict:
        """Construct and optionally export the limited information available to an actor."""
        packet = self.context_retriever.build(
            actor_id,
            self.clock.current_time if simulation_time is None else simulation_time,
            self.committed_history,
        )
        if self.vault_exporter:
            self.vault_exporter.export_context_packet(packet)
        return packet

    def _analyst_observation_process(self, sim_time: float) -> Optional[SimulationEvent]:
        """GP-C daily reader (Q1): the ContextRetriever analyst
        observes every actor with an active relationship and
        writes beliefs to the InformationGraph. Returns None:
        observation writes no event and moves no figure."""
        self.context_retriever.observe_all_actors(sim_time)
        return None

    def register_deterministic_system(
        self,
        model_fn: Callable
    ) -> None:
        self.propagation_engine.register_deterministic_model(model_fn)


    def register_agent_evaluator(
        self,
        actor_id: str,
        eval_fn: Callable[[str, float], Optional[RequestContract]]
    ) -> None:
        self.propagation_engine.register_agent_evaluator(actor_id, eval_fn)

    def register_stochastic_event(self, template: StochasticEventTemplate) -> None:
        """Register a seeded conditional hazard evaluated once per simulation tick."""
        self.stochastic_events.register(template)

    def force_event(
        self,
        event_id: str,
        event_type: str,
        affected_entities: List[str],
        immediate_effects: List[StateMutation],
        name: str = "",
        description: str = "",
        significance: float = 1.0
    ) -> SimulationEvent:
        """
        User God-Mode command: forces an event into the simulation,
        explicitly recorded with source='user' and forced=True.
        """
        event = SimulationEvent(
            event_id=event_id,
            time=self.clock.current_time,
            event_type=event_type,
            name=name or f"Forced {event_type}",
            description=description,
            source="user",
            affected_entities=affected_entities,
            immediate_effects=immediate_effects,
            status=EventStatus.PROPOSED,
            forced=True,
            significance=significance
        )
        self.event_queue.enqueue(event, priority=10.0)
        return event

    def schedule_event(self, event: SimulationEvent, priority: float = 1.0) -> bool:
        """Schedule an event unless an equivalent pending or committed event already exists."""
        if any(existing.equivalence_key() == event.equivalence_key() for existing in self.committed_history):
            return False
        return self.event_queue.enqueue(event, priority=priority)

    def step(self) -> List[SimulationEvent]:
        if self.clock.current_time not in self._daily_process_ticks:
            self._daily_process_ticks.add(self.clock.current_time)
            for process in self._daily_processes:
                event = process(self.clock.current_time)
                if event:
                    self.event_queue.enqueue(event, priority=event.significance)
        for event in self.stochastic_events.generate(self.entity_manager, self.clock.current_time):
            self.event_queue.enqueue(event, priority=event.significance)
        queued_at_start = len(self.event_queue)
        events = self.propagation_engine.step()
        self.committed_history.extend(events)
        self.metrics.record_step(queued_at_start, len(self.dirty_queue), len(events))
        if self.vault_exporter:
            self.vault_exporter.export_all(
                self.entity_manager,
                self.graph_manager,
                self.state_store,
                events
            )
            self.vault_exporter.export_dashboard(self.metrics)
        return events

    def ingest_injections(self, directory: str) -> List[SimulationEvent]:
        """Queue user-authored Markdown intervention notes exactly once per world run."""
        queued = []
        for record in load_injections(directory):
            path = str(record.pop("path"))
            if path in self._ingested_injections:
                continue
            required = {"event_id", "event_type", "entity_id", "component", "attribute", "delta"}
            missing = required - set(record)
            if missing:
                raise ValueError(f"Injection '{Path(path).name}' is missing: {sorted(missing)}")
            event = self.force_event(
                event_id=record["event_id"], event_type=record["event_type"],
                affected_entities=[record["entity_id"]],
                immediate_effects=[StateMutation(entity_id=record["entity_id"], component_type=record["component"], attribute=record["attribute"], delta=float(record["delta"]), reason=record.get("reason"))],
                name=record.get("name", ""), description=record.get("description", ""),
            )
            self._ingested_injections.add(path)
            queued.append(event)
        return queued

    def run_until(self, target_time: float) -> List[SimulationEvent]:
        all_committed: List[SimulationEvent] = []
        while self.clock.current_time < target_time:
            events = self.step()
            all_committed.extend(events)
        return all_committed

    def sync_to_obsidian(self, vault_path: Optional[str] = None) -> None:
        vp = vault_path or self.vault_path
        if not vp:
            raise ValueError("No vault path configured for Obsidian sync.")
        exporter = ObsidianVaultExporter(vp)
        exporter.export_all(
            self.entity_manager,
            self.graph_manager,
            self.state_store,
            self.committed_history
        )
        exporter.export_rules(self.rules)
        exporter.export_dashboard(self.metrics)
        exporter.export_world_index(self.entity_manager)
        exporter.export_rollups(self.committed_history, self.state_store, days=max(365, int(self.clock.current_time)))

    def create_checkpoint(self, checkpoint_id: str) -> str:
        """Persist this settled world and return the checkpoint's JSON path."""
        if not self.checkpoint_store:
            raise ValueError("No checkpoint path configured. Provide checkpoint_path or vault_path.")
        if not self.dirty_queue.is_empty():
            raise RuntimeError("Checkpoints may only be created after propagation stabilizes.")
        payload = {
            "run": {"world_seed": self.world_seed},
            "clock": self.clock.model_dump(mode="json"),
            "state": self.state_store.snapshot(),
            "graphs": self.graph_manager.snapshot(),
            "weather_field": self.weather_field.snapshot(),
            "rules": self.rules.snapshot(),
            "metrics": self.metrics.snapshot(),
            "event_queue": self.event_queue.snapshot(),
            "dirty_queue": self.dirty_queue.snapshot(),
            "committed_history": [event.model_dump(mode="json") for event in self.committed_history],
            "stochastic_evaluated_ticks": sorted(self.stochastic_events._evaluated_ticks),
        }
        path = self.checkpoint_store.save(checkpoint_id, payload)
        if self.vault_exporter:
            self.vault_exporter.export_checkpoint(self.checkpoint_store.load(checkpoint_id))
        return str(path)

    def restore_checkpoint(self, checkpoint_id: str) -> None:
        """Restore a committed snapshot into this configured world instance."""
        if not self.checkpoint_store:
            raise ValueError("No checkpoint path configured. Provide checkpoint_path or vault_path.")
        checkpoint = self.checkpoint_store.load(checkpoint_id)
        if checkpoint["run"]["world_seed"] != self.world_seed:
            raise ValueError("Checkpoint world seed does not match this world's seed.")
        self.clock = SimulationClock.model_validate(checkpoint["clock"])
        self.propagation_engine.clock = self.clock
        self.state_store.restore(checkpoint["state"])
        self.graph_manager.restore(checkpoint["graphs"])
        self.propagation_engine.graph_manager = self.graph_manager
        self.weather_field.restore(checkpoint.get("weather_field", {}))
        self.context_retriever = ContextRetriever(self.entity_manager, self.graph_manager)
        self.rules.restore(checkpoint.get("rules", {"version": "1"}))
        self.metrics.restore(checkpoint.get("metrics", {}))
        self.event_queue.restore(checkpoint["event_queue"])
        self.dirty_queue.restore(checkpoint["dirty_queue"])
        self.committed_history = [SimulationEvent.model_validate(event) for event in checkpoint["committed_history"]]
        self.stochastic_events._evaluated_ticks = set(checkpoint.get("stochastic_evaluated_ticks", []))
        if self.vault_exporter:
            self.sync_to_obsidian()

    def create_branch(self, branch_id: str, checkpoint_id: str) -> "LegacyDemoOrchestrator":
        """Fork a new vault-backed world from a committed checkpoint."""
        if not self.vault_path or not self.checkpoint_store:
            raise ValueError("Branching requires a vault-backed world.")
        source = self.checkpoint_store.path_for(checkpoint_id)
        if not source.exists():
            raise KeyError(f"Checkpoint '{checkpoint_id}' does not exist.")
        branch_vault = Path(self.vault_path) / "Branches" / branch_id
        branch = LegacyDemoOrchestrator(vault_path=str(branch_vault), world_seed=self.world_seed)
        shutil.copy2(source, branch.checkpoint_store.path_for(checkpoint_id))
        branch.restore_checkpoint(checkpoint_id)
        self.vault_exporter.export_branch(branch_id, checkpoint_id)
        return branch

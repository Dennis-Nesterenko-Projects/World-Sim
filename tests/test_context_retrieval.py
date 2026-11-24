from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from world_sim.agents.contracts import RequestContract, ResponseContract
from world_sim.agents.memory import confidence_for_provenance
from world_sim.communication import DelayedSignal
from world_sim.core.envelope import Component, EntityEnvelope
from world_sim.core.events import SimulationEvent
from world_sim.core.graphs import ObservationRecord
from world_sim.core.relationships import Relationship
from world_sim.core.types import scalar_val
from world_sim.simulation import LegacyDemoOrchestrator


class TestContextRetrieval(unittest.TestCase):
    def test_packet_contains_actor_knowledge_not_global_state(self):
        with TemporaryDirectory() as vault_path:
            world = LegacyDemoOrchestrator(vault_path=vault_path)
            actor = EntityEnvelope(entity_id="mayor", entity_type="government", name="Mayor")
            actor.attach_component(Component(component_type="governance", attributes={"budget": scalar_val(10.0)}))
            secret = EntityEnvelope(entity_id="treasury", entity_type="facility", name="Treasury")
            secret.attach_component(Component(component_type="finance", attributes={"reserves": scalar_val(999.0)}))
            world.add_entity(actor)
            world.add_entity(secret)
            world.graph_manager.information_graph.record_belief(ObservationRecord(
                observer_id="mayor", target_entity_id="treasury", target_component="finance",
                target_attribute="reserves", believed_value=100.0, confidence=0.3,
            ))

            packet = world.build_context_packet("mayor")
            self.assertEqual(packet["actor"]["components"]["governance"]["budget"]["value"], 10.0)
            self.assertEqual(packet["beliefs"][0]["believed_value"], 100.0)
            self.assertNotIn("999.0", str(packet))
            self.assertTrue(Path(vault_path, "Contexts", "mayor.md").exists())

    def test_agent_gateway_receives_generated_packet(self):
        world = LegacyDemoOrchestrator()
        actor = EntityEnvelope(entity_id="mayor", entity_type="government", name="Mayor")
        actor.attach_component(Component(component_type="governance", attributes={"budget": scalar_val(10.0)}))
        world.add_entity(actor)
        captured = {}

        world.register_agent_evaluator("mayor", lambda source, time: RequestContract(
            request_id="mayor_request", simulation_time=time, actor_id="mayor", task_type="response",
        ))
        world.agent_gateway.register_handler("mayor", lambda request: captured.setdefault("packet", request.context_packet) and ResponseContract(
            request_id=request.request_id, actor_id=request.actor_id, selected_action="wait",
        ))
        # Use an explicit handler to avoid truthiness shortcuts obscuring intent.
        def handler(request):
            captured["packet"] = request.context_packet
            return ResponseContract(request_id=request.request_id, actor_id=request.actor_id, selected_action="wait")
        world.agent_gateway.register_handler("mayor", handler)
        world.schedule_event(SimulationEvent(
            event_id="mayor_alert", time=0.0, event_type="alert", affected_entities=["mayor"],
        ))
        world.step()
        self.assertEqual(captured["packet"]["actor"]["entity_id"], "mayor")
        self.assertIn("context_hash", captured["packet"])


def _gp_c_world():
    """Mayor + treasury + an active oversees relationship."""
    world = LegacyDemoOrchestrator()
    mayor = EntityEnvelope(entity_id="mayor", entity_type="government", name="Mayor")
    mayor.attach_component(Component(component_type="governance", attributes={"budget": scalar_val(10.0)}))
    treasury = EntityEnvelope(entity_id="treasury", entity_type="facility", name="Treasury")
    treasury.attach_component(Component(component_type="finance", attributes={"reserves": scalar_val(999.0)}))
    world.add_entity(mayor)
    world.add_entity(treasury)
    world.add_relationship(Relationship(
        relationship_id="rel_mayor_treasury", relationship_type="oversees",
        source="mayor", target="treasury"))
    return world


class TestGpCAnalystObservation(unittest.TestCase):
    """GP-C: the ContextRetriever analyst WRITES beliefs (Q8) via
    record_belief; the daily reader in Simulation.step runs the
    observation (Q1); confidence varies with provenance (Q7)."""

    def test_gp6_live_step_writes_observation_log_without_restore(self):
        world = _gp_c_world()
        self.assertIsNone(world.checkpoint_store)
        world.step()
        beliefs = world.graph_manager.information_graph.get_all_beliefs("mayor")
        observed = [b for b in beliefs
                    if b.target_entity_id == "treasury"
                    and b.target_component == "finance"
                    and b.target_attribute == "reserves"]
        self.assertEqual(len(observed), 1)
        self.assertEqual(observed[0].believed_value, 999.0)
        self.assertEqual(observed[0].confidence, 0.9)
        self.assertEqual(observed[0].recorded_at, 0.0)
        self.assertTrue(observed[0].is_accurate)

    def test_gp7_confidence_varies_with_provenance_never_default(self):
        self.assertEqual(confidence_for_provenance("direct"), 0.9)
        self.assertEqual(
            confidence_for_provenance("CommunicationLayer:Fenley:0:delay=0"), 0.9)
        self.assertEqual(
            confidence_for_provenance("CommunicationLayer:Fenley:0:delay=1"), 0.8)
        self.assertEqual(
            confidence_for_provenance("CommunicationLayer:Fenley:0:delay=2"), 0.7)
        self.assertEqual(
            confidence_for_provenance("CommunicationLayer:Fenley:0:delay=3"), 0.6)
        self.assertEqual(
            confidence_for_provenance("CommunicationLayer:Fenley:0:delay=9"), 0.3)
        self.assertEqual(confidence_for_provenance("unknown-source"), 0.5)
        for provenance in ("direct",
                           "CommunicationLayer:Fenley:0:delay=0",
                           "CommunicationLayer:Fenley:0:delay=3",
                           "unknown-source"):
            self.assertLess(confidence_for_provenance(provenance), 1.0)

    def test_gp5_delayed_signal_becomes_belief_with_delay_confidence(self):
        world = _gp_c_world()
        late = DelayedSignal(
            day_sent=0, day_delivered=2, from_town="TreasuryTown",
            to_town="MayorTown", kind="price", value=12.5,
            sender_actor="country_x",
            content_id="sig:price:0:TreasuryTown:MayorTown:0",
            provenance="CommunicationLayer:TreasuryTown:0:delay=2")
        record = world.context_retriever.observe_signal("mayor", late, 2.0)
        self.assertEqual(record.target_entity_id, "TreasuryTown")
        self.assertEqual(record.target_component, "signal")
        self.assertEqual(record.target_attribute, "price")
        self.assertEqual(record.believed_value, 12.5)
        self.assertEqual(record.confidence, 0.7)
        beliefs = world.graph_manager.information_graph.get_all_beliefs("mayor")
        self.assertIn(record, beliefs)

    def test_gp6_packet_contains_observed_beliefs(self):
        world = _gp_c_world()
        world.step()
        packet = world.build_context_packet("mayor")
        observed = [b for b in packet["beliefs"]
                    if b["target_entity_id"] == "treasury"
                    and b["attribute"] == "reserves"]
        self.assertEqual(len(observed), 1)
        self.assertEqual(observed[0]["believed_value"], 999.0)
        self.assertEqual(observed[0]["confidence"], 0.9)
        self.assertNotIn("999.0", str(packet["actor"]))


if __name__ == "__main__":
    unittest.main()

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from world_sim.agents.contracts import RequestContract, ResponseContract
from world_sim.core.envelope import Component, EntityEnvelope
from world_sim.core.events import SimulationEvent
from world_sim.core.graphs import ObservationRecord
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


if __name__ == "__main__":
    unittest.main()

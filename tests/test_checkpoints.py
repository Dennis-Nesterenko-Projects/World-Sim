import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from world_sim.core.envelope import Component, EntityEnvelope
from world_sim.core.events import SimulationEvent, StateMutation
from world_sim.core.relationships import Directionality, Relationship
from world_sim.core.types import scalar_val
from world_sim.simulation import LegacyDemoOrchestrator


class TestCheckpoints(unittest.TestCase):
    def build_world(self, vault_path: str) -> LegacyDemoOrchestrator:
        world = LegacyDemoOrchestrator(vault_path=vault_path, world_seed=314159)
        reservoir = EntityEnvelope(entity_id="reservoir", entity_type="facility", name="Reservoir")
        reservoir.attach_component(Component(
            component_type="hydrology",
            attributes={"water": scalar_val(100.0, unit="mcm", min_val=0.0)},
        ))
        farm = EntityEnvelope(entity_id="farm", entity_type="facility", name="Farm")
        world.add_entity(reservoir)
        world.add_entity(farm)
        world.add_relationship(Relationship(
            relationship_id="irrigation",
            relationship_type="irrigation_supply",
            source="reservoir",
            target="farm",
            directionality=Directionality.DIRECTED,
        ))
        world.add_dependency("farm.crop_yield", "reservoir.water")
        return world

    @staticmethod
    def event(event_id: str, time: float, loss: float) -> SimulationEvent:
        return SimulationEvent(
            event_id=event_id,
            time=time,
            event_type="water_loss",
            name=event_id,
            affected_entities=["reservoir"],
            immediate_effects=[StateMutation(
                entity_id="reservoir", component_type="hydrology", attribute="water", delta=-loss,
            )],
        )

    def test_checkpoint_restores_state_graph_history_and_pending_events(self):
        with TemporaryDirectory() as vault_path:
            original = self.build_world(vault_path)
            original.schedule_event(self.event("first_loss", 0.0, 10.0))
            original.schedule_event(self.event("second_loss", 5.0, 20.0))
            original.step()
            checkpoint_path = Path(original.create_checkpoint("before_second_loss"))

            saved = json.loads(checkpoint_path.read_text(encoding="utf-8"))
            # Step 2 tribunal Q-3: JSON schema bumped 1 -> 2.
            # Step 3 tribunal (Q-3/Q-5): bumped 2 -> 3 for the
            # planet-stocks reference fields; old versions refused.
            # Step 4 (ruling 5): bumped 3 -> 4 for the ocean
            # reference fields; old versions refused.
            # Step 5 (R5-11(f)): bumped 4 -> 5; old versions refused.
            # Land ice (Q6): bumped 5 -> 6; Step 5's 5 stands.
            # Step 7: bumped 7 -> 8.
            self.assertEqual(saved["schema_version"], 8)
            self.assertEqual(len(saved["event_queue"]["pending"]), 1)
            self.assertTrue(Path(vault_path, "Checkpoints", "before_second_loss.md").exists())

            recovered = LegacyDemoOrchestrator(vault_path=vault_path, world_seed=314159)
            recovered.restore_checkpoint("before_second_loss")
            self.assertEqual(recovered.clock.current_time, original.clock.current_time)
            self.assertEqual(recovered.entity_manager.get_entity("reservoir").get_component("hydrology").get("water"), 90.0)
            self.assertEqual(recovered.graph_manager.entity_graph.get_neighbors("reservoir"), {"farm"})
            self.assertEqual(recovered.graph_manager.dependency_graph.get_prerequisites("farm.crop_yield"), {"reservoir.water"})
            self.assertEqual([event.event_id for event in recovered.committed_history], ["first_loss"])

            original.step()
            recovered.step()
            expected = original.entity_manager.get_entity("reservoir").get_component("hydrology").get("water")
            actual = recovered.entity_manager.get_entity("reservoir").get_component("hydrology").get("water")
            self.assertEqual(actual, expected)
            self.assertEqual(actual, 70.0)

    def test_checkpoint_rejects_wrong_world_seed(self):
        with TemporaryDirectory() as vault_path:
            world = self.build_world(vault_path)
            world.create_checkpoint("seed_guard")
            other = LegacyDemoOrchestrator(vault_path=vault_path, world_seed=1)
            with self.assertRaisesRegex(ValueError, "world seed"):
                other.restore_checkpoint("seed_guard")


if __name__ == "__main__":
    unittest.main()

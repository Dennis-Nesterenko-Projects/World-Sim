from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from world_sim.core.envelope import Component, EntityEnvelope
from world_sim.core.types import scalar_val
from world_sim.simulation import LegacyDemoOrchestrator


class TestOperations(unittest.TestCase):
    def world(self, vault):
        world = LegacyDemoOrchestrator(vault_path=vault, world_seed=7)
        entity = EntityEnvelope(entity_id="reservoir", entity_type="facility", name="Reservoir")
        entity.attach_component(Component(component_type="water", attributes={"level": scalar_val(10.0, min_val=0.0)}))
        world.add_entity(entity)
        return world

    def test_injection_dashboard_and_branch(self):
        with TemporaryDirectory() as vault:
            world = self.world(vault)
            injections = Path(vault, "Injections")
            injections.mkdir()
            Path(injections, "rain.md").write_text("---\nevent_id: rain\nevent_type: rain\nentity_id: reservoir\ncomponent: water\nattribute: level\ndelta: 5\n---\n", encoding="utf-8")
            self.assertEqual(len(world.ingest_injections(str(injections))), 1)
            world.step()
            self.assertEqual(world.entity_manager.get_entity("reservoir").get_component("water").get("level"), 15.0)
            self.assertTrue(Path(vault, "Canonical", "Simulation Dashboard.md").exists())
            world.create_checkpoint("base")
            branch = world.create_branch("rainy_future", "base")
            self.assertEqual(branch.entity_manager.get_entity("reservoir").get_component("water").get("level"), 15.0)
            self.assertTrue(Path(vault, "Branches", "rainy_future.md").exists())


if __name__ == "__main__":
    unittest.main()

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from world_sim.core.rules import RuleParameter, RuleScope
from world_sim.simulation import LegacyDemoOrchestrator


class TestRules(unittest.TestCase):
    def test_entity_override_wins_and_user_change_is_audited(self):
        world = LegacyDemoOrchestrator()
        world.register_rule(RuleParameter(parameter_id="yield.factor", value=1.0, unit="index"))
        world.register_rule(RuleParameter(
            parameter_id="yield.factor", value=1.2, unit="index", scope=RuleScope.ENTITY, entity_id="farm_a",
        ))
        self.assertEqual(world.rules.resolve("yield.factor", 0.0, "farm_a").value, 1.2)
        self.assertEqual(world.rules.resolve("yield.factor", 0.0, "farm_b").value, 1.0)

        change = world.override_rule("yield.factor", 1.1, reason="test calibration")
        self.assertTrue(change.forced)
        self.assertEqual(world.rules.resolve("yield.factor", 0.0, "farm_b").value, 1.1)
        self.assertEqual(world.rules.history()[0].reason, "test calibration")

    def test_rules_persist_to_checkpoint_and_obsidian(self):
        with TemporaryDirectory() as vault_path:
            world = LegacyDemoOrchestrator(vault_path=vault_path, world_seed=10)
            world.register_rule(RuleParameter(parameter_id="hazard.rate", value=0.25, model_version="hazards-v2"))
            world.override_rule("hazard.rate", 0.4, reason="scenario intervention")
            world.create_checkpoint("rules_saved")

            note = Path(vault_path, "Rules", "Active Rule Set.md").read_text(encoding="utf-8")
            self.assertIn("hazard.rate", note)
            self.assertIn("scenario intervention", note)

            recovered = LegacyDemoOrchestrator(vault_path=vault_path, world_seed=10)
            recovered.restore_checkpoint("rules_saved")
            self.assertEqual(recovered.rules.resolve("hazard.rate", 0.0).value, 0.4)
            self.assertEqual(len(recovered.rules.history()), 1)


if __name__ == "__main__":
    unittest.main()

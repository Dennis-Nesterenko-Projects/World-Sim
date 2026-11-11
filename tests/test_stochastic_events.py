import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from world_sim.core.envelope import Component, EntityEnvelope
from world_sim.core.events import StateMutation
from world_sim.core.types import scalar_val
from world_sim.engine.stochastic import StochasticEventTemplate
from world_sim.simulation import LegacyDemoOrchestrator


class TestStochasticEvents(unittest.TestCase):
    def build_world(self, seed=42):
        world = LegacyDemoOrchestrator(world_seed=seed)
        reservoir = EntityEnvelope(entity_id="reservoir", entity_type="facility", name="Reservoir")
        reservoir.attach_component(Component(
            component_type="hydrology",
            attributes={"water_level": scalar_val(100.0, min_val=0.0, max_val=100.0)},
        ))
        world.add_entity(reservoir)
        return world

    @staticmethod
    def drought_template(probability=1.0):
        return StochasticEventTemplate(
            template_id="drought",
            event_type="drought",
            name="Seeded Drought",
            affected_entities=["reservoir"],
            probability=probability,
            condition=lambda em, time: em.get_entity("reservoir").get_component("hydrology").get("water_level") > 0,
            condition_summary="reservoir water is available",
            effect_factory=lambda sample: [StateMutation(
                entity_id="reservoir", component_type="hydrology", attribute="water_level",
                delta=-(10.0 + sample * 10.0),
            )],
        )

    def test_seeded_event_is_auditable_and_reproducible(self):
        first = self.build_world()
        second = self.build_world()
        first.register_stochastic_event(self.drought_template())
        second.register_stochastic_event(self.drought_template())

        first_events = first.step()
        second_events = second.step()
        first_event, second_event = first_events[0], second_events[0]

        self.assertEqual(first_event.event_id, "stochastic_drought_0")
        self.assertEqual(first_event.stochastic_metadata, second_event.stochastic_metadata)
        self.assertEqual(
            first.entity_manager.get_entity("reservoir").get_component("hydrology").get("water_level"),
            second.entity_manager.get_entity("reservoir").get_component("hydrology").get("water_level"),
        )
        self.assertEqual(first_event.stochastic_metadata.conditions["probability"], 1.0)

    def test_zero_probability_and_false_condition_do_not_schedule_events(self):
        world = self.build_world()
        world.register_stochastic_event(self.drought_template(probability=0.0))
        self.assertEqual(world.step(), [])

        blocked = self.build_world()
        template = self.drought_template()
        template = StochasticEventTemplate(**{**template.__dict__, "condition": lambda em, time: False})
        blocked.register_stochastic_event(template)
        self.assertEqual(blocked.step(), [])

    def test_obsidian_export_includes_stochastic_audit_trail(self):
        with TemporaryDirectory() as vault_path:
            world = LegacyDemoOrchestrator(vault_path=vault_path, world_seed=42)
            reservoir = EntityEnvelope(entity_id="reservoir", entity_type="facility", name="Reservoir")
            reservoir.attach_component(Component(
                component_type="hydrology",
                attributes={"water_level": scalar_val(100.0, min_val=0.0, max_val=100.0)},
            ))
            world.add_entity(reservoir)
            world.register_stochastic_event(self.drought_template())
            events = world.step()

            note = Path(vault_path, "Events", "Day_0000_Seeded_Drought.md").read_text(encoding="utf-8")
            self.assertEqual(len(events), 1)
            self.assertIn("## Stochastic Audit Trail", note)
            self.assertIn("World seed", note)
            self.assertIn("bernoulli + uniform", note)


if __name__ == "__main__":
    unittest.main()

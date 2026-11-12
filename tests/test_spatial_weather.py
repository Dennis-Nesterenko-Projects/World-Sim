from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from world_sim.core.climate import ClimateCell
from world_sim.core.envelope import Component, EntityEnvelope
from world_sim.core.types import scalar_val
from world_sim.simulation import LegacyDemoOrchestrator


class TestSpatialWeather(unittest.TestCase):
    def test_temperature_shock_falls_off_and_reaches_host_city(self):
        world = LegacyDemoOrchestrator()
        city = EntityEnvelope(entity_id="city_a", entity_type="city", name="City A")
        city.attach_component(Component(component_type="climate", attributes={"temperature_c": scalar_val(20.0)}))
        world.add_entity(city)
        world.add_climate_cell(ClimateCell(cell_id="cell_a", name="Cell A", x=0, y=0, host_entity_ids=["city_a"]))
        world.add_climate_cell(ClimateCell(cell_id="cell_b", name="Cell B", x=5, y=0))
        world.add_climate_cell(ClimateCell(cell_id="cell_c", name="Cell C", x=20, y=0))
        world.connect_climate_cells("cell_a", "cell_b")
        world.connect_climate_cells("cell_b", "cell_c")
        world.force_temperature_shock("heatwave", "cell_a", 1_000_000_000.0, radius=10.0)
        world.step()
        self.assertEqual(world.entity_manager.get_entity("cell_a").get_component("climate").get("temperature_c"), 1_000_000_015.0)
        self.assertGreater(world.entity_manager.get_entity("cell_b").get_component("climate").get("temperature_c"), 15.0)
        self.assertEqual(world.entity_manager.get_entity("cell_c").get_component("climate").get("temperature_c"), 15.0)

    def test_spatial_field_checkpoint_round_trip(self):
        with TemporaryDirectory() as vault:
            world = LegacyDemoOrchestrator(vault_path=vault, world_seed=1)
            world.add_climate_cell(ClimateCell(cell_id="cell_a", name="Cell A", x=0, y=0))
            world.create_checkpoint("climate")
            recovered = LegacyDemoOrchestrator(vault_path=vault, world_seed=1)
            recovered.restore_checkpoint("climate")
            self.assertIn("cell_a", recovered.weather_field.cells)


if __name__ == "__main__":
    unittest.main()

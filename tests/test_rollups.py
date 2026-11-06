from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from world_sim.core.events import SimulationEvent
from world_sim.core.state import StateStore, StateTransitionRecord
from world_sim.core.envelope import EntityManager
from world_sim.persistence.obsidian import ObsidianVaultExporter


class TestRollups(unittest.TestCase):
    def test_weekly_and_monthly_reports_cover_calendar_year(self):
        with TemporaryDirectory() as vault:
            exporter = ObsidianVaultExporter(vault)
            events = [SimulationEvent(event_id=f"e{day}", time=day, event_type="rainfall", name="Rainfall") for day in (0, 30, 364)]
            state = StateStore(EntityManager())
            state._history.append(StateTransitionRecord(
                transition_id="t1", entity_id="reservoir_g", component_type="hydrology", attribute="water_level",
                old_value=100.0, new_value=90.0, source_event_id="continuous_evaporation_0", simulation_time=0.0,
                reason="daily continuous evaporation",
            ))
            outputs = exporter.export_rollups(events, state, days=365)
            self.assertEqual(len([path for path in outputs if "Weeks" in path]), 53)
            self.assertEqual(len([path for path in outputs if "Months" in path]), 12)
            self.assertIn("rainfall", Path(vault, "Reports", "Months", "Month_01.md").read_text(encoding="utf-8"))
            self.assertIn("10.00 mcm", Path(vault, "Reports", "Months", "Month_01.md").read_text(encoding="utf-8"))
            self.assertTrue(Path(vault, "Reports", "Months", "Month_12.md").exists())


if __name__ == "__main__":
    unittest.main()

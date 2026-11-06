import unittest
from world_sim.core.events import SimulationEvent
from world_sim.engine.event_queue import EventQueue


class TestEventSafeguards(unittest.TestCase):
    def test_equivalent_pending_events_are_merged(self):
        queue = EventQueue()
        first = SimulationEvent(event_id="one", time=1.0, event_type="alert", affected_entities=["a"])
        duplicate = SimulationEvent(event_id="two", time=1.0, event_type="alert", affected_entities=["a"])
        self.assertTrue(queue.enqueue(first))
        self.assertFalse(queue.enqueue(duplicate))
        self.assertEqual(len(queue), 1)


if __name__ == "__main__":
    unittest.main()

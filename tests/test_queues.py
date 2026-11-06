import unittest
from world_sim.core.events import SimulationEvent
from world_sim.engine.event_queue import EventQueue
from world_sim.engine.dirty_queue import DirtyQueue, calculate_propagation_score


class TestQueues(unittest.TestCase):
    def test_event_queue_chronological_and_priority(self):
        eq = EventQueue()
        # Enqueue events at different times and priorities
        e1 = SimulationEvent(event_id="e1", time=5.0, event_type="routine_report")
        e2 = SimulationEvent(event_id="e2", time=2.0, event_type="market_tick")
        e3 = SimulationEvent(event_id="e3", time=2.0, event_type="emergency_shock")  # higher priority at same time

        eq.enqueue(e1, priority=1.0)
        eq.enqueue(e2, priority=1.0)
        eq.enqueue(e3, priority=5.0)

        # e3 should pop first (time 2.0, prio 5.0), then e2 (time 2.0, prio 1.0), then e1 (time 5.0)
        first = eq.pop()
        second = eq.pop()
        third = eq.pop()

        self.assertEqual(first.event_id, "e3")
        self.assertEqual(second.event_id, "e2")
        self.assertEqual(third.event_id, "e1")

    def test_dirty_queue_propagation_scoring(self):
        score = calculate_propagation_score(magnitude=2.0, relevance=1.5, connectivity=1.2, temporal_urgency=2.0)
        self.assertAlmostEqual(score, 7.2)

        dq = DirtyQueue(max_depth=3)
        # Should succeed
        res = dq.mark_dirty(entity_id="entity_1", reason="test", source_event_id="e1", propagation_depth=1, magnitude=1.0)
        self.assertTrue(res)

        # Should be rejected due to depth exceeded
        res_deep = dq.mark_dirty(entity_id="entity_2", reason="test", source_event_id="e1", propagation_depth=4, magnitude=1.0)
        self.assertFalse(res_deep)

        popped = dq.pop()
        self.assertEqual(popped.entity_id, "entity_1")


if __name__ == "__main__":
    unittest.main()

from __future__ import annotations
import heapq
from typing import Dict, List, Optional, Tuple
from world_sim.core.events import SimulationEvent


class EventQueue:
    """
    Priority queue ordered by (time, -priority, counter, event_id).
    Ensures deterministic ordering for events scheduled at the exact same simulation time.
    """
    def __init__(self) -> None:
        self._heap: List[Tuple[float, float, int, str]] = []
        self._events: Dict[str, SimulationEvent] = {}
        self._counter: int = 0

    def enqueue(self, event: SimulationEvent, priority: float = 1.0) -> bool:
        """
        Enqueues an event. Higher priority means executed earlier at the same timestamp.
        """
        if event.event_id in self._events or any(existing.equivalence_key() == event.equivalence_key() for existing in self._events.values()):
            return False
        self._counter += 1
        # Store in dict
        self._events[event.event_id] = event
        # Priority inversion for min-heap: higher priority should be popped first
        heapq.heappush(self._heap, (event.time, -priority, self._counter, event.event_id))
        return True

    def peek(self) -> Optional[SimulationEvent]:
        while self._heap:
            time, neg_prio, counter, eid = self._heap[0]
            if eid in self._events:
                return self._events[eid]
            heapq.heappop(self._heap)
        return None

    def pop(self) -> Optional[SimulationEvent]:
        while self._heap:
            time, neg_prio, counter, eid = heapq.heappop(self._heap)
            if eid in self._events:
                return self._events.pop(eid)
        return None

    def get_due_events(self, current_time: float) -> List[SimulationEvent]:
        """Pops and returns all events scheduled at or before current_time."""
        due: List[SimulationEvent] = []
        while self._heap:
            next_event = self.peek()
            if next_event and next_event.time <= current_time:
                popped = self.pop()
                if popped:
                    due.append(popped)
            else:
                break
        return due

    def is_empty(self) -> bool:
        return len(self._events) == 0

    def __len__(self) -> int:
        return len(self._events)

    def snapshot(self) -> dict:
        """Return a serializable representation of pending events and ordering."""
        pending = []
        for event_time, neg_priority, counter, event_id in self._heap:
            event = self._events.get(event_id)
            if event:
                pending.append({
                    "event": event.model_dump(mode="json"),
                    "priority": -neg_priority,
                    "counter": counter,
                    "time": event_time,
                })
        return {"counter": self._counter, "pending": pending}

    def restore(self, snapshot: dict) -> None:
        """Replace pending events from a snapshot created by :meth:`snapshot`."""
        self._heap.clear()
        self._events.clear()
        self._counter = int(snapshot.get("counter", 0))
        for item in snapshot.get("pending", []):
            event = SimulationEvent.model_validate(item["event"])
            counter = int(item["counter"])
            priority = float(item["priority"])
            self._events[event.event_id] = event
            heapq.heappush(self._heap, (event.time, -priority, counter, event.event_id))

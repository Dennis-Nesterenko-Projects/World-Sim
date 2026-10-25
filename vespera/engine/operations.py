"""Run identity, lightweight monitoring, and safe lifecycle controls."""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import List


@dataclass
class RunMetrics:
    steps: int = 0
    committed_events: int = 0
    rejected_proposals: int = 0
    max_event_queue_depth: int = 0
    max_dirty_queue_depth: int = 0
    max_propagation_depth: int = 0
    notes: List[str] = field(default_factory=list)

    def record_step(self, event_queue_depth: int, dirty_queue_depth: int, events: int) -> None:
        self.steps += 1
        self.committed_events += events
        self.max_event_queue_depth = max(self.max_event_queue_depth, event_queue_depth)
        self.max_dirty_queue_depth = max(self.max_dirty_queue_depth, dirty_queue_depth)

    def snapshot(self) -> dict:
        return self.__dict__.copy()

    def restore(self, snapshot: dict) -> None:
        for key, value in snapshot.items():
            setattr(self, key, value)

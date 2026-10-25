from __future__ import annotations
import heapq
from typing import Dict, List, Optional, Set, Tuple
from pydantic import BaseModel, Field


class DirtyItem(BaseModel):
    """
    Dirty Entity Record following Section 4 of Propagation & Time Engine Blueprint:
    entity_id, reason, source_event_id, priority, propagation_depth, impact_estimate.
    """
    entity_id: str
    reason: str
    source_event_id: str
    propagation_depth: int = 0
    impact_estimate: float = 1.0
    priority: float = 1.0


def calculate_propagation_score(
    magnitude: float = 1.0,
    relevance: float = 1.0,
    connectivity: float = 1.0,
    uncertainty: float = 1.0,
    temporal_urgency: float = 1.0
) -> float:
    """
    Section 6: priority = magnitude * relevance * connectivity * uncertainty * temporal_urgency
    """
    return magnitude * relevance * connectivity * uncertainty * temporal_urgency


class DirtyQueue:
    """
    Priority queue of entities marked for recalculation or agency review.
    Uses priority scoring and deduplicates entities already queued.
    """
    def __init__(self, max_depth: int = 8, min_impact_threshold: float = 0.05) -> None:
        self.max_depth = max_depth
        self.min_impact_threshold = min_impact_threshold
        self._heap: List[Tuple[float, int, str]] = []  # (-priority, counter, entity_id)
        self._items: Dict[str, DirtyItem] = {}
        self._counter: int = 0

    def mark_dirty(
        self,
        entity_id: str,
        reason: str,
        source_event_id: str,
        propagation_depth: int = 0,
        magnitude: float = 1.0,
        relevance: float = 1.0,
        connectivity: float = 1.0,
        temporal_urgency: float = 1.0
    ) -> bool:
        """
        Marks an entity dirty. Returns True if successfully queued,
        False if filtered out by depth, threshold, or existing higher priority.
        """
        if propagation_depth > self.max_depth:
            return False

        priority = calculate_propagation_score(
            magnitude=magnitude,
            relevance=relevance,
            connectivity=connectivity,
            temporal_urgency=temporal_urgency
        )

        if priority < self.min_impact_threshold:
            return False

        if entity_id in self._items:
            existing = self._items[entity_id]
            # If already queued with higher priority, don't overwrite with lower
            if existing.priority >= priority:
                return False
            # Otherwise update existing with higher priority
            existing.priority = priority
            existing.reason = f"{existing.reason}; {reason}"
            return True

        item = DirtyItem(
            entity_id=entity_id,
            reason=reason,
            source_event_id=source_event_id,
            propagation_depth=propagation_depth,
            impact_estimate=magnitude,
            priority=priority
        )
        self._items[entity_id] = item
        self._counter += 1
        heapq.heappush(self._heap, (-priority, self._counter, entity_id))
        return True

    def pop(self) -> Optional[DirtyItem]:
        while self._heap:
            neg_prio, counter, eid = heapq.heappop(self._heap)
            if eid in self._items:
                return self._items.pop(eid)
        return None

    def is_empty(self) -> bool:
        return len(self._items) == 0

    def __len__(self) -> int:
        return len(self._items)

    def snapshot(self) -> dict:
        """Return a serializable representation of queued recalculations."""
        return {
            "max_depth": self.max_depth,
            "min_impact_threshold": self.min_impact_threshold,
            "counter": self._counter,
            "items": [item.model_dump(mode="json") for item in self._items.values()],
        }

    def restore(self, snapshot: dict) -> None:
        """Replace the queue with the supplied serialized dirty items."""
        self.max_depth = int(snapshot.get("max_depth", self.max_depth))
        self.min_impact_threshold = float(snapshot.get("min_impact_threshold", self.min_impact_threshold))
        self._heap.clear()
        self._items.clear()
        self._counter = int(snapshot.get("counter", 0))
        for item_data in snapshot.get("items", []):
            item = DirtyItem.model_validate(item_data)
            self._items[item.entity_id] = item
            self._counter += 1
            heapq.heappush(self._heap, (-item.priority, self._counter, item.entity_id))

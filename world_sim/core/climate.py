"""Small spatial weather-field model for the World-Sim MVP."""
from __future__ import annotations

from dataclasses import dataclass, field
import math
from typing import Dict, Iterable, List

from pydantic import BaseModel, Field


class ClimateCell(BaseModel):
    cell_id: str
    name: str
    x: float
    y: float
    region_id: str | None = None
    country_id: str | None = None
    host_entity_ids: List[str] = Field(default_factory=list)


@dataclass
class SpatialWeatherField:
    """Adjacency graph plus geometric falloff for localized weather shocks."""

    cells: Dict[str, ClimateCell] = field(default_factory=dict)
    neighbors: Dict[str, set[str]] = field(default_factory=dict)

    def add_cell(self, cell: ClimateCell) -> None:
        if cell.cell_id in self.cells:
            raise ValueError(f"Climate cell '{cell.cell_id}' already exists.")
        self.cells[cell.cell_id] = cell
        self.neighbors.setdefault(cell.cell_id, set())

    def connect(self, first: str, second: str) -> None:
        if first not in self.cells or second not in self.cells:
            raise KeyError("Both climate cells must exist before connecting them.")
        self.neighbors[first].add(second)
        self.neighbors[second].add(first)

    def affected_cells(self, source_cell_id: str, radius: float) -> list[tuple[ClimateCell, float]]:
        if source_cell_id not in self.cells:
            raise KeyError(f"Climate cell '{source_cell_id}' does not exist.")
        source = self.cells[source_cell_id]
        affected = []
        for cell in self.cells.values():
            distance = math.hypot(cell.x - source.x, cell.y - source.y)
            if distance <= radius:
                falloff = max(0.0, 1.0 - distance / max(radius, 1e-9))
                affected.append((cell, falloff))
        return sorted(affected, key=lambda pair: pair[0].cell_id)

    def snapshot(self) -> dict:
        return {
            "cells": [cell.model_dump(mode="json") for cell in self.cells.values()],
            "neighbors": {key: sorted(value) for key, value in self.neighbors.items()},
        }

    def restore(self, snapshot: dict) -> None:
        self.cells.clear()
        self.neighbors.clear()
        for cell in snapshot.get("cells", []):
            self.add_cell(ClimateCell.model_validate(cell))
        for first, seconds in snapshot.get("neighbors", {}).items():
            for second in seconds:
                self.connect(first, second)

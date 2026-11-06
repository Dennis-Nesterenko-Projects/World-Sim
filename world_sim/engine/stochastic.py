"""Seeded, auditable generation of conditional exogenous events."""
from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
import random
from typing import Any, Callable, Dict, List, Optional

from world_sim.core.envelope import EntityManager
from world_sim.core.events import SimulationEvent, StateMutation, StochasticMetadata


Condition = Callable[[EntityManager, float], bool]
Probability = Callable[[EntityManager, float], float]
EffectFactory = Callable[[float], List[StateMutation]]


@dataclass(frozen=True)
class StochasticEventTemplate:
    """A conditional hazard definition evaluated once per simulation tick."""

    template_id: str
    event_type: str
    affected_entities: List[str]
    probability: float | Probability
    effect_factory: EffectFactory
    name: str = ""
    description: str = ""
    significance: float = 0.5
    condition: Optional[Condition] = None
    condition_summary: str = ""
    model_version: str = "1"
    priority: float = 1.0


@dataclass
class StochasticEventGenerator:
    """Produces reproducible hazard events from registered templates.

    A deterministic hash-derived event seed creates independent event streams
    while retaining exact replay from the world seed and evaluated tick.
    """

    world_seed: int
    templates: Dict[str, StochasticEventTemplate] = field(default_factory=dict)
    _evaluated_ticks: set[float] = field(default_factory=set, init=False)

    def register(self, template: StochasticEventTemplate) -> None:
        if template.template_id in self.templates:
            raise ValueError(f"Stochastic template '{template.template_id}' is already registered.")
        if not 0.0 <= template.significance <= 1.0:
            raise ValueError("Template significance must be between 0 and 1.")
        if isinstance(template.probability, (int, float)) and not 0.0 <= template.probability <= 1.0:
            raise ValueError("Template probability must be between 0 and 1.")
        self.templates[template.template_id] = template

    def generate(self, entity_manager: EntityManager, simulation_time: float) -> List[SimulationEvent]:
        """Generate at most one event per template for a simulation tick."""
        if simulation_time in self._evaluated_ticks:
            return []
        self._evaluated_ticks.add(simulation_time)

        events: List[SimulationEvent] = []
        for template in self.templates.values():
            if template.condition and not template.condition(entity_manager, simulation_time):
                continue

            probability = (
                template.probability(entity_manager, simulation_time)
                if callable(template.probability)
                else float(template.probability)
            )
            if not 0.0 <= probability <= 1.0:
                raise ValueError(
                    f"Probability for template '{template.template_id}' must be between 0 and 1; got {probability}."
                )

            event_seed = self._event_seed(template.template_id, simulation_time)
            rng = random.Random(event_seed)
            occurrence_draw = rng.random()
            if occurrence_draw >= probability:
                continue
            magnitude_draw = rng.random()
            conditions = {"probability": probability}
            if template.condition_summary:
                conditions["eligibility"] = template.condition_summary
            event_id = f"stochastic_{template.template_id}_{self._time_key(simulation_time)}"
            events.append(SimulationEvent(
                event_id=event_id,
                time=simulation_time,
                event_type=template.event_type,
                name=template.name or template.event_type.replace("_", " ").title(),
                description=template.description,
                source="hazard",
                affected_entities=list(template.affected_entities),
                immediate_effects=template.effect_factory(magnitude_draw),
                significance=template.significance,
                stochastic_metadata=StochasticMetadata(
                    world_seed=self.world_seed,
                    event_seed=event_seed,
                    distribution="bernoulli + uniform",
                    sampled_value=magnitude_draw,
                    model_version=template.model_version,
                    conditions=conditions,
                ),
            ))
        return events

    def _event_seed(self, template_id: str, simulation_time: float) -> int:
        raw = f"{self.world_seed}|{template_id}|{self._time_key(simulation_time)}".encode("utf-8")
        return int.from_bytes(hashlib.sha256(raw).digest()[:8], "big")

    @staticmethod
    def _time_key(simulation_time: float) -> str:
        return format(simulation_time, ".12g")

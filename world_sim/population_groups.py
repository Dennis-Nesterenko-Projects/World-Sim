"""Emergent population-group formation for World-Sim.

Principle (from Dennis, 2026-10-24): groups must NOT come from a fixed
list of templates such as a hardcoded "union" type or fixed ethnic
types. Like grand-strategy games, groups form algorithmically from
events and shared conditions, then grow, split, merge or dissolve as
conditions change.

A group here is a population aggregate, not individual people, so
membership can overlap: a workforce group can be the parent of a
subgroup while its members also remain residents of a town. Nothing
forces one label per group.

Model
-----
PopulationGroup carries: size, grievance (0-1), cohesion (0-1), and a
set of shared-condition tags. Tags are free-form context strings
such as ``quota_push``, ``layoff``, ``shortage`` or ``price_spike``,
plus context tags such as employer and town/neighbourhood. The engine
never looks up a name or type from a fixed list.

Formation rule (deterministic, documented thresholds)
------------------------------------------------------
For a parent group and a shared condition (a set of tags) on a day:
* grievance >= 0.55, cohesion >= 0.60, and candidate size >= 20,
  otherwise nothing forms;
* if those pass and no group exists for that exact
  (parent, location, tags) key, a subgroup spawns. Its name is
  GENERATED from its context -- parent name + tag phrases + location
  -- so two different conditions produce two different groups;
* while the condition stays above threshold, the subgroup grows by
  10% of the parent size per day, up to the parent size;
* on a day below threshold, it shrinks by 25% and, once it drops
  below the minimum size (or after 3 consecutive below days), it
  dissolves and is removed from the active set.

Visible effect (implemented now)
---------------------------------
An active subgroup exerts slowdown/bargaining pressure on its
employer's node: output_factor = 1 - 0.40 * share * cohesion
(floored at 0.60) and wage_demand = 1 + 0.30 * share * cohesion,
where share is subgroup size / parent size. It also carries an
influence score (cohesion * share * grievance, 0-1) recorded for
later use by management, elected officials or local institutions;
that influence path itself is NOT modelled here.

No voting system, no LLM, and no hardcoded ethnic identities are
involved. Generality is proved by test: the same code, given a
neighbourhood parent and a shortage tag, forms a community subgroup
with a different generated name from a workforce subgroup.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple


# Documented formation thresholds.
GRIEVANCE_THRESHOLD = 0.55
COHESION_MIN = 0.60
MIN_SIZE = 20.0
GROWTH_RATE = 0.10       # of parent size per day while above threshold
SHRINK_RATE = 0.75       # size multiplier per day below threshold
MAX_BELOW_DAYS = 3
SLOWDOWN = 0.40          # output loss per unit of share * cohesion
WAGE_PRESSURE = 0.30     # wage-demand rise per unit of share * cohesion
OUTPUT_FLOOR = 0.60
# Resentment (world_sim/conflict.py): a separate, long-lived stock.
# Grievance decays fast (x0.90/day); resentment decays slowly
# (x0.98/day, ~18% over 10 days vs ~65% for grievance). Resentment
# amplifies grievance: effective = grievance + 0.50 * resentment.
GRIEVANCE_DECAY = 0.90
RESENTMENT_DECAY = 0.98
RESENTMENT_AMPLIFICATION = 0.50
REFUSAL_RESENTMENT = 0.15   # resentment added per refused day
DISPLACEMENT_RESENTMENT = 0.35  # resentment added on displacement
# Displacement hardening (parent-supply build, 2026-10-27): the
# daily dynamic for a group that REMAINS displaced. Decay models
# grievance fading after its cause passes; for a displaced group
# the cause -- loss of livelihood without rehire -- is ongoing,
# so grievance is HELD (not decayed) while displaced, resentment
# grows 0.01/day (each further day without income deepens it),
# and cohesion grows 0.01/day (shared hardship binds the cohort),
# capped at 0.85 (the unified-world parent cohesion cap).
# Consequence, not a threshold change: a closure group seeded at
# grievance 0.85 / resentment 0.50 / cohesion 0.60 reaches the
# UNCHANGED try_form_insurgent minima (effective 0.85 /
# resentment 0.60 / cohesion 0.70, security.py) after 10 standing
# days. Rates are conservative against existing stock moves
# (0.05/day support drift, 15%/day radical regrowth, up to 0.12
# single-event backlash resentment). Counterweights that still
# bind: union support lowers grievance/resentment where unions
# pay (institutions.py), the response ladder suppresses formed
# groups, and the war band check gates engagements. Rehire is
# tracked in ledger counters, not per group, so a group object
# hardens while it stands in cw.displaced; that record-keeping
# limit is stated, not hidden.
HARDENING_RESENTMENT_PER_DAY = 0.01
HARDENING_COHESION_PER_DAY = 0.01
HARDENING_COHESION_CAP = 0.85


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


def _tag_phrase(tag: str) -> str:
    """Generic rendering of a condition tag; no fixed name list."""
    return tag.replace("_", " ").strip().title()


def generated_name(parent_name: str, tags: Set[str], location: str) -> str:
    phrases = ", ".join(_tag_phrase(t) for t in sorted(tags))
    name = f"{parent_name} — {phrases}" if phrases else parent_name
    return f"{name} — {location}" if location else name


@dataclass
class PopulationGroup:
    entity_id: str
    name: str
    size: float
    grievance: float = 0.0
    cohesion: float = 0.0
    tags: Set[str] = field(default_factory=set)
    location: str = ""
    employer_node_id: Optional[str] = None
    parent_ids: List[str] = field(default_factory=list)
    affiliations: List[str] = field(default_factory=list)
    is_emergent: bool = False
    formed_day: Optional[int] = None
    below_days: int = 0
    dissolved: bool = False
    influence: float = 0.0
    output_factor: float = 1.0
    wage_demand: float = 1.0
    # Resentment: long-lived stock, distinct from grievance (see
    # constants above). Status is "active" or "displaced"; displaced
    # groups persist as actors, they do not vanish.
    resentment: float = 0.0
    status: str = "active"

    def effective_grievance(self) -> float:
        """Grievance amplified by resentment, capped at 1.0."""
        return min(1.0, self.grievance + RESENTMENT_AMPLIFICATION * self.resentment)

    def decay_day(self) -> None:
        """One day of decay: grievance falls fast, resentment slowly."""
        self.grievance = round(self.grievance * GRIEVANCE_DECAY, 4)
        self.resentment = round(self.resentment * RESENTMENT_DECAY, 4)

    def harden_day(self) -> None:
        """One day of displacement hardening: grievance HELD (its
        cause -- joblessness without rehire -- persists), resentment
        +0.01 (capped 1.0), cohesion +0.01 (capped 0.85). Called by
        ConstructionWorld.step for groups standing in cw.displaced;
        it never changes size, status, or location, and never
        touches the try_form_insurgent minima."""
        self.resentment = round(
            min(1.0, self.resentment + HARDENING_RESENTMENT_PER_DAY), 4)
        self.cohesion = round(
            min(HARDENING_COHESION_CAP,
                self.cohesion + HARDENING_COHESION_PER_DAY), 4)

    def split(self, fraction: float, new_entity_id: str, new_name: str) -> "PopulationGroup":
        """Split off a fraction as a new group.

        Resentment carries proportionally: the new group's resentment
        is the same value as the parent's (it is a stock per member,
        not a pool to be divided), never reset to zero. Size splits.
        """
        fraction = max(0.0, min(1.0, fraction))
        new_size = self.size * fraction
        self.size = round(self.size - new_size, 4)
        return PopulationGroup(
            entity_id=new_entity_id, name=new_name, size=round(new_size, 4),
            grievance=self.grievance, cohesion=self.cohesion,
            tags=set(self.tags), location=self.location,
            employer_node_id=self.employer_node_id,
            parent_ids=[self.entity_id] + list(self.parent_ids),
            affiliations=list(self.affiliations),
            is_emergent=self.is_emergent, resentment=self.resentment,
            status=self.status)

    def update_effects(self, parent_size: float) -> None:
        share = (self.size / parent_size) if parent_size > 0 else 0.0
        self.influence = round(self.cohesion * share * self.grievance, 4)
        self.output_factor = round(
            max(OUTPUT_FLOOR, 1.0 - SLOWDOWN * share * self.cohesion), 4)
        self.wage_demand = round(1.0 + WAGE_PRESSURE * share * self.cohesion, 4)


class EmergentGroupEngine:
    """Deterministic formation/growth/dissolution for subgroups."""

    def __init__(self, grievance_threshold: float = GRIEVANCE_THRESHOLD,
                 cohesion_min: float = COHESION_MIN,
                 min_size: float = MIN_SIZE) -> None:
        self.grievance_threshold = grievance_threshold
        self.cohesion_min = cohesion_min
        self.min_size = min_size
        self.active: Dict[Tuple[str, str, Tuple[str, ...]], PopulationGroup] = {}
        # POPULATION TRAITS HOOK (2026-10-25, tracking-first, NOT an
        # operator dial): per-town shift of the formation threshold,
        # set by world_sim/population_traits.py before each wrapped
        # step from the previous day's trait state.  Empty (the
        # default, and the state of every existing test/world) means
        # exactly the old rule: no shift, no behaviour change.
        self.threshold_shift_by_town: Dict[str, float] = {}

    @staticmethod
    def _key(parent: PopulationGroup, tags: Set[str]) -> Tuple[str, str, Tuple[str, ...]]:
        return (parent.entity_id, parent.location, tuple(sorted(tags)))

    def evaluate(self, parent: PopulationGroup, candidate_size: float,
                 tags: Set[str], day: int) -> Optional[PopulationGroup]:
        """Evaluate one parent + condition for one day.

        Returns the formed/grown/shrinking subgroup, or None if no
        subgroup exists for this key after this day (never formed, or
        just dissolved). A dissolved group object has dissolved=True.
        """
        key = self._key(parent, tags)
        existing = self.active.get(key)
        # Formation uses EFFECTIVE grievance: resentment lowers the
        # effective bar, because grievance + 0.5*resentment can cross
        # 0.55 even when raw grievance alone would not. With
        # resentment 0 this is identical to the old rule.
        effective = parent.effective_grievance()
        # POPULATION TRAITS HOOK: shift is per parent town, bounded
        # so the threshold stays in [0.05, 0.95]; 0.0 (default) is
        # the old rule exactly.
        _shift = float(self.threshold_shift_by_town.get(parent.location, 0.0))
        _threshold = max(0.05, min(0.95, self.grievance_threshold + _shift))
        above = (effective >= _threshold
                 and parent.cohesion >= self.cohesion_min
                 and candidate_size >= self.min_size)
        if above:
            if existing is None:
                entity_id = "emergent_" + "_".join(
                    [_slug(parent.entity_id), _slug(parent.location)]
                    + [_slug(t) for t in sorted(tags)])
                affiliations = []
                if parent.employer_node_id:
                    affiliations.append(f"employed_by:{parent.employer_node_id}")
                if parent.location:
                    affiliations.append(f"resides_in:{parent.location}")
                group = PopulationGroup(
                    entity_id=entity_id,
                    name=generated_name(parent.name, tags, parent.location),
                    size=min(float(candidate_size), parent.size),
                    grievance=effective, cohesion=parent.cohesion,
                    resentment=parent.resentment,
                    tags=set(tags), location=parent.location,
                    employer_node_id=parent.employer_node_id,
                    parent_ids=[parent.entity_id],
                    affiliations=affiliations,
                    is_emergent=True, formed_day=day)
                group.update_effects(parent.size)
                self.active[key] = group
                return group
            existing.grievance = effective
            existing.resentment = parent.resentment
            existing.cohesion = parent.cohesion
            existing.below_days = 0
            existing.size = min(parent.size,
                                existing.size + max(2.0, GROWTH_RATE * parent.size))
            existing.update_effects(parent.size)
            return existing
        if existing is not None:
            existing.below_days += 1
            existing.size *= SHRINK_RATE
            if existing.size < self.min_size or existing.below_days >= MAX_BELOW_DAYS:
                existing.dissolved = True
                del self.active[key]
                return None
            existing.update_effects(parent.size)
            return existing
        return None

    def dissolve(self, group: PopulationGroup) -> None:
        """Remove a group from the active set (e.g. on displacement).

        The group object itself is returned to the caller and is NOT
        deleted: its members persist elsewhere (see conflict.py).
        """
        for key, active in list(self.active.items()):
            if active is group or active.entity_id == group.entity_id:
                active.dissolved = True
                del self.active[key]

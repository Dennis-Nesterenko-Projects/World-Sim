"""Security forces, emergent radicalisation, and abstract disruption
for World-Sim.

Fictional-world simulation only. All disruptive acts are modelled
at an abstract simulation level only -- a node output reduction
and/or a transport/inventory disruption for a day, decided by
comparing an abstract capability score with local security capacity.
No instructions, methods, or details for real-world wrongdoing are
included anywhere in this module, and no such detail is needed to
run it: an "act" is only a number (capability vs capacity) and a
simulation effect (output multiplier for that day).

Security forces are real entities, not just a score
-----------------------------------------------------
* A town police force (e.g. the iron town Police): officers / capacity,
  budget, loyalty to its town government, patrol/response capacity.
* A country military unit (e.g. a the first entry Army detachment): larger
  capacity, slower to deploy (it is only available as a response
  level, not as routine patrol), higher deployment and political
  cost, loyalty to the central government.
Effectiveness = capacity * loyalty. Routine patrol effectiveness is
a fraction of that (PATROL_FRACTION), because a force cannot be
everywhere at once; a deployed force brings more of its capacity
to bear.

Response ladder (rule-based, documented)
----------------------------------------
monitor -> patrol -> investigate -> arrest -> military deployment,
chosen from the insurgent/lone actor's abstract capability and
population support, and from how many disruptive acts have already
occurred. Deployment is NOT a free win: every level has a deployment
cost and a political cost, and heavier levels carry backlash (below).

Crackdown backlash
------------------
A heavy-handed response reduces insurgent capability/size, but
raises resentment and town grievance in proportion to the force
used and to population sympathy (here: the insurgent group's
support) for the group. A light/proportionate response has less
backlash. Loyalty falls when a force is ordered to crack down on a
high-sympathy local population, reducing its future effectiveness.

Emergent radicalisation (threshold engine style, no scripted day)
----------------------------------------------------------------
An insurgent subgroup splits from an existing emergent/displaced
group only when it crosses a HIGHER threshold than ordinary group
formation (ordinary: effective grievance >= 0.55, cohesion >= 0.60):
  effective grievance >= 0.85, resentment >= 0.60, cohesion >= 0.70,
  AND the parent conflict has reached the replacement/displacement
  stage (repeated refusal plus replacement, i.e. the parent was not
  merely refused once).
The subgroup is small (a fraction of its parent), with abstract
attributes only: size, secrecy, capability, population support.
Its name is generated from parent + location + cause tags, never
from a fixed list.

A lone actor is a single-person entity (size 1). It spawns when
grievance/resentment is extreme but cohesion is LOW (isolated
radicalisation, not group action), OR when a parent group has been
suppressed (its insurgent subgroup reduced below a viable size)
while resentment remains high. A deterministic cooldown prevents
one spawning every day. Its name is generated generically from
context (town/cause), not from a pejorative fixed label.

Abstract effects
----------------
On a day, an insurgent/lone act occurs if its abstract effective
capability beats the local security patrol effectiveness for that
day. The effect is only: the targeted node's output multiplier for
that day is reduced (insurgent: x0.75, lone actor: x0.90), recorded
as an inventory/transport disruption for that day. A security
response is then decided for the next day.
"""

from __future__ import annotations
from world_sim.neutral_gen import (
    COUNTRY_NAME,
    PRIMARY_COUNTRY_ID,
    TOWN_IRON,
)

import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set

from world_sim.population_groups import PopulationGroup, generated_name

# --- Documented thresholds -------------------------------------------
INSURGENT_EFFECTIVE_GRIEVANCE = 0.85
INSURGENT_RESENTMENT_MIN = 0.60
INSURGENT_COHESION_MIN = 0.70
INSURGENT_FRACTION = 0.25  # of parent size
INSURGENT_MIN_SIZE = 5.0

LONE_EFFECTIVE_GRIEVANCE = 0.90
LONE_RESENTMENT_MIN = 0.65
LONE_COHESION_MAX = 0.40  # isolated, not group action
LONE_SUPPRESSED_EFFECTIVE_GRIEVANCE = 0.85
LONE_SUPPRESSED_RESENTMENT_MIN = 0.60
LONE_COOLDOWN_DAYS = 5
SUPPRESSED_SIZE = 5.0  # insurgent below this is "suppressed"

PATROL_FRACTION = 0.25
INSURGENT_OUTPUT_MULTIPLIER = 0.75  # abstract disruption for a day
LONE_OUTPUT_MULTIPLIER = 0.90

# Response levels: capability reduction, resentment/town backlash
# base, loyalty-drop factor, deployment cost, political cost.
RESPONSE_LEVELS = {
    "monitor":    {"reduction": 0.02, "resentment": 0.01, "town": 0.005,
                   "loyalty_drop": 0.0, "cost": 200.0, "political": 0.01},
    "patrol":     {"reduction": 0.05, "resentment": 0.01, "town": 0.01,
                   "loyalty_drop": 0.0, "cost": 500.0, "political": 0.02},
    "investigate": {"reduction": 0.15, "resentment": 0.02, "town": 0.02,
                    "loyalty_drop": 0.01, "cost": 2000.0, "political": 0.03},
    "arrest":     {"reduction": 0.35, "resentment": 0.05, "town": 0.05,
                   "loyalty_drop": 0.03, "cost": 5000.0, "political": 0.05},
    "military":   {"reduction": 0.60, "resentment": 0.12, "town": 0.12,
                   "loyalty_drop": 0.08, "cost": 20000.0, "political": 0.15},
}


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


# ---------------------------------------------------------------- forces
@dataclass
class SecurityForce:
    entity_id: str
    name: str
    kind: str  # "police" or "military"
    location: str
    loyalty_to: str  # town government or central government
    capacity: float  # abstract strength (officers/units, simulation units)
    loyalty: float = 0.90  # 0-1, to its loyalty_to authority
    budget: float = 0.0
    deployed_level: str = "patrol"  # current deployment, if any
    deployed: bool = False
    total_cost: float = 0.0
    total_political_cost: float = 0.0

    def effectiveness(self) -> float:
        """Capacity actually usable, given loyalty/morale."""
        return round(self.capacity * max(0.0, min(1.0, self.loyalty)), 4)

    def patrol_effectiveness(self) -> float:
        """Routine patrol coverage: only a fraction of full strength."""
        return round(self.effectiveness() * PATROL_FRACTION, 4)



def make_police(location: str = TOWN_IRON) -> SecurityForce:
    return SecurityForce(
        entity_id=f"force_police_{location.lower()}",
        name=f"{location} Police", kind="police", location=location,
        loyalty_to=f"{location} town government", capacity=40.0,
        loyalty=0.90, budget=100000.0)


def make_military(location: str = COUNTRY_NAME) -> SecurityForce:
    return SecurityForce(
        entity_id=f"force_army_{location.lower()}",
        name=f"{location} Army Detachment", kind="military", location=location,
        loyalty_to=f"{location} central government", capacity=300.0,
        loyalty=0.95, budget=500000.0)


# ------------------------------------------------------- radical groups
@dataclass
class RadicalGroup:
    """Abstract radical group: insurgent subgroup or lone actor.

    Attributes are simulation abstractions only. No method detail.
    """
    entity_id: str
    name: str
    kind: str  # "insurgent" or "lone_actor"
    size: float
    secrecy: float  # 0-1
    support: float  # 0-1, population sympathy/support
    location: str
    tags: Set[str] = field(default_factory=set)
    parent_ids: List[str] = field(default_factory=list)
    formed_day: Optional[int] = None
    acts: int = 0
    suppressed: bool = False

    def capability(self) -> float:
        """Abstract capability from size and support."""
        if self.kind == "lone_actor":
            # A single actor is hard to detect: stealth-adjusted, but
            # scaled by size so that detention (size < 1) actually
            # reduces capability instead of leaving it unchanged.
            return round(self.size * 15.0 * self.secrecy, 4)
        return round(self.size * (0.4 + self.support), 4)

    def effective_capability(self) -> float:
        """Capability as it meets a patrol: secrecy helps it evade."""
        if self.kind == "lone_actor":
            return self.capability()
        return round(self.capability() * (0.5 + self.secrecy), 4)


def insurgent_support(resentment: float) -> float:
    return round(min(0.90, 0.30 + 0.50 * resentment), 4)


def replenish_radical(radical: RadicalGroup, parent_resentment: float,
                      parent_effective_grievance: float) -> None:
    """Recruitment after a crackdown, driven by backlash resentment.

    While the parent population stays above the radicalisation
    thresholds and the group is not suppressed (size >= 5), the
    group regrows by 15% per day and its support moves toward the
    support implied by the parent's resentment. This is the
    feedback loop the milestone requires: an arrest that does not
    suppress the group can leave it strong enough to act again,
    which is what escalates the ladder to a military decision.
    A suppressed group (size < 5) does not replenish this way --
    its consequence is the lone-actor route, not regrowth.
    """
    if radical.kind != "insurgent" or radical.size < SUPPRESSED_SIZE:
        return
    if (parent_effective_grievance < INSURGENT_EFFECTIVE_GRIEVANCE
            or parent_resentment < INSURGENT_RESENTMENT_MIN):
        return
    radical.size = round(radical.size * 1.15, 4)
    target = insurgent_support(parent_resentment)
    if radical.support < target:
        radical.support = round(min(target, radical.support + 0.05), 4)


def try_form_insurgent(parent: PopulationGroup, day: int,
                       conflict_reached_replacement: bool) -> Optional[RadicalGroup]:
    """Form an insurgent subgroup from a parent group, or None.

    Requires the higher thresholds in the module docstring AND that
    the parent conflict reached replacement/displacement. Never a
    scripted day: the caller passes measured parent state.
    """
    effective = parent.effective_grievance()
    if not conflict_reached_replacement:
        return None
    if effective < INSURGENT_EFFECTIVE_GRIEVANCE:
        return None
    if parent.resentment < INSURGENT_RESENTMENT_MIN:
        return None
    if parent.cohesion < INSURGENT_COHESION_MIN:
        return None
    size = max(INSURGENT_MIN_SIZE, parent.size * INSURGENT_FRACTION)
    if size < INSURGENT_MIN_SIZE:
        return None
    support = insurgent_support(parent.resentment)
    secrecy = round(min(0.95, 0.60 + 0.30 * parent.cohesion), 4)
    # Generated name, deduplicated: the parent may already contain
    # its location and some tag phrases (e.g. a displaced emergent
    # group), in which case repeating them would triple the name.
    phrases = [t.replace("_", " ").strip().title() for t in sorted(parent.tags)
               if t.replace("_", " ").strip().lower() not in parent.name.lower()]
    name = parent.name
    if phrases:
        name = f"{name} — {', '.join(phrases)}"
    if parent.location and parent.location not in name:
        name = f"{name} — {parent.location}"
    return RadicalGroup(
        entity_id="radical_" + _slug(parent.entity_id) + "_" + _slug(parent.location),
        name=name, kind="insurgent", size=round(size, 2), secrecy=secrecy,
        support=support, location=parent.location,
        tags=set(parent.tags), parent_ids=[parent.entity_id],
        formed_day=day)


def try_form_lone_actor(source: PopulationGroup, day: int,
                        last_lone_day: int, suppressed_parent: bool = False
                        ) -> Optional[RadicalGroup]:
    """Form a lone actor (size 1), or None.

    Two routes, both threshold rules:
    * isolated: extreme effective grievance, high resentment, LOW
      cohesion (not group action);
    * suppressed: a parent group was suppressed, but resentment
      remains high -- cohesion is ignored, because suppression has
      fragmented the group.
    A cooldown prevents one spawning every day.
    """
    if day - last_lone_day < LONE_COOLDOWN_DAYS:
        return None
    effective = source.effective_grievance()
    if suppressed_parent:
        if (effective < LONE_SUPPRESSED_EFFECTIVE_GRIEVANCE
                or source.resentment < LONE_SUPPRESSED_RESENTMENT_MIN):
            return None
    else:
        if (effective < LONE_EFFECTIVE_GRIEVANCE
                or source.resentment < LONE_RESENTMENT_MIN
                or source.cohesion > LONE_COHESION_MAX):
            return None
    tags = set(source.tags)
    name = f"Lone actor — {source.location}" if source.location else "Lone actor"
    if tags:
        name += f" — {', '.join(sorted(t.replace('_', ' ') for t in tags))}"
    return RadicalGroup(
        entity_id=f"radical_lone_{_slug(source.location)}_{day}",
        name=name, kind="lone_actor", size=1.0, secrecy=0.85,
        support=round(min(0.50, 0.20 + 0.30 * source.resentment), 4),
        location=source.location, tags=tags,
        parent_ids=[source.entity_id], formed_day=day)


# ------------------------------------------------------------- responses
def decide_response(radical: Optional[RadicalGroup], act_yesterday: bool,
                    acts_count: int) -> str:
    """Rule-based response level for tomorrow, from measured state."""
    if radical is None:
        return "patrol"
    cap = radical.capability()
    support = radical.support
    if radical.kind == "lone_actor":
        return "arrest" if act_yesterday else "investigate"
    if act_yesterday and acts_count >= 2:
        return "military"
    if cap >= 25.0:
        return "military"
    if act_yesterday and support >= 0.50:
        # First act with broad support: police arrest, not military yet.
        # The ladder escalates to military only on a repeat act.
        return "arrest"
    if cap >= 12.0:
        return "arrest"
    if cap >= 5.0:
        return "investigate"
    return "patrol"


def apply_response(force: SecurityForce, level: str, sympathy: float,
                   radical: Optional[RadicalGroup]) -> Dict[str, float]:
    """Apply one security response. Mutates the force (loyalty, budget,
    deployment totals) and the radical group (size/support).

    Returns the measured deltas: capability before/after, resentment
    delta and town-grievance delta for the caller to apply to the
    parent population and town, deployment cost and political cost.
    Heavy levels reduce capability more AND raise resentment/town
    grievance more than light levels, by construction (see
    RESPONSE_LEVELS).
    """
    cfg = RESPONSE_LEVELS[level]
    cap_before = radical.capability() if radical is not None else 0.0
    if radical is not None:
        radical.size = round(radical.size * (1.0 - cfg["reduction"]), 4)
        radical.support = round(radical.support * (1.0 - cfg["reduction"] * 0.5), 4)
        if radical.kind == "insurgent" and radical.size < SUPPRESSED_SIZE:
            radical.suppressed = True
    # Backlash scales with sympathy: crackdowns on a sympathetic
    # population cost more resentment and town grievance.
    sympathy_factor = 0.5 + max(0.0, min(1.0, sympathy))
    resentment_delta = round(cfg["resentment"] * sympathy_factor, 4)
    town_delta = round(cfg["town"] * sympathy_factor, 4)
    # Loyalty falls only when sympathy is material, and more for
    # heavier levels; military loyalty is less locally sensitive
    # (halved) because it answers to the central government.
    loyalty_drop = 0.0
    if sympathy > 0.30:
        loyalty_drop = cfg["loyalty_drop"] * sympathy
        if force.kind == "military":
            loyalty_drop *= 0.5
    force.loyalty = round(max(0.20, force.loyalty - loyalty_drop), 4)
    force.deployed_level = level
    force.deployed = level in ("arrest", "military")
    cost = cfg["cost"]
    force.budget = round(max(0.0, force.budget - cost), 2)
    force.total_cost = round(force.total_cost + cost, 2)
    force.total_political_cost = round(
        force.total_political_cost + cfg["political"], 4)
    cap_after = radical.capability() if radical is not None else 0.0
    return {
        "capability_before": cap_before,
        "capability_after": cap_after,
        "resentment_delta": resentment_delta,
        "town_delta": town_delta,
        "loyalty_drop": round(loyalty_drop, 4),
        "loyalty_after": force.loyalty,
        "cost": cost,
        "political_cost": cfg["political"],
    }


def act_succeeds(radical: RadicalGroup, patrol_effectiveness: float) -> bool:
    """Abstract disruption check: effective capability vs patrol."""
    return radical.effective_capability() > patrol_effectiveness


def collect_radical_act_leak(layer, radical: RadicalGroup, day: int,
                             graph) -> Optional[object]:
    """GP-F (GP20): convert one live radical-act outcome into an
    attributed DelayedSignal + one ObservationRecord on the given
    InformationGraph. The signal carries day + location + act-kind
    only (no group identity: no entity_id, name, parent_ids or
    tags — the Q6 boundary: a leak that names the group is
    detection, and detection is GP13 HELD). The belief leg rides
    observe_signal's record shape (target = sending town,
    component "signal", attribute = the signal kind, confidence
    from the GP-C provenance scale). The signal is filed on
    layer.leak_signals; the belief is written via
    graph.record_belief. Returns the signal, or None when no
    graph is attached (the caller guards that; the canonical
    runner attaches no graph, so the leak is inert there by
    construction). The observer is the sending town itself —
    the first observer of its own disruption."""
    if graph is None:
        return None
    from world_sim.agents.memory import confidence_for_provenance
    from world_sim.communication import DelayedSignal
    from world_sim.core.graphs import ObservationRecord
    kind = f"radical_act:{radical.kind}"
    value = (INSURGENT_OUTPUT_MULTIPLIER if radical.kind == "insurgent"
             else LONE_OUTPUT_MULTIPLIER)
    signal = DelayedSignal(
        day_sent=day, day_delivered=day,
        from_town=radical.location, to_town=radical.location,
        kind=kind, value=value,
        sender_actor=radical.location,
        content_id=f"leak:{day}:{radical.location}:{radical.kind}",
        provenance=f"WarLayer:{radical.location}:{day}")
    layer.leak_signals.append(signal)
    record = ObservationRecord(
        observer_id=radical.location,
        target_entity_id=signal.from_town,
        target_component="signal",
        target_attribute=signal.kind,
        believed_value=signal.value,
        confidence=confidence_for_provenance(signal.provenance),
        recorded_at=float(day),
        is_accurate=True)
    graph.record_belief(record)
    return signal

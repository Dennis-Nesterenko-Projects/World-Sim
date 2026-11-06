"""Demands, authority decisions, conflict escalation, replacement
and resentment for World-Sim.

No voting system, no LLM call, no scripted day-X outcome. Everything
below is a deterministic rule over measured state (influence, cash,
stubbornness, labour pool, training time).

Demands
-------
Generated from an emergent group's cause tags, never scripted per
group. The tag -> demand mapping is generic (any future tag falls
back to a generic "address the grievance" demand):

* ``quota_push``  -> lower the quota (cost: lost output value)
* ``shortage``    -> restore supply AND raise wages (two demands,
  because a shortage hurts both availability and pay)
* ``displaced``   -> rehire the displaced, or pay compensation
* ``layoff``      -> rehire / compensation (same family as displaced)
* ``price_spike`` -> price relief / wage indexation

Each demand item carries a cost to the authority (simulation $)
and an urgency equal to the group's influence (0-1).

Authority decision (documented rule)
--------------------------------------
An Authority has stubbornness (0-1), cash, and a labour-reputation
score (starts 1.0). Given a demand:

* refusal_cost_estimate = influence * REFUSAL_COST_SCALE
  (the value of output/sales the authority stands to lose if the
  group keeps slowing down or strikes, over the coming days).
* stubbornness discounts that estimate:
  effective_refusal_cost = refusal_cost * (1 - 0.60 * stubbornness).
  A very stubborn authority genuinely discounts the threat.
* cash constraint: a full concession is impossible if cash <
  concession cost.
* concede  if cash covers the cost AND effective_refusal_cost >=
  concession cost AND stubbornness < 0.75;
* negotiate (partial concede, 50% of cost/effect) if cash covers
  at least half the cost AND effective_refusal_cost >= half the
  cost;
* otherwise refuse.

So refusal is the documented outcome for a stubborn, cash-tight
authority facing an expensive demand from a not-yet-dominant group,
and concession is the documented outcome for a flexible authority
facing a high-influence group with a cheap demand. It is not a coin
flip and it is not "refuse on day X".

After a strike, a second decision is made (see
``decide_after_strike``): stubborn authorities (>= 0.70) attempt
replacement; others capitulate and concede.

Escalation ladder
-----------------
demand -> negotiation -> refused -> slowdown deepens -> strike ->
replacement attempt OR capitulation -> (depressed recovery OR
resolved). A refused high-influence group gets WORSE before it gets
better: on refusal, an extra slowdown multiplier (0.85) applies; on
strike, output for that node is multiplied by 0.05 (near zero) for
at least one day. The tracker, not the run script, owns the stage.

Replacement (NOT a free win)
----------------------------
* Needed = the size of the displaced group. Hired = min(needed,
  labour pool for that role, adjusted by reputation: hiring is
  harder after a previous replacement, see LabourPool).
* Cost: HIRING_COST per hire + TRAINING_COST per hire.
* Training lag and productivity, by role (documented factors):
  labourers recover faster than technicians:
    labourers:   day 0: 0.40, day 1: 0.60, day 2: 0.80, day 3+: 0.95
    technicians: day 0: 0.30, day 1: 0.50, day 2: 0.70, day 3: 0.85,
                 day 4+: 0.95
  Effective workers on a day = hired * training_factor(role, days).
  If the pool is insufficient, hired < needed, positions stay vacant
  and output stays depressed even after training completes.
* Reputation damage: labour_reputation falls by 0.30 after a
  replacement attempt (floored at 0.20). Future hiring capacity is
  multiplied by reputation, so a second replacement is harder.

Displaced pops and resentment (see population_groups.py)
---------------------------------------------------------
Displaced workers are NOT deleted. They become a PopulationGroup
with status="displaced", income lost (no wage in this model; a
benefit is NOT modelled -- stated honestly), tags including
"displaced" plus their former employer, linked to their town.
They can later be rehired, seek work elsewhere, or form a new
emergent group through the existing threshold engine (their
effective grievance is amplified by resentment, so the bar is
lower for them).

Resentment is a separate stock from grievance:
grievance decays x0.90/day, resentment x0.98/day; resentment rises
+0.15 per refused day and +0.35 on displacement; effective
grievance = grievance + 0.50 * resentment. When a group splits,
resentment carries at the same value (see PopulationGroup.split).

Spillover:
* solidarity bump for other workforce groups at the same node:
  0.15 * resentment;
* town spillover: min(0.30, displaced/reference * resentment * 0.50),
  where reference is the local employed population considered
  (documented in the caller, e.g. the chain's the iron town workforce).

Political spillover is recorded as SCORES ONLY in this milestone:
town_council_pressure and faction_pressure derived from influence
and resentment. Full official/HOA behaviour is NOT modelled here.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional

from world_sim.population_groups import (
    DISPLACEMENT_RESENTMENT, REFUSAL_RESENTMENT, PopulationGroup,
)

# Decision-rule parameters (documented, tunable in one place).
REFUSAL_COST_SCALE = 20000.0  # $ of threatened output/sales per unit influence
STUBBORNNESS_DISCOUNT = 0.60
CONCEDE_STUBBORNNESS_CAP = 0.75
REPLACE_STUBBORNNESS_MIN = 0.70
HIRING_COST = 300.0   # $ per hire
TRAINING_COST = 150.0  # $ per hire (one-off, in this model)
REPUTATION_DAMAGE = 0.30
REPUTATION_FLOOR = 0.20
REFUSED_SLOWDOWN = 0.85  # extra output multiplier while refused
STRIKE_MULTIPLIER = 0.05  # output multiplier while striking

# Training productivity by role, by days since hire.
TRAINING_RAMPS = {
    "labourers": [0.40, 0.60, 0.80, 0.95],
    "technicians": [0.30, 0.50, 0.70, 0.85, 0.95],
    "management": [0.50, 0.70, 0.85, 0.95],
}


def training_factor(role: str, days_since_hire: int) -> float:
    """Productivity of a replacement on a given day after hiring."""
    ramp = TRAINING_RAMPS.get(role, TRAINING_RAMPS["labourers"])
    if days_since_hire < 0:
        return 0.0
    if days_since_hire >= len(ramp):
        return ramp[-1]
    return ramp[days_since_hire]


# ---------------------------------------------------------------- demands
@dataclass
class DemandItem:
    kind: str
    description: str
    cost: float  # $ to the authority
    urgency: float  # = group influence, 0-1


# Generic tag -> (demand kind, description template, cost formula).
# Cost formulas take (group_size, influence) and return $.
# These are generic families, not per-group scripts.
def _quota_cost(size: float, influence: float) -> float:
    return 11.0 * 80.0 * 14.0  # 11 fewer lanterns/day x $80 x 14 days


def _supply_cost(size: float, influence: float) -> float:
    return 2000.0


def _wage_cost(size: float, influence: float) -> float:
    return size * 10.0 * 0.25 * 14.0  # 25% wage rise, 14 days, $10/day base


def _rehire_cost(size: float, influence: float) -> float:
    return size * (HIRING_COST + TRAINING_COST)


def _compensation_cost(size: float, influence: float) -> float:
    return size * 200.0


TAG_DEMANDS = {
    "quota_push": [("lower_quota", "Lower the daily production quota", _quota_cost)],
    "shortage": [
        ("restore_supply", "Restore supply of the scarce input", _supply_cost),
        ("raise_wages", "Raise wages to offset shortage hardship", _wage_cost),
    ],
    "displaced": [
        ("rehire", "Rehire the displaced workers", _rehire_cost),
        ("compensation", "Pay compensation to the displaced workers", _compensation_cost),
    ],
    "layoff": [
        ("rehire", "Rehire the laid-off workers", _rehire_cost),
        ("compensation", "Pay compensation to the laid-off workers", _compensation_cost),
    ],
    "price_spike": [("price_relief", "Provide price relief / wage indexation", _wage_cost)],
}


@dataclass
class Demand:
    group_id: str
    group_name: str
    tags: List[str]
    items: List[DemandItem] = field(default_factory=list)
    influence: float = 0.0

    @property
    def total_cost(self) -> float:
        return sum(item.cost for item in self.items)


def generate_demands(group: PopulationGroup, influence: Optional[float] = None) -> Demand:
    """Generate demands from a group's tags. Different tags ->
    different demands; unknown tags get a generic demand."""
    inf = group.influence if influence is None else influence
    items: List[DemandItem] = []
    seen = set()
    for tag in sorted(group.tags):
        for kind, desc, cost_fn in TAG_DEMANDS.get(tag, []):
            if kind in seen:
                continue
            seen.add(kind)
            items.append(DemandItem(kind, desc, round(cost_fn(group.size, inf), 2), round(inf, 4)))
    if not items:
        items.append(DemandItem(
            "address_grievance", "Address the group's grievance",
            round(group.size * 50.0, 2), round(inf, 4)))
    return Demand(group_id=group.entity_id, group_name=group.name,
                  tags=sorted(group.tags), items=items, influence=round(inf, 4))


# ---------------------------------------------------------------- authority
@dataclass
class Authority:
    entity_id: str
    name: str
    stubbornness: float  # 0-1
    cash: float
    labour_reputation: float = 1.0

    def decide(self, demand: Demand) -> "Decision":
        """Rule-based decision; see module docstring for the rule."""
        refusal_cost = demand.influence * REFUSAL_COST_SCALE
        effective_refusal = refusal_cost * (1.0 - STUBBORNNESS_DISCOUNT * self.stubbornness)
        cost = demand.total_cost
        if (self.cash >= cost and effective_refusal >= cost
                and self.stubbornness < CONCEDE_STUBBORNNESS_CAP):
            action, reason = "concede", (
                f"effective refusal cost ${effective_refusal:,.0f} >= demand cost "
                f"${cost:,.0f}, cash ${self.cash:,.0f} covers it, stubbornness "
                f"{self.stubbornness:.2f} below cap {CONCEDE_STUBBORNNESS_CAP}")
        elif (self.cash >= 0.5 * cost and effective_refusal >= 0.5 * cost):
            action, reason = "negotiate", (
                f"partial concession: effective refusal cost ${effective_refusal:,.0f} "
                f"covers at least half of demand cost ${cost:,.0f}")
        else:
            action, reason = "refuse", (
                f"effective refusal cost ${effective_refusal:,.0f} < demand cost "
                f"${cost:,.0f} after stubbornness discount "
                f"(stubbornness {self.stubbornness:.2f}), or cash ${self.cash:,.0f} "
                f"does not cover it")
        return Decision(action=action, reason=reason, demand=demand,
                        refusal_cost_estimate=round(refusal_cost, 2),
                        effective_refusal_cost=round(effective_refusal, 2))

    def decide_after_strike(self, demand: Demand) -> "Decision":
        """After a strike: stubborn authorities try replacement."""
        if self.stubbornness >= REPLACE_STUBBORNNESS_MIN:
            return Decision(action="replace",
                            reason=(f"stubbornness {self.stubbornness:.2f} >= "
                                    f"{REPLACE_STUBBORNNESS_MIN} after strike; "
                                    f"attempting replacement instead of capitulating"),
                            demand=demand)
        return Decision(action="concede",
                        reason=(f"stubbornness {self.stubbornness:.2f} below "
                                f"replacement threshold; capitulating after strike"),
                        demand=demand)


@dataclass
class Decision:
    action: str  # concede | negotiate | refuse | replace | none
    reason: str
    demand: Optional[Demand] = None
    refusal_cost_estimate: float = 0.0
    effective_refusal_cost: float = 0.0


# ---------------------------------------------------------------- escalation
@dataclass
class ConflictState:
    group_id: str
    group_name: str
    stage: str = "demand"  # demand, negotiation, refused, strike, replacement, resolved
    days_in_stage: int = 0
    refusal_days: int = 0
    strike_days: int = 0
    decision: Optional[Decision] = None
    demand: Optional[Demand] = None

    def output_multiplier(self) -> float:
        """Extra output multiplier from escalation, on top of the
        group's own slowdown factor."""
        if self.stage == "strike":
            return STRIKE_MULTIPLIER
        if self.stage == "refused":
            return REFUSED_SLOWDOWN
        return 1.0

    def advance(self, decision: Optional[Decision], group: PopulationGroup) -> str:
        """Advance one day given today's decision (or None to let the
        current stage run on). Returns the new stage. Refusal adds
        resentment; concession reduces grievance."""
        if decision is not None:
            self.decision = decision
            if decision.action == "concede":
                self.stage = "resolved"
                group.grievance = max(0.0, group.grievance - 0.30)
                group.resentment = max(0.0, group.resentment - 0.05)
                return self.stage
            if decision.action == "negotiate":
                self.stage = "negotiation"
                group.grievance = max(0.0, group.grievance - 0.15)
                self.days_in_stage = 0
                return self.stage
            if decision.action == "refuse":
                self.stage = "refused"
                self.refusal_days += 1
                self.days_in_stage = 0
                group.resentment = min(1.0, group.resentment + REFUSAL_RESENTMENT)
                group.grievance = min(1.0, group.grievance + 0.05)
                return self.stage
            if decision.action == "replace":
                self.stage = "replacement"
                self.days_in_stage = 0
                return self.stage
        # No new decision: let refusal escalate to strike after two
        # further days in the refused stage (so a demand refused on
        # day N strikes on day N+2 if nothing changes). Each day the
        # refusal stands, resentment rises again.
        self.days_in_stage += 1
        if self.stage == "refused":
            group.resentment = min(1.0, group.resentment + REFUSAL_RESENTMENT)
            if self.days_in_stage >= 2:
                self.stage = "strike"
                self.strike_days += 1
                self.days_in_stage = 0
        elif self.stage == "strike":
            self.strike_days += 1
        return self.stage


# ---------------------------------------------------------------- replacement
@dataclass
class LabourPool:
    """Available workers by role. This is the town labour pool the
    authority can draw replacements from; it is NOT infinite."""
    labourers: float = 0.0
    technicians: float = 0.0
    management: float = 0.0

    def available(self, role: str, reputation: float = 1.0) -> float:
        """Hiring capacity for a role, scaled by labour reputation:
        after a replacement attempt, future hiring is harder."""
        base = {"labourers": self.labourers, "technicians": self.technicians,
                "management": self.management}.get(role, 0.0)
        return max(0.0, base * max(REPUTATION_FLOOR, reputation))


@dataclass
class ReplacementResult:
    needed: float
    hired: float
    vacant: float
    hiring_cost: float
    training_cost: float
    total_cost: float
    reputation_before: float
    reputation_after: float
    role: str = "labourers"


def attempt_replacement(authority: Authority, pool: LabourPool,
                        needed: float, role: str = "labourers") -> ReplacementResult:
    """Attempt replacement. Hired is capped by the pool (scaled by
    reputation); the rest stays vacant. Reputation falls."""
    available = pool.available(role, authority.labour_reputation)
    hired = min(float(needed), available)
    # Draw down the underlying pool by the hired amount (unscaled).
    if role == "labourers":
        pool.labourers = max(0.0, pool.labourers - hired)
    elif role == "technicians":
        pool.technicians = max(0.0, pool.technicians - hired)
    elif role == "management":
        pool.management = max(0.0, pool.management - hired)
    before = authority.labour_reputation
    after = max(REPUTATION_FLOOR, before - REPUTATION_DAMAGE)
    authority.labour_reputation = after
    hiring = hired * HIRING_COST
    training = hired * TRAINING_COST
    return ReplacementResult(
        needed=float(needed), hired=float(hired),
        vacant=float(needed - hired), hiring_cost=hiring,
        training_cost=training, total_cost=hiring + training,
        reputation_before=before, reputation_after=after, role=role)


def make_displaced_group(original: PopulationGroup, size: float,
                         resentment_bump: float = DISPLACEMENT_RESENTMENT) -> PopulationGroup:
    """Build the displaced group that persists after replacement.

    Size is the displaced count; resentment is the original group's
    resentment PLUS the displacement bump (capped at 1.0); grievance
    starts high (0.85). No wage/benefit is modelled -- the displaced
    have lost their income, stated honestly."""
    base = original.entity_id
    for prefix in ("emergent_", "pop_"):
        if base.startswith(prefix):
            base = base[len(prefix):]
            break
    if base.startswith("pop_"):
        base = base[len("pop_"):]
    return PopulationGroup(
        entity_id="pop_displaced_" + base,
        name=f"Displaced {original.name}",
        size=float(size), grievance=0.85, cohesion=original.cohesion,
        tags={"displaced"} | set(original.tags),
        location=original.location, employer_node_id=None,
        parent_ids=[original.entity_id],
        affiliations=[f"resides_in:{original.location}",
                      f"former_employer:{original.employer_node_id}"],
        is_emergent=False,
        resentment=round(min(1.0, original.resentment + resentment_bump), 4),
        status="displaced")


# ---------------------------------------------------------------- spillover
def solidarity_bump(resentment: float) -> float:
    """Grievance bump for other workforce groups at the same node."""
    return round(0.15 * resentment, 4)


def town_spillover(displaced_size: float, reference_size: float,
                   resentment: float) -> float:
    """Town grievance bump from displaced workers, capped at 0.30."""
    if reference_size <= 0:
        return 0.0
    return round(min(0.30, (displaced_size / reference_size) * resentment * 0.50), 4)


def political_spillover(group: PopulationGroup) -> Dict[str, float]:
    """Recorded scores ONLY (not modelled official/HOA behaviour):
    pressure on the town council and on factions, from influence
    and resentment."""
    return {
        "town_council_pressure": round(group.influence, 4),
        "faction_pressure": round(min(1.0, group.influence * (0.5 + group.resentment)), 4),
        "management_pressure": round(group.influence, 4),
    }

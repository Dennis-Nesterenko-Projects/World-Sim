"""Emergent world generation for World-Sim.

Principle (from Dennis, 2026-10-24): as emergent as possible, minimal
predetermined things, and everything must have its logical conclusion
(causal closure, no orphan decorative entities).

Predetermined inputs ONLY:
  * geography / resource cells per town (iron, coal, timber, grain,
    herbs, fibre, plus energy and water supply per town),
  * starting town populations,
  * human needs (per-capita demand for final goods),
  * physical transform possibilities -- capability primitives, like
    physics, NOT facility counts (e.g. iron + coal can become metal,
    grain can become food, metal can become tools),
  * documented thresholds / rules (demand, margin, labour, transport,
    faction, academia stages).

NOT predetermined: how many plants, farms, shops or universities
there will be; where they are; what factions exist or what they are
called; when academia appears. All of those emerge from conditions.

How a day works (EmergentWorld.step):
  1. Resource allocation / starvation: total demand for each raw
     resource is compared with total country supply. Enterprises
     whose allocation falls below 50% for 3 consecutive days close,
     and their workers become displaced (not deleted).
  2. Intermediate formation first (metal, lumber), from downstream
     demand measured yesterday / today, then final-goods formation
     from town population needs minus local supply.
  3. An enterprise forms ONLY when: unmet demand > threshold,
     its input has a supplier (local resource, another town's
     resource, or an upstream enterprise; external import only if
     import_enabled=True), labour is available in its town, energy
     and water capacity remain, and projected margin > 0. The
     causal reason is logged for every formation.
  4. Fission: a metal or lumber enterprise whose output feeds two
     distinct downstream goods, both still unmet, splits into two
     specialised enterprises (workforce conserved, original closed
     by split, not by displacement).
  5. Factions: workforce grouped by (sector, town). When workforce
     and influence cross thresholds, a faction forms with a name
     generated from sector + town + cause, and demands derived
     from its cause. No pre-named faction list exists anywhere.
  6. Academia, staged, never placed at day 0: tutoring ->
     school -> college -> university, each stage only when wealth,
     enterprise count, workforce, skilled demand and research
     problems cross documented thresholds. Departments are
     generated from research problems (unmet goods), research
     groups form around funded problems, graduates get a recorded
     destination, and funded Engineering research (after a lag)
     raises tools productivity by a documented factor. Other
     departments' research, if unused, loses funding -- a recorded
     funding consequence, not a silent orphan.
  7. Wealth accumulates from enterprise margins; town grievance
     follows unmet food / overall demand.

Causal closure (validate): every enterprise must have an input
supplier, an output buyer (town market for final goods, downstream
enterprises for intermediates), workforce drawn from a town whose
labour pool is not exceeded, and a transport link (local or
inter-town). Every graduate must have a recorded destination.
Every research group must either have an applied effect or a
recorded funding consequence. Every faction must have a
constituency with size > 0 and share > 0. If closure fails for a
candidate, it is NOT created as decoration: either the missing
link is created first, or the enterprise is not created, and the
block is logged.

No voting system, no LLM call, no hardcoded ethnic / union /
faction names. Enterprise and faction names are generated from
place + input/output or sector + town + cause.
"""

from __future__ import annotations

import random
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple

from world_sim.population_groups import PopulationGroup

# ---------------------------------------------------------------- primitives
# Human needs: final good -> (per-capita demand per day, price $,
# sector label derived from the good itself).
NEEDS: Dict[str, Tuple[float, float, str]] = {
    "food": (0.10, 6.0, "Food"),
    "fuel": (0.03, 5.0, "Energy"),
    "medicine": (0.005, 18.0, "Health"),
    "cloth": (0.01, 14.0, "Textiles"),
    "furniture": (0.005, 16.0, "Furniture"),
    "tools": (0.01, 25.0, "Tools"),
    "housing_material": (0.02, 16.0, "Construction"),
}
# Capability primitives: output -> (inputs {item: qty}, price $, sector).
# Raw items are resources; intermediate items are themselves outputs.
TRANSFORMS: Dict[str, Tuple[Dict[str, float], float, str]] = {
    "food": ({"grain": 1.0}, 6.0, "Food"),
    "fuel": ({"coal": 1.0}, 5.0, "Energy"),
    "medicine": ({"herbs": 1.0}, 18.0, "Health"),
    "cloth": ({"fibre": 1.0}, 14.0, "Textiles"),
    "furniture": ({"lumber": 1.0}, 16.0, "Furniture"),
    "metal": ({"iron_ore": 1.0, "coal": 1.0}, 8.0, "Metal"),
    "lumber": ({"timber": 1.0}, 7.0, "Timber"),
    "tools": ({"metal": 1.0}, 25.0, "Tools"),
    "housing_material": ({"lumber": 1.0, "metal": 0.5}, 16.0, "Construction"),
}
INTERMEDIATES = {"metal", "lumber"}
FINAL_GOODS = [g for g in NEEDS]
# Raw resource prices ($ per unit).
RESOURCE_PRICES: Dict[str, float] = {
    "iron_ore": 2.0, "coal": 1.0, "timber": 1.0, "grain": 1.0,
    "herbs": 3.0, "fibre": 2.0,
}
WAGE_PER_DAY = 2.0  # $ per worker per day; workers == capacity, so $2/unit.
# Documented formation thresholds.
UNMET_THRESHOLD = 10.0
LABOUR_SHARE = 0.45  # fraction of town population available as workforce
ENERGY_PER_UNIT = 0.5
WATER_PER_UNIT = 0.3
STARVED_RATIO = 0.5
STARVED_DAYS_TO_CLOSE = 3
# Faction thresholds.
FACTION_WORKFORCE_MIN = 150.0
FACTION_INFLUENCE_MIN = 0.15
# Academia stage thresholds (wealth $; see advance_academia).
ACADEMIA_THRESHOLDS = {
    1: {"enterprises": 15, "workforce": 300, "wealth": 5000.0},
    2: {"wealth": 15000.0, "stage_age": 3},
    3: {"wealth": 30000.0, "stage_age": 3, "skilled_demand": 100.0},
    4: {"wealth": 50000.0, "stage_age": 3, "problems": 2},
}
# Research: output per day = funding/1000 * RESEARCH_RATE; applied
# after RESEARCH_LAG days once output >= RESEARCH_APPLY_AT.
RESEARCH_RATE = 0.5
RESEARCH_LAG = 3
RESEARCH_APPLY_AT = 10.0
RESEARCH_FUNDING_FALL_AGE = 8
TOOLS_PRODUCTIVITY_BOOST = 1.10
# Problem (unmet good) -> department field. This is problem-driven:
# a department exists only if its problem exists at emergence time.
PROBLEM_FIELDS: Dict[str, str] = {
    "food": "Agronomy",
    "medicine": "Medicine",
    "tools": "Engineering",
    "housing_material": "Engineering",
    "fuel": "Energy",
    "cloth": "Textiles",
    "furniture": "Design",
}


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


def _title(text: str) -> str:
    return text.replace("_", " ").strip().title()


# ---------------------------------------------------------------- entities
@dataclass
class Town:
    name: str
    population: float
    resources: Dict[str, float] = field(default_factory=dict)  # per-day supply
    energy_supply: float = 500.0
    water_supply: float = 500.0
    # Step 6 (R6-1): Earth-mode cell attachment. None means
    # unattached (every the first entry town): cell_for_town maps such
    # towns to NO Earth cell. Set only by procedural placement
    # (world_sim/town_gates.py, provenance "rule"); never hand-set.
    lat: Optional[float] = None
    lon: Optional[float] = None


@dataclass
class Enterprise:
    entity_id: str
    name: str
    town: str
    output: str
    inputs: Dict[str, float]
    capacity: float
    workforce: float
    price: float
    margin: float
    sector: str
    suppliers: Dict[str, str] = field(default_factory=dict)  # input -> supplier desc
    transport: str = ""
    age: int = 0
    starved_days: int = 0
    split_done: bool = False
    parent_id: Optional[str] = None
    productivity_factor: float = 1.0
    formed_day: int = 0
    formed_reason: str = ""

    @property
    def effective_capacity(self) -> float:
        return self.capacity * self.productivity_factor


@dataclass
class Faction:
    entity_id: str
    name: str
    sector: str
    town: str
    cause: str
    tags: Set[str]
    constituency_size: float
    share: float  # constituency / town labour pool
    influence: float
    demands: List[str]
    formed_day: int


@dataclass
class Department:
    entity_id: str
    name: str
    field: str
    problem: str
    university_id: str
    students: float
    faculty: float


@dataclass
class ResearchGroup:
    entity_id: str
    name: str
    department_id: str
    field: str
    problem: str
    funding: float
    output: float = 0.0
    age: int = 0
    applied: bool = False
    funding_consequence: Optional[str] = None


@dataclass
class AcademiaState:
    stage: int = 0  # 0 none, 1 tutoring, 2 school, 3 college, 4 university
    stage_age: int = 0
    town: str = ""
    university_id: str = ""
    students: float = 0.0
    faculty: float = 0.0
    departments: List[Department] = field(default_factory=list)
    research_groups: List[ResearchGroup] = field(default_factory=list)
    graduates_total: float = 0.0
    graduate_destinations: Dict[str, float] = field(default_factory=dict)
    graduates_skilled_placed: float = 0.0

    @property
    def stage_name(self) -> str:
        return ["none", "tutoring", "school", "college", "university"][self.stage]


@dataclass
class LogEntry:
    day: int
    kind: str  # formation, split, closure, faction, academia, research, resource_event, blocked
    name: str
    reason: str
    entity_id: str = ""
    town: str = ""


@dataclass
class ValidationReport:
    passed: bool
    checks: List[str] = field(default_factory=list)
    gaps: List[str] = field(default_factory=list)


# ---------------------------------------------------------------- world
class EmergentWorld:
    """One country, several towns, starting only from primitives."""

    def __init__(self, towns: List[Town], seed: int = 20261024,
                 distances: Optional[Dict[Tuple[str, str], float]] = None,
                 import_enabled: bool = False):
        self.towns: Dict[str, Town] = {t.name: t for t in towns}
        self.seed = seed
        self.rng = random.Random(seed)
        self.distances = distances or {}
        self.import_enabled = import_enabled
        self.enterprises: Dict[str, Enterprise] = {}
        self.factions: List[Faction] = []
        self.displaced: List[PopulationGroup] = []
        self.academia = AcademiaState()
        self.timeline: List[LogEntry] = []
        self.wealth: float = 0.0
        self.day: int = 0
        self._counters: Dict[Tuple[str, str], int] = {}
        self._blocked_log: List[str] = []

    # -- helpers ------------------------------------------------------
    def distance(self, a: str, b: str) -> float:
        if a == b:
            return 0.0
        return self.distances.get((a, b), self.distances.get((b, a), 1.0))

    def town_workforce(self, town: str) -> float:
        return sum(e.workforce for e in self.enterprises.values() if e.town == town)

    def total_workforce(self) -> float:
        return sum(e.workforce for e in self.enterprises.values())

    def local_supply(self, town: str, good: str) -> float:
        return sum(e.effective_capacity for e in self.enterprises.values()
                   if e.town == town and e.output == good)

    def country_supply(self, good: str) -> float:
        return sum(e.effective_capacity for e in self.enterprises.values()
                   if e.output == good)

    def final_demand(self, town: str, good: str) -> float:
        per_capita, _, _ = NEEDS[good]
        return self.towns[town].population * per_capita

    def intermediate_demand(self, good: str, town: Optional[str] = None) -> float:
        """Demand for an intermediate from downstream enterprises."""
        total = 0.0
        for e in self.enterprises.values():
            if town is not None and e.town != town:
                continue
            if good in e.inputs:
                total += e.effective_capacity * e.inputs[good]
        return total

    def projected_intermediate_demand(self, good: str, town: Optional[str] = None) -> float:
        """Projected demand for an intermediate from population needs
        for its downstream final goods. This breaks the chicken-and-
        egg deadlock: downstream enterprises cannot form without an
        intermediate supplier, and intermediate suppliers cannot
        form on existing downstream demand alone (there is none yet).
        Projected demand is therefore derived from human needs, not
        from enterprises that already exist."""
        total = 0.0
        towns = [town] if town else list(self.towns)
        for downstream, (inputs, _price, _sector) in TRANSFORMS.items():
            if good not in inputs or downstream not in NEEDS:
                continue
            for t in towns:
                total += self.final_demand(t, downstream) * inputs[good]
        return total

    def town_grievance(self, town: str) -> float:
        """Grievance from unmet needs, mainly food."""
        food_demand = self.final_demand(town, "food")
        food_unmet = max(0.0, food_demand - self.local_supply(town, "food"))
        food_share = (food_unmet / food_demand) if food_demand else 0.0
        displaced = sum(g.size for g in self.displaced if g.location == town)
        disp_share = displaced / max(1.0, self.towns[town].population)
        return round(min(1.0, food_share * 0.5 + disp_share * 0.3 + 0.1), 4)

    def research_problems(self) -> List[str]:
        """Goods with large unmet demand, country-wide."""
        problems = []
        for good in NEEDS:
            demand = sum(self.final_demand(t, good) for t in self.towns)
            supply = self.country_supply(good)
            unmet = demand - supply
            threshold = 100.0 if good in ("food", "fuel") else 50.0
            if unmet > threshold:
                problems.append(good)
        return problems

    # -- suppliers / margin -------------------------------------------
    def find_supplier(self, input_item: str, town: str) -> Optional[Tuple[str, float]]:
        """Return (supplier description, transport cost per unit)."""
        if input_item in RESOURCE_PRICES:
            # Local resource first, then nearest other town with supply.
            candidates = []
            for tname, t in self.towns.items():
                if t.resources.get(input_item, 0.0) > 0:
                    candidates.append((self.distance(town, tname), tname))
            if candidates:
                candidates.sort()
                dist, src = candidates[0]
                cost = 0.2 if dist == 0 else 0.2 + dist * 0.4
                return (f"resource:{src}:{input_item}", round(cost, 2))
            if self.import_enabled:
                return ("external_market:" + input_item, 2.0)
            return None
        # Intermediate: an upstream enterprise with spare capacity.
        best = None
        for e in self.enterprises.values():
            if e.output != input_item:
                continue
            demand = self.intermediate_demand(input_item)
            supply = self.country_supply(input_item)
            # Spare capacity exists if supply already exceeds demand,
            # or if this enterprise itself is the marginal supplier.
            if supply > 0:
                dist = self.distance(town, e.town)
                cost = 0.2 if dist == 0 else 0.2 + dist * 0.4
                cand = (dist, e.entity_id)
                if best is None or cand < best[0]:
                    best = (cand, f"enterprise:{e.entity_id}", round(cost, 2))
        if best is not None:
            return (best[1], best[2])
        return None

    def _resource_demand(self, resource: str) -> float:
        total = 0.0
        for e in self.enterprises.values():
            if resource in e.inputs:
                total += e.effective_capacity * e.inputs[resource]
        return total

    def _resource_supply(self, resource: str) -> float:
        return sum(t.resources.get(resource, 0.0) for t in self.towns.values())

    def _margin(self, output: str, suppliers: Dict[str, Tuple[str, float]],
                town: Optional[str] = None) -> float:
        inputs, price, _ = TRANSFORMS[output]
        cost = 0.0
        transport = 0.0
        for item, qty in inputs.items():
            if item in RESOURCE_PRICES:
                cost += qty * RESOURCE_PRICES[item]
            else:
                cost += qty * TRANSFORMS[item][1]
            transport += qty * suppliers[item][1]
        # Wage backbone, limited scope: EmergentWorld is a standalone
        # primitive world, NOT in the live chain (the live chain's
        # construction world is ConstructionWorld), and it has no
        # cw to publish onto.  It therefore reads a published wage
        # only if a wrapper attaches one (wage_blended_by_town, or
        # wage_published_mean); with nothing attached it keeps the
        # flat $2.00.  No live-chain figure moves through this path.
        wage = WAGE_PER_DAY
        blended = getattr(self, "wage_blended_by_town", None)
        if isinstance(blended, dict) and blended:
            if town and town in blended:
                wage = float(blended[town])
            else:
                wage = sum(float(v) for v in blended.values()) / len(blended)
        else:
            mean = getattr(self, "wage_published_mean", None)
            if mean is not None:
                wage = float(mean)
        return round(price - cost - wage - transport, 2)

    # -- formation ------------------------------------------------------
    def _capacity_for(self, unmet: float) -> float:
        # Small workshops: the same resource base then supports
        # many more enterprises (target 100+), rather than a few
        # large plants hitting the resource cap at ~60-90 enterprises.
        if unmet > 150:
            base = 25.0
        elif unmet > 50:
            base = 15.0
        else:
            base = 8.0
        return float(max(6.0, base + self.rng.choice([-2, 0, 2])))

    def try_form(self, town: str, output: str, reason_kind: str) -> Optional[Enterprise]:
        """Form one enterprise if every causal check passes."""
        inputs, price, sector = TRANSFORMS[output]
        # Input suppliers must exist first (closure, not decoration).
        suppliers: Dict[str, Tuple[str, float]] = {}
        for item in inputs:
            found = self.find_supplier(item, town)
            if found is None:
                self._blocked_log.append(
                    f"day {self.day}: {output} in {town} blocked: no supplier for {item}")
                return None
            suppliers[item] = found
        # Unmet demand for this output.
        if output in NEEDS:
            unmet = self.final_demand(town, output) - self.local_supply(town, output)
        else:
            # Intermediates: projected demand from population needs
            # for downstream finals, minus local supply. Existing
            # downstream demand is included in the projection's
            # underlying needs, so this does not wait for downstream
            # enterprises to exist first.
            unmet = (self.projected_intermediate_demand(output, town)
                     - self.local_supply(town, output))
        if unmet <= UNMET_THRESHOLD:
            return None
        capacity = self._capacity_for(unmet)
        workforce = capacity
        # Labour pool.
        t = self.towns[town]
        if self.town_workforce(town) + workforce > t.population * LABOUR_SHARE:
            self._blocked_log.append(
                f"day {self.day}: {output} in {town} blocked: labour pool exhausted")
            return None
        # Energy / water capacity in town.
        energy_used = sum(e.capacity for e in self.enterprises.values() if e.town == town) * ENERGY_PER_UNIT
        water_used = sum(e.capacity for e in self.enterprises.values() if e.town == town) * WATER_PER_UNIT
        if energy_used + capacity * ENERGY_PER_UNIT > t.energy_supply:
            self._blocked_log.append(
                f"day {self.day}: {output} in {town} blocked: energy capacity")
            return None
        if water_used + capacity * WATER_PER_UNIT > t.water_supply:
            self._blocked_log.append(
                f"day {self.day}: {output} in {town} blocked: water capacity")
            return None
        # Raw-resource availability, country-wide.
        for item, qty in inputs.items():
            if item in RESOURCE_PRICES:
                if (self._resource_demand(item) + capacity * qty
                        > self._resource_supply(item)):
                    self._blocked_log.append(
                        f"day {self.day}: {output} in {town} blocked: {item} supply exhausted")
                    return None
        margin = self._margin(output, suppliers, town)
        if margin <= 0:
            self._blocked_log.append(
                f"day {self.day}: {output} in {town} blocked: margin {margin} <= 0")
            return None
        # Intermediate supply remaining (for downstream inputs).
        for item, qty in inputs.items():
            if item in INTERMEDIATES:
                remaining = self.country_supply(item) - self.intermediate_demand(item)
                if remaining < capacity * qty * 0.5:
                    self._blocked_log.append(
                        f"day {self.day}: {output} in {town} blocked: {item} supply remaining {remaining:.0f}")
                    return None
        key = (town, output)
        n = self._counters.get(key, 0) + 1
        self._counters[key] = n
        input_phrase = "+".join(_title(i) for i in inputs)
        name = f"{town} {input_phrase}-to-{_title(output)} Works #{n}"
        eid = f"ent_{_slug(town)}_{_slug(output)}_{n}"
        transport_parts = []
        for item, (sup, cost) in suppliers.items():
            transport_parts.append(f"{item} via {sup} (${cost}/unit)")
        ent = Enterprise(
            entity_id=eid, name=name, town=town, output=output,
            inputs=dict(inputs), capacity=capacity, workforce=workforce,
            price=price, margin=margin, sector=sector,
            suppliers={k: v[0] for k, v in suppliers.items()},
            transport="; ".join(transport_parts),
            formed_day=self.day,
            formed_reason=reason_kind)
        self.enterprises[eid] = ent
        reason = (f"unmet {output} demand {unmet:.0f} in {town}, inputs "
                  f"{', '.join(f'{k} from {v[0]}' for k, v in suppliers.items())}, "
                  f"labour {workforce:.0f} available, margin ${margin:.2f}/unit")
        self.timeline.append(LogEntry(self.day, "formation", name, reason, eid, town))
        return ent

    def close_enterprise(self, ent: Enterprise, reason: str) -> PopulationGroup:
        """Close an enterprise; workers become displaced, not deleted."""
        del self.enterprises[ent.entity_id]
        displaced = PopulationGroup(
            entity_id=f"pop_displaced_{ent.entity_id}",
            name=f"Displaced {ent.name}",
            size=float(ent.workforce), grievance=0.85, cohesion=0.6,
            tags={"displaced", _slug(ent.sector), _slug(ent.output)},
            location=ent.town, employer_node_id=None,
            parent_ids=[ent.entity_id],
            affiliations=[f"resides_in:{ent.town}", f"former_employer:{ent.entity_id}"],
            resentment=0.5, status="displaced")
        self.displaced.append(displaced)
        self.timeline.append(LogEntry(
            self.day, "closure", ent.name,
            reason + f"; {ent.workforce:.0f} workers displaced in {ent.town}, not deleted",
            ent.entity_id, ent.town))
        return displaced

    def _allocation_and_closures(self) -> None:
        """Starve enterprises whose raw inputs are over-subscribed."""
        ratios: Dict[str, float] = {}
        for resource in RESOURCE_PRICES:
            demand = self._resource_demand(resource)
            supply = self._resource_supply(resource)
            ratios[resource] = 1.0 if demand <= 0 else min(1.0, supply / demand)
        for ent in list(self.enterprises.values()):
            direct = [r for r in ent.inputs if r in RESOURCE_PRICES]
            if not direct:
                continue
            ratio = min(ratios[r] for r in direct)
            if ratio < STARVED_RATIO:
                ent.starved_days += 1
                if ent.starved_days >= STARVED_DAYS_TO_CLOSE:
                    self.close_enterprise(
                        ent, f"input-starved: allocation {ratio:.2f} < {STARVED_RATIO} "
                             f"for {STARVED_DAYS_TO_CLOSE} days")
            else:
                ent.starved_days = 0

    def _check_splits(self) -> None:
        """Fission: a metal/lumber enterprise feeding two distinct
        downstream goods, both still unmet, splits into two
        specialised enterprises. Workforce is conserved."""
        downstream = {
            "metal": ["tools", "housing_material"],
            "lumber": ["housing_material", "furniture"],
        }
        for ent in list(self.enterprises.values()):
            if ent.output not in downstream or ent.split_done:
                continue
            if ent.capacity < 20 or ent.age < 3:
                continue
            goods = downstream[ent.output]
            unmets = []
            for g in goods:
                demand = sum(self.final_demand(t, g) for t in self.towns)
                # For tools/housing/furniture, country demand vs supply.
                unmets.append(demand - self.country_supply(g))
            if all(u > 50 for u in unmets):
                half = ent.capacity / 2.0
                del self.enterprises[ent.entity_id]
                for i, g in enumerate(goods):
                    key = (ent.town, ent.output)
                    n = self._counters.get(key, 0) + 1
                    self._counters[key] = n
                    name = (f"{ent.town} {_title(ent.output)} Works #{n} "
                            f"— for {_title(g)}")
                    eid = f"ent_{_slug(ent.town)}_{_slug(ent.output)}_{n}_split{i}"
                    child = Enterprise(
                        entity_id=eid, name=name, town=ent.town,
                        output=ent.output, inputs=dict(ent.inputs),
                        capacity=half, workforce=half, price=ent.price,
                        margin=ent.margin, sector=ent.sector,
                        suppliers=dict(ent.suppliers), transport=ent.transport,
                        age=0, split_done=True, parent_id=ent.entity_id,
                        formed_day=self.day,
                        formed_reason=f"split from {ent.name}: downstream {g} unmet")
                    self.enterprises[eid] = child
                self.timeline.append(LogEntry(
                    self.day, "split", ent.name,
                    f"split into two specialised {ent.output} enterprises for "
                    f"{goods[0]} and {goods[1]} (both unmet > 50); workforce conserved",
                    ent.entity_id, ent.town))

    # -- factions -------------------------------------------------------
    def check_factions(self) -> None:
        """Group workforce by (sector, town); form a faction when
        workforce and influence cross thresholds. Name is generated
        from sector + town + cause; no fixed faction list."""
        groups: Dict[Tuple[str, str], float] = {}
        for e in self.enterprises.values():
            groups[(e.sector, e.town)] = groups.get((e.sector, e.town), 0.0) + e.workforce
        existing = {(f.sector, f.town, f.cause) for f in self.factions}
        for (sector, town), workforce in sorted(groups.items()):
            if workforce < FACTION_WORKFORCE_MIN:
                continue
            t = self.towns[town]
            grievance = self.town_grievance(town)
            # Sector unmet share drives the cause.
            sector_goods = [o for o, (_, _, s) in TRANSFORMS.items() if s == sector]
            unmet_share = 0.0
            for g in sector_goods:
                if g in NEEDS:
                    d = self.final_demand(town, g)
                    if d:
                        unmet_share = max(unmet_share, max(0.0, d - self.local_supply(town, g)) / d)
            cause = "Shortage" if unmet_share > 0.4 else "Wage Pressure"
            influence = round(grievance * min(1.0, workforce / 400.0), 4)
            if influence < FACTION_INFLUENCE_MIN:
                continue
            key = (sector, town, cause)
            if key in existing:
                continue
            share = round(workforce / max(1.0, t.population * LABOUR_SHARE), 4)
            name = f"{sector} — {town} — {cause}"
            eid = f"faction_{_slug(sector)}_{_slug(town)}_{_slug(cause)}"
            demands = (["Secure supply of scarce goods"] if cause == "Shortage"
                      else ["Raise wages", "Improve working conditions"])
            fac = Faction(entity_id=eid, name=name, sector=sector, town=town,
                          cause=cause, tags={_slug(sector), _slug(town), _slug(cause)},
                          constituency_size=workforce, share=share,
                          influence=influence, demands=demands, formed_day=self.day)
            self.factions.append(fac)
            self.timeline.append(LogEntry(
                self.day, "faction", name,
                f"constituency {workforce:.0f} {sector} workers in {town} "
                f"(share {share:.2f} of labour pool), grievance {grievance:.2f}, "
                f"influence {influence:.2f}; demands: {', '.join(demands)}",
                eid, town))

    # -- academia ---------------------------------------------------------
    def _skilled_demand(self) -> float:
        return max(0.0, self.total_workforce() * 0.3 - self.academia.graduates_skilled_placed)

    def advance_academia(self) -> None:
        """Stage progression, each stage only on its thresholds."""
        a = self.academia
        a.stage_age += 1
        largest = max(self.towns.values(), key=lambda t: t.population)
        if a.stage == 0:
            th = ACADEMIA_THRESHOLDS[1]
            if (len(self.enterprises) >= th["enterprises"]
                    and self.total_workforce() >= th["workforce"]
                    and self.wealth >= th["wealth"]):
                a.stage, a.stage_age, a.town = 1, 0, largest.name
                self.timeline.append(LogEntry(
                    self.day, "academia", f"{largest.name} Tutoring Groups",
                    f"stage 1 tutoring: enterprises {len(self.enterprises)} >= 15, "
                    f"workforce {self.total_workforce():.0f} >= 300, wealth ${self.wealth:,.0f} >= $5,000",
                    "academia_stage1", largest.name))
        elif a.stage == 1:
            th = ACADEMIA_THRESHOLDS[2]
            if a.stage_age >= th["stage_age"] and self.wealth >= th["wealth"] and largest.population >= 5000:
                a.stage, a.stage_age = 2, 0
                a.students, a.faculty = 100.0, 10.0
                self.timeline.append(LogEntry(
                    self.day, "academia", f"{a.town} School",
                    f"stage 2 school: stage age >= 3 days, wealth ${self.wealth:,.0f} >= $15,000, "
                    f"largest town {largest.population:.0f} >= 5,000",
                    "academia_stage2", a.town))
        elif a.stage == 2:
            th = ACADEMIA_THRESHOLDS[3]
            if (a.stage_age >= th["stage_age"] and self.wealth >= th["wealth"]
                    and self._skilled_demand() >= th["skilled_demand"]):
                a.stage, a.stage_age = 3, 0
                a.students, a.faculty = 300.0, 30.0
                self.timeline.append(LogEntry(
                    self.day, "academia", f"{a.town} College",
                    f"stage 3 college: skilled demand {self._skilled_demand():.0f} >= 100, "
                    f"wealth ${self.wealth:,.0f} >= $30,000",
                    "academia_stage3", a.town))
        elif a.stage == 3:
            th = ACADEMIA_THRESHOLDS[4]
            problems = self.research_problems()
            if a.stage_age >= th["stage_age"] and self.wealth >= th["wealth"] and len(problems) >= th["problems"]:
                self._found_university(problems)
        # Graduates / research only once a university exists.
        if a.stage == 4:
            self._graduates_and_research()

    def _found_university(self, problems: List[str]) -> None:
        a = self.academia
        a.stage, a.stage_age = 4, 0
        a.university_id = f"uni_{_slug(a.town)}"
        a.students, a.faculty = 600.0, 60.0
        fields: Dict[str, str] = {}
        for prob in problems:
            fields[PROBLEM_FIELDS.get(prob, _title(prob))] = prob
        if not fields:
            fields["General Studies"] = "knowledge"
        per_student = a.students / max(1, len(fields))
        per_faculty = a.faculty / max(1, len(fields))
        a.departments = []
        a.research_groups = []
        for field_name, prob in sorted(fields.items()):
            dep = Department(
                entity_id=f"dept_{_slug(a.town)}_{_slug(field_name)}",
                name=f"{field_name} Department", field=field_name, problem=prob,
                university_id=a.university_id, students=per_student, faculty=per_faculty)
            a.departments.append(dep)
            a.research_groups.append(ResearchGroup(
                entity_id=f"research_{_slug(a.town)}_{_slug(field_name)}",
                name=f"{field_name} Research Group", department_id=dep.entity_id,
                field=field_name, problem=prob, funding=5000.0))
        self.timeline.append(LogEntry(
            self.day, "academia", f"{a.town} University",
            f"stage 4 university: wealth ${self.wealth:,.0f} >= $50,000, "
            f"research problems {problems} -> departments "
            f"{', '.join(d.name for d in a.departments)}",
            a.university_id, a.town))

    def _graduates_and_research(self) -> None:
        a = self.academia
        # Graduates: 20/day at 600 students, destinations recorded.
        grads = max(5.0, a.students / 30.0)
        skilled = self._skilled_demand()
        to_skilled = min(grads, skilled) if skilled > 0 else 0.0
        remaining = grads - to_skilled
        to_study = remaining * 0.5
        to_unemployed = remaining - to_study
        a.graduates_total += grads
        a.graduates_skilled_placed += to_skilled
        for dest, n in (("skilled_workforce", to_skilled),
                        ("further_study", to_study),
                        ("unemployed", to_unemployed)):
            a.graduate_destinations[dest] = a.graduate_destinations.get(dest, 0.0) + n
        # Research: output grows, Engineering applies to tools after lag.
        for rg in a.research_groups:
            rg.age += 1
            rg.output += rg.funding / 1000.0 * RESEARCH_RATE
            if (not rg.applied and rg.age >= RESEARCH_LAG
                    and rg.output >= RESEARCH_APPLY_AT):
                if rg.field == "Engineering":
                    rg.applied = True
                    for e in self.enterprises.values():
                        if e.output == "tools":
                            e.productivity_factor *= TOOLS_PRODUCTIVITY_BOOST
                    self.timeline.append(LogEntry(
                        self.day, "research", rg.name,
                        f"funded research applied after {RESEARCH_LAG}-day lag: "
                        f"tools productivity x{TOOLS_PRODUCTIVITY_BOOST} (output {rg.output:.1f})",
                        rg.entity_id, a.town))
                elif rg.age >= RESEARCH_FUNDING_FALL_AGE and rg.funding_consequence is None:
                    rg.funding *= 0.9
                    rg.funding_consequence = (
                        f"funding fell 10% to ${rg.funding:,.0f} after {rg.age} days "
                        f"without an applied effect")
                    self.timeline.append(LogEntry(
                        self.day, "research", rg.name, rg.funding_consequence,
                        rg.entity_id, a.town))

    # -- one day ------------------------------------------------------------
    def step(self) -> None:
        self.day += 1
        for e in self.enterprises.values():
            e.age += 1
        self._allocation_and_closures()
        # Intermediates first (from existing downstream demand), then finals.
        for town in sorted(self.towns):
            for output in ("metal", "lumber"):
                self.try_form(town, output, "intermediate demand from downstream enterprises")
        for town in sorted(self.towns):
            for good in FINAL_GOODS:
                self.try_form(town, good, "population need minus local supply")
        self._check_splits()
        self.check_factions()
        # Wealth: daily profit from all enterprises.
        self.wealth += sum(e.capacity * e.margin for e in self.enterprises.values())
        self.advance_academia()
        # Decay displaced resentment slowly (population_groups rule).
        for g in self.displaced:
            g.decay_day()

    def run(self, days: int) -> "EmergentWorld":
        for _ in range(days):
            self.step()
        return self

    # -- closure validation ---------------------------------------------------
    def validate(self) -> ValidationReport:
        checks: List[str] = []
        gaps: List[str] = []
        for ent in self.enterprises.values():
            for item in ent.inputs:
                sup = ent.suppliers.get(item)
                if not sup:
                    gaps.append(f"{ent.entity_id} ({ent.name}): no supplier for {item}")
                else:
                    checks.append(f"{ent.entity_id}: {item} via {sup}")
            if ent.output in NEEDS:
                demand = self.final_demand(ent.town, ent.output)
                if demand <= 0:
                    gaps.append(f"{ent.entity_id}: final good {ent.output} has no town market")
            else:
                buyers = [e for e in self.enterprises.values() if ent.output in e.inputs]
                if not buyers:
                    gaps.append(f"{ent.entity_id}: intermediate {ent.output} has no downstream buyer")
            if not ent.transport:
                gaps.append(f"{ent.entity_id}: no transport link recorded")
        for town, t in self.towns.items():
            wf = self.town_workforce(town)
            if wf > t.population * LABOUR_SHARE + 1e-9:
                gaps.append(f"{town}: workforce {wf:.0f} exceeds labour pool {t.population * LABOUR_SHARE:.0f}")
            energy = sum(e.capacity for e in self.enterprises.values() if e.town == town) * ENERGY_PER_UNIT
            water = sum(e.capacity for e in self.enterprises.values() if e.town == town) * WATER_PER_UNIT
            if energy > t.energy_supply + 1e-9:
                gaps.append(f"{town}: energy demand {energy:.0f} > supply {t.energy_supply:.0f}")
            if water > t.water_supply + 1e-9:
                gaps.append(f"{town}: water demand {water:.0f} > supply {t.water_supply:.0f}")
        a = self.academia
        dest_sum = sum(a.graduate_destinations.values())
        if abs(dest_sum - a.graduates_total) > 1e-6:
            gaps.append(f"graduates: destinations sum {dest_sum:.0f} != total {a.graduates_total:.0f}")
        for rg in a.research_groups:
            if not rg.applied and rg.age >= RESEARCH_FUNDING_FALL_AGE and not rg.funding_consequence:
                gaps.append(f"research {rg.entity_id}: no applied effect and no funding consequence")
        for fac in self.factions:
            if fac.constituency_size <= 0 or fac.share <= 0:
                gaps.append(f"faction {fac.entity_id}: empty constituency")
        # No orphans: every enterprise / faction / department has a town or parent.
        for fac in self.factions:
            if not fac.town:
                gaps.append(f"faction {fac.entity_id}: no town link")
        for dep in a.departments:
            if not dep.university_id:
                gaps.append(f"department {dep.entity_id}: no university link")
        checks.append(f"enterprises: {len(self.enterprises)}")
        checks.append(f"factions: {len(self.factions)}")
        checks.append(f"academia stage: {a.stage_name}")
        checks.append(f"graduates: {a.graduates_total:.0f} with destinations {a.graduate_destinations}")
        return ValidationReport(passed=len(gaps) == 0, checks=checks, gaps=gaps)

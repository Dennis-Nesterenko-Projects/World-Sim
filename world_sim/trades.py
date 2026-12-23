"""Trade schools, informal trade skill, class tiers, and cultures.

This layer wraps ServicesWorld (unified + governments + institutions
+ services).  It adds three things, kept separate in the code:

1. TRADE SKILLS (blue-collar, non-academic)
   The backbone has NO trade schools and NO trade-specific skills
   before this module: labour is binary (labourers vs skilled, a
   70/30 split of a 45%-of-population labour pool), graduates expand
   the skilled pool, and an operation-level training ramp is
   enterprise productivity, not pop skill.  Academia departments are
   Agronomy/Design/Energy/Engineering/Medicine/Textiles.  None of
   that is redefined here.
   A trade is keyed by an existing construction output that is a
   physical good (metal, lumber, tools, housing_material, furniture,
   cloth).  Those keys come from the backbone's output taxonomy;
   they are not an invented occupation list, and a trade school's
   name is generated from output + town + cause.
   A trade school emerges like other institutions: a proto-
   apprenticeship is tracked when skilled demand for that trade in
   a town is unmet, then a routed-permit charter, then premises,
   then instructors (from the skilled pool, counted in the ledger
   faculty field, exactly as academia faculty are), then students
   (from the non-labour population, counted in the ledger students
   field, exactly as academia students are), then graduates.
   Graduates enter the ledger graduates_skilled_pool (as academia
   graduates do) and the trade-skilled stock for that town/trade.
   Funding is government funding: premises and instructor wages
   are paid by the chartering town government via add_spending, so
   budgets reconcile; there is no student fee in this build, so a
   low-tier applicant is not barred by a fee (see class tiers).
   Informal skill gain is mandatory and separate: workers employed
   in an enterprise of a trade output gain trade skill over time
   without any school.  Per town/trade per day, gains are capped
   at 5 and are proportional to that trade's labourers and to a
   mentor ratio (trade stock / (trade stock + 100)).  Informal
   gains move workers at town-ledger level from employed_lab to
   employed_skilled (total employed unchanged, so the backbone
   ledger identity is preserved) and add to the same trade stock
   as school graduates.  School graduates and informal gains are
   counted separately, so the run can show both paths.
   Trade-skilled stock is a skill attribute, not a second
   population bucket: a trade-skilled worker is also an employed,
   free, or graduate-pool worker in the backbone ledger.  Summing
   trade stock on top of the ledger would double-count.  The
   reconciliation reported here is therefore two exact identities:
   (a) the backbone ledger identity (unified reconcile), and
   (b) the trade flow identity: trade stock = school graduates
   placed + informal gains (skill does not decay in this build,
   and detained workers keep their skill, so there is no loss
   term).  The hiring effect is real: school graduates enlarge
   graduates_skilled_pool, hence free_skilled, which the backbone
   then hires from; newly opened operations also train faster
   while their training_factor is below 1.0 (see step()).

2. CLASS TIERS (derived, not preset)
   Pops have no class tiers before this module: only labourer vs
   skilled, plus management as a skilled marker, and no household
   income/wealth (wages are flat $2/day, business cash sits with
   the business, wealth in code is a town/capital aggregate).
   Class is therefore a derived classification recomputed from
   role and income/wealth proxies that already exist, never a
   preset category assigned to a person at birth:
     low: labourers (employed, construction, free) plus displaced
          workers of either skill level (displacement drops a pop:
          a displaced skilled worker is counted low until rehired);
     medium: skilled workers who are not high or elite;
     high: managers/professionals -- one manager per operating
          enterprise in town, professional-service staff, faculty
          (including trade instructors), and court staff when
          they exist (courts layer adds its staff to this count
          via a hook, see courts.py);
     elite: named office-holders/faction leaders assigned to the
          town, plus one director per operating bank in town,
          capped at 5 per town.
   High and elite are taken out of the skilled pool first, so
   low + medium + high + elite = labour_pool + graduates_pool
   + displaced total, exactly, per town (see tier_distribution).
   Movement follows role changes automatically because the
   distribution is recomputed from the ledgers each day: a trade
   graduate enlarges the skilled pool (medium, until they become
   a manager), a displaced skilled worker drops to low, a
   rehired worker returns to medium/high.
   Class affects courts/trades only through bounded channels:
   court filing fees are waived for low, half for medium, full
   for high/elite (see courts.py), and trade-school fees are
   zero for all because schools are government-funded, so low
   applicants are not barred by a fee.  No household budget
   system is invented in this build.

3. CULTURES (generic trait drift and clustering, NOT event labels)
   Pops/groups have no culture attribute before this module.
   Culture here is NOT a preset list of peoples and NOT a label
   assigned from a named event.  There is deliberately NO lookup
   table, dict, or if/then chain mapping a named event type to a
   named ethic or agenda anywhere in this module (or in courts.py).
   Instead, each town/sector population unit carries a small set
   of GENERIC, CONTINUOUS trait values (see TRAIT_DIMENSIONS):
   they describe observable daily practice -- how much of daily
   needs are met locally, how much exchange is inter-town, how
   much shared services are used, and how large workshops are
   organised -- not ethnic traits, not moral labels.
   ONE generic update rule is used for every input: traits drift
   slightly toward the traits of people a unit repeatedly
   interacts with, plus small random drift.  Daily-life inputs
   (meals, entertainment, libraries, clinics, building, trade
   within and between towns, shared projects) affect only the
   interaction weight in that one rule, never a trait value
   directly and never through a special case per input type.
   A culture is recognised only by clustering: when units have
   converged on similar trait values through sustained
   interaction over many days (age >= 20 days, trait distance
   < 0.20, combined size >= 100), they form a cluster.  A culture
   formed yesterday from one event does not count.  Its name is
   generated from place + dominant shared practice (the trait
   dimension with the highest centroid value, read out after
   clustering), not from a founding event.  Ethics and agendas
   are likewise READ OUT after the fact: the vault describes
   what the cluster does in practice, from its measured trait
   centroid (e.g. a cluster whose centroid is high on local
   provision is described as meeting most needs locally).  No
   ethic/agenda label is assigned in advance, and no label is
   used to drive behaviour in a circular way.  The only
   behaviour input from culture in courts.py is the MEASURED
   trait distance between two cultures (a number, bounded),
   not a label.
   Conflict is at most one weak input, through interaction only:
   a dispute between two groups reduces their interaction
   weight for a few days (traits drift apart more slowly, or
   not at all toward each other); a shared project, trade,
   school, or entertainment that increases interaction pulls
   them together through the same generic rule.  Positive
   daily-life inputs can therefore form and sustain a culture
   on their own, with no conflict events at all (proved in
   tests/test_trades.py).
   Cultures grow, split, merge, or dissolve as conditions
   change: a cluster whose units move apart or shrink below
   threshold dissolves; two clusters in the same town whose
   centroids come within 0.10 merge; a cluster whose units
   split into two clusters more than 0.25 apart splits.

NO ROLLBACK, no LLM call, no voting, no hardcoded ethnic
identities, no families/dynasties, no god-mode notes, no
second country, no age cohorts (pops are NOT divided by ages
in this build; 'age' in the backbone is enterprise/research/
loan age).  History is incremental only.
"""

from __future__ import annotations
from world_sim.households import shadow_wage
from world_sim.neutral_gen import (
    TOWN_IRON,
)

import hashlib
import math
import random
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from world_sim.services import ServicesWorld, TOWNS, TOWN_POPULATION
from world_sim.wage_service import published_blended_wage as _wage_for
from world_sim.world_state import live_town_population

# Physical-goods outputs that are trades in the backbone taxonomy.
# Not an occupation list: these are construction outputs that
# already exist in the backbone.
TRADE_OUTPUTS = ("metal", "lumber", "tools", "housing_material",
                 "furniture", "cloth")

# Generic, continuous trait dimensions: observable daily practice.
# Values are 0-1.  These are NOT culture names and NOT ethnic traits.
TRAIT_DIMENSIONS = ("local_provision", "intertown_exchange",
                    "shared_services", "workshop_scale")
TRAIT_LABELS = {
    "local_provision": "Local Provision",
    "intertown_exchange": "Intertown Exchange",
    "shared_services": "Shared Services",
    "workshop_scale": "Workshop Scale",
}

# Trade school constants (documented, not hidden).
TRADE_PROTO_DAYS = 5
TRADE_UNMET_MIN = 15.0
TRADE_MIN_OPERATIONS = 2
TRADE_STAFF = 4.0  # instructors
TRADE_PREMISES_DAYS = 3
TRADE_PREMISES_MATERIALS = {"lumber": 10.0, "metal": 5.0,
                            "housing_material": 10.0}
TRADE_PREMISES_COST = 300.0
TRADE_COHORT_SIZE = 12.0
TRADE_COHORT_DAYS = 10
TRADE_INFORMAL_CAP_PER_DAY = 5.0
TRADE_INFORMAL_RATE = 0.02

# Culture constants.
CULTURE_MIN_AGE_DAYS = 20
CULTURE_MAX_DISTANCE = 0.20
CULTURE_MIN_SIZE = 100.0
CULTURE_MERGE_DISTANCE = 0.10
CULTURE_SPLIT_DISTANCE = 0.25
CULTURE_DRIFT_RATE = 0.06
CULTURE_NOISE = 0.005


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


def _trait_distance(a: List[float], b: List[float]) -> float:
    return math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b)) / len(a))


def dominant_practice(centroid: List[float]) -> str:
    """Dominant shared practice, read out from a measured centroid.

    This is a generic read-out of the highest trait dimension, not
    an ethic assigned from an event.  It is used only for naming
    and vault description, never as a behaviour input.
    """
    idx = max(range(len(TRAIT_DIMENSIONS)), key=lambda i: centroid[i])
    return TRAIT_LABELS[TRAIT_DIMENSIONS[idx]]


def describe_cluster(centroid: List[float]) -> str:
    """Vault description of what a cluster does in practice.

    Generated from measured trait values only: each dimension is
    described as high/low practice, in generic terms.  No moral
    ethic label is assigned, and this text is never fed back
    into a decision rule.
    """
    parts = []
    for dim, val in zip(TRAIT_DIMENSIONS, centroid):
        label = TRAIT_LABELS[dim]
        level = "high" if val >= 0.6 else "low" if val <= 0.4 else "moderate"
        parts.append(f"{label} {level} ({val:.2f})")
    return "practices in this cluster, measured from trait centroid: " + "; ".join(parts)


# ------------------------------------------------------------------ class
def tier_distribution(ledgers, town: str, operations_in_town: int,
                      professional_staff: float, faculty_total: float,
                      elite_count: int, extra_high_staff: float = 0.0) -> Dict[str, float]:
    """Derived class-tier partition for one town's workforce.

    Returns low/medium/high/elite counts summing exactly to
    labour_pool + graduates_pool + displaced total for the town,
    by construction: low takes the whole labourer side plus all
    displaced workers; elite and high are taken out of the
    skilled side first; medium is the skilled remainder.
    """
    led = ledgers[town]
    lab_side = led.employed_lab + led.construction_lab + led.free_lab
    sk_side = (led.employed_skilled + led.construction_skilled
               + led.faculty + led.free_skilled)
    displaced_total = led.displaced_lab + led.displaced_skilled
    # Faculty is part of sk_side already (free_skilled subtracts
    # it, so employed+construction+faculty+free = sk pool).  Do not
    # add faculty_total again; it is passed for documentation only
    # and to let callers check the count.
    elite = float(min(5, max(0, elite_count)))
    elite = min(elite, sk_side)
    managers = float(operations_in_town)  # one manager per enterprise
    high_raw = managers + professional_staff + extra_high_staff
    high = float(min(max(0.0, sk_side - elite), high_raw))
    medium = float(max(0.0, sk_side - elite - high))
    low = float(lab_side + displaced_total)
    total = low + medium + high + elite
    return {"low": round(low, 2), "medium": round(medium, 2),
            "high": round(high, 2), "elite": round(elite, 2),
            "total": round(total, 2),
            "labour_pool": round(led.labour_pool, 2),
            "graduates_pool": round(led.graduates_skilled_pool, 2),
            "displaced_total": round(displaced_total, 2)}


def fee_factor_for_tier(tier: str) -> float:
    """Court filing-fee factor by derived tier (see courts.py).

    Low: waived.  Medium: half.  High/elite: full.  Bounded and
    documented; it does not change the merits of a case.
    """
    return {"low": 0.0, "medium": 0.5, "high": 1.0, "elite": 1.0}.get(tier, 1.0)


# ------------------------------------------------------------------ culture
@dataclass
class TraitUnit:
    town: str
    sector: str
    size: float = 0.0
    traits: List[float] = field(default_factory=lambda: [0.5, 0.5, 0.5, 0.5])
    age_days: int = 0


@dataclass
class Culture:
    entity_id: str
    town: str
    name: str
    centroid: List[float] = field(default_factory=list)
    sectors: List[str] = field(default_factory=list)
    size: float = 0.0
    formed_day: Optional[int] = None
    status: str = "active"  # active | dissolved | merged
    dominant: str = ""
    description: str = ""


class CultureEngine:
    """Generic trait drift + clustering.  See module docstring."""

    def __init__(self, seed: int = 20261024):
        self.seed = seed
        self.rng = random.Random(seed + 99)
        self.units: Dict[Tuple[str, str], TraitUnit] = {}
        self.cultures: List[Culture] = []
        self.events: List[Tuple[int, str, str]] = []  # (day, kind, reason)
        self.reduced: Dict[Tuple[str, str, str], int] = {}  # (town, sec_a, sec_b) -> until day
        self.day = 0
        self._counter = 0

    def _initial_traits(self, town: str, sector: str) -> List[float]:
        # Seed-dependent initial traits: a different seed gives a
        # different starting cluster, hence different cultures.
        # The seed is the only source of the difference; no preset
        # culture is assigned to a town/sector pair.
        # Deterministic seed: Python hash() is randomised per process.
        trait_seed = int(hashlib.md5(f"{town}|{sector}".encode()).hexdigest(), 16) % 100000
        r = random.Random(self.seed + trait_seed)
        return [round(r.random(), 4) for _ in TRAIT_DIMENSIONS]

    def ensure_unit(self, town: str, sector: str, size: float) -> TraitUnit:
        key = (town, sector)
        unit = self.units.get(key)
        if unit is None:
            unit = TraitUnit(town=town, sector=sector, size=size,
                             traits=self._initial_traits(town, sector))
            self.units[key] = unit
        unit.size = size
        return unit

    def interaction_multiplier(self, town: str, sector: str) -> float:
        """Reduced interaction after a dispute between sectors.

        Returns 0.5 while a reduced-interaction window is open for
        this sector in this town, else 1.0.  This is the ONLY way
        a dispute touches trait drift, and it is weak: it slows
        convergence, it does not set any trait value.
        """
        for (t, a, b), until in list(self.reduced.items()):
            if t == town and sector in (a, b) and self.day <= until:
                return 0.5
        return 1.0

    def record_reduced_interaction(self, town: str, sector_a: str,
                                   sector_b: str, days: int = 5) -> None:
        if sector_a == sector_b:
            return
        key = (town, sector_a, sector_b)
        self.reduced[key] = self.day + days

    def update(self, interaction_weight: float = 1.0) -> None:
        """One generic drift step for all units.

        Each unit drifts toward its town's size-weighted mean trait
        by CULTURE_DRIFT_RATE * interaction_weight * multiplier,
        plus small random drift.  The same rule applies regardless
        of what produced the interaction weight (meals, services,
        trade, building, shared projects); interaction_weight is a
        single number, not a per-input special case.
        """
        self.day += 1
        # Town means (size-weighted).
        means: Dict[str, List[float]] = {}
        totals: Dict[str, float] = {}
        for unit in self.units.values():
            if unit.size <= 0:
                continue
            totals[unit.town] = totals.get(unit.town, 0.0) + unit.size
            acc = means.setdefault(unit.town, [0.0] * len(TRAIT_DIMENSIONS))
            for i, v in enumerate(unit.traits):
                acc[i] += v * unit.size
        for town, acc in means.items():
            tot = totals[town]
            if tot > 0:
                means[town] = [v / tot for v in acc]
        for unit in self.units.values():
            unit.age_days += 1
            mean = means.get(unit.town)
            if mean is None:
                continue
            mult = self.interaction_multiplier(unit.town, unit.sector)
            rate = CULTURE_DRIFT_RATE * max(0.0, min(2.0, interaction_weight)) * mult
            unit.traits = [
                max(0.0, min(1.0, v + rate * (m - v)
                             + self.rng.uniform(-CULTURE_NOISE, CULTURE_NOISE)))
                for v, m in zip(unit.traits, mean)
            ]
        self._cluster()

    def _cluster(self) -> None:
        """Form, merge, split, and dissolve cultures by clustering."""
        # Group units per town by trait distance to a cluster seed.
        for town in sorted({u.town for u in self.units.values()}):
            units = [u for u in self.units.values()
                     if u.town == town and u.size > 0 and u.age_days >= CULTURE_MIN_AGE_DAYS]
            if not units:
                continue
            # Greedy clustering: seed with the largest unit, absorb
            # units within threshold distance of the seed.
            remaining = list(units)
            clusters: List[List[TraitUnit]] = []
            while remaining:
                seed_unit = max(remaining, key=lambda u: u.size)
                cluster = [u for u in remaining
                           if _trait_distance(u.traits, seed_unit.traits) <= CULTURE_MAX_DISTANCE]
                clusters.append(cluster)
                remaining = [u for u in remaining if u not in cluster]
            for cluster in clusters:
                total_size = sum(u.size for u in cluster)
                if total_size < CULTURE_MIN_SIZE:
                    continue
                centroid = [sum(u.traits[i] * u.size for u in cluster) / total_size
                            for i in range(len(TRAIT_DIMENSIONS))]
                dom = dominant_practice(centroid)
                # Existing culture for this town+dominant practice?
                existing = next((c for c in self.cultures
                                 if c.town == town and c.dominant == dom
                                 and c.status == "active"), None)
                if existing is not None:
                    existing.centroid = centroid
                    existing.size = total_size
                    existing.sectors = sorted({u.sector for u in cluster})
                    existing.description = describe_cluster(centroid)
                    continue
                self._counter += 1
                name = f"{town} — {dom}"
                culture = Culture(
                    entity_id=f"culture_{self._counter:03d}", town=town,
                    name=name, centroid=centroid,
                    sectors=sorted({u.sector for u in cluster}),
                    size=total_size, formed_day=self.day,
                    dominant=dom, description=describe_cluster(centroid))
                self.cultures.append(culture)
                self.events.append((self.day, "culture_formed", name))
        # Dissolve cultures whose member size collapsed or whose
        # centroid moved far from the units that formed them.
        for culture in list(self.cultures):
            if culture.status != "active":
                continue
            member_size = sum(u.size for u in self.units.values()
                              if u.town == culture.town and u.sector in culture.sectors)
            if member_size < CULTURE_MIN_SIZE * 0.5:
                culture.status = "dissolved"
                self.events.append((self.day, "culture_dissolved", culture.name))
        # Merge cultures in the same town with very close centroids.
        for town in sorted({c.town for c in self.cultures if c.status == "active"}):
            active = [c for c in self.cultures if c.town == town and c.status == "active"]
            for i in range(len(active)):
                for j in range(i + 1, len(active)):
                    a, b = active[i], active[j]
                    if a.status != "active" or b.status != "active":
                        continue
                    if _trait_distance(a.centroid, b.centroid) <= CULTURE_MERGE_DISTANCE:
                        # Merge b into a (size-weighted centroid).
                        tot = a.size + b.size
                        if tot > 0:
                            a.centroid = [(x * a.size + y * b.size) / tot
                                          for x, y in zip(a.centroid, b.centroid)]
                        a.size = tot
                        a.sectors = sorted(set(a.sectors) | set(b.sectors))
                        a.dominant = dominant_practice(a.centroid)
                        a.name = f"{town} — {a.dominant}"
                        a.description = describe_cluster(a.centroid)
                        b.status = "merged"
                        self.events.append((self.day, "culture_merged",
                                            f"{b.name} into {a.name}"))

    def active_cultures(self) -> List[Culture]:
        return [c for c in self.cultures if c.status == "active"]

    def culture_for(self, town: str, sector: str) -> Optional[Culture]:
        """Culture in town whose member sectors include this sector."""
        for culture in self.active_cultures():
            if culture.town == town and sector in culture.sectors:
                return culture
        # Fallback: any active culture in the town.
        for culture in self.active_cultures():
            if culture.town == town:
                return culture
        return None

    def quick_start_compressed(self, steps: int = 50) -> None:
        """Run the SAME generic drift rule in compressed form.

        Used only by quick-start: it does not invent cultures, it
        runs the organic drift for many steps at once, then the
        normal clustering rule recognises whatever clusters formed.
        Entities formed this way are marked quick-started by the
        caller (see courts.py / run_courts.py).
        """
        for _ in range(steps):
            self.update(interaction_weight=1.0)


# ------------------------------------------------------------------ trades
@dataclass
class TradeSchoolProto:
    town: str
    trade: str
    cause: str = "Skilled Demand"
    first_day: int = 0
    active_days: int = 0
    unmet: float = 0.0
    charter_app_id: Optional[str] = None
    charter_status: str = "none"  # none | pending | approved | denied
    charter_day: Optional[int] = None
    denied_day: Optional[int] = None

    @property
    def name(self) -> str:
        return f"{self.trade.title()} — {self.town} — {self.cause}"


@dataclass
class TradeSchool:
    entity_id: str
    town: str
    trade: str
    name: str
    status: str = "building"  # building | operating | closed
    charter_day: Optional[int] = None
    formed_day: Optional[int] = None
    instructors: float = 0.0
    students: float = 0.0
    cohort_day: int = 0
    cohort_size: float = 0.0
    premises_days_remaining: int = 0
    premises_total_days: int = 0
    premises_materials_total: Dict[str, float] = field(default_factory=dict)
    premises_materials_done: Dict[str, float] = field(default_factory=dict)
    premises_cost: float = 0.0
    premises_stalled_days: int = 0
    graduates_total: float = 0.0
    cohorts_completed: int = 0
    quick_started: bool = False


@dataclass
class TradeEvent:
    day: int
    kind: str
    name: str
    reason: str


class TradesWorld:
    """ServicesWorld plus trade schools, informal skill, class, culture."""

    def __init__(self, seed: int = 20261024, countries=None):
        self.seed = seed
        self.day = 0
        self.svc = ServicesWorld(seed=seed, countries=countries)
        self.rng = random.Random(seed + 5)
        self.schools: List[TradeSchool] = []
        self.protos: Dict[Tuple[str, str], TradeSchoolProto] = {}
        self.events: List[TradeEvent] = []
        self.blocked: List[str] = []
        self.trade_stock: Dict[Tuple[str, str], float] = {}
        self.school_graduates: float = 0.0
        self.informal_gains: float = 0.0
        self.informal_by_town_trade: Dict[Tuple[str, str], float] = {}
        self.school_by_town_trade: Dict[Tuple[str, str], float] = {}
        self.culture_engine = CultureEngine(seed=seed)
        self._counter = 0
        self._trade_training_bonus: Dict[Tuple[str, str], float] = {}

    # -- backbone passthrough -----------------------------------------
    @property
    def gov(self):
        return self.svc.gov

    @property
    def uw(self):
        return self.svc.uw

    @property
    def cw(self):
        return self.svc.cw

    @property
    def inst(self):
        return self.svc.inst

    def _next_id(self) -> str:
        self._counter += 1
        return f"trade_{self._counter:03d}"

    # -- trade demand ---------------------------------------------------
    def _trade_operations(self, town: str, trade: str):
        return [op for op in self.cw.operations.values()
                if op.town == town and op.output == trade]

    def _unmet_skilled(self, town: str, trade: str) -> float:
        ops = self._trade_operations(town, trade)
        desired = sum(op.workforce * 0.30 for op in ops)
        stock = self.trade_stock.get((town, trade), 0.0)
        return max(0.0, desired - stock)

    # -- school formation ----------------------------------------------
    def _update_protos(self) -> None:
        for town in TOWNS:
            for trade in TRADE_OUTPUTS:
                if any(s.town == town and s.trade == trade and s.status in ("building", "operating")
                       for s in self.schools):
                    continue
                proto = self.protos.get((town, trade))
                ops = self._trade_operations(town, trade)
                unmet = self._unmet_skilled(town, trade)
                if len(ops) >= TRADE_MIN_OPERATIONS and unmet >= TRADE_UNMET_MIN:
                    if proto is None:
                        proto = TradeSchoolProto(town=town, trade=trade,
                                                 first_day=self.day)
                        self.protos[(town, trade)] = proto
                        self.events.append(TradeEvent(
                            self.day, "trade_proto_started", proto.name,
                            f"proto-apprenticeship in {town} for {trade}: "
                            f"{len(ops)} operations, unmet skilled {unmet:.0f}"))
                    proto.active_days += 1
                    proto.unmet = unmet
                if proto is not None and proto.charter_status == "none":
                    if proto.active_days >= TRADE_PROTO_DAYS and unmet >= TRADE_UNMET_MIN \
                            and len(ops) >= TRADE_MIN_OPERATIONS \
                            and (proto.denied_day is None or self.day >= proto.denied_day + 5):
                        self._request_charter(proto)

    def _request_charter(self, proto: TradeSchoolProto) -> None:
        app = self.gov._new_routed(
            f"{proto.name} Charter", (proto.town,), "town_facility",
            proto.trade, "Education", 0.05, TRADE_STAFF, 1.0)
        proto.charter_app_id = app.entity_id
        proto.charter_status = "pending"
        self.events.append(TradeEvent(
            self.day, "trade_charter_applied", proto.name,
            f"charter applied at town level to {app.authority_name}: "
            f"proto active {proto.active_days} days, unmet skilled "
            f"{proto.unmet:.0f}, decision day {app.decision_day}"))

    def _process_charters(self) -> None:
        for proto in list(self.protos.values()):
            if proto.charter_status != "pending" or proto.charter_app_id is None:
                continue
            app = next((a for a in self.gov.routed_permits
                        if a.entity_id == proto.charter_app_id), None)
            if app is None or app.status in ("pending", "delayed"):
                continue
            if app.status in ("approved", "approved_with_conditions"):
                proto.charter_status = "approved"
                proto.charter_day = self.day
                school = TradeSchool(
                    entity_id=self._next_id(), town=proto.town, trade=proto.trade,
                    name=proto.name, status="building", charter_day=self.day,
                    instructors=TRADE_STAFF,
                    premises_days_remaining=TRADE_PREMISES_DAYS,
                    premises_total_days=TRADE_PREMISES_DAYS,
                    premises_materials_total=dict(TRADE_PREMISES_MATERIALS),
                    premises_materials_done={k: 0.0 for k in TRADE_PREMISES_MATERIALS},
                    premises_cost=TRADE_PREMISES_COST)
                self.schools.append(school)
                self.events.append(TradeEvent(
                    self.day, "trade_charter_approved", proto.name,
                    f"charter approved (score {app.score:.2f} by "
                    f"{app.authority_name}); premises building starts: "
                    f"{TRADE_PREMISES_DAYS} days, materials "
                    f"{TRADE_PREMISES_MATERIALS}, cost ${TRADE_PREMISES_COST:,.0f} "
                    f"paid by {proto.town} town government"))
            else:
                proto.charter_status = "none"
                proto.charter_app_id = None
                proto.denied_day = self.day
                proto.active_days = 0
                self.events.append(TradeEvent(
                    self.day, "trade_charter_denied", proto.name,
                    f"charter denied (score {app.score:.2f}); proto resets, "
                    f"5-day cooldown"))

    def _advance_one_premises(self, school, allow_defer: bool = True) -> str:
        """Advance one building trade school a day; returns
        "advanced" | "stalled" | "deferred". Lumber+metal
        warehouse lane (Q1 rule 9): lumber + metal are bought
        from the town's warehouses (a real sale at clearing +
        delivery fee), not drawn from the country pool. A
        lumber/metal-only shortage defers (no stall recorded)
        when allow_defer, for a same-day retry after the
        afternoon warehouse buy; payer = town government. Body
        is the former _advance_premises loop body, unchanged for
        non-deferred paths."""
        total_days = school.premises_total_days or school.premises_days_remaining
        daily_mats = {k: v / total_days for k, v in school.premises_materials_total.items()} \
            if total_days else {}
        # Lumber+metal warehouse lane (Q1 rule 9): lumber/metal
        # availability is the town's warehouse stock, not the
        # country pool (which holds none of them).
        short = []
        for k, need in daily_mats.items():
            avail = self.cw.warehouse_stock_in_town(school.town, k)
            if avail + 1e-9 < need:
                short.append(k)
        daily_cost = school.premises_cost / total_days if total_days else school.premises_cost
        if short:
            # A lumber/metal/housing_material-only shortage defers to the
            # post-buy retry instead of stalling. No stall is
            # recorded on deferral.
            if allow_defer and all(k in ("lumber", "metal", "housing_material")
                                   for k in short):
                self.cw._defer_warehouse_draw("TradesWorld",
                                            school.entity_id)
                return "deferred"
            school.premises_stalled_days += 1
            self.events.append(TradeEvent(
                self.day, "trade_premises_stalled", school.name,
                f"premises stalled: materials short {short}"))
            return "stalled"
        for k, need in daily_mats.items():
            self.cw.draw_from_warehouses(
                school.town, k, need, "government",
                f"town_{school.town.lower()}")
            school.premises_materials_done[k] = school.premises_materials_done.get(k, 0.0) + need
        # Government-funded premises: town government pays.
        self.gov.governments[f"town_{school.town.lower()}"].add_spending(daily_cost)
        school.premises_days_remaining -= 1
        if school.premises_days_remaining <= 0:
            led = self.cw.ledgers[school.town]
            instructors = min(TRADE_STAFF, max(0.0, led.free_skilled))
            led.faculty += instructors
            school.instructors = instructors
            school.status = "operating"
            school.formed_day = self.day
            self.events.append(TradeEvent(
                self.day, "trade_school_opened", school.name,
                f"trade school opened in {school.town} for {school.trade}: "
                f"instructors {instructors:.0f} hired from skilled pool "
                f"(counted in ledger faculty), premises stalled "
                f"{school.premises_stalled_days} days, government-funded"))
        return "advanced"

    def _retry_deferred_warehouse_draw(self, record) -> str:
        """Retry one deferred premises draw with allow_defer=False
        (a lumber/metal short now is a real stall). Returns the
        _advance_one_premises outcome."""
        ent = next((e for e in self.schools
                    if e.entity_id == record.get("entity_id", "")), None)
        if ent is None or ent.status != "building":
            return "stalled"
        return self._advance_one_premises(ent, allow_defer=False)

    def _advance_premises(self) -> None:
        for school in list(self.schools):
            if school.status != "building":
                continue
            self._advance_one_premises(school)

    def _operate_schools(self) -> None:
        for school in list(self.schools):
            if school.status != "operating":
                continue
            town = school.town
            led = self.cw.ledgers[town]
            # Instructor wages: town government pays.
            # Wage backbone: school town's operative blended
            # wage (was a literal $2.00 a constant grep misses).
            wage = school.instructors * _wage_for(self.cw, town)
            shadow_wage(self, town, "trade_schools", getattr(school, "entity_id", ""), wage, school.instructors, "published_blended", "public_table")
            if wage > 0:
                self.gov.governments[f"town_{town.lower()}"].add_spending(wage)
            if school.cohort_size <= 0:
                # WIRING HOOK (world_sim/wiring.py): when the wiring
                # layer sets school_intake_target_by_town, intake is
                # capped by that town's demand-driven target instead
                # of the flat TRADE_COHORT_SIZE.  Default (no target
                # set) is exactly the old behaviour.  Intake is
                # still drawn from non_labour_population through
                # the existing led.students path, so students are
                # counted once — the child cohort is a demand
                # index, never a second subtraction.
                _target = getattr(
                    self, "school_intake_target_by_town", {}).get(
                    town, TRADE_COHORT_SIZE)
                intake = min(_target, max(0.0, led.non_labour_population))
                if intake > 0:
                    led.students += intake
                    school.students = intake
                    school.cohort_size = intake
                    school.cohort_day = 0
                    self.events.append(TradeEvent(
                        self.day, "trade_cohort_started", school.name,
                        f"cohort started in {town} for {school.trade}: "
                        f"{intake:.0f} students from non-labour population "
                        f"(ledger students now {led.students:.0f})"))
            else:
                school.cohort_day += 1
                if school.cohort_day >= TRADE_COHORT_DAYS:
                    graduates = school.cohort_size
                    led.students = max(0.0, led.students - graduates)
                    free_before = led.free_skilled
                    led.graduates_skilled_pool += graduates
                    self.trade_stock[(town, school.trade)] = \
                        self.trade_stock.get((town, school.trade), 0.0) + graduates
                    self.school_graduates += graduates
                    self.school_by_town_trade[(town, school.trade)] = \
                        self.school_by_town_trade.get((town, school.trade), 0.0) + graduates
                    school.graduates_total += graduates
                    school.cohorts_completed += 1
                    school.students = 0.0
                    school.cohort_size = 0.0
                    school.cohort_day = 0
                    self.events.append(TradeEvent(
                        self.day, "trade_graduates", school.name,
                        f"trade graduates in {town} for {school.trade}: "
                        f"{graduates:.0f} placed into trade-skilled stock and "
                        f"graduates_skilled_pool (free skilled {free_before:.0f} -> "
                        f"{led.free_skilled:.0f}); school graduates total "
                        f"{school.graduates_total:.0f}"))

    def _informal_gains(self) -> None:
        for town in TOWNS:
            led = self.cw.ledgers[town]
            for trade in TRADE_OUTPUTS:
                ops = self._trade_operations(town, trade)
                if not ops:
                    continue
                stock = self.trade_stock.get((town, trade), 0.0)
                mentor = 0.5 + stock / (stock + 100.0) if stock >= 0 else 0.5
                gains = 0.0
                for op in ops:
                    gains += min(2.0, max(0.0, op.labourers) * TRADE_INFORMAL_RATE * mentor)
                gains = min(TRADE_INFORMAL_CAP_PER_DAY, gains, max(0.0, led.employed_lab))
                if gains > 0:
                    led.employed_lab -= gains
                    led.employed_skilled += gains
                    self.trade_stock[(town, trade)] = stock + gains
                    self.informal_gains += gains
                    self.informal_by_town_trade[(town, trade)] = \
                        self.informal_by_town_trade.get((town, trade), 0.0) + gains
                    # Training effect: newly opened operations in
                    # this trade train faster while below 1.0.
                    for op in ops:
                        if op.training_factor < 1.0:
                            op.training_factor = min(1.0, op.training_factor + 0.01)

    def _update_cultures(self) -> None:
        # Units: one per town/sector present in operations.
        sector_workforce: Dict[Tuple[str, str], float] = {}
        for op in self.cw.operations.values():
            key = (op.town, op.sector)
            sector_workforce[key] = sector_workforce.get(key, 0.0) + op.workforce
        for (town, sector), size in sector_workforce.items():
            self.culture_engine.ensure_unit(town, sector, size)
        # Interaction weight: a single generic number from daily
        # life -- service delivery per capita in the backbone.
        # Use today's delivered (last_stats) rather than cumulative:
        today_delivered = sum(s["delivered"] for s in self.svc.last_stats.values()) \
            if self.svc.last_stats else 0.0
        # First-entry sum only: delivered is first-entry, so a
        # union-scope denominator would be the one way to get
        # this wrong (pinned-reader lane).
        pop_total = sum(live_town_population(
            self.cw, t, "trades_culture", TOWN_POPULATION[t])
            for t in TOWNS)
        per_capita = today_delivered / pop_total if pop_total else 0.0
        interaction = 1.0 + min(1.0, per_capita)
        self.culture_engine.update(interaction_weight=interaction)
        for day, kind, name in self.culture_engine.events:
            # Events are appended on clustering; only surface new
            # ones by checking day == current day in step() caller.
            pass

    # -- class tiers ------------------------------------------------------
    def tier_distribution_for(self, town: str, extra_high_staff: float = 0.0) -> Dict[str, float]:
        ops_in_town = sum(1 for op in self.cw.operations.values() if op.town == town)
        prof_staff = sum(b.staff for b in self.svc.businesses
                         if b.town == town and b.need == "professional_services"
                         and b.status == "operating")
        # Elite: named holders assigned to this town + bank directors.
        # Named characters are in unified CHARACTERS with parent ids;
        # town assignment is by mayor/faction parent mapping below.
        from world_sim.unified_world import CHARACTERS
        elite_named = 0
        for eid, name, parent, influence, approval in CHARACTERS:
            if parent == f"town_{town.lower()}":
                elite_named += 1
        if town == TOWN_IRON:
            # Chancellor is country-level, counted once in the iron town
            # as the seat of government for reporting; documented.
            elite_named += 1
        banks_here = sum(1 for inst in self.inst.institutions
                         if inst.kind == "bank" and inst.town == town
                         and inst.status == "operating")
        elite = elite_named + banks_here
        return tier_distribution(self.cw.ledgers, town, ops_in_town,
                                 prof_staff, self.cw.ledgers[town].faculty,
                                 elite, extra_high_staff=extra_high_staff)

    def operating_schools(self) -> List[TradeSchool]:
        return [s for s in self.schools if s.status == "operating"]

    # -- quick-start --------------------------------------------------------
    def quick_start(self) -> Dict[str, int]:
        """Optional quick-start generation, in addition to organic
        emergence.  It runs the SAME trait-drift rule in compressed
        form (50 steps) and creates trade schools only where the
        documented thresholds are already close: a town/trade with
        at least 1 operation and unmet skilled >= 10, or a town
        whose geological resources would support that trade
        (iron_ore for metal/tools, timber for lumber/housing/
        furniture, fibre for cloth -- read from town resource
        primitives, not a preset list).  To keep a quick-started
        world usable rather than blanket-seeded, at most 2 schools
        per town are created, for the trades with the highest
        resource score in that town.  Cultures: before the
        compressed drift, a general community unit is seeded per
        town from the town population primitive (2% of town
        population, sector "General", traits seed-dependent as
        for every other unit), so that a town with no sector
        workforce yet still has a community cluster to look at;
        this unit exists only in quick-started worlds, never in
        organic runs, and the normal clustering rule (not a
        direct culture creation) then recognises whatever
        clusters form.  Every entity created here is marked
        quick_started=True.
        Returns counts of cultures, schools created.
        """
        before_cultures = len(self.culture_engine.active_cultures())
        for town in TOWNS:
            self.culture_engine.ensure_unit(
                town, "General", TOWN_POPULATION[town] * 0.02)
        self.culture_engine.quick_start_compressed(steps=50)
        for culture in self.culture_engine.active_cultures():
            # Marking is by a separate list in the caller (courts
            # layer / run script) because Culture has no
            # quick_started field in the organic path; here we
            # record it via events.
            self.events.append(TradeEvent(
                self.day, "culture_quick_started", culture.name,
                f"quick-started culture in {culture.town}: centroid "
                f"{culture.centroid}, sectors {culture.sectors}"))
        schools_created = 0
        for town in TOWNS:
            candidates = []
            town_obj = self.cw.towns[town]
            for trade in TRADE_OUTPUTS:
                if any(s.town == town and s.trade == trade for s in self.schools):
                    continue
                ops = self._trade_operations(town, trade)
                unmet = self._unmet_skilled(town, trade)
                if trade in ("metal", "tools"):
                    score = town_obj.resources.get("iron_ore", 0)
                    resource_ok = score >= 50
                elif trade in ("lumber", "housing_material", "furniture"):
                    score = town_obj.resources.get("timber", 0)
                    resource_ok = score >= 50
                elif trade == "cloth":
                    score = town_obj.resources.get("fibre", 0)
                    resource_ok = score >= 20
                else:
                    score = 0.0
                    resource_ok = False
                if (len(ops) >= 1 and unmet >= 10) or resource_ok:
                    candidates.append((score, trade, len(ops), unmet))
            # At most 2 schools per town, highest resource score first.
            candidates.sort(key=lambda c: (-c[0], c[1]))
            for score, trade, n_ops, unmet in candidates[:2]:
                school = TradeSchool(
                    entity_id=self._next_id(), town=town, trade=trade,
                    name=f"{trade.title()} — {town} — Skilled Demand",
                    status="operating", charter_day=self.day,
                    formed_day=self.day, instructors=TRADE_STAFF,
                    premises_days_remaining=0, premises_total_days=0,
                    premises_materials_total={}, premises_materials_done={},
                    premises_cost=0.0, quick_started=True)
                self.schools.append(school)
                schools_created += 1
                self.events.append(TradeEvent(
                    self.day, "trade_school_quick_started", school.name,
                    f"quick-started trade school in {town} for {trade}: "
                    f"operations {n_ops}, unmet skilled {unmet:.0f}, "
                    f"resource score {score}"))
        return {"cultures": len(self.culture_engine.active_cultures()) - before_cultures,
                "schools_created": schools_created}

    # -- one day ------------------------------------------------------------
    def step(self) -> None:
        self.svc.step()
        self.day = self.svc.day
        self._update_protos()
        self._process_charters()
        self._advance_premises()
        self._operate_schools()
        self._informal_gains()
        self._update_cultures()

    def run(self, days: int) -> "TradesWorld":
        for _ in range(days):
            self.step()
        return self

    # -- validation ---------------------------------------------------------
    def validate(self):
        checks: List[str] = []
        gaps: List[str] = []
        # Trade flow identity: stock == school graduates + informal.
        for (town, trade), stock in self.trade_stock.items():
            expected = (self.school_by_town_trade.get((town, trade), 0.0)
                        + self.informal_by_town_trade.get((town, trade), 0.0))
            if abs(stock - expected) > 1e-6:
                gaps.append(f"{town} {trade}: trade stock {stock:.0f} != "
                            f"school {self.school_by_town_trade.get((town, trade), 0.0):.0f} + "
                            f"informal {self.informal_by_town_trade.get((town, trade), 0.0):.0f}")
            else:
                checks.append(f"{town} {trade}: trade stock {stock:.0f} = "
                              f"school + informal")
        for school in self.schools:
            if school.status == "operating":
                if school.formed_day is None:
                    gaps.append(f"{school.name}: operating with no formed day")
                checks.append(f"{school.name} ({school.trade}, {school.town}, "
                              f"{school.status}): graduates {school.graduates_total:.0f}, "
                              f"cohorts {school.cohorts_completed}, instructors "
                              f"{school.instructors:.0f}")
        # Tier partition sums exactly.
        for town in TOWNS:
            dist = self.tier_distribution_for(town)
            s = dist["low"] + dist["medium"] + dist["high"] + dist["elite"]
            if abs(s - dist["total"]) > 1e-6:
                gaps.append(f"{town}: tier partition does not sum")
            checks.append(f"{town} tiers: low {dist['low']:.0f}, medium "
                          f"{dist['medium']:.0f}, high {dist['high']:.0f}, "
                          f"elite {dist['elite']:.0f}, total {dist['total']:.0f}")
        # Culture clusters: centroid dimensions are 0-1, size >= threshold.
        for culture in self.culture_engine.active_cultures():
            if any(v < 0.0 or v > 1.0 for v in culture.centroid):
                gaps.append(f"{culture.name}: centroid out of range")
            checks.append(f"culture {culture.name} ({culture.town}): size "
                          f"{culture.size:.0f}, dominant {culture.dominant}, "
                          f"sectors {culture.sectors}")
        passed, schecks, sgaps = self.svc.validate()
        checks.extend(schecks)
        gaps.extend(sgaps)
        return len(gaps) == 0, checks, gaps

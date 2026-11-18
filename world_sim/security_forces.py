"""Security institutions for World-Sim, on top of the god-mode backbone.

WRAP, NOT REPLACE
------------------
This layer WRAPS the existing ``world_sim/security.py`` ladder, it
does not modify it.  It reuses that module's documented constants
(``PATROL_FRACTION``, ``RESPONSE_LEVELS``) for patrol coverage and
for crackdown cost/backlash framing, and it keeps the old
the iron town Police / the first entry Army Detachment as the legacy
reference forces.  What it adds, which security.py never had, is
the institution around a force: a base, a training pipeline,
supply stocks, a reconciled budget, a prison, a case pipeline,
military roles beyond crackdown, and oversight.

WHAT WAS MISSING, AND WHAT THIS ADDS
--------------------------------------
Before this layer, security was two abstract forces (the iron town
Police capacity 40, the first entry Army Detachment capacity 300), a
patrol record in UnifiedWorld, and patrol-effectiveness crime
detection in courts.  the grain town and the timber town had only a base
patrol of 5 plus a sheriff factor; expansion settlements had no
force at all; forces were numbers, not staff; detention was
labour-pool removal with no prison; the army's only role was the
final crackdown step; and there was no oversight, no police
corruption path, and no supply/training/resources backbone.

This layer adds, per force:
* A police force in EVERY backbone town and in every operating
  expansion settlement, plus one national military force.
  Staff are allocated from the town's labour pool (see the
  accounting boundary below), not created population: a force's
  target staff is population / 300, capped, and staff never
  exceed the demographics labour supply for that town (military:
  the national labour supply).  Ranks/roles are general spec
  rows (patrol, investigator, supervisor, support) -- model
  roles, not a claim about any real-world rank system.
* A reconciled budget per force (layer ledger, see below):
  cash = seed + allocations - wages - procurement - base
  maintenance - deployment - prison - investigation - sanction
  costs, validated exactly.  Distress (cash < 0, or staff below
  half target, or severe shortage) pauses recruitment and halves
  effectiveness; prolonged distress closes the force.
* SUPPLY: real stocks per force -- equipment, vehicles, fuel,
  food, uniforms, consumables -- with procurement (cash out,
  procurement-ledger supplier, documented prices), consumption
  per staff/vehicle/deployed day, shortages that reduce
  effectiveness, and maintenance/replenishment.  Nothing is a
  free, infinite stock.
* TRAINING: recruits enter a training pipeline (5 days,
  instructor ratio from trained staff, training-facility
  capacity from the base), consume food and a uniform on entry
  plus staff time, and graduate with a training-quality value
  that scales their effectiveness.  Trainees in the pipeline
  contribute only 0.25 per person to effectiveness, versus
  1.00 per trained person scaled by quality -- untrained staff
  are measurably less effective, by construction.
* BASES/STATIONS: one base per force, a real premise with
  capacity, condition, and maintenance cost.  Staff over base
  capacity, or a force with no base (tests only), is
  effectiveness-constrained, and that constraint is reported.
* LOGISTICS: supplies move between forces in shipments with
  travel days from the transport system's route distances and
  truck speed where both towns are in that system, from a
  settlement link distance where a settlement is involved, or
  a documented 2-day national-depot leg otherwise.  A shipment
  is deducted at origin on dispatch and added at destination
  on delivery; nothing teleports.  The national depot also
  resupplies each operating police force every 10 days, by
  the same shipment mechanism.  Whether an operating
  transport company exists in the origin town on dispatch day
  is recorded (via the transport system, not mutated).
* THE CRIME PIPELINE, end to end: detection (new backbone
  crime disputes imported from the courts layer, plus
  patrol-detected cases by a deterministic md5 threshold) ->
  investigation (3 days, cost) -> arrest (probability from
  patrol effectiveness) -> court (an operating backbone
  court in that town, otherwise a documented administrative
  hearing) -> prison (a real facility per town with capacity,
  staff, cost, admissions, releases, overcrowding) or
  acquittal/dismissal.  Detention is therefore NOT just
  labour-pool removal in this layer: prison population,
  capacity, and cost are reported separately.
* MILITARY ROLES BEYOND CRACKDOWN: crackdown (kept, with the
  security.py backlash framing), disaster relief (triggered
  by very high town grievance or a newly operating
  settlement), and engineering/logistics support (to a newly
  operating settlement, or a town with many stalled
  construction sites).  Readiness moves with training and
  supply and scales deployment effectiveness.
* OVERSIGHT: oversight cases (misconduct, excessive force,
  bribe influence) investigated over 5 days.  A sanction
  removes a staff member, cuts loyalty, records a fine and a
  trust effect, and -- for a bribe-influence sanction -- flips
  the most recent arrested/court/prison case in that town to
  dismissed and releases any inmate.  Police corruption is
  therefore modelled in this layer's oversight system, with
  payments as layer-ledger amounts, NOT as CorruptionWorld
  payments (which cover company/government decisions, not
  police decisions) and NOT as backbone cash.  That boundary
  is stated plainly; do not claim full corruption-layer
  integration.

ACCOUNTING BOUNDARY (read this before claiming integration)
-----------------------------------------------------------
Force cash, supply stocks, prison costs, and oversight fines
are THIS layer's ledgers, seeded as documented primitives
(like the central bank's $20,000 reserves seed and the
expansion layer's $5,000 settlement seed).  They are never
added to a backbone total, and backbone ledgers are never
mutated by this layer: staff are allocated from (capped by)
the demographics labour supply but are NOT subtracted from
backbone construction labour ledgers, which validate on their
own identities; court cases are read, not rewritten; prison
sentences are this layer's sentences for this layer's cases,
which include imported backbone crime disputes, so layer
prison population and backbone court detention overlap by
design and must NEVER be summed into a single total.
Supply procurement is a procurement ledger, not a backbone
company cash transfer, because backbone companies do not sell
these specific stocks in the company system.

No real LLM call, no voting, no god-mode interventions in
this run, no rollback, no second country (the first entry only).
Disruption, arrest, and deployment remain abstract
simulation effects, as in security.py: no detail of violent
methods is modelled or described.  Deterministic: md5, never
Python hash(), for every threshold and timing offset.
"""

from __future__ import annotations
from world_sim.neutral_gen import (
    COUNTRY_NAME,
)

import hashlib
import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from world_sim.godmode import GodModeWorld
from world_sim.security import PATROL_FRACTION, RESPONSE_LEVELS
from world_sim.services import TOWNS, TOWN_POPULATION
from world_sim.transport import ROUTE_DISTANCE, VEHICLE_SPECS, route_key

# --- documented model parameters -----------------------------------
WAGE_TRAINED = 2.0
WAGE_TRAINEE = 1.0
ALLOCATION_PER_STAFF = 4.0
BASE_GRANT_PER_DAY = 20.0
FORCE_SEED_POLICE = 2000.0
FORCE_SEED_MILITARY = 10000.0
FORCE_SEED_SETTLEMENT = 1000.0
BASE_PREMISES_DAYS = 3
TRAINING_DAYS = 5
INVESTIGATION_DAYS = 3
COURT_DAYS = 2
ARCHIVE_WINDOW_DAYS = 90
OVERSIGHT_DAYS = 5
RECRUIT_POLICE_PER_DAY = 2
RECRUIT_MILITARY_PER_DAY = 3
RECRUIT_SETTLEMENT_PER_DAY = 1
PRISON_COST_PER_INMATE_DAY = 1.0
INVESTIGATION_COST_PER_DAY = 5.0
BASE_MAINT_PER_CAPACITY = 0.05
DEPLOY_COST_PER_STAFF_DAY = 2.0
TRAINEE_EFFECTIVENESS = 0.25

# Supply prices (layer-ledger prices, documented, not a claim
# about any backbone market price).
SUPPLY_PRICES = {
    "equipment": 2.0,
    "vehicles": 100.0,
    "fuel": 1.0,
    "food": 0.5,
    "uniforms": 3.0,
    "consumables": 1.0,
}
SUPPLIES = tuple(SUPPLY_PRICES.keys())

# Roles: general spec rows (model roles, not a real rank system).
# Share of trained staff in each role.
ROLE_SHARES = {
    "patrol": 0.60,
    "investigator": 0.20,
    "supervisor": 0.10,
    "support": 0.10,
}


def clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))


def md5_offset(key: str) -> float:
    """Deterministic 0..1 offset from a string key (md5, never hash())."""
    digest = hashlib.md5(key.encode("utf-8")).hexdigest()
    return int(digest[:8], 16) / 0xFFFFFFFF


def travel_days_between(origin_town: str, dest_town: str,
                        settlement_distances: Optional[Dict[str, float]] = None) -> int:
    """Logistics travel days: transport truck speed where the
    transport system reaches, a settlement link distance where
    one end is a settlement, else a documented 2-day depot leg."""
    if origin_town == dest_town:
        return 1
    try:
        dist = ROUTE_DISTANCE[route_key(origin_town, dest_town)]
        return max(1, int(math.ceil(dist / VEHICLE_SPECS["truck"]["speed"])))
    except Exception:
        pass
    if settlement_distances:
        for key, dist in settlement_distances.items():
            if origin_town in key and dest_town in key:
                return max(1, int(math.ceil(dist / VEHICLE_SPECS["truck"]["speed"])))
    return 2


@dataclass
class TraineeCohort:
    count: int
    entered_day: int
    food_total: float = 0.0


@dataclass
class Base:
    base_id: str
    force_id: str
    town: str
    capacity: float
    condition: float = 1.0
    maintenance_total: float = 0.0
    overcapacity_days: int = 0
    status: str = "building"  # building | operating


@dataclass
class Prison:
    prison_id: str
    force_id: str
    town: str
    capacity: float
    staff: float = 0.0
    admissions: int = 0
    releases: int = 0
    cost_total: float = 0.0
    overcrowding_days: int = 0


@dataclass
class Shipment:
    shipment_id: str
    origin_force_id: str
    dest_force_id: str
    supply: str
    quantity: float
    days_remaining: int
    dispatched_day: int
    via_transport_company: bool = False
    status: str = "in_transit"  # in_transit | delivered


@dataclass
class Force:
    force_id: str
    kind: str  # police | military
    town: str  # town name, or the country name for the national military
    target_staff: float
    status: str = "building"  # building | operating | distressed | closed
    formed_day: Optional[int] = None
    premises_days_remaining: int = BASE_PREMISES_DAYS
    trained: float = 0.0
    trainees: List[TraineeCohort] = field(default_factory=list)
    # TC6 mirrors (design panel 4420-4429): the amounts this force
    # has debited from the town ledgers, and the per-town split for
    # the national military force (hired_by_town[town] = [lab, sk]).
    # The mirror moves only on debit (intake) and release (closure,
    # sanction, war killed/deserted); broken staff stay debited and
    # rejoining trainees are never re-debited.
    hired_lab: float = 0.0
    hired_sk: float = 0.0
    hired_by_town: Dict[str, List[float]] = field(default_factory=dict)
    # War Stage A broken stock (audit §14.3: Force carried
    # trained + trainees only before this). Broken staff leave
    # trained, wait BROKEN_RECOVERY_DAYS, then split into
    # rejoining trainees and deserters (world_sim/war.py).
    # Counts only (audit C3), never identities.
    broken: float = 0.0
    broken_entries: List[dict] = field(default_factory=list)
    loyalty: float = 0.90
    readiness: float = 0.65
    equipment_condition: float = 0.90
    cash: float = 0.0
    seed: float = 0.0
    allocations_total: float = 0.0
    wages_total: float = 0.0
    procurement_total: float = 0.0
    base_maint_total: float = 0.0
    deployment_total: float = 0.0
    prison_total: float = 0.0
    investigation_total: float = 0.0
    sanction_total: float = 0.0
    training_quality_total: float = 0.0
    graduates_total: int = 0
    distress_days: int = 0
    shortage_days: Dict[str, int] = field(default_factory=dict)
    shortage_factor_today: float = 1.0
    has_base: bool = True
    # Supply stocks, initial stocks, and per-supply ledgers.
    stocks: Dict[str, float] = field(default_factory=dict)
    initial_stocks: Dict[str, float] = field(default_factory=dict)
    procured: Dict[str, float] = field(default_factory=dict)
    consumed: Dict[str, float] = field(default_factory=dict)
    shipped_out: Dict[str, float] = field(default_factory=dict)
    shipped_in: Dict[str, float] = field(default_factory=dict)

    @property
    def staff_total(self) -> float:
        return self.trained + sum(c.count for c in self.trainees)

    @property
    def training_capacity(self) -> int:
        return max(5, int(self.target_staff // 4))

    @property
    def instructors(self) -> int:
        return max(1, int(self.trained // 10))

    @property
    def training_quality_avg(self) -> float:
        if self.graduates_total <= 0:
            return 0.85
        return self.training_quality_total / self.graduates_total

    def effectiveness(self, base: Optional[Base] = None) -> float:
        """Effective staff: trained scaled by quality, trainees at
        0.25, then loyalty, readiness (military), equipment
        condition, shortage, and base constraints."""
        eff = (self.trained * self.training_quality_avg
               + sum(c.count for c in self.trainees) * TRAINEE_EFFECTIVENESS)
        eff *= clamp(self.loyalty, 0.0, 1.0)
        if self.kind == "military":
            eff *= clamp(self.readiness, 0.0, 1.0)
        eff *= clamp(self.equipment_condition, 0.5, 1.0)
        eff *= clamp(self.shortage_factor_today, 0.5, 1.0)
        if not self.has_base:
            eff *= 0.5
        elif base is not None and self.staff_total > base.capacity > 0:
            eff *= base.capacity / self.staff_total
        if self.status == "distressed":
            eff *= 0.5
        return round(eff, 4)

    def patrol_effectiveness(self, base: Optional[Base] = None) -> float:
        return round(self.effectiveness(base) * PATROL_FRACTION, 4)

    def roles(self) -> Dict[str, float]:
        return {role: round(self.trained * share, 1)
                for role, share in ROLE_SHARES.items()}

    def cash_identity_ok(self, tol: float = 1.0) -> bool:
        expected = (self.seed + self.allocations_total - self.wages_total
                    - self.procurement_total - self.base_maint_total
                    - self.deployment_total - self.prison_total
                    - self.investigation_total - self.sanction_total)
        return abs(self.cash - expected) <= tol


@dataclass
class SecurityCase:
    case_id: str
    town: str
    kind: str  # petty_crime | white_collar
    source: str  # backbone_dispute | patrol
    filed_day: int
    stage: str = "detected"  # detected | investigation | arrested |
    # court | prison | closed | acquitted | dismissed
    stage_day: int = 0
    investigation_remaining: int = INVESTIGATION_DAYS
    court_remaining: int = COURT_DAYS
    sentence_days: int = 0
    release_day: Optional[int] = None
    backbone_dispute_id: str = ""
    outcome: str = ""
    dismissed_bribe: bool = False


@dataclass
class Deployment:
    deployment_id: str
    kind: str  # crackdown | relief | engineering
    town: str
    start_day: int
    days_remaining: int
    staff: float
    cost_total: float = 0.0
    tasks_completed: float = 0.0
    status: str = "active"  # active | completed


@dataclass
class OversightCase:
    oversight_id: str
    force_id: str
    town: str
    kind: str  # misconduct | excessive_force | bribe_influence
    filed_day: int
    investigation_remaining: int = OVERSIGHT_DAYS
    outcome: str = "pending"  # pending | sanctioned | cleared
    payment: float = 0.0
    fine: float = 0.0
    associated_case_id: str = ""


class SecurityForcesWorld:
    """GodModeWorld + security institutions (forces, bases,
    training, supply, logistics, pipeline, prison, military
    roles, oversight).  Backbone ledgers are mutated ONLY by
    the TC6 labour debit (staff debited at intake, released on
    closure)."""

    def __init__(self, seed: int = 20261024, countries=None):
        self.seed = seed
        self.day = 0
        self.base = GodModeWorld(seed=seed, countries=countries)
        # Backbone aliases, same pattern as earlier layers.
        self.cb_world = self.base
        self.demo = self.base.demo
        self.exp = self.base.exp
        self.media = self.base.media
        self.trans = self.base.trans
        self.prop = self.base.prop
        self.ins = self.base.ins
        self.housing = self.base.housing
        self.fam = self.base.fam
        self.comp = self.base.comp
        self.cw = self.base.cw
        self.svc = self.base.svc
        self.gov = self.base.gov
        self.inst = self.base.inst
        self.registry = self.base.registry
        self.families = self.base.families
        self.cohorts = self.base.cohorts
        self.events: List[str] = []
        # GRIEVANCE-TRUTH AUDIT: fallback flags (see _town_grievance).
        self.grievance_fallback_used: bool = False
        self.grievance_fallback_towns: List[str] = []
        self.forces: Dict[str, Force] = {}
        self.bases: Dict[str, Base] = {}
        self.prisons: Dict[str, Prison] = {}
        self.cases: Dict[str, SecurityCase] = {}
        self.deployments: List[Deployment] = []
        self.oversight_cases: List[OversightCase] = []
        self.shipments: List[Shipment] = []
        self._counter = 0
        self._imported_dispute_ids: set = set()
        # -- forward archival (forward pruning, NOT rollback) ----
        # Same 90-day window as courts/emergency: 3x the 30-day
        # insurance pricing window, beyond every live lookback
        # (7-day crackdown recency, 10/14-day deployment
        # cooldowns).  Terminal records only: security cases in
        # stage closed/acquitted/dismissed (no future transition
        # exists for them; oversight flips target only
        # arrested/court/prison cases), oversight cases with a
        # decided outcome, completed deployments, delivered
        # shipments.  Archived records are counted in the
        # totals below and are then NO LONGER individually
        # retrievable; open records are never archived.  Prison
        # admissions/releases live on Prison objects, not on
        # case records, so archiving a closed case changes no
        # prison total.  Archived case backbone ids are kept
        # (a small string set) so the downstream case register
        # still suppresses the courts-only duplicate for a
        # dispute whose security case has been archived.
        self._archived_cases = 0
        self._archived_cases_by_stage: Dict[str, int] = {}
        self._archived_cases_by_kind: Dict[str, int] = {}
        self._archived_cases_by_source: Dict[str, int] = {}
        self._archived_backbone_dispute_ids: set = set()
        self._archived_oversight = 0
        self._archived_deployments = 0
        self._archived_shipments = 0
        self._archived_shipped_qty = 0.0
        self._archived_delivered_qty = 0.0
        self._last_crackdown_day: Dict[str, int] = {}
        self._last_relief_day: Dict[str, int] = {}
        self._engineering_done: set = set()
        self._resupply_done_days: set = set()
        self.layer_grievance_effect: float = 0.0
        self.layer_trust_effect: float = 0.0
        # War Stage A layer (lazy: created on first _step_war).
        # Holds radicals, engagements, and the gap-7 formation
        # check; see world_sim/war.py for the full contract.
        self.war_layer = None

    # -- helpers ------------------------------------------------------
    def _next_id(self, prefix: str) -> str:
        self._counter += 1
        return f"{prefix}_{self._counter:04d}"

    def _places(self) -> List[str]:
        places = list(TOWNS)
        for settlement in getattr(self.exp, "settlements", []) or []:
            if getattr(settlement, "status", "") == "operating" \
                    and settlement.name not in places:
                places.append(settlement.name)
        return places

    def _place_population(self, town: str) -> float:
        if town in TOWN_POPULATION:
            # Remaining (post-migration) population where the
            # expansion layer reports it, else the base total.
            try:
                return float(self.exp.remaining_population(town))
            except Exception:
                return float(TOWN_POPULATION[town])
        for settlement in getattr(self.exp, "settlements", []) or []:
            if settlement.name == town:
                return float(settlement.population)
        return 0.0

    def _labour_supply(self, town: str) -> float:
        try:
            if town in (self.cohorts or {}):
                return float(self.cohorts[town].labour_supply)
        except Exception:
            pass
        try:
            sc = getattr(self.demo, "settlement_cohorts", {}) or {}
            if town in sc:
                return float(sc[town].labour_supply)
        except Exception:
            pass
        return max(0.0, self._place_population(town) * 0.45)

    def _town_grievance(self, town: str) -> float:
        # GRIEVANCE-TRUTH AUDIT (D8 step 4): backbone towns read
        # the governments layer; settlements read the migration
        # layer's MEASURED value via this hook (welfare +
        # unplaced + 0.5 x utility + 0.5 x service, no baseline
        # -- NOT the old integration proxy, which is deleted).
        # Fallback 0.0 is now labelled, not silent.
        if town in TOWNS:
            try:
                return float(self.gov.town_grievance(town))
            except Exception:
                self.grievance_fallback_used = True
                towns = getattr(self, "grievance_fallback_towns", None)
                if towns is None:
                    towns = []
                    self.grievance_fallback_towns = towns
                if town not in towns:
                    towns.append(town)
                return 0.0
        hook = getattr(self, "settlement_grievance_by_town", {}) or {}
        if town in hook:
            return float(hook[town])
        self.grievance_fallback_used = True
        towns = getattr(self, "grievance_fallback_towns", None)
        if towns is None:
            towns = []
            self.grievance_fallback_towns = towns
        if town not in towns:
            towns.append(town)
        return 0.0

    def _operating_court(self, town: str) -> bool:
        # HOOK (ranks 1-2 settlement backbone): the wrapping
        # layer registers operating settlement courts here;
        # a settlement case then takes the court guilty
        # probability (0.70) instead of the no-court rate
        # (0.60).  Absent the hook, behaviour is unchanged.
        if town in getattr(self, "settlement_court_towns", set()):
            return True
        try:
            courts = self.comp.base.courts
        except Exception:
            return False
        return any(c.town == town and c.status == "operating"
                   for c in courts)

    def _settlement_distances(self) -> Dict[str, float]:
        out: Dict[str, float] = {}
        for settlement in getattr(self.exp, "settlements", []) or []:
            for link in getattr(settlement, "links", []) or []:
                out[f"{settlement.name}|{link.origin}"] = float(link.distance_km)
                out[f"{link.origin}|{settlement.name}"] = float(link.distance_km)
        return out

    # -- formation ----------------------------------------------------
    def _form_force(self, kind: str, town: str) -> Force:
        pop = self._place_population(town)
        labour = self._labour_supply(town) if kind == "police" else sum(
            self._labour_supply(t) for t in TOWNS)
        if kind == "military":
            target = 150.0
            seed = FORCE_SEED_MILITARY
            loyalty = 0.95
            town_label = COUNTRY_NAME
        else:
            target = clamp(pop / 300.0, 5.0, 40.0)
            seed = FORCE_SEED_SETTLEMENT if town not in TOWNS else FORCE_SEED_POLICE
            loyalty = 0.90
            town_label = town
        # Staff never exceed 2% of the relevant labour supply.
        target = min(target, max(5.0, labour * 0.02))
        force_id = self._next_id(f"force_{kind}")
        force = Force(
            force_id=force_id, kind=kind, town=town_label,
            target_staff=target, loyalty=loyalty, cash=seed, seed=seed,
            stocks={"equipment": 20.0, "vehicles": 2.0, "fuel": 50.0,
                    "food": 50.0, "uniforms": 10.0, "consumables": 20.0},
            initial_stocks={"equipment": 20.0, "vehicles": 2.0, "fuel": 50.0,
                            "food": 50.0, "uniforms": 10.0, "consumables": 20.0},
            procured={s: 0.0 for s in SUPPLIES},
            consumed={s: 0.0 for s in SUPPLIES},
            shipped_out={s: 0.0 for s in SUPPLIES},
            shipped_in={s: 0.0 for s in SUPPLIES},
            shortage_days={s: 0 for s in SUPPLIES})
        self.forces[force_id] = force
        base = Base(base_id=self._next_id("base"), force_id=force_id,
                    town=town_label, capacity=target * 1.2)
        self.bases[force_id] = base
        if kind == "police":
            capacity = 40.0 if town in TOWNS else 15.0
            self.prisons[force_id] = Prison(
                prison_id=self._next_id("prison"), force_id=force_id,
                town=town_label, capacity=capacity,
                staff=max(2.0, capacity / 10.0))
        self.events.append(
            f"Day {self.day}: force forming: {kind} in {town_label} "
            f"(target staff {target:.0f}, base capacity {base.capacity:.0f})")
        return force

    def _form_missing_forces(self) -> None:
        if not any(f.kind == "military" for f in self.forces.values()):
            self._form_force("military", COUNTRY_NAME)
        for town in self._places():
            if not any(f.kind == "police" and f.town == town
                       for f in self.forces.values()):
                self._form_force("police", town)

    # -- supply ---------------------------------------------------------
    def _procure(self, force: Force) -> None:
        staff = max(0.0, force.staff_total)
        vehicles = force.stocks.get("vehicles", 0.0)
        targets = {
            "equipment": staff * 1.2 + 5.0,
            "vehicles": max(2.0, staff / 10.0),
            "fuel": vehicles * 5.0 + staff * 1.0,
            "food": staff * 5.0 + 10.0,
            "uniforms": staff * 0.5 + 2.0,
            "consumables": staff * 1.0 + 5.0,
        }
        for supply, target in targets.items():
            stock = force.stocks.get(supply, 0.0)
            if stock >= target or force.cash <= 0:
                continue
            deficit = target - stock
            affordable = force.cash / SUPPLY_PRICES[supply]
            buy = min(deficit, affordable)
            if buy <= 0:
                continue
            cost = buy * SUPPLY_PRICES[supply]
            force.cash -= cost
            force.procurement_total += cost
            force.stocks[supply] = stock + buy
            force.procured[supply] += buy

    def _consume(self, force: Force, deployed_staff: float) -> None:
        staff = force.staff_total
        vehicles = force.stocks.get("vehicles", 0.0)
        trainees = sum(c.count for c in force.trainees)
        requested = {
            "equipment": staff * 0.05,
            "vehicles": vehicles * 0.01,
            "fuel": vehicles * 0.5 + deployed_staff * 0.5,
            "food": staff * 1.0,
            "uniforms": staff * 0.02,
            "consumables": staff * 0.10,
        }
        worst = 1.0
        for supply, want in requested.items():
            have = force.stocks.get(supply, 0.0)
            used = min(have, want)
            force.stocks[supply] = have - used
            force.consumed[supply] += used
            if want > 0 and used < want:
                force.shortage_days[supply] = force.shortage_days.get(supply, 0) + 1
                worst = min(worst, used / want)
        # Trainees eat too: their food is inside staff food above
        # (staff_total includes trainees), so no double count.
        force.shortage_factor_today = worst

    # -- TC6 labour debit / release (design panel 4420-4429) ----------
    def _tc6_population(self, town: str) -> float:
        """Settlement-ledger population: labour supply / 0.45."""
        try:
            return float(self._labour_supply(town)) / 0.45
        except Exception:
            return float(self._place_population(town))

    def _debit_force(self, force: Force, n: float) -> float:
        """TC6 E1: debit n recruits (90/10 skilled/lab) to the ledger.

        Town forces debit their own town's ledger, headcount-capped
        so trainee cohorts stay integral: hire = min(n,
        floor(free_lab / 0.10), floor(free_skilled / 0.90)). The
        national military force (town == COUNTRY_NAME) debits every
        ledgered town proportionally to labour supply, recomputed
        per hire day, skilled-first capped per town; its hired
        total is fractional by construction. Returns the amount
        actually hired (0 when no headroom anywhere). The mirror
        moves with the debit, never at graduation.
        """
        if n <= 0:
            return 0.0
        want_sk = float(n) * 0.90
        want_lab = float(n) * 0.10
        if force.town == COUNTRY_NAME:
            towns = list(self.cw.ledgers)
            supplies = {}
            total_supply = 0.0
            for t in towns:
                try:
                    s = float(self._labour_supply(t))
                except Exception:
                    s = 0.0
                supplies[t] = s
                total_supply += s
            if total_supply <= 0:
                return 0.0
            hired_lab = 0.0
            hired_sk = 0.0
            for t in towns:
                w = supplies[t] / total_supply
                led = self.cw.ledgers[t]
                lab = min(want_lab * w, led.free_lab)
                sk = min(want_sk * w, led.free_skilled)
                if lab <= 0 and sk <= 0:
                    continue
                self.cw.debit_labour(t, lab, sk)
                hired_lab += lab
                hired_sk += sk
                cur = force.hired_by_town.get(t)
                if cur is None:
                    force.hired_by_town[t] = [lab, sk]
                else:
                    cur[0] += lab
                    cur[1] += sk
            force.hired_lab += hired_lab
            force.hired_sk += hired_sk
            return hired_lab + hired_sk
        led = self.cw.ledgers.get(force.town)
        if led is None:
            led = self.cw.ensure_settlement_ledger(
                force.town, self._tc6_population(force.town))
        hire_n = min(int(n), int(led.free_lab / 0.10),
                     int(led.free_skilled / 0.90))
        if hire_n <= 0:
            return 0.0
        hire_lab = hire_n * 0.10
        hire_sk = hire_n * 0.90
        self.cw.debit_labour(force.town, hire_lab, hire_sk)
        force.hired_lab += hire_lab
        force.hired_sk += hire_sk
        cur = force.hired_by_town.get(force.town)
        if cur is None:
            force.hired_by_town[force.town] = [hire_lab, hire_sk]
        else:
            cur[0] += hire_lab
            cur[1] += hire_sk
        return float(hire_n)

    def _release_force_mirror(self, force: Force, n: float) -> None:
        """TC6: release n people from the force mirror + ledgers.

        Proportional 90/10 split (the intake split). Town forces
        release to their town; the military releases proportionally
        across its hired_by_town apportionment, per bucket. Broken
        staff are never released here (held in the mirror); callers
        release killed and deserted only.
        """
        if n <= 0:
            return
        n = min(float(n), force.hired_lab + force.hired_sk)
        if n <= 0:
            return
        rel_lab = n * 0.10
        rel_sk = n * 0.90
        if force.town == COUNTRY_NAME:
            tot_lab = force.hired_lab
            tot_sk = force.hired_sk
            for t, (lab, sk) in list(force.hired_by_town.items()):
                r_lab = rel_lab * (lab / tot_lab) if tot_lab > 0 else 0.0
                r_sk = rel_sk * (sk / tot_sk) if tot_sk > 0 else 0.0
                if r_lab <= 0 and r_sk <= 0:
                    continue
                self.cw.release_labour(t, r_lab, r_sk)
                force.hired_by_town[t] = [lab - r_lab, sk - r_sk]
            force.hired_lab = max(0.0, force.hired_lab - rel_lab)
            force.hired_sk = max(0.0, force.hired_sk - rel_sk)
            return
        self.cw.release_labour(force.town, rel_lab, rel_sk)
        force.hired_lab = max(0.0, force.hired_lab - rel_lab)
        force.hired_sk = max(0.0, force.hired_sk - rel_sk)
        cur = force.hired_by_town.get(force.town)
        if cur is not None:
            cur[0] = max(0.0, cur[0] - rel_lab)
            cur[1] = max(0.0, cur[1] - rel_sk)

    def _release_force_full(self, force: Force) -> None:
        """TC6: release the force's entire mirror (closure)."""
        if force.town == COUNTRY_NAME:
            for t, (lab, sk) in list(force.hired_by_town.items()):
                self.cw.release_labour(t, lab, sk)
            force.hired_by_town = {}
        else:
            self.cw.release_labour(force.town, force.hired_lab,
                                   force.hired_sk)
            force.hired_by_town.pop(force.town, None)
        force.hired_lab = 0.0
        force.hired_sk = 0.0

    # -- force daily step ----------------------------------------------
    def _step_force(self, force: Force) -> None:
        base = self.bases.get(force.force_id)
        if force.status == "closed":
            return
        if force.status == "building":
            force.premises_days_remaining -= 1
            if base is not None:
                base.status = "building"
            if force.premises_days_remaining <= 0:
                force.status = "operating"
                force.formed_day = self.day
                if base is not None:
                    base.status = "operating"
                self.events.append(
                    f"Day {self.day}: force operating: {force.kind} "
                    f"in {force.town}")
            return
        # Recruitment into the training pipeline.
        if force.status != "distressed":
            trainees_now = sum(c.count for c in force.trainees)
            room = force.training_capacity - trainees_now
            if room > 0 and force.staff_total < force.target_staff:
                per_day = (RECRUIT_MILITARY_PER_DAY if force.kind == "military"
                           else RECRUIT_SETTLEMENT_PER_DAY if force.town not in TOWNS
                           else RECRUIT_POLICE_PER_DAY)
                recruit = min(room, per_day,
                              int(force.target_staff - force.staff_total))
                if recruit > 0:
                    # TC6 E1: debit the ledger (90/10) before
                    # intake; zero headroom -> recruit 0, retry
                    # next day. Trainees are paid and counted,
                    # so the debit is at intake, never at
                    # graduation.
                    recruit = self._debit_force(force, recruit)
                if recruit > 0:
                    # Uniform on entry, from stock (or shortage).
                    have = force.stocks.get("uniforms", 0.0)
                    used = min(have, float(recruit))
                    force.stocks["uniforms"] = have - used
                    force.consumed["uniforms"] += used
                    force.trainees.append(TraineeCohort(
                        count=recruit, entered_day=self.day))
        # Graduations.
        for cohort in list(force.trainees):
            if self.day - cohort.entered_day >= TRAINING_DAYS:
                quality = clamp(
                    0.65 + 0.35 * min(1.0, force.instructors / max(1, sum(
                        c.count for c in force.trainees))), 0.65, 1.0)
                force.trainees.remove(cohort)
                force.trained += cohort.count
                force.graduates_total += cohort.count
                force.training_quality_total += quality * cohort.count
        # Base condition and maintenance.
        if base is not None and base.status == "operating":
            maint = base.capacity * BASE_MAINT_PER_CAPACITY
            if force.cash >= maint:
                force.cash -= maint
                force.base_maint_total += maint
                base.maintenance_total += maint
                base.condition = clamp(base.condition - 0.002 + 0.005, 0.5, 1.0)
            else:
                base.condition = clamp(base.condition - 0.01, 0.5, 1.0)
            if force.staff_total > base.capacity:
                base.overcapacity_days += 1
        # Readiness (military) and equipment condition.
        if force.kind == "military":
            if force.shortage_factor_today >= 0.9:
                force.readiness = clamp(force.readiness + 0.01, 0.30, 1.0)
            else:
                force.readiness = clamp(force.readiness - 0.01, 0.30, 1.0)
        force.equipment_condition = clamp(
            force.equipment_condition - 0.001
            + (0.003 if force.cash > 0 else 0.0), 0.5, 1.0)
        # Budget: allocation, wages, prison, investigations.
        allocation = force.staff_total * ALLOCATION_PER_STAFF + BASE_GRANT_PER_DAY
        force.cash += allocation
        force.allocations_total += allocation
        wages = force.trained * WAGE_TRAINED + sum(
            c.count for c in force.trainees) * WAGE_TRAINEE
        force.cash -= wages
        force.wages_total += wages
        prison = self.prisons.get(force.force_id)
        if prison is not None:
            pop = self.prison_population(force.force_id)
            cost = pop * PRISON_COST_PER_INMATE_DAY
            force.cash -= cost
            force.prison_total += cost
            prison.cost_total += cost
            if pop > prison.capacity:
                prison.overcrowding_days += 1
        active_inv = sum(1 for c in self.cases.values()
                         if c.town == force.town and c.stage == "investigation")
        inv_cost = active_inv * INVESTIGATION_COST_PER_DAY
        force.cash -= inv_cost
        force.investigation_total += inv_cost
        self._procure(force)
        deployed = sum(d.staff for d in self.deployments
                       if d.status == "active" and d.town == force.town)
        self._consume(force, deployed)
        # Distress / closure.  Understaffing alone is NOT
        # distress: a force recruiting towards target is
        # expected to be below target, and counting it as
        # distress would pause recruitment forever (the
        # trap that stalled the first runs).  Distress is
        # cash insolvency or severe supply shortage.  A
        # distressed force can recover: if cash and supply
        # recover, distress days count back down and the
        # force returns to operating.  Understaffing is
        # reported separately (staff vs target), not as
        # distress.
        if force.cash < 0 or force.shortage_factor_today < 0.5:
            force.distress_days += 1
        else:
            force.distress_days = max(0, force.distress_days - 1)
            if force.status == "distressed" and force.distress_days == 0:
                force.status = "operating"
        if force.distress_days >= 5 and force.status == "operating":
            force.status = "distressed"
        if force.cash < -1000.0 and force.distress_days >= 10:
            # TC6: release the whole mirror before closing.
            self._release_force_full(force)
            force.status = "closed"
            self.events.append(
                f"Day {self.day}: force closed: {force.kind} in "
                f"{force.town} (cash ${force.cash:,.2f})")

    # -- logistics --------------------------------------------------------
    def _dispatch_shipment(self, origin: Force, dest: Force, supply: str,
                           quantity: float) -> Optional[Shipment]:
        if quantity <= 0 or origin.stocks.get(supply, 0.0) < quantity:
            return None
        origin.stocks[supply] -= quantity
        origin.shipped_out[supply] += quantity
        distances = self._settlement_distances()
        days = travel_days_between(origin.town, dest.town, distances)
        via = any(c.town == origin.town and c.status == "operating"
                  for c in getattr(self.trans, "companies", []) or [])
        ship = Shipment(
            shipment_id=self._next_id("ship"), origin_force_id=origin.force_id,
            dest_force_id=dest.force_id, supply=supply, quantity=quantity,
            days_remaining=days, dispatched_day=self.day, via_transport_company=via)
        self.shipments.append(ship)
        return ship

    def _step_shipments(self) -> None:
        for ship in list(self.shipments):
            if ship.status != "in_transit":
                continue
            ship.days_remaining -= 1
            if ship.days_remaining <= 0:
                ship.status = "delivered"
                dest = self.forces.get(ship.dest_force_id)
                if dest is not None:
                    dest.stocks[ship.supply] = dest.stocks.get(ship.supply, 0.0) + ship.quantity
                    dest.shipped_in[ship.supply] += ship.quantity

    def _resupply_cycle(self) -> None:
        if self.day % 10 != 0 or self.day in self._resupply_done_days:
            return
        self._resupply_done_days.add(self.day)
        military = next((f for f in self.forces.values()
                         if f.kind == "military" and f.status in ("operating", "distressed")), None)
        if military is None:
            return
        for force in list(self.forces.values()):
            if force.kind != "police" or force.status != "operating":
                continue
            # Only resupply a force that is actually below its
            # procurement target for that supply; otherwise stock
            # would balloon in small settlement forces.
            targets = {
                "food": force.staff_total * 5.0 + 10.0,
                "equipment": force.staff_total * 1.2 + 5.0,
            }
            for supply, qty in (("food", 20.0), ("equipment", 10.0)):
                if force.stocks.get(supply, 0.0) < targets[supply]:
                    self._dispatch_shipment(military, force, supply, qty)

    def _emergency_shipments(self) -> None:
        for force in list(self.forces.values()):
            if force.status != "operating":
                continue
            for supply in ("fuel", "food"):
                need = force.staff_total * (0.5 if supply == "fuel" else 1.0)
                if force.stocks.get(supply, 0.0) >= need:
                    continue
                donors = [f for f in self.forces.values()
                          if f.force_id != force.force_id and f.status == "operating"
                          and f.stocks.get(supply, 0.0) > need * 3]
                if not donors:
                    continue
                donor = max(donors, key=lambda f: f.stocks.get(supply, 0.0))
                self._dispatch_shipment(donor, force, supply,
                                        min(donor.stocks.get(supply, 0.0) / 2.0, need * 2))

    # -- cases --------------------------------------------------------------
    def prison_population(self, force_id: str) -> int:
        force = self.forces.get(force_id)
        if force is None:
            return 0
        return sum(1 for c in self.cases.values()
                   if c.town == force.town and c.stage == "prison"
                   and (c.release_day is None or c.release_day > self.day))

    def _import_backbone_crimes(self) -> None:
        try:
            disputes = self.comp.base.disputes
        except Exception:
            return
        # Tier A item 8 pre-pass (method-local): first OPERATING
        # police force per town, in forces order. Forces are not
        # mutated by this method (it only grows the imported-id
        # set and appends cases), so the map cannot go stale.
        # Note the status filter here: _advance_cases below has
        # none, and the two maps must not be confused.
        operating_police_by_town = {}
        for f in self.forces.values():
            if f.kind == "police" and f.status == "operating":
                operating_police_by_town.setdefault(f.town, f)
        for dispute in disputes:
            if dispute.entity_id in self._imported_dispute_ids:
                continue
            if not getattr(dispute, "is_crime", False):
                continue
            force = operating_police_by_town.get(dispute.town)
            if force is None:
                # Do NOT mark as imported: retry on a later day,
                # once a force in this town is operating.
                continue
            self._imported_dispute_ids.add(dispute.entity_id)
            case = SecurityCase(
                case_id=self._next_id("case"), town=dispute.town,
                kind=dispute.kind, source="backbone_dispute",
                filed_day=self.day, stage_day=self.day,
                backbone_dispute_id=dispute.entity_id)
            self.cases[case.case_id] = case

    def _patrol_cases(self) -> None:
        for force in list(self.forces.values()):
            if force.kind != "police" or force.status != "operating":
                continue
            # Patrol case rate scales with town population, so a
            # 1,000-person settlement does not generate cases at
            # the same rate as a 12,000-person town.
            pop = self._place_population(force.town)
            rate = 0.05 + 0.15 * clamp(pop / 12000.0, 0.0, 1.0)
            if md5_offset(f"patrol-{self.day}-{force.town}") < rate:
                kind = "white_collar" if md5_offset(
                    f"patrol-kind-{self.day}-{force.town}") < 0.20 else "petty_crime"
                case = SecurityCase(
                    case_id=self._next_id("case"), town=force.town,
                    kind=kind, source="patrol", filed_day=self.day,
                    stage_day=self.day)
                self.cases[case.case_id] = case

    def _advance_cases(self) -> None:
        # Tier A item 8 pre-pass (method-local): first police
        # force per town in forces order, and first prison per
        # town in prisons order. Deliberately NO status filter
        # on the force lookup — the original next() has none,
        # unlike _import_backbone_crimes. Forces, prisons, and
        # courts are not mutated by this method (only case
        # stages/outcomes and prison admission/release counters),
        # so the maps cannot go stale. _operating_court is
        # memoised per town for the same reason (courts are
        # frozen during this method).
        police_by_town = {}
        for f in self.forces.values():
            if f.kind == "police":
                police_by_town.setdefault(f.town, f)
        prison_by_town = {}
        for p in self.prisons.values():
            prison_by_town.setdefault(p.town, p)
        operating_court_by_town: Dict[str, bool] = {}

        def _has_operating_court(town: str) -> bool:
            if town not in operating_court_by_town:
                operating_court_by_town[town] = self._operating_court(town)
            return operating_court_by_town[town]

        for case in list(self.cases.values()):
            if case.stage in ("closed", "acquitted", "dismissed"):
                continue
            force = police_by_town.get(case.town)
            base = self.bases.get(force.force_id) if force else None
            patrol = force.patrol_effectiveness(base) if force else 0.0
            if case.stage == "detected":
                case.stage = "investigation"
                case.stage_day = self.day
            elif case.stage == "investigation":
                case.investigation_remaining -= 1
                if case.investigation_remaining <= 0:
                    arrest_p = clamp(0.45 + patrol / 100.0, 0.45, 0.90)
                    if md5_offset(f"arrest-{case.case_id}") < arrest_p:
                        case.stage = "arrested"
                        case.stage_day = self.day
                        case.court_remaining = COURT_DAYS
                    else:
                        case.stage = "closed"
                        case.outcome = "closed_insufficient_evidence"
            elif case.stage == "arrested":
                case.stage = "court"
                case.stage_day = self.day
            elif case.stage == "court":
                case.court_remaining -= 1
                if case.court_remaining <= 0:
                    guilty_p = 0.70 if _has_operating_court(case.town) else 0.60
                    if md5_offset(f"verdict-{case.case_id}") < guilty_p:
                        case.stage = "prison"
                        case.stage_day = self.day
                        case.sentence_days = 5 + int(md5_offset(
                            f"sentence-{case.case_id}") * 11)
                        case.release_day = self.day + case.sentence_days
                        case.outcome = "convicted"
                        prison = prison_by_town.get(case.town)
                        if prison is not None:
                            prison.admissions += 1
                    else:
                        case.stage = "acquitted"
                        case.outcome = "acquitted"
            elif case.stage == "prison":
                if case.release_day is not None and self.day >= case.release_day:
                    case.stage = "closed"
                    case.outcome = "released"
                    prison = prison_by_town.get(case.town)
                    if prison is not None:
                        prison.releases += 1

    # -- military deployments -------------------------------------------------
    def _military(self) -> Optional[Force]:
        return next((f for f in self.forces.values()
                     if f.kind == "military" and f.status in ("operating", "distressed")), None)

    def _trigger_deployments(self) -> None:
        military = self._military()
        if military is None or military.trained < 10:
            # No zero-staff deployments: the military must have
            # trained staff before it can deploy anyone.
            return
        # Crackdown: high grievance + recent cases, with cooldown.
        for town in TOWNS:
            if self._town_grievance(town) <= 0.85:
                continue
            recent = sum(1 for c in self.cases.values()
                         if c.town == town and c.filed_day >= self.day - 7)
            if recent < 2:
                continue
            if self.day - self._last_crackdown_day.get(town, -100) < 10:
                continue
            if any(d.town == town and d.status == "active"
                   for d in self.deployments):
                continue
            staff = min(30.0, military.trained)
            dep = Deployment(
                deployment_id=self._next_id("deploy"), kind="crackdown",
                town=town, start_day=self.day, days_remaining=3, staff=staff)
            self.deployments.append(dep)
            self._last_crackdown_day[town] = self.day
            military.loyalty = clamp(military.loyalty - 0.01, 0.0, 1.0)
            self.layer_grievance_effect += 0.05
            self.events.append(
                f"Day {self.day}: military crackdown deployment to {town} "
                f"(staff {staff:.0f}, 3 days)")
        # Relief: very high grievance, or a newly operating settlement.
        for town in self._places():
            if self.day - self._last_relief_day.get(town, -100) < 14:
                continue
            newly = any(s.name == town and s.status == "operating"
                        and (s.formed_day or 0) >= self.day - 2
                        for s in getattr(self.exp, "settlements", []) or [])
            if not (newly or self._town_grievance(town) > 0.92):
                continue
            if any(d.town == town and d.status == "active"
                   for d in self.deployments):
                continue
            staff = min(20.0, military.trained)
            dep = Deployment(
                deployment_id=self._next_id("deploy"), kind="relief",
                town=town, start_day=self.day, days_remaining=2, staff=staff)
            self.deployments.append(dep)
            self._last_relief_day[town] = self.day
            self.events.append(
                f"Day {self.day}: military relief deployment to {town} "
                f"(staff {staff:.0f}, 2 days)")
        # Engineering: a newly operating settlement, once each.
        for settlement in getattr(self.exp, "settlements", []) or []:
            if settlement.status != "operating" or settlement.name in self._engineering_done:
                continue
            staff = min(20.0, military.trained)
            dep = Deployment(
                deployment_id=self._next_id("deploy"), kind="engineering",
                town=settlement.name, start_day=self.day,
                days_remaining=2, staff=staff)
            self.deployments.append(dep)
            self._engineering_done.add(settlement.name)
            self.events.append(
                f"Day {self.day}: military engineering deployment to "
                f"{settlement.name} (staff {staff:.0f}, 2 days)")

    def _advance_deployments(self) -> None:
        military = self._military()
        for dep in list(self.deployments):
            if dep.status != "active":
                continue
            cost = dep.staff * DEPLOY_COST_PER_STAFF_DAY
            if military is not None:
                military.cash -= cost
                military.deployment_total += cost
            dep.cost_total += cost
            dep.tasks_completed += dep.staff / 5.0
            dep.days_remaining -= 1
            if dep.days_remaining <= 0:
                dep.status = "completed"

    # -- oversight ---------------------------------------------------------------
    def _trigger_oversight(self) -> None:
        for force in list(self.forces.values()):
            if force.status != "operating":
                continue
            threshold = 0.10 if force.loyalty < 0.85 else 0.03
            if md5_offset(f"oversight-{self.day}-{force.force_id}") >= threshold:
                continue
            roll = md5_offset(f"oversight-kind-{self.day}-{force.force_id}")
            kind = ("misconduct" if roll < 0.40 else "excessive_force"
                    if roll < 0.70 else "bribe_influence")
            payment = 0.0
            if kind == "bribe_influence":
                payment = round(50.0 + md5_offset(
                    f"bribe-{self.day}-{force.force_id}") * 150.0, 2)
            case = OversightCase(
                oversight_id=self._next_id("oversight"), force_id=force.force_id,
                town=force.town, kind=kind, filed_day=self.day, payment=payment)
            self.oversight_cases.append(case)

    def _advance_oversight(self) -> None:
        for case in list(self.oversight_cases):
            if case.outcome != "pending":
                continue
            case.investigation_remaining -= 1
            if case.investigation_remaining > 0:
                continue
            force = self.forces.get(case.force_id)
            if force is None:
                case.outcome = "cleared"
                continue
            if md5_offset(f"oversight-verdict-{case.oversight_id}") < 0.50:
                case.outcome = "sanctioned"
                case.fine = round(50.0 + md5_offset(
                    f"oversight-fine-{case.oversight_id}") * 150.0, 2)
                force.sanction_total += case.fine
                force.cash -= case.fine
                if force.trained > 5:
                    force.trained -= 1
                    # TC6: a sanctioned trained person leaves the
                    # mirror (proportional 90/10 release).
                    self._release_force_mirror(force, 1.0)
                force.loyalty = clamp(force.loyalty - 0.03, 0.0, 1.0)
                self.layer_trust_effect -= 0.05
                if case.kind == "bribe_influence":
                    # Flip the most recent arrested/court/prison
                    # case in this town: dismissed, inmate released.
                    # PRISON FIX (bail + prison package): when the
                    # flipped case was in prison, its release must
                    # be counted, or admissions - releases keeps
                    # counting an inmate the stage count no longer
                    # counts (register vs security gap, proved
                    # case-by-case: 3 prison flips = gap of 3 at
                    # day 360 on the pre-fix chain).  Arrested /
                    # court flips were never admitted, so they
                    # correctly add no release.
                    candidates = [c for c in self.cases.values()
                                  if c.town == case.town
                                  and c.stage in ("arrested", "court", "prison")]
                    if candidates:
                        target = max(candidates, key=lambda c: c.filed_day)
                        case.associated_case_id = target.case_id
                        was_prison = target.stage == "prison"
                        target.stage = "dismissed"
                        target.outcome = "dismissed_bribe"
                        target.dismissed_bribe = True
                        if target.release_day is not None:
                            target.release_day = self.day
                        if was_prison:
                            prison = next(
                                (p for p in self.prisons.values()
                                 if p.town == target.town), None)
                            if prison is not None:
                                prison.releases += 1
            else:
                case.outcome = "cleared"

    def _archive(self) -> None:
        """Forward-archive terminal records past the window.

        Cases: terminal stage and filed >= 90 days ago.  A case's
        lifespan before terminal status is bounded (3-day
        investigation + 2-day court + 5-15-day sentence), so
        filed+90 is safely post-terminal.  Oversight: decided
        outcome and filed >= 90 days ago.  Deployments:
        completed and started >= 90 days ago (duration 2-3
        days).  Shipments: delivered and dispatched >= 90 days
        ago (travel is a few days).  Counts/quantities are kept
        in the archived totals below; individual records are
        then no longer retrievable.
        """
        for case_id in list(self.cases):
            case = self.cases[case_id]
            if (case.stage in ("closed", "acquitted", "dismissed")
                    and self.day - case.filed_day >= ARCHIVE_WINDOW_DAYS):
                del self.cases[case_id]
                self._archived_cases += 1
                self._archived_cases_by_stage[case.stage] = \
                    self._archived_cases_by_stage.get(case.stage, 0) + 1
                self._archived_cases_by_kind[case.kind] = \
                    self._archived_cases_by_kind.get(case.kind, 0) + 1
                self._archived_cases_by_source[case.source] = \
                    self._archived_cases_by_source.get(case.source, 0) + 1
                if case.backbone_dispute_id:
                    self._archived_backbone_dispute_ids.add(
                        case.backbone_dispute_id)
        kept_over: List[OversightCase] = []
        for case in self.oversight_cases:
            if (case.outcome != "pending"
                    and self.day - case.filed_day >= ARCHIVE_WINDOW_DAYS):
                self._archived_oversight += 1
            else:
                kept_over.append(case)
        self.oversight_cases = kept_over
        kept_dep: List[Deployment] = []
        for dep in self.deployments:
            if (dep.status == "completed"
                    and self.day - dep.start_day >= ARCHIVE_WINDOW_DAYS):
                self._archived_deployments += 1
            else:
                kept_dep.append(dep)
        self.deployments = kept_dep
        kept_ship: List[Shipment] = []
        for ship in self.shipments:
            if (ship.status == "delivered"
                    and self.day - ship.dispatched_day >= ARCHIVE_WINDOW_DAYS):
                self._archived_shipments += 1
                self._archived_shipped_qty += ship.quantity
                self._archived_delivered_qty += ship.quantity
            else:
                kept_ship.append(ship)
        self.shipments = kept_ship

    @property
    def cases_total(self) -> int:
        """Generated cases: live + archived (exact)."""
        return len(self.cases) + self._archived_cases

    @property
    def oversight_total(self) -> int:
        return len(self.oversight_cases) + self._archived_oversight

    @property
    def deployments_total(self) -> int:
        return len(self.deployments) + self._archived_deployments

    # -- daily step ---------------------------------------------------------------
    def _step_war(self) -> None:
        """War Stage A daily step (gap-7 wiring + shootouts +
        skirmishes). Called after _advance_deployments so
        force steps (trained counts, shortage factors) are
        current for the day. With no radicals and no parents
        the layer no-ops, so existing worlds step unchanged.
        Lazy import avoids an import cycle (war.py imports
        security.py, not this module, but the layer is only
        needed once a parent group exists)."""
        from world_sim.war import WarLayer
        if self.war_layer is None:
            self.war_layer = WarLayer()
        self.war_layer.step(self)

    def step(self) -> None:
        self.day = self.base.day + 1
        self.base.step()
        self.day = self.base.day
        self._form_missing_forces()
        for force in list(self.forces.values()):
            self._step_force(force)
        self._step_shipments()
        self._resupply_cycle()
        self._emergency_shipments()
        self._import_backbone_crimes()
        self._patrol_cases()
        self._advance_cases()
        self._trigger_deployments()
        self._advance_deployments()
        self._step_war()
        self._trigger_oversight()
        self._advance_oversight()
        self._archive()

    def run(self, days: int) -> "SecurityForcesWorld":
        for _ in range(days):
            self.step()
        return self

    # -- totals --------------------------------------------------------------------
    @property
    def operating_forces(self) -> List[Force]:
        return [f for f in self.forces.values()
                if f.status in ("operating", "distressed")]

    @property
    def cases_by_stage(self) -> Dict[str, int]:
        out: Dict[str, int] = {}
        for case in self.cases.values():
            out[case.stage] = out.get(case.stage, 0) + 1
        for stage, count in self._archived_cases_by_stage.items():
            out[stage] = out.get(stage, 0) + count
        return out

    @property
    def total_prison_population(self) -> int:
        return sum(self.prison_population(f.force_id)
                   for f in self.forces.values() if f.kind == "police")

    def validate(self):
        checks: List[str] = []
        gaps: List[str] = []
        passed, base_checks, base_gaps = self.base.validate()
        checks.extend(base_checks)
        gaps.extend(base_gaps)
        for force in self.forces.values():
            if not force.cash_identity_ok():
                gaps.append(
                    f"force {force.force_id} ({force.kind} {force.town}) cash "
                    f"${force.cash:,.2f} breaks its budget identity")
            else:
                checks.append(
                    f"force {force.kind} {force.town}: cash "
                    f"${force.cash:,.2f} reconciles (seed "
                    f"${force.seed:,.0f} + allocations "
                    f"${force.allocations_total:,.2f} - costs)")
            for supply in SUPPLIES:
                expected = (force.initial_stocks.get(supply, 0.0)
                            + force.procured.get(supply, 0.0)
                            - force.consumed.get(supply, 0.0)
                            - force.shipped_out.get(supply, 0.0)
                            + force.shipped_in.get(supply, 0.0))
                actual = force.stocks.get(supply, 0.0)
                if abs(actual - expected) > 0.01:
                    gaps.append(
                        f"force {force.force_id} supply {supply}: stock "
                        f"{actual:.2f} != initial + procured - consumed "
                        f"- shipped out + shipped in ({expected:.2f})")
                if actual < -0.01:
                    gaps.append(
                        f"force {force.force_id} supply {supply} negative")
        for force in self.forces.values():
            if force.kind != "police":
                continue
            prison = self.prisons.get(force.force_id)
            if prison is None:
                continue
            pop = self.prison_population(force.force_id)
            if pop < 0:
                gaps.append(f"prison {prison.prison_id} negative population")
            checks.append(
                f"prison {force.town}: population {pop} / capacity "
                f"{prison.capacity:.0f}, admissions {prison.admissions}, "
                f"releases {prison.releases}")
        shipped = (sum(s.quantity for s in self.shipments)
                   + self._archived_shipped_qty)
        delivered = (sum(s.quantity for s in self.shipments
                         if s.status == "delivered")
                     + self._archived_delivered_qty)
        in_transit = shipped - delivered
        checks.append(
            f"security forces: {len(self.forces)} forces, "
            f"{len(self.operating_forces)} operating/distressed, "
            f"{self.cases_total} cases (live {len(self.cases)}, archived "
            f"{self._archived_cases}), prison population "
            f"{self.total_prison_population}, shipments {len(self.shipments) + self._archived_shipments} "
            f"({delivered:.0f} delivered, {in_transit:.0f} in transit), "
            f"deployments {self.deployments_total}, oversight "
            f"{self.oversight_total}; archived records are no longer "
            f"individually retrievable")
        return len(gaps) == 0, checks, gaps

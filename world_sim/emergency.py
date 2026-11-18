"""Emergency services for World-Sim, on top of the wiring backbone.

WRAP, PLUS A DOCUMENTED ACCOUNTING BOUNDARY
---------------------------------------------
This layer WRAPS ``world_sim/wiring.py`` (and, through it, the
vehicle / security-forces / god-mode / central-bank /
demographics / reporting / corruption / expansion / media /
transport / property / insurance / housing / families /
companies / courts / unified backbone).  It follows the
security-forces pattern: institutions around a service,
with a base, a training pipeline, supply stocks, a
reconciled budget, and a dispatch system — but it does NOT
rewrite backbone ledgers.

WHAT WAS MISSING, AND WHAT THIS ADDS
--------------------------------------
Before this layer, the first entry had police and a military, but
no fire service, no ambulance service, and no rescue
service at all.  Fire was literally an unpriced insurance
type: no recorded fire history, no invented rate, no
department to respond.  Medical emergencies had no
responder beyond a health-services demand number, accidents
had no responder beyond transport capacity, and rescue
needs had no responder at all.

This layer adds, per town (backbone towns plus operating
expansion settlements):
* A fire station, an ambulance station, and a rescue unit,
  each with staff drawn from (capped by) the town labour
  pool — never created population — a 5-day training
  pipeline, and a base/station with capacity, condition,
  and maintenance cost.
* Supply stocks per station — equipment, medical supplies,
  fuel, food, uniforms, consumables — with procurement,
  consumption per incident/staff-day, and shortages that
  reduce effectiveness.  Vehicles are a station vehicle
  count with condition (a documented ledger; the backbone
  vehicle layer is read for accident risk, never mutated).
* Incidents that EMERGE, never scripted: fires (risk rises
  as housing condition falls), medical emergencies (risk
  rises with the elderly share), accidents (risk rises with
  vehicles in transit and poor road condition), and rescue
  needs (risk rises with town grievance).  Each incident has
  a town, a severity 1–3, a response time in hours
  (distance / speed, road condition, staffing), and an
  outcome.  A dispatch system assigns the nearest available
  station of the matching service; when every station is at
  capacity the incident queues, and waiting worsens its
  outcome.  Incidents unanswered for more than 4 days fail.
* FIRE HISTORY: every fire incident is recorded in this
  layer's fire history (town, day, severity, damage,
  contained).  This CREATES the fire history insurance
  lacked — it does not price it.  Pricing fire insurance
  would be an insurance-layer decision, not claimed here.
* Binding effects, in this layer's ledgers (never added to
  a backbone total): fire damage to a layer housing-damage
  ledger (contained fires do a fifth of the counterfactual
  damage), medical failures recorded as layer-ledger
  deaths (abstract, NOT backbone population — backbone
  demographics deaths are a separate, demographic count
  and the two must never be summed), accident delays in
  hours, and rescued persons.  The counterfactual is
  documented: an uncontained fire does severity x 50
  damage units; a contained fire does severity x 10.

ACCOUNTING BOUNDARY (read this before claiming more)
----------------------------------------------------
Station cash, supply stocks, vehicle counts, and incident
outcomes are THIS layer's ledgers, seeded as documented
primitives (like the security-forces force seeds and the
central bank's reserves seed).  They are never added to a
backbone total, and backbone ledgers are never mutated:
staff are debited to the town labour ledger at intake (TC6,
capped by free_lab / free_skilled) and released on closure;
housing condition is READ from the housing layer, never
written; backbone vehicles are read for accident risk,
never dispatched by this layer; and layer medical deaths
are never added to demographics deaths.  Fire damage is a
layer ledger, not a backbone housing-stock write-down —
wiring it into backbone housing stocks would rewrite
ledgers that validate on their own identities, and is a
documented future hook, not claimed here.

No real LLM call, no voting, no god-mode interventions in
this run, no rollback, no second country (the first entry only).
Incidents, response, and outcomes remain abstract
simulation effects: no violent or graphic injury detail
is modelled or described.  Determinism: hashlib.md5,
never Python hash(), for every threshold and timing.
"""

from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from world_sim.wiring import WiringWorld
from world_sim.services import TOWNS, TOWN_POPULATION
from world_sim.transport import ROUTE_DISTANCE, VEHICLE_SPECS, route_key

# --- documented model parameters -----------------------------------
TRAINING_DAYS = 5
STATION_PREMISES_DAYS = 3
MAX_WAIT_DAYS = 4
ARCHIVE_WINDOW_DAYS = 90
WAGE_TRAINED = 2.0
WAGE_TRAINEE = 1.0
BASE_GRANT_PER_DAY = 20.0
ALLOCATION_PER_TARGET_STAFF = 2.0
BASE_MAINT_PER_CAPACITY = 0.05
TRAINEE_EFFECTIVENESS = 0.25
DISTRESS_GRACE_DAYS = 10

# service -> (seed backbone town, seed settlement, target divisor,
#             recruits/day, vehicle cost)
SERVICE_SPECS: Dict[str, Dict[str, float]] = {
    "fire": {"seed": 2000.0, "seed_settlement": 1000.0,
             "divisor": 400.0, "recruits": 2.0, "vehicle_cost": 300.0},
    "ambulance": {"seed": 1500.0, "seed_settlement": 800.0,
                  "divisor": 500.0, "recruits": 2.0, "vehicle_cost": 250.0},
    "rescue": {"seed": 1200.0, "seed_settlement": 600.0,
               "divisor": 800.0, "recruits": 1.0, "vehicle_cost": 200.0},
}
SERVICES = tuple(SERVICE_SPECS.keys())
# Incident kind -> service that answers it.
KIND_SERVICE = {"fire": "fire", "medical": "ambulance",
                "accident": "rescue", "rescue": "rescue"}

SUPPLY_PRICES = {"equipment": 2.0, "medical_supplies": 1.5, "fuel": 1.0,
                 "food": 0.5, "uniforms": 3.0, "consumables": 1.0}
SUPPLIES = tuple(SUPPLY_PRICES.keys())
# Essential supply per service: a shortage here cuts effectiveness.
ESSENTIAL = {"fire": "fuel", "ambulance": "medical_supplies",
             "rescue": "equipment"}


def clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))


def md5_offset(key: str) -> float:
    """Deterministic 0..1 offset from a string key (md5, never hash())."""
    digest = hashlib.md5(key.encode("utf-8")).hexdigest()
    return int(digest[:8], 16) / 0xFFFFFFFF


def distance_km(origin: str, dest: str, exp) -> float:
    """Route distance: transport system where both towns are in
    it, a settlement link distance where a settlement is
    involved, else a documented 60 km default leg."""
    if origin == dest:
        return 0.0
    try:
        dist = ROUTE_DISTANCE[route_key(origin, dest)]
        return float(dist)
    except Exception:
        pass
    for settlement in getattr(exp, "settlements", []) or []:
        for link in getattr(settlement, "links", []) or []:
            pair = {getattr(link, "origin", ""), settlement.name}
            if {origin, dest} <= pair or {origin, dest} == pair:
                return float(getattr(link, "distance_km", 0.0) or 60.0)
            if origin in pair and dest in pair:
                return float(getattr(link, "distance_km", 0.0) or 60.0)
    return 60.0


@dataclass
class TraineeCohort:
    count: int
    entered_day: int
    quality: float = 0.85


@dataclass
class Station:
    station_id: str
    service: str  # fire | ambulance | rescue
    town: str
    target_staff: float
    status: str = "building"  # building | operating | distressed | closed
    formed_day: Optional[int] = None
    premises_days_remaining: int = STATION_PREMISES_DAYS
    trained: float = 0.0
    trainees: List[TraineeCohort] = field(default_factory=list)
    # TC6 mirrors (design panel 4420-4429): amounts this station
    # has debited from the town ledger (all skilled: a lab share
    # would need a new Station field -- rejected). Debit at trainee
    # intake, release on closure.
    hired_lab: float = 0.0
    hired_sk: float = 0.0
    cash: float = 0.0
    seed: float = 0.0
    allocations_total: float = 0.0
    wages_total: float = 0.0
    procurement_total: float = 0.0
    base_maint_total: float = 0.0
    incident_cost_total: float = 0.0
    capacity: float = 0.0
    condition: float = 1.0
    vehicle_count: int = 0
    vehicle_condition: float = 0.90
    training_quality_total: float = 0.0
    graduates_total: int = 0
    distress_days: int = 0
    dispatched_today: int = 0
    shortage_days: Dict[str, int] = field(default_factory=dict)
    shortage_factor_today: float = 1.0
    stocks: Dict[str, float] = field(default_factory=dict)
    initial_stocks: Dict[str, float] = field(default_factory=dict)
    procured: Dict[str, float] = field(default_factory=dict)
    consumed: Dict[str, float] = field(default_factory=dict)

    @property
    def staff_total(self) -> float:
        return self.trained + sum(c.count for c in self.trainees)

    @property
    def training_quality_avg(self) -> float:
        if self.graduates_total <= 0:
            return 0.85
        return self.training_quality_total / self.graduates_total

    @property
    def daily_capacity(self) -> int:
        """Incidents a station can newly answer per day: one per
        10 trained staff, at least one.  This is what makes
        queueing real under load (proved in tests by overloading
        a station); in the run, capacity usually exceeds the
        per-service incident rate per town."""
        return max(1, int(self.trained // 10) + 1)

    def effectiveness(self) -> float:
        """Normalised 0..1 effectiveness: trained staff scaled
        by training quality, trainees at 0.25, over target,
        then equipment/vehicle condition and shortage."""
        if self.target_staff <= 0:
            return 0.0
        eff = (self.trained * self.training_quality_avg
               + sum(c.count for c in self.trainees) * TRAINEE_EFFECTIVENESS)
        eff = clamp(eff / self.target_staff, 0.0, 1.0)
        eff *= clamp(self.vehicle_condition, 0.5, 1.0)
        eff *= clamp(self.condition, 0.5, 1.0)
        eff *= clamp(self.shortage_factor_today, 0.5, 1.0)
        if self.status == "distressed":
            eff *= 0.5
        return round(eff, 4)

    def cash_identity_ok(self, tol: float = 1.0) -> bool:
        expected = (self.seed + self.allocations_total - self.wages_total
                    - self.procurement_total - self.base_maint_total
                    - self.incident_cost_total)
        return abs(self.cash - expected) <= tol


@dataclass
class Incident:
    incident_id: str
    kind: str  # fire | medical | accident | rescue
    town: str
    severity: int  # 1..3
    filed_day: int
    status: str = "queued"  # queued | responded | failed
    response_day: Optional[int] = None
    response_hours: float = 0.0
    responder_id: str = ""
    responder_town: str = ""
    wait_days: int = 0
    outcome: str = ""  # contained | treated | cleared | rescued |
    # failed_unanswered | failed_overwhelmed
    damage: float = 0.0
    damage_prevented: float = 0.0
    delay_hours: float = 0.0
    persons: int = 0  # rescued persons, or layer deaths (medical fail)


@dataclass
class FireRecord:
    town: str
    day: int
    severity: int
    damage: float
    contained: bool


def response_hours(origin: str, dest: str, exp, road_condition: float,
                   trained: float, target: float) -> float:
    """Response time in hours: same-town base 1h, else distance
    at 60 km/h slowed by road condition, plus a staffing
    penalty when trained staff are below target."""
    if origin == dest:
        travel = 1.0
    else:
        travel = (distance_km(origin, dest, exp) / 60.0) / max(0.5, road_condition)
    penalty = 0.0
    if target > 0:
        penalty = max(0.0, 1.0 - trained / target) * 2.0
    return round(travel + penalty, 2)


class EmergencyWorld:
    """WiringWorld + emergency services (fire / ambulance /
    rescue).  Backbone ledgers are mutated ONLY by the TC6
    labour debit (staff debited at intake, released on closure)."""

    def __init__(self, seed: int = 20261024, countries=None):
        self.seed = seed
        self.day = 0
        self.base = WiringWorld(seed=seed, countries=countries)
        self.cw = self.base.cw
        self.exp = self.base.exp
        self.trans = self.base.trans
        # Backbone aliases found by walking the wrap chain.
        self.demo = self._find("demo")
        self.housing = self._find("housing")
        self.svc = self._find("svc")
        self.gov = self._find("gov")
        self.vehicles = self.base.base  # VehiclesWorld
        self.events: List[str] = []
        # GRIEVANCE-TRUTH AUDIT: fallback flag (see _grievance).
        self.grievance_fallback_used: bool = False
        self.grievance_fallback_towns: List[str] = []
        self.stations: Dict[str, Station] = {}
        self.incidents: Dict[str, Incident] = {}
        self.fire_history: List[FireRecord] = []
        self._counter = 0
        self._first_events: set = set()
        # -- forward archival (forward pruning, NOT rollback) ----
        # Same 90-day window as courts/security: 3x the 30-day
        # fire pricing window, and an incident's lifespan before
        # terminal status is bounded (queued at most
        # MAX_WAIT_DAYS + 1, then responded/failed the same day
        # it is dispatched), so filed+90 is safely post-terminal.
        # Terminal incidents (responded/failed) past the window
        # leave self.incidents and are counted in the archived
        # totals below; their individual records are then NO
        # LONGER individually retrievable.  Queued incidents are
        # NEVER archived.  fire_history is NOT pruned: it is
        # already a compact FireRecord list, and downstream fire
        # pricing (30-day window filter) and the integration
        # fire-housing index depend on its order and length;
        # incidents_by_kind (live + archived) still equals
        # len(fire_history) for fire.  No verdict, outcome, or
        # money total is changed by archival.
        self._archived_incidents = 0
        self._archived_by_kind: Dict[str, int] = {}
        self._archived_by_town: Dict[str, int] = {}
        self._archived_by_outcome: Dict[str, int] = {}
        self._archived_response_sum = 0.0
        self._archived_response_count = 0
        # POPULATION TRAITS HOOK (2026-10-25): per-town bonus added
        # to the rescue incident probability, set by
        # world_sim/population_traits.py before each wrapped step
        # from the previous day's trait state.  Absent (default)
        # means bonus 0.0: exactly the old rule.
        self.rescue_risk_bonus_by_town: Dict[str, float] = {}
        # Layer totals (ledgers, never backbone totals).
        self.fire_damage_total = 0.0
        self.fire_damage_prevented = 0.0
        self.medical_treated = 0
        self.medical_layer_deaths = 0
        self.accident_delay_hours = 0.0
        self.rescued_persons = 0
        self.failed_rescue_persons = 0

    def _find(self, attr: str):
        obj = self.base
        seen = set()
        while obj is not None and id(obj) not in seen:
            seen.add(id(obj))
            if hasattr(obj, attr):
                return getattr(obj, attr)
            obj = getattr(obj, "base", None)
        return None

    def _next_id(self, prefix: str) -> str:
        self._counter += 1
        return f"{prefix}_{self._counter:04d}"

    def _event_once(self, key: str, text: str) -> None:
        if key not in self._first_events:
            self._first_events.add(key)
            self.events.append(text)

    # -- places / risk factors (read-only backbone reads) -----------
    def places(self) -> List[str]:
        places = list(TOWNS)
        for settlement in getattr(self.exp, "settlements", []) or []:
            if getattr(settlement, "status", "") == "operating" \
                    and settlement.name not in places:
                places.append(settlement.name)
        return places

    def _place_population(self, town: str) -> float:
        if town in TOWN_POPULATION:
            try:
                return float(self.exp.remaining_population(town))
            except Exception:
                return float(TOWN_POPULATION[town])
        for settlement in getattr(self.exp, "settlements", []) or []:
            if settlement.name == town:
                return float(getattr(settlement, "population", 0.0) or 0.0)
        return 0.0

    def _housing_condition(self, town: str) -> float:
        try:
            stock = self.housing.stocks[town]
            return float(stock.condition)
        except Exception:
            return 0.85

    def _elderly_share(self, town: str) -> float:
        try:
            tc = self.demo.cohorts[town]
            total = float(tc.total)
            if total <= 0:
                return 0.14
            return float(tc.counts.get("elderly", 0.0)) / total
        except Exception:
            return 0.14

    def _grievance(self, town: str) -> float:
        # GRIEVANCE-TRUTH AUDIT (D8 step 4): fallback is 0.0
        # with a flag, never a silent 0.5 (see health.py).
        # Settlement towns read the migration layer's MEASURED
        # value via the security hook (single truth, §2.1).
        try:
            return float(self.gov.town_grievance(town))
        except Exception:
            pass
        try:
            hook = self._find("settlement_grievance_by_town")
            if hook is not None and town in hook:
                return float(hook[town])
        except Exception:
            pass
        try:
            return float(self.cw.town_grievance(town))
        except Exception:
            self.grievance_fallback_used = True
            towns = getattr(self, "grievance_fallback_towns", None)
            if towns is None:
                towns = []
                self.grievance_fallback_towns = towns
            if town not in towns:
                towns.append(town)
            return 0.0

    def _road_condition(self, origin: str, dest: str) -> float:
        try:
            roads = self.vehicles.roads
            for key in ((origin, dest), (dest, origin)):
                if key in roads:
                    return float(roads[key].condition)
        except Exception:
            pass
        return 0.90

    def _vehicles_in_transit(self) -> int:
        try:
            return sum(1 for v in self.vehicles.vehicles.values()
                       if getattr(v, "location", "") == "in_transit")
        except Exception:
            return 0

    # -- incident emergence ------------------------------------------
    def incident_probability(self, kind: str, town: str) -> float:
        """Documented emergence risk per town per day."""
        if kind == "fire":
            return 0.22 + max(0.0, 0.90 - self._housing_condition(town)) * 0.5
        if kind == "medical":
            return 0.30 + self._elderly_share(town) * 0.8
        if kind == "accident":
            in_transit = self._vehicles_in_transit()
            road = self._road_condition(town, town)
            return 0.15 + min(0.20, in_transit / 200.0) + (1.0 - road) * 0.3
        # rescue
        # POPULATION TRAITS HOOK: bonus 0.0 by default; the total
        # is clamped to [0, 1] so it stays a probability.
        _bonus = float(self.rescue_risk_bonus_by_town.get(town, 0.0))
        return clamp(0.10 + clamp(self._grievance(town), 0.0, 1.0) * 0.10 + _bonus,
                     0.0, 1.0)

    def _generate_incidents(self) -> None:
        for town in self.places():
            for kind in ("fire", "medical", "accident", "rescue"):
                roll = md5_offset(f"incident|{town}|{kind}|{self.day}")
                if roll >= self.incident_probability(kind, town):
                    continue
                sev_roll = md5_offset(f"severity|{town}|{kind}|{self.day}")
                severity = 1 + int(sev_roll * 3)
                severity = min(3, max(1, severity))
                inc = Incident(
                    incident_id=self._next_id("inc"), kind=kind, town=town,
                    severity=severity, filed_day=self.day)
                self.incidents[inc.incident_id] = inc

    # -- stations ------------------------------------------------------
    def _ensure_stations(self) -> None:
        for town in self.places():
            pop = self._place_population(town)
            is_settlement = town not in TOWN_POPULATION
            for service, spec in SERVICE_SPECS.items():
                key = f"{service}|{town}"
                if key in self.stations:
                    continue
                target = max(3.0, pop / spec["divisor"]) if pop > 0 else 5.0
                seed = spec["seed_settlement"] if is_settlement else spec["seed"]
                st = Station(
                    station_id=self._next_id("stn"), service=service,
                    town=town, target_staff=float(target),
                    capacity=float(max(5.0, target * 1.2)),
                    cash=float(seed), seed=float(seed),
                    stocks={"equipment": 50.0, "medical_supplies": 50.0,
                            "fuel": 200.0, "food": 100.0, "uniforms": 20.0,
                            "consumables": 50.0})
                st.initial_stocks = dict(st.stocks)
                st.procured = {s: 0.0 for s in SUPPLIES}
                st.consumed = {s: 0.0 for s in SUPPLIES}
                st.vehicle_count = 1
                self.stations[key] = st

    def _train_and_staff(self, st: Station) -> None:
        if st.status == "closed":
            return
        if st.status == "building":
            st.premises_days_remaining -= 1
            if st.premises_days_remaining <= 0:
                st.status = "operating"
                st.formed_day = self.day
                self._event_once(
                    f"station_{st.service}_{st.town}",
                    f"Day {self.day}: {st.service} station operating "
                    f"in {st.town} (target staff {st.target_staff:.0f})")
            return
        # Graduate trainees whose pipeline finished.
        for cohort in list(st.trainees):
            if self.day - cohort.entered_day >= TRAINING_DAYS:
                st.trained += cohort.count
                st.training_quality_total += cohort.count * cohort.quality
                st.graduates_total += cohort.count
                st.trainees.remove(cohort)
        # Recruit up to the daily rate, capped by BOTH the staff
        # target and the labour supply.  (First version capped
        # only by labour supply, so staff ballooned far past
        # target — the iron town fire reached 116 vs a target of
        # 30 — wages outran allocations and stations closed.
        # Recruitment now stops at target.)
        if st.status in ("operating", "distressed"):
            # TC6 E4: all skilled; the room reads free_lab +
            # free_skilled fresh per station (the ledger IS the
            # shared town accumulator -- each station debits
            # immediately, the next re-reads).
            led = self.cw.ledgers.get(st.town)
            if led is None:
                led = self.cw.ensure_settlement_ledger(
                    st.town, self._labour_cap(st.town) / 0.45)
            free_total = led.free_lab + led.free_skilled
            room = max(0.0, min(st.target_staff, free_total) - st.staff_total)
            recruits = min(float(SERVICE_SPECS[st.service]["recruits"]), room,
                           led.free_skilled)
            if recruits >= 1 and sum(c.count for c in st.trainees) < max(5, int(st.target_staff // 4)):
                n = int(recruits)
                # TC6: debit at intake, before the trainee
                # is appended.
                self.cw.debit_labour(st.town, 0.0, float(n))
                st.hired_sk += float(n)
                quality = 0.75 + md5_offset(f"train|{st.station_id}|{self.day}") * 0.20
                st.trainees.append(TraineeCohort(count=n, entered_day=self.day,
                                                quality=quality))
                # Entry consumption: food + a uniform per recruit.
                for supply, qty in (("food", 1.0 * n), ("uniforms", 1.0 * n)):
                    take = min(st.stocks.get(supply, 0.0), qty)
                    st.stocks[supply] = st.stocks.get(supply, 0.0) - take
                    st.consumed[supply] = st.consumed.get(supply, 0.0) + take

    def _labour_cap(self, town: str) -> float:
        """Staff ceiling: demographics labour supply for the town
        (national supply for a national station — none here;
        all stations are town stations)."""
        try:
            tc = self.demo.cohorts[town]
            return float(tc.labour_supply)
        except Exception:
            return float(self._place_population(town) * 0.45)

    def _daily_costs(self, st: Station) -> None:
        if st.status == "closed":
            return
        st.dispatched_today = 0
        allocation = BASE_GRANT_PER_DAY + ALLOCATION_PER_TARGET_STAFF * st.target_staff
        st.allocations_total += allocation
        st.cash += allocation
        wages = st.trained * WAGE_TRAINED + sum(
            c.count for c in st.trainees) * WAGE_TRAINEE
        st.wages_total += wages
        st.cash -= wages
        maint = st.capacity * BASE_MAINT_PER_CAPACITY
        st.base_maint_total += maint
        st.cash -= maint
        # Vehicle maintenance restores a little condition.
        vmaint = st.vehicle_count * 2.0
        st.base_maint_total += vmaint
        st.cash -= vmaint
        st.vehicle_condition = min(0.95, st.vehicle_condition + 0.02)
        st.condition = min(1.0, st.condition + 0.005)
        # Food consumption per staff-day.
        food = 0.1 * st.staff_total
        take = min(st.stocks.get("food", 0.0), food)
        st.stocks["food"] = st.stocks.get("food", 0.0) - take
        st.consumed["food"] = st.consumed.get("food", 0.0) + take
        # Procurement: buy up to target stocks.
        # FOOD CHAIN (D8 step 11a): food is ordered against the
        # town food stock, not bought from the void -- same rule
        # as hospitals (see health.py _daily_costs).  Without a
        # food layer the old void purchase is unchanged.
        food_have = st.stocks.get("food", 0.0)
        if food_have < 100.0:
            buy = 100.0 - food_have
            orders = getattr(self.cw, "food_institution_orders", None) \
                if getattr(self.cw, "food_layer_active", False) else None
            if orders is not None:
                orders.setdefault(st.town, []).append((st, buy))
            else:
                cost = buy * SUPPLY_PRICES["food"]
                if st.cash >= cost:
                    st.stocks["food"] = food_have + buy
                    st.procured["food"] = st.procured.get("food", 0.0) + buy
                    st.procurement_total += cost
                    st.cash -= cost
        targets = {"equipment": st.target_staff * 2.0,
                   "medical_supplies": st.target_staff * 2.0,
                   "fuel": 200.0,
                   "uniforms": st.target_staff * 1.0,
                   "consumables": 50.0}
        for supply, target in targets.items():
            have = st.stocks.get(supply, 0.0)
            if have < target:
                buy = target - have
                cost = buy * SUPPLY_PRICES[supply]
                if st.cash >= cost:
                    st.stocks[supply] = have + buy
                    st.procured[supply] = st.procured.get(supply, 0.0) + buy
                    st.procurement_total += cost
                    st.cash -= cost
        # Shortage factor: essential supply at zero cuts effectiveness.
        essential = ESSENTIAL[st.service]
        if st.stocks.get(essential, 0.0) <= 0.0 or st.stocks.get("fuel", 0.0) <= 0.0 \
                or st.stocks.get("food", 0.0) <= 0.0:
            st.shortage_factor_today = 0.7
            for supply in SUPPLIES:
                if st.stocks.get(supply, 0.0) <= 0.0:
                    st.shortage_days[supply] = st.shortage_days.get(supply, 0) + 1
        else:
            st.shortage_factor_today = 1.0
        # Distress: cash insolvency, or severe shortage, for a grace period.
        if st.status in ("operating", "distressed") and (
                st.cash < 0 or st.shortage_factor_today < 1.0):
            st.distress_days += 1
            if st.distress_days >= DISTRESS_GRACE_DAYS and st.cash < 0:
                # TC6: release the whole mirror before closing.
                self.cw.release_labour(st.town, st.hired_lab, st.hired_sk)
                st.hired_lab = 0.0
                st.hired_sk = 0.0
                st.status = "closed"
                self.events.append(
                    f"Day {self.day}: {st.service} station in {st.town} "
                    f"closed after {st.distress_days} distress days "
                    f"(cash ${st.cash:,.2f})")
        elif st.cash >= 0:
            st.distress_days = 0

    # -- dispatch ------------------------------------------------------
    def _dispatch(self) -> None:
        # Oldest queued first, then today's incidents, by filed day.
        queued = [i for i in self.incidents.values() if i.status == "queued"]
        queued.sort(key=lambda i: (i.filed_day, i.incident_id))
        for inc in queued:
            service = KIND_SERVICE[inc.kind]
            candidates = []
            for st in self.stations.values():
                if st.service != service or st.status != "operating":
                    continue
                if st.dispatched_today >= st.daily_capacity:
                    continue
                dist = distance_km(st.town, inc.town, self.exp)
                candidates.append((dist, st))
            if not candidates:
                inc.wait_days += 1
                if inc.wait_days > MAX_WAIT_DAYS:
                    self._fail_incident(inc, "failed_unanswered")
                continue
            candidates.sort(key=lambda pair: pair[0])
            dist, st = candidates[0]
            road = self._road_condition(st.town, inc.town)
            hours = response_hours(st.town, inc.town, self.exp, road,
                                   st.trained, st.target_staff)
            inc.status = "responded"
            inc.response_day = self.day
            inc.response_hours = hours
            inc.responder_id = st.station_id
            inc.responder_town = st.town
            st.dispatched_today += 1
            st.vehicle_condition = max(0.5, st.vehicle_condition - 0.01)
            self._consume_incident(st, inc)
            self._resolve(inc, st)

    def _consume_incident(self, st: Station, inc: Incident) -> None:
        use = {"fire": {"equipment": 2.0, "fuel": 3.0},
               "medical": {"medical_supplies": 3.0, "fuel": 2.0},
               "accident": {"equipment": 2.0, "fuel": 2.0, "consumables": 1.0},
               "rescue": {"equipment": 2.0, "fuel": 2.0, "consumables": 1.0}}[inc.kind]
        cost = 0.0
        for supply, qty in use.items():
            take = min(st.stocks.get(supply, 0.0), qty)
            st.stocks[supply] = st.stocks.get(supply, 0.0) - take
            st.consumed[supply] = st.consumed.get(supply, 0.0) + take
            cost += take * SUPPLY_PRICES[supply]
        st.incident_cost_total += cost
        st.cash -= cost

    def _resolve(self, inc: Incident, st: Station) -> None:
        eff = st.effectiveness()
        # Success threshold: severity 1 needs 0.30, 2 needs 0.60,
        # 3 needs 0.90 — severity 3 requires near-perfect
        # conditions but is achievable (the first version used
        # 0.35 x severity, so severity 3 needed 1.05 against a
        # 1.0 effectiveness cap and could never succeed).
        success = eff >= 0.30 * inc.severity
        # Waiting worsens the outcome: each wait day adds 10
        # damage units to fires and a delay to accidents.
        if inc.kind == "fire":
            counterfactual = inc.severity * 50.0
            if success:
                inc.damage = inc.severity * 10.0 + inc.wait_days * 10.0
                inc.outcome = "contained"
            else:
                inc.damage = counterfactual + inc.wait_days * 10.0
                inc.outcome = "failed_overwhelmed"
            inc.damage_prevented = max(0.0, counterfactual - inc.damage)
            self.fire_damage_total += inc.damage
            self.fire_damage_prevented += inc.damage_prevented
            self.fire_history.append(FireRecord(
                town=inc.town, day=inc.filed_day, severity=inc.severity,
                damage=inc.damage, contained=success))
        elif inc.kind == "medical":
            if success:
                inc.outcome = "treated"
                self.medical_treated += 1
            else:
                inc.outcome = "failed_overwhelmed"
                # Layer-ledger death only (abstract, NOT backbone
                # demographics deaths — never summed with them).
                inc.persons = 1 if inc.severity >= 2 else 0
                self.medical_layer_deaths += inc.persons
        elif inc.kind == "accident":
            inc.delay_hours = inc.response_hours + (0.0 if success else 24.0)
            inc.outcome = "cleared" if success else "failed_overwhelmed"
            self.accident_delay_hours += inc.delay_hours
        else:  # rescue
            if success:
                inc.outcome = "rescued"
                inc.persons = inc.severity
                self.rescued_persons += inc.persons
            else:
                inc.outcome = "failed_overwhelmed"
                inc.persons = inc.severity
                self.failed_rescue_persons += inc.persons
        # Responded incidents are terminal: success or failure
        # both close the incident; only queued incidents stay open.
        if inc.outcome.startswith("failed"):
            inc.status = "failed"
        else:
            inc.status = "responded"

    def _fail_incident(self, inc: Incident, outcome: str) -> None:
        inc.status = "failed"
        inc.outcome = outcome
        if inc.kind == "fire":
            counterfactual = inc.severity * 50.0
            inc.damage = counterfactual + inc.wait_days * 10.0
            inc.damage_prevented = 0.0
            self.fire_damage_total += inc.damage
            self.fire_history.append(FireRecord(
                town=inc.town, day=inc.filed_day, severity=inc.severity,
                damage=inc.damage, contained=False))
        elif inc.kind == "medical":
            inc.persons = 1 if inc.severity >= 2 else 0
            self.medical_layer_deaths += inc.persons
        elif inc.kind == "accident":
            inc.delay_hours = 48.0
            self.accident_delay_hours += inc.delay_hours
        else:
            inc.persons = inc.severity
            self.failed_rescue_persons += inc.persons

    def _archive_incidents(self) -> None:
        """Forward-archive terminal incidents past the window."""
        kept: Dict[str, Incident] = {}
        for inc in self.incidents.values():
            if (inc.status in ("responded", "failed")
                    and self.day - inc.filed_day >= ARCHIVE_WINDOW_DAYS):
                self._archived_incidents += 1
                self._archived_by_kind[inc.kind] = \
                    self._archived_by_kind.get(inc.kind, 0) + 1
                self._archived_by_town[inc.town] = \
                    self._archived_by_town.get(inc.town, 0) + 1
                key = inc.outcome or inc.status
                self._archived_by_outcome[key] = \
                    self._archived_by_outcome.get(key, 0) + 1
                if inc.response_day is not None:
                    self._archived_response_sum += inc.response_hours
                    self._archived_response_count += 1
            else:
                kept[inc.incident_id] = inc
        self.incidents = kept

    @property
    def incidents_total(self) -> int:
        """Generated incidents: live + archived (exact)."""
        return len(self.incidents) + self._archived_incidents

    # -- step / run ------------------------------------------------------
    def step(self) -> None:
        self.day += 1
        self.base.step()
        self.day = self.base.day
        self._ensure_stations()
        for st in list(self.stations.values()):
            self._train_and_staff(st)
        self._generate_incidents()
        self._dispatch()
        for st in list(self.stations.values()):
            self._daily_costs(st)
        self._archive_incidents()

    def run(self, days: int) -> "EmergencyWorld":
        for _ in range(days):
            self.step()
        return self

    # -- totals / validation ---------------------------------------------
    @property
    def operating_stations(self) -> List[Station]:
        return [s for s in self.stations.values() if s.status == "operating"]

    @property
    def incidents_by_kind(self) -> Dict[str, int]:
        out: Dict[str, int] = {}
        for inc in self.incidents.values():
            out[inc.kind] = out.get(inc.kind, 0) + 1
        for kind, count in self._archived_by_kind.items():
            out[kind] = out.get(kind, 0) + count
        return out

    @property
    def incidents_by_town(self) -> Dict[str, int]:
        out: Dict[str, int] = {}
        for inc in self.incidents.values():
            out[inc.town] = out.get(inc.town, 0) + 1
        for town, count in self._archived_by_town.items():
            out[town] = out.get(town, 0) + count
        return out

    @property
    def incidents_by_outcome(self) -> Dict[str, int]:
        out: Dict[str, int] = {}
        for inc in self.incidents.values():
            out[inc.outcome or inc.status] = out.get(inc.outcome or inc.status, 0) + 1
        for outcome, count in self._archived_by_outcome.items():
            out[outcome] = out.get(outcome, 0) + count
        return out

    @property
    def avg_response_hours(self) -> float:
        responded = [i.response_hours for i in self.incidents.values()
                     if i.response_day is not None]
        total = sum(responded) + self._archived_response_sum
        count = len(responded) + self._archived_response_count
        if not count:
            return 0.0
        return round(total / count, 2)

    @property
    def queued_incidents(self) -> int:
        return sum(1 for i in self.incidents.values() if i.status == "queued")

    def validate(self):
        checks: List[str] = []
        gaps: List[str] = []
        passed, base_checks, base_gaps = self.base.validate()
        checks.extend(base_checks)
        gaps.extend(base_gaps)
        for st in self.stations.values():
            if not st.cash_identity_ok():
                gaps.append(
                    f"station {st.service} {st.town}: cash "
                    f"${st.cash:,.2f} breaks its budget identity")
            else:
                checks.append(
                    f"station {st.service} {st.town}: cash "
                    f"${st.cash:,.2f} reconciles (seed "
                    f"${st.seed:,.0f} + allocations "
                    f"${st.allocations_total:,.2f} - costs)")
            for supply in SUPPLIES:
                expected = (st.initial_stocks.get(supply, 0.0)
                            + st.procured.get(supply, 0.0)
                            - st.consumed.get(supply, 0.0))
                actual = st.stocks.get(supply, 0.0)
                if abs(actual - expected) > 0.01:
                    gaps.append(
                        f"station {st.station_id} supply {supply}: "
                        f"stock {actual:.2f} != initial + procured "
                        f"- consumed ({expected:.2f})")
                if actual < -0.01:
                    gaps.append(
                        f"station {st.station_id} supply {supply} negative")
        # Incident accounting: every incident is responded,
        # failed, or still queued — nothing lost.  Archived
        # incidents are all responded/failed, so they count
        # toward both total and accounted.
        total = self.incidents_total
        accounted = (sum(1 for i in self.incidents.values()
                         if i.status in ("responded", "failed"))
                     + self._archived_incidents
                     + self.queued_incidents)
        if accounted != total:
            gaps.append(
                f"incident accounting: {accounted} accounted of {total}")
        else:
            checks.append(f"incidents accounted: {total} total "
                          f"(live {len(self.incidents)}, archived "
                          f"{self._archived_incidents}), "
                          f"{self.queued_incidents} still queued; archived "
                          f"records are no longer individually retrievable")
        # Fire history matches fire incidents exactly.
        fires = self.incidents_by_kind.get("fire", 0)
        if len(self.fire_history) != fires:
            gaps.append(
                f"fire history: {len(self.fire_history)} records vs "
                f"{fires} fire incidents")
        else:
            checks.append(f"fire history: {len(self.fire_history)} records "
                          f"for {fires} fire incidents")
        return (len(gaps) == 0 and passed), checks, gaps

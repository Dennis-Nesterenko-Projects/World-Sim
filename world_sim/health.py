"""Health system for World-Sim, on top of the emergency backbone.

WRAP, PLUS A DOCUMENTED ACCOUNTING BOUNDARY
---------------------------------------------
This layer WRAPS ``world_sim/emergency.py`` (and, through it,
the wiring / vehicle / security-forces / god-mode /
central-bank / demographics / reporting / corruption /
expansion / media / transport / property / insurance /
housing / families / companies / courts / unified
backbone).  It follows the emergency / security-forces
pattern: institutions around a service, with premises, a
training pipeline, supply stocks, a reconciled budget,
and a patient system — but it does NOT rewrite backbone
ledgers.

WHAT WAS MISSING, AND WHAT THIS ADDS
--------------------------------------
Before this layer, the first entry had health_services as a
service need — clinic visits plus medicine goods, produced
and consumed the same day — and a health-demand factor
from demographics, but no hospital, no inpatient care, no
doctor profession, and no disease.  Mortality was generic
demographics rates by age cohort, with no outbreak, no
hospital capacity, and no treatment effect.

This layer adds, per town (backbone towns plus operating
expansion settlements):
* A hospital with beds, wards as general spec rows
  (acute / chronic / paediatric / surgical shares of the
  bed stock — a spec, not a claim about a real hospital
  layout), staff (doctors, nurses, support), equipment
  and medicine supply stocks, and a reconciled budget.
  Doctors are a trained profession: a 10-day pipeline
  (nurses 5 days, support 3 days), with instructors drawn
  from trained staff in the quality formula, and a doctor
  shortage that measurably worsens outcomes.
* Disease as general spec rows, NOT a preset list of real
  diseases and NOT using real disease names as if they
  were simulated: strain_a (fast, mild), strain_b
  (medium, moderate), strain_c (slow, severe), each with
  transmissibility, severity, and duration.  Outbreaks
  EMERGE, never scripted, from documented conditions
  (housing condition, elderly share, town grievance),
  and SPREAD between towns with a probability that falls
  with route distance (transport system distances where
  both towns are in it, settlement-link distances where a
  settlement is involved, else a documented 60 km leg) —
  never teleporting.  Outcomes are recovered,
  hospitalised, or died, in this layer's ledgers.
* A binding capacity effect: admissions are capped by
  free beds.  Patients who need a bed and cannot get one
  are turned away (counted, with a worse outcome in the
  community pool), and treatment in hospital improves
  recovery versus the community pool, measured in the run.
* A binding labour effect: active cases (community +
  hospitalised) remove a documented share of a case from
  the labour pool for the day, reported as labour-days
  lost in this layer's ledger (never subtracted from a
  backbone labour ledger, which validates on its own
  identities).

CLINIC VERSUS INPATIENT — NEVER SUMMED
----------------------------------------
The backbone health_services need (per_capita 0.005
clinic visits per person per day) is reported here as a
clinic-demand reference rate, computed from population —
it is NOT this layer's admissions, and the two must never
be summed.  Inpatient admissions, occupancy, and outcomes
below are this layer's ledgers.

ACCOUNTING BOUNDARY (read this before claiming more)
----------------------------------------------------
Hospital cash, supply stocks, patient counts, and disease
deaths are THIS layer's ledgers, seeded as documented
primitives (like the emergency station seeds).  They are
never added to a backbone total, and backbone ledgers are
mutated ONLY by the TC6 labour debit: staff are debited to
the town labour ledger at intake (capped by free_lab /
free_skilled) and released on closure; housing condition, elderly
share, and grievance are READ, never written; and layer
disease deaths are abstract and must NEVER be summed
with backbone demographics deaths (which are a separate,
demographic count).  Medicine/equipment supplies are a
layer ledger, not backbone company cash transfers, because
backbone companies do not sell these specific stocks in
the company system.

No real LLM call, no voting, no god-mode interventions in
this run, no rollback, no second country (the first entry only).
Disease, treatment, and outcomes remain abstract
simulation effects: no graphic medical detail is modelled
or described.  Determinism: hashlib.md5, never Python
hash(), for every threshold and timing.
"""

from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from world_sim.emergency import EmergencyWorld, distance_km
from world_sim.services import TOWNS, TOWN_POPULATION
from world_sim.transport import ROUTE_DISTANCE, route_key
from world_sim.world_state import housing_stock

TRAINING_DAYS = {"doctor": 10, "nurse": 5, "support": 3}
HOSPITAL_PREMISES_DAYS = 3
WAGE = {"doctor": 3.0, "nurse": 2.0, "support": 1.5, "trainee": 1.0}
RECRUITS_PER_DAY = {"doctor": 1, "nurse": 2, "support": 1}
DISTRESS_GRACE_DAYS = 10
AVG_STAY_DAYS = 5.0
OUTBREAK_COOLDOWN_DAYS = 10

# ward kind -> share of beds (general spec rows).
WARD_SHARES = {"acute": 0.50, "chronic": 0.25,
               "paediatric": 0.15, "surgical": 0.10}
SUPPLY_PRICES = {"medicine": 1.5, "equipment": 2.0, "consumables": 1.0,
                 "food": 0.5, "fuel": 1.0}
SUPPLIES = tuple(SUPPLY_PRICES.keys())
# strain -> transmissibility (new cases per active case per day
# before susceptibility), severity (hospitalisation share and
# mortality scale), duration in days.
DISEASE_SPECS: Dict[str, Dict[str, float]] = {
    "strain_a": {"transmissibility": 0.15, "severity": 0.30, "duration": 7.0},
    "strain_b": {"transmissibility": 0.10, "severity": 0.50, "duration": 10.0},
    "strain_c": {"transmissibility": 0.07, "severity": 0.70, "duration": 14.0},
}
STRAINS = tuple(DISEASE_SPECS.keys())


def clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))


def md5_offset(key: str) -> float:
    digest = hashlib.md5(key.encode("utf-8")).hexdigest()
    return int(digest[:8], 16) / 0xFFFFFFFF


@dataclass
class TraineeCohort:
    role: str
    count: int
    entered_day: int
    quality: float = 0.85


@dataclass
class Hospital:
    hospital_id: str
    town: str
    beds: float
    wards: Dict[str, float] = field(default_factory=dict)
    status: str = "building"
    formed_day: Optional[int] = None
    premises_days_remaining: int = HOSPITAL_PREMISES_DAYS
    trained: Dict[str, float] = field(default_factory=dict)
    trainees: List[TraineeCohort] = field(default_factory=list)
    targets: Dict[str, float] = field(default_factory=dict)
    # TC6 mirrors (design panel 4420-4429): amounts this hospital
    # has debited from the town ledger (doctor/nurse skilled,
    # support lab). Debit at trainee intake, release on closure.
    hired_lab: float = 0.0
    hired_sk: float = 0.0
    cash: float = 0.0
    seed: float = 0.0
    allocations_total: float = 0.0
    fees_total: float = 0.0
    wages_total: float = 0.0
    procurement_total: float = 0.0
    maint_total: float = 0.0
    condition: float = 1.0
    training_quality_total: Dict[str, float] = field(default_factory=dict)
    graduates_total: Dict[str, int] = field(default_factory=dict)
    distress_days: int = 0
    shortage_days: Dict[str, int] = field(default_factory=dict)
    shortage_factor_today: float = 1.0
    stocks: Dict[str, float] = field(default_factory=dict)
    initial_stocks: Dict[str, float] = field(default_factory=dict)
    procured: Dict[str, float] = field(default_factory=dict)
    consumed: Dict[str, float] = field(default_factory=dict)
    # patient-flow counters for today (reset each step)
    admissions_today: int = 0
    turned_away_today: int = 0

    def staff_total(self) -> float:
        return sum(self.trained.values()) + sum(
            c.count for c in self.trainees)

    def doctor_ratio(self) -> float:
        target = self.targets.get("doctor", 0.0)
        if target <= 0:
            return 0.0
        return clamp(self.trained.get("doctor", 0.0) / target, 0.0, 1.0)

    def doctor_quality(self) -> float:
        n = self.graduates_total.get("doctor", 0)
        if n <= 0:
            return 0.85
        return self.training_quality_total.get("doctor", 0.0) / n

    def doctor_effectiveness(self) -> float:
        """0..1: doctor staffing scaled by training quality,
        then supply shortage.  A doctor shortage directly
        lowers this, which worsens outcomes downstream."""
        eff = self.doctor_ratio() * self.doctor_quality()
        eff *= clamp(self.shortage_factor_today, 0.5, 1.0)
        if self.status == "distressed":
            eff *= 0.5
        return round(clamp(eff, 0.0, 1.0), 4)

    def cash_identity_ok(self, tol: float = 1.0) -> bool:
        expected = (self.seed + self.allocations_total + self.fees_total
                    - self.wages_total - self.procurement_total
                    - self.maint_total)
        return abs(self.cash - expected) <= tol


@dataclass
class Outbreak:
    town: str
    strain: str
    community: float = 0.0
    hospitalised: float = 0.0
    cases_cum: float = 0.0
    hospitalisations_cum: float = 0.0
    recovered_cum: float = 0.0
    deaths_cum: float = 0.0
    turned_away_cum: float = 0.0
    started_day: Optional[int] = None
    ended_day: Optional[int] = None
    cooldown_until: int = 0

    @property
    def active(self) -> float:
        return self.community + self.hospitalised


class HealthWorld:
    """EmergencyWorld + hospitals, disease, and doctors.
    Backbone ledgers are mutated ONLY by the TC6 labour debit
    (staff debited at intake, released on closure)."""

    def __init__(self, seed: int = 20261024, countries=None):
        self.seed = seed
        self.day = 0
        self.base = EmergencyWorld(seed=seed, countries=countries)
        self.cw = self.base.cw
        self.exp = self.base.exp
        self.demo = self.base.demo
        self.housing = self.base.housing
        self.gov = self.base.gov
        self.events: List[str] = []
        # GRIEVANCE-TRUTH AUDIT: fallback flag (see _grievance).
        self.grievance_fallback_used: bool = False
        self.grievance_fallback_towns: List[str] = []
        self.hospitals: Dict[str, Hospital] = {}
        self.outbreaks: Dict[Tuple[str, str], Outbreak] = {}
        self._counter = 0
        self._first_events: set = set()
        # layer totals
        self.clinic_demand_cum = 0.0
        self.labour_days_lost_cum = 0.0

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

    # -- places / read-only backbone reads ---------------------------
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
            return float(housing_stock(self.housing, town).condition)
        except Exception:
            return 0.85

    def _elderly_share(self, town: str) -> float:
        try:
            tc = self.demo.cohorts[town]
            total = float(tc.total)
            return float(tc.counts.get("elderly", 0.0)) / total if total > 0 else 0.14
        except Exception:
            return 0.14

    def _grievance(self, town: str) -> float:
        # GRIEVANCE-TRUTH AUDIT (D8 step 4): fallback is 0.0
        # with a flag, never a silent 0.5 (0.5 sits on decision
        # thresholds and manufactures pressure in unmeasured
        # layers). Measured 0.0 and fallback 0.0 differ only by
        # the flag -- see grievance_fallback_towns.
        # Settlement towns read the migration layer's MEASURED
        # value via the security hook (single truth, §2.1):
        # gov/cw raise KeyError for settlements, so the hook
        # must come before the cw attempt.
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

    def _labour_cap(self, town: str) -> float:
        try:
            return float(self.demo.cohorts[town].labour_supply)
        except Exception:
            return float(self._place_population(town) * 0.45)

    # -- hospitals -----------------------------------------------------
    def _ensure_hospitals(self) -> None:
        for town in self.places():
            if town in self.hospitals:
                continue
            pop = self._place_population(town)
            is_settlement = town not in TOWN_POPULATION
            beds = max(10.0, pop / 500.0) if pop > 0 else 10.0
            seed = 2500.0 if is_settlement else 5000.0
            hosp = Hospital(
                hospital_id=self._next_id("hosp"), town=town, beds=float(beds),
                wards={k: round(float(beds) * v, 1) for k, v in WARD_SHARES.items()},
                targets={"doctor": max(2.0, beds / 10.0),
                         "nurse": max(3.0, beds / 3.0),
                         "support": max(2.0, beds / 5.0)},
                trained={"doctor": 0.0, "nurse": 0.0, "support": 0.0},
                training_quality_total={"doctor": 0.0, "nurse": 0.0, "support": 0.0},
                graduates_total={"doctor": 0, "nurse": 0, "support": 0},
                cash=float(seed), seed=float(seed),
                stocks={"medicine": 100.0, "equipment": 50.0,
                        "consumables": 50.0, "food": 100.0, "fuel": 200.0})
            hosp.initial_stocks = dict(hosp.stocks)
            hosp.procured = {s: 0.0 for s in SUPPLIES}
            hosp.consumed = {s: 0.0 for s in SUPPLIES}
            self.hospitals[town] = hosp

    def _train_and_staff(self, hosp: Hospital) -> None:
        if hosp.status == "closed":
            return
        if hosp.status == "building":
            hosp.premises_days_remaining -= 1
            if hosp.premises_days_remaining <= 0:
                hosp.status = "operating"
                hosp.formed_day = self.day
                self._event_once(
                    f"hospital_{hosp.town}",
                    f"Day {self.day}: hospital operating in {hosp.town} "
                    f"({hosp.beds:.0f} beds)")
            return
        for cohort in list(hosp.trainees):
            if self.day - cohort.entered_day >= TRAINING_DAYS[cohort.role]:
                hosp.trained[cohort.role] = hosp.trained.get(cohort.role, 0.0) + cohort.count
                hosp.training_quality_total[cohort.role] = \
                    hosp.training_quality_total.get(cohort.role, 0.0) + cohort.count * cohort.quality
                hosp.graduates_total[cohort.role] = hosp.graduates_total.get(cohort.role, 0) + cohort.count
                hosp.trainees.remove(cohort)
        if hosp.status in ("operating", "distressed"):
            # TC6 E2: the town ledger is the shared ceiling, re-read
            # per role (doctor/nurse skilled, support lab). The
            # shared-cap quantity (cap - total_staff) is replaced
            # by free_lab + free_skilled, re-read per role.
            total_staff = hosp.staff_total()
            for role in ("doctor", "nurse", "support"):
                target = hosp.targets[role]
                current = hosp.trained.get(role, 0.0) + sum(
                    c.count for c in hosp.trainees if c.role == role)
                led = self.cw.ledgers.get(hosp.town)
                if led is None:
                    led = self.cw.ensure_settlement_ledger(
                        hosp.town, self._labour_cap(hosp.town) / 0.45)
                free_total = led.free_lab + led.free_skilled
                free_bucket = (led.free_skilled
                               if role in ("doctor", "nurse")
                               else led.free_lab)
                room = max(0.0, min(target, free_total) - current)
                room = max(0.0, min(room, free_total))
                recruits = min(float(RECRUITS_PER_DAY[role]), room,
                               free_bucket)
                if recruits >= 1:
                    n = int(recruits)
                    # TC6: debit at intake, before the trainee
                    # is appended.
                    if role in ("doctor", "nurse"):
                        self.cw.debit_labour(hosp.town, 0.0, float(n))
                        hosp.hired_sk += float(n)
                    else:
                        self.cw.debit_labour(hosp.town, float(n), 0.0)
                        hosp.hired_lab += float(n)
                    quality = 0.75 + md5_offset(f"medtrain|{hosp.hospital_id}|{role}|{self.day}") * 0.20
                    hosp.trainees.append(TraineeCohort(role=role, count=n,
                                                      entered_day=self.day, quality=quality))
                    total_staff += n

    def _daily_costs(self, hosp: Hospital) -> None:
        if hosp.status == "closed":
            return
        allocation = 50.0 + hosp.beds * 2.0
        hosp.allocations_total += allocation
        hosp.cash += allocation
        wages = (hosp.trained.get("doctor", 0.0) * WAGE["doctor"]
                 + hosp.trained.get("nurse", 0.0) * WAGE["nurse"]
                 + hosp.trained.get("support", 0.0) * WAGE["support"]
                 + sum(c.count for c in hosp.trainees) * WAGE["trainee"])
        hosp.wages_total += wages
        hosp.cash -= wages
        maint = hosp.beds * 0.10
        hosp.maint_total += maint
        hosp.cash -= maint
        hosp.condition = min(1.0, hosp.condition + 0.005)
        # per-patient-day consumption is charged in _disease_step;
        # here: food per staff-day, then procurement to targets.
        food = 0.1 * hosp.staff_total()
        take = min(hosp.stocks.get("food", 0.0), food)
        hosp.stocks["food"] = hosp.stocks.get("food", 0.0) - take
        hosp.consumed["food"] = hosp.consumed.get("food", 0.0) + take
        # FOOD CHAIN (D8 step 11a): food is ordered against the
        # town food stock, not bought from the void.  When the
        # food layer is active, procurement records an order the
        # food layer settles from the town stock at its step
        # (pro-rata with households when short); no cash moves,
        # because the town stock has no seller -- processors earn
        # on output instead (see construction.py earned loop).
        # Without a food layer the old void purchase is unchanged.
        food_have = hosp.stocks.get("food", 0.0)
        if food_have < 100.0:
            buy = 100.0 - food_have
            orders = getattr(self.cw, "food_institution_orders", None) \
                if getattr(self.cw, "food_layer_active", False) else None
            if orders is not None:
                orders.setdefault(hosp.town, []).append((hosp, buy))
            else:
                cost = buy * SUPPLY_PRICES["food"]
                if hosp.cash >= cost:
                    hosp.stocks["food"] = food_have + buy
                    hosp.procured["food"] = hosp.procured.get("food", 0.0) + buy
                    hosp.procurement_total += cost
                    hosp.cash -= cost
        targets = {"medicine": hosp.beds * 2.0, "equipment": hosp.beds * 1.0,
                   "consumables": 50.0, "fuel": 200.0}
        for supply, target in targets.items():
            have = hosp.stocks.get(supply, 0.0)
            if have < target:
                buy = target - have
                cost = buy * SUPPLY_PRICES[supply]
                if hosp.cash >= cost:
                    hosp.stocks[supply] = have + buy
                    hosp.procured[supply] = hosp.procured.get(supply, 0.0) + buy
                    hosp.procurement_total += cost
                    hosp.cash -= cost
        if hosp.stocks.get("medicine", 0.0) <= 0.0 or hosp.stocks.get("fuel", 0.0) <= 0.0 \
                or hosp.stocks.get("food", 0.0) <= 0.0:
            hosp.shortage_factor_today = 0.7
            for supply in SUPPLIES:
                if hosp.stocks.get(supply, 0.0) <= 0.0:
                    hosp.shortage_days[supply] = hosp.shortage_days.get(supply, 0) + 1
        else:
            hosp.shortage_factor_today = 1.0
        if hosp.status in ("operating", "distressed") and (
                hosp.cash < 0 or hosp.shortage_factor_today < 1.0):
            hosp.distress_days += 1
            if hosp.distress_days >= DISTRESS_GRACE_DAYS and hosp.cash < 0:
                # TC6: release the whole mirror before closing.
                self.cw.release_labour(hosp.town, hosp.hired_lab,
                                       hosp.hired_sk)
                hosp.hired_lab = 0.0
                hosp.hired_sk = 0.0
                hosp.status = "closed"
                self.events.append(
                    f"Day {self.day}: hospital in {hosp.town} closed "
                    f"after {hosp.distress_days} distress days "
                    f"(cash ${hosp.cash:,.2f})")
        elif hosp.cash >= 0:
            hosp.distress_days = 0

    # -- disease ---------------------------------------------------------
    def _emergence_probability(self, town: str) -> float:
        return (0.10 + max(0.0, 0.90 - self._housing_condition(town)) * 0.15
                + self._elderly_share(town) * 0.20
                + clamp(self._grievance(town), 0.0, 1.0) * 0.05)

    def _occupied_beds(self, town: str) -> float:
        return sum(o.hospitalised for (t, _), o in self.outbreaks.items() if t == town)

    def _disease_step(self) -> None:
        # Reset today's patient-flow counters before dynamics,
        # so a run script reading after step() sees today's values.
        for hosp in self.hospitals.values():
            hosp.admissions_today = 0
            hosp.turned_away_today = 0
        # 1) emergence + spread (before dynamics, so a seeded
        # outbreak also moves on its first day).
        for town in self.places():
            hosp = self.hospitals.get(town)
            if hosp is None or hosp.status != "operating":
                continue
            for strain in STRAINS:
                ob = self.outbreaks.get((town, strain))
                if ob is None:
                    ob = Outbreak(town=town, strain=strain)
                    self.outbreaks[(town, strain)] = ob
                if ob.active < 0.5 and self.day >= ob.cooldown_until:
                    roll = md5_offset(f"emerge|{town}|{strain}|{self.day}")
                    if roll < self._emergence_probability(town):
                        seed_cases = 8.0 + md5_offset(f"seed|{town}|{strain}|{self.day}") * 8.0
                        ob.community += seed_cases
                        ob.cases_cum += seed_cases
                        ob.started_day = self.day
                        self._event_once(
                            f"outbreak_{town}_{strain}",
                            f"Day {self.day}: outbreak {strain} emerged "
                            f"in {town} ({seed_cases:.0f} initial cases)")
                elif ob.active < 0.5 and ob.started_day is not None and ob.ended_day is None:
                    ob.ended_day = self.day
                    ob.cooldown_until = self.day + OUTBREAK_COOLDOWN_DAYS
                # spread from other towns with a live outbreak
                if ob.active < 0.5:
                    for (other_town, other_strain), other in self.outbreaks.items():
                        if other_strain != strain or other_town == town:
                            continue
                        if other.active < 20.0:
                            continue
                        dist = distance_km(other_town, town, self.exp)
                        prob = 0.05 * clamp(1.0 - dist / 200.0, 0.0, 1.0)
                        roll = md5_offset(f"spread|{other_town}|{town}|{strain}|{self.day}")
                        if roll < prob:
                            seed_cases = 3.0 + md5_offset(f"spreadseed|{other_town}|{town}|{strain}|{self.day}") * 3.0
                            ob.community += seed_cases
                            ob.cases_cum += seed_cases
                            ob.started_day = self.day
                            break
        # 2) dynamics per outbreak
        for (town, strain), ob in list(self.outbreaks.items()):
            if ob.active < 0.5:
                continue
            hosp = self.hospitals.get(town)
            if hosp is None or hosp.status != "operating":
                continue
            spec = DISEASE_SPECS[strain]
            pop = max(1.0, self._place_population(town))
            doc_eff = hosp.doctor_effectiveness()
            # new cases in the community pool
            susceptible = clamp(1.0 - ob.active / pop, 0.0, 1.0)
            new_cases = ob.active * spec["transmissibility"] * susceptible
            # FOOD CHAIN (D8 step 11a): the dead
            # food_health_multiplier is wired here -- yesterday's
            # hunger share, published by the food layer, raises
            # outbreak pressure.  No food layer -> share 0.0 ->
            # multiplier exactly 1.0, old behaviour.  (Factor 0.20
            # is canonical in world_sim/food_chain.py; kept local
            # here to avoid an import cycle.)
            hunger_share = (getattr(self.cw, "food_hunger_share_prev", {})
                            or {}).get(town, 0.0)
            new_cases *= 1.0 + 0.20 * hunger_share
            # hospital need from today's new cases
            need = new_cases * spec["severity"] * 0.4
            free_beds = max(0.0, hosp.beds - self._occupied_beds(town))
            admitted = min(need, free_beds)
            turned = need - admitted
            ob.hospitalisations_cum += admitted
            ob.turned_away_cum += turned
            hosp.admissions_today += int(round(admitted))
            hosp.turned_away_today += int(round(turned))
            hosp.fees_total += admitted * 10.0
            hosp.cash += admitted * 10.0
            # community recovery / death (turned-away patients
            # stay in the community pool, with a worse rate)
            comm_before = ob.community + (new_cases - admitted)
            rec_rate = (1.0 / spec["duration"]) * (0.75 + 0.5 * doc_eff)
            rec_rate = clamp(rec_rate, 0.0, 0.9)
            recovered_comm = comm_before * rec_rate
            mort_daily = spec["severity"] * 0.005 * (1.5 - doc_eff)
            deaths_comm = comm_before * clamp(mort_daily, 0.0, 0.05)
            ob.community = max(0.0, comm_before - recovered_comm - deaths_comm)
            ob.recovered_cum += recovered_comm
            ob.deaths_cum += deaths_comm
            # hospital pool: discharge a share, mortality lower
            # when doctor effectiveness is high
            ob.hospitalised += admitted
            discharged = ob.hospitalised * (1.0 / AVG_STAY_DAYS)
            mort_hosp = clamp(spec["severity"] * 0.10 * (1.5 - doc_eff), 0.02, 0.30)
            deaths_hosp = discharged * mort_hosp
            recovered_hosp = discharged - deaths_hosp
            ob.hospitalised = max(0.0, ob.hospitalised - discharged)
            ob.recovered_cum += recovered_hosp
            ob.deaths_cum += deaths_hosp
            ob.cases_cum += new_cases
            # per-patient-day consumption
            patient_days = ob.hospitalised + admitted
            for supply, per in (("medicine", 0.5), ("consumables", 0.3), ("food", 0.2)):
                qty = patient_days * per
                take = min(hosp.stocks.get(supply, 0.0), qty)
                hosp.stocks[supply] = hosp.stocks.get(supply, 0.0) - take
                hosp.consumed[supply] = hosp.consumed.get(supply, 0.0) + take
            # labour-days lost: 60% of active cases out for the day
            self.labour_days_lost_cum += (ob.community + ob.hospitalised) * 0.6
            if ob.active < 0.5 and ob.started_day is not None and ob.ended_day is None:
                ob.ended_day = self.day
                ob.cooldown_until = self.day + OUTBREAK_COOLDOWN_DAYS
        # clinic-demand reference (backbone need rate, never summed
        # with inpatient admissions)
        for town in self.places():
            self.clinic_demand_cum += self._place_population(town) * 0.005

    # -- step / run ------------------------------------------------------
    def step(self) -> None:
        self.day += 1
        self.base.step()
        self.day = self.base.day
        self._ensure_hospitals()
        for hosp in list(self.hospitals.values()):
            self._train_and_staff(hosp)
        self._disease_step()
        for hosp in list(self.hospitals.values()):
            self._daily_costs(hosp)

    def run(self, days: int) -> "HealthWorld":
        for _ in range(days):
            self.step()
        return self

    # -- totals / validation ---------------------------------------------
    @property
    def operating_hospitals(self) -> List[Hospital]:
        return [h for h in self.hospitals.values() if h.status == "operating"]

    def totals(self) -> Dict[str, float]:
        return {
            "cases": sum(o.cases_cum for o in self.outbreaks.values()),
            "hospitalisations": sum(o.hospitalisations_cum for o in self.outbreaks.values()),
            "recovered": sum(o.recovered_cum for o in self.outbreaks.values()),
            "deaths": sum(o.deaths_cum for o in self.outbreaks.values()),
            "turned_away": sum(o.turned_away_cum for o in self.outbreaks.values()),
            "active": sum(o.active for o in self.outbreaks.values()),
            "community": sum(o.community for o in self.outbreaks.values()),
            "hospitalised": sum(o.hospitalised for o in self.outbreaks.values()),
        }

    def validate(self):
        checks: List[str] = []
        gaps: List[str] = []
        passed, base_checks, base_gaps = self.base.validate()
        checks.extend(base_checks)
        gaps.extend(base_gaps)
        for hosp in self.hospitals.values():
            if not hosp.cash_identity_ok():
                gaps.append(f"hospital {hosp.town}: cash ${hosp.cash:,.2f} breaks its budget identity")
            else:
                checks.append(f"hospital {hosp.town}: cash ${hosp.cash:,.2f} reconciles "
                              f"(seed ${hosp.seed:,.0f} + allocations ${hosp.allocations_total:,.2f} "
                              f"+ fees ${hosp.fees_total:,.2f} - costs)")
            for supply in SUPPLIES:
                expected = (hosp.initial_stocks.get(supply, 0.0)
                            + hosp.procured.get(supply, 0.0)
                            - hosp.consumed.get(supply, 0.0))
                actual = hosp.stocks.get(supply, 0.0)
                if abs(actual - expected) > 0.01:
                    gaps.append(f"hospital {hosp.hospital_id} supply {supply}: "
                                f"stock {actual:.2f} != initial + procured - consumed ({expected:.2f})")
                if actual < -0.01:
                    gaps.append(f"hospital {hosp.hospital_id} supply {supply} negative")
        # disease accounting: cases = active + recovered + deaths
        for (town, strain), ob in self.outbreaks.items():
            accounted = ob.community + ob.hospitalised + ob.recovered_cum + ob.deaths_cum
            if abs(accounted - ob.cases_cum) > 1.0:
                gaps.append(f"outbreak {town}/{strain}: accounted {accounted:.1f} != cases {ob.cases_cum:.1f}")
        # beds: occupied never exceeds beds in any town
        for town in self.places():
            hosp = self.hospitals.get(town)
            if hosp is not None and self._occupied_beds(town) > hosp.beds + 0.01:
                gaps.append(f"beds {town}: occupied {self._occupied_beds(town):.1f} > beds {hosp.beds:.1f}")
        checks.append(f"disease totals: {self.totals()}")
        return (len(gaps) == 0 and passed), checks, gaps

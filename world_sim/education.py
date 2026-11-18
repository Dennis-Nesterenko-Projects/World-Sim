"""Primary and secondary schools for World-Sim, on top of the health backbone.

WRAP, PLUS A DOCUMENTED ACCOUNTING BOUNDARY
---------------------------------------------
This layer WRAPS ``world_sim/health.py`` (and, through it, the
emergency / wiring / vehicle / security-forces / god-mode /
central-bank / demographics / reporting / corruption /
expansion / media / transport / property / insurance /
housing / families / companies / courts / unified
backbone).  It follows the hospital pattern: institutions
around a service, with premises, a training pipeline,
supply stocks, a reconciled budget, and a pupil system —
but it does NOT rewrite backbone ledgers.

WHAT WAS MISSING, AND WHAT THIS ADDS
--------------------------------------
Before this layer, the first entry had a university (academia) and
trade schools, but no primary or secondary schools.  The
demographics child cohort (ages 0-17) existed only as a
school-age demand index, and the wiring milestone fed that
index into trade-school intake (children x 0.01, clamped
6-24 per town) as a placeholder.  Children themselves had
no school to attend, no teacher, and no graduation.

This layer adds, per town (backbone towns plus operating
expansion settlements):
* A primary school and a secondary school, each with a
  fixed capacity set at formation from that town's child
  cohort at the time, classrooms as a capacity number
  (not a preset classroom list), teachers (a trained
  profession: a 10-day pipeline, support staff 3 days),
  supply stocks (books, materials, consumables), and a
  reconciled budget funded by government allocation only
  (public funding; no fees are charged, so no dollar is
  counted twice).
* Enrolment and progression as aggregate cohort counts,
  never named individual children.  The demographics
  child cohort is split by band — primary ages 0-11
  (12/18 of children) and secondary ages 12-17 (6/18 of
  children) — and used as a DEMAND INDEX only: enrolment
  never subtracts from the child cohort, exactly as the
  wiring milestone's trade-school intake does.  Enrolled
  cohorts graduate after a compressed programme length
  (primary 30 days, secondary 45 days — a sim term, not
  a claim about real school years, chosen so graduations
  actually occur inside a 75-day run), freeing places
  that new demand can fill.
* A binding capacity effect: enrolment is capped by
  capacity, so children above capacity are unplaced
  (counted daily, with a cumulative unplaced-days total).
  Capacity is deliberately below demand (primary 85% of
  the formation-time band demand, secondary 80%), so
  unplaced children are a real run outcome, not a
  tests-only branch.
* A binding teacher effect: teacher effectiveness
  (staffing ratio x training quality, scaled by supply
  shortage, halved when distressed) sets the attendance
  rate and the skill factor of each graduating cohort.
  Graduates accumulate a town skill index (skill points
  / graduates, 0..1) that is reported as the layer's
  workforce-skill outcome.

TRADE-SCHOOL RECONCILIATION — RUNS ALONGSIDE, NEVER DOUBLE-COUNTS
------------------------------------------------------------------
This layer RUNS ALONGSIDE the wiring trade-school intake
(children x 0.01, clamped 6-24, drawn through the existing
ledger students path).  It does NOT replace it, and it
does NOT inject its graduates into that path: a school
graduate is not added to ledger students, and the child
cohort is not subtracted twice.  What this layer reports
instead is a potential pipeline feed (graduates x skill
index, by town) — a measured count of skilled graduates
available to the trade-school / university pipeline, not
an injection into it.  Injecting it would double-count
the same child in both systems.

ACCOUNTING BOUNDARY (read this before claiming more)
----------------------------------------------------
School cash, supply stocks, enrolment, graduations, and
skill points are THIS layer's ledgers, seeded as
documented primitives (like the hospital seeds).  They
are never added to a backbone total, and backbone ledgers
are mutated ONLY by the TC6 labour debit: staff are debited
to the town labour ledger at intake (capped by free_lab /
free_skilled) and released on closure; the child cohort is READ,
never written; and school graduates are NOT added to
backbone graduates, trade-skilled stock, or any backbone
graduate pool.  Supplies are a layer ledger, not backbone
company cash transfers.

No real LLM call, no voting, no god-mode interventions in
this run, no rollback, no second country (the first entry only).
Children are aggregate cohort counts by town and band
only; no named individual child is modelled.  Determinism:
hashlib.md5, never Python hash(), for every threshold and
timing.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from world_sim.health import HealthWorld
from world_sim.services import TOWNS, TOWN_POPULATION

TRAINING_DAYS = {"teacher": 10, "support": 3}
SCHOOL_PREMISES_DAYS = 3
WAGE = {"teacher": 2.5, "support": 1.5, "trainee": 1.0}
RECRUITS_PER_DAY = {"teacher": 1, "support": 1}
DISTRESS_GRACE_DAYS = 10
PROGRAMME_DAYS = {"primary": 30, "secondary": 45}
BAND_SHARE = {"primary": 12.0 / 18.0, "secondary": 6.0 / 18.0}
CAPACITY_FRACTION = {"primary": 0.85, "secondary": 0.80}
TEACHER_RATIO = {"primary": 25.0, "secondary": 20.0}  # pupils per teacher
# DEMOGRAPHIC PACKAGE (rank 4): capacity expansion.
EXPANSION_STREAK_DAYS = 7      # consecutive unplaced days before expansion
EXPANSION_LAG_DAYS = 5         # building lag before new places open
EXPANSION_COST_PER_PLACE = 50.0  # $ per new place, paid from school cash
EXPANSION_MIN_ADD = 20.0       # minimum expansion, places
EXPANSION_FRACTION = 0.10      # expansion as a fraction of capacity
SUPPLY_PRICES = {"books": 1.0, "materials": 0.8, "consumables": 0.5}
SUPPLIES = tuple(SUPPLY_PRICES.keys())
BANDS = ("primary", "secondary")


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
class EnrolledCohort:
    entered_day: int
    count: float


@dataclass
class School:
    school_id: str
    town: str
    band: str
    capacity: float
    status: str = "building"
    formed_day: Optional[int] = None
    premises_days_remaining: int = SCHOOL_PREMISES_DAYS
    trained: Dict[str, float] = field(default_factory=dict)
    trainees: List[TraineeCohort] = field(default_factory=list)
    targets: Dict[str, float] = field(default_factory=dict)
    # TC6 mirrors (design panel 4420-4429): amounts this school
    # has debited from the town ledger (teacher skilled, support
    # lab). Debit at trainee intake, release on closure.
    hired_lab: float = 0.0
    hired_sk: float = 0.0
    cash: float = 0.0
    seed: float = 0.0
    allocations_total: float = 0.0
    wages_total: float = 0.0
    procurement_total: float = 0.0
    maint_total: float = 0.0
    condition: float = 1.0
    training_quality_total: Dict[str, float] = field(default_factory=dict)
    graduates_total: Dict[str, int] = field(default_factory=dict)
    distress_days: int = 0
    shortage_factor_today: float = 1.0
    stocks: Dict[str, float] = field(default_factory=dict)
    initial_stocks: Dict[str, float] = field(default_factory=dict)
    procured: Dict[str, float] = field(default_factory=dict)
    consumed: Dict[str, float] = field(default_factory=dict)
    enrolled_cohorts: List[EnrolledCohort] = field(default_factory=list)
    enrolled_cum: float = 0.0
    graduates_cum: float = 0.0
    skill_points_cum: float = 0.0
    unplaced_today: float = 0.0
    unplaced_days_cum: float = 0.0
    attendance_today: float = 0.0
    # DEMOGRAPHIC PACKAGE: capacity-expansion state and history.
    # capacity_history is (day, capacity) on formation and on
    # every completed expansion, so capacity over time is
    # reported, not just formation-time capacity.
    unplaced_streak: int = 0
    expansion_pending_days: int = 0
    expansion_pending_add: float = 0.0
    expansion_total: float = 0.0
    expansions_cum: int = 0
    capacity_history: List[Tuple[int, float]] = field(default_factory=list)

    def staff_total(self) -> float:
        return sum(self.trained.values()) + sum(
            c.count for c in self.trainees)

    def enrolled(self) -> float:
        return sum(c.count for c in self.enrolled_cohorts)

    def teacher_ratio(self) -> float:
        target = self.targets.get("teacher", 0.0)
        if target <= 0:
            return 0.0
        return clamp(self.trained.get("teacher", 0.0) / target, 0.0, 1.0)

    def teacher_quality(self) -> float:
        n = self.graduates_total.get("teacher", 0)
        if n <= 0:
            return 0.85
        return self.training_quality_total.get("teacher", 0.0) / n

    def teacher_effectiveness(self) -> float:
        eff = self.teacher_ratio() * self.teacher_quality()
        eff *= clamp(self.shortage_factor_today, 0.5, 1.0)
        if self.status == "distressed":
            eff *= 0.5
        return round(clamp(eff, 0.0, 1.0), 4)

    def attendance_rate(self) -> float:
        if self.status != "operating":
            return 0.0
        return round(clamp(0.60 + 0.40 * self.teacher_effectiveness(), 0.0, 1.0), 4)

    def skill_factor(self) -> float:
        return round(clamp(0.40 + 0.60 * self.teacher_effectiveness(), 0.0, 1.0), 4)

    def cash_identity_ok(self, tol: float = 1.0) -> bool:
        expected = (self.seed + self.allocations_total
                    - self.wages_total - self.procurement_total
                    - self.maint_total - self.expansion_total)
        return abs(self.cash - expected) <= tol


class EducationWorld:
    """HealthWorld + primary and secondary schools.
    Backbone ledgers are mutated ONLY by the TC6 labour debit
    (staff debited at intake, released on closure)."""

    def __init__(self, seed: int = 20261024, countries=None):
        self.seed = seed
        self.day = 0
        self.base = HealthWorld(seed=seed, countries=countries)
        self.cw = self.base.cw
        self.exp = self.base.exp
        self.demo = self.base.demo
        self.events: List[str] = []
        self.schools: Dict[Tuple[str, str], School] = {}
        self._counter = 0
        self._first_events: set = set()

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

    def _children(self, town: str) -> float:
        """Child cohort count, read-only: never written by this layer."""
        try:
            if town in TOWN_POPULATION:
                return float(self.demo.cohorts[town].counts.get("children", 0.0))
            sc = getattr(self.demo, "settlement_cohorts", {}) or {}
            if town in sc:
                return float(sc[town].counts.get("children", 0.0))
        except Exception:
            pass
        return float(self._place_population(town) * 0.22)

    def _band_demand(self, town: str, band: str) -> float:
        return self._children(town) * BAND_SHARE[band]

    def _labour_cap(self, town: str) -> float:
        try:
            if town in TOWN_POPULATION:
                return float(self.demo.cohorts[town].labour_supply)
            sc = getattr(self.demo, "settlement_cohorts", {}) or {}
            if town in sc:
                return float(sc[town].labour_supply)
        except Exception:
            pass
        return float(self._place_population(town) * 0.45)

    # -- schools ---------------------------------------------------------
    def _ensure_schools(self) -> None:
        for town in self.places():
            is_settlement = town not in TOWN_POPULATION
            seed = 2500.0 if is_settlement else 5000.0
            for band in BANDS:
                if (town, band) in self.schools:
                    continue
                demand = self._band_demand(town, band)
                capacity = max(20.0, demand * CAPACITY_FRACTION[band])
                teachers = max(2.0, capacity / TEACHER_RATIO[band])
                school = School(
                    school_id=self._next_id("school"), town=town, band=band,
                    capacity=float(capacity),
                    targets={"teacher": float(teachers),
                             "support": max(1.0, teachers / 2.0)},
                    trained={"teacher": 0.0, "support": 0.0},
                    training_quality_total={"teacher": 0.0, "support": 0.0},
                    graduates_total={"teacher": 0, "support": 0},
                    cash=float(seed), seed=float(seed),
                    stocks={"books": capacity * 0.5,
                            "materials": capacity * 0.3,
                            "consumables": 50.0})
                school.initial_stocks = dict(school.stocks)
                school.capacity_history = [(0, float(capacity))]
                school.procured = {s: 0.0 for s in SUPPLIES}
                school.consumed = {s: 0.0 for s in SUPPLIES}
                self.schools[(town, band)] = school

    def _train_and_staff(self) -> None:
        # Town staff totals, so the two schools in a town share
        # one labour-supply cap in this ledger.
        town_staff: Dict[str, float] = {}
        for school in self.schools.values():
            town_staff[school.town] = town_staff.get(school.town, 0.0) + school.staff_total()
        for school in sorted(self.schools.values(), key=lambda s: (s.town, s.band)):
            if school.status == "closed":
                continue
            if school.status == "building":
                school.premises_days_remaining -= 1
                if school.premises_days_remaining <= 0:
                    school.status = "operating"
                    school.formed_day = self.day
                    self._event_once(
                        f"school_{school.town}_{school.band}",
                        f"Day {self.day}: {school.band} school operating in "
                        f"{school.town} (capacity {school.capacity:.0f})")
                continue
            for cohort in list(school.trainees):
                if self.day - cohort.entered_day >= TRAINING_DAYS[cohort.role]:
                    school.trained[cohort.role] = school.trained.get(cohort.role, 0.0) + cohort.count
                    school.training_quality_total[cohort.role] = \
                        school.training_quality_total.get(cohort.role, 0.0) + cohort.count * cohort.quality
                    school.graduates_total[cohort.role] = school.graduates_total.get(cohort.role, 0) + cohort.count
                    school.trainees.remove(cohort)
            if school.status in ("operating", "distressed"):
                # TC6 E3: the town ledger is the shared ceiling,
                # fresh free_lab + free_skilled per role iteration.
                # The town_staff accumulator stays for own-school
                # sharing (both schools in a town).
                for role in ("teacher", "support"):
                    target = school.targets[role]
                    current = school.trained.get(role, 0.0) + sum(
                        c.count for c in school.trainees if c.role == role)
                    led = self.cw.ledgers.get(school.town)
                    if led is None:
                        led = self.cw.ensure_settlement_ledger(
                            school.town,
                            self._labour_cap(school.town) / 0.45)
                    free_total = led.free_lab + led.free_skilled
                    free_bucket = (led.free_skilled if role == "teacher"
                                   else led.free_lab)
                    room = max(0.0, min(target, free_total) - current)
                    room = max(0.0, min(room, max(0.0, free_total - town_staff.get(school.town, 0.0))))
                    recruits = min(float(RECRUITS_PER_DAY[role]), room,
                                   free_bucket)
                    if recruits >= 1:
                        n = int(recruits)
                        # TC6: debit at intake, before the trainee
                        # is appended.
                        if role == "teacher":
                            self.cw.debit_labour(school.town, 0.0, float(n))
                            school.hired_sk += float(n)
                        else:
                            self.cw.debit_labour(school.town, float(n), 0.0)
                            school.hired_lab += float(n)
                        quality = 0.75 + md5_offset(f"teachertrain|{school.school_id}|{role}|{self.day}") * 0.20
                        school.trainees.append(TraineeCohort(role=role, count=n,
                                                             entered_day=self.day, quality=quality))
                        town_staff[school.town] = town_staff.get(school.town, 0.0) + n

    def _effective_demand(self, town: str, band: str,
                          primary_grads_by_town: Dict[str, float]) -> float:
        """Demand for a ONCE-THROUGH pupil pipeline.

        Demand is the town's band demand (primary 0-11,
        secondary 12-17), as before.  Primary graduates
        are NOT added to secondary demand today: a
        primary graduate is still a 0-11 child by age,
        and progression to secondary happens when
        demographics ages them into the 12-17 band
        (12 sim years, not 30 compressed days) — adding
        all primary graduates to secondary demand at
        once would teleport 5-year-olds into secondary
        school and make secondary capacity chase a
        burst that is an artefact of the compressed
        programme lengths.  Primary graduates are
        therefore reported separately as primary alumni
        awaiting secondary by age (see the demographic
        package report), and secondary demand stays
        age-band demand.  The once-through property is
        per band: a pupil enrols in primary once and in
        secondary once, and never re-enrols in either.
        """
        return self._band_demand(town, band)

    def _enrol_and_progress(self) -> None:
        # Primary graduates by town, BEFORE today's
        # graduations, so secondary demand today counts
        # pupils who completed primary on earlier days.
        primary_grads_by_town: Dict[str, float] = {}
        for school in self.schools.values():
            if school.band == "primary":
                primary_grads_by_town[school.town] = (
                    primary_grads_by_town.get(school.town, 0.0)
                    + school.graduates_cum)
        for school in sorted(self.schools.values(), key=lambda s: (s.town, s.band)):
            if school.status not in ("operating", "distressed"):
                school.unplaced_today = self._effective_demand(
                    school.town, school.band, primary_grads_by_town)
                school.attendance_today = 0.0
                continue
            # 1) graduations first, freeing places the same day.
            factor = school.skill_factor()
            for cohort in list(school.enrolled_cohorts):
                if self.day - cohort.entered_day >= PROGRAMME_DAYS[school.band]:
                    school.graduates_cum += cohort.count
                    school.skill_points_cum += cohort.count * factor
                    school.enrolled_cohorts.remove(cohort)
                    self._event_once(
                        f"graduation_{school.town}_{school.band}",
                        f"Day {self.day}: first {school.band} graduation in "
                        f"{school.town} ({cohort.count:.0f} pupils, "
                        f"skill factor {factor:.2f})")
            # 2) UNIQUE enrolment: a pupil enrols once.
            #    Old rule enrolled from demand minus currently
            #    enrolled, so a graduated pupil re-enrolled
            #    every 30/45 days and graduates_cum grew
            #    without bound (8,367 graduates in 75 days
            #    against ~5,940 children).  New rule enrols
            #    only from the never-enrolled pool:
            #    effective demand minus enrolled_cum (which
            #    is enrolled + graduates by identity, so
            #    graduates are never re-enrolled and never
            #    counted as unplaced).  New entrants arrive
            #    only as band demand grows (births, ageing
            #    into the band, primary graduates entering
            #    secondary) — the pipeline is once-through.
            demand = self._effective_demand(
                school.town, school.band, primary_grads_by_town)
            room = max(0.0, school.capacity - school.enrolled())
            new = min(room, max(0.0, demand - school.enrolled_cum))
            if new >= 1:
                school.enrolled_cohorts.append(
                    EnrolledCohort(entered_day=self.day, count=float(new)))
                school.enrolled_cum += float(new)
            # Unplaced = never-enrolled pool still waiting
            # after today's enrolment (graduates are done,
            # currently enrolled are placed).
            school.unplaced_today = max(0.0, demand - school.enrolled_cum)
            school.unplaced_days_cum += school.unplaced_today
            school.attendance_today = school.attendance_rate()
            # 3) Capacity expansion: persistent unplaced
            #    demand (7 consecutive days) starts a
            #    5-day build, paid from school cash at
            #    $50 per new place, +10% (min 20 places).
            #    Labour gate: no expansion if the town's
            #    school staff already meet the labour cap
            #    (staff cannot be recruited for new places).
            if school.unplaced_today > 0:
                school.unplaced_streak += 1
            else:
                school.unplaced_streak = 0
            if school.expansion_pending_days > 0:
                school.expansion_pending_days -= 1
                if school.expansion_pending_days <= 0:
                    add = school.expansion_pending_add
                    school.capacity += add
                    school.expansion_pending_add = 0.0
                    school.expansions_cum += 1
                    teachers = max(2.0, school.capacity / TEACHER_RATIO[school.band])
                    school.targets = {"teacher": float(teachers),
                                      "support": max(1.0, teachers / 2.0)}
                    school.capacity_history.append((self.day, float(school.capacity)))
                    self.events.append(
                        f"Day {self.day}: {school.band} school in "
                        f"{school.town} expanded by {add:.0f} places "
                        f"to capacity {school.capacity:.0f}")
            elif school.unplaced_streak >= EXPANSION_STREAK_DAYS:
                add = max(EXPANSION_MIN_ADD, EXPANSION_FRACTION * school.capacity)
                cost = add * EXPANSION_COST_PER_PLACE
                town_staff = sum(
                    s.staff_total() for s in self.schools.values()
                    if s.town == school.town)
                # TC6: the expansion gate reads the ledger free
                # headroom, not the full labour supply.
                _led = self.cw.ledgers.get(school.town)
                _free = ((_led.free_lab + _led.free_skilled)
                         if _led is not None else 0.0)
                if school.cash >= cost and _free > 0:
                    school.cash -= cost
                    school.expansion_total += cost
                    school.expansion_pending_days = EXPANSION_LAG_DAYS
                    school.expansion_pending_add = float(add)
                    school.unplaced_streak = 0

    def _daily_costs(self, school: School) -> None:
        if school.status == "closed":
            return
        allocation = 40.0 + school.capacity * 0.5
        school.allocations_total += allocation
        school.cash += allocation
        wages = (school.trained.get("teacher", 0.0) * WAGE["teacher"]
                 + school.trained.get("support", 0.0) * WAGE["support"]
                 + sum(c.count for c in school.trainees) * WAGE["trainee"])
        school.wages_total += wages
        school.cash -= wages
        maint = school.capacity * 0.05
        school.maint_total += maint
        school.cash -= maint
        school.condition = min(1.0, school.condition + 0.005)
        # per-pupil consumption, then procurement to targets.
        for supply, per in (("books", 0.01), ("materials", 0.01), ("consumables", 0.005)):
            qty = school.enrolled() * per
            take = min(school.stocks.get(supply, 0.0), qty)
            school.stocks[supply] = school.stocks.get(supply, 0.0) - take
            school.consumed[supply] = school.consumed.get(supply, 0.0) + take
        targets = {"books": school.capacity * 0.5,
                   "materials": school.capacity * 0.3,
                   "consumables": 50.0}
        for supply, target in targets.items():
            have = school.stocks.get(supply, 0.0)
            if have < target:
                buy = target - have
                cost = buy * SUPPLY_PRICES[supply]
                if school.cash >= cost:
                    school.stocks[supply] = have + buy
                    school.procured[supply] = school.procured.get(supply, 0.0) + buy
                    school.procurement_total += cost
                    school.cash -= cost
        if any(school.stocks.get(s, 0.0) <= 0.0 for s in SUPPLIES):
            school.shortage_factor_today = 0.7
        else:
            school.shortage_factor_today = 1.0
        if school.status in ("operating", "distressed") and (
                school.cash < 0 or school.shortage_factor_today < 1.0):
            school.distress_days += 1
            if school.distress_days >= DISTRESS_GRACE_DAYS and school.cash < 0:
                # TC6: release the whole mirror before closing.
                self.cw.release_labour(school.town, school.hired_lab,
                                       school.hired_sk)
                school.hired_lab = 0.0
                school.hired_sk = 0.0
                school.status = "closed"
                self.events.append(
                    f"Day {self.day}: {school.band} school in {school.town} "
                    f"closed after {school.distress_days} distress days "
                    f"(cash ${school.cash:,.2f})")
        elif school.cash >= 0:
            school.distress_days = 0

    # -- step / run ------------------------------------------------------
    def step(self) -> None:
        self.day += 1
        self.base.step()
        self.day = self.base.day
        self._ensure_schools()
        self._train_and_staff()
        self._enrol_and_progress()
        for school in list(self.schools.values()):
            self._daily_costs(school)

    def run(self, days: int) -> "EducationWorld":
        for _ in range(days):
            self.step()
        return self

    # -- totals / validation ---------------------------------------------
    @property
    def operating_schools(self) -> List[School]:
        return [s for s in self.schools.values() if s.status == "operating"]

    def totals(self) -> Dict[str, float]:
        grads = sum(s.graduates_cum for s in self.schools.values())
        skill = sum(s.skill_points_cum for s in self.schools.values())
        return {
            "schools": len(self.schools),
            "operating": len(self.operating_schools),
            "capacity": sum(s.capacity for s in self.schools.values()),
            "enrolled": sum(s.enrolled() for s in self.schools.values()),
            "enrolled_cum": sum(s.enrolled_cum for s in self.schools.values()),
            "graduates": grads,
            "skill_points": skill,
            "skill_index": skill / grads if grads > 0 else 0.0,
            "trade_feed": skill,  # graduates x skill index, summed = skill points
            "unplaced_today": sum(s.unplaced_today for s in self.schools.values()),
            "unplaced_days_cum": sum(s.unplaced_days_cum for s in self.schools.values()),
            "teachers": sum(s.trained.get("teacher", 0.0) for s in self.schools.values()),
            "teacher_graduates": sum(s.graduates_total.get("teacher", 0) for s in self.schools.values()),
            "support": sum(s.trained.get("support", 0.0) for s in self.schools.values()),
            "primary_completions": sum(s.graduates_cum for s in self.schools.values()
                                       if s.band == "primary"),
            "secondary_graduates": sum(s.graduates_cum for s in self.schools.values()
                                       if s.band == "secondary"),
            "primary_alumni_awaiting_secondary": sum(
                s.graduates_cum for s in self.schools.values()
                if s.band == "primary"),
            "expansions": sum(s.expansions_cum for s in self.schools.values()),
            "expansion_spend": sum(s.expansion_total for s in self.schools.values()),
            "expansion_pending": sum(1 for s in self.schools.values()
                                     if s.expansion_pending_days > 0),
        }

    def skill_index_by_town(self) -> Dict[str, float]:
        out: Dict[str, float] = {}
        for town in self.places():
            grads = sum(s.graduates_cum for s in self.schools.values() if s.town == town)
            skill = sum(s.skill_points_cum for s in self.schools.values() if s.town == town)
            out[town] = skill / grads if grads > 0 else 0.0
        return out

    def validate(self):
        checks: List[str] = []
        gaps: List[str] = []
        passed, base_checks, base_gaps = self.base.validate()
        checks.extend(base_checks)
        gaps.extend(base_gaps)
        for school in self.schools.values():
            if not school.cash_identity_ok():
                gaps.append(f"school {school.town}/{school.band}: cash ${school.cash:,.2f} breaks its budget identity")
            else:
                checks.append(f"school {school.town}/{school.band}: cash ${school.cash:,.2f} reconciles "
                              f"(seed ${school.seed:,.0f} + allocations ${school.allocations_total:,.2f} - costs)")
            for supply in SUPPLIES:
                expected = (school.initial_stocks.get(supply, 0.0)
                            + school.procured.get(supply, 0.0)
                            - school.consumed.get(supply, 0.0))
                actual = school.stocks.get(supply, 0.0)
                if abs(actual - expected) > 0.01:
                    gaps.append(f"school {school.school_id} supply {supply}: "
                                f"stock {actual:.2f} != initial + procured - consumed ({expected:.2f})")
                if actual < -0.01:
                    gaps.append(f"school {school.school_id} supply {supply} negative")
            if school.enrolled() > school.capacity + 0.01:
                gaps.append(f"school {school.town}/{school.band}: enrolled {school.enrolled():.1f} > capacity {school.capacity:.1f}")
            if abs((school.enrolled() + school.graduates_cum) - school.enrolled_cum) > 1.0:
                gaps.append(f"school {school.town}/{school.band}: enrolled {school.enrolled():.1f} + graduates "
                            f"{school.graduates_cum:.1f} != enrolled cum {school.enrolled_cum:.1f}")
            if school.graduates_cum > 0 and school.skill_points_cum > school.graduates_cum + 1.0:
                gaps.append(f"school {school.town}/{school.band}: skill points exceed graduates")
        checks.append(f"education totals: {self.totals()}")
        return (len(gaps) == 0 and passed), checks, gaps

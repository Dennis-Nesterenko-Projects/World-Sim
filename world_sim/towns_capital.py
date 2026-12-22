"""New towns that pop up as population grows, plus the capital
city designation — on top of the missing-gaps backbone.

WHAT WAS MISSING, AND WHAT THIS ADDS
--------------------------------------
Two things Dennis asked for on 2026-10-25, AFTER the
missing-gaps bundle:

1. New towns as population grows.  The expansion layer
   as built had exactly one way to form a town — a town
   pressured on all three fronts (crowding >= 4.0 persons
   per occupied unit, unmet service demand >= 40/day,
   grievance >= 0.50) for 10 consecutive days — and a
   hard cap of MAX_SETTLEMENTS = 2 settlements per run.
   The 30-day situation run therefore got only the grain county,
   and no run ever got a third town.  This layer adds a
   documented OPTION, not just a higher cap:

     EXPANSION_MODE = "pressure" (the original behaviour,
       preserved exactly, and the default for any world
       that does not opt in) | "population_growth" |
       "both".

   The run script for this milestone runs in
   "population_growth" mode and reports that mode, its
   thresholds, and which towns formed under which
   trigger.  In population_growth mode pressure alone
   NEVER starts a candidate (proved in tests by
   suppressing pressure entirely and setting the growth
   flag).  Under the population-growth option there is
   NO total cap on settlements (max_settlements_limit =
   float("inf")) — one candidate at a time still, so
   towns form one after another, not all at once.

2. A capital city.  NO capital city existed as an entity
   before this milestone.  the iron town is the largest town
   (12,000) and the Chancellor was counted once in
   the iron town "as the seat of government for reporting"
   (world_sim/trades.py) — a reporting convention, not a
   capital.  This layer designates the iron town as the
   capital city of the first entry, as a documented SETTING
   (CAPITAL_TOWN = the iron town's name), so a future change of
   capital is a setting change, not a code rewrite.  It
   does NOT conjure a purpose-built separate capital town
   and does NOT move population to create one — that
   option was explicitly NOT assumed, and is a follow-up
   if Dennis wants it, not this build.

POPULATION-GROWTH TRIGGER (DOCUMENTED, NOT INVENTED)
------------------------------------------------------
Growth is read from demographics state, the only place
in the sim where total population actually grows:

  growth_ready = demographics total population >=
    POP_GROWTH_TOTAL_MIN (27,005 = 27,000 start + 5
    people, net) AND cumulative births > cumulative
    deaths.

Both conditions must hold.  The flag is set by this
wrapper BEFORE each wrapped step, so the wrapped
expansion world reads it during its own step; it is
never set after the fact to justify a town that already
formed.  A growth candidate's origins are all three
backbone towns (growth is country-wide), its dominant
origin is the largest town (the iron town), and its charter
therefore routes to the state (origins span counties),
with the same charter score (0.5 * trust + 0.5 *
approval) and bar (0.50), the same BUILDING_DAYS (5),
the same housing build cost ($18.20/unit), and the same
migrant rules as a pressure candidate: migrants are
aggregate population subtracted from origin towns, and
origin-remaining + settlements sum to 27,000 plus the
snapshot's natural change in the expansion ledger since
births-refill (27,000 exactly standalone or off; validated).
Names follow the
existing pattern (county + New Town + ordinal).  No
population is created by a new town, and no named
individual moves.

COUNTY PROMOTION, UNCHANGED
----------------------------
COUNTY_POP_MIN = 2,000 is NOT lowered to force a county.
A settlement is promoted to a new county only when its
own population reaches 2,000, exactly as before.  No new
state is created in this run (documented as not reached
at this scale, as before).

CAPITAL RECORD AND BUDGET (LEDGER-ONLY, STATED PLAINLY)
----------------------------------------------------------
- Capital town: the iron town (CAPITAL_TOWN setting).
- Designation day: day 1 of the run (the first step).
- Seat: the country government (the first entry's government,
  Government of the first entry), whose holder is Chancellor
  the Chancellor — read from the governments layer at run
  time, not hardcoded as a claim about a person.
- Capital administration staff: aggregate count,
  target = max(5, the iron town backbone population //
  1,000) = 12 for a 12,000-person capital.  Staff are a
  labour claim (12 against an the iron town labour supply
  of several thousand), capped in that sense, but NOT
  subtracted from backbone construction labour ledgers
  — the same stated caveat as every earlier layer's
  staff, and the wrapped integration labour allocation
  does not include capital staff (it is computed inside
  the wrapped world, before this layer).
- Capital budget: a capital fund, seeded at $5,000 (the
  same scale as an existing town council's seed
  treasury, a primitive like every other seed here).
  Daily allocation $50.00/day and daily administration
  cost $30.00/day (wages 12 staff x $2.00/day = $24.00
  + supplies $6.00/day), so the fund identity is
  seed + allocations - spending = balance, checked in
  validate().  The allocation is recorded as a transfer
  FROM the country treasury as a rule, but it is NOT
  deducted from the backbone country treasury: deducting
  it would break the backbone governments' exact budget
  reconciliation (treasury = start + revenue -
  spending on its own treasuries).  Capital spending is
  therefore NEVER double-counted with town council
  spending — it lives in its own fund, and the wrapped
  country treasury's spending total does not include it
  (checked in tests by fund identity plus the wrapped
  treasury's own reconciliation, not by mutating it).
- Capital effect, stated plainly: designation + budget +
  reporting layer.  Capital status does NOT change any
  backbone number in-run — no backbone write to
  the iron town population, rent, service demand, or
  country treasury.  The measured capital effects are
  the administration cost itself, the staff claim, and
  the capital town report; anything binding beyond that
  would need a backbone write and is NOT claimed here.

DOWNSTREAM REACH
----------------
New towns formed by the wrapped expansion world enter
its places() list as they open, so the layers that
iterate places() reach them automatically: care homes,
food stocks, income welfare, and fire pricing (all in
the missing-gaps layer), and the earlier layers that
iterate places() the same way.  Layers whose records are
keyed only to backbone towns do NOT reach a new town
automatically — the run script reports reach per town
per system empirically, from the wrapped layers' own
records at end of run, and any system that does not
reach a new town is reported as a remaining gap, not
filled by assertion.  In particular the case register
has no cases for a new town unless a security case or
courts dispute is itself town-keyed to that town, which
those pipelines are not — that is expected, and is
reported, not hidden.

WHAT STAYS LEDGER-ONLY, AND WHY
---------------------------------
As with every layer before it, this layer's capital
fund and staff claim are layer ledgers, seeded as
documented primitives, never added to backbone totals,
and backbone ledgers are never mutated by this layer.
The one backbone write underneath (the integration
layer's bounded fire -> housing write) still runs
inside the wrapped world; it is not new here.

NO real LLM call, no voting (charter is a government
decision, never a vote), no god-mode force/spawn notes
in this run, no rollback / branch-restore, no second
country (the first entry only — new towns and the capital are
inside the first entry), no hardcoded ethnic identities, family
names, company names, or individual names, and no
named individual migrants or capital staff (all are
aggregate counts by town).
"""

from __future__ import annotations
from world_sim.neutral_gen import (
    COUNTRY_NAME,
    TOWN_IRON,
)
from world_sim.country_registry import FIRST_ENTRY

import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from world_sim.expansion import TOWN_POPULATION
from world_sim.missing_gaps import MissingGapsWorld
from world_sim.services import TOWNS
from world_sim.world_state import live_town_population

# -- documented settings --------------------------------------------
EXPANSION_MODE = "population_growth"  # mode this milestone runs in
CAPITAL_TOWN = TOWN_IRON  # setting: change this to move the capital
POP_GROWTH_TOTAL_MIN = 27_005.0  # demographics total, start 27,000 + 5
CAPITAL_SEED = 5_000.0
CAPITAL_ALLOCATION_PER_DAY = 50.0
CAPITAL_WAGE_PER_STAFF = 2.0  # backbone flat wage
CAPITAL_SUPPLIES_PER_DAY = 6.0
CAPITAL_STAFF_MIN = 5
CAPITAL_STAFF_PER_1000 = 1  # one staff per 1,000 capital residents
COUNTY_POP_MIN = 2_000.0  # unchanged from the expansion layer




@dataclass
class CapitalRecord:
    town: str = CAPITAL_TOWN
    designation_day: Optional[int] = None
    seat_government_id: str = FIRST_ENTRY.government_id
    seat_government_name: str = f"Government of {COUNTRY_NAME}"
    chancellor_name: str = ""
    staff: float = 0.0
    fund_seed: float = CAPITAL_SEED
    fund_balance: float = CAPITAL_SEED
    allocations_total: float = 0.0
    spending_total: float = 0.0
    admin_days: int = 0

    @property
    def admin_cost_per_day(self) -> float:
        return self.staff * CAPITAL_WAGE_PER_STAFF + CAPITAL_SUPPLIES_PER_DAY


class TownsCapitalWorld:
    """MissingGapsWorld + population-growth towns + capital city."""

    def __init__(self, seed: int = 20261024,
                 expansion_mode: str = EXPANSION_MODE,
                 capital_town: str = CAPITAL_TOWN, countries=None):
        self.seed = seed
        self.day = 0
        self.base = MissingGapsWorld(seed=seed, countries=countries)
        self.cw = self.base.cw
        self.expansion_mode = expansion_mode
        self.capital_town = capital_town
        self.capital = CapitalRecord(town=capital_town)
        self.events: List[str] = []
        self._first_events: set = set()
        self._towns_seen: Dict[str, Dict[str, object]] = {}
        # Configure the wrapped expansion world (the hook in
        # world_sim/expansion.py): mode + no total cap under the
        # population-growth option, one candidate at a time.
        exp = self._find_obj("ExpansionWorld")
        if exp is not None:
            exp.expansion_mode = expansion_mode
            if expansion_mode in ("population_growth", "both"):
                exp.max_settlements_limit = float("inf")
        self._configure_capital_seat()

    # -- chain helpers ------------------------------------------------
    def _walk(self):
        seen = set()
        stack = [self.base]
        while stack:
            obj = stack.pop()
            if obj is None or id(obj) in seen:
                continue
            seen.add(id(obj))
            yield obj
            for attr in ("base", "housing", "trades", "demo", "gov", "svc",
                         "uw", "cw", "inst", "exp", "trans", "vehicles",
                         "fam", "media"):
                try:
                    child = getattr(obj, attr, None)
                except Exception:
                    continue
                if child is not None and not isinstance(child, (str, int, float, bool)):
                    stack.append(child)

    def _find_obj(self, type_name: str):
        # PERFORMANCE (2026-10-25 refactor, no rule change):
        # the wrap chain is built once at construction and its
        # objects are never replaced, so cache the walk result
        # by type name instead of re-traversing ~40 objects x
        # 15 attributes on every lookup (called many times per
        # day by step() helpers).  The cache is keyed also on
        # the base object's identity, so if a caller ever
        # replaced the chain root (tests do this on fresh
        # worlds), it rebuilds instead of returning a stale
        # object.  A miss is cached as None only for this base.
        cache = getattr(self, "_find_cache", None)
        if cache is None:
            cache = {}
            self._find_cache = cache
        key = (id(getattr(self, "base", None)), type_name)
        if key in cache:
            return cache[key]
        found = None
        for obj in self._walk():
            if type(obj).__name__ == type_name:
                found = obj
                break
        cache[key] = found
        return found

    def _configure_capital_seat(self) -> None:
        gov = self._find_obj("GovernmentsWorld")
        if gov is None:
            return
        country = (getattr(gov, "governments", {}) or {}).get(FIRST_ENTRY.government_id)
        if country is not None:
            self.capital.seat_government_name = getattr(country, "name", self.capital.seat_government_name)
            holder = getattr(country, "holder", None)
            if holder is not None:
                self.capital.chancellor_name = getattr(holder, "name", "")

    def places(self) -> List[str]:
        try:
            return list(self.base.places())
        except Exception:
            return list(TOWNS)

    def _place_population(self, town: str) -> float:
        try:
            return float(self.base._place_population(town))
        except Exception:
            return float(TOWN_POPULATION.get(town, 0.0))

    # -- population-growth flag ---------------------------------------
    def _growth_ready(self) -> bool:
        demo = self._find_obj("DemographicsWorld")
        if demo is None:
            return False
        try:
            total = float(demo.total_population)
            births = float(demo.total_births)
            deaths = float(demo.total_deaths)
            # Ruling (a), Dennis 2026-10-27: the gate tests NATURAL
            # increase, not war deaths. Cumulative war deaths are
            # the DURABLE applied figure (the war_deaths_applied
            # log, whose applied_total is exactly what was debited
            # into deaths_total), so pending (unapplied) deaths
            # affect neither leg, and a no-war chain (empty log,
            # or no log at all) behaves exactly as the old gate.
            # The 27,005 bar is UNCHANGED; only which deaths count
            # changes. Day 74 failed on the TOTAL leg (27004.24 <
            # 27,005 with natural net still +18.55), so both legs
            # must use natural figures — a births-only fix would
            # have fixed nothing.
            war = 0.0
            for rec in getattr(demo, "war_deaths_applied", []) or []:
                war += float(rec.get("applied_total",
                                     rec.get("count", 0.0)))
            natural_total = total + war
            natural_deaths = deaths - war
        except Exception:
            return False
        return (natural_total >= POP_GROWTH_TOTAL_MIN
                and births > natural_deaths)

    # -- capital --------------------------------------------------------
    def _capital_staff_target(self) -> float:
        pop = live_town_population(
            getattr(self, "cw", None), self.capital_town,
            "capital_staff",
            TOWN_POPULATION.get(self.capital_town, 0.0))
        return float(max(CAPITAL_STAFF_MIN,
                         int(pop // 1000) * CAPITAL_STAFF_PER_1000))

    def _step_capital(self) -> None:
        if self.capital.designation_day is None:
            self.capital.designation_day = self.day
            self.events.append(
                f"Day {self.day}: CAPITAL DESIGNATED: {self.capital_town} "
                f"is the capital city of the first entry (setting CAPITAL_TOWN, "
                f"seat of {self.capital.seat_government_name}, "
                f"holder {self.capital.chancellor_name or 'unrecorded'})")
        self.capital.staff = self._capital_staff_target()
        cost = self.capital.admin_cost_per_day
        self.capital.allocations_total += CAPITAL_ALLOCATION_PER_DAY
        self.capital.spending_total += cost
        self.capital.fund_balance = (self.capital.fund_seed
                                     + self.capital.allocations_total
                                     - self.capital.spending_total)
        self.capital.admin_days += 1

    def _labour_supply(self, town: str) -> float:
        demo = self._find_obj("DemographicsWorld")
        if demo is not None:
            try:
                if town in getattr(demo, "cohorts", {}):
                    return float(demo.cohorts[town].labour_supply)
            except Exception:
                pass
        return float(self._place_population(town) * 0.45)

    # -- town tracking ---------------------------------------------------
    def _track_towns(self) -> None:
        exp = self._find_obj("ExpansionWorld")
        if exp is None:
            return
        for s in exp.settlements:
            if s.name not in self._towns_seen:
                self._towns_seen[s.name] = {
                    "trigger": s.trigger, "formed_day": s.formed_day,
                    "county": s.county_name, "charter_level": s.charter_level,
                    "charter_authority": s.charter_authority_id,
                    "charter_score": s.charter_score,
                    "origins": list(s.origins),
                    "dominant_origin": s.dominant_origin,
                }
                self.events.append(
                    f"Day {self.day}: NEW TOWN OPERATING: {s.name} "
                    f"(trigger {s.trigger}, formed day {s.formed_day}, "
                    f"county {s.county_name}, charter {s.charter_level} "
                    f"{s.charter_authority_id} score {s.charter_score:.2f})")
        cand = getattr(exp, "_candidate", None)
        if cand is not None and cand.name not in self._towns_seen:
            self._towns_seen[cand.name] = {
                "trigger": cand.trigger, "formed_day": None,
                "county": cand.county_name, "charter_level": cand.charter_level,
                "charter_authority": cand.charter_authority_id,
                "charter_score": cand.charter_score,
                "origins": list(cand.origins),
                "dominant_origin": cand.dominant_origin,
                "candidate_status": cand.status,
            }

    def expansion_settlements(self) -> List[object]:
        exp = self._find_obj("ExpansionWorld")
        return list(getattr(exp, "settlements", [])) if exp is not None else []

    def expansion_candidate(self):
        exp = self._find_obj("ExpansionWorld")
        return getattr(exp, "_candidate", None) if exp is not None else None

    def expansion_population_total(self) -> float:
        """Expansion-ledger total: origin-remaining + settlements.

        Since births-refill this is living stock through
        yesterday, so it equals the baseline plus the snapshot's
        natural change, and trails demographics canonical by
        today's natural increment alone. Standalone or off it
        still equals 27,000 exactly. Never sum the two ledgers;
        the lag is the stated difference between them."""
        exp = self._find_obj("ExpansionWorld")
        if exp is None:
            return float(sum(TOWN_POPULATION.values()))
        remaining = sum(exp.remaining_population(t) for t in TOWNS)
        return remaining + sum(s.population for s in exp.settlements)

    def demographics_total(self) -> float:
        demo = self._find_obj("DemographicsWorld")
        if demo is None:
            return 0.0
        try:
            return float(demo.total_population)
        except Exception:
            return 0.0

    # -- downstream reach -----------------------------------------------
    def reach_table(self) -> Dict[str, Dict[str, object]]:
        """Per new town, per system: does the wrapped layer's own
        record reach this town?  Read empirically, never asserted."""
        out: Dict[str, Dict[str, object]] = {}
        base = self.base
        # Missing-gaps layer records (town-keyed dicts).
        mg = {
            "care_home": getattr(base, "care_homes", {}),
            "food_stock": getattr(base, "food", {}),
            "income_welfare": getattr(base, "income_funds", {}),
            "fire_pricing": getattr(base, "fire_pricing", {}),
        }
        # Earlier layers, found by type name.
        emerg = self._find_obj("EmergencyWorld")
        health = self._find_obj("HealthWorld")
        edu = self._find_obj("EducationWorld")
        sec = self._find_obj("SecurityForcesWorld")
        infra = self._find_obj("InfrastructureWorld")
        rel = self._find_obj("ReligionCultureWorld")
        innov = self._find_obj("InnovationWorld")
        indiv = self._find_obj("IndividualisationWorld")

        def towns_with(records, town_attr: str = "town"):
            towns = set()
            try:
                for rec in records.values():
                    towns.add(getattr(rec, town_attr, ""))
            except Exception:
                pass
            return towns

        layer_towns = {
            "emergency_station": towns_with(getattr(emerg, "stations", {}) or {}),
            "hospital": towns_with(getattr(health, "hospitals", {}) or {}),
            "school": towns_with(getattr(edu, "schools", {}) or {}),
            "security_force": towns_with(getattr(sec, "forces", {}) or {}),
            "infrastructure": towns_with(getattr(infra, "facilities", {}) or {}),
            "religion_org": towns_with(getattr(rel, "orgs", {}) or {}),
            "innovation_lab": towns_with(getattr(innov, "labs", {}) or {}),
        }
        # Individualisation: landlords and travellers are town-keyed
        # aggregates in that layer's own structures.
        indiv_towns = set()
        if indiv is not None:
            for attr in ("landlords", "pop_landlords", "travellers_by_town"):
                rec = getattr(indiv, attr, None)
                if isinstance(rec, dict):
                    indiv_towns.update(rec.keys())
            # Traveller records carry a destination attribute.
            for rec in (getattr(indiv, "travellers", []) or []):
                dest = getattr(rec, "destination", None) or getattr(rec, "town", None)
                if dest:
                    indiv_towns.add(dest)
        layer_towns["individualisation"] = indiv_towns
        # Case register: cases town-keyed in the missing-gaps register.
        reg_towns = set()
        for case in (getattr(base, "register", {}) or {}).values():
            reg_towns.add(getattr(case, "town", ""))
        layer_towns["case_register"] = reg_towns

        for s in self.expansion_settlements():
            row: Dict[str, object] = {}
            for key, rec in mg.items():
                row[key] = s.name in rec
            for key, towns in layer_towns.items():
                row[key] = s.name in towns
            out[s.name] = row
        return out

    # -- one day ----------------------------------------------------------
    def step(self) -> None:
        exp = self._find_obj("ExpansionWorld")
        if exp is not None:
            # Flag BEFORE the wrapped step, so the wrapped
            # expansion world reads it during its own step.
            exp._pop_growth_ready = self._growth_ready()
            exp.expansion_mode = self.expansion_mode
            if self.expansion_mode in ("population_growth", "both"):
                exp.max_settlements_limit = float("inf")
        self.base.step()
        self.day = self.base.day
        self._step_capital()
        self._track_towns()

    def run(self, days: int) -> "TownsCapitalWorld":
        for _ in range(days):
            self.step()
        return self

    # -- totals / validation ----------------------------------------------
    def totals(self) -> Dict[str, float]:
        settlements = self.expansion_settlements()
        cand = self.expansion_candidate()
        t: Dict[str, float] = {
            "settlements_operating": float(len(settlements)),
            "settlements_population": float(sum(s.population for s in settlements)),
            "total_migrants": float(sum(s.migrants_total for s in settlements)),
            "expansion_population_total": self.expansion_population_total(),
            "demographics_total": self.demographics_total(),
            "candidate_in_progress": 1.0 if cand is not None else 0.0,
            "growth_triggered_towns": float(sum(
                1 for s in settlements if getattr(s, "trigger", "") == "population_growth")),
            "pressure_triggered_towns": float(sum(
                1 for s in settlements if getattr(s, "trigger", "") == "pressure")),
            "counties_promoted": float(sum(len(s.counties) for s in settlements)),
            "capital_staff": float(self.capital.staff),
            "capital_fund_balance": float(self.capital.fund_balance),
            "capital_allocations": float(self.capital.allocations_total),
            "capital_spending": float(self.capital.spending_total),
            "capital_admin_days": float(self.capital.admin_days),
            "capital_labour_supply": float(self._labour_supply(self.capital_town)),
        }
        return t

    def validate(self):
        base_passed, base_checks, base_gaps = self.base.validate()
        checks: List[str] = list(base_checks)
        gaps: List[str] = list(base_gaps)
        # Capital fund identity.
        expect = (self.capital.fund_seed + self.capital.allocations_total
                  - self.capital.spending_total)
        if abs(expect - self.capital.fund_balance) > 0.01:
            gaps.append(f"capital fund does not reconcile: {self.capital.fund_balance:,.2f} "
                        f"!= seed {self.capital.fund_seed:,.2f} + allocations "
                        f"{self.capital.allocations_total:,.2f} - spending "
                        f"{self.capital.spending_total:,.2f}")
        else:
            checks.append(f"capital fund reconciles: seed ${self.capital.fund_seed:,.2f} + "
                          f"allocations ${self.capital.allocations_total:,.2f} - spending "
                          f"${self.capital.spending_total:,.2f} = "
                          f"${self.capital.fund_balance:,.2f}")
        # Capital designation.
        if self.capital.town != CAPITAL_TOWN and self.capital.town != self.capital_town:
            gaps.append("capital town does not match the CAPITAL_TOWN setting")
        else:
            checks.append(f"capital designated: {self.capital.town} (day "
                          f"{self.capital.designation_day}, seat "
                          f"{self.capital.seat_government_name})")
        if self.capital.designation_day is None:
            gaps.append("capital never designated in the run")
        # Expansion-ledger population conservation. Baseline is
        # the geography constant, unless generated pre-sim
        # history ran and recorded its post-trace day-0
        # populations on the expansion object (history_gen.py)
        # — history legitimately redefines day 0 (§6.7 net
        # deltas), so the check must conserve against THAT
        # total, not the constant. No history => old path.
        total = self.expansion_population_total()
        exp = self._find_obj("ExpansionWorld")
        day0 = getattr(exp, "history_day0_populations", None) \
            if exp is not None else None
        if day0:
            baseline = sum(day0.get(t, TOWN_POPULATION.get(t, 0.0))
                           for t in TOWNS)
        else:
            baseline = sum(TOWN_POPULATION.values())
        # Births-refill: baseline (history day-0 respected above)
        # plus the snapshot natural scoped to what this total
        # actually sums -- TOWNS plus the settlements, retired
        # included, because a closed settlement's natural change
        # is sitting in the towns' ledger. That scope is the
        # snapshot global on the single-country chain.
        _bsnap = (exp._births_live_snapshot()
                  if exp is not None
                  and hasattr(exp, "_births_live_snapshot") else None)
        if _bsnap is not None:
            _nat = _bsnap.get("natural") or {}
            baseline += (
                sum(float(_nat.get(t, 0.0)) for t in TOWNS)
                + sum(float(_nat.get(s.settlement_id, 0.0))
                      for s in exp.settlements)
                + sum(float(v) for v in
                      (_bsnap.get("retired_natural") or {}).values()))
        if abs(total - baseline) > 1.0:
            gaps.append(f"expansion population does not conserve: {total:,.2f} != "
                        f"{baseline:,.2f}")
        else:
            checks.append(f"expansion population conserves: {total:,.0f} "
                          f"(origin-remaining + settlements, no created population)")
        # Every operating settlement carries a documented trigger.
        for s in self.expansion_settlements():
            if getattr(s, "trigger", "") not in ("pressure", "population_growth"):
                gaps.append(f"settlement {s.name} has no documented trigger")
        # County promotion only at/above the unchanged threshold.
        for s in self.expansion_settlements():
            if s.counties and s.population < COUNTY_POP_MIN:
                gaps.append(f"county promoted below threshold in {s.name}")
        passed = base_passed and not gaps
        return passed, checks, gaps

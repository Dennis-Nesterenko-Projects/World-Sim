"""Fertility that responds to measured living conditions (Dennis, 2026-10-26:
factor in EVERY variable that affects fertility in real life AND is
measured in the sim -- not a hand-picked subset; a variable with no
real-life fertility relevance is NOT a factor merely because it exists).

WHY A WRAPPER ALONE CANNOT REACH BIRTHS
----------------------------------------
Births are computed inside DemographicsWorld.step(), which calls
TownCohorts.step_day() for every town/settlement with a FIXED formula
(world_sim/demographics.py:427-431: fertile band x 0.012 / 0.50 / 360).
There was no hook, no multiplier attribute, and no state a wrapper
could set -- and, as the demographic package header states, a wrapper
that runs AFTER base.step() cannot undo a birth that already happened
that day.  So the smallest inner-module change was made, and only
that: TownCohorts gained a `fertility_multiplier` field (default
1.0, so every pre-existing run is unchanged) and step_day() multiplies
its births by it (clamped to [0, 2] as a safety bound).  This wrapper
sets that field on every cohort BEFORE each base step, from indices
measured at the start of the day (i.e. after the previous day's step).
A settlement created during a base step keeps the default 1.0 for its
first day and picks the multiplier up the next day; that lag is stated,
not hidden.

THE 0.012 vs 0.024 DISCREPANCY, RESOLVED FROM CODE
---------------------------------------------------
There is no discrepancy.  demographics.py:188 sets BIRTH_RATE_ANNUAL =
0.012 crude births per capita per sim year, and :205 derives
FERTILE_BIRTH_RATE_ANNUAL = 0.012 / INITIAL_FERTILE_SHARE (0.50) =
0.024 births per fertile person per sim year.  Both numbers describe
the same base rate; the wrapper multiplies that base rate, it does not
replace it.

FACTOR RULE, STATED EXACTLY
----------------------------
Every factor is a bounded multiplier on the base rate, computed from
a signal the sim already measures (file/line for each source is in
the FACTORS table in compute_factors' docstring and in the vault
report).  Most factors use the uniform form

    factor = clamp(1 + slope * (neutral - signal), lo, hi)

for a bad-when-high signal (food insecurity, crowding, disease,
unemployment, crime, fear, radicalisation, dependency, cost of
living, displacement), or the mirror form 1 + slope * (signal -
neutral) for a good-when-high signal (cohesion, trust/approval).
Income and wealth are indexed to their first measured values because
the sim has no absolute poverty line: a real wage (or wealth per
capita) at its reference level gives exactly 1.00, above gives more,
below gives less.  Wealth's reference latches on the first non-zero
measurement (families do not exist at day 0, so a day-0 reference
would be 0.0 and pin the factor at 1.00 forever -- a bug found in
the first 75-day run and fixed before delivery).  The combined
multiplier is the product of all factors,
clamped to [0.70, 1.30], so no combination of bad (or good) days can
explode or collapse births: at the combined floor, births are 70% of
the base rate; at the ceiling, 130%.  Every factor's daily value is
logged in Entities/fertility.md, so the effect is auditable.

NOT INCLUDED, AND WHY (real-life factors the sim does not measure)
-------------------------------------------------------------------
- Female education / contraception: the sim measures school
  enrolment and a skill index, but neither is cohort- or
  sex-specific, and the skill index is 0.0 through a 75-day run;
  turning it into a fertility factor would invent a mechanism.
- Childcare availability: care homes in the sim are elderly care,
  not childcare; no childcare stock is measured.
- Marriage/partnership rates: families exist, but no partnership
  formation rate for the fertile cohort is measured.
- Child mortality as a fertility driver: health deaths are abstract
  layer deaths, never summed with demographic deaths (health.py
  header), so they cannot be used as a cohort mortality signal
  without double-counting.
- Patent counts, exchange prices, media counts: measured, but with
  no real-life fertility relevance; excluded by Dennis's rule.
- Town grievance as a signal: it is saturated at ~0.90-0.95 from
  day 1 in this chain (construction.py town_grievance floor), so
  it carries no variation to read; cohesion (which does move) is
  the social signal used instead, and the saturation is stated here.

No preset lists, no hardcoded ethnic/culture groups, no voting, no
rollback, no LLM call.  Determinism: dicts only, insertion order,
no Python set of strings in any signal path, no md5 draw replaced.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional

from world_sim.bail_prison import BailPrisonWorld
from world_sim.world_state import housing_stocks

COMBINED_FLOOR = 0.70
COMBINED_CEILING = 1.30


def clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))


# Each entry: (factor name, slope, neutral, lo, hi, direction)
# direction "down" = bad-when-high: 1 + slope*(neutral - signal)
# direction "up"   = good-when-high: 1 + slope*(signal - neutral)
FACTOR_SPECS = {
    "food": (0.30, 0.50, 0.85, 1.15, "down"),
    "income": (0.15, 1.00, 0.92, 1.08, "up"),
    "wealth": (0.10, 1.00, 0.95, 1.05, "up"),
    "housing": (0.20, 0.85, 0.90, 1.10, "down"),
    "health": (0.25, 0.00, 0.85, 1.00, "down"),
    "employment": (0.25, 0.20, 0.85, 1.05, "down"),
    "security": (0.20, 0.30, 0.90, 1.05, "down"),
    "cohesion": (0.20, 0.75, 0.95, 1.05, "up"),
    "trust": (0.20, 0.60, 0.90, 1.10, "up"),
    "fear": (0.25, 0.30, 0.85, 1.05, "down"),
    "radicalisation": (0.25, 0.25, 0.85, 1.05, "down"),
    "dependency": (0.20, 0.55, 0.90, 1.10, "down"),
    "cost_of_living": (0.20, 1.00, 0.90, 1.05, "down"),
    "displacement": (2.00, 0.00, 0.90, 1.00, "down"),
}

# Signal sources, for the vault report (all measured, none invented):
#  food: MissingGapsWorld.food stock vs one day's need
#        (FOOD CHAIN, D8 step 11a: NEEDS scale 0.10/person/day;
#        the old 0.50 FoodTown scale is retired -- stock cover
#        now divides by 0.10 x pop, so the food factor unpins
#        from its 0.85 floor as real stocks grow)
#  income: EconomyWorld band_wage x band_workers / price index
#        (economy.py:284-285 bands, :392-428 wage bill, index_history)
#  wealth: FamiliesWorld families' cash + deposit per capita
#        (families.py family cash/deposit fields)
#  housing: HousingWorld stocks occupied share (housing.py TownStock)
#  health: HealthWorld outbreaks community cases (health.py:453-545)
#  employment: SafetyNetWorld claimants today / working-age pop
#        (safety_net.py:385-402 totals, claims)
#  security: SecurityForcesWorld cases_total, daily delta
#        (missing_gaps.py register reads the same count)
#  cohesion: PopulationTraitsWorld group_traits cohesion mean
#        (population_traits.py:310-314 GroupTrait)
#  trust: GovernmentsWorld governments' trust + holder approval mean
#        (governments.py:215,233)
#  fear / radicalisation: PopulationTraitsWorld traits means
#        (population_traits.py:268-275 TownTrait)
#  dependency: DemographicsWorld cohorts (children+elderly)/working
#        (demographics.py TownCohorts.dependency_ratio)
#  cost_of_living: EconomyWorld index_history last value / 100
#  displacement: construction ledgers displaced_lab + displaced_skilled
#        (construction.py:373-384 TownLedger)


def compute_factors(signals: Dict[str, float]) -> Dict[str, float]:
    """Pure factor computation from normalised signals (no state).

    `signals` maps each FACTOR_SPECS key to its normalised signal
    (income/wealth already expressed as ratios to day 1).  Missing
    signals are neutral, i.e. factor 1.00 -- a missing layer must
    never crash a run or invent a value.
    """
    out: Dict[str, float] = {}
    for name, (slope, neutral, lo, hi, direction) in FACTOR_SPECS.items():
        signal = float(signals.get(name, neutral))
        if direction == "up":
            value = 1.0 + slope * (signal - neutral)
        else:
            value = 1.0 + slope * (neutral - signal)
        out[name] = clamp(value, lo, hi)
    return out


def combined_multiplier(factors: Dict[str, float]) -> float:
    """Product of all factors, clamped to [0.70, 1.30]."""
    product = 1.0
    for value in factors.values():
        product *= float(value)
    return clamp(product, COMBINED_FLOOR, COMBINED_CEILING)


@dataclass
class FertilityDay:
    day: int
    signals: Dict[str, float] = field(default_factory=dict)
    factors: Dict[str, float] = field(default_factory=dict)
    combined: float = 1.0
    births_today: float = 0.0
    counterfactual_births_today: float = 0.0


class FertilityWorld:
    """BailPrisonWorld + fertility responding to measured conditions.

    `base` is optional: re-validation on a newer chain passes the
    chain in (e.g. FoodChainWorld for the food-chain fertility
    re-validation).  Default is exactly the old construction."""

    def __init__(self, seed: int = 20261024, base=None):
        self.seed = seed
        self.day = 0
        # _walk ablation (2026-11-09): see food_chain.py. Cache found
        # layer objects persistently; the result is stored
        # unconditionally, including None (layers are fixed at
        # construction, so a not-found result can never become
        # found later in the same instance).
        self._obj_cache: Dict[str, object] = {}
        self.base = base if base is not None else BailPrisonWorld(seed=seed)
        self.cw = self.base.cw
        self.events: List[str] = []
        # GRIEVANCE-TRUTH AUDIT (G9): fallback flags for the
        # cohesion 0.75 and trust 0.60 neutrals (see _signals).
        self.cohesion_fallback_used: bool = False
        self.trust_fallback_used: bool = False
        self.history: List[FertilityDay] = []
        self._income_ref: Optional[float] = None
        self._wealth_ref: Optional[float] = None
        self._prev_cases_total: Optional[float] = None
        self.counterfactual_births_cum = 0.0

    # -- chain walk (same vars-traversal as wage_clearing) ---------
    def _walk(self):
        seen = set()
        stack = [self.base]
        while stack:
            obj = stack.pop()
            if obj is None or id(obj) in seen:
                continue
            seen.add(id(obj))
            yield obj
            try:
                vals = list(vars(obj).values())
            except Exception:
                continue
            for v in vals:
                if isinstance(v, dict):
                    stack.extend(v.values())
                elif isinstance(v, list):
                    stack.extend(v)
                elif hasattr(v, "__dict__"):
                    stack.append(v)

    def _find_obj(self, type_name: str):
        if type_name in self._obj_cache:
            return self._obj_cache[type_name]
        found = None
        for obj in self._walk():
            if type(obj).__name__ == type_name:
                found = obj
                break
        self._obj_cache[type_name] = found
        return found

    # -- signal measurement (state at start of day) -----------------
    def _measure(self) -> Dict[str, float]:
        demo = self._find_obj("DemographicsWorld")
        cohorts = []
        if demo is not None:
            cohorts = list((getattr(demo, "cohorts", {}) or {}).values()) + \
                list((getattr(demo, "settlement_cohorts", {}) or {}).values())
        total_pop = sum(tc.total for tc in cohorts) if cohorts else 27000.0
        working = sum(tc.working_age for tc in cohorts) if cohorts else 0.0
        signals: Dict[str, float] = {}

        # Food: population-weighted insecurity from stock cover.
        # FOOD CHAIN: one day's need is NEEDS food 0.10 x pop
        # (not the retired 0.50 FoodTown scale); insecurity hits 0
        # at the 2.0-day stock-cover target (design O2).
        mg = self._find_obj("MissingGapsWorld")
        if mg is not None and getattr(mg, "food", None):
            wsum = isum = 0.0
            for town, ft in mg.food.items():
                try:
                    pop = float(mg._place_population(town))
                except Exception:
                    pop = 0.0
                if pop <= 0:
                    continue
                stock_days = float(getattr(ft, "stock", 0.0)) / (0.10 * pop)
                insecurity = clamp(1.0 - stock_days / 2.0, 0.0, 1.0)
                wsum += pop
                isum += pop * insecurity
            signals["food"] = (isum / wsum) if wsum > 0 else 0.50
        else:
            signals["food"] = 0.50

        # Income: mean band wage / price index, indexed to day 1.
        eco = self._find_obj("EconomyWorld")
        real = None
        if eco is not None:
            wages = getattr(eco, "band_wage", {}) or {}
            workers = getattr(eco, "band_workers", {}) or {}
            num = den = 0.0
            for key, n in workers.items():
                band = key[1] if isinstance(key, tuple) and len(key) > 1 else key
                if band in wages and n:
                    num += float(wages[band]) * float(n)
                    den += float(n)
            mean_wage = (num / den) if den > 0 else 2.0
            hist = getattr(eco, "index_history", []) or []
            index = float(hist[-1][1]) if hist else 100.0
            real = mean_wage / (index / 100.0) if index > 0 else mean_wage
        if real is not None:
            if self._income_ref is None:
                self._income_ref = real
            signals["income"] = clamp(real / self._income_ref, 0.5, 1.5) \
                if self._income_ref else 1.0
        else:
            signals["income"] = 1.0

        # Wealth: family cash + deposit per capita, indexed to day 1.
        fam = self._find_obj("FamiliesWorld")
        wealth = None
        if fam is not None and total_pop > 0:
            families = getattr(fam, "families", {}) or {}
            wealth = sum(float(getattr(f, "cash", 0.0)) + float(getattr(f, "deposit", 0.0))
                         for f in families.values()) / total_pop
        if wealth is not None:
            # Families do not exist at day 0 (wealth 0.0), so the
            # reference latches on the first NON-ZERO measurement
            # (day 1 in practice), not on a 0.0 that would divide
            # by zero and pin the factor at 1.00 forever.
            if not self._wealth_ref:
                self._wealth_ref = wealth if wealth > 0 else None
            signals["wealth"] = clamp(wealth / self._wealth_ref, 0.5, 2.0) \
                if self._wealth_ref else 1.0
        else:
            signals["wealth"] = 1.0

        # Housing: occupied share of stock (crowding).
        hou = self._find_obj("HousingWorld")
        if hou is not None and housing_stocks(hou):
            tsum = osum = 0.0
            for stock in housing_stocks(hou).values():
                total = float(getattr(stock, "total", 0.0))
                vacant = float(getattr(stock, "vacant", 0.0))
                tsum += total
                osum += max(0.0, total - vacant)
            signals["housing"] = (osum / tsum) if tsum > 0 else 0.85
        else:
            signals["housing"] = 0.85

        # Health: active community cases per capita, scaled x100.
        hw = self._find_obj("HealthWorld")
        if hw is not None and total_pop > 0:
            active = sum(float(getattr(o, "community", 0.0))
                         for o in (getattr(hw, "outbreaks", {}) or {}).values())
            signals["health"] = clamp(active / total_pop * 100.0, 0.0, 1.0)
        else:
            signals["health"] = 0.0

        # Employment: safety-net claimants today / working-age pop.
        sn = self._find_obj("SafetyNetWorld")
        if sn is not None and working > 0:
            claimants = sum(float(v) for v in
                            (getattr(sn, "_claimants_today", {}) or {}).values())
            signals["employment"] = clamp((claimants / working) / 0.10, 0.0, 1.0)
        else:
            signals["employment"] = 0.20

        # Security: new security cases yesterday, scaled to 5/day.
        sec = self._find_obj("SecurityForcesWorld")
        if sec is not None:
            total_cases = float(getattr(sec, "cases_total", len(getattr(sec, "cases", []) or [])))
            if self._prev_cases_total is None:
                self._prev_cases_total = total_cases
                signals["security"] = 0.30
            else:
                new_cases = max(0.0, total_cases - self._prev_cases_total)
                self._prev_cases_total = total_cases
                signals["security"] = clamp(new_cases / 5.0, 0.0, 1.0)
        else:
            signals["security"] = 0.30

        # Cohesion / fear / radicalisation: trait means.
        traits = self._find_obj("PopulationTraitsWorld")
        if traits is not None:
            groups = list((getattr(traits, "group_traits", {}) or {}).values())
            towns = list((getattr(traits, "traits", {}) or {}).values())
            if groups:
                signals["cohesion"] = sum(float(g.cohesion) for g in groups) / len(groups)
            else:
                # G9: 0.75 neutral kept, now flagged.
                self.cohesion_fallback_used = True
                signals["cohesion"] = 0.75
            if towns:
                signals["fear"] = sum(float(t.fear) for t in towns) / len(towns)
                signals["radicalisation"] = sum(
                    float(t.radicalisation_pressure) for t in towns) / len(towns)
            else:
                signals["fear"] = 0.30
                signals["radicalisation"] = 0.25
        else:
            # G9: 0.75 neutral kept, now flagged.
            self.cohesion_fallback_used = True
            signals["cohesion"] = 0.75
            signals["fear"] = 0.30
            signals["radicalisation"] = 0.25

        # Trust / approval: government means.
        gov = self._find_obj("GovernmentsWorld")
        if gov is not None:
            govs = list((getattr(gov, "governments", {}) or {}).values())
            if govs:
                trust = sum(float(g.trust) for g in govs) / len(govs)
                appr = sum(float(getattr(g.holder, "approval", 0.6)) for g in govs) / len(govs)
                signals["trust"] = (trust + appr) / 2.0
            else:
                # G9: 0.60 seeded-trust neutral kept, now flagged.
                self.trust_fallback_used = True
                signals["trust"] = 0.60
        else:
            self.trust_fallback_used = True
            signals["trust"] = 0.60

        # Dependency ratio from cohorts.
        if cohorts and working > 0:
            dep = sum(tc.counts.get("children", 0.0) + tc.counts.get("elderly", 0.0)
                      for tc in cohorts) / working
            signals["dependency"] = dep
        else:
            signals["dependency"] = 0.55

        # Cost of living: price index / 100.
        if eco is not None:
            hist = getattr(eco, "index_history", []) or []
            signals["cost_of_living"] = (float(hist[-1][1]) / 100.0) if hist else 1.0
        else:
            signals["cost_of_living"] = 1.0

        # Displacement: displaced labour / total population.
        ledgers = getattr(self.cw, "ledgers", {}) or {}
        if ledgers and total_pop > 0:
            disp = sum(float(getattr(l, "displaced_lab", 0.0)) + float(getattr(l, "displaced_skilled", 0.0))
                       for l in ledgers.values())
            signals["displacement"] = disp / total_pop
        else:
            signals["displacement"] = 0.0
        return signals

    # -- one day ------------------------------------------------------
    def step(self) -> None:
        signals = self._measure()
        factors = compute_factors(signals)
        combined = combined_multiplier(factors)
        demo = self._find_obj("DemographicsWorld")
        prev_births = float(demo.total_births) if demo is not None else 0.0
        if demo is not None:
            for tc in list((getattr(demo, "cohorts", {}) or {}).values()) + \
                    list((getattr(demo, "settlement_cohorts", {}) or {}).values()):
                tc.fertility_multiplier = combined
        self.base.step()
        self.day = self.base.day
        births_today = 0.0
        if demo is not None:
            births_today = float(demo.total_births) - prev_births
        counterfactual = (births_today / combined) if combined > 0 else births_today
        self.counterfactual_births_cum += counterfactual
        self.history.append(FertilityDay(
            day=self.day, signals=dict(signals), factors=dict(factors),
            combined=combined, births_today=births_today,
            counterfactual_births_today=counterfactual))

    def run(self, days: int) -> "FertilityWorld":
        for _ in range(days):
            self.step()
        return self

    # -- totals / validation ------------------------------------------
    def totals(self) -> Dict[str, float]:
        t: Dict[str, float] = dict(self.base.totals())
        demo = self._find_obj("DemographicsWorld")
        if demo is not None:
            t["fertility_births"] = float(demo.total_births)
        t["fertility_counterfactual_births"] = float(self.counterfactual_births_cum)
        if self.history:
            last = self.history[-1]
            t["fertility_combined"] = float(last.combined)
            for name, value in last.factors.items():
                t[f"fertility_factor_{name}"] = float(value)
            for name, value in last.signals.items():
                t[f"fertility_signal_{name}"] = float(value)
        return t

    def validate(self):
        passed, checks, gaps = self.base.validate()
        checks = list(checks)
        gaps = list(gaps)
        if len(self.history) != self.day:
            gaps.append(f"fertility history {len(self.history)} != day {self.day}")
        else:
            checks.append(f"fertility history: {len(self.history)} days logged")
        for rec in self.history:
            if not (COMBINED_FLOOR - 1e-9 <= rec.combined <= COMBINED_CEILING + 1e-9):
                gaps.append(f"day {rec.day}: combined multiplier {rec.combined} outside bounds")
                break
            for name, (slope, neutral, lo, hi, _d) in FACTOR_SPECS.items():
                if not (lo - 1e-9 <= rec.factors.get(name, 1.0) <= hi + 1e-9):
                    gaps.append(f"day {rec.day}: factor {name} outside bounds")
                    break
        else:
            checks.append("fertility factors and combined multiplier within bounds every day")
        passed = passed and not gaps
        return passed, checks, gaps

"""Age cohorts and demographics for World-Sim, on top of the
corruption backbone (which sits on expansion / media /
transport / property / insurance / housing / families /
companies).

WHAT WAS MISSING, AND WHAT THIS ADDS
--------------------------------------
Until now, population was a single number per town
(TOWN_POPULATION, minus expansion migrants).  There were
no children, no workers by age, no elderly, no births, no
deaths, and no retirement — so nothing in the sim could
age, and family succession could only trigger on a
headship term, a home-company closure, or a court role
removal.  This layer adds age cohorts as a general
demographic structure, not a preset population list, and
wires two of its effects into the backbone for real:
elderly share moves health-service demand (services hook),
and an ageing death can trigger a family succession
(families hook).  Everything else demographic is measured
and reported (labour supply by cohort, dependency ratio,
school-age demand), and the report says plainly which
effects are wired and which are only measured.

COHORTS (documented boundaries, model parameters)
-------------------------------------------------
* children:      ages 0-17   (width 18 years)
* young_working: ages 18-34  (width 17 years)
* prime_working: ages 35-54  (width 20 years)
* older_working: ages 55-64  (width 10 years)
* elderly:       ages 65+    (no upper width; leaves by death)

Initial shares (model parameters, same for every town,
applied to that town's day-0 population): children 0.22,
young_working 0.24, prime_working 0.26, older_working 0.14,
elderly 0.14.  These are starting shares for a 1995 town,
not a claim about any real place, and they are not a
preset ethnic, class, or culture list — cohorts are age
bands only.

ONE SIM DAY, IN ORDER
----------------------
1. Backbone step (CorruptionWorld.step).  This may move
   migrants out of backbone towns and into settlements;
   the backbone itself creates no population (expansion
   validation proves remaining + settlements == 27,000).
2. Migration reconciliation, per town and per settlement:
   the CHANGE in the backbone population for a place
   since yesterday is applied proportionally across
   cohorts.  Reconciling to the backbone total itself
   would be wrong: the backbone total excludes
   demographic births and deaths, so rescaling to it
   would erase each day's births minus deaths.  Scaling
   proportionally (rather than moving only working-age
   people) is the documented simplification: the backbone
   reports migrants as aggregate population, not by age.
3. Ageing: each cohort flows into the next at
   cohort / width_years / DAYS_PER_YEAR per day, where
   DAYS_PER_YEAR = 360 (the reporting calendar's sim
   year: 12 months x 30 days).  Older_working -> elderly
   transitions are counted as retirements.
4. Deaths: each post-ageing cohort loses
   cohort * mortality_annual / DAYS_PER_YEAR per day.
   Annual mortality (model parameters): children 0.002,
   young_working 0.001, prime_working 0.002,
   older_working 0.008, elderly 0.045.
5. Births: fertile-age population (young + prime working)
   * 0.024 / DAYS_PER_YEAR per day (24 per 1,000
   fertile-age persons per sim year; at the initial
   fertile share of 0.50 this reproduces the old crude
   rate of 12 per 1,000 total population exactly),
   added to children.  DEMOGRAPHIC PACKAGE change:
   births were total population * 0.012 before.
   Settlement migration (step 2 for settlements) now
   carries the origin towns' cohort mix, not
   INITIAL_SHARES and not the settlement's own mix.
6. Effects: health demand factor and labour supply are
   recomputed from the new cohorts (see below).

Cohort counts are floats, so fractional daily flows are
real: over a 75-day run, ~0.21 sim years pass, and
ageing/death/birth flows are tens of persons, not zero
and not a full lifetime.  A 75-day run does NOT show a
full lifetime; long-horizon behaviour (a cohort ageing
through, a population ageing until labour supply falls)
is proved in tests with the pure cohort engine over
thousands of days, and is labelled as such.

MEASURED EFFECTS
----------------
* Labour supply (working-age only): young_working * 0.65
  + prime_working * 0.80 + older_working * 0.60
  (participation rates, model parameters).  Children and
  elderly contribute 0 by construction — retirement
  removes a person from labour supply.  This is a
  reported supply; it does NOT overwrite the backbone
  labour-pool ledgers (which are employment ledgers with
  their own identity, and silently rewriting them would
  break backbone validation).  What it does change is
  reported: a town whose dependency ratio rises has a
  smaller demographic labour supply per capita, and
  that is measured per town, start vs end.
* Dependency ratio: (children + elderly) / working-age.
* School-age demand index: children (one school place
  per child, as a demand index, not a built school).
  It is reported, not yet wired into trade-school
  intake — trade schools draw from the backbone
  non-labour ledger, and wiring a second intake source
  would double-count students.  That wiring is a
  documented future hook, not claimed here.
* Health demand factor (WIRED): for health_services
  only, the services layer multiplies demand by
  demographic_health_factor_by_town[town], set by this
  layer after each step for the NEXT backbone day
  (same lag as the transport visitor factor):
      factor = clamp(1 + 2.0 * (elderly_share - 0.14),
                     0.80, 1.50)
  where 0.14 is the initial elderly share.  In a 75-day
  run the elderly share moves only slightly, so the
  factor moves slightly — reported exactly, not inflated.
* Ageing-death succession (WIRED, mechanism only in
  run): DemographicsWorld.trigger_ageing_death(town)
  queues one pending ageing death for that town; the
  families layer consumes it on its next step, succeeding
  the longest-serving head in that town (smallest
  head_since_day, deterministic) with trigger
  "ageing death (demographic layer)".  The run itself
  does NOT call this: backbone deaths are aggregate
  population deaths, and naming a specific family head
  as the deceased from an aggregate count would invent
  an identity.  So ageing-death successions in the run
  are expected to be 0 and are reported as such; the
  mechanism is proved in tests, where a death is
  explicitly triggered.  Successions by trigger are
  counted separately in the report, so ageing-death
  successions are never mixed into the headship-term
  count.

CONSERVATION
------------
For every place: cohort sum == backbone population for
that place + births - deaths for that place (within
floating tolerance 1.0).  Country total == 27,000 +
total births - total deaths.  Migration never creates
population: it only rescales cohorts to the backbone
population, which itself conserves (expansion layer).

No real LLM call, no voting, no god-mode, no rollback,
no second country, no hardcoded ethnic identities,
family names, company names, or town names.  Town names
in this module come from the backbone (TOWNS) and from
settlement objects at runtime.  Deterministic: no random
draws at all in the cohort engine (all flows are rates,
not draws); the only ordering choice (longest-serving
head first) is a deterministic sort.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List

from world_sim.corruption import CorruptionWorld
from world_sim.population_refresh import refresh_town_populations
from world_sim.services import TOWNS, TOWN_POPULATION

DAYS_PER_YEAR = 360

COHORTS = ("children", "young_working", "prime_working",
           "older_working", "elderly")
WORKING_COHORTS = ("young_working", "prime_working", "older_working")


class WarDeathIdentityError(ValueError):
    """deaths_total != ageing_deaths + war_deaths for a town.

    Raised loudly (never a silent gap entry) when the war-death
    identity fails, so a double-counted or dropped war death
    cannot hide inside an aggregate death figure.
    """


# War deaths (War Stage A, demographic side): debit order in REAL
# cohort names. Audit C2 governs: the design's "working-age
# cohorts first, then young-adult cohorts" at 80/20 is
# incoherent because young_working IS a working cohort
# (WORKING_COHORTS above), so the 80/20 split is dropped
# entirely. Restated order: prime_working, older_working,
# young_working (the working cohorts, most-established first),
# then children, then elderly last — never elderly-first by
# accident. The debit exhausts each cohort in order; it is
# not a percentage split, so every death is attributed to
# exactly one cohort and the total is exact.
WAR_DEBIT_ORDER = ("prime_working", "older_working", "young_working",
                   "children", "elderly")

# Age-band widths in years (elderly has no upper bound).
COHORT_WIDTH_YEARS = {
    "children": 18.0, "young_working": 17.0, "prime_working": 20.0,
    "older_working": 10.0, "elderly": float("inf"),
}

INITIAL_SHARES = {
    "children": 0.22, "young_working": 0.24, "prime_working": 0.26,
    "older_working": 0.14, "elderly": 0.14,
}

# Annual mortality by cohort (model parameters).
MORTALITY_ANNUAL = {
    "children": 0.002, "young_working": 0.001, "prime_working": 0.002,
    "older_working": 0.008, "elderly": 0.045,
}

BIRTH_RATE_ANNUAL = 0.012  # crude births per capita per sim year.
# DEMOGRAPHIC PACKAGE (ranks 3-5): births are NOT from total
# population any more.  The fertile-age band is young_working
# (18-34) + prime_working (35-54).  At the initial shares
# (0.24 + 0.26 = 0.50 of the population) the fertile rate that
# reproduces the old crude rate exactly is 0.012 / 0.50 = 0.024
# births per fertile person per sim year (24 per 1,000
# fertile-age persons per year).  Day-1 births are therefore
# unchanged, and births then fall as the fertile share falls
# with ageing — which is the point: ageing becomes visible
# in the birth rate, not just in the elderly share.  The
# formula below derives the fertile rate from
# BIRTH_RATE_ANNUAL / INITIAL_FERTILE_SHARE, so patching
# BIRTH_RATE_ANNUAL to 0 (as the no-births ageing test does)
# still suppresses births entirely.
FERTILE_COHORTS = ("young_working", "prime_working")
INITIAL_FERTILE_SHARE = INITIAL_SHARES["young_working"] + INITIAL_SHARES["prime_working"]

# Labour participation by working cohort (model parameters).
PARTICIPATION = {
    "young_working": 0.65, "prime_working": 0.80, "older_working": 0.60,
}

# Step 2 L3a ruled migration propensities (panel synthesis Q3,
# exact set, pre-registered): children move with parents, young
# most mobile. Same function every voluntary kind and channel;
# close/merge carry actual stock mix. Never adjusted because
# divergence looked small or large.
L3_PROPENSITIES = {
    "children": 1.0, "young_working": 2.0, "prime_working": 1.5,
    "older_working": 0.5, "elderly": 0.25,
}
L3_VOLUNTARY_KINDS = ("initial", "daily", "inter_town",
                      "voluntary_inflow", "voluntary_return")

BASE_ELDERLY_SHARE = INITIAL_SHARES["elderly"]
HEALTH_FACTOR_SLOPE = 2.0
HEALTH_FACTOR_MIN = 0.80
HEALTH_FACTOR_MAX = 1.50


def clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))


def l3_cohort_vector(counts: Dict[str, float], moved: float,
                     selective: bool = True,
                     cap_at_stock: bool = True) -> Dict[str, float]:
    """Cohort vector for one flow row, total exactly moved.

    Selective: movers per cohort in proportion to propensity x
    origin stock. Flat (selectivity-off / actual mix): in
    proportion to stock. Per-cohort stock caps waterfill with
    reallocation preserving the total; origin stock below moved
    is a loud failure for voluntary rows, never a clamp. Forced
    close/merge rows pass cap_at_stock=False, and since
    births-refill that isn't because the amounts disagree: the
    rows carry actual live stock, so backbone equals cohorts at
    the call to dust. The unclamped path stays so the vector
    carries the exact moved total in the actual stock mix even
    when dust or a hand-built row puts the cohort total a hair
    under it, rather than raising on a rounding difference the
    identity checks already measure."""
    total = sum(max(0.0, float(counts.get(c, 0.0))) for c in COHORTS)
    if moved <= 0:
        return {c: 0.0 for c in COHORTS}
    if total <= 0:
        raise ValueError(f"L3 cohort vector: origin stock {total} for moved {moved}")
    if cap_at_stock and moved > total + 1e-6:
        raise ValueError(
            f"L3 cohort vector: origin cohort total {total} < moved {moved}")
    weights = {c: (L3_PROPENSITIES[c] if selective else 1.0)
               * max(0.0, float(counts.get(c, 0.0))) for c in COHORTS}
    if not cap_at_stock:
        w = sum(weights.values())
        return {c: moved * weights[c] / w for c in COHORTS}
    out = {c: 0.0 for c in COHORTS}
    active = [c for c in COHORTS if weights[c] > 0]
    remaining = float(moved)
    while active and remaining > 1e-12:
        w = sum(weights[c] for c in active)
        capped = []
        for c in active:
            share = remaining * weights[c] / w
            room = max(0.0, float(counts.get(c, 0.0))) - out[c]
            if share >= room:
                out[c] += room
                capped.append(c)
            else:
                out[c] += share
        # Recompute from the total so waterfill cannot drift.
        remaining = float(moved) - sum(out.values())
        if not capped:
            break
        active = [c for c in active if c not in capped]
        if remaining > 1e-9 and active:
            # Capped cohorts kept only their room; loop gives the
            # shortfall to the rest in the same proportions.
            continue
        break
    # Exact total: dust to the largest uncapped cohort.
    drift = float(moved) - sum(out.values())
    if abs(drift) > 1e-12:
        room = {c: max(0.0, float(counts.get(c, 0.0))) - out[c] for c in COHORTS}
        c = max(COHORTS, key=lambda k: room[k] if drift > 0 else out[k])
        out[c] += drift
    return out


@dataclass
class TownCohorts:
    """Cohort counts for one place (town or settlement)."""

    name: str
    counts: Dict[str, float] = field(default_factory=dict)
    births_total: float = 0.0
    deaths_total: float = 0.0
    retirements_total: float = 0.0
    # War deaths (War Stage A, demographic side): cumulative
    # ageing deaths and war deaths are tracked separately so
    # the identity deaths_total == ageing + war can be
    # checked loudly instead of assumed. deaths_total is
    # the sum of both, and deaths_by_cohort counts both.
    ageing_deaths_total: float = 0.0
    war_deaths_total: float = 0.0
    war_deaths_by_cohort: Dict[str, float] = field(default_factory=dict)
    # Formation seed mix, for settlements only: the origin
    # cohort shares on the day the settlement cohort was
    # first created (empty for backbone towns, which are
    # initialised at INITIAL_SHARES, not seeded by
    # migration).  The demographic package compares the
    # current mix against this, so the reported deviation
    # is drift SINCE FORMATION, not a comparison against
    # the origins' current mix (which drifts in step and
    # would read ~0 even after real drift).
    seed_mix: Dict[str, float] = field(default_factory=dict)
    # Deaths by cohort, for reporting.
    deaths_by_cohort: Dict[str, float] = field(default_factory=dict)
    # Fertility multiplier (fertility.py): 1.0 by default, i.e. the
    # historical fixed formula is unchanged unless a wrapper sets
    # this from measured indices before the day's step.  It is a
    # per-place scalar so a wrapper can apply one country-wide
    # multiplier by setting every cohort's field to the same value.
    # The step clamps it to [0, 2] as a safety bound; the wrapper
    # itself clamps its combined multiplier much tighter.
    fertility_multiplier: float = 1.0

    def __post_init__(self) -> None:
        for cohort in COHORTS:
            self.counts.setdefault(cohort, 0.0)
            self.deaths_by_cohort.setdefault(cohort, 0.0)
            self.war_deaths_by_cohort.setdefault(cohort, 0.0)

    @property
    def total(self) -> float:
        return sum(self.counts.values())

    @property
    def working_age(self) -> float:
        return sum(self.counts[c] for c in WORKING_COHORTS)

    @property
    def labour_supply(self) -> float:
        """Working-age population weighted by participation."""
        return sum(self.counts[c] * PARTICIPATION[c]
                   for c in WORKING_COHORTS)

    @property
    def dependency_ratio(self) -> float:
        working = self.working_age
        if working <= 0:
            return 0.0
        return (self.counts["children"] + self.counts["elderly"]) / working

    @property
    def elderly_share(self) -> float:
        total = self.total
        return self.counts["elderly"] / total if total > 0 else 0.0

    @property
    def child_share(self) -> float:
        total = self.total
        return self.counts["children"] / total if total > 0 else 0.0

    @property
    def health_factor(self) -> float:
        return clamp(1.0 + HEALTH_FACTOR_SLOPE
                     * (self.elderly_share - BASE_ELDERLY_SHARE),
                     HEALTH_FACTOR_MIN, HEALTH_FACTOR_MAX)

    @property
    def school_demand_index(self) -> float:
        """One school place per child, as a demand index."""
        return self.counts["children"]

    def apply_migration_delta(self, delta: float) -> float:
        """Add (or remove) a backbone migration delta,
        proportionally across cohorts.

        The delta is the CHANGE in the backbone population
        for this place since yesterday — not the difference
        between the cohort total and the backbone total,
        which would wrongly erase births minus deaths (the
        backbone knows nothing about demographic births and
        deaths).  Returns the delta actually applied.
        """
        current = self.total
        if current <= 0:
            if delta <= 0:
                return 0.0
            for cohort in COHORTS:
                self.counts[cohort] = delta * INITIAL_SHARES[cohort]
            return delta
        if abs(delta) < 1e-9:
            return 0.0
        if current + delta <= 0:
            for cohort in COHORTS:
                self.counts[cohort] = 0.0
            return -current
        scale = (current + delta) / current
        for cohort in COHORTS:
            self.counts[cohort] *= scale
        return delta

    def apply_migration_with_mix(self, delta: float,
                                 shares: Dict[str, float] = None,
                                 exact_vector: Dict[str, float] = None) -> float:
        """Apply a migration delta carrying an ORIGIN cohort mix,
        not the destination's own mix.

        - New place (current total 0, delta > 0): seed at the
          given shares, not INITIAL_SHARES.  This is the
          settlement-seeding fix: a settlement founded in
          year 9 must carry its origins' age mix, not the
          day-0 mix.
        - Existing place, delta > 0 (arrivals): add
          delta * shares to the cohorts.  Total rises by
          exactly delta, and the mix shifts toward the
          origin mix by exactly the migrant fraction.
        - Existing place, delta <= 0 (departures): fall back
          to proportional scaling — leavers carry the
          place's own mix, which IS the origin mix for
          that place.
        Shares are normalised defensively; a missing or
        empty shares dict falls back to INITIAL_SHARES.

        L3a extension (the one mix function, extended): an
        exact_vector adds (delta > 0) or subtracts (delta < 0)
        that cohort vector whole, so arrivals equal departures
        per row and selective leavers are not re-proportioned.
        """
        if exact_vector is not None:
            sign = 1.0 if delta > 0 else -1.0
            for cohort in COHORTS:
                self.counts[cohort] += sign * float(exact_vector.get(cohort, 0.0))
            return delta
        if not shares or abs(sum(shares.values()) - 1.0) > 1e-6:
            norm = {c: INITIAL_SHARES[c] for c in COHORTS}
        else:
            norm = {c: float(shares.get(c, 0.0)) for c in COHORTS}
        current = self.total
        if current <= 0:
            if delta <= 0:
                return 0.0
            for cohort in COHORTS:
                self.counts[cohort] = delta * norm[cohort]
            return delta
        if abs(delta) < 1e-9:
            return 0.0
        if delta > 0:
            for cohort in COHORTS:
                self.counts[cohort] += delta * norm[cohort]
            return delta
        # Departures: proportional scaling (own mix).
        if current + delta <= 0:
            for cohort in COHORTS:
                self.counts[cohort] = 0.0
            return -current
        scale = (current + delta) / current
        for cohort in COHORTS:
            self.counts[cohort] *= scale
        return delta


    def step_day(self) -> Dict[str, float]:
        """One day of ageing, deaths, and births.  Returns flows."""
        # 1. Ageing (elderly has no outflow except death).
        ageing_out: Dict[str, float] = {}
        for cohort in COHORTS:
            width = COHORT_WIDTH_YEARS[cohort]
            if width == float("inf"):
                ageing_out[cohort] = 0.0
            else:
                ageing_out[cohort] = self.counts[cohort] / width / DAYS_PER_YEAR
        retirements = ageing_out["older_working"]
        new_counts = dict(self.counts)
        order = COHORTS
        for i, cohort in enumerate(order):
            new_counts[cohort] -= ageing_out[cohort]
            if i + 1 < len(order):
                new_counts[order[i + 1]] += ageing_out[cohort]
        self.counts = new_counts
        self.retirements_total += retirements
        # 2. Deaths on post-ageing cohorts.
        deaths: Dict[str, float] = {}
        for cohort in COHORTS:
            deaths[cohort] = (self.counts[cohort]
                              * MORTALITY_ANNUAL[cohort] / DAYS_PER_YEAR)
            self.counts[cohort] -= deaths[cohort]
            self.deaths_by_cohort[cohort] += deaths[cohort]
        deaths_total = sum(deaths.values())
        self.deaths_total += deaths_total
        self.ageing_deaths_total += deaths_total
        # 3. Births into children, from the FERTILE band only
        # (young + prime working-age), not total population.
        # Fertile rate = crude rate / initial fertile share,
        # so day-1 births match the old model exactly and
        # then move with the fertile share.
        fertile = sum(self.counts[c] for c in FERTILE_COHORTS)
        births = (fertile * BIRTH_RATE_ANNUAL / INITIAL_FERTILE_SHARE
                  / DAYS_PER_YEAR
                  * clamp(float(getattr(self, "fertility_multiplier", 1.0)),
                          0.0, 2.0))
        self.counts["children"] += births
        self.births_total += births
        return {"births": births, "deaths": deaths_total,
                "retirements": retirements, "deaths_by_cohort": deaths}

    def apply_war_deaths(self, count: float, day: int,
                         engagement_id: str,
                         cohort: str | None = None) -> Dict[str, float]:
        """Debit war deaths from cohorts, exactly once.

        War deaths are NEVER also ageing deaths, migration,
        or a Town.population edit: this is the single debit,
        and it counts in deaths_total and deaths_by_cohort
        so the place + births - deaths identity still holds
        (validate() conservation is unchanged by war deaths).
        A serving soldier is never deducted here or at
        recruitment — recruitment is a roster count on the
        force side, not a population debit — so a soldier
        stays counted in town population until killed, and
        only the killed count arrives here.

        Debit order is WAR_DEBIT_ORDER when no cohort is
        given; an explicit cohort debits that cohort only.
        Requesting more than the place holds raises
        ValueError (fail loudly) instead of silently
        dropping deaths or driving a cohort negative.
        Returns the per-cohort breakdown actually debited.
        """
        if count < 0:
            raise ValueError(
                f"war deaths count must be >= 0, got {count} "
                f"for {self.name} day {day} engagement {engagement_id}")
        if count == 0:
            return {}
        if cohort is not None:
            if cohort not in COHORTS:
                raise ValueError(
                    f"unknown cohort {cohort!r} for war deaths in "
                    f"{self.name} day {day} engagement {engagement_id}")
            order = (cohort,)
        else:
            order = WAR_DEBIT_ORDER
        remaining = float(count)
        breakdown: Dict[str, float] = {}
        for c in order:
            if remaining <= 1e-9:
                break
            take = min(self.counts[c], remaining)
            if take > 0:
                breakdown[c] = take
                remaining -= take
        if remaining > 1e-9:
            raise ValueError(
                f"war deaths {count} exceed {self.name} population "
                f"{self.total} on day {day} engagement "
                f"{engagement_id}: shortfall {remaining}")
        for c, take in breakdown.items():
            self.counts[c] -= take
            if self.counts[c] < 0 and self.counts[c] > -1e-9:
                self.counts[c] = 0.0
            self.deaths_by_cohort[c] += take
            self.war_deaths_by_cohort[c] += take
        applied = sum(breakdown.values())
        self.deaths_total += applied
        self.war_deaths_total += applied
        return breakdown

    def check_war_death_identity(self, tol: float = 1e-6) -> None:
        """Fail loudly unless deaths == ageing + war, by cohort sum too.

        Raises WarDeathIdentityError on any mismatch, so a
        double-counted, dropped, or tampered war death cannot
        hide inside an aggregate. Safe to call on any town:
        towns with no war deaths satisfy it trivially, since
        step_day tracks ageing deaths exactly.
        """
        expected = self.ageing_deaths_total + self.war_deaths_total
        if abs(self.deaths_total - expected) > tol:
            raise WarDeathIdentityError(
                f"{self.name}: deaths_total {self.deaths_total} != "
                f"ageing {self.ageing_deaths_total} + war "
                f"{self.war_deaths_total}")
        cohort_sum = sum(self.deaths_by_cohort.values())
        if abs(cohort_sum - self.deaths_total) > tol:
            raise WarDeathIdentityError(
                f"{self.name}: deaths_by_cohort sum {cohort_sum} != "
                f"deaths_total {self.deaths_total}")


class DemographicsWorld:
    """CorruptionWorld + age cohorts."""

    def __init__(self, seed: int = 20261024, countries=None):
        self.seed = seed
        self.day = 0
        self.base = CorruptionWorld(seed=seed, countries=countries)
        # Backbone aliases, same pattern as earlier layers.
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
        self.events: List[str] = []
        self.decisions = self.base.decisions
        # Cohort state per backbone town, seeded at day-0
        # remaining population (no migrants yet, so this is
        # the full town population).
        # REGISTRY (phase 2): union towns (first-entry-only: same).
        self.cohorts: Dict[str, TownCohorts] = {}
        for town in self.exp._union_towns():
            total = self.exp.remaining_population(town)
            tc = TownCohorts(name=town)
            for cohort in COHORTS:
                tc.counts[cohort] = total * INITIAL_SHARES[cohort]
            self.cohorts[town] = tc
        # Settlement cohorts, keyed by settlement name; empty
        # until the first settlement operates.
        self.settlement_cohorts: Dict[str, TownCohorts] = {}
        # Fixture cohorts (J1, Earth harness only): REAL
        # TownCohorts for the frozen manifest fixture towns,
        # in a SEPARATE store from self.cohorts. Default
        # empty, so the first entry chains see zero change. Seeded
        # only by seed_fixture_cohorts, called by the Earth
        # harness chain builder at world construction, after
        # verify_manifest passes and before day 1. No
        # registry entry, Town object, county, holder, or
        # government is invented for a fixture town.
        self.fixture_cohorts: Dict[str, TownCohorts] = {}
        # Pinned population per fixture town, recorded at
        # seeding for the separate fixture conservation
        # check in validate(). Old pickles lack it; validate
        # falls back to the manifest pinned value.
        self._fixture_pinned: Dict[str, float] = {}
        # Retirement register: one entry per settlement whose
        # cohorts were removed from live accounting when it
        # left "operating" (merge or closure).  The ghost-gap
        # fix: without this removal the closed settlement's
        # cohorts kept stepping forever while the backbone
        # read 0.0, leaving a constant residual equal to its
        # day-before-close population (358.57 in the 10-year
        # run).  Entries are plain dicts so they pickle with
        # the world; a retired settlement is never re-created
        # (closed is terminal) and a resumed run finds the
        # entry already gone, so removal happens exactly once.
        self.settlement_retirements: List[dict] = []
        # Retirement-clear register (:24009 reform-delete fix):
        # one entry per retirement record cleared by a later
        # re-formation of the same settlement. The audit list
        # above stays append-only: a clear never deletes,
        # rewrites, or discards a retirement record; it only
        # marks that record prune-ineffective, so the departed
        # reader stops subtracting the re-formed name. Plain
        # dicts so they pickle with the world; a resumed run
        # finds the clears already recorded. Old pickles lack
        # the attribute; readers default it to empty, which
        # reproduces the pre-fix prune (NOT retroactive: a
        # name re-formed before this fix keeps its stale
        # record on resume).
        self.settlement_retirement_clears: List[dict] = []
        # Formation trace (:23849 first-appearance gap): names that
        # ever held a settlement cohorts entry, in formation order,
        # appended exactly once per name at the formation point in
        # step(). The departed-names reader seeds from this trace
        # as well as from a prior call's prev, so a settlement
        # formed and deleted before its first record call still
        # leaves a departed trace. Plain list so it pickles with
        # the world like settlement_retirements; a resumed run
        # finds the trace already grown, so formation is recorded
        # exactly once per name. Never folded into any prev dict.
        self.settlement_formations: List[str] = []
        self._initial_labour: Dict[str, float] = {
            town: tc.labour_supply for town, tc in self.cohorts.items()}
        self._initial_dependency: Dict[str, float] = {
            town: tc.dependency_ratio for town, tc in self.cohorts.items()}
        # Backbone populations at day 0, so migration is
        # measured as a change, never as a rescale to total.
        self._prev_remaining: Dict[str, float] = {
            town: self.exp.remaining_population(town)
            for town in self.exp._union_towns()}
        self._prev_settlement_pop: Dict[str, float] = {}
        self._first_events: set = set()
        # War deaths (War Stage A, demographic side): the
        # queue the war module appends to. Records are
        # {town, cohort, count, day, engagement_id}; cohort
        # is None when the war module leaves allocation to
        # demographics (WAR_DEBIT_ORDER), or a real cohort
        # name when it debits one cohort directly. Applied
        # records (with their per-cohort breakdown) land in
        # war_deaths_applied, so every death is attributable
        # to its engagement. The queue is plain dicts/lists,
        # so it pickles with the world for checkpoint/resume.
        self.pending_war_deaths: List[dict] = []
        self.war_deaths_applied: List[dict] = []
        # Q3 clamp ledger: war deaths queued for a town whose
        # live population fell before consumption (that day's
        # mortality step_day runs before consume, and several
        # records for one town compose) are capped at what is
        # alive, and the clamped-away part is recorded here
        # with its reason -- never silently dropped, never
        # counted in deaths_total (no one was alive to kill).
        # Plain dicts/lists, so they pickle with the world.
        # Old pickles lack this attribute; consume uses
        # getattr and creates it on first use.
        self.war_deaths_clamped: List[dict] = []
        # Step 2 L2 migration-flow reconciliation residual:
        # diagnostic only, recomputed live in step() from the
        # expansion flow record; never asserted, never used
        # to adjust any amount. Pre-L2 pickles lack it;
        # step() assignment recreates it.
        self.migration_flow_residual: float = 0.0
        # L3a: last applied flow-row count (checkpointed with the
        # world). Legacy pickles lack it; step() pins it to the
        # existing row count before the base step, because the old
        # delta path already applied those rows.
        self._l3_watermark: int = 0
        self.l3_delta_checks: List[dict] = []
        # POPULATION REFRESH (tribunal Q-PR-1, Path 2): daily refresh
        # of Town.population in step(), below. True by default; tests
        # set it False for refresh-OFF comparison runs (R7). Old
        # pickles lack it and default ON via getattr in step().
        self.population_refresh_enabled = True

    def seed_fixture_cohorts(self) -> None:
        """Seed REAL TownCohorts for the frozen fixture towns (J1).

        One entry per manifest fixture town in
        self.fixture_cohorts, each pinned population times
        INITIAL_SHARES. Names and pinned populations come
        from the frozen manifest via world_sim.earth_world
        (lazy import: this module must not import the Earth
        harness layer at load time). Call once, at world
        construction, after verify_manifest passes and
        before day 1, before assert_cohorts_seeded runs.
        Rebuilding is deterministic: a second call replaces
        the store with freshly seeded cohorts. Fixture
        cohorts never enter self.cohorts, _union_towns, or
        cw.towns, and no migration base is pinned for them.
        """
        from world_sim.earth_world import pinned_populations, town_names

        pinned = pinned_populations()
        store: Dict[str, TownCohorts] = {}
        for name in town_names():
            total = float(pinned[name])
            tc = TownCohorts(name=name)
            for cohort in COHORTS:
                tc.counts[cohort] = total * INITIAL_SHARES[cohort]
            store[name] = tc
        self.fixture_cohorts = store
        self._fixture_pinned = dict(pinned)

    def _event_once(self, key: str, text: str) -> None:
        if key not in self._first_events:
            self._first_events.add(key)
            self.events.append(text)

    # -- ageing-death succession mechanism -------------------------

    def ageing_death_successions(self) -> List[str]:
        """Succession history entries whose trigger is ageing death."""
        out = []
        families = getattr(self.fam, "families", {}) or {}
        for fam in families.values():
            for record in fam.succession_history:
                if "ageing death" in record:
                    out.append(record)
        return out

    def succession_counts_by_trigger(self) -> Dict[str, int]:
        """Successions split by trigger kind, for reporting."""
        counts = {"ageing_death": 0, "headship_term": 0,
                  "home_company_closed": 0, "court_role_removal": 0,
                  "other": 0}
        families = getattr(self.fam, "families", {}) or {}
        for fam in families.values():
            for record in fam.succession_history:
                if "ageing death" in record:
                    counts["ageing_death"] += 1
                elif "headship term" in record:
                    counts["headship_term"] += 1
                elif "home company closed" in record:
                    counts["home_company_closed"] += 1
                elif "court role removal" in record:
                    counts["court_role_removal"] += 1
                else:
                    counts["other"] += 1
        return counts

    def _retire_settlement_cohorts(self, settlement) -> None:
        """Remove one departed settlement from live cohorts.

        Applies the final shrinking delta once — backbone
        population (0.0 after close/merge) minus the previous
        day's backbone population — then deletes the entry
        from settlement_cohorts so step_day() stops running
        for it, and records the removal.  Exactly once: a
        retired name is absent from settlement_cohorts, so a
        later step (including after checkpoint/resume) finds
        nothing to retire; the register entry is the guard
        and the audit trail.  No fudge: the delta is the
        measured backbone change, and the receivers' gains
        are accounted by their own deltas in the same step.
        """
        name = settlement.name
        tc = self.settlement_cohorts.get(name)
        prev = self._prev_settlement_pop.pop(name, None)
        if tc is None:
            return
        total_before = tc.total
        births = tc.births_total
        deaths = tc.deaths_total
        if prev is not None:
            delta = float(settlement.population) - prev
            if getattr(self.exp, "_l3_off", False):
                applied = tc.apply_migration_delta(delta)
            else:
                # Flow rows already moved the people; applying the
                # backbone delta again would double-count them.
                applied = delta
        else:
            # No previous backbone population recorded (cannot
            # happen for a settlement that ever operated, since
            # _prev is set in the same step its cohorts are
            # created): remove without a delta rather than
            # inventing one, and say so in the record.
            delta = 0.0
            applied = 0.0
        record = {
            "day": self.day,
            "settlement": name,
            "closure_reason": getattr(settlement, "closure_reason", ""),
            "merged_into": getattr(settlement, "merged_into", ""),
            "closed_day": getattr(settlement, "closed_day", self.day),
            "cohort_total_before": total_before,
            "backbone_population_before": prev,
            "final_delta": delta,
            "delta_applied": applied,
            "cohort_total_at_removal": tc.total,
            "births_total": births,
            "deaths_total": deaths,
        }
        if self.exp._births_enabled():
            # Retirement ledger (register 6194): the record is the
            # one place retired history lives, so totals read live
            # plus all records and nothing drifts against a second
            # counter. War is inside deaths, stated separately and
            # never subtracted again. Expansion stashed what the
            # rows actually moved at the call; a settlement whose
            # status changed by hand has no stash, and the record
            # says so by absence rather than inventing a call.
            record["settlement_id"] = settlement.settlement_id
            record["war_deaths_total"] = float(
                getattr(tc, "war_deaths_total", 0.0))
            record["retirements_total"] = float(tc.retirements_total)
            record["natural"] = float(births - deaths)
            pending = getattr(
                self.exp, "_births_pending_retirements", None) or []
            for i, item in enumerate(pending):
                if item.get("settlement_id") == settlement.settlement_id:
                    record.update(pending.pop(i))
                    record["day"] = self.day
                    record["settlement"] = name
                    break
        self.settlement_retirements.append(record)
        del self.settlement_cohorts[name]
        self._event_once(
            f"settlement_cohorts_retired_{name}_{self.day}",
            f"Day {self.day}: settlement cohorts retired: {name} "
            f"({record['closure_reason'] or 'closed'}"
            f"{' into ' + record['merged_into'] if record['merged_into'] else ''}); "
            f"cohort total {total_before:,.2f} -> "
            f"{tc.total:,.2f} after final delta {applied:,.2f}, "
            f"entry removed from live accounting.")


    def _ensure_settlement_cohorts(self, settlement):
        tc = self.settlement_cohorts.get(settlement.name)
        if tc is not None:
            return tc, False
        tc = TownCohorts(name=settlement.name)
        self.settlement_cohorts[settlement.name] = tc
        formations = getattr(self, "settlement_formations", None)
        if formations is None:
            formations = self.settlement_formations = []
        if settlement.name not in formations:
            formations.append(settlement.name)
        self._clear_retirement_on_reformation(settlement.name)
        return tc, True

    def _l3_apply_flow_rows(self) -> list:
        """Apply unapplied flow rows exactly once, in row order.

        Demographics is the sole cohort writer: it computes the
        departure vector from origin stock at the row, writes
        cohort_moved onto the row once, and arrivals add that
        exact vector. Voluntary kinds are age-selected (flat
        under selectivity-off/cap-only); close/merge carry actual
        stock mix."""
        flow = getattr(self.exp, "migration_flow", None) or []
        start = int(getattr(self, "_l3_watermark", len(flow)))
        applied = []
        by_id = {s.settlement_id: s for s in self.exp.settlements}
        cand = getattr(self.exp, "_candidate", None)
        if cand is not None:
            by_id.setdefault(cand.settlement_id, cand)
        flat = bool(getattr(self.exp, "_l3_selectivity_off", False)
                    or getattr(self.exp, "_l3_cap_only", False))
        for row in flow[start:]:
            moved = float(row["moved"])
            if "cohort_moved" in row:
                raise ValueError(f"L3 row {row.get('row_id')} applied twice")
            if moved <= 0:
                row["cohort_moved"] = {c: 0.0 for c in COHORTS}
                applied.append(row)
                continue
            def place(pid, create=False):
                if pid in self.cohorts:
                    return self.cohorts[pid]
                s = by_id.get(pid)
                if s is None:
                    raise ValueError(f"L3 row names unknown place {pid!r}")
                if create:
                    return self._ensure_settlement_cohorts(s)[0]
                tc = self.settlement_cohorts.get(s.name)
                if tc is None:
                    raise ValueError(
                        f"L3 row origin {pid!r} has no cohort stock")
                return tc
            origin = place(row["origin_id"])
            dest = place(row["destination_id"], create=True)
            voluntary = row["kind"] in L3_VOLUNTARY_KINDS
            snapshot = {c: float(origin.counts[c]) for c in COHORTS}
            vector = l3_cohort_vector(
                snapshot, moved,
                selective=voluntary and not flat,
                cap_at_stock=voluntary)
            if abs(sum(vector.values()) - moved) > 1e-6:
                raise ValueError("L3 cohort_moved sum != moved")
            row["origin_cohorts_snapshot"] = snapshot
            row["cohort_moved"] = vector
            origin.apply_migration_with_mix(-moved, exact_vector=vector)
            dest.apply_migration_with_mix(moved, exact_vector=vector)
            applied.append(row)
        self._l3_watermark = len(flow)
        for tc in self.settlement_cohorts.values():
            if not tc.seed_mix and tc.total > 0:
                tc.seed_mix = {c: tc.counts[c] / tc.total for c in COHORTS}
        return applied

    def _clear_retirement_on_reformation(self, name: str) -> None:
        """Clear the prune-effective retirement entry on re-formation.

        (:24009 reform-delete fix, panel-ruled writer-side
        clear.) A settlement re-formed after a legitimate
        retire re-enters the formation trace, but the prune in
        fixture_conservation.py would still subtract it on the
        stale retirement record, leaving no standing departed
        trace when it is deleted again. This appends one clear
        record for the latest uncleared retirement record of
        that name; the audit list stays append-only, and a
        second-life retire re-writes a fresh record. No-op
        when no uncleared record exists (first formation).
        Plain dicts so the clears pickle with the world; old
        pickles lack the attribute and default to empty.
        """
        retirements = getattr(self, "settlement_retirements", None) or []
        clears = getattr(self, "settlement_retirement_clears", None)
        if clears is None:
            clears = self.settlement_retirement_clears = []
        cleared = {
            (str(c.get("settlement")),
             int(c.get("cleared_retirement_day", -1)))
            for c in clears
        }
        candidates = [
            rec for rec in retirements
            if str(rec.get("settlement")) == name
            and (name, int(rec.get("day", -1))) not in cleared
        ]
        if not candidates:
            return
        latest = max(candidates, key=lambda rec: int(rec.get("day", -1)))
        clears.append({
            "day": self.day,
            "settlement": name,
            "cleared_retirement_day": int(latest.get("day", -1)),
        })

    # -- war deaths (War Stage A, demographic side) --------------
    def queue_war_deaths(self, town: str, count: float, day: int,
                         engagement_id: str,
                         cohort: str | None = None) -> dict:
        """Append one war-death record for the war module.

        This only queues; nothing is debited until
        consume_pending_war_deaths runs inside step(),
        after that day's mortality deaths — so a war death
        can never be counted as an ageing death. A
        negative count or an unknown cohort raises
        immediately; an unknown town raises at consumption
        (settlement cohorts appear over the run, so town
        existence is checked when the record is applied,
        not when it is queued).
        """
        if count < 0:
            raise ValueError(
                f"war deaths count must be >= 0, got {count} "
                f"for {town} day {day} engagement {engagement_id}")
        if cohort is not None and cohort not in COHORTS:
            raise ValueError(
                f"unknown cohort {cohort!r} for war deaths in "
                f"{town} day {day} engagement {engagement_id}")
        record = {"town": town, "cohort": cohort, "count": float(count),
                  "day": day, "engagement_id": engagement_id}
        self.pending_war_deaths.append(record)
        return record

    def consume_pending_war_deaths(self) -> List[dict]:
        """Apply every queued war death, then check the identity.

        Consumed in step() after the cohort step_day calls
        (mortality deaths), before the health-factor update.
        Records are applied in queue order and removed as
        they succeed; on any failure the remaining records
        stay queued and the error propagates loudly. Every
        applied record is identity-checked for its town
        before the next record is applied.

        Q3 clamp (invariant guard): a record is capped at
        its town's LIVE population at consume time -- the
        town total, or the named cohort's live count when
        one is named -- because mortality deaths run before
        consumption and several records for one town compose.
        The clamped-away part is recorded in
        war_deaths_clamped and on the applied record
        (requested / clamped), never in deaths_total: the
        identity deaths_total == ageing + war still holds
        exactly, since only applied deaths enter it.
        TownCohorts.apply_war_deaths still raises on
        over-debit for direct callers; the clamp keeps
        queued consumption from ever reaching it. An
        unknown town still raises, exactly as before.
        """
        applied: List[dict] = []
        clamped_ledger = getattr(self, "war_deaths_clamped", None)
        if clamped_ledger is None:
            clamped_ledger = self.war_deaths_clamped = []
        for record in list(self.pending_war_deaths):
            town = record["town"]
            tc = self.cohorts.get(town)
            if tc is None:
                tc = self.settlement_cohorts.get(town)
            if tc is None:
                raise ValueError(
                    f"war deaths for unknown place {town!r} "
                    f"day {record['day']} engagement "
                    f"{record['engagement_id']}: no cohort set")
            requested = float(record["count"])
            if record.get("cohort") is not None:
                live = float(tc.counts.get(record["cohort"], 0.0))
            else:
                live = float(tc.total)
            count = requested
            clamped = 0.0
            if requested - live > 1e-9:
                count = max(0.0, live)
                clamped = requested - count
            breakdown = tc.apply_war_deaths(
                count, record["day"],
                record["engagement_id"], record["cohort"])
            tc.check_war_death_identity()
            applied_record = dict(record)
            applied_record["applied"] = breakdown
            applied_record["applied_total"] = sum(breakdown.values())
            applied_record["requested"] = requested
            applied_record["clamped"] = clamped
            self.war_deaths_applied.append(applied_record)
            if clamped > 0:
                clamped_ledger.append({
                    "town": town, "cohort": record.get("cohort"),
                    "requested": requested,
                    "applied": applied_record["applied_total"],
                    "clamped": clamped, "day": record["day"],
                    "engagement_id": record["engagement_id"],
                    "reason": f"live population at consume time {live}"})
            applied.append(applied_record)
            self.pending_war_deaths.remove(record)
        return applied

    def check_war_death_identity(self) -> None:
        """Check the war-death identity for every war-affected place.

        Towns with no war deaths are skipped, so pre-existing
        direct manipulation of deaths_total in tests that
        never involve war deaths cannot trip this check;
        every town that has taken war deaths is checked
        loudly on every step.
        """
        for tc in list(self.cohorts.values()) + list(
                self.settlement_cohorts.values()):
            if tc.war_deaths_total > 0:
                tc.check_war_death_identity()

    # -- daily step ---------------------------------------------------
    def natural_change_by_town(self, town: str) -> float:
        """Cumulative births minus deaths for one town, from its cohorts.

        Named read path for the population refresh (tribunal Q-PR-1):
        no new cohort math, just births_total - deaths_total. Raises
        KeyError for a town with no cohorts (loud, per the Step 6
        precondition: Step 6 must seed cohorts for late-forming towns
        before Earth refresh can run) rather than silently
        contributing zero natural change.
        """
        tc = self.cohorts.get(town)
        if tc is None:
            raise KeyError(
                f"no demographics cohorts for town {town!r}; Step 6 must "
                "seed cohorts for late-forming towns before Earth "
                "refresh can run"
            )
        return float(tc.births_total - tc.deaths_total)

    def _l3b_publish_cohort_totals(self) -> None:
        """Start-of-day cohort totals for expansion's cohort cap.

        Published before base.step(), exact rather than a lag:
        cohorts still hold d-1 values and today's flow rows apply
        against that stock before natural change. Towns by id,
        settlements by settlement_id. The loud raise in
        l3_cohort_vector stays as the canary; the shared cap
        makes it unreachable for voluntary rows."""
        totals = {t: float(sum(tc.counts.values()))
                  for t, tc in self.cohorts.items()}
        for s in self.exp.settlements:
            tc = self.settlement_cohorts.get(s.name)
            if tc is not None:
                totals[s.settlement_id] = float(sum(tc.counts.values()))
        self.exp._l3b_cohort_totals = totals
        self.exp._l3b_cohort_provider_expected = True

    def _births_publish_natural(self) -> None:
        """Day-stamped natural snapshot for live backbone stock.

        Published before base.step(), beside the cohort totals,
        and ingested here so the L3 delta baseline captures stock
        that already carries natural change. Live places only in
        ``natural``; fixture towns are excluded by name, because
        they have no migration base and their conservation is
        scoped separately. Natural is births minus deaths, with
        war already inside deaths. Global is live plus retired at
        this same moment, frozen here so a closure later today
        can't move the expectation. A settlement operating
        without cohorts yet (hand-moved before its first flow
        apply) carries natural zero, stated.
        """
        if not self.exp._births_enabled():
            return
        fixtures = set(getattr(self, "fixture_cohorts", {}) or {})
        natural: Dict[str, float] = {}
        for town in self.exp._union_towns():
            if town in fixtures:
                continue
            tc = self.cohorts[town]
            natural[town] = float(tc.births_total - tc.deaths_total)
        for st in self.exp.settlements:
            if st.status != "operating" or st.name in fixtures:
                continue
            tc = self.settlement_cohorts.get(st.name)
            natural[st.settlement_id] = (
                float(tc.births_total - tc.deaths_total)
                if tc is not None else 0.0)
        retired: Dict[str, float] = {}
        by_name = {st.name: st.settlement_id
                   for st in self.exp.settlements}
        for rec in getattr(self, "settlement_retirements", None) or []:
            sid = rec.get("settlement_id") or by_name.get(
                rec.get("settlement"))
            if sid is None:
                continue
            value = rec.get("natural")
            if value is None:
                value = (float(rec.get("births_total", 0.0))
                         - float(rec.get("deaths_total", 0.0)))
            retired[sid] = retired.get(sid, 0.0) + float(value)
        self.exp._births_snapshot = {
            "day": int(self.day),
            "natural": natural,
            "global_natural": float(
                sum(natural.values()) + sum(retired.values())),
            "retired_natural": retired,
        }
        self.exp._births_provider_expected = True
        self.exp._births_ingest(int(self.day))

    def step(self) -> None:
        self.day = self.base.day + 1
        self._l3b_publish_cohort_totals()
        self._births_publish_natural()
        _l3 = not getattr(self.exp, "_l3_off", False)
        if _l3 and not hasattr(self, "_l3_watermark"):
            self._l3_watermark = len(getattr(self.exp, "migration_flow", []) or [])
            self.l3_delta_checks = []
        _l3_before = None
        if _l3:
            _l3_before = (
                {t: self.exp.remaining_population(t)
                 for t in self.exp._union_towns()},
                {s.settlement_id: float(s.population)
                 for s in self.exp.settlements})
        self.base.step()
        self.day = self.base.day
        # POPULATION REFRESH (tribunal Q-PR-1, Path 2): the single
        # call site of refresh_town_populations. Placed here -- the
        # first point where migration accounting is current (the
        # expansion step just ran) and cohorts still hold day d-1
        # values (they step below), before migration reconciliation
        # (which reads base-pinned remaining, so it is invariant to
        # the refresh) and before any outer formation step reads.
        # The refresh logic itself lives in
        # world_sim/population_refresh.py, not here. See the module
        # header there for the identity, the one-cohort-step lag,
        # and why this hook is not in ExpansionWorld.step() (the
        # cohorts it reads live in this layer; a back-reference
        # from expansion would hide the data flow, and would
        # silently skip refresh on resumed pre-refresh worlds
        # whose pickles predate the provider attribute).
        if getattr(self, "population_refresh_enabled", True):
            refresh_town_populations(self.exp, self)
        if _l3:
            _applied = self._l3_apply_flow_rows()
            for settlement in self.exp.settlements:
                if settlement.status != "operating":
                    self._retire_settlement_cohorts(settlement)
                else:
                    self._ensure_settlement_cohorts(settlement)
                    self._prev_settlement_pop[settlement.name] = float(
                        settlement.population)
            for town in self.exp._union_towns():
                self._prev_remaining[town] = self.exp.remaining_population(town)
            # Backbone delta is a check, not a driver: filed daily,
            # proof asserts it. Candidate settlements opening today
            # enter with before=0.
            _net = {}
            for _r in _applied:
                _net[_r["origin_id"]] = _net.get(_r["origin_id"], 0.0) - float(_r["moved"])
                _net[_r["destination_id"]] = _net.get(_r["destination_id"], 0.0) + float(_r["moved"])
            _checks = {}
            for _t, _b in _l3_before[0].items():
                _checks[_t] = (self.exp.remaining_population(_t) - _b) - _net.get(_t, 0.0)
            for _s in self.exp.settlements:
                _checks[_s.settlement_id] = (
                    float(_s.population) - _l3_before[1].get(_s.settlement_id, 0.0)
                    - _net.get(_s.settlement_id, 0.0))
            self.l3_delta_checks.append({
                "day": self.day, "per_place": _checks,
                "max_abs": max((abs(v) for v in _checks.values()), default=0.0),
                "rows_applied": len(_applied)})
        # Migration reconciliation, backbone towns: only the
        # change in backbone remaining population moves.
        for town in ([] if _l3 else self.exp._union_towns()):
            remaining = self.exp.remaining_population(town)
            delta = remaining - self._prev_remaining[town]
            self.cohorts[town].apply_migration_delta(delta)
            self._prev_remaining[town] = remaining
        # Migration reconciliation, settlements: arrivals carry
        # the ORIGIN mix, not the settlement's own mix and not
        # INITIAL_SHARES.  Origin mix = backbone-town cohort
        # shares weighted by the settlement's origin towns'
        # initial populations (the same weights expansion
        # uses for its initial migrants).  Backbone towns
        # themselves are unchanged: their delta is a loss,
        # and proportional scaling already means leavers
        # carry that town's own mix.
        for settlement in ([] if _l3 else self.exp.settlements):
            if settlement.status != "operating":
                # A settlement that leaves "operating" (merge
                # or closure) must leave the cohort books in
                # the same step: its people are already gained
                # by the host (merge) or the origins (closure)
                # through their own deltas this step, so the
                # final shrinking delta is applied here once
                # and the entry is then removed, so it stops
                # stepping.  Skipping it instead orphaned its
                # cohorts at the day-before-close population.
                self._retire_settlement_cohorts(settlement)
                continue
            tc = self.settlement_cohorts.get(settlement.name)
            newly_created = tc is None
            if newly_created:
                tc = TownCohorts(name=settlement.name)
                self.settlement_cohorts[settlement.name] = tc
                # First-appearance trace (:23849): record the
                # formation here, before any record call can see
                # the entry — a same-day form-and-delete leaves
                # no other trace. Exactly once per name; a
                # re-formed name is already listed. getattr:
                # worlds resumed from pre-lane pickles predate
                # the attribute; create it rather than crash.
                formations = getattr(self, "settlement_formations", None)
                if formations is None:
                    formations = self.settlement_formations = []
                if settlement.name not in formations:
                    formations.append(settlement.name)
                # Reform-delete clear (:24009): a re-formed name
                # (cohorts entry recreated) clears only the
                # prune-effective retirement entry for that name
                # — the latest uncleared record. The audit list
                # is untouched; a second-life retire re-writes a
                # fresh record and prunes again.
                self._clear_retirement_on_reformation(settlement.name)
            prev = self._prev_settlement_pop.get(settlement.name, 0.0)
            delta = float(settlement.population) - prev
            origins = list(getattr(settlement, "origins", []) or [])
            origin_shares = None
            if origins:
                total_pop = sum(self.exp._town_population(t) for t in origins)
                if total_pop > 0:
                    origin_shares = {c: 0.0 for c in COHORTS}
                    for origin in origins:
                        oc = self.cohorts.get(origin)
                        if oc is None or oc.total <= 0:
                            continue
                        w = self.exp._town_population(origin) / total_pop
                        for c in COHORTS:
                            origin_shares[c] += w * (oc.counts[c] / oc.total)
            if origin_shares is not None:
                tc.apply_migration_with_mix(delta, origin_shares)
                if newly_created and not tc.seed_mix:
                    tc.seed_mix = dict(origin_shares)
            else:
                tc.apply_migration_delta(delta)
            self._prev_settlement_pop[settlement.name] = float(
                settlement.population)
        # Step 2 L2 flow-record reader, live-called every
        # step: residual diagnostic only (see
        # migration_flow_reconciliation). No assert, no
        # amount adjusted, no decision reads it.
        self.migration_flow_residual = float(
            self.migration_flow_reconciliation()["residual"])
        # Ageing, deaths, births everywhere.
        for town in self.exp._union_towns():
            self.cohorts[town].step_day()
        for tc in self.settlement_cohorts.values():
            tc.step_day()
        # Fixture cohorts (J1): step when present. No
        # migration reconciliation applies to them: fixture
        # towns are not union towns, so no migration delta
        # ever moves them; only ageing, deaths, and births.
        for tc in getattr(self, "fixture_cohorts", {}).values():
            tc.step_day()
        # War deaths (War Stage A): consume the war module's
        # queue AFTER mortality deaths, so the day's identity
        # is deaths_total == ageing_deaths + war_deaths.
        # War deaths are never also ageing deaths, migration,
        # or a Town.population edit, and the identity check
        # inside consumption fails loudly on any mismatch.
        self.consume_pending_war_deaths()
        self.check_war_death_identity()
        # Health demand factor for the NEXT backbone day
        # (same lag as the transport visitor factor).
        factors = {}
        for town in self.exp._union_towns():
            factors[town] = self.cohorts[town].health_factor
        self.svc.demographic_health_factor_by_town = factors

    def migration_flow_reconciliation(self) -> dict:
        """Reconcile the Step 2 L2 flow record against backbone stocks.

        Backbone declaration, re-ruled by births-refill
        (register 6193-6197): backbone settlement population is
        cumulative net flow plus applied natural change, live or
        retired, because demographics publishes natural change
        into the stock each morning and close/merge rows move the
        live amount. Settlement cohorts equal backbone plus
        today's natural increment alone. Natural change still
        isn't a migration flow row; the applied counter is what
        keeps that honest instead of letting the residual absorb
        it. Under _births_off the old declaration holds exactly:
        net migrants only, natural change the residual, leak
        included.

        Lag is same-day (measured): the backbone step moves
        migrants, then this layer reconciles cohort deltas
        in the same step, so flow rows for a day reconcile
        against that day's migrants_by_origin and backbone
        settlement population with no lag term. Residual is
        the max absolute difference, per origin town
        (net flow out versus migrants_by_origin) and per
        settlement (net flow in versus backbone population).
        Diagnostic only: amounts are never adjusted to fit,
        nothing asserts or raises, and validate() is
        untouched. A missing flow record (pre-L2 pickle)
        reads as empty and reconciles from empty."""
        flow = getattr(self.exp, "migration_flow", None) or []
        town_net_out: Dict[str, float] = {}
        settlement_net_in: Dict[str, float] = {}
        for row in flow:
            moved = float(row["moved"])
            kind = row["kind"]
            if kind in ("initial", "daily", "voluntary_inflow"):
                town_net_out[row["origin_id"]] = (
                    town_net_out.get(row["origin_id"], 0.0) + moved)
                settlement_net_in[row["destination_id"]] = (
                    settlement_net_in.get(row["destination_id"], 0.0)
                    + moved)
            elif kind == "inter_town":
                town_net_out[row["origin_id"]] = (
                    town_net_out.get(row["origin_id"], 0.0) + moved)
                town_net_out[row["destination_id"]] = (
                    town_net_out.get(row["destination_id"], 0.0) - moved)
            elif kind in ("return", "voluntary_return"):
                town_net_out[row["destination_id"]] = (
                    town_net_out.get(row["destination_id"], 0.0) - moved)
                settlement_net_in[row["origin_id"]] = (
                    settlement_net_in.get(row["origin_id"], 0.0) - moved)
            elif kind == "merge":
                settlement_net_in[row["destination_id"]] = (
                    settlement_net_in.get(row["destination_id"], 0.0)
                    + moved)
                settlement_net_in[row["origin_id"]] = (
                    settlement_net_in.get(row["origin_id"], 0.0) - moved)
        town_residuals = {}
        for town in self.exp._union_towns():
            town_residuals[town] = abs(
                town_net_out.get(town, 0.0)
                - float(self.exp.migrants_by_origin.get(town, 0.0)))
        settlement_residuals = {}
        seen = set()
        _applied = (getattr(self.exp, "_births_applied", {}) or {}
                    if self.exp._births_enabled() else {})
        _retired_applied = (
            getattr(self.exp, "_births_retired_applied", {}) or {}
            if self.exp._births_enabled() else {})
        for s in self.exp.settlements:
            seen.add(s.settlement_id)
            # Live applied for an operating settlement, retired
            # applied for a closed one; both terms together also
            # cover a re-formed id, whose first life is still in
            # the cumulative flow net.
            _expected = (
                settlement_net_in.get(s.settlement_id, 0.0)
                + float(_applied.get(s.settlement_id, 0.0))
                + float(_retired_applied.get(s.settlement_id, 0.0)))
            settlement_residuals[s.settlement_id] = abs(
                _expected - float(s.population))
        for sid, net in settlement_net_in.items():
            if sid not in seen:
                # Rows naming a settlement not in the list
                # (a held candidate) reconcile against zero.
                settlement_residuals[sid] = abs(net)
        residual = max(
            list(town_residuals.values())
            + list(settlement_residuals.values()) + [0.0])
        return {
            "residual": residual,
            "rows": len(flow),
            "town_residuals": town_residuals,
            "settlement_residuals": settlement_residuals,
        }

    def run(self, days: int) -> "DemographicsWorld":
        for _ in range(days):
            self.step()
        return self

    # -- totals --------------------------------------------------------
    @property
    def canonical_population_total(self) -> float:
        """THE declared canonical population total (Step 2 L1).

        Canonical = backbone town cohorts plus settlement cohorts,
        settlement cohorts INCLUDED. This property is the single
        formula source; total_population delegates to it and the
        validate() country-total leg reads it. Every other total
        is derived/scoped, with its lag/scope term stated here:

        - Town-record total (sum of Town.population records) =
          canonical minus settlement cohorts minus the 1-day
          natural-change lag: the daily refresh writes remaining
          population plus natural change through the last
          completed cohort step, so the town record lags the
          cohorts by exactly one cohort step (exact at lag 1).
        - Pinned-base total (sum of the pinned town populations,
          27000.0 at construction) = the initial canonical total;
          it reconciles to canonical only via cumulative births
          minus deaths: canonical = pinned base + births - deaths.
          War deaths are included inside deaths, never a separate
          term.
        - Backbone settlement population is derived, NOT canonical,
          but since births-refill it is living stock
          through yesterday: cumulative net flow plus applied
          natural change, so cohorts exceed it by today's
          natural increment alone. The lag stated that way is an
          identity, not slop. Under _births_off it's the old
          migrant ledger, leak included.
        - Displaced stock is zero on the canonical chain; the
          GP10 rehire sink is delivered in Step 2 L2 and
          proved on a fired fixture, with deferred shed /
          emergent / disaster asymmetries filed exact. No
          displaced reader is built here and no GP10 effect
          is claimed on the canonical chain.
        """
        return (sum(tc.total for tc in self.cohorts.values())
                + sum(tc.total for tc in self.settlement_cohorts.values()))

    @property
    def total_population(self) -> float:
        return self.canonical_population_total

    def _births_record_total(self, field_name: str) -> float:
        """Retired history from the records, all of them.

        Reformation clears are a prune trace; they never subtract
        history, so a second life doesn't erase the first life's
        births. Off reads live only, which is the parent's wrong
        number kept exact for attribution.
        """
        if not self.exp._births_enabled():
            return 0.0
        return sum(float(rec.get(field_name, 0.0) or 0.0)
                   for rec in getattr(
                       self, "settlement_retirements", None) or [])

    @property
    def total_births(self) -> float:
        return (sum(tc.births_total for tc in self.cohorts.values())
                + sum(tc.births_total
                      for tc in self.settlement_cohorts.values())
                + self._births_record_total("births_total"))

    @property
    def total_deaths(self) -> float:
        return (sum(tc.deaths_total for tc in self.cohorts.values())
                + sum(tc.deaths_total
                      for tc in self.settlement_cohorts.values())
                + self._births_record_total("deaths_total"))

    @property
    def total_war_deaths(self) -> float:
        """Cumulative war deaths consumed (Stage A acceptance figure)."""
        return (sum(tc.war_deaths_total for tc in self.cohorts.values())
                + sum(tc.war_deaths_total
                      for tc in self.settlement_cohorts.values())
                + self._births_record_total("war_deaths_total"))



    @property
    def total_retirements(self) -> float:
        return (sum(tc.retirements_total for tc in self.cohorts.values())
                + sum(tc.retirements_total
                      for tc in self.settlement_cohorts.values())
                + self._births_record_total("retirements_total"))

    @property
    def total_labour_supply(self) -> float:
        return (sum(tc.labour_supply for tc in self.cohorts.values())
                + sum(tc.labour_supply
                      for tc in self.settlement_cohorts.values()))

    # -- validation -----------------------------------------------------
    def validate(self):
        checks: List[str] = []
        gaps: List[str] = []
        passed, base_checks, base_gaps = self.base.validate()
        checks.extend(base_checks)
        gaps.extend(base_gaps)
        # Cohort conservation per place. Births-refill form:
        # cohorts = backbone + today's natural increment alone,
        # because the backbone already carries natural change
        # through yesterday. No snapshot for a place keeps the
        # parent form.
        _bsnap = self.exp._births_live_snapshot()
        _bnat = (_bsnap.get("natural") or {}) if _bsnap else {}
        def _place_expected(_backbone, _tc, _key):
            if _key in _bnat:
                return _backbone + (
                    (_tc.births_total - _tc.deaths_total)
                    - float(_bnat[_key]))
            return _backbone + _tc.births_total - _tc.deaths_total
        for town in self.exp._union_towns():
            tc = self.cohorts[town]
            expected = _place_expected(
                self.exp.remaining_population(town), tc, town)
            if abs(tc.total - expected) > 1.0:
                gaps.append(
                    f"{town} cohorts do not conserve: {tc.total:,.2f} != "
                    f"backbone {self.exp.remaining_population(town):,.2f} "
                    f"+ births {tc.births_total:,.2f} "
                    f"- deaths {tc.deaths_total:,.2f}")
            else:
                checks.append(
                    f"{town} cohorts conserve: {tc.total:,.0f} = "
                    f"backbone {self.exp.remaining_population(town):,.0f} "
                    f"+ births {tc.births_total:,.1f} "
                    f"- deaths {tc.deaths_total:,.1f}")
        for name, tc in self.settlement_cohorts.items():
            settlement = next((s for s in self.exp.settlements
                               if s.name == name), None)
            if settlement is None:
                continue
            expected = _place_expected(
                float(settlement.population), tc,
                settlement.settlement_id)
            if abs(tc.total - expected) > 1.0:
                gaps.append(
                    f"settlement {name} cohorts do not conserve: "
                    f"{tc.total:,.2f} != {expected:,.2f}")
            else:
                checks.append(
                    f"settlement {name} cohorts conserve: {tc.total:,.0f}")
        # Fixture conservation (J1), checked SEPARATELY
        # from the main cohorts: each fixture town conserves
        # pinned + births - deaths, with no migration term,
        # because fixture towns carry no migration base.
        _pinned = getattr(self, "_fixture_pinned", {}) or {}
        for name, tc in getattr(self, "fixture_cohorts", {}).items():
            _base = float(_pinned.get(name, 10000.0))
            _expected = _base + tc.births_total - tc.deaths_total
            if abs(tc.total - _expected) > 1.0:
                gaps.append(
                    f"fixture town {name} cohorts do not conserve: "
                    f"{tc.total:,.2f} != pinned {_base:,.2f} "
                    f"+ births {tc.births_total:,.2f} "
                    f"- deaths {tc.deaths_total:,.2f}")
            else:
                checks.append(
                    f"fixture town {name} cohorts conserve: "
                    f"{tc.total:,.0f} = pinned {_base:,.0f} "
                    f"+ births {tc.births_total:,.1f} "
                    f"- deaths {tc.deaths_total:,.1f}")
        # Retired settlements must never reappear in live
        # cohorts: a live entry for a retired name would be
        # the ghost returning (double-counted people).
        _cleared = {
            (str(c.get("settlement")),
             int(c.get("cleared_retirement_day", -1)))
            for c in (getattr(self, "settlement_retirement_clears", None)
                      or [])} if self.exp._births_enabled() else set()
        for record in self.settlement_retirements:
            if (record["settlement"] in self.settlement_cohorts
                    and (str(record["settlement"]),
                         int(record.get("day", -1))) not in _cleared):
                gaps.append(
                    f"retired settlement {record['settlement']} "
                    f"cohorts still live (retired day "
                    f"{record['day']})")
            else:
                checks.append(
                    f"retired settlement {record['settlement']} "
                    f"cohorts absent from live accounting")
        # Country conservation, partitioned per country (a
        # settlement's cohorts count toward its origins'
        # country), plus the global union check. first-entry-only:
        # the global check is identical to the old one.
        for _entry in self.exp._reg_entries():
            _etowns = _entry.towns
            _ecoh = sum(self.cohorts[t].total for t in _etowns)
            _ebir = sum(self.cohorts[t].births_total for t in _etowns)
            _edea = sum(self.cohorts[t].deaths_total for t in _etowns)
            for _name, _tc in self.settlement_cohorts.items():
                _s = next((s for s in self.exp.settlements
                           if s.name == _name), None)
                if _s is not None and self.exp._settlement_country(_s) == _entry.country_id:
                    _ecoh += _tc.total
                    _ebir += _tc.births_total
                    _edea += _tc.deaths_total
            if self.exp._births_enabled():
                # Retired births/deaths stay in their country: the
                # people are back in its towns, and dropping the
                # history would break the country identity by the
                # retired natural.
                for _rec in self.settlement_retirements:
                    _s = next(
                        (s for s in self.exp.settlements
                         if s.settlement_id == _rec.get("settlement_id")
                         or s.name == _rec.get("settlement")), None)
                    if (_s is not None and self.exp._settlement_country(_s)
                            == _entry.country_id):
                        _ebir += float(_rec.get("births_total", 0.0))
                        _edea += float(_rec.get("deaths_total", 0.0))
            _eday1 = sum(self.exp._town_population(t) for t in _etowns)
            _eexp = _eday1 + _ebir - _edea
            if abs(_ecoh - _eexp) > 1.0:
                gaps.append(
                    f"{_entry.country_id} cohorts do not conserve: "
                    f"{_ecoh:,.2f} != {_eexp:,.2f}")
            else:
                checks.append(
                    f"{_entry.country_id} cohorts conserve: {_ecoh:,.0f} = "
                    f"{_eday1:,.0f} + births {_ebir:,.1f} "
                    f"- deaths {_edea:,.1f}")
        expected_total = sum(self.exp._town_population(t) for t in self.exp._union_towns()) + self.total_births - self.total_deaths
        if abs(self.canonical_population_total - expected_total) > 1.0:
            gaps.append(
                f"country cohorts do not conserve: {self.canonical_population_total:,.2f} "
                f"!= {expected_total - self.total_births + self.total_deaths:,.0f} + births {self.total_births:,.2f} "
                f"- deaths {self.total_deaths:,.2f}")
        else:
            checks.append(
                f"country cohorts conserve: {self.canonical_population_total:,.0f} = "
                f"{expected_total - self.total_births + self.total_deaths:,.0f} + births {self.total_births:,.1f} "
                f"- deaths {self.total_deaths:,.1f}")
        # Cohorts are non-negative and sum to the place total.
        for name, tc in list(self.cohorts.items()) + list(
                self.settlement_cohorts.items()):
            if any(v < -1e-6 for v in tc.counts.values()):
                gaps.append(f"{name}: negative cohort count")
            if abs(sum(tc.counts.values()) - tc.total) > 1e-6:
                gaps.append(f"{name}: cohort sum != total")
        # War-death identity (War Stage A): deaths == ageing
        # + war for every war-affected place. A failure here
        # is reported as a gap; the same failure inside
        # step() raises WarDeathIdentityError loudly.
        for name, tc in list(self.cohorts.items()) + list(
                self.settlement_cohorts.items()):
            if tc.war_deaths_total > 0:
                try:
                    tc.check_war_death_identity()
                except WarDeathIdentityError as exc:
                    gaps.append(f"{name}: war-death identity failed: {exc}")
                else:
                    checks.append(
                        f"{name}: war-death identity holds "
                        f"(war {tc.war_deaths_total:,.1f})")
        checks.append(
            f"demographics: births {self.total_births:,.1f}, "
            f"deaths {self.total_deaths:,.1f}, "
            f"retirements {self.total_retirements:,.1f}, "
            f"labour supply {self.total_labour_supply:,.0f}, "
            f"ageing-death successions "
            f"{len(self.ageing_death_successions())}")
        return len(gaps) == 0, checks, gaps

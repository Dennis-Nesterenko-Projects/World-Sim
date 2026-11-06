"""Demographic package for World-Sim: audit ranks 3, 4, and 5 together.

WRAP, PLUS THREE DOCUMENTED RULE CHANGES IN THE LAYERS BELOW
------------------------------------------------------------
This module wraps MachineryWorld (which wraps
PopulationTraitsWorld, TownsCapitalWorld, MissingGapsWorld,
IntegrationWorld, and everything below).  It does NOT
replace those layers.  Three rule changes live in the
layers they belong to, because a wrapper that runs AFTER
base.step() cannot undo a birth, an enrolment, or a
succession that already happened that day, and a
post-step correction to those numbers would break the
identities downstream layers already checked (integration
graduates injected vs education graduates, family books,
cohort conservation).  The changes are:

* world_sim/demographics.py — Rank 3.  Births from the
  fertile band (young + prime working-age, 24 per 1,000
  fertile-age persons per year, reproducing the old
  crude 12 per 1,000 total at the initial fertile share
  of 0.50), and settlement migration carrying the
  origin towns' cohort mix (TownCohorts.
  apply_migration_with_mix), not INITIAL_SHARES.
* world_sim/education.py — Rank 4.  Unique, once-through
  enrolment per band (never-enrolled pool only, so a
  pupil cannot re-graduate every 30/45 days), and
  capacity expansion (7 consecutive unplaced days,
  5-day lag, +10% / min 20 places at $50/place from
  school cash, teacher targets rescaled, capacity
  history recorded).
* world_sim/families.py — Rank 5.  The 45-day headship
  metronome is removed; succession is by home-company
  closure, court removal, a 180-day retirement
  backstop, or kin alienation (all kin < 0.50).
  Founder drift is fixed (drift all non-head members,
  not members[1:]), office-holder approval is inherited
  (0.5 * old + 0.5 * heir relationship, not reset to
  0.60), and member churn / dissolution / merger
  rules are added (see below).

WHAT THIS WRAPPER ITSELF ADDS
------------------------------
Rank 3, continued:
* Ageing retirement (NOT ageing death).  After each
  base step, elderly deaths by town (demographics
  deaths_by_cohort["elderly"], a delta of a running
  counter) accumulate.  Every 5.0 cumulative elderly
  deaths in a town since the last ageing retirement
  there, the longest-serving family head in that town
  succeeds with trigger "ageing retirement (elderly
  mortality pressure, demographic package)".  This is
  a leadership change, not a death: the outgoing head
  STAYS a member, the demographic death itself is
  already counted once in the cohort counts, and it
  is never counted again as a family event.  The old
  trigger_ageing_death mechanism (an explicitly
  queued death, proved in its own test) is NOT used
  in runs, because naming a specific head as deceased
  from an aggregate count would invent an identity.
  Ageing-death successions in package runs are
  therefore 0 by design; ageing-retirement
  successions are the package count.
* Labour, stated exactly.  Demographic labour supply
  was ALREADY a pre-step constraint in the backbone:
  wiring sets each construction ledger's population so
  labour_pool == demographic supply, and construction
  formation blocks when employed + construction +
  new workforce would exceed that pool; education
  staff are capped by the same supply, and
  integration allocates claims against it after the
  step.  This package does NOT add a second pre-step
  employment block — that would double-constrain the
  same pool and break backbone validation.  What it
  adds is: (a) school capacity expansion is gated by
  labour (no expansion if town school staff already
  meet the labour cap, in education.py), and
  (b) a package labour audit (claims, supply,
  shortage, utilisation, persistent-shortage streak
  per town) reported every day, so a shortage that
  persists is visible instead of being a post-step
  record nobody reads.  Integration's allocated-vs-
  claimed allocation itself remains a post-step
  record, for the stated reason above, and is not
  claimed here as a pre-step constraint.
* Settlement origin-mix reporting: at formation, a
  settlement's cohort shares are compared with its
  origin mix (same weights as demographics.py); the
  deviation is reported, not validated as a gap,
  because ageing/births legitimately drift the mix
  after formation.

Rank 4, continued:
* Skill feed: STATED, not claimed.  The education
  skill index / trade feed (skill points) remains a
  MEASURED count, reported in integration's graduate
  register (skilled workforce with feed).  It is NOT
  written into the trades ledger's
  graduates_skilled_pool or trade stock, because that
  pool's identity is trade-school graduates +
  informal gains, and adding primary/secondary
  graduates there would double-count the same pupil
  in both systems and break the trade-stock identity.
  The package reports skill feed per town and the
  once-through graduate counts, so the feed is
  visible without being double-written.

Rank 5, continued:
* Member churn: non-head kin with relationship
  < 0.30 leave and join another family in the same
  town (< 6 members, fewest first) at 0.60, or leave
  with no recipient (the only case where total
  membership falls).
* Dissolution: <= 1 member, no office, no share
  holdings, no controls.  Cash+deposit go to a pop
  pool in town, with the budget book adjusted so it
  reconciles to 0 before removal.
* Merger: <= 2 members, no office, no holdings, no
  controls, same town, same non-empty faction as a
  larger family.  Members join the survivor at
  0.60, cash+deposit transfer with both books
  adjusted.  Families with holdings or an office
  are NEVER dissolved or merged (that would strand
  the share register or a government holder); a
  <= 1-member family in that state is reported as
  dormant, not deleted.
* Successions per family over a long horizon: the
  old rate was ~80 per family over 3,600 days
  (3,600 / 45).  The new rate is bounded by ageing
  retirements (elderly deaths / 5 per town, shared
  across that town's families), home/court events,
  alienation, and the 180-day backstop — at most
  20 per family over 3,600 days from the backstop
  alone, and far fewer in practice because ageing
  retirement resets head_since_day.  The package
  reports successions per family and by trigger.

No real LLM call, no voting, no god-mode, no
rollback, no second country, no hardcoded ethnic /
culture identities.  Children are aggregate cohort
counts by town and band only; no named individual
child is modelled.  Determinism: hashlib.md5 is not
needed here (all package decisions are thresholds
on running counters, deterministic order by
entity_id); the wrapped layers' determinism is
unchanged.
"""

from __future__ import annotations
from world_sim.neutral_gen import (
    CAPITAL_TOWN,
    TOWN_IRON,
)

from typing import Dict, List, Optional

from world_sim.machinery import MachineryWorld
from world_sim.services import TOWNS, TOWN_POPULATION

# Ageing-retirement threshold: cumulative elderly deaths
# in a town since the last ageing retirement there.
AGEING_RETIREMENT_ELDERLY_DEATHS = 5.0


def clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))


class DemographicsPackageWorld:
    """MachineryWorld + demographic package (ranks 3, 4, 5)."""

    def __init__(self, seed: int = 20261024,
                 expansion_mode: str = "population_growth",
                 capital_town: str = CAPITAL_TOWN, countries=None):
        self.seed = seed
        self.day = 0
        self.base = MachineryWorld(seed=seed,
                                   expansion_mode=expansion_mode,
                                   capital_town=capital_town, countries=countries)
        self.cw = self.base.cw
        self.events: List[str] = []
        # Ageing-retirement state, per town.
        self._elderly_since_retirement: Dict[str, float] = {}
        self._prev_elderly_deaths: Dict[str, float] = {}
        self.ageing_retirements = 0
        self.ageing_retirements_by_town: Dict[str, int] = {}
        # Labour audit state, per town.
        self.labour_shortage_streak: Dict[str, int] = {}
        self._first_events: set = set()

    # -- chain walk -------------------------------------------------
    # FIX (found by the package 75-day test, which showed 0
    # ageing retirements): the walk must follow the same
    # attribute list the rest of the chain uses
    # (integration/towns_capital _WALK_ATTRS).  Layers hold
    # sub-worlds under names other than "base" — FamiliesWorld
    # is held as .fam, DemographicsWorld as .demo, and so on —
    # so a base-only walk silently returns None for
    # FamiliesWorld, and _ageing_retirement then no-ops
    # (demo/fam None guard) every day.  With this list the
    # walk finds all four layers the package needs.
    _WALK_ATTRS = ("base", "housing", "trades", "demo", "gov", "svc",
                   "uw", "cw", "inst", "exp", "trans", "vehicles",
                   "fam", "media", "housing_world")

    def _walk(self):
        seen = set()
        stack = [self.base]
        while stack:
            obj = stack.pop()
            if obj is None or id(obj) in seen:
                continue
            seen.add(id(obj))
            yield obj
            for attr in self._WALK_ATTRS:
                try:
                    child = getattr(obj, attr, None)
                except Exception:
                    continue
                if child is not None and not isinstance(
                        child, (str, int, float, bool)):
                    stack.append(child)

    def _find_obj(self, type_name: str):
        for obj in self._walk():
            if type(obj).__name__ == type_name:
                return obj
        return None

    def places(self) -> List[str]:
        try:
            return list(self.base.places())
        except Exception:
            return list(TOWNS)

    def _event_once(self, key: str, text: str) -> None:
        if key not in self._first_events:
            self._first_events.add(key)
            self.events.append(text)

    # -- ageing retirement ------------------------------------------
    def _ageing_retirement(self, demo, fam) -> None:
        """Trigger ageing retirements from elderly-death deltas."""
        if demo is None or fam is None:
            return
        cohorts = {}
        cohorts.update(getattr(demo, "cohorts", {}) or {})
        cohorts.update(getattr(demo, "settlement_cohorts", {}) or {})
        families = getattr(fam, "families", {}) or {}
        for town, tc in cohorts.items():
            deaths = float((getattr(tc, "deaths_by_cohort", {}) or {})
                           .get("elderly", 0.0))
            prev = self._prev_elderly_deaths.get(town, 0.0)
            delta = deaths - prev
            self._prev_elderly_deaths[town] = deaths
            if delta <= 0:
                continue
            acc = self._elderly_since_retirement.get(town, 0.0) + delta
            # At most one retirement per town per day; the
            # remainder carries forward.
            if acc >= AGEING_RETIREMENT_ELDERLY_DEATHS:
                eligible = sorted(
                    (f for f in families.values()
                     if f.town == town and len(f.members) > 1),
                    key=lambda f: (f.head_since_day, f.entity_id))
                if eligible:
                    target = eligible[0]
                    fam._succeed(
                        target,
                        "ageing retirement (elderly mortality pressure, "
                        "demographic package)")
                    self.ageing_retirements += 1
                    self.ageing_retirements_by_town[town] = (
                        self.ageing_retirements_by_town.get(town, 0) + 1)
                    acc -= AGEING_RETIREMENT_ELDERLY_DEATHS
            self._elderly_since_retirement[town] = acc

    def _labour_audit(self, integration) -> None:
        if integration is None:
            return
        supply = getattr(integration, "labour_supply_by_town", {}) or {}
        claims = getattr(integration, "labour_claims_by_town", {}) or {}
        shortage = getattr(integration, "labour_shortage_by_town", {}) or {}
        for town in self.places():
            if shortage.get(town, 0.0) > 0:
                self.labour_shortage_streak[town] = (
                    self.labour_shortage_streak.get(town, 0) + 1)
            else:
                self.labour_shortage_streak[town] = 0

    # -- one day ------------------------------------------------------
    def step(self) -> None:
        self.base.step()
        self.day = self.base.day
        demo = self._find_obj("DemographicsWorld")
        fam = self._find_obj("FamiliesWorld")
        integration = self._find_obj("IntegrationWorld")
        self._ageing_retirement(demo, fam)
        self._labour_audit(integration)

    # -- accessors ----------------------------------------------------
    def succession_counts_by_trigger(self) -> Dict[str, int]:
        fam = self._find_obj("FamiliesWorld")
        counts = {"ageing_retirement": 0, "ageing_death": 0,
                  "retirement_backstop": 0, "kin_alienation": 0,
                  "home_company_closed": 0, "court_role_removal": 0,
                  "other": 0}
        if fam is None:
            return counts
        for f in (getattr(fam, "families", {}) or {}).values():
            for record in f.succession_history:
                if "ageing retirement" in record:
                    counts["ageing_retirement"] += 1
                elif "ageing death" in record:
                    counts["ageing_death"] += 1
                elif "retirement backstop" in record:
                    counts["retirement_backstop"] += 1
                elif "kin alienation" in record:
                    counts["kin_alienation"] += 1
                elif "home company closed" in record:
                    counts["home_company_closed"] += 1
                elif "court role removal" in record:
                    counts["court_role_removal"] += 1
                else:
                    counts["other"] += 1
        return counts

    def settlement_origin_deviation(self) -> Dict[str, float]:
        """Max cohort-share deviation of each settlement
        from its FORMATION seed mix (TownCohorts.seed_mix,
        recorded on the day the settlement cohort was
        created), reported only.  Ageing and births
        legitimately drift the mix after formation, so
        this is never a validation gap, and it is NOT
        ~0 by construction: an earlier version compared
        against the origins' CURRENT mix, which drifts
        in step with the settlement and read 1.4e-16 after
        75 days of real drift.  Against the seed mix the
        same run reads ~6e-4.  Falls back to the
        current-origin comparison only if no seed mix
        was recorded (pre-fix cohorts)."""
        demo = self._find_obj("DemographicsWorld")
        out: Dict[str, float] = {}
        if demo is None:
            return out
        exp = getattr(demo, "exp", None)
        if exp is None:
            return out
        for settlement in getattr(exp, "settlements", []) or []:
            if settlement.status != "operating":
                continue
            tc = (getattr(demo, "settlement_cohorts", {}) or {}).get(
                settlement.name)
            if tc is None or tc.total <= 0:
                continue
            seed = getattr(tc, "seed_mix", {}) or {}
            if seed:
                dev = max(abs(tc.counts[c] / tc.total - seed[c])
                          for c in seed)
                out[settlement.name] = float(dev)
                continue
            origins = list(getattr(settlement, "origins", []) or [])
            total_pop = sum(TOWN_POPULATION.get(t, 0.0) for t in origins)
            if total_pop <= 0:
                continue
            origin_shares: Dict[str, float] = {}
            for cohort in ("children", "young_working", "prime_working",
                           "older_working", "elderly"):
                origin_shares[cohort] = 0.0
            for origin in origins:
                oc = (getattr(demo, "cohorts", {}) or {}).get(origin)
                if oc is None or oc.total <= 0:
                    continue
                w = TOWN_POPULATION.get(origin, 0.0) / total_pop
                for cohort in origin_shares:
                    origin_shares[cohort] += w * (oc.counts[cohort] / oc.total)
            dev = max(abs(tc.counts[c] / tc.total - origin_shares[c])
                      for c in origin_shares)
            out[settlement.name] = float(dev)
        return out

    # -- totals / validation ------------------------------------------
    def totals(self) -> Dict[str, float]:
        t: Dict[str, float] = dict(self.base.totals())
        demo = self._find_obj("DemographicsWorld")
        edu = self._find_obj("EducationWorld")
        fam = self._find_obj("FamiliesWorld")
        integration = self._find_obj("IntegrationWorld")
        if demo is not None:
            total = float(demo.total_population)
            fertile = 0.0
            elderly = 0.0
            working = 0.0
            for tc in list((getattr(demo, "cohorts", {}) or {}).values()) + \
                    list((getattr(demo, "settlement_cohorts", {}) or {}).values()):
                fertile += tc.counts.get("young_working", 0.0) + tc.counts.get("prime_working", 0.0)
                elderly += tc.counts.get("elderly", 0.0)
                working += tc.working_age
            t["demo_pkg_total_population"] = total
            t["demo_pkg_births"] = float(demo.total_births)
            t["demo_pkg_deaths"] = float(demo.total_deaths)
            t["demo_pkg_retirements"] = float(demo.total_retirements)
            t["demo_pkg_labour_supply"] = float(demo.total_labour_supply)
            t["demo_pkg_fertile_population"] = float(fertile)
            t["demo_pkg_fertile_share"] = float(fertile / total) if total > 0 else 0.0
            t["demo_pkg_elderly_share"] = float(elderly / total) if total > 0 else 0.0
            t["demo_pkg_dependency"] = float(
                (sum(tc.counts.get("children", 0.0) + tc.counts.get("elderly", 0.0)
                     for tc in list((getattr(demo, "cohorts", {}) or {}).values()) +
                     list((getattr(demo, "settlement_cohorts", {}) or {}).values()))
                 / working) if working > 0 else 0.0)
            t["demo_pkg_births_per_fertile"] = float(
                demo.total_births / fertile) if fertile > 0 else 0.0
        if edu is not None:
            et = edu.totals()
            t["demo_pkg_school_capacity"] = float(et.get("capacity", 0.0))
            t["demo_pkg_school_enrolled"] = float(et.get("enrolled", 0.0))
            t["demo_pkg_school_enrolled_cum"] = float(et.get("enrolled_cum", 0.0))
            t["demo_pkg_school_graduates"] = float(et.get("graduates", 0.0))
            t["demo_pkg_primary_completions"] = float(et.get("primary_completions", 0.0))
            t["demo_pkg_secondary_graduates"] = float(et.get("secondary_graduates", 0.0))
            t["demo_pkg_school_skill_points"] = float(et.get("skill_points", 0.0))
            t["demo_pkg_school_skill_index"] = float(et.get("skill_index", 0.0))
            t["demo_pkg_unplaced_days"] = float(et.get("unplaced_days_cum", 0.0))
            t["demo_pkg_unplaced_today"] = float(et.get("unplaced_today", 0.0))
            t["demo_pkg_school_expansions"] = float(et.get("expansions", 0))
            t["demo_pkg_school_expansion_spend"] = float(et.get("expansion_spend", 0.0))
        if fam is not None:
            families = getattr(fam, "families", {}) or {}
            t["demo_pkg_families"] = float(len(families))
            t["demo_pkg_family_members"] = float(sum(len(f.members) for f in families.values()))
            t["demo_pkg_successions"] = float(sum(f.succession_count for f in families.values()))
            t["demo_pkg_successions_per_family"] = float(
                sum(f.succession_count for f in families.values()) / len(families)) if families else 0.0
            t["demo_pkg_families_dissolved"] = float(getattr(fam, "families_dissolved", 0))
            t["demo_pkg_families_merged"] = float(getattr(fam, "families_merged", 0))
            t["demo_pkg_member_leaves"] = float(getattr(fam, "member_leaves", 0))
            t["demo_pkg_member_joins"] = float(getattr(fam, "member_joins", 0))
            t["demo_pkg_dormant_families"] = float(sum(
                1 for f in families.values() if len(f.members) <= 1))
            for trigger, count in self.succession_counts_by_trigger().items():
                t[f"demo_pkg_succ_{trigger}"] = float(count)
            t["demo_pkg_ageing_retirements"] = float(self.ageing_retirements)
        if integration is not None:
            supply = getattr(integration, "labour_supply_by_town", {}) or {}
            claims = getattr(integration, "labour_claims_by_town", {}) or {}
            shortage = getattr(integration, "labour_shortage_by_town", {}) or {}
            t["demo_pkg_labour_claims"] = float(sum(sum(c.values()) for c in claims.values()))
            t["demo_pkg_labour_shortage"] = float(sum(shortage.values()))
            t["demo_pkg_labour_utilisation"] = float(
                t["demo_pkg_labour_claims"] / sum(supply.values())) if supply and sum(supply.values()) > 0 else 0.0
            t["demo_pkg_labour_shortage_streak_max"] = float(
                max(self.labour_shortage_streak.values()) if self.labour_shortage_streak else 0)
        for name, dev in self.settlement_origin_deviation().items():
            t[f"demo_pkg_origin_dev_{name}"] = float(dev)
        return t

    def validate(self):
        passed, checks, gaps = self.base.validate()
        checks = list(checks)
        gaps = list(gaps)
        # Package identity: ageing retirements recorded by
        # the package must equal succession records with
        # that trigger (no double-count, no missing count).
        counts = self.succession_counts_by_trigger()
        if counts["ageing_retirement"] != self.ageing_retirements:
            gaps.append(
                f"ageing retirements mismatch: package {self.ageing_retirements} "
                f"!= succession records {counts['ageing_retirement']}")
        else:
            checks.append(
                f"ageing retirements: {self.ageing_retirements} "
                f"(by town {self.ageing_retirements_by_town})")
        # No headship-term succession may survive in a
        # package run: the metronome is removed.
        if counts.get("other", 0) > 0:
            # "other" is only a problem if it is a term
            # record; check the strings directly.
            fam = self._find_obj("FamiliesWorld")
            term = 0
            if fam is not None:
                for f in (getattr(fam, "families", {}) or {}).values():
                    term += sum(1 for r in f.succession_history
                                if "headship term" in r)
            if term > 0:
                gaps.append(f"headship-term successions still present: {term}")
        checks.append(
            f"demographic package: successions by trigger {counts}, "
            f"families dissolved "
            f"{self.totals().get('demo_pkg_families_dissolved', 0):.0f}, "
            f"merged {self.totals().get('demo_pkg_families_merged', 0):.0f}")
        passed = passed and not gaps
        return passed, checks, gaps

    def run(self, days: int) -> "DemographicsPackageWorld":
        for _ in range(days):
            self.step()
        return self

"""Missing-gaps bundle for World-Sim, on top of the integration backbone.

WRAP, PLUS FIVE NEW SYSTEMS
-------------------------------
This layer WRAPS ``world_sim/integration.py`` (and, through it,
individualisation / innovation / religion / economy /
infrastructure / environment / safety-net / education /
health / emergency / wiring / vehicles / security-forces /
god-mode / central-bank / demographics / reporting /
corruption / expansion / media / transport / property /
insurance / housing / families / companies / courts /
unified backbone).  It is the bundle Dennis asked for on
2026-10-25, AFTER the ten gaps and the integration pass,
and BEFORE the new-town pop-up option and the capital
city designation (those are separate, sequential builds
and are NOT built here).

The five systems were all previously identified and none
was yet built:

1. Care (elderly / disability / mental health) — care
   homes and care services as real facilities, not just
   a pension payment.  Residents are aggregate counts by
   town, from the elderly cohort plus a generic need
   index (population x 0.02, documented, NOT a preset
   list of conditions and NO real condition names used
   as if they were simulated).  Carers are a trained
   profession (5-day pipeline, documented).  Budgets
   reconcile: seed + allocations - wages - supplies =
   cash, checked in validate().
2. Food security / nutrition — food stocks by town, with
   consumption, hunger, and nutrition outcomes.  Hunger
   is defined by a documented threshold: a hunger day
   is a day on which desired consumption cannot be met
   from stock plus inflow (unmet > 0).  Hungry persons
   that day = unmet units / 0.50 units per person per
   day.  Hunger actually raises the layer health-demand
   multiplier (1 + 0.20 x hunger share) and actually
   costs labour (hungry persons x 0.10 labour-days
   lost, layer ledger) — measured, not just a stock list.
3. Security-courts case register — ONE register linking
   police investigation -> court -> prison, instead of
   the current split (security-forces crime pipeline
   importing backbone disputes, plus a separate courts
   pipeline).  Each case has one id, one origin, one
   stage at a time, and one outcome — never counted
   twice across the two pipelines.  The register is
   rebuilt each day from the two pipelines' own records:
   every security case, plus every courts dispute whose
   id is NOT already a security case's backbone dispute
   id.  Naive total = security cases + courts disputes;
   duplicate eliminated = disputes already linked.
   Prison count is ONE count: the security prisons'
   admissions - releases, which the register checks
   against its own stage='prison' count (they must
   match; courts detained records are pre-trial
   detention, NOT prison, and are never added).
4. Income-based welfare — welfare eligibility from
   INCOME, replacing the safety-net layer's coverage-gap
   proxy (unplaced child, or expired unemployment claim
   — documented in the safety-net run as a proxy because
   no income line existed).  Income is the economy
   layer's wage bands: unskilled $1.50, skilled $2.50,
   professional $4.00 per day.  Threshold $2.00/day (the
   old flat wage): workers earning below it are the
   eligible pool (unskilled workers).  Take-up 10% of
   that pool (documented proxy, as with other layers).
   The income rule RUNS ALONGSIDE the proxy rule as a
   separate fund, and no household is counted twice:
   overlap = income recipients x proxy share of town
   population (expected share of income-eligible
   households that also fall in the proxy pool, assuming
   independence, documented), income-paid recipients =
   income recipients - overlap, distinct recipients =
   proxy + income-paid.  Only income-paid recipients
   are paid from the income fund, so no household is
   paid twice.
5. Fire insurance pricing — a fire rate DERIVED from
   this run's own fire history (emergency layer), using
   the insurance layer's pricing rule exactly: >=3
   losses in the last 30 days, premium = (window total
   / 30 / holders) x 1.25 clamped $0.10-$50/day,
   coverage = 2 x mean severity clamped $100-$500,
   deductible = 10% of coverage clamped $10-$50.
   Holders = families in town (families layer) +
   operating service businesses in town (services
   layer) — the insurance layer's own holder definition
   (operating companies + families), with service
   businesses as the in-chain operating-enterprise
   count, documented, because the insurance layer's
   registry is not in this wrap chain (as the
   situation run already noted).  Policies are sold
   when a town is priced: policyholders = holders // 2
   (documented 50% take-up), premiums collected daily,
   claims paid on new fire records as
   max(0, min(coverage, damage) - deductible), capped
   at the fund balance (shortfall days recorded).

WHAT STAYS LEDGER-ONLY, AND WHY
---------------------------------
As with every layer before it, this layer's cash,
stocks, residents, cases, and recipients are layer
ledgers, seeded as documented primitives, never added
to backbone totals, and backbone ledgers are never
mutated — EXCEPT that the integration layer's bounded
fire -> housing write still runs underneath (it is
part of the wrapped backbone, not new here).  Care
carers, like every earlier layer's staff, are capped
by the demographics labour supply in the sense that
their target is small against it, but are NOT
subtracted from backbone construction labour ledgers
(the integration labour allocation is computed from
the wrapped backbone's own layers, and this layer's
carers are not in it — stated plainly, not hidden).
Money transfers into family books and backbone
treasuries stay ledger-only for the integration run's
stated reason (both backbone identities are exact).
"""

from __future__ import annotations
from world_sim.households import shadow_wage
from world_sim.neutral_gen import (
    TOWN_GRAIN,
    TOWN_IRON,
    TOWN_TIMBER,
)

from collections import deque
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from world_sim.integration import IntegrationWorld

# -- documented constants -------------------------------------------
CARE_NEED_ELDERLY = 0.20      # share of elderly cohort needing care
CARE_NEED_POP = 0.02          # generic need index, per resident
CARE_CAPACITY_ELDERLY = 0.10  # beds as share of elderly cohort
CARE_CARER_RATIO = 8.0        # residents per carer
CARE_TRAIN_DAYS = 5
CARE_SEED = 2000.0
CARE_ALLOCATION_BASE = 40.0   # $/day per home
CARE_ALLOCATION_PER_RESIDENT = 1.0
CARE_WAGE = 2.0               # $/carer/day (backbone flat wage)
CARE_SUPPLY_PER_RESIDENT = 0.20
# FOOD CHAIN (D8 step 11a): the conjured-inflow food constants are
# DELETED, not zeroed.  Food need is now the NEEDS scale
# (0.10/person/day, see food_chain.py); the hunger factors live
# in food_chain.py (HUNGER_HEALTH_FACTOR 0.20, HUNGER_LABOUR_PER_
# PERSON 0.10).  FoodTown below is a DERIVED VIEW over the food
# layer's published state, never a source of stock.
WELFARE_THRESHOLD = 2.00      # $/day (old flat wage)
WELFARE_TAKEUP = 0.10
WELFARE_RATE = 0.50           # $/day per income-paid recipient
WELFARE_SEED = 5000.0
WELFARE_ALLOCATION_BASE = 50.0
WELFARE_ALLOCATION_PER_RESIDENT = 0.04
FIRE_SEED = 5000.0
FIRE_TAKEUP_DIVISOR = 2       # policyholders = holders // 2
FIRE_WINDOW = 30
FIRE_MIN_LOSSES = 3
FIRE_LOADING = 1.25
FIRE_PREMIUM_MIN, FIRE_PREMIUM_MAX = 0.10, 50.0
FIRE_COVERAGE_MIN, FIRE_COVERAGE_MAX = 100.0, 500.0
FIRE_DEDUCTIBLE_MIN, FIRE_DEDUCTIBLE_MAX = 10.0, 50.0


def clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))


def fire_price(count: int, total: float, holders: int) -> Optional[Dict[str, float]]:
    """Insurance pricing rule, exactly as documented, or None if unpriced.

    Returns premium_day, coverage, deductible, count, mean_severity.
    """
    if count < FIRE_MIN_LOSSES:
        return None
    holders = max(1, holders)
    mean = total / count
    premium = clamp(total / FIRE_WINDOW / holders * FIRE_LOADING,
                    FIRE_PREMIUM_MIN, FIRE_PREMIUM_MAX)
    coverage = clamp(2.0 * mean, FIRE_COVERAGE_MIN, FIRE_COVERAGE_MAX)
    deductible = clamp(0.10 * coverage, FIRE_DEDUCTIBLE_MIN, FIRE_DEDUCTIBLE_MAX)
    return {"premium_day": round(premium, 2), "coverage": round(coverage, 2),
            "deductible": round(deductible, 2), "count": float(count),
            "mean_severity": round(mean, 2)}


@dataclass
class CareHome:
    town: str
    capacity: float = 0.0
    residents: float = 0.0
    trained_carers: float = 0.0
    trainees: List[int] = field(default_factory=list)  # ready days
    status: str = "forming"
    formed_day: int = 0
    cash: float = CARE_SEED
    allocations_total: float = 0.0
    wages_total: float = 0.0
    supplies_total: float = 0.0
    distress_days: int = 0
    distress_streak: int = 0
    closed: bool = False


@dataclass
class FoodTown:
    """Derived view over the food layer's published state (D8 step
    11a).  This dataclass never creates stock: _step_food copies
    the food layer's previous-day published values into it.  The
    old inflow_factor / inflow_cum fields are DELETED -- the
    conjured 0.46-0.50/person/day inflow that drained to 0.0 by
    construction is gone, not zeroed."""

    town: str
    stock: float = 0.0
    consumption_cum: float = 0.0
    unmet_cum: float = 0.0
    hunger_days: int = 0
    hungry_cum: float = 0.0
    hungry_today: float = 0.0
    labour_lost_cum: float = 0.0
    labour_lost_today: float = 0.0


@dataclass
class RegisterCase:
    case_id: str
    town: str
    origin: str  # 'backbone_dispute' | 'patrol' | 'courts_only'
    stage: str   # investigation | court | prison | closed
    outcome: str
    filed_day: int
    end_to_end: bool = False


class MissingGapsWorld:
    """IntegrationWorld + care, food security, case register,
    income welfare, and fire insurance pricing."""

    def __init__(self, seed: int = 20261024, countries=None):
        self.seed = seed
        self.day = 0
        self.base = IntegrationWorld(seed=seed, countries=countries)
        self.cw = self.base.cw
        self.events: List[str] = []
        self._first_events: set = set()
        # care
        self.care_homes: Dict[str, CareHome] = {}
        self._care_first_seen: Dict[str, int] = {}
        # food
        self.food: Dict[str, FoodTown] = {}
        # case register
        self.register: Dict[str, RegisterCase] = {}
        self.register_end_to_end: int = 0
        # Register stage counters (optimisation Tier A item 2, pure
        # engineering, no rule change): counted during
        # _step_register's rebuild pass so totals() and
        # register_prison_count() read integers in O(1) instead of
        # re-scanning the register (~5 full scans/day over a
        # register that only grows). Integer counts only; a dict,
        # never a set of strings, so order is insertion order.
        # Worlds unpickled from pre-counter checkpoints get them
        # rebuilt on first use via _register_counts_sync().
        self._register_stage_counts: Dict[str, int] = {}
        self._first_e2e_day: Optional[int] = None
        # income welfare
        self.income_funds: Dict[str, Dict[str, float]] = {}
        # fire pricing
        self.fire_pricing: Dict[str, Dict[str, float]] = {}
        self.fire_policies: Dict[str, int] = {}
        self.fire_funds: Dict[str, float] = {}
        self.fire_premiums_cum: Dict[str, float] = {}
        self.fire_claims_cum: Dict[str, float] = {}
        self.fire_claims_paid_cum: Dict[str, float] = {}
        self.fire_shortfall_days: Dict[str, int] = {}
        self._prev_fire_by_town: Dict[str, int] = {}
        # Fire-pricing window deque (optimisation Tier A item 10).
        # _step_fire used to rebuild the by-town grouping over the
        # ENTIRE fire_history every day and then filter a 30-day
        # window per town. The history itself is untouched (other
        # consumers use positional watermarks over it, and
        # validate() still recomputes pricing from the full
        # history as an independent cross-check). Instead:
        # - _fire_records_by_town is built incrementally from a
        #   global history watermark (_fire_history_seen), so the
        #   per-town record lists are the same lists the old
        #   grouping built, in the same order.
        # - _fire_window[town] is a deque of (day, damage) for the
        #   town's records inside the current 30-day window, in
        #   day order, with _fire_window_total[town] as its running
        #   damage sum; _fire_window_seen[town] counts how many of
        #   the town's records have been consumed into the deque,
        #   and _fire_window_last_day[town] is the greatest day
        #   consumed so far. Any inconsistency (missing state, a
        #   shrunk history, or non-monotonic days, which would
        #   break front-pruning) falls back to a full rebuild
        #   from that town's record list, filtered and sorted by
        #   day — the same window the old filter produced.
        # All four structures are plain dicts/deques (insertion
        # order preserved, no Python set of strings, no hash()).
        self._fire_records_by_town: Dict[str, List] = {}
        self._fire_history_seen: int = 0
        self._fire_window: Dict[str, deque] = {}
        self._fire_window_total: Dict[str, float] = {}
        self._fire_window_seen: Dict[str, int] = {}
        self._fire_window_last_day: Dict[str, int] = {}

    # -- chain helpers ------------------------------------------------
    def _walk(self):
        # IntegrationWorld._walk starts at its own base; include the
        # integration object itself so its totals are reachable, then
        # everything below it.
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

    def places(self) -> List[str]:
        try:
            return list(self.base.places())
        except Exception:
            return [TOWN_IRON, TOWN_GRAIN, TOWN_TIMBER]

    def _place_population(self, town: str) -> float:
        try:
            return float(self.base._place_population(town))
        except Exception:
            return 0.0

    def _elderly(self, town: str) -> float:
        demo = self._find_obj("DemographicsWorld")
        if demo is None:
            return 0.0
        for store in (getattr(demo, "cohorts", {}), getattr(demo, "settlement_cohorts", {})):
            if town in store:
                try:
                    return float(store[town].counts.get("elderly", 0.0))
                except Exception:
                    return 0.0
        return 0.0

    def _event_once(self, key: str, text: str) -> None:
        if key not in self._first_events:
            self._first_events.add(key)
            self.events.append(text)

    # -- care ---------------------------------------------------------
    def _care_budget(self, home: CareHome, residents: float, carers: float) -> float:
        """One day of care-home budget. Returns the payment factor
        (1.0 when cash covers costs, scaled when it does not).
        Distress after 10 consecutive scaled days closes the home."""
        allocation = CARE_ALLOCATION_BASE + CARE_ALLOCATION_PER_RESIDENT * residents
        wages = CARE_WAGE * carers
        supplies = CARE_SUPPLY_PER_RESIDENT * residents
        desired = wages + supplies
        available = home.cash + allocation
        factor = 1.0 if desired <= 0 else min(1.0, available / desired) if available < desired else 1.0
        home.allocations_total += allocation
        home.wages_total += wages * factor
        shadow_wage(self, home.town, "care", getattr(home, "entity_id", ""), wages * factor, carers, "care_wage_table", "public_table")
        home.supplies_total += supplies * factor
        home.cash = home.cash + allocation - (wages + supplies) * factor
        if factor < 1.0:
            home.distress_streak += 1
            home.distress_days += 1
            if home.distress_streak >= 10:
                home.closed = True
                home.status = "closed"
        else:
            home.distress_streak = 0
        return factor

    def _step_care(self) -> None:
        for town in self.places():
            if town not in self._care_first_seen:
                self._care_first_seen[town] = self.day
            if town not in self.care_homes:
                elderly = self._elderly(town)
                pop = self._place_population(town)
                demand = elderly * CARE_NEED_ELDERLY + pop * CARE_NEED_POP
                if self.day >= self._care_first_seen[town] + 2 and demand >= 20.0:
                    self.care_homes[town] = CareHome(
                        town=town, capacity=max(20.0, elderly * CARE_CAPACITY_ELDERLY),
                        status="operating", formed_day=self.day)
                    self._event_once(f"care_{town}",
                                     f"Day {self.day}: care home operating in {town}")
            home = self.care_homes.get(town)
            if home is None or home.closed:
                continue
            pop = self._place_population(town)
            elderly = self._elderly(town)
            demand = elderly * CARE_NEED_ELDERLY + pop * CARE_NEED_POP
            home.residents = min(home.capacity,
                                 home.residents + 0.08 * max(0.0, demand - home.residents) + 1.0)
            target = home.residents / CARE_CARER_RATIO
            # graduate trainees whose ready day has arrived
            ready = sum(1 for d in home.trainees if d <= self.day)
            home.trainees = [d for d in home.trainees if d > self.day]
            home.trained_carers += ready
            # recruit up to target, counting trainees already in the
            # pipeline (recruiting against trained staff alone
            # overshoots, because trainees take CARE_TRAIN_DAYS to
            # graduate while new cohorts keep being recruited
            # against the same deficit)
            deficit = int(target - home.trained_carers) - len(home.trainees)
            if deficit > 0:
                home.trainees.extend([self.day + CARE_TRAIN_DAYS] * deficit)
            self._care_budget(home, home.residents, home.trained_carers)

    def care_health_factor(self, town: str) -> float:
        """Layer health-demand index: 1 - 0.05 x coverage (never a
        write into health outbreaks)."""
        home = self.care_homes.get(town)
        if home is None:
            return 1.0
        pop = self._place_population(town)
        demand = self._elderly(town) * CARE_NEED_ELDERLY + pop * CARE_NEED_POP
        coverage = home.residents / demand if demand > 0 else 0.0
        return 1.0 - 0.05 * coverage

    # -- food ---------------------------------------------------------
    def _step_food(self) -> None:
        """Derived view (D8 step 11a): copy the food layer's
        previous-day published state (cw.food_derived) into the
        FoodTown entries.  The food layer steps AFTER this world
        each day, so the view lags reality by one day (publish
        pattern, same as the transport leg).  Without a food layer
        there is no published state: entries are created empty
        and left untouched -- no conjured inflow, no consumption,
        no stock.  A standalone MissingGapsWorld therefore reports
        food stock 0.0 and says so in its totals, rather than
        manufacturing food.  The old food_health_multiplier method
        is DELETED: the hunger -> outbreak concept is wired
        directly (food layer publishes cw.food_hunger_share_prev,
        health reads it), and a method no caller could reach
        (health is deeper in the chain than this world) does not
        survive as a dead ledger."""
        con = self._find_obj("ConstructionWorld")
        published = getattr(con, "food_derived", None) if con is not None else None
        if published is None:
            published = getattr(self.cw, "food_derived", None)
        for town in self.places():
            pop = self._place_population(town)
            if pop <= 0:
                continue
            if town not in self.food:
                self.food[town] = FoodTown(town=town, stock=0.0)
            ft = self.food[town]
            if published is not None and town in published:
                d = published[town]
                ft.stock = float(d["stock"])
                ft.consumption_cum = float(d["consumption_cum"])
                ft.unmet_cum = float(d["unmet_cum"])
                ft.hunger_days = int(d["hunger_days"])
                ft.hungry_cum = float(d["hungry_cum"])
                ft.hungry_today = float(d["hungry_today"])
                ft.labour_lost_cum = float(d["labour_lost_cum"])
                ft.labour_lost_today = float(d["labour_lost_today"])
                if float(d["unmet_cum"]) > 0 and ft.hunger_days == 1:
                    self._event_once(f"hunger_{town}",
                                     f"Day {self.day}: first hunger day in {town}")

    # -- case register --------------------------------------------------
    def _register_counts_rebuild(self) -> None:
        """Recompute stage/end-to-end counters from a full scan.

        Used once for worlds unpickled from pre-counter
        checkpoints (where _register_stage_counts does not exist)
        and by tests as the independent full-scan cross-check.
        The step path never calls this after the first sync:
        _step_register maintains the counters incrementally.
        """
        counts: Dict[str, int] = {}
        e2e = 0
        for c in self.register.values():
            counts[c.stage] = counts.get(c.stage, 0) + 1
            if c.end_to_end:
                e2e += 1
        self._register_stage_counts = counts
        self.register_end_to_end = e2e

    def _register_counts_sync(self) -> None:
        if getattr(self, "_register_stage_counts", None) is None:
            self._register_counts_rebuild()

    def register_stage_count(self, stage: str) -> int:
        """O(1) stage count, maintained during _step_register."""
        self._register_counts_sync()
        return int(self._register_stage_counts.get(stage, 0))

    def _step_register(self) -> None:
        sec = self._find_obj("SecurityForcesWorld")
        courts = self._find_obj("JusticeWorld")
        if sec is None or courts is None:
            return
        self._register_counts_sync()
        linked = set()
        # ARCHIVAL HOOK (required by world_sim/security_forces.py
        # and world_sim/courts.py forward archival): the register
        # starts from its previous entries instead of rebuilding
        # from scratch, because archived cases/disputes have left
        # the live lists.  This is exact, not approximate:
        # archived records are terminal/final (closed security
        # cases, decided disputes that can no longer change
        # stage), so a stale copy equals the record's final
        # state, and live records overwrite their copy below
        # each day.  Archived backbone ids are added to `linked`
        # so a live courts dispute whose security case was
        # archived is still not double-entered as courts-only.
        reg: Dict[str, RegisterCase] = dict(self.register)
        # Tier A item 2: maintain the stage/end-to-end counters
        # during this rebuild pass. Each assignment subtracts the
        # entry it replaces (carried-over copy, or an earlier
        # assignment in this same pass) and adds the new one, so
        # untouched entries — including frozen archived entries —
        # keep their counts exactly, and a stage-changing
        # overwrite moves one count between stages. Integer
        # arithmetic only; no scan of reg is done here.
        counts = self._register_stage_counts

        def _apply(case_id: str, new: RegisterCase) -> None:
            old = reg.get(case_id)
            if old is not None:
                counts[old.stage] = counts.get(old.stage, 0) - 1
                if old.end_to_end:
                    self.register_end_to_end -= 1
            reg[case_id] = new
            counts[new.stage] = counts.get(new.stage, 0) + 1
            if new.end_to_end:
                self.register_end_to_end += 1

        linked.update(getattr(sec, "_archived_backbone_dispute_ids", set()))
        for case in sec.cases.values():
            stage = case.stage
            if stage in ("closed", "acquitted", "dismissed"):
                reg_stage = "closed"
            elif stage == "prison":
                reg_stage = "prison"
            elif stage == "court":
                reg_stage = "court"
            else:
                reg_stage = "investigation"
            e2e = bool(case.sentence_days and case.sentence_days > 0
                       and case.release_day is not None and case.release_day <= self.day
                       and reg_stage == "closed")
            _apply(case.case_id, RegisterCase(
                case_id=case.case_id, town=case.town,
                origin="backbone_dispute" if case.source == "backbone_dispute" else "patrol",
                stage=reg_stage, outcome=case.outcome or "pending",
                filed_day=case.filed_day, end_to_end=e2e))
            if case.backbone_dispute_id:
                linked.add(case.backbone_dispute_id)
            if e2e and self._first_e2e_day is None:
                self._first_e2e_day = self.day
                self._event_once("e2e_case",
                                 f"Day {self.day}: first case tracked end-to-end "
                                 f"(investigation -> court -> prison -> released): {case.case_id}")
        for dispute in courts.disputes:
            if dispute.entity_id in linked:
                continue
            stage = "closed" if dispute.status == "decided" else "court"
            _apply(dispute.entity_id, RegisterCase(
                case_id=dispute.entity_id, town=dispute.town,
                origin="courts_only", stage=stage,
                outcome=dispute.outcome or "pending", filed_day=dispute.filed_day))
        self.register = reg
        # register_end_to_end and _register_stage_counts were
        # maintained incrementally above; no full scan here.

    def register_prison_count(self) -> int:
        return self.register_stage_count("prison")

    def security_prison_count(self) -> int:
        sec = self._find_obj("SecurityForcesWorld")
        if sec is None:
            return 0
        return int(sum(p.admissions - p.releases for p in sec.prisons.values()))

    # -- income welfare -------------------------------------------------
    def _step_income_welfare(self) -> None:
        econ = self._find_obj("EconomyWorld")
        saf = self._find_obj("SafetyNetWorld")
        if econ is None or saf is None:
            return
        bands = getattr(econ, "band_workers", {}) or {}
        employed = getattr(econ, "employed_by_town", {}) or {}
        for town in self.places():
            unskilled = float(bands.get((town, "unskilled"), 0.0))
            emp = float(employed.get(town, 0.0)) or sum(
                float(v) for (t, _b), v in bands.items() if t == town)
            income_recipients = WELFARE_TAKEUP * unskilled
            fund = saf.welfare_funds.get(town)
            proxy = 0.0
            if fund is not None:
                proxy = float((fund.recipients_by_town or {}).get(town, 0.0))
            # Expected overlap under independence: the fraction of
            # income-eligible households that also fall in the proxy
            # pool is the proxy pool's share of the town's
            # population. (Scaling the proxy count by the unskilled
            # share of employment made the overlap larger than the
            # whole income pool whenever the proxy pool was large,
            # and paid income welfare to nobody for most of the run.)
            pop0 = self._place_population(town)
            overlap = income_recipients * (proxy / pop0) if pop0 > 0 else 0.0
            income_paid = max(0.0, income_recipients - overlap)
            pop = self._place_population(town)
            rec = self.income_funds.setdefault(
                town, {"seed": WELFARE_SEED, "balance": WELFARE_SEED,
                       "allocations": 0.0, "payments": 0.0, "shortfall_days": 0,
                       "recipients": 0.0, "proxy": 0.0, "overlap": 0.0,
                       "income_recipients": 0.0, "distinct": 0.0})
            allocation = WELFARE_ALLOCATION_BASE + WELFARE_ALLOCATION_PER_RESIDENT * pop
            desired = income_paid * WELFARE_RATE
            available = rec["balance"] + allocation
            factor = 1.0 if desired <= 0 else min(1.0, available / desired)
            paid = desired * factor
            if factor < 1.0:
                rec["shortfall_days"] += 1
            rec["balance"] = available - paid
            rec["allocations"] += allocation
            rec["payments"] += paid
            rec["recipients"] = income_paid
            rec["proxy"] = proxy
            rec["overlap"] = overlap
            rec["income_recipients"] = income_recipients
            rec["distinct"] = proxy + income_paid

    # -- fire pricing ---------------------------------------------------
    def _holders(self, town: str) -> int:
        fam = self._find_obj("FamiliesWorld")
        svc = self._find_obj("ServicesWorld")
        count = 0
        if fam is not None:
            for f in getattr(fam, "families", {}).values():
                t = getattr(f, "town", None) or getattr(f, "home_town", None) or getattr(f, "location", None)
                if t == town:
                    count += 1
        if svc is not None:
            count += sum(1 for b in svc.businesses
                         if b.town == town and b.status == "operating")
        return max(1, count)

    def _fire_window_for(self, town: str, records: List, day: int) -> Tuple[int, float]:
        """(count, damage total) for `records` with day > day - FIRE_WINDOW.

        Pure engineering: this is exactly the window the old code
        computed with `[r for r in records if r.day > self.day -
        FIRE_WINDOW]` and `sum(r.damage for r in window)`, but kept
        incrementally in a per-town deque instead of rescanning the
        town's whole record list every day. Appends are accepted
        only while days stay non-decreasing and at or above the
        greatest day consumed so far (front-pruning stays valid);
        anything else — missing state, a shrunk record list, or
        non-monotonic days — rebuilds the deque from the town's
        record list, filtered by the window and sorted by day.
        """
        threshold = day - FIRE_WINDOW
        dq = self._fire_window.get(town)
        seen = self._fire_window_seen.get(town)
        total = self._fire_window_total.get(town, 0.0)
        last_day = self._fire_window_last_day.get(town)
        rebuild = dq is None or seen is None or seen > len(records)
        new: List = []
        if not rebuild:
            new = records[seen:]
            if last_day is not None and any(r.day < last_day for r in new):
                rebuild = True
            elif any(new[i].day < new[i - 1].day for i in range(1, len(new))):
                rebuild = True
        if rebuild:
            windowed = sorted((r for r in records if r.day > threshold),
                              key=lambda r: r.day)
            dq = deque((r.day, r.damage) for r in windowed)
            total = 0.0
            for _, dmg in dq:
                total += dmg
            seen = len(records)
            if records:
                last_day = max(r.day for r in records)
            else:
                last_day = None
        else:
            for r in new:
                dq.append((r.day, r.damage))
                total += r.damage
            seen = len(records)
            if new:
                last_day = new[-1].day
        while dq and dq[0][0] <= threshold:
            total -= dq.popleft()[1]
        self._fire_window[town] = dq
        self._fire_window_total[town] = total
        self._fire_window_seen[town] = seen
        if last_day is None:
            self._fire_window_last_day.pop(town, None)
        else:
            self._fire_window_last_day[town] = last_day
        return len(dq), total

    def _step_fire(self) -> None:
        emerg = self._find_obj("EmergencyWorld")
        if emerg is None:
            return
        # Worlds unpickled from a pre-deque checkpoint lack the
        # incremental state; rebuild it from scratch on first use
        # rather than failing (the per-town fallback below would
        # rebuild each window anyway, but the grouping watermark
        # must exist before it can be consumed).
        if not hasattr(self, "_fire_records_by_town"):
            self._fire_records_by_town = {}
            self._fire_history_seen = 0
            self._fire_window = {}
            self._fire_window_total = {}
            self._fire_window_seen = {}
            self._fire_window_last_day = {}
        history = getattr(emerg, "fire_history", []) or []
        # Incremental by-town grouping: only records appended since
        # the last _step_fire call are new. The history is
        # append-only by construction (emergency.py never prunes
        # it); if it ever shrank, the whole incremental state is
        # discarded and rebuilt from the full history.
        if self._fire_history_seen > len(history):
            self._fire_records_by_town = {}
            self._fire_history_seen = 0
            self._fire_window = {}
            self._fire_window_total = {}
            self._fire_window_seen = {}
            self._fire_window_last_day = {}
        by_town = self._fire_records_by_town
        for rec in history[self._fire_history_seen:]:
            by_town.setdefault(rec.town, []).append(rec)
        self._fire_history_seen = len(history)
        # STALENESS PRUNE (ranks 1-2 settlement lifecycle):
        # a settlement that closed or merged away is no longer
        # a place, so its frozen fire pricing would otherwise
        # fail validation's recomputation (the window slides
        # but the stored premium never updates).  Pruning the
        # entry for a place that no longer exists is forward
        # archival, not rollback: the pricing history is not
        # restored, the dead place simply stops being priced.
        # Backbone towns never leave places(), so this only
        # ever prunes closed settlements.
        current_places = set(self.places())
        for town in list(self.fire_pricing):
            if town not in current_places:
                del self.fire_pricing[town]
        for town in current_places:
            records = by_town.get(town, [])
            count, window_total = self._fire_window_for(town, records, self.day)
            _holders_now = self._holders(town)
            spec = fire_price(count, window_total, _holders_now)
            if spec is not None:
                # Grid C+D fix (register 6269 bar 3): record the
                # priced state. Layers after MissingGaps in the
                # stack form/close holder businesses later the
                # same day, so validate() recomputing with live
                # holders races the stored premium (Wenland
                # day 30/35: holders 3->4, 4->5 after pricing).
                # As-of derivation from formed_day cannot see a
                # same-day closure (no closed_day record), so
                # the priced day + holders ride in the spec;
                # validate recomputes the window as-of priced
                # day from fire_history, never live state.
                spec["priced_day"] = float(self.day)
                spec["holders"] = float(_holders_now)
            prev_count = self._prev_fire_by_town.get(town, 0)
            new_records = records[prev_count:]
            self._prev_fire_by_town[town] = len(records)
            if spec is not None:
                self.fire_pricing[town] = spec
                if town not in self.fire_policies:
                    self.fire_policies[town] = max(1, self._holders(town) // FIRE_TAKEUP_DIVISOR)
                    self.fire_funds[town] = FIRE_SEED
                    self.fire_premiums_cum[town] = 0.0
                    self.fire_claims_cum[town] = 0.0
                    self.fire_claims_paid_cum[town] = 0.0
                    self.fire_shortfall_days[town] = 0
                    self._event_once(f"fire_priced_{town}",
                                     f"Day {self.day}: fire priced in {town} "
                                     f"(premium ${spec['premium_day']:.2f}/day, "
                                     f"coverage ${spec['coverage']:.2f}, "
                                     f"deductible ${spec['deductible']:.2f})")
                premiums = self.fire_policies[town] * spec["premium_day"]
                self.fire_funds[town] += premiums
                self.fire_premiums_cum[town] += premiums
                for rec in new_records:
                    claim = max(0.0, min(spec["coverage"], rec.damage) - spec["deductible"])
                    self.fire_claims_cum[town] += claim
                    paid = min(claim, self.fire_funds[town])
                    if paid < claim:
                        self.fire_shortfall_days[town] += 1
                    self.fire_funds[town] -= paid
                    self.fire_claims_paid_cum[town] += paid
            else:
                # unpriced: no policies, no claims (insurance rule)
                self.fire_pricing.pop(town, None)

    # -- step / totals / validate ---------------------------------------
    def step(self) -> None:
        self.base.step()
        self.day += 1
        self._step_care()
        self._step_food()
        self._step_register()
        self._step_income_welfare()
        self._step_fire()

    def totals(self) -> Dict[str, float]:
        t: Dict[str, float] = {}
        t["care_homes"] = float(sum(1 for h in self.care_homes.values() if not h.closed))
        t["care_capacity"] = float(sum(h.capacity for h in self.care_homes.values() if not h.closed))
        t["care_residents"] = float(sum(h.residents for h in self.care_homes.values() if not h.closed))
        t["care_carers"] = float(sum(h.trained_carers for h in self.care_homes.values() if not h.closed))
        t["care_cash"] = float(sum(h.cash for h in self.care_homes.values()))
        t["care_allocations"] = float(sum(h.allocations_total for h in self.care_homes.values()))
        t["care_wages"] = float(sum(h.wages_total for h in self.care_homes.values()))
        t["care_supplies"] = float(sum(h.supplies_total for h in self.care_homes.values()))
        t["food_stock"] = float(sum(f.stock for f in self.food.values()))
        # No food_inflow total: the conjured inflow is deleted, not
        # zeroed.  Without a food layer these FoodTown entries are
        # an empty derived view (stock 0.0, no consumption).
        t["food_consumption"] = float(sum(f.consumption_cum for f in self.food.values()))
        t["food_unmet"] = float(sum(f.unmet_cum for f in self.food.values()))
        t["food_hunger_days"] = float(sum(f.hunger_days for f in self.food.values()))
        t["food_hungry_cum"] = float(sum(f.hungry_cum for f in self.food.values()))
        t["food_labour_lost"] = float(sum(f.labour_lost_cum for f in self.food.values()))
        sec = self._find_obj("SecurityForcesWorld")
        courts = self._find_obj("JusticeWorld")
        # Generated totals (live + archived) so the register
        # identity holds after archival; see _step_register.
        t["security_cases"] = float(getattr(sec, "cases_total", len(sec.cases)) if sec is not None else 0.0)
        t["courts_disputes"] = float(getattr(courts, "disputes_total", len(courts.disputes)) if courts is not None else 0.0)
        t["register_cases"] = float(len(self.register))
        t["register_duplicate_eliminated"] = t["security_cases"] + t["courts_disputes"] - t["register_cases"]
        t["register_prison"] = float(self.register_prison_count())
        t["security_prison"] = float(self.security_prison_count())
        t["register_end_to_end"] = float(self.register_end_to_end)
        t["register_investigation"] = float(self.register_stage_count("investigation"))
        t["register_court"] = float(self.register_stage_count("court"))
        t["register_closed"] = float(self.register_stage_count("closed"))
        t["income_recipients"] = float(sum(r["recipients"] for r in self.income_funds.values()))
        t["income_payments"] = float(sum(r["payments"] for r in self.income_funds.values()))
        t["income_balance"] = float(sum(r["balance"] for r in self.income_funds.values()))
        t["income_proxy"] = float(sum(r["proxy"] for r in self.income_funds.values()))
        t["income_overlap"] = float(sum(r["overlap"] for r in self.income_funds.values()))
        t["income_distinct"] = float(sum(r["distinct"] for r in self.income_funds.values()))
        t["fire_policies"] = float(sum(self.fire_policies.values()))
        t["fire_premiums"] = float(sum(self.fire_premiums_cum.values()))
        t["fire_claims"] = float(sum(self.fire_claims_cum.values()))
        t["fire_claims_paid"] = float(sum(self.fire_claims_paid_cum.values()))
        t["fire_funds"] = float(sum(self.fire_funds.values()))
        t["fire_shortfall_days"] = float(sum(self.fire_shortfall_days.values()))
        emerg = self._find_obj("EmergencyWorld")
        t["fire_history_records"] = float(len(getattr(emerg, "fire_history", []) or [])) if emerg is not None else 0.0
        t["fire_damage"] = float(getattr(emerg, "fire_damage_total", 0.0)) if emerg is not None else 0.0
        return t

    def validate(self):
        checks: List[str] = []
        gaps: List[str] = []
        # care cash identity
        for town, h in self.care_homes.items():
            expect = CARE_SEED + h.allocations_total - h.wages_total - h.supplies_total
            # seed is per home at formation; cash starts at CARE_SEED
            if abs(h.cash - expect) > 0.01:
                gaps.append(f"care cash identity failed in {town}: {h.cash} vs {expect}")
        checks.append(f"care homes: {sum(1 for h in self.care_homes.values() if not h.closed)} operating, "
                      f"residents {sum(h.residents for h in self.care_homes.values() if not h.closed):.1f}, "
                      f"carers {sum(h.trained_carers for h in self.care_homes.values() if not h.closed):.1f}")
        # food stock non-negative (derived view; the food layer
        # validates its own stock/flow identities)
        for town, f in self.food.items():
            if f.stock < -0.01:
                gaps.append(f"food stock negative in {town}: {f.stock}")
        checks.append(f"food: stock {sum(f.stock for f in self.food.values()):.1f}, "
                      f"hunger days {sum(f.hunger_days for f in self.food.values())}, "
                      f"unmet {sum(f.unmet_cum for f in self.food.values()):.1f}")
        # register deduplication
        tot = self.totals()
        if abs(tot["register_cases"] - (tot["security_cases"] + tot["courts_disputes"]
                                        - tot["register_duplicate_eliminated"])) > 0.01:
            gaps.append("register deduplication identity failed")
        if tot["register_prison"] != tot["security_prison"]:
            gaps.append(f"prison count mismatch: register {tot['register_prison']} vs security {tot['security_prison']}")
        checks.append(f"register: {tot['register_cases']:.0f} cases "
                      f"(security {tot['security_cases']:.0f} + courts {tot['courts_disputes']:.0f} "
                      f"- duplicate {tot['register_duplicate_eliminated']:.0f}), "
                      f"prison {tot['register_prison']:.0f} = security {tot['security_prison']:.0f}, "
                      f"end-to-end {tot['register_end_to_end']:.0f}")
        # income distinct identity
        for town, r in self.income_funds.items():
            if abs(r["distinct"] - (r["proxy"] + r["recipients"])) > 0.01:
                gaps.append(f"income distinct identity failed in {town}")
            if r["balance"] < -0.01:
                gaps.append(f"income fund negative in {town}")
        checks.append(f"income welfare: recipients {tot['income_recipients']:.1f}, "
                      f"proxy {tot['income_proxy']:.1f}, overlap {tot['income_overlap']:.1f}, "
                      f"distinct {tot['income_distinct']:.1f}, payments ${tot['income_payments']:,.2f}")
        # fire pricing recomputation
        emerg = self._find_obj("EmergencyWorld")
        if emerg is not None:
            for town, spec in self.fire_pricing.items():
                # As-of priced state (6269 bar 3): window and
                # holders as priced, not live. Legacy specs
                # without the keys (pre-fix checkpoint, manual
                # fixture) fall back to the live recomputation.
                _priced_day = spec.get("priced_day")
                if _priced_day is None:
                    _asof_day = self.day
                    _asof_holders = self._holders(town)
                else:
                    _asof_day = int(_priced_day)
                    _asof_holders = int(spec.get("holders", 0)) \
                        or self._holders(town)
                window = [r for r in getattr(emerg, "fire_history", [])
                          if r.town == town
                          and _asof_day - FIRE_WINDOW < r.day <= _asof_day]
                recomputed = fire_price(len(window), sum(r.damage for r in window), _asof_holders)
                if recomputed is None or abs(recomputed["premium_day"] - spec["premium_day"]) > 0.01:
                    gaps.append(f"fire pricing recomputation failed in {town}")
        checks.append(f"fire pricing: policies {tot['fire_policies']:.0f}, premiums "
                      f"${tot['fire_premiums']:,.2f}, claims ${tot['fire_claims']:,.2f} "
                      f"(paid ${tot['fire_claims_paid']:,.2f}), funds ${tot['fire_funds']:,.2f}")
        return (len(gaps) == 0, checks, gaps)

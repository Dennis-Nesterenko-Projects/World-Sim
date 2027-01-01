"""Social safety net for World-Sim, on top of the education backbone.

WRAP, PLUS A DOCUMENTED ACCOUNTING BOUNDARY
---------------------------------------------
This layer WRAPS ``world_sim/education.py`` (and, through it, the
health / emergency / wiring / vehicle / security-forces /
god-mode / central-bank / demographics / reporting /
corruption / expansion / media / transport / property /
insurance / housing / families / companies / courts /
unified backbone).  It follows the school/hospital pattern:
institutions around a service, with a reconciled fund —
but it does NOT rewrite backbone ledgers.

WHAT WAS MISSING, AND WHAT THIS ADDS
--------------------------------------
Before this layer, the first entry had retirement (demographics:
older_working ages into the elderly cohort and stops
supplying labour) but no pension, and displaced workers
(unified backbone: workers displaced when an operation
closes, kept as a displaced ledger, never deleted) but no
unemployment benefit, and no welfare support at all.
Retirees simply vanished from the labour supply, and
displaced workers simply waited to be rehired.

This layer adds, per town (backbone towns plus operating
expansion settlements where the underlying cohort exists):

* PENSIONS — funded at COUNTRY level (a national pension,
  the level that already runs the country government).
  Eligibility is the demographics elderly cohort (ages
  65+, read-only, never subtracted).  Rate: $1.00/day,
  which is 50% of the backbone flat wage ($2/day for all
  workers) — a wage-linked rate, not a free number: the
  flat wage is the only wage the backbone has, so a
  replacement rate against it is the honest rate to use.
  Contributions: $0.35 per unit of demographics labour
  supply per day, a layer levy (see accounting boundary).
* UNEMPLOYMENT — funded at STATE level (the state,
  the level between town and country).  New claimants
  each day are the INCREASE in the backbone displaced
  population in that town (cw.displaced sizes by
  location, read-only).  Rate: $0.80/day (40% of the $2
  flat wage).  Duration: 30 days; on expiry a claimant
  leaves the claimant stock and enters the long-term
  pool (see welfare).  Contributions: $0.10 per unit of
  labour supply per day.
* WELFARE — funded at TOWN level (one fund per town, so
  a town's welfare cannot be paid from another town's
  allocation).  Eligibility is a COVERAGE GAP, not an
  income line: a household qualifies if it has an
  unplaced child (education layer: unplaced_today, the
  children above school capacity) or if its unemployment
  claim has expired (the long-term pool).  Unplaced
  children are converted to households at 2 children per
  household, a documented proxy, never a named household.
  Rate: $0.50/day per recipient household.  Funding: a
  town government allocation of $50 + $0.04 per resident
  per day.  The long-term pool decays 5% per day
  (rehired / left, a documented exit rate, not a claim
  about a named worker).

BINDING EFFECTS — WHAT ACTUALLY CHANGES
----------------------------------------
1. Duration binds: an unemployment claim pays for at
   most 30 days, then stops and becomes welfare-eligible.
   Claimant accounting is exact: active + expired ==
   claimants ever, every day.
2. Fund shortfall binds: if a fund's balance plus that
   day's contributions/allocations cannot cover that
   day's desired payments, payments are scaled down
   proportionally (shortfall factor < 1, shortfall day
   counted) and the fund ends the day at $0.  No benefit
   is ever paid from an empty fund.
3. Benefit income is a layer ledger: total benefit
   income paid, and support per recipient ($/day
   actually paid after any scaling), are reported as
   the layer's household-support outcome.  It is NOT
   credited to backbone family books (that would break
   family book reconciliation, as earlier layers found
   with deposit insurance and hospital cash) and NOT
   deducted from backbone wages or treasuries.

ACCOUNTING BOUNDARY (read this before claiming more)
-----------------------------------------------------
Fund balances, contributions, payments, claimants, and
recipients are THIS layer's ledgers, seeded as
documented primitives (like the school/hospital seeds).
They are never added to a backbone total, and backbone
ledgers are never mutated: the elderly cohort is READ,
never written; displaced groups are READ, never written
or rehired by this layer; unplaced children are READ,
never written.  Staff: this layer has no staff of its
own (funds are administered through the existing
government layer, not a new workforce) — that is a
documented simplification, not an omission to fill
silently later.

No real LLM call, no voting, no god-mode interventions
in this run, no rollback, no second country (the first entry
only).  Pensioners, claimants, and recipients are
aggregate counts by town only; no named individual
claimant is modelled.  Determinism: hashlib.md5, never
Python hash(), for every threshold and timing.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from world_sim.education import EducationWorld
from world_sim.services import TOWNS, TOWN_POPULATION

PENSION_RATE = 1.00        # 50% of the $2 flat backbone wage
PENSION_CONTRIBUTION = 0.35  # per unit of labour supply per day
PENSION_SEED = 20000.0     # country fund seed, documented primitive
UNEMPLOYMENT_RATE = 0.80   # 40% of the $2 flat backbone wage
UNEMPLOYMENT_CONTRIBUTION = 0.10  # per unit of labour supply per day
UNEMPLOYMENT_SEED = 10000.0  # state fund seed, documented primitive
UNEMPLOYMENT_DURATION = 30  # days, then expiry to the long-term pool
WELFARE_RATE = 0.50        # per recipient household per day
WELFARE_BASE_ALLOCATION = 50.0
WELFARE_PER_CAPITA_ALLOCATION = 0.04
WELFARE_SEED = 5000.0      # per-town fund seed, documented primitive
CHILDREN_PER_HOUSEHOLD = 2.0
LONG_TERM_DECAY = 0.05     # per day exit from the long-term pool






@dataclass
class Fund:
    """One reconciled benefit fund (never merged with another)."""
    kind: str
    level: str
    town: Optional[str] = None  # None = single country/state fund
    seed: float = 0.0
    balance: float = 0.0
    contributions_total: float = 0.0
    allocations_total: float = 0.0
    payments_total: float = 0.0
    shortfall_days: int = 0
    scaled_days: int = 0
    last_factor: float = 1.0
    # per-town breakdowns (for the single country/state funds)
    contrib_by_town: Dict[str, float] = field(default_factory=dict)
    payments_by_town: Dict[str, float] = field(default_factory=dict)
    recipients_by_town: Dict[str, float] = field(default_factory=dict)

    def cash_identity_ok(self, tol: float = 1.0) -> bool:
        expected = (self.seed + self.contributions_total
                    + self.allocations_total - self.payments_total)
        return abs(self.balance - expected) <= tol

    def settle(self, desired: float, contribution: float = 0.0,
               allocation: float = 0.0) -> float:
        """Pay up to ``desired`` from balance + today's inflow.

        Returns the amount actually paid.  If inflow plus
        balance cannot cover the desired payment, the
        payment is scaled down proportionally and the fund
        ends the day at $0.  This is the binding shortfall
        rule: a benefit is never paid from an empty fund.
        """
        available = self.balance + contribution + allocation
        self.contributions_total += contribution
        self.allocations_total += allocation
        if desired <= 0:
            self.balance = available
            self.last_factor = 1.0
            return 0.0
        if available >= desired:
            self.balance = available - desired
            self.payments_total += desired
            self.last_factor = 1.0
            return desired
        factor = available / desired if desired > 0 else 0.0
        self.balance = 0.0
        self.payments_total += available
        self.last_factor = factor
        self.shortfall_days += 1
        if factor < 1.0:
            self.scaled_days += 1
        return available


@dataclass
class ClaimCohort:
    town: str
    entered_day: int
    count: float


class SafetyNetWorld:
    """EducationWorld + pensions, unemployment, welfare.

    Backbone ledgers are never mutated.
    """

    def __init__(self, seed: int = 20261024, countries=None):
        self.seed = seed
        self.day = 0
        self.base = EducationWorld(seed=seed, countries=countries)
        self.cw = self.base.cw
        self.exp = self.base.exp
        self.demo = self.base.demo
        self.events: List[str] = []
        self._first_events: set = set()
        self.pension_fund = Fund(kind="pension", level="country",
                                 seed=PENSION_SEED, balance=PENSION_SEED)
        self.unemployment_fund = Fund(kind="unemployment", level="state",
                                      seed=UNEMPLOYMENT_SEED,
                                      balance=UNEMPLOYMENT_SEED)
        self.welfare_funds: Dict[str, Fund] = {}
        self.claims: List[ClaimCohort] = []
        # Tier A item 10 (safety-net totals): active claimant
        # count per town, maintained at the only two mutating
        # paths (add_claimants +=, _expire_claims -=), so the
        # per-town active computation is O(1) instead of
        # O(towns x claims) per day.  Worlds unpickled from
        # pre-index checkpoints lack this attribute;
        # _sync_active() rebuilds it from self.claims on
        # first use.  validate() deliberately keeps its own
        # live full-scan identity check (active + expired ==
        # ever) as an independent cross-check — it is NOT
        # replaced by this index.
        self._active_by_town: Dict[str, float] = {}
        self.claimants_cum: Dict[str, float] = {}
        self.expired_cum: Dict[str, float] = {}
        self.rehired_cum: Dict[str, float] = {}
        self.long_term: Dict[str, float] = {}
        self._displaced_prev: Dict[str, float] = {}
        self._first_pension_day: Optional[int] = None
        self._first_claim_day: Optional[int] = None
        self._first_welfare_day: Optional[int] = None
        self._pensioners_today: Dict[str, float] = {}
        self._claimants_today: Dict[str, float] = {}
        self._welfare_today: Dict[str, float] = {}
        self._welfare_desired_today: Dict[str, float] = {}
        # Household-cash reroute destination (SETT item 13, Q5
        # ruling register 5741-5749): when set, each fund payment
        # is credited to the town's recipient families directly
        # (equal split per town/day/kind), or to the level-matched
        # treasury where the town has no families, or retained in
        # the fund where no treasury exists. The sink reports the
        # destination BEFORE Fund.settle is called; settle takes
        # desired for family/treasury, 0 for retain. None keeps
        # today's destination (paid amount forwarded nowhere).
        # Rate, rule, and fund accounting are unchanged.
        self.household_cash_sink = None
        self._counter = 0

    def _event_once(self, key: str, text: str) -> None:
        if key not in self._first_events:
            self._first_events.add(key)
            self.events.append(text)

    # -- places / read-only backbone reads ---------------------------
    def places(self) -> List[str]:
        return self.base.places()

    def _place_population(self, town: str) -> float:
        return self.base._place_population(town)

    def _elderly(self, town: str) -> float:
        try:
            if town in TOWN_POPULATION:
                return float(self.demo.cohorts[town].counts.get("elderly", 0.0))
            sc = getattr(self.demo, "settlement_cohorts", {}) or {}
            if town in sc:
                return float(sc[town].counts.get("elderly", 0.0))
        except Exception:
            pass
        return float(self._place_population(town) * 0.14)

    def _labour_cap(self, town: str) -> float:
        return self.base._labour_cap(town)

    def _displaced_by_town(self) -> Dict[str, float]:
        out: Dict[str, float] = {}
        try:
            for group in self.cw.displaced:
                town = getattr(group, "location", "")
                if town:
                    out[town] = out.get(town, 0.0) + float(getattr(group, "size", 0.0))
        except Exception:
            pass
        return out

    def _unplaced_by_town(self) -> Dict[str, float]:
        out: Dict[str, float] = {}
        for school in self.base.schools.values():
            out[school.town] = out.get(school.town, 0.0) + float(school.unplaced_today)
        return out

    # -- pensions -------------------------------------------------------
    def _pensions(self) -> None:
        fund = self.pension_fund
        for town in self.places():
            pensioners = self._elderly(town)
            self._pensioners_today[town] = pensioners
            desired = pensioners * PENSION_RATE
            contribution = self._labour_cap(town) * PENSION_CONTRIBUTION
            debitor = getattr(self, "treasury_debitor", None)
            if debitor is not None:
                debitor.debit(self.day, "pension", town, contribution)
            fund_before = float(fund.balance)
            _sink = getattr(self, "household_cash_sink", None)
            _dest = (_sink.fund_destination(town, "pension")
                     if _sink is not None else None)
            paid = fund.settle(
                desired if _dest not in ("retain", "payable") else 0.0,
                contribution=contribution)
            fund.contrib_by_town[town] = fund.contrib_by_town.get(town, 0.0) + contribution
            fund.payments_by_town[town] = fund.payments_by_town.get(town, 0.0) + paid
            fund.recipients_by_town[town] = pensioners
            if _sink is not None:
                _sink.apply_fund_payment(
                    self.day, town, "pension", desired, paid,
                    pensioners, fund_before, float(fund.balance),
                    contribution)
            if paid > 0 and self._first_pension_day is None:
                self._first_pension_day = self.day
                self._event_once("first_pension",
                                 f"Day {self.day}: first pension payments "
                                 f"in {town} ({pensioners:.0f} pensioners)")

    # -- unemployment ----------------------------------------------------
    def _sync_active(self) -> Dict[str, float]:
        """Active-claimant index, rebuilt once from self.claims
        for pre-index checkpoints (getattr fallback).  The
        claims list is the only writer besides add_claimants /
        _expire_claims, so the maintained totals stay exact
        after the rebuild."""
        active = getattr(self, "_active_by_town", None)
        if active is None:
            active = {}
            for c in self.claims:
                active[c.town] = active.get(c.town, 0.0) + c.count
            self._active_by_town = active
        return active

    def add_claimants(self, town: str, count: float) -> None:
        """Register new claimants (used by step() and by tests)."""
        if count <= 0:
            return
        self.claims.append(ClaimCohort(town=town, entered_day=self.day,
                                      count=float(count)))
        self.claimants_cum[town] = self.claimants_cum.get(town, 0.0) + float(count)
        active = self._sync_active()
        active[town] = active.get(town, 0.0) + float(count)
        if self._first_claim_day is None:
            self._first_claim_day = self.day
            self._event_once("first_claim",
                             f"Day {self.day}: first unemployment claimants "
                             f"in {town} ({count:.0f})")

    def _expire_claims(self) -> None:
        # Tier A item 10: filter in list order instead of
        # list.remove() per expired cohort (a value scan per
        # removal, and dataclass equality means remove() takes
        # the first EQUAL cohort, not necessarily this one —
        # identical in counts, but the filter is exact in
        # both counts and order).  Expiry is purely
        # day-based, so list order is already entered_day
        # order for step-added cohorts; no deque reordering
        # is assumed or needed.
        active = self._sync_active()
        kept: List[ClaimCohort] = []
        for cohort in self.claims:
            if self.day - cohort.entered_day >= UNEMPLOYMENT_DURATION:
                active[cohort.town] = active.get(cohort.town, 0.0) - cohort.count
                self.expired_cum[cohort.town] = self.expired_cum.get(cohort.town, 0.0) + cohort.count
                self.long_term[cohort.town] = self.long_term.get(cohort.town, 0.0) + cohort.count
            else:
                kept.append(cohort)
        self.claims = kept

    def _unemployment(self) -> None:
        displaced = self._displaced_by_town()
        for town in self.places():
            now = displaced.get(town, 0.0)
            prev = self._displaced_prev.get(town, 0.0)
            new = max(0.0, now - prev)
            self._displaced_prev[town] = now
            if new > 0:
                self.add_claimants(town, new)
        self._expire_claims()
        fund = self.unemployment_fund
        for town in self.places():
            # Tier A item 10: maintained total, not a rescan.
            # _expire_claims() just synced it; the sum below
            # would be identical, and validate() still checks
            # that identity with a live scan.  One type
            # fidelity note: sum() over an empty claims list
            # returns int 0, while a maintained float total
            # that has decayed to zero is float 0.0 — equal
            # numerically, but different in JSON/check
            # strings, so a zero total is written as int 0
            # here, exactly as the original sum produced.
            active = self._sync_active().get(town, 0)
            self._claimants_today[town] = active if active != 0 else 0
            desired = active * UNEMPLOYMENT_RATE
            contribution = self._labour_cap(town) * UNEMPLOYMENT_CONTRIBUTION
            debitor = getattr(self, "treasury_debitor", None)
            if debitor is not None:
                debitor.debit(self.day, "unemployment", town, contribution)
            fund_before = float(fund.balance)
            _sink = getattr(self, "household_cash_sink", None)
            _dest = (_sink.fund_destination(town, "unemployment")
                     if _sink is not None else None)
            paid = fund.settle(
                desired if _dest not in ("retain", "payable") else 0.0,
                contribution=contribution)
            fund.contrib_by_town[town] = fund.contrib_by_town.get(town, 0.0) + contribution
            fund.payments_by_town[town] = fund.payments_by_town.get(town, 0.0) + paid
            fund.recipients_by_town[town] = active
            if _sink is not None:
                _sink.apply_fund_payment(
                    self.day, town, "unemployment", desired, paid,
                    active, fund_before, float(fund.balance),
                    contribution)

    # -- welfare ---------------------------------------------------------
    def _welfare(self) -> None:
        unplaced = self._unplaced_by_town()
        for town in self.places():
            if town not in self.welfare_funds:
                self.welfare_funds[town] = Fund(
                    kind="welfare", level="town", town=town,
                    seed=WELFARE_SEED, balance=WELFARE_SEED)
            fund = self.welfare_funds[town]
            # Long-term pool decays (rehired / left) before today's count.
            pool = self.long_term.get(town, 0.0)
            leaving = pool * LONG_TERM_DECAY
            self.long_term[town] = pool - leaving
            self.rehired_cum[town] = self.rehired_cum.get(town, 0.0) + leaving
            households = unplaced.get(town, 0.0) / CHILDREN_PER_HOUSEHOLD
            recipients = self.long_term.get(town, 0.0) + households
            self._welfare_today[town] = recipients
            desired = recipients * WELFARE_RATE
            self._welfare_desired_today[town] = desired
            allocation = (WELFARE_BASE_ALLOCATION
                          + self._place_population(town) * WELFARE_PER_CAPITA_ALLOCATION)
            debitor = getattr(self, "treasury_debitor", None)
            if debitor is not None:
                debitor.debit(self.day, "welfare", town, allocation)
            fund_before = float(fund.balance)
            _sink = getattr(self, "household_cash_sink", None)
            _dest = (_sink.fund_destination(town, "welfare")
                     if _sink is not None else None)
            paid = fund.settle(
                desired if _dest not in ("retain", "payable") else 0.0,
                allocation=allocation)
            fund.recipients_by_town[town] = recipients
            if _sink is not None:
                _sink.apply_fund_payment(
                    self.day, town, "welfare", desired, paid,
                    recipients, fund_before, float(fund.balance),
                    allocation)
            if paid > 0 and self._first_welfare_day is None:
                self._first_welfare_day = self.day
                self._event_once("first_welfare",
                                 f"Day {self.day}: first welfare payments "
                                 f"in {town} ({recipients:.0f} recipients)")

    # -- step / run ------------------------------------------------------
    def step(self) -> None:
        self.day += 1
        self.base.step()
        self.day = self.base.day
        self._pensions()
        self._unemployment()
        self._welfare()

    def run(self, days: int) -> "SafetyNetWorld":
        for _ in range(days):
            self.step()
        return self

    # -- totals / validation ---------------------------------------------
    def totals(self) -> Dict[str, float]:
        pensioners = sum(self._pensioners_today.values())
        claimants = sum(self._claimants_today.values())
        welfare = sum(self._welfare_today.values())
        return {
            "pensioners": pensioners,
            "pension_payments": self.pension_fund.payments_total,
            "pension_contributions": self.pension_fund.contributions_total,
            "pension_balance": self.pension_fund.balance,
            "pension_shortfall_days": self.pension_fund.shortfall_days,
            "claimants_active": claimants,
            "claimants_cum": sum(self.claimants_cum.values()),
            "claimants_expired": sum(self.expired_cum.values()),
            "unemployment_payments": self.unemployment_fund.payments_total,
            "unemployment_contributions": self.unemployment_fund.contributions_total,
            "unemployment_balance": self.unemployment_fund.balance,
            "unemployment_shortfall_days": self.unemployment_fund.shortfall_days,
            "welfare_recipients": welfare,
            "welfare_payments": sum(f.payments_total for f in self.welfare_funds.values()),
            "welfare_allocations": sum(f.allocations_total for f in self.welfare_funds.values()),
            "welfare_balance": sum(f.balance for f in self.welfare_funds.values()),
            "welfare_shortfall_days": sum(f.shortfall_days for f in self.welfare_funds.values()),
            "benefit_income_total": (self.pension_fund.payments_total
                                     + self.unemployment_fund.payments_total
                                     + sum(f.payments_total for f in self.welfare_funds.values())),
            "long_term_pool": sum(self.long_term.values()),
            "first_pension_day": self._first_pension_day or 0,
            "first_claim_day": self._first_claim_day or 0,
            "first_welfare_day": self._first_welfare_day or 0,
        }

    def pensioners_by_town(self) -> Dict[str, float]:
        return dict(self._pensioners_today)

    def claimants_by_town(self) -> Dict[str, float]:
        return dict(self._claimants_today)

    def welfare_by_town(self) -> Dict[str, float]:
        return dict(self._welfare_today)

    def welfare_balance_by_town(self) -> Dict[str, float]:
        return {t: f.balance for t, f in self.welfare_funds.items()}

    def validate(self):
        checks: List[str] = []
        gaps: List[str] = []
        passed, base_checks, base_gaps = self.base.validate()
        checks.extend(base_checks)
        gaps.extend(base_gaps)
        for fund in [self.pension_fund, self.unemployment_fund] + list(self.welfare_funds.values()):
            label = f"{fund.kind}/{fund.level}/{fund.town or 'all'}"
            if not fund.cash_identity_ok():
                gaps.append(f"fund {label}: balance ${fund.balance:,.2f} breaks its identity")
            else:
                checks.append(f"fund {label}: balance ${fund.balance:,.2f} reconciles "
                              f"(seed ${fund.seed:,.0f} + in ${fund.contributions_total + fund.allocations_total:,.2f} "
                              f"- payments ${fund.payments_total:,.2f})")
            if fund.balance < -1.0:
                gaps.append(f"fund {label}: negative balance ${fund.balance:,.2f}")
        # Claimant accounting: active + expired == ever, per town.
        for town in self.places():
            active = sum(c.count for c in self.claims if c.town == town)
            ever = self.claimants_cum.get(town, 0.0)
            expired = self.expired_cum.get(town, 0.0)
            if abs((active + expired) - ever) > 1.0:
                gaps.append(f"claimants {town}: active {active:.1f} + expired {expired:.1f} != ever {ever:.1f}")
        # Long-term accounting: expired == pool + rehired, per town.
        for town in self.places():
            expired = self.expired_cum.get(town, 0.0)
            pool = self.long_term.get(town, 0.0)
            rehired = self.rehired_cum.get(town, 0.0)
            if abs((pool + rehired) - expired) > 1.0:
                gaps.append(f"long-term {town}: pool {pool:.1f} + rehired {rehired:.1f} != expired {expired:.1f}")
        checks.append(f"safety-net totals: {self.totals()}")
        return (len(gaps) == 0 and passed), checks, gaps

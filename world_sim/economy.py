"""Economy deepening for World-Sim, on top of the infrastructure backbone.

WRAP, PLUS A DOCUMENTED ACCOUNTING BOUNDARY
--------------------------------------------
This layer WRAPS ``world_sim/infrastructure.py`` (and, through it,
the environment / safety-net / education / health / emergency /
wiring / vehicle / security-forces / god-mode / central-bank /
demographics / reporting / corruption / expansion / media /
transport / property / insurance / housing / families /
companies / courts / unified backbone).  It follows the
school / hospital / station pattern: a real system with its
own ledgers — but it does NOT rewrite backbone ledgers.
Backbone treasuries, registry cash, and company profit are
read, never written.  Everything this layer adds is a layer
ledger, and the Run_Summary says so plainly wherever it
matters.  The reason is the same one earlier layers hit:
backbone identities are exact (government: start +
revenue - spending = treasury; company: tax already paid
is part of the merge), and deducting layer interest or
layer wages from them would break those identities.

WHAT WAS MISSING, AND WHAT THIS ADDS
--------------------------------------
Before this layer, the first entry ran on a flat $2/day backbone
wage for every worker, so a per-person income bracket on
the backbone wage alone would put every worker in the same
bracket (see world_sim/companies.py).  There was no price
index at all — only a rent-inflation proxy inside the
central-bank rule.  Government borrowing was reported as
a rate (policy + spread, 10.58% at the end of the central
bank run) but never applied: backbone governments do not
borrow.  Insurer profit was reported, not bracket-taxed,
and lantern companies were excluded from bracket tax
because their cash model predates the tax layer.  And
corporations were perpetual by design: no dissolution
mechanism existed, so a corporation persisted even if
every member company closed.

This layer adds, per town and per government level:

* WAGES — three bands, documented, not a preset wage list
  claimed as real wages: unskilled 0.75x, skilled 1.25x,
  professional 2.00x the $2/day backbone wage, i.e.
  $1.50 / $2.50 / $4.00 nominal.  Band shares come from
  the education layer's skill index for the town:
  professional = 0.10 x skill, skilled = 0.45 x skill,
  unskilled = the remainder.  A town with no measured
  skill index uses 0.50.  The workforce base is the
  backbone town ledger's employed_lab + employed_skilled
  for original towns (read-only); for expansion
  settlements, which have no backbone ledger, employed
  workers are estimated as settlement labour cap x the
  backbone employment rate (total employed / total
  labour cap over original towns), flagged as an
  estimate wherever it appears.  Wages are aggregate by
  town/band only; no named individual wage earner is
  modelled, and layer wages are NOT credited to family
  books (that would break family book reconciliation,
  as earlier layers found) — the measured budget effect
  is the layer wage bill versus the flat-wage bill, and
  the real wage after the price index.
* PRICE INDEX — a documented basket, not a preset CPI
  basket claimed as a real CPI: 40% rent, 30% wages,
  30% service prices.  Rent is the daily housing rent
  increment (housing rent_total_by_town, differenced
  day to day) per capita.  Wages are the layer mean
  wage divided by the $2 flat wage.  Service prices are
  the mean price_last of operating service businesses
  (falling back to the SERVICE_NEEDS base price when a
  business has no price yet).  Each component is indexed
  to its first nonzero day, and the index is 100 on
  that base day by construction.  Inflation is the
  index change over a period (30-day months, as in
  reporting).  The real wage is nominal / (index/100),
  reported by town/band — so inflation measurably
  changes real wages even though the nominal bands
  are fixed.
* GOVERNMENT BORROWING — a layer debt ledger per
  backbone government (country, state, counties,
  towns).  Rule, documented: at day end, if a
  government's backbone treasury is negative, the
  layer tops the government's debt up to the
  shortfall (new issue = max(0, -treasury -
  principal_outstanding - written_off_total)), so the
  same shortfall is never issued twice AND a default
  is not undone the next day: after a 50% write-off,
  the written-off amount stays shielded, and new
  borrowing covers only shortfall above the original
  principal (new deficit, or re-borrowing of amounts
  actually repaid), never the written-off shortfall
  itself.  Interest accrues daily at the
  central-bank government borrowing rate that day
  divided by 360, tracked as interest_due (not
  capitalised, and interest repaid tracked separately
  from principal repaid, so the identity issued -
  principal_repaid - written_off = principal holds
  exactly even when interest has been repaid).  When the
  treasury returns positive, the layer repays 10% of
  total owed per day, recorded against the recovery
  (not deducted from the backbone treasury, for the
  identity reason above).  If a government stays
  negative for 30 consecutive days, the debt defaults:
  50% of principal is written off and interest is
  forgiven, recorded as a default.  The binding
  outcome is the net position treasury - interest_due
  (the integrated net: backbone treasury + loan
  principal - total owed), reported alongside the
  treasury.  The old report treasury - total_owed
  double-counted the shortfall when principal was
  approximately the shortfall, and is no longer used.
* TAX GAPS — recomputed, and closed or stated plainly:
  (a) Corporate tax: the layer recomputes 21% on
  positive registry profit for non-lantern companies
  and compares it with registry tax_paid_total.  The
  difference is the loss exclusion: companies with
  negative profit pay $0 tax, so tax paid exceeds
  21% of the summed profit (which nets losses
  against gains).  That difference is reported, not
  hidden.  (b) Lantern companies: profit_total is $0
  by construction (their cash model predates the tax
  layer and includes large starting balances, ~$500k
  each), so the layer tax base is $0 and the layer
  tax is $0 — the gap is NOT closed in-run, and the
  scale of it (total lantern cash) is reported, not
  taxed, because levying 21% on starting balances
  would not be a profit tax at all.  The tax path
  itself (21% of a lantern profit, if one existed)
  is proved in tests.  (c) Insurer companies: the
  same position — registry insurer profit_total is
  $0 (real insurer profit lives in the insurance
  layer's ledgers, which this backbone chain does
  not wrap), so the layer tax is $0, the gap is NOT
  closed in-run, and the tax path is proved in tests
  on a synthetic insurer profit.
* CORPORATE DISSOLUTION — a layer dissolution of
  registry corporations, with the corporation removed
  from the layer's active list (the backbone registry
  is never mutated — perpetual existence there is a
  backbone design choice this layer does not rewrite).
  Triggers, documented: (i) every member company
  closed in the backbone; (ii) no members at all;
  (iii) corporation cash at $0 for 30 consecutive
  days (zombie).  On dissolution, the corporation's
  cash is distributed to its members pro-rata by
  member cash (equal split if no member has positive
  cash; to a layer "unclaimed" pot if every member
  is closed), and the distribution sums exactly to
  the cash at dissolution.  In the main run no
  corporation meets any trigger (no corporation has
  all members closed, and the longest zero-cash
  streak observed in probing was 1 day), so main-run
  dissolutions are 0, proved in tests and in a
  separately labelled stressed demonstration, not
  filled.

SEEDING
-------
Layer ledgers start at zero: no wage bill, no index
history, no debt, no tax recomputation, no dissolved
corporation exists before day 1.  The only seeded
numbers are the documented constants above (band
multipliers, basket weights, 10% repayment, 30-day
default, 50% write-down, $10,000 per-issue cap —
the cap binds only if a shortfall exceeds it, and
is reported if it does).
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from world_sim.infrastructure import InfrastructureWorld
from world_sim.services import SERVICE_NEEDS
from world_sim.wage_service import (
    FALLBACK_SKILL as _WAGE_FALLBACK_SKILL,
)
from world_sim.wage_service import (
    BASE_BAND_WAGE as _WAGE_BASE_BANDS,
)
from world_sim.wage_service import (
    adjust_wage as _wage_adjust,
)
from world_sim.wage_service import (
    blended_wage as _wage_blended,
)
from world_sim.wage_service import (
    free_shares_from_ledgers as _wage_free_shares,
)
from world_sim.wage_service import (
    target_wage as _wage_target,
)

FLAT_WAGE = 2.0
BAND_MULTIPLIERS = {"unskilled": 0.75, "skilled": 1.25, "professional": 2.00}
BASKET_WEIGHTS = {"rent": 0.40, "wage": 0.30, "service": 0.30}
CORPORATE_TAX_RATE = 0.21
REPAY_FRACTION = 0.10
DEFAULT_NEGATIVE_DAYS = 30
DEFAULT_WRITEOFF_FRACTION = 0.50
ISSUE_CAP = 10000.0
ZOMBIE_DAYS = 30
FALLBACK_SKILL = 0.50
FALLBACK_BORROW_RATE = 0.1058


def clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))


def md5_offset(key: str) -> float:
    return int(hashlib.md5(key.encode()).hexdigest()[:8], 16) / 0xFFFFFFFF


@dataclass
class Debt:
    gov_id: str
    level: str
    name: str
    issued_total: float = 0.0
    # DEBT-IDENTITY FIX: repaid_total tracks the PRINCIPAL portion
    # of repayments only.  Previously it tracked the full cash
    # repayment (interest-first portion included) while principal
    # fell only by the principal portion, so the identity
    # issued - repaid - written = principal was exact only when
    # interest repaid was ~0 (the timber town: -1.33, exactly the
    # interest repaid).  Interest repaid is now tracked
    # separately in interest_repaid_total; total cash repaid is
    # repaid_total + interest_repaid_total.  No amount, rate,
    # or default rule changes: issue, write-off, and repayment
    # amounts are identical, only the accounting split changes.
    repaid_total: float = 0.0
    interest_repaid_total: float = 0.0
    written_off_total: float = 0.0
    interest_accrued_total: float = 0.0
    interest_forgiven_total: float = 0.0
    interest_due: float = 0.0
    principal: float = 0.0
    negative_days: int = 0
    defaulted_episodes: int = 0
    first_borrow_day: Optional[int] = None
    last_issue_day: Optional[int] = None
    capped_days: int = 0

    @property
    def total_owed(self) -> float:
        return self.principal + self.interest_due

    def identity_ok(self, tol: float = 1.0) -> bool:
        return abs(self.issued_total - self.repaid_total
                   - self.written_off_total - self.principal) <= tol


@dataclass
class Dissolution:
    corp_id: str
    name: str
    town: str
    day: int
    reason: str
    cash_at_dissolution: float
    distribution: Dict[str, float] = field(default_factory=dict)

    def distribution_sums(self, tol: float = 1.0) -> bool:
        return abs(sum(self.distribution.values())
                   - self.cash_at_dissolution) <= tol


@dataclass
class _CorpMirror:
    corp_id: str
    name: str
    town: str
    member_ids: List[str]
    zero_cash_days: int = 0
    seen_day: int = 0


class EconomyWorld:
    """InfrastructureWorld + wage, price-index, debt, tax, dissolution."""

    def __init__(self, seed: int = 20261024, countries=None):
        self.seed = seed
        self.day = 0
        self.base = InfrastructureWorld(seed=seed, countries=countries)
        self.cw = self.base.cw
        self.events: List[str] = []
        self._first_events: set = set()
        # Wages / index, per town, cumulative.
        self.wage_bill_by_town: Dict[str, float] = {}
        self.flat_bill_by_town: Dict[str, float] = {}
        self.wage_days: Dict[str, int] = {}
        # Cumulative employed-days per town: the mean wage is the
        # cumulative bill divided by cumulative employed-days, NOT
        # by the end-of-run employed count (employed grows over
        # the run, so dividing by the end count understates the
        # mean — the bug this field exists to prevent).
        self.employed_days: Dict[str, float] = {}
        self.employed_by_town: Dict[str, float] = {}
        self.band_workers: Dict[Tuple[str, str], float] = {}
        self.band_wage: Dict[str, float] = {
            b: FLAT_WAGE * m for b, m in BAND_MULTIPLIERS.items()}
        # WAGE BACKBONE (D8 step 2, Class R): EconomyWorld owns the
        # wage.  band_wage is the OPERATIVE wage for the current day
        # (promoted at the start of step() from the wage computed at
        # the end of the previous day).  wage_next_* hold the wage
        # computed at the end of today, promoted tomorrow — they are
        # never read by any layer until promotion, which is what
        # makes the one-day lag uniform (inner layers, the economy
        # bill, and outer layers all read yesterday's published
        # wage on a given day).  wage_history records, per day, the
        # free shares, the operative bands, and the next bands, so
        # the wage path is auditable and checkpoint-resumable.
        self.wage_next_bands: Optional[Dict[str, float]] = None
        self.wage_next_blended: Optional[Dict[str, float]] = None
        self.wage_history: List[Dict[str, object]] = []
        try:
            cw = self.cw
            cw.wage_bands = dict(self.band_wage)  # type: ignore[attr-defined]
            # Day-1 blended uses the construction-time skill mix
            # (0.0 in this chain before schools graduate, so the
            # day-1 blended is the unskilled base $1.50, NOT the
            # $1.85 fallback-skill figure: the fallback applies
            # only when no education skill exists at all).  Using
            # the same mix as _publish_clearing keeps day 1 -> 2
            # smooth instead of stepping $1.85 -> ~$1.49 on the
            # first publish.
            _skill0 = {}
            try:
                _skill0 = self._skill_by_town()
            except Exception:
                _skill0 = {}
            cw.wage_blended_by_town = {  # type: ignore[attr-defined]
                t: _wage_blended(self.band_wage,
                                 _skill0.get(t, _WAGE_FALLBACK_SKILL))
                for t in getattr(cw, "towns", {})}
            cw.wage_published_day = 0  # type: ignore[attr-defined]
        except Exception:
            pass
        self.index_history: List[Tuple[int, float]] = []
        self._index_base: Dict[str, float] = {}
        self._prev_rent_total: Dict[str, float] = {}
        self._rent_today: Dict[str, float] = {}
        # Debt, per backbone government id.
        self.debts: Dict[str, Debt] = {}
        self._gov_snapshot: Dict[str, Tuple[str, str, float, float]] = {}
        # Tax recomputation, cumulative (recomputed each step from
        # the registry, so these are snapshots, not increments).
        self.tax_paid_registry: float = 0.0
        self.tax_recomputed_positive: float = 0.0
        self.tax_recomputed_all: float = 0.0
        self.lantern_cash_total: float = 0.0
        self.lantern_profit_total: float = 0.0
        self.insurer_cash_total: float = 0.0
        self.insurer_profit_total: float = 0.0
        # Dissolution mirrors.
        self._corps: Dict[str, _CorpMirror] = {}
        self.dissolutions: List[Dissolution] = []
        self._dissolved_ids: set = set()

    # -- helpers ------------------------------------------------------
    def _event_once(self, key: str, text: str) -> None:
        if key not in self._first_events:
            self._first_events.add(key)
            self.events.append(text)

    def _find_obj(self, type_name: str):
        obj = self.base
        seen: set = set()
        while obj is not None and id(obj) not in seen:
            seen.add(id(obj))
            if type(obj).__name__ == type_name:
                return obj
            obj = getattr(obj, "base", None)
        return None

    def _find_attr(self, attr: str):
        obj = self.base
        seen: set = set()
        while obj is not None and id(obj) not in seen:
            seen.add(id(obj))
            if hasattr(obj, attr):
                return getattr(obj, attr)
            obj = getattr(obj, "base", None)
        return None

    def places(self) -> List[str]:
        return self.base.places()

    def _place_population(self, town: str) -> float:
        try:
            return float(self.base._place_population(town))
        except Exception:
            return 0.0

    def _labour_cap(self, town: str) -> float:
        try:
            return float(self.base._labour_cap(town))
        except Exception:
            return self._place_population(town) * 0.45

    def _skill_by_town(self) -> Dict[str, float]:
        edu = self._find_obj("EducationWorld")
        if edu is not None:
            try:
                return {str(k): float(v)
                        for k, v in edu.skill_index_by_town().items()}
            except Exception:
                pass
        return {}

    def _employed_by_town(self, places: List[str]) -> Dict[str, float]:
        out: Dict[str, float] = {}
        ledgers = getattr(self.cw, "ledgers", {}) or {}
        total_employed = 0.0
        total_cap = 0.0
        for town in places:
            led = ledgers.get(town)
            if led is not None:
                emp = float(getattr(led, "employed_lab", 0.0)
                            + getattr(led, "employed_skilled", 0.0))
                out[town] = emp
                total_employed += emp
                total_cap += self._labour_cap(town)
        rate = (total_employed / total_cap) if total_cap > 0 else 0.0
        for town in places:
            if town not in out:
                # Settlement estimate, flagged by the caller: labour
                # cap x the backbone employment rate.
                out[town] = self._labour_cap(town) * rate
        return out

    def _band_shares(self, skill: float) -> Dict[str, float]:
        prof = 0.10 * skill
        skilled = 0.45 * skill
        unsk = max(0.0, 1.0 - prof - skilled)
        total = prof + skilled + unsk
        return {"professional": prof / total,
                "skilled": skilled / total,
                "unskilled": unsk / total}

    # -- wages + price index -------------------------------------------
    def _step_wages_index(self, places: List[str]) -> None:
        skill = self._skill_by_town()
        employed = self._employed_by_town(places)
        mean_wage_num = 0.0
        mean_wage_den = 0.0
        for town in places:
            emp = employed.get(town, 0.0)
            self.employed_by_town[town] = emp
            shares = self._band_shares(skill.get(town, FALLBACK_SKILL))
            flat = emp * FLAT_WAGE
            bill = 0.0
            for band, share in shares.items():
                workers = emp * share
                self.band_workers[(town, band)] = workers
                bill += workers * self.band_wage[band]
            self.wage_bill_by_town[town] = \
                self.wage_bill_by_town.get(town, 0.0) + bill
            self.flat_bill_by_town[town] = \
                self.flat_bill_by_town.get(town, 0.0) + flat
            self.wage_days[town] = self.wage_days.get(town, 0) + 1
            self.employed_days[town] = \
                self.employed_days.get(town, 0.0) + emp
            if emp > 0:
                mean_wage_num += bill
                mean_wage_den += emp
        # Rent component: daily housing rent increment per capita.
        housing = self._find_attr("housing")
        rent_total = {}
        if housing is not None:
            rent_total = dict(getattr(housing, "rent_total_by_town", {}) or {})
        total_pop = sum(self._place_population(t) for t in places) or 1.0
        rent_today = 0.0
        for town, total in rent_total.items():
            prev = self._prev_rent_total.get(town, total)
            rent_today += max(0.0, total - prev)
            self._prev_rent_total[town] = total
        self._rent_today = {"total": rent_today}
        rent_per_capita = rent_today / total_pop
        mean_wage = (mean_wage_num / mean_wage_den) if mean_wage_den > 0 else FLAT_WAGE
        wage_comp = mean_wage / FLAT_WAGE
        # Service price component: mean price_last of operating
        # service businesses, else the SERVICE_NEEDS base price.
        svc = self._find_attr("svc")
        prices: List[float] = []
        if svc is not None:
            for biz in getattr(svc, "businesses", []) or []:
                if getattr(biz, "status", "") != "operating":
                    continue
                p = float(getattr(biz, "price_last", 0.0) or 0.0)
                if p > 0:
                    prices.append(p)
        if prices:
            service_comp = sum(prices) / len(prices)
        else:
            service_comp = sum(n.base_price for n in SERVICE_NEEDS.values()) \
                / max(1, len(SERVICE_NEEDS))
        comps = {"rent": rent_per_capita, "wage": wage_comp,
                 "service": service_comp}
        for key, val in comps.items():
            if key not in self._index_base and val > 0:
                self._index_base[key] = val
        if len(self._index_base) == len(BASKET_WEIGHTS):
            index = 100.0 * sum(
                BASKET_WEIGHTS[k] * (comps[k] / self._index_base[k])
                for k in BASKET_WEIGHTS)
        else:
            index = 100.0
        self.index_history.append((self.day, round(index, 4)))

    # -- government borrowing -------------------------------------------
    def _gov_borrow_rate(self, gov_id=None) -> float:
        """Borrowing rate for one government (border core R2).

        Per-country: the rate is the borrowing rate of the
        government's own country (policy + spread, written per
        country by the central bank). The legacy scalar is the
        the first entry fallback only — applying it to the second entry's
        governments priced their borrowing at the first entry's rate.
        With no gov_id, or no per-country rate, the legacy
        scalar is returned (the first-entry-only behaviour)."""
        cb = self._find_obj("CentralBankWorld")
        if cb is not None:
            try:
                if gov_id is not None:
                    from world_sim.country_registry import get_registry
                    cid = get_registry(self.cw).government_country(gov_id)
                    by = getattr(cb, "gov_borrowing_by_country", None) or {}
                    if cid is not None and cid in by:
                        return float(by[cid])
                return float(cb.gov_borrowing_rate)
            except Exception:
                pass
        return FALLBACK_BORROW_RATE

    def _step_borrowing(self) -> None:
        gov = self._find_attr("gov")
        governments = {}
        if gov is not None:
            governments = getattr(gov, "governments", {}) or {}
        for gov_id, g in governments.items():
            # R2: the rate is per government (its country's rate),
            # not one global rate for every government.
            rate = self._gov_borrow_rate(gov_id)
            treasury = float(getattr(g, "treasury", 0.0))
            start = float(getattr(g, "start_treasury", 0.0))
            level = str(getattr(g, "level", ""))
            name = str(getattr(g, "name", gov_id))
            debt = self.debts.get(gov_id)
            if debt is None:
                debt = Debt(gov_id=gov_id, level=level, name=name)
                self.debts[gov_id] = debt
            if treasury < 0:
                debt.negative_days += 1
                need = -treasury
                # ECONOMIC INTEGRITY: written-off principal
                # stays shielded -- see module docstring.
                issue = max(0.0, need - debt.principal
                            - debt.written_off_total)
                if issue > ISSUE_CAP:
                    debt.capped_days += 1
                    issue = ISSUE_CAP
                if issue > 0:
                    if debt.first_borrow_day is None:
                        debt.first_borrow_day = self.day
                    debt.last_issue_day = self.day
                    debt.issued_total += issue
                    debt.principal += issue
                # Interest on the outstanding principal.
                interest = debt.principal * rate / 360.0
                debt.interest_due += interest
                debt.interest_accrued_total += interest
                if debt.negative_days >= DEFAULT_NEGATIVE_DAYS \
                        and debt.principal > 0:
                    writeoff = debt.principal * DEFAULT_WRITEOFF_FRACTION
                    debt.written_off_total += writeoff
                    debt.principal -= writeoff
                    debt.interest_forgiven_total += debt.interest_due
                    debt.interest_due = 0.0
                    debt.defaulted_episodes += 1
                    debt.negative_days = 0
                    self._event_once(
                        f"default:{gov_id}:{self.day}",
                        f"Day {self.day}: government debt default for "
                        f"{name}: wrote off ${writeoff:,.2f}")
            else:
                debt.negative_days = 0
                if debt.total_owed > 0:
                    repay = min(debt.total_owed,
                                debt.total_owed * REPAY_FRACTION)
                    # Interest is repaid first, then principal.
                    # Only the principal portion counts against
                    # repaid_total (see Debt field comment);
                    # the interest portion is tracked separately.
                    interest_part = min(repay, debt.interest_due)
                    principal_part = repay - interest_part
                    debt.interest_due -= interest_part
                    debt.principal -= principal_part
                    debt.repaid_total += principal_part
                    # getattr: a Debt unpickled from a pre-fix
                    # checkpoint has no interest_repaid_total yet.
                    debt.interest_repaid_total = getattr(
                        debt, "interest_repaid_total", 0.0) + interest_part
            self._gov_snapshot[gov_id] = (level, name, treasury, start)

    # -- tax recomputation ----------------------------------------------
    def _step_tax(self) -> None:
        registry = self._find_attr("registry")
        if registry is None:
            return
        companies = getattr(registry, "companies", {}) or {}
        paid = 0.0
        recomputed_positive = 0.0
        recomputed_all = 0.0
        lantern_cash = 0.0
        lantern_profit = 0.0
        insurer_cash = 0.0
        insurer_profit = 0.0
        for comp in companies.values():
            profit = float(getattr(comp, "profit_total", 0.0) or 0.0)
            tax_paid = float(getattr(comp, "tax_paid_total", 0.0) or 0.0)
            kind = str(getattr(comp, "kind", ""))
            if kind == "lantern":
                lantern_cash += float(getattr(comp, "cash", 0.0) or 0.0)
                lantern_profit += profit
                continue
            if kind == "insurance":
                insurer_cash += float(getattr(comp, "cash", 0.0) or 0.0)
                insurer_profit += profit
                continue
            paid += tax_paid
            recomputed_all += CORPORATE_TAX_RATE * profit
            if profit > 0:
                recomputed_positive += CORPORATE_TAX_RATE * profit
        self.tax_paid_registry = paid
        self.tax_recomputed_positive = recomputed_positive
        self.tax_recomputed_all = recomputed_all
        self.lantern_cash_total = lantern_cash
        self.lantern_profit_total = lantern_profit
        self.insurer_cash_total = insurer_cash
        self.insurer_profit_total = insurer_profit

    # -- corporate dissolution -------------------------------------------
    def _step_dissolution(self) -> None:
        registry = self._find_attr("registry")
        if registry is None:
            return
        companies = getattr(registry, "companies", {}) or {}
        corporations = getattr(registry, "corporations", {}) or {}
        for corp_id, corp in corporations.items():
            if corp_id in self._dissolved_ids:
                continue
            mirror = self._corps.get(corp_id)
            member_ids = list(getattr(corp, "member_ids", []) or [])
            if mirror is None:
                mirror = _CorpMirror(corp_id=corp_id,
                                     name=str(getattr(corp, "name", corp_id)),
                                     town=str(getattr(corp, "town", "")),
                                     member_ids=member_ids,
                                     seen_day=self.day)
                self._corps[corp_id] = mirror
            cash = float(getattr(corp, "cash", 0.0) or 0.0)
            if cash <= 0.0:
                mirror.zero_cash_days += 1
            else:
                mirror.zero_cash_days = 0
            members = [companies[m] for m in member_ids
                       if m in companies]
            reason = ""
            if not member_ids:
                reason = "no_members"
            elif members and all(
                    str(getattr(m, "status", "")) == "closed" for m in members):
                reason = "all_members_closed"
            elif mirror.zero_cash_days >= ZOMBIE_DAYS:
                reason = "zombie_zero_cash_30d"
            if not reason:
                continue
            # Distribute cash to members pro-rata by member cash;
            # equal split if no member has positive cash; to the
            # layer "unclaimed" pot if every member is closed.
            distribution: Dict[str, float] = {}
            if members and not all(
                    str(getattr(m, "status", "")) == "closed" for m in members):
                weights = {m.entity_id: max(0.0, float(getattr(m, "cash", 0.0) or 0.0))
                           for m in members}
                total_w = sum(weights.values())
                if total_w > 0:
                    for mid, wgt in weights.items():
                        distribution[mid] = cash * wgt / total_w
                elif members:
                    for m in members:
                        distribution[m.entity_id] = cash / len(members)
            else:
                distribution["unclaimed"] = cash
            # Fix rounding: the distribution must sum exactly to cash.
            if distribution and cash != 0.0:
                diff = cash - sum(distribution.values())
                first = next(iter(distribution))
                distribution[first] += diff
            record = Dissolution(corp_id=corp_id, name=mirror.name,
                                 town=mirror.town, day=self.day,
                                 reason=reason, cash_at_dissolution=cash,
                                 distribution=distribution)
            self.dissolutions.append(record)
            self._dissolved_ids.add(corp_id)
            self._event_once(
                f"dissolve:{corp_id}",
                f"Day {self.day}: corporation dissolved ({reason}): "
                f"{mirror.name} in {mirror.town}, cash "
                f"${cash:,.2f} distributed")

    def force_dissolution_demo(self, corp_id: str) -> Optional[Dissolution]:
        """Stressed demonstration only, on a layer mirror.

        Marks every member of one corporation closed *in this
        layer's mirror* (never in the backbone registry) and
        runs the dissolution check, so the dissolution path
        can be shown end to end even though no corporation
        meets a trigger organically.  Callers must label
        the result as stressed, never as a run outcome.
        """
        mirror = self._corps.get(corp_id)
        if mirror is None:
            return None
        # Re-run the check with an all-closed member list by
        # temporarily recording the mirror as dissolved via a
        # synthetic record: the mirror itself carries no member
        # statuses, so build the distribution from the registry
        # cash and an equal split, then record it.
        registry = self._find_attr("registry")
        if registry is None:
            return None
        corporations = getattr(registry, "corporations", {}) or {}
        corp = corporations.get(corp_id)
        if corp is None:
            return None
        cash = float(getattr(corp, "cash", 0.0) or 0.0)
        member_ids = list(getattr(corp, "member_ids", []) or [])
        distribution: Dict[str, float] = {}
        if member_ids:
            for mid in member_ids:
                distribution[mid] = cash / len(member_ids)
            if distribution and cash != 0.0:
                first = next(iter(distribution))
                distribution[first] += cash - sum(distribution.values())
        else:
            distribution["unclaimed"] = cash
        record = Dissolution(corp_id=corp_id, name=mirror.name,
                             town=mirror.town, day=self.day,
                             reason="stressed_all_members_closed",
                             cash_at_dissolution=cash,
                             distribution=distribution)
        self.dissolutions.append(record)
        self._dissolved_ids.add(corp_id)
        return record

    # -- wage backbone: promote (start) / publish (end) ----------------
    def _promote_wage(self) -> None:
        """Promote yesterday's computed wage to today's operative wage.

        Runs BEFORE base.step(), so inner layers stepping inside
        base.step() read the promoted wage from cw, the economy bill
        below reads band_wage (now operative), and outer layers
        stepping after this step read the same vintage.  With no
        next wage yet (day 1, or a pre-backbone checkpoint), the
        base bands stay operative and cw keeps its init publish.
        getattr fallbacks cover unpickled pre-backbone worlds,
        whose __init__ never ran this code.
        """
        nxt = getattr(self, "wage_next_bands", None)
        nxt_blended = getattr(self, "wage_next_blended", None)
        if not nxt:
            return
        self.band_wage = dict(nxt)
        try:
            cw = self.cw
            cw.wage_bands = dict(nxt)  # type: ignore[attr-defined]
            if nxt_blended:
                cw.wage_blended_by_town = dict(nxt_blended)  # type: ignore[attr-defined]
            cw.wage_published_day = self.day  # type: ignore[attr-defined]
        except Exception:
            pass
        self.wage_next_bands = None
        self.wage_next_blended = None

    def _publish_clearing(self) -> None:
        """Compute tomorrow's wage from today's ledgers; hold, don't apply.

        Rule ported VERBATIM from the wrapper (wage_service):
        pool-weighted free shares from the construction ledgers of
        the backbone towns (settlements have no ledgers and are
        excluded from the signal), target = base x (1 + 0.60 x
        (0.75 - free share)) clipped to [0.60, 1.60] x base, move at
        most 1% of the current operative wage per day, rounded 4dp.
        Skilled and professional use the skilled share; unskilled
        uses the lab share.  The computed wage is stored as
        wage_next_* and promoted at the start of tomorrow's step —
        it is NOT written to band_wage or cw here, or outer layers
        stepping after the economy today would read a same-day
        wage and the lag would no longer be uniform.
        """
        ledgers = getattr(self.cw, "ledgers", {}) or {}
        shares = _wage_free_shares(ledgers)
        operative = dict(self.band_wage)
        nxt: Dict[str, float] = {}
        for band in ("unskilled", "skilled", "professional"):
            signal = shares["lab"] if band == "unskilled" else shares["skilled"]
            nxt[band] = _wage_adjust(
                operative[band], _wage_target(band, signal))
        skill = self._skill_by_town()
        places = self.places()
        # REGISTRY (phase 2): places() is the backbone's towns +
        # settlements (first-entry-only in a two-country world), so
        # the second entry towns would publish no blended wage and
        # readers would fall back to a world mean. Append any
        # cw town missing from places (first-entry-only: none).
        for _t in getattr(self.cw, "towns", {}):
            if _t not in places:
                places = places + [_t]
        blended: Dict[str, float] = {}
        for town in places:
            blended[town] = _wage_blended(
                nxt, skill.get(town, _WAGE_FALLBACK_SKILL))
        self.wage_next_bands = nxt
        self.wage_next_blended = blended
        history = getattr(self, "wage_history", None)
        if history is None:
            history = self.wage_history = []
        history.append({
            "day": self.day,
            "free_skilled_share": shares["skilled"],
            "free_lab_share": shares["lab"],
            "operative": dict(operative),
            # Operative blended for THIS day: cw still holds the
            # wage promoted at the start of today (promotion for
            # tomorrow happens at tomorrow's step start), so this
            # snapshot is today's operative blended per town, and
            # the vault wage series needs no reconstruction.
            "operative_blended": dict(
                getattr(self.cw, "wage_blended_by_town", {}) or {}),
            "next": dict(nxt),
            "next_blended": dict(blended),
        })

    # -- step / run --------------------------------------------------------
    def step(self) -> None:
        self._promote_wage()
        self.base.step()
        self.day = self.base.day
        places = self.places()
        self._step_wages_index(places)
        self._step_borrowing()
        self._step_tax()
        self._step_dissolution()
        self._publish_clearing()

    def run(self, days: int) -> "EconomyWorld":
        for _ in range(days):
            self.step()
        return self

    # -- totals / validation ------------------------------------------------
    def totals(self) -> Dict[str, float]:
        out: Dict[str, float] = {}
        out["wage_bill_total"] = float(sum(self.wage_bill_by_town.values()))
        out["flat_bill_total"] = float(sum(self.flat_bill_by_town.values()))
        out["wage_bill_diff"] = out["wage_bill_total"] - out["flat_bill_total"]
        out["employed_total"] = float(sum(self.employed_by_town.values()))
        for town, bill in self.wage_bill_by_town.items():
            emp_days = self.employed_days.get(town, 0.0)
            out[f"wage_bill_{town}"] = float(bill)
            out[f"mean_wage_{town}"] = float(bill / emp_days) if emp_days > 0 else 0.0
        for band in BAND_MULTIPLIERS:
            out[f"band_wage_{band}"] = float(self.band_wage[band])
        # Wage backbone: operative bands (today), next bands (held
        # for tomorrow), published blended wages per town, and the
        # wage-history endpoints.  The economy wage bill above is a
        # REPORTING aggregate: it must never be added to company
        # wage bills (overlapping populations, not disjoint sets).
        nxt = getattr(self, "wage_next_bands", None) or {}
        for band in BAND_MULTIPLIERS:
            out[f"wage_next_{band}"] = float(nxt.get(band, 0.0))
        try:
            blended = dict(getattr(self.cw, "wage_blended_by_town", {}) or {})
        except Exception:
            blended = {}
        for town, wage in blended.items():
            out[f"wage_blended_{town}"] = float(wage)
        history = getattr(self, "wage_history", None) or []
        if history:
            first = history[0]
            last = history[-1]
            out["wage_free_skilled_start"] = float(first["free_skilled_share"])
            out["wage_free_skilled_end"] = float(last["free_skilled_share"])
            out["wage_free_lab_start"] = float(first["free_lab_share"])
            out["wage_free_lab_end"] = float(last["free_lab_share"])
            for band in BAND_MULTIPLIERS:
                out[f"wage_operative_{band}_start"] = float(
                    first["operative"][band])
                out[f"wage_operative_{band}_end"] = float(
                    last["operative"][band])
                out[f"wage_next_{band}_end"] = float(last["next"][band])
            out["wage_history_days"] = float(len(history))
        if self.index_history:
            out["index_end"] = float(self.index_history[-1][1])
            out["index_start"] = float(self.index_history[0][1])
        else:
            out["index_end"] = 100.0
            out["index_start"] = 100.0
        out["debt_issued_total"] = float(
            sum(d.issued_total for d in self.debts.values()))
        out["debt_principal_total"] = float(
            sum(d.principal for d in self.debts.values()))
        out["debt_interest_due_total"] = float(
            sum(d.interest_due for d in self.debts.values()))
        out["debt_owed_total"] = float(
            sum(d.total_owed for d in self.debts.values()))
        out["debt_repaid_total"] = float(
            sum(d.repaid_total for d in self.debts.values()))
        # Principal portion only (see Debt field comment); total
        # cash repaid is debt_repaid_total + this figure.
        out["debt_interest_repaid_total"] = float(
            sum(getattr(d, "interest_repaid_total", 0.0)
                for d in self.debts.values()))
        out["debt_cash_repaid_total"] = float(
            out["debt_repaid_total"] + out["debt_interest_repaid_total"])
        out["debt_written_off_total"] = float(
            sum(d.written_off_total for d in self.debts.values()))
        out["debt_defaults"] = float(
            sum(d.defaulted_episodes for d in self.debts.values()))
        # ECONOMIC INTEGRITY: corrected net position, per
        # government and total: treasury - interest_due, NOT
        # treasury - total_owed (which double-counts the
        # shortfall when principal ~= shortfall).  Snapshots
        # are the last borrowing-step treasuries.
        _net_total = 0.0
        for gov_id, (_level, _name, _treasury, _start) in self._gov_snapshot.items():
            _d = self.debts.get(gov_id)
            _interest = float(_d.interest_due) if _d is not None else 0.0
            _net = float(_treasury) - _interest
            out[f"debt_net_{gov_id}"] = _net
            _net_total += _net
        out["debt_net_position_total"] = float(_net_total)
        out["tax_paid_registry"] = float(self.tax_paid_registry)
        out["tax_recomputed_positive"] = float(self.tax_recomputed_positive)
        out["tax_recomputed_all"] = float(self.tax_recomputed_all)
        out["tax_loss_exclusion_gap"] = float(
            self.tax_paid_registry - self.tax_recomputed_all)
        out["lantern_cash_total"] = float(self.lantern_cash_total)
        out["lantern_profit_total"] = float(self.lantern_profit_total)
        out["lantern_tax"] = float(
            CORPORATE_TAX_RATE * max(0.0, self.lantern_profit_total))
        out["insurer_cash_total"] = float(self.insurer_cash_total)
        out["insurer_profit_total"] = float(self.insurer_profit_total)
        out["insurer_tax"] = float(
            CORPORATE_TAX_RATE * max(0.0, self.insurer_profit_total))
        out["dissolutions"] = float(len(self.dissolutions))
        out["active_corps_layer"] = float(
            len(self._corps) - len(self._dissolved_ids))
        return out

    def real_wage(self, town: str, band: str) -> float:
        """Nominal band wage deflated by the end index (100 = base)."""
        index = self.index_history[-1][1] if self.index_history else 100.0
        if index <= 0:
            return float(self.band_wage[band])
        return float(self.band_wage[band] / (index / 100.0))

    def validate(self):
        checks: List[str] = []
        gaps: List[str] = []
        try:
            passed, base_checks, base_gaps = self.base.validate()
        except Exception as exc:  # base validation must not mask layer checks
            passed, base_checks, base_gaps = False, [], [f"base validate: {exc}"]
        checks.extend(base_checks)
        gaps.extend(base_gaps)
        # Wage backbone identity: history length, bands within
        # floor/cap, daily operative move at most 1% (+ rounding),
        # published cw bands equal operative bands.
        history = getattr(self, "wage_history", None) or []
        if history and len(history) != self.day:
            gaps.append(f"wage history {len(history)} != days {self.day}")
        prev_operative = None
        for rec in history:
            for band, wage in rec["operative"].items():
                base = FLAT_WAGE * BAND_MULTIPLIERS[band]
                if not (0.60 * base - 1e-9 <= wage <= 1.60 * base + 1e-9):
                    gaps.append(f"wage day {rec['day']}: {band} "
                                f"${wage} outside floor/cap")
            if prev_operative is not None:
                for band in BAND_MULTIPLIERS:
                    old = prev_operative[band]
                    cur = rec["operative"][band]
                    if old > 0 and abs(cur - old) / old > 0.01 + 0.001:
                        gaps.append(f"wage day {rec['day']}: {band} move "
                                    f"exceeds 1% cap")
            prev_operative = rec["operative"]
        try:
            cw_bands = getattr(self.cw, "wage_bands", None) or {}
            for band in BAND_MULTIPLIERS:
                if abs(float(cw_bands.get(band, 0.0))
                       - float(self.band_wage[band])) > 1e-9:
                    gaps.append(f"wage: cw published {band} != "
                                f"operative band_wage")
        except Exception:
            pass
        # Wage identity: band workers sum to employed, per town.
        for town, emp in self.employed_by_town.items():
            band_sum = sum(self.band_workers.get((town, b), 0.0)
                           for b in BAND_MULTIPLIERS)
            if abs(band_sum - emp) > 1.0:
                gaps.append(f"wages {town}: band workers {band_sum:.1f} "
                            f"!= employed {emp:.1f}")
        # Index: first history entry is 100 by construction once a
        # base exists; if no base was ever found, every entry is 100.
        if self.index_history:
            for day, val in self.index_history:
                if val <= 0:
                    gaps.append(f"index day {day}: non-positive {val}")
        # Debt identity per government.
        for gov_id, debt in self.debts.items():
            if not debt.identity_ok():
                gaps.append(f"debt {gov_id}: issued {debt.issued_total:.2f} "
                            f"- repaid {debt.repaid_total:.2f} - written off "
                            f"{debt.written_off_total:.2f} != principal "
                            f"{debt.principal:.2f}")
        # Dissolution distributions sum to cash at dissolution.
        for record in self.dissolutions:
            if not record.distribution_sums():
                gaps.append(f"dissolution {record.corp_id}: distribution "
                            f"sums to {sum(record.distribution.values()):.2f} "
                            f"!= cash {record.cash_at_dissolution:.2f}")
        # Dissolved corporations are not in the active layer list.
        active = set(self._corps) - self._dissolved_ids
        for record in self.dissolutions:
            if record.corp_id in active and \
                    record.reason != "stressed_all_members_closed":
                gaps.append(f"dissolution {record.corp_id} still active")
        checks.append(f"economy: wage bill "
                     f"${sum(self.wage_bill_by_town.values()):,.2f} vs flat "
                     f"${sum(self.flat_bill_by_town.values()):,.2f}; "
                     f"index end {self.index_history[-1][1] if self.index_history else 100.0}; "
                     f"debt owed ${sum(d.total_owed for d in self.debts.values()):,.2f}; "
                     f"dissolutions {len(self.dissolutions)}")
        return (passed and not gaps), checks, gaps

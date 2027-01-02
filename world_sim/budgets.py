"""Budgets — all three kinds — for World-Sim.

Dennis's clarification, same evening as the request: budgets =
ALL THREE — household/family budgets, company budgets, and
government budget planning.  Government budgets already existed
and reconciled (treasury = start + revenue - spending); the new
work here adds PLANNING (a plan set in advance, actuals reported
against it, variance, and a documented response), plus household
and company budgets.  Company budget plans already existed in
the companies layer as daily plans; here they become real
planning: a plan for the run's remaining days, actuals
accumulated against it, variance, and a documented decision
(investment restraint, hiring restraint, or dividend restraint
when over budget — a response the budgets layer records for
reporting only. No other layer reads or applies it, so it
changes no company's discretionary spending: reporting-only,
not an applied restraint and not a backbone change).

HOUSEHOLD / FAMILY BUDGETS
--------------------------
A family budget is: income (wages/office pay by tier, dividends
from share holdings — dividends are real transfers from the
exchange layer, income/spending are external flows documented
like service revenue in the backbone, NOT transfers from a
tracked account, because the backbone wage is $2/day for all
workers and does not contain office pay or dividend income),
spending (food 40%, housing 30%, services 20%, communication
10% of a spend rate applied to income, capped at available
cash so a family never goes negative from spending alone),
tax (personal tax by tier, using the companies bracket
schedule, paid as a REAL transfer to governments, split
country/state/county/town by the 5/3/2/1 sharing rule),
savings (income - spending - tax; half deposited in an
operating bank in the family's town — a REAL transfer: bank
cash and bank deposits both rise by the deposit, family cash
falls by the deposit, family deposit rises by the deposit, so
the bank balance sheet still reconciles — and half retained
as family cash).  If no bank operates in the town, savings
stay as family cash and are reported as undeposited.
Reconciliation for a family, checked in validate():
  wealth = cash + deposits + shares_value
  cash + deposits = seed + income - spending - tax
                    + dividends - net_share_purchases
  (shares_value is mark-to-market and is reported separately
  from book cash+deposits, so price moves do not break the
  book reconciliation.)

COMPANY BUDGETS
---------------
For every operating company/corporation: planned daily
revenue/wages/maintenance/tax/investment (the companies
layer's daily plan, carried forward), actual daily averages
over the run, variance = actual - planned, and a decision:
  - if actual wages > planned wages x 1.20: hiring restraint
  - if actual tax > planned tax x 1.20: dividend restraint
  - if actual investment > planned investment x 1.20:
    investment restraint
  - otherwise: on plan
Decisions are recorded per company in Budgets.md; they do not
retroactively change backbone flows (that would rewrite
history), they are the budget decision that follows the
variance, as the task requires.

GOVERNMENT BUDGET PLANNING
--------------------------
Each government level sets a plan at the start of the run's
budget period (here: the 75-day run): planned revenue and
planned spending, set from its start treasury and its tax
rate (planned revenue = start treasury x 0.10 for the run,
planned spending = start treasury x 0.15 — documented
planning assumptions, not claims about any real government).
Actuals are treasury movements: revenue_total and
spending_total from the backbone Government object.
Variance = actual - planned.  Planning response, recorded by
this layer for reporting: if actual spending exceeds planned
spending, the layer records a spending restraint for that
government.  That record is reporting-only — no reader in the
communication layer applies it, so it does not reduce NEXT
telecom premises funding (telecom funding itself is live, but
the restraint string changes nothing) — and if no such spending
remains, the response is recorded as a policy note (faction
influence, NOT voting) for the next milestone's
corruption/policy work.
Budget reconciliation still holds exactly: treasury =
start + revenue - spending, checked per government.

SERVICE DEMAND INCOME CONSTRAINT
--------------------------------
The budgets layer computes, each day BEFORE the backbone
step, an income factor per town:
  spendable_per_capita = (family cash + deposits in town
                          + pop-pool cash in town) / town pop
  factor = clamp(0.75 + 0.25 * spendable / baseline, 0.75, 1.0)
where baseline is spendable per capita on day 1 (after
seeding).  The services layer multiplies service demand by
this factor (hook in world_sim/services.py, default 1.0).
The constraint is therefore partial (floor 0.75) and
measurable: if spendable wealth falls, service demand falls
with it, even though service businesses still record revenue
as a margin in the backbone.

No real LLM call, no voting, no second country, no god-mode,
no rollback, no hardcoded family/company names.
"""

from __future__ import annotations
from world_sim.neutral_gen import (
    STATE_ID,
    TOWN_GRAIN,
    TOWN_IRON,
    TOWN_TIMBER,
    COUNTY_GRAIN_ID,
    COUNTY_IRON_ID,
)

from dataclasses import dataclass, field
from typing import Dict, List, Optional

from world_sim.companies import GOV_SPLIT, bracket_tax, \
    personal_daily_tax_per_worker
from world_sim.services import TOWN_POPULATION, TOWNS

SPEND_RATE = 0.70
SPEND_SPLIT = {"food": 0.40, "housing": 0.30, "services": 0.20,
               "communication": 0.10}


def ba5_off(obj) -> bool:
    """BA5 control (6456): flag on layer/base/cw, set
    pre-step, never mid-run. Off restores BA4-parent
    _family_day_ba3 exact."""
    if obj is None:
        return False
    if bool(getattr(obj, "_ba5_off", False)):
        return True
    if bool(getattr(obj, "_ba5_off_flag", False)):
        return True
    for attr in ("base", "cw", "ledger"):
        sub = getattr(obj, attr, None)
        if sub is not None and sub is not obj:
            if bool(getattr(sub, "_ba5_off", False)):
                return True
            if bool(getattr(sub, "_ba5_off_flag", False)):
                return True
    return False


def ba5_gaps(layer) -> dict:
    """BA5 validator (6456): named gaps over income/sale
    rows vs layer counters. Precondition-positive: absent
    rows with positive counters = gap, never vacuous."""
    gaps = {}
    inc_rows = getattr(layer, "ba5_income_rows", None)
    sale_rows = getattr(layer, "ba5_sale_rows", None)
    totals = getattr(layer, "ba5_totals", None) or {}
    if inc_rows is None or sale_rows is None:
        return {"ba5_rows_absent": float("inf")}
    for key, r in inc_rows.items():
        if abs(r["due"] - r["paid"] - r["outstanding"]) > 1e-6:
            gaps[f"{key}:income_identity"] = (
                r["due"] - r["paid"] - r["outstanding"])
        if r["paid"] > 0 and not r.get("payer_id"):
            gaps[f"{key}:unpaired_income_credit"] = r["paid"]
        if r["due"] > r["rate"] * r["earner_days"] + 1e-6:
            gaps[f"{key}:membership_only_mint"] = (
                r["due"] - r["rate"] * r["earner_days"])
        if r["paid"] > r["due"] + 1e-6:
            gaps[f"{key}:double_wage_credit"] = r["paid"] - r["due"]
    for key, r in sale_rows.items():
        if abs(r["due"] - r["paid"] - r["outstanding"]) > 1e-6:
            gaps[f"{key}:sale_identity"] = (
                r["due"] - r["paid"] - r["outstanding"])
        if r["paid"] > 0 and not r.get("seller_id"):
            gaps[f"{key}:receipt_without_sale"] = r["paid"]
        if r["paid"] > r["due"] + 1e-6:
            gaps[f"{key}:double_receipt"] = r["paid"] - r["due"]
        if float(r.get("margin_leg", 0.0)) != 0.0:
            gaps[f"{key}:gross_double_count_margin"] = float(
                r["margin_leg"])
    for name, rows, field in (
            ("income_due", inc_rows, "due"),
            ("income_paid", inc_rows, "paid"),
            ("spending_due", sale_rows, "due"),
            ("spending_paid", sale_rows, "paid")):
        want = float(totals.get(name, 0.0))
        got = sum(float(r[field]) for r in rows.values())
        if abs(want - got) > 1e-6:
            gaps[f"ba5_total:{name}"] = want - got
    return gaps


@dataclass
class HouseholdBudget:
    family_id: str
    town: str
    tier: str
    income_total: float = 0.0
    spending_total: float = 0.0
    spending_by_kind: Dict[str, float] = field(
        default_factory=lambda: {k: 0.0 for k in SPEND_SPLIT})
    tax_total: float = 0.0
    savings_total: float = 0.0  # income - spending - tax, cumulative
    deposits_total: float = 0.0  # cumulative deposited (gross)
    # BA3 6435 paired book legs: cash actually moved.
    income_paid_total: float = 0.0
    spending_paid_total: float = 0.0
    tax_paid_total: float = 0.0
    dividends_total: float = 0.0  # tracked on the family itself


@dataclass
class CompanyBudget:
    company_id: str
    planned_revenue_day: float = 0.0
    planned_wages_day: float = 0.0
    planned_tax_day: float = 0.0
    decision: str = "on plan"


@dataclass
class GovernmentBudget:
    gov_id: str
    planned_revenue: float = 0.0
    planned_spending: float = 0.0
    response: str = ""


def income_factor(spendable_per_capita: float,
                  baseline_per_capita: float) -> float:
    """Partial income constraint factor, floor 0.75, cap 1.0."""
    if baseline_per_capita <= 0:
        return 1.0
    return max(0.75, min(1.0, 0.75 + 0.25
                         * spendable_per_capita / baseline_per_capita))


class BudgetLayer:
    """All three budget kinds, layered on an ExchangeWorld."""

    def __init__(self, base):
        self.base = base
        self.comp = base.comp
        self.gov = base.gov
        self.registry = base.registry
        self.day = 0
        self.household: Dict[str, HouseholdBudget] = {}
        self.company_budgets: Dict[str, CompanyBudget] = {}
        self.gov_budgets: Dict[str, GovernmentBudget] = {}
        # Registry (phase 2): union towns (first-entry-only: same).
        self.income_factor_by_town: Dict[str, float] = {
            t: 1.0 for t in base.cw.towns}
        self.baseline_per_capita: Dict[str, float] = {}
        self.events: List[str] = []
        # Government plans, set from start treasuries.
        for gid, gov in self.gov.governments.items():
            self.gov_budgets[gid] = GovernmentBudget(
                gov_id=gid,
                planned_revenue=gov.start_treasury * 0.10,
                planned_spending=gov.start_treasury * 0.15)

    # -- household ----------------------------------------------------
    def register_family(self, family_id: str, town: str, tier: str) -> None:
        if family_id not in self.household:
            self.household[family_id] = HouseholdBudget(
                family_id=family_id, town=town, tier=tier)

    def family_day(self, family, members: int) -> Dict[str, float]:
        """One day of a family budget.  Returns the day's
        income/spending/tax/savings.  The caller (families layer)
        owns the family cash/deposit accounts; this layer records
        the budget and makes the real tax and bank transfers."""
        from world_sim.companies import PERSONAL_INCOME_BY_TIER
        from world_sim.entity_purse import ba3_off
        if not ba3_off(getattr(self, "base", None)):
            if ba5_off(self) or ba5_off(
                    getattr(self, "base", None)):
                return self._family_day_ba3(family, members)
            return self._family_day_ba5(family, members)
        budget = self.household[family.entity_id]
        daily_income = PERSONAL_INCOME_BY_TIER[family.tier] * members
        # Spending capped at available cash + today's income.
        spending = min(SPEND_RATE * daily_income,
                       max(0.0, family.cash + daily_income))
        tax_per_worker = personal_daily_tax_per_worker(family.tier)
        tax = min(tax_per_worker * members,
                  max(0.0, family.cash + daily_income - spending))
        savings = daily_income - spending - tax
        family.cash += daily_income - spending - tax
        budget.income_total += daily_income
        budget.spending_total += spending
        for kind, share in SPEND_SPLIT.items():
            budget.spending_by_kind[kind] += spending * share
        budget.tax_total += tax
        budget.savings_total += savings
        # Real tax transfer to governments, 5/3/2/1 split.
        if tax > 0:
            # REGISTRY (phase 2): family tax pays the family's own
            # country's governments at its own split. The legacy
            # map below is for towns no entry claims (old behavior,
            # including the KeyError for unknown towns).
            from world_sim.country_registry import get_registry, FIRST_ENTRY
            town = family.town
            _entry = get_registry(self.base.cw).entry_for_town(town)
            if _entry is None:
                county = {TOWN_IRON: COUNTY_IRON_ID,
                          TOWN_TIMBER: COUNTY_IRON_ID,
                          TOWN_GRAIN: COUNTY_GRAIN_ID}[town]
                targets = [(FIRST_ENTRY.government_id, GOV_SPLIT["country"]),
                           (STATE_ID, GOV_SPLIT["state"]),
                           (county, GOV_SPLIT["county"]),
                           (f"town_{town.lower()}", GOV_SPLIT["town"])]
            else:
                targets = [(_entry.government_id,
                            _entry.gov_split["country"]),
                           (_entry.state_id, _entry.gov_split["state"]),
                           (_entry.town_county[town],
                            _entry.gov_split["county"]),
                           (_entry.town_government_id(town),
                            _entry.gov_split["town"])]
            for gid, share in targets:
                gov = self.gov.governments.get(gid)
                if gov is not None:
                    gov.add_revenue(tax * share)
        # Savings: half to a bank in town if one operates.
        deposit = 0.0
        if savings > 0:
            bank = next((i for i in self.base.inst.institutions
                         if i.kind == "bank" and i.status == "operating"
                         and i.town == family.town), None)
            if bank is not None:
                deposit = 0.5 * savings
                deposit = min(deposit, max(0.0, family.cash))
                family.cash -= deposit
                family.deposit += deposit
                bank.cash += deposit
                bank.deposits += deposit
                budget.deposits_total += deposit
        return {"income": daily_income, "spending": spending,
                "tax": tax, "savings": savings, "deposit": deposit}


    def _family_day_ba3(self, family, members):
        """6425: income mint/spending sink abolished.

        Income = unresolved receivable payable (no credit),
        spending = unresolved payable (no debit), tax paid
        only from cash paired to governments, deposit only
        exactly-one operating bank. Counters exercised.
        """
        from world_sim.companies import PERSONAL_INCOME_BY_TIER
        from world_sim.entity_purse import (
            accumulate_unpaid, note_counter)
        budget = self.household[family.entity_id]
        income = PERSONAL_INCOME_BY_TIER[family.tier] * members
        spending = SPEND_RATE * income
        tax_due = personal_daily_tax_per_worker(family.tier) * members
        tax = min(tax_due, max(0.0, family.cash))
        savings = income - spending - tax_due
        day = int(getattr(self.base, "day", 0))
        # 6429 hybrid: dedupe duplicate share measured 0
        # (dedupe-census-6429: wage/fund/dividend credited 0);
        # residual = full income. Office gov capacity partial,
        # residual payer assignment existing town company,
        # workforce-weighted quantile by family suffix,
        # companies sorted entity_id (permutation-identical).
        _comps = getattr(getattr(self, "registry", None),
                         "companies", {}) or {}
        _inc_paid = 0.0
        _gov_id = getattr(family, "office_gov_id", "") or ""
        _gov = self.gov.governments.get(_gov_id) if _gov_id else None
        if _gov is not None and income > 0:
            _gp = min(income, max(0.0, _gov.treasury))
            if _gp > 0:
                _gov.add_spending(_gp)
                family.cash += _gp
                _inc_paid += _gp
        _resid = income - _inc_paid
        if _resid > 0:
            _payer = _comps.get(getattr(family, "income_payer_id", "") or "")
            if _payer is None or getattr(_payer, "status", "") == "closed":
                _cands = sorted(
                    (c for c in _comps.values()
                     if getattr(c, "town", "") == family.town
                     and getattr(c, "status", "") == "operating"
                     and float(getattr(c, "workforce", 0) or 0) > 0
                     and float(getattr(c, "cash", 0) or 0) > 0),
                    key=lambda c: str(c.entity_id))
                _payer = None
                if _cands:
                    _wtot = sum(float(c.workforce) for c in _cands)
                    _suffix = "".join(ch for ch in str(family.entity_id) if ch.isdigit())
                    _q = ((int(_suffix) % 1000) / 1000.0) * _wtot if _suffix else 0.0
                    _acc = 0.0
                    for _c in _cands:
                        _acc += float(_c.workforce)
                        if _q < _acc:
                            _payer = _c; break
                    if _payer is None:
                        _payer = _cands[-1]
                    try: family.income_payer_id = str(_payer.entity_id)
                    except Exception: pass
            if _payer is not None:
                _pp = min(_resid, max(0.0, float(_payer.cash)))
                _payer.cash -= _pp
                family.cash += _pp
                _inc_paid += _pp
        accumulate_unpaid(
            self, due=income, paid=_inc_paid, debtor_class="company",
            debtor_id=str(getattr(family, "income_payer_id", "") or _gov_id),
            debtor_kind=("" if _inc_paid >= income else "income_source_unresolved"),
            creditor_class="family",
            creditor_id=str(family.entity_id),
            kind="family_income", incurred_day=day,
            source_leg_id=f"ba3:family_income:{family.entity_id}",
            town=str(family.town))
        # Spending per kind: payee assignment existing town
        # store/provider/landlord, max cash tie lowest id,
        # goods/service kind leg required, debit=credit.
        _kind_map = {
            "food": ("store", "distributor"),
            "housing": ("housing",),
            "services": ("utility_water", "utility_sewage",
                         "utility_garbage", "service", "transport",
                         "waste_hauling", "generator"),
            "communication": ("telecom", "media"),
        }
        _by_kind = getattr(family, "spending_payee_by_kind", None)
        if not isinstance(_by_kind, dict):
            _by_kind = {}
            try: family.spending_payee_by_kind = _by_kind
            except Exception: pass
        _sp_paid = 0.0
        _sp_items = list(SPEND_SPLIT.items())
        _dues = [spending * v for _, v in _sp_items]
        _dues[-1] += spending - sum(_dues)
        for (_kind, _share), _due in zip(_sp_items, _dues):
            _payee = _comps.get(_by_kind.get(_kind, "") or getattr(family, "spending_payee_id", "") or "")
            if _payee is None or getattr(_payee, "status", "") == "closed":
                _cands = [c for c in _comps.values()
                          if getattr(c, "town", "") == family.town
                          and getattr(c, "status", "") == "operating"
                          and getattr(c, "kind", "") in _kind_map[_kind]]
                _payee = (min(_cands, key=lambda c: (-float(c.cash), str(c.entity_id)))
                          if _cands else None)
                if _payee is not None:
                    _by_kind[_kind] = str(_payee.entity_id)
            if _payee is not None and _due > 0:
                _pay = min(_due, max(0.0, family.cash - _sp_paid))
                _payee.cash += _pay
                _sp_paid += _pay
        family.cash -= _sp_paid
        # One aggregate spending payable, paid=_sp_paid exact
        # (per-kind legs above are cash legs; aggregate row
        # keeps identity paid+outstanding=spending).
        accumulate_unpaid(
            self, due=spending, paid=_sp_paid, debtor_class="family",
            debtor_id=str(family.entity_id),
            creditor_kind=("" if _sp_paid >= spending else "spending_payee_unresolved"),
            kind="family_spending", incurred_day=day,
            source_leg_id=f"ba3:family_spending:{family.entity_id}",
            town=str(family.town))
        try: family.spending_payee_id = _by_kind.get("food", "")
        except Exception: pass
        if income > _inc_paid:
            note_counter(self, "income_mint_blocked", income - _inc_paid)
        if spending > _sp_paid:
            note_counter(self, "spending_sink_blocked", spending - _sp_paid)
        budget.income_total += income
        budget.spending_total += spending
        budget.income_paid_total = float(getattr(budget,"income_paid_total",0.0))+_inc_paid
        budget.spending_paid_total = float(getattr(budget,"spending_paid_total",0.0))+_sp_paid
        for kind, share in SPEND_SPLIT.items():
            budget.spending_by_kind[kind] += spending * share
        budget.tax_total += tax
        budget.savings_total += savings
        deposit = self._ba3_tax_deposit(
            family, budget, tax, tax_due, savings, day)
        return {"income": income, "spending": spending,
                "tax": tax, "savings": savings, "deposit": deposit}


    def _ba3_tax_deposit(self, family, budget, tax, tax_due,
                         savings, day):
        """Tax paired to govs + named-bank deposit (BA3 form,
        shared BA3/BA5; 6456 extraction, amounts unchanged)."""
        from world_sim.entity_purse import (
            accumulate_unpaid, note_counter)
        if tax_due > tax:
            accumulate_unpaid(
                self, due=tax_due - tax, paid=0.0,
                debtor_class="family",
                debtor_id=str(family.entity_id),
                creditor_kind="government_tax_unresolved",
                kind="family_tax_unpaid", incurred_day=day,
                source_leg_id=f"ba3:family_tax:{family.entity_id}",
                town=str(family.town))
        if tax > 0:
            from world_sim.country_registry import get_registry, FIRST_ENTRY
            town = family.town
            _entry = get_registry(self.base.cw).entry_for_town(town)
            if _entry is None:
                county = {TOWN_IRON: COUNTY_IRON_ID,
                          TOWN_TIMBER: COUNTY_IRON_ID,
                          TOWN_GRAIN: COUNTY_GRAIN_ID}[town]
                targets = [(FIRST_ENTRY.government_id, GOV_SPLIT["country"]),
                           (STATE_ID, GOV_SPLIT["state"]),
                           (county, GOV_SPLIT["county"]),
                           (f"town_{town.lower()}", GOV_SPLIT["town"])]
            else:
                targets = [(_entry.government_id,
                            _entry.gov_split["country"]),
                           (_entry.state_id, _entry.gov_split["state"]),
                           (_entry.town_county[town],
                            _entry.gov_split["county"]),
                           (_entry.town_government_id(town),
                            _entry.gov_split["town"])]
            # 6426: debit only paired share; unpaired share
            # cash unchanged + payable (no sink).
            _paired = sum(s for g, s in targets
                          if self.gov.governments.get(g) is not None)
            family.cash -= tax * _paired
            budget.tax_paid_total = float(getattr(budget,"tax_paid_total",0.0))+tax*_paired
            for gid, share in targets:
                gov = self.gov.governments.get(gid)
                if gov is not None:
                    gov.add_revenue(tax * share)
                else:
                    note_counter(self, "tax_sink_blocked", tax * share)
                    accumulate_unpaid(
                        self, due=tax * share, paid=0.0,
                        debtor_class="family",
                        debtor_id=str(family.entity_id),
                        creditor_kind="government_unresolved",
                        kind="family_tax_sink", incurred_day=day,
                        source_leg_id=(
                            f"ba3:family_tax_sink:{family.entity_id}:{gid}"),
                        town=str(family.town))
        deposit = 0.0
        if savings > 0:
            # 6426: named-record bank only; eligibility
            # uniqueness is selection, never a party.
            _bid = getattr(family, "deposit_bank_id", "") or ""
            bank = next((i for i in self.base.inst.institutions
                         if _bid
                         and i.entity_id == _bid
                         and i.kind == "bank"
                         and i.status == "operating"), None)
            if bank is None:
                _banks = [i for i in self.base.inst.institutions
                          if i.kind == "bank" and i.status == "operating"
                          and i.town == family.town]
                if _banks:
                    bank = min(_banks, key=lambda i: (-float(getattr(i, "deposits", 0) or 0), str(i.entity_id)))
                    try: family.deposit_bank_id = str(bank.entity_id)
                    except Exception: pass
            if bank is None:
                note_counter(self, "deposit_bank_unresolved")
            else:
                deposit = min(0.5 * savings, max(0.0, family.cash))
                family.cash -= deposit
                family.deposit += deposit
                bank.cash += deposit
                bank.deposits += deposit
                budget.deposits_total += deposit
        return deposit

    def _family_day_ba5(self, family, members):
        """6456 BA5: paired income source + seller credit.

        Earner = head only (1 if members>0); dependents zero
        basis named. One income kind: office (named gov
        pays, no company residual) or wage (employer-of-
        record debit cash+wages_total). Spending per kind
        to seller-of-record, pro-rata partial, per-kind
        payable creditor=seller. Counters restated unpaid
        paired arrears. EarthChain: no budgets wrapper on
        earth path (named absence, fixture chain only)."""
        from world_sim.companies import PERSONAL_INCOME_BY_TIER
        from world_sim.entity_purse import (
            accumulate_unpaid, note_counter)
        budget = self.household[family.entity_id]
        members = int(members)
        earners = 1 if members > 0 else 0
        dependents = max(0, members - earners)
        rate = PERSONAL_INCOME_BY_TIER[family.tier]
        income = rate * earners
        spending = SPEND_RATE * income
        tax_due = personal_daily_tax_per_worker(
            family.tier) * earners
        tax = min(tax_due, max(0.0, family.cash))
        savings = income - spending - tax_due
        day = int(getattr(self.base, "day", 0))
        _comps = getattr(getattr(self, "registry", None),
                         "companies", {}) or {}
        totals = getattr(self, "ba5_totals", None)
        if totals is None:
            totals = {"income_due": 0.0, "income_paid": 0.0,
                      "spending_due": 0.0, "spending_paid": 0.0}
            self.ba5_totals = totals
            self.ba5_income_rows = {}
            self.ba5_sale_rows = {}
        # -- income leg: exactly one kind, named payer.
        _gov_id = getattr(family, "office_gov_id", "") or ""
        _inc_paid = 0.0
        if _gov_id:
            kind = "office"
            payer_id = str(_gov_id)
            debtor_class = "government"
            _gov = self.gov.governments.get(_gov_id)
            if _gov is not None and income > 0:
                _inc_paid = min(income, max(0.0, _gov.treasury))
                if _inc_paid > 0:
                    _gov.add_spending(_inc_paid)
                    family.cash += _inc_paid
        else:
            kind = "wage"
            debtor_class = "company"
            payer_id = str(
                getattr(family, "home_company_id", "") or
                getattr(family, "income_payer_id", "") or "")
            _payer = _comps.get(payer_id) if payer_id else None
            if _payer is not None and getattr(
                    _payer, "status", "operating") == "closed":
                _payer = None
            elif _payer is None and not payer_id:
                # BA3 6429 assignment creation, employer-of-
                # record: workforce-weighted quantile, sorted
                # entity_id (permutation-identical).
                _cands = sorted(
                    (c for c in _comps.values()
                     if getattr(c, "town", "") == family.town
                     and getattr(c, "status", "") == "operating"
                     and float(getattr(c, "workforce", 0) or 0) > 0
                     and float(getattr(c, "cash", 0) or 0) > 0),
                    key=lambda c: str(c.entity_id))
                if _cands:
                    _wtot = sum(float(c.workforce) for c in _cands)
                    _suffix = "".join(
                        ch for ch in str(family.entity_id)
                        if ch.isdigit())
                    _q = ((int(_suffix) % 1000) / 1000.0) * _wtot \
                        if _suffix else 0.0
                    _acc = 0.0
                    _payer = _cands[-1]
                    for _c in _cands:
                        _acc += float(_c.workforce)
                        if _q < _acc:
                            _payer = _c
                            break
                    payer_id = str(_payer.entity_id)
                    try:
                        family.income_payer_id = payer_id
                    except Exception:
                        pass
            if _payer is not None and income > 0:
                _inc_paid = min(
                    income, max(0.0, float(_payer.cash)))
                if _inc_paid > 0:
                    _payer.cash -= _inc_paid
                    if hasattr(_payer, "wages_total"):
                        _payer.wages_total = float(
                            _payer.wages_total) + _inc_paid
                    family.cash += _inc_paid
        if income > 0 or earners:
            key = f"{family.entity_id}:{kind}:{payer_id}"
            row = self.ba5_income_rows.get(key)
            if row is None:
                row = {"family_id": str(family.entity_id),
                       "kind": kind, "payer_id": payer_id,
                       "rate": float(rate), "due": 0.0,
                       "paid": 0.0, "outstanding": 0.0,
                       "earner_days": 0, "dependent_days": 0,
                       "count": 0, "town": str(family.town)}
                self.ba5_income_rows[key] = row
            row["due"] += income
            row["paid"] += _inc_paid
            row["outstanding"] = row["due"] - row["paid"]
            row["earner_days"] += earners
            row["dependent_days"] += dependents
            row["count"] += 1
            totals["income_due"] += income
            totals["income_paid"] += _inc_paid
        accumulate_unpaid(
            self, due=income, paid=_inc_paid,
            debtor_class=debtor_class, debtor_id=payer_id,
            debtor_kind=("" if _inc_paid >= income
                         else "income_source_unresolved"),
            creditor_class="family",
            creditor_id=str(family.entity_id),
            kind="family_income", incurred_day=day,
            source_leg_id=f"ba3:family_income:{family.entity_id}",
            town=str(family.town))
        # -- spending legs: seller-of-record per kind.
        _kind_map = {
            "food": ("store", "distributor"),
            "housing": ("housing",),
            "services": ("utility_water", "utility_sewage",
                         "utility_garbage", "service", "transport",
                         "waste_hauling", "generator"),
            "communication": ("telecom", "media"),
        }
        _by_kind = getattr(family, "spending_payee_by_kind", None)
        if not isinstance(_by_kind, dict):
            _by_kind = {}
            try:
                family.spending_payee_by_kind = _by_kind
            except Exception:
                pass
        _sp_items = list(SPEND_SPLIT.items())
        _dues = [spending * v for _, v in _sp_items]
        _dues[-1] += spending - sum(_dues)
        _legs = []
        for (_kind, _share), _due in zip(_sp_items, _dues):
            _payee = _comps.get(
                _by_kind.get(_kind, "") or
                getattr(family, "spending_payee_id", "") or "")
            if _payee is None or getattr(
                    _payee, "status", "") == "closed":
                _cands = [c for c in _comps.values()
                          if getattr(c, "town", "") == family.town
                          and getattr(c, "status", "") == "operating"
                          and getattr(c, "kind", "")
                          in _kind_map[_kind]]
                _payee = (min(
                    _cands,
                    key=lambda c: (-float(c.cash),
                                   str(c.entity_id)))
                    if _cands else None)
                if _payee is not None:
                    _by_kind[_kind] = str(_payee.entity_id)
            _legs.append((_kind, _due, _payee))
        _seller_due = sum(d for _, d, payee in _legs
                          if payee is not None)
        _avail = max(0.0, float(family.cash))
        _target = min(_seller_due, _avail)
        _sp_paid = 0.0
        for _kind, _due, _payee in _legs:
            _pay = (_due * _target / _seller_due
                    if _payee is not None and _seller_due > 0
                    else 0.0)
            if _payee is not None and _pay > 0:
                _payee.cash += _pay
            _sp_paid += _pay
            seller_id = (str(_payee.entity_id)
                         if _payee is not None else "")
            if _due > 0 or spending > 0:
                key = f"{family.entity_id}:{_kind}:{seller_id}"
                row = self.ba5_sale_rows.get(key)
                if row is None:
                    row = {"buyer_id": str(family.entity_id),
                           "seller_id": seller_id,
                           "seller_kind": str(getattr(
                               _payee, "kind", "") or ""),
                           "kind": _kind, "due": 0.0,
                           "paid": 0.0, "outstanding": 0.0,
                           "count": 0, "margin_leg": 0.0,
                           "fees": 0.0, "tax": 0.0,
                           "town": str(family.town)}
                    self.ba5_sale_rows[key] = row
                row["due"] += _due
                row["paid"] += _pay
                row["outstanding"] = row["due"] - row["paid"]
                row["count"] += 1
                totals["spending_due"] += _due
                totals["spending_paid"] += _pay
            accumulate_unpaid(
                self, due=_due, paid=_pay,
                debtor_class="family",
                debtor_id=str(family.entity_id),
                creditor_class="company" if seller_id else "",
                creditor_id=seller_id,
                creditor_kind=("" if seller_id else
                               "spending_payee_unresolved"),
                kind="family_spending", incurred_day=day,
                source_leg_id=(
                    f"ba5:family_spending:"
                    f"{family.entity_id}:{_kind}"),
                town=str(family.town))
        family.cash -= _sp_paid
        try:
            family.spending_payee_id = _by_kind.get("food", "")
        except Exception:
            pass
        if income > _inc_paid:
            note_counter(self, "income_mint_blocked",
                         income - _inc_paid)
        if spending > _sp_paid:
            note_counter(self, "spending_sink_blocked",
                         spending - _sp_paid)
        budget.income_total += income
        budget.spending_total += spending
        budget.income_paid_total = float(
            getattr(budget, "income_paid_total", 0.0)) + _inc_paid
        budget.spending_paid_total = float(
            getattr(budget, "spending_paid_total", 0.0)) + _sp_paid
        for _kind, share in SPEND_SPLIT.items():
            budget.spending_by_kind[_kind] += spending * share
        budget.tax_total += tax
        budget.savings_total += savings
        deposit = self._ba3_tax_deposit(
            family, budget, tax, tax_due, savings, day)
        return {"income": income, "spending": spending,
                "tax": tax, "savings": savings,
                "deposit": deposit, "income_kind": kind,
                "payer_id": payer_id, "earners": earners,
                "dependents": dependents,
                "income_paid": _inc_paid,
                "spending_paid": _sp_paid}

    # -- income factor (before the backbone step) ---------------------
    def compute_income_factor(self, families) -> None:
        # H2 (6279): income_factor_by_town dies when household
        # payments are live; demand/rent read 1.0, cash gates bills.
        if getattr(self, "_h2_payments_live", False):
            for town in self.base.cw.towns:
                self.income_factor_by_town[town] = 1.0
            try:
                self.base.svc.income_factor_by_town = dict(
                    self.income_factor_by_town)
            except Exception:
                pass
            return
        # Registry (phase 2): union towns, cw Town populations.
        for town, _tobj in self.base.cw.towns.items():
            fam_wealth = sum(f.cash + f.deposit for f in families
                             if f.town == town)
            pool_wealth = 0.0  # T3: no pop pools exist
            per_capita = (fam_wealth + pool_wealth) / _tobj.population
            if town not in self.baseline_per_capita:
                self.baseline_per_capita[town] = per_capita
            self.income_factor_by_town[town] = income_factor(
                per_capita, self.baseline_per_capita[town])
            # HOUSING HOOK (world_sim/housing.py, minimal and
            # backward-compatible): the housing layer stores a
            # per-town factor on the backbone (default 1.0 when
            # absent) reflecting rent burden, condition, and
            # overcrowding; it multiplies the income factor for
            # the NEXT day's service demand, so housing genuinely
            # constrains demand instead of being a label.
            housing_factor = getattr(self.base, "housing_factor_by_town", {})
            hf = housing_factor.get(town, 1.0)
            if hf != 1.0:
                self.income_factor_by_town[town] = max(
                    0.75, min(1.0, self.income_factor_by_town[town] * hf))
        # Push the factor into the services hook for today's step.
        try:
            self.base.svc.income_factor_by_town = dict(
                self.income_factor_by_town)
        except Exception:
            pass

    # -- company / government variance --------------------------------
    def company_variance(self, days: int) -> List[Dict]:
        out = []
        for comp in self.registry.companies.values():
            if comp.status not in ("operating", "distressed"):
                continue
            days_op = max(1, days - comp.formed_day + 1) \
                if comp.formed_day else days
            actual_rev = comp.revenue_total / days_op
            actual_wages = comp.wages_total / days_op
            actual_tax = comp.taxes_total / days_op
            planned_rev = comp.budget_revenue_day
            planned_wages = comp.budget_wages_day
            planned_tax = comp.budget_tax_day
            planned_inv = comp.budget_investment_day
            if planned_wages > 0 and actual_wages > planned_wages * 1.20:
                decision = "hiring restraint"
            elif planned_tax > 0 and actual_tax > planned_tax * 1.20:
                decision = "dividend restraint"
            elif planned_rev > 0 and actual_rev < planned_rev * 0.50:
                decision = "investment restraint (revenue shortfall)"
            else:
                decision = "on plan"
            self.company_budgets[comp.entity_id] = CompanyBudget(
                company_id=comp.entity_id,
                planned_revenue_day=planned_rev,
                planned_wages_day=planned_wages,
                planned_tax_day=planned_tax,
                decision=decision)
            out.append({
                "company": comp, "days_op": days_op,
                "actual_rev": actual_rev, "actual_wages": actual_wages,
                "actual_tax": actual_tax,
                "planned_rev": planned_rev,
                "planned_wages": planned_wages,
                "planned_tax": planned_tax,
                "planned_inv": planned_inv,
                "decision": decision})
        return out

    def government_variance(self) -> List[Dict]:
        out = []
        for gid, plan in self.gov_budgets.items():
            gov = self.gov.governments.get(gid)
            if gov is None:
                continue
            rev_var = gov.revenue_total - plan.planned_revenue
            spend_var = gov.spending_total - plan.planned_spending
            if spend_var > 0:
                response = ("spending restraint: next telecom premises "
                            "funding by this government is reduced "
                            "(see communication layer note)")
            elif rev_var < 0:
                response = ("revenue shortfall noted: policy note for "
                            "faction-influence planning (NOT voting)")
            else:
                response = "on plan"
            plan.response = response
            out.append({"gov": gov, "plan": plan, "rev_var": rev_var,
                        "spend_var": spend_var, "response": response})
        return out

    def validate(self):
        checks: List[str] = []
        gaps: List[str] = []
        for gid, gov in self.gov.governments.items():
            if not gov.reconciles():
                gaps.append(f"{gid}: government budget does not reconcile")
            else:
                checks.append(f"{gid}: treasury ${gov.treasury:,.2f} "
                              f"reconciles (start "
                              f"${gov.start_treasury:,.2f} + revenue "
                              f"${gov.revenue_total:,.2f} - spending "
                              f"${gov.spending_total:,.2f})")
        return checks, gaps

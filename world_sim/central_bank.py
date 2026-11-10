"""Central bank, deposit insurance, and bank failure
resolution for World-Sim, on top of the demographics backbone
(which sits on reporting / corruption / expansion / media /
transport / property / insurance / housing / families /
companies).

WHAT WAS MISSING, AND WHAT THIS ADDS
--------------------------------------
Until now, commercial banks had no national monetary
authority above them, no deposit insurance, and only the
institutions layer's own failure rule (equity below zero
-> bank fails, depositors lose the shortfall between
deposits and remaining cash, with no payout, no
resolution, and no consequence for town credit beyond the
loss itself).  Bank lending rates were also set only by
local supply and demand (institutions.interest_rate),
with no policy rate to move them.  This layer adds, for
the single country the first entry only (one central bank, not
one per town):

1. A central bank whose policy rate moves by a documented
   rule from backbone conditions, and whose rate moves
   every new commercial loan rate through a minimal hook
   in world_sim/institutions.py (lending = base supply/
   demand rate + (policy - 0.03), clamped).  The hook
   applies with a one-day lag: the central bank sets the
   rate after each backbone day, and the next day's loan
   originations use it — the same lag as the transport
   visitor factor and the demographics health factor.
2. Deposit insurance: operating banks pay a premium out
   of cash and equity (an expense, so the bank balance
   sheet still reconciles), into a fund.  Deposits are
   insured up to a cap per depositor.  On a failure the
   fund pays insured depositors in a documented order
   (family depositors first, then aggregate depositors),
   up to the fund balance; anything above the cap, and
   any insured amount the fund cannot cover, is reported
   as a loss/shortfall, never silently made whole.
3. Bank failure resolution: a newly failed bank is
   processed the day after the backbone fails it (the
   central layer steps after the backbone, so it sees
   the failure on the next central step — it does not
   resurrect the bank).  Its books are closed (cash,
   loans, deposits, equity, central bank loans all to
   zero, after the payout is computed from a pre-failure
   snapshot), its institution loans are reported as
   written off (the backbone already marked them
   defaulted), its active mortgages are sold to a
   surviving operating bank if one can pay for them
   (survivor cash falls by the balance, its loans rise
   by the balance — a purchase, so its balance sheet
   still reconciles — and the fund recovers the purchase
   price as estate recovery), and the town's credit gap
   (days with no operating bank, mortgages issued in
   the town) is measured from then on.
4. Lender of last resort: a distressed operating bank
   (equity below $300, or cash below $100, or equity
   below 10% of deposits) may borrow from the central
   bank, up to $1,000 outstanding, at the policy rate.
   The loan is a liability on the bank's balance sheet
   (central_bank_loans, the institutions hook), so the
   bank still reconciles.  Interest accrues daily at
   policy / 360 and is charged to bank equity at
   accrual, so repayment (cash falls, central bank loans
   fall) reconciles exactly.  A loan to a bank that
   then fails is written off against the central bank
   ledger.

POLICY RULE (documented, model parameters)
------------------------------------------
policy = clamp(0.03
               + 0.04 * credit_ratio
               + 0.02 * max(0, rent_inflation)
               - 0.01 * distressed_banks
               + 0.01 * gov_deficit_proxy,
               0.01, 0.12)
where credit_ratio = total operating-bank loans /
max(1, total operating-bank deposits) (bank lending
expansion), rent_inflation = mean town rent today /
mean town rent at day 0 - 1 (a price proxy, since the
sim has no consumer price index), distressed_banks =
number of operating banks in distress (tightening is
eased when banks are distressed), and
gov_deficit_proxy = clamp(country treasury fall since
yesterday / 1000, 0, 1) (government borrowing pressure).
At day 0 with no operating bank, credit_ratio is 0 and
the policy rate is the 0.03 baseline, so early loan
rates are exactly the old rates.  The government
borrowing rate reported alongside policy is policy +
0.02 (a spread, model parameter); it is REPORTED, not
applied to any government treasury — the backbone
governments do not borrow in the sim, so applying it
would invent a treasury transfer.  The binding policy
effect in the run is on commercial lending rates (see
the institutions hook) and on central bank loan
interest, both measured.

DEPOSIT INSURANCE (documented, model parameters)
------------------------------------------------
* Cap: $500 per depositor.
* Premium: 0.10% of a bank's deposits per day, paid from
  bank cash and equity, capped at bank cash (a bank
  cannot pay more cash than it has; the unpaid part is
  not carried as debt in this build and is reported as
  premium shortfall in tests, not in the run unless it
  occurs).
* Depositors at failure: family depositors in the
  failed bank's town, each with their family deposit
  (from the families layer), capped at $500 each; plus
  aggregate depositors for the rest of the bank's
  deposits (bank deposits minus family deposits),
  treated as $100 depositors — the same $100 proxy the
  institutions layer itself uses (members = deposits /
  100) — each fully insured if the cap is >= $100, which
  it is.  So the uninsured amount is exactly the family
  deposits above the cap, and the aggregate part is
  insured in full.  This is a documented simplification:
  the backbone does not record individual aggregate
  depositors, so it cannot cap them individually.
* Payout order: family depositors first, then aggregate
  depositors, each paid in full up to the fund balance;
  a partially paid depositor class is reported as a
  shortfall.  Payouts are recorded in this layer's
  ledger and reduce the fund; they are NOT credited
  into backbone family books, because a family book
  (cash + deposit = seed + income - spending - tax +
  dividends - purchases + sales) would break if a
  deposit were changed without an income entry — the
  same accounting boundary the corruption layer uses
  for its holder benefit ledger.  The payout is a real
  fund disbursement to depositors, reported as such,
  not a backbone cash transfer.  This is stated as a
  caveat, not hidden.

CENTRAL BANK LEDGER (documented primitive)
------------------------------------------
The central bank's reserves are seeded at $20,000, a
national monetary-base primitive (like the expansion
layer's $5,000 settlement government seed): it is not
backbone cash, is not counted in any backbone total,
and is never added to a commercial bank except through
a documented loan.  Ledger identity, validated exactly:
    reserves + loans_outstanding
        = seed + interest_accrued - writeoffs.
Fund identity, validated exactly:
    fund = premiums_total - payouts_total + recoveries.

FAILURE IN THE RUN: EXPECTED 0
-------------------------------
In the demographics run the only operating bank
(the iron town) ends with equity $1,102.54 and no defaults,
so a failure in the 75-day central run is not expected;
if one occurs it is reported, not scripted.  Failure,
payout up to the cap, uninsured loss, loan transfer,
and write-off are therefore proved in tests with a
stressed bank, and the run reports its failure count
(0 or more) plainly.  Distress and lender-of-last-
resort lending, by contrast, are expected in the run:
the iron town bank ends the demographics run with
cash $41.35, below the $100 distress cash bar, so a
central bank loan is a live possibility, not a forced
outcome.

No real LLM call, no voting, no god-mode, no rollback,
no second country, no hardcoded ethnic identities,
family names, company names, or bank names.  Town names
come from the backbone (TOWNS).  Deterministic: no
random draws in this layer at all (policy, premiums,
loans, and payouts are all formulas on backbone state).
"""

from __future__ import annotations
from world_sim.neutral_gen import (
    PRIMARY_COUNTRY_ID,
)

from dataclasses import dataclass, field
from typing import Dict, List, Optional

from world_sim.demographics import DemographicsWorld
from world_sim.institutions import set_policy_rate
from world_sim.services import TOWNS
from world_sim.world_state import housing_stocks

# --- documented model parameters -----------------------------------
POLICY_BASE = 0.03
POLICY_MIN = 0.01
POLICY_MAX = 0.12
POLICY_CREDIT_WEIGHT = 0.04
POLICY_RENT_WEIGHT = 0.02
POLICY_DISTRESS_RELIEF = 0.01
POLICY_DEFICIT_WEIGHT = 0.01
GOV_BORROWING_SPREAD = 0.02

DEPOSIT_CAP = 500.0
PREMIUM_RATE_DAILY = 0.001  # 0.10% of deposits per day.
AGGREGATE_DEPOSITOR_SIZE = 100.0  # institutions members proxy.

CB_RESERVES_SEED = 20000.0
CB_LOAN_MAX_OUTSTANDING = 1000.0
CB_LOAN_CASH_TARGET = 500.0
CB_LOAN_REPAY_CASH_FLOOR = 300.0

DISTRESS_EQUITY = 300.0
DISTRESS_CASH = 100.0
DISTRESS_EQUITY_RATIO = 0.10


def clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))


def policy_rate(credit_ratio: float, rent_inflation: float,
                distressed_banks: int, gov_deficit_proxy: float) -> float:
    """Documented policy rule (see module docstring)."""
    return clamp(
        POLICY_BASE
        + POLICY_CREDIT_WEIGHT * max(0.0, credit_ratio)
        + POLICY_RENT_WEIGHT * max(0.0, rent_inflation)
        - POLICY_DISTRESS_RELIEF * max(0, distressed_banks)
        + POLICY_DEFICIT_WEIGHT * clamp(gov_deficit_proxy, 0.0, 1.0),
        POLICY_MIN, POLICY_MAX)


def lending_rate(base_rate: float, policy: float) -> float:
    """Lending rate from a base supply/demand rate and policy.

    This mirrors the institutions hook: base + (policy -
    0.03), clamped to [0.03, 0.30].  Kept as a pure function
    so tests can prove the linkage without a full world.
    """
    return clamp(base_rate + (policy - POLICY_BASE), 0.03, 0.30)


def is_distressed(cash: float, equity: float, deposits: float) -> bool:
    """Distress test (see module docstring)."""
    if equity < DISTRESS_EQUITY:
        return True
    if cash < DISTRESS_CASH:
        return True
    if deposits > 0 and equity / deposits < DISTRESS_EQUITY_RATIO:
        return True
    return False


@dataclass
class BankSnapshot:
    entity_id: str
    name: str
    town: str
    status: str
    cash: float
    deposits: float
    loans_outstanding: float
    equity: float
    central_bank_loans: float
    staff: float
    defaults: int
    family_deposits: List = field(default_factory=list)  # (family_id, amount)


@dataclass
class Resolution:
    bank_id: str
    bank_name: str
    town: str
    day: int
    deposits_at_failure: float
    insured_total: float
    uninsured_total: float
    payout_paid: float
    payout_shortfall: float
    fund_before: float
    fund_after: float
    loans_written_off: float
    cb_loan_written_off: float
    mortgages_transferred: int
    mortgages_transferred_balance: float
    mortgages_held: int
    mortgages_held_balance: float
    staff_displaced: float
    recovery_total: float = 0.0


@dataclass
class CBLedger:
    """Central bank balance sheet (see module docstring)."""

    reserves: float = CB_RESERVES_SEED
    loans_outstanding: float = 0.0
    interest_accrued: float = 0.0
    writeoffs: float = 0.0

    def balance_reconciles(self, tol: float = 1.0) -> bool:
        return abs((self.reserves + self.loans_outstanding)
                   - (CB_RESERVES_SEED + self.interest_accrued
                      - self.writeoffs)) <= tol


@dataclass
class DepositInsuranceFund:
    """Deposit insurance fund (see module docstring)."""

    cap: float = DEPOSIT_CAP
    fund: float = 0.0
    premiums_total: float = 0.0
    payouts_total: float = 0.0
    recoveries_total: float = 0.0
    premium_shortfall_total: float = 0.0

    def premium_due(self, deposits: float) -> float:
        return max(0.0, deposits) * PREMIUM_RATE_DAILY

    def payout(self, family_deposits: List, aggregate_deposits: float):
        """Compute a payout from a depositor list.

        family_deposits: list of (depositor_id, amount).
        aggregate_deposits: the rest of the bank's deposits,
        treated as $100 depositors (see module docstring).
        Returns a dict with insured/uninsured/paid/shortfall
        and the per-class breakdown.  The caller applies the
        payment to the fund; this function does not mutate it.
        """
        family_insured = sum(min(a, self.cap) for _i, a in family_deposits)
        family_uninsured = sum(max(0.0, a - self.cap)
                               for _i, a in family_deposits)
        agg = max(0.0, aggregate_deposits)
        # Each $100 aggregate depositor is insured in full
        # while the cap is >= $100 (it is, at $500).
        agg_insured = agg if self.cap >= AGGREGATE_DEPOSITOR_SIZE else (
            agg / AGGREGATE_DEPOSITOR_SIZE * self.cap)
        agg_uninsured = agg - agg_insured
        insured = family_insured + agg_insured
        uninsured = family_uninsured + agg_uninsured
        paid = min(insured, self.fund)
        shortfall = insured - paid
        # Order: family depositors first, then aggregate.
        family_paid = min(family_insured, paid)
        agg_paid = paid - family_paid
        return {
            "family_insured": family_insured,
            "family_uninsured": family_uninsured,
            "aggregate_insured": agg_insured,
            "aggregate_uninsured": agg_uninsured,
            "insured_total": insured,
            "uninsured_total": uninsured,
            "payout_paid": paid,
            "payout_shortfall": shortfall,
            "family_paid": family_paid,
            "aggregate_paid": agg_paid,
        }

    def balance_reconciles(self, tol: float = 1.0) -> bool:
        return abs(self.fund - (self.premiums_total - self.payouts_total
                                + self.recoveries_total)) <= tol


class CentralBankWorld:
    """DemographicsWorld + one central bank, deposit insurance,
    lender of last resort, and failure resolution."""

    def __init__(self, seed: int = 20261024, countries=None):
        self.seed = seed
        self.day = 0
        self.base = DemographicsWorld(seed=seed, countries=countries)
        # Backbone aliases, same pattern as earlier layers.
        self.demo = self.base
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
        self.cohorts = self.base.cohorts
        self.events: List[str] = []
        # REGISTRY (phase 2): one central-bank ledger and one
        # deposit-insurance fund PER COUNTRY. A shared ledger
        # would pool the second entry premiums/reserves with the first entry
        # ones (a payout to one country's depositors drawing on
        # the other's premiums). self.cb / self.dif stay as the
        # the first entry aliases so legacy readers and tests keep
        # working; first-entry-only worlds have exactly one entry,
        # so every figure is identical to the old single ledger.
        from world_sim.country_registry import get_registry, FIRST_ENTRY
        _reg = get_registry(self.cw)
        self.cb_by_country = {cid: CBLedger() for cid in _reg.entries}
        self.dif_by_country = {cid: DepositInsuranceFund()
                               for cid in _reg.entries}
        self.cb = self.cb_by_country[PRIMARY_COUNTRY_ID]
        self.dif = self.dif_by_country[PRIMARY_COUNTRY_ID]
        # Per-bank central bank loan records: bank_id -> amount
        # owed (principal + accrued interest, kept in step with
        # the bank's central_bank_loans field).
        self.cb_loans: Dict[str, float] = {}
        self.distress_days: Dict[str, int] = {}
        self.resolutions: List[Resolution] = []
        self._resolved_bank_ids: set = set()
        self._prev_bank_snapshot: Dict[str, BankSnapshot] = {}
        # Tier A item 10 (bank index, phase-scoped): the
        # operating-bank list for one step, built after
        # base.step() (bank failures land in the base step)
        # and discarded in step()'s finally.  After the base
        # step, no central-bank phase creates a bank or
        # changes a bank's status — resolution closes books
        # but leaves status "failed", premiums and CB loans
        # move cash/equity only, policy and town-credit are
        # reads — so the list is exact for the whole
        # post-base phase sequence.  Direct calls outside a
        # step fall back to the live scan, and pre-index
        # checkpoints lack the attribute (getattr fallback).
        self._step_operating_banks = None
        self.policy_history: List = []  # (day, policy, gov_rate, credit, rent_inf)
        self.policy_rate_value: float = POLICY_BASE
        self.gov_borrowing_rate: float = POLICY_BASE + GOV_BORROWING_SPREAD
        self.policy_rate_by_country: Dict[str, float] = {
            cid: POLICY_BASE for cid in _reg.entries}
        self.gov_borrowing_by_country: Dict[str, float] = {
            cid: POLICY_BASE + GOV_BORROWING_SPREAD
            for cid in _reg.entries}
        self.policy_history_by_country: Dict[str, list] = {
            cid: [] for cid in _reg.entries}
        self._prev_country_treasury: Optional[float] = None
        self._prev_country_treasury_by_country: Dict[str, Optional[float]] = {
            cid: None for cid in _reg.entries}
        self._initial_mean_rent: Optional[float] = None
        self._initial_mean_rent_by_country: Dict[str, Optional[float]] = {
            cid: None for cid in _reg.entries}
        self.days_without_bank: Dict[str, int] = {
            t: 0 for t in self.cw.towns}
        self.mortgages_issued_by_town: Dict[str, int] = {
            t: 0 for t in self.cw.towns}
        self._known_mortgage_ids: set = set()
        self.cb_loans_total: float = 0.0
        self.cb_interest_total: float = 0.0
        self.premiums_total: float = 0.0
        # R3: genuinely unattributed banks (town in neither the
        # registry nor the settlement map) keep the legacy
        # the first entry fallback, but flagged here by bank id — never
        # silent. Keyed by bank id so validate() re-reads cannot
        # duplicate an entry.
        self.unattributed_bank_fallbacks: Dict[str, tuple] = {}
        # Reset the institutions policy hook to baseline at
        # construction, so a previous test/world cannot leak a
        # rate into this run (every registered country, so a
        # previous two-country run cannot leak a rate either).
        for _cid in _reg.entries:
            set_policy_rate(POLICY_BASE, _cid)

    # -- snapshots ------------------------------------------------------
    def _country_registry(self):
        from world_sim.country_registry import get_registry
        return get_registry(self.cw)

    def _bank_country(self, bank) -> str:
        """A bank's country (border core R3): the settlement map
        first (a settlement-town bank belongs to its settlement's
        country — the old code never consulted it and defaulted
        such banks to the first entry), then the registry, then — only
        for genuinely unattributed banks — the legacy the first entry
        fallback, recorded in unattributed_bank_fallbacks."""
        town = getattr(bank, "town", "")
        smap = getattr(self.cw, "settlement_country", None) or {}
        if town in smap:
            return smap[town]
        cid = self._country_registry().country_of_town(town)
        if cid:
            return cid
        fb = getattr(self, "unattributed_bank_fallbacks", None)
        if fb is not None:
            fb[getattr(bank, "entity_id", town)] = (self.day, town, PRIMARY_COUNTRY_ID)
        return PRIMARY_COUNTRY_ID

    def _cb_for(self, country_id: str):
        by = getattr(self, "cb_by_country", None)
        if by is not None and country_id in by:
            return by[country_id]
        return self.cb

    def _dif_for(self, country_id: str):
        by = getattr(self, "dif_by_country", None)
        if by is not None and country_id in by:
            return by[country_id]
        return self.dif

    def _policy_for(self, country_id: str) -> float:
        # Legacy-API rule (see governments.town_grievance): for
        # the first entry the plain attr stays authoritative (direct
        # assignment, as old tests do, must price loans);
        # _update_policy writes both, so the live run agrees.
        if country_id == PRIMARY_COUNTRY_ID:
            return self.policy_rate_value
        by = getattr(self, "policy_rate_by_country", None)
        if by is not None and country_id in by:
            return by[country_id]
        return self.policy_rate_value

    def _country_treasury(self, country_id: str = PRIMARY_COUNTRY_ID) -> float:
        govs = getattr(self.gov, "governments", {}) or {}
        entry = self._country_registry().entries.get(country_id)
        gid = entry.government_id if entry is not None else FIRST_ENTRY.government_id
        country = govs.get(gid)
        return float(country.treasury) if country is not None else 0.0

    def _mean_rent(self, towns=None) -> float:
        # towns=None is the legacy all-stocks mean; a town list
        # scopes the mean to that country's housing stocks.
        stocks = housing_stocks(self.housing)
        if towns is None:
            rents = [s.rent for s in stocks.values()]
        else:
            rents = [stocks[t].rent for t in towns if t in stocks]
        return sum(rents) / len(rents) if rents else 0.0

    def _operating_banks(self):
        # Tier A item 10: step-local list when a step is
        # running, live scan otherwise (see __init__ note).
        # Callers never append to or remove from the returned
        # list (survivors are a filtered copy), so sharing it
        # across the step's phases is safe.
        memo = getattr(self, "_step_operating_banks", None)
        if memo is not None:
            return memo
        return [b for b in self.inst.institutions
                if b.kind == "bank" and b.status == "operating"]

    def _snapshot_banks(self) -> None:
        # Tier A item 10: group families by town once instead
        # of scanning every family for every bank.  Grouping
        # preserves families-dict order within each town, so
        # each bank's family_deposits list is identical to
        # the old per-bank scan's list, in the same order.
        fam_by_town: Dict[str, list] = {}
        for fid, fam in (self.families or {}).items():
            if float(getattr(fam, "deposit", 0.0)) > 0:
                fam_by_town.setdefault(getattr(fam, "town", None),
                                       []).append((fid, float(fam.deposit)))
        snap = {}
        for bank in self.inst.institutions:
            if bank.kind != "bank":
                continue
            # Copy per bank: the grouping is shared across
            # same-town banks, but no snapshot may alias
            # another bank's list if a future reader mutates
            # it.  Copying is still O(families) total.
            fam_deps = list(fam_by_town.get(bank.town, []))
            snap[bank.entity_id] = BankSnapshot(
                entity_id=bank.entity_id, name=bank.name, town=bank.town,
                status=bank.status, cash=float(bank.cash),
                deposits=float(bank.deposits),
                loans_outstanding=float(bank.loans_outstanding),
                equity=float(bank.equity),
                central_bank_loans=float(
                    getattr(bank, "central_bank_loans", 0.0)),
                staff=float(bank.staff), defaults=int(bank.defaults),
                family_deposits=fam_deps)
        self._prev_bank_snapshot = snap

    # -- failure resolution ---------------------------------------------
    def _resolve_failed_bank(self, bank, snap: BankSnapshot) -> Resolution:
        """Resolve one newly failed bank (see module docstring).

        Uses the pre-failure snapshot for deposits, because
        the backbone failure rule overwrites deposits with
        remaining cash.  Closes the bank's books to zero
        after the payout is computed.
        """
        # REGISTRY (phase 2): payout, write-off, and recovery all
        # run on the FAILED bank's own country's fund and ledger.
        _bcountry = self._bank_country(bank)
        _dif = self._dif_for(_bcountry)
        _cb = self._cb_for(_bcountry)
        fund_before = _dif.fund
        family_sum = sum(a for _i, a in snap.family_deposits)
        aggregate = max(0.0, snap.deposits - family_sum)
        result = _dif.payout(snap.family_deposits, aggregate)
        paid = result["payout_paid"]
        _dif.fund -= paid
        _dif.payouts_total += paid
        # Central bank loan write-off.
        cb_written = float(getattr(bank, "central_bank_loans", 0.0))
        if cb_written > 0:
            _cb.loans_outstanding = max(
                0.0, _cb.loans_outstanding - cb_written)
            _cb.writeoffs += cb_written
            self.cb_loans.pop(bank.entity_id, None)
        # Mortgage sale to a surviving operating bank, if one
        # can pay: survivor cash falls, loans rise, fund
        # recovers the purchase price (estate recovery).
        transferred = 0
        transferred_balance = 0.0
        held = 0
        held_balance = 0.0
        recovery = 0.0
        mortgages = getattr(self.housing, "mortgages", {}) or {}
        # Same-country survivors only: a the first entry bank buying an
        # the second entry failed bank's mortgages would move assets
        # across the border with no trade mechanism.
        survivors = [b for b in self._operating_banks()
                     if b.entity_id != bank.entity_id
                     and self._bank_country(b) == _bcountry]
        survivors.sort(key=lambda b: -float(b.cash))
        for mort in list(mortgages.values()):
            if mort.bank_id != bank.entity_id or mort.status != "active":
                continue
            placed = False
            for survivor in survivors:
                if float(survivor.cash) >= float(mort.balance) > 0:
                    survivor.cash -= float(mort.balance)
                    survivor.loans_outstanding += float(mort.balance)
                    _dif.fund += float(mort.balance)
                    _dif.recoveries_total += float(mort.balance)
                    recovery += float(mort.balance)
                    mort.bank_id = survivor.entity_id
                    transferred += 1
                    transferred_balance += float(mort.balance)
                    placed = True
                    break
            if not placed:
                held += 1
                held_balance += float(mort.balance)
        # Close the failed bank's books (see module docstring:
        # shareholders wiped out, liabilities extinguished by
        # payout/loss, so a zero book reconciles).
        bank.cash = 0.0
        bank.loans_outstanding = 0.0
        bank.deposits = 0.0
        bank.equity = 0.0
        bank.central_bank_loans = 0.0
        for loan in getattr(bank, "loans", []) or []:
            if loan.status == "active":
                loan.status = "defaulted"
        res = Resolution(
            bank_id=bank.entity_id, bank_name=bank.name, town=bank.town,
            day=self.day, deposits_at_failure=snap.deposits,
            insured_total=result["insured_total"],
            uninsured_total=result["uninsured_total"],
            payout_paid=paid, payout_shortfall=result["payout_shortfall"],
            fund_before=fund_before, fund_after=_dif.fund,
            loans_written_off=snap.loans_outstanding,
            cb_loan_written_off=cb_written,
            mortgages_transferred=transferred,
            mortgages_transferred_balance=transferred_balance,
            mortgages_held=held, mortgages_held_balance=held_balance,
            staff_displaced=snap.staff, recovery_total=recovery)
        self.resolutions.append(res)
        self._resolved_bank_ids.add(bank.entity_id)
        self.events.append(
            f"Day {self.day}: BANK RESOLUTION: {bank.name} in "
            f"{bank.town} failed (deposits at failure "
            f"${snap.deposits:,.2f}); insured "
            f"${result['insured_total']:,.2f}, uninsured "
            f"${result['uninsured_total']:,.2f}, payout "
            f"${paid:,.2f} from deposit insurance fund "
            f"(shortfall ${result['payout_shortfall']:,.2f}); "
            f"institution loans ${snap.loans_outstanding:,.2f} "
            f"written off; mortgages transferred {transferred} "
            f"(${transferred_balance:,.2f}), held {held} "
            f"(${held_balance:,.2f}); staff displaced "
            f"{snap.staff:.0f}")
        return res

    def _process_failures(self) -> None:
        for bank in list(self.inst.institutions):
            if bank.kind != "bank" or bank.status != "failed":
                continue
            if bank.entity_id in self._resolved_bank_ids:
                continue
            snap = self._prev_bank_snapshot.get(bank.entity_id)
            if snap is None:
                # Bank failed before any snapshot (e.g. a test
                # that inserts a failed bank directly): use its
                # current (post-failure) figures as the snapshot,
                # which understates deposits — reported as such
                # by the caller, and tested only for the payout
                # arithmetic, not for a full run figure.
                fam_deps = [(fid, float(fam.deposit))
                            for fid, fam in (self.families or {}).items()
                            if getattr(fam, "town", None) == bank.town
                            and float(getattr(fam, "deposit", 0.0)) > 0]
                snap = BankSnapshot(
                    entity_id=bank.entity_id, name=bank.name,
                    town=bank.town, status=bank.status,
                    cash=float(bank.cash), deposits=float(bank.deposits),
                    loans_outstanding=float(bank.loans_outstanding),
                    equity=float(bank.equity),
                    central_bank_loans=float(
                        getattr(bank, "central_bank_loans", 0.0)),
                    staff=float(bank.staff), defaults=int(bank.defaults),
                    family_deposits=fam_deps)
            self._resolve_failed_bank(bank, snap)

    # -- premiums, lender of last resort ---------------------------------
    def _collect_premiums(self) -> None:
        for bank in self._operating_banks():
            _dif = self._dif_for(self._bank_country(bank))
            due = _dif.premium_due(float(bank.deposits))
            if due <= 0:
                continue
            paid = min(due, max(0.0, float(bank.cash)))
            if paid <= 0:
                _dif.premium_shortfall_total += due
                continue
            bank.cash -= paid
            bank.equity -= paid
            _dif.fund += paid
            _dif.premiums_total += paid
            self.premiums_total += paid
            if paid < due:
                _dif.premium_shortfall_total += (due - paid)

    def _process_cb_loans(self) -> None:
        """Accrue interest, repay, and lend (see docstring)."""
        for bank in self._operating_banks():
            # REGISTRY (phase 2): interest and lending run on the
            # bank's own country's ledger at its own policy rate.
            _bcountry = self._bank_country(bank)
            _cb = self._cb_for(_bcountry)
            _rate = self._policy_for(_bcountry)
            # Accrue interest on the outstanding balance.
            owed = self.cb_loans.get(bank.entity_id, 0.0)
            if owed > 0:
                interest = owed * _rate / 360.0
                if interest > 0:
                    bank.central_bank_loans = float(
                        getattr(bank, "central_bank_loans", 0.0)) + interest
                    bank.equity -= interest
                    self.cb_loans[bank.entity_id] = owed + interest
                    _cb.loans_outstanding += interest
                    _cb.interest_accrued += interest
                    self.cb_interest_total += interest
            # Repay if cash is comfortably above the floor.
            owed = self.cb_loans.get(bank.entity_id, 0.0)
            if owed > 0 and float(bank.cash) > CB_LOAN_REPAY_CASH_FLOOR:
                repay = min(owed, float(bank.cash) - CB_LOAN_REPAY_CASH_FLOOR)
                if repay > 0:
                    bank.cash -= repay
                    bank.central_bank_loans = max(
                        0.0, float(getattr(bank, "central_bank_loans", 0.0))
                        - repay)
                    self.cb_loans[bank.entity_id] = owed - repay
                    _cb.loans_outstanding = max(
                        0.0, _cb.loans_outstanding - repay)
                    _cb.reserves += repay
                    if self.cb_loans[bank.entity_id] <= 1e-9:
                        self.cb_loans.pop(bank.entity_id, None)
            # Lend to a distressed bank.
            distressed = is_distressed(float(bank.cash), float(bank.equity),
                                       float(bank.deposits))
            if distressed:
                self.distress_days[bank.entity_id] = \
                    self.distress_days.get(bank.entity_id, 0) + 1
            else:
                self.distress_days[bank.entity_id] = 0
            if distressed:
                outstanding = self.cb_loans.get(bank.entity_id, 0.0)
                room = CB_LOAN_MAX_OUTSTANDING - outstanding
                need = max(0.0, CB_LOAN_CASH_TARGET - float(bank.cash))
                amount = min(room, need, _cb.reserves)
                if amount > 0:
                    bank.cash += amount
                    bank.central_bank_loans = float(
                        getattr(bank, "central_bank_loans", 0.0)) + amount
                    self.cb_loans[bank.entity_id] = outstanding + amount
                    _cb.loans_outstanding += amount
                    _cb.reserves -= amount
                    self.cb_loans_total += amount
                    self.events.append(
                        f"Day {self.day}: LENDER OF LAST RESORT: "
                        f"central bank lends ${amount:,.2f} to "
                        f"{bank.name} in {bank.town} at policy "
                        f"{_rate:.2%} (cash was "
                        f"${float(bank.cash) - amount:,.2f}, equity "
                        f"${float(bank.equity):,.2f}, deposits "
                        f"${float(bank.deposits):,.2f})")

    def _update_policy(self) -> None:
        # Pre-registry checkpoints lack the per-country dicts;
        # rebuild them from the legacy single-value attrs.
        if not hasattr(self, "_initial_mean_rent_by_country"):
            self._initial_mean_rent_by_country = {
                PRIMARY_COUNTRY_ID: self._initial_mean_rent}
            self._prev_country_treasury_by_country = {
                PRIMARY_COUNTRY_ID: self._prev_country_treasury}
            self.policy_rate_by_country = {
                PRIMARY_COUNTRY_ID: self.policy_rate_value}
            self.gov_borrowing_by_country = {
                PRIMARY_COUNTRY_ID: self.gov_borrowing_rate}
            self.policy_history_by_country = {
                PRIMARY_COUNTRY_ID: list(self.policy_history)}
        # REGISTRY (phase 2): one policy per country, from that
        # country's banks, rents, distress, and treasury only.
        # The old global computation is exactly the first entry entry's
        # computation (same banks, same rents, same treasury).
        reg = self._country_registry()
        for entry in reg.entries.values():
            cid = entry.country_id
            banks = [b for b in self._operating_banks()
                     if self._bank_country(b) == cid]
            total_loans = sum(float(b.loans_outstanding) for b in banks)
            total_deposits = sum(float(b.deposits) for b in banks)
            credit_ratio = (total_loans / total_deposits
                            if total_deposits > 0 else 0.0)
            mean_rent = self._mean_rent(entry.towns)
            init = self._initial_mean_rent_by_country.get(cid)
            if init is None:
                self._initial_mean_rent_by_country[cid] = mean_rent
                init = mean_rent
            rent_inflation = 0.0
            if init:
                rent_inflation = mean_rent / init - 1.0
            distressed = sum(1 for b in banks
                             if is_distressed(float(b.cash), float(b.equity),
                                              float(b.deposits)))
            treasury = self._country_treasury(cid)
            deficit_proxy = 0.0
            prev = self._prev_country_treasury_by_country.get(cid)
            if prev is not None:
                deficit_proxy = max(0.0, prev - treasury) / 1000.0
            self._prev_country_treasury_by_country[cid] = treasury
            policy = policy_rate(credit_ratio, rent_inflation, distressed,
                                 deficit_proxy)
            self.policy_rate_by_country[cid] = policy
            self.gov_borrowing_by_country[cid] = policy + GOV_BORROWING_SPREAD
            set_policy_rate(policy, cid)
            self.policy_history_by_country[cid].append(
                (self.day, policy, self.gov_borrowing_by_country[cid],
                 credit_ratio, rent_inflation))
            if cid == PRIMARY_COUNTRY_ID:
                # Legacy single-value attrs + history shape.
                self._initial_mean_rent = init
                self._prev_country_treasury = treasury
                self.policy_rate_value = policy
                self.gov_borrowing_rate = policy + GOV_BORROWING_SPREAD
                self.policy_history.append(
                    (self.day, policy, self.gov_borrowing_rate, credit_ratio,
                     rent_inflation))

    def _track_town_credit(self) -> None:
        operating_towns = {b.town for b in self._operating_banks()}
        for town in self.cw.towns:
            if town in operating_towns:
                self.days_without_bank[town] = 0
            else:
                self.days_without_bank[town] += 1
        mortgages = getattr(self.housing, "mortgages", {}) or {}
        for mort in mortgages.values():
            if mort.entity_id in self._known_mortgage_ids:
                continue
            self._known_mortgage_ids.add(mort.entity_id)
            town = None
            fam = (self.families or {}).get(
                getattr(mort, "borrower_family_id", ""), None)
            if fam is not None:
                town = getattr(fam, "town", None)
            if town in self.mortgages_issued_by_town:
                self.mortgages_issued_by_town[town] += 1

    # -- daily step -------------------------------------------------------
    def step(self) -> None:
        self._snapshot_banks()
        self.day = self.base.day + 1
        self.base.step()
        self.day = self.base.day
        # Tier A item 10: build the step's operating-bank list
        # once, after the base step (failures land there), and
        # discard it in the finally.  See __init__ note for
        # why the post-base phases cannot change the set.
        self._step_operating_banks = [
            b for b in self.inst.institutions
            if b.kind == "bank" and b.status == "operating"]
        try:
            self._process_failures()
            self._collect_premiums()
            self._process_cb_loans()
            self._update_policy()
            self._track_town_credit()
        finally:
            self._step_operating_banks = None

    def run(self, days: int) -> "CentralBankWorld":
        for _ in range(days):
            self.step()
        return self

    # -- totals -----------------------------------------------------------
    @property
    def total_payouts(self) -> float:
        return sum(r.payout_paid for r in self.resolutions)

    @property
    def total_uninsured(self) -> float:
        return sum(r.uninsured_total for r in self.resolutions)

    @property
    def failed_banks(self):
        return [b for b in self.inst.institutions
                if b.kind == "bank" and b.status == "failed"]

    def validate(self):
        checks: List[str] = []
        gaps: List[str] = []
        passed, base_checks, base_gaps = self.base.validate()
        checks.extend(base_checks)
        gaps.extend(base_gaps)
        if not self.cb.balance_reconciles():
            gaps.append(
                f"central bank ledger does not reconcile: reserves "
                f"${self.cb.reserves:,.2f} + loans "
                f"${self.cb.loans_outstanding:,.2f} != seed "
                f"${CB_RESERVES_SEED:,.2f} + interest "
                f"${self.cb.interest_accrued:,.2f} - writeoffs "
                f"${self.cb.writeoffs:,.2f}")
        else:
            checks.append(
                f"central bank reconciles: reserves "
                f"${self.cb.reserves:,.2f} + loans "
                f"${self.cb.loans_outstanding:,.2f} = seed "
                f"${CB_RESERVES_SEED:,.2f} + interest "
                f"${self.cb.interest_accrued:,.2f} - writeoffs "
                f"${self.cb.writeoffs:,.2f}")
        if not self.dif.balance_reconciles():
            gaps.append(
                f"deposit insurance fund does not reconcile: fund "
                f"${self.dif.fund:,.2f} != premiums "
                f"${self.dif.premiums_total:,.2f} - payouts "
                f"${self.dif.payouts_total:,.2f} + recoveries "
                f"${self.dif.recoveries_total:,.2f}")
        else:
            checks.append(
                f"deposit insurance fund reconciles: fund "
                f"${self.dif.fund:,.2f} = premiums "
                f"${self.dif.premiums_total:,.2f} - payouts "
                f"${self.dif.payouts_total:,.2f} + recoveries "
                f"${self.dif.recoveries_total:,.2f}")
        # REGISTRY (phase 2): the same two reconciliations for
        # every non-the first entry country's ledger and fund (the first entry
        # rows above keep their legacy text).
        for _cid, _cb in getattr(self, "cb_by_country", {}).items():
            if _cid == PRIMARY_COUNTRY_ID:
                continue
            if not _cb.balance_reconciles():
                gaps.append(
                    f"central bank ({_cid}) ledger does not reconcile")
            else:
                checks.append(f"central bank ({_cid}) reconciles")
        for _cid, _df in getattr(self, "dif_by_country", {}).items():
            if _cid == PRIMARY_COUNTRY_ID:
                continue
            if not _df.balance_reconciles():
                gaps.append(
                    f"deposit insurance fund ({_cid}) does not reconcile")
            else:
                checks.append(f"deposit insurance fund ({_cid}) reconciles")
        # Central bank loans on banks must match the ledger total,
        # PER COUNTRY (the old global sum would count the second entry
        # banks' loans against the first entry ledger).
        for _cid in self._country_registry().entries:
            _cb = self._cb_for(_cid)
            bank_cb_total = sum(float(getattr(b, "central_bank_loans", 0.0))
                                for b in self.inst.institutions
                                if b.kind == "bank" and b.status == "operating"
                                and self._bank_country(b) == _cid)
            if abs(bank_cb_total - _cb.loans_outstanding) > 1.0:
                gaps.append(
                    f"central bank loans on banks ${bank_cb_total:,.2f} != "
                    f"ledger ${self.cb.loans_outstanding:,.2f}"
                    if _cid == PRIMARY_COUNTRY_ID else
                    f"central bank loans ({_cid}) on banks "
                    f"${bank_cb_total:,.2f} != ledger "
                    f"${_cb.loans_outstanding:,.2f}")
            else:
                checks.append(
                    f"central bank loans on operating banks "
                    f"${bank_cb_total:,.2f} = ledger "
                    f"${self.cb.loans_outstanding:,.2f}"
                    if _cid == PRIMARY_COUNTRY_ID else
                    f"central bank loans ({_cid}) on operating banks "
                    f"${bank_cb_total:,.2f} = ledger "
                    f"${_cb.loans_outstanding:,.2f}")
        for res in self.resolutions:
            checks.append(
                f"resolution day {res.day}: {res.bank_name} in "
                f"{res.town}: deposits ${res.deposits_at_failure:,.2f}, "
                f"insured ${res.insured_total:,.2f}, uninsured "
                f"${res.uninsured_total:,.2f}, payout "
                f"${res.payout_paid:,.2f}, shortfall "
                f"${res.payout_shortfall:,.2f}, mortgages "
                f"transferred {res.mortgages_transferred}, held "
                f"{res.mortgages_held}")
        checks.append(
            f"central bank: policy {self.policy_rate_value:.2%}, "
            f"gov borrowing {self.gov_borrowing_rate:.2%}, "
            f"fund ${self.dif.fund:,.2f}, premiums "
            f"${self.dif.premiums_total:,.2f}, payouts "
            f"${self.total_payouts:,.2f}, resolutions "
            f"{len(self.resolutions)}, CB loans outstanding "
            f"${self.cb.loans_outstanding:,.2f}")
        return len(gaps) == 0, checks, gaps

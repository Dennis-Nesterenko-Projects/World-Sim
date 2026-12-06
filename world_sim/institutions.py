"""Emergent institutions for World-Sim, starting with banks/credit.

This is NOT a hardcoded Bank type with a fixed rate and a preset
placement.  It follows the same emergence pattern as enterprises,
factions and academia in the existing generator / construction
worlds, applied one level up: model the problem, then a
proto-practice, then formalisation, then a life cycle.

PROBLEM -> PROTO-PRACTICE -> FORMALISATION -> LIFE CYCLE
----------------------------------------------------------
* Problem (bank): enterprises hold idle cash while construction
  sites stall for sponsor funding.  The binding constraint in every
  previous run is sponsor cash / tools / materials, and construction
  sites stall for days; at the same time operating margins
  accumulate as company cash.  That surplus + shortage pair is the
  problem a credit institution solves.
* Proto-practice (bank): merchants / enterprises in a town lend
  informally to stalled sites.  A proto-bank is tracked per town
  with: days the problem was present, informal transaction
  count (stalled sites served per day), capital pooled
  informally (a share of that town's daily operating margins),
  and the town authority's trust.  Nothing is a bank yet.
* Formalisation (bank): only when ALL documented thresholds are
  met for a town does the proto-practice apply for a charter
  from the appropriate government level (town, via the
  governments layer's routed-permit machinery).  Only on an
  approved charter does it enter a premises-building phase
  (materials / cost / days, stalled if materials are short),
  and only when the premises are complete does it become an
  operating bank, with staff drawn from the town labour pool
  (hired only up to the free pool, so the ledger still
  reconciles), written rules, members (depositors), and a
  legitimacy score.
* Life cycle (bank): an operating bank takes deposits only
  from its own premises-era balances (the construction-capital
  deposit leg is deleted with the pool; deposits grow only via
  loan repayments returning cash to the bank), makes loans (to
  stalled construction sites in its town, recorded with
  principal, term, rate, borrower site and town grievance at
  origination), collects repayments (principal + interest, paid
  from the borrower's company or the site's sponsor), and can
  default and fail.  Interest EMERGES from capital supply vs
  borrowing demand (see interest_rate below), it
  is not a constant.  A default reduces bank equity; if
  equity falls below zero the bank fails, depositors lose
  the shortfall between deposits and remaining cash, staff
  are released, and the failure is logged with its ripple
  (legitimacy of other banks, town grievance via the
  construction world's applicant grievance is NOT faked:
  the failure event itself is the ripple record, and the
  town's construction stalls resume).

The same engine is used for a second institution kind, a
formal union (see below), to prove generality: a union is
not a preset "Union" enterprise, it is an emergent workforce
group that formalises when workforce size, grievance,
displaced workers and repeated high-grievance days cross
thresholds.  It collects dues, builds a strike/support fund,
and pays support to displaced workers in its town, which
lowers those workers' grievance and resentment measurably.

NAMES are generated from function + town + cause, exactly
like factions (sector -- town -- cause).  Two banks in
different towns therefore get different names, and no bank
name comes from a preset list.

CHARTER: a bank or union without an approved government
charter does NOT operate as a formal institution.  It may
exist only as an informal proto-practice.  Charters use
GovernmentsWorld._new_routed, i.e. the same routed-permit
machinery as county / state / country facilities, at town
level for a single-town institution.

MONEY CONSERVATION (banks): deposits are NOT deducted from
construction capital (the pool leg is deleted with the pool);
a loan disbursement adds its principal to the borrower's site
sponsor (company cash or government treasury -- the borrower
can now pay site costs); a repayment deducts principal +
interest from the borrower's company (or the site's sponsor)
and adds it to bank cash, with the interest portion added to
bank equity. A default removes the remaining principal from
loans outstanding and from equity, with no cash movement.
Hence at all times: bank cash + loans outstanding =
deposits + equity (up to rounding), i.e. loans <=
deposits + equity.  Validation checks this, and the run
summary reports the balance sheet.

NO ROLLBACK, no LLM call, no voting, no hardcoded ethnic /
union names (the word "union" here is a function label for
a formalised workforce institution, not a preset template
with fixed members or demands -- its members, town, cause
and fund all come from the town's actual workforce and
grievance), no families/dynasties, no god-mode notes, no
second country.
"""

from __future__ import annotations
from world_sim.neutral_gen import (
    PRIMARY_COUNTRY_ID,
)

import random
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from world_sim.country_registry import FIRST_ENTRY
from world_sim.governments import GovernmentsWorld

# REGISTRY (D8 step 10): views onto the first entry entry, not literals.
TOWNS = FIRST_ENTRY.towns
TOWN_POPULATION = FIRST_ENTRY.town_population

# --- bank proto -> formal thresholds (documented, not hidden) ---
BANK_PROTO_DAYS = 10          # days the surplus+shortage problem was present
BANK_PROTO_TRANSACTIONS = 15  # informal loans (stalled sites served)
BANK_PROTO_CAPITAL = 1500.0   # $ pooled informally before formalisation
BANK_TRUST_MIN = 0.50
BANK_MIN_OPERATIONS = 5       # operating enterprises in town (depositors exist)
BANK_STAFF = 10.0
BANK_PREMISES_DAYS = 4
BANK_PREMISES_MATERIALS = {"lumber": 20.0, "metal": 15.0,
                           "housing_material": 25.0}
BANK_PREMISES_COST = 1000.0
BANK_FAILURE_EQUITY = 0.0     # equity below this -> bank fails
# --- union proto -> formal thresholds ---
UNION_PROTO_DAYS = 7
UNION_MIN_WORKFORCE = 120.0
UNION_GRIEVANCE_MIN = 0.55
UNION_MIN_DISPLACED = 20.0
UNION_STAFF = 5.0
UNION_PREMISES_DAYS = 3
UNION_PREMISES_MATERIALS = {"lumber": 10.0, "metal": 5.0,
                            "housing_material": 10.0}
UNION_PREMISES_COST = 300.0
UNION_DUES_PER_MEMBER = 0.50  # $/member/day
UNION_SUPPORT_PER_DISPLACED = 1.0  # $/displaced worker/day, from the fund

LOAN_TERM_DAYS = 20
LOAN_MAX = 4000.0


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


def generated_name(function: str, town: str, cause: str) -> str:
    """Generated institution name: function -- town -- cause.

    No preset list: the same function in a different town, or
    for a different cause, gets a different name.
    """
    return f"{function} — {town} — {cause}"


# CENTRAL BANK HOOK (minimal, backward-compatible): the central
# bank layer (world_sim/central_bank.py) sets the policy rate
# through set_policy_rate() after each backbone day, and the
# rate applies to loan originations on the NEXT backbone day
# (the same one-day lag as the transport visitor factor and
# the demographics health factor).  The baseline policy rate
# is 0.03, at which the formula below is exactly the original
# one, so every earlier run and test is unchanged.
POLICY_RATE_BASELINE = 0.03
# REGISTRY (phase 2): one policy rate per country. The legacy
# single-value behavior is the PRIMARY_COUNTRY_ID key; a country with no
# key set reads the baseline, exactly as the old global did
# before its central bank first set it.
_POLICY_RATE: Dict[str, float] = {PRIMARY_COUNTRY_ID: POLICY_RATE_BASELINE}


def set_policy_rate(rate: float, country: str = PRIMARY_COUNTRY_ID) -> None:
    """Set the central bank policy rate used by interest_rate()."""
    _POLICY_RATE[country] = float(rate)




def interest_rate(borrowing_demand: float, supply: float,
                  country: str = PRIMARY_COUNTRY_ID) -> float:
    """Interest rate emerging from capital supply vs demand,
    shifted by the central bank policy rate.

    Base rate = 0.03 + 0.15 * demand / (demand + supply),
    floored at 0.03 and capped at 0.25 (original formula; see
    the original docstring reasoning for the share form).  The
    lending rate is then base + (policy rate - 0.03), clamped
    to [0.03, 0.30]: at the baseline policy rate of 0.03 the
    result is exactly the original rate, and a policy move of
    +0.05 moves every new loan's rate by +0.05.  It is a
    per-loan total rate over the loan term, not an annual
    rate, and it is recorded at origination for each loan, so
    the run shows the rate moving with policy.
    """
    total = borrowing_demand + max(0.0, supply)
    share = borrowing_demand / total if total > 0 else 0.0
    base = min(0.25, max(0.03, 0.03 + 0.15 * share))
    _rate = _POLICY_RATE.get(country, POLICY_RATE_BASELINE)
    return round(min(0.30, max(0.03, base + (_rate - POLICY_RATE_BASELINE))), 4)


@dataclass
class Loan:
    entity_id: str
    bank_id: str
    town: str
    borrower_site_id: str
    borrower_site_name: str
    principal: float
    remaining: float
    rate: float
    term: int = LOAN_TERM_DAYS
    age: int = 0
    repaid_principal: float = 0.0
    interest_paid: float = 0.0
    delinquent_days: int = 0
    status: str = "active"  # active | repaid | defaulted
    originated_day: int = 0
    funded_opening_recorded: bool = False


@dataclass
class ProtoInstitution:
    kind: str  # "bank" | "union"
    town: str
    function: str
    cause: str
    first_day: int
    active_days: int = 0
    transactions: int = 0
    capital_pooled: float = 0.0
    last_active_day: int = 0
    charter_app_id: Optional[str] = None
    charter_status: str = "none"  # none | pending | approved | denied
    charter_day: Optional[int] = None
    denied_day: Optional[int] = None
    blocked_reasons: List[str] = field(default_factory=list)

    @property
    def name(self) -> str:
        return generated_name(self.function, self.town, self.cause)


@dataclass
class Institution:
    entity_id: str
    kind: str
    function: str
    cause: str
    town: str
    name: str
    status: str = "building"  # building | operating | failed | dissolved
    proto_first_day: int = 0
    charter_day: Optional[int] = None
    formed_day: Optional[int] = None
    staff: float = 0.0
    staff_lab: float = 0.0
    staff_skilled: float = 0.0
    premises_days_remaining: int = 0
    premises_total_days: int = 0
    premises_materials_total: Dict[str, float] = field(default_factory=dict)
    premises_materials_done: Dict[str, float] = field(default_factory=dict)
    premises_cost: float = 0.0
    premises_stalled_days: int = 0
    legitimacy: float = 0.60
    rules: Dict[str, float] = field(default_factory=dict)
    members: float = 0.0
    # Bank balance sheet.
    deposits: float = 0.0
    equity: float = 0.0
    cash: float = 0.0
    loans_outstanding: float = 0.0
    # HOOK (companies/exchange layer): shares held by a bank, at
    # last trade value.  A bank that buys shares converts cash
    # into a share asset, so the balance sheet is cash + loans +
    # share assets = deposits + equity.  Absent the exchange
    # layer this stays 0 and the original identity is unchanged.
    share_assets: float = 0.0
    # HOOK (central bank layer): loans from the central bank
    # (lender of last resort), principal plus accrued interest.
    # The balance sheet becomes cash + loans + share assets =
    # deposits + equity + central_bank_loans.  Absent the
    # central bank layer this stays 0 and the original identity
    # is unchanged.
    central_bank_loans: float = 0.0
    loans: List[Loan] = field(default_factory=list)
    defaults: int = 0
    default_loss_total: float = 0.0
    depositor_loss_total: float = 0.0
    rate_history: List[Tuple[int, float]] = field(default_factory=list)
    # Union fund.
    fund: float = 0.0
    dues_total: float = 0.0
    support_paid_total: float = 0.0
    low_grievance_days: int = 0
    # HL1 holder lane: per-institution physical stocks, keyed by
    # good ("food" is written by the food layer's institution
    # fills; before this lane the field did not exist and the
    # food layer's write was swallowed by a try/except).  procured
    # is the cumulative filled amount per good.
    stocks: Dict[str, float] = field(default_factory=dict)
    procured: Dict[str, float] = field(default_factory=dict)

    def balance_reconciles(self, tol: float = 1.0) -> bool:
        if self.kind != "bank":
            return True
        return abs((self.cash + self.loans_outstanding + self.share_assets)
                   - (self.deposits + self.equity
                      + self.central_bank_loans)) <= tol


@dataclass
class InstEvent:
    day: int
    kind: str
    name: str
    reason: str


class InstitutionsWorld:
    """GovernmentsWorld plus emergent institutions (banks, unions)."""

    def __init__(self, seed: int = 20261024, countries=None):
        self.seed = seed
        self.day = 0
        self.gov = GovernmentsWorld(seed=seed, countries=countries)
        self.rng = random.Random(seed + 7)
        self.protos: Dict[Tuple[str, str], ProtoInstitution] = {}
        self.institutions: List[Institution] = []
        self.events: List[InstEvent] = []
        self.blocked: List[str] = []
        self.loan_funded_openings: List[Dict] = []
        self._counter = 0
        self._loan_counter = 0

    # -- helpers ------------------------------------------------------
    @property
    def uw(self):
        return self.gov.unified

    @property
    def cw(self):
        return self.gov.unified.cw

    def _next_id(self, prefix: str) -> str:
        self._counter += 1
        return f"{prefix}_{self._counter:03d}"

    def _town_margins(self, town: str) -> float:
        return sum(e.capacity * e.margin for e in self.cw.operations.values()
                   if e.town == town and e.kind not in ("generator", "distributor"))

    def _town_workforce(self, town: str) -> float:
        return self.cw.town_workforce(town)

    def _displaced_in_town(self, town: str) -> float:
        return sum(g.size for g in self.cw.displaced if g.location == town)

    def _hire_staff(self, town: str, staff: float) -> Tuple[float, float]:
        """Hire up to the free pool, split 70/30, so the ledger
        still reconciles (employed up, free down by the same amount)."""
        led = self.cw.ledgers[town]
        free_lab, free_sk = led.free_lab, led.free_skilled
        want_lab, want_sk = staff * 0.70, staff * 0.30
        lab = min(want_lab, free_lab)
        sk = min(want_sk, free_sk)
        led.employed_lab += lab
        led.employed_skilled += sk
        return lab, sk

    def _release_staff(self, town: str, lab: float, sk: float) -> None:
        led = self.cw.ledgers[town]
        led.employed_lab = max(0.0, led.employed_lab - lab)
        led.employed_skilled = max(0.0, led.employed_skilled - sk)

    def _get_or_make_proto(self, kind: str, town: str, function: str,
                           cause: str) -> ProtoInstitution:
        key = (kind, town)
        proto = self.protos.get(key)
        if proto is None:
            proto = ProtoInstitution(kind=kind, town=town, function=function,
                                     cause=cause, first_day=self.day,
                                     last_active_day=self.day)
            self.protos[key] = proto
            self.events.append(InstEvent(
                self.day, "proto_started", proto.name,
                f"proto-{kind} practice in {town}: cause {cause}"))
        return proto

    def _bank_for_town(self, town: str) -> Optional[Institution]:
        for inst in self.institutions:
            if inst.kind == "bank" and inst.town == town \
                    and inst.status in ("building", "operating"):
                return inst
        return None

    def _union_for_town(self, town: str) -> Optional[Institution]:
        for inst in self.institutions:
            if inst.kind == "union" and inst.town == town \
                    and inst.status in ("building", "operating"):
                return inst
        return None

    # -- proto tracking ----------------------------------------------
    def _update_bank_protos(self) -> None:
        for town in TOWNS:
            if self._bank_for_town(town) is not None:
                continue
            proto = self.protos.get(("bank", town))
            stalled = [s for s in self.cw.sites.values() if s.town == town]
            margins = self._town_margins(town)
            ops = sum(1 for e in self.cw.operations.values() if e.town == town)
            trust = self.cw.authorities[town].trust
            problem = len(stalled) >= 1 and margins > 0
            if problem:
                if proto is None:
                    proto = self._get_or_make_proto(
                        "bank", town, "Credit", "Capital Shortage")
                proto.active_days += 1
                proto.transactions += len(stalled)
                proto.capital_pooled += min(300.0, margins * 0.10)
                proto.last_active_day = self.day
            # Blocked log: why this town's proto has NOT formalised.
            if proto is not None and proto.charter_status in ("none",):
                missing = []
                if proto.active_days < BANK_PROTO_DAYS:
                    missing.append(f"active days {proto.active_days} < {BANK_PROTO_DAYS}")
                if proto.transactions < BANK_PROTO_TRANSACTIONS:
                    missing.append(f"transactions {proto.transactions} < {BANK_PROTO_TRANSACTIONS}")
                if proto.capital_pooled < BANK_PROTO_CAPITAL:
                    missing.append(f"pooled ${proto.capital_pooled:,.0f} < ${BANK_PROTO_CAPITAL:,.0f}")
                if trust < BANK_TRUST_MIN:
                    missing.append(f"trust {trust:.2f} < {BANK_TRUST_MIN}")
                if ops < BANK_MIN_OPERATIONS:
                    missing.append(f"operations {ops} < {BANK_MIN_OPERATIONS}")
                if missing:
                    reason = (f"day {self.day} bank proto {town}: not formalised: "
                              + "; ".join(missing))
                    proto.blocked_reasons.append(reason)
                    self.blocked.append(reason)
            # Formalisation: all thresholds, no charter yet, cooldown passed.
            if proto is not None and proto.charter_status == "none" \
                    and proto.active_days >= BANK_PROTO_DAYS \
                    and proto.transactions >= BANK_PROTO_TRANSACTIONS \
                    and proto.capital_pooled >= BANK_PROTO_CAPITAL \
                    and trust >= BANK_TRUST_MIN and ops >= BANK_MIN_OPERATIONS \
                    and (proto.denied_day is None or self.day >= proto.denied_day + 5):
                self._request_charter(proto)

    def _update_union_protos(self) -> None:
        for town in TOWNS:
            if self._union_for_town(town) is not None:
                continue
            proto = self.protos.get(("union", town))
            workforce = self._town_workforce(town)
            grievance = self.cw.town_grievance(town)
            displaced = self._displaced_in_town(town)
            # An emergent group in this town also counts as a
            # high-grievance workforce signal (unified engine).
            emergent_here = any(
                g.location == town for g in self.uw.engine.active.values())
            problem = (workforce >= UNION_MIN_WORKFORCE
                       and grievance >= UNION_GRIEVANCE_MIN
                       and (displaced >= UNION_MIN_DISPLACED or emergent_here))
            if problem:
                if proto is None:
                    cause = "Wage Pressure" if grievance < 0.80 else "Shortage"
                    proto = self._get_or_make_proto(
                        "union", town, "Labour", cause)
                proto.active_days += 1
                proto.transactions += 1
                proto.capital_pooled += workforce * 0.05
                proto.last_active_day = self.day
            if proto is not None and proto.charter_status == "none":
                missing = []
                if proto.active_days < UNION_PROTO_DAYS:
                    missing.append(f"active days {proto.active_days} < {UNION_PROTO_DAYS}")
                if workforce < UNION_MIN_WORKFORCE:
                    missing.append(f"workforce {workforce:.0f} < {UNION_MIN_WORKFORCE}")
                if grievance < UNION_GRIEVANCE_MIN:
                    missing.append(f"grievance {grievance:.2f} < {UNION_GRIEVANCE_MIN}")
                if displaced < UNION_MIN_DISPLACED and not emergent_here:
                    missing.append(f"displaced {displaced:.0f} < {UNION_MIN_DISPLACED} and no emergent group")
                if missing:
                    reason = (f"day {self.day} union proto {town}: not formalised: "
                              + "; ".join(missing))
                    proto.blocked_reasons.append(reason)
                    self.blocked.append(reason)
            if proto is not None and proto.charter_status == "none" \
                    and proto.active_days >= UNION_PROTO_DAYS \
                    and workforce >= UNION_MIN_WORKFORCE \
                    and grievance >= UNION_GRIEVANCE_MIN \
                    and (displaced >= UNION_MIN_DISPLACED or emergent_here) \
                    and (proto.denied_day is None or self.day >= proto.denied_day + 5):
                self._request_charter(proto)

    # -- charter / premises -------------------------------------------
    def _request_charter(self, proto: ProtoInstitution) -> None:
        output = "credit" if proto.kind == "bank" else "labour"
        sector = "Finance" if proto.kind == "bank" else "Labour"
        staff = BANK_STAFF if proto.kind == "bank" else UNION_STAFF
        app = self.gov._new_routed(
            f"{proto.name} Charter", (proto.town,), "town_facility",
            output, sector, 0.05 if proto.kind == "bank" else 0.10,
            staff, 1.0)
        proto.charter_app_id = app.entity_id
        proto.charter_status = "pending"
        self.events.append(InstEvent(
            self.day, "charter_applied", proto.name,
            f"charter applied at town level to {app.authority_name}: "
            f"proto active {proto.active_days} days, {proto.transactions} "
            f"transactions, pooled ${proto.capital_pooled:,.0f}, "
            f"decision day {app.decision_day}"))

    def _process_charters(self) -> None:
        for proto in list(self.protos.values()):
            if proto.charter_status != "pending" or proto.charter_app_id is None:
                continue
            app = next((a for a in self.gov.routed_permits
                        if a.entity_id == proto.charter_app_id), None)
            if app is None or app.status in ("pending", "delayed"):
                continue
            if app.status in ("approved", "approved_with_conditions"):
                proto.charter_status = "approved"
                proto.charter_day = self.day
                staff = BANK_STAFF if proto.kind == "bank" else UNION_STAFF
                mats = dict(BANK_PREMISES_MATERIALS if proto.kind == "bank"
                            else UNION_PREMISES_MATERIALS)
                cost = BANK_PREMISES_COST if proto.kind == "bank" else UNION_PREMISES_COST
                inst = Institution(
                    entity_id=self._next_id("inst"),
                    kind=proto.kind, function=proto.function, cause=proto.cause,
                    town=proto.town, name=proto.name, status="building",
                    proto_first_day=proto.first_day, charter_day=self.day,
                    staff=staff,
                    premises_days_remaining=(
                        BANK_PREMISES_DAYS if proto.kind == "bank"
                        else UNION_PREMISES_DAYS),
                    premises_total_days=(
                        BANK_PREMISES_DAYS if proto.kind == "bank"
                        else UNION_PREMISES_DAYS),
                    premises_materials_total=mats,
                    premises_materials_done={k: 0.0 for k in mats},
                    premises_cost=cost,
                    legitimacy=0.60,
                    rules={"charter": 1.0, "members": 1.0, "reporting": 1.0},
                    equity=round(proto.capital_pooled, 2) if proto.kind == "bank" else 0.0,
                    cash=round(proto.capital_pooled, 2) if proto.kind == "bank" else 0.0,
                )
                self.institutions.append(inst)
                self.events.append(InstEvent(
                    self.day, "charter_approved", proto.name,
                    f"charter approved (score {app.score:.2f} by "
                    f"{app.authority_name}); premises building starts: "
                    f"{inst.premises_days_remaining} days, materials {mats}, "
                    f"cost ${cost:,.0f}"))
            else:  # denied
                proto.charter_status = "none"
                proto.charter_app_id = None
                proto.denied_day = self.day
                proto.active_days = 0
                self.events.append(InstEvent(
                    self.day, "charter_denied", proto.name,
                    f"charter denied (score {app.score:.2f}); proto resets, "
                    f"5-day cooldown before reapplying; no formal "
                    f"institution operates in {proto.town} from this proto"))

    def _advance_one_premises(self, inst, allow_defer: bool = True) -> str:
        """Advance one building institution a day; returns
        "advanced" | "stalled" | "deferred". Lumber+metal
        warehouse lane (Q1 rule 9): lumber + metal are bought
        from the town's warehouses (a real sale at clearing +
        delivery fee), not drawn from the country pool. A
        lumber/metal-only shortage defers (no stall recorded)
        when allow_defer, for a same-day retry after the
        afternoon warehouse buy; payer: the bank itself for a
        bank, the union fund (if sufficient) else the town
        government for a union hall. Body is the former
        _advance_premises loop body, unchanged for
        non-deferred paths."""
        # Daily share is total / ORIGINAL duration, not total /
        # remaining days: dividing by remaining days would
        # over-charge (1/4 + 1/3 + 1/2 + 1/1 = 2.08x the total).
        total_days = inst.premises_total_days or inst.premises_days_remaining
        daily_mats = {k: v / total_days for k, v in inst.premises_materials_total.items()} \
            if total_days else {}
        # Materials are physical: stall if the country stock
        # cannot supply today's share (same rule as sites).
        # Lumber+metal warehouse lane: lumber/metal are bought
        # from the town's warehouses, not drawn from the country
        # pool (which holds none of them) -- same rule-9
        # re-route as courts/utilities.
        short = []
        for k, need in daily_mats.items():
            if k in ("lumber", "metal", "housing_material"):
                avail = self.cw.warehouse_stock_in_town(inst.town, k)
            else:
                avail = self.cw.materials_of(inst.town).get(k, 0.0)
            if avail + 1e-9 < need:
                short.append(k)
        daily_cost = inst.premises_cost / total_days if total_days else inst.premises_cost
        if short:
            # A lumber/metal/housing_material-only shortage defers to the
            # post-buy retry instead of stalling. No stall is
            # recorded on deferral.
            if allow_defer and all(k in ("lumber", "metal", "housing_material")
                                   for k in short):
                self.cw._defer_warehouse_draw("InstitutionsWorld",
                                            inst.entity_id)
                return "deferred"
            inst.premises_stalled_days += 1
            self.events.append(InstEvent(
                self.day, "premises_stalled", inst.name,
                f"premises stalled: materials short {short}; "
                f"{inst.premises_days_remaining} days remaining"))
            return "stalled"
        for k, need in daily_mats.items():
            if k in ("lumber", "metal", "housing_material"):
                # Bank premises: the bank itself pays (own cash,
                # via the "institution" buyer). Union hall: the
                # town government pays (the union fund covers the
                # daily cost; the draw is a government payment).
                if inst.kind == "bank":
                    _pk, _pid = "institution", inst.entity_id
                else:
                    _pk, _pid = ("government",
                                 f"town_{inst.town.lower()}")
                self.cw.draw_from_warehouses(
                    inst.town, k, need, _pk, _pid)
            else:
                self.cw.materials_of(inst.town)[k] = max(
                    0.0, self.cw.materials_of(inst.town)[k] - need)
            inst.premises_materials_done[k] = inst.premises_materials_done.get(k, 0.0) + need
        # Premises cost is paid from bank equity / union fund
        # seed (bank) or from the union fund for a union hall;
        # when the fund is short the town government pays the full
        # daily cost (uncapped), recorded as a "premises" row.
        # Bank premises are UNCHANGED (own cash/equity).
        if inst.kind == "bank":
            inst.equity = max(0.0, inst.equity - daily_cost)
            inst.cash = max(0.0, inst.cash - daily_cost)
        elif inst.fund >= daily_cost:
            inst.fund -= daily_cost
        else:
            _ugov = f"town_{inst.town.lower()}"
            _ub, _ua = self.cw._debit_sponsor(
                "government", _ugov, inst.town, daily_cost)
            self.cw.record_sponsor_decision(
                day=self.day, site_id=inst.entity_id,
                site_kind="union", town=inst.town,
                country_id=self.cw._country_of_town(inst.town),
                permit_id="", sponsor_id=_ugov,
                sponsor_kind="government",
                rule_fired="government-primary",
                decision_kind="premises", amount=daily_cost,
                sponsor_cash_before=_ub, sponsor_cash_after=_ua,
                formed_reason="")
        inst.premises_days_remaining -= 1
        if inst.premises_days_remaining <= 0:
            lab, sk = self._hire_staff(inst.town, inst.staff)
            inst.staff_lab, inst.staff_skilled = lab, sk
            inst.staff = lab + sk
            inst.status = "operating"
            inst.formed_day = self.day
            if inst.kind == "union":
                inst.members = min(200.0, max(20.0, self._town_workforce(inst.town) * 0.25))
            self.events.append(InstEvent(
                self.day, "institution_opened", inst.name,
                f"formal {inst.kind} opened in {inst.town}: staff "
                f"{inst.staff:.0f} hired from {inst.town} labour pool, "
                f"premises cost ${inst.premises_cost:,.0f}, "
                f"stalled {inst.premises_stalled_days} days, "
                f"legitimacy {inst.legitimacy:.2f}"))
        return "advanced"

    def _retry_deferred_warehouse_draw(self, record) -> str:
        """Retry one deferred premises draw with allow_defer=False
        (a lumber/metal short now is a real stall). Returns the
        _advance_one_premises outcome."""
        ent = next((e for e in self.institutions
                    if e.entity_id == record.get("entity_id", "")), None)
        if ent is None or ent.status != "building":
            return "stalled"
        return self._advance_one_premises(ent, allow_defer=False)

    def _advance_premises(self) -> None:
        for inst in list(self.institutions):
            if inst.status != "building":
                continue
            self._advance_one_premises(inst)

    # -- bank operations ----------------------------------------------
    def _borrowing_demand(self, town: str) -> float:
        demand = 0.0
        for site in self.cw.sites.values():
            if site.town == town:
                demand += max(0.0, site.capital_cost - site.capital_spent)
        return demand

    def _make_loan(self, bank: Institution) -> Optional[Loan]:
        town = bank.town
        # Prefer a site whose stall reasons include a sponsor
        # shortfall, then any stalled site in town, then any site
        # in town.
        candidates = [s for s in self.cw.sites.values() if s.town == town]
        if not candidates:
            return None
        def _key(site):
            cap = any("sponsor" in r for r in site.stall_reasons)
            return (0 if cap else 1, -site.stalled_days)
        site = sorted(candidates, key=_key)[0]
        if any(l.borrower_site_id == site.entity_id and l.status == "active"
               for l in bank.loans):
            return None
        demand = self._borrowing_demand(town)
        supply = bank.deposits + bank.equity
        # Registry (phase 2): the lending bank's own country's
        # policy rate prices the loan, not the first entry's.
        from world_sim.country_registry import get_registry
        _country = get_registry(self.cw).country_of_town(town) or PRIMARY_COUNTRY_ID
        rate = interest_rate(demand, supply, _country)
        bank.rate_history.append((self.day, rate))
        amount = min(LOAN_MAX, bank.cash * 0.5,
                     max(500.0, site.capital_cost - site.capital_spent + 500.0))
        if amount < 500.0 or bank.cash < amount:
            return None
        self._loan_counter += 1
        loan = Loan(
            entity_id=f"loan_{self._loan_counter:03d}", bank_id=bank.entity_id,
            town=town, borrower_site_id=site.entity_id,
            borrower_site_name=site.name, principal=round(amount, 2),
            remaining=round(amount, 2), rate=rate, originated_day=self.day)
        bank.loans.append(loan)
        bank.cash -= amount
        bank.loans_outstanding += amount
        # Loan money enters the borrower's site sponsor: the
        # borrower can now pay site costs that were sponsor-stalled.
        # This is the transfer that makes a loan-funded opening
        # possible. The loan record is the trace (no SponsorDecision
        # row: no "loan" decision_kind in the ruled domain).
        _sk = site.sponsor_kind or "government"
        _sid = site.sponsor_id or f"town_{town.lower()}"
        if _sk == "company":
            _reg = getattr(self.cw, "company_registry", None)
            _comp = (_reg.companies.get(_sid)
                     if _reg is not None else None)
            if _comp is not None:
                _comp.cash += amount
            else:
                # Sponsor company gone: the town government holds
                # the loan money instead (the site's backstop).
                self.cw._credit_government(
                    f"town_{town.lower()}", amount)
        else:
            self.cw._credit_government(_sid, amount)
        self.events.append(InstEvent(
            self.day, "loan_made", bank.name,
            f"loan {loan.entity_id} to {site.name} in {town}: "
            f"${amount:,.0f} at rate {rate:.2%} over {LOAN_TERM_DAYS} days, "
            f"town grievance {self.cw.town_grievance(town):.2f}"))
        return loan

    def _default_loan(self, bank: Institution, loan: Loan, reason: str) -> None:
        loss = loan.remaining
        bank.loans_outstanding = max(0.0, bank.loans_outstanding - loss)
        bank.equity -= loss
        bank.default_loss_total += loss
        bank.defaults += 1
        loan.status = "defaulted"
        loan.remaining = 0.0
        bank.legitimacy = max(0.0, bank.legitimacy - 0.10)
        self.events.append(InstEvent(
            self.day, "loan_default", bank.name,
            f"loan {loan.entity_id} to {loan.borrower_site_name} "
            f"defaulted: loss ${loss:,.0f} ({reason}); bank equity now "
            f"${bank.equity:,.0f}, legitimacy {bank.legitimacy:.2f}"))

    def _operate_banks(self) -> None:
        for bank in list(self.institutions):
            if bank.kind != "bank" or bank.status != "operating":
                continue
            town = bank.town
            # Capital-pool replacement: the deposits-from-capital
            # leg is DELETED with the pool (no pool credit, no
            # deposits increment). Deposits grow only via loan
            # repayments returning cash to the bank (bank.cash +=
            # due below); the bank's funds are its cash + loans
            # outstanding, never a pool transfer.
            # One new loan per bank per day, at most.
            if bank.cash >= 500.0:
                self._make_loan(bank)
            # Repayments / defaults, and loan-funded openings.
            for loan in list(bank.loans):
                if loan.status != "active":
                    continue
                loan.age += 1
                # Funded opening: the target site is gone from
                # sites (it opened) within 21 days of the loan.
                if not loan.funded_opening_recorded \
                        and loan.borrower_site_id not in self.cw.sites \
                        and self.day - loan.originated_day <= 21:
                    loan.funded_opening_recorded = True
                    rec = {"day": self.day, "bank": bank.name, "town": town,
                           "site": loan.borrower_site_name,
                           "loan": loan.entity_id,
                           "amount": loan.principal, "rate": loan.rate}
                    self.loan_funded_openings.append(rec)
                    self.events.append(InstEvent(
                        self.day, "loan_funded_opening", bank.name,
                        f"loan-funded opening: {loan.borrower_site_name} "
                        f"opened {self.day - loan.originated_day} days after "
                        f"loan {loan.entity_id} (${loan.principal:,.0f} at {loan.rate:.2%})"))
                principal_daily = loan.principal / loan.term
                interest_daily = loan.principal * loan.rate / loan.term
                due = principal_daily + interest_daily
                # Repayment payer: the opened op's Company
                # (borrower_site_id -> op -> company_for_source);
                # else the site's sponsor; a gone borrower defaults
                # the loan ("borrower gone"). Capped at the payer's
                # balance (live semantics: short -> delinquent).
                _payer = None
                _op = self.cw.operations.get(
                    loan.borrower_site_id.replace("site_", "ent_", 1))
                if _op is not None:
                    _creg = getattr(self.cw, "company_registry", None)
                    _ocomp = (_creg.company_for_source(_op.entity_id)
                              if _creg is not None else None)
                    if _ocomp is not None:
                        _payer = ("company", _ocomp)
                if _payer is None:
                    _site = self.cw.sites.get(loan.borrower_site_id)
                    if _site is not None:
                        _sk = _site.sponsor_kind or "government"
                        _sid = (_site.sponsor_id
                                or f"town_{town.lower()}")
                        if _sk == "company":
                            _sreg = getattr(
                                self.cw, "company_registry", None)
                            _scomp = (_sreg.companies.get(_sid)
                                      if _sreg is not None else None)
                            if _scomp is not None:
                                _payer = ("company", _scomp)
                        else:
                            _payer = ("government", _sid)
                if _payer is None:
                    self._default_loan(bank, loan, "borrower gone")
                    continue
                _pk, _pobj = _payer
                _pbal = (float(_pobj.cash) if _pk == "company"
                         else float(self.cw._government_treasury(_pobj)))
                if _pbal >= due:
                    if _pk == "company":
                        _pobj.cash -= due
                    else:
                        self.cw._debit_sponsor(
                            "government", _pobj, town, due)
                    bank.cash += due
                    bank.loans_outstanding = max(0.0, bank.loans_outstanding - principal_daily)
                    bank.equity += interest_daily
                    loan.remaining = max(0.0, loan.remaining - principal_daily)
                    loan.repaid_principal += principal_daily
                    loan.interest_paid += interest_daily
                    loan.delinquent_days = 0
                    if loan.remaining <= 1e-6 or loan.age >= loan.term:
                        loan.status = "repaid"
                        bank.legitimacy = min(1.0, bank.legitimacy + 0.05)
                        self.events.append(InstEvent(
                            self.day, "loan_repaid", bank.name,
                            f"loan {loan.entity_id} repaid in full: "
                            f"principal ${loan.principal:,.0f}, interest "
                            f"${loan.interest_paid:,.0f}"))
                else:
                    loan.delinquent_days += 1
                # Default rules (documented): 3 delinquent days, or
                # high-grievance town + age >= 10 with a seeded draw.
                grievance = self.cw.town_grievance(town)
                if loan.delinquent_days >= 3:
                    self._default_loan(bank, loan, "3 delinquent days")
                elif loan.age >= 10 and grievance >= 0.90 \
                        and self.rng.random() < 0.10:
                    self._default_loan(bank, loan,
                                       f"town grievance {grievance:.2f} >= 0.90")
            # Failure: equity below zero.
            if bank.equity < BANK_FAILURE_EQUITY:
                payout = max(0.0, bank.cash)
                loss = max(0.0, bank.deposits - payout)
                bank.depositor_loss_total += loss
                bank.status = "failed"
                self._release_staff(town, bank.staff_lab, bank.staff_skilled)
                self.events.append(InstEvent(
                    self.day, "bank_failed", bank.name,
                    f"BANK FAILED in {town}: equity ${bank.equity:,.0f} below "
                    f"zero after {bank.defaults} defaults "
                    f"(${bank.default_loss_total:,.0f}); depositors lose "
                    f"${loss:,.0f} (deposits ${bank.deposits:,.0f}, cash "
                    f"payout ${payout:,.0f}); staff released; construction "
                    f"in {town} loses its credit source"))
                bank.deposits = payout
                bank.cash = 0.0
                bank.loans_outstanding = 0.0
                for loan in bank.loans:
                    if loan.status == "active":
                        loan.status = "defaulted"

    # -- union operations ----------------------------------------------
    def _operate_unions(self) -> None:
        for union in list(self.institutions):
            if union.kind != "union" or union.status != "operating":
                continue
            town = union.town
            workforce = self._town_workforce(town)
            union.members = min(max(20.0, workforce * 0.25),
                                max(union.members, 20.0)) if workforce else union.members
            # Capital-pool replacement: the dues-from-capital
            # leg is DELETED with the pool (no pool credit, no
            # fund increment). The union fund grows only from
            # premises-era balances; dues_total stays 0.
            # Support to displaced workers in town: a real effect
            # on existing displaced groups (grievance/resentment fall).
            displaced = [g for g in self.cw.displaced if g.location == town]
            total_disp = sum(g.size for g in displaced)
            if total_disp > 0 and union.fund > 0:
                support = min(union.fund, total_disp * UNION_SUPPORT_PER_DISPLACED)
                union.fund -= support
                union.support_paid_total += support
                for g in displaced:
                    share = g.size / total_disp if total_disp else 0.0
                    g.grievance = max(0.0, g.grievance - 0.01 * share * 10.0 * 0.1)
                    g.resentment = max(0.0, g.resentment - 0.005)
                self.events.append(InstEvent(
                    self.day, "union_support", union.name,
                    f"union paid ${support:,.0f} support to {total_disp:.0f} "
                    f"displaced workers in {town} from its fund "
                    f"(fund now ${union.fund:,.0f})"))
            # Dissolution: members collapse, or grievance stays low.
            grievance = self.cw.town_grievance(town)
            if grievance < 0.30:
                union.low_grievance_days += 1
            else:
                union.low_grievance_days = 0
            if union.members < 20.0 or union.low_grievance_days >= 10:
                returned = union.fund
                union.fund = 0.0
                union.status = "dissolved"
                self._release_staff(town, union.staff_lab, union.staff_skilled)
                self.events.append(InstEvent(
                    self.day, "union_dissolved", union.name,
                    f"union dissolved in {town}: members {union.members:.0f}, "
                    f"low-grievance days {union.low_grievance_days}; fund "
                    f"${returned:,.0f} returned to members; staff released"))

    # -- one day --------------------------------------------------------
    def step(self) -> None:
        self.day += 1
        self.gov.step()
        self.day = self.gov.day
        self._update_bank_protos()
        self._update_union_protos()
        self._process_charters()
        self._advance_premises()
        self._operate_banks()
        self._operate_unions()

    def run(self, days: int) -> "InstitutionsWorld":
        for _ in range(days):
            self.step()
        return self

    # -- reporting / validation -----------------------------------------
    def banks(self) -> List[Institution]:
        return [i for i in self.institutions if i.kind == "bank"]

    def unions(self) -> List[Institution]:
        return [i for i in self.institutions if i.kind == "union"]

    def validate(self):
        checks: List[str] = []
        gaps: List[str] = []
        for inst in self.institutions:
            if inst.status in ("operating", "failed", "dissolved"):
                # Formal institutions must have had a proto first,
                # a charter, premises, staff and rules.
                if inst.proto_first_day is None or inst.charter_day is None:
                    gaps.append(f"{inst.name}: no proto/charter record")
                if inst.charter_day is not None and inst.proto_first_day is not None \
                        and not (inst.proto_first_day < inst.charter_day):
                    gaps.append(f"{inst.name}: proto did not precede charter")
                if inst.formed_day is not None and inst.charter_day is not None \
                        and not (inst.charter_day <= inst.formed_day):
                    gaps.append(f"{inst.name}: charter did not precede opening")
                if not inst.rules:
                    gaps.append(f"{inst.name}: no rules")
                if inst.staff <= 0 and inst.status == "operating":
                    gaps.append(f"{inst.name}: operating with no staff")
                if inst.status == "operating" and inst.town not in TOWNS:
                    gaps.append(f"{inst.name}: staff town not in towns")
                checks.append(f"{inst.name} ({inst.kind}, {inst.town}, "
                              f"{inst.status}): proto day {inst.proto_first_day}, "
                              f"charter day {inst.charter_day}, formed day "
                              f"{inst.formed_day}, staff {inst.staff:.0f}")
            if inst.kind == "bank":
                if not inst.balance_reconciles():
                    gaps.append(f"{inst.name}: balance sheet does not reconcile "
                                f"(cash {inst.cash:.0f} + loans {inst.loans_outstanding:.0f} "
                                f"!= deposits {inst.deposits:.0f} + equity {inst.equity:.0f})")
                checks.append(f"{inst.name}: deposits ${inst.deposits:,.0f}, "
                              f"loans ${inst.loans_outstanding:,.0f}, equity "
                              f"${inst.equity:,.0f}, cash ${inst.cash:,.0f}, "
                              f"defaults {inst.defaults}")
        # Blocked formations must be logged for at least one proto
        # that did not formalise, or for towns with no bank at all.
        if not self.blocked:
            gaps.append("no blocked proto-institution reasons logged")
        # Backbone validation (governments + unified).
        passed, gchecks, ggaps = self.gov.validate()
        checks.extend(gchecks)
        gaps.extend(ggaps)
        return len(gaps) == 0, checks, gaps

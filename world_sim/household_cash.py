"""Household cash pools (SETT item 13, side (a) aggregate pools).

DECIDED design, not re-decided here: no pool record (T3: class deleted)
per town. Keys are towns, never households. Option (b)
per-household cash accounts is rejected: no households exist to
attach accounts to, and pay-IN is aggregate, so any household
split would be allocation, not measurement. The pool is a LEDGER
in v1, never a rationing gate: it never blocks a need-driven
food draw, and it never sums with backbone totals (the shadow
ledger rule from market.py:168-169 governs).

Inflows (v1): wages_net, welfare, pension, unemployment,
remittances, redemptions, other. Outflows (v1): market_spending,
rent, dues, bonds_bought, remittances_sent, collections. Only
wages_net (proved kinds only), welfare/pension/unemployment
(fund reroute), market_spending (shadow conversion), and
bonds_bought (GP9-household war bond, register 6066-6068: a
named family debited by war.declare_war, recorded here via
record_family_bond; the ledger itself never moves cash) move.
Remittances, redemptions, rent, dues, remittances_sent, and
collections are ledger lines with no live writer yet: they stay
0.0, never estimated.

Pay-OUT rates are UNCHANGED: welfare $0.50, pension $1.00,
unemployment $0.80 per day. The Fund.settle shortfall rule
("a benefit is never paid from an empty fund",
safety_net.py:163-171) stays. A shortfall scales the pool
inflow identically; the pool never tops a fund up. Published
identity: fund payments = pool fund-inflows, per town per day.

Wage trace (first gate, SETT item 13): pool wage inflow is the
traced wage amount NET of personal withholding already levied,
never deducted twice. Proved kinds: services, utilities,
haulers. In each, the wage amount leaves company cash and the
withholding amount leaves company cash to governments in the
same levy (companies.py _levy_taxes returns the withholding
actually deducted, capped at cash). Net credited = gross -
withholding. UNPROVED kinds hold wage inflow at ZERO and are
flagged, never estimated:
- ops (construction operations): Lane B (register 6303)
  proved. The withholding levy already debits company cash
  to governments, so the employer un-nets and explicitly
  debits net = gross - existing withholding atomically in
  the companies step (company trajectory unchanged), and
  the net credits employer-town households workforce-share
  split (register 6305 Q3/6306 remedy: weight = live
  household members, per-employer sum = net, residual to
  first weighted household by entity_id, no pool; whole-net
  one-family concentration was the closure-churn locus).
  Closed employer / no weighted households: net filed
  unpaid, no legs. _lane_b_off restores the R3-merge
  parent margin-netted zero-credit form exact.
- grid (generator/distributor): wage_bill_day is 0.0; wages
  sit inside backbone grid cash. Net credited is 0.0.
- every other wage path (telecom via communication.py,
  transport, property, housing, accommodation, insurance,
  media, settlement enterprises, schools, hospitals, and all
  other layers recording wages_total outside CompaniesWorld):
  no CompaniesWorld trace exists for them in this build.
  Net credited is 0.0, flagged as unproved/out-of-scope.

Market spending becomes outflow market_spending_out, UNCAPPED.
It does not gate the physical fill in v1. A negative balance
is published as unfunded consumption (deficit), a diagnostic,
not debt: no interest, no collection in v1.

Denominators (filed from measured counts, never invented):
- balance_per_capita denominator: the town's live refreshed
  Town.population (population_refresh.py:131, single write
  site; demographics.py:919, single call site), read via
  world_state.town_population for backbone towns, else the
  safety-net _place_population value for settlements. The
  denominator used is stored in every snapshot.
- balance_per_recipient denominator: the safety-net
  recipients counted today in that town (pensioners +
  claimants + welfare recipients, _pensioners_today +
  _claimants_today + _welfare_today). The denominator used
  is stored in every snapshot.
- CHILDREN_PER_HOUSEHOLD = 2.0 is NEVER used here: it is a
  children-to-household proxy for welfare recipients, not a
  general household size. No household count is invented.
  Earth town/household counts are ungrounded; no Earth scale
  figure is claimed by this build.

Open questions, NOT decided here: the FX rate term is open
(no pool code reads or writes any FX term); the H-T4
zone-flow ruling is open (no pool code touches zone flows).
Both are flagged, never blocked on, never decided.

Publisher entry points (mirroring production_diagnostics.py):
collect_day, pool_rows, write_daily_csv, write_snapshot_json.
Checkpoint: pools + wage trace + flags + debit rows serialise
through to_state/from_state; HouseholdCashWorld round-trips by
pickle. Deterministic code only: no LLM calls, no live API,
no preset household list, no preset spawn list.
"""

from __future__ import annotations

import csv
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from world_sim.entity_purse import (
    accumulate_unpaid, allocate, get_payables, note_counter,
    note_payable,
    payable_gaps, payable_row)
from world_sim.world_state import town_population
from world_sim.wage_service import trace_rows_for_bills

from world_sim.cash_debit import (
    EDGE_DEPOT_TO_TREASURY,
    EDGE_FAMILY_TO_GOVERNMENT_TAX,
    EDGE_FAMILY_TO_STORE,
    EDGE_FAMILY_TO_TREASURY_BOND,
    EDGE_FUND_TO_FAMILY,
    EDGE_FUND_TO_TREASURY,
    EDGE_POOL_TO_MARKET,
    EDGE_POOL_TO_STORE,
    EDGE_TREASURY_TO_DEPOT,
    EDGE_TREASURY_TO_FUND,
    EDGE_TREASURY_TO_MOBILISATION,
    CashDebitReader,
    DebitRow,
    TreasuryDebitor,
)

INFLOW_KINDS = (
    "wages_net",
    "welfare",
    "pension",
    "unemployment",
    "remittances",
    "redemptions",
    "other",
)

OUTFLOW_KINDS = (
    "market_spending",
    "rent",
    "dues",
    "bonds_bought",
    "remittances_sent",
    "collections",
    # FT lane C2: pool reimburses a store at retail for the
    # food it bought for the town's households.
    "store_payment",
)

# Fund pay-OUT kinds, as credited by the safety-net sink.
FUND_INFLOW_KINDS = ("welfare", "pension", "unemployment")

# Wage kinds whose trace proves conservation in CompaniesWorld.
PROVED_WAGE_KINDS = ("services", "utilities", "haulers", "ops")

# Wage kinds recorded in the trace with net credited 0.0.
UNPROVED_WAGE_KINDS = ("grid",)

# Lane B claim form (register 6305/6306): zero absent/skipped/grid
# is a zero-finding beside the ops credit, never a closure
# claim; services 0 live rows, no services-credited claim.
LANE_B_CLAIM = ("ops-wage-credited beside absent_due, "
                "skipped-tax and grid zero-finding")


def r3_identity(rows) -> dict:
    """R3 longhand identity over market household money rows.

    due = paid + unpaid_present + absent_due;
    paid = seller_net + tax_credits + tax_skipped.
    Absent seller due is named, never pooled into paid.
    Returns sums + gaps (0.0 = identity holds)."""
    due = paid = unpaid_present = absent = 0.0
    net = credits = skipped = 0.0
    for r in rows or []:
        due += float(r.get("due", 0.0))
        paid += float(r.get("paid", 0.0))
        absent += float(r.get("absent_due", 0.0))
        unpaid_present += float(r.get(
            "unpaid_present",
            float(r.get("unpaid", 0.0))
            - float(r.get("absent_due", 0.0))))
        net += float(r.get("seller_net", 0.0))
        credits += sum((r.get("tax_credits") or {}).values())
        skipped += sum((r.get("tax_skipped") or {}).values())
    return {"due": due, "paid": paid,
            "unpaid_present": unpaid_present,
            "absent_due": absent, "seller_net": net,
            "tax_credits": credits, "tax_skipped": skipped,
            "due_gap": due - paid - unpaid_present - absent,
            "paid_gap": paid - net - credits - skipped}

# Lane B R3 claim form (register 6305 Q2): zero-finding only.
R3_CLAIM = "absent_due, skipped-tax and grid zero-finding"


WAGE_FLAG_REASONS = {
    "ops": "margin-netted: wage bill already netted in operating margin, no separate cash outflow (construction.py:29-30, :3757)",
    "grid": "wage_bill_day 0.0: wages inside backbone grid cash, no traceable outflow",
    "other": "no CompaniesWorld wage trace in this build: telecom, transport, property, housing, accommodation, insurance, media, settlement enterprises, and all non-companies wage paths hold at zero",
}

FX_RATE_TERM_OPEN = True
H_T4_ZONE_FLOW_OPEN = True


def _zeroed(kinds) -> Dict[str, float]:
    return {k: 0.0 for k in kinds}


@dataclass
class HouseholdCashLedger:
    """Town-keyed wage-trace and debit-row records (T3: no pool).

    This is the safety-net record: SafetyNetWorld calls
    ledger.record_fund_payment(...) for each fund payment. The
    ledger never moves backbone cash; it records amounts that
    left funds/companies, per SETT item 13.
    """

    def __init__(self) -> None:
        self.day: int = 0
        # P0 baseline facts (family-cash lane, re-panel): per-town
        # minimum pool balance, deficit days, and wages_net credited.
        # Behaviour-neutral counters only: never read by snapshot(),
        # to_state(), or any settling path, so P0 cannot move canonical.
        self.p0_min_balance: Dict[str, float] = {}
        self.p0_deficit_days: Dict[str, int] = {}
        self.p0_wages_net_credited: Dict[str, float] = {}
        self.wage_trace_cum: Dict[str, Dict[str, Dict[str, Any]]] = {}
        self.wage_trace_today: Dict[str, Dict[str, Dict[str, Any]]] = {}
        # Wage lane leg 1 (gaps-log:15651): per-payment trace rows
        # (employer -> family record), today + cumulative. Record
        # only, like the kind/town trace above: the ops bill is
        # margin-netted, so NO pool is credited from these rows
        # (household_cash docstring: crediting them would invent
        # cash). Keys are towns in every aggregate; no
        # per-household cash account exists here (fork 13(a)).
        self.wage_payment_traces_today: List[Dict[str, Any]] = []
        self.wage_payment_traces_cum: List[Dict[str, Any]] = []
        self.wage_payment_traces_unresolved: List[Dict[str, Any]] = []
        # Fund-payment trace set (Q5 ruling register 5741-5749):
        # per-payment rows (day, town, kind, family_id, amount,
        # credited_to_family), today + cumulative, plus retained /
        # shortfall rows. Fund credits enter fam.cash ONLY (trace
        # set); income_total and savings_total are untouched.
        self.fund_payment_traces_today: List[Dict[str, Any]] = []
        self.fund_payment_traces_cum: List[Dict[str, Any]] = []
        self.fund_payment_traces_unpaid: List[Dict[str, Any]] = []
        # GP9 prerequisite (register 6078-6080): the owning
        # HousingWorld, attached once; families resolve from
        # housing.families at call time. No stored resolver
        # callable. None on a standalone ledger, in which case
        # the fund destination falls to treasury/retain and a
        # war-bond payer resolution fails loud.
        self._housing = None
        self._treasury_debitor = None
        self.wage_flags: Dict[str, str] = dict(WAGE_FLAG_REASONS)
        self.anomalies: List[str] = []
        self.debit_rows: List[Dict[str, Any]] = []
        # H1 shadow rows (panel dec. 6/9): tagged payer/payee/
        # class/day/gross/WH/net rows, record only, no reader
        # in the sim. Today + cumulative + settlement rows.
        self.shadow_rows_today: List[Dict[str, Any]] = []
        self.shadow_rows_cum: List[Dict[str, Any]] = []
        self.shadow_settlement_today: List[Dict[str, Any]] = []
        self.shadow_settlement_cum: Dict[str, Dict[str, float]] = {}
        # BA3 entity-class purses (6423/6424): payable
        # store + tamper count + opening census. Off flag
        # published by wrapper step / cw flag.
        self._ba3_off = False
        self.ba3_payables = get_payables(self)
        self._ba3_payable_count = 0
        self.ba3_opening: Dict[str, float] = {}
        self.ba3_shadow_kinds: Dict[str, float] = {}

    def attach_housing(self, housing) -> None:
        """Attach the owning HousingWorld (register 6078-6080).

        Identity-checked: re-attaching the same housing is a
        no-op; attaching a different housing to a ledger that
        already has one raises, so two stacks can never share
        or silently swap one household ledger."""
        current = getattr(self, "_housing", None)
        if current is not None and current is not housing:
            raise ValueError(
                "household cash ledger already attached to a "
                "different HousingWorld")
        self._housing = housing

    def record_shadow_wage(self, day, town, kind, employer_id,
                           gross, withholding=0.0, fte=0.0,
                           rate_source="", category="B",
                           extra=None) -> None:
        """H1 central recorder: one tagged shadow row from the
        subtracted variable as paid. Net = gross - withholding
        (destroyed WH stays visible, fix is H2). E rides in
        extra as diagnostic only, never income. Record only."""
        row = {"day": int(day), "town": str(town),
               "kind": str(kind), "employer_id": str(employer_id),
               "gross": float(gross),
               "withholding": float(withholding),
               "net": float(gross) - float(withholding),
               "fte": float(fte), "rate_source": str(rate_source),
               "category": str(category)}
        if extra:
            row.update(extra)
        today = getattr(self, "shadow_rows_today", None)
        if today is None:
            today = self.shadow_rows_today = []
            self.shadow_rows_cum = []
        today.append(row)
        self.shadow_rows_cum.append(row)

    def begin_shadow_day(self) -> None:
        self.shadow_rows_today = []
        self.shadow_settlement_today = []

    def families_by_town(self) -> Dict[str, list]:
        """Live families by town, resolved at call time from the
        owning HousingWorld.families (authoritative). Empty when
        no housing is attached; never an invented recipient."""
        housing = getattr(self, "_housing", None)
        if housing is None:
            return {}
        fams = getattr(housing, "families", None) or {}
        out: Dict[str, list] = {}
        for fam in fams.values():
            out.setdefault(str(getattr(fam, "town", "")), []).append(fam)
        return out

    @property
    def _families_fn(self):
        """Read-only resolver view for bond-payer resolution:
        the call-time families_by_town bound method when a
        HousingWorld is attached, else None. Nothing is stored;
        assignment raises (stored-resolver kill, 6078-6080)."""
        if getattr(self, "_housing", None) is None:
            return None
        return self.families_by_town

    def record_treasury_debit(
        self, day: int, town: str, kind: str, amount: float,
        gov_id: str, gov_name: str,
        treasury_before: float, treasury_after: float,
    ) -> None:
        """Record a fund pay-in debited from a named treasury (F3)."""
        self.debit_rows.append(DebitRow(
            day=int(day), town=str(town), kind=str(kind),
            amount=float(amount), payer=f"treasury:{gov_id}",
            payee=f"fund:{kind}:{town}",
            balance_before=float(treasury_before),
            balance_after=float(treasury_after),
            source_counterpart="fund.payin",
            identity_gap=abs(
                float(treasury_before) - float(amount)
                - float(treasury_after)),
            edge=EDGE_TREASURY_TO_FUND,
        ).to_dict())

    def record_mobilisation_debit(
        self, day: int, town: str, kind: str, amount: float,
        gov_id: str, gov_name: str,
        treasury_before: float, treasury_after: float,
    ) -> Dict:
        """Record a mobilisation debit from a named country treasury
        (F3, GP-D register 5187-5196). The debit funds a dyadic
        demand signal (GP12); the payee is mobilisation:<country>
        and the edge is treasury_to_mobilisation. town carries the
        sender country identifier as a scope marker (mobilisation is
        country-level; DebitRow.town is mandatory and no capital or
        seat field exists on Government). Unlike the sibling record
        methods this one RETURNS the appended row dict, so the GP-D
        demand writer can treat a missing ledger as no debit and
        write no demand. The reader enforces row identity
        generically (cash_debit.py:339-345, validate :437-457); no
        live-value branch exists for this edge."""
        row = DebitRow(
            day=int(day), town=str(town), kind=str(kind),
            amount=float(amount), payer=f"treasury:{gov_id}",
            payee=f"mobilisation:{town}",
            balance_before=float(treasury_before),
            balance_after=float(treasury_after),
            source_counterpart="treasury.mobilisation",
            identity_gap=abs(
                float(treasury_before) - float(amount)
                - float(treasury_after)),
            edge=EDGE_TREASURY_TO_MOBILISATION,
        ).to_dict()
        self.debit_rows.append(row)
        return row

    def record_family_to_store(
        self, day: int, town: str, facility: str, family_id: str,
        amount: float, family_before: float, family_after: float,
        good: str = "",
    ) -> Dict:
        """Record a store reimbursement paid by a named family
        (G6, post-P3 replacement edge). The family pays the store
        at retail for the food it bought for the town's
        households (market Phase 4); the store is a pass-through
        and nets 0. The payer is family:<entity_id>, the payee
        is store:<facility>, the edge is family_to_store.
        Mirrors record_store_payment; the edge constant is
        imported from cash_debit.py, whose reader carries the
        family_to_store_vs_store_sales maxima branch (Q5,
        re-panel 2): the summed live-value check runs in the
        reader."""
        row = DebitRow(
            day=int(day), town=str(town), kind="store_payment",
            amount=float(amount), payer=f"family:{family_id}",
            payee=f"store:{facility}",
            balance_before=float(family_before),
            balance_after=float(family_after),
            source_counterpart="household_store_purchases_by_town",
            identity_gap=abs(
                float(family_before) - float(amount)
                - float(family_after)),
            edge=EDGE_FAMILY_TO_STORE, good=str(good or ""),
        ).to_dict()
        self.debit_rows.append(row)
        return row

    def record_family_to_government_tax(
        self, day: int, town: str, facility: str, family_id: str,
        amount: float, family_before: float, family_after: float,
        good: str = "",
    ) -> Dict:
        """Record buyer-borne retail sales tax paid by a named
        family (6139). The market already debited the family and
        credited the town's own tiers atomically; the ledger
        never moves cash. Own edge family_to_government_tax and
        kind retail_sales_tax: household_store_purchases carries
        sale value only, because the reader reconciles
        family_to_store against store credits and this edge
        against the retail rows' tax. Balances chain from the
        store row's after (the payment's balance_mid)."""
        row = DebitRow(
            day=int(day), town=str(town), kind="retail_sales_tax",
            amount=float(amount), payer=f"family:{family_id}",
            payee=f"treasuries:{town}",
            balance_before=float(family_before),
            balance_after=float(family_after),
            source_counterpart="successor_retail_tax",
            identity_gap=abs(
                float(family_before) - float(amount)
                - float(family_after)),
            edge=EDGE_FAMILY_TO_GOVERNMENT_TAX, good=str(good or ""),
        ).to_dict()
        self.debit_rows.append(row)
        return row

    def bond_payers(self, towns, target: float):
        """Resolve GP9 war-bond payers; record/resolve only, the
        ledger never moves cash (war.declare_war debits).

        All cash>0 families in the declaring towns, deduped by
        entity_id, entity_id ascending, each paying
        min(cash, remaining) toward target=total_first_month;
        partial cover allowed, no family overdrawn, zero new
        scalars. Returns [(family, town, amount)]. Raises when
        no resolver is wired."""
        fn = getattr(self, "_families_fn", None)
        if fn is None:
            raise ValueError(
                "bond_payers: no families resolver wired "
                "(attach_housing / HousingWorld-owned ledger)")
        by_town = fn() or {}
        seen = set()
        candidates = []
        for town in towns:
            for fam in by_town.get(str(town), []) or []:
                entity_id = str(getattr(fam, "entity_id", ""))
                cash = float(getattr(fam, "cash", 0.0))
                if not entity_id or entity_id in seen or cash <= 0.0:
                    continue
                seen.add(entity_id)
                candidates.append((entity_id, str(town), fam, cash))
        # 6430 buyer assignment: named cash>0 families in
        # declaring towns, cash-desc capacity sequential,
        # entity_id tiebreak; plan sorted id (permutation-id).
        if getattr(self, "_ba3_off", False):
            candidates.sort(key=lambda item: item[0])
        else:
            candidates.sort(key=lambda item: (-item[3], item[0]))
        remaining = float(target)
        plan = []
        for _entity_id, town, fam, cash in candidates:
            if remaining <= 0.0:
                break
            amount = min(cash, remaining)
            plan.append((fam, town, amount))
            remaining -= amount
        if not getattr(self, "_ba3_off", False):
            plan.sort(key=lambda x: str(getattr(x[0], "entity_id", "")))
            note_counter(self, "bond_routed",
                         sum(a for _f, _t, a in plan))
            if remaining > 0:
                note_counter(self, "bond_unfilled", remaining)
        return plan

    def record_family_bond(
        self, day: int, town: str, country: str, family_id: str,
        amount: float, family_before: float, family_after: float,
    ) -> Dict:
        """Record a compulsory war bond paid by a named family
        (GP9-household, register 6066-6068). The debit itself is
        performed by war.declare_war before this record is filed;
        the ledger never moves cash. Payer family:<entity_id>,
        payee treasury:<country>, edge family_to_treasury_bond,
        kind bonds_bought. Mirrors record_family_to_store;
        RETURNS the appended row dict."""
        row = DebitRow(
            day=int(day), town=str(town), kind="bonds_bought",
            amount=float(amount), payer=f"family:{family_id}",
            payee=f"treasury:{country}",
            balance_before=float(family_before),
            balance_after=float(family_after),
            source_counterpart="household_war_bond",
            identity_gap=abs(
                float(family_before) - float(amount)
                - float(family_after)),
            edge=EDGE_FAMILY_TO_TREASURY_BOND,
        ).to_dict()
        self.debit_rows.append(row)
        return row

    def record_depot_debit(
        self, day: int, town: str, kind: str, amount: float,
        gov_id: str, gov_name: str,
        treasury_before: float, treasury_after: float,
        facility_id: str,
    ) -> Dict:
        """Record a depot repair/maint charge from a town treasury
        (F2, machinery depot lane, pool programme #5). The depot
        owns orphaned machines; the town government pays their
        maintenance and breakdown repair. The payee is
        depot:<facility_id> and the edge is treasury_to_depot.
        Mirrors record_mobilisation_debit: RETURNS the appended
        row dict, so the caller can treat a missing ledger as no
        debit. The reader enforces the live-value identity
        (cash_debit.py treasury_to_depot_vs_live). A charge may
        drive the treasury negative (Q1c): add_spending has no
        floor by design; the negative is a deficit, never a gap,
        and the row records the true before/after."""
        row = DebitRow(
            day=int(day), town=str(town), kind=str(kind),
            amount=float(amount), payer=f"treasury:{gov_id}",
            payee=f"depot:{facility_id}",
            balance_before=float(treasury_before),
            balance_after=float(treasury_after),
            source_counterpart="treasury.depot_repair"
            if kind == "depot_repair" else "treasury.depot_maint",
            identity_gap=abs(
                float(treasury_before) - float(amount)
                - float(treasury_after)),
            edge=EDGE_TREASURY_TO_DEPOT,
        ).to_dict()
        self.debit_rows.append(row)
        return row

    def record_depot_resale(
        self, day: int, town: str, amount: float,
        buyer_id: str, gov_id: str, gov_name: str,
        buyer_before: float, buyer_after: float,
        facility_id: str,
    ) -> Dict:
        """Record a depot resale receipt into the town treasury
        (F3, machinery depot lane). The buyer enterprise pays the
        resale price; the town treasury is credited. The payer is
        enterprise:<buyer_id>, the payee treasury:<gov_id>, the
        edge treasury_to_depot. The resale and the repair/maint
        flows share the edge name but have distinct payers and
        kinds; the reader sums them SEPARATELY by row kind.
        RETURNS the appended row dict."""
        row = DebitRow(
            day=int(day), town=str(town), kind="depot_resale",
            amount=float(amount), payer=f"enterprise:{buyer_id}",
            payee=f"treasury:{gov_id}",
            balance_before=float(buyer_before),
            balance_after=float(buyer_after),
            source_counterpart="treasury.depot_resale",
            identity_gap=abs(
                float(buyer_before) - float(amount)
                - float(buyer_after)),
            edge=EDGE_TREASURY_TO_DEPOT,
        ).to_dict()
        self.debit_rows.append(row)
        return row

    def record_depot_scrap_credit(
        self, day: int, town: str, amount: float,
        gov_id: str, gov_name: str,
        treasury_before: float, treasury_after: float,
        facility_id: str,
    ) -> Dict:
        """Record a depot scrap credit into the town treasury
        (F4, machinery depot lane). A scrapped depot machine's
        scrap value is credited to the town treasury. The payer
        is depot:<facility_id>, the payee treasury:<gov_id>, the
        edge depot_to_treasury. The identity is a credit
        identity (before + amount = after), unlike the debit
        rows. RETURNS the appended row dict."""
        row = DebitRow(
            day=int(day), town=str(town), kind="depot_scrap_credit",
            amount=float(amount), payer=f"depot:{facility_id}",
            payee=f"treasury:{gov_id}",
            balance_before=float(treasury_before),
            balance_after=float(treasury_after),
            source_counterpart="depot.scrap_credit",
            identity_gap=abs(
                float(treasury_before) + float(amount)
                - float(treasury_after)),
            edge=EDGE_DEPOT_TO_TREASURY,
        ).to_dict()
        self.debit_rows.append(row)
        return row

    def record_fund_payment(
        self, day: int, town: str, kind: str, amount: float,
        fund_before: float, fund_after: float, payin: float,
        payee: Optional[str] = None, edge: Optional[str] = None,
    ) -> None:
        """Record a fund payment reaching its Q5 destination (F3).

        Family destination: payee ``families:{town}``, edge
        ``fund_to_family``. Treasury fallback: payee
        ``treasury:{gov_id}``, edge ``fund_to_treasury``.
        Retained town-days record NO row (the applier does not
        call this method for them); the retention is filed as an
        anomaly + an unpaid trace row instead. Defaults are the
        family destination.
        """
        if payee is None:
            payee = f"families:{town}"
        if edge is None:
            edge = EDGE_FUND_TO_FAMILY
        self.debit_rows.append(DebitRow(
            day=int(day), town=str(town), kind=str(kind),
            amount=float(amount), payer=f"fund:{kind}:{town}",
            payee=str(payee),
            balance_before=float(fund_before),
            balance_after=float(fund_after),
            source_counterpart="fund.paid",
            identity_gap=abs(
                float(fund_before) + float(payin) - float(amount)
                - float(fund_after)),
            edge=str(edge),
        ).to_dict())

    def fund_destination(self, town: str, kind: str) -> str:
        """Q5 pre-check (register 5741-5749): the receivable
        destination for (town, kind) BEFORE Fund.settle is called.

        "family" when >= 1 live family is in town;
        "treasury" when no family is in town but a level-matched
        government exists (pension -> country, unemployment ->
        state, welfare -> town); "retain" otherwise. No cash
        moves; the safety net gates settle() on this answer
        (desired for family/treasury, 0 for retain).
        """
        fams: list = []
        try:
            fams = (self.families_by_town() or {}).get(str(town), []) or []
        except Exception:
            fams = []
        if len(fams) >= 1:
            return "family"
        gov = None
        deb = getattr(self, "_treasury_debitor", None)
        if deb is not None:
            try:
                gov = deb.government_for(str(kind), str(town))
            except Exception:
                gov = None
        return "treasury" if gov is not None else "retain"

    def apply_fund_payment(
        self, day: int, town: str, kind: str, desired: float,
        paid: float, recipients: float, fund_before: float,
        fund_after: float, payin: float,
    ) -> Dict[str, Any]:
        """Q5 destination applier (register 5741-5749): apply one
        settled fund payment for one town-day-kind.

        Family: equal split of the SCALED paid amount across the
        town's live families (entity_id order; first N-1 get
        share = paid / n, the last gets paid - share*(N-1), so
        the credits sum to paid exactly). Each credit lands in
        fam.cash ONLY (trace set; income_total and savings_total
        untouched) and is traced in fund_payment_traces (day,
        town, kind, family_id, amount, credited_to_family).
        Treasury: the paid amount is credited to the
        level-matched government treasury (gov.add_revenue).
        Retain: nothing leaves the fund (settle was called with
        0); no debit row, an unpaid trace row + an anomaly entry.
        One debit row per town-kind per day for family/treasury
        (payee families:{town} / treasury:{gov_id}, edges
        fund_to_family / fund_to_treasury, balance_before/after
        = the FUND balance). A shortfall (paid < desired with a
        live destination) is filed as an unpaid row with reason
        "shortfall". ``recipients`` is the live recipient count
        for the probe's desired recomputation (recipients x RATE);
        the applier does not split by it (no per-family
        entitlement field exists). A town-day-kind with nothing
        desired and nothing paid records nothing ("none").
        Returns {"destination", "credited_total",
        "treasury_total", "unpaid_total", "rows"}; rows are the
        per-family trace rows.
        """
        day = int(day)
        town = str(town)
        kind = str(kind)
        desired = float(desired)
        paid = float(paid)
        # The today-store rolls at the first call of a new day:
        # fund payments land during base.step(), BEFORE the
        # world's begin_day call, so begin_day must NOT reset it.
        if self.fund_payment_traces_today and int(
                self.fund_payment_traces_today[0].get("day", day)) != day:
            self.fund_payment_traces_today = []
        if desired <= 0.0 and paid <= 0.0:
            return {"destination": "none", "credited_total": 0.0,
                    "treasury_total": 0.0, "unpaid_total": 0.0,
                    "rows": []}
        dest = self.fund_destination(town, kind)
        if dest == "retain" and desired > 0.0 and not getattr(self, "_ba3_off", False):
            note_counter(self, "fund_payable", desired)
            # 6430 residual: no claimant relation, payable only.
            note_payable(self, payable_row(
                debtor_class="fund",
                debtor_id=f"fund:{kind}:{town}",
                creditor_kind="fund_claimant_unresolved",
                kind=f"fund_{kind}", original=desired,
                incurred_day=day,
                source_leg_id=f"ba3:fund:{town}:{kind}:{day}",
                town=town))
        rows: List[Dict[str, Any]] = []
        credited_total = 0.0
        treasury_total = 0.0
        unpaid_total = 0.0
        if dest == "payable":
            # BA3 Q1: no family credit, no source debit,
            # one idempotent payable per town/kind/day.
            # recipients diagnostic only, never divisor.
            note_payable(self, payable_row(
                debtor_class="fund",
                debtor_id=f"fund:{kind}:{town}",
                creditor_kind="fund_claimant_unresolved",
                kind=f"fund_{kind}", original=desired,
                incurred_day=day,
                source_leg_id=f"ba3:fund:{town}:{kind}:{day}",
                town=town))
            unpaid_total = desired
            self.fund_payment_traces_unpaid.append(
                {"day": day, "town": town, "kind": kind,
                 "desired": desired, "paid": 0.0,
                 "unpaid": desired,
                 "reason": "fund_claimant_unresolved",
                 "recipients": float(recipients)})
            return {"destination": "payable",
                    "credited_total": 0.0,
                    "treasury_total": 0.0,
                    "unpaid_total": unpaid_total, "rows": []}
        if dest == "family":
            fams = []
            try:
                fams = (self.families_by_town() or {}).get(town, []) or []
            except Exception:
                fams = []
            fams = sorted(
                fams, key=lambda f: str(getattr(f, "entity_id", "")))
            n = len(fams)
            if n >= 1 and paid > 0.0:
                # 6430 claimant assignment: members-weighted
                # (residence+membership relation), sorted id
                # tiebreak only, paired fund debit upstream.
                if getattr(self, "_ba3_off", False):
                    _share = paid / n
                    _amounts = [_share if i < n - 1
                                else paid - _share * (n - 1)
                                for i in range(n)]
                else:
                    _w = [max(1.0, float(len(getattr(
                        f, "members", []) or []))) for f in fams]
                    _wt = sum(_w)
                    _acc = 0.0
                    _amounts = []
                    for i in range(n):
                        _a = (paid * _w[i] / _wt if i < n - 1
                              else paid - _acc)
                        _acc += _a
                        _amounts.append(_a)
                for i, fam in enumerate(fams):
                    amount = _amounts[i]
                    fam.cash += amount
                    row = {"day": day, "town": town, "kind": kind,
                           "family_id": str(getattr(
                               fam, "entity_id", "")),
                           "amount": float(amount),
                           "credited_to_family": float(amount)}
                    self.fund_payment_traces_today.append(dict(row))
                    self.fund_payment_traces_cum.append(dict(row))
                    rows.append(row)
                    credited_total += amount
            elif n == 0 and paid > 0.0:
                self.anomalies.append(
                    {"type": "fund_payment_no_family",
                     "day": day, "town": town, "kind": kind,
                     "amount": paid})
            if not getattr(self, "_ba3_off", False):
                note_counter(self, "fund_routed", credited_total)
            self.record_fund_payment(
                day, town, kind, paid, fund_before, fund_after,
                payin, payee=f"families:{town}",
                edge=EDGE_FUND_TO_FAMILY)
            unpaid_total = max(0.0, desired - paid)
            if unpaid_total > 0.0:
                self.fund_payment_traces_unpaid.append(
                    {"day": day, "town": town, "kind": kind,
                     "desired": desired, "paid": paid,
                     "unpaid": unpaid_total, "reason": "shortfall"})
        elif dest == "treasury":
            gov = None
            deb = getattr(self, "_treasury_debitor", None)
            if deb is not None:
                try:
                    gov = deb.government_for(kind, town)
                except Exception:
                    gov = None
            if gov is None:
                # Destination re-derived as treasury but the
                # government is gone: retain (no row) + anomaly.
                self.fund_payment_traces_unpaid.append(
                    {"day": day, "town": town, "kind": kind,
                     "desired": desired, "paid": paid,
                     "unpaid": desired, "reason": "retain"})
                self.anomalies.append(
                    {"type": "fund_payment_retained",
                     "day": day, "town": town, "kind": kind,
                     "amount": desired, "reason": "no_treasury"})
                return {"destination": "retain",
                        "credited_total": 0.0, "treasury_total": 0.0,
                        "unpaid_total": desired, "rows": []}
            if paid > 0.0:
                gov.add_revenue(paid)
                treasury_total = paid
            self.record_fund_payment(
                day, town, kind, paid, fund_before, fund_after,
                payin, payee=f"treasury:{getattr(gov, 'entity_id', '')}",
                edge=EDGE_FUND_TO_TREASURY)
            unpaid_total = max(0.0, desired - paid)
            if unpaid_total > 0.0:
                self.fund_payment_traces_unpaid.append(
                    {"day": day, "town": town, "kind": kind,
                     "desired": desired, "paid": paid,
                     "unpaid": unpaid_total, "reason": "shortfall"})
        else:  # retain
            unpaid_total = desired
            self.fund_payment_traces_unpaid.append(
                {"day": day, "town": town, "kind": kind,
                 "desired": desired, "paid": paid,
                 "unpaid": unpaid_total, "reason": "retain"})
            self.anomalies.append(
                {"type": "fund_payment_retained",
                 "day": day, "town": town, "kind": kind,
                 "amount": desired, "reason": "no_treasury"})
        return {"destination": dest, "credited_total": credited_total,
                "treasury_total": treasury_total,
                "unpaid_total": unpaid_total, "rows": rows}

    def begin_day(self, day: int) -> None:
        self.day = int(day)
        self.wage_trace_today = {}
        self.wage_payment_traces_today = []

    def apply_wage_trace_entry(
        self,
        kind: str,
        town: str,
        gross: float,
        withholding: float,
        proved: bool,
        reason: str,
        net_credited=None,
        unpaid: float = 0.0,
        debit: float = 0.0,
        unnet: float = 0.0,
    ) -> float:
        """Record one traced wage kind/town; credit net if proved.

        Returns the net amount credited to the pool (0.0 for
        unproved kinds). Net = gross - withholding, floored at
        0.0: withholding is never deducted twice.
        """
        gross = float(gross)
        withholding = float(withholding)
        if (proved and kind in PROVED_WAGE_KINDS
                and not (kind == "ops" and getattr(
                    self, "lane_b_off", False))):
            net = (float(net_credited)
                   if net_credited is not None
                   else max(0.0, gross - withholding))
        else:
            net = 0.0
            if kind not in self.wage_flags:
                self.wage_flags[kind] = reason
        record = {
            "gross": gross,
            "withholding": withholding,
            "net_credited": net,
            "unpaid": float(unpaid),
            "debit": float(debit),
            "unnet": float(unnet),
            "proved": bool(proved),
            "reason": reason,
        }
        for store in (self.wage_trace_today, self.wage_trace_cum):
            per_town = store.setdefault(kind, {})
            prior = per_town.get(town)
            if prior is None:
                per_town[town] = dict(record)
            else:
                prior["gross"] += gross
                prior["withholding"] += withholding
                prior["net_credited"] += net
                prior["unpaid"] = prior.get("unpaid", 0.0) + float(unpaid)
                prior["debit"] = prior.get("debit", 0.0) + float(debit)
                prior["unnet"] = prior.get("unnet", 0.0) + float(unnet)
                prior["proved"] = bool(proved)
                prior["reason"] = reason
        # T3: no pool exists; the net is recorded in the trace
        # above (and family-credited per-payment via
        # apply_wage_payment_traces when the P1b switch is on).
        return net

    def apply_wage_trace(
        self, trace: Dict[str, Dict[str, Dict[str, Any]]]
    ) -> Dict[str, float]:
        """Apply a CompaniesWorld wage_trace_today mapping."""
        credited: Dict[str, float] = {}
        for kind in sorted(trace):
            for town in sorted(trace[kind]):
                rec = trace[kind][town]
                net = self.apply_wage_trace_entry(
                    kind,
                    town,
                    float(rec.get("gross", 0.0)),
                    float(rec.get("withholding", 0.0)),
                    bool(rec.get("proved", False)),
                    str(rec.get("reason", "")),
                    net_credited=rec.get("net_credited"),
                    unpaid=float(rec.get("unpaid", 0.0)),
                    debit=float(rec.get("debit", 0.0)),
                    unnet=float(rec.get("unnet", 0.0)),
                )
                credited[f"{kind}|{town}"] = net
        return credited

    def apply_wage_payment_traces(
        self, day: int, bills, families_by_town: Dict[str, list],
        credit_families: bool = False,
    ) -> Dict[str, Any]:
        """Build per-payment trace rows for one day's wage bills.

        Joins CompaniesWorld per-operation bills with live family
        records (wage_service.trace_rows_for_bills). Record only:
        no pool is credited, no cash moves, no amount changes.
        P1: pending family credits are recorded separately (each
        pending row carries credited_to_family 0.0); no cash moves.
        P1b: with credit_families, proved-kind rows (services /
        utilities / haulers) credit the named family net of the
        bill's withholding; ops/grid rows stay record-only
        (margin-netted, no cash outflow: crediting them would
        invent cash). The pool credit for proved kinds stops in
        apply_wage_trace_entry when the P1b switch is on, so no
        wage lands twice.
        Returns {"rows": [...], "unresolved": [...]}; rows land
        in wage_payment_traces_today/_cum.
        """
        rows, unresolved = trace_rows_for_bills(
            day, bills, families_by_town)
        self.wage_payment_traces_today = [dict(r) for r in rows]
        self.wage_payment_traces_cum.extend(dict(r) for r in rows)
        self.wage_payment_traces_unresolved = [
            dict(b) for b in unresolved]
        pending = [dict(r, credited_to_family=0.0) for r in rows]
        credited_total = 0.0
        # R5 remedy split weights per town (6306): live
        # household members; town-aggregate credit is exact
        # per-employer (same weights all employers in town
        # that day), residual to first weighted household.
        _split_w = {}
        for _t, _fams in (families_by_town or {}).items():
            _ws = [(f, float(len(getattr(f, "members", []) or [])))
                   for f in sorted(_fams or [], key=lambda f: str(
                       getattr(f, "entity_id", "")))]
            _ws = [(f, w) for f, w in _ws if w > 0]
            _split_w[str(_t)] = (_ws, sum(w for _f, w in _ws))
        _ops_town_net = {}
        if credit_families:
            _bills = [dict(b) for b in (bills or [])]
            for _row, _pend in zip(rows, pending):
                if _row.get("employer_kind") not in PROVED_WAGE_KINDS:
                    continue
                if (_row.get("employer_kind") == "ops"
                        and getattr(self, "lane_b_off", False)):
                    continue
                _bill = None
                for _cand in _bills:
                    if (str(_cand.get("employer_id", "")) == str(_row.get("employer_id", ""))
                            and str(_cand.get("town", "")) == str(_row.get("town", ""))
                            and float(_cand.get("amount", 0.0)) == float(_row.get("amount", 0.0))):
                        _bill = _cand
                        _bills.remove(_cand)
                        break
                if _bill is None:
                    continue
                _fam = None
                for _fams in (families_by_town or {}).values():
                    for _f in _fams:
                        if str(getattr(_f, "entity_id", "")) == str(_row.get("recipient_family_id", "")):
                            _fam = _f
                            break
                    if _fam is not None:
                        break
                if _fam is None:
                    continue
                _net = max(0.0, float(_row.get("amount", 0.0))
                           - float(_bill.get("withholding", 0.0)))
                if _row.get("employer_kind") == "ops":
                    # Credit only the debited leg: closed /
                    # no-household bills debit 0, credit 0,
                    # net stays filed unpaid on the bill.
                    _net = min(_net, float(
                        _bill.get("debit", 0.0)))
                    _pend["unpaid"] = float(
                        _bill.get("unpaid", 0.0))
                    _pend["debit"] = float(_bill.get("debit", 0.0))
                    _pend["unnet"] = float(_bill.get("unnet", 0.0))
                    _ws, _wtot = _split_w.get(
                        str(_row.get("town", "")), ([], 0.0))
                    if _net > 0 and _wtot <= 0:
                        _pend["unpaid"] += _net
                        note_payable(self, payable_row(
                            debtor_class="employer",
                            debtor_id=str(_row.get(
                                "employer_id", "")) or str(
                                _row.get("town", "")),
                            creditor_kind=(
                                "ops_wage_earner_unresolved"),
                            kind="ops_wage", original=_net,
                            incurred_day=int(day),
                            source_leg_id=(
                                f"ba3:ops_wage:"
                                f"{_row.get('town', '')}:{day}"),
                            town=str(_row.get("town", ""))))
                        _net = 0.0
                    _pend["split_recipients"] = len(_ws)
                    _pend["split_top_share"] = (
                        max((w for _f, w in _ws), default=0.0)
                        / _wtot if _wtot > 0 else 0.0)
                    _pend["split_weight"] = "household-members"
                    _pend["split_weight_total"] = _wtot
                    _pend["split_residual_family_id"] = (
                        str(getattr(_ws[0][0], "entity_id", ""))
                        if _ws else "")
                    _town = str(_row.get("town", ""))
                    # 6430 earner assignment: town families
                    # members-weighted, employer debit in levy.
                    _ops_town_net[_town] = (
                        _ops_town_net.get(_town, 0.0) + _net)
                    _pend["credited_to_family"] = _net
                    credited_total += _net
                    note_counter(self, "ops_routed", _net)
                    continue
                _fam.cash += _net
                _pend["credited_to_family"] = _net
                credited_total += _net
            for _town, _total in _ops_town_net.items():
                if _total <= 0:
                    continue
                _ws, _wtot = _split_w.get(_town, ([], 0.0))
                if _wtot <= 0:
                    continue
                _paid = 0.0
                for _f, _w in _ws:
                    _share = _total * _w / _wtot
                    _f.cash += _share
                    _paid += _share
                _ws[0][0].cash += _total - _paid
        return {"rows": [dict(r) for r in rows],
                "unresolved": [dict(b) for b in unresolved],
                "pending": [dict(p) for p in pending],
                "credited_total": credited_total}

    def identities_ok(self, tol: float = 1e-6) -> bool:
        if getattr(self, "_ba3_off", False):
            return True
        # BA3 (6423): precondition-positive per class;
        # opening census + payable schema/tamper gaps.
        return not self.identity_gaps()

    def identity_gaps(self) -> Dict[str, float]:
        if getattr(self, "_ba3_off", False):
            return {}
        gaps = payable_gaps(self)
        if not getattr(self, "ba3_opening", None) and \
                getattr(get_payables(self), "rows", None):
            gaps["ba3_opening_absent"] = float("inf")
        return gaps

    def p0_facts(self) -> Dict[str, Any]:
        """P0 baseline facts for the family-cash lane (re-panel).
        Counters only; not part of snapshot()/to_state()."""
        return {
            "p0_min_balance": dict(self.p0_min_balance),
            "p0_deficit_days": dict(self.p0_deficit_days),
            "p0_wages_net_credited": dict(self.p0_wages_net_credited),
        }

    def snapshot(
        self,
        day: int,
        populations: Dict[str, float],
        recipients: Dict[str, float],
        population_sources: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        """One day's pool figures. Denominators are filed, not assumed."""
        # T3: no pools exist; the snapshot carries no pool rows.
        rows = []
        trace_rows = []
        for kind in sorted(self.wage_trace_today):
            for town in sorted(self.wage_trace_today[kind]):
                rec = self.wage_trace_today[kind][town]
                trace_rows.append({
                    "kind": kind,
                    "town": town,
                    "gross": float(rec["gross"]),
                    "withholding": float(rec["withholding"]),
                    "net_credited": float(rec["net_credited"]),
                    "proved": bool(rec["proved"]),
                    "reason": str(rec["reason"]),
                })
        return {
            "day": int(day),
            "pools": rows,
            "pool_count": len(rows),
            "total_balance": 0.0,
            "total_inflows": 0.0,
            "total_outflows": 0.0,
            "identity_gaps": self.identity_gaps(),
            "identities_ok": self.identities_ok(),
            "wage_trace_today": trace_rows,
            "wage_payment_traces_today": [
                dict(r) for r in self.wage_payment_traces_today],
            "wage_payment_traces_total": sum(
                float(r["amount"])
                for r in self.wage_payment_traces_today),
            "fund_payment_traces_today": [
                dict(r) for r in self.fund_payment_traces_today],
            "wage_flags": dict(self.wage_flags),
            "anomalies": list(self.anomalies),
            "fx_rate_term_open": FX_RATE_TERM_OPEN,
            "h_t4_zone_flow_open": H_T4_ZONE_FLOW_OPEN,
        }

    def to_state(self) -> Dict[str, Any]:
        return {
            "day": int(self.day),
            "wage_trace_cum": json.loads(json.dumps(self.wage_trace_cum, default=str)),
            "wage_trace_today": json.loads(json.dumps(self.wage_trace_today, default=str)),
            "wage_payment_traces_cum": json.loads(json.dumps(
                self.wage_payment_traces_cum, default=str)),
            "wage_payment_traces_today": json.loads(json.dumps(
                self.wage_payment_traces_today, default=str)),
            "fund_payment_traces_cum": json.loads(json.dumps(
                self.fund_payment_traces_cum, default=str)),
            "fund_payment_traces_today": json.loads(json.dumps(
                self.fund_payment_traces_today, default=str)),
            "fund_payment_traces_unpaid": json.loads(json.dumps(
                self.fund_payment_traces_unpaid, default=str)),
            "wage_flags": dict(self.wage_flags),
            "anomalies": list(self.anomalies),
            "debit_rows": [dict(r) for r in self.debit_rows],
            "ba3_payables": get_payables(self).to_rows(),
            "ba3_payable_count": int(
                getattr(self, "_ba3_payable_count", 0)),
            "ba3_opening": dict(
                getattr(self, "ba3_opening", {}) or {}),
            "ba3_shadow_kinds": dict(
                getattr(self, "ba3_shadow_kinds", {}) or {}),
        }

    @classmethod
    def from_state(cls, state: Dict[str, Any]) -> "HouseholdCashLedger":
        ledger = cls()
        ledger.day = int(state.get("day", 0))
        ledger.wage_trace_cum = state.get("wage_trace_cum") or {}
        ledger.wage_trace_today = state.get("wage_trace_today") or {}
        ledger.wage_payment_traces_cum = (
            state.get("wage_payment_traces_cum") or [])
        ledger.wage_payment_traces_today = (
            state.get("wage_payment_traces_today") or [])
        ledger.fund_payment_traces_cum = (
            state.get("fund_payment_traces_cum") or [])
        ledger.fund_payment_traces_today = (
            state.get("fund_payment_traces_today") or [])
        ledger.fund_payment_traces_unpaid = (
            state.get("fund_payment_traces_unpaid") or [])
        ledger.wage_flags = dict(state.get("wage_flags") or {})
        ledger.anomalies = list(state.get("anomalies") or [])
        ledger.debit_rows = [dict(r) for r in (state.get("debit_rows") or [])]
        from world_sim.entity_purse import PayableLedger
        ledger.ba3_payables = PayableLedger.from_rows(
            state.get("ba3_payables") or [])
        ledger._ba3_payable_count = int(
            state.get("ba3_payable_count",
                      len(ledger.ba3_payables.rows)))
        ledger.ba3_opening = dict(state.get("ba3_opening") or {})
        ledger.ba3_shadow_kinds = dict(
            state.get("ba3_shadow_kinds") or {})
        return ledger


# ---------------------------------------------------------------- publisher
def collect_day(
    ledger: HouseholdCashLedger,
    day: int,
    populations: Dict[str, float],
    recipients: Dict[str, float],
    population_sources: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """One day's pool snapshot. Read-only on the ledger."""
    return ledger.snapshot(day, populations, recipients, population_sources)


def pool_rows(snapshot: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Flat per-town rows for CSV from a collect_day snapshot."""
    rows = []
    for row in snapshot.get("pools", []):
        flat: Dict[str, Any] = {
            "day": snapshot["day"],
            "town": row["town"],
            "balance": row["balance"],
            "population": row["population"],
            "population_source": row["population_source"],
            "recipients_today": row["recipients_today"],
            "balance_per_capita": row["balance_per_capita"],
            "balance_per_recipient": row["balance_per_recipient"],
            "deficit": row["deficit"],
            "identity_gap": row["identity_gap"],
        }
        for kind in INFLOW_KINDS:
            flat[f"in_{kind}"] = row["inflows"][kind]
        for kind in OUTFLOW_KINDS:
            flat[f"out_{kind}"] = row["outflows"][kind]
        rows.append(flat)
    return rows


def write_daily_csv(rows: List[Dict[str, Any]], path: Any) -> None:
    """Write per-town-per-day pool rows to CSV."""
    path = Path(path)
    fieldnames = (
        ["day", "town", "balance", "population", "population_source",
         "recipients_today", "balance_per_capita", "balance_per_recipient",
         "deficit", "identity_gap"]
        + [f"in_{k}" for k in INFLOW_KINDS]
        + [f"out_{k}" for k in OUTFLOW_KINDS]
    )
    with open(path, "w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k) for k in fieldnames})


def write_snapshot_json(snapshot: Dict[str, Any], path: Any) -> None:
    with open(path, "w") as fh:
        json.dump(snapshot, fh, indent=1, default=str)


# ---------------------------------------------------------------- wrapper
class HouseholdCashWorld:
    """Outermost wrapper: base world + household-cash pools.

    Steps the base world, then collects that day's fund reroute
    (already credited by the safety-net sink during the base
    step), wage trace (CompaniesWorld), and market shadow
    (MarketWorld cumulative reader, diffed per day) into the
    ledger. The wrapper moves no backbone cash: fills, formation, and
    fund settlement run exactly as in the base world — but Q5
    fund credits land in named families' cash, and families
    spend that cash (closure-listing vehicle purchases), so
    base totals differ on vehicles / register_entries only
    (see test_wrapper_is_zero_diff_on_base_totals).
    """

    # P1b (builder addition B1, re-panel G1): the wage-crediting
    # switch is ON from the P1b phase: proved-kind wage nets
    # credit named families per-payment instead of the pool.
    # The form provides the switch (read in step() /
    # apply_wage_trace_entry) but no setter; without this line
    # P1b is vacuous in-run and G2 cannot hold.
    wage_credit_to_families = True
    # H2 (6279): _income_off/_payments_off parent-exact whole
    # lane. Both True = H1 inert shadow exact; _payments_off
    # alone = +income rung; both False = live billing.
    _income_off = False
    _payments_off = False
    # Power paid leg (6279 Q4): _power_off True = parent
    # (merge 138) exact form, power socket minted filed,
    # paid 0. Both False = household power bill live.
    _power_off = False
    # Step 5 MONEY (6290): _money_off True = parent
    # (merge 141) exact trajectory, market household
    # due filed paid 0, anomaly parent form.
    _money_off = False
    # Remainders Lane A (register 6300): _lane_a_off True =
    # parent (merge144) exact: food free draw priced paid 0,
    # power interface proxy due paid 0. Store seed sponsor
    # debit + successor food rows already live parent form.
    _lane_a_off = False
    # Remainders Lane B R3 (register 6305 Q2): _r3_off True
    # = parent (merge145) exact record form: no absent_due /
    # unpaid_present slot or row fields. Record-only in both
    # forms, zero flow; R5 ops wage flow held separately.
    _r3_off = False
    # Remainders Lane B R5 remedy (register 6305 Q3/6306):
    # _lane_b_off True = R3-merge parent form: ops net
    # credited 0, no un-net/debit/family-credit legs.
    _lane_b_off = False
    # BA3 entity-class purses (6423/6424): _ba3_off True
    # restores BA2-parent exact per path.
    _ba3_off = False

    def __init__(self, seed: int = 20261024, base: Any = None):
        if base is None:
            from world_sim.food_chain import FoodChainWorld

            base = FoodChainWorld(seed=seed)
        self.seed = seed
        self.day = 0
        self.base = base
        self.cw = getattr(base, "cw", None)
        # GP9 prerequisite (register 6078-6080): adopt the
        # HousingWorld-owned household ledger by identity when
        # the base stack has one; never create a second. A
        # housing without the attribute (pre-prerequisite
        # pickle / mock) gets the new ledger attached as its
        # own. No HousingWorld (stub base): this wrapper is
        # the only household-ledger holder in the stack.
        housing = self._find_obj("HousingWorld")
        if housing is not None:
            ledger = getattr(housing, "ledger", None)
            if ledger is None:
                ledger = HouseholdCashLedger()
                housing.ledger = ledger
            ledger.attach_housing(housing)
            self.ledger = ledger
        else:
            self.ledger = HouseholdCashLedger()
        self.history: List[Dict[str, Any]] = []
        # Wage lane leg 1: today's per-payment trace rows, joined
        # in step() from the companies bills + housing families.
        self.wage_payment_traces_today: List[Dict[str, Any]] = []
        self.wage_payment_traces_unresolved_today: List[Dict[str, Any]] = []
        self._companies = self._find_obj("CompaniesWorld")
        self._safety_net = self._find_obj("SafetyNetWorld")
        self._market = self._find_obj("MarketWorld")
        self._governments = self._find_obj("GovernmentsWorld")
        # F3: outside reader over the debit ledger, and the
        # treasury debitor that funds fund pay-ins from named
        # treasuries. Both are attached, never invented.
        self.reader = CashDebitReader(
            ledger=self.ledger, market=self._market,
            safety_net=self._safety_net, governments=self._governments)
        self._treasury_debitor = (
            TreasuryDebitor(self._governments, self.ledger)
            if self._governments is not None else None)
        self._attach_sink()

    # -- chain walk (same vars-traversal as food_chain/fertility) --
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
        for obj in self._walk():
            if type(obj).__name__ == type_name:
                return obj
        return None

    def _attach_sink(self) -> None:
        if self._safety_net is not None:
            self._safety_net.household_cash_sink = self.ledger
            if self._treasury_debitor is not None:
                self._safety_net.treasury_debitor = self._treasury_debitor
        # Q5 destination wiring: the sink (ledger) resolves live
        # families per town from its HousingWorld at call time
        # and the level-matched treasury itself. Resumed
        # pre-prerequisite wrappers re-attach housing here.
        if getattr(self.ledger, "_housing", None) is None:
            housing = self._find_obj("HousingWorld")
            if housing is not None:
                if getattr(housing, "ledger", None) is None:
                    housing.ledger = self.ledger
                self.ledger.attach_housing(housing)
        self.ledger._treasury_debitor = self._treasury_debitor
        self._attach_shadow_sink()

    # H1: layers carrying category-B recorder calls. Sink is
    # the ledger; absent sink (standalone/earth) = no rows.
    _SHADOW_SINK_LAYERS = frozenset({
        "CompaniesWorld", "ConstructionWorld",
        "UnifiedConstructionWorld", "ServicesWorld",
        "TransportWorld", "MediaWorld", "CommunicationLayer",
        "InsuranceWorld", "PropertyWorld", "GovernmentsWorld",
        "JusticeWorld", "TradesWorld", "BorderCoreWorld",
        "EducationWorld", "HealthWorld", "EmergencyWorld",
        "SecurityForcesWorld", "MissingGapsWorld",
        "InnovationWorld", "ReligionCultureWorld",
        "InfrastructureWorld", "VehiclesWorld", "MachineryWorld",
        "ModulesWorld", "SupplyChainWorld", "MarketWorld",
        "FoodChainWorld"})

    def _attach_shadow_sink(self) -> None:
        if getattr(self, "_shadow_sink_attached", False):
            return
        self._shadow_sink_attached = True
        for obj in self._walk():
            if type(obj).__name__ in self._SHADOW_SINK_LAYERS:
                try:
                    obj.household_shadow_sink = self.ledger
                except Exception:
                    pass

    def _bill_layers(self):
        layers = getattr(self, "_h2_layers", None)
        if layers is None:
            layers = self._h2_layers = {
                name: self._find_obj(name) for name in (
                    "ServicesWorld", "MediaWorld",
                    "CommunicationLayer", "InfrastructureWorld",
                    "TransportWorld", "BudgetLayer")}
        return layers

    def _bill_entries(self):
        """Live bill payees with cumulative revenue counters.
        Due today = counter diff; unpaid clawed back from the
        provisional mint (cash + revenue counter), so layer
        cash identities hold and paid = funded only."""
        layers = self._bill_layers()
        reg = {}
        if self._companies is not None:
            reg = getattr(getattr(self._companies, "registry", None),
                          "companies", {}) or {}
        out = []
        svc = layers.get("ServicesWorld")
        for biz in getattr(svc, "businesses", []) or []:
            if getattr(biz, "funding", "market") == "market":
                out.append(("services", biz.town, biz.entity_id,
                            biz, "revenue_total",
                            [(biz, "cash"), (biz, "revenue_total")]))
        media = layers.get("MediaWorld")
        for m in getattr(media, "companies", []) or []:
            comp = reg.get(m.company_id)
            claw = [(m, "sub_revenue_total")]
            if comp is not None:
                claw += [(comp, "cash"), (comp, "revenue_total")]
            out.append(("media", m.town, m.company_id, m,
                        "sub_revenue_total", claw))
        comm = layers.get("CommunicationLayer")
        for node in getattr(comm, "nodes", []) or []:
            comp = reg.get(node.company_id)
            claw = [(node, "billed_total")]
            if comp is not None:
                claw += [(comp, "cash"), (comp, "revenue_total")]
            out.append(("telecom", node.town, node.company_id,
                        node, "billed_total", claw))
        infra = layers.get("InfrastructureWorld")
        for fac in (getattr(infra, "facilities", {}) or {}).values():
            if getattr(fac, "kind", "") == "transit":
                out.append(("transit", fac.town, fac.key, fac,
                            "revenue",
                            [(fac, "cash"), (fac, "revenue")]))
        trans = layers.get("TransportWorld")
        for tc in getattr(trans, "companies", []) or []:
            comp = reg.get(tc.company_id)
            claw = [(tc, "revenue_total"),
                    (tc, "fare_revenue_total")]
            if comp is not None:
                claw += [(comp, "cash"), (comp, "revenue_total")]
            out.append(("fares", tc.town, tc.company_id, tc,
                        "fare_revenue_total", claw))
        for acc in getattr(trans, "accommodations", []) or []:
            comp = reg.get(acc.company_id)
            claw = [(acc, "revenue_total")]
            if comp is not None:
                claw += [(comp, "cash"), (comp, "revenue_total")]
            out.append(("accommodation", acc.town, acc.company_id,
                        acc, "revenue_total", claw))
        if not getattr(self, "_power_off", False):
            # Power paid leg: town grid distributor (max one
            # per town, may be absent = no entry, due 0 named
            # in settle). Due = household_retail_cum diff
            # ($6 x household delivered units, tariff frozen);
            # unpaid clawed from provisional mint on op cash +
            # counter and the mirrored Company cash/revenue
            # (media/telecom precedent; revenue credited
            # max(0, delta) in companies merge, over-claw
            # measured in probe, never silently netted).
            cw = getattr(self, "cw", None)
            if cw is None and self._companies is not None:
                cw = getattr(self._companies, "cw", None)
            registry = getattr(self._companies, "registry", None)
            for op in (getattr(cw, "operations", {}) or {}).values():
                if getattr(op, "kind", "") != "distributor":
                    continue
                claw = [(op, "cash"), (op, "household_retail_cum")]
                comp = (registry.company_for_source(op.entity_id)
                        if registry is not None else None)
                if comp is not None:
                    claw += [(comp, "cash"),
                             (comp, "revenue_total")]
                out.append(("power", op.town, op.entity_id, op,
                            "household_retail_cum", claw))
        return out

    def _bill_snapshot(self):
        return {id(e[3]): float(getattr(e[3], e[4], 0.0) or 0.0)
                for e in self._bill_entries()}

    def _bills_today(self, before):
        bills = []
        for kind, town, payee, obj, attr, claw in \
                self._bill_entries():
            due = float(getattr(obj, attr, 0.0) or 0.0) - \
                before.get(id(obj), 0.0)
            if due > 1e-12:
                bills.append({"kind": kind, "town": str(town),
                              "payee_id": str(payee), "due": due,
                              "claw": claw})
        return bills

    def _food_free_draw_priced_today(self) -> float:
        """Remainder, same breath: today's free household food
        draw (food_chain hh_direct units) priced at market
        food clearing, filed never charged -- no seller bought
        that stock, charging it would mint a payee. Solvency
        claims stay gated until delivered checkout > 0."""
        food = self._find_obj("FoodChainWorld") \
            if not hasattr(self, "_food_obj") else self._food_obj
        self._food_obj = food
        if food is None or self._market is None:
            return 0.0
        price = {}
        for r in reversed(getattr(self._market, "day_records",
                                  []) or []):
            if int(r.day) < int(self.day):
                break
            if r.good == "food" and int(r.day) == int(self.day):
                price[r.town] = float(r.clearing_price or 0.0)
        total = 0.0
        by_town = {}
        for r in reversed(getattr(food, "food_day_rows", [])
                          or []):
            if int(r.get("day", -1)) < int(self.day):
                break
            if int(r.get("day", -1)) == int(self.day):
                # hh_direct not published; draw minus paid
                # shelf minus sales = free component.
                free = max(0.0, float(r.get("hh_draw", 0.0))
                           - float(r.get("paid_shelf", 0.0))
                           - float(r.get("sale_household", 0.0)))
                amt = free * price.get(r.get("town", ""), 0.0)
                total += amt
                town = str(r.get("town", ""))
                by_town[town] = by_town.get(town, 0.0) + amt
        self._lane_a_due_by_town = by_town
        return total

    def _lane_a_sellers(self, town):
        """Named operating store sellers in town, weight =
        facility food stock (drawn stock already debited in
        food_chain shelf_debit; weight allocates credit)."""
        out = []
        if self._companies is None:
            return out
        reg = (getattr(getattr(self._companies, "registry", None),
                       "companies", {}) or {})
        cw = getattr(self._companies, "cw", None)
        facs = getattr(cw, "facilities", {}) or {}
        for st in getattr(self._companies, "stores", []) or []:
            if str(getattr(st, "town", "")) != str(town):
                continue
            if getattr(st, "status", "") != "operating":
                continue
            comp = reg.get(st.company_id)
            if comp is None or getattr(comp, "status", "") == "closed":
                continue
            fac = facs.get(st.company_id)
            stock = float((getattr(fac, "stock", {}) or {}).get(
                "food", 0.0)) if fac is not None else 0.0
            out.append((str(st.company_id), comp, max(stock, 0.0)))
        return sorted(out, key=lambda e: e[0])

    def _lane_a_food_leg(self, town, due, households, persons_t,
                         sellers):
        """R2: households pay free-draw due pro-rata persons,
        paid_h=min(cash,due_h) never negative; seller credit
        pro-rata stock weight (equal if stock all zero but
        seller present); absent seller paid 0 unpaid filed."""
        due = float(due)
        cash_before = sum(float(h.cash) for h in households)
        paid_t = blocked = 0.0
        if due > 0 and persons_t > 0 and sellers:
            _shares = self._ba3_hh_due(households, due)
            for _i, h in enumerate(households):
                due_h = _shares.get(str(getattr(h,'household_id','') or getattr(h,'entity_id','') or f"hh_idx_{_i}"), 0.0)
                paid = min(float(h.cash), due_h)
                if paid < 0.0:
                    paid = 0.0
                h.cash -= paid
                paid_t += paid
                self._ba3_hh_unpaid(
                    h, "food_free_draw", due_h, paid,
                    creditor_kind="store_seller")
                if paid < due_h - 1e-12:
                    blocked += 1
        unpaid_t = due - paid_t
        credits = []
        if paid_t > 0 and sellers:
            wsum = sum(w for _i, _c, w in sellers)
            for sid, comp, w in sellers:
                share = (paid_t * w / wsum if wsum > 0
                         else paid_t / len(sellers))
                comp.cash += share
                credits.append({"seller_id": sid, "credit": share,
                                "stock_weight": w})
        row = {"day": int(self.day), "town": str(town),
               "kind": "food_free_draw", "due": due,
               "paid": paid_t, "unpaid": unpaid_t,
               "blocked_by_cash": blocked,
               "absent_seller": not sellers,
               "payer_cash_before": cash_before,
               "payer_cash_after": sum(
                   float(h.cash) for h in households),
               "seller_credits": credits}
        rows = getattr(self.ledger, "lane_a_food_rows_cum", None)
        if rows is None:
            rows = self.ledger.lane_a_food_rows_cum = []
        rows.append(row)
        return row

    def _ba3_hh_due(self, households, total):
        """Persons-weighted due shares (6423 allocator);
        parent arithmetic when ba3 off."""
        if getattr(self, "_ba3_off", False):
            persons_t = sum(h.persons for h in households)
            return {h.household_id: (
                float(total) * h.persons / persons_t
                if persons_t > 0 else 0.0)
                for h in households}
        return allocate(float(total), [
            (str(getattr(h, "household_id", "")
                 or getattr(h, "entity_id", "")
                 or f"hh_idx_{i}"),
             float(getattr(h, "persons", 0.0) or 0.0))
            for i, h in enumerate(households)])

    def _ba3_hh_unpaid(self, h, kind, due, paid,
                       creditor_id="", creditor_kind=""):
        if getattr(self, "_ba3_off", False):
            return
        accumulate_unpaid(
            self.ledger, due=float(due), paid=float(paid),
            debtor_class="household",
            debtor_id=str(getattr(h,'household_id','') or getattr(h,'entity_id','')),
            creditor_id=str(creditor_id),
            creditor_kind=str(creditor_kind),
            kind=str(kind), incurred_day=int(self.day),
            source_leg_id=f"ba3:hh:{kind}:{getattr(h,'household_id','') or getattr(h,'entity_id','')}",
            town=str(getattr(h,"town","")))

    def _shadow_settle_day(self, rent_before, bills=None) -> None:
        """H1 shadow settlement: FTE assignment + income/rent
        shadow rows through the shared waterfall. Nothing cut,
        nothing credited to any pre-existing cash; household
        shadow cash/arrears are the only writes."""
        from world_sim.households import settle_waterfall
        housing = getattr(self, "_shadow_housing", None)
        if housing is None:
            housing = self._shadow_housing = \
                self._find_obj("HousingWorld")
        roster = getattr(housing, "household_roster", None) \
            if housing is not None else None
        if roster is None:
            return
        rows = list(getattr(self.ledger, "shadow_rows_today", []))
        # Ops/proved/store shadow rows from companies bills+trace
        # (already-recorded variables, never recomputed).
        if self._companies is not None:
            for bill in getattr(self._companies,
                                "wage_payment_bills_today", []) or []:
                self.ledger.record_shadow_wage(
                    day=self.day, town=bill.get("town", ""),
                    kind="ops_bill",
                    employer_id=bill.get("employer_id", ""),
                    gross=float(bill.get("amount", 0.0)),
                    fte=float(bill.get("workforce", 0.0)),
                    rate_source="published_blended",
                    category="ops_shadow",
                    extra={"e_embedded": float(
                        bill.get("e_embedded", 0.0)),
                        "margin": float(bill.get("margin", 0.0)),
                        "margin_without_wage": float(bill.get(
                            "margin_without_wage", 0.0))})
            for kind, per_town in (getattr(
                    self._companies, "wage_trace_today", {})
                    or {}).items():
                if kind in ("ops", "grid"):
                    continue  # ops above; grid out by name (H1)
                for town, rec in per_town.items():
                    self.ledger.record_shadow_wage(
                        day=self.day, town=town, kind=str(kind),
                        employer_id="",
                        gross=float(rec.get("gross", 0.0)),
                        withholding=float(
                            rec.get("withholding", 0.0)),
                        rate_source="published_blended",
                        category="proved_shadow")
            # H3: store/warehouse payroll unblocks. Staff sits
            # on the registry Company (fac records carry none,
            # so H2 employed-unpaid FTE read 0). Live: debit
            # company cash staff x WAGE_PER_DAY, credit
            # household income proved form, WH 0 named.
            # Payments off: employed-unpaid shadow exact.
            _pay_live = bills is not None
            _reg = getattr(getattr(self._companies, "registry",
                                   None), "companies", {}) or {}
            for fac_kind in ("stores", "warehouses"):
                for fac in getattr(self._companies, fac_kind,
                                   []) or []:
                    comp = _reg.get(getattr(fac, "company_id", ""))
                    staff = float(getattr(comp, "staff", 0.0)
                                  or 0.0) if comp is not None else 0.0
                    if staff > 0 and getattr(
                            fac, "status", "") == "operating" \
                            and getattr(comp, "status", "") != "closed":
                        if _pay_live:
                            from world_sim.companies import (
                                STORE_SEED_PRINCIPAL, WAGE_PER_DAY)
                            gross = staff * WAGE_PER_DAY
                            # Prepaid-or-cut kept. H3 FAIL panel
                            # 2026-12-25 (binding 2-1): store
                            # payroll debits only cash above the
                            # $1000 opening-seed principal --
                            # inventory principal senior to
                            # payroll, realised margin funds it.
                            # Unpaid accrues per-company junior
                            # arrears (named holder, FIFO queue),
                            # repaid only from cash above floor,
                            # senior to current payroll, junior
                            # to principal/inventory. Warehouse
                            # payroll unchanged prepaid-or-cut
                            # (asymmetry named, no floor/arrears).
                            # Closed comp skipped above: debit 0,
                            # arrears stranded + filed.
                            _is_store = fac_kind == "stores"
                            # Closure fallback (6282): floor
                            # kept for first store until counter
                            # closure; floor dies for
                            # replacement (prepaid-or-cut senior,
                            # arrears ledger kept). Arrears-
                            # senior reorder attempt STOPPED
                            # 11d6b88b, reverted.
                            _replacement = bool(getattr(
                                comp, "store_replacement", False))
                            _floor = (STORE_SEED_PRINCIPAL
                                      if _is_store
                                      and not _replacement else 0.0)
                            _cash_before = float(comp.cash)
                            _avail = max(_cash_before - _floor, 0.0)
                            _queue = getattr(
                                comp, "payroll_arrears_queue", None)
                            if _queue is None:
                                _queue = comp.payroll_arrears_queue = []
                            _arrears_before = sum(
                                amt for _d, amt in _queue)
                            arrears_repaid = 0.0
                            if _is_store and _avail > 0 and _queue:
                                arrears_repaid = min(
                                    _avail, _arrears_before)
                                _left = arrears_repaid
                                while _left > 1e-12 and _queue:
                                    _qd, _qa = _queue[0]
                                    if _qa <= _left + 1e-12:
                                        _left -= _qa
                                        _queue.pop(0)
                                    else:
                                        _queue[0] = (_qd, _qa - _left)
                                        _left = 0.0
                                comp.cash -= arrears_repaid
                                _avail -= arrears_repaid
                            paid_gross = min(_avail, gross)
                            comp.cash -= paid_gross
                            comp.wages_total = float(getattr(
                                comp, "wages_total", 0.0)) \
                                + paid_gross + arrears_repaid
                            unpaid_gross = gross - paid_gross
                            if _is_store:
                                if unpaid_gross > 1e-12:
                                    _queue.append(
                                        (int(self.day), unpaid_gross))
                                    comp.payroll_unpaid_streak = int(
                                        getattr(comp,
                                                "payroll_unpaid_streak",
                                                0)) + 1
                                else:
                                    comp.payroll_unpaid_streak = 0
                                _bal = sum(a for _d, a in _queue)
                                comp.payroll_arrears_max = max(
                                    float(getattr(
                                        comp, "payroll_arrears_max",
                                        0.0)), _bal)
                                # Closure trigger (6282 fallback):
                                # existing counter becomes actual
                                # -- arrears > principal OR 90
                                # consecutive unpaid days. Fires
                                # below after today's rows filed.
                                if not getattr(
                                        comp, "would_have_closed_day",
                                        None) and (
                                        _bal > STORE_SEED_PRINCIPAL
                                        or comp.payroll_unpaid_streak
                                        >= 90):
                                    comp.would_have_closed_day = \
                                        int(self.day)
                            _extra = {
                                "unpaid": unpaid_gross,
                                "cash_before": _cash_before,
                                "floor": _floor,
                                "arrears_before": _arrears_before,
                                "arrears_repaid": arrears_repaid,
                                "arrears_after": sum(
                                    a for _d, a in _queue),
                                "cash_after": float(comp.cash)}
                            if arrears_repaid > 0:
                                self.ledger.record_shadow_wage(
                                    day=self.day,
                                    town=str(getattr(fac, "town", "")),
                                    kind=f"{fac_kind}_staff",
                                    employer_id=str(comp.entity_id),
                                    gross=arrears_repaid, fte=0.0,
                                    rate_source="payroll_arrears",
                                    category="proved_shadow",
                                    extra=dict(
                                        _extra,
                                        payer_id=str(comp.entity_id),
                                        payee="household"))
                            if paid_gross > 0:
                                self.ledger.record_shadow_wage(
                                    day=self.day,
                                    town=str(getattr(fac, "town", "")),
                                    kind=f"{fac_kind}_staff",
                                    employer_id=str(comp.entity_id),
                                    gross=paid_gross,
                                    fte=staff * paid_gross / gross,
                                    rate_source="wage_per_day",
                                    category="proved_shadow",
                                    extra=dict(_extra))
                            if unpaid_gross > 0:
                                self.ledger.record_shadow_wage(
                                    day=self.day,
                                    town=str(getattr(fac, "town", "")),
                                    kind=f"{fac_kind}_staff",
                                    employer_id=str(comp.entity_id),
                                    gross=0.0,
                                    fte=staff * unpaid_gross / gross,
                                    rate_source="employed_unpaid",
                                    category="employed_unpaid_shadow",
                                    extra=dict(_extra))
                            if _is_store and getattr(
                                    comp, "would_have_closed_day",
                                    None) == int(self.day) and not getattr(
                                    comp, "h3_closure_day", None):
                                # Liquidation: estate cash pays
                                # arrears wage claim first,
                                # remainder write-off filed
                                # household loss, never minted/
                                # pooled. Stock disposition to
                                # facility loss (identity kept),
                                # staff released, debit 0 after.
                                _bal_close = sum(
                                    a for _d, a in _queue)
                                _estate_paid = min(
                                    max(float(comp.cash), 0.0),
                                    _bal_close)
                                _writeoff = _bal_close - _estate_paid
                                comp.cash -= _estate_paid
                                comp.wages_total = float(getattr(
                                    comp, "wages_total", 0.0)) \
                                    + _estate_paid
                                _cwfac = (getattr(
                                    getattr(self._companies, "cw",
                                            None), "facilities", {})
                                    or {}).get(comp.entity_id)
                                _stock = dict(getattr(
                                    _cwfac, "stock", {}) or {})
                                if _cwfac is not None:
                                    _loss = getattr(
                                        _cwfac, "loss", None)
                                    if _loss is None:
                                        _loss = _cwfac.loss = {}
                                    for _g, _q in _stock.items():
                                        if _q:
                                            _loss[_g] = (
                                                _loss.get(_g, 0.0)
                                                + _q)
                                            _cwfac.stock[_g] = 0.0
                                    _cwfac.status = "closed"
                                _crow = {
                                    "day": int(self.day),
                                    "town": str(getattr(
                                        fac, "town", "")),
                                    "company_id": str(
                                        comp.entity_id),
                                    "generation": int(getattr(
                                        comp, "store_generation",
                                        1)),
                                    "arrears_at_closure": _bal_close,
                                    "estate_paid": _estate_paid,
                                    "writeoff": _writeoff,
                                    "stock_disposition": _stock,
                                    "cash_after": float(comp.cash),
                                    "staff_released": staff}
                                _crows = getattr(
                                    self.ledger,
                                    "h3_closure_rows_cum", None)
                                if _crows is None:
                                    _crows = (self.ledger
                                              .h3_closure_rows_cum) = []
                                _crows.append(_crow)
                                if _estate_paid > 0:
                                    self.ledger.record_shadow_wage(
                                        day=self.day,
                                        town=_crow["town"],
                                        kind="stores_staff",
                                        employer_id=str(
                                            comp.entity_id),
                                        gross=_estate_paid, fte=0.0,
                                        rate_source=(
                                            "payroll_arrears"),
                                        category="proved_shadow",
                                        extra={
                                            "unpaid": 0.0,
                                            "cash_before": (
                                                float(comp.cash)
                                                + _estate_paid),
                                            "floor": _floor,
                                            "arrears_before": (
                                                _bal_close),
                                            "arrears_repaid": (
                                                _estate_paid),
                                            "arrears_after": 0.0,
                                            "cash_after": float(
                                                comp.cash),
                                            "estate": True,
                                            "payer_id": str(
                                                comp.entity_id),
                                            "payee": "household"})
                                comp.payroll_arrears_queue = []
                                comp.h3_closure_day = int(self.day)
                                comp.status = "closed"
                                fac.status = "closed"
                                for _st in getattr(
                                        self._companies, "stores",
                                        []) or []:
                                    if _st.company_id == \
                                            comp.entity_id:
                                        _st.status = "closed"
                                _led = (getattr(
                                    getattr(self._companies, "cw",
                                            None), "ledgers", {})
                                    or {}).get(_crow["town"])
                                if _led is not None:
                                    _led.employed_lab = max(
                                        0.0, _led.employed_lab
                                        - float(getattr(
                                            comp, "staff_lab", 0.0)))
                                    _led.employed_skilled = max(
                                        0.0, _led.employed_skilled
                                        - float(getattr(
                                            comp, "staff_skilled",
                                            0.0)))
                                comp.staff = 0.0
                                comp.workforce = 0.0
                        else:
                            self.ledger.record_shadow_wage(
                                day=self.day,
                                town=str(getattr(fac, "town", "")),
                                kind=f"{fac_kind}_staff",
                                employer_id=str(comp.entity_id),
                                gross=0.0, fte=staff,
                                rate_source="employed_unpaid",
                                category="employed_unpaid_shadow")
        rows = list(getattr(self.ledger, "shadow_rows_today", []))
        # Safety entitlement shadow rows from fund traces today.
        fund_by = {}
        for r in getattr(self.ledger,
                         "fund_payment_traces_today", []) or []:
            if isinstance(r, dict):
                k = (str(r.get("town", "")), str(r.get("kind", "")))
                fund_by[k] = fund_by.get(k, 0.0) + float(
                    r.get("amount", 0.0) or 0.0)
        for (town, kind), amount in sorted(fund_by.items()):
            self.ledger.record_shadow_wage(
                day=self.day, town=town, kind=f"safety_{kind}",
                employer_id="", gross=amount,
                rate_source="fund_entitlement_shadow",
                category="safety_shadow")
        rows = list(getattr(self.ledger, "shadow_rows_today", []))
        income_by_town = {}
        employers_by_town = {}
        for r in rows:
            if r.get("category") == "employed_unpaid_shadow":
                employers_by_town.setdefault(r["town"], []).append(r)
                continue
            income_by_town[r["town"]] = (
                income_by_town.get(r["town"], 0.0)
                + float(r.get("net", 0.0)))
            if float(r.get("fte", 0.0)) > 0:
                employers_by_town.setdefault(r["town"], []).append(r)
        if bills is not None:
            agg0 = self.ledger.shadow_settlement_cum
            def _add(kind, due=0.0, paid=0.0, unpaid=0.0):
                s = agg0.setdefault(kind, {"due": 0.0, "paid": 0.0,
                                           "unpaid": 0.0})
                s["due"] += due; s["paid"] += paid
                s["unpaid"] += unpaid
            # Remainder ledger, same breath: Step 6 (6294)
            # withholding is part of gross wage, paid to
            # treasuries in the levy -- due = paid, never
            # destroyed (key kept, identity form; _gov_off
            # parent form due>0 paid0). Power interface
            # minted (utilities gross proxy, tariff $4/$6
            # frozen, paid claim forbidden), employed-unpaid
            # FTE, food socket filed beside it.
            _wh = sum(float(r.get("withholding", 0.0))
                      for r in rows)
            _gov_off = bool(getattr(
                getattr(self, "_companies", None),
                "_gov_off", False))
            _add("withholding_destroyed", due=_wh,
                 paid=0.0 if _gov_off else _wh)
            _iface_due = sum(
                float(r.get("gross", 0.0)) for r in rows
                if r.get("kind") == "utilities")
            # Lane A R4: utilities wages already debit the
            # utility company and credit household income
            # (named transfer live); slot paid=due identity,
            # no second debit. _lane_a_off: parent paid 0.
            _add("power_interface_minted", due=_iface_due,
                 paid=0.0 if getattr(
                     self, "_lane_a_off", False) else _iface_due)
            _add("employed_unpaid_fte", due=sum(
                float(r.get("fte", 0.0)) for r in rows
                if r.get("category") == "employed_unpaid_shadow"))
            _pay_rows = [r for r in rows if r.get("kind") in
                         ("stores_staff", "warehouses_staff")]
            _pay_paid = sum(float(r.get("gross", 0.0))
                            for r in _pay_rows)
            _pay_unpaid_gross = sum(
                float(r.get("unpaid", 0.0)) for r in _pay_rows
                if r.get("category") == "employed_unpaid_shadow")
            _arr_repaid = sum(
                float(r.get("arrears_repaid", 0.0))
                for r in _pay_rows
                if r.get("rate_source") == "payroll_arrears")
            _arr_accrued = sum(
                float(r.get("unpaid", 0.0)) for r in _pay_rows
                if r.get("kind") == "stores_staff"
                and r.get("category") == "employed_unpaid_shadow")
            # Identity: gross due = paid (current + arrears
            # repaid) + delta-arrears; unpaid filed net.
            _add("store_warehouse_payroll",
                 due=_pay_paid + _pay_unpaid_gross - _arr_repaid,
                 paid=_pay_paid,
                 unpaid=_pay_unpaid_gross - _arr_repaid)
            # Arrears ledger: cum unpaid = live balance;
            # closure write-off filed, never minted.
            _close_today = [r for r in getattr(
                self.ledger, "h3_closure_rows_cum", []) or []
                if r["day"] == int(self.day)]
            _writeoff_today = sum(
                r["writeoff"] for r in _close_today)
            _add("store_payroll_arrears", due=_arr_accrued,
                 paid=_arr_repaid,
                 unpaid=(_arr_accrued - _arr_repaid
                         - _writeoff_today))
            _add("store_arrears_writeoff",
                 due=_writeoff_today)
            _add("store_closures",
                 due=float(len(_close_today)))
            _whc = sum(
                1 for _c in (getattr(getattr(
                    self._companies, "registry", None),
                    "companies", {}) or {}).values()
                if getattr(_c, "would_have_closed_day", None)
                == int(self.day))
            _add("store_would_have_closed", due=float(_whc))
            # H3 food checkout: due filled in waterfall below
            # from today's paid-channel store diffs; socket
            # name kept as mirror, free draw priced filed.
            _add("food"); _add("food_socket")
            if not getattr(self, "_power_off", False):
                _add("power"); _add("power_absent_town_days")
            # Enterprise retail mint remainder, same breath:
            # counter diff over distributor ops, paid 0 until
            # enterprise payer lane. Wholesale $4 leg out.
            _ent_now = {}
            _cw = getattr(self, "cw", None)
            if _cw is None and self._companies is not None:
                _cw = getattr(self._companies, "cw", None)
            for _op in (getattr(_cw, "operations", {})
                        or {}).values():
                if getattr(_op, "kind", "") == "distributor":
                    _ent_now[id(_op)] = float(getattr(
                        _op, "enterprise_retail_cum", 0.0))
            _ent_prev = getattr(self, "_power_ent_prev", {})
            if not getattr(self, "_power_off", False):
                # Step 4 TRADE (6287): minted provisional now
                # funded by enterprise payer debit; paid =
                # companies counter diff, absent-payee due
                # filed separate, never pooled/destroyed.
                _comp = self._companies
                _tp = {a: float(getattr(_comp, a, 0.0) or 0.0)
                       for a in ("trade_power_due_cum",
                                 "trade_power_paid_cum",
                                 "trade_power_absent_cum")}
                _tp_prev = getattr(self, "_trade_power_prev",
                                   {a: 0.0 for a in _tp})
                _paid = (_tp["trade_power_paid_cum"]
                         - _tp_prev["trade_power_paid_cum"])
                _add("power_enterprise_retail_minted", due=sum(
                    v - _ent_prev.get(k, 0.0)
                    for k, v in _ent_now.items()), paid=_paid)
                _add("power_enterprise",
                     due=_tp["trade_power_due_cum"]
                     - _tp_prev["trade_power_due_cum"],
                     paid=_paid,
                     unpaid=_tp["trade_power_absent_cum"]
                     - _tp_prev["trade_power_absent_cum"])
                self._trade_power_prev = _tp
            self._power_ent_prev = _ent_now
            _add("food_free_draw_priced",
                 due=self._food_free_draw_priced_today())
            for _k in ("fares","accommodation","services","media","telecom","transit"):
                _add(_k)
            _add("market_household")
            self.ledger.h2_bill_rows_today = []
            if not hasattr(self.ledger, "h2_bill_rows_cum"):
                self.ledger.h2_bill_rows_cum = []
        rent_after = getattr(housing, "rent_total_by_town", {}) or {}
        for town, town_hh in roster.by_town.items():
            roster.assign_fte(town, employers_by_town.get(town, []))
            working = sum(h.working for h in town_hh)
            town_income = income_by_town.get(town, 0.0)
            per_working = (town_income / working
                           if working > 0 else 0.0)
            rent_due = max(0.0, float(rent_after.get(town, 0.0))
                           - float(rent_before.get(town, 0.0)))
            stock = (getattr(housing, "stocks", {}) or {}).get(town)
            pop_share = 1.0
            if stock is not None:
                denom = stock.rental_pop + stock.rental_family
                pop_share = (stock.rental_pop / denom
                             if denom > 0 else 1.0)
            renters = [h for h in town_hh if h.tenure == "renter"]
            renter_persons = sum(h.persons for h in renters)
            landlord = (getattr(housing, "landlords", {})
                        or {}).get(town)
            landlord_id = str(getattr(landlord, "entity_id", ""))
            landlord_open = getattr(
                landlord, "status", "operating") == "operating"
            # Fast path, same waterfall arithmetic as
            # settle_waterfall: income credit, rent, arrears.
            # Rows today for renters; cumulative aggregates only
            # (per-household cum rows are a D20/memory blowup).
            agg = self.ledger.shadow_settlement_cum
            income_total = 0.0
            # BA3 P3 (6422): shadow income credit abolished,
            # kinds censused named BA6 handoff.
            _ba3_on = not getattr(self, "_ba3_off", False)
            if _ba3_on:
                for _r in rows:
                    _k = str(_r.get("kind", ""))
                    self.ledger.ba3_shadow_kinds[_k] = (
                        self.ledger.ba3_shadow_kinds.get(_k, 0.0)
                        + float(_r.get("net", 0.0)))
            _income_live = not getattr(self, "_income_off", False)
            for h in town_hh:
                inc = per_working * h.working if _income_live else 0.0
                if inc:
                    h.cash += inc
                    income_total += inc
            for kind, due_total, paid_total in (
                    ("income", income_total, income_total),):
                slot = agg.setdefault(
                    kind, {"due": 0.0, "paid": 0.0, "unpaid": 0.0})
                slot["due"] += due_total
                slot["paid"] += paid_total
            if bills is not None:
                # H2 live waterfall: rent -> power socket (0,
                # minted filed) -> arrears -> discretionary
                # frozen order, prepaid-or-cut blocked_by_cash.
                def _slot(kind):
                    return agg.setdefault(
                        kind, {"due": 0.0, "paid": 0.0,
                               "unpaid": 0.0})
                rent_paid_t = rent_unpaid_t = arrears_paid_t = 0.0
                _rent_shares = self._ba3_hh_due(
                    renters, rent_due * pop_share)
                for h in renters:
                    due = _rent_shares.get(str(getattr(h,'household_id','') or getattr(h,'entity_id','')), 0.0)
                    if due > 0:
                        paid = min(h.cash, due) if landlord_open else 0.0
                        h.cash -= paid
                        unpaid = due - paid
                        h.arrears += unpaid
                        self._ba3_hh_unpaid(
                            h, "rent", due, paid,
                            creditor_id=landlord_id,
                            creditor_kind=(
                                "" if landlord_id
                                else "landlord_unresolved"))
                        rent_paid_t += paid; rent_unpaid_t += unpaid
                        self.ledger.shadow_settlement_today.append({
                            "day": int(self.day),
                            "household_id": h.household_id,
                            "town": town, "kind": "rent",
                            "payee_id": landlord_id, "due": due,
                            "paid": paid, "unpaid": unpaid})
                # Power paid leg, CLAIM_ORDER slot rent -> power
                # -> arrears: $6 x household delivered units due
                # to town distributor, split per persons,
                # prepaid-or-cut blocked_by_cash, unpaid clawed
                # from provisional mint (op + Company legs).
                # Absent distributor = named due-0 row, never
                # minted, never pooled. No arrears ledger, no
                # disconnection (prepaid-or-cut form).
                persons_t = sum(h.persons for h in town_hh)
                power_entries = [b for b in bills
                                 if b["town"] == town
                                 and b["kind"] == "power"]
                due_t = sum(b["due"] for b in power_entries)
                paid_t = blocked = 0.0
                if due_t > 0 and persons_t > 0:
                    _shares = self._ba3_hh_due(town_hh, due_t)
                    for h in town_hh:
                        due = _shares.get(str(getattr(h,'household_id','') or getattr(h,'entity_id','')), 0.0)
                        paid = min(h.cash, due)
                        h.cash -= paid; paid_t += paid
                        self._ba3_hh_unpaid(
                            h, "power", due, paid,
                            creditor_id=(
                                power_entries[0]["payee_id"]
                                if power_entries else ""),
                            creditor_kind=(
                                "" if power_entries
                                else "distributor_unresolved"))
                        if paid < due - 1e-12:
                            blocked += 1
                unpaid_t = due_t - paid_t
                if due_t > 0:
                    for b in power_entries:
                        claw = unpaid_t * b["due"] / due_t
                        for obj, attr in b["claw"]:
                            setattr(obj, attr, float(getattr(
                                obj, attr, 0.0) or 0.0) - claw)
                if not getattr(self, "_power_off", False):
                    s = _slot("power"); s["due"] += due_t
                    s["paid"] += paid_t; s["unpaid"] += unpaid_t
                    s["blocked_by_cash"] = s.get(
                        "blocked_by_cash", 0.0) + blocked
                    _absent = 0.0 if power_entries else 1.0
                    if _absent:
                        _slot("power_absent_town_days")["due"] += 1.0
                    row = {"day": int(self.day), "town": town,
                           "kind": "power",
                           "payee_id": (power_entries[0]["payee_id"]
                                        if power_entries else ""),
                           "units": due_t / 6.0, "tariff": 6.0,
                           "due": due_t, "paid": paid_t,
                           "unpaid": unpaid_t, "clawed": unpaid_t,
                           "blocked_by_cash": blocked,
                           "absent_distributor": bool(_absent),
                           "payees": len(power_entries)}
                    self.ledger.h2_bill_rows_today.append(row)
                    self.ledger.h2_bill_rows_cum.append(row)
                for h in renters:
                    if h.arrears > 0 and h.cash > 0:
                        paid = min(h.cash, h.arrears)
                        h.cash -= paid; h.arrears -= paid
                        arrears_paid_t += paid
                # Arrears for non-renters (tenure moved).
                for h in town_hh:
                    if h.tenure != "renter" and h.arrears > 0 \
                            and h.cash > 0 and landlord_open:
                        paid = min(h.cash, h.arrears)
                        h.cash -= paid; h.arrears -= paid
                        arrears_paid_t += paid
                s = _slot("rent"); s["due"] += rent_paid_t + rent_unpaid_t
                s["paid"] += rent_paid_t; s["unpaid"] += rent_unpaid_t
                s = _slot("arrears"); s["due"] += arrears_paid_t
                s["paid"] += arrears_paid_t
                if landlord is not None:
                    if getattr(self, "_ba3_off", False):
                        # Provisional pop-rent mint: unpaid
                        # clawed back, arrears paid credited.
                        adj = arrears_paid_t - rent_unpaid_t
                        landlord.cash += adj
                        landlord.revenue_total = float(getattr(
                            landlord, "revenue_total", 0.0)) + adj
                    else:
                        # BA3 P4: no provisional credit in
                        # housing; landlord cash+tax only on
                        # actual settlement, partial pro-rata.
                        adj = rent_paid_t + arrears_paid_t
                        landlord.cash += adj
                        landlord.revenue_total = float(getattr(
                            landlord, "revenue_total", 0.0)) + adj
                        _tax_fn = getattr(
                            housing, "_landlord_tax", None)
                        if _tax_fn is not None and adj > 0:
                            _tax_fn(landlord, adj)
                town_bills = {}
                for b in bills:
                    if b["town"] == town:
                        town_bills.setdefault(b["kind"], []).append(b)
                for kind in ("fares", "accommodation", "services",
                             "media", "telecom", "transit"):
                    entries = town_bills.get(kind, [])
                    due_t = sum(b["due"] for b in entries)
                    if due_t <= 0 or persons_t <= 0:
                        continue
                    paid_t = blocked = 0.0
                    _shares = self._ba3_hh_due(town_hh, due_t)
                    for h in town_hh:
                        due = _shares.get(str(getattr(h,'household_id','') or getattr(h,'entity_id','')), 0.0)
                        paid = min(h.cash, due)
                        h.cash -= paid; paid_t += paid
                        self._ba3_hh_unpaid(
                            h, kind, due, paid,
                            creditor_id=(
                                entries[0]["payee_id"]
                                if entries else ""),
                            creditor_kind=(
                                "" if entries
                                else f"{kind}_payee_unresolved"))
                        if paid < due - 1e-12:
                            blocked += 1
                    unpaid_t = due_t - paid_t
                    s = _slot(kind); s["due"] += due_t
                    s["paid"] += paid_t; s["unpaid"] += unpaid_t
                    s["blocked_by_cash"] = s.get(
                        "blocked_by_cash", 0.0) + blocked
                    if kind in ("media", "telecom"):
                        s["subscription_lapse"] = s.get(
                            "subscription_lapse", 0.0) + blocked
                    for b in entries:
                        claw = unpaid_t * b["due"] / due_t
                        for obj, attr in b["claw"]:
                            setattr(obj, attr, float(getattr(
                                obj, attr, 0.0) or 0.0) - claw)
                    rows = getattr(self.ledger,
                                   "h2_bill_rows_today", None)
                    if rows is None:
                        rows = self.ledger.h2_bill_rows_today = []
                        self.ledger.h2_bill_rows_cum = []
                    row = {"day": int(self.day), "town": town,
                           "kind": kind, "due": due_t,
                           "paid": paid_t, "unpaid": unpaid_t,
                           "blocked_by_cash": blocked,
                           "payees": len(entries)}
                    rows.append(row)
                    self.ledger.h2_bill_rows_cum.append(row)
                # H3 food checkout, last in CLAIM_ORDER:
                # households pay today's paid-channel store
                # food diff (+ distributor-base tax) split per
                # persons, prepaid-or-cut blocked_by_cash.
                # Paid split pro-rata store/tax as the family
                # form it replaces; unpaid borne by store,
                # tax not charged. Delivered 0 = due 0 named
                # absent, never need priced as due.
                for entry in getattr(self, "_h3_food_today",
                                     []) or []:
                    if entry["town"] != town:
                        continue
                    due_t = float(entry["due"])
                    if due_t <= 0 or persons_t <= 0:
                        continue
                    paid_t = blocked = 0.0
                    _shares = self._ba3_hh_due(town_hh, due_t)
                    for h in town_hh:
                        due = _shares.get(str(getattr(h,'household_id','') or getattr(h,'entity_id','')), 0.0)
                        paid = min(h.cash, due)
                        h.cash -= paid; paid_t += paid
                        self._ba3_hh_unpaid(
                            h, "food", due, paid,
                            creditor_id=str(entry["facility"]),
                            creditor_kind="store")
                        if paid < due - 1e-12:
                            blocked += 1
                    unpaid_t = due_t - paid_t
                    for _k in ("food", "food_socket"):
                        s = _slot(_k); s["due"] += due_t
                        s["paid"] += paid_t
                        s["unpaid"] += unpaid_t
                        s["blocked_by_cash"] = s.get(
                            "blocked_by_cash", 0.0) + blocked
                    base = float(entry["base"])
                    store_credit = (paid_t * base / due_t
                                    if due_t > 0 else 0.0)
                    tax_credit = paid_t - store_credit
                    if self._market is not None and store_credit:
                        _ad = self._market._tc1_store_buyer(
                            f"store:{town}:{entry['facility']}")
                        if _ad is not None:
                            _ad.cash += store_credit
                    funded_dist = (float(entry["dist_base"])
                                   * paid_t / due_t
                                   if due_t > 0 else 0.0)
                    credits, skipped = ({}, {})
                    if funded_dist > 0 and entry["rate"] > 0:
                        credits, skipped = \
                            self._market._pay_tax_split(
                                town, "food_retail_tax",
                                funded_dist, entry["tiers"])
                    row = {"day": int(self.day), "town": town,
                           "kind": "food",
                           "facility_id": entry["facility"],
                           "base": base,
                           "dist_base": float(entry["dist_base"]),
                           "funded_dist_base": funded_dist,
                           "rate": float(entry["rate"]),
                           "tier_credits": dict(credits),
                           "tier_skipped": dict(skipped),
                           "due": due_t, "paid": paid_t,
                           "unpaid": unpaid_t,
                           "store_credit": store_credit,
                           "tax_credit": tax_credit,
                           "blocked_by_cash": blocked,
                           "payer": "household"}
                    if not hasattr(self.ledger,
                                   "h3_food_rows_cum"):
                        self.ledger.h3_food_rows_cum = []
                    self.ledger.h3_food_rows_cum.append(row)
                    if self._market is not None:
                        _rr = getattr(
                            self._market,
                            "food_reimbursement_rows", None)
                        if _rr is None:
                            _rr = self._market.\
                                food_reimbursement_rows = []
                        _rr.append({
                            "day": int(self.day), "town": town,
                            "facility_id": entry["facility"],
                            "base": base,
                            "dist_base": float(
                                entry["dist_base"]),
                            "funded_dist_base": funded_dist,
                            "rate": float(entry["rate"]),
                            "tier_rates": dict(entry["tiers"]),
                            "tier_credits": dict(credits),
                            "tier_skipped": dict(skipped),
                            "tax_due": float(entry["tax_due"]),
                            "due": due_t,
                            "family_debit": 0.0,
                            "household_debit": paid_t,
                            "store_credit": store_credit,
                            "tax_credit": tax_credit,
                            "base_shortfall": base - store_credit,
                            "unfunded_due": unpaid_t,
                            "tax_not_charged": float(
                                entry["tax_due"]) - tax_credit,
                            "n_payers": len(town_hh)})
                # Step 5 MONEY (6290), last after food:
                # households pay today's market fills to
                # named sellers, persons pro-rata
                # prepaid-or-cut. Paid pro-rata rows:
                # seller net + tax split; absent seller
                # due filed unpaid, never debited/pooled/
                # minted; unpaid seller shortfall filed.
                _money_entries = [e for e in getattr(
                    self, "_money_today", []) or []
                    if e["town"] == town]
                if _money_entries and persons_t > 0:
                    _regc = (getattr(getattr(
                        self._companies, "registry", None),
                        "companies", {}) or {})
                    _due_all = sum(float(e["due"])
                                   for e in _money_entries)
                    _present = [e for e in _money_entries
                                if e["seller_id"] in _regc]
                    _due_t = sum(float(e["due"])
                                 for e in _present)
                    _paid_t = _blocked = 0.0
                    if _due_t > 0 and not getattr(
                            self, "_money_off", False):
                        _shares = self._ba3_hh_due(
                            town_hh, _due_t)
                        for h in town_hh:
                            _due = _shares.get(
                                h.household_id, 0.0)
                            _paid = min(h.cash, _due)
                            h.cash -= _paid
                            _paid_t += _paid
                            self._ba3_hh_unpaid(
                                h, "market_household",
                                _due, _paid,
                                creditor_kind="market_seller")
                            if _paid < _due - 1e-12:
                                _blocked += 1
                    _unpaid_t = _due_all - _paid_t
                    # Lane B R3 zero branch (6305 Q2): absent
                    # seller due named per row/slot, never
                    # pooled/minted/debited. Identity form:
                    # due = paid + unpaid_present + absent_due
                    # (unpaid slot keeps parent meaning,
                    # absent included; unpaid_present is the
                    # renamed remainder, absent split out).
                    # Record-only; _r3_off = parent form.
                    _absent_t = _due_all - _due_t
                    _s = _slot("market_household")
                    _s["due"] += _due_all
                    _s["paid"] += _paid_t
                    _s["unpaid"] += _unpaid_t
                    if not getattr(self, "_r3_off", False):
                        _s["absent_due"] = _s.get(
                            "absent_due", 0.0) + _absent_t
                        _s["unpaid_present"] = _s.get(
                            "unpaid_present", 0.0) + (
                                _unpaid_t - _absent_t)
                    _s["blocked_by_cash"] = _s.get(
                        "blocked_by_cash", 0.0) + _blocked
                    if not hasattr(self.ledger,
                                   "money_rows_cum"):
                        self.ledger.money_rows_cum = []
                    for e in _money_entries:
                        _share = (float(e["due"]) * _paid_t
                                  / _due_t if _due_t > 0
                                  and e in _present else 0.0)
                        _net = _share * (1.0 - float(
                            e["rate"]))
                        _credits, _skipped = ({}, {})
                        if _share > 0:
                            _regc[e["seller_id"]].cash += _net
                            if self._market is not None:
                                _credits, _skipped = \
                                    self._market._pay_tax_split(
                                        town,
                                        "household_market_tax",
                                        _share, e["tiers"])
                        _absent = (0.0 if e in _present
                                   else float(e["due"]))
                        _row = {
                            **e, "paid": _share,
                            "seller_net": _net,
                            "tax_credits": dict(_credits),
                            "tax_skipped": dict(_skipped),
                            "unpaid": float(e["due"]) - _share}
                        if not getattr(self, "_r3_off", False):
                            _row["absent_due"] = _absent
                            _row["unpaid_present"] = (
                                float(e["due"]) - _share
                                - _absent)
                        self.ledger.money_rows_cum.append(_row)
                    if _unpaid_t > 1e-9 and not getattr(
                            self, "_money_off", False):
                        self.ledger.anomalies.append(
                            f"day {int(self.day)}: market "
                            f"household unpaid "
                            f"{_unpaid_t:.2f} in {town} after "
                            "Step5 MONEY (seller shortfall "
                            "filed)")
                # Lane A R2, last after market: free food
                # draw due (already added to slot due above)
                # paid by households to named store sellers;
                # unpaid arrears filed in slot + row.
                if not getattr(self, "_lane_a_off", False):
                    _due_a = float((getattr(
                        self, "_lane_a_due_by_town", {}) or {}
                    ).get(town, 0.0))
                    if _due_a > 0:
                        _row_a = self._lane_a_food_leg(
                            town, _due_a, town_hh, persons_t,
                            self._lane_a_sellers(town))
                        _sa = _slot("food_free_draw_priced")
                        _sa["paid"] += _row_a["paid"]
                        _sa["unpaid"] += _row_a["unpaid"]
                        _sa["blocked_by_cash"] = _sa.get(
                            "blocked_by_cash", 0.0) + \
                            _row_a["blocked_by_cash"]
                continue
            _rent_shares = self._ba3_hh_due(
                renters, rent_due * pop_share)
            for h in renters:
                due = _rent_shares.get(str(getattr(h,'household_id','') or getattr(h,'entity_id','')), 0.0)
                if due > 0:
                    if landlord_open:
                        paid = min(h.cash, due)
                        h.cash -= paid
                    else:
                        paid = 0.0
                    unpaid = due - paid
                    h.arrears += unpaid
                    self.ledger.shadow_settlement_today.append({
                        "day": int(self.day),
                        "household_id": h.household_id,
                        "town": town, "kind": "rent",
                        "payee_id": landlord_id, "due": due,
                        "paid": paid, "unpaid": unpaid})
                    slot = agg.setdefault(
                        "rent", {"due": 0.0, "paid": 0.0,
                                 "unpaid": 0.0})
                    slot["due"] += due
                    slot["paid"] += paid
                    slot["unpaid"] += unpaid
                if h.arrears > 0 and h.cash > 0:
                    # Arrears claim excludes today's rent shortfall
                    # already added above only insofar as cash
                    # remains after rent (waterfall order).
                    paid = min(h.cash, h.arrears)
                    h.cash -= paid
                    h.arrears -= paid
                    slot = agg.setdefault(
                        "arrears", {"due": 0.0, "paid": 0.0,
                                    "unpaid": 0.0})
                    slot["due"] += paid
                    slot["paid"] += paid

    def places(self) -> List[str]:
        try:
            return list(self.base.places())
        except Exception:
            return []  # T3: no pools exist

    def _populations_and_sources(self) -> tuple:
        populations: Dict[str, float] = {}
        sources: Dict[str, str] = {}
        towns = {}
        if self.cw is not None:
            towns = getattr(self.cw, "towns", {}) or {}
        for town in self.places():
            if town in towns:
                populations[town] = float(town_population(towns[town]))
                sources[town] = "cw_town_population_refreshed"
            elif self._safety_net is not None:
                try:
                    populations[town] = float(self._safety_net._place_population(town))
                    sources[town] = "safety_net_place_population"
                except Exception:
                    populations[town] = 0.0
                    sources[town] = "unknown"
            else:
                populations[town] = 0.0
                sources[town] = "unknown"
        return populations, sources

    def _recipients_today(self) -> Dict[str, float]:
        recipients: Dict[str, float] = {}
        if self._safety_net is None:
            return recipients
        sn = self._safety_net
        for town in self.places():
            total = 0.0
            for attr in ("_pensioners_today", "_claimants_today", "_welfare_today"):
                total += float((getattr(sn, attr, {}) or {}).get(town, 0.0))
            recipients[town] = total
        return recipients

    def _families_by_town(self) -> Dict[str, list]:
        """Live family records by town, for the wage-trace join.

        Resolved from the run world's HousingWorld (F5World
        exposes it as .housing; otherwise the chain walk finds
        it). Empty when no HousingWorld exists in this world:
        bills then resolve to no rows, never to an invented
        recipient.
        """
        housing = getattr(self.base, "housing", None)
        if housing is None:
            housing = self._find_obj("HousingWorld")
        if housing is None:
            return {}
        fams = getattr(housing, "families", None) or {}
        out: Dict[str, list] = {}
        for fam in fams.values():
            out.setdefault(str(getattr(fam, "town", "")), []).append(fam)
        return out

    def _family_payers_for_town(self, town: str, amount: float,
                                partial: bool = False):
        """G6: the named families that pay a store reimbursement
        in town. Deterministic: families in town by entity_id,
        each paying min(cash, remaining) until the amount is
        covered. Returns [] when the town's families together
        hold less than the amount (the shortfall is then an
        event, never invented cash). Spread, not single-payer:
        the 277-day probe paid only $34.42 of $312.54 with a
        single payer (Wenland $278.12 unfunded day 274 while
        the town held $15,741.87) -- one family's cash is not
        the town's capacity."""
        fams = (self._families_by_town() or {}).get(str(town), [])
        fams = sorted(fams, key=lambda f: str(getattr(f, "entity_id", "")))
        if not getattr(self, "_ba3_off", False):
            # 6430 buyer assignment: cash-desc capacity
            # sequential id tiebreak, payable residual only.
            _remaining = float(amount)
            _paid_by = {}
            for fam in sorted(fams, key=lambda f: (
                    -float(getattr(f, "cash", 0.0)),
                    str(getattr(f, "entity_id", "")))):
                if _remaining <= 1e-12:
                    break
                _pay = min(max(0.0, float(getattr(
                    fam, "cash", 0.0))), _remaining)
                if _pay > 0:
                    _paid_by[str(getattr(
                        fam, "entity_id", ""))] = _pay
                    _remaining -= _pay
            payers = []
            paid_total = 0.0
            for fam in fams:
                pay = _paid_by.get(
                    str(getattr(fam, "entity_id", "")), 0.0)
                share = pay
                if _remaining > 1e-12 and fam is min(
                        fams, key=lambda f: str(getattr(
                            f, "entity_id", ""))):
                    share += _remaining
                if share <= 0:
                    continue
                if pay > 0:
                    payers.append((fam, pay))
                    paid_total += pay
                accumulate_unpaid(
                    self.ledger, due=share, paid=pay,
                    debtor_class="family",
                    debtor_id=str(getattr(fam, "entity_id", "")),
                    creditor_kind="store_food",
                    kind="family_food",
                    incurred_day=int(self.day),
                    source_leg_id=(
                        f"ba3:family_food:{town}:"
                        f"{getattr(fam, 'entity_id', '')}"),
                    town=str(town))
            if paid_total < float(amount) - 1e-12 and not partial:
                return []
            return payers
        remaining = float(amount)
        payers = []
        for fam in fams:
            if remaining <= 0:
                break
            cash = float(getattr(fam, "cash", 0.0))
            if cash <= 0:
                continue
            pay = min(cash, remaining)
            payers.append((fam, pay))
            remaining -= pay
        if remaining > 0 and not partial:
            return []
        # Food paid leg (6151): funded-partial keeps this exact
        # spread -- town families in entity_id order, a town tax
        # on named families, not a checkout, because most eaters
        # hold no family cash until L4 -- and only drops the
        # all-or-event cliff nobody ruled.
        return payers

    def _market_store_purchases(self) -> Dict[tuple, float]:
        """Market's cumulative household store purchases, keyed
        (town, facility entity_id) (FT lane C2 publish)."""
        if self._market is None:
            return {}
        hsp = getattr(self._market, "household_store_purchases", None)
        if hsp is None:
            return {}
        return {(str(t), str(f)): float(v)
                for (t, f), v in hsp.items()}

    def _market_shadow_by_town(self) -> Dict[str, float]:
        if self._market is None:
            return {}
        reader = getattr(self._market, "household_shadow_by_town", None)
        if reader is None:
            return {}
        return {str(k): float(v) for k, v in reader().items()}

    def step(self) -> None:
        shadow_before = self._market_shadow_by_town()
        store_before = self._market_store_purchases()
        _dist_before = {(str(t), str(f)): float(v) for (t, f), v in
                        (getattr(self._market,
                                 "food_distributor_reimbursement",
                                 None) or {}).items()} \
            if self._market is not None else {}
        self._attach_sink()
        self.ledger.begin_shadow_day()
        _housing0 = getattr(self, "_shadow_housing", None)
        if _housing0 is None:
            _housing0 = self._shadow_housing = \
                self._find_obj("HousingWorld")
        _rent_before = dict(getattr(
            _housing0, "rent_total_by_town", {}) or {})
        _live = not getattr(self, "_payments_off", False)
        _budget = self._bill_layers().get("BudgetLayer")
        if _budget is not None:
            _budget._h2_payments_live = _live
        _bill_before = self._bill_snapshot() if _live else {}
        self._h3_food_today = []
        # Lane B: publish off-flag + live family towns to
        # companies before the base step, so the ops debit
        # gate (closed / no households -> unpaid, no legs)
        # reads the same recipient existence the family
        # credit below resolves against.
        if self._companies is not None:
            self._companies._lane_b_off = bool(
                getattr(self, "_lane_b_off", False))
            self._companies._lane_b_family_towns = {
                str(t) for t, fams in
                (self._families_by_town() or {}).items()
                if any(len(getattr(f, "members", []) or []) > 0
                       for f in (fams or []))}
        self.ledger.lane_b_off = bool(
            getattr(self, "_lane_b_off", False))
        _ba3_off = bool(getattr(self, "_ba3_off", False))
        self.ledger._ba3_off = _ba3_off
        if self._companies is not None:
            self._companies._ba3_off = _ba3_off
        _cw = getattr(self, "cw", None)
        if _cw is not None:
            _cw._ba3_off_flag = _ba3_off
        self.base.step()
        if not _ba3_off and not getattr(
                self.ledger, "ba3_opening", None):
            # P2 opening census: per class, never summed.
            _housing = self._find_obj("HousingWorld")
            _fam_list = list(
                getattr(_housing, "families", {}).values())
            if not _fam_list:
                _fam_list = []
            _fams = {"_all": _fam_list}
            _roster = getattr(_housing, "household_roster",
                              None) if _housing else None
            self.ledger.ba3_opening = ({
                "family_entities": float(sum(
                    len(v) for v in _fams.values())),
                "family_cash": float(sum(
                    float(getattr(f, "cash", 0.0))
                    for v in _fams.values() for f in v)),
                "household_entities": float(len(
                    getattr(_roster, "households", [])
                    or [])),
                "household_cash": float(sum(
                    float(h.cash) for h in (
                        getattr(_roster, "households", [])
                        or []))),
                "creation_writeoff": 0.0,
            } if _fam_list else {})
        self.day = int(getattr(self.base, "day", self.day + 1))
        self.ledger.begin_day(self.day)
        if self._companies is not None:
            trace = getattr(self._companies, "wage_trace_today", None) or {}
            self.ledger.wage_credit_to_families = bool(
                getattr(self, "wage_credit_to_families", False))
            self.ledger.apply_wage_trace(trace)
        # Wage lane leg 1: join today's per-operation wage bills
        # with live family records into per-payment trace rows.
        # Record only: no pool is credited from these rows.
        if self._companies is not None:
            bills = getattr(
                self._companies, "wage_payment_bills_today", None) or []
            joined = self.ledger.apply_wage_payment_traces(
                self.day, bills, self._families_by_town(),
                credit_families=bool(
                    getattr(self, "wage_credit_to_families", False)))
            self.wage_payment_traces_today = joined["rows"]
            self.wage_payment_traces_unresolved_today = joined["unresolved"]
            self.wage_payment_traces_pending_today = joined["pending"]
        else:
            self.wage_payment_traces_today = []
            self.wage_payment_traces_unresolved_today = []
        shadow_after = self._market_shadow_by_town()
        _mrows = (getattr(self._market,
                          "money_household_rows", None) or []
                  ) if self._market is not None else []
        _mcursor = int(getattr(self, "_money_cursor", 0))
        self._money_today = list(_mrows[_mcursor:])
        self._money_cursor = len(_mrows)
        for town in sorted(set(shadow_before) | set(shadow_after)):
            diff = shadow_after.get(town, 0.0) - shadow_before.get(town, 0.0)
            if diff > 0.0 and getattr(self, "_money_off", False):
                # P3 parent form (6290 off): shadow recorded,
                # never paid from the pool.
                self.ledger.anomalies.append(
                    f"day {self.day}: market shadow +{diff:.2f} in {town} "
                    "unfunded after P3 (pool pays nothing)")
            elif diff < 0.0:
                self.ledger.anomalies.append(
                    f"day {self.day}: market shadow decreased in {town} by {-diff}"
                )
        # FT lane C2: the pool reimburses each store at retail
        # for the food it bought for the town's households
        # (market Phase 4 publish). The store owner Company is
        # credited via the market store adapter (its .cash
        # delegates to the owner Company), so the store nets 0.
        store_after = self._market_store_purchases()
        # Successor S2 (register 6138): retail cash already moved
        # atomically inside the market step, so the wrapper only
        # records the family_to_store ledger rows from the
        # market's payment rows and nets the retail publish out
        # of the food reimbursement diff below -- paying the raw
        # aggregate diff would debit every retail dollar twice.
        _retail_by_fac: Dict[tuple, float] = {}
        if self._market is not None:
            _payments = getattr(self._market,
                                "successor_retail_payments", None) or []
            _cursor = int(getattr(self, "_retail_payment_cursor", 0))
            for _p in _payments[_cursor:]:
                self.ledger.record_family_to_store(
                    int(_p["day"]), str(_p["town"]),
                    str(_p["facility_id"]), str(_p["family_id"]),
                    float(_p["amount"]),
                    float(_p["balance_before"]),
                    float(_p.get("balance_mid",
                                 _p["balance_after"])),
                    good=str(_p["good"]))
                if float(_p.get("tax_amount", 0.0)) > 0.0:
                    self.ledger.record_family_to_government_tax(
                        int(_p["day"]), str(_p["town"]),
                        str(_p["facility_id"]), str(_p["family_id"]),
                        float(_p["tax_amount"]),
                        float(_p.get("balance_mid",
                                     _p["balance_before"])),
                        float(_p["balance_after"]),
                        good=str(_p["good"]))
                _k = (str(_p["town"]), str(_p["facility_id"]))
                _retail_by_fac[_k] = (_retail_by_fac.get(_k, 0.0)
                                      + float(_p["amount"]))
            self._retail_payment_cursor = len(_payments)
        for (town, facility) in sorted(
                set(store_before) | set(store_after)):
            diff = (store_after.get((town, facility), 0.0)
                    - store_before.get((town, facility), 0.0)
                    - _retail_by_fac.get((town, facility), 0.0))
            if abs(diff) <= 1e-9:
                diff = 0.0
            if diff > 0.0 and self._market is not None and _live \
                    and not getattr(
                        self._market, "_food_paid_leg_off", False):
                # H3: household checkout replaces family
                # town-tax; entry settled in waterfall (food
                # last), store/tax credited there from paid.
                _dist_after = {(str(t), str(f)): float(v)
                               for (t, f), v in (getattr(
                                   self._market,
                                   "food_distributor_reimbursement",
                                   None) or {}).items()}
                _dist_base = min(diff, max(0.0, _dist_after.get(
                    (town, facility), 0.0)
                    - _dist_before.get((town, facility), 0.0)))
                _rate, _tiers = self._market._tax_rate_total(town)
                _tax_due = _dist_base * _rate
                if not hasattr(self, "_h3_food_today"):
                    self._h3_food_today = []
                # Record base now: reader.step runs before the
                # waterfall, family rows reconcile retail only.
                _fb = getattr(self.ledger,
                              "_h3_food_base_by_day_town", None)
                if _fb is None:
                    _fb = self.ledger._h3_food_base_by_day_town = {}
                _fb[(int(self.day), town)] = (
                    _fb.get((int(self.day), town), 0.0) + float(diff))
                self._h3_food_today.append({
                    "town": town, "facility": facility,
                    "base": float(diff),
                    "dist_base": float(_dist_base),
                    "rate": float(_rate), "tiers": dict(_tiers),
                    "tax_due": float(_tax_due),
                    "due": float(diff + _tax_due)})
            elif diff > 0.0 and self._market is not None and not getattr(
                    self._market, "_food_paid_leg_off", False):
                # Food paid leg final tax + funded-partial
                # (6139/6151, E0 correction 3). The publish diff
                # mixes spot (already seller-withheld taxed) with
                # distributor sales, so tax rides the separately
                # published distributor base only. Families pay
                # P = min(due, spread cash), split pro-rata: store
                # P*base/due, tax on the funded distributor base
                # only. The store bears the base shortfall; the
                # tax residual is neither owed nor credited. No
                # backstop, no credit, no treasury rescue, no
                # minting. Spread kept exact (entity_id town tax).
                _dist_after = {(str(t), str(f)): float(v)
                               for (t, f), v in (getattr(
                                   self._market,
                                   "food_distributor_reimbursement",
                                   None) or {}).items()}
                _dist_base = min(diff, max(0.0, _dist_after.get(
                    (town, facility), 0.0)
                    - _dist_before.get((town, facility), 0.0)))
                _rate, _tiers = self._market._tax_rate_total(town)
                _tax_due = _dist_base * _rate
                _due = diff + _tax_due
                payers = self._family_payers_for_town(
                    town, _due, partial=True)
                _paid_total = float(sum(pay for _f, pay in payers))
                _store_credit = (_paid_total * diff / _due
                                 if _due > 0 else 0.0)
                _funded_dist = (_dist_base * _paid_total / _due
                                if _due > 0 else 0.0)
                _tax_credit = _paid_total - _store_credit
                for fam, pay in payers:
                    _s_share = pay * diff / _due if _due > 0 else 0.0
                    _t_share = pay - _s_share
                    before = float(fam.cash)
                    fam.cash -= pay
                    self.ledger.record_family_to_store(
                        self.day, town, facility,
                        str(getattr(fam, "entity_id", "")),
                        _s_share, before, before - _s_share)
                    if _t_share > 0.0:
                        self.ledger.record_family_to_government_tax(
                            self.day, town, facility,
                            str(getattr(fam, "entity_id", "")),
                            _t_share, before - _s_share,
                            float(fam.cash), good="food")
                _adapter = self._market._tc1_store_buyer(
                    f"store:{town}:{facility}")
                if _adapter is not None and _store_credit:
                    _adapter.cash += _store_credit
                _credits, _skipped = ({}, {})
                if _funded_dist > 0 and _rate > 0:
                    _credits, _skipped = self._market._pay_tax_split(
                        town, "food_retail_tax", _funded_dist, _tiers)
                _short = diff - _store_credit
                _rrow = {
                    "day": int(self.day), "town": town,
                    "facility_id": facility, "base": float(diff),
                    "dist_base": float(_dist_base),
                    "funded_dist_base": float(_funded_dist),
                    "rate": float(_rate), "tier_rates": dict(_tiers),
                    "tier_credits": dict(_credits),
                    "tier_skipped": dict(_skipped),
                    "tax_due": float(_tax_due), "due": float(_due),
                    "family_debit": float(_paid_total),
                    "store_credit": float(_store_credit),
                    "tax_credit": float(_tax_credit),
                    "base_shortfall": float(_short),
                    "unfunded_due": float(_due - _paid_total),
                    "tax_not_charged": float(_tax_due - _tax_credit),
                    "n_payers": len(payers)}
                _rr = getattr(self._market,
                              "food_reimbursement_rows", None)
                if _rr is None:
                    _rr = self._market.food_reimbursement_rows = []
                _rr.append(_rrow)
                if _tax_credit > 0.0:
                    _tr = getattr(self._market,
                                  "food_final_tax_rows", None)
                    if _tr is None:
                        _tr = self._market.food_final_tax_rows = []
                    _tr.append({"day": int(self.day), "town": town,
                                "facility_id": facility,
                                "kind": "retail_sales_tax",
                                "good": "food",
                                "base": float(_funded_dist),
                                "rate": float(_rate),
                                "tax": float(_tax_credit)})
                if _short > 1e-9:
                    _unf = getattr(
                        self.ledger,
                        "_store_unfunded_by_day_town", None)
                    if _unf is None:
                        _unf = self.ledger._store_unfunded_by_day_town = {}
                    _unf[(int(self.day), town)] = (
                        _unf.get((int(self.day), town), 0.0) + _short)
                    self.ledger.anomalies.append(
                        f"day {self.day}: food store payment in {town} "
                        f"{facility} funded-partial: unfunded due "
                        f"${_due - _paid_total:.2f}, base shortfall "
                        f"${_short:.2f} borne by store, tax not "
                        f"charged ${_tax_due - _tax_credit:.2f}")
            elif diff > 0.0:
                # G6 legacy (link off): all-or-event, untaxed.
                payers = self._family_payers_for_town(town, diff)
                if payers:
                    for fam, pay in payers:
                        before = float(fam.cash)
                        fam.cash -= pay
                        after = float(fam.cash)
                        self.ledger.record_family_to_store(
                            self.day, town, facility,
                            str(getattr(fam, "entity_id", "")), pay,
                            before, after)
                    if self._market is not None:
                        _adapter = self._market._tc1_store_buyer(
                            f"store:{town}:{facility}")
                        if _adapter is not None:
                            _adapter.cash += diff
                else:
                    _unf = getattr(self.ledger,
                                   "_store_unfunded_by_day_town", None)
                    if _unf is None:
                        _unf = self.ledger._store_unfunded_by_day_town = {}
                    _unf[(int(self.day), town)] = (
                        _unf.get((int(self.day), town), 0.0) + diff)
                    self.ledger.anomalies.append(
                        f"day {self.day}: store payment ${diff:.2f} in "
                        f"{town} {facility} unfunded after G6 (town "
                        "families hold less; store not credited)")
            elif diff < 0.0:
                self.ledger.anomalies.append(
                    f"day {self.day}: store purchases decreased in "
                    f"{town} {facility} by {-diff}")
        if self.reader is not None:
            self.reader.step(self.day)
        self._shadow_settle_day(
            _rent_before,
            self._bills_today(_bill_before) if _live else None)
        populations, sources = self._populations_and_sources()
        recipients = self._recipients_today()
        snap = collect_day(self.ledger, self.day, populations, recipients, sources)
        self.history.append(snap)

    def run(self, days: int) -> "HouseholdCashWorld":
        for _ in range(days):
            self.step()
        return self

    def validate(self):
        checks: List[str] = []
        gaps: List[str] = []
        if self.ledger.identities_ok():
            checks.append("pool identities balance to $0.00")
        else:
            gaps.append(f"pool identity gaps: {self.ledger.identity_gaps()}")
        if self._market is not None:
            by_town = self._market_shadow_by_town()
            total = float(getattr(self._market, "mkt_shadow_total", 0.0))
            if abs(sum(by_town.values()) - total) <= 1e-6:
                checks.append("market shadow by-town sums to mkt_shadow_total")
            else:
                gaps.append(
                    f"market shadow by-town sum {sum(by_town.values())} != total {total}"
                )
        # Joined food validator (6151): physical, backing, cash,
        # buyer split, food shadow by writer, from raw records.
        # Gate evidence prints this beside market validate, never
        # market PASS alone.
        _food = self._find_obj("FoodChainWorld")
        if _food is not None and self._market is not None:
            from world_sim.food_validator import validate_food
            _fgaps = validate_food(self._market, _food, self.ledger)
            if _fgaps:
                gaps.extend(_fgaps)
            elif getattr(_food, "food_day_rows", None):
                checks.append("food validator: joined terms clean "
                              "per town-day")
        if self.reader is not None:
            reader_ok, _reader_checks, reader_gaps = self.reader.validate()
            if reader_ok:
                checks.append("cash debit reader: all rows within 1e-6")
            else:
                gaps.extend(reader_gaps)
        return (not gaps), checks, gaps

    def totals(self) -> Dict[str, Any]:
        """Published F3 totals: pools, debit rows, reader, treasuries."""
        rows = getattr(self.ledger, "debit_rows", None) or []
        by_edge: Dict[str, float] = {}
        by_kind: Dict[str, float] = {}
        for r in rows:
            by_edge[str(r.get("edge"))] = (
                by_edge.get(str(r.get("edge")), 0.0)
                + float(r.get("amount", 0.0)))
            by_kind[str(r.get("kind"))] = (
                by_kind.get(str(r.get("kind")), 0.0)
                + float(r.get("amount", 0.0)))
        out: Dict[str, Any] = {
            "pools": {},
            "pool_deficit": {},
            "debit_rows": len(rows),
            "debit_total_by_edge": by_edge,
            "debit_total_by_kind": by_kind,
            "reader": self.reader.totals()
            if self.reader is not None else None,
        }
        if self._governments is not None:
            out["treasuries"] = {
                gid: float(g.treasury)
                for gid, g in sorted(self._governments.governments.items())}
        return out

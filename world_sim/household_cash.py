"""Household cash pools (SETT item 13, side (a) aggregate pools).

DECIDED design, not re-decided here: one HouseholdCashPool record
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
(fund reroute), and market_spending (shadow conversion) move in
v1. Remittances, redemptions, rent, dues, bonds_bought,
remittances_sent, and collections are ledger lines with no live
writer yet: they stay 0.0, never estimated.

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
- ops (construction operations): the wage bill is already
  netted in the operating margin (construction.py:29-30,
  "margin already nets the $2/day wage"; construction.py:3757,
  "margin already nets wage"). The bill never leaves company
  cash as a separate outflow, so crediting it would invent
  cash. Gross and withholding are recorded in the trace;
  net credited is 0.0.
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

from world_sim.world_state import town_population
from world_sim.wage_service import trace_rows_for_bills

from world_sim.cash_debit import (
    EDGE_DEPOT_TO_TREASURY,
    EDGE_FAMILY_TO_STORE,
    EDGE_FUND_TO_POOL,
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
PROVED_WAGE_KINDS = ("services", "utilities", "haulers")

# Wage kinds recorded in the trace with net credited 0.0.
UNPROVED_WAGE_KINDS = ("ops", "grid")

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
class HouseholdCashPool:
    """One town's aggregate household-cash ledger. Keys are towns."""

    town: str
    balance: float = 0.0
    inflows: Dict[str, float] = field(default_factory=lambda: _zeroed(INFLOW_KINDS))
    outflows: Dict[str, float] = field(default_factory=lambda: _zeroed(OUTFLOW_KINDS))

    def credit(self, kind: str, amount: float) -> None:
        if kind not in INFLOW_KINDS:
            raise ValueError(f"unknown inflow kind: {kind!r}")
        amount = float(amount)
        if amount < 0.0 or amount != amount or amount in (float("inf"), float("-inf")):
            raise ValueError(f"inflow amount must be finite and >= 0: {amount!r}")
        self.inflows[kind] += amount
        self.balance += amount

    def debit(self, kind: str, amount: float) -> None:
        if kind not in OUTFLOW_KINDS:
            raise ValueError(f"unknown outflow kind: {kind!r}")
        amount = float(amount)
        if amount < 0.0 or amount != amount or amount in (float("inf"), float("-inf")):
            raise ValueError(f"outflow amount must be finite and >= 0: {amount!r}")
        self.outflows[kind] += amount
        self.balance -= amount

    def total_inflows(self) -> float:
        return float(sum(self.inflows.values()))

    def total_outflows(self) -> float:
        return float(sum(self.outflows.values()))

    def identity_gap(self) -> float:
        """inflows - outflows - balance; must be 0.0."""
        return (self.total_inflows() - self.total_outflows()) - self.balance

    @property
    def deficit(self) -> float:
        """Unfunded consumption: negative balance, diagnostic only."""
        return max(0.0, -self.balance)

    def balance_per_capita(self, population: float) -> Optional[float]:
        population = float(population)
        if population <= 0.0:
            return None
        return self.balance / population

    def balance_per_recipient(self, recipients: float) -> Optional[float]:
        recipients = float(recipients)
        if recipients <= 0.0:
            return None
        return self.balance / recipients

    def to_dict(self) -> Dict[str, Any]:
        return {
            "town": self.town,
            "balance": float(self.balance),
            "inflows": {k: float(self.inflows.get(k, 0.0)) for k in INFLOW_KINDS},
            "outflows": {k: float(self.outflows.get(k, 0.0)) for k in OUTFLOW_KINDS},
            "deficit": float(self.deficit),
            "identity_gap": float(self.identity_gap()),
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "HouseholdCashPool":
        pool = cls(town=str(data["town"]))
        pool.balance = float(data.get("balance", 0.0))
        for kind in INFLOW_KINDS:
            pool.inflows[kind] = float((data.get("inflows") or {}).get(kind, 0.0))
        for kind in OUTFLOW_KINDS:
            pool.outflows[kind] = float((data.get("outflows") or {}).get(kind, 0.0))
        return pool


class HouseholdCashLedger:
    """Town-keyed pool records plus the wage trace and flags.

    This is the safety-net sink: SafetyNetWorld calls
    ledger.credit(town, fund_kind, paid) with fund_kind in
    FUND_INFLOW_KINDS. The ledger never moves backbone cash;
    it records amounts that left funds/companies, per SETT
    item 13.
    """

    def __init__(self) -> None:
        self.pools: Dict[str, HouseholdCashPool] = {}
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
        self.wage_flags: Dict[str, str] = dict(WAGE_FLAG_REASONS)
        self.anomalies: List[str] = []
        self.debit_rows: List[Dict[str, Any]] = []

    def ensure_pool(self, town: str) -> HouseholdCashPool:
        pool = self.pools.get(town)
        if pool is None:
            pool = HouseholdCashPool(town=town)
            self.pools[town] = pool
        return pool

    def credit(self, town: str, kind: str, amount: float) -> HouseholdCashPool:
        pool = self.ensure_pool(town)
        pool.credit(kind, amount)
        # P0 fact: per-town minimum balance (counters only).
        self.p0_min_balance[town] = min(
            self.p0_min_balance.get(town, float("inf")), pool.balance)
        if kind == "wages_net":
            self.p0_wages_net_credited[town] = (
                self.p0_wages_net_credited.get(town, 0.0) + float(amount))
        return pool

    def debit(self, town: str, kind: str, amount: float) -> HouseholdCashPool:
        """Debit a person-cash payment out of the pool.

        One per-town per-day debit row is recorded (F3): the row
        amount equals the market household-shadow diff for the
        town that day. The pool is a ledger, never a rationing
        gate: the debit is unconditional and may drive the pool
        negative; the negative is published as the town's
        deficit, never a block.
        """
        pool = self.ensure_pool(town)
        before = float(pool.balance)
        pool.debit(kind, amount)
        after = float(pool.balance)
        # P0 fact: per-town minimum balance (counters only).
        self.p0_min_balance[town] = min(
            self.p0_min_balance.get(town, float("inf")), after)
        self.debit_rows.append(DebitRow(
            day=int(self.day), town=str(town), kind=str(kind),
            amount=float(amount), payer=f"pool:{town}",
            payee=f"market:{town}", balance_before=before,
            balance_after=after,
            source_counterpart="household_shadow_by_town",
            identity_gap=abs(before - float(amount) - after),
            edge=EDGE_POOL_TO_MARKET,
        ).to_dict())
        return pool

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

    def record_store_payment(
        self, day: int, town: str, facility: str, amount: float,
        pool_before: float, pool_after: float,
    ) -> Dict:
        """Record a store reimbursement debited from the
        household cash pool (FT lane C2). The store bought food
        for the town's households at retail (market Phase 4);
        the pool reimburses the store at retail, so the store
        is a pass-through (pays the distributor retail,
        reimbursed by the pool at retail; net 0) and no money
        is created. The payee is store:<facility> and the edge
        is pool_to_store. Mirrors record_mobilisation_debit:
        RETURNS the appended row dict, so the caller can treat
        a missing ledger as no debit. The reader enforces the
        live-value identity (cash_debit.py
        pool_to_store_vs_store_sales)."""
        row = DebitRow(
            day=int(day), town=str(town), kind="store_payment",
            amount=float(amount), payer=f"pool:{town}",
            payee=f"store:{facility}",
            balance_before=float(pool_before),
            balance_after=float(pool_after),
            source_counterpart="household_store_purchases_by_town",
            identity_gap=abs(
                float(pool_before) - float(amount)
                - float(pool_after)),
            edge=EDGE_POOL_TO_STORE,
        ).to_dict()
        self.debit_rows.append(row)
        return row

    def record_family_to_store(
        self, day: int, town: str, facility: str, family_id: str,
        amount: float, family_before: float, family_after: float,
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
            edge=EDGE_FAMILY_TO_STORE,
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
    ) -> None:
        """Record a fund payment reaching the pool (F3)."""
        self.debit_rows.append(DebitRow(
            day=int(day), town=str(town), kind=str(kind),
            amount=float(amount), payer=f"fund:{kind}:{town}",
            payee=f"pool:{town}",
            balance_before=float(fund_before),
            balance_after=float(fund_after),
            source_counterpart="fund.paid",
            identity_gap=abs(
                float(fund_before) + float(payin) - float(amount)
                - float(fund_after)),
            edge=EDGE_FUND_TO_POOL,
        ).to_dict())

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
    ) -> float:
        """Record one traced wage kind/town; credit net if proved.

        Returns the net amount credited to the pool (0.0 for
        unproved kinds). Net = gross - withholding, floored at
        0.0: withholding is never deducted twice.
        """
        gross = float(gross)
        withholding = float(withholding)
        if proved and kind in PROVED_WAGE_KINDS:
            net = max(0.0, gross - withholding)
        else:
            net = 0.0
            if kind not in self.wage_flags:
                self.wage_flags[kind] = reason
        record = {
            "gross": gross,
            "withholding": withholding,
            "net_credited": net,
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
                prior["proved"] = bool(proved)
                prior["reason"] = reason
        if net > 0.0:
            if getattr(self, "wage_credit_to_families", False):
                # P1b (ruled move): proved-kind net is family-credited
                # per-payment via apply_wage_payment_traces; the pool
                # credit stops here, so no wage lands twice.
                pass
            else:
                self.credit(town, "wages_net", net)
        else:
            self.ensure_pool(town)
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
        if credit_families:
            _bills = [dict(b) for b in (bills or [])]
            for _row, _pend in zip(rows, pending):
                if _row.get("employer_kind") not in PROVED_WAGE_KINDS:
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
                _fam.cash += _net
                _pend["credited_to_family"] = _net
                credited_total += _net
        return {"rows": [dict(r) for r in rows],
                "unresolved": [dict(b) for b in unresolved],
                "pending": [dict(p) for p in pending],
                "credited_total": credited_total}

    def identities_ok(self, tol: float = 1e-6) -> bool:
        return all(abs(p.identity_gap()) <= tol for p in self.pools.values())

    def identity_gaps(self) -> Dict[str, float]:
        return {t: p.identity_gap() for t, p in sorted(self.pools.items())}

    def p0_facts(self) -> Dict[str, Any]:
        """P0 baseline facts for the family-cash lane (re-panel).
        Counters only; not part of snapshot()/to_state()."""
        return {
            "p0_min_balance": dict(self.p0_min_balance),
            "p0_deficit_days": dict(self.p0_deficit_days),
            "p0_wages_net_credited": dict(self.p0_wages_net_credited),
        }

    def delete_pool_when_residual_zero(self, town: str) -> Dict[str, Any]:
        """P3: delete one town's pool once its residual is exactly
        0.0. Raises ValueError otherwise; the class itself is
        deleted only when no pools remain (zero-callers grep).
        Precondition: no step-path caller may re-create a deleted
        pool via ensure_pool; the builder verifies this before
        deleting the HouseholdCashPool class."""
        pool = self.pools.get(town)
        if pool is None:
            raise ValueError(f"no pool for town {town!r}")
        if float(pool.balance) != 0.0:
            raise ValueError(
                f"pool {town!r} residual {pool.balance} != 0.0")
        if abs(pool.identity_gap()) > 1e-6:
            raise ValueError(
                f"pool {town!r} identity gap {pool.identity_gap()}")
        row = pool.to_dict()
        del self.pools[town]
        deleted = getattr(self, "deleted_pools", None)
        if deleted is None:
            deleted = self.deleted_pools = set()
        deleted.add(town)
        return row

    def snapshot(
        self,
        day: int,
        populations: Dict[str, float],
        recipients: Dict[str, float],
        population_sources: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        """One day's pool figures. Denominators are filed, not assumed."""
        sources = population_sources or {}
        rows = []
        for town in sorted(self.pools):
            pool = self.pools[town]
            population = float(populations.get(town, 0.0))
            recip = float(recipients.get(town, 0.0))
            row = pool.to_dict()
            row["population"] = population
            row["population_source"] = sources.get(town, "unknown")
            row["recipients_today"] = recip
            row["balance_per_capita"] = pool.balance_per_capita(population)
            row["balance_per_recipient"] = pool.balance_per_recipient(recip)
            rows.append(row)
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
            "total_balance": float(sum(p.balance for p in self.pools.values())),
            "total_inflows": float(sum(p.total_inflows() for p in self.pools.values())),
            "total_outflows": float(sum(p.total_outflows() for p in self.pools.values())),
            "identity_gaps": self.identity_gaps(),
            "identities_ok": self.identities_ok(),
            "wage_trace_today": trace_rows,
            "wage_payment_traces_today": [
                dict(r) for r in self.wage_payment_traces_today],
            "wage_payment_traces_total": sum(
                float(r["amount"])
                for r in self.wage_payment_traces_today),
            "wage_flags": dict(self.wage_flags),
            "anomalies": list(self.anomalies),
            "fx_rate_term_open": FX_RATE_TERM_OPEN,
            "h_t4_zone_flow_open": H_T4_ZONE_FLOW_OPEN,
        }

    def to_state(self) -> Dict[str, Any]:
        return {
            "day": int(self.day),
            "pools": {t: p.to_dict() for t, p in self.pools.items()},
            "wage_trace_cum": json.loads(json.dumps(self.wage_trace_cum, default=str)),
            "wage_trace_today": json.loads(json.dumps(self.wage_trace_today, default=str)),
            "wage_payment_traces_cum": json.loads(json.dumps(
                self.wage_payment_traces_cum, default=str)),
            "wage_payment_traces_today": json.loads(json.dumps(
                self.wage_payment_traces_today, default=str)),
            "wage_flags": dict(self.wage_flags),
            "anomalies": list(self.anomalies),
            "debit_rows": [dict(r) for r in self.debit_rows],
        }

    @classmethod
    def from_state(cls, state: Dict[str, Any]) -> "HouseholdCashLedger":
        ledger = cls()
        ledger.day = int(state.get("day", 0))
        for town, data in (state.get("pools") or {}).items():
            ledger.pools[town] = HouseholdCashPool.from_dict(data)
        ledger.wage_trace_cum = state.get("wage_trace_cum") or {}
        ledger.wage_trace_today = state.get("wage_trace_today") or {}
        ledger.wage_payment_traces_cum = (
            state.get("wage_payment_traces_cum") or [])
        ledger.wage_payment_traces_today = (
            state.get("wage_payment_traces_today") or [])
        ledger.wage_flags = dict(state.get("wage_flags") or {})
        ledger.anomalies = list(state.get("anomalies") or [])
        ledger.debit_rows = [dict(r) for r in (state.get("debit_rows") or [])]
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
    ledger. The wrapper moves no backbone cash and changes no
    base decision: fills, formation, and fund settlement run
    exactly as in the base world.
    """

    # P1b (builder addition B1, re-panel G1): the wage-crediting
    # switch is ON from the P1b phase: proved-kind wage nets
    # credit named families per-payment instead of the pool.
    # The form provides the switch (read in step() /
    # apply_wage_trace_entry) but no setter; without this line
    # P1b is vacuous in-run and G2 cannot hold.
    wage_credit_to_families = True

    def __init__(self, seed: int = 20261024, base: Any = None):
        if base is None:
            from world_sim.food_chain import FoodChainWorld

            base = FoodChainWorld(seed=seed)
        self.seed = seed
        self.day = 0
        self.base = base
        self.cw = getattr(base, "cw", None)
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

    def places(self) -> List[str]:
        try:
            return list(self.base.places())
        except Exception:
            return sorted(self.ledger.pools)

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
            self.ledger.ensure_pool(town)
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

    def _family_payers_for_town(self, town: str, amount: float):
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
        remaining = float(amount)
        payers = []
        fams = (self._families_by_town() or {}).get(str(town), [])
        fams = sorted(fams, key=lambda f: str(getattr(f, "entity_id", "")))
        for fam in fams:
            if remaining <= 0:
                break
            cash = float(getattr(fam, "cash", 0.0))
            if cash <= 0:
                continue
            pay = min(cash, remaining)
            payers.append((fam, pay))
            remaining -= pay
        if remaining > 0:
            return []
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
        self._attach_sink()
        self.base.step()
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
        for town in sorted(set(shadow_before) | set(shadow_after)):
            diff = shadow_after.get(town, 0.0) - shadow_before.get(town, 0.0)
            if diff > 0.0:
                # P3: the unconditional market debit is DELETED.
                # Household spending no longer draws the pool; the
                # shadow diff is recorded, never paid from the pool.
                self.ledger.anomalies.append(
                    f"day {self.day}: market shadow +{diff:.2f} in {town} "
                    "unfunded after P3 (pool pays nothing)")
                self.ledger.ensure_pool(town)
            elif diff < 0.0:
                self.ledger.anomalies.append(
                    f"day {self.day}: market shadow decreased in {town} by {-diff}"
                )
                self.ledger.ensure_pool(town)
        # FT lane C2: the pool reimburses each store at retail
        # for the food it bought for the town's households
        # (market Phase 4 publish). The store owner Company is
        # credited via the market store adapter (its .cash
        # delegates to the owner Company), so the store nets 0.
        store_after = self._market_store_purchases()
        for (town, facility) in sorted(
                set(store_before) | set(store_after)):
            diff = (store_after.get((town, facility), 0.0)
                    - store_before.get((town, facility), 0.0))
            if diff > 0.0:
                # G6: the store reimbursement is paid by named
                # families in town (entity_id order, spread until
                # covered), never by the pool. A town whose
                # families together cannot cover the cost leaves
                # it unfunded (event, P4 VP5 pattern): no cash
                # is invented and the store is not credited.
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
                    self.ledger.anomalies.append(
                        f"day {self.day}: store payment ${diff:.2f} in "
                        f"{town} {facility} unfunded after G6 (town "
                        "families hold less; store not credited)")
            elif diff < 0.0:
                self.ledger.anomalies.append(
                    f"day {self.day}: store purchases decreased in "
                    f"{town} {facility} by {-diff}")
                self.ledger.ensure_pool(town)
        if self.reader is not None:
            self.reader.step(self.day)
        populations, sources = self._populations_and_sources()
        recipients = self._recipients_today()
        snap = collect_day(self.ledger, self.day, populations, recipients, sources)
        self.history.append(snap)
        # P0 baseline facts: per-town deficit days (pool balance < 0
        # at day end). Behaviour-neutral counters only.
        for _town, _pool in self.ledger.pools.items():
            if _pool.balance < 0.0:
                _d = self.ledger.p0_deficit_days
                _d[_town] = _d.get(_town, 0) + 1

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
            "pools": {t: float(p.balance)
                      for t, p in sorted(self.ledger.pools.items())},
            "pool_deficit": {t: float(p.deficit)
                             for t, p in sorted(self.ledger.pools.items())},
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

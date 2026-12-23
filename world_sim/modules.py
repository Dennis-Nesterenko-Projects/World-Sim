"""Module, owner-preference, and pressure records (module lane).

Three separate records (SE panel base ruling, register 1447-1462):

  - ModuleRecord: one attachable module on a Company, reached
    through Company.module_ids (the Company keeps its 33 fields
    and gains only module_ids). Kind never mutates. A module's
    needs live as holder stocks: the module holds a stock of its
    kind, produced daily from staff labour and sold into the
    town's leftover unfilled demand for the kind.
  - OwnerPreference: one record per Company, keyed by company_id
    (owner_id has no live join target; Company holds only an
    ownership str at companies.py:492). Impulse is a bounded
    float [0.0, 1.0] from seeded generation only. Horizon is a
    preference weight only, bounded by the 90-day live maximum
    (Q6 supplement, register 1463-1476). Growth weight ranks
    candidate kinds.
  - PressureRecord: one record per (company, kind). It tracks
    the sustained need that can trigger an attach and the
    sustained cause that can trigger a drop.

Module kinds come from the sim's own transform table
(TRANSFORMS outputs except food): fuel, medicine, cloth,
furniture, metal, lumber, tools, housing_material. Food stays
out: the food chain already has its own holder and sale
records. No kind name is invented here.

Attach gate (the willy-nilly rule, base ruling Q1). Every
condition must hold; impulse never bypasses a priced gate:

  - sustained need: the town's unfilled share for the kind,
    perceived as share * (1 + impulse) and capped at 1.0, at or
    above NICHE_MIN_UNFILLED_SHARE (0.05) with a perceived
    streak of at least 10 days. Impulse scales the streak
    accrual (one need day accrues 1 + impulse streak days) and
    the perceived share; it never skips the streak or the
    payment. Both the real need days and the perceived streak
    are recorded.
  - investment paid in full: horizon_days * daily profit for
    the kind, floored at MODULE_INVESTMENT (the DISTRIBUTOR_SEED
    floor, 500.0), debited from company cash at attach, so the
    payback equals the owner's horizon by construction. No
    attach while cash is below the investment.
  - cooldown: at least ACQ_PERIOD_DAYS (30) since the firm's
    last attach, any kind. The attach rate per firm therefore
    never exceeds 1 per 30 days.
  - choice among eligible kinds: the firm attaches the kind
    with the best score, growth * daily profit * horizon
    factor, where the horizon factor is 1.0 when the payback
    fits inside the firm's horizon preference and shrinks with
    the overrun. At most one attach per firm per day.
  - line of business: a firm may attach only kinds adjacent
    to its own sector in the transform table (its own sector
    kind, kinds consuming its sector good, kinds producing an
    input of its sector good). A firm whose sector maps to no
    transform good attaches nothing.

Drop gate (base ruling Q1). A module drops only when a cause
is sustained at least 10 days and the removal cost is paid:

  - cause: daily profit below zero for 10 consecutive days,
    or the town's perceived need for the kind below threshold
    for 10 consecutive days.
  - removal cost: 10% of the investment paid, debited from
    company cash at drop. A drop whose removal cost the firm
    cannot pay is blocked that day and retried (counted).
  - the sunk investment is forfeited: no refund on drop. The
    module's remaining stock is written off as spoiled, never
    sold after closure.
  - a module whose company closes drops with it (reason
    company-closed, no removal payment: the firm is gone).

Production: a module is a labour-plus-materials line. It
produces MODULE_OUTPUT_PER_DAY units a day from one staff
worker (WAGE_PER_DAY). Every unit produced consumes the
kind's transform inputs, charged at tabled prices:
manufactured inputs at their TRANSFORMS price, raw resources
at RESOURCE_PRICES. The input payment leaves firm cash with
no live supplier record: there is no supplier market for
these goods (that absence is the input-supply gap, TC10),
so no counterparty is credited. The same holds for the
investment and the removal cost: both leave firm cash with
no counterparty reader in the F5 chain, exactly as module
wages do in runs where the household-cash pool is not
stepped (traced, not settled). Supplier attribution belongs
to the input-supply lane, not this one.
Output is sold into the town's leftover unfilled demand for
the kind (the market has already allocated what it could
that day), at the tabled transform price; revenue is credited
to company cash. Wages are debited from company cash and
traced through the CompaniesWorld wage trace as kind
"module" (proved), so the household-cash ledger credits them
wherever it steps. The module's books show wages, input
costs, and revenue, and the production rate is a flat tabled
constant, not a fitted number. A firm operates at most one
module at a time.

Cash honesty: attach, removal, and input debits and sales
revenue move real company cash. That moves the capital
reproduction field through the automatic reinvestment rule
(companies.py _investment_transfers: 10% of cash above $500,
weekly, into town construction capital). Reproduction drift,
if any, is reported field-for-field; it is never absorbed or
hidden.

Stepping: the book is owned by CompaniesWorld (comp.modules,
created in __init__, re-created by ensure_modules for
pre-module checkpoints) and stepped once a day by F5World.step
after the shared book and the G1 reader, when the market day
and the companies step are both final. It reads the market's
published unfilled share/qty for the day (market.py publishes
them in _market_day). In runs without the F5 chain the book
exists but does not step; its totals() and validate() still
read live.

Market trigger (distribution market lane). Every attach also
records a MarketTriggerRecord naming the triggering system
("market") and the market totals observed at attach (clearing
price, ask mean, unfilled share/qty, distributor buys/sales
for the kind that day). The record is read-only attribution:
it moves no cash and allocates nothing. Holder is the
attaching Company. Investment sums over triggers reconcile
to investment_total within 1e-6; a trigger fires only when
the live market published a demand signal (perceived unfilled
share at or above 0.05 with a 10-day perceived streak) on the stepped
chain, never on a disabled layer or a fixture.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from world_sim.households import shadow_wage
from world_sim.emergent_generation import RESOURCE_PRICES, TRANSFORMS, WAGE_PER_DAY
# The next three mirror market.py constants (DISTRIBUTOR_SEED =
# 500.0 at :213, NICHE_MIN_UNFILLED_SHARE = 0.05 at :212,
# NICHE_MIN_UNMET_DAYS = 10 at :211). They are literals here, not
# imports: market.py imports bail_prison, which transitively
# imports companies, which imports this module -- a top-level
# import would cycle. tests/test_modules.py asserts they stay equal.
DISTRIBUTOR_SEED = 500.0
NICHE_MIN_UNFILLED_SHARE = 0.05
NICHE_MIN_UNMET_DAYS = 10

# Module kinds: the sim's own transform outputs, except food.
MODULE_KINDS: Tuple[str, ...] = tuple(
    k for k in TRANSFORMS if k != "food")
# Attach investment: the DISTRIBUTOR_SEED floor (500.0).
MODULE_INVESTMENT: float = float(DISTRIBUTOR_SEED)
# Sustained-need threshold in perceived-streak days (mirrors
# NICHE_MIN_UNMET_DAYS = 10).
MODULE_NEED_DAYS: float = float(NICHE_MIN_UNMET_DAYS)
# Attach cooldown in days (mirrors ACQ_PERIOD_DAYS = 30).
MODULE_COOLDOWN_DAYS: int = 30
# Horizon preference cap in days (HORIZON_DAYS = 90).
MODULE_HORIZON_MAX: int = 90
MODULE_HORIZON_MIN: int = 30
# Removal cost as a fraction of the investment paid.
MODULE_REMOVAL_FRACTION: float = 0.10
# Labour-only line: units produced per day, staff per module.
# One unit a day: a module is a small side-line for a small
# firm, not a second factory. At the tabled prices one unit a
# day earns $3-23 after the $2 wage, so the payback on the $500
# investment is 22-167 days, inside or near the 90-day horizon.
MODULE_OUTPUT_PER_DAY: float = 1.0
MODULE_STAFF: float = 1.0


def sector_good(sector: str) -> Optional[str]:
    """The transform output whose sector is `sector`, if any."""
    for kind, (_inputs, _price, ksector) in TRANSFORMS.items():
        if ksector == sector:
            return kind
    return None


def eligible_kinds_for_sector(sector: str) -> Tuple[str, ...]:
    """Kinds a firm in `sector` may attach, from the transform table.

    Line-of-business adjacency, no invented list: the kind in
    the firm's own sector; kinds that consume the firm's sector
    good (downstream expansion); and kinds that produce an input
    of the firm's sector good (upstream expansion). Food is
    never eligible. A firm whose sector maps to no transform
    good attaches nothing.
    """
    good = sector_good(sector)
    if good is None:
        return ()
    out = set()
    for kind, (inputs, _price, ksector) in TRANSFORMS.items():
        if kind == "food":
            continue
        if ksector == sector:
            out.add(kind)
        if good in inputs:
            out.add(kind)
    for upstream in TRANSFORMS[good][0]:
        if upstream in TRANSFORMS and upstream != "food":
            out.add(upstream)
    return tuple(sorted(out))


def module_price(kind: str) -> float:
    """Tabled transform price for a module kind."""
    return float(TRANSFORMS[kind][1])


def module_input_cost(kind: str) -> float:
    """Tabled cost of one unit's transform inputs.

    Manufactured inputs at their TRANSFORMS price, raw
    resources at RESOURCE_PRICES. A raw resource with no
    tabled price costs 0: the town's resource base supplies
    it, as the backbone already extracts resources without
    a cash charge.
    """
    total = 0.0
    for name, qty in TRANSFORMS[kind][0].items():
        if name in TRANSFORMS:
            total += float(qty) * float(TRANSFORMS[name][1])
        else:
            total += float(qty) * float(RESOURCE_PRICES.get(name, 0.0))
    return total


def module_investment(kind: str, horizon_days: int) -> float:
    """Investment for attaching a module of `kind`.

    The owner's horizon times the kind's daily profit, floored
    at MODULE_INVESTMENT ($500): the payback equals the
    owner's horizon by construction, so a patient owner
    commits more and an impatient owner commits the floor.
    A firm must hold the full amount in cash to attach.
    """
    return max(MODULE_INVESTMENT,
               float(horizon_days) * module_daily_profit(kind))


def module_daily_profit(kind: str) -> float:
    """Estimated daily profit at full sales (price - inputs - wages)."""
    return (MODULE_OUTPUT_PER_DAY * module_price(kind)
            - MODULE_OUTPUT_PER_DAY * module_input_cost(kind)
            - WAGE_PER_DAY * MODULE_STAFF)


@dataclass
class ModuleRecord:
    """One attachable module on a Company (Q1 record 1 of 3)."""
    module_id: str
    company_id: str
    town: str
    kind: str
    status: str = "operating"  # operating | closed
    attached_day: int = 0
    closed_day: Optional[int] = None
    close_reason: str = ""  # unprofitable | need-gone | company-closed
    investment_paid: float = 0.0
    investment_expected: float = 0.0
    removal_paid: float = 0.0
    stock: float = 0.0  # holder stock of the kind, held by the company
    produced_total: float = 0.0
    sold_total: float = 0.0
    revenue_total: float = 0.0
    wages_total: float = 0.0
    input_cost_total: float = 0.0
    spoiled_total: float = 0.0
    need_days_real_at_attach: int = 0
    perceived_streak_at_attach: float = 0.0
    profit_streak: int = 0
    need_gone_streak: int = 0


@dataclass
class OwnerPreference:
    """One owner-preference record per Company (Q1 record 2 of 3)."""
    company_id: str
    impulse: float = 0.0  # [0.0, 1.0], seeded generation only
    horizon_days: int = 30  # preference weight only, [30, 90]
    growth_weight: float = 0.0  # [0.0, 1.0], seeded generation only
    last_attach_day: Optional[int] = None
    attaches_total: int = 0


@dataclass
class PressureRecord:
    """One pressure record per (company, kind) (Q1 record 3 of 3)."""
    company_id: str
    town: str
    kind: str
    need_streak: float = 0.0  # perceived-streak accrual (days)
    need_days_real: int = 0
    unfilled_share: float = 0.0
    perceived_share: float = 0.0
    unfilled_qty: float = 0.0
    last_day: int = 0


@dataclass
class MarketTriggerRecord:
    """One market-triggered module attach (distribution market lane).

    Read-only attribution: the record names the triggering
    system ("market") and the market totals observed at attach;
    it moves no cash and allocates nothing. Holder is the
    attaching Company (company_id). Sums: investment_paid over
    triggers reconciles to ModuleBook.investment_total within
    1e-6. sector is stored so the adjacency falsifier can be
    checked from the record alone.
    """
    trigger_id: str
    module_id: str
    company_id: str
    town: str
    kind: str
    sector: str
    day: int
    trigger_system: str = "market"
    clearing_price: Optional[float] = None
    ask_mean: Optional[float] = None
    unfilled_share: float = 0.0
    perceived_share: float = 0.0
    unfilled_qty: float = 0.0
    dist_buys_day: float = 0.0
    dist_sales_day: float = 0.0
    need_days_real: int = 0
    perceived_streak: float = 0.0
    investment_paid: float = 0.0
    cash_before: float = 0.0
    cash_after: float = 0.0


def _market_day_snapshot(market, town: str, kind: str,
                         day: int) -> Tuple[Optional[float], Optional[float], float, float]:
    """Today's MarketDayRecord values for (town, kind), or Nones/zeros.

    Clearing price (market.py:371), ask mean (:373), distributor
    buys (flow_to_distributor plus the contract flow) and
    distributor sales (sold_from_stock) for the attach day.
    A market without day_records (unit-test fakes) yields Nones
    and 0.0 instead of raising, so the trigger record still
    names the system and the demand signal.
    """
    recs = getattr(market, "day_records", None) or []
    rec = None
    for cand in reversed(list(recs)):
        if (getattr(cand, "town", None) == town
                and getattr(cand, "good", None) == kind
                and getattr(cand, "day", None) == day):
            rec = cand
            break
    if rec is None:
        return (None, None, 0.0, 0.0)
    buys = (float(getattr(rec, "flow_to_distributor", 0.0) or 0.0)
            + float(getattr(rec, "flow_to_distributor_contract", 0.0) or 0.0))
    sales = float(getattr(rec, "sold_from_stock", 0.0) or 0.0)
    if kind in ("tools", "housing_material") and not (
            getattr(market, "_successor_off", False)
            or getattr(market, "_successor_book_off", False)):
        # Successor S2 attribution (register 6136/6138): the
        # warehouse-channel legs bypass the day-record flows, so
        # the trigger snapshot reads the successor rows for that
        # town-day directly. Retail is not a distributor sale.
        _rows = getattr(market, "successor_sales", None) or []
        buys = sum(float(r["qty"]) for r in _rows
                   if r.get("link") == "warehouse_to_distributor"
                   and r.get("town") == town and r.get("good") == kind
                   and int(r.get("day", -1)) == day)
        sales = sum(float(r["qty"]) for r in _rows
                    if r.get("link") == "distributor_to_store"
                    and r.get("town") == town and r.get("good") == kind
                    and int(r.get("day", -1)) == day)
    return (getattr(rec, "clearing_price", None),
            getattr(rec, "ask_mean", None), buys, sales)


@dataclass
class ContractTriggerRecord:
    """One contract-triggered module attach (distribution contracts lane).

    Read-only attribution: the record names the triggering
    system ("contract") and the live contract observed at attach;
    it moves no cash and allocates nothing. Holder is the
    attaching Company (company_id). Sums: investment_paid over
    contract triggers plus investment_paid over market triggers
    reconciles to ModuleBook.investment_total within 1e-6.
    sector is stored so the adjacency falsifier can be
    checked from the record alone. role is the holder's side
    of the named contract ("buyer" or "seller"); both are
    companies by the _form_contracts check (market.py:1634).
    The contract qualifies when its term covers the attach day
    (contract_start_day <= day <= contract_end_day); it formed
    on the canonical chain at contract_start_day - 1. The
    contract's status at attach is snapshotted as
    contract_status_at_attach ("live" | "expired" |
    "terminated" | "declined", market.py:307); validate()
    requires it to be "live", so a trigger can never name a
    contract that was already dead at attach. Renewal keeps
    status live, so a renewed-legit trigger still validates.
    """
    trigger_id: str
    module_id: str
    company_id: str
    town: str
    kind: str
    sector: str
    day: int
    trigger_system: str = "contract"
    contract_id: str = ""
    contract_role: str = ""  # buyer | seller
    contract_start_day: int = -1
    contract_end_day: int = -1
    contract_status_at_attach: str = "live"  # status at attach
    formation_price: float = 0.0
    formation_volume: float = 0.0
    unfilled_share: float = 0.0
    perceived_share: float = 0.0
    unfilled_qty: float = 0.0
    need_days_real: int = 0
    perceived_streak: float = 0.0
    investment_paid: float = 0.0
    cash_before: float = 0.0
    cash_after: float = 0.0


@dataclass
class NicheTriggerRecord:
    """One niche-triggered module attach (distribution niche lane).

    Read-only attribution: the record names the triggering
    system ("niche") and the niche condition observed at attach;
    it moves no cash and allocates nothing. Holder is the
    attaching Company (company_id). The attach is the one the
    demand gate already picked (same company, kind, day, and
    investment as the market route would record); only the
    record type changes, so no figure moves. The niche
    condition is the scan that fired today for (town, kind):
    cond1-cond4 and formation_path are copied from the scan,
    sponsor_id/sponsor_name name the max-capacity producer the
    niche test picked, and distributor_formed names whether a
    distributor formed on the condition. Food never triggers:
    the intermediation path is food-only and food is not an
    eligible module kind. Sums: investment_paid over niche
    triggers plus market plus contract triggers reconciles to
    ModuleBook.investment_total within 1e-6. sector is stored
    so the adjacency falsifier can be checked from the record
    alone. contract_id names the holder's live contract for
    the kind at attach, or "" when none held it; the sponsor's
    live contract is named the same way. A trigger whose
    sponsor pick changes the next day re-picked; the runner
    measures that from the next day's scan and sponsor pick,
    never from end-of-run status alone.
    """
    trigger_id: str
    module_id: str
    company_id: str
    town: str
    kind: str
    sector: str
    day: int
    trigger_system: str = "niche"
    distributor_id: str = ""
    distributor_formed: bool = False
    cond1: bool = False
    cond2: bool = False
    cond3: bool = False
    cond4: bool = False
    formation_path: str = "arbitrage"
    sponsor_id: str = ""
    sponsor_name: str = ""
    contract_id: str = ""
    contract_status_at_attach: str = "none"  # live | none
    sponsor_contract_id: str = ""
    sponsor_contract_status_at_attach: str = "none"  # live | none
    unfilled_share: float = 0.0
    perceived_share: float = 0.0
    unfilled_qty: float = 0.0
    need_days_real: int = 0
    perceived_streak: float = 0.0
    investment_paid: float = 0.0
    cash_before: float = 0.0
    cash_after: float = 0.0


def _niche_fired(scan) -> bool:
    """Whether a niche scan's formation condition fired.

    The arbitrage path needs all four conditions; the
    intermediation path is food-only (cond1 + cond3 with zero
    surplus days). Reads the scan dict only; no new detector.
    """
    cond = (bool(scan.get("cond1")), bool(scan.get("cond2")),
            bool(scan.get("cond3")), bool(scan.get("cond4")))
    if cond[0] and cond[1] and cond[2] and cond[3]:
        return True
    return (scan.get("good") == "food" and cond[0] and cond[2]
            and scan.get("surplus_days") == 0)


def _niche_scans_today(market, day: int):
    """Today's fired niche scans, keyed by (town, good).

    Scans append in day order, so the walk stops at the first
    older scan. A market without a niche_scans list (unit-test
    fakes) yields {}. Food scans are kept: the step's eligible
    kinds exclude food, so they can never name a trigger, and
    the runner counts them as excluded, not triggered.
    """
    scans = getattr(market, "niche_scans", None) or []
    out = {}
    for scan in reversed(list(scans)):
        sday = scan.get("day")
        if sday != day:
            if isinstance(sday, int) and sday < day:
                break
            continue
        if not _niche_fired(scan):
            continue
        out[(scan.get("town"), scan.get("good"))] = scan
    return out


def _niche_sponsor_parent_form(market, reg, town: str, good: str):
    """Parent-form sponsor recompute, absent-keys only (6250).

    The pre-sponsor-lane rule: the max-effective-capacity
    producer with a live company, no cash, lantern, or closed
    test and no government backstop. It is NOT the market's
    formation rule any more. It runs only when a scan carries
    no sponsor keys at all -- _sponsor_off, whose scan records
    stay parent-exact, or a hand-built scan -- so the off
    context reproduces the parent context. When sponsor keys
    are present the scan record is the authority and this
    recompute is never consulted. A market without _producers
    (unit-test fakes) yields None.
    """
    try:
        sellers = market._producers(town, good)
    except Exception:  # noqa: BLE001 - fake markets may lack it
        return None
    best = None
    best_cap = None
    for op in sellers or []:
        try:
            comp = reg.company_for_source(op.entity_id) if reg else None
        except Exception:  # noqa: BLE001 - registry may lack it
            comp = None
        if comp is None:
            continue
        cap = float(getattr(op, "effective_capacity", 0.0) or 0.0)
        if best is None or cap > best_cap:
            best, best_cap = comp, cap
    return best


def _niche_context_for(market, reg, comp, kind: str, day: int,
                       niche_today):
    """The niche context for an attach, or None.

    `niche_today` is _niche_scans_today(market, day). A context
    exists only when a scan fired today for the holder's town
    and kind and the kind is a module kind. The sponsor is
    read from the scan record's published sponsor_id /
    sponsor_kind / sponsor_rule (6250), never recomputed when
    those keys are present: a company sponsor resolves through
    the registry and its live contract is snapshotted here.
    Government-seeded formation: niche context exists with
    sponsor=None, sponsor_contract=None,
    sponsor_kind='government', sponsor_id/sponsor_rule as
    published on the scan record; no company resolved, no
    contract invented. A company id that does not resolve
    takes the same form, id/kind/rule named. Absent sponsor
    keys (_sponsor_off or hand-built) fall back to the
    parent-form recompute and the parent context shape exact,
    sponsor required as before. The distributor is looked up
    by (town, kind, formed_day == day); a scan whose formation
    waited names no distributor. Live contracts are
    snapshotted at attach through the fixed _live_contract_for
    status filter; end-of-run status is never used.
    """
    scan = niche_today.get((comp.town, kind))
    if scan is None or kind not in MODULE_KINDS:
        return None
    dist_id = ""
    formed = False
    for d in (getattr(market, "distributors", None) or {}).values():
        if (getattr(d, "town", None) == comp.town
                and getattr(d, "good", None) == kind
                and getattr(d, "formed_day", None) == day):
            dist_id = str(getattr(d, "dist_id", ""))
            formed = True
            break
    holder_contract = _live_contract_for(
        market, comp.entity_id, comp.town, kind, day)
    if any(k in scan for k in
           ("sponsor_id", "sponsor_kind", "sponsor_rule")):
        sponsor_id = scan.get("sponsor_id", "")
        sponsor_kind = scan.get("sponsor_kind", "")
        sponsor_rule = scan.get("sponsor_rule", "")
        sponsor = None
        sponsor_contract = None
        if sponsor_kind == "company" and sponsor_id:
            companies = getattr(reg, "companies", None) or {}
            try:
                sponsor = companies.get(sponsor_id)
            except AttributeError:
                sponsor = None
            if sponsor is not None:
                sponsor_contract = _live_contract_for(
                    market, sponsor.entity_id, comp.town, kind, day)
        return {
            "scan": scan,
            "distributor_id": dist_id,
            "distributor_formed": formed,
            "sponsor": sponsor,
            "sponsor_id": sponsor_id,
            "sponsor_kind": sponsor_kind,
            "sponsor_rule": sponsor_rule,
            "holder_contract": holder_contract,
            "sponsor_contract": sponsor_contract,
        }
    sponsor = _niche_sponsor_parent_form(
        market, reg, comp.town, kind)
    if sponsor is None:
        return None
    sponsor_contract = _live_contract_for(
        market, sponsor.entity_id, comp.town, kind, day)
    return {
        "scan": scan,
        "distributor_id": dist_id,
        "distributor_formed": formed,
        "sponsor": sponsor,
        "holder_contract": holder_contract,
        "sponsor_contract": sponsor_contract,
    }


def _live_contract_for(market, company_id: str, town: str,
                       kind: str, day: int):
    """The holder's live contract for (town, kind) at `day`, or None.

    A qualifying contract is a Contract on the market whose
    good is the kind, whose town is the holder's town, whose
    buyer or seller is the holder, whose status is "live"
    (the market's own live predicate, market.py:1095), and
    whose term covers the attach day. Earliest start, then
    lowest contract_id, wins among live contracts only, so a
    dead contract never beats a live replacement. A market
    without a contracts dict (unit-test fakes) yields None,
    so the attach records a market trigger instead. An object
    with no status attribute reads as live (pre-field stubs).
    Food never qualifies: it is not an eligible module kind,
    so the step never asks for it.
    """
    contracts = getattr(market, "contracts", None) or {}
    try:
        values = list(contracts.values())
    except AttributeError:
        values = list(contracts)
    best = None
    for cand in values:
        if getattr(cand, "good", None) != kind:
            continue
        if getattr(cand, "town", None) != town:
            continue
        if company_id not in (getattr(cand, "buyer_id", None),
                              getattr(cand, "seller_id", None)):
            continue
        if getattr(cand, "status", "live") != "live":
            continue
        start = int(getattr(cand, "start_day", -1))
        end = int(getattr(cand, "end_day", -1))
        if not start <= day <= end:
            continue
        key = (start, str(getattr(cand, "contract_id", "")))
        if best is None or key < best[0]:
            best = (key, cand)
    return best[1] if best is not None else None


class ModuleBook:
    """The three module-lane records, stepped once a day."""

    def __init__(self, seed: int = 20261024) -> None:
        self.seed = seed
        self.rng = random.Random(seed + 71)
        self.modules: Dict[str, ModuleRecord] = {}
        self.preferences: Dict[str, OwnerPreference] = {}
        self.pressures: Dict[Tuple[str, str], PressureRecord] = {}
        self.events: List[str] = []
        self._counter = 0
        self.triggers: Dict[str, MarketTriggerRecord] = {}
        self._trigger_counter = 0
        self.contract_triggers: Dict[str, ContractTriggerRecord] = {}
        self._contract_trigger_counter = 0
        self.niche_triggers: Dict[str, NicheTriggerRecord] = {}
        self._niche_trigger_counter = 0
        self.trigger_investment_total = 0.0
        self.attaches_total = 0
        self.drops_total = 0
        self.drops_blocked_total = 0
        self.investment_total = 0.0
        self.removal_total = 0.0
        self.revenue_total = 0.0
        self.wages_total = 0.0
        self.input_cost_total = 0.0

    # -- preferences (seeded generation only) ----------------------
    def _ensure_preference(self, company_id: str) -> OwnerPreference:
        pref = self.preferences.get(company_id)
        if pref is None:
            pref = OwnerPreference(
                company_id=company_id,
                impulse=self.rng.random(),
                horizon_days=MODULE_HORIZON_MIN + round(
                    (MODULE_HORIZON_MAX - MODULE_HORIZON_MIN)
                    * self.rng.random()),
                growth_weight=self.rng.random(),
            )
            self.preferences[company_id] = pref
        return pref

    def _ensure_pressure(self, company_id: str, town: str,
                         kind: str) -> PressureRecord:
        key = (company_id, kind)
        rec = self.pressures.get(key)
        if rec is None:
            rec = PressureRecord(company_id=company_id, town=town,
                                 kind=kind)
            self.pressures[key] = rec
        return rec

    def _next_id(self) -> str:
        self._counter += 1
        return f"mod_{self._counter:04d}"

    # -- readers ----------------------------------------------------
    def attached_kinds(self, company_id: str) -> List[str]:
        return sorted(m.kind for m in self.modules.values()
                      if m.company_id == company_id
                      and m.status == "operating")

    def sellable_stock(self) -> Dict[Tuple[str, str], float]:
        """Sellable module stock per (town, kind); the G1 hook."""
        out: Dict[Tuple[str, str], float] = {}
        for m in self.modules.values():
            if m.status != "operating" or m.stock <= 0.0:
                continue
            key = (m.town, m.kind)
            out[key] = out.get(key, 0.0) + m.stock
        return out

    def totals(self) -> Dict[str, float]:
        operating = [m for m in self.modules.values()
                     if m.status == "operating"]
        closed = [m for m in self.modules.values()
                  if m.status == "closed"]
        triggers = getattr(self, "triggers", None) or {}
        return {
            "mod_modules_attached": float(self.attaches_total),
            "mod_modules_operating": float(len(operating)),
            "mod_modules_closed": float(len(closed)),
            "mod_modules_dropped": float(self.drops_total),
            "mod_drops_blocked": float(self.drops_blocked_total),
            "mod_investment_total": float(self.investment_total),
            "mod_removal_total": float(self.removal_total),
            "mod_revenue_total": float(self.revenue_total),
            "mod_wages_total": float(self.wages_total),
            "mod_input_cost_total": float(self.input_cost_total),
            "mod_stock_total": float(sum(m.stock for m in operating)),
            "mod_produced_total": float(
                sum(m.produced_total for m in self.modules.values())),
            "mod_sold_total": float(
                sum(m.sold_total for m in self.modules.values())),
            "mod_spoiled_total": float(
                sum(m.spoiled_total for m in self.modules.values())),
            "mod_preferences_total": float(len(self.preferences)),
            "mod_pressures_total": float(len(self.pressures)),
            "mod_market_triggers_total": float(len(triggers)),
            "mod_market_trigger_investment_total": float(sum(
                t.investment_paid for t in triggers.values())),
            "mod_market_trigger_first_day": float(min(
                (t.day for t in triggers.values()), default=-1)),
            "mod_market_trigger_last_day": float(max(
                (t.day for t in triggers.values()), default=-1)),
            "mod_market_trigger_clearing_seen": float(sum(
                1 for t in triggers.values()
                if t.clearing_price is not None)),
            "mod_contract_triggers_total": float(len(
                getattr(self, "contract_triggers", None) or {})),
            "mod_contract_trigger_investment_total": float(sum(
                t.investment_paid
                for t in (getattr(self, "contract_triggers", None)
                         or {}).values())),
            "mod_contract_trigger_first_day": float(min(
                (t.day for t in (getattr(self, "contract_triggers", None)
                                 or {}).values()), default=-1)),
            "mod_contract_trigger_last_day": float(max(
                (t.day for t in (getattr(self, "contract_triggers", None)
                                 or {}).values()), default=-1)),
            "mod_niche_triggers_total": float(len(
                getattr(self, "niche_triggers", None) or {})),
            "mod_niche_trigger_investment_total": float(sum(
                t.investment_paid
                for t in (getattr(self, "niche_triggers", None)
                         or {}).values())),
            "mod_niche_trigger_first_day": float(min(
                (t.day for t in (getattr(self, "niche_triggers", None)
                                 or {}).values()), default=-1)),
            "mod_niche_trigger_last_day": float(max(
                (t.day for t in (getattr(self, "niche_triggers", None)
                                 or {}).values()), default=-1)),
        }

    def validate(self) -> Tuple[bool, List[str], List[str]]:
        checks: List[str] = []
        gaps: List[str] = []
        kinds = set(MODULE_KINDS)
        for m in self.modules.values():
            if m.kind not in kinds:
                gaps.append(
                    f"module {m.module_id} kind {m.kind} is not a "
                    f"transform output")
            if m.kind == "food":
                gaps.append(f"module {m.module_id} kind is food")
            if m.status == "operating" and m.investment_paid < MODULE_INVESTMENT:
                gaps.append(
                    f"module {m.module_id} operating with investment "
                    f"{m.investment_paid} below floor {MODULE_INVESTMENT}")
            if m.status == "closed" and m.stock != 0.0:
                gaps.append(
                    f"module {m.module_id} closed with stock {m.stock}")
        for pref in self.preferences.values():
            if not 0.0 <= pref.impulse <= 1.0:
                gaps.append(
                    f"preference {pref.company_id} impulse "
                    f"{pref.impulse} outside [0.0, 1.0]")
            if not MODULE_HORIZON_MIN <= pref.horizon_days <= MODULE_HORIZON_MAX:
                gaps.append(
                    f"preference {pref.company_id} horizon "
                    f"{pref.horizon_days} outside "
                    f"[{MODULE_HORIZON_MIN}, {MODULE_HORIZON_MAX}]")
            if not 0.0 <= pref.growth_weight <= 1.0:
                gaps.append(
                    f"preference {pref.company_id} growth "
                    f"{pref.growth_weight} outside [0.0, 1.0]")
        triggers = getattr(self, "triggers", None) or {}
        for trig in triggers.values():
            if trig.trigger_system != "market":
                gaps.append(
                    f"trigger {trig.trigger_id} system "
                    f"{trig.trigger_system} is not market")
            if trig.kind not in kinds:
                gaps.append(
                    f"trigger {trig.trigger_id} kind {trig.kind} is not "
                    f"a transform output")
            if trig.kind == "food":
                gaps.append(f"trigger {trig.trigger_id} kind is food")
            if trig.investment_paid < MODULE_INVESTMENT:
                gaps.append(
                    f"trigger {trig.trigger_id} investment "
                    f"{trig.investment_paid} below floor {MODULE_INVESTMENT}")
            if abs(trig.cash_before - trig.cash_after
                   - trig.investment_paid) > 1e-6:
                gaps.append(
                    f"trigger {trig.trigger_id} cash identity breach: "
                    f"{trig.cash_before} - {trig.cash_after} "
                    f"!= {trig.investment_paid}")
            if trig.perceived_share < NICHE_MIN_UNFILLED_SHARE:
                gaps.append(
                    f"trigger {trig.trigger_id} fired with no demand "
                    f"signal (perceived share {trig.perceived_share})")
            if trig.perceived_streak < MODULE_NEED_DAYS:
                gaps.append(
                    f"trigger {trig.trigger_id} fired with streak "
                    f"{trig.perceived_streak} below {MODULE_NEED_DAYS}")
            mod = self.modules.get(trig.module_id)
            if mod is None or mod.company_id != trig.company_id:
                gaps.append(
                    f"trigger {trig.trigger_id} holder "
                    f"{trig.company_id} does not match its module")
        contract_triggers = getattr(self, "contract_triggers", None) or {}
        for trig in contract_triggers.values():
            if trig.trigger_system != "contract":
                gaps.append(
                    f"contract trigger {trig.trigger_id} system "
                    f"{trig.trigger_system} is not contract")
            if trig.kind not in kinds:
                gaps.append(
                    f"contract trigger {trig.trigger_id} kind {trig.kind} "
                    f"is not a transform output")
            if trig.kind == "food":
                gaps.append(
                    f"contract trigger {trig.trigger_id} kind is food")
            if trig.investment_paid < MODULE_INVESTMENT:
                gaps.append(
                    f"contract trigger {trig.trigger_id} investment "
                    f"{trig.investment_paid} below floor {MODULE_INVESTMENT}")
            if abs(trig.cash_before - trig.cash_after
                   - trig.investment_paid) > 1e-6:
                gaps.append(
                    f"contract trigger {trig.trigger_id} cash identity "
                    f"breach: {trig.cash_before} - {trig.cash_after} "
                    f"!= {trig.investment_paid}")
            if trig.perceived_share < NICHE_MIN_UNFILLED_SHARE:
                gaps.append(
                    f"contract trigger {trig.trigger_id} fired with no "
                    f"demand signal (perceived share "
                    f"{trig.perceived_share})")
            if trig.perceived_streak < MODULE_NEED_DAYS:
                gaps.append(
                    f"contract trigger {trig.trigger_id} fired with "
                    f"streak {trig.perceived_streak} below "
                    f"{MODULE_NEED_DAYS}")
            if not trig.contract_id:
                gaps.append(
                    f"contract trigger {trig.trigger_id} names no "
                    f"contract")
            if trig.contract_role not in ("buyer", "seller"):
                gaps.append(
                    f"contract trigger {trig.trigger_id} role "
                    f"{trig.contract_role} is not buyer or seller")
            if not (trig.contract_start_day <= trig.day
                    <= trig.contract_end_day):
                gaps.append(
                    f"contract trigger {trig.trigger_id} fires outside "
                    f"its contract term {trig.contract_start_day}-"
                    f"{trig.contract_end_day} (day {trig.day})")
            if getattr(trig, "contract_status_at_attach", "live") != "live":
                gaps.append(
                    f"contract trigger {trig.trigger_id} names a "
                    f"non-live contract {trig.contract_id} "
                    f"(status at attach "
                    f"{getattr(trig, 'contract_status_at_attach', 'live')})")
            if trig.formation_price <= 0.0:
                gaps.append(
                    f"contract trigger {trig.trigger_id} formation "
                    f"price {trig.formation_price} is not positive")
            if trig.formation_volume <= 0.0:
                gaps.append(
                    f"contract trigger {trig.trigger_id} formation "
                    f"volume {trig.formation_volume} is not positive")
            mod = self.modules.get(trig.module_id)
            if mod is None or mod.company_id != trig.company_id:
                gaps.append(
                    f"contract trigger {trig.trigger_id} holder "
                    f"{trig.company_id} does not match its module")
        niche_triggers = getattr(self, "niche_triggers", None) or {}
        for trig in niche_triggers.values():
            if trig.trigger_system != "niche":
                gaps.append(
                    f"niche trigger {trig.trigger_id} system "
                    f"{trig.trigger_system} is not niche")
            if trig.kind not in kinds:
                gaps.append(
                    f"niche trigger {trig.trigger_id} kind {trig.kind} "
                    f"is not a transform output")
            if trig.kind == "food":
                gaps.append(
                    f"niche trigger {trig.trigger_id} kind is food")
            if trig.investment_paid < MODULE_INVESTMENT:
                gaps.append(
                    f"niche trigger {trig.trigger_id} investment "
                    f"{trig.investment_paid} below floor {MODULE_INVESTMENT}")
            if abs(trig.cash_before - trig.cash_after
                   - trig.investment_paid) > 1e-6:
                gaps.append(
                    f"niche trigger {trig.trigger_id} cash identity "
                    f"breach: {trig.cash_before} - {trig.cash_after} "
                    f"!= {trig.investment_paid}")
            if trig.perceived_share < NICHE_MIN_UNFILLED_SHARE:
                gaps.append(
                    f"niche trigger {trig.trigger_id} fired with no "
                    f"demand signal (perceived share {trig.perceived_share})")
            if trig.perceived_streak < MODULE_NEED_DAYS:
                gaps.append(
                    f"niche trigger {trig.trigger_id} fired with streak "
                    f"{trig.perceived_streak} below {MODULE_NEED_DAYS}")
            if not (trig.cond1 and trig.cond2 and trig.cond3 and trig.cond4):
                gaps.append(
                    f"niche trigger {trig.trigger_id} names no fired "
                    f"condition (conds {trig.cond1} {trig.cond2} "
                    f"{trig.cond3} {trig.cond4})")
            if trig.formation_path != "arbitrage":
                gaps.append(
                    f"niche trigger {trig.trigger_id} formation path "
                    f"{trig.formation_path} is not arbitrage")
            if not trig.sponsor_id:
                gaps.append(
                    f"niche trigger {trig.trigger_id} names no sponsor")
            if trig.contract_status_at_attach not in ("live", "none"):
                gaps.append(
                    f"niche trigger {trig.trigger_id} holder contract "
                    f"status {trig.contract_status_at_attach} is not "
                    f"live or none")
            if (trig.contract_id
                    and trig.contract_status_at_attach != "live"):
                gaps.append(
                    f"niche trigger {trig.trigger_id} names contract "
                    f"{trig.contract_id} that was not live at attach")
            if trig.sponsor_contract_status_at_attach not in ("live", "none"):
                gaps.append(
                    f"niche trigger {trig.trigger_id} sponsor contract "
                    f"status {trig.sponsor_contract_status_at_attach} "
                    f"is not live or none")
            if (trig.sponsor_contract_id
                    and trig.sponsor_contract_status_at_attach != "live"):
                gaps.append(
                    f"niche trigger {trig.trigger_id} names sponsor "
                    f"contract {trig.sponsor_contract_id} that was not "
                    f"live at attach")
            mod = self.modules.get(trig.module_id)
            if mod is None or mod.company_id != trig.company_id:
                gaps.append(
                    f"niche trigger {trig.trigger_id} holder "
                    f"{trig.company_id} does not match its module")
        trig_investment = sum(
            t.investment_paid for t in triggers.values()) + sum(
            t.investment_paid for t in contract_triggers.values()) + sum(
            t.investment_paid for t in niche_triggers.values())
        if abs(trig_investment - self.investment_total) > 1e-6:
            gaps.append(
                f"trigger investment sum {trig_investment} != "
                f"investment total {self.investment_total}")
        checks.append(
            f"modules: {self.attaches_total} attached, "
            f"{len([m for m in self.modules.values() if m.status == 'operating'])} "
            f"operating, {self.drops_total} dropped, "
            f"{self.drops_blocked_total} drops blocked")
        checks.append(
            f"market triggers: {len(triggers)} recorded, "
            f"contract triggers: {len(contract_triggers)} recorded, "
            f"niche triggers: {len(niche_triggers)} recorded, "
            f"investment {trig_investment:.2f}")
        return (not gaps, checks, gaps)

    # -- daily step -------------------------------------------------
    def step(self, day: int, companies_world, market) -> None:
        """One module day: need tracking, attach, produce, sell, drop.

        companies_world is the CompaniesWorld (registry, cash,
        wage trace); market is the MarketWorld (today's published
        unfilled share/qty per (town, kind)). Runs after the
        market day and the companies step are final for the day.
        """
        if companies_world is None or market is None:
            return
        if getattr(market, "market_enabled", True) is False:
            # Falsifier 6: no trigger fires on a disabled layer.
            return
        reg = getattr(companies_world, "registry", None)
        if reg is None:
            return
        shares = getattr(market, "unfilled_share_today", None) or {}
        qtys = getattr(market, "unfilled_qty_today", None) or {}
        try:
            towns = set(market._towns())
        except Exception:  # noqa: BLE001 - towns fallback
            towns = set(getattr(companies_world.cw, "towns", {}).keys())
        remaining = dict(qtys)
        # Niche lane: today's fired niche scans, keyed by
        # (town, kind), read once per day.
        niche_today = _niche_scans_today(market, day)
        wages_by_town: Dict[str, float] = {}
        companies = sorted(
            (c for c in reg.companies.values()
             if c.status == "operating" and c.town in towns
             and c.kind != "lantern"),
            key=lambda c: c.entity_id)
        for comp in companies:
            pref = self._ensure_preference(comp.entity_id)
            attached = self.attached_kinds(comp.entity_id)
            # (1) Need tracking and attach.
            eligible: List[Tuple[float, str]] = []
            for kind in eligible_kinds_for_sector(comp.sector):
                rec = self._ensure_pressure(comp.entity_id, comp.town, kind)
                share = float(shares.get((comp.town, kind), 0.0))
                perceived = min(1.0, share * (1.0 + pref.impulse))
                rec.unfilled_share = share
                rec.perceived_share = perceived
                rec.unfilled_qty = float(qtys.get((comp.town, kind), 0.0))
                rec.last_day = day
                if kind in attached:
                    continue
                if attached:
                    # One side-line per firm: no second module
                    # while the firm already operates one. The
                    # pressure record above still tracks need.
                    continue
                if perceived >= NICHE_MIN_UNFILLED_SHARE:
                    rec.need_streak += 1.0 + pref.impulse
                    rec.need_days_real += 1
                else:
                    rec.need_streak = 0.0
                    rec.need_days_real = 0
                if rec.need_streak < MODULE_NEED_DAYS:
                    continue
                if comp.cash < module_investment(kind, pref.horizon_days):
                    continue
                if (pref.last_attach_day is not None
                        and day - pref.last_attach_day < MODULE_COOLDOWN_DAYS):
                    continue
                profit = module_daily_profit(kind)
                if profit <= 0.0:
                    continue
                payback = MODULE_INVESTMENT / max(profit, 1e-9)
                horizon_factor = (
                    1.0 if payback <= pref.horizon_days
                    else max(0.1, pref.horizon_days / payback))
                score = pref.growth_weight * profit * horizon_factor
                eligible.append((score, kind))
            if eligible:
                eligible.sort(key=lambda t: (-t[0], t[1]))
                _score, kind = eligible[0]
                rec = self.pressures[(comp.entity_id, kind)]
                # Niche lane: when the niche condition fired
                # today for this town and kind, the attach is a
                # niche trigger. The attach is the one the gate
                # above already picked (same company, kind, day,
                # investment); only the record type changes, so
                # no figure moves. The context names the scan,
                # the sponsor, and the attach-time contracts.
                niche = _niche_context_for(
                    market, reg, comp, kind, day, niche_today)
                if niche is not None:
                    self._attach(day, comp, kind, pref, rec, market,
                                 None, niche)
                else:
                    # Contracts lane: a live contract for the kind
                    # names the triggering system. The demand gate
                    # above still applies, so a contract trigger
                    # never fires without a demand signal; the
                    # contract only decides which record the attach
                    # writes. No contract means a market trigger.
                    contract = _live_contract_for(
                        market, comp.entity_id, comp.town, kind, day)
                    self._attach(day, comp, kind, pref, rec, market,
                                 contract)
            # (2) Produce, sell, and drop, for this firm's modules.
            for mod in sorted(
                    (m for m in self.modules.values()
                     if m.company_id == comp.entity_id
                     and m.status == "operating"),
                    key=lambda m: m.module_id):
                if comp.status != "operating":
                    self._close_company_module(day, comp, mod)
                    continue
                self._produce_sell_drop(day, comp, mod, pref,
                                        remaining, wages_by_town)
        # (3) Sweep: close operating modules whose company has
        # closed since the day began (the main loop only visits
        # companies operating at step time).
        for mod in sorted(
                (m for m in self.modules.values()
                 if m.status == "operating"),
                key=lambda m: m.module_id):
            comp = reg.companies.get(mod.company_id)
            if comp is None or comp.status != "operating":
                self._close_company_module(day, comp, mod)
        for town, gross in sorted(wages_by_town.items()):
            if gross > 0.0:
                companies_world._record_wage_trace(
                    "module", town, float(gross), 0.0, True,
                    "module staff wage")

    def _attach(self, day: int, comp, kind: str, pref: OwnerPreference,
                rec: PressureRecord, market=None, contract=None,
                niche=None) -> None:
        """Attach one module; record exactly one trigger for it.

        `contract` is the holder's live Contract for the kind
        (from the step's _live_contract_for lookup) or None.
        A contract attach writes one ContractTriggerRecord and
        no MarketTriggerRecord; a market attach writes one
        MarketTriggerRecord and no ContractTriggerRecord. One
        attach, one record, so the market trigger count never
        inflates. `niche` is the niche context from
        _niche_context_for (scan, sponsor, distributor,
        attach-time contract snapshots) or None. A niche attach
        writes one NicheTriggerRecord and no MarketTriggerRecord
        or ContractTriggerRecord; the niche route is decided in
        the step after the demand gate, for the kind the gate
        already picked. This route adds no gate of its own: the
        step applies the demand gate before calling _attach,
        exactly as before (gaps-log:19848 unchanged, no
        re-validation here, no bypass of the step gate).
        """
        investment = module_investment(kind, pref.horizon_days)
        cash_before = float(comp.cash)
        comp.cash -= investment
        cash_after = float(comp.cash)
        module_id = self._next_id()
        mod = ModuleRecord(
            module_id=module_id, company_id=comp.entity_id,
            town=comp.town, kind=kind, attached_day=day,
            investment_paid=investment,
            investment_expected=investment,
            need_days_real_at_attach=rec.need_days_real,
            perceived_streak_at_attach=rec.need_streak)
        self.modules[module_id] = mod
        ids = getattr(comp, "module_ids", None)
        if ids is None:
            ids = comp.module_ids = []
        ids.append(module_id)
        pref.last_attach_day = day
        pref.attaches_total += 1
        self.attaches_total += 1
        self.investment_total += investment
        self.events.append(
            f"day {day}: {comp.name} attached module {module_id} "
            f"({kind}) for ${investment:,.2f}")
        if niche is not None:
            # Niche trigger record (distribution niche lane):
            # read-only attribution naming the triggering system
            # and the niche condition observed at attach. It
            # moves no cash and allocates nothing; holder is
            # the attaching Company. No MarketTriggerRecord or
            # ContractTriggerRecord is written for this attach.
            # The live contracts for the holder and the sponsor
            # were snapshotted at attach in the niche context;
            # a contract id is named only with status "live".
            scan = niche.get("scan", {}) or {}
            sponsor = niche.get("sponsor")
            holder_contract = niche.get("holder_contract")
            sponsor_contract = niche.get("sponsor_contract")
            ntriggers = getattr(self, "niche_triggers", None)
            if ntriggers is None:
                ntriggers = self.niche_triggers = {}
            self._niche_trigger_counter = getattr(
                self, "_niche_trigger_counter", 0) + 1
            trigger_id = f"nch_{self._niche_trigger_counter:04d}"
            ntriggers[trigger_id] = NicheTriggerRecord(
                trigger_id=trigger_id, module_id=module_id,
                company_id=comp.entity_id, town=comp.town, kind=kind,
                sector=getattr(comp, "sector", ""),
                day=day, trigger_system="niche",
                distributor_id=str(niche.get("distributor_id", "") or ""),
                distributor_formed=bool(
                    niche.get("distributor_formed", False)),
                cond1=bool(scan.get("cond1", False)),
                cond2=bool(scan.get("cond2", False)),
                cond3=bool(scan.get("cond3", False)),
                cond4=bool(scan.get("cond4", False)),
                formation_path=str(
                    scan.get("formation_path", "arbitrage")),
                sponsor_id=str(
                    niche.get("sponsor_id")
                    or getattr(sponsor, "entity_id", "") or ""),
                sponsor_name=str(
                    getattr(sponsor, "name", "")
                    or (niche.get("sponsor_id")
                        if niche.get("sponsor_kind") == "government"
                        else "") or ""),
                contract_id=(str(getattr(
                    holder_contract, "contract_id", ""))
                    if holder_contract is not None else ""),
                contract_status_at_attach=(
                    str(getattr(holder_contract, "status", "live"))
                    if holder_contract is not None else "none"),
                sponsor_contract_id=(str(getattr(
                    sponsor_contract, "contract_id", ""))
                    if sponsor_contract is not None else ""),
                sponsor_contract_status_at_attach=(
                    str(getattr(sponsor_contract, "status", "live"))
                    if sponsor_contract is not None else "none"),
                unfilled_share=float(rec.unfilled_share),
                perceived_share=float(rec.perceived_share),
                unfilled_qty=float(rec.unfilled_qty),
                need_days_real=int(rec.need_days_real),
                perceived_streak=float(rec.need_streak),
                investment_paid=investment,
                cash_before=cash_before, cash_after=cash_after)
            self.trigger_investment_total = (
                getattr(self, "trigger_investment_total", 0.0)
                + investment)
            return
        if contract is not None:
            # Contract trigger record (distribution contracts
            # lane): read-only attribution naming the triggering
            # system and the live contract observed at attach.
            # It moves no cash and allocates nothing; holder is
            # the attaching Company. No MarketTriggerRecord is
            # written for this attach.
            role = ("buyer" if getattr(contract, "buyer_id", None)
                    == comp.entity_id else "seller")
            ctriggers = getattr(self, "contract_triggers", None)
            if ctriggers is None:
                ctriggers = self.contract_triggers = {}
            self._contract_trigger_counter = getattr(
                self, "_contract_trigger_counter", 0) + 1
            trigger_id = f"ctr_{self._contract_trigger_counter:04d}"
            ctriggers[trigger_id] = ContractTriggerRecord(
                trigger_id=trigger_id, module_id=module_id,
                company_id=comp.entity_id, town=comp.town, kind=kind,
                sector=getattr(comp, "sector", ""),
                day=day, trigger_system="contract",
                contract_id=str(getattr(contract, "contract_id", "")),
                contract_role=role,
                contract_start_day=int(
                    getattr(contract, "start_day", -1)),
                contract_end_day=int(getattr(contract, "end_day", -1)),
                contract_status_at_attach=str(
                    getattr(contract, "status", "live")),
                formation_price=float(
                    getattr(contract, "formation_price", 0.0) or 0.0),
                formation_volume=float(
                    getattr(contract, "formation_volume", 0.0) or 0.0),
                unfilled_share=float(rec.unfilled_share),
                perceived_share=float(rec.perceived_share),
                unfilled_qty=float(rec.unfilled_qty),
                need_days_real=int(rec.need_days_real),
                perceived_streak=float(rec.need_streak),
                investment_paid=investment,
                cash_before=cash_before, cash_after=cash_after)
            self.trigger_investment_total = (
                getattr(self, "trigger_investment_total", 0.0)
                + investment)
            return
        # Market trigger record (distribution market lane):
        # read-only attribution naming the triggering system and
        # the market totals observed at attach. It moves no cash
        # and allocates nothing; holder is the attaching Company.
        clearing, ask_mean, dist_buys, dist_sales = (
            _market_day_snapshot(market, comp.town, kind, day)
            if market is not None else (None, None, 0.0, 0.0))
        triggers = getattr(self, "triggers", None)
        if triggers is None:
            triggers = self.triggers = {}
        self._trigger_counter = getattr(self, "_trigger_counter", 0) + 1
        trigger_id = f"mkt_{self._trigger_counter:04d}"
        triggers[trigger_id] = MarketTriggerRecord(
            trigger_id=trigger_id, module_id=module_id,
            company_id=comp.entity_id, town=comp.town, kind=kind,
            sector=getattr(comp, "sector", ""),
            day=day, trigger_system="market",
            clearing_price=clearing, ask_mean=ask_mean,
            unfilled_share=float(rec.unfilled_share),
            perceived_share=float(rec.perceived_share),
            unfilled_qty=float(rec.unfilled_qty),
            dist_buys_day=dist_buys, dist_sales_day=dist_sales,
            need_days_real=int(rec.need_days_real),
            perceived_streak=float(rec.need_streak),
            investment_paid=investment,
            cash_before=cash_before, cash_after=cash_after)
        self.trigger_investment_total = (
            getattr(self, "trigger_investment_total", 0.0) + investment)

    def _produce_sell_drop(self, day: int, comp, mod: ModuleRecord,
                           pref: OwnerPreference,
                           remaining: Dict[Tuple[str, str], float],
                           wages_by_town: Dict[str, float]) -> None:
        # Produce from staff labour into the holder stock.
        mod.stock += MODULE_OUTPUT_PER_DAY
        mod.produced_total += MODULE_OUTPUT_PER_DAY
        # Inputs for the unit produced, at tabled prices.
        input_cost = MODULE_OUTPUT_PER_DAY * module_input_cost(mod.kind)
        comp.cash -= input_cost
        mod.input_cost_total += input_cost
        self.input_cost_total += input_cost
        # Sell into the town's leftover unfilled demand for the kind.
        key = (mod.town, mod.kind)
        sell = min(mod.stock, max(0.0, remaining.get(key, 0.0)))
        revenue = sell * module_price(mod.kind)
        if sell > 0.0:
            remaining[key] = remaining.get(key, 0.0) - sell
            mod.stock -= sell
            mod.sold_total += sell
            mod.revenue_total += revenue
            comp.cash += revenue
            self.revenue_total += revenue
        # Staff wage: real cash cost, traced to the household pool.
        wage = WAGE_PER_DAY * MODULE_STAFF
        comp.cash -= wage
        mod.wages_total += wage
        self.wages_total += wage
        shadow_wage(self, getattr(mod, "town", ""), "modules", getattr(comp, "entity_id", ""), wage, MODULE_STAFF, "flat_wage")
        wages_by_town[mod.town] = wages_by_town.get(mod.town, 0.0) + wage
        profit = revenue - wage - input_cost
        # Drop causes: sustained loss, or sustained vanished need.
        rec = self.pressures.get((comp.entity_id, mod.kind))
        if rec is not None and rec.perceived_share < NICHE_MIN_UNFILLED_SHARE:
            mod.need_gone_streak += 1
        else:
            mod.need_gone_streak = 0
        if profit < 0.0:
            mod.profit_streak += 1
        else:
            mod.profit_streak = 0
        if (mod.profit_streak >= MODULE_NEED_DAYS
                or mod.need_gone_streak >= MODULE_NEED_DAYS):
            reason = ("unprofitable" if mod.profit_streak >= MODULE_NEED_DAYS
                      else "need-gone")
            self._drop(day, comp, mod, reason)

    def _drop(self, day: int, comp, mod: ModuleRecord,
              reason: str) -> None:
        removal = MODULE_REMOVAL_FRACTION * mod.investment_paid
        if comp.cash < removal:
            self.drops_blocked_total += 1
            return
        comp.cash -= removal
        mod.removal_paid = removal
        mod.spoiled_total += mod.stock
        mod.stock = 0.0
        mod.status = "closed"
        mod.closed_day = day
        mod.close_reason = reason
        self.removal_total += removal
        self.drops_total += 1
        ids = getattr(comp, "module_ids", None) or []
        if mod.module_id in ids:
            ids.remove(mod.module_id)
        self.events.append(
            f"day {day}: {comp.name} dropped module "
            f"{mod.module_id} ({mod.kind}, {reason}) for "
            f"${removal:,.2f}; investment forfeited")

    def _close_company_module(self, day: int, comp,
                              mod: ModuleRecord) -> None:
        mod.spoiled_total += mod.stock
        mod.stock = 0.0
        mod.status = "closed"
        mod.closed_day = day
        mod.close_reason = "company-closed"
        self.drops_total += 1
        if comp is not None:
            ids = getattr(comp, "module_ids", None) or []
            if mod.module_id in ids:
                ids.remove(mod.module_id)
            name = comp.name
        else:
            name = mod.company_id
        self.events.append(
            f"day {day}: module {mod.module_id} ({mod.kind}) closed "
            f"with {name} (company-closed); investment forfeited")

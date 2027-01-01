"""Town markets, contracts, and distributor firms (D8 step 8, one build).

Built once, for the first entry, as one system. It reads bargaining outcomes
from D8 step 7 and fills master-index group 5 (distribution/trade),
whose emptiness was the finding: no general-goods distributor formed
at all before this build.

WHAT THIS LAYER IS
------------------
A wrapper on BailWorld in the AcquisitionsWorld/FertilityWorld
pattern: base.step() runs first, then the market step reads the day's
flows and never rewrites a backbone figure. The one deliberate
exception, mirroring the step-7 bureaucracy precedent, is distributor
staff: hired staff increment the town ledger's employed_skilled
(and release decrements it), so distributor hiring genuinely
competes with enterprises for labour. Everything else the market
touches is market-layer state or company cash / government
treasuries through named transfers.

FOUR PARTS, AND THEIR HONEST LIMITS
-----------------------------------
1. Town market per backbone town (the iron town, the grain town, the timber town).
   Settlements get no market in Phase 1 (design O11): settlement
   enterprises are layer spec rows, not an exposable register.
2. Contracts between Company-cash holders, earned from measured
   delivery history, never assigned. Household pools hold no
   contracts: they hold no cash account to pay a breach fee from.
3. Distributor firms: real Company objects (kind "distributor",
   which the registry already supports -- no preset kind list was
   needed), forming ONLY when all four niche conditions hold (fix
   build: the fourth is a backlog-clearing day in the window).

FIX BUILD (owner decision, Dennis 2026-10-26: BOTH fixes, not one)
------------------------------------------------------------------
The first build formed a distributor that never traded: its niche
scan counted flow-surplus days, but its buy rule required supply to
beat demand PLUS outstanding backlog, and backlog is enormous and
permanent for most goods -- so the buy condition could never fire
and formed distributors died of cash distress with zero revenue.
Two changes, with opposite strictness by design:
- FORMATION IS STRICT: the O4 niche test gains condition 4 -- at
  least one backlog-clearing day in the trailing-30 window, i.e. a
  day with demand > 0 whose flow covers all carried backlog plus
  all of that day's demand (is_backlog_clearing_day; history tuples
  carry backlog_open at index 7 for this). A transient window of
  surplus days while downstream demand is still 0 never counts.
- TRADING IS POSSIBLE ONCE FORMED: the buy rule no longer requires
  supply to beat backlog + today. A formed distributor may buy the
  flow surplus above today's remaining demand (after contract
  deliveries), even while backlog remains. Backlog keeps priority
  for the units it claims -- Phase 3 fills backlog lots before
  today's orders from remaining flow, and Phase 4 sells distributor
  stock to still-unfilled items, backlog lots first -- so the
  distributor time-shifts units from surplus days to shortage days
  rather than removing them. Bounds: staff handling cap, cash
  affordability, clearing price; it never buys today's demand
  itself. The old "backlog before any distributor buy" rule is
  REVERSED by this decision and the vault Decisions text says so.
4. Price/quality competition: per-enterprise quality in [0.50, 1.00],
   starting 0.85 +/- 0.05 by md5 over the enterprise id, drifting
   5%/day toward 0.50 + 0.50 x town competence (traits).

BUILD-TIME RESOLUTIONS OF DESIGN section 10 (all tabled in the vault
Decisions report; nothing invented silently)
---------------------------------------------
- LIVE SUPPLY/DEMAND SOURCE. The design cited emergent_generation
  local_supply/final_demand/intermediate_demand, but that module is
  NOT in the live chain: the live enterprises are ConstructionWorld
  operations (cw.operations). The market therefore reads
  cw.local_supply / cw.final_demand, and intermediate demand as the
  live-operation form of the emergent formula: sum over town
  operations of effective_capacity x op.inputs[good]. (The projected
  formula in construction.py -- final demand of downstream goods x
  input qty -- is NOT used: it assumes all final demand is produced
  locally, which the run disproves by an order of magnitude.)
- INTERMEDIATE-INPUT CONSUMPTION. No backbone step consumes
  intermediate inputs: operations are capacity flows, and the
  lantern supply chain (the one consuming layer) is a separate
  chain, not the backbone. Market allocations are therefore
  quantity allocations of the day's flow, not withdrawals from a
  stock -- and the missing backbone consumption step is itself a
  gap to log, not filled inside this build.
- DISTRIBUTOR PREMISES. No premises path exists for a registry
  Company: premises belong to service businesses and facilities,
  not to companies. A distributor therefore forms WITHOUT a
  premises grant (stated, not assumed): it is a Company with cash,
  staff, and inventory, and premises-via-construction-permit is a
  named follow-up. Formation does not proceed "on an assumed
  premises grant" -- it proceeds with no grant at all.
- COMPANY-REGISTRY PATH. Resolved, not a gap: Company.kind already
  includes "distributor", and CompaniesWorld._sync_companies_from_
  backbone creates a Company for every operation, so producer and
  downstream companies exist for every enterprise. A market
  distributor is registry.add()ed directly with kind "distributor",
  sector "Distribution", and its own cash account.
- SUBSIDY RECIPIENT. Not traced, and the market does not touch the
  subsidy: no market report claims a subsidy effect on demand.
- EXCHANGE FEE SINK. Not used: market fees use named sinks only
  (tier treasuries for tax, town treasury for storage).
- SETTLEMENT REGISTER. Settlement enterprises are spec rows in the
  migration layer, not an exposable register: Phase-2 settlement
  markets stay conditional on that register existing.
- DEMAND SCALE. Tabulated in the first evidence run: at day 75,
  supply is ~4-35% of demand for final goods in every town, and
  surplus days are ZERO for every (town, good) in the trailing 30
  days. The niche spread test (condition 2) is therefore
  unmeasurable in a 75-day run -- see the negative result in the
  vault and the 150-day demonstration run, which is the design's
  own demonstration rule, not threshold tuning.
- HOLDING DAYS (spread test). The design's "mean holding days" is
  undefined before any distributor exists. Build-time definition,
  measured not invented: the mean gap, in days, from a surplus day
  to the next shortage day inside the trailing-30 window. If no
  surplus day is followed by a shortage day, the spread test
  cannot be computed and FAILS (it never defaults to a pass).
- BASE HANDLING. The design's "base handling" has no value. Adopted
  and tabled: BASE_HANDLING = $0.50/unit, so handling cost per unit
  = 0.50 / road_factor. This is an O4-adjacent constant the
  tribunal may override.
- SPOT "ORDERED" (contract history). A spot market has no per-seller
  orders, so "ordered" for a pair is defined as
  min(buyer demand that day, seller capacity that day) -- the
  servable amount. Reliability = fulfilled / ordered on that
  definition, over the trailing 30 days.
- QUANTITY IDENTITY (design section 5). The headline formula as
  literally written -- opening + allocated + bought = sold +
  closing + spoiled + backlog_increase -- does NOT balance when
  backlog moves: backlog is a demand-side quantity, not a physical
  outflow, and the formula double-counts it against sold. The
  market instead proves FOUR exact identities, which jointly
  imply everything the headline formula was meant to prove:
  (a) flow: supply = to_buyers + to_distributor + unsold;
  (b) stock: closing = opening + bought - sold_from_stock - spoiled;
  (c) backlog: closing = opening + new_unfilled - filled_from_backlog;
  (d) demand: demand + backlog_open = filled_today + filled_backlog
  + backlog_close. Each is checked per (town, good) per day in
  validate() at 1e-6. The vault states this correction plainly.
- BUYER CREDIT. No affordability constraint is enforced on any
  market purchase: a company buyer may go negative (machinery
  precedent: owner accounts can go negative). A credit/arrears
  rule is a follow-up build, not a silent assumption here.
- CONTRACT TERMINATION AND THE CONTRACT IDENTITY. The design's
  three-term identity (contracted = delivered + outstanding +
  breached) cannot survive a termination or a clean expiry, which
  forfeit remaining volume. The market keeps a fourth field,
  `released` (volume forfeited at termination/expiry), so the
  identity contracted = delivered + outstanding + breached +
  released holds at all times, and the three-term form holds
  exactly for every LIVE contract. No history is rewritten.
- POLICY LAG. A package enacted on day D changes market costs
  from day D+1: the market step uses the policy snapshot taken at
  the end of the previous day's market step (day 1 uses current
  values), the same one-day-lag pattern as the wage backbone.
- TARIFF. tariff_schedule is never read (0%, excluded until the
  border core). sheriff_policy has NO MARKET-LAYER READER (its
  market signal is a labelled grievance proxy; inventing a market
  cost from it would be fabrication). Engine-wide reader exists:
  courts detection reads sheriff_factor = sheriff_base x
  sheriff_policy (cap 1.2), lane_d trace register 6314.

MONEY DISCIPLINE
----------------
Every market cash transfer is buyer -X = seller +(X - tax) +
treasuries +tax, where tax = X x (country + state + county + town
rates) from the lagged policy snapshot, split to the four tier
treasuries on the services.py pattern. Storage fees go to the town
treasury only, untaxed. Breach/shortfall fees are penalty transfers,
untaxed. Sponsor seeds are buyer -500 = distributor +500, untaxed.
Wages are costs (services precedent: deducted, credited nowhere).
Household final-demand expenditure is a SHADOW ledger only
(price x quantity, labelled "shadow -- never summed with backbone
totals"): households hold no goods-checkout cash account, and this
build does not invent one. Market figures are never summed with
backbone margins: margins are value-added, market transfers are
gross flows, exactly as exchange trades move cash without creating
value-added.

No voting, no LLM calls, no preset lists, no scripted outcomes.
Determinism: md5 draws only, never hash(). Dict iteration follows
insertion order (construction operations, registry companies).
"""

from __future__ import annotations

import hashlib
from collections import deque
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from world_sim.households import shadow_wage
from world_sim.bail_prison import BailWorld
from world_sim.country_registry import FIRST_ENTRY
from world_sim.emergent_generation import TRANSFORMS, _slug

# ---------------------------------------------------------------- constants
# All proposed values, tabled for Dennis/tribunal override (design s7).
GOODS = list(TRANSFORMS.keys())
REF_PRICE = {g: TRANSFORMS[g][1] for g in GOODS}
# REGISTRY (D8 step 10): view onto the first entry entry, not a literal.
TOWNS_BACKBONE = FIRST_ENTRY.towns

WINDOW_DAYS = 30
CONTRACT_MIN_FULFILLED_DAYS = 5
CONTRACT_MIN_RELIABILITY = 0.80
CONTRACT_MIN_PRICE_DAYS_SHARE = 0.50
CONTRACT_TERM_DAYS = 60
CONTRACT_MIN_ORDER_SHARE = 0.50
CONTRACT_SHORTFALL_FEE_RATE = 0.10
CONTRACT_BREACH_FEE_RATE = 0.10
CONTRACT_BREACHES_TO_TERMINATE = 3
CONTRACT_RENEGOTIATION_BAND = 0.20
CONTRACT_SHARE_ROLLOVER_DAYS = 7
# Successor contract cure (6164): the ruled earning horizon,
# computed from that constant so nobody can nudge a fresh literal
# until a replay passes. A lot accrued on day d matures at the
# end of d + CONTRACT_CURE_DAYS, after that day's tranche.
CONTRACT_CURE_DAYS = CONTRACT_MIN_FULFILLED_DAYS

NICHE_MIN_UNMET_DAYS = 10
NICHE_MIN_UNFILLED_SHARE = 0.05
DISTRIBUTOR_SEED = 500.0
DISTRIBUTOR_MIN_STAFF = 2
DISTRIBUTOR_UNITS_PER_STAFF = 200.0
DISTRIBUTOR_CLOSE_CASH = 100.0
DISTRIBUTOR_CLOSE_DAYS = 30
DISTRIBUTOR_CLOSURE_SALE_DISCOUNT = 0.50
BASE_HANDLING = 0.50  # $/unit, tabled (design leaves it undefined)
# Successor S1 wholesale (register 6125/6129/6130): the
# warehouse-channel distributor goods, premises form copied
# from the warehouse/store form (3 days x $50 own cash).
SUCCESSOR_GOODS = ("tools", "housing_material")
# BA1 (bundle A lane 1): distributor facility stock authority
# for ALL 9 market goods. SUCCESSOR_GOODS scope (warehouse/
# store links, retail, contracts) is unchanged -- extending
# that tuple would invoke the successor chain, not BA1.
DISTRIBUTOR_FACILITY_GOODS = tuple(GOODS)
SUCCESSOR_PREMISES_DAYS = 3
SUCCESSOR_PREMISES_DAILY = 50.0
# Sponsor lane (register 6202-6204): the first blocking reason a
# warehouse-channel scan can record, in gate order, and the
# reasons a formation can wait. Sponsor cash is not among them
# any more -- the picker asks every qualifying producer and then
# the town government -- but "no_sponsor" stays in the wait
# enumeration so its counter files 0 instead of disappearing.
SUCCESSOR_BLOCK_REASONS = (
    "cond1", "existing", "warehouse_stock", "store_capacity",
    "no_sellers", "headroom", "no_clearing", "storage_rate")
FORMATION_WAIT_REASONS = (
    "no_flow", "headroom", "no_sellers", "no_sponsor",
    "pending_premises")
# Tax incidence (register 6139): goods bought for resale in the
# same form carry no _transfer tax; final consumption is taxed
# once, buyer-borne (successor retail today); intermediate
# consumption and services stay taxed as before. This is the
# census's measured all-resale set, keyed by kind in _transfer
# so the next intermediary does not rediscover the cascade.
# Taxed by name until the T2 fiscal panel rules: spot_sale
# (mixed buyer, $152k), warehouse_sale to sites,
# contract_delivery, closure_sale, food_transfer, and the
# transport/refuse replicas outside _transfer. Extending this
# set without that panel breaches a ruling, not a judgement
# call. validate() carries its own copy on purpose.
RESALE_EXEMPT_KINDS = frozenset({
    "successor_warehouse_sale", "successor_store_sale",
    "distributor_buy", "distributor_sale"})
SPOILAGE_RATE = {"food": 0.02, "medicine": 0.01}  # others 0.0

QUALITY_START = 0.85
QUALITY_START_SPREAD = 0.05
QUALITY_DRIFT = 0.05
QUALITY_MIN = 0.50
QUALITY_MAX = 1.00

TOL = 1e-6


def _md5_unit(key: str) -> float:
    """Deterministic draw in [0, 1) from an md5 hash, never hash()."""
    return int(hashlib.md5(key.encode()).hexdigest()[:8], 16) / 0xFFFFFFFF


def _clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))


def is_backlog_clearing_day(supply: float, demand: float,
                            backlog_open: float) -> bool:
    """True when one day's flow covers ALL carried backlog plus ALL of
    today's demand, with real demand present. The demand > 0 clause
    excludes the zero-demand artifact: a day with no buyers at all is
    not a market clearing, it is an empty market, and a transient
    window of surplus days while downstream demand is still 0 must
    not count as a niche on its own. Strict >: exactly covering is
    not clearing (nothing would remain to stock)."""
    return demand > 0 and supply > demand + backlog_open


def _hist_backlog_open(h) -> Optional[float]:
    """Backlog open carried in history tuple index 7 (added by the
    fix build). Pre-fix tuples have 7 elements; they carry no
    backlog evidence and therefore never count as clearing days,
    rather than crashing a resume of an old checkpoint."""
    return float(h[7]) if len(h) > 7 else None


def _is_clearing_tuple(h) -> bool:
    """History-tuple form of is_backlog_clearing_day: h = (day,
    balance, unmet, demand, clearing, shortage, surplus,
    backlog_open)."""
    bopen = _hist_backlog_open(h)
    if bopen is None:
        return False
    # balance = supply - demand, so supply = balance + demand.
    return is_backlog_clearing_day(h[1] + h[3], h[3], bopen)


# ---------------------------------------------------------------- records
@dataclass
class BacklogLot:
    qty: float
    age: int = 0
    buyer: str = ""  # "household" or company entity_id
    # TC1: the operation this lot belongs to ("" when the lot is
    # not an operation-deficit lot). Carried so a later fill of
    # the lot credits the right operation's tool stock.
    op_id: str = ""


@dataclass
class PairDay:
    day: int
    ordered: float = 0.0
    fulfilled: float = 0.0
    price_below: bool = False  # seller ask/quality <= clearing that day


@dataclass
class Contract:
    contract_id: str
    buyer_id: str
    buyer_name: str
    seller_id: str
    seller_name: str
    town: str
    good: str
    start_day: int
    end_day: int
    term_days: int = CONTRACT_TERM_DAYS
    price: float = 0.0
    volume: float = 0.0
    daily_share: float = 0.0
    delivered: float = 0.0
    outstanding: float = 0.0
    breached: float = 0.0
    released: float = 0.0
    breaches: int = 0
    status: str = "live"  # live | expired | terminated | declined
    renegotiations: int = 0
    formation_price: float = 0.0
    formation_volume: float = 0.0
    # shortfall windows: list of (window_start_day, ordered, share_total)
    shortfall_windows: List[Tuple[int, float, float]] = field(default_factory=list)
    shortfall_fees_paid: float = 0.0
    breach_fees_paid: float = 0.0
    tax_on_deliveries: float = 0.0
    # per-term ordered/share accumulators for the current 30-day window
    window_start: int = 0
    window_ordered: float = 0.0
    window_share: float = 0.0
    # Successor terms (6160-6166). Defaults keep legacy contracts
    # and old checkpoints loadable; every successor read site goes
    # through getattr where a checkpoint could predate the field.
    # breached above stays seller+buyer missed so the legacy
    # four-term identity keeps holding beside the five-term split.
    successor: bool = False
    leg: str = ""
    formed_day: int = 0
    prior_term_id: str = ""
    end_actual: Optional[int] = None
    end_cause: str = ""
    seller_missed: float = 0.0
    buyer_missed: float = 0.0
    released_unaccrued: float = 0.0
    released_unmatured: float = 0.0
    lots: List[Dict[str, object]] = field(default_factory=list)
    tranche_rows: List[Dict[str, object]] = field(default_factory=list)
    fee_rows: List[Dict[str, object]] = field(default_factory=list)
    credit_rows: List[Dict[str, object]] = field(default_factory=list)
    window_rows: List[Dict[str, object]] = field(default_factory=list)
    breach_days: List[int] = field(default_factory=list)
    booked_days: int = 0
    tail_days: int = 0
    called_days: int = 0
    not_called_days: int = 0
    zero_days: int = 0
    delivery_days: int = 0
    nonrelabel_days: int = 0
    window_firings: int = 0
    contract_vs_spot: float = 0.0
    fees_unpaid_total: float = 0.0
    max_arrears: float = 0.0
    formation_record: Dict[str, object] = field(default_factory=dict)
    renewal_record: Dict[str, object] = field(default_factory=dict)
    renewal_probe: Dict[str, object] = field(default_factory=dict)


@dataclass
class Distributor:
    dist_id: str
    company_id: str
    name: str
    town: str
    good: str
    formed_day: int
    status: str = "operating"  # operating | closed
    stock: float = 0.0
    staff: float = 0.0
    staff_hired: float = 0.0
    low_cash_days: int = 0
    closed_day: Optional[int] = None
    close_reason: str = ""
    niche_evidence: Dict[str, float] = field(default_factory=dict)
    sponsor_id: str = ""
    sponsor_name: str = ""
    # Formation path: "arbitrage" (spread across shortage/surplus
    # days) or "intermediation-shortage" (pure-shortage food
    # intermediation: no surplus day exists, so no spread can).
    formation_path: str = "arbitrage"
    # cash ledger: cash must equal cash_ledger at all times
    cash_ledger: float = 0.0
    # Gap 2 handling earnings: cumulative handling fees booked
    # for household sales (Phase 4). Revenue for the handling
    # service; the fee is credited to company cash and to the
    # cash ledger together, so the market cash identity holds.
    handling_earned: float = 0.0
    bought_total: float = 0.0
    sold_total: float = 0.0
    sold_value: float = 0.0
    bought_value: float = 0.0
    spoiled_total: float = 0.0
    storage_paid: float = 0.0
    wages_paid: float = 0.0
    tax_withheld_on_sales: float = 0.0
    handled_total: float = 0.0
    # Successor S1 (register 6130): facility stock authority
    # for SUCCESSOR_GOODS (stock above is the live mirror),
    # weighted-average acquisition basis, premises pending
    # state. Defaults keep legacy checkpoints loadable;
    # every read site uses getattr.
    facility_id: str = ""
    cost_basis: float = 0.0
    premises_days_remaining: int = 0
    premises_paid: float = 0.0


@dataclass
class MarketDayRecord:
    day: int
    town: str
    good: str
    supply: float = 0.0
    demand_final: float = 0.0
    demand_interm: float = 0.0
    demand: float = 0.0
    clearing_price: Optional[float] = None
    bid_price: Optional[float] = None
    ask_mean: Optional[float] = None
    flow_to_buyers: float = 0.0
    flow_to_distributor: float = 0.0
    flow_to_distributor_contract: float = 0.0
    # TC1: flow bought by the country pool (need item + surplus
    # mop-up). Enters the flow identity as its own term, so the
    # identity reads supply = to_buyers + to_distributor +
    # to_distributor_contract + to_pool + unsold.
    flow_to_pool: float = 0.0
    unsold_flow: float = 0.0
    filled_today: float = 0.0
    filled_backlog: float = 0.0
    sold_from_stock: float = 0.0
    new_unfilled: float = 0.0
    backlog_open: float = 0.0
    backlog_close: float = 0.0
    backlog_mean_age: float = 0.0
    stock_open: float = 0.0
    stock_close: float = 0.0
    spoiled: float = 0.0
    shadow_expenditure: float = 0.0
    demand_items: float = 0.0  # today's demand carried by buyer items
    demand_unmatched: float = 0.0  # downstream demand with no company
    # :19942 spot settlement (company buyers only; household flow is
    # shadow by design and never counted here).
    spot_settled_qty: float = 0.0
    spot_settled_cash: float = 0.0  # buyer-paid gross, qty x clearing
    spot_settled_tax: float = 0.0  # tax withheld on spot settlements
    spot_seller_received: float = 0.0  # seller cash, gross minus tax
    spot_unpaid_qty: float = 0.0  # company-buyer flow filled, no payment
    # BA2 producer finished-stock town terms: opening +
    # produced = sold(all market channels) + spoiled + loss
    # (capacity overflow) + closing (pre transport/border
    # staging; staging rows debit after the market day).
    producer_opening: float = 0.0
    producer_produced: float = 0.0
    producer_closing: float = 0.0
    producer_spoiled: float = 0.0
    producer_loss: float = 0.0
    # identity gaps, all must be 0.0 at 1e-6
    gap_flow: float = 0.0
    gap_stock: float = 0.0
    gap_backlog: float = 0.0
    gap_demand: float = 0.0


class _WarehouseBuyer:
    """Adapter letting a warehouse buy on the market (lumber+metal
    warehouse lane, register 4441-4451 P2 rule 6). `.cash` delegates
    to the warehouse's owner Company, so `_transfer`'s `buyer.cash
    -= amount` lands on that company's cash exactly once. Buyer key
    "warehouse:<town>:<facility entity_id>". Not a Company: no
    registry entry of its own, no contracts.
    """

    def __init__(self, market: "MarketWorld", facility):
        self._market = market
        self.facility = facility
        self.entity_id = (f"warehouse:{facility.town}:"
                          f"{facility.entity_id}")
        self.name = f"Warehouse {facility.town} {facility.entity_id}"

    def _company(self):
        reg = self._market._registry()
        if reg is None:
            return None
        return reg.companies.get(self.facility.owner_id)

    @property
    def cash(self) -> float:
        comp = self._company()
        return comp.cash if comp is not None else 0.0

    @cash.setter
    def cash(self, value: float) -> None:
        comp = self._company()
        if comp is not None:
            comp.cash = value


class _GovernmentBuyer:
    """Adapter letting a government buy on the market (lumber+metal
    lane: courts/exchange premises buy lumber/metal from a
    warehouse, payer = chartering government). `.cash` delegates
    to the government treasury via add_spending/add_revenue, so
    the purchase is recorded government spending. Buyer key
    "government:<government id>".
    """

    def __init__(self, market: "MarketWorld", government_id: str):
        self._market = market
        self.government_id = government_id
        self.entity_id = f"government:{government_id}"
        self.name = f"Government {government_id}"

    def _gov(self):
        govw = self._market._governments()
        if govw is None:
            return None
        return govw.governments.get(self.government_id)

    @property
    def cash(self) -> float:
        # Live treasury, else the cw fallback ledger (a bare cw
        # has no GovernmentsWorld; the government sponsor is
        # uncapped there, so the fallback holds the balance).
        cw = self._market.cw
        if hasattr(cw, "_government_treasury"):
            return float(cw._government_treasury(self.government_id))
        gov = self._gov()
        return gov.treasury if gov is not None else 0.0

    @cash.setter
    def cash(self, value: float) -> None:
        cw = self._market.cw
        if hasattr(cw, "_government_treasury"):
            old = float(cw._government_treasury(self.government_id))
            if value < old:
                cw._debit_sponsor("government", self.government_id,
                                  "", old - value)
            elif value > old:
                cw._credit_government(self.government_id, value - old)
            return
        gov = self._gov()
        if gov is None:
            return
        old = gov.treasury
        if value < old:
            gov.add_spending(old - value)
        elif value > old:
            gov.add_revenue(value - old)


class _InstitutionBuyer:
    """Adapter letting a bank/union buy on the market (lumber+metal
    lane: a bank premises buys lumber/metal from a warehouse,
    payer = the institution itself, from its own cash). `.cash`
    delegates to inst.cash. Buyer key "institution:<institution id>"."""

    def __init__(self, market: "MarketWorld", institution_id: str):
        self._market = market
        self.institution_id = institution_id
        self.entity_id = f"institution:{institution_id}"
        self.name = f"Institution {institution_id}"

    def _inst(self):
        instw = self._market._find_obj("InstitutionsWorld")
        if instw is None:
            return None
        return next((i for i in instw.institutions
                     if i.entity_id == self.institution_id), None)

    @property
    def cash(self) -> float:
        inst = self._inst()
        return inst.cash if inst is not None else 0.0

    @cash.setter
    def cash(self, value: float) -> None:
        inst = self._inst()
        if inst is not None:
            # The premises purchase is expensed -- equity falls
            # with cash, mirroring the daily_cost treatment in
            # InstitutionsWorld._advance_one_premises (equity and
            # cash debited together). Clamped at zero like the
            # daily_cost path; a credit (positive delta) raises
            # equity symmetrically. This adapter is constructed
            # only in _warehouse_sale_buyer for a bank premises
            # payer, so the only cash movement through it is the
            # premises lumber/metal purchase.
            _delta = float(value) - float(inst.cash)
            inst.cash = value
            inst.equity = max(0.0, float(inst.equity) + _delta)


class _ServiceBuyer:
    """Adapter letting an operating service business buy its metal
    goods-input from a warehouse (lumber+metal lane: the business
    pays from its own cash). `.cash` delegates to biz.cash. Buyer
    key "service:<business id>"."""

    def __init__(self, market: "MarketWorld", business_id: str):
        self._market = market
        self.business_id = business_id
        self.entity_id = f"service:{business_id}"
        self.name = f"Service {business_id}"

    def _biz(self):
        svcw = self._market._find_obj("ServicesWorld")
        if svcw is None:
            return None
        return next((b for b in svcw.businesses
                     if b.entity_id == self.business_id), None)

    @property
    def cash(self) -> float:
        biz = self._biz()
        return biz.cash if biz is not None else 0.0

    @cash.setter
    def cash(self, value: float) -> None:
        biz = self._biz()
        if biz is not None:
            biz.cash = float(value)


# ---------------------------------------------------------------- world
# :23601 fix 2 (register 3098-3122 Q1), Lane2 recorded-link join
# (register 6341 Q1): independent rate/due/lifespan sources for the
# margin-row readers. Margin is set once at creation and never
# mutated; capacity is never mutated; opened_day is set once at
# opening. The former ordinal permit join premise (n-th site takes
# n-th approved permit) is FALSE: the site counter burns on failed
# labour/sponsor attempts and queued permits build out of
# (decision_day, append) order (spot-margin census 2026-12-28).
# Closed-op authority is the recorded link instead: the
# sponsor_decisions "found" row written at site creation records
# site_id + permit_id, independent of the margin-row writer.
def _recorded_permit_auth(cw):
    """{op_id: (margin, capacity)} via the recorded found-row link.

    Capacity is scaled by 0.8 for approved_with_conditions, matching
    _process_permits (cap = app.capacity * factor). An op is absent
    (caller records a named no-source gap, no fallback) when its
    found rows carry no permit_id (sponsorless/direct/test site),
    more than one distinct permit_id (ambiguous), or a permit that
    is missing or not approved.
    """
    permits = {}
    for permit in list(getattr(cw, "permits", None) or []):
        pid = str(getattr(permit, "entity_id", "") or "")
        if pid:
            permits[pid] = permit
    linked = {}
    for row in list(getattr(cw, "sponsor_decisions", None) or []):
        if getattr(row, "decision_kind", None) != "found":
            continue
        site_id = str(getattr(row, "site_id", "") or "")
        permit_id = str(getattr(row, "permit_id", "") or "")
        if not site_id.startswith("site_") or not permit_id:
            continue
        op_id = "ent_" + site_id[len("site_"):]
        linked.setdefault(op_id, set()).add(permit_id)
    auth = {}
    for op_id, permit_ids in linked.items():
        if len(permit_ids) != 1:
            continue
        permit = permits.get(next(iter(permit_ids)))
        if permit is None or getattr(permit, "status", None) not in (
                "approved", "approved_with_conditions"):
            continue
        factor = 0.8 if permit.status == \
            "approved_with_conditions" else 1.0
        auth[op_id] = (float(permit.margin),
                       float(permit.capacity) * factor)
    return auth


def _kahan_add(total, comp, value):
    """One Neumaier/Kahan compensated addition: (total, comp).

    Lane2 (register 6341 Q2): transfer totals accumulate ~1e6
    naive adds to ~1e7, random-walk rounding breaks the 1e-6
    absolute identity; compensated sums hold it to ~ulps.
    """
    y = value - comp
    t = total + y
    comp = (t - total) - y
    return t, comp


def _op_lifespans(cw):
    """({op_id: opened_day}, {op_id: closure_day}) from the timeline."""
    opened, closed = {}, {}
    for e in list(getattr(cw, "timeline", None) or []):
        kind = getattr(e, "kind", None)
        eid = str(getattr(e, "entity_id", "") or "")
        if not eid:
            continue
        if kind == "construction_opened":
            opened.setdefault(eid, int(getattr(e, "day", 0)))
        elif kind == "closure":
            closed.setdefault(eid, int(getattr(e, "day", 0)))
    return opened, closed


def _closure_reasons(cw):
    """{op_id: closure reason} from the timeline.

    The reason prefix is the closure path, measured per call site
    against _merge_day (fix 5, probe-fix5 grid 0 gaps on canonical
    360d + 150d + 90d): "bankruptcy: ..." closes AFTER the margin
    loop (companies.py:1721 in _bankrupt, called from the _merge_day
    distress loop :1468); "grain-starved: ..." closes AFTER
    _merge_day (food_chain.py:668, the food step runs after the base
    chain containing _merge_day -- measured 2/2 with a genuine row
    on the closure day on the 150d fixture, the re-gate 4
    false-positive pairs); "input-starved: ..." closes BEFORE
    _merge_day (construction.py:3487, backbone
    _allocation_and_closures -- measured 0/26 canonical, 0/18 150d,
    0/18 90d with a row on the closure day). Unrecognized reasons
    default to the pre-_merge_day bound (closure day - 1); no
    unrecognized reason exists on any measured fixture. The split
    check reads this to place the booking calendar's end bound.
    """
    reasons = {}
    for e in list(getattr(cw, "timeline", None) or []):
        if getattr(e, "kind", None) != "closure":
            continue
        eid = str(getattr(e, "entity_id", "") or "")
        if eid and eid not in reasons:
            reasons[eid] = str(getattr(e, "reason", "") or "")
    return reasons


class TransferNeedsReader:
    """Outside reader over the FT transfer_needs record (Q3 reader c).

    Stepped once per (town, good) market day, right after the demand
    build and before any fill, so the live values it reads are the
    ones the demand build used. Recomputes each row's need from live
    final_demand / facility stock / backlog and compares to the row.
    Never writes to the world (reads the market + cw only). Company
    rows get an arithmetic check only: their demand comes from company
    orders, whose formula lives in the demand build.
    Holds plain-data state only (no market reference), so the market
    pickles cleanly; a checkpoint restore resets the accumulated
    maxima (the rows + snapshots on the market survive, so reader (b)
    still covers a restored run).
    """

    def __init__(self):
        self.rows_checked = 0
        self.rows_recomputed = 0
        self.maxima = {"need_gap": 0.0, "qty_gap": 0.0}
        self.gaps: List[str] = []

    def _warehouse_recompute(self, town, good, market, backlog_by_buyer):
        """Re-derive the warehouse branch's per-facility qty from live
        sites / operations / premises / facilities / backlog."""
        cw = getattr(market, "cw", None)
        if cw is None:
            return None
        town_need = 0.0
        for site in (getattr(cw, "sites", {}) or {}).values():
            if site.town != town or not site.duration:
                continue
            if good == "tools":
                town_need += max(
                    0.0, site.tools_required
                    - getattr(site, "tools_delivered", 0.0))
            else:
                town_need += max(
                    0.0, site.materials_required.get(good, 0.0)
                    - site.materials_delivered.get(good, 0.0))
        if good == "tools":
            lots = (getattr(market, "backlog", None) or {}).get(
                (town, good), [])
            for op in (getattr(cw, "operations", {}) or {}).values():
                if op.town != town or op.tool_required <= 0:
                    continue
                if op.tool_stock >= op.tool_required:
                    continue
                _out = sum(
                    float(lot.qty) for lot in lots
                    if getattr(lot, "op_id", "") == op.entity_id)
                town_need += max(
                    0.0, (op.tool_required - op.tool_stock) - _out)
        town_need += float(market._premises_need(town, good))
        # Grid A reader mirror (longhand, register 6258): pipeline
        # maintenance need, same form as the demand build.
        if good in ("tools", "metal") and not getattr(
                cw, "_grid_maint_off", False):
            from world_sim.construction import (
                GRID_CONDITION_DECAY_GEN, GRID_CONDITION_DECAY_LINE,
                GRID_MAINTENANCE_THRESHOLD)
            _rate = 0.05 if good == "tools" else 0.02
            for _op in (getattr(cw, "operations", {}) or {}).values():
                if _op.kind != "generator" or _op.town != town:
                    continue
                _after = max(0.0, _op.condition
                             - GRID_CONDITION_DECAY_GEN)
                if _after <= GRID_MAINTENANCE_THRESHOLD:
                    town_need += ((1.0 - _after) * _op.capacity
                                  * _rate)
            for _line in (getattr(cw, "lines", {}) or {}).values():
                if _line.dest_town != town:
                    continue
                _after = max(0.0, _line.condition
                             - GRID_CONDITION_DECAY_LINE)
                if _after <= GRID_MAINTENANCE_THRESHOLD:
                    town_need += ((1.0 - _after) * _line.capacity
                                  * _rate)
        facs = cw.facilities_in_town(town, good)
        total_stock = sum(float(f.stock.get(good, 0.0)) for f in facs)
        total_out = sum(
            backlog_by_buyer.get(f"warehouse:{town}:{f.entity_id}", 0.0)
            for f in facs)
        buy_need = max(0.0, town_need - total_stock - total_out)
        total_cap = sum(
            cw.warehouse_capacity_remaining(f, good) for f in facs)
        per_fac = {}
        for f in facs:
            if buy_need <= 0 or total_cap <= 0:
                break
            per_fac[f.entity_id] = (
                buy_need * cw.warehouse_capacity_remaining(f, good)
                / total_cap)
        return {"per_fac": per_fac}

    def _store_recompute(self, town, good, demand_final, market, lots):
        """Re-derive the store branch's per-facility qty from live
        final_demand / store stock / store backlog / capacity."""
        cw = getattr(market, "cw", None)
        if cw is None or good != "food":
            return None
        from world_sim.construction import facility_can_hold
        facs = sorted(
            (f for f in cw.facilities.values()
             if f.town == town and f.kind == "store"
             and f.status == "operating"
             and facility_can_hold(
                 f, good,
                 ba1_off=bool(getattr(cw, "_ba1_off_flag", False)))),
            key=lambda f: f.entity_id)
        stock = sum(float(f.stock.get(good, 0.0)) for f in facs)
        out = sum(
            float(lot.qty) for lot in lots
            if any(str(lot.buyer) == f"store:{town}:{f.entity_id}"
                   for f in facs))
        need = max(0.0, demand_final - stock - out)
        cap = sum(cw.warehouse_capacity_remaining(f, good) for f in facs)
        per_fac = {}
        for f in facs:
            if need <= 0 or cap <= 0:
                break
            per_fac[f.entity_id] = (
                need * cw.warehouse_capacity_remaining(f, good) / cap)
        return {"per_fac": per_fac}

    def step(self, day, town, good, items, demand_final, market):
        rows = [r for r in (getattr(market, "transfer_needs", None) or [])
                if int(r["day"]) == int(day)
                and str(r["town"]) == str(town)
                and str(r["good"]) == str(good)]
        if not rows:
            return
        lots = (getattr(market, "backlog", None) or {}).get((town, good), [])
        backlog_by_buyer: Dict[str, float] = {}
        for lot in lots:
            backlog_by_buyer[str(lot.buyer)] = (
                backlog_by_buyer.get(str(lot.buyer), 0.0) + float(lot.qty))
        hh_qty = 0.0
        for it in items:
            if it[0] == "household" and it[2] == "today":
                hh_qty = float(it[1])
                break
        wh = None
        if any(str(r["buyer_key"]).startswith("warehouse:")
               for r in rows):
            wh = self._warehouse_recompute(
                town, good, market, backlog_by_buyer)
        st = None
        if any(str(r["buyer_key"]).startswith("store:")
               for r in rows):
            st = self._store_recompute(
                town, good, demand_final, market, lots)
        for row in rows:
            self.rows_checked += 1
            bk = str(row["buyer_key"])
            out = backlog_by_buyer.get(bk, 0.0)
            if bk == "household":
                exp_qty, exp_need = hh_qty, hh_qty + out
                self.rows_recomputed += 1
            elif bk.startswith("warehouse:") and wh is not None:
                exp_qty = wh["per_fac"].get(bk.split(":", 2)[2], 0.0)
                exp_need = exp_qty + out
                self.rows_recomputed += 1
            elif bk.startswith("store:") and st is not None:
                exp_qty = st["per_fac"].get(bk.split(":", 2)[2], 0.0)
                exp_need = exp_qty + out
                self.rows_recomputed += 1
            else:
                exp_qty = float(row["qty"])
                exp_need = float(row["qty"]) + out
            dq = abs(float(row["qty"]) - exp_qty)
            dn = abs(float(row["need"]) - exp_need)
            self.maxima["qty_gap"] = max(self.maxima["qty_gap"], dq)
            self.maxima["need_gap"] = max(self.maxima["need_gap"], dn)
            if dq > TOL or dn > TOL:
                self.gaps.append(
                    f"day {day} {town} {good} {bk}: row qty "
                    f"{float(row['qty']):.6f} need "
                    f"{float(row['need']):.6f} != recomputed qty "
                    f"{exp_qty:.6f} need {exp_need:.6f}")

    def totals(self) -> Dict[str, object]:
        return {"rows_checked": self.rows_checked,
                "rows_recomputed": self.rows_recomputed,
                "maxima": dict(self.maxima),
                "gaps": len(self.gaps)}

    def validate(self):
        checks = [f"transfer_needs reader: {self.rows_checked} rows "
                  f"checked, {self.rows_recomputed} recomputed, max "
                  f"need gap {self.maxima['need_gap']:.2e}, max qty gap "
                  f"{self.maxima['qty_gap']:.2e}"]
        ok = (all(v <= TOL for v in self.maxima.values())
              and not self.gaps)
        return ok, checks, list(self.gaps)


def _ba4_off_market(obj) -> bool:
    cw = getattr(obj, "cw", obj)
    return bool(getattr(cw, "_ba4_off_flag", False))


def ba4_allocation_row(day, kind, r, op):
    """Margin component of paid price, pro-rata amount_paid/due.

    Panel 6448 B: household buyer pays pro-rata like any named
    buyer; only empty buyer_id (payer None) zeroes fraction.
    Unpaid margin stays inside price payable, never duplicate."""
    qty = float(r.get("qty", 0.0))
    price = float(r.get("clearing_price", r.get("price", 0.0)) or 0.0)
    req = qty * price
    paid_amt = float(r.get("amount_paid", 0.0))
    buyer = str(r.get("buyer_id", "") or "")
    frac = (min(1.0, max(0.0, paid_amt / req)) if req > 0 else 0.0)
    if not buyer:
        frac = 0.0
    return {
        "day": int(day), "kind": kind, "buyer_id": buyer,
        "seller_id": str(r.get("seller_id", "")),
        "seller_op_id": str(r.get("seller_op_id", "")),
        "good": str(r.get("good", "")), "qty": qty,
        "margin_rate": float(op.margin),
        "margin_on_sold": qty * float(op.margin),
        "margin_paid": (qty * float(op.margin) * frac
                        if op.margin >= 0 else qty * float(op.margin)),
        "paid_fraction": frac, "amount_paid": paid_amt,
        "amount_requested": req}


class MarketWorld:
    """BailWorld + town markets, contracts, distributors."""

    def __init__(self, seed: int = 20261024, market_enabled: bool = True, countries=None):
        self.seed = seed
        self.day = 0
        self.base = BailWorld(seed=seed, countries=countries)
        self.cw = self.base.cw
        # TC1 defect fix (re-rule register 4888-4901, gate flag):
        # a MarketWorld is attached, so the ConstructionWorld must
        # never run the market-absent warehouse seeding. Set once
        # at construction, never flipped within a run (N5); the
        # flag has no behavioral effect besides gating the seeding.
        self.cw._tc1_market_present = True
        self.events: List[str] = []
        self.market_enabled = market_enabled
        self._counter = 0
        self._init_state()

    # Successor S1 both-off (register 6132): one flag, stored on
    # the ConstructionWorld so construction kind-filter and
    # companies store capacity read the same source of truth as
    # the market scan/links (construction._successor_off). No
    # duplicated flag copy anywhere. A bare market with no cw
    # (unit stubs) keeps the flag in its own dict.
    @property
    def _successor_off(self):
        cw = self.__dict__.get("cw")
        if cw is None:
            return bool(self.__dict__.get("_successor_off_bare", False))
        return bool(getattr(cw, "_successor_off_flag", False))

    @_successor_off.setter
    def _successor_off(self, value):
        cw = self.__dict__.get("cw")
        if cw is None:
            self.__dict__["_successor_off_bare"] = bool(value)
        else:
            cw._successor_off_flag = bool(value)

    # BA1 attribution control: one flag on the cw, read by
    # construction/companies/holders/market alike. Off (the
    # control, _ba1_off=True) restores parent exact per path;
    # see construction._ba1_off.
    @property
    def _ba1_off(self):
        cw = self.__dict__.get("cw")
        if cw is None:
            return bool(self.__dict__.get("_ba1_off_bare", False))
        return bool(getattr(cw, "_ba1_off_flag", False))

    @_ba1_off.setter
    def _ba1_off(self, value):
        cw = self.__dict__.get("cw")
        if cw is None:
            self.__dict__["_ba1_off_bare"] = bool(value)
        else:
            cw._ba1_off_flag = bool(value)

    # BA2 attribution control: one flag on the cw, read by
    # construction/market/transport/border alike. Off restores
    # BA1-parent exact (supply = capacity flow, unsold
    # vanishes); set pre-step, never toggled mid-run.
    @property
    def _ba2_off(self):
        cw = self.__dict__.get("cw")
        if cw is None:
            return bool(self.__dict__.get("_ba2_off_bare", False))
        return bool(getattr(cw, "_ba2_off_flag", False))

    @_ba2_off.setter
    def _ba2_off(self, value):
        cw = self.__dict__.get("cw")
        if cw is None:
            self.__dict__["_ba2_off_bare"] = bool(value)
        else:
            cw._ba2_off_flag = bool(value)

    # BA3 entity-class purse control (6423/6424): one flag
    # on the cw, read by successor retail + wrapper alike.
    # Off restores BA2-parent exact; set pre-step.
    @property
    def _ba3_off(self):
        cw = self.__dict__.get("cw")
        if cw is None:
            return bool(self.__dict__.get("_ba3_off_bare", False))
        return bool(getattr(cw, "_ba3_off_flag", False))

    @_ba3_off.setter
    def _ba3_off(self, value):
        cw = self.__dict__.get("cw")
        if cw is None:
            self.__dict__["_ba3_off_bare"] = bool(value)
        else:
            cw._ba3_off_flag = bool(value)

    # -- state ------------------------------------------------------
    def _init_state(self) -> None:
        self.quality: Dict[str, float] = {}  # enterprise entity_id -> quality
        # Module lane publish: today's unfilled share and leftover
        # unfilled qty per (town, good), written in _market_day.
        self.unfilled_share_today: Dict[Tuple[str, str], float] = {}
        self.unfilled_qty_today: Dict[Tuple[str, str], float] = {}
        self.quality_path: Dict[str, List[Tuple[int, float]]] = {}
        self.backlog: Dict[Tuple[str, str], List[BacklogLot]] = {}
        self.history: Dict[Tuple[str, str], deque] = {}
        self.pair_history: Dict[Tuple[str, str, str, str], deque] = {}
        self.contracts: Dict[str, Contract] = {}
        self.distributors: Dict[str, Distributor] = {}
        self.day_records: List[MarketDayRecord] = []
        # :14894: pre-fix control flag; when True the food spot-fill
        # cap is disabled and fills are uncapped (old behaviour).
        self._fill_cap_off = False
        # :19942 spot settlement record (single-sourced from the
        # fill loop in _market_day, never recomputed elsewhere).
        # Per-fill rows: day, town, good, buyer_id, seller_id,
        # seller_op_id, vintage, qty, clearing_price, amount_paid,
        # tax, seller_received. Per-(day, op) spot-sold qty for the
        # margin netting in CompaniesWorld._merge_day (which runs
        # before the market day: it reads the PREVIOUS day's sales,
        # published onto the shared cw at the end of _step_market).
        self.spot_settlements: List[Dict[str, object]] = []
        self.spot_sold_by_op: Dict[Tuple[int, str], float] = {}
        # :23625 margin-netting records (single-sourced from the
        # phase loops in _market_day, never recomputed elsewhere).
        # Contract flow deliveries (the producer's sale; stock
        # deliveries excluded -- the producer was paid at the buy)
        # and Phase 2 surplus buys (the distributor PAYS the
        # producer) are recorded per (day, op) for the margin
        # netting; Phase 2b buys (cash-neutral) are recorded
        # separately and are NOT netted -- the _merge_day margin is
        # the producer's only payment for a 2b unit. Per-delivery
        # rows mirror spot_settlements (the verifier's channel).
        # distributor_sold_company records Phase 4 stock sales to
        # company buyers per (day, town, good) for the probe's
        # held-stock split; household Phase 4 sales stay shadow.
        self.contract_sold_by_op: Dict[Tuple[int, str], float] = {}
        self.distributor_bought_by_op: Dict[Tuple[int, str], float] = {}
        self.distributor_bought_2b_by_op: Dict[Tuple[int, str], float] = {}
        self.contract_settlements: List[Dict[str, object]] = []
        self.distributor_settlements: List[Dict[str, object]] = []
        self.distributor_settlements_2b: List[Dict[str, object]] = []
        self.distributor_sold_company: Dict[Tuple[int, str, str], float] = {}
        # :19942 pre-fix control flag; when True spot fills do NOT
        # settle (old behaviour: buyer free, seller paid by the
        # capital pool in full -- the pool is deleted, so under the
        # replacement the seller is simply unpaid while the control
        # is on). Diagnostic only, never a default.
        self._spot_settle_off = False
        # :23625 pre-fix control flag; when True contract flow
        # deliveries and Phase 2 buys are NOT recorded for margin
        # netting (the _transfer still pays, so the margin books in
        # full to the op's company -- the pre-fix double payment).
        # The 2b record is NOT gated: it is measurement-only,
        # never netted. Diagnostic only, never a default.
        self._margin_netting_off = False
        # TC1 tool-chain state (single-sourced from _market_day,
        # never recomputed elsewhere). Per-(day, town) tool record:
        # bought (op fills + pool buys), op_fills, pool_bought,
        # pool_surplus_bought, producer_cash (seller-received over
        # producer sales: spot fills + contract flow deliveries +
        # distributor buys; distributor resales excluded -- the
        # producer was already paid at the buy), filled, physical,
        # filled_minus_physical. Deferred fill credits, applied in
        # step() after _step_market: op entity_id -> tools to add
        # to its tool_stock; country -> tools to add to its pool.
        self._tc1_pre_fix_control = False
        self.tool_day: Dict[Tuple[int, str], Dict[str, float]] = {}
        self._tc1_op_fills_pending: Dict[str, float] = {}
        self._tc1_pool_pending: Dict[str, float] = {}
        # Lumber+metal warehouse lane: warehouse fills pending the
        # deferred credit, keyed (buyer key, good); settled
        # warehouse sales (one row per _transfer); settlement/credit
        # gaps, measured never silent; latest clearing per (town,
        # good) for the same-day settlement price (B4 lag 0/1).
        self._tc1_warehouse_pending: Dict[Tuple[str, str], float] = {}
        self.warehouse_sales: List[Dict[str, object]] = []
        self.warehouse_settlement_gaps: List[Dict[str, object]] = []
        self.warehouse_credit_gaps: List[Dict[str, object]] = []
        # One diagnostic row per warehouse buy attempt (day, town,
        # buyer key, item qty, capped want, owner cash, clearing,
        # cash/clearing, seller remaining, capacity remaining).
        # Append-only evidence; never read by any bar or gate.
        self.warehouse_buy_diagnostics: List[Dict[str, object]] = []
        self._last_clearing: Dict[Tuple[str, str], float] = {}
        self.transfer_log: List[Dict[str, object]] = []
        # TC14 seventh fix-first Q1(b) (register 4145-4160, diag7):
        # every _penalty call (payer/payee/contract/kind/amount/good).
        self._penalty_log: List[Dict[str, object]] = []
        # TC14 seventh fix-first Q1(c): demand_interm counterfactual
        # -- the clearing with skipped housing/furniture demand
        # included, logged whenever it differs from the real clearing.
        self._demand_interm_cf_log: List[Dict[str, object]] = []
        # R7: transfer-tax shares that could not be paid to any
        # government (town in neither registry nor settlement
        # map, or a missing county/town government) are recorded
        # here, never silently defaulted to the first entry.
        self.transfer_tax_skipped: List[Dict[str, object]] = []
        # Tax incidence (6139): exact per-transfer tax rows
        # (paid/tax/net, charge-time tier rates, tier credits and
        # skipped shares). transfer_log rounds to 4dp and mixes
        # penalties, so the validator recomputes from these.
        # Diagnostic only; never enters canonical figures.
        self.transfer_tax_rows: List[Dict[str, object]] = []
        self.niche_scans: List[Dict[str, object]] = []
        self.policy_records: List[Dict[str, object]] = []
        self.market_cash_gaps: List[Tuple[int, str, float]] = []
        self._policy_snapshot: Optional[Dict[str, Dict[str, float]]] = None
        self._policy_snapshot_day: int = 0
        # global money counters (transfers only; wages/fees separate)
        self.mkt_paid_total = 0.0
        self.mkt_received_net_total = 0.0
        self.mkt_tax_total = 0.0
        self.mkt_storage_total = 0.0
        self.mkt_seed_out_total = 0.0
        self.mkt_seed_in_total = 0.0
        self.mkt_breach_fees_total = 0.0
        self.mkt_shortfall_fees_total = 0.0
        self.mkt_shadow_total = 0.0
        # Household-cash shadow reader: per-town shadow totals,
        # incremented beside mkt_shadow_total at the same three
        # sites, so sum(by_town) == mkt_shadow_total exactly.
        # Read-only accumulator; fills and prices unchanged.
        self.mkt_shadow_by_town: Dict[str, float] = {}
        self.mkt_spoiled_total = 0.0
        self._cache: Dict[str, object] = {}
        # FT lane Q3: transfer-needs record (one row per (day,
        # town, good, buyer_key), written atomically with the
        # demand item) + the three readers' state. C2: household
        # store purchases at retail, published for the
        # HouseholdCashWorld wrapper (pool_to_store edge).
        self.transfer_needs: List[Dict[str, object]] = []
        self._transfer_needs_index: Dict[Tuple[int, str, str, str], Dict[str, object]] = {}
        self._transfer_needs_items_snap: Dict[Tuple[int, str, str], List[Tuple[str, float, str]]] = {}
        self._transfer_needs_filled: Dict[Tuple[int, str, str, str], float] = {}
        self._transfer_needs_backlog_close: Dict[Tuple[int, str, str, str], float] = {}
        self.transfer_needs_missing: List[Dict[str, object]] = []
        self.transfer_needs_mismatches: List[Dict[str, object]] = []
        self.household_store_purchases: Dict[Tuple[str, str], float] = {}
        self.household_store_purchases_by_town: Dict[str, float] = {}
        # Successor S1: one row per settled wholesale link
        # leg; gaps record basis-less stock refused a sale.
        # Control flags are diagnostic only, never defaults:
        # both-off restores the parent canonical exactly,
        # single-link-off attributes that link only.
        self.successor_sales: List[Dict[str, object]] = []
        self.successor_gaps: List[Dict[str, object]] = []
        # Successor S2 retail (register 6138): unfunded event
        # rows, per-family retail payment rows (cash already
        # moved atomically in the market step; the household
        # cash wrapper only records ledger rows from them),
        # and the successor-goods by-good purchase publish.
        # The aggregate household_store_purchases keeps
        # receiving food + retail; by-good carries successor
        # retail only, because the food transport-arrival
        # publish site lives outside this lane's closed set.
        self.successor_unfunded: List[Dict[str, object]] = []
        self.successor_retail_payments: List[Dict[str, object]] = []
        self.household_store_purchases_by_good: Dict[
            Tuple[str, str, str], float] = {}
        self._successor_off = False
        self._ba1_off = False
        self.distributor_stock_rows: List[Dict[str, object]] = []
        self.distributor_stock_gaps: List[Dict[str, object]] = []
        # BA2 producer finished-stock rows/gaps + once-a-day
        # credit/spoilage guards (day, op_id).
        self.producer_stock_rows: List[Dict[str, object]] = []
        self.producer_stock_gaps: List[Dict[str, object]] = []
        self._producer_credited = set()
        self._producer_spoiled = set()
        self._ba2_off = False
        self._ba3_off = False
        self._successor_wh_off = False
        self._successor_store_off = False
        self._successor_retail_off = False
        self._successor_book_off = False
        # Food paid leg: cap unfilled events (shelf bound below
        # the realizable estimate at the distributor buy).
        self.food_cap_unfilled: List[Dict[str, object]] = []
        # Food paid leg raw rows for the joined validator
        # (food_validator.py reads these, shares no helper):
        # Phase 4 food sales by buyer, food shadow by writer,
        # distributor-sale reimbursement published separately
        # from spot (spot already seller-withheld taxed; taxing
        # the whole diff would tax spot food twice), final tax
        # and reimbursement events written by the cash wrapper.
        self.food_sale_rows: List[Dict[str, object]] = []
        self.food_shadow_rows: List[Dict[str, object]] = []
        self.food_distributor_reimbursement: Dict[Tuple[str, str], float] = {}
        self.food_final_tax_rows: List[Dict[str, object]] = []
        self.food_reimbursement_rows: List[Dict[str, object]] = []
        self._food_paid_leg_off = False
        # Successor contracts (6160-6166): whole pair history per
        # (town, good, leg, buyer, seller), pre-watermark days kept
        # and visibly excluded at formation, plus the watermark
        # each non-death ending sets. The off switch kills pair
        # recording, formation, tranches, fees and diagnostics
        # together, because formation alone moves totals().
        self.successor_pair_history: Dict[Tuple[str, str, str, str, str], List[Dict[str, object]]] = {}
        self.successor_watermarks: Dict[Tuple[str, str, str, str, str], int] = {}
        self._successor_contracts_off = False
        # Sponsor lane (6202-6204): one off flag restores the
        # parent whole (single max-capacity pick at both sites,
        # no backstop, no job condition, staff off mean unfilled,
        # silent successor gate, parent scan records). The
        # validate total form in construction.py is NOT under
        # this flag -- it is a validator correction, disclosed.
        # Block/wait counters start at 0 for every reason, so a
        # reason that never fires files as 0 with its
        # look-counter rather than vanishing.
        self._sponsor_off = False
        self.successor_block_counts: Dict[str, int] = {
            r: 0 for r in SUCCESSOR_BLOCK_REASONS}
        self.formation_wait_counts: Dict[str, int] = {
            r: 0 for r in FORMATION_WAIT_REASONS}
        # Penalty lane (6209-6212): one off flag restores the
        # penalty parent whole (food distributor contracts form,
        # unfloored fees, no tax rows, no status checks, old
        # attribution and window ordered, dead parties settle).
        # Everything the lane adds is lazy -- blocked counter,
        # arrears rows, termination counters -- so no dataclass
        # field and nothing a checkpoint must learn (6201).
        self._penalty_off = False
        self.transfer_needs_reader = TransferNeedsReader()

    def _ensure_state(self) -> None:
        """getattr fallbacks for pre-market checkpoints (defensive)."""
        if getattr(self, "quality", None) is None:
            self._init_state()

    def household_shadow_by_town(self) -> Dict[str, float]:
        """Household shadow expenditure by town (cumulative).

        Shadow-conversion reader only (household cash): returns a
        copy of the per-town accumulator. Sum of values equals
        mkt_shadow_total. Pre-shadow checkpoints return {}.
        """
        by_town = getattr(self, "mkt_shadow_by_town", None)
        if by_town is None:
            return {}
        return dict(by_town)

    def _next_id(self, prefix: str) -> str:
        self._counter += 1
        return f"{prefix}_{self._counter:04d}"

    # -- chain walk ---------------------------------------------------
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
        cache = getattr(self, "_cache", None)
        if cache is None:
            cache = {}
            self._cache = cache
        if type_name in cache:
            return cache[type_name]
        found = None
        for obj in self._walk():
            if type(obj).__name__ == type_name:
                found = obj
                break
        cache[type_name] = found
        return found

    def _refresh_cache(self) -> None:
        # The three worlds below are fixed at construction: their
        # identity never changes during a run, so once all three are
        # cached non-None a daily reset + full-graph re-walk only
        # re-finds the same objects. Skip the walk then; a missing
        # (None/absent) entry still falls through to the walk, so a
        # world that appears later (chain completing after the first
        # lookup) is still found. Values are identical either way.
        cache = getattr(self, "_cache", None) or {}
        if all(cache.get(t) is not None for t in (
                "CompaniesWorld", "GovernmentsWorld",
                "PopulationTraitsWorld")):
            return
        self._cache = {}
        for obj in self._walk():
            name = type(obj).__name__
            if name in ("CompaniesWorld", "GovernmentsWorld",
                        "PopulationTraitsWorld") and name not in self._cache:
                self._cache[name] = obj

    def _registry(self):
        cw_ = self._find_obj("CompaniesWorld")
        return cw_.registry if cw_ is not None else None

    def _governments(self):
        return self._find_obj("GovernmentsWorld")

    def _traits(self):
        return self._find_obj("PopulationTraitsWorld")

    # -- policy snapshot (one-day lag) --------------------------------
    def _read_policies(self) -> Dict[str, Dict[str, float]]:
        """Current policy values per town, from government objects.

        REGISTRY (phase 2): each town reads its OWN country's
        policy — country rate from its country government, state /
        county rates from its entry, road factor from its county.
        the first entry towns read exactly the old values.
        """
        from world_sim.country_registry import get_registry
        govw = self._governments()
        out: Dict[str, Dict[str, float]] = {}
        if govw is None:
            return out
        govs = govw.governments
        reg = get_registry(self.cw)
        for town in self._towns():
            entry = reg.entry_for_town(town)
            if entry is None:
                country_rate = float(govs[FIRST_ENTRY.government_id].policies.get(
                    "base_tax_rate", 0.05)) if FIRST_ENTRY.government_id in govs else 0.05
                state_rate, county_rate = 0.03, 0.02
                county = None
            else:
                cgov = govs.get(entry.government_id)
                country_rate = float(cgov.policies.get(
                    "base_tax_rate", entry.tax_rates["country"])) \
                    if cgov is not None else entry.tax_rates["country"]
                state_rate = entry.tax_rates["state"]
                county_rate = entry.tax_rates["county"]
                county = entry.town_county[town]
            tgov = govs.get(f"town_{town.lower()}")
            local_fee = float(tgov.policies.get("local_fee", 0.01)) \
                if tgov is not None else 0.01
            road = float(getattr(govw, "road_factor", {}).get(county, 1.0)) \
                if county is not None else 1.0
            out[town] = {
                "country": country_rate,
                "state": state_rate,
                "county": county_rate,
                "town_fee": local_fee,
                "road_factor": road,
            }
        return out

    def _tax_rate_total(self, town: str) -> Tuple[float, Dict[str, float]]:
        snap = self._policy_snapshot or {}
        pol = snap.get(town)
        if pol is None:
            pol = self._read_policies().get(town, {
                "country": 0.05, "state": 0.03, "county": 0.02,
                "town_fee": 0.01, "road_factor": 1.0})
        rates = {"country": pol["country"], "state": pol["state"],
                 "county": pol["county"], "town": pol["town_fee"]}
        return sum(rates.values()), rates

    def _money_publish(self, day, town, good, writer,
                       seller_id, seller_op_id, qty, clearing):
        """Step 5 MONEY (6290): per-seller household market
        row, lazy checkpoint HELD waiver0. Record only;
        HouseholdCashWorld waterfall debits households and
        credits seller net + tax split from paid."""
        if qty <= 0 or clearing is None or clearing <= 0:
            return
        rate, tiers = self._tax_rate_total(town)
        rows = getattr(self, "money_household_rows", None)
        if rows is None:
            rows = self.money_household_rows = []
        rows.append({
            "day": int(day), "town": str(town),
            "good": str(good), "writer": str(writer),
            "seller_id": str(seller_id or ""),
            "seller_op_id": str(seller_op_id or ""),
            "qty": float(qty), "clearing": float(clearing),
            "due": float(qty) * float(clearing),
            "rate": float(rate), "tiers": dict(tiers)})

    def _latest_package_for(self, policy: str) -> Optional[str]:
        govw = self._governments()
        if govw is None:
            return None
        best_day = -1
        best_id = None
        for pkg in getattr(govw, "packages", []):
            if getattr(pkg, "status", "") != "enacted":
                continue
            for entry in getattr(pkg, "entries", []):
                if isinstance(entry, dict) and entry.get("policy") == policy:
                    d = getattr(pkg, "day_enacted", -1)
                    if d is not None and d > best_day:
                        best_day = d
                        best_id = getattr(pkg, "package_id", None)
        return best_id

    # -- money ---------------------------------------------------------
    def _tc1_warehouse_buyer(self, buyer_key: str):
        """Warehouse adapter for a "warehouse:<town>:<id>" buyer key,
        else None. The facility entity_id carries no colons, so the
        key splits cleanly on the first two."""
        if not isinstance(buyer_key, str):
            return None
        if not buyer_key.startswith("warehouse:"):
            return None
        parts = buyer_key.split(":", 2)
        if len(parts) != 3:
            return None
        fac = self.cw.facilities.get(parts[2])
        if fac is None:
            return None
        return _WarehouseBuyer(self, fac)

    def _tc1_store_buyer(self, buyer_key: str):
        """Store adapter for a "store:<town>:<id>" buyer key,
        else None. Mirrors _tc1_warehouse_buyer: `.cash`
        delegates to the store facility's owner Company via
        _WarehouseBuyer (same adapter: it only needs .facility
        and the owner lookup), so `_transfer` lands on that
        company's cash exactly once. The facility entity_id
        carries no colons, so the key splits cleanly on the
        first two."""
        if not isinstance(buyer_key, str):
            return None
        if not buyer_key.startswith("store:"):
            return None
        parts = buyer_key.split(":", 2)
        if len(parts) != 3:
            return None
        fac = self.cw.facilities.get(parts[2])
        if fac is None:
            return None
        return _WarehouseBuyer(self, fac)

    def _tc1_buyer_for(self, buyer_key: str):
        """Adapter for any non-registry buyer key: a warehouse
        ("warehouse:<town>:<id>") or a store ("store:<town>:<id>").
        Returns None for anything else (registry companies and
        households resolve elsewhere). The country-pool buyer is
        deleted with the pool: no "pool:" buyer key is generated
        anywhere, so a stale one resolves to None and settles
        nothing."""
        if not isinstance(buyer_key, str):
            return None
        if buyer_key.startswith("warehouse:"):
            return self._tc1_warehouse_buyer(buyer_key)
        if buyer_key.startswith("store:"):
            return self._tc1_store_buyer(buyer_key)
        return None

    def _warehouse_sale_buyer(self, sale: Dict[str, object]):
        """Buyer adapter for a pending warehouse sale, by payer
        kind: "company" -> the registry Company (the site's
        sponsor); "government" -> the treasury adapter (the site's
        sponsor, or the town government); "institution" -> the
        institution itself (bank premises, own cash); "service" ->
        the operating service business (own cash). Returns None
        when the payer is gone. A legacy "capital" payer kind
        resolves to None (settles nothing, buyer-short gap)."""
        # Payer kinds: "company" (registry Company), "government"
        # (treasury adapter), "institution" (bank/union, own
        # cash), "service" (operating service business, own cash).
        kind = sale.get("payer_kind")
        pid = sale.get("payer_id")
        if kind == "company":
            reg = self._registry()
            if reg is None or not isinstance(pid, str):
                return None
            return reg.companies.get(pid)
        if kind == "government":
            if not isinstance(pid, str):
                return None
            return _GovernmentBuyer(self, pid)
        if kind == "institution":
            if not isinstance(pid, str):
                return None
            return _InstitutionBuyer(self, pid)
        if kind == "service":
            if not isinstance(pid, str):
                return None
            return _ServiceBuyer(self, pid)
        return None

    def _apply_tc1_credits(self) -> None:
        """Apply deferred TC1 fill credits after _step_market.

        Operation fills add to the operation's tool_stock;
        pool buys add to the country's pool tools stock. Deferred
        (not credited at fill time) so every (town, good) market
        day in the step reads the same pre-market stocks: the
        pool-need apportionment and the seller capacities are
        order-independent across towns. A fill for an operation
        that no longer exists is ignored for stock (the money
        already moved; noted in the build report).
        """
        pending_op = getattr(self, "_tc1_op_fills_pending", None) or {}
        for op_id, qty in list(pending_op.items()):
            op = self.cw.operations.get(op_id)
            if op is not None and qty > 0:
                op.tool_stock += qty
        # Capital-pool replacement: the pool-pending loop is
        # deleted with the pool (no "pool:" buyer key is generated,
        # so _tc1_pool_pending is always empty). The dict stays
        # (reset below) for shape-compat.
        # Lumber+metal fix-1 (credit-at-fill, re-rule Q4):
        # warehouse fills are credited inline at fill time
        # (Phase 3 / Phase 4), capped at remaining capacity
        # there, so no deferred warehouse credit exists anymore.
        # The pending dict stays (empty) for shape-compat; the
        # gap record stays as the detector and must never fire.
        self._tc1_warehouse_pending = {}
        self._tc1_op_fills_pending = {}
        self._tc1_pool_pending = {}

    def _pay_tax_split(self, town: str, kind: str, paid: float,
                       rates: Dict[str, float]):
        """Credit tax on `paid` to the transaction town's own
        tiers; return (credits, skipped) by level.

        REGISTRY (phase 2) + BORDER CORE R7: paying another
        entry's sale tax to the first entry treasuries would be
        cross-country leakage. Resolution order: registry town,
        then the settlement map (a settlement town's country,
        plus its county from the settlement object when
        findable), then a FLAGGED SKIP -- a share with no
        government to pay is recorded in transfer_tax_skipped,
        never silently defaulted to the first entry and never a
        KeyError on TOWN_COUNTY. With no governments world at
        all (bare fixtures) every share returns skipped and no
        skip row is filed, exactly as _transfer always behaved.
        Successor retail (6139) reuses this one split; there is
        no second sink."""
        govw = self._governments()
        if govw is None:
            return {}, {k: paid * v for k, v in rates.items()}
        from world_sim.country_registry import get_registry
        govs = govw.governments
        reg = get_registry(self.cw)
        entry = reg.entry_for_town(town)
        county_gov = entry.town_county[town] if entry is not None else None
        if entry is None:
            smap = getattr(self.cw, "settlement_country", None) or {}
            scountry = smap.get(town)
            if scountry is not None:
                entry = reg.entries.get(scountry)
                exp = self._find_obj("ExpansionWorld")
                if exp is not None:
                    for s in getattr(exp, "settlements", []) or []:
                        if getattr(s, "name", None) == town:
                            county_gov = getattr(s, "county_id", None)
                            break
        skipped = getattr(self, "transfer_tax_skipped", None)
        if skipped is None:
            skipped = self.transfer_tax_skipped = []
        _skipped_by_kind = getattr(self, "mkt_skipped_by_kind", None)
        if _skipped_by_kind is None:
            _skipped_by_kind = self.mkt_skipped_by_kind = {}
        credits: Dict[str, float] = {}
        skipped_by_level: Dict[str, float] = {}

        def _skip(level, share, reason):
            skipped.append({
                "day": self.day, "kind": kind, "town": town,
                "level": level, "amount": paid,
                "tax_share": paid * share, "reason": reason})
            _skipped_by_kind[kind] = (
                _skipped_by_kind.get(kind, 0.0) + paid * share)
            skipped_by_level[level] = (
                skipped_by_level.get(level, 0.0) + paid * share)

        def _pay(gid, share, level):
            if gid is not None and gid in govs:
                govs[gid].add_revenue(paid * share)
                credits[level] = credits.get(level, 0.0) + paid * share
            else:
                _skip(level, share, "no government for town share")

        if entry is not None:
            _pay(entry.government_id, rates["country"], "country")
            _pay(entry.state_id, rates["state"], "state")
        else:
            for _level, _share in (("country", rates["country"]),
                                   ("state", rates["state"])):
                _skip(_level, _share,
                      "town in neither registry nor settlement map")
        _pay(county_gov, rates["county"], "county")
        _pay(f"town_{town.lower()}", rates["town"], "town")
        return credits, skipped_by_level

    def _transfer(self, buyer, seller, amount: float, town: str,
                  kind: str, row_extra=None) -> tuple:
        """Company -> company sale at `amount`, tax split to tiers.

        R3 affordability floor (register 4617-4621): no SALE may
        drive a buyer below zero. The buyer pays
        ``paid = min(amount, buyer.cash)`` (cash floored at 0) and
        tax is charged ONLY on the paid amount; the seller receives
        paid - tax and treasuries receive the tax split on paid.
        Government buyers settle in full: treasuries run deficits
        by design (the warehouse-sale deferral exempts them the
        same way), so the floor does not apply to _GovernmentBuyer.
        A shortfall (paid < amount) is recorded in
        mkt_backstop_unpaid and fails validate() loud -- the
        backstop is a detector for fills the take-caps missed,
        never a silent refusal. Returns (paid, tax).

        Tax incidence (6139): RESALE_EXEMPT_KINDS pay 0.0 exact
        (seller receives paid whole); every other kind keeps
        the seller-withheld split. The row in transfer_tax_rows
        records the unexempt charge-time tier rates either way,
        so validate() can recompute what should have happened.
        """
        if amount <= 0.0 or buyer is None or seller is None:
            return 0.0, 0.0
        paid = float(amount)
        if not isinstance(buyer, _GovernmentBuyer):
            paid = min(float(amount), max(0.0, float(buyer.cash)))
        total_rate, rates = self._tax_rate_total(town)
        # Resale exemption (6139). _successor_off means the
        # pre-successor world exact, so it also disables the
        # exemption: vacuous for successor legs, decisive for
        # legacy distributor_buy, which lives in all-off and
        # must stay taxed there or the fd46ed42 anchor breaks.
        # Anchor preservation, not a tax toggle.
        _exemption_off = bool(getattr(self, "_successor_off", False))
        if kind in RESALE_EXEMPT_KINDS and not _exemption_off:
            tax = 0.0
        else:
            tax = paid * total_rate
        buyer.cash -= paid
        seller.cash += paid - tax
        if tax > 0.0:
            _credits, _skipped_levels = self._pay_tax_split(
                town, kind, paid, rates)
        else:
            _credits, _skipped_levels = {}, {}
        _tax_rows = getattr(self, "transfer_tax_rows", None)
        if _tax_rows is None:
            _tax_rows = self.transfer_tax_rows = []
        _tax_rows.append({
            "day": self.day, "kind": kind, "town": town,
            "paid": float(paid), "tax": float(tax),
            "net": float(paid - tax),
            "tier_rates": dict(rates),
            "tier_credits": dict(_credits),
            "tier_skipped": dict(_skipped_levels),
            "exemption_disabled": _exemption_off,
            **(row_extra or {})})
        # Lane2 Kahan (register 6341 Q2): compensation state is
        # lazy getattr so pre-Lane2 checkpoints resume (comp resets
        # 0; naive error already in totals stays bounded/named).
        self.mkt_paid_total, self._mkt_paid_comp = _kahan_add(
            self.mkt_paid_total,
            float(getattr(self, "_mkt_paid_comp", 0.0) or 0.0), paid)
        self.mkt_received_net_total, self._mkt_received_comp = \
            _kahan_add(
                self.mkt_received_net_total,
                float(getattr(self, "_mkt_received_comp", 0.0) or 0.0),
                paid - tax)
        self.mkt_tax_total, self._mkt_tax_comp = _kahan_add(
            self.mkt_tax_total,
            float(getattr(self, "_mkt_tax_comp", 0.0) or 0.0), tax)
        _paid_by_kind = getattr(self, "mkt_paid_by_kind", None)
        if _paid_by_kind is None:
            _paid_by_kind = self.mkt_paid_by_kind = {}
        _received_by_kind = getattr(self, "mkt_received_by_kind", None)
        if _received_by_kind is None:
            _received_by_kind = self.mkt_received_by_kind = {}
        _tax_by_kind = getattr(self, "mkt_tax_by_kind", None)
        if _tax_by_kind is None:
            _tax_by_kind = self.mkt_tax_by_kind = {}
        _paid_comp = getattr(self, "_mkt_paid_by_kind_comp", None)
        if _paid_comp is None:
            _paid_comp = self._mkt_paid_by_kind_comp = {}
        _received_comp = getattr(
            self, "_mkt_received_by_kind_comp", None)
        if _received_comp is None:
            _received_comp = self._mkt_received_by_kind_comp = {}
        _tax_comp = getattr(self, "_mkt_tax_by_kind_comp", None)
        if _tax_comp is None:
            _tax_comp = self._mkt_tax_by_kind_comp = {}
        _paid_by_kind[kind], _paid_comp[kind] = _kahan_add(
            _paid_by_kind.get(kind, 0.0), _paid_comp.get(kind, 0.0),
            paid)
        _received_by_kind[kind], _received_comp[kind] = _kahan_add(
            _received_by_kind.get(kind, 0.0),
            _received_comp.get(kind, 0.0), paid - tax)
        _tax_by_kind[kind], _tax_comp[kind] = _kahan_add(
            _tax_by_kind.get(kind, 0.0), _tax_comp.get(kind, 0.0), tax)
        if paid < amount - 1e-9:
            _backstop = getattr(self, "mkt_backstop_unpaid", None)
            if _backstop is None:
                _backstop = self.mkt_backstop_unpaid = []
            _backstop.append({
                "day": self.day, "kind": kind, "town": town,
                "buyer": getattr(buyer, "entity_id",
                                 getattr(buyer, "name", "?")),
                "seller": getattr(seller, "entity_id",
                                  getattr(seller, "name", "?")),
                "requested": float(amount), "paid": float(paid),
                "shortfall": float(amount - paid)})
            self.mkt_backstop_shortfall_total = (
                float(getattr(self, "mkt_backstop_shortfall_total", 0.0)
                      or 0.0) + float(amount - paid))
            if not _ba4_off_market(self):
                # BA4 P1: unpaid price (margin component inside)
                # named payable buyer-debtor seller-creditor,
                # BA3 form, no duplicate margin payable.
                from world_sim.entity_purse import accumulate_unpaid
                _bid = str(getattr(buyer, "entity_id", "") or "")
                _sid = str(getattr(seller, "entity_id", "") or "")
                if _bid and _sid:
                    accumulate_unpaid(
                        getattr(self, "cw", self), due=float(amount), paid=float(paid),
                        debtor_class="company", debtor_id=_bid,
                        creditor_class="company", creditor_id=_sid,
                        kind="sale_price", incurred_day=int(self.day),
                        source_leg_id=f"ba4-sale:{_bid}:{_sid}:{kind}",
                        town=town)
                    _owner = getattr(self, "cw", self)
                    _c = getattr(_owner, "ba4_counters", None)
                    if _c is None:
                        _c = _owner.ba4_counters = {}
                    _c["shortfall_payable"] = _c.get(
                        "shortfall_payable", 0) + 1
        self.transfer_log.append({
            "day": self.day, "kind": kind, "town": town,
            "buyer": getattr(buyer, "name", "?"),
            "seller": getattr(seller, "name", "?"),
            "amount": round(paid, 4), "requested": round(amount, 4),
            "tax": round(tax, 4)})
        return paid, tax

    def _penalty(self, payer, payee, amount: float, kind: str,
                 contract_id=None, good=None, town=None,
                 missed_qty=None, contract_price=None, day=None):
        """Untaxed legacy penalty transfer (breach / shortfall fee).

        Penalty lane (6209-6212), copying _sc_fee's shape rather
        than inventing a second one: the fee floors at the payer's
        cash, totals take paid only, and the exact unpaid remainder
        lands in the row as a claim. A claim, not a deletion --
        this lane builds no credit object and collects nothing,
        but the row carries payer, payee, day, contract, kind and
        exact unpaid, so a later liquidation panel can decide
        priority without a data migration. The transfer_tax_rows
        row (leg="legacy", tax 0, contract id) is what lets
        validate() recompute legacy fees, which it had never seen:
        legacy used to write only transfer_log and _penalty_log.
        Returns the row; callers book paid/unpaid from it instead
        of adding the full fee themselves.

        Under _penalty_off this is the parent exactly: unfloored,
        no tax row, full amount everywhere, returns None.
        """
        if amount <= 0.0 or payer is None or payee is None:
            return None
        if getattr(self, "_penalty_off", False):
            # TC14 seventh fix-first Q1(b) (diag7): log every penalty
            # with payer/payee/contract/kind/amount/good. The log is the
            # instrumentation; the transfer itself is unchanged and there
            # is no cap and no housing exemption (ruled diagnostic-first).
            self._penalty_log.append({
                "day": self.day, "kind": kind,
                "payer": getattr(payer, "entity_id", None),
                "payer_name": getattr(payer, "name", "?"),
                "payee": getattr(payee, "entity_id", None),
                "payee_name": getattr(payee, "name", "?"),
                "amount": round(amount, 4),
                "contract_id": contract_id, "good": good, "town": town})
            payer.cash -= amount
            payee.cash += amount
            # Distributor cash ledgers track every distributor cash
            # movement, including penalties, so the ledger identity
            # in validate() holds.
            for d in self.distributors.values():
                if d.company_id == getattr(payer, "entity_id", None):
                    d.cash_ledger -= amount
                if d.company_id == getattr(payee, "entity_id", None):
                    d.cash_ledger += amount
            if kind == "breach_fee":
                self.mkt_breach_fees_total += amount
            elif kind == "shortfall_fee":
                self.mkt_shortfall_fees_total += amount
            self.transfer_log.append({
                "day": self.day, "kind": kind, "town": "",
                "buyer": getattr(payer, "name", "?"),
                "seller": getattr(payee, "name", "?"),
                "amount": round(amount, 4), "tax": 0.0})
            return None
        fee = float(amount)
        cash_before = float(payer.cash)
        paid = min(fee, max(0.0, cash_before))
        payer.cash -= paid
        payee.cash += paid
        for d in self.distributors.values():
            if d.company_id == getattr(payer, "entity_id", None):
                d.cash_ledger -= paid
            if d.company_id == getattr(payee, "entity_id", None):
                d.cash_ledger += paid
        if kind == "breach_fee":
            self.mkt_breach_fees_total += paid
        elif kind == "shortfall_fee":
            self.mkt_shortfall_fees_total += paid
        _day = int(self.day if day is None else day)
        row = {
            "day": _day, "kind": kind, "town": town or "",
            "good": good, "leg": "legacy",
            "contract_id": contract_id,
            "payer_id": getattr(payer, "entity_id", ""),
            "payee_id": getattr(payee, "entity_id", ""),
            "lot_d": None, "window": None,
            "missed_qty": float(missed_qty or 0.0),
            "fee_base_qty": float(missed_qty or 0.0),
            "contract_price": float(contract_price or 0.0),
            "fee_assessed": fee, "paid": float(paid),
            "unpaid": float(fee - paid), "tax": 0.0,
            "net": float(paid), "tier_rates": {},
            "tier_credits": {}, "tier_skipped": {},
            "exemption_disabled": False,
            "payer_cash_before": cash_before,
            "payer_cash_after": float(payer.cash)}
        rows = getattr(self, "transfer_tax_rows", None)
        if rows is None:
            rows = self.transfer_tax_rows = []
        rows.append(row)
        self._penalty_log.append({
            "day": _day, "kind": kind,
            "payer": row["payer_id"],
            "payer_name": getattr(payer, "name", "?"),
            "payee": row["payee_id"],
            "payee_name": getattr(payee, "name", "?"),
            "amount": float(paid), "fee_assessed": fee,
            "unpaid": float(fee - paid),
            "contract_id": contract_id, "good": good, "town": town})
        self.transfer_log.append({
            "day": _day, "kind": kind, "town": "",
            "buyer": getattr(payer, "name", "?"),
            "seller": getattr(payee, "name", "?"),
            "amount": round(paid, 4), "tax": 0.0})
        return row

    def _legacy_distributor_seller(self, good, seller_id):
        """The distributor record behind a seller company for this
        good, any status, or None. Status is deliberately not
        read here: a closed food distributor's opening stock
        doesn't exist either, and cash distress closes the record
        while leaving the company operating, so an operating-only
        read would reopen the hole on exactly the death route
        canonical takes."""
        for d in self.distributors.values():
            if d.company_id == seller_id and d.good == good:
                return d
        return None

    def _legacy_ineligible(self, good, seller_id) -> bool:
        """The one eligibility predicate (6209-6212): a legacy
        contract never forms against a food distributor's opening
        stock, any buyer, because the food chain is a same-day
        pass-through and that stock doesn't exist -- the contract
        delivered 0.0 ever while taking 64% of all handling food
        distributors earned. The defect isn't the store, so the
        company-buyer residual closes too. Distributor-as-buyer
        stays legal (a flow seller can genuinely deliver into
        distributor stock), and a non-food distributor seller
        stays legal and loud: formation records it by good, and
        the proof STOPs on one. There are no food supply contracts
        after this; that category is named in the panel with its
        triggers, not pretended away here."""
        return (good == "food"
                and self._legacy_distributor_seller(good, seller_id)
                is not None)

    def _terminate_legacy(self, c, day: int, cause: str,
                          site: str) -> None:
        """End a legacy contract with a recorded cause, so the
        semantics can't drift across callers (maintenance,
        _close_distributor, the Phase 1 death guard). Outstanding
        is released, no fee in either direction, no window
        assessment -- a dead firm's unpaid balance is a
        liquidation question, and inventing a creditor here
        would prejudge it."""
        c.status = "terminated"
        c.end_cause = cause
        c.end_actual = int(day)
        c.released += c.outstanding
        c.outstanding = 0.0
        counts = getattr(self, "legacy_termination_counts", None)
        if counts is None:
            counts = self.legacy_termination_counts = {}
        key = f"{site}:{cause}"
        counts[key] = counts.get(key, 0) + 1
        self.events.append(
            f"Day {day}: contract {c.contract_id} terminated "
            f"({cause}, {site}; no fee, no window).")

    # -- step ----------------------------------------------------------
    def step(self) -> None:
        self.day = self.base.day + 1
        self.base.step()
        self.day = self.base.day
        if not self.market_enabled:
            return
        self._ensure_state()
        self._step_market()
        # TC1: deferred fill credits (operation tool stocks, pool
        # tools stock) land after the whole market step, so no
        # (town, good) day inside it reads a half-credited stock.
        if not getattr(self, "_tc1_pre_fix_control", False):
            self._apply_tc1_credits()
        # Lumber+metal warehouse lane: retry site/premises draws
        # deferred this morning for lumber/metal shortage -- the
        # afternoon warehouse buy has now landed, so a retry that
        # succeeds settles same-day (lag 0) in today's
        # _settle_warehouse_sales below.
        self._retry_deferred_warehouse_draws()
        # Settle today's warehouse sales (drawn during base.step())
        # at today's clearing, lag 0.
        self._settle_warehouse_sales()
        # Backfill quality entries for TRANSFORMS-output ops that
        # opened after the day's drift pass (creation only).
        self._backfill_quality()

    def run(self, days: int) -> "MarketWorld":
        for _ in range(days):
            self.step()
        return self

    def _towns(self) -> List[str]:
        # REGISTRY (phase 2): market towns are the registry towns
        # present in cw.towns, in registry order — the first entry first,
        # then any extra country. first-entry-only: identical to the
        # old TOWNS_BACKBONE filter (same list, same order).
        from world_sim.country_registry import get_registry
        reg = get_registry(self.cw)
        present = [t for t in reg.towns_in_order() if t in self.cw.towns]
        return present if present else list(self.cw.towns.keys())

    def _producers(self, town: str, good: str):
        return [op for op in self.cw.operations.values()
                if op.town == town and op.output == good]

    def _downstream_buyers(self, town: str, good: str):
        """(operation, demand) for ops in town consuming `good`."""
        out = []
        for op in self.cw.operations.values():
            if op.town != town:
                continue
            qty = (op.inputs or {}).get(good, 0.0)
            if qty > 0.0:
                out.append((op, op.effective_capacity * qty))
        return out

    def _competence(self, town: str) -> float:
        tr = self._traits()
        if tr is None:
            return 0.0
        try:
            return float(tr._trait_for(town).competence)
        except Exception:
            return 0.0

    def _blended_wage(self, town: str) -> float:
        blended = getattr(self.cw, "wage_blended_by_town", None) or {}
        val = blended.get(town)
        if val is None:
            bands = getattr(self.cw, "wage_bands", None) or {}
            vals = [v for v in bands.values() if isinstance(v, (int, float))]
            val = sum(vals) / len(vals) if vals else 2.0
        return float(val)

    def _step_market(self) -> None:
        self._refresh_cache()
        # Module lane publish resets each market day.
        self.unfilled_share_today = {}
        self.unfilled_qty_today = {}
        day = self.day
        # Policy snapshot from the PREVIOUS day governs today's costs
        # (one-day lag); day 1 uses current values.
        if self._policy_snapshot is None:
            self._policy_snapshot = self._read_policies()
            self._policy_snapshot_day = day
        snap = self._policy_snapshot
        reg = self._registry()
        # Cash window check: snapshot every operating distributor's
        # company cash and ledger BEFORE the market step (post-base
        # step), so backbone moves during base.step() (insurance
        # premiums, court payments, reinvestment) are isolated from
        # market-step bookkeeping. The market step's own cash delta
        # must equal its ledger delta exactly; see validate().
        cash_before: Dict[str, Tuple[float, float, float, float]] = {}
        if reg is not None:
            for d in self.distributors.values():
                if d.status != "operating":
                    continue
                comp = reg.companies.get(d.company_id)
                if comp is not None:
                    cash_before[d.dist_id] = (
                        comp.cash, d.cash_ledger, d.storage_paid,
                        d.wages_paid)

        # 1. Contract expiries / shortfall windows, before ordering.
        self._maintain_contracts(day, reg)
        # 2. Quality drift for producing enterprises.
        self._drift_quality(day)
        # BA2: every market-good producer op resolves to its
        # one producer facility (legacy ops migrate once, born
        # empty) before any market day reads supply.
        if not getattr(self, "_ba2_off", False):
            for _op in list(self.cw.operations.values()):
                if _op.output in GOODS:
                    self._producer_facility(_op, reg)
        # 3. Per-town, per-good market day.
        for town in self._towns():
            for good in GOODS:
                self._market_day(town, good, day, snap, reg)
        # 4. Contract formation from measured history.
        self._form_contracts(day, reg)
        # 5. Distributor niche scan.
        self._scan_distributors(day, reg)
        # 6. Distributor end-of-day: spoilage, storage, wages, closure.
        self._close_distributor_day(day, snap, reg)
        # 7. Close the cash window: market-step cash delta must equal
        # market-step ledger delta (minus storage and wages, which
        # leave company cash but not the ledger) for every
        # distributor that was operating at any point today.
        if reg is not None:
            for d in self.distributors.values():
                comp = reg.companies.get(d.company_id)
                if comp is None:
                    continue
                before = cash_before.get(d.dist_id)
                if before is None:
                    if d.formed_day == day:
                        before = (DISTRIBUTOR_SEED, DISTRIBUTOR_SEED,
                                  0.0, 0.0)
                    else:
                        continue
                cash_delta = comp.cash - before[0]
                ledger_delta = (d.cash_ledger - before[1]) \
                    - (d.storage_paid - before[2]) \
                    - (d.wages_paid - before[3])
                gap = cash_delta - ledger_delta
                self.market_cash_gaps.append((day, d.dist_id, gap))
        # 8. Snapshot today's policies for tomorrow's costs.
        self._policy_snapshot = self._read_policies()
        self._policy_snapshot_day = day
        # 9. Policy record for the vault (values + enacting package).
        self.policy_records.append({
            "day": day,
            "policies": {t: dict(v) for t, v in snap.items()},
            "package_base_tax_rate": self._latest_package_for("base_tax_rate"),
            "package_local_fee": self._latest_package_for("local_fee"),
            "package_road_policy": self._latest_package_for("road_policy"),
        })
        # 10. :19942: publish today's per-operation spot-sold qty
        # onto the shared cw for tomorrow's margin netting.
        # CompaniesWorld._merge_day runs BEFORE the market day
        # (proved live: merge_day day N precedes step_market day N
        # on the canonical chain), so a booking nets the sales
        # visible at booking time: yesterday's. The one-day lag is
        # the design's timing, not a defect.
        self.cw.spot_sold_prev_day = {
            eid: qty for (d, eid), qty in self.spot_sold_by_op.items()
            if d == day}
        # :23625: publish the per-leg sold maps the same way, for
        # tomorrow's margin netting. The 2b map is published for
        # the recomputation's not-netted check, not for netting.
        self.cw.contract_sold_prev_day = {
            eid: qty for (d, eid), qty in self.contract_sold_by_op.items()
            if d == day}
        self.cw.distributor_bought_prev_day = {
            eid: qty for (d, eid), qty in self.distributor_bought_by_op.items()
            if d == day}
        self.cw.distributor_bought_2b_prev_day = {
            eid: qty for (d, eid), qty in self.distributor_bought_2b_by_op.items()
            if d == day}
        # Panel 6448 A: linked 2b sale rows for tomorrow's
        # distributor-pays-producer settlement in companies.
        self.cw.distributor_2b_settlements_prev_day = [
            dict(r) for r in self.distributor_settlements_2b
            if int(r.get("day", -1)) == int(day)]
        # BA4 P1 allocation of paid price: margin component
        # paid pro-rata, sale-row linked. No named buyer or
        # zero paid = zero margin. No second debit here.
        _alloc = []
        if not _ba4_off_market(self):
            _cursors = getattr(self, "_ba4_alloc_cursors", None)
            if _cursors is None:
                _cursors = self._ba4_alloc_cursors = {}
            for _kind, _rows in (
                    ("spot", self.spot_settlements),
                    ("contract", self.contract_settlements),
                    ("distributor", self.distributor_settlements)):
                _start = _cursors.get(_kind, 0)
                _cursors[_kind] = len(_rows)
                for _r in _rows[_start:]:
                    if int(_r.get("day", -1)) != int(day):
                        continue
                    _op = self.cw.operations.get(
                        str(_r.get("seller_op_id", "")))
                    if _op is None:
                        continue
                    _alloc.append(ba4_allocation_row(day, _kind, _r, _op))
            _all = getattr(self, "ba4_margin_allocations", None)
            if _all is None:
                _all = self.ba4_margin_allocations = []
            _all.extend(_alloc)
            _c = getattr(self.cw, "ba4_counters", None)
            if _c is None:
                _c = self.cw.ba4_counters = {}
            _c["allocation_rows"] = _c.get("allocation_rows", 0) + len(_alloc)
            _c["allocation_paid_positive"] = _c.get(
                "allocation_paid_positive", 0) + sum(
                1 for a in _alloc if a["margin_paid"] > 0)
            _c["household_allocation_paid"] = _c.get(
                "household_allocation_paid", 0) + sum(
                1 for a in _alloc if a["buyer_id"] == "household"
                and a["margin_paid"] > 0)
        self.cw.ba4_margin_alloc_prev_day = _alloc

    def _retry_deferred_warehouse_draws(self) -> None:
        """Retry today's deferred lumber/metal draws after the
        afternoon warehouse buy has landed (credits applied). Each
        record resolves its world by class name and re-runs the draw
        with allow_defer=False (a lumber/metal short now is a real
        stall). Retry draws settle in today's
        _settle_warehouse_sales (lag 0). Stale records (not from
        today) are skipped; the registry is cleared."""
        cw = self.cw
        records = list(getattr(cw, "_deferred_warehouse_draws", []) or [])
        cw._deferred_warehouse_draws = []
        stats = getattr(cw, "_warehouse_retry_stats", None)
        for rec in records:
            if rec.get("day") != self.day:
                continue
            _wname = str(rec.get("world", ""))
            # ConstructionWorld is not reachable via _walk (the
            # chain walk starts at self.base and stops above it);
            # the market holds it directly as self.cw.
            world = (self.cw if _wname == "ConstructionWorld"
                     else self._find_obj(_wname))
            if world is None:
                continue
            retry = getattr(world, "_retry_deferred_warehouse_draw", None)
            if retry is None:
                continue
            outcome = retry(rec)
            if stats is not None:
                if outcome == "advanced":
                    stats["retried_ok"] = stats.get("retried_ok", 0) + 1
                elif outcome == "stalled":
                    stats["retried_stall"] = (
                        stats.get("retried_stall", 0) + 1)

    def _settle_warehouse_sales(self) -> None:
        """Settle pending warehouse sales (lumber+metal lane).

        Each pending sale is a site/premises draw that already moved
        the material (facility stock dropped at draw time). The money
        settles here, in the market step, at the clearing for the
        town+good (today's when the pair traded, else the last known
        clearing -- a sale exists only where the warehouse bought
        stock at a clearing, so one always exists). Price = clearing
        + delivery fee per unit; one _transfer: buyer pays, the
        warehouse company cash receives minus tax; the fee is
        recorded on the facility as delivery revenue. A sale whose
        buyer cannot cover the amount is DEFERRED to tomorrow
        (kept pending, gap row recorded); a sale whose warehouse
        company is gone is recorded and dropped, never silent.
        """
        from world_sim.construction import DELIVERY_FEE_RATE
        pending = list(getattr(
            self.cw, "_warehouse_sales_pending", []) or [])
        if not pending:
            return
        still_pending = []
        for sale in pending:
            town = sale["town"]
            good = sale["good"]
            clearing = self._last_clearing.get((town, good))
            if clearing is None or clearing <= 0:
                still_pending.append(sale)
                continue
            qty = float(sale["qty"])
            fee = clearing * DELIVERY_FEE_RATE
            amount = qty * (clearing + fee)
            buyer = self._warehouse_sale_buyer(sale)
            fac = self.cw.facilities.get(sale["facility_id"])
            reg = self._registry()
            seller = (reg.companies.get(fac.owner_id)
                      if (fac is not None and reg is not None) else None)
            if seller is None:
                self.warehouse_settlement_gaps.append({
                    "day": self.day, "facility_id": sale["facility_id"],
                    "town": town, "good": good, "qty": qty,
                    "reason": "warehouse company gone"})
                continue
            # A government buyer settles even when its treasury is
            # negative -- governments in this sim run deficits and
            # the courts' other spending uses add_spending with no
            # cash check. Only company buyers defer when short.
            # S3-company flip (S3 dispatch panel section 9, register
            # 6015-6017): a short company sponsor never defers --
            # the sale town's government settles in full, always.
            # The recorded sponsor pays whenever it covers (normal
            # path below); else the backstop pays here.
            if buyer is None or (sale.get("payer_kind") != "government"
                                 and buyer.cash + 1e-9 < amount):
                gov_buyer = _GovernmentBuyer(self, f"town_{town.lower()}")
                _payer_id = str(sale.get("payer_id") or "")
                _ba4 = not _ba4_off_market(self)
                _margin_fee = qty * fee
                _amount = amount
                if _ba4 and not _payer_id:
                    _amount = amount - _margin_fee  # no receivable, no margin
                paid, tax = self._transfer(gov_buyer, seller, _amount,
                                           town, "warehouse_sale")
                _recv_id = ""
                if _ba4 and _payer_id:
                    from world_sim.entity_purse import accumulate_unpaid
                    _recv_id = f"ba4-backstop:{_payer_id}:{seller.entity_id}"
                    accumulate_unpaid(
                        self.cw, due=float(paid), paid=0.0,
                        debtor_class=str(sale.get("payer_kind") or "company"),
                        debtor_id=_payer_id,
                        creditor_class="government",
                        creditor_id=f"town_{town.lower()}",
                        kind="warehouse_backstop_receivable",
                        incurred_day=int(self.day),
                        source_leg_id=_recv_id, town=town)
                    _owner = getattr(self, "cw", self)
                    _c = getattr(_owner, "ba4_counters", None)
                    if _c is None:
                        _c = _owner.ba4_counters = {}
                    _c["backstop_receivable"] = _c.get(
                        "backstop_receivable", 0) + 1
                if not _ba4 or _payer_id:
                    fac.delivery_revenue[good] = (
                        fac.delivery_revenue.get(good, 0.0) + qty * fee)
                if good in ("lumber", "metal", "tools",
                            "housing_material", "food"):
                    fac.trade_sold_amount += paid - tax
                self.warehouse_sales.append({
                    "day": self.day, "facility_id": fac.entity_id,
                    "town": town, "good": good, "qty": qty,
                    "clearing": clearing, "fee_per_unit": fee,
                    "amount": paid, "tax": tax,
                    "seller_received": paid - tax,
                    "lag": self.day - int(sale["day"]),
                    "payer_kind": sale.get("payer_kind"),
                    "payer_id": sale.get("payer_id"),
                    "purpose": sale.get("purpose", ""),
                    "asset_id": sale.get("asset_id", ""),
                    "receivable_id": _recv_id,
                    "margin_paid": (_margin_fee if _payer_id else 0.0),
                    "sold_map_counted": 1,
                    "rule_fired": "government-backstop"})
                continue
            paid, tax = self._transfer(buyer, seller, amount, town,
                                       "warehouse_sale")
            fac.delivery_revenue[good] = (
                fac.delivery_revenue.get(good, 0.0) + qty * fee)
            if good in ("lumber", "metal", "tools", "housing_material", "food"):
                fac.trade_sold_amount += paid - tax
            self.warehouse_sales.append({
                "day": self.day, "facility_id": fac.entity_id,
                "town": town, "good": good, "qty": qty,
                "clearing": clearing, "fee_per_unit": fee,
                "amount": paid, "tax": tax,
                "seller_received": paid - tax,
                "payer_kind": sale.get("payer_kind"),
                "payer_id": sale.get("payer_id"),
                "purpose": sale.get("purpose", ""),
                "asset_id": sale.get("asset_id", ""),
                "margin_paid": qty * fee,
                "sold_map_counted": 1,
                "lag": self.day - int(sale["day"])})
        self.cw._warehouse_sales_pending = still_pending

    def _premises_need(self, town: str, good: str) -> float:
        """Remaining `good` need of every building premises in this
        town, across all 7 worlds. Dict-based premises
        (services/trades/institutions/courts) report total - done;
        fixed-draw premises (utilities/telecom/exchanges) report
        2.0 lumber / 1.0 metal per day x days remaining. A missing
        world contributes 0.0."""
        total = 0.0
        util_w = self._find_obj("CompaniesWorld")
        if util_w is not None:
            for u in getattr(util_w, "utilities", []) or []:
                if getattr(u, "status", None) != "building":
                    continue
                if getattr(u, "town", None) != town:
                    continue
                _per = 2.0 if good in ("lumber", "housing_material") else 1.0
                total += _per * max(0, int(getattr(
                    u, "premises_days_remaining", 0)))
        svc_w = self._find_obj("ServicesWorld")
        if svc_w is not None:
            for biz in getattr(svc_w, "businesses", []) or []:
                if getattr(biz, "status", None) != "building":
                    continue
                if getattr(biz, "town", None) != town:
                    continue
                total += max(0.0, float((getattr(
                    biz, "premises_materials_total", {}) or {}).get(
                    good, 0.0)) - float((getattr(
                    biz, "premises_materials_done", {}) or {}).get(
                    good, 0.0)))
        tr_w = self._find_obj("TradesWorld")
        if tr_w is not None:
            for sch in getattr(tr_w, "schools", []) or []:
                if getattr(sch, "status", None) != "building":
                    continue
                if getattr(sch, "town", None) != town:
                    continue
                total += max(0.0, float((getattr(
                    sch, "premises_materials_total", {}) or {}).get(
                    good, 0.0)) - float((getattr(
                    sch, "premises_materials_done", {}) or {}).get(
                    good, 0.0)))
        inst_w = self._find_obj("InstitutionsWorld")
        if inst_w is not None:
            for inst in getattr(inst_w, "institutions", []) or []:
                if getattr(inst, "status", None) != "building":
                    continue
                if getattr(inst, "town", None) != town:
                    continue
                total += max(0.0, float((getattr(
                    inst, "premises_materials_total", {}) or {}).get(
                    good, 0.0)) - float((getattr(
                    inst, "premises_materials_done", {}) or {}).get(
                    good, 0.0)))
        just_w = self._find_obj("JusticeWorld")
        if just_w is not None:
            for ct in getattr(just_w, "courts", []) or []:
                if getattr(ct, "status", None) != "building":
                    continue
                if getattr(ct, "town", None) != town:
                    continue
                total += max(0.0, float((getattr(
                    ct, "premises_materials_total", {}) or {}).get(
                    good, 0.0)) - float((getattr(
                    ct, "premises_materials_done", {}) or {}).get(
                    good, 0.0)))
        ex_w = self._find_obj("ExchangeWorld")
        if ex_w is not None:
            for ex in (getattr(
                    ex_w, "exchanges_by_country", {}) or {}).values():
                if getattr(ex, "status", None) != "building":
                    continue
                if getattr(ex, "town", None) != town:
                    continue
                _per = 2.0 if good in ("lumber", "housing_material") else 1.0
                total += _per * max(0, int((getattr(
                    ex_w, "premises_by_exchange", {}) or {}).get(
                    getattr(ex, "entity_id", ""), 3)))
        tel_w = self._find_obj("CommunicationLayer")
        if tel_w is not None:
            for nd in getattr(tel_w, "nodes", []) or []:
                if getattr(nd, "status", None) != "building":
                    continue
                if getattr(nd, "town", None) != town:
                    continue
                _per = 2.0 if good in ("lumber", "housing_material") else 1.0
                total += _per * max(0, int(getattr(
                    nd, "premises_days_remaining", 0)))
        return total

    def _backfill_quality(self) -> None:
        """Create quality entries for TRANSFORMS-output ops that
        opened after today's drift pass. Creation only (md5 initial
        value, no drift, no quality_path append); by the next drift
        pass the value equals what _drift_quality would have
        produced."""
        for op in self.cw.operations.values():
            if op.output not in TRANSFORMS:
                continue
            if op.entity_id in self.quality:
                continue
            var = (_md5_unit(f"quality:{op.entity_id}") - 0.5) * 2.0 \
                * QUALITY_START_SPREAD
            self.quality[op.entity_id] = _clamp(
                QUALITY_START + var, QUALITY_MIN, QUALITY_MAX)

    # -- quality ---------------------------------------------------------
    def _drift_quality(self, day: int) -> None:
        seen = set()
        for op in self.cw.operations.values():
            if op.output not in TRANSFORMS:
                continue
            seen.add(op.entity_id)
            if op.entity_id not in self.quality:
                var = (_md5_unit(f"quality:{op.entity_id}") - 0.5) * 2.0 \
                    * QUALITY_START_SPREAD
                self.quality[op.entity_id] = _clamp(
                    QUALITY_START + var, QUALITY_MIN, QUALITY_MAX)
            target = 0.50 + 0.50 * self._competence(op.town)
            new_q = _clamp(
                self.quality[op.entity_id]
                + QUALITY_DRIFT * (target - self.quality[op.entity_id]),
                QUALITY_MIN, QUALITY_MAX)
            self.quality[op.entity_id] = new_q
            self.quality_path.setdefault(op.entity_id, []).append((day, new_q))
        for eid in list(self.quality.keys()):
            if eid not in seen:
                del self.quality[eid]

    # -- contracts: maintenance -----------------------------------------
    def _maintain_contracts(self, day: int, reg) -> None:
        for cid, c in list(self.contracts.items()):
            if c.status != "live":
                continue
            if getattr(c, "successor", False):
                # Successor terms close inside their leg (6164);
                # maintenance only catches a counterparty company
                # that closed in the base step, before any tranche
                # could settle against a dead firm.
                if reg is not None:
                    _b = reg.companies.get(c.buyer_id)
                    _s = reg.companies.get(c.seller_id)
                    if (_b is None or _s is None
                            or _b.status == "closed"
                            or _s.status == "closed"):
                        self._sc_terminate_death(c, day)
                continue
            if not getattr(self, "_penalty_off", False):
                # Death and ineligibility run before expiry and
                # the window check, so no corpse gets billed for a
                # window and renewal with a dead party is
                # unreachable by construction. The proof bar
                # counts formed contracts, not live ones, so this
                # cleanup can't hide a formation leak.
                if reg is not None:
                    _b = reg.companies.get(c.buyer_id)
                    _s = reg.companies.get(c.seller_id)
                    if (_b is None or _s is None
                            or getattr(_b, "status", "") == "closed"
                            or getattr(_s, "status", "") == "closed"):
                        self._terminate_legacy(
                            c, day, "death", "maintenance")
                        continue
                if self._legacy_ineligible(c.good, c.seller_id):
                    self._terminate_legacy(
                        c, day, "ineligible", "maintenance")
                    continue
            if day >= c.end_day:
                self._expire_contract(c, day, reg)
                continue
            # 30-day shortfall window check.
            if day > c.window_start and (day - c.window_start) >= 30:
                self._check_shortfall(c, day, reg)
                c.window_start = day
                c.window_ordered = 0.0
                c.window_share = 0.0

    def _check_shortfall(self, c: Contract, day: int, reg) -> None:
        _off = getattr(self, "_penalty_off", False)
        required = CONTRACT_MIN_ORDER_SHARE * c.window_share
        row = None
        if not _off:
            # The window row lands unconditionally -- share-0
            # windows included -- so the next census reads windows
            # checked and the minimum ordered/share off the record
            # instead of running a probe. shortfall_windows keeps
            # its tuple form beside the richer window row.
            c.shortfall_windows.append(
                (c.window_start, c.window_ordered, c.window_share))
            row = {"window_start": int(c.window_start),
                   "day": int(day),
                   "ordered": float(c.window_ordered),
                   "share": float(c.window_share),
                   "required": float(required),
                   "fee": 0.0, "paid": 0.0, "unpaid": 0.0}
            c.window_rows.append(row)
        if c.window_share <= 0.0:
            return
        if c.window_ordered < required:
            missing = required - c.window_ordered
            fee = CONTRACT_SHORTFALL_FEE_RATE * missing * c.price
            buyer = reg.companies.get(c.buyer_id) if reg else None
            seller = reg.companies.get(c.seller_id) if reg else None
            if _off:
                self._penalty(buyer, seller, fee, "shortfall_fee",
                              contract_id=c.contract_id, good=c.good,
                              town=c.town)
                c.shortfall_fees_paid += fee
                c.shortfall_windows.append(
                    (c.window_start, c.window_ordered, c.window_share))
                return
            # Funded ordered can produce the first real shortfall
            # fees the sim has seen if buyer cash binds. That's
            # correct economics arriving unmeasured: a firing is
            # a filed finding under the frozen trigger, never a
            # builder adjustment, and the floor covers it exactly
            # as it covers a breach fee.
            fee_row = self._penalty(
                buyer, seller, fee, "shortfall_fee",
                contract_id=c.contract_id, good=c.good, town=c.town,
                missed_qty=missing, contract_price=c.price, day=day)
            if fee_row is not None and row is not None:
                c.shortfall_fees_paid += fee_row["paid"]
                c.fees_unpaid_total += fee_row["unpaid"]
                row.update(fee=fee_row["fee_assessed"],
                           paid=fee_row["paid"],
                           unpaid=fee_row["unpaid"])

    def _expire_contract(self, c: Contract, day: int, reg) -> None:
        # Final shortfall window.
        if c.window_share > 0.0:
            self._check_shortfall(c, day, reg)
        # Renegotiation: re-base from trailing-30 history.
        key = (c.buyer_id, c.seller_id, c.good, c.town)
        hist = self.pair_history.get(key, deque())
        recent = [d for d in hist if d.day > day - WINDOW_DAYS]
        mean_fulfilled = (sum(d.fulfilled for d in recent) / WINDOW_DAYS
                          if recent else 0.0)
        town_good_hist = self.history.get((c.town, c.good), deque())
        prices = [h[4] for h in town_good_hist
                  if h[4] is not None and h[0] > day - WINDOW_DAYS]
        new_price = sum(prices) / len(prices) if prices else c.price
        new_volume = mean_fulfilled * CONTRACT_TERM_DAYS
        moved = (new_price - c.price) / c.price if c.price > 0 else 0.0
        buyer_declines = moved > CONTRACT_RENEGOTIATION_BAND
        seller_declines = moved < -CONTRACT_RENEGOTIATION_BAND
        if buyer_declines or seller_declines or new_volume <= 0.0:
            c.status = "declined" if (buyer_declines or seller_declines) \
                else "expired"
            c.released = c.outstanding
            c.outstanding = 0.0
            self.events.append(
                f"Day {day}: contract {c.contract_id} ends "
                f"({c.status}); price {c.price:.2f} -> {new_price:.2f}.")
            return
        # Renew in place: new term, re-based price and volume.
        c.renegotiations += 1
        c.start_day = day
        c.end_day = day + CONTRACT_TERM_DAYS
        c.price = new_price
        c.volume = new_volume
        c.daily_share = new_volume / CONTRACT_TERM_DAYS
        c.delivered = 0.0
        c.outstanding = new_volume
        c.breached = 0.0
        if not getattr(self, "_penalty_off", False):
            # The split resets with breached; renew-in-place
            # didn't do this before the split existed, and a stale
            # seller_missed would break the reconciliation on the
            # new term's first day.
            c.seller_missed = 0.0
            c.buyer_missed = 0.0
        c.released = 0.0
        c.breaches = 0
        c.window_start = day
        c.window_ordered = 0.0
        c.window_share = 0.0
        self.events.append(
            f"Day {day}: contract {c.contract_id} renegotiated: "
            f"price {new_price:.2f}, volume {new_volume:.1f}.")

    # -- one market day ---------------------------------------------------
    def _record_transfer_need(self, day: int, town: str, good: str,
                              buyer_key: str, demand: float,
                              stock: float, outstanding: float,
                              cap_rem: float, qty: float,
                              facility_shares) -> Dict[str, object]:
        """FT lane Q3: persist one transfer-needs row per (day,
        town, good, buyer_key). A second call for the same key
        aggregates (company items share a buyer_key across ops);
        need is qty + outstanding throughout, recomputed here."""
        key = (int(day), str(town), str(good), str(buyer_key))
        row = self._transfer_needs_index.get(key)
        if row is None:
            row = {"day": int(day), "town": str(town),
                   "good": str(good), "buyer_key": str(buyer_key),
                   "need": 0.0, "demand": 0.0, "stock": 0.0,
                   "outstanding": 0.0, "cap_rem": 0.0, "qty": 0.0,
                   "facility_shares": {}}
            self.transfer_needs.append(row)
            self._transfer_needs_index[key] = row
        row["qty"] = float(row["qty"]) + float(qty)
        row["demand"] = float(row["demand"]) + float(demand)
        row["stock"] = max(float(row["stock"]), float(stock))
        row["outstanding"] = max(float(row["outstanding"]),
                                float(outstanding))
        row["cap_rem"] = max(float(row["cap_rem"]), float(cap_rem))
        row["need"] = float(row["qty"]) + float(row["outstanding"])
        for _fid, _q in (facility_shares or {}).items():
            row["facility_shares"][str(_fid)] = (
                float(row["facility_shares"].get(str(_fid), 0.0))
                + float(_q))
        return row

    def _market_day(self, town: str, good: str, day: int, snap, reg) -> None:
        """One (town, good) market day.

        Order of business: (1) contract deliveries, (2) distributor
        buys the flow surplus above today's remaining demand (fix
        build: backlog does NOT block this buy -- see Phase 2),
        (3) spot allocation -- backlog lots oldest-first, then
        today's orders pro-rata, (4) distributor sells from stock
        to what is still unfilled, backlog lots first, (5) the rest
        becomes new backlog lots. Every fill is recorded against a
        demand item, so the four identities in validate() are exact
        by construction, not by fitting.
        """
        from world_sim.emergent_generation import NEEDS
        cw = self.cw
        ref = REF_PRICE[good]
        sellers = self._producers(town, good)
        seller_cap: Dict[str, float] = {}   # op entity_id -> capacity
        seller_ask: Dict[str, float] = {}
        seller_q: Dict[str, float] = {}
        seller_comp: Dict[str, object] = {}  # op entity_id -> Company
        _prod_opening = 0.0
        _prod_produced = 0.0
        _prod_loss = 0.0
        for op in sellers:
            q = self.quality.get(op.entity_id, QUALITY_START)
            # BA2 supply = stock, not flow: opening finished
            # stock + today's production credit. ba2_off =
            # parent capacity flow exact.
            if getattr(self, "_ba2_off", False):
                seller_cap[op.entity_id] = op.effective_capacity
            else:
                _cr = self._producer_credit_day(op, day, reg)
                if _cr is None:
                    seller_cap[op.entity_id] = (
                        op.effective_capacity)
                else:
                    _prod_opening += _cr[0]
                    _prod_produced += _cr[1]
                    _prod_loss += _cr[2]
                    seller_cap[op.entity_id] = _cr[3]
            seller_q[op.entity_id] = q
            seller_ask[op.entity_id] = ref * (0.9 + 0.2 * q)
            if reg is not None:
                seller_comp[op.entity_id] = reg.company_for_source(
                    op.entity_id)
        supply = sum(seller_cap.values())
        demand_final = cw.final_demand(town, good) if good in NEEDS else 0.0
        buyers_down = self._downstream_buyers(town, good)
        # TC14 seventh fix-first Q1(c) (register 4145-4160): the sixth
        # fix's skip below removes housing/furniture demand items, but
        # demand_interm was still computed from the FULL buyers_down
        # above it, so skipped demand inflated the clearing premium
        # for the other buyers. Exclude the skipped outputs here, so
        # demand matches the items that can actually fill.
        demand_interm = sum(d for op, d in buyers_down
                            if op.output not in ("housing_material", "furniture"))
        demand_interm_all = sum(d for _op, d in buyers_down)
        demand = demand_final + demand_interm
        unfilled = max(0.0, demand - supply)
        matched_vol = min(supply, demand)

        def _clear(dem: float):
            # Clearing price for a given demand: volume-weighted
            # matched asks + bid, halved. One shared helper for the
            # real clearing and the counterfactual below, so the two
            # cannot drift apart.
            _unfilled = max(0.0, dem - supply)
            _premium = min(_unfilled / dem, 1.0) if dem > 0 else 0.0
            _bid = ref * (1.0 + _premium)
            _matched = min(supply, dem)
            _ask: Optional[float] = None
            if _matched > 0:
                _order = sorted(seller_cap,
                                key=lambda e: seller_ask[e] / seller_q[e])
                _rem = _matched
                _ask_sum = 0.0
                _ask_vol = 0.0
                for _eid in _order:
                    _take = min(seller_cap[_eid], _rem)
                    _ask_sum += seller_ask[_eid] * _take
                    _ask_vol += _take
                    _rem -= _take
                    if _rem <= 0:
                        break
                _ask = _ask_sum / _ask_vol if _ask_vol > 0 else _bid
                _clearing = (_ask + _bid) / 2.0 if dem > 0 else _ask
            elif supply > 0:
                _ask = (sum(seller_ask[e] * seller_cap[e]
                            for e in seller_cap) / supply)
                _clearing = _ask
            elif dem > 0:
                _clearing = _bid
            else:
                _clearing = None
            return _premium, _bid, _clearing, _ask

        premium, bid, clearing, ask_mean = _clear(demand)
        # Lumber+metal warehouse lane: remember the latest clearing
        # per (town, good) so warehouse sales drawn this morning
        # settle at today's clearing, or the last known clearing
        # when the pair did not trade today (B4 lag 0/1).
        if clearing is not None:
            self._last_clearing[(town, good)] = clearing
        # Counterfactual: the clearing with skipped demand included
        # (the sixth-fix behaviour). Logged whenever it differs, so
        # the settling script can measure the exclusion's price effect
        # within-run (Q1(c) falsifier: metal clearing moves >5% on
        # exclusion).
        if demand_interm_all != demand_interm:
            _prem_all, _bid_all, _clear_all, _ask_all = _clear(
                demand_final + demand_interm_all)
            self._demand_interm_cf_log.append({
                "day": day, "town": town, "good": good,
                "demand": demand,
                "demand_all": demand_final + demand_interm_all,
                "premium": premium, "premium_all": _prem_all,
                "clearing": clearing, "clearing_all": _clear_all,
            })

        # Demand items, in fill priority order: backlog lots oldest
        # first, then today's orders (household, then downstream
        # companies in operation order). Each item: [buyer, qty,
        # vintage] with buyer "household" or a company entity_id.
        lots = self.backlog.setdefault((town, good), [])
        for lot in lots:
            lot.age += 1
        backlog_open = sum(lot.qty for lot in lots)
        # FT lane Q3: per-buyer outstanding at day open, for the
        # transfer-needs rows (need = today qty + outstanding).
        _backlog_by_buyer: Dict[str, float] = {}
        for _lot in lots:
            _backlog_by_buyer[str(_lot.buyer)] = (
                _backlog_by_buyer.get(str(_lot.buyer), 0.0)
                + float(_lot.qty))
        items: List[List[object]] = []
        for lot in lots:
            # TC1: the item keeps the lot's operation, so a later
            # fill of the lot credits the right operation's tool
            # stock. (getattr: pre-TC1 checkpoints lack op_id.)
            items.append([lot.buyer, lot.qty, "backlog",
                          getattr(lot, "op_id", "")])
        buyer_demand: Dict[str, float] = {}
        today_items_demand = 0.0
        demand_unmatched = 0.0
        if demand_final > 0:
            items.append(["household", demand_final, "today"])
            today_items_demand += demand_final
            # FT lane Q3: household row (qty refreshed after the
            # store branch reduces the item, below).
            self._record_transfer_need(
                day, town, good, "household", demand_final, 0.0,
                _backlog_by_buyer.get("household", 0.0), 0.0,
                demand_final, {})
        for op, d in buyers_down:
            # TC14 sixth fix-first Q1(a) (register 4129-4144): the
            # market double-charges housing/furniture ops for inputs
            # whose cost is already netted in their margin (no paying
            # buyer exists for their output) -- cash negative day 1,
            # bankrupt in 10-21d. Skipping the demand item removes the
            # fill, the _transfer, the pair-history and the contract.
            # Production needs no inputs, so no production quantity
            # changes.
            if op.output in ("housing_material", "furniture"):
                continue
            comp = reg.company_for_source(op.entity_id) if reg else None
            if comp is None:
                # No cash account: demand exists but no buyer item
                # can carry it. Tracked, never silently dropped.
                demand_unmatched += d
                continue
            items.append([comp.entity_id, d, "today"])
            today_items_demand += d
            # FT lane Q3: company row.
            self._record_transfer_need(
                day, town, good, comp.entity_id, d, 0.0,
                _backlog_by_buyer.get(comp.entity_id, 0.0), 0.0,
                d, {})
            buyer_demand[comp.entity_id] = buyer_demand.get(
                comp.entity_id, 0.0) + d
        # Tools warehouse lane (re-parenting panel #2, register
        # 4489-4496, Q1(b)): the town's tools need becomes ordinary
        # "today" demand items for good == "tools" only, post-fix
        # -- but the BUYER is the town's WAREHOUSE, not the country
        # pool and not the operation's company. The routing needs
        # seller companies, so it runs only when a registry is
        # attached (reg is None in a standalone market, where no
        # company exists to sell). The warehouse buys the town's
        # FULL remaining tools need (sites' remaining requirement
        # + operations' tool deficits net of per-op outstanding
        # backlog + building premises' remaining need), net of the
        # town's warehouse stock and of the warehouses' outstanding
        # backlog, apportioned across the town's facilities by
        # remaining capacity. The fill credits the NAMED warehouse
        # inline at fill time (credit-at-fill, capped at remaining
        # capacity). Who pays whom: the warehouse owner Company
        # pays the tools producer at clearing via spot _transfer
        # when stocking (seller receives clearing - tax); the
        # drawing site/op's sponsor pays the warehouse owner
        # Company clearing + 0.25 fee via _settle_warehouse_sales
        # (payer_kind "company" or "government"); the op pays
        # nothing and its company cash is untouched. The
        # operation's deficit is replenished by a warehouse DRAW
        # at wear time (construction.py step), NOT by a market
        # demand item -- the op-deficit item is DELETED with the
        # pool path below, and the site-need pool buy with it.
        # Making the company pay was tried and REVERTED
        # 2026-11-13: companies start near zero cash, the tool
        # purchases drove them insolvent (mass "bankruptcy:
        # company insolvent" closures), the primary sector died
        # input-starved, metal hit 0.0, and every site froze by
        # day 75 on the canonical run (ops 52, farms 0, food
        # produced 0.0 at day 360). A company-pays incidence is a
        # follow-up lane, gated on a working company-cash economy.
        if (good in ("tools", "lumber", "metal", "housing_material", "food") and not getattr(
                self, "_tc1_pre_fix_control", False)
                and reg is not None):
            # One pass over the backlog lots for this (town,
            # good): per-operation and per-buyer outstanding
            # totals. A per-operation scan here would be
            # O(operations x lots) a day on a backlog that grows
            # every day, which blows the D20 time ratio.
            _tc1_out_by_op = {}
            _tc1_out_by_buyer = {}
            for _lot in lots:
                if _lot.op_id:
                    _tc1_out_by_op[_lot.op_id] = (
                        _tc1_out_by_op.get(_lot.op_id, 0.0) + _lot.qty)
                _tc1_out_by_buyer[_lot.buyer] = (
                    _tc1_out_by_buyer.get(_lot.buyer, 0.0) + _lot.qty)
            # Tools warehouse lane (re-parenting panel #2, register
            # 4489-4496, Q1(b)): the op-deficit pool-buy item is
            # DELETED -- ops are replenished by warehouse draws at
            # wear time (construction.py step), and the warehouse
            # buys to cover the town's op deficits (branch below).
            # Tools warehouse lane (re-parenting panel #2, register
            # 4489-4496, Q1(b)): the site-need pool buy is DELETED
            # -- sites buy tools from the town's warehouses (branch
            # below); the country pool holds no tools.
            # Lumber+metal warehouse lane (P2 rules 6/10) +
            # tools warehouse lane (re-parenting panel #2 Q1(b)):
            # each warehouse in this town buys the town's need for
            # this good: the FULL remaining requirement
            # (materials_required minus materials_delivered over
            # the town's sites, plus building premises' remaining
            # need), net of the town's warehouse stock and of the
            # warehouses' outstanding backlog, apportioned across
            # the town's facilities by remaining capacity (a full
            # warehouse buys nothing). For tools the site term is
            # tools_required minus tools_delivered, PLUS the town's
            # operations' tool deficits (tool_required minus
            # tool_stock, net of each op's outstanding backlog as
            # the deleted op-deficit item did), PLUS building
            # premises' remaining need (_premises_need, live value).
            # Buyer key "warehouse:<town>:<facility entity_id>".
            # The 4th item element is "" (no operation): the fill
            # credits the NAMED warehouse inline at fill time
            # (fix-1 credit-at-fill, capped at remaining capacity).
            # The country pool buys NOTHING for
            # lumber/metal/tools (P2 rule 1). Capacity is the stock
            # bound, not D.
            # FT lane R5: "food" OUT of the warehouse-buy tuple:
            # a warehouse food fill pays cash for food the fill
            # never credits (chain-build Q3 no-credit guard), a
            # live cash-burn. Store food demand is served by the
            # store branch below, not the warehouse branch.
            if good in ("lumber", "metal", "tools", "housing_material"):
                town_facilities = self.cw.facilities_in_town(
                    town, good)
                town_need_w = 0.0
                for site in self.cw.sites.values():
                    if site.town != town or not site.duration:
                        continue
                    if good == "tools":
                        town_need_w += max(0.0, site.tools_required
                            - getattr(site, "tools_delivered", 0.0))
                    else:
                        town_need_w += max(0.0, site.materials_required.get(
                            good, 0.0)
                            - site.materials_delivered.get(good, 0.0))
                if good == "tools":
                    # Op deficits, net of per-op outstanding
                    # backlog (the deleted op-deficit item's
                    # netting): a deficit already carried as
                    # backlog is not demanded twice. On the build
                    # tree no op-id lots exist (warehouse items
                    # carry op_id ""), so the netting is 0 and
                    # the term is the plain deficit; the lookup
                    # stays so the formula is exact if op-id lots
                    # ever exist again.
                    for op in self.cw.operations.values():
                        if op.town != town or op.tool_required <= 0:
                            continue
                        if op.tool_stock >= op.tool_required:
                            continue
                        _op_deficit = (op.tool_required
                                       - op.tool_stock)
                        _op_out = _tc1_out_by_op.get(
                            op.entity_id, 0.0)
                        town_need_w += max(0.0,
                                           _op_deficit - _op_out)
                town_need_w += self._premises_need(town, good)
                # Grid A (6258/6233): maintenance pipeline need
                # (tools/metal) into warehouse demand, net of
                # stock+backlog by the buy formula below.
                town_need_w += self.cw._grid_maintenance_need(
                    town, good)
                total_stock_w = sum(
                    float(f.stock.get(good, 0.0))
                    for f in town_facilities)
                total_out_w = sum(
                    _tc1_out_by_buyer.get(
                        f"warehouse:{town}:{f.entity_id}", 0.0)
                    for f in town_facilities)
                buy_need_w = max(0.0, town_need_w - total_stock_w
                                 - total_out_w)
                total_cap_rem_w = sum(
                    self.cw.warehouse_capacity_remaining(f, good)
                    for f in town_facilities)
                for fac in town_facilities:
                    if buy_need_w <= 0 or total_cap_rem_w <= 0:
                        break
                    cap_rem_w = self.cw.warehouse_capacity_remaining(
                        fac, good)
                    wqty = buy_need_w * cap_rem_w / total_cap_rem_w
                    if wqty > 0:
                        wkey = f"warehouse:{town}:{fac.entity_id}"
                        items.append([wkey, wqty, "today", ""])
                        today_items_demand += wqty
                        # FT lane Q3: warehouse row.
                        self._record_transfer_need(
                            day, town, good, wkey, town_need_w,
                            total_stock_w,
                            _tc1_out_by_buyer.get(wkey, 0.0),
                            cap_rem_w, wqty, {fac.entity_id: wqty})
                        buyer_demand[wkey] = buyer_demand.get(
                            wkey, 0.0) + wqty

        # Food chain lane: the town's stores buy the household
        # food demand (demand_final), net of the town's store
        # stock and of the stores' outstanding backlog,
        # apportioned across the town's store facilities by
        # remaining capacity. Buyer key
        # "store:<town>:<facility entity_id>". The household
        # item appended above is reduced by the store-bought
        # qty so the same demand is never carried twice; when
        # the stores cover it fully the household item reaches
        # 0 and Phase 4 sells distributor stock to the store,
        # not the household.
        if good == "food" and reg is not None:
            # Successor S1 kind-filter: facilities_in_town now
            # excludes store shelves, so the store branch
            # reads store facilities directly (same set).
            from world_sim.construction import facility_can_hold
            _store_facs = sorted(
                (f for f in self.cw.facilities.values()
                 if f.town == town and f.kind == "store"
                 and f.status == "operating"
                 and facility_can_hold(
                     f, good, ba1_off=bool(getattr(
                         self.cw, "_ba1_off_flag", False)))),
                key=lambda f: f.entity_id)
            _store_stock = sum(float(f.stock.get(good, 0.0))
                               for f in _store_facs)
            _store_out = sum(
                float(_lot.qty) for _lot in lots
                if any(_lot.buyer == f"store:{town}:{f.entity_id}"
                       for f in _store_facs))
            _store_need = max(0.0, demand_final - _store_stock - _store_out)
            _store_cap = sum(self.cw.warehouse_capacity_remaining(f, good)
                             for f in _store_facs)
            for _fac in _store_facs:
                if _store_need <= 0 or _store_cap <= 0:
                    break
                _cap_rem = self.cw.warehouse_capacity_remaining(_fac, good)
                _sqty = _store_need * _cap_rem / _store_cap
                if _sqty > 0:
                    _skey = f"store:{town}:{_fac.entity_id}"
                    items.append([_skey, _sqty, "today", ""])
                    today_items_demand += _sqty
                    # FT lane Q3: store row.
                    _s_out = sum(float(_lot.qty) for _lot in lots
                               if str(_lot.buyer) == _skey)
                    self._record_transfer_need(
                        day, town, good, _skey, _store_need,
                        _store_stock, _s_out, _cap_rem, _sqty,
                        {_fac.entity_id: _sqty})
                    buyer_demand[_skey] = buyer_demand.get(_skey, 0.0) + _sqty
                    for _it in items:
                        if _it[0] == "household" and _it[2] == "today":
                            _cut = min(float(_it[1]), _sqty)
                            _it[1] = float(_it[1]) - _cut
                            today_items_demand -= _cut
                            break
        
        # Successor S2 retail (register 6138, form (a)): the
        # store sells opening shelf stock to the town's
        # households at item-build time, before the phases, and
        # the funded qty cuts the household today item by
        # exactly that qty (food shape above). Wholesale
        # refills the shelf later the same day, so the
        # shelf-to-household lag is one day, filed. Backlog
        # lots are untouched.
        if good in SUCCESSOR_GOODS and reg is not None:
            today_items_demand -= self._successor_retail(
                town, good, day, items, reg)

        # FT lane Q3: the household row's qty is final only after
        # the store branch reduced the household item (above);
        # refresh it to the item's final qty. Snapshot the items
        # for reader (b); step reader (c) on the pre-fill live
        # values (backlog + facilities still at day open).
        for _it in items:
            if _it[0] == "household" and _it[2] == "today":
                _hrow = self._transfer_needs_index.get(
                    (day, town, good, "household"))
                if _hrow is not None:
                    _hrow["qty"] = float(_it[1])
                    _hrow["need"] = (float(_it[1])
                                   + float(_hrow["outstanding"]))
                break
        self._transfer_needs_items_snap[(day, town, good)] = [
            (str(_it[0]), float(_it[1]), str(_it[2]))
            for _it in items]
        self.transfer_needs_reader.step(
            day, town, good, items, demand_final, self)
        dist = self._distributor_for(town, good)
        dist_comp = (reg.companies.get(dist.company_id)
                     if (reg is not None and dist is not None) else None)
        if dist is not None:
            # BA1: migrate legacy once + reconcile external
            # mirror moves through the facility exactly once
            # before any phase reads stock.
            self._dist_reconcile(dist)
        stock_open = dist.stock if dist is not None else 0.0
        # Successor S1 site-priority residual: warehouse stock
        # at market-day open, after the morning site/premises
        # draws. Today's warehouse replenishment (Phase 3) is
        # reserved for sites; the distributor buys only this
        # residual, later the same day.
        _s1_residual = {}
        if good in SUCCESSOR_GOODS:
            _s1_residual = {
                f.entity_id: float(f.stock.get(good, 0.0))
                for f in self.cw.facilities.values()
                if f.town == town and f.kind == "warehouse"
                and f.status == "operating"}
        seller_remaining = dict(seller_cap)
        # TC14 redesign Q1 (register 4184-4200): in-market-day
        # live-surplus formation -- buy at formation. The step-5
        # scan reads the surplus only after the buy window closed,
        # so a distributor formed there first buys on D+1, after
        # the surplus flow has vanished (unsold flow is not stock:
        # it is recorded in the MarketDayRecord only). Form HERE,
        # inside _market_day, when the niche (cond1) and a live
        # producer (cond3) exist AND today's live flow is surplus
        # AND a clearing price exists: Phase 2 then buys on the
        # formation day itself (Phase 1 deliveries preserve or
        # increase the surplus, so the gate still holds at Phase
        # 2). The full scan (arbitrage / intermediation) still
        # runs at step 5; this hook fires the live-surplus path
        # only, and only when no distributor exists for this
        # (town, good) yet. The scan record is appended when
        # formation is attempted (formed False on a sponsor /
        # staff wait), mirroring the step-5 precedent; step 5
        # then appends its own record for the same day, since the
        # distributor still does not exist.
        if (reg is not None and dist is None
                and (good not in SUCCESSOR_GOODS
                     or getattr(self, "_successor_off", False))
                and clearing is not None and clearing > 0):
            _hist = self.history.get((town, good), deque())
            if len(_hist) >= WINDOW_DAYS:
                _today_remaining = sum(float(it[1]) for it in items
                                       if it[2] == "today")
                _supply_remaining = sum(seller_remaining.values())
                _live_surplus = _supply_remaining - _today_remaining
                if _live_surplus > 0.0:
                    # Today's history tuple, built from the same
                    # live locals _market_day appends at its end
                    # (:2387) -- the step-5 scan evaluates cond1/
                    # cond3 on the window INCLUDING today, so the
                    # hook must too: on the window ending yesterday
                    # cond1 flips a day late and step 5 pre-empts
                    # the hook (smoke75: live-surplus formed days
                    # 69/73 via step 5, bought 0.0). The synthetic
                    # tuple is identical in construction to the
                    # appended one, so the predicate matches step 5
                    # exactly; the record's today_surplus is the
                    # tuple balance (supply - demand), as at step 5.
                    _today_tuple = (
                        day, supply - demand,
                        max(0.0, demand - supply), demand, clearing,
                        supply < demand, supply > demand, backlog_open)
                    _scan = self._niche_scan_record(
                        town, good, day,
                        list(_hist) + [_today_tuple],
                        supply - demand, reg,
                        live_flow_surplus=_live_surplus)
                    if _scan["live_surplus"]:
                        _formed = (
                            self._record_pending_wait(_scan)
                            if self._formation_pending(town, good)
                            else self._form_distributor(
                                town, good, day, reg, _scan))
                        _scan["formed"] = _formed
                        self.niche_scans.append(_scan)
                        dist = self._distributor_for(town, good)
                        dist_comp = (reg.companies.get(dist.company_id)
                                     if (reg is not None
                                         and dist is not None) else None)
                        stock_open = (dist.stock
                                      if dist is not None else 0.0)
        pair_fulfilled: Dict[Tuple[str, str], float] = {}
        pair_ordered: Dict[Tuple[str, str], float] = {}
        flow_to_buyers = 0.0
        flow_cap_remaining: Optional[float] = None
        flow_to_distributor = 0.0
        flow_to_distributor_contract = 0.0
        flow_to_pool = 0.0
        sold_from_stock = 0.0
        sold_stock_to_backlog = 0.0
        sold_stock_to_today = 0.0
        shadow = 0.0
        # TC1 tool-chain accumulators for this (town, good) day.
        # op fills: tools credited to operations (spot, contract,
        # stock sales); pool buys: tools credited to the country
        # pool (need item + surplus mop-up); producer cash:
        # seller-received over producer sales only.
        # warehouse buys: tools credited to the town warehouses.
        tc1_op_fills = 0.0
        tc1_pool_bought = 0.0
        tc1_warehouse_bought = 0.0
        tc1_pool_surplus_bought = 0.0
        tc1_producer_cash = 0.0
        # :19942 spot settlement accumulators for this day record.
        spot_settled_qty = 0.0
        spot_settled_cash = 0.0
        spot_settled_tax = 0.0
        spot_seller_received = 0.0
        spot_unpaid_qty = 0.0

        def company_of_op(op_id: str):
            return seller_comp.get(op_id)

        def fill_from_sellers(buyer_key: str, qty: float,
                              vintage: str, op_id: str = "") -> float:
            """Fill `qty` of one demand item from flow sellers, in
            ask/quality order. Returns the filled amount. TC1:
            `op_id` names the operation a tools fill belongs to
            ("" for non-operation items); its fill is recorded
            for the deferred tool-stock credit."""
            nonlocal flow_to_buyers, flow_cap_remaining
            nonlocal spot_settled_qty, spot_settled_cash
            nonlocal spot_settled_tax, spot_seller_received
            nonlocal spot_unpaid_qty
            nonlocal tc1_op_fills, tc1_pool_bought, tc1_producer_cash
            nonlocal tc1_warehouse_bought
            # FT lane Q3 reader (a): a "today" warehouse/store
            # fill reads the persisted transfer_needs row's qty
            # as the cap (the row governs; a fill must never
            # exceed the persisted need). A missing row or an
            # over-cap qty is recorded, never silently defaulted.
            if (vintage == "today"
                    and buyer_key.startswith(("warehouse:", "store:"))):
                _tn_row = self._transfer_needs_index.get(
                    (day, town, good, buyer_key))
                if _tn_row is None:
                    self.transfer_needs_missing.append({
                        "day": day, "town": town, "good": good,
                        "buyer_key": buyer_key,
                        "qty": float(qty)})
                elif float(qty) > float(_tn_row["qty"]) + 1e-9:
                    self.transfer_needs_mismatches.append({
                        "day": day, "town": town, "good": good,
                        "buyer_key": buyer_key,
                        "row_qty": float(_tn_row["qty"]),
                        "item_qty": float(qty)})
                    qty = float(_tn_row["qty"])
            filled = 0.0
            # Lumber+metal warehouse lane: a warehouse fill
            # allocates PRO-RATA over seller_remaining (not
            # cheapest-first), so every seller with stock sells
            # some (B3 universality). Shares sum exactly to min(qty,
            # affordable, total remaining); the last seller (sorted
            # order) absorbs float rounding. Other buyers keep
            # ask/quality order.
            _pr_shares = None
            _pr_order = sorted(seller_remaining,
                               key=lambda e: seller_ask[e] / seller_q[e])
            # The warehouse buyer fills PRO-RATA (B3 universality),
            # capped by its company cash AND by the facility's
            # remaining capacity (P2 rule 5). Tools warehouse lane:
            # tools joins the pro-rata fill -- B3 universality for
            # tools (every Corshire tools seller sells >= 1 unit)
            # rests on it exactly as lumber/metal does.
            if (good in ("lumber", "metal", "tools", "housing_material", "food")
                    and not getattr(self, "_tc1_pre_fix_control", False)
                    and buyer_key.startswith(("warehouse:", "store:"))):
                _total_rem = sum(v for v in seller_remaining.values()
                                 if v > 0)
                _want = 0.0
                _wb_cash = 0.0
                _wb_cash_over_clearing = 0.0
                _wb_cap_rem = 0.0
                if _total_rem > 0:
                    _want = min(qty, _total_rem)
                    _wb = self._tc1_warehouse_buyer(buyer_key)
                    if _wb is not None:
                        _wb_cash = float(_wb.cash)
                        _wb_cap_rem = (
                            self.cw.warehouse_capacity_remaining(
                                _wb.facility, good))
                    if (clearing is not None and clearing > 0
                            and _wb is not None):
                        _wb_cash_over_clearing = max(
                            0.0, _wb_cash / clearing)
                        _want = min(_want, _wb_cash_over_clearing)
                        _want = min(_want, _wb_cap_rem)
                    self.warehouse_buy_diagnostics.append({
                        "day": day, "town": town, "buyer_key": buyer_key,
                        "want_item_qty": float(qty),
                        "want_capped": float(_want),
                        "owner_cash": _wb_cash,
                        "clearing": (float(clearing)
                                     if clearing is not None else None),
                        "cash_over_clearing": _wb_cash_over_clearing,
                        "seller_total_rem": float(_total_rem),
                        "capacity_remaining": _wb_cap_rem})
                    _pr_order = sorted(seller_remaining)
                    _pr_shares = {}
                    _acc = 0.0
                    _eids = [e for e in _pr_order
                             if seller_remaining.get(e, 0.0) > 0]
                    for _i, _e in enumerate(_eids):
                        if _i == len(_eids) - 1:
                            _pr_shares[_e] = _want - _acc
                        else:
                            _pr_shares[_e] = (
                                _want * seller_remaining[_e] / _total_rem)
                            _acc += _pr_shares[_e]
            for eid in _pr_order:
                if qty <= 0:
                    break
                avail = seller_remaining.get(eid, 0.0)
                if avail <= 0:
                    continue
                take = min(avail, qty)
                if _pr_shares is not None:
                    take = min(take, _pr_shares.get(eid, 0.0))
                if flow_cap_remaining is not None:
                    take = min(take, flow_cap_remaining)
                    flow_cap_remaining -= take
                    if take <= 0:
                        break
                # R3 affordability floor: cap every non-household
                # fill by the buyer's cash / clearing (the TC1 pool
                # pattern, generalized to all buyers and goods).
                # The remainder stays unfilled, never overdrawn.
                # Government buyers are exempt (deficit treasuries);
                # household fills are shadow and never settle.
                if (buyer_key != "household"
                        and clearing is not None and clearing > 0
                        and not getattr(self, "_tc1_pre_fix_control", False)):
                    _cap_buyer = (reg.companies.get(buyer_key)
                                  if reg is not None else None)
                    if _cap_buyer is None:
                        _cap_buyer = self._tc1_buyer_for(buyer_key)
                    if (_cap_buyer is not None
                            and not isinstance(_cap_buyer, _GovernmentBuyer)):
                        take = min(take, max(
                            0.0, float(_cap_buyer.cash) / clearing))
                # Lumber+metal fix-1 (credit-at-fill, re-rule Q4):
                # a warehouse fill never exceeds the facility's
                # remaining capacity at fill time, so fills ==
                # credited and no deferred-credit race can short
                # the stock. Guarded by the same pre-fix-control
                # flag as the affordability cap, so control runs
                # stay bit-identical.
                if (good in ("lumber", "metal", "tools", "housing_material", "food")
                        and buyer_key.startswith(("warehouse:", "store:"))
                        and not getattr(
                            self, "_tc1_pre_fix_control", False)):
                    _wb_room = self._tc1_warehouse_buyer(buyer_key)
                    if _wb_room is not None:
                        take = min(
                            take,
                            self.cw.warehouse_capacity_remaining(
                                _wb_room.facility, good))
                if take <= 0 and not getattr(
                        self, "_tc1_pre_fix_control", False):
                    break
                seller_remaining[eid] = avail - take
                # BA2 Phase3 spot debit (incl warehouse/store
                # pro-rata fills; household shadow qty debits
                # stock, amount shadow-named on the row).
                self._producer_debit(
                    eid, town, good, take, clearing or 0.0,
                    buyer_key, "spot_fill",
                    reason="household_shadow"
                    if buyer_key == "household" else "")
                flow_to_buyers += take
                filled += take
                qty -= take
                # TC1: record the fill for the deferred credit.
                # An operation fill credits the operation's tool
                # stock; a pool fill credits the country pool.
                if good in ("tools", "lumber", "metal", "housing_material", "food") and not getattr(
                        self, "_tc1_pre_fix_control", False):
                    if op_id:
                        tc1_op_fills += take
                        self._tc1_op_fills_pending[op_id] = (
                            self._tc1_op_fills_pending.get(op_id, 0.0)
                            + take)
                    elif buyer_key.startswith("warehouse:"):
                        # Fix-1 credit-at-fill: the fill credits
                        # the NAMED warehouse NOW, never the country
                        # pool, never deferred. The take was capped
                        # at remaining capacity above, so credited
                        # == filled; the gap record stays as the
                        # detector and must never fire.
                        tc1_warehouse_bought += take
                        _wb_fill = self._tc1_warehouse_buyer(buyer_key)
                        # Chain-build Q3: no facility credit for food
                        # (the food layer's conversion already lands
                        # the production on the shelf; a flow-seller
                        # credit here is unbacked by the town master).
                        if _wb_fill is not None and good != "food":
                            _room_now = (
                                self.cw.warehouse_capacity_remaining(
                                    _wb_fill.facility, good))
                            _credit_now = min(take, _room_now)
                            if _credit_now > 0:
                                _wb_fill.facility.stock[good] = (
                                    _wb_fill.facility.stock.get(good, 0.0)
                                    + _credit_now)
                                _wb_fill.facility.bought[good] = (
                                    _wb_fill.facility.bought.get(good, 0.0)
                                    + _credit_now)
                            if _credit_now < take - 1e-9:
                                self.warehouse_credit_gaps.append({
                                    "day": day,
                                    "facility_id":
                                        _wb_fill.facility.entity_id,
                                    "town": _wb_fill.facility.town,
                                    "good": good,
                                    "pending": take,
                                    "credited": _credit_now,
                                    "shortfall": take - _credit_now})
                    elif buyer_key.startswith("store:"):
                        # Chain-build Q3: NO facility credit for a
                        # store fill of food. The food layer's
                        # conversion already lands the day's
                        # production on the shelf (holders.convert),
                        # so crediting the market fill as well lands
                        # the same units twice (Corshire day 232:
                        # take 0.007168 inside cap 3.36041, gap
                        # 0.007168). The fill still settles cash and
                        # counts in flow_to_buyers; only the stock
                        # credit is removed.
                        tc1_warehouse_bought += take
                        _sb_fill = self._tc1_store_buyer(buyer_key)
                        if _sb_fill is not None and good != "food":
                            _room_now = (
                                self.cw.warehouse_capacity_remaining(
                                    _sb_fill.facility, good))
                            _credit_now = min(take, _room_now)
                            if _credit_now > 0:
                                _sb_fill.facility.stock[good] = (
                                    _sb_fill.facility.stock.get(good, 0.0)
                                    + _credit_now)
                                _sb_fill.facility.bought[good] = (
                                    _sb_fill.facility.bought.get(good, 0.0)
                                    + _credit_now)
                            if _credit_now < take - 1e-9:
                                self.warehouse_credit_gaps.append({
                                    "day": day,
                                    "facility_id":
                                        _sb_fill.facility.entity_id,
                                    "town": _sb_fill.facility.town,
                                    "good": good,
                                    "pending": take,
                                    "credited": _credit_now,
                                    "shortfall": take - _credit_now})
                sc = company_of_op(eid)
                if sc is not None:
                    key = (buyer_key, sc.entity_id)
                    pair_fulfilled[key] = pair_fulfilled.get(key, 0.0) + take
                if buyer_key == "household":
                    self._money_publish(
                        day, town, good, "spot",
                        sc.entity_id if sc is not None else "",
                        eid, take, clearing)
                # :19942: settle a company-buyer spot fill at the
                # clearing price through _transfer (kind
                # "spot_sale"). Household fills stay shadow: no
                # _transfer, no row, never unpaid. The settlement
                # uses the final capped `take`, so the :14894 food
                # cap and the settlement compose (the cap limits
                # the fill; the settlement prices what it allows).
                if buyer_key != "household":
                    buyer_comp = (reg.companies.get(buyer_key)
                                  if reg is not None else None)
                    if buyer_comp is None:
                        # TC1 / lumber+metal lane: the country pool
                        # and warehouses buy through adapters (no
                        # registry entry).
                        buyer_comp = self._tc1_buyer_for(buyer_key)
                    if (clearing is not None
                            and not self._spot_settle_off
                            and buyer_comp is not None
                            and sc is not None):
                        amount = take * clearing
                        paid, tax = self._transfer(buyer_comp, sc, amount,
                                                   town, "spot_sale")
                        spot_settled_qty += take
                        spot_settled_cash += paid
                        spot_settled_tax += tax
                        spot_seller_received += paid - tax
                        if good == "tools":
                            # Producer sale: the seller is a
                            # producing operation, paid on the settled
                            # amount (gross minus tax).
                            tc1_producer_cash += paid - tax
                        self.spot_sold_by_op[(day, eid)] = (
                            self.spot_sold_by_op.get((day, eid), 0.0)
                            + take)
                        self.spot_settlements.append({
                            "day": day, "town": town, "good": good,
                            "buyer_id": buyer_key,
                            "seller_id": sc.entity_id,
                            "seller_op_id": eid, "vintage": vintage,
                            "qty": take, "clearing_price": clearing,
                            "amount_paid": paid, "tax": tax,
                            "seller_received": paid - tax})
                        # Lumber+metal lane: warehouse buy spend,
                        # for the floor-funding cap
                        # (CFacility.trade_bought_amount). Only the
                        # settled branch, only lumber/metal, only
                        # the warehouse-buyer adapter (which carries
                        # .facility).
                        if good in ("lumber", "metal", "tools", "housing_material", "food") and isinstance(
                                buyer_key, str) and buyer_key.startswith(
                                ("warehouse:", "store:")):
                            _fac = getattr(buyer_comp, "facility", None)
                            if _fac is not None:
                                _fac.trade_bought_amount += paid
                        # FT fix (b): publish the store's Phase 3
                        # spot purchase at clearing. The store
                        # bought this food for the town's
                        # households; the pool reimburses the store
                        # via pool_to_store. Food + store: only
                        # (the warehouse-buy tuple excludes food).
                        # The published amount is the ACTUAL PAID
                        # amount -- the same value
                        # trade_bought_amount books -- so the
                        # published total == trade_bought_amount
                        # per store facility.
                        if (good == "food"
                                and isinstance(buyer_key, str)
                                and buyer_key.startswith("store:")):
                            _pfac = getattr(buyer_comp, "facility", None)
                            if _pfac is not None:
                                _c2key = (town, str(_pfac.entity_id))
                                self.household_store_purchases[_c2key] = (
                                    self.household_store_purchases.get(
                                        _c2key, 0.0) + float(paid))
                                self.household_store_purchases_by_town[town] = (
                                    self.household_store_purchases_by_town.get(
                                        town, 0.0) + float(paid))
                    else:
                        # No settlement possible: pre-fix control,
                        # a None clearing price, or a missing buyer
                        # / seller company. Counted unpaid so
                        # validate() fails loud, never silent.
                        spot_unpaid_qty += take
                        self.spot_settlements.append({
                            "day": day, "town": town, "good": good,
                            "buyer_id": buyer_key,
                            "seller_id": (sc.entity_id
                                         if sc is not None else ""),
                            "seller_op_id": eid, "vintage": vintage,
                            "qty": take, "clearing_price": clearing,
                            "amount_paid": 0.0, "tax": 0.0,
                            "seller_received": 0.0})
            return filled

        # --- Phase 1: contract deliveries. ---
        live_contracts = [c for c in self.contracts.values()
                          if c.status == "live" and c.town == town
                          and c.good == good and c.start_day <= day]
        for c in live_contracts:
            buyer_comp = reg.companies.get(c.buyer_id) if reg else None
            seller_comp_obj = reg.companies.get(c.seller_id) if reg else None
            # Seller source: an operation (flow) or a distributor
            # (stock). A distributor seller has no flow capacity.
            seller_dist = None
            for d in self.distributors.values():
                if d.company_id == c.seller_id and d.status == "operating":
                    seller_dist = d
                    break
            buyer_is_dist = (dist is not None
                             and c.buyer_id == dist.company_id)
            # Successor S1: no contract leg for the wholesale
            # goods (contracts bind the retail lane); a legacy
            # contract touching one settles nothing here.
            if getattr(c, "successor", False):
                continue  # successor terms settle in _successor_links
            if not getattr(self, "_penalty_off", False) and (
                    buyer_comp is None or seller_comp_obj is None
                    or getattr(buyer_comp, "status", "") == "closed"
                    or getattr(seller_comp_obj, "status", "") == "closed"):
                # Defensive death guard: an intra-day closure by a
                # route maintenance and _close_distributor missed
                # terminates and counts here, never skips silently.
                # Death only. Ineligibility gets no Phase 1 skip on
                # purpose -- a hand-built ineligible contract driven
                # straight at Phase 1 still settles, and the formed
                # count is what catches a formation leak.
                self._terminate_legacy(c, day, "death", "phase1")
                continue
            if buyer_comp is None or seller_comp_obj is None:
                continue
            if good in SUCCESSOR_GOODS and not getattr(
                    self, "_successor_off", False) and (
                    seller_dist is not None or buyer_is_dist):
                continue
            # Food chain lane: a store owner's demand items
            # are keyed "store:<town>:<facility>"; count them
            # as the buyer's own demand, so a store-owner
            # contract can order and deliver.
            _buyer_keys = {c.buyer_id}
            for _fac in self.cw.facilities.values():
                if (_fac.kind == "store" and _fac.town == town
                        and _fac.owner_id == c.buyer_id):
                    _buyer_keys.add(f"store:{town}:{_fac.entity_id}")
            if buyer_is_dist:
                assert dist is not None
                cap_room = max(0.0, dist.staff * DISTRIBUTOR_UNITS_PER_STAFF
                               - getattr(dist, "_handled_today", 0.0))
                # BA1 capacity binds: order derated to facility
                # room before any payment.
                order = min(c.daily_share, cap_room,
                            self._dist_room(dist))
            else:
                # Buyer's remaining demand today (across items).
                rem_dem = sum(float(it[1]) for it in items
                              if it[0] in _buyer_keys and it[2] == "today")
                order = min(c.daily_share, rem_dem)
            # Share accrual, verified and kept (6209-6212): every
            # day the contract is actually called here, order-0
            # demand-collapse days included, because demand
            # collapse accruing share is what take-or-pay means and
            # nobody has re-ruled the clause. Days it isn't reached
            # -- successor-goods skip above, dead or missing party,
            # not yet started -- accrue nothing.
            c.window_share += c.daily_share
            if order <= 0:
                continue
            if getattr(self, "_penalty_off", False):
                c.window_ordered += order
            _seller_missed = 0.0
            _buyer_missed = 0.0
            if seller_dist is not None:
                avail = seller_dist.stock
                delivered = min(order, avail)
                # R3 affordability floor: a contract delivery never
                # exceeds what the buyer can pay at the contract
                # price. The remainder does NOT stay outstanding,
                # whatever this comment used to say: it books as
                # breached below, split by cause, never unpaid cash.
                if (c.price is not None and c.price > 0
                        and buyer_comp is not None
                        and not getattr(self, "_tc1_pre_fix_control", False)):
                    delivered = min(
                        delivered,
                        max(0.0, float(buyer_comp.cash) / c.price))
                shortfall = order - delivered
                _seller_missed = order - min(order, avail)
                _buyer_missed = min(order, avail) - delivered
                if delivered > 0:
                    self._dist_debit(
                        seller_dist, delivered, c.price,
                        buyer_id=c.buyer_id, seller_id=c.seller_id,
                        link="contract_delivery")
                    seller_dist.sold_total += delivered
                    seller_dist.sold_value += delivered * c.price
                    seller_dist.handled_total += delivered
                    setattr(seller_dist, "_handled_today",
                            getattr(seller_dist, "_handled_today", 0.0)
                            + delivered)
                    paid, tax = self._transfer(
                        buyer_comp, seller_comp_obj,
                        delivered * c.price, town, "contract_delivery")
                    seller_dist.tax_withheld_on_sales += tax
                    seller_dist.cash_ledger += paid - tax
                    sold_from_stock += (order - shortfall)
                    sold_stock_to_today += (order - shortfall)
                    # Attribute to today's demand of the buyer.
                    for it in items:
                        if it[0] in _buyer_keys and it[2] == "today" \
                                and it[1] > 0:
                            cut = min(float(it[1]), delivered)
                            it[1] = float(it[1]) - cut
                            # TC1: a cut of an operation's tools
                            # item is a fill for that operation.
                            if (good in ("tools", "lumber", "metal", "housing_material")
                                    and len(it) > 3 and it[3]):
                                tc1_op_fills += cut
                                self._tc1_op_fills_pending[it[3]] = (
                                    self._tc1_op_fills_pending.get(
                                        it[3], 0.0) + cut)
                            delivered -= cut
                            if delivered <= 0:
                                break
                    c.delivered += (order - shortfall)
                    # Food chain lane: a contract delivery to a
                    # store owner credits the owner's store
                    # facilities in this town (capacity-capped,
                    # entity_id order), as the Phase 3/4
                    # credit-at-fill does for spot/stock sales.
                    if good == "food":
                        _deliv = (order - shortfall)
                        for _fac in sorted(
                                (f for f in self.cw.facilities.values()
                                 if f.kind == "store" and f.town == town
                                 and f.owner_id == c.buyer_id
                                 and f.status == "operating"),
                                key=lambda f: f.entity_id):
                            if _deliv <= 0:
                                break
                            _room = self.cw.warehouse_capacity_remaining(
                                _fac, good)
                            _cr = min(_deliv, _room)
                            if _cr > 0:
                                _fac.stock[good] = (
                                    _fac.stock.get(good, 0.0) + _cr)
                                _fac.bought[good] = (
                                    _fac.bought.get(good, 0.0) + _cr)
                            _deliv -= _cr
                    c.outstanding -= (order - shortfall)
                # Pair history counts the funded order: reliability
                # stops punishing a seller for a broke buyer.
                pair_ordered[(c.buyer_id, c.seller_id)] = \
                    pair_ordered.get((c.buyer_id, c.seller_id), 0.0) + (
                        order if getattr(self, "_penalty_off", False)
                        else (order - shortfall) + _seller_missed)
                pair_fulfilled[(c.buyer_id, c.seller_id)] = \
                    pair_fulfilled.get((c.buyer_id, c.seller_id), 0.0) \
                    + (order - shortfall)
            else:
                op_id = getattr(seller_comp_obj, "source_id", "")
                avail = seller_remaining.get(op_id, 0.0)
                delivered = min(order, avail)
                # R3 affordability floor: a contract delivery never
                # exceeds what the buyer can pay at the contract
                # price. The remainder does NOT stay outstanding,
                # whatever this comment used to say: it books as
                # breached below, split by cause, never unpaid cash.
                if (c.price is not None and c.price > 0
                        and buyer_comp is not None
                        and not getattr(self, "_tc1_pre_fix_control", False)):
                    delivered = min(
                        delivered,
                        max(0.0, float(buyer_comp.cash) / c.price))
                shortfall = order - delivered
                _seller_missed = order - min(order, avail)
                _buyer_missed = min(order, avail) - delivered
                if delivered > 0:
                    seller_remaining[op_id] = avail - delivered
                    # BA2 Phase1 contract debit, qty credited
                    # to buyer, at contract price.
                    self._producer_debit(
                        op_id, town, good, delivered, c.price,
                        c.buyer_id, "contract_delivery")
                    flow_to_buyers += delivered
                    paid, tax = self._transfer(
                        buyer_comp, seller_comp_obj,
                        delivered * c.price, town, "contract_delivery")
                    c.tax_on_deliveries += tax
                    c.delivered += delivered
                    c.outstanding -= delivered
                    # :23625: flow delivery is the producer's sale
                    # (paid in full by the buyer through _transfer).
                    # Record the qty BEFORE the cut loop below
                    # mutates `delivered`. Stock deliveries (the
                    # seller_dist branch above) are NOT recorded:
                    # the _transfer there pays the distributor, and
                    # the producer's margin was settled at the buy.
                    # Pre-fix control: no record, so the margin
                    # books in full to the op's company (old behaviour).
                    if not getattr(self, "_margin_netting_off", False):
                        self.contract_sold_by_op[(day, op_id)] = (
                            self.contract_sold_by_op.get((day, op_id), 0.0)
                            + delivered)
                        self.contract_settlements.append({
                            "day": day, "town": town, "good": good,
                            "buyer_id": c.buyer_id,
                            "seller_id": c.seller_id,
                            "seller_op_id": op_id, "qty": delivered,
                            "price": c.price,
                            "amount_paid": delivered * c.price,
                            "tax": tax,
                            "seller_received": delivered * c.price - tax})
                    if good == "tools":
                        # Producer sale: flow delivery from a
                        # producing operation, paid in full (gross
                        # minus tax). Read before the cut loop
                        # below mutates `delivered`.
                        tc1_producer_cash += delivered * c.price - tax
                    for it in items:
                        if it[0] == c.buyer_id and it[2] == "today" \
                                and it[1] > 0:
                            cut = min(float(it[1]), delivered)
                            it[1] = float(it[1]) - cut
                            # TC1: a cut of an operation's tools
                            # item is a fill for that operation.
                            if (good in ("tools", "lumber", "metal", "housing_material")
                                    and len(it) > 3 and it[3]):
                                tc1_op_fills += cut
                                self._tc1_op_fills_pending[it[3]] = (
                                    self._tc1_op_fills_pending.get(
                                        it[3], 0.0) + cut)
                            delivered -= cut
                            if delivered <= 0:
                                break
                    pair_fulfilled[(c.buyer_id, c.seller_id)] = \
                        pair_fulfilled.get((c.buyer_id, c.seller_id), 0.0) \
                        + (order - shortfall)
                    if buyer_is_dist:
                        assert dist is not None
                        self._dist_credit(
                            dist, order - shortfall, c.price,
                            buyer_id=dist.company_id,
                            seller_id=c.seller_id,
                            link="contract_delivery")
                        dist.bought_total += (order - shortfall)
                        dist.bought_value += (order - shortfall) * c.price
                        dist.cash_ledger -= (order - shortfall) * c.price
                        dist.handled_total += (order - shortfall)
                        setattr(dist, "_handled_today",
                                getattr(dist, "_handled_today", 0.0)
                                + (order - shortfall))
                        flow_to_distributor_contract += (order - shortfall)
                        flow_to_buyers -= (order - shortfall)
                pair_ordered[(c.buyer_id, c.seller_id)] = \
                    pair_ordered.get((c.buyer_id, c.seller_id), 0.0) + (
                        order if getattr(self, "_penalty_off", False)
                        else (order - shortfall) + _seller_missed)
            if not getattr(self, "_penalty_off", False):
                # Funded ordered. Counting unfunded units as ordered
                # meant a permanently broke buyer never faced the
                # window; seller misses still count for the buyer,
                # who showed up with money.
                c.window_ordered += (order - shortfall) + _seller_missed
            if shortfall > 0:
                if getattr(self, "_penalty_off", False):
                    fee = CONTRACT_BREACH_FEE_RATE * shortfall * c.price
                    self._penalty(seller_comp_obj, buyer_comp, fee, "breach_fee",
                                  contract_id=c.contract_id, good=c.good,
                                  town=c.town)
                    c.breach_fees_paid += fee
                    c.breached += shortfall
                    c.outstanding -= shortfall
                    c.breaches += 1
                else:
                    # Cause split (6209-6212). The buyer-cash cut used
                    # to fold into the seller's breach, so a broke
                    # buyer generated a seller fee, a breach count
                    # toward termination, and a reliability hit. It
                    # measured 0.0% only because food supply was zero
                    # first; after exclusion metal is the whole legacy
                    # system and buyer cash is the only cut that can
                    # bind. breached still takes both, so the
                    # four-term identity holds unchanged.
                    c.seller_missed += _seller_missed
                    c.buyer_missed += _buyer_missed
                    if _buyer_missed > 0:
                        _arrears = getattr(
                            self, "legacy_arrears_rows", None)
                        if _arrears is None:
                            _arrears = self.legacy_arrears_rows = []
                        # Arrears, never a breach fee and never a
                        # termination. No buyer fee is invented here;
                        # buyer-default termination is Step 3 FIRMS,
                        # and these rows are what make it measurable.
                        _arrears.append({
                            "day": int(day), "town": town,
                            "good": c.good, "leg": "legacy",
                            "contract_id": c.contract_id,
                            "buyer_id": c.buyer_id,
                            "seller_id": c.seller_id,
                            "qty": float(_buyer_missed),
                            "contract_price": float(c.price),
                            "value": float(_buyer_missed * c.price)})
                    if _seller_missed > 0:
                        fee = (CONTRACT_BREACH_FEE_RATE
                               * _seller_missed * c.price)
                        _row = self._penalty(
                            seller_comp_obj, buyer_comp, fee,
                            "breach_fee", contract_id=c.contract_id,
                            good=c.good, town=c.town,
                            missed_qty=_seller_missed,
                            contract_price=c.price, day=day)
                        if _row is not None:
                            c.breach_fees_paid += _row["paid"]
                            c.fees_unpaid_total += _row["unpaid"]
                        c.breaches += 1
                    c.breached += shortfall
                    c.outstanding -= shortfall
                if c.breaches >= CONTRACT_BREACHES_TO_TERMINATE:
                    c.status = "terminated"
                    c.released = c.outstanding
                    c.outstanding = 0.0
                    self.events.append(
                        f"Day {day}: contract {c.contract_id} terminated "
                        f"after {c.breaches} breaches.")

        # --- Phase 2: distributor buys the flow surplus above
        # today's remaining demand (fix build, owner decision).
        # Ordering: contract deliveries (Phase 1) claim first; then
        # the distributor may buy supply_remaining minus
        # today_remaining, EVEN WHILE BACKLOG REMAINS. Backlog keeps
        # priority for the units it claims -- in Phase 3, backlog
        # lots fill before today's orders from the remaining flow,
        # and in Phase 4 distributor stock sells to still-unfilled
        # items, backlog lots first. The distributor therefore
        # time-shifts units from surplus days to shortage days; it
        # does not remove them from the market. Why this is not
        # starvation: the buy is bounded to the surplus ABOVE
        # today's demand (today's buyers keep exactly their demand
        # in remaining flow), capped by staff handling capacity and
        # cash affordability, bought at the clearing price -- and
        # the bought stock is resold into the same backlog on
        # shortage days. The old rule (supply must beat backlog +
        # today) made buying impossible in a permanent-shortage
        # world, which is why formed distributors starved with zero
        # revenue; the new rule keeps backlog priority where it
        # bites (Phase 3/4 allocation order) instead of as a veto
        # on buying. ---
        today_remaining = sum(float(it[1]) for it in items
                              if it[2] == "today")
        supply_remaining = sum(seller_remaining.values())
        # Sale-backing lane: an intermediation-shortage food
        # distributor never uses the cash surplus buy on a
        # shortage day -- the surplus condition does not fire
        # there, and its buy path is the Phase 2-shortage branch
        # below (re-rule #3 Q2). On a surplus day the surplus buy
        # may still fire for it, capped by its cash like every
        # distributor; it pays producers cash and sells to
        # households for the handling fee only, so the affordable
        # cap is what bounds the drain.
        if (dist is not None and dist.status == "operating"
                and dist_comp is not None
                and (good not in SUCCESSOR_GOODS
                     or getattr(self, "_successor_off", False))
                and supply_remaining > today_remaining
                and clearing is not None and clearing > 0):
            surplus = supply_remaining - today_remaining
            cap_room = max(0.0, dist.staff * DISTRIBUTOR_UNITS_PER_STAFF
                           - getattr(dist, "_handled_today", 0.0))
            # R3: the +10000.0 overdraft allowance is RULED AN
            # ACCIDENT and removed (register 4617-4621); the cap is
            # the distributor's cash / clearing, same shape as the
            # pool cap. No generalized credit limit replaces it.
            affordable = max(0.0, dist_comp.cash / clearing)
            buy_target = min(surplus, cap_room, affordable,
                             self._dist_room(dist))
            if good == "food" and not _ba4_off_market(self):
                # BA4 remedy 6455 grid_d: Phase2 surplus food buy
                # capped at realizable physical stock (same cap
                # as Phase2-shortage), else buys exceed shelf
                # backing and food identity breaks by exactly
                # the unbacked qty. ba4_off = parent exact.
                buy_target = min(buy_target, max(
                    0.0, self._food_stock_cap(town)
                    - flow_to_distributor_contract))
            for eid in sorted(seller_remaining,
                              key=lambda e: seller_ask[e] / seller_q[e]):
                if buy_target <= 0:
                    break
                take = min(seller_remaining[eid], buy_target)
                if take <= 0:
                    continue
                sc = company_of_op(eid)
                paid, _tax = self._transfer(
                    dist_comp, sc, take * clearing,
                    town, "distributor_buy")
                # :23625: Phase 2 PAYS the producer (see the stale
                # premise correction in the brief S2.4) -- record the
                # buy per producing op for the margin netting.
                # Pre-fix control: no record, so the margin books
                # in full to the op's company (old behaviour).
                if sc is not None and not getattr(
                        self, "_margin_netting_off", False):
                    self.distributor_bought_by_op[(day, eid)] = (
                        self.distributor_bought_by_op.get((day, eid), 0.0)
                        + take)
                    self.distributor_settlements.append({
                        "day": day, "town": town, "good": good,
                        "buyer_id": dist.company_id,
                        "seller_id": sc.entity_id,
                        "seller_op_id": eid, "qty": take,
                        "clearing_price": clearing,
                        "amount_paid": paid,
                        "tax": _tax,
                        "seller_received": paid - _tax})
                if good == "tools" and sc is not None:
                    # Producer sale: the seller is a producing
                    # operation, paid on the settled amount
                    # (gross minus tax). When the seller has no
                    # company the transfer moves nothing, so
                    # nothing is counted.
                    tc1_producer_cash += paid - _tax
                self._dist_credit(
                    dist, take, clearing,
                    buyer_id=dist.company_id,
                    seller_id=sc.entity_id if sc is not None else "",
                    link="distributor_buy", amount=paid,
                    reason="" if sc is not None
                    else "seller_company_absent")
                dist.bought_total += take
                dist.bought_value += take * clearing
                dist.cash_ledger -= paid
                dist.handled_total += take
                setattr(dist, "_handled_today",
                        getattr(dist, "_handled_today", 0.0) + take)
                seller_remaining[eid] -= take
                # BA2 Phase2 distributor surplus debit, paired
                # qty-exact with the BA1 facility credit above.
                self._producer_debit(
                    eid, town, good, take, clearing,
                    dist.company_id, "distributor_buy")
                flow_to_distributor += take
                buy_target -= take
                if sc is not None:
                    key = (dist.company_id, sc.entity_id)
                    pair_fulfilled[key] = pair_fulfilled.get(key, 0.0) + take
                    pair_ordered[key] = pair_ordered.get(key, 0.0) + take

        # --- Phase 2-shortage: cash food buy for an
        # intermediation-shortage distributor (chain-build
        # re-rule #3 Q2). Phase 2's surplus buy never fires for
        # food in permanent shortage (supply_remaining <=
        # today_remaining on every day) and Phase 2b is deleted,
        # so without this branch a food distributor has no buy
        # path at all (attempt-2 diagnosis: parent Phase 2 food
        # rows 0, Phase 2b carried 100% of buys). The branch buys
        # the day's flow up to the day's remaining demand, paying
        # cash at clearing through _transfer (kind
        # "distributor_buy", same as Phase 2) and recording into
        # distributor_bought_by_op (same leg as Phase 2), so the
        # margin netting treats it exactly like a Phase 2 buy: no
        # companies.py change, no double payment, and the
        # distributor_2b leg stays empty. It fires only when
        # Phase 2 did NOT fire for food (shortage, not surplus):
        # the two conditions are mutually exclusive on the
        # pre-Phase-2 supply_remaining / today_remaining values,
        # and Phase 2 buys nothing for food on shortage days, so
        # those values are still exact here.
        if (dist is not None and dist.status == "operating"
                and dist_comp is not None
                and good == "food"
                and getattr(dist, "formation_path", "arbitrage")
                == "intermediation-shortage"
                and clearing is not None and clearing > 0
                and supply_remaining > 0 and today_remaining > 0
                and supply_remaining <= today_remaining):
            _short_cap_room = max(
                0.0, dist.staff * DISTRIBUTOR_UNITS_PER_STAFF
                - getattr(dist, "_handled_today", 0.0))
            # Pass-through: buy and sell both count toward
            # handling, so the buy takes at most half the
            # remaining handling capacity, reserving half for the
            # sale (same rule as the deleted Phase 2b; otherwise
            # the distributor holds stock overnight and the food
            # layer over-draws the town stock).
            _short_handling = _short_cap_room / 2.0
            # Physical stock: the town-level realizable cap
            # (_food_stock_cap, same proxy as the Phase 3 cap),
            # less what Phase 1 contracts and the Phase 2 surplus
            # buy already claimed. The buy never exceeds
            # realizable physical stock, and flow_to_distributor
            # grows by the buy, so Phase 3's cap shrinks by
            # exactly the buy: the same unit is never claimed
            # twice.
            _short_stock = max(
                0.0, self._food_stock_cap(town) - flow_to_distributor
                - flow_to_distributor_contract)
            # Food paid leg cap (6151 + E0 correction 1): the
            # debitable balance at reconciliation is the shop
            # shelf (food_chain buys_draw = min(buys,
            # holders.backed_buy)), and the shelf mirrors store
            # facility stock, so it can never exceed store food
            # capacity. Same-step debit is unreachable here (the
            # food layer produces after the market step), so the
            # ruled fallback applies: min(estimate, debitable
            # bound) plus an explicit unfilled row when the shelf
            # bound binds. The term caps this buy ONLY, never
            # _food_stock_cap: Phase 3 reads that estimate too,
            # and putting the shelf bound inside it cut spot flow
            # beyond displacement in E0. No store in town = no
            # shelf mirror, legacy estimate stands.
            _shelf_caps = [float(f.capacity.get("food", 0.0))
                           for f in getattr(self.cw, "facilities",
                                            {}).values()
                           if f.town == town and f.kind == "store"]
            if _shelf_caps:
                _shelf_bound = max(0.0, sum(_shelf_caps)
                                   - flow_to_distributor
                                   - flow_to_distributor_contract)
                if _shelf_bound < _short_stock:
                    _unf = getattr(self, "food_cap_unfilled", None)
                    if _unf is None:
                        _unf = self.food_cap_unfilled = []
                    _unf.append({
                        "day": day, "town": town,
                        "estimate": float(_short_stock),
                        "shelf_bound": float(_shelf_bound),
                        "unfilled": float(_short_stock
                                          - _shelf_bound)})
                    _short_stock = _shelf_bound
            # R3: cash cap, same shape as Phase 2 (no overdraft
            # allowance); _transfer floors at buyer cash, and the
            # one-shot affordable cap keeps the backstop detector
            # silent.
            _short_affordable = max(0.0, dist_comp.cash / clearing)
            _short_target = min(supply_remaining, today_remaining,
                                _short_handling, _short_stock,
                                _short_affordable,
                                self._dist_room(dist))
            # Food paid leg (6150): the buy is also capped at
            # store-addressable today demand in this town. No
            # store, or no store today item, buys 0 -- a
            # wholesaler with no buyer doesn't buy, and without
            # this the closure shadow quietly reopens the
            # giveaway. E0 measured zero company food items, so
            # the cap kills no company channel.
            if not getattr(self, "_food_paid_leg_off", False):
                _short_target = min(_short_target, sum(
                    float(_it[1]) for _it in items
                    if str(_it[0]).startswith("store:")
                    and _it[2] == "today"))
            for eid in sorted(seller_remaining,
                              key=lambda e: seller_ask[e] / seller_q[e]):
                if _short_target <= 0:
                    break
                take = min(seller_remaining[eid], _short_target)
                if take <= 0:
                    continue
                sc = company_of_op(eid)
                if sc is None:
                    # No company to pay: _transfer would pay
                    # nothing and the stock would be free. Skip
                    # the seller, take nothing from it.
                    continue
                paid, _tax = self._transfer(
                    dist_comp, sc, take * clearing,
                    town, "distributor_buy")
                if not getattr(self, "_margin_netting_off", False):
                    self.distributor_bought_by_op[(day, eid)] = (
                        self.distributor_bought_by_op.get((day, eid), 0.0)
                        + take)
                    self.distributor_settlements.append({
                        "day": day, "town": town, "good": good,
                        "buyer_id": dist.company_id,
                        "seller_id": sc.entity_id,
                        "seller_op_id": eid, "qty": take,
                        "clearing_price": clearing,
                        "amount_paid": paid,
                        "tax": _tax,
                        "seller_received": paid - _tax})
                self._dist_credit(
                    dist, take, clearing,
                    buyer_id=dist.company_id,
                    seller_id=sc.entity_id,
                    link="distributor_buy", amount=paid)
                dist.bought_total += take
                dist.bought_value += take * clearing
                dist.cash_ledger -= paid
                dist.handled_total += take
                setattr(dist, "_handled_today",
                        getattr(dist, "_handled_today", 0.0) + take)
                seller_remaining[eid] -= take
                # BA2 Phase2-shortage food debit, paired
                # qty-exact with the BA1 facility credit above.
                self._producer_debit(
                    eid, town, good, take, clearing,
                    dist.company_id, "distributor_buy")
                flow_to_distributor += take
                _short_target -= take
                key = (dist.company_id, sc.entity_id)
                pair_fulfilled[key] = pair_fulfilled.get(key, 0.0) + take
                pair_ordered[key] = pair_ordered.get(key, 0.0) + take

        # --- Phase 3: spot allocation. Backlog items first (in
        # order), then today's items pro-rata. ---
        # :14894: food spot fills draw from physical stock, so the
        # day's flow to buyers cannot exceed the realizable physical
        # food (leftover stock + today's realizable production, less
        # what the distributor already claimed).  No cap when the
        # food layer publishes nothing for this town (a standalone
        # market knows no physical stock) or under pre-fix control.
        if good == "food" and not getattr(self, "_fill_cap_off", False):
            derived = getattr(getattr(self, "cw", None), "food_derived", None) or {}
            if town in derived:
                flow_cap_remaining = max(
                    0.0, self._food_stock_cap(town) - flow_to_distributor
                    - flow_to_distributor_contract)
        backlog_items = [it for it in items if it[2] == "backlog"]
        today_items = [it for it in items if it[2] == "today"]
        # TC1: on a supply-constrained good the shadow household
        # backlog grows unboundedly (about 120 units a day for
        # tools against about 14 of supply) and would eat every
        # unit before any paid operation or pool demand is reached.
        # Money-moving operation and pool items therefore fill
        # first; the household keeps the remainder. Stable sorts
        # keep the order inside each class. Tools only, flag off
        # under --tc1-pre-fix-control.
        tc1_active = (good in ("tools", "lumber", "metal", "housing_material", "food")
                      and not getattr(
                          self, "_tc1_pre_fix_control", False))

        # TC1 fill order for tools: money-moving operation and
        # pool items before the shadow household backlog, which
        # grows unboundedly (about 120 units a day for tools
        # against about 14 of supply) and would otherwise eat
        # every unit before any paid demand is reached. Stable
        # partitions keep the order inside each class. Tools only,
        # flag off under --tc1-pre-fix-control. (A three-rank
        # operations-first order was tried and REVERTED 2026-11-13:
        # it starved the pool to 0.0 bought through day 50, sites
        # never completed, and operations collapsed 16 to 2 by day
        # 50 on the 75-day market run. The pool is the growth
        # engine and must be fed continuously, not after the
        # operations clear.)
        def _tc1_rank(it):
            # Lumber+metal lane: the warehouse buyer is
            # money-moving (pays via _transfer), like the country
            # pool it replaces, so it ranks 0 with the operation
            # items. A warehouse: key ranks 1 by the old rule
            # and its lots starve behind the household backlog.
            return 0 if ((len(it) > 3 and str(it[3]))
                         or str(it[0]).startswith(("warehouse:", "store:"))) else 1

        if tc1_active:
            backlog_items = ([it for it in backlog_items
                             if _tc1_rank(it) == 0]
                             + [it for it in backlog_items
                                if _tc1_rank(it) != 0])
            today_items = ([it for it in today_items
                           if _tc1_rank(it) == 0]
                           + [it for it in today_items
                              if _tc1_rank(it) != 0])
        for it in backlog_items:
            if float(it[1]) <= 0:
                continue
            filled = fill_from_sellers(str(it[0]), float(it[1]),
                                       "backlog",
                                       str(it[3]) if len(it) > 3 else "")
            it[1] = float(it[1]) - filled
        total_today = sum(float(it[1]) for it in today_items)
        supply_left = sum(seller_remaining.values())
        if total_today > 0 and supply_left > 0:
            if tc1_active:
                # TC1 today items fill in full first; the rest
                # share only the remainder pro-rata as before.
                for it in today_items:
                    if _tc1_rank(it) != 0 or float(it[1]) <= 0:
                        continue
                    if supply_left <= 0:
                        break
                    filled = fill_from_sellers(
                        str(it[0]), min(float(it[1]), supply_left),
                        "today",
                        str(it[3]) if len(it) > 3 else "")
                    it[1] = float(it[1]) - filled
                    supply_left -= filled
                total_today = sum(float(it[1]) for it in today_items
                                  if _tc1_rank(it) != 0)
            for it in today_items:
                if float(it[1]) <= 0:
                    continue
                if tc1_active and _tc1_rank(it) == 0:
                    continue
                if supply_left >= total_today:
                    want = float(it[1])
                else:
                    want = float(it[1]) * supply_left / total_today
                filled = fill_from_sellers(str(it[0]), want, "today",
                                           str(it[3])
                                           if len(it) > 3 else "")
                it[1] = float(it[1]) - filled
                supply_left -= filled

        # --- Phase 4: distributor sells from stock to unfilled. ---
        # Successor S1 goods never sell here: wholesale stock
        # exits only to a store shelf (link below), spoilage
        # or closure -- no household retail leak.
        if (dist is not None and dist.status == "operating"
                and dist_comp is not None and dist.stock > 0
                and (good not in SUCCESSOR_GOODS
                     or getattr(self, "_successor_off", False))
                and clearing is not None):
            cap_room = max(0.0, dist.staff * DISTRIBUTOR_UNITS_PER_STAFF
                           - getattr(dist, "_handled_today", 0.0))
            # Food paid leg (6150): Phase 4 food skips household
            # items entirely and pays today items only, store
            # first, company paid branch on the residual. The
            # ~790k household and ~2k store backlog stays
            # untouched, no expiry invented: food eaten today
            # can't satisfy last month's hunger. Other goods
            # keep their Phase 4 paths unchanged in code.
            _p4_items = items
            if good == "food" and not getattr(
                    self, "_food_paid_leg_off", False):
                _today_paid = [_it for _it in items
                               if _it[2] == "today"
                               and str(_it[0]) != "household"]
                _p4_items = (
                    [_it for _it in _today_paid
                     if str(_it[0]).startswith("store:")]
                    + [_it for _it in _today_paid
                       if not str(_it[0]).startswith("store:")])
            for it in _p4_items:
                if dist.stock <= 0 or cap_room <= 0:
                    break
                qty = float(it[1])
                if qty <= 0:
                    continue
                take = min(dist.stock, qty, cap_room)
                buyer_key = str(it[0])
                # R3 affordability floor: cap every non-household
                # sale by the buyer's cash / clearing (the TC1 pool
                # pattern, generalized to all buyers and goods).
                # The remainder stays unsold, never overdrawn.
                # Government buyers are exempt (deficit treasuries);
                # household sales are shadow and never settle.
                if (buyer_key != "household"
                        and clearing is not None and clearing > 0
                        and not getattr(self, "_tc1_pre_fix_control", False)):
                    _cap_buyer = (reg.companies.get(buyer_key)
                                  if reg is not None else None)
                    if _cap_buyer is None:
                        _cap_buyer = self._tc1_buyer_for(buyer_key)
                    if (_cap_buyer is not None
                            and not isinstance(_cap_buyer, _GovernmentBuyer)):
                        take = min(take, max(
                            0.0, float(_cap_buyer.cash) / clearing))
                # Lumber+metal fix-1 (credit-at-fill, re-rule Q4):
                # a warehouse fill never exceeds the facility's
                # remaining capacity at fill time, so fills ==
                # credited. Same pre-fix-control guard as Phase 3.
                if (good in ("lumber", "metal", "tools", "housing_material")
                        and buyer_key.startswith("warehouse:")
                        and not getattr(
                            self, "_tc1_pre_fix_control", False)):
                    _wb4_room = self._tc1_warehouse_buyer(buyer_key)
                    if _wb4_room is not None:
                        take = min(
                            take,
                            self.cw.warehouse_capacity_remaining(
                                _wb4_room.facility, good))
                _fs = {"price": float(clearing), "handling": 0.0,
                       "paid": 0.0, "tax": 0.0, "facility_id": "",
                       "tier_rates": {}}
                if buyer_key == "household":
                    self._money_publish(
                        day, town, good, "phase4",
                        dist_comp.entity_id
                        if dist_comp is not None else "",
                        dist.dist_id, take, clearing)
                    shadow += take * clearing
                    if good == "food" and take > 0:
                        _sr = getattr(self, "food_shadow_rows", None)
                        if _sr is None:
                            _sr = self.food_shadow_rows = []
                        _sr.append({"day": day, "town": town,
                                    "writer": "phase4_household",
                                    "qty": float(take),
                                    "amount": float(take * clearing)})
                    self.mkt_shadow_total += take * clearing
                    _by_town = getattr(self, "mkt_shadow_by_town", None)
                    if _by_town is None:
                        _by_town = self.mkt_shadow_by_town = {}
                    _by_town[town] = _by_town.get(town, 0.0) + take * clearing
                    # FT lane C2: the Gap-2 handling fee is DELETED.
                    # It created money from nothing on household
                    # sales (credited to distributor cash + ledger
                    # with no payer). The household leg now pays
                    # real cash via the pool_to_store edge: the
                    # store-branch fills below publish the retail
                    # amount, HouseholdCashWorld records it and
                    # debits the pool. The shadow above stays.
                elif buyer_key.startswith("store:"):
                    # Food chain lane: distributor sells stock
                    # to a store facility at the RETAIL price
                    # (clearing + handling). The store owner
                    # Company pays via _transfer; the handling
                    # margin sits inside the price
                    # (handling_earned books the per-unit
                    # handling on the sale). The store facility
                    # is credited inline at fill time, capped
                    # at remaining capacity (credit-at-fill, as
                    # the warehouse branch below). The household
                    # leg (store -> household) stays shadow.
                    _store_buyer = self._tc1_buyer_for(buyer_key)
                    if _store_buyer is None:
                        continue
                    _road = (snap or {}).get(town, {}).get("road_factor", 1.0)
                    _handling = (BASE_HANDLING / _road if _road > 0
                                 else BASE_HANDLING)
                    _retail = clearing + _handling
                    take = min(take, self.cw.warehouse_capacity_remaining(
                        _store_buyer.facility, good))
                    if _retail > 0:
                        take = min(take, max(
                            0.0, float(_store_buyer.cash) / _retail))
                    if take <= 0:
                        continue
                    paid, tax = self._transfer(
                        _store_buyer, dist_comp,
                        take * _retail, town, "distributor_sale")
                    dist.tax_withheld_on_sales += tax
                    dist.cash_ledger += paid - tax
                    dist.handling_earned += take * _handling
                    self.distributor_sold_company[(day, town, good)] = (
                        self.distributor_sold_company.get(
                            (day, town, good), 0.0) + take)
                    _store_comp = _store_buyer._company()
                    _pair_buyer = (_store_comp.entity_id
                                   if _store_comp is not None else buyer_key)
                    key = (_pair_buyer, dist.company_id)
                    pair_fulfilled[key] = pair_fulfilled.get(key, 0.0) + take
                    pair_ordered[key] = pair_ordered.get(key, 0.0) + take
                    _fac = _store_buyer.facility
                    _room = self.cw.warehouse_capacity_remaining(_fac, good)
                    _credit = min(take, _room)
                    if _credit > 0:
                        _fac.stock[good] = (
                            _fac.stock.get(good, 0.0) + _credit)
                        _fac.bought[good] = (
                            _fac.bought.get(good, 0.0) + _credit)
                    if _credit < take - 1e-9:
                        self.warehouse_credit_gaps.append({
                            "day": day,
                            "facility_id": _fac.entity_id,
                            "town": _fac.town,
                            "good": good,
                            "pending": take,
                            "credited": _credit,
                            "shortfall": take - _credit})
                    # FT lane C4: book the PAID retail amount, not
                    # take x clearing (which understated store spend
                    # by take x handling per lot).
                    _fac.trade_bought_amount += paid
                    # FT lane C2: publish the household's
                    # store-mediated purchase at retail (the store
                    # bought this food for the households; the pool
                    # reimburses the store via pool_to_store).
                    # Food only: store items exist for food alone.
                    _fs = {"price": float(_retail),
                           "handling": float(_handling),
                           "paid": float(paid), "tax": float(tax),
                           "facility_id": str(_fac.entity_id),
                           "tier_rates": dict(
                               self._tax_rate_total(town)[1])}
                    if good == "food":
                        _c2key = (town, str(_fac.entity_id))
                        self.household_store_purchases[_c2key] = (
                            self.household_store_purchases.get(
                                _c2key, 0.0) + float(paid))
                        self.household_store_purchases_by_town[town] = (
                            self.household_store_purchases_by_town.get(
                                town, 0.0) + float(paid))
                        _dr = getattr(
                            self, "food_distributor_reimbursement", None)
                        if _dr is None:
                            _dr = self.food_distributor_reimbursement = {}
                        _dr[_c2key] = _dr.get(_c2key, 0.0) + float(paid)
                else:
                    buyer_c = reg.companies.get(buyer_key) if reg else None
                    if buyer_c is None:
                        # TC1 / lumber+metal lane: the country pool
                        # and warehouses buy through adapters (no
                        # registry entry).
                        buyer_c = self._tc1_buyer_for(buyer_key)
                    paid, tax = self._transfer(
                        buyer_c, dist_comp,
                        take * clearing, town, "distributor_sale")
                    dist.tax_withheld_on_sales += tax
                    dist.cash_ledger += paid - tax
                    # :23625 probe: Phase 4 sale to a company buyer
                    # (household sales are the shadow branch above).
                    self.distributor_sold_company[(day, town, good)] = (
                        self.distributor_sold_company.get(
                            (day, town, good), 0.0) + take)
                    key = (buyer_key, dist.company_id)
                    pair_fulfilled[key] = pair_fulfilled.get(key, 0.0) + take
                    _fs["paid"] = float(paid)
                    _fs["tax"] = float(tax)
                    _fs["tier_rates"] = dict(self._tax_rate_total(town)[1])
                if good == "food" and take > 0:
                    _rows = getattr(self, "food_sale_rows", None)
                    if _rows is None:
                        _rows = self.food_sale_rows = []
                    _rows.append({
                        "day": day, "town": town,
                        "kind": ("household_shadow"
                                 if buyer_key == "household"
                                 else "distributor_sale"),
                        "buyer_kind": ("household"
                                       if buyer_key == "household"
                                       else "store"
                                       if buyer_key.startswith("store:")
                                       else "company"),
                        "buyer_key": buyer_key,
                        "dist_id": dist.dist_id,
                        "vintage": str(it[2]),
                        "item_before": float(qty),
                        "qty": float(take),
                        "clearing": float(clearing), **_fs})
                self._dist_debit(
                    dist, take, float(_fs["price"]),
                    buyer_id=buyer_key, seller_id=dist.company_id,
                    link="distributor_sale",
                    amount=(take * clearing
                            if buyer_key == "household"
                            else float(_fs["paid"])))
                dist.sold_total += take
                dist.sold_value += take * clearing
                dist.handled_total += take
                setattr(dist, "_handled_today",
                        getattr(dist, "_handled_today", 0.0) + take)
                cap_room -= take
                sold_from_stock += take
                if it[2] == "backlog":
                    sold_stock_to_backlog += take
                else:
                    sold_stock_to_today += take
                # TC1: record the stock-sale fill for the deferred
                # credit (an operation fill credits the operation,
                # a pool fill credits the country pool).
                if good in ("tools", "lumber", "metal", "housing_material") and not getattr(
                        self, "_tc1_pre_fix_control", False):
                    if len(it) > 3 and it[3]:
                        tc1_op_fills += take
                        self._tc1_op_fills_pending[it[3]] = (
                            self._tc1_op_fills_pending.get(it[3], 0.0)
                            + take)
                    elif buyer_key.startswith("warehouse:"):
                        # Fix-1 credit-at-fill: credit the NAMED
                        # warehouse NOW (take was capped at remaining
                        # capacity above, so credited == filled).
                        # The gap record stays as the detector.
                        tc1_warehouse_bought += take
                        # Tools warehouse lane (panel #2 Q1,
                        # spec-completing): the Phase-4 credit
                        # gate MUST include tools, or a Phase-4
                        # warehouse fill pays but never credits
                        # stock (fills != credited, silently lost,
                        # no gap record fires -- the credit block
                        # is the only place the stock lands).
                        if good in ("lumber", "metal", "tools", "housing_material"):
                            _fac = getattr(buyer_c, "facility", None)
                            if _fac is not None:
                                _room4 = (
                                    self.cw.warehouse_capacity_remaining(
                                        _fac, good))
                                _credit4 = min(take, _room4)
                                if _credit4 > 0:
                                    _fac.stock[good] = (
                                        _fac.stock.get(good, 0.0)
                                        + _credit4)
                                    _fac.bought[good] = (
                                        _fac.bought.get(good, 0.0)
                                        + _credit4)
                                if _credit4 < take - 1e-9:
                                    self.warehouse_credit_gaps.append({
                                        "day": day,
                                        "facility_id": _fac.entity_id,
                                        "town": _fac.town,
                                        "good": good,
                                        "pending": take,
                                        "credited": _credit4,
                                        "shortfall": take - _credit4})
                                _fac.trade_bought_amount += (
                                    take * clearing)
                it[1] = qty - take

        # Tools warehouse lane (re-parenting panel #2, register
        # 4489-4496, Q1(b)): Phase 4.5 is DELETED -- the country
        # pool is no longer the buyer of last resort for tools
        # (it holds no tools); unsold tools flow stays unsold
        # (unsold_flow) and the §2.4 identity closes on it.

        # --- Successor S1 wholesale links (register 6130):
        # warehouse -> distributor self-haul at clearing,
        # then distributor -> store at basis + handling,
        # same day, buy before sell. ---
        _sc_live_here = (
            self._successor_contracts_on()
            and any(getattr(c, "successor", False)
                    and c.status == "live" and c.town == town
                    and c.good == good and c.start_day <= day
                    for c in self.contracts.values()))
        if good in SUCCESSOR_GOODS and dist is not None \
                and dist_comp is not None and (
                    (clearing is not None and clearing > 0)
                    or _sc_live_here):
            self._successor_links(town, good, day, clearing, reg,
                                  dist, dist_comp, _s1_residual)

        # --- Phase 5: remaining unfilled becomes backlog lots. ---
        # Exact per-vintage fills, from measured item remainders:
        # filled_today = today's item demand - today's remainder;
        # filled_backlog = backlog_open - backlog remainder.
        today_remaining = sum(float(it[1]) for it in items
                              if it[2] == "today")
        backlog_remaining = sum(float(it[1]) for it in items
                                if it[2] == "backlog")
        filled_today = today_items_demand - today_remaining
        filled_backlog = backlog_open - backlog_remaining
        # Rebuild backlog lots with correct ages: source lots were
        # aged at day start, in order, one per backlog item.
        aged_lots: List[BacklogLot] = []
        lot_idx = 0
        for it in items:
            qty = float(it[1])
            # TC1: the lot keeps the operation it belongs to, so a
            # later fill credits the right operation's tool stock.
            # Age matching is by (buyer, op_id), exact.
            item_op = str(it[3]) if len(it) > 3 else ""
            if it[2] == "backlog":
                age = 0
                while lot_idx < len(lots):
                    src_lot = lots[lot_idx]
                    lot_idx += 1
                    if (src_lot.buyer == str(it[0])
                            and src_lot.op_id == item_op):
                        age = src_lot.age
                        break
                if qty > 0:
                    aged_lots.append(BacklogLot(qty=qty, age=age,
                                                buyer=str(it[0]),
                                                op_id=item_op))
            elif qty > 0:
                aged_lots.append(BacklogLot(qty=qty, age=0,
                                            buyer=str(it[0]),
                                            op_id=item_op))
        self.backlog[(town, good)] = aged_lots
        backlog_close = sum(lot.qty for lot in aged_lots)
        # FT lane Q3 reader (b): per-buyer filled + backlog_close
        # snapshots. The items list holds remainders; the snapshot
        # holds day-open quantities, so filled = open - remainder
        # (all fill phases reduce it[1]).
        _snap = self._transfer_needs_items_snap.get(
            (day, town, good), [])
        _orig_by_buyer: Dict[str, float] = {}
        for (_b, _q, _v) in _snap:
            _orig_by_buyer[_b] = _orig_by_buyer.get(_b, 0.0) + _q
        _rem_by_buyer: Dict[str, float] = {}
        for _it in items:
            _rem_by_buyer[str(_it[0])] = (
                _rem_by_buyer.get(str(_it[0]), 0.0) + float(_it[1]))
        for _b in set(_orig_by_buyer) | set(_rem_by_buyer):
            self._transfer_needs_filled[(day, town, good, _b)] = (
                _orig_by_buyer.get(_b, 0.0) - _rem_by_buyer.get(_b, 0.0))
        _close_by_buyer: Dict[str, float] = {}
        for _lot in aged_lots:
            _close_by_buyer[str(_lot.buyer)] = (
                _close_by_buyer.get(str(_lot.buyer), 0.0)
                + float(_lot.qty))
        for _b, _c in _close_by_buyer.items():
            self._transfer_needs_backlog_close[(day, town, good, _b)] = _c
        for _b in _orig_by_buyer:
            if _b not in _close_by_buyer:
                self._transfer_needs_backlog_close[
                    (day, town, good, _b)] = 0.0
        unsold_flow = sum(seller_remaining.values())
        # BA2 spoilage on producer closing stock, same
        # SPOILAGE_RATE/form as distributor, exactly once.
        # Unsold = closing stock, carries to next-day supply.
        _prod_spoiled = 0.0
        _prod_closing = 0.0
        if not getattr(self, "_ba2_off", False):
            _rate = SPOILAGE_RATE.get(good, 0.0)
            _sguard = getattr(self, "_producer_spoiled", None)
            if _sguard is None:
                _sguard = self._producer_spoiled = set()
            for _op in sellers:
                _fac = self._producer_facility(_op, reg)
                if _fac is None:
                    continue
                if _rate > 0 and (day, _op.entity_id) not in _sguard:
                    _sguard.add((day, _op.entity_id))
                    _sp = (float(_fac.stock.get(good, 0.0))
                           * _rate)
                    if _sp > 0:
                        _prod_spoiled += self._producer_loss(
                            _op, _sp, "spoilage", "spoiled")
                _prod_closing += float(
                    _fac.stock.get(good, 0.0))
        stock_close = dist.stock if dist is not None else 0.0
        # Household shadow from spot fills: household pair fills at
        # clearing (stock sales to households already added above).
        if clearing is not None:
            hh_flow = sum(q for (b, _s), q in pair_fulfilled.items()
                          if b == "household")
            if good == "food" and hh_flow > 0:
                _sr = getattr(self, "food_shadow_rows", None)
                if _sr is None:
                    _sr = self.food_shadow_rows = []
                _sr.append({"day": day, "town": town,
                            "writer": "spot_household",
                            "qty": float(hh_flow),
                            "amount": float(hh_flow * clearing)})
            shadow += hh_flow * clearing
            self.mkt_shadow_total += hh_flow * clearing
            _by_town = getattr(self, "mkt_shadow_by_town", None)
            if _by_town is None:
                _by_town = self.mkt_shadow_by_town = {}
            _by_town[town] = _by_town.get(town, 0.0) + hh_flow * clearing
        rec = MarketDayRecord(
            day=day, town=town, good=good, supply=supply,
            demand_final=demand_final, demand_interm=demand_interm,
            demand=demand, clearing_price=clearing, bid_price=bid,
            ask_mean=ask_mean, flow_to_buyers=flow_to_buyers,
            flow_to_distributor=flow_to_distributor,
            flow_to_distributor_contract=flow_to_distributor_contract,
            flow_to_pool=flow_to_pool,
            unsold_flow=unsold_flow, filled_today=filled_today,
            filled_backlog=filled_backlog, sold_from_stock=sold_from_stock,
            new_unfilled=today_remaining,
            backlog_open=backlog_open, backlog_close=backlog_close,
            backlog_mean_age=(sum(l.qty * l.age for l in aged_lots)
                              / backlog_close if backlog_close > 0 else 0.0),
            stock_open=stock_open, stock_close=stock_close,
            spoiled=0.0, shadow_expenditure=shadow,
            demand_items=today_items_demand,
            demand_unmatched=demand_unmatched,
            spot_settled_qty=spot_settled_qty,
            spot_settled_cash=spot_settled_cash,
            spot_settled_tax=spot_settled_tax,
            spot_seller_received=spot_seller_received,
            spot_unpaid_qty=spot_unpaid_qty,
            producer_opening=_prod_opening,
            producer_produced=_prod_produced,
            producer_closing=_prod_closing,
            producer_spoiled=_prod_spoiled,
            producer_loss=_prod_loss)
        # Flow identity: contract flow to a distributor buyer was
        # netted out of flow_to_buyers at fill time, so it appears
        # as its own term here. TC1: the pool buy is its own term
        # too (flow_to_pool).
        rec.gap_flow = supply - (flow_to_buyers + flow_to_distributor
                                 + flow_to_distributor_contract
                                 + flow_to_pool + unsold_flow)
        rec.gap_stock = 0.0  # finalised in _close_distributor_day
        rec.gap_backlog = 0.0
        rec.gap_demand = ((today_items_demand + backlog_open)
                          - (filled_today + filled_backlog + backlog_close))
        self.day_records.append(rec)
        # TC1 §2.1: per-(day, town) tool-chain record, single-
        # sourced from this day's accumulators. filled counts
        # every flow disposition (buyers + distributor + contract
        # + pool); physical is the seller supply; the identity
        # filled - physical equals -unsold_flow on every day
        # post-fix (the §2.4 identity: supply = filled +
        # unsold_flow). It is 0.0 within 1e-6 only while unsold
        # flow is zero (days 1-75 of the fixture); unsold flow
        # persists past day 277 on the 360-day chain, so the
        # 1e-6 bound on filled - physical does not hold there.
        # Under the pre-fix control the TC1
        # accumulators are 0.0 and the identity records the old
        # behaviour's gap honestly.
        if good == "tools":
            _filled = (flow_to_buyers + flow_to_distributor
                       + flow_to_distributor_contract + flow_to_pool)
            self.tool_day[(day, town)] = {
                "bought": tc1_op_fills + tc1_pool_bought + tc1_warehouse_bought,
                "op_fills": tc1_op_fills,
                "pool_bought": tc1_pool_bought,
                "pool_surplus_bought": tc1_pool_surplus_bought,
                "producer_cash": tc1_producer_cash,
                "filled": _filled,
                "physical": supply,
                "filled_minus_physical": _filled - supply}
        # Module lane publish: today's unfilled share (premium)
        # and leftover unfilled qty for the module need signal.
        _shares = getattr(self, "unfilled_share_today", None)
        if _shares is None:
            _shares = self.unfilled_share_today = {}
        _shares[(town, good)] = premium
        _qtys = getattr(self, "unfilled_qty_today", None)
        if _qtys is None:
            _qtys = self.unfilled_qty_today = {}
        _qtys[(town, good)] = today_remaining
        # Trailing-30 history: (day, balance, unmet, demand, clearing,
        # shortage, surplus, backlog_open). Index 7 was added by the
        # fix build: the strict niche condition needs the backlog
        # open on each day, not just the day's flow balance.
        hist = self.history.setdefault((town, good), deque())
        hist.append((day, supply - demand, max(0.0, demand - supply),
                     demand, clearing, supply < demand, supply > demand,
                     backlog_open))
        while hist and hist[0][0] <= day - WINDOW_DAYS:
            hist.popleft()
        # Pair history. Ordered for spot pairs = servable amount
        # min(buyer demand today, seller capacity today); contract
        # and distributor-buy pairs already recorded their order.
        for (buyer_key, seller_id), fulfilled in pair_fulfilled.items():
            if buyer_key == "household":
                bdemand = demand_final
            elif buyer_key in buyer_demand:
                bdemand = buyer_demand[buyer_key]
            elif dist is not None and buyer_key == dist.company_id:
                bdemand = None
            else:
                bdemand = None
            if (buyer_key, seller_id) in pair_ordered:
                ordered = pair_ordered[(buyer_key, seller_id)]
            elif bdemand is not None:
                # Seller capacity today, via company -> operation.
                sc = reg.companies.get(seller_id) if reg else None
                cap = 0.0
                if sc is not None:
                    cap = seller_cap.get(getattr(sc, "source_id", ""), 0.0)
                ordered = min(bdemand, cap)
            else:
                ordered = fulfilled
            # Price-below: seller ask/quality <= clearing today.
            below = False
            if clearing is not None:
                sc = reg.companies.get(seller_id) if reg else None
                if sc is not None:
                    op_id = getattr(sc, "source_id", "")
                    if op_id in seller_ask:
                        below = (seller_ask[op_id]
                                 / max(seller_q[op_id], 1e-9)) <= clearing
                    elif any(d.company_id == seller_id
                             and d.status == "operating"
                             for d in self.distributors.values()):
                        # Distributor sellers sell stock at the
                        # clearing price itself, so the
                        # ask/quality <= clearing test holds by
                        # construction (their source_id is "").
                        below = True
            ph = self.pair_history.setdefault(
                (buyer_key, seller_id, good, town), deque())
            ph.append(PairDay(day=day, ordered=ordered,
                              fulfilled=fulfilled, price_below=below))
            while ph and ph[0].day <= day - WINDOW_DAYS:
                ph.popleft()

    def _distributor_for(self, town: str, good: str) -> Optional[Distributor]:
        for d in self.distributors.values():
            if d.town == town and d.good == good and d.status == "operating":
                return d
        return None

    def _formation_pending(self, town: str, good: str) -> bool:
        """BA1: a distributor for (town, good) is already
        operating or pending premises, so a niche pass is not
        a formation attempt and not a sponsor/staff wait --
        formation is already in progress. Call sites record
        the named pending_premises wait on the scan and do
        not call _form_distributor, whose silent guard return
        otherwise reads as an unrecorded third outcome
        (register 6433). Under _ba1_off the parent behaviour
        stands: no suppression."""
        if getattr(self, "_ba1_off", False):
            return False
        return any(
            d.town == town and d.good == good
            and d.status in ("operating", "pending")
            for d in self.distributors.values())

    def _record_pending_wait(self, scan) -> bool:
        if not getattr(self, "_sponsor_off", False):
            scan["wait_reason"] = "pending_premises"
            self._sponsor_counter(
                "formation_wait_counts",
                FORMATION_WAIT_REASONS, "pending_premises")
        return False


    # -- successor S1 wholesale (register 6125/6129/6130) --------
    def _successor_facility(self, d: Distributor):
        """The distributor's CFacility (stock authority for
        SUCCESSOR_GOODS), migrating a legacy distributor
        exactly once: facility created holding the mirror
        stock. Basis is the recorded legacy paid average
        bought_value/bought_total when both > 0 (paid-basis
        evidence, never invented); otherwise basis 0 and
        basis-less stock never sells onward."""
        fid = getattr(d, "facility_id", "") or ""
        fac = self.cw.facilities.get(fid) if fid else None
        if fac is not None:
            # Live path: facility created at formation with
            # stock 0, basis-less stock arising later must
            # still cure from recorded paid basis here.
            self._successor_migration_cure(d, fac)
            return fac
        from world_sim.construction import CFacility
        fac = CFacility(
            entity_id=d.company_id, town=d.town, kind="distributor",
            owner_id=d.company_id, owner_kind="company",
            capacity={d.good: max(
                2.0 * DISTRIBUTOR_UNITS_PER_STAFF,
                d.staff * DISTRIBUTOR_UNITS_PER_STAFF)},
            stock={d.good: float(d.stock)} if d.stock > 0 else {},
            provisions={"covered", "dry"}, formed_day=d.formed_day,
            status="operating" if d.status == "operating"
            else d.status)
        if d.stock > 0:
            fac.bought[d.good] = float(d.stock)
        self.cw.facilities[fac.entity_id] = fac
        d.facility_id = fac.entity_id
        if not hasattr(d, "cost_basis"):
            d.cost_basis = 0.0
        self._successor_migration_cure(d, fac)
        return fac

    def _successor_migration_cure(self, d: Distributor, fac) -> None:
        """Recorded-basis cure, creation + existing facility:
        stock (mirror or facility authority) > 0, basis <= 0,
        bought_total > 0, bought_value > 0, off-flag respected.
        Syncs d.cost_basis and fac.cost_basis[good]. Zero
        bought_value = gap stands, never invented."""
        stock = max(float(getattr(d, "stock", 0.0)),
                    float((getattr(fac, "stock", None) or {})
                          .get(d.good, 0.0)))
        if (stock > 0
                and float(getattr(d, "cost_basis", 0.0)) <= 0
                and not getattr(self, "_successor_migration_basis_off",
                                False)
                and float(getattr(d, "bought_total", 0.0)) > 0
                and float(getattr(d, "bought_value", 0.0)) > 0):
            d.cost_basis = (float(d.bought_value)
                            / float(d.bought_total))
            basis_map = getattr(fac, "cost_basis", None)
            if basis_map is None:
                basis_map = fac.cost_basis = {}
            basis_map[d.good] = d.cost_basis

    def _successor_reconcile(self, d: Distributor, fac) -> None:
        """External stock exits (the transport leg draws
        distributor stock inter-town) reduce the mirror
        outside the market step. Reconcile the facility
        authority to the mirror exactly once per drain --
        never resurrect shipped stock at the next sync --
        and file the exit row. Basis unchanged."""
        drain = float(fac.stock.get(d.good, 0.0)) - float(d.stock)
        if drain > TOL:
            fac.stock[d.good] = float(d.stock)
            fac.sold[d.good] = fac.sold.get(d.good, 0.0) + drain
            rows = getattr(self, "successor_sales", None)
            if rows is None:
                rows = self.successor_sales = []
            rows.append({
                "day": self.day, "town": d.town, "good": d.good,
                "link": "transport_exit", "qty": drain,
                "price": 0.0, "amount": 0.0, "tax": 0.0,
                "seller_received": 0.0, "delivery_credit": 0.0,
                "handling": 0.0, "buyer_id": "",
                "seller_id": d.company_id,
                "basis_before": float(getattr(d, "cost_basis", 0.0)),
                "basis_after": float(getattr(d, "cost_basis", 0.0)),
                "competence": self._competence(d.town)})
            if d.stock <= 0:
                d.cost_basis = 0.0

    def _successor_sync(self, d: Distributor, fac) -> None:
        d.stock = float(fac.stock.get(d.good, 0.0))
        fac.capacity[d.good] = max(
            2.0 * DISTRIBUTOR_UNITS_PER_STAFF,
            d.staff * DISTRIBUTOR_UNITS_PER_STAFF)
        if d.stock <= 0:
            d.cost_basis = 0.0


    # -- BA1 distributor facility authority (all 9 market goods) --
    def _successor_active(self, d: Distributor) -> bool:
        return (d.good in SUCCESSOR_GOODS
                and not getattr(self, "_successor_off", False))

    def _dist_capacity_rule(self, d: Distributor) -> float:
        """Staff-derived capacity rule, stated: max(2, staff)
        x DISTRIBUTOR_UNITS_PER_STAFF units of the own good.
        Sync recomputes it; recorded capacity never drops
        below current stock (staff drop binds future buys,
        never evicts held stock)."""
        return max(2.0 * DISTRIBUTOR_UNITS_PER_STAFF,
                   float(getattr(d, "staff", 0.0))
                   * DISTRIBUTOR_UNITS_PER_STAFF)

    def _dist_facility(self, d: Distributor):
        """The distributor's CFacility, stock authority for
        every market good. Successor goods keep the parent
        successor facility (entity_id=company_id); BA1 goods
        entity_id=f"{company_id}:distributor:{good}" so one
        company holding two goods/towns cannot collide.
        Legacy/bare distributors migrate exactly once: mirror
        stock lands in the facility, bought ledger = stock,
        basis stays 0 (basis-less stock sells only at an
        actual clearing/contract price, recorded on the row,
        never at a basis-derived invented price). ba1_off
        with no successor path returns None (parent scalar).
        Empty facility_id is never a silent no-reconcile: it
        migrates here."""
        if self._successor_active(d):
            return self._successor_facility(d)
        if getattr(self, "_ba1_off", False):
            return None
        fid = getattr(d, "facility_id", "") or ""
        fac = self.cw.facilities.get(fid) if fid else None
        if fac is not None and getattr(fac, "kind", "") == "distributor":
            return fac
        from world_sim.construction import CFacility
        entity_id = f"{d.company_id}:distributor:{d.good}"
        existing = self.cw.facilities.get(entity_id)
        if existing is not None and (
                getattr(existing, "owner_id", "") != d.company_id
                or getattr(existing, "town", "") != d.town):
            entity_id = f"{entity_id}:{d.dist_id}"
        stock = float(getattr(d, "stock", 0.0))
        fac = CFacility(
            entity_id=entity_id, town=d.town, kind="distributor",
            owner_id=d.company_id, owner_kind="company",
            capacity={d.good: max(self._dist_capacity_rule(d),
                                  stock)},
            stock={d.good: stock} if stock > 0 else {},
            provisions={"covered", "dry"},
            formed_day=int(getattr(d, "formed_day", 0)),
            status=("operating" if d.status == "operating"
                    else "building" if d.status == "pending"
                    else d.status))
        if stock > 0:
            fac.bought[d.good] = stock
        self.cw.facilities[fac.entity_id] = fac
        d.facility_id = fac.entity_id
        if not hasattr(d, "cost_basis"):
            d.cost_basis = 0.0
        if not hasattr(d, "premises_days_remaining"):
            d.premises_days_remaining = 0
        if not hasattr(d, "premises_paid"):
            d.premises_paid = 0.0
        return fac

    def _dist_room(self, d: Distributor) -> float:
        fac = self._dist_facility(d)
        if fac is None:
            return float("inf")
        return max(0.0, float(fac.capacity.get(d.good, 0.0))
                   - float(fac.stock.get(d.good, 0.0)))

    def _dist_row(self, d, link, qty, price, amount, buyer_id,
                  seller_id, facility_id, reason="", refused=0.0,
                  **extra):
        rows = getattr(self, "distributor_stock_rows", None)
        if rows is None:
            rows = self.distributor_stock_rows = []
        row = {"day": int(getattr(self, "day", 0)), "town": d.town,
               "good": d.good, "link": link, "qty": float(qty),
               "price": float(price), "amount": float(amount),
               "buyer_id": str(buyer_id or ""),
               "seller_id": str(seller_id or ""),
               "facility_id": str(facility_id or ""),
               "reason": str(reason or ""),
               "refused": float(refused)}
        row.update(extra)
        rows.append(row)
        return row

    def _dist_credit(self, d, qty, price, buyer_id, seller_id,
                     link, amount=None, reason="", **extra):
        """Credit facility stock + mirror exactly once, row
        with buyer/seller ids + amount. Capacity binds:
        credit derated to room, refused qty named on the row
        and in distributor_stock_gaps, never silent overflow.
        Buy callers cap qty at _dist_room before payment, so
        refusal here is the external-credit backstop."""
        qty = float(qty)
        fac = self._dist_facility(d)
        if fac is None:
            d.stock = float(d.stock) + qty
            return qty
        room = max(0.0, float(fac.capacity.get(d.good, 0.0))
                   - float(fac.stock.get(d.good, 0.0)))
        credited = min(qty, room)
        refused = qty - credited
        old_stock = float(fac.stock.get(d.good, 0.0))
        if credited > 0:
            if price and float(price) > 0:
                basis_before = float(getattr(d, "cost_basis", 0.0))
                den = old_stock + credited
                d.cost_basis = (
                    (old_stock * basis_before
                     + credited * float(price)) / den
                    if den > 1e-12 else basis_before)
                basis_map = getattr(fac, "cost_basis", None)
                if basis_map is None:
                    basis_map = fac.cost_basis = {}
                basis_map[d.good] = d.cost_basis
            fac.stock[d.good] = old_stock + credited
            fac.bought[d.good] = (float(fac.bought.get(d.good, 0.0))
                                  + credited)
        d.stock = float(fac.stock.get(d.good, 0.0))
        self._dist_row(
            d, link, credited, price,
            credited * float(price) if amount is None else amount,
            buyer_id, seller_id, fac.entity_id,
            reason=reason or ("capacity_refused"
                              if refused > TOL else ""),
            refused=refused, **extra)
        if refused > TOL:
            gaps = getattr(self, "distributor_stock_gaps", None)
            if gaps is None:
                gaps = self.distributor_stock_gaps = []
            gaps.append({"day": int(getattr(self, "day", 0)),
                         "town": d.town, "good": d.good,
                         "link": link, "refused": refused,
                         "reason": "capacity_refused",
                         "facility_id": fac.entity_id})
        return credited

    def _dist_debit(self, d, qty, price, buyer_id, seller_id,
                    link, amount=None, reason="", loss=False,
                    **extra):
        """Debit facility stock + mirror exactly once. Draw
        past stock derates to stock, refused named, never
        silent negative."""
        qty = float(qty)
        fac = self._dist_facility(d)
        if fac is None:
            d.stock = float(d.stock) - qty
            return qty
        stock = float(fac.stock.get(d.good, 0.0))
        take = min(qty, max(0.0, stock))
        refused = qty - take
        if take > 0:
            fac.stock[d.good] = stock - take
            ledger = fac.loss if loss else fac.sold
            ledger[d.good] = float(ledger.get(d.good, 0.0)) + take
        d.stock = float(fac.stock.get(d.good, 0.0))
        if d.stock <= 0:
            d.cost_basis = 0.0
        self._dist_row(
            d, link, take, price,
            take * float(price) if amount is None else amount,
            buyer_id, seller_id, fac.entity_id,
            reason=reason or ("empty_refused"
                              if refused > TOL else ""),
            refused=refused, **extra)
        if refused > TOL:
            gaps = getattr(self, "distributor_stock_gaps", None)
            if gaps is None:
                gaps = self.distributor_stock_gaps = []
            gaps.append({"day": int(getattr(self, "day", 0)),
                         "town": d.town, "good": d.good,
                         "link": link, "refused": refused,
                         "reason": "empty_refused",
                         "facility_id": fac.entity_id})
        return take

    def _dist_reconcile(self, d: Distributor) -> None:
        """External mirror moves (transport/border/closure/
        spoilage writers outside the market phases) reconciled
        through the facility exactly once, both directions.
        Routed writers (border/transport) credit/debit the
        facility directly, so a divergence here is an
        unattributed external move: row + gap record name it,
        never silent. Successor goods keep parent reconcile."""
        if self._successor_active(d):
            self._successor_reconcile(
                d, self._successor_facility(d))
            return
        fac = self._dist_facility(d)
        if fac is None:
            return
        fstock = float(fac.stock.get(d.good, 0.0))
        delta = float(d.stock) - fstock
        if delta > TOL:
            fac.stock[d.good] = float(d.stock)
            fac.bought[d.good] = (float(fac.bought.get(d.good, 0.0))
                                  + delta)
            self._dist_row(d, "external_credit", delta, 0.0, 0.0,
                           d.company_id, "", fac.entity_id,
                           reason="unattributed_external_credit")
            gaps = getattr(self, "distributor_stock_gaps", None)
            if gaps is None:
                gaps = self.distributor_stock_gaps = []
            gaps.append({"day": int(getattr(self, "day", 0)),
                         "town": d.town, "good": d.good,
                         "link": "external_credit", "qty": delta,
                         "reason": "unattributed_external_credit",
                         "facility_id": fac.entity_id})
        elif delta < -TOL:
            fac.stock[d.good] = float(d.stock)
            fac.sold[d.good] = (float(fac.sold.get(d.good, 0.0))
                                - delta)
            self._dist_row(d, "external_exit", -delta, 0.0, 0.0,
                           "", d.company_id, fac.entity_id,
                           reason="unattributed_external_exit")
            gaps = getattr(self, "distributor_stock_gaps", None)
            if gaps is None:
                gaps = self.distributor_stock_gaps = []
            gaps.append({"day": int(getattr(self, "day", 0)),
                         "town": d.town, "good": d.good,
                         "link": "external_exit", "qty": -delta,
                         "reason": "unattributed_external_exit",
                         "facility_id": fac.entity_id})
            if d.stock <= 0:
                d.cost_basis = 0.0
        fac.capacity[d.good] = max(
            self._dist_capacity_rule(d),
            float(fac.stock.get(d.good, 0.0)))


    # -- BA2 producer finished-stock (all 9 market goods) --
    def _producer_facility(self, op, reg=None):
        from world_sim.construction import producer_facility_for
        owner = ""
        if reg is not None:
            comp = reg.company_for_source(op.entity_id)
            if comp is not None:
                owner = comp.entity_id
        return producer_facility_for(self.cw, op, owner_id=owner)

    def _producer_row(self, town, good, link, qty, price,
                      buyer_id, seller_id, seller_op_id,
                      facility_id, reason="", refused=0.0,
                      **extra):
        rows = getattr(self, "producer_stock_rows", None)
        if rows is None:
            rows = self.producer_stock_rows = []
        row = {"day": int(getattr(self, "day", 0)),
               "town": town, "good": good, "link": link,
               "qty": float(qty), "price": float(price or 0.0),
               "amount": float(qty) * float(price or 0.0),
               "buyer_id": str(buyer_id or ""),
               "seller_id": str(seller_id or ""),
               "seller_op_id": str(seller_op_id or ""),
               "facility_id": str(facility_id or ""),
               "reason": str(reason or ""),
               "refused": float(refused)}
        row.update(extra)
        rows.append(row)
        return row

    def _producer_gap(self, town, good, link, qty, reason,
                      facility_id, seller_op_id=""):
        gaps = getattr(self, "producer_stock_gaps", None)
        if gaps is None:
            gaps = self.producer_stock_gaps = []
        gaps.append({"day": int(getattr(self, "day", 0)),
                     "town": town, "good": good, "link": link,
                     "qty": float(qty), "reason": reason,
                     "facility_id": str(facility_id or ""),
                     "seller_op_id": str(seller_op_id or "")})

    @staticmethod
    def _producer_backed(fac, good):
        """Basis-backed stock: production (bought ledger) +
        recycled - sold - loss. Stock above this is basis-less
        (migrated/forged/restored without production row) and
        is refused sale, never sold at an invented price."""
        return (float((getattr(fac, "bought", None) or {})
                      .get(good, 0.0))
                + float((getattr(fac, "recycled", None) or {})
                        .get(good, 0.0))
                - float((getattr(fac, "sold", None) or {})
                        .get(good, 0.0))
                - float((getattr(fac, "loss", None) or {})
                        .get(good, 0.0)))

    def _producer_credit_day(self, op, day, reg):
        """Production credit exactly once/day/op. Measure per
        good (all 9): effective_capacity, today's measured
        supply basis (food incl.; food physical caps still
        bound Phase2-shortage/Phase3 fills, BA9 boundary).
        Credit capped at capacity room; overflow is a named
        loss. Returns (opening, produced, overflow, available)
        where available = basis-backed opening + credited."""
        fac = self._producer_facility(op, reg)
        if fac is None:
            return None
        good = op.output
        stock = float(fac.stock.get(good, 0.0))
        guard = getattr(self, "_producer_credited", None)
        if guard is None:
            guard = self._producer_credited = set()
        if (day, op.entity_id) in guard:
            backed = min(stock, max(
                0.0, self._producer_backed(fac, good)))
            return (stock, 0.0, 0.0, backed)
        guard.add((day, op.entity_id))
        opening = stock
        produced = max(0.0, float(op.effective_capacity))
        room = max(0.0, float(fac.capacity.get(good, 0.0))
                   - stock)
        credited = min(produced, room)
        overflow = produced - credited
        fac.bought[good] = (float(fac.bought.get(good, 0.0))
                            + produced)
        if credited > 0:
            fac.stock[good] = stock + credited
        if overflow > 0:
            fac.loss[good] = (float(fac.loss.get(good, 0.0))
                              + overflow)
        self._producer_row(
            op.town, good, "production", produced, 0.0,
            fac.owner_id, fac.owner_id, op.entity_id,
            fac.entity_id,
            reason="capacity_overflow" if overflow > TOL else "",
            refused=overflow, credited=credited,
            opening=opening)
        if overflow > TOL:
            self._producer_gap(op.town, good, "production",
                               overflow, "capacity_overflow",
                               fac.entity_id, op.entity_id)
        stock = float(fac.stock.get(good, 0.0))
        backed = min(stock, max(
            0.0, self._producer_backed(fac, good)))
        return (opening, produced, overflow, backed)

    def _producer_debit(self, op_id, town, good, qty, price,
                        buyer_id, link, reason=""):
        """Sale debit exactly once per channel, debit = qty
        credited to buyer. Sell past basis-backed available
        derates + named gap, never negative, never basis-less."""
        qty = float(qty)
        if qty <= 0 or getattr(self, "_ba2_off", False):
            return 0.0
        op = self.cw.operations.get(op_id)
        if op is not None:
            fac = self._producer_facility(op)
        else:
            fac = self.cw.facilities.get(
                f"{op_id}:producer:{good}")
        if fac is None:
            self._producer_gap(town, good, link, qty,
                               "producer_facility_missing", "",
                               op_id)
            return 0.0
        stock = float(fac.stock.get(good, 0.0))
        backed = min(stock, max(
            0.0, self._producer_backed(fac, good)))
        take = min(qty, backed)
        refused = qty - take
        if take > 0:
            fac.stock[good] = stock - take
            fac.sold[good] = (float(fac.sold.get(good, 0.0))
                              + take)
        self._producer_row(
            town, good, link, take, price, buyer_id,
            fac.owner_id, op_id, fac.entity_id,
            reason=reason or (
                "basis_less_refused"
                if refused > TOL and stock > backed + TOL
                else "empty_refused" if refused > TOL else ""),
            refused=refused)
        if refused > TOL:
            self._producer_gap(
                town, good, link, refused,
                "basis_less_refused"
                if stock > backed + TOL else "empty_refused",
                fac.entity_id, op_id)
        return take

    def _producer_loss(self, op, qty, link, reason):
        fac = self._producer_facility(op)
        if fac is None or qty <= 0:
            return 0.0
        good = op.output
        stock = float(fac.stock.get(good, 0.0))
        take = min(float(qty), max(0.0, stock))
        if take > 0:
            fac.stock[good] = stock - take
            fac.loss[good] = (float(fac.loss.get(good, 0.0))
                              + take)
        self._producer_row(op.town, good, link, take, 0.0, "",
                           fac.owner_id, op.entity_id,
                           fac.entity_id, reason=reason)
        return take

    def _producer_stage_debit(self, town, good, qty, link,
                              buyer_id, price=0.0):
        """Transport/border staging debit: allocation pro-rata
        over producer facilities in town/good by held stock
        (entity_id order, last absorbs rounding), each named
        op debited exactly once. staged_flow stays guard."""
        qty = float(qty)
        if qty <= 0 or getattr(self, "_ba2_off", False):
            return 0.0
        facs = sorted(
            (f for f in self.cw.facilities.values()
             if f.kind == "producer" and f.town == town
             and f.status == "operating"
             and float(f.stock.get(good, 0.0)) > 0),
            key=lambda f: f.entity_id)
        total = sum(float(f.stock.get(good, 0.0)) for f in facs)
        if total <= 0:
            self._producer_gap(town, good, link, qty,
                               "producer_stock_empty", "")
            return 0.0
        want = min(qty, total)
        debited = 0.0
        for i, fac in enumerate(facs):
            if i == len(facs) - 1:
                share = want - debited
            else:
                share = (want * float(fac.stock.get(good, 0.0))
                         / total)
            if share <= 0:
                continue
            op_id = fac.entity_id.split(":producer:")[0]
            debited += self._producer_debit(
                op_id, town, good, share, price, buyer_id, link)
        if qty - debited > TOL:
            self._producer_gap(town, good, link, qty - debited,
                               "stage_refused", "")
        return debited

    def _successor_retail(self, town, good, day, items, reg) -> float:
        """Store -> household retail, atomic (register 6138).

        Step-position table, accepted by name as the priority
        (6127(3)): the base chain runs before the market --
        budgets family_day, housing/property/vehicles/shares
        debits all have priority in fact -- then this leg takes
        live family cash inside the market step, pre-wage and
        pre-fund credit (HouseholdCashWorld credits land after
        the base chain, and its food store payment lands after
        this leg). No queue object, no pre-reserve.

        Qty per store facility, facilities in entity_id order:
        min(opening shelf, remaining household today item,
        funded town family cash / (price + unit tax)). Price is
        the recorded store weighted-average basis + 0. Tax
        incidence (6139): final consumption taxed once,
        buyer-borne on top at the live _transfer total rate for
        this town, read through the same rate source _transfer
        reads, credited through the same tier split to the
        town's own treasuries. The store credit stays basis
        exact, so the store nets 0 and handling is funded once;
        _transfer and backstops stay forbidden here (direct
        family-to-store plus a named tax term, never a company
        transfer), and food reimbursement stays untaxed this
        lane. Payers reuse the
        food spread arithmetic verbatim (household_cash
        _family_payers_for_town: town families by entity_id,
        each paying min(cash, remaining)), with only the
        all-or-event gate replaced by the funded cap computed
        before any debit. The unfunded remainder stays on the
        shelf with an exact event row; credit limit 0, no debt
        object. Retail qty leaves the world as named household
        consumption (no inventory object v1). Returns the
        total item cut.
        """
        if getattr(self, "_successor_off", False) or getattr(
                self, "_successor_retail_off", False):
            return 0.0
        item = None
        for _it in items:
            if _it[0] == "household" and _it[2] == "today":
                item = _it
                break
        if item is None or float(item[1]) <= 0:
            return 0.0
        housing = self._find_obj("HousingWorld")
        if housing is None:
            return 0.0
        stores = sorted(
            (f for f in self.cw.facilities.values()
             if f.town == town and f.kind == "store"
             and f.status == "operating"
             and float(f.stock.get(good, 0.0)) > 0),
            key=lambda f: f.entity_id)
        if not stores:
            return 0.0
        fams = sorted(
            (f for f in (getattr(housing, "families", {}) or {}).values()
             if str(getattr(f, "town", "")) == str(town)),
            key=lambda f: str(getattr(f, "entity_id", "")))
        budgets = getattr(getattr(housing, "fam", None), "budgets", None)
        total_cut = 0.0
        for store in stores:
            if float(item[1]) <= 0:
                break
            shelf = float(store.stock.get(good, 0.0))
            basis = float((getattr(store, "cost_basis", None)
                           or {}).get(good, 0.0))
            if basis <= 0:
                gaps = getattr(self, "successor_gaps", None)
                if gaps is None:
                    gaps = self.successor_gaps = []
                gaps.append({
                    "day": day, "town": town, "good": good,
                    "facility_id": store.entity_id, "stock": shelf,
                    "reason": "basis-less shelf refused retail sale"})
                continue
            owner = reg.companies.get(store.owner_id)
            if owner is None:
                continue
            item_before = float(item[1])
            wanted = min(shelf, item_before)
            town_cash = sum(max(0.0, float(getattr(f, "cash", 0.0)))
                            for f in fams)
            # Live rate at charge time (6139); the funded bound
            # includes the tax, computed before any debit, so
            # the water-fill still completes and the unfunded
            # event stays exact. A cap on basis alone would
            # over-debit families when cash binds.
            total_rate, rates = self._tax_rate_total(town)
            unit_total = basis * (1.0 + total_rate)
            qty = (min(wanted, town_cash / unit_total)
                   if town_cash > 0 else 0.0)
            amount = qty * basis
            tax_due = amount * total_rate
            if amount + tax_due > town_cash:
                qty = town_cash / unit_total
                amount = qty * basis
                tax_due = amount * total_rate
            due = amount + tax_due
            unfunded = wanted - qty
            if unfunded > 1e-9:
                rows = getattr(self, "successor_unfunded", None)
                if rows is None:
                    rows = self.successor_unfunded = []
                rows.append({
                    "day": day, "town": town, "good": good,
                    "facility_id": store.entity_id,
                    "qty": unfunded, "wanted": wanted,
                    "funded_qty": qty, "price": basis,
                    "unit_tax": basis * total_rate})
            if qty <= 0:
                continue
            # BA3 (6423): family-measure retail allocated
            # members-pro-rata, order-independent; each
            # family pays min(cash, share), unpaid share is
            # a named payable, never re-spread by entity
            # order. Off restores the entity-order spread.
            payers = []
            if getattr(self, "_ba3_off", False):
                remaining = float(due)
                for fam in fams:
                    if remaining <= 0:
                        break
                    cash = float(getattr(fam, "cash", 0.0))
                    if cash <= 0:
                        continue
                    pay = min(cash, remaining)
                    payers.append((fam, pay))
                    remaining -= pay
            else:
                from world_sim.entity_purse import (
                    accumulate_unpaid, allocate)
                # 6430 buyer assignment: cash-desc capacity
                # sequential, entity_id tiebreak, payable
                # residual only after all cash exhausted.
                _paid_by = {str(getattr(f, "entity_id", "")): 0.0
                            for f in fams}
                _remaining = float(due)
                for fam in sorted(fams, key=lambda f: (
                        -float(getattr(f, "cash", 0.0)),
                        str(getattr(f, "entity_id", "")))):
                    if _remaining <= 1e-12:
                        break
                    _fid = str(getattr(fam, "entity_id", ""))
                    _pay = min(max(0.0, float(getattr(
                        fam, "cash", 0.0))), _remaining)
                    _paid_by[_fid] = _pay
                    _remaining -= _pay
                shares = dict(_paid_by)
                if _remaining > 1e-12 and fams:
                    _first = min(fams, key=lambda f: str(
                        getattr(f, "entity_id", "")))
                    shares[str(getattr(
                        _first, "entity_id", ""))] += _remaining
                for fam in fams:
                    share = shares.get(
                        str(getattr(fam, "entity_id", "")), 0.0)
                    if share <= 0:
                        continue
                    pay = min(
                        max(0.0, float(getattr(fam, "cash", 0.0))),
                        share)
                    if pay > 0:
                        payers.append((fam, pay))
                    accumulate_unpaid(
                        self, due=share, paid=pay,
                        debtor_class="family",
                        debtor_id=str(getattr(
                            fam, "entity_id", "")),
                        creditor_class="company",
                        creditor_id=str(getattr(
                            owner, "entity_id", "")),
                        kind="successor_retail",
                        incurred_day=int(day),
                        source_leg_id=(
                            f"ba3:retail:{town}:{good}:"
                            f"{getattr(fam, 'entity_id', '')}"),
                        town=str(town))
            payments = getattr(self, "successor_retail_payments", None)
            if payments is None:
                payments = self.successor_retail_payments = []
            paid = 0.0
            tax = 0.0
            for fam, pay in payers:
                # Each family bears the tax on its own share:
                # store share proportional, tax the remainder,
                # so store + tax == the family debit exact and
                # the ledger rows chain before -> mid -> after.
                store_share = pay * amount / due if due > 0 else 0.0
                tax_share = pay - store_share
                paid += store_share
                tax += tax_share
                before = float(fam.cash)
                fam.cash -= pay
                payments.append({
                    "day": day, "town": town, "good": good,
                    "facility_id": store.entity_id,
                    "family_id": str(getattr(fam, "entity_id", "")),
                    "amount": store_share, "tax_amount": tax_share,
                    "total": pay, "balance_before": before,
                    "balance_mid": before - store_share,
                    "balance_after": float(fam.cash)})
                # 6127(5), S2 term only, one writer here: the
                # retail debit enters the family budget spending
                # term. The whole-family identity stays open
                # pre-existing and is never claimed here.
                budget = (budgets.household.get(fam.entity_id)
                          if budgets is not None else None)
                if budget is None:
                    gaps = getattr(self, "successor_gaps", None)
                    if gaps is None:
                        gaps = self.successor_gaps = []
                    gaps.append({
                        "day": day, "town": town, "good": good,
                        "facility_id": store.entity_id,
                        "reason": "retail payer has no budget record"})
                else:
                    # Spending carries the whole debit (6139);
                    # the tax stays distinguishable by kind.
                    budget.spending_total += pay
                    budget.spending_by_kind["successor_retail"] = (
                        budget.spending_by_kind.get(
                            "successor_retail", 0.0) + store_share)
                    budget.spending_by_kind["successor_retail_tax"] = (
                        budget.spending_by_kind.get(
                            "successor_retail_tax", 0.0) + tax_share)
            owner.cash += paid
            # Tax to the town's own tiers through the one split;
            # skipped shares loud, never defaulted, never
            # rounded to the store. Money creation HELD: the
            # tax debited families above, it is not minted.
            tier_credits, tier_skipped = (
                self._pay_tax_split(town, "successor_retail_tax",
                                    paid, rates)
                if tax > 0.0 else ({}, {}))
            store.stock[good] = shelf - qty
            if store.stock[good] <= 1e-12:
                store.stock[good] = 0.0
                # An empty shelf carries no basis; the next
                # wholesale refill sets it fresh at that price.
                store.cost_basis[good] = 0.0
            store.sold[good] = store.sold.get(good, 0.0) + qty
            store.trade_sold_amount += paid
            item[1] = item_before - qty
            total_cut += qty
            _key = (town, str(store.entity_id))
            self.household_store_purchases[_key] = (
                self.household_store_purchases.get(_key, 0.0) + paid)
            self.household_store_purchases_by_town[town] = (
                self.household_store_purchases_by_town.get(town, 0.0)
                + paid)
            by_good = getattr(
                self, "household_store_purchases_by_good", None)
            if by_good is None:
                by_good = self.household_store_purchases_by_good = {}
            _gkey = (town, str(store.entity_id), good)
            by_good[_gkey] = by_good.get(_gkey, 0.0) + paid
            self.successor_sales.append({
                "day": day, "town": town, "good": good,
                "link": "store_to_household",
                "qty": qty, "price": basis, "amount": paid,
                "tax": tax, "seller_received": paid,
                "family_debit": paid + tax,
                "tier_rates": dict(rates),
                "tier_credits": dict(tier_credits),
                "tier_skipped": dict(tier_skipped),
                "delivery_credit": 0.0, "handling": 0.0,
                "buyer_id": "household",
                "seller_id": store.owner_id,
                "facility_id": store.entity_id,
                "consumed": qty,
                "unfunded_qty": max(0.0, unfunded),
                "item_before": item_before,
                "item_after": float(item[1]),
                "shelf_before": shelf,
                "shelf_after": float(store.stock[good]),
                "basis_before": basis,
                "basis_after": float(
                    (getattr(store, "cost_basis", None) or {}).get(
                        good, 0.0)),
                "competence": self._competence(town)})
        return total_cut

    # -- successor contracts (register 6160-6166) --------------------
    # Rolling accrual with a cure period: one lot of daily_share a
    # day for 60 accrual days, the tranche claims undelivered
    # accrued to date (arrears catch-up; a future lot does not
    # exist yet, so borrowing is impossible), and liability is
    # decided once when a lot matures at the end of d+CURE. The
    # contract reserves nothing and holds no stock across a day
    # boundary -- v1 is price-fixing plus default discipline, not
    # supply security, and reservation stays filed with triggers.
    def _successor_contracts_on(self) -> bool:
        return not getattr(self, "_successor_off", False) \
            and not getattr(self, "_successor_contracts_off", False)

    def _sc_state(self):
        hist = getattr(self, "successor_pair_history", None)
        if hist is None:
            hist = self.successor_pair_history = {}
        marks = getattr(self, "successor_watermarks", None)
        if marks is None:
            marks = self.successor_watermarks = {}
        return hist, marks

    @staticmethod
    def _sc_key(town, good, leg, buyer_id, seller_id):
        return (town, good, leg, buyer_id, seller_id)

    def _sc_live_contract(self, town, good, leg, buyer_id, seller_id):
        for c in self.contracts.values():
            if (getattr(c, "successor", False) and c.status == "live"
                    and c.town == town and c.good == good
                    and getattr(c, "leg", "") == leg
                    and c.buyer_id == buyer_id
                    and c.seller_id == seller_id):
                return c
        return None

    def _sc_record_history(self, key, day, total, spot_qty, spot_price,
                           caps=None):
        hist, _marks = self._sc_state()
        rows = hist.setdefault(key, [])
        rows.append({
            "day": int(day), "total": float(total),
            "spot_qty": float(spot_qty),
            "spot_price": (None if spot_price is None
                           else float(spot_price)),
            "spot_dollars": float(spot_qty) * float(spot_price or 0.0),
            # ordered = take, price_below True at clearing / basis
            # construction: both gates are vacuous pre-contract and
            # the teeth are 5 fulfilled days in 30 (6143). Filed
            # honest rather than dressed up as discrimination.
            "ordered": float(total), "price_below": True,
            "caps": dict(caps or {})})

    def _sc_sync_identity(self, c) -> None:
        lots = getattr(c, "lots", []) or []
        c.delivered = sum(l["delivered"] for l in lots)
        c.seller_missed = sum(l["arrears"] for l in lots)
        c.buyer_missed = sum(l["buyer_late"] for l in lots)
        c.breached = c.seller_missed + c.buyer_missed
        unmatured = sum(l["qty"] - l["delivered"] for l in lots
                        if not l["matured"])
        unaccrued = c.volume - sum(l["qty"] for l in lots)
        if c.status == "live":
            c.released = 0.0
            c.outstanding = unaccrued + unmatured
        else:
            c.released_unaccrued = unaccrued
            c.released_unmatured = unmatured
            c.released = unaccrued + unmatured
            c.outstanding = 0.0

    def _sc_plan_tranche(self, c, day, buyer_capacity, seller_avail,
                         called=True):
        """Accrue today (or count a tail day), allocate buyer
        capacity in named priority -- matured seller arrears, then
        unmatured oldest first, then buyer-late -- and return
        (qty, deliveries). Plain FIFO would let a buyer-late lot
        eat the spike that should have cured a seller breach."""
        if day <= c.start_day + CONTRACT_TERM_DAYS - 1:
            c.booked_days += 1
            c.lots.append({
                "d": int(day), "qty": float(c.daily_share),
                "delivered": 0.0, "funded_ceiling": 0.0,
                "matured": False, "arrears": 0.0, "buyer_late": 0.0,
                "arrears_at_maturity": 0.0,
                "buyer_late_at_maturity": 0.0,
                "late_delivered": 0.0, "completed_day": None})
        else:
            c.tail_days += 1
        if called:
            c.called_days += 1
        else:
            c.not_called_days += 1
        undelivered = sum(l["qty"] - l["delivered"] for l in c.lots)
        segs = ([(l, "arrears", l["arrears"]) for l in c.lots
                 if l["matured"] and l["arrears"] > 1e-9]
                + [(l, "unmatured", l["qty"] - l["delivered"])
                   for l in c.lots if not l["matured"]
                   and l["qty"] - l["delivered"] > 1e-9]
                + [(l, "buyer_late", l["buyer_late"]) for l in c.lots
                   if l["matured"] and l["buyer_late"] > 1e-9])
        remaining_bc = max(0.0, float(buyer_capacity))
        funded = []
        for lot, bucket, rem in segs:
            f = min(rem, remaining_bc)
            remaining_bc -= f
            funded.append(f)
            if bucket == "unmatured":
                # Per-lot funded ceiling: the seller is only ever
                # liable for demand the buyer demonstrably could
                # have taken at one moment.
                lot["funded_ceiling"] = min(
                    lot["qty"], max(lot["funded_ceiling"],
                                    lot["delivered"] + f))
        remaining_s = max(0.0, float(seller_avail))
        deliveries = []
        qty = 0.0
        for (lot, bucket, _rem), f in zip(segs, funded):
            x = min(f, remaining_s)
            remaining_s -= x
            qty += x
            if x > 0:
                deliveries.append((lot, bucket, x))
        c._pending_tranche = {
            "day": int(day), "qty": float(qty),
            "undelivered_accrued_before": float(undelivered),
            "buyer_capacity": float(buyer_capacity),
            "seller_avail": float(seller_avail), "called": bool(called)}
        return qty, deliveries

    def _sc_apply_deliveries(self, c, day, deliveries, spot_price):
        qty = 0.0
        for lot, bucket, x in deliveries:
            lot["delivered"] += x
            qty += x
            if bucket == "arrears":
                lot["arrears"] -= x
                lot["late_delivered"] += x
            elif bucket == "buyer_late":
                lot["buyer_late"] -= x
                lot["late_delivered"] += x
            if (lot["qty"] - lot["delivered"] <= 1e-9
                    and lot["completed_day"] is None):
                lot["completed_day"] = int(day)
        if qty > 0:
            c.delivery_days += 1
            if spot_price and abs(c.price - spot_price) > 1e-9:
                c.nonrelabel_days += 1
            c.contract_vs_spot += qty * (
                c.price - (spot_price or c.price))
        else:
            c.zero_days += 1
        row = getattr(c, "_pending_tranche", None) or {
            "day": int(day), "qty": float(qty),
            "undelivered_accrued_before": float(qty), "called": True}
        row["qty"] = float(qty)
        row["spot_price"] = spot_price
        c.tranche_rows.append(row)
        c._pending_tranche = None
        self._sc_sync_identity(c)

    def _sc_fee(self, c, day, payer, payee, kind, missed_qty,
                lot_d=None, window=None):
        """Successor floored fee path (6161). Cash is read here, and
        callers assess only after that day's leg settlement, so the
        tranche that might have cured the lot has already moved.
        Unpaid is recorded exact and never collected later; no
        credit object, no government sink, no minted cash."""
        rate = (CONTRACT_BREACH_FEE_RATE if kind == "breach_fee"
                else CONTRACT_SHORTFALL_FEE_RATE)
        fee = rate * float(missed_qty) * c.price
        if fee <= 0 or payer is None or payee is None:
            return None
        paid = min(fee, max(0.0, float(payer.cash)))
        payer.cash -= paid
        payee.cash += paid
        for d in self.distributors.values():
            if d.company_id == getattr(payer, "entity_id", None):
                d.cash_ledger -= paid
            if d.company_id == getattr(payee, "entity_id", None):
                d.cash_ledger += paid
        if kind == "breach_fee":
            self.mkt_breach_fees_total += paid
            c.breach_fees_paid += paid
        else:
            self.mkt_shortfall_fees_total += paid
            c.shortfall_fees_paid += paid
        c.fees_unpaid_total += fee - paid
        row = {
            "day": int(day), "kind": kind, "town": c.town,
            "good": c.good, "leg": c.leg, "contract_id": c.contract_id,
            "payer_id": getattr(payer, "entity_id", ""),
            "payee_id": getattr(payee, "entity_id", ""),
            "lot_d": lot_d, "window": window,
            "missed_qty": float(missed_qty),
            "fee_base_qty": float(missed_qty),
            "contract_price": float(c.price),
            "fee_assessed": float(fee), "paid": float(paid),
            "unpaid": float(fee - paid), "tax": 0.0,
            "net": float(paid), "tier_rates": {},
            "tier_credits": {}, "tier_skipped": {},
            "exemption_disabled": False}
        rows = getattr(self, "transfer_tax_rows", None)
        if rows is None:
            rows = self.transfer_tax_rows = []
        rows.append(row)
        self._penalty_log.append({
            "day": int(day), "kind": kind,
            "payer": row["payer_id"], "payer_name": "",
            "payee": row["payee_id"], "payee_name": "",
            "amount": float(paid), "fee_assessed": float(fee),
            "unpaid": float(fee - paid),
            "contract_id": c.contract_id, "good": c.good,
            "town": c.town})
        return row

    def _sc_assess_window(self, c, w, day, buyer_comp, seller_comp):
        if any(r["window"] == w for r in c.window_rows):
            return
        lots = [l for l in c.lots
                if (l["d"] - c.start_day) // WINDOW_DAYS == w]
        share = sum(l["qty"] for l in lots)
        ordered = sum(r["ordered"] for r in c.credit_rows
                      if r["window"] == w)
        required = CONTRACT_MIN_ORDER_SHARE * share
        row = {"window": int(w), "day": int(day), "share": float(share),
               "ordered": float(ordered), "fee": 0.0, "paid": 0.0,
               "unpaid": 0.0}
        if share > 0 and ordered < required - 1e-9:
            fee_row = self._sc_fee(
                c, day, buyer_comp, seller_comp, "shortfall_fee",
                required - ordered, window=int(w))
            if fee_row is not None:
                row.update(fee=fee_row["fee_assessed"],
                           paid=fee_row["paid"],
                           unpaid=fee_row["unpaid"])
                c.window_firings += 1
        c.window_rows.append(row)

    def _sc_finalize(self, c, cause, day):
        c.end_cause = cause
        c.end_actual = int(day)
        c.status = {"breach_termination": "terminated",
                    "death": "terminated",
                    "declined_band": "declined"}.get(cause, "expired")
        self._sc_sync_identity(c)
        _hist, marks = self._sc_state()
        if cause not in ("death", "renewed"):
            marks[self._sc_key(c.town, c.good, c.leg,
                               c.buyer_id, c.seller_id)] = int(day)
        self.events.append(
            f"Day {day}: successor contract {c.contract_id} ends "
            f"({cause}, {c.leg} {c.good}); delivered "
            f"{c.delivered:.2f} of {c.volume:.2f}.")

    def _sc_close_day(self, c, day, buyer_comp, seller_comp, reg):
        """Maturity, fees, buyer windows, breach count, and close,
        in that order and only after the leg has settled."""
        for lot in c.lots:
            if not lot["matured"] and lot["d"] + CONTRACT_CURE_DAYS == day:
                lot["matured"] = True
                undelivered = lot["qty"] - lot["delivered"]
                lot["arrears"] = min(
                    undelivered,
                    max(0.0, lot["funded_ceiling"] - lot["delivered"]))
                lot["buyer_late"] = undelivered - lot["arrears"]
                lot["arrears_at_maturity"] = lot["arrears"]
                lot["buyer_late_at_maturity"] = lot["buyer_late"]
                w = (lot["d"] - c.start_day) // WINDOW_DAYS
                c.credit_rows.append({
                    "lot_d": lot["d"], "window": int(w),
                    "ordered": float(lot["funded_ceiling"])})
                if lot["arrears"] > 1e-9:
                    row = self._sc_fee(
                        c, day, seller_comp, buyer_comp, "breach_fee",
                        lot["arrears"], lot_d=lot["d"])
                    if row is not None:
                        c.fee_rows.append(row)
        c.max_arrears = max(
            c.max_arrears, sum(l["arrears"] for l in c.lots))
        for w in (0, 1):
            lots = [l for l in c.lots
                    if (l["d"] - c.start_day) // WINDOW_DAYS == w]
            if len(lots) == WINDOW_DAYS and all(
                    l["matured"] for l in lots):
                self._sc_assess_window(c, w, day, buyer_comp, seller_comp)
        if sum(l["arrears"] for l in c.lots) > 1e-9:
            c.breaches += 1
            c.breach_days.append(int(day))
        self._sc_sync_identity(c)
        if c.breaches >= CONTRACT_BREACHES_TO_TERMINATE:
            self._sc_finalize(c, "breach_termination", day)
            return
        if (day >= c.start_day + CONTRACT_TERM_DAYS - 1
                and c.lots
                and all(l["matured"] or l["qty"] - l["delivered"] <= 1e-9
                        for l in c.lots)):
            for lot in c.lots:
                if not any(r["lot_d"] == lot["d"]
                           for r in c.credit_rows):
                    c.credit_rows.append({
                        "lot_d": lot["d"],
                        "window": int((lot["d"] - c.start_day)
                                      // WINDOW_DAYS),
                        "ordered": float(lot["funded_ceiling"])})
            for w in (0, 1):
                self._sc_assess_window(c, w, day, buyer_comp, seller_comp)
            self._sc_expire_or_renew(c, day, reg)

    def _sc_spot_vwap(self, rows, day, after=None):
        recent = [r for r in rows if day - WINDOW_DAYS < r["day"] <= day
                  and r["spot_qty"] > 0
                  and (after is None or r["day"] > after)]
        qty = sum(r["spot_qty"] for r in recent)
        if qty <= 0:
            return None, 0.0, []
        return (sum(r["spot_dollars"] for r in recent) / qty, qty,
                [r["day"] for r in recent])

    def _sc_expire_or_renew(self, c, day, reg):
        hist, _marks = self._sc_state()
        key = self._sc_key(c.town, c.good, c.leg, c.buyer_id, c.seller_id)
        rows = hist.get(key, [])
        vwap, spot_qty, _days = self._sc_spot_vwap(rows, day)
        trailing = sum(r["total"] for r in rows
                       if day - WINDOW_DAYS < r["day"] <= day)
        uncapped = trailing / WINDOW_DAYS
        share = min(uncapped, c.daily_share)
        moved = (vwap - c.price) / c.price if vwap else None
        c.renewal_probe = {
            "spot_vwap": vwap, "moved": moved,
            "uncapped_share": uncapped, "capped_share": share,
            "trailing_total": trailing, "spot_qty": spot_qty}
        if (vwap is None or share <= 0
                or abs(moved) > CONTRACT_RENEGOTIATION_BAND):
            cause = ("expired_no_spot" if vwap is None else
                     "declined_band" if share > 0 and moved is not None
                     and abs(moved) > CONTRACT_RENEGOTIATION_BAND
                     else "expired_zero_volume")
            self._sc_finalize(c, cause, day)
            return
        buyer = reg.companies.get(c.buyer_id) if reg else None
        seller = reg.companies.get(c.seller_id) if reg else None
        if buyer is None or seller is None:
            self._sc_finalize(c, "expired_no_spot", day)
            return
        self._sc_finalize(c, "renewed", day)
        volume = share * CONTRACT_TERM_DAYS
        new = Contract(
            contract_id=self._next_id("contract"),
            buyer_id=c.buyer_id, buyer_name=buyer.name,
            seller_id=c.seller_id, seller_name=seller.name,
            town=c.town, good=c.good, start_day=day + 1,
            end_day=day + 1 + CONTRACT_TERM_DAYS, price=vwap,
            volume=volume, daily_share=share, outstanding=volume,
            formation_price=vwap, formation_volume=volume,
            window_start=day + 1)
        new.successor = True
        new.leg = c.leg
        new.formed_day = int(day)
        new.prior_term_id = c.contract_id
        new.renewal_record = {
            "prior_share": c.daily_share, "uncapped_share": uncapped,
            "trailing_total": trailing, "spot_qty": spot_qty,
            "moved": moved}
        self.contracts[new.contract_id] = new
        self.events.append(
            f"Day {day}: successor contract {new.contract_id} renews "
            f"{c.contract_id} ({c.leg} {c.good}) at {vwap:.2f}, "
            f"share {share:.3f}.")

    def _sc_terminate_death(self, c, day):
        if c.status == "live":
            self._sc_finalize(c, "death", day)

    def _sc_operating_pair(self, town, good, leg, buyer_id, seller_id, reg):
        if reg is None:
            return False
        buyer = reg.companies.get(buyer_id)
        seller = reg.companies.get(seller_id)
        if buyer is None or seller is None:
            return False
        if buyer.status == "closed" or seller.status == "closed":
            return False
        dist_id = buyer_id if leg == "warehouse" else seller_id
        return any(d.company_id == dist_id and d.town == town
                   and d.good == good and d.status == "operating"
                   for d in self.distributors.values())

    def _form_successor_contracts(self, day, reg):
        """Formation from successor pair history only. Every input
        reads days strictly after the pair-leg watermark inside the
        trailing 30; the divisor stays 30, never prorated, and
        contract days earn nothing because no contract is live
        after a watermark by construction."""
        if reg is None or not self._successor_contracts_on():
            return
        hist, marks = self._sc_state()
        for key, rows in list(hist.items()):
            town, good, leg, buyer_id, seller_id = key
            if self._sc_live_contract(town, good, leg,
                                      buyer_id, seller_id):
                continue
            if not self._sc_operating_pair(town, good, leg,
                                           buyer_id, seller_id, reg):
                continue
            watermark = marks.get(key)
            recent = [r for r in rows
                      if day - WINDOW_DAYS < r["day"] <= day
                      and r["total"] > 0
                      and (watermark is None or r["day"] > watermark)]
            if len(recent) < CONTRACT_MIN_FULFILLED_DAYS:
                continue
            vwap, spot_qty, spot_days = self._sc_spot_vwap(
                rows, day, after=watermark)
            if not vwap:
                continue
            trailing = sum(r["total"] for r in recent)
            volume = trailing / WINDOW_DAYS * CONTRACT_TERM_DAYS
            if volume <= 0:
                continue
            buyer = reg.companies[buyer_id]
            seller = reg.companies[seller_id]
            prior = [c for c in self.contracts.values()
                     if getattr(c, "successor", False)
                     and (c.town, c.good, c.leg, c.buyer_id, c.seller_id)
                     == key]
            c = Contract(
                contract_id=self._next_id("contract"),
                buyer_id=buyer_id, buyer_name=buyer.name,
                seller_id=seller_id, seller_name=seller.name,
                town=town, good=good, start_day=day + 1,
                end_day=day + 1 + CONTRACT_TERM_DAYS, price=vwap,
                volume=volume, daily_share=volume / CONTRACT_TERM_DAYS,
                outstanding=volume, formation_price=vwap,
                formation_volume=volume, window_start=day + 1)
            c.successor = True
            c.leg = leg
            c.formed_day = int(day)
            c.prior_term_id = prior[-1].contract_id if prior else ""
            c.formation_record = {
                "watermark": watermark,
                "earning_days": [r["day"] for r in recent],
                "trailing_qty": trailing, "spot_qty": spot_qty,
                "spot_dollars": sum(r["spot_dollars"] for r in rows
                                    if r["day"] in spot_days),
                "spot_days": spot_days, "spot_vwap": vwap}
            self.contracts[c.contract_id] = c
            self.events.append(
                f"Day {day}: successor contract {c.contract_id} forms "
                f"({leg} {town} {good}): price {vwap:.2f}, volume "
                f"{volume:.1f} over {len(recent)} fulfilled days.")

    def successor_contract_terms(self):
        """Term records in detector shape, grouped by pair-leg."""
        grouped = {}
        for c in self.contracts.values():
            if not getattr(c, "successor", False):
                continue
            key = self._sc_key(c.town, c.good, c.leg,
                               c.buyer_id, c.seller_id)
            grouped.setdefault(key, []).append({
                "contract_id": c.contract_id, "town": c.town,
                "good": c.good, "leg": c.leg, "buyer_id": c.buyer_id,
                "seller_id": c.seller_id, "formed_day": c.formed_day,
                "start_day": c.start_day,
                "end_actual": (c.end_actual if c.end_actual is not None
                               else self.day),
                "end_cause": c.end_cause or "live",
                "status": c.status, "price": c.price,
                "volume": c.volume, "daily_share": c.daily_share,
                "delivered": c.delivered,
                "seller_missed": c.seller_missed,
                "buyer_missed": c.buyer_missed,
                "released": c.released, "outstanding": c.outstanding,
                "booked_days": c.booked_days, "tail_days": c.tail_days,
                "breaches": c.breaches, "breach_days": list(c.breach_days),
                "lots": c.lots, "tranches": c.tranche_rows,
                "fee_rows": c.fee_rows, "credit_rows": c.credit_rows,
                "window_rows": c.window_rows,
                "formation": c.formation_record or None,
                "renewal_of": c.renewal_record or None,
                "prior_term_id": c.prior_term_id})
        for terms in grouped.values():
            terms.sort(key=lambda t: (t["start_day"], t["formed_day"]))
        return grouped


    def _successor_links(self, town, good, day, clearing, reg,
                         dist, dist_comp, residual) -> None:
        """Warehouse -> distributor -> store, buy before sell.

        Buy: same-town self-haul at clearing exactly, delivery
        credit 0, qty = min(buy-need, site-residual warehouse
        stock, facility cap_rem, handled remaining,
        cash/clearing), staff < 2 no buy. Buy-need =
        max(0, operating store cap_rem total - distributor
        stock). Sell: weighted-average basis + BASE_HANDLING,
        qty = min(stock, store cap_rem, store cash/price,
        handled remaining); handled buy+sell <= staff x 200.
        Partial fills only; short cash shrinks qty, never a
        backstop, never credit. Debit == credit per leg
        (seller net + tax == buyer paid) via _transfer.

        Contracts (6164-6166): a live successor contract claims
        first on its leg, up to undelivered accrued to date at the
        contract price, and spot takes the remainder under the
        same caps decremented by the tranche. Clearing None with
        a live contract still evaluates both legs from their caps
        and settles no spot, because an empty market is seller
        shortfall in substance, not a silent skip.
        """
        if getattr(self, "_successor_off", False):
            return
        if dist.status != "operating":
            return
        contracts_on = self._successor_contracts_on()
        fac = self._successor_facility(dist)
        self._successor_reconcile(dist, fac)
        self._successor_sync(dist, fac)
        stores = sorted(
            (f for f in self.cw.facilities.values()
             if f.town == town and f.kind == "store"
             and f.status == "operating"),
            key=lambda f: f.entity_id)
        handled_cap = dist.staff * DISTRIBUTOR_UNITS_PER_STAFF

        def handled_left():
            return max(0.0, handled_cap
                       - getattr(dist, "_handled_today", 0.0))

        def row_extra(contract_id, buyer_id, seller_id, leg, qty, price):
            if not contracts_on:
                return None
            return {"contract_id": contract_id, "buyer_id": buyer_id,
                    "seller_id": seller_id, "good": good, "leg": leg,
                    "qty": float(qty), "unit_price": float(price),
                    "amount": float(qty) * float(price)}

        # --- warehouse -> distributor ---
        if not getattr(self, "_successor_wh_off", False):
            store_cap_rem = sum(
                self.cw.warehouse_capacity_remaining(f, good)
                for f in stores)
            buy_need = max(0.0, store_cap_rem - dist.stock)
            warehouses = sorted(
                (f for f in self.cw.facilities.values()
                 if f.town == town and f.kind == "warehouse"
                 and f.status == "operating"),
                key=lambda f: f.entity_id)
            residual_left = {
                f.entity_id: float(residual.get(f.entity_id, 0.0))
                for f in warehouses}
            wh_flow = {f.entity_id: [0.0, 0.0] for f in warehouses}
            wh_caps = {}

            def settle_buy(wh, seller, qty, price, contract_id):
                nonlocal buy_need
                if qty <= 0:
                    return 0.0
                # WAC contamination guard: buying into
                # basis-less stock dilutes zero basis into an
                # invented average. Refuse, gap named;
                # recorded-basis migration is the only cure.
                if (dist.stock > 0
                        and float(getattr(dist, "cost_basis", 0.0)) <= 0
                        and not getattr(
                            self, "_successor_migration_basis_off",
                            False)):
                    gaps = getattr(self, "successor_gaps", None)
                    if gaps is None:
                        gaps = self.successor_gaps = []
                    gaps.append({
                        "day": day, "town": town, "good": good,
                        "distributor_id": dist.company_id,
                        "stock": dist.stock,
                        "reason": "basis-less stock refused "
                                  "warehouse buy"})
                    return 0.0
                basis_before = float(getattr(dist, "cost_basis", 0.0))
                stock_before = dist.stock
                paid, tax = self._transfer(
                    dist_comp, seller, qty * price, town,
                    "successor_warehouse_sale",
                    row_extra=row_extra(contract_id, dist.company_id,
                                        wh.owner_id, "warehouse",
                                        qty, price))
                if paid <= 0:
                    return 0.0
                qty = paid / price
                wh.stock[good] = float(wh.stock.get(good, 0.0)) - qty
                wh.sold[good] = wh.sold.get(good, 0.0) + qty
                wh.trade_sold_amount += paid - tax
                fac.stock[good] = float(fac.stock.get(good, 0.0)) + qty
                fac.bought[good] = fac.bought.get(good, 0.0) + qty
                fac.trade_bought_amount += paid
                # Epsilon guard: stock_before can sit at
                # -qty (fp residue), denominator 0.
                _den = stock_before + qty
                dist.cost_basis = (
                    (stock_before * basis_before + qty * price)
                    / _den if _den > 1e-12 else basis_before)
                basis_map = getattr(fac, "cost_basis", None)
                if basis_map is None:
                    basis_map = fac.cost_basis = {}
                basis_map[good] = dist.cost_basis
                dist.bought_total += qty
                dist.bought_value += qty * price
                dist.cash_ledger -= paid
                dist.handled_total += qty
                setattr(dist, "_handled_today",
                        getattr(dist, "_handled_today", 0.0) + qty)
                buy_need = max(0.0, buy_need - qty)
                residual_left[wh.entity_id] = max(
                    0.0, residual_left[wh.entity_id] - qty)
                self._successor_sync(dist, fac)
                row = {
                    "day": day, "town": town, "good": good,
                    "link": "warehouse_to_distributor",
                    "qty": qty, "price": price, "amount": paid,
                    "tax": tax, "seller_received": paid - tax,
                    "delivery_credit": 0.0, "handling": 0.0,
                    "buyer_id": dist.company_id,
                    "seller_id": wh.owner_id,
                    "basis_before": basis_before,
                    "basis_after": dist.cost_basis,
                    "competence": self._competence(town)}
                if contracts_on:
                    row["contract_id"] = contract_id
                self.successor_sales.append(row)
                return qty

            live_wh = []
            if contracts_on:
                for wh in warehouses:
                    seller = (reg.companies.get(wh.owner_id)
                              if reg is not None else None)
                    c = self._sc_live_contract(
                        town, good, "warehouse", dist.company_id,
                        wh.owner_id)
                    if c is None or day < c.start_day:
                        continue
                    if seller is None or seller.status == "closed":
                        self._sc_terminate_death(c, day)
                        continue
                    cap_rem = max(0.0, max(
                        2.0 * DISTRIBUTOR_UNITS_PER_STAFF,
                        dist.staff * DISTRIBUTOR_UNITS_PER_STAFF)
                        - dist.stock)
                    caps = {
                        "buy_need": buy_need, "facility_room": cap_rem,
                        "handling": (handled_left() if dist.staff
                                     >= DISTRIBUTOR_MIN_STAFF else 0.0)}
                    wh_caps[wh.entity_id] = dict(caps)
                    capacity = min(
                        list(caps.values())
                        + [max(0.0, float(dist_comp.cash) / c.price)])
                    # 6439: live contract claims first on seller
                    # stock (docstring above); site-priority
                    # residual caps spot only. BA3-off parent
                    # exact residual form.
                    avail = float(wh.stock.get(good, 0.0))
                    if self._ba3_off:
                        avail = min(residual_left[wh.entity_id],
                                    avail)
                    qty, deliveries = self._sc_plan_tranche(
                        c, day, capacity, avail,
                        called=clearing is not None)
                    settled = settle_buy(wh, seller, qty, c.price,
                                         c.contract_id)
                    if settled < qty - 1e-9:
                        # Cash capacity makes this fp-only; trim the
                        # lot deliveries rather than book unpaid units.
                        excess = qty - settled
                        for i in range(len(deliveries) - 1, -1, -1):
                            lot, bucket, x = deliveries[i]
                            cut = min(x, excess)
                            deliveries[i] = (lot, bucket, x - cut)
                            excess -= cut
                    self._sc_apply_deliveries(c, day, deliveries, clearing)
                    wh_flow[wh.entity_id][0] += settled
                    live_wh.append((wh, seller, c))
            if (clearing is not None and clearing > 0
                    and dist.staff >= DISTRIBUTOR_MIN_STAFF):
                for wh in warehouses:
                    if buy_need <= 0 or handled_left() <= 0:
                        break
                    cap_rem = max(0.0, max(
                        2.0 * DISTRIBUTOR_UNITS_PER_STAFF,
                        dist.staff * DISTRIBUTOR_UNITS_PER_STAFF)
                        - dist.stock)
                    wh_caps.setdefault(wh.entity_id, {
                        "buy_need": buy_need, "facility_room": cap_rem,
                        "handling": handled_left()})
                    qty = min(
                        buy_need, cap_rem, handled_left(),
                        residual_left[wh.entity_id],
                        float(wh.stock.get(good, 0.0)),
                        max(0.0, float(dist_comp.cash) / clearing))
                    if qty <= 0:
                        continue
                    seller = (reg.companies.get(wh.owner_id)
                              if reg is not None else None)
                    if seller is None:
                        continue
                    wh_flow[wh.entity_id][1] += settle_buy(
                        wh, seller, qty, clearing, "")
            if contracts_on:
                for wh in warehouses:
                    tranche, spot = wh_flow[wh.entity_id]
                    self._sc_record_history(
                        self._sc_key(town, good, "warehouse",
                                     dist.company_id, wh.owner_id),
                        day, tranche + spot, spot, clearing,
                        wh_caps.get(wh.entity_id))
                for _wh, seller, c in live_wh:
                    if c.status == "live":
                        self._sc_close_day(c, day, dist_comp, seller, reg)

        # --- distributor -> store ---
        if getattr(self, "_successor_store_off", False):
            return
        basis = float(getattr(dist, "cost_basis", 0.0))
        if dist.stock > 0 and basis <= 0:
            gaps = getattr(self, "successor_gaps", None)
            if gaps is None:
                gaps = self.successor_gaps = []
            gaps.append({
                "day": day, "town": town, "good": good,
                "distributor_id": dist.company_id,
                "stock": dist.stock,
                "reason": "basis-less stock refused store sale"})
            if not contracts_on:
                return
        if dist.stock <= 0 and not contracts_on:
            return
        spot_price = basis + BASE_HANDLING if basis > 0 else None
        store_flow = {f.entity_id: [0.0, 0.0] for f in stores}
        store_caps = {}

        def settle_sell(store, owner, qty, price, contract_id):
            if qty <= 0:
                return 0.0
            paid, tax = self._transfer(
                owner, dist_comp, qty * price, town,
                "successor_store_sale",
                row_extra=row_extra(contract_id, store.owner_id,
                                    dist.company_id, "store", qty, price))
            if paid <= 0:
                return 0.0
            qty = paid / price
            store_stock_before = float(store.stock.get(good, 0.0))
            store_basis_map = getattr(store, "cost_basis", None)
            if store_basis_map is None:
                store_basis_map = store.cost_basis = {}
            store_basis_before = float(store_basis_map.get(good, 0.0))
            fac.stock[good] = float(fac.stock.get(good, 0.0)) - qty
            fac.sold[good] = fac.sold.get(good, 0.0) + qty
            fac.trade_sold_amount += paid - tax
            store.stock[good] = store_stock_before + qty
            store.bought[good] = store.bought.get(good, 0.0) + qty
            store.trade_bought_amount += paid
            _den = store_stock_before + qty
            store_basis_map[good] = (
                (store_stock_before * store_basis_before
                 + qty * price) / _den
                if _den > 1e-12 else store_basis_before)
            dist.sold_total += qty
            dist.sold_value += qty * price
            dist.cash_ledger += paid - tax
            dist.tax_withheld_on_sales += tax
            handling = 0.0 if contract_id else qty * BASE_HANDLING
            dist.handling_earned += handling
            dist.handled_total += qty
            setattr(dist, "_handled_today",
                    getattr(dist, "_handled_today", 0.0) + qty)
            self._successor_sync(dist, fac)
            row = {
                "day": day, "town": town, "good": good,
                "link": "distributor_to_store",
                "qty": qty, "price": price, "amount": paid,
                "tax": tax, "seller_received": paid - tax,
                "delivery_credit": 0.0,
                "handling": handling,
                "buyer_id": store.owner_id,
                "seller_id": dist.company_id,
                "basis_before": basis,
                "basis_after": float(getattr(dist, "cost_basis", 0.0)),
                "store_basis_after": store_basis_map[good],
                "competence": self._competence(town)}
            if contracts_on:
                row["contract_id"] = contract_id
            self.successor_sales.append(row)
            return qty

        live_store = []
        if contracts_on:
            for store in stores:
                owner = (reg.companies.get(store.owner_id)
                         if reg is not None else None)
                c = self._sc_live_contract(
                    town, good, "store", store.owner_id, dist.company_id)
                if c is None or day < c.start_day:
                    continue
                if owner is None or owner.status == "closed":
                    self._sc_terminate_death(c, day)
                    continue
                room = self.cw.warehouse_capacity_remaining(store, good)
                store_caps[store.entity_id] = {"shelf_room": room}
                capacity = min(
                    room, max(0.0, float(owner.cash) / c.price))
                avail = (min(dist.stock, handled_left())
                         if basis > 0 else 0.0)
                qty, deliveries = self._sc_plan_tranche(
                    c, day, capacity, avail, called=clearing is not None)
                settled = settle_sell(store, owner, qty, c.price,
                                      c.contract_id)
                if settled < qty - 1e-9:
                    excess = qty - settled
                    for i in range(len(deliveries) - 1, -1, -1):
                        lot, bucket, x = deliveries[i]
                        cut = min(x, excess)
                        deliveries[i] = (lot, bucket, x - cut)
                        excess -= cut
                self._sc_apply_deliveries(c, day, deliveries, spot_price)
                store_flow[store.entity_id][0] += settled
                live_store.append((store, owner, c))
        if clearing is not None and spot_price is not None:
            for store in stores:
                if dist.stock <= 0 or handled_left() <= 0:
                    break
                owner = (reg.companies.get(store.owner_id)
                         if reg is not None else None)
                if owner is None:
                    continue
                room = self.cw.warehouse_capacity_remaining(store, good)
                store_caps.setdefault(store.entity_id,
                                      {"shelf_room": room})
                qty = min(
                    dist.stock, handled_left(), room,
                    max(0.0, float(owner.cash) / spot_price))
                if qty <= 0:
                    continue
                store_flow[store.entity_id][1] += settle_sell(
                    store, owner, qty, spot_price, "")
        if contracts_on:
            for store in stores:
                tranche, spot = store_flow[store.entity_id]
                self._sc_record_history(
                    self._sc_key(town, good, "store", store.owner_id,
                                 dist.company_id),
                    day, tranche + spot, spot, spot_price,
                    store_caps.get(store.entity_id))
            for _store, owner, c in live_store:
                if c.status == "live":
                    self._sc_close_day(c, day, owner, dist_comp, reg)


    def _sponsor_counter(self, name: str, reasons, reason: str) -> None:
        """Count one named block/wait reason (lazy init: bare
        worlds and pre-lane checkpoints lack the counter dicts)."""
        counts = getattr(self, name, None)
        if counts is None:
            counts = {r: 0 for r in reasons}
            setattr(self, name, counts)
        counts[reason] = counts.get(reason, 0) + 1

    def _pick_distributor_sponsor(self, town, good, reg):
        """The one distributor sponsor pick, shared by both sites
        (register 6202-6204).

        Returns (sponsor_id, sponsor_kind, rule_fired, company),
        where company is the registry Company for a company pick
        and None for the town government, or None when no sponsor
        exists. The form copies the power picker
        (construction._pick_site_sponsor): producers whose
        registry company exists, is not a lantern (lantern cash
        is a mirror, so debiting it would show the seed spent
        and not spent at once), is not closed, and holds at
        least DISTRIBUTOR_SEED; the max effective capacity among
        those wins, with ties keeping the existing max order
        (52 census attempts tied exactly at the top, so a new
        sort would move canonical picks for no reason). Where
        the old max-capacity producer qualified, this returns
        that same producer. No qualifying producer means the
        town government, deficits included, in the
        town_{town.lower()} form -- the market distributor was
        the only seed in the sim with no fallback, and requiring
        a shortage town's producers to fund the paid outlet out
        of earnings the outlet is supposed to make possible is a
        coordination failure written as a cash gate.

        Under _sponsor_off this is the parent pick exactly: the
        single max-capacity producer, its company, cash >= seed
        or nobody. The duplicated pick the successor gate used
        to carry is gone in both modes, which is what makes the
        off switch an honest parent control rather than two
        controls that can drift apart.
        """
        sellers = self._producers(town, good)
        if not sellers or reg is None:
            return None
        if getattr(self, "_sponsor_off", False):
            sponsor_op = max(sellers,
                             key=lambda op: op.effective_capacity)
            sponsor = reg.company_for_source(sponsor_op.entity_id)
            if sponsor is None or sponsor.cash < DISTRIBUTOR_SEED:
                return None
            return (sponsor.entity_id, "company", "company-pick",
                    sponsor)
        qualifying = []
        for op in sellers:
            comp = reg.company_for_source(op.entity_id)
            if (comp is not None and comp.kind != "lantern"
                    and getattr(comp, "status", "operating") != "closed"
                    and float(comp.cash) >= DISTRIBUTOR_SEED):
                qualifying.append((op, comp))
        if qualifying:
            _op, comp = max(
                qualifying, key=lambda oc: oc[0].effective_capacity)
            return (comp.entity_id, "company", "company-pick", comp)
        return (f"town_{town.lower()}", "government",
                "government-backstop", None)

    def _successor_scan_ok(self, town, good, day, scan, reg) -> bool:
        """Warehouse-channel formation gate (register 6129):
        cond1 verbatim + operating warehouse stock > 0 +
        operating store cap_rem > 0 + no operating/pending
        distributor + sponsor cash >= seed + staff headroom
        >= 2 + storage rate town_fee x clearing < 0.50 that
        day (per-day gate; >= 0.50 blocks that scan only).

        Sponsor lane (6202-6204): the sponsor leg is the shared
        _pick_distributor_sponsor, so sponsor cash can no longer
        block a successor formation -- it was the only thing
        that ever did in 720 census days, and 19 silent days
        cost one pair its distributor for 600 days. Every scan
        now records its first blocking reason in
        scan["block_reason"] ("" when the gate passes) and the
        world counter counts it; that silence can't happen
        again. The job-existence condition deliberately does
        not apply here: this gate already requires warehouse
        stock > 0 and store capacity > 0, and moving existing
        stock when recent supply is 0 is precisely its job.
        Under _sponsor_off the gate is silent again, parent
        scan records included.
        """
        _off = getattr(self, "_sponsor_off", False)
        if not _off:
            scan["block_reason"] = ""

        def _block(reason: str) -> bool:
            if not _off:
                scan["block_reason"] = reason
                self._sponsor_counter(
                    "successor_block_counts",
                    SUCCESSOR_BLOCK_REASONS, reason)
            return False

        if not scan["cond1"]:
            return _block("cond1")
        if any(d.town == town and d.good == good
               and d.status != "closed"
               for d in self.distributors.values()):
            return _block("existing")
        wh_stock = sum(
            float(f.stock.get(good, 0.0))
            for f in self.cw.facilities.values()
            if f.town == town and f.kind == "warehouse"
            and f.status == "operating")
        if wh_stock <= 0:
            return _block("warehouse_stock")
        store_cap_rem = sum(
            self.cw.warehouse_capacity_remaining(f, good)
            for f in self.cw.facilities.values()
            if f.town == town and f.kind == "store"
            and f.status == "operating")
        if store_cap_rem <= 0:
            return _block("store_capacity")
        sellers = self._producers(town, good)
        if not sellers or reg is None:
            return _block("no_sellers")
        picked = self._pick_distributor_sponsor(town, good, reg)
        if picked is None:
            # Off mode only: the parent single pick found nobody.
            # On, the town government always answers, so there is
            # no sponsor-cash block reason to record.
            return False
        if not _off:
            scan["sponsor_id"] = picked[0]
            scan["sponsor_kind"] = picked[1]
            scan["sponsor_rule"] = picked[2]
        try:
            led = self.cw.ledgers[town]
            pool = float(getattr(led, "labour_pool", 0.0))
            employed = (float(getattr(led, "employed_lab", 0.0))
                        + float(getattr(led, "employed_skilled", 0.0))
                        + float(getattr(led, "construction_lab", 0.0))
                        + float(getattr(
                            led, "construction_skilled", 0.0)))
            headroom = max(0.0, pool - employed)
            if pool > 0 and headroom < DISTRIBUTOR_MIN_STAFF:
                return _block("headroom")
        except Exception:
            pass
        clearing = self._last_clearing.get((town, good))
        if clearing is None or clearing <= 0:
            return _block("no_clearing")
        rate = float(scan.get("local_fee", 0.01)) * clearing
        scan["storage_rate"] = rate
        if rate >= BASE_HANDLING:
            return _block("storage_rate")
        return True

    def _food_stock_cap(self, town: str) -> float:
        """Realizable food stock cap for (town, food).

        Leftover food stock plus today's realizable production
        (min of the food processors' total effective capacity, the
        leftover grain stock, and the food storage room).  A
        distributor buy capped at this value is backed by physical
        stock at food-layer reconciliation, so the unbacked term
        stays zero.  The estimate uses leftover stocks only (the
        farms produce grain after the market step), so it is a
        conservative lower bound on what the food layer will realize.
        """
        # The market cannot reach FoodChainWorld via _walk (it is a
        # spine leg, not in the base chain), so read yesterday's
        # published leftovers from the shared CompaniesWorld view
        # (food_chain._publish_derived, end of each food step).
        # At market time these are today's leftover stocks.
        derived = getattr(getattr(self, "cw", None), "food_derived", None) or {}
        entry = derived.get(town, {}) or {}
        food_stock = float(entry.get("stock", 0.0))
        grain_stock = float(entry.get("grain_stock", 0.0))
        # Storage room under the 90% refusal rule (food_chain.py
        # STORAGE_PER_PREMISE 500.0, STORAGE_REFUSAL_SHARE 0.90).
        # Food paid leg (6151): the predicates are food_chain
        # _food_capacity exact -- intermediation-shortage
        # distributors excluded (their stock is their own
        # storage), store facility food capacity added. The old
        # form counted every operating distributor at 500 and
        # no stores, so the estimate drifted from the capacity
        # reconciliation actually applies.
        ops = len(self._producers(town, "food"))
        dists = sum(1 for d in self.distributors.values()
                    if d.town == town and d.good == "food"
                    and d.status == "operating"
                    and getattr(d, "formation_path", "arbitrage")
                    != "intermediation-shortage")
        stores = sum(
            float(f.capacity.get("food", 0.0))
            for f in getattr(getattr(self, "cw", None),
                             "facilities", {}).values()
            if getattr(f, "town", None) == town
            and getattr(f, "kind", None) == "store")
        capacity = 500.0 * (ops + dists) + stores
        if capacity <= 0 or food_stock >= 0.90 * capacity:
            room = 0.0
        else:
            room = capacity - food_stock
        eff_total = sum(float(op.effective_capacity)
                        for op in self._producers(town, "food"))
        production = min(eff_total, grain_stock, room)
        return max(0.0, food_stock + production)

    # -- contract formation ----------------------------------------------
    def _form_contracts(self, day: int, reg) -> None:
        if reg is None:
            return
        # Sale-backing lane: intermediation-shortage food
        # distributors buy only via the Phase 2-shortage branch
        # (capped by realizable stock; re-rule #3 Q2). A contract
        # would deliver uncapped buys and break the unbacked term,
        # so no contract forms with one as buyer.
        _intermediation_buyers = {
            d.company_id for d in self.distributors.values()
            if d.good == "food"
            and getattr(d, "formation_path", "arbitrage")
            == "intermediation-shortage"}
        _store_owners = {
            f.owner_id for f in self.cw.facilities.values()
            if f.kind == "store" and f.status == "operating"}
        _successor_dists = {
            d.company_id for d in self.distributors.values()
            if d.good in SUCCESSOR_GOODS and d.status != "closed"}
        for key, ph in list(self.pair_history.items()):
            buyer_id, seller_id, good, town = key
            if buyer_id == "household":
                continue
            if good in SUCCESSOR_GOODS and not getattr(
                    self, "_successor_off", False) and (
                    buyer_id in _successor_dists
                    or seller_id in _successor_dists):
                continue
            if good == "food" and buyer_id in _intermediation_buyers:
                continue
            if good == "food" and buyer_id in _store_owners:
                # Food chain lane: a store owner buys food only
                # from a distributor (stock seller). A producer
                # seller would bypass the distributor leg.
                _seller_is_dist = any(
                    d.company_id == seller_id and d.status == "operating"
                    for d in self.distributors.values())
                if not _seller_is_dist:
                    continue
            if buyer_id not in reg.companies or seller_id not in reg.companies:
                continue
            # Skip if a live contract already covers this pair/good.
            if any(c.status == "live" and c.buyer_id == buyer_id
                   and c.seller_id == seller_id and c.good == good
                   and c.town == town for c in self.contracts.values()):
                continue
            recent = [d for d in ph if d.day > day - WINDOW_DAYS]
            fulfilled_days = sum(1 for d in recent if d.fulfilled > 0)
            ordered = sum(d.ordered for d in recent)
            fulfilled = sum(d.fulfilled for d in recent)
            reliability = fulfilled / ordered if ordered > 0 else 0.0
            price_days = sum(1 for d in recent
                             if d.fulfilled > 0 and d.price_below)
            if (fulfilled_days >= CONTRACT_MIN_FULFILLED_DAYS
                    and reliability >= CONTRACT_MIN_RELIABILITY
                    and fulfilled_days > 0
                    and price_days / fulfilled_days
                    >= CONTRACT_MIN_PRICE_DAYS_SHARE):
                mean_fulfilled = fulfilled / WINDOW_DAYS
                prices = [h[4] for h in self.history.get((town, good), deque())
                          if h[4] is not None]
                price = sum(prices) / len(prices) if prices else REF_PRICE[good]
                volume = mean_fulfilled * CONTRACT_TERM_DAYS
                if volume <= 0:
                    continue
                buyer = reg.companies[buyer_id]
                seller = reg.companies[seller_id]
                if not getattr(self, "_penalty_off", False):
                    # Status, explicit on both parties. The census
                    # zero here was the reliability gate doing the
                    # status check by accident, and accident isn't
                    # a guard.
                    if (getattr(buyer, "status", "") == "closed"
                            or getattr(seller, "status", "") == "closed"):
                        _refused = getattr(
                            self, "legacy_formation_closed_party", 0)
                        self.legacy_formation_closed_party = _refused + 1
                        continue
                    if self._legacy_ineligible(good, seller_id):
                        # Only pairs that cleared every other gate get
                        # counted, never every pair scanned: this
                        # counter is the anti-vacuous bar's
                        # denominator, and a scan count would let a
                        # world where the mechanism never fired pass.
                        _blocked = getattr(
                            self, "legacy_blocked_by_eligibility", None)
                        if _blocked is None:
                            _blocked = self.legacy_blocked_by_eligibility = {}
                        _reason = "food_distributor_seller"
                        _blocked[_reason] = _blocked.get(_reason, 0) + 1
                        continue
                    if self._legacy_distributor_seller(
                            good, seller_id) is not None:
                        # Non-food distributor seller: legal, and
                        # loud. A durable-goods distributor holding
                        # real overnight surplus is exactly who a
                        # stock contract should serve, we have zero
                        # measurements of one, and any one forming in
                        # a proof cell is STOP-and-report -- which
                        # needs this record to be read, not remembered.
                        _formed = getattr(
                            self, "legacy_distributor_seller_formed",
                            None)
                        if _formed is None:
                            _formed = self.legacy_distributor_seller_formed = {}
                        _formed[good] = _formed.get(good, 0) + 1
                c = Contract(
                    contract_id=self._next_id("contract"),
                    buyer_id=buyer_id, buyer_name=buyer.name,
                    seller_id=seller_id, seller_name=seller.name,
                    town=town, good=good, start_day=day + 1,
                    end_day=day + 1 + CONTRACT_TERM_DAYS,
                    price=price, volume=volume,
                    daily_share=volume / CONTRACT_TERM_DAYS,
                    outstanding=volume, formation_price=price,
                    formation_volume=volume, window_start=day + 1)
                self.contracts[c.contract_id] = c
                self.events.append(
                    f"Day {day}: contract {c.contract_id} forms "
                    f"{buyer.name} <- {seller.name} ({town} {good}): "
                    f"price {price:.2f}, volume {volume:.1f}, "
                    f"reliability {reliability:.2f} over "
                    f"{fulfilled_days} fulfilled days.")

        self._form_successor_contracts(day, reg)

    # -- distributor scan / formation --------------------------------------
    def _niche_scan_record(self, town: str, good: str, day: int,
                           hist, today_surplus: float, reg,
                           live_flow_surplus=None):
        """Build the niche-scan record for (town, good) from the
        trailing history window. Pure computation, no side effects:
        the same record _scan_distributors used to build inline
        (TC14 redesign Q1, register 4184-4200 -- extracted so the
        in-market-day live-surplus hook in _market_day can evaluate
        the identical predicate on the live flow). `today_surplus`
        is the tuple balance of the current
        day (supply - demand), recorded for comparability with
        step 5: from the appended history tuple at step 5, from
        the synthetic today tuple inside _market_day (built from
        the same live locals the appended tuple uses). The
        live-surplus PREDICATE uses the buyable flow surplus
        (`live_flow_surplus`, passed by the hook): the tuple
        balance understates today's demand, so a tuple-surplus
        day need not be buyable. At step 5 the flow surplus is
        unmeasurable (the day's flows already happened), so the
        record's live_surplus there is the tuple-based diagnostic
        and never triggers formation."""
        # h = (day, balance, unmet, demand, clearing, shortage, surplus)
        unmet_days = sum(1 for h in hist if h[5])
        surplus_days = sum(1 for h in hist if h[6])
        mean_unfilled = sum(h[2] for h in hist) / len(hist)
        mean_demand = sum(h[3] for h in hist) / len(hist)
        # Sponsor lane (6202-6204): real supply over the same
        # trailing window, exact and unrounded. A tuple's
        # balance is supply - demand, so balance + demand is
        # that day's supply; today is already in hist on both
        # paths (the appended tuple at step 5, the synthetic
        # today tuple on the live-surplus hook). The clamp hides
        # nothing canonical -- E0 checked 3,300 tuple-days and
        # found no negative supply under it.
        window_supply = sum(max(0.0, h[1] + h[3]) for h in hist)
        mean_supply = window_supply / len(hist)
        cond1 = (unmet_days >= NICHE_MIN_UNMET_DAYS
                 and mean_demand > 0
                 and mean_unfilled >= NICHE_MIN_UNFILLED_SHARE
                 * mean_demand)
        # Condition 2: spread across shortage/surplus days.
        shortage_prices = [h[4] for h in hist
                           if h[5] and h[4] is not None]
        surplus_prices = [h[4] for h in hist
                          if h[6] and h[4] is not None]
        # Mean surplus -> next shortage gap (holding days).
        holding_days = None
        last_surplus = None
        gaps = []
        for h in hist:
            if h[6]:
                last_surplus = h[0]
            elif h[5] and last_surplus is not None:
                gaps.append(h[0] - last_surplus)
                last_surplus = None
        if gaps:
            holding_days = sum(gaps) / len(gaps)
        snap = self._policy_snapshot or {}
        pol = snap.get(town, {})
        local_fee = pol.get("town_fee", 0.01)
        road = pol.get("road_factor", 1.0)
        mean_shortage_price = (sum(shortage_prices) / len(shortage_prices)
                               if shortage_prices else None)
        mean_surplus_price = (sum(surplus_prices) / len(surplus_prices)
                              if surplus_prices else None)
        spread = None
        cost = None
        cond2 = False
        if (mean_shortage_price is not None
                and mean_surplus_price is not None
                and holding_days is not None):
            spread = mean_shortage_price - mean_surplus_price
            storage_unit = local_fee * mean_shortage_price
            handling = BASE_HANDLING / road if road > 0 else BASE_HANDLING
            cost = storage_unit * holding_days + handling
            cond2 = spread >= cost
        # Condition 3: a producing enterprise with live
        # allocation history in this town for this good
        # (pair history is keyed by company ids).
        sellers = self._producers(town, good)
        cond3 = False
        for op in sellers:
            sc = reg.company_for_source(op.entity_id) \
                if reg is not None else None
            if sc is None:
                continue
            for k, ph in self.pair_history.items():
                if (k[1] == sc.entity_id and k[2] == good
                        and k[3] == town and len(ph) > 0
                        and sum(d.fulfilled for d in ph) > 0):
                    cond3 = True
                    break
            if cond3:
                break
        # Condition 4 (fix build, owner decision): a
        # BACKLOG-CLEARING day in the window -- a day with
        # real demand whose flow covers all carried backlog
        # plus all of that day's demand. This is what makes
        # formation strict: flow-surplus days alone (or a
        # transient window while downstream demand is still
        # 0) do not form a distributor. Clearing days are
        # counted from the same trailing-30 history; a day
        # with no recorded backlog_open never counts.
        clearing_days = sum(1 for h in hist
                            if _is_clearing_tuple(h))
        cond4 = clearing_days >= 1
        # TC14 eighth fix-first Q1 (register 4161-4183):
        # live-surplus fast path -- the trailing-30 conditions
        # are hindsight: surplus ends day 47 but the window
        # only sees it a week later, so distributors form on
        # stale surplus and never buy (bought=sold=0.0,
        # bankrupt days 82/88/89 on the $500 seed). Form when
        # the niche (cond1) and a live producer (cond3) exist
        # AND today itself is a surplus day (today's flow
        # balance > 0). The 30-day window floor still applies
        # (len(hist) >= WINDOW_DAYS above), so earliest
        # formation is day 30, inside surplus window 15-47.
        # Stock-buy variant REJECTED (breaks netting
        # attribution -- distributor_bought_by_op keyed
        # (day, op)).
        # The live-surplus path fires on a BUYABLE surplus:
        # the live flow surplus above all of today's demand (the
        # Phase 2 gate's quantity), not the tuple balance, which
        # understates today's demand (it excludes the tool-pool
        # items and unmatched downstream) -- fix-8: 3/11
        # live-surplus distributors never bought, all tools
        # pairs, formed on tuple-surplus days with no flow
        # surplus. Inside _market_day the hook passes the live
        # flow surplus; at step 5 it is unmeasurable (the day's
        # flows already happened), so step 5 no longer forms on
        # this path at all (see _scan_distributors).
        if live_flow_surplus is None:
            live_surplus = today_surplus > 0.0
        else:
            live_surplus = live_flow_surplus > 0.0
        live_surplus_path = cond1 and cond3 and live_surplus
        # Intermediation path (sale-backing lane): in a pure
        # shortage world there is no surplus day, so cond2
        # (spread) can never be True and cond4 (a
        # backlog-clearing day) can never be True either.
        # A food distributor that intermediates the flow --
        # buying the day's flow and selling it from stock --
        # is still viable when the niche (cond1) and a live
        # producer (cond3) exist.  Scoped to food only; the
        # arbitrage path is unchanged.
        intermediation = (good == "food" and cond1 and cond3
                          and surplus_days == 0)
        formation_path = ("live-surplus" if live_surplus_path
                          else "intermediation-shortage"
                          if intermediation else "arbitrage")
        record = {
            "day": day, "town": town, "good": good,
            "unmet_days": unmet_days, "surplus_days": surplus_days,
            "mean_unfilled": round(mean_unfilled, 2),
            "mean_demand": round(mean_demand, 2),
            "mean_shortage_price": round(mean_shortage_price, 4)
            if mean_shortage_price is not None else None,
            "mean_surplus_price": round(mean_surplus_price, 4)
            if mean_surplus_price is not None else None,
            "cond1": cond1, "cond2": cond2, "cond3": cond3,
            "cond4": cond4, "clearing_days": clearing_days,
            "formation_path": formation_path,
            "live_surplus": live_surplus_path,
            "today_surplus": round(today_surplus, 2),
            "spread": round(spread, 4) if spread is not None else None,
            "cost": round(cost, 4) if cost is not None else None,
            "holding_days": holding_days,
            # TC14 sixth fix-first Q1(c) (register 4129-4144):
            # record the live policy inputs the cost term was
            # computed from -- package targeting is
            # economy-dependent, so a test must read the live
            # fee, not a hardcoded one.
            "local_fee": local_fee, "road_factor": road,
            "formed": False}
        if not getattr(self, "_sponsor_off", False):
            # Exact, never rounded: the job condition and the
            # staff formula read these, and the proof harness
            # recomputes both from the published window.
            record["window_supply"] = window_supply
            record["mean_supply"] = mean_supply
        return record

    def _scan_distributors(self, day: int, reg) -> None:
        if reg is None:
            return
        for town in self._towns():
            for good in GOODS:
                if self._distributor_for(town, good) is not None:
                    continue
                hist = self.history.get((town, good), deque())
                if len(hist) < WINDOW_DAYS:
                    continue
                today_hist = (hist[-1] if hist and hist[-1][0] == day
                              else None)
                today_surplus = (float(today_hist[1])
                                 if today_hist is not None else 0.0)
                scan = self._niche_scan_record(
                    town, good, day, hist, today_surplus, reg)
                # Successor S1: warehouse channel is the sole
                # formation path for the wholesale goods; the
                # arbitrage / live-surplus paths are disabled
                # for them, other goods unchanged.
                if good in SUCCESSOR_GOODS and not getattr(
                        self, "_successor_off", False):
                    if self._successor_scan_ok(
                                town, good, day, scan, reg):
                        scan["formation_path"] = "warehouse-channel"
                        formed = self._form_distributor(
                            town, good, day, reg, scan)
                        scan["formed"] = formed
                    self.niche_scans.append(scan)
                    continue
                # TC14 redesign Q1 (register 4184-4200): the
                # live-surplus path does NOT form here. The tuple
                # balance cannot tell whether a buy is possible
                # (it understates today's demand); only the
                # in-market-day hook measures the buyable flow
                # surplus, so the hook is the sole live-surplus
                # former. The record still carries live_surplus
                # (diagnostic: a tuple-surplus day the hook
                # declined for want of a flow surplus).
                if ((scan["cond1"] and scan["cond2"] and scan["cond3"]
                        and scan["cond4"])
                        or scan["formation_path"]
                        == "intermediation-shortage"):
                    formed = (
                        self._record_pending_wait(scan)
                        if self._formation_pending(town, good)
                        else self._form_distributor(
                            town, good, day, reg, scan))
                    scan["formed"] = formed
                self.niche_scans.append(scan)

    def _form_distributor(self, town: str, good: str, day: int, reg,
                          scan: Dict[str, object]) -> bool:
        # Sponsor lane order (6202-6204), kept honest: job
        # condition first, then picker, then hire, then debit.
        # A headroom failure therefore takes no cash from
        # anyone, government included.
        _off = getattr(self, "_sponsor_off", False)
        _path = str(scan.get("formation_path", "arbitrage"))

        def _wait(reason: str) -> bool:
            if not _off:
                scan["wait_reason"] = reason
                self._sponsor_counter(
                    "formation_wait_counts",
                    FORMATION_WAIT_REASONS, reason)
            return False

        # BA1: a pending (premises-building) distributor blocks
        # a second formation for the same town-good; parent
        # scan only saw operating distributors. Named wait,
        # never silent (register 6433): call sites suppress
        # the attempt entirely, this guard covers direct calls.
        if self._formation_pending(town, good):
            return _wait("pending_premises")

        if not _off and _path != "warehouse-channel":
            # Job-existence condition, flow paths only. Zero is
            # the only threshold principle supplies -- any number
            # above it picked from census survivors would be a
            # viability bar smuggled into code -- and it closes
            # the hole the backstop would otherwise fund on some
            # other trajectory. It blocked zero canonical
            # formations and zero nobody attempts on master
            # (E0: 29 of 29 had real window supply), so it's
            # scenario-carried and claimed as such, not sold as a
            # canonical rescue. Warehouse-channel is exempt by
            # design (see _successor_scan_ok). A scan that never
            # published a window (hand-built, never production:
            # _niche_scan_record always publishes one) isn't
            # judged on a number it doesn't carry.
            _window = scan.get("window_supply")
            if _window is not None and float(_window) <= 0.0:
                self.events.append(
                    f"Day {day}: niche passes for {town} {good} but "
                    f"no supply flowed in the trailing window; "
                    f"formation waits.")
                return _wait("no_flow")
        sellers = self._producers(town, good)
        if not sellers:
            return _wait("no_sellers")
        picked = self._pick_distributor_sponsor(town, good, reg)
        if picked is None:
            # Off mode (the parent single pick), or no registry.
            # On, with sellers and a registry, the town
            # government always answers.
            self.events.append(
                f"Day {day}: niche passes for {town} {good} but no "
                f"sponsor holds ${DISTRIBUTOR_SEED:.0f} spare; formation waits.")
            return _wait("no_sponsor")
        sponsor_id, sponsor_kind, sponsor_rule, sponsor = picked
        # A government sponsor's name is its id. Nobody invents a
        # display name for it.
        sponsor_name = sponsor.name if sponsor is not None else sponsor_id
        # Staff: minimum 2, 1 per 200 units/day handled. The
        # handled estimate is mean supply over the window, not
        # mean unfilled -- mean unfilled is trailing daily
        # shortfall, so the parent formula hired 4-7 people in a
        # famine to move a few units a day and the minimum in a
        # surplus, where throughput could actually be large. It
        # sized staff off the handled quantity's inverse. Every
        # canonical formation lands at the 2-staff floor under
        # supply sizing, and E0's floor-staff counterfactual
        # moves handling-covers-wages from 5/16 to 5/16 and
        # 2/21 to 3/21, so this stops a wage bill that was a
        # function of missing units; it isn't a survival fix.
        # Deriving it instead of pinning 2 is what lets it scale
        # when Step 3 grows supply. TC14 redesign Q1 (register
        # 4184-4200): the staff floor is a FORMATION requirement,
        # not a request -- _hire_staff clamps to headroom, so a
        # distributor formed on headroom < 2 would have no
        # handling capacity and could never buy. Hire BEFORE
        # creating the company: on headroom < 2 the formation
        # waits (no company, no sponsor cash taken), the partial
        # hire is released, exactly like the sponsor wait.
        _basis = (float(scan.get("mean_unfilled", 0.0)) if _off
                  else float(scan.get("mean_supply", 0.0) or 0.0))
        need = max(DISTRIBUTOR_MIN_STAFF,
                   _basis / DISTRIBUTOR_UNITS_PER_STAFF)
        need = int(need) if need == int(need) else int(need) + 1
        # Sale-backing lane: an intermediation-shortage food
        # distributor does not hire from the shared skilled pool
        # (that would starve other operations and move ops/capital/
        # demographics).  Its staff count is set directly; it is
        # still paid wages from the distributor's own cash.
        if _path == "intermediation-shortage":
            hired = float(need)
        else:
            hired = self._hire_staff(town, float(need))
            if hired < DISTRIBUTOR_MIN_STAFF:
                self._release_staff(town, hired)
                self.events.append(
                    f"Day {day}: niche passes for {town} {good} but "
                    f"skilled headroom {hired:.0f} < "
                    f"{DISTRIBUTOR_MIN_STAFF}; formation waits.")
                return _wait("headroom")
        from world_sim.companies import Company
        dist_id = self._next_id("mktdist")
        name = f"{town} {good} Distribution D{day}"
        comp = Company(
            entity_id=reg._next_id("company"), name=name, town=town,
            kind="distributor", sector="Distribution",
            cash=DISTRIBUTOR_SEED, cash_start=DISTRIBUTOR_SEED,
            formed_day=day)
        reg.add(comp)
        # The seed goes through the shared cw._debit_sponsor
        # path, which is what makes the backstop work at all: it
        # handles registry company cash, the live town treasury
        # and the bare-world fallback ledger alike, so there's
        # no "no government either" case to invent. The parent
        # debited sponsor.cash directly, and a government isn't
        # an object with cash to debit. For a company the shared
        # path is the same subtraction on the same object, so the
        # off switch stays exact; the direct form survives only
        # for a bare stub world whose cw doesn't hold the
        # registry the sponsor came from.
        _debit = getattr(self.cw, "_debit_sponsor", None)
        _cw_reg = getattr(self.cw, "company_registry", None)
        if _debit is not None and (
                sponsor_kind == "government"
                or (_cw_reg is not None
                    and sponsor_id in _cw_reg.companies)):
            _before, _after = _debit(
                sponsor_kind, sponsor_id, town, DISTRIBUTOR_SEED)
        else:
            _before = float(sponsor.cash)
            sponsor.cash -= DISTRIBUTOR_SEED
            from world_sim.entity_purse import ba3_off as _b3o
            if not _b3o(self):
                sponsor.sponsor_seed_out_total = float(getattr(sponsor, "sponsor_seed_out_total", 0.0)) + DISTRIBUTOR_SEED
            _after = float(sponsor.cash)
        _record = getattr(self.cw, "record_sponsor_decision", None)
        if _record is not None:
            _record(day=day, site_id=comp.entity_id,
                    site_kind="distributor", town=town,
                    country_id=self.cw._country_of_town(town),
                    permit_id="", sponsor_id=sponsor_id,
                    sponsor_kind=sponsor_kind, rule_fired=sponsor_rule,
                    decision_kind="seed", amount=DISTRIBUTOR_SEED,
                    sponsor_cash_before=float(_before),
                    sponsor_cash_after=float(_after),
                    formed_reason="")
        self.mkt_seed_out_total += DISTRIBUTOR_SEED
        self.mkt_seed_in_total += DISTRIBUTOR_SEED
        d = Distributor(
            dist_id=dist_id, company_id=comp.entity_id, name=name,
            town=town, good=good, formed_day=day, staff=hired,
            staff_hired=hired, cash_ledger=DISTRIBUTOR_SEED,
            formation_path=_path,
            niche_evidence={k: float(v) for k, v in scan.items()
                            if isinstance(v, (int, float))},
            sponsor_id=sponsor_id, sponsor_name=sponsor_name)
        if not _off:
            # Lazy, no dataclass field a checkpoint must learn
            # about; readers use getattr. The seed row above is
            # the authority, these are the distributor's copy.
            d.sponsor_kind = sponsor_kind
            d.sponsor_rule = sponsor_rule
            scan["sponsor_id"] = sponsor_id
            scan["sponsor_kind"] = sponsor_kind
            scan["sponsor_rule"] = sponsor_rule
            scan["wait_reason"] = ""
        if (not getattr(self, "_ba1_off", False)
                or (good in SUCCESSOR_GOODS and not getattr(
                    self, "_successor_off", False))):
            # Pending premises state (BA1, all market goods;
            # successor form): 3 days x $50 from the
            # distributor's own seed cash, then operating
            # (staff already actually hired above). Facility
            # is the stock authority from formation. No free
            # premises, no sponsor gift added.
            d.status = "pending"
            d.premises_days_remaining = SUCCESSOR_PREMISES_DAYS
            fac = self._dist_facility(d)
            if fac is not None:
                fac.status = "building"
        self.distributors[dist_id] = d
        self.events.append(
            f"Day {day}: distributor {name} forms on niche "
            f"({scan.get('formation_path', 'arbitrage')}; unmet "
            f"{scan['unmet_days']}d, spread {scan['spread']} vs "
            f"cost {scan['cost']}, sponsor {sponsor_name}).")
        return True

    def _hire_staff(self, town: str, need: float) -> float:
        """Draw staff from the town skilled pool, bounded by headroom."""
        try:
            led = self.cw.ledgers[town]
            pool = float(getattr(led, "labour_pool", 0.0))
            employed = float(getattr(led, "employed_lab", 0.0)) \
                + float(getattr(led, "employed_skilled", 0.0)) \
                + float(getattr(led, "construction_lab", 0.0)) \
                + float(getattr(led, "construction_skilled", 0.0))
            headroom = max(0.0, pool - employed)
            hired = min(need, headroom) if pool > 0 else need
        except Exception:
            hired = need
        if hired > 0:
            try:
                self.cw.ledgers[town].employed_skilled += hired
            except Exception:
                pass
        return hired

    def _release_staff(self, town: str, n: float) -> None:
        try:
            led = self.cw.ledgers[town]
            led.employed_skilled = max(
                0.0, float(led.employed_skilled) - n)
        except Exception:
            pass

    # -- distributor end-of-day ---------------------------------------------
    def _close_distributor_day(self, day: int, snap, reg) -> None:
        for d in list(self.distributors.values()):
            if d.status == "pending" and not (
                    getattr(self, "_ba1_off", False)
                    and getattr(self, "_successor_off", False)):
                # Premises (successor form, BA1 all goods):
                # $50/day own cash; a
                # short day stalls, never a backstop. Operating
                # requires premises paid and staff >= 2 hired.
                comp = reg.companies.get(d.company_id) if reg else None
                if comp is None:
                    continue
                if comp.status == "closed":
                    self._close_distributor(
                        d, day, reg, reason="bankruptcy")
                    continue
                if comp.cash >= SUCCESSOR_PREMISES_DAILY:
                    comp.cash -= SUCCESSOR_PREMISES_DAILY
                    d.cash_ledger -= SUCCESSOR_PREMISES_DAILY
                    d.premises_paid = float(
                        getattr(d, "premises_paid", 0.0)) \
                        + SUCCESSOR_PREMISES_DAILY
                    d.premises_days_remaining = int(getattr(
                        d, "premises_days_remaining", 0)) - 1
                if int(getattr(d, "premises_days_remaining", 0)) <= 0 \
                        and d.staff >= DISTRIBUTOR_MIN_STAFF:
                    d.status = "operating"
                    fac = self._dist_facility(d)
                    if fac is not None:
                        fac.status = "operating"
                    self.events.append(
                        f"Day {day}: distributor {d.name} operating "
                        f"(premises paid, staff {d.staff:.0f}).")
                setattr(d, "_handled_today", 0.0)
                continue
            if d.status != "operating":
                continue
            comp = reg.companies.get(d.company_id) if reg else None
            if comp is None:
                continue
            # Gap 2: a distributor whose company has bankrupted
            # is a dead distributor. The market closure rule
            # (cash below threshold, 30 days, zero stock) never
            # fires for it, and the niche scan skips its town
            # and good while it still reads operating, so
            # without this the dead record keeps trading and
            # blocks re-formation. Close it with reason
            # bankruptcy; the closure sale is skipped because
            # crediting a closed company contradicts the
            # bankruptcy write-off, and leftover stock spoils.
            if comp.status == "closed":
                self._close_distributor(d, day, reg, reason="bankruptcy")
                continue
            self._dist_reconcile(d)
            # Spoilage on closing stock (before storage fee),
            # debited through the facility as loss exactly once.
            rate = SPOILAGE_RATE.get(d.good, 0.0)
            spoiled = d.stock * rate
            if spoiled > 0:
                self._dist_debit(
                    d, spoiled, 0.0, buyer_id="",
                    seller_id=d.company_id, link="spoilage",
                    amount=0.0, reason="spoiled", loss=True)
                d.spoiled_total += spoiled
                self.mkt_spoiled_total += spoiled
            # Storage fee on closing stock at today's clearing price.
            recs = [r for r in self.day_records
                    if r.day == day and r.town == d.town and r.good == d.good]
            clearing = recs[0].clearing_price if recs else None
            pol = (snap or {}).get(d.town, {})
            local_fee = pol.get("town_fee", 0.01)
            if clearing is not None and d.stock > 0:
                fee = local_fee * clearing * d.stock
                govw = self._governments()
                if govw is not None:
                    govw.governments[f"town_{d.town.lower()}"].add_revenue(fee)
                comp.cash -= fee
                d.storage_paid += fee
                self.mkt_storage_total += fee
            # Wages at the town blended wage.
            wage = self._blended_wage(d.town)
            wage_bill = d.staff * wage
            comp.cash -= wage_bill
            d.wages_paid += wage_bill
            shadow_wage(self, d.town, "distributors", getattr(comp, "entity_id", ""), wage_bill, d.staff, "published_blended")
            # Update today's day record with final stock + spoilage.
            if recs:
                recs[0].stock_close = d.stock
                recs[0].spoiled = spoiled
            # Closure: cash < $100 for 30 days with zero inventory.
            if comp.cash < DISTRIBUTOR_CLOSE_CASH and d.stock <= 0:
                d.low_cash_days += 1
            else:
                d.low_cash_days = 0
            if d.low_cash_days >= DISTRIBUTOR_CLOSE_DAYS:
                self._close_distributor(d, day, reg)
            setattr(d, "_handled_today", 0.0)

    def _close_distributor(self, d: Distributor, day: int, reg, reason: str = "cash_distress") -> None:
        comp = reg.companies.get(d.company_id) if reg else None
        recs = [r for r in self.day_records
                if r.day == day and r.town == d.town and r.good == d.good]
        rec = recs[0] if recs else None
        # Remaining inventory: sell at 50% of clearing to backlog
        # buyers, else spoil after the sale attempt. The day record
        # is updated so every identity still closes exactly.
        closure_sold = 0.0
        if d.stock > 0 and comp is not None and reason != "bankruptcy" \
                and (d.good not in SUCCESSOR_GOODS or getattr(
                    self, "_successor_off", False)):
            clearing = rec.clearing_price if rec is not None else None
            if clearing is not None:
                lots = self.backlog.get((d.town, d.good), [])
                price = DISTRIBUTOR_CLOSURE_SALE_DISCOUNT * clearing
                kept: List[BacklogLot] = []
                for lot in lots:
                    # Food paid leg: food distributor stock never
                    # becomes household shadow at closure (E0
                    # firings 0, guard+tamper form). Only a real
                    # registry company can buy it; household and
                    # store lots stay, the remainder spoils below.
                    if (d.good == "food" and not getattr(
                            self, "_food_paid_leg_off", False)
                            and (reg is None
                                 or lot.buyer not in reg.companies)):
                        kept.append(lot)
                        continue
                    if d.stock <= 0:
                        kept.append(lot)
                        continue
                    take = min(d.stock, lot.qty)
                    # R3 affordability floor: a closure sale never
                    # exceeds what the buyer can pay; the remainder
                    # stays in the backlog lot, never unpaid cash.
                    if lot.buyer != "household":
                        _cb = (reg.companies.get(lot.buyer)
                               if reg is not None else None)
                        if (_cb is not None and price is not None
                                and price > 0
                                and not getattr(
                                    self, "_tc1_pre_fix_control", False)):
                            take = min(take, max(
                                0.0, float(_cb.cash) / price))
                    if lot.buyer != "household":
                        buyer = reg.companies.get(lot.buyer)
                        paid, tax = self._transfer(
                            buyer, comp, take * price,
                            d.town, "closure_sale")
                        d.tax_withheld_on_sales += tax
                        d.cash_ledger += paid - tax
                    else:
                        if d.good == "food" and take > 0:
                            _sr = getattr(self, "food_shadow_rows", None)
                            if _sr is None:
                                _sr = self.food_shadow_rows = []
                            _sr.append({"day": day, "town": d.town,
                                        "writer": "closure_household",
                                        "qty": float(take),
                                        "amount": float(take * price)})
                        self.mkt_shadow_total += take * price
                        _by_town = getattr(self, "mkt_shadow_by_town", None)
                        if _by_town is None:
                            _by_town = self.mkt_shadow_by_town = {}
                        _by_town[d.town] = _by_town.get(d.town, 0.0) + take * price
                    self._dist_debit(
                        d, take, price, buyer_id=lot.buyer,
                        seller_id=d.company_id,
                        link="closure_sale")
                    d.sold_total += take
                    d.sold_value += take * price
                    closure_sold += take
                    if lot.qty - take > 0:
                        kept.append(BacklogLot(qty=lot.qty - take,
                                               age=lot.age, buyer=lot.buyer))
                self.backlog[(d.town, d.good)] = kept
                if rec is not None:
                    rec.backlog_close -= closure_sold
                    rec.filled_backlog += closure_sold
                    rec.sold_from_stock += closure_sold
        closure_spoiled = 0.0
        if d.stock > 0:
            closure_spoiled = d.stock
            d.spoiled_total += d.stock
            self.mkt_spoiled_total += d.stock
            # BA1: closure spoil debits the facility as loss
            # exactly once (successor parent booked the same
            # loss after zeroing the mirror).
            self._dist_debit(
                d, closure_spoiled, 0.0, buyer_id="",
                seller_id=d.company_id, link="closure_spoilage",
                amount=0.0, reason="closure_spoiled", loss=True)
            d.stock = 0.0
        _fac = self._dist_facility(d)
        if _fac is not None:
            _fac.stock[d.good] = 0.0
            _fac.status = "closed"
            d.cost_basis = 0.0
        if rec is not None:
            rec.stock_close = 0.0
            rec.spoiled += closure_spoiled
        self._release_staff(d.town, d.staff_hired)
        d.staff = 0.0
        d.status = "closed"
        d.closed_day = day
        for _c in list(self.contracts.values()):
            if (getattr(_c, "successor", False) and _c.status == "live"
                    and d.company_id in (_c.buyer_id, _c.seller_id)):
                self._sc_terminate_death(_c, day)
        if not getattr(self, "_penalty_off", False):
            # Load-bearing, not defence in depth: cash distress
            # closes the distributor record and leaves the company
            # operating, so maintenance can't see this death and
            # Phase 1 would fall into the operation-flow branch for
            # a dead firm. Matching is town + good with the company
            # on either side, precisely because company status
            # won't change.
            for _c in list(self.contracts.values()):
                if (not getattr(_c, "successor", False)
                        and _c.status == "live"
                        and _c.town == d.town and _c.good == d.good
                        and d.company_id in (_c.buyer_id, _c.seller_id)):
                    self._terminate_legacy(
                        _c, day, "death", "close_distributor")
        d.close_reason = reason
        reason_label = "cash distress" if reason == "cash_distress" else reason
        self.events.append(f"Day {day}: distributor {d.name} closes "
                           f"({reason_label}, inventory cleared).")

    # -- reporting ------------------------------------------------------------
    def market_summary(self) -> Dict[str, object]:
        live_contracts = [c for c in self.contracts.values()
                          if c.status == "live"]
        op_dists = [d for d in self.distributors.values()
                    if d.status == "operating"]
        return {
            "markets": len(self._towns()) if self.market_enabled else 0,
            "market_days": len(self.day_records),
            "contracts_live": len(live_contracts),
            "contracts_total": len(self.contracts),
            "contracts_by_status": {
                s: sum(1 for c in self.contracts.values()
                       if c.status == s)
                for s in ("live", "expired", "terminated", "declined")},
            "distributors_operating": len(op_dists),
            "distributors_total": len(self.distributors),
            "distributors_by_town_good": {
                f"{d.town}:{d.good}": d.status
                for d in self.distributors.values()},
            "transfer_paid": round(self.mkt_paid_total, 2),
            "transfer_received_net": round(self.mkt_received_net_total, 2),
            "transfer_tax": round(self.mkt_tax_total, 2),
            "storage_total": round(self.mkt_storage_total, 2),
            "seed_out": round(self.mkt_seed_out_total, 2),
            "seed_in": round(self.mkt_seed_in_total, 2),
            "breach_fees": round(self.mkt_breach_fees_total, 2),
            "shortfall_fees": round(self.mkt_shortfall_fees_total, 2),
            "shadow_expenditure": round(self.mkt_shadow_total, 2),
            "spoiled_total": round(self.mkt_spoiled_total, 2),
            "niche_scans": len(self.niche_scans),
            "niche_formed": sum(1 for s in self.niche_scans if s["formed"]),
            "quality_enterprises": len(self.quality),
            "quality_min": min(self.quality.values()) if self.quality else None,
            "quality_max": max(self.quality.values()) if self.quality else None,
        }

    def totals(self) -> Dict[str, float]:
        t: Dict[str, float] = dict(self.base.totals())
        if not self.market_enabled:
            return t
        s = self.market_summary()
        for k, v in s.items():
            if isinstance(v, (int, float)):
                t[f"market_{k}"] = float(v)
        t["market_distributor_stock"] = float(sum(
            d.stock for d in self.distributors.values()))
        t["market_backlog_qty"] = float(sum(
            lot.qty for lots in self.backlog.values() for lot in lots))
        # F5: market filled (capacity allocation to buyers, flow plus
        # stock sales) summed over every day record.  New key only;
        # no existing totals key is changed.
        t["market_filled_total"] = float(sum(
            float(r.flow_to_buyers) + float(r.sold_from_stock)
            for r in self.day_records))
        # :19942: spot-only split of the transfer aggregates,
        # summed over day records, single-sourced from the §2.1
        # fields (not a second computation of the aggregates).
        t["market_spot_settled_qty"] = float(sum(
            float(r.spot_settled_qty) for r in self.day_records))
        t["market_spot_settled_cash"] = float(sum(
            float(r.spot_settled_cash) for r in self.day_records))
        t["market_spot_settled_tax"] = float(sum(
            float(r.spot_settled_tax) for r in self.day_records))
        t["market_spot_seller_received"] = float(sum(
            float(r.spot_seller_received) for r in self.day_records))
        t["market_spot_unpaid_qty"] = float(sum(
            float(r.spot_unpaid_qty) for r in self.day_records))
        # R3 affordability: the per-kind transfer aggregates live on
        # the market object (mkt_paid_by_kind etc.) and are checked
        # in validate(); totals() stays scalar-only -- dict-valued
        # keys break generic totals consumers (checkpoint roundtrip
        # test diffs every key arithmetically). Only scalar
        # backstop/skipped summaries are published here.
        t["market_transfer_tax_skipped_total"] = float(sum(
            float(r.get("tax_share", 0.0))
            for r in (getattr(self, "transfer_tax_skipped", None) or [])))
        t["market_backstop_shortfall_total"] = float(
            getattr(self, "mkt_backstop_shortfall_total", 0.0) or 0.0)
        t["market_backstop_firings"] = float(len(
            getattr(self, "mkt_backstop_unpaid", None) or []))
        return t

    def validate(self):
        checks: List[str] = []
        gaps: List[str] = []
        passed, base_checks, base_gaps = self.base.validate()
        checks.extend(base_checks)
        gaps.extend(base_gaps)
        if not self.market_enabled:
            checks.append("market disabled: layer-off control, base only")
            return len(gaps) == 0, checks, gaps
        self._ensure_state()
        # Flow identity per day record (contract flow to a
        # distributor buyer is its own term: it was netted out of
        # flow_to_buyers at fill time).
        worst_flow = 0.0
        for r in self.day_records:
            gap = abs(r.supply - (r.flow_to_buyers + r.flow_to_distributor
                                  + r.flow_to_distributor_contract
                                  + getattr(r, "flow_to_pool", 0.0)
                                  + r.unsold_flow))
            worst_flow = max(worst_flow, gap)
            r.gap_flow = gap
        if worst_flow > TOL:
            gaps.append(f"market flow identity worst gap {worst_flow:.6f}")
        else:
            checks.append(
                f"market flow identity holds on {len(self.day_records)} "
                f"market-days (worst gap {worst_flow:.2e})")
        # Stock identity per day record: closing = opening + bought
        # (spot + contract) - sold_from_stock - spoiled. Only
        # records with distributor activity can be non-trivial.
        _s1_by_day = {}
        for _row in getattr(self, "successor_sales", None) or []:
            _k = (int(_row["day"]), str(_row["town"]),
                  str(_row["good"]))
            _b, _s = _s1_by_day.get(_k, (0.0, 0.0))
            if _row["link"] == "warehouse_to_distributor":
                _b += float(_row["qty"])
            elif _row["link"] == "distributor_to_store":
                _s += float(_row["qty"])
            elif _row["link"] in ("transport_exit",
                                  "store_to_household"):
                pass  # known; neither is a distributor day term
            else:
                gaps.append(
                    f"unknown successor link kind "
                    f"{_row['link']!r} on day {_row.get('day')} "
                    f"for {_row.get('town')}:{_row.get('good')}; "
                    f"market.validate cannot check an identity "
                    f"it does not know")
            _s1_by_day[_k] = (_b, _s)
        worst_stock = 0.0
        for r in self.day_records:
            _s1b, _s1s = _s1_by_day.get((r.day, r.town, r.good),
                                        (0.0, 0.0))
            expect = (r.stock_open + r.flow_to_distributor
                      + r.flow_to_distributor_contract
                      + _s1b - _s1s
                      - r.sold_from_stock - r.spoiled)
            gap = abs(r.stock_close - expect)
            worst_stock = max(worst_stock, gap)
            r.gap_stock = gap
        if worst_stock > TOL:
            gaps.append(f"market stock identity worst gap {worst_stock:.6f}")
        else:
            checks.append(
                f"market stock identity holds on {len(self.day_records)} "
                f"market-days (worst gap {worst_stock:.2e})")
        # Demand identity per day record (exact, items-based):
        # items demand + backlog_open = filled_today + filled_backlog
        # + backlog_close. Downstream demand with no company is a
        # coverage gap, not a rounding error.
        worst_demand = 0.0
        worst_unmatched = 0.0
        for r in self.day_records:
            gap = abs(r.gap_demand)
            worst_demand = max(worst_demand, gap)
            worst_unmatched = max(worst_unmatched, r.demand_unmatched)
        if worst_demand > TOL:
            gaps.append(f"market demand identity worst gap {worst_demand:.6f}")
        else:
            checks.append(
                f"market demand identity holds on {len(self.day_records)} "
                f"market-days (worst gap {worst_demand:.2e})")
        if worst_unmatched > TOL:
            gaps.append(
                f"market demand without a buyer company: {worst_unmatched:.2f}")
        else:
            checks.append("market demand fully carried by buyer items")
        # Stock identity per distributor (recomputed from day records
        # is not available per distributor, so check the stock
        # conservation fields directly: bought - sold - spoiled must
        # equal current stock for operating distributors, since
        # stock starts at 0 and only those three move it, except
        # closure sales which count as sold and closure spoil which
        # counts as spoiled).
        for d in self.distributors.values():
            expect = d.bought_total - d.sold_total - d.spoiled_total
            if d.status == "closed":
                expect = 0.0
            if abs(d.stock - expect) > TOL:
                gaps.append(f"distributor {d.name} stock off by "
                            f"{d.stock - expect:.6f}")
        checks.append(
            f"distributor stock identity checked on "
            f"{len(self.distributors)} distributors")
        # Successor S1 facility identity: bought - sold - loss
        # == stock per distributor facility/good, mirror ==
        # authority, basis present whenever stock is held.
        for d in self.distributors.values():
            if d.good not in SUCCESSOR_GOODS or getattr(
                    self, "_successor_off", False):
                continue
            fid = getattr(d, "facility_id", "") or ""
            fac = self.cw.facilities.get(fid) if fid else None
            if fac is None:
                if d.status != "closed":
                    gaps.append(
                        f"successor distributor {d.name} has no "
                        f"facility record")
                continue
            fstock = float(fac.stock.get(d.good, 0.0))
            fexpect = (float(fac.bought.get(d.good, 0.0))
                       - float(fac.sold.get(d.good, 0.0))
                       - float(fac.loss.get(d.good, 0.0))
                       + float(fac.recycled.get(d.good, 0.0)))
            if abs(fstock - fexpect) > TOL:
                gaps.append(
                    f"successor facility {d.name} stock off by "
                    f"{fstock - fexpect:.6f}")
            if abs(d.stock - fstock) > TOL:
                gaps.append(
                    f"successor distributor {d.name} mirror off "
                    f"by {d.stock - fstock:.6f}")
            if fstock > 0 and float(
                    getattr(d, "cost_basis", 0.0)) <= 0:
                gaps.append(
                    f"successor distributor {d.name} holds "
                    f"basis-less stock {fstock:.6f}")
        # BA1 facility identity, every market good not on the
        # successor path: facility exists (operating/pending),
        # bought + recycled - sold - loss == stock, mirror ==
        # authority, capacity > 0 and binds (stock <= capacity),
        # owner/kind/town match, provisions can hold the good.
        # Forged scalar stock (mirror without facility move)
        # and forged facility stock (no ledger) both name here.
        if not getattr(self, "_ba1_off", False):
            from world_sim.construction import facility_can_hold
            _ba1_checked = 0
            for d in self.distributors.values():
                if self._successor_active(d):
                    continue
                fid = getattr(d, "facility_id", "") or ""
                fac = self.cw.facilities.get(fid) if fid else None
                if fac is None:
                    if d.status != "closed":
                        gaps.append(
                            f"BA1 distributor {d.name} ({d.good}) "
                            f"has no facility record")
                    continue
                _ba1_checked += 1
                fstock = float(fac.stock.get(d.good, 0.0))
                fexpect = (float(fac.bought.get(d.good, 0.0))
                           - float(fac.sold.get(d.good, 0.0))
                           - float(fac.loss.get(d.good, 0.0))
                           + float(fac.recycled.get(d.good, 0.0)))
                if abs(fstock - fexpect) > TOL:
                    gaps.append(
                        f"BA1 facility {d.name} ({d.good}) stock "
                        f"off by {fstock - fexpect:.6f}")
                if abs(d.stock - fstock) > TOL:
                    gaps.append(
                        f"BA1 distributor {d.name} ({d.good}) "
                        f"mirror off by {d.stock - fstock:.6f}")
                _cap = float(fac.capacity.get(d.good, 0.0))
                if _cap <= 0:
                    gaps.append(
                        f"BA1 facility {d.name} ({d.good}) "
                        f"capacity {_cap:.6f} not positive")
                if fstock > _cap + TOL:
                    gaps.append(
                        f"BA1 facility {d.name} ({d.good}) stock "
                        f"{fstock:.6f} over capacity {_cap:.6f}")
                if (fac.kind != "distributor"
                        or fac.owner_id != d.company_id
                        or fac.town != d.town
                        or not facility_can_hold(fac, d.good)):
                    gaps.append(
                        f"BA1 facility {d.name} ({d.good}) "
                        f"kind/owner/town/provisions mismatch")
            checks.append(
                f"BA1 distributor facility identity checked on "
                f"{_ba1_checked} distributors")
            for _row in getattr(
                    self, "distributor_stock_rows", None) or []:
                if (not _row.get("buyer_id")
                        or not _row.get("seller_id")) \
                        and not _row.get("reason"):
                    gaps.append(
                        f"BA1 stock row day {_row.get('day')} "
                        f"{_row.get('town')}:{_row.get('good')} "
                        f"link {_row.get('link')} missing "
                        f"buyer/seller id with no reason")
        # BA2 producer finished-stock identity: one facility
        # per market-good producer op, owner/capacity>0,
        # stock <= capacity, bought+recycled-sold-loss == stock
        # (production basis), basis-less excess named, closed
        # stock zero, duplicate/orphan named, rows carry ids.
        if not getattr(self, "_ba2_off", False):
            from world_sim.construction import facility_can_hold
            _reg2 = self._registry()
            _ba2_checked = 0
            # Fake-world validator tests carry a partial cw
            # (no operations/facilities; ops without output):
            # name/skip, never crash. Real worlds take the
            # identical checks below at identical strength.
            _cw2 = getattr(self, "cw", None)
            _ops2 = getattr(_cw2, "operations", None) or {}
            _facs2 = getattr(_cw2, "facilities", None) or {}
            _prod_facs = [f for f in _facs2.values()
                          if getattr(f, "kind", "") == "producer"]
            for _op in _ops2.values():
                _out = getattr(_op, "output", None)
                if _out not in GOODS:
                    continue
                _eid = str(getattr(_op, "entity_id", "") or "")
                _mine = [f for f in _prod_facs
                         if str(getattr(f, "entity_id", "")
                                or "").startswith(
                                    f"{_eid}:producer:")]
                if len(_mine) != 1:
                    gaps.append(
                        f"BA2 producer {_eid} "
                        f"({_out}) facility count "
                        f"{len(_mine)} != 1")
                    continue
                _fac = _mine[0]
                _fid = str(getattr(_fac, "entity_id", "") or "")
                _ba2_checked += 1
                _g = _out
                _stock = float((getattr(_fac, "stock", None)
                                or {}).get(_g, 0.0))
                _expect = self._producer_backed(_fac, _g)
                if abs(_stock - _expect) > TOL:
                    gaps.append(
                        f"BA2 facility {_fid} stock "
                        f"off by {_stock - _expect:.6f} "
                        f"(basis-less or forged stock)")
                _cap = float((getattr(_fac, "capacity", None)
                              or {}).get(_g, 0.0))
                if _cap <= 0:
                    gaps.append(
                        f"BA2 facility {_fid} "
                        f"capacity {_cap:.6f} not positive")
                if _stock > _cap + TOL:
                    gaps.append(
                        f"BA2 facility {_fid} stock "
                        f"{_stock:.6f} over capacity {_cap:.6f}")
                if _stock < -TOL:
                    gaps.append(
                        f"BA2 facility {_fid} stock "
                        f"negative {_stock:.6f}")
                _comp = (_reg2.company_for_source(_eid)
                         if _reg2 is not None else None)
                if (getattr(_fac, "town", None)
                        != getattr(_op, "town", None)
                        or getattr(_fac, "provisions", None)
                        is None
                        or not facility_can_hold(_fac, _g)
                        or (_comp is not None
                            and getattr(_fac, "owner_id", "")
                            != _comp.entity_id
                            and getattr(_fac, "owner_id", "")
                            != _eid)):
                    gaps.append(
                        f"BA2 facility {_fid} "
                        f"kind/owner/town/provisions mismatch")
                if getattr(_op, "producer_facility_id", "") \
                        != _fid:
                    gaps.append(
                        f"BA2 producer {_eid} facility "
                        f"link mismatch")
            for _fac in _prod_facs:
                _fid = str(getattr(_fac, "entity_id", "") or "")
                _oid = _fid.split(":producer:")[0]
                if _oid not in _ops2:
                    _g = _fid.split(":producer:")[-1]
                    _stock = float((getattr(_fac, "stock", None)
                                    or {}).get(_g, 0.0))
                    _status = getattr(_fac, "status", "")
                    if _status != "closed" or _stock > TOL:
                        gaps.append(
                            f"BA2 facility {_fid} "
                            f"orphan/closed-op stock "
                            f"{_stock:.6f} status {_status}")
            _rows2 = getattr(self, "producer_stock_rows", None) or []
            for _row in _rows2:
                if (not _row.get("buyer_id")
                        or not _row.get("seller_id")
                        or not _row.get("seller_op_id")
                        or not _row.get("facility_id")) \
                        and not _row.get("reason"):
                    gaps.append(
                        f"BA2 stock row day {_row.get('day')} "
                        f"{_row.get('town')}:{_row.get('good')} "
                        f"link {_row.get('link')} missing id "
                        f"with no reason")
            _produced_n = sum(1 for r in _rows2
                              if r.get("link") == "production"
                              and float(r.get("qty", 0)) > 0)
            _sold_n = sum(1 for r in _rows2
                          if r.get("link") in (
                              "spot_fill", "contract_delivery",
                              "distributor_buy", "transport_stage",
                              "border_export_stage")
                          and float(r.get("qty", 0)) > 0)
            _carry_n = sum(1 for r in self.day_records
                           if float(getattr(
                               r, "producer_closing", 0.0)) > 0)
            checks.append(
                f"BA2 producer facility identity checked on "
                f"{_ba2_checked} producer ops (produced rows "
                f"{_produced_n}, sold rows {_sold_n}, "
                f"unsold-carry records {_carry_n})")
        # Successor S2 store identity (register 6138): bought +
        # recycled - sold - loss == stock per store facility and
        # successor good, retail sold being named household
        # consumption; every retail row's household item cut
        # equals its funded qty and its family debit equals the
        # store credit plus the buyer-borne tax (6139).
        _retail_rows = [r for r in
                        getattr(self, "successor_sales", None) or []
                        if r.get("link") == "store_to_household"]
        for _fac in self.cw.facilities.values():
            if _fac.kind != "store":
                continue
            for _good in SUCCESSOR_GOODS:
                _stock = float(_fac.stock.get(_good, 0.0))
                _expect = (float(_fac.bought.get(_good, 0.0))
                           + float(_fac.recycled.get(_good, 0.0))
                           - float(_fac.sold.get(_good, 0.0))
                           - float(_fac.loss.get(_good, 0.0)))
                if abs(_stock - _expect) > TOL:
                    gaps.append(
                        f"successor store {_fac.entity_id} {_good} "
                        f"stock off by {_stock - _expect:.6f}")
        for _row in _retail_rows:
            if abs((float(_row["item_before"])
                    - float(_row["item_after"]))
                   - float(_row["qty"])) > TOL:
                gaps.append(
                    f"successor retail item cut != funded qty day "
                    f"{_row['day']} {_row['town']}:{_row['good']}")
            if abs(float(_row.get("family_debit",
                                  float(_row["amount"])
                                  + float(_row["tax"])))
                   - float(_row["seller_received"])
                   - float(_row["tax"])) > TOL \
                    or abs(float(_row["amount"])
                           - float(_row["seller_received"])) > TOL:
                gaps.append(
                    f"successor retail debit != credit + tax day "
                    f"{_row['day']} {_row['town']}:{_row['good']}")
            if abs(float(_row["consumed"]) - float(_row["qty"])) > TOL:
                gaps.append(
                    f"successor retail consumed != qty day "
                    f"{_row['day']} {_row['town']}:{_row['good']}")
        if _retail_rows:
            checks.append(
                f"successor retail identity checked on "
                f"{len(_retail_rows)} rows")
        # Tax recomputation (6139), independent on purpose: this
        # block carries its own resale kind set and its own rate
        # arithmetic, sharing no predicate or helper with the
        # charging code, so an exemption leaked to spot_sale
        # fails here instead of moving the check (6136 lesson).
        # Rates are the raw tier inputs recorded at charge time,
        # never current policy -- a mid-run policy cut must not
        # flag honest earlier rows. Scope named honestly:
        # _transfer rows + successor retail only; the freight,
        # facility-arrival, buffer and refuse-fallback replicas
        # stay unvalidated until the T2 fiscal panel.
        _validator_resale_kinds = {
            "successor_warehouse_sale", "successor_store_sale",
            "distributor_buy", "distributor_sale"}
        # Every _transfer kind, enumerated statically from call
        # sites (market.py plus the food_transfer and
        # refuse_haul_fee replicas that call it), never from
        # observed rows. A kind in no set fails loud; the old
        # silent-tax default left the trap armed for the next kind.
        _validator_taxed_kinds = {
            "warehouse_sale", "spot_sale", "contract_delivery",
            "closure_sale", "food_transfer", "refuse_haul_fee"}
        _validator_penalty_kinds = {"breach_fee", "shortfall_fee"}
        _tax_bad = []
        _tax_rows_all = getattr(self, "transfer_tax_rows", None) or []
        for _row in _tax_rows_all:
            if str(_row["kind"]) in _validator_penalty_kinds:
                _fee = float(_row.get("fee_assessed", 0.0))
                _want_fee = (0.10 * float(_row.get("missed_qty", 0.0))
                             * float(_row.get("contract_price", 0.0)))
                if (float(_row["tax"]) != 0.0
                        or not _row.get("contract_id")
                        or abs(_fee - _want_fee) > TOL
                        or abs(float(_row["paid"])
                               + float(_row.get("unpaid", 0.0))
                               - _fee) > TOL):
                    _tax_bad.append(
                        f"day {_row['day']} {_row['kind']} penalty row "
                        f"fails tax-0/contract-id/fee recomputation")
                continue
            if str(_row["kind"]) not in (
                    _validator_resale_kinds | _validator_taxed_kinds):
                _tax_bad.append(
                    f"day {_row['day']} unknown transfer kind "
                    f"{_row['kind']!r} in no validator set")
                continue
            _rates = _row.get("tier_rates") or {}
            _rate = sum(float(v) for v in _rates.values())
            _paid = float(_row["paid"])
            _tax = float(_row["tax"])
            if (str(_row["kind"]) in _validator_resale_kinds
                    and not _row.get("exemption_disabled", False)):
                _want = 0.0
                _exact = _tax != 0.0
            else:
                _want = _paid * _rate
                _exact = False
            _tiers = (sum(float(v) for v in
                          (_row.get("tier_credits") or {}).values())
                      + sum(float(v) for v in
                            (_row.get("tier_skipped") or {}).values()))
            if (_exact or abs(_tax - _want) > TOL
                    or abs(_paid - float(_row["net"]) - _tax) > TOL
                    or abs(_tiers - _tax) > TOL
                    or set(_rates) != {"country", "state",
                                       "county", "town"}):
                _tax_bad.append(
                    f"day {_row['day']} {_row['kind']} "
                    f"{_row['town']}: tax {_tax:.6f} != recomputed "
                    f"{_want:.6f} (tiers {_tiers:.6f})")
        if _tax_bad:
            gaps.append(
                f"transfer tax recomputation failed on "
                f"{len(_tax_bad)} rows (first {_tax_bad[0]})")
        elif _tax_rows_all:
            checks.append(
                f"transfer tax recomputed clean on "
                f"{len(_tax_rows_all)} rows")
        _retail_tax_bad = []
        _retail_tax_checked = 0
        for _row in _retail_rows:
            _rates = _row.get("tier_rates")
            if not _rates:
                continue  # pre-6139 checkpoint row, no tier inputs
            _retail_tax_checked += 1
            _rate = sum(float(v) for v in _rates.values())
            _tax = float(_row["tax"])
            _want = float(_row["amount"]) * _rate
            _tiers = (sum(float(v) for v in
                          (_row.get("tier_credits") or {}).values())
                      + sum(float(v) for v in
                            (_row.get("tier_skipped") or {}).values()))
            if (abs(_tax - _want) > TOL
                    or abs(_tiers - _tax) > TOL
                    or set(_rates) != {"country", "state",
                                       "county", "town"}):
                _retail_tax_bad.append(
                    f"day {_row['day']} {_row['town']}:"
                    f"{_row['good']}: tax {_tax:.6f} != recomputed "
                    f"{_want:.6f} (tiers {_tiers:.6f})")
        if _retail_tax_bad:
            gaps.append(
                f"retail tax recomputation failed on "
                f"{len(_retail_tax_bad)} rows "
                f"(first {_retail_tax_bad[0]})")
        elif _retail_tax_checked:
            checks.append(
                f"retail tax recomputed clean on "
                f"{_retail_tax_checked} rows")
        # Demand/backlog account is proved exactly per record above
        # (gap_demand); this block is intentionally removed, not
        # weakened: the residual form it replaced is not an identity.
        # Contract identity (4-term; 3-term for live contracts).
        for c in self.contracts.values():
            total = c.delivered + c.outstanding + c.breached + c.released
            if abs(total - c.volume) > TOL:
                gaps.append(f"contract {c.contract_id} identity off by "
                            f"{total - c.volume:.6f}")
            if c.status == "live" and (c.released != 0.0):
                gaps.append(f"live contract {c.contract_id} has released "
                            f"volume {c.released:.6f}")
        checks.append(
            f"contract identity holds on {len(self.contracts)} contracts")
        # FT lane Q3 reader (b): per-buyer transfer-needs identity
        # (filled + backlog_close == need per (town, good,
        # buyer_key) at 1e-6). Reader (c) is the outside reader.
        _tn_gaps = 0
        for _row in self.transfer_needs:
            _key = (int(_row["day"]), str(_row["town"]),
                    str(_row["good"]), str(_row["buyer_key"]))
            _filled = self._transfer_needs_filled.get(_key, 0.0)
            _close = self._transfer_needs_backlog_close.get(_key, 0.0)
            _need = float(_row["need"])
            if abs((_filled + _close) - _need) > TOL:
                _tn_gaps += 1
                gaps.append(
                    f"transfer_needs identity failed day {_key[0]} "
                    f"{_key[1]} {_key[2]} {_key[3]}: filled "
                    f"{_filled:.6f} + close {_close:.6f} != need "
                    f"{_need:.6f}")
        if _tn_gaps == 0 and self.transfer_needs:
            checks.append(
                f"transfer_needs identity holds on "
                f"{len(self.transfer_needs)} rows")
        if self.transfer_needs_missing:
            gaps.append(
                f"transfer_needs missing rows: "
                f"{len(self.transfer_needs_missing)} "
                f"(first {self.transfer_needs_missing[0]})")
        if self.transfer_needs_mismatches:
            gaps.append(
                f"transfer_needs qty mismatches: "
                f"{len(self.transfer_needs_mismatches)} "
                f"(first {self.transfer_needs_mismatches[0]})")
        _rok, _rchecks, _rgaps = self.transfer_needs_reader.validate()
        checks.extend(_rchecks)
        gaps.extend(_rgaps)
        # Transfer identity.
        if abs(self.mkt_paid_total - (self.mkt_received_net_total
                                      + self.mkt_tax_total)) > TOL:
            gaps.append("market transfer identity broken: paid != "
                        "received + tax")
        else:
            checks.append(
                f"market transfers reconcile: paid "
                f"${self.mkt_paid_total:,.2f} = received "
                f"${self.mkt_received_net_total:,.2f} + tax "
                f"${self.mkt_tax_total:,.2f}")
        # R3 affordability: per-kind transfer identity, skipped-tax
        # decomposition, and the backstop detector. The backstop
        # fires only when a fill escaped its take-cap; any firing
        # fails validate() loud, never silent.
        _paid_by_kind = getattr(self, "mkt_paid_by_kind", None) or {}
        _received_by_kind = getattr(
            self, "mkt_received_by_kind", None) or {}
        _tax_by_kind = getattr(self, "mkt_tax_by_kind", None) or {}
        _skipped_by_kind = getattr(
            self, "mkt_skipped_by_kind", None) or {}
        for _kind in sorted(_paid_by_kind):
            _gap = abs(_paid_by_kind[_kind] - (
                _received_by_kind.get(_kind, 0.0)
                + _tax_by_kind.get(_kind, 0.0)))
            if _gap > TOL:
                gaps.append(
                    f"market transfer identity broken for kind {_kind}: "
                    f"paid {_paid_by_kind[_kind]:.6f} != received "
                    f"{_received_by_kind.get(_kind, 0.0):.6f} + tax "
                    f"{_tax_by_kind.get(_kind, 0.0):.6f}")
        _skipped_total = float(sum(
            float(r.get("tax_share", 0.0))
            for r in (getattr(self, "transfer_tax_skipped", None) or [])))
        _skipped_by_kind_total = float(sum(_skipped_by_kind.values()))
        if abs(_skipped_total - _skipped_by_kind_total) > TOL:
            gaps.append(
                "market skipped-tax decomposition broken: records "
                f"{_skipped_total:.6f} != by-kind "
                f"{_skipped_by_kind_total:.6f}")
        _backstop_total = float(
            getattr(self, "mkt_backstop_shortfall_total", 0.0) or 0.0)
        if _backstop_total > TOL:
            _firings = len(getattr(self, "mkt_backstop_unpaid", None) or [])
            gaps.append(
                f"market affordability backstop fired {_firings} times: "
                f"shortfall {_backstop_total:.6f} routed to unpaid")
        else:
            checks.append(
                "market affordability backstop silent: no shortfall "
                f"routed to unpaid (skipped tax "
                f"${_skipped_total:,.2f})")
        # :19942 settlement identity per day record: the buyer-paid
        # gross equals seller-received plus tax, and no company
        # fill is left unpaid (household flow is shadow by design
        # and never counted here).
        spot_bad = 0
        worst_spot = 0.0
        worst_unpaid = 0.0
        for r in self.day_records:
            gap = abs(r.spot_settled_cash
                      - (r.spot_seller_received + r.spot_settled_tax))
            worst_spot = max(worst_spot, gap)
            worst_unpaid = max(worst_unpaid, abs(r.spot_unpaid_qty))
            if gap > TOL or abs(r.spot_unpaid_qty) > TOL:
                spot_bad += 1
                gaps.append(
                    f"day {r.day} {r.town} {r.good}: spot settlement "
                    f"cash {r.spot_settled_cash:.6f} != received "
                    f"{r.spot_seller_received:.6f} + tax "
                    f"{r.spot_settled_tax:.6f}, unpaid "
                    f"{r.spot_unpaid_qty:.6f}")
        if spot_bad == 0:
            checks.append(
                f"market spot settlement identity holds on "
                f"{len(self.day_records)} market-days "
                f"(worst gap {worst_spot:.2e}, unpaid "
                f"{worst_unpaid:.2e})")
        # :19942 margin identity per operation-day, read from the
        # margin record published by CompaniesWorld._merge_day onto
        # the shared cw: the capital payment equals the margin due
        # minus the margin on sold units (the unsold-output margin;
        # the unsold qty is floored at 0 by the min() in
        # _merge_day, so sold never exceeds the booking basis).
        margin_rows = getattr(self.cw, "spot_margin_rows", None) or []
        margin_bad = 0
        worst_margin = 0.0
        _ba4v = not _ba4_off_market(self)
        for row in margin_rows:
            if _ba4v:
                gap = abs(float(row["margin_paid_to_company"])
                          + float(row.get("margin_unpaid_sold", 0.0))
                          - float(row["margin_on_sold"]))
            else:
                gap = abs(float(row["margin_paid_to_company"])
                          - (float(row["margin_due"])
                             - float(row["margin_on_sold"])))
            worst_margin = max(worst_margin, gap)
            if gap > TOL:
                margin_bad += 1
                gaps.append(
                    f"day {row['day']} {row['operation_id']}: spot "
                    f"margin paid "
                    f"{row['margin_paid_to_company']:.6f} != due "
                    f"{row['margin_due']:.6f} - sold "
                    f"{row['margin_on_sold']:.6f}")
        if margin_bad == 0:
            checks.append(
                f"market spot margin identity holds on "
                f"{len(margin_rows)} operation-days "
                f"(worst gap {worst_margin:.2e})")
        # :23601 aggregate + coverage: the per-row identity above
        # holds on the pre-fix control too (the leak is a coverage
        # failure, not a per-row failure), so identity alone cannot
        # catch a double payment. Aggregate: per operation, paid
        # must equal due minus on_sold over the whole run. Coverage:
        # every (day, operation) sold qty must be netted by a
        # next-day ordinary row (day+1, sold_qty covering the qty)
        # or a true-up row (day, sold_qty covering the qty). Pairs
        # on the current day are the terminal true-up's domain and
        # are excluded here: validate() also runs on fixtures and
        # other runners that never call the terminal true-up; the
        # runner's spot-section recomputation requires full
        # coverage including the final day.
        by_op: Dict[str, Tuple[float, float, float]] = {}
        netted: Dict[Tuple[int, str], float] = {}
        for r in margin_rows:
            oid = str(r["operation_id"])
            due, sold, paid = by_op.get(oid, (0.0, 0.0, 0.0))
            by_op[oid] = (due + float(r["margin_due"]),
                          sold + float(r["margin_on_sold"]),
                          paid + float(r["margin_paid_to_company"]))
            day = int(r["day"])
            if r.get("true_up"):
                key = (day, oid)
            else:
                key = (day - 1, oid)
            netted[key] = netted.get(key, 0.0) + float(r["sold_qty"])
        agg_worst = 0.0
        _unpaid_by_op = {}
        for r in margin_rows:
            _unpaid_by_op[str(r["operation_id"])] = _unpaid_by_op.get(
                str(r["operation_id"]), 0.0) + float(
                r.get("margin_unpaid_sold", 0.0))
        for oid in sorted(by_op):
            due, sold, paid = by_op[oid]
            gap = abs(paid + _unpaid_by_op.get(oid, 0.0) - sold) \
                if _ba4v else abs(paid - (due - sold))
            agg_worst = max(agg_worst, gap)
            if gap > TOL:
                gaps.append(
                    f"spot margin aggregate identity: {oid} paid "
                    f"{paid:.6f} != due {due:.6f} - on_sold "
                    f"{sold:.6f} (gap {gap:.6e})")
        if by_op:
            checks.append(
                f"spot margin aggregate identity: {len(by_op)} ops, "
                f"worst gap {agg_worst:.3e}")
        # :23625: the sold reference for every check below is the
        # union of the three netted legs (spot + contract flow +
        # Phase 2 buys). Phase 2b is NOT in the union: recorded,
        # never netted (panel 3410-3423, B 5-0).
        _sold_union: Dict[Tuple[int, str], float] = {}
        for _src in (getattr(self, "spot_sold_by_op", None) or {},
                     getattr(self, "contract_sold_by_op", None) or {},
                     getattr(self, "distributor_bought_by_op", None) or {}):
            for (_d, _o), _q in _src.items():
                _key = (int(_d), str(_o))
                _sold_union[_key] = _sold_union.get(_key, 0.0) + float(_q)
        # :23625 per-leg aggregate: the row columns must sum to the
        # writer dicts per leg (contract + Phase 2 over ALL rows
        # incl. true-up clawbacks, which carry their leg split; 2b
        # over ordinary rows only -- true-ups never carry 2b, it is
        # never netted). Writer side counts sale days before the
        # current day, plus final-day pairs that have a terminal row
        # (the terminal true-up covers them); 2b counts sale days
        # before the current day only. Same predicate + TOL 1e-6 as
        # the spot-section recomputation.
        _term_pairs = {(int(r["day"]), str(r["operation_id"]))
                       for r in margin_rows
                       if r.get("true_up") == "terminal"}
        _cur_day_v = int(getattr(self, "day", 0) or 0)
        _leg_rows = {"contract": 0.0, "distributor": 0.0,
                     "distributor_2b": 0.0}
        for _r in margin_rows:
            _leg_rows["contract"] += float(_r.get("contract_sold_qty", 0.0))
            _leg_rows["distributor"] += float(
                _r.get("distributor_sold_qty", 0.0))
            if not _r.get("true_up"):
                _leg_rows["distributor_2b"] += float(
                    _r.get("distributor_2b_qty", 0.0))
        for _name, _src, _col, _incl_term in (
                ("contract",
                 getattr(self, "contract_sold_by_op", None) or {},
                 "contract", True),
                ("distributor",
                 getattr(self, "distributor_bought_by_op", None) or {},
                 "distributor", True),
                ("distributor_2b",
                 getattr(self, "distributor_bought_2b_by_op", None) or {},
                 "distributor_2b", False)):
            _w = 0.0
            for (_d, _o), _q in _src.items():
                if int(_d) < _cur_day_v or (
                        _incl_term
                        and (int(_d), str(_o)) in _term_pairs):
                    _w += float(_q)
            _leg_gap = abs(_leg_rows[_col] - _w)
            if _leg_gap > TOL:
                gaps.append(
                    f"spot margin {_name} leg: rows "
                    f"{_leg_rows[_col]:.6f} != sold {_w:.6f} "
                    f"(gap {_leg_gap:.6e})")
        if not any(g.startswith("spot margin contract leg")
                   or g.startswith("spot margin distributor leg")
                   or g.startswith("spot margin distributor_2b leg")
                   for g in gaps):
            checks.append(
                "spot margin per-leg aggregate: row columns sum to "
                "the writer dicts per leg")
        unnetted: List[Tuple[int, str, float]] = []
        for (day, oid), qty in sorted(_sold_union.items()):
            if float(qty) <= 0.0 or int(day) >= int(self.day):
                continue
            if netted.get((int(day), str(oid)), 0.0) < float(qty) - TOL:
                unnetted.append((int(day), str(oid), float(qty)))
        if unnetted:
            for day, oid, qty in unnetted[:10]:
                gaps.append(
                    f"spot margin coverage: day {day} op {oid} sold "
                    f"{qty:.6f} never netted by a next-day or "
                    f"true-up row")
            if len(unnetted) > 10:
                gaps.append(
                    f"spot margin coverage: {len(unnetted)} unnetted "
                    f"(day, operation) pairs")
        else:
            checks.append(
                "spot margin coverage: 0 unnetted (day, operation) pairs")
        # :23601 fix 2 (register 3098-3122 Q1): reader-only class fix,
        # extending the fix-1 checks. The per-row, aggregate and
        # coverage checks above cannot catch a consistent forgery or
        # duplicate: a duplicated row moves both sides of every
        # identity equally, and coverage only checks netted >= sold.
        # Six checks, same predicate and same TOL 1e-6 as the
        # spot-section recomputation, covering ALL margin rows
        # (ordinary + true-up). Sale-day keying: a true-up row's day
        # IS its sale day; an ordinary row booked on day D nets sale
        # day D-1.
        # (1) Uniqueness: one row per (sale-day, operation, kind),
        # and at most one true-up row per (sale-day, operation)
        # across kinds (a terminal + closure double-book on day 360
        # is barred, brief §2.3 dedup).
        row_keys: Dict[Tuple[int, str, str], int] = {}
        tu_per_pair: Dict[Tuple[int, str], int] = {}
        for r in margin_rows:
            oid = str(r["operation_id"])
            sday = int(r["day"]) if r.get("true_up") else int(r["day"]) - 1
            kind = str(r.get("true_up") or "ordinary")
            key = (sday, oid, kind)
            row_keys[key] = row_keys.get(key, 0) + 1
            if r.get("true_up"):
                tkey = (sday, oid)
                tu_per_pair[tkey] = tu_per_pair.get(tkey, 0) + 1
        dup_bad = 0
        for (sday, oid, kind), n in sorted(row_keys.items()):
            if n > 1:
                dup_bad += 1
                gaps.append(
                    f"spot margin duplicate row: day {sday} op {oid} "
                    f"kind {kind} appears {n} times")
        for (sday, oid), n in sorted(tu_per_pair.items()):
            if n > 1:
                dup_bad += 1
                gaps.append(
                    f"spot margin duplicate true-up row: day {sday} "
                    f"op {oid} has {n} true-up rows")
        if dup_bad == 0:
            checks.append(
                "spot margin uniqueness: one row per "
                "(sale-day, operation, kind)")
        # (2) Over-netting: per (sale-day, operation), the sold_qty
        # summed over all rows netting that sale day (netted, built
        # in the aggregate block above) must not exceed the sold qty.
        over_bad = 0
        for (sday, oid), total in sorted(netted.items()):
            sold_qty = float(_sold_union.get((sday, oid), 0.0))
            if total > sold_qty + TOL:
                over_bad += 1
                gaps.append(
                    f"spot margin over-netted: day {sday} op {oid} "
                    f"netted {total:.6f} > sold {sold_qty:.6f}")
        if over_bad == 0:
            checks.append("spot margin over-netting: 0 over-netted pairs")
        # :23601 fix 2 rate authority: NEVER the last ordinary-row
        # rate (F1 poisons it). For every row, ordinary or true-up:
        # the live operation's margin where the op is live, else the
        # creation/permit margin via the recorded found-row link
        # (register 6341); no source is a
        # named gap (no-skip rule).
        live_ops = getattr(self.cw, "operations", None) or {}
        _permit_auth = _recorded_permit_auth(self.cw)
        _opened_map, _closed_map = _op_lifespans(self.cw)
        _cur_day = max(int(getattr(self, "day", 0) or 0),
                       int(getattr(self.cw, "day", 0) or 0))
        # :23601 fix 3 (register 3123-3147 Q1): rate-field cross-check
        # on EVERY margin row (ordinary + true-up), qty-independent:
        # margin_rate == authoritative rate within TOL. The on_sold
        # check alone is vacuous at qty 0 and never reads the row's
        # own rate field (F3). The due check is re-anchored to live
        # capacity x authoritative rate -- NEVER the row's own rate
        # field (the row-rate form self-verifies against a forged
        # rate and is deleted, not kept).
        # (3) Rate cross-check per row: on_sold == qty x authoritative
        # rate, plus margin_rate == authoritative rate. (3b) Due +
        # sold_qty per ordinary capacity-basis row. (4) Non-negativity
        # and sign per row. (5) Op-lifespan day range: a row's sale
        # day must lie in [opened_day - 1, closure_day] (closed) or
        # [opened_day - 1, current day] (live) -- the first ordinary
        # row books on opened_day itself, netting the pre-opening day
        # at qty 0 (fixture-measured). (6) Content duplicate,
        # actual-basis ordinary rows only: identical (qty, rate, due,
        # on_sold, paid) on two sale days. The capacity-basis form is
        # REFUTED by measurement (33 legitimate groups on the
        # canonical run: steady buyers repeat the same round qty)
        # and does not ship; the sold_qty + due checks catch F2 on
        # capacity rows.
        # :23625 fix (register 3424-3438 Q1): per-(day, op, leg)
        # predicate, same predicate + TOL 1e-6 as the spot-section
        # recomputation. The aggregate leg check above reads leg
        # columns only in total, so a +delta/-delta compensating
        # pair on one leg across two rows cancels and evades (F7a
        # contract, F7f 2b). Per-row kind rules, against the writer
        # dicts at the row's sale day (ordinary: day-1; true-up:
        # day): ordinary -- contract/dist2 <= writer, 2b == writer
        # exactly, spot residual in [0, spot writer]; terminal --
        # contract/dist2 == writer exactly, 2b == 0.0, spot residual
        # == spot writer (full leg qtys, no ordinary row exists for
        # the final day); closure -- each leg == max(0, writer -
        # ordinary take), 2b == 0.0, spot residual likewise. The
        # exact-sum form below (per-(day, op, leg) ordinary +
        # true-up legs == writer) is the backstop for
        # conditional-headroom triples. Placement: this loop runs
        # OUTSIDE the capacity-basis branch -- F7f food rows are
        # actual-basis and the sold_qty check above is capacity-gated.
        _leg_cw = getattr(self, "contract_sold_by_op", None) or {}
        _leg_dw = getattr(self, "distributor_bought_by_op", None) or {}
        _leg_bw = getattr(self, "distributor_bought_2b_by_op", None) or {}
        _leg_sw = getattr(self, "spot_sold_by_op", None) or {}
        _leg_ord_take: Dict[Tuple[int, str], Tuple[float, float, float]] = {}
        _leg_pair_sum: Dict[Tuple[int, str], Tuple[float, float, float]] = {}
        _leg_pair_2b_ord: Dict[Tuple[int, str], float] = {}
        for _lr in margin_rows:
            _loid = str(_lr["operation_id"])
            _lsday = (int(_lr["day"]) if _lr.get("true_up")
                      else int(_lr["day"]) - 1)
            _lc = float(_lr.get("contract_sold_qty", 0.0))
            _ld = float(_lr.get("distributor_sold_qty", 0.0))
            _lb = float(_lr.get("distributor_2b_qty", 0.0))
            _ls = float(_lr["sold_qty"]) - _lc - _ld
            _lk = (_lsday, _loid)
            _a = _leg_pair_sum.get(_lk, (0.0, 0.0, 0.0))
            _leg_pair_sum[_lk] = (_a[0] + _lc, _a[1] + _ld, _a[2] + _ls)
            if not _lr.get("true_up"):
                _o = _leg_ord_take.get(_lk, (0.0, 0.0, 0.0))
                _leg_ord_take[_lk] = (_o[0] + _lc, _o[1] + _ld, _o[2] + _ls)
                _leg_pair_2b_ord[_lk] = _leg_pair_2b_ord.get(_lk, 0.0) + _lb
        leg_row_bad = 0
        leg_exact_bad = 0
        rate_bad = 0
        field_bad = 0
        sign_bad = 0
        due_bad = 0
        qty_bad = 0
        life_bad = 0
        tu_due_bad = 0
        _src_cache = {}
        _content_seen = {}
        _tu_qty_map = {}
        for _r2 in margin_rows:
            if _r2.get("true_up"):
                _k2 = (int(_r2["day"]), str(_r2["operation_id"]))
                _tu_qty_map[_k2] = _tu_qty_map.get(_k2, 0.0) + float(_r2["sold_qty"])
        for r in margin_rows:
            oid = str(r["operation_id"])
            qty = float(r["sold_qty"])
            rate = float(r["margin_rate"])
            on_sold = float(r["margin_on_sold"])
            due = float(r["margin_due"])
            sday = int(r["day"]) if r.get("true_up") else int(r["day"]) - 1
            if qty < -TOL:
                sign_bad += 1
                gaps.append(
                    f"spot margin negative sold_qty: day {r['day']} "
                    f"op {oid} qty {qty:.6f}")
            if qty > TOL:
                s_on = 1 if on_sold > TOL else (-1 if on_sold < -TOL else 0)
                s_rate = 1 if rate > TOL else (-1 if rate < -TOL else 0)
                if s_on != s_rate:
                    sign_bad += 1
                    gaps.append(
                        f"spot margin sign mismatch: day {r['day']} "
                        f"op {oid} on_sold {on_sold:.6f} "
                        f"rate {rate:.6f}")
            # Per-op sources, cached: (auth_rate, capacity, opened_day,
            # end_day, end_kind). Live ops read live; closed ops read
            # the permit join + timeline; missing is None (no-skip).
            if oid not in _src_cache:
                _live = live_ops.get(oid)
                if _live is not None:
                    _src_cache[oid] = (
                        float(getattr(_live, "margin")),
                        getattr(_live, "capacity", None),
                        getattr(_live, "opened_day", None),
                        _cur_day, "current day")
                else:
                    _pf = _permit_auth.get(oid)
                    _src_cache[oid] = (
                        (_pf[0] if _pf is not None else None),
                        (_pf[1] if _pf is not None else None),
                        _opened_map.get(oid),
                        _closed_map.get(oid), "closed day")
            _auth, _cap, _start, _end, _end_kind = _src_cache[oid]
            if _auth is None:
                rate_bad += 1
                gaps.append(
                    f"spot margin rate: no rate source for "
                    f"{'true-up' if r.get('true_up') else 'ordinary'} "
                    f"row day {r['day']} op {oid}")
            else:
                if abs(rate - _auth) > TOL:
                    field_bad += 1
                    gaps.append(
                        f"spot margin rate field mismatch: day {r['day']} "
                        f"op {oid} margin_rate {rate:.6f} != "
                        f"authoritative rate {_auth:.6f}")
                if abs(on_sold - qty * _auth) > TOL:
                    rate_bad += 1
                    gaps.append(
                        f"spot margin rate mismatch: day {r['day']} op {oid} "
                        f"on_sold {on_sold:.6f} != qty {qty:.6f} x rate "
                        f"{_auth:.6f}")
            # Due + sold_qty: ordinary capacity-basis rows only.
            # Booking: due = basis x rate, sold_qty = min(sold, basis)
            # (companies.py:1280); the sold x rate due form is
            # EXCLUDED -- measured 76414/80313 gaps on the canonical
            # run, so it false-positives on legitimate rows. The due
            # check is anchored on the AUTHORITATIVE rate (fix 3):
            # capacity x the row's own rate self-verifies against a
            # forged rate and does not ship in any form.
            if (not r.get("true_up")
                    and str(r.get("output_basis")) == "capacity"
                    and _cap is not None):
                _capf = float(_cap)
                if abs(due - _capf * _auth) > TOL:
                    due_bad += 1
                    gaps.append(
                        f"spot margin due mismatch: day {r['day']} "
                        f"op {oid} margin_due {due:.6f} != capacity "
                        f"{_capf:.6f} x authoritative rate {_auth:.6f}")
                _sold = float(_sold_union.get((sday, oid), 0.0))
                _expect_qty = _sold if _ba4v else min(_sold, _capf)
                _tu_q = _tu_qty_map.get((sday, oid), 0.0)
                if _ba4v and _tu_q>0:
                    _expect_qty = _sold - _tu_q
                if abs(qty - _expect_qty) > TOL:
                    qty_bad += 1
                    gaps.append(
                        f"spot margin sold_qty mismatch: day {sday} "
                        f"op {oid} sold_qty {qty:.6f} != min(sold "
                        f"{_sold:.6f}, capacity {_capf:.6f})")
            # :23601 fix 5 (ii): true-up due pin. _book_true_up_row
            # (companies.py:1479) hardcodes margin_due 0.0 for every
            # true-up row (terminal + closure); a nonzero due on a
            # true-up row is a named gap (X7). No sold>0 guard, no
            # basis scope: the pin is on the row kind alone.
            if r.get("true_up") and abs(due) > TOL:
                tu_due_bad += 1
                gaps.append(
                    f"spot margin true-up due: day {r['day']} "
                    f"op {oid} margin_due {due:.6f} != 0.0")
            # :23625 fix: per-row per-leg bounds (precompute above).
            # Same predicate + TOL as the recomputation. An unknown
            # true_up kind falls through to the closure rule (the
            # remainder form) -- no row kind skips the check.
            _lk = (sday, oid)
            _lc = float(r.get("contract_sold_qty", 0.0))
            _ld = float(r.get("distributor_sold_qty", 0.0))
            _lb = float(r.get("distributor_2b_qty", 0.0))
            _ls = qty - _lc - _ld
            _lcw = float(_leg_cw.get(_lk, 0.0))
            _ldw = float(_leg_dw.get(_lk, 0.0))
            _lbw = float(_leg_bw.get(_lk, 0.0))
            _lsw = float(_leg_sw.get(_lk, 0.0))
            _lkind = str(r.get("true_up") or "ordinary")
            if _lkind == "ordinary":
                if _lc > _lcw + TOL:
                    leg_row_bad += 1
                    gaps.append(
                        f"spot margin leg row: day {sday} op {oid} "
                        f"ordinary contract {_lc:.6f} > writer "
                        f"{_lcw:.6f} (gap {_lc - _lcw:.6e})")
                if _ld > _ldw + TOL:
                    leg_row_bad += 1
                    gaps.append(
                        f"spot margin leg row: day {sday} op {oid} "
                        f"ordinary distributor {_ld:.6f} > writer "
                        f"{_ldw:.6f} (gap {_ld - _ldw:.6e})")
                if abs(_lb - _lbw) > TOL:
                    leg_row_bad += 1
                    gaps.append(
                        f"spot margin leg row: day {sday} op {oid} "
                        f"ordinary distributor_2b {_lb:.6f} != writer "
                        f"{_lbw:.6f} (gap {_lb - _lbw:.6e})")
                if _ls < -TOL or _ls > _lsw + TOL:
                    leg_row_bad += 1
                    gaps.append(
                        f"spot margin leg row: day {sday} op {oid} "
                        f"ordinary spot residual {_ls:.6f} outside "
                        f"[0, {_lsw:.6f}]")
            elif _lkind == "terminal":
                if abs(_lc - _lcw) > TOL:
                    leg_row_bad += 1
                    gaps.append(
                        f"spot margin leg row: day {sday} op {oid} "
                        f"terminal contract {_lc:.6f} != writer "
                        f"{_lcw:.6f} (gap {_lc - _lcw:.6e})")
                if abs(_ld - _ldw) > TOL:
                    leg_row_bad += 1
                    gaps.append(
                        f"spot margin leg row: day {sday} op {oid} "
                        f"terminal distributor {_ld:.6f} != writer "
                        f"{_ldw:.6f} (gap {_ld - _ldw:.6e})")
                if abs(_lb) > TOL:
                    leg_row_bad += 1
                    gaps.append(
                        f"spot margin leg row: day {sday} op {oid} "
                        f"terminal distributor_2b {_lb:.6f} != 0.0")
                if abs(_ls - _lsw) > TOL:
                    leg_row_bad += 1
                    gaps.append(
                        f"spot margin leg row: day {sday} op {oid} "
                        f"terminal spot residual {_ls:.6f} != writer "
                        f"{_lsw:.6f} (gap {_ls - _lsw:.6e})")
            else:
                _oc, _od, _os = _leg_ord_take.get(_lk, (0.0, 0.0, 0.0))
                _ec = max(0.0, _lcw - _oc)
                _ed = max(0.0, _ldw - _od)
                _es = max(0.0, _lsw - _os)
                if abs(_lc - _ec) > TOL:
                    leg_row_bad += 1
                    gaps.append(
                        f"spot margin leg row: day {sday} op {oid} "
                        f"{_lkind} contract {_lc:.6f} != max(0, "
                        f"writer {_lcw:.6f} - ordinary {_oc:.6f}) "
                        f"(gap {_lc - _ec:.6e})")
                if abs(_ld - _ed) > TOL:
                    leg_row_bad += 1
                    gaps.append(
                        f"spot margin leg row: day {sday} op {oid} "
                        f"{_lkind} distributor {_ld:.6f} != max(0, "
                        f"writer {_ldw:.6f} - ordinary {_od:.6f}) "
                        f"(gap {_ld - _ed:.6e})")
                if abs(_lb) > TOL:
                    leg_row_bad += 1
                    gaps.append(
                        f"spot margin leg row: day {sday} op {oid} "
                        f"{_lkind} distributor_2b {_lb:.6f} != 0.0")
                if abs(_ls - _es) > TOL:
                    leg_row_bad += 1
                    gaps.append(
                        f"spot margin leg row: day {sday} op {oid} "
                        f"{_lkind} spot residual {_ls:.6f} != max(0, "
                        f"writer {_lsw:.6f} - ordinary {_os:.6f}) "
                        f"(gap {_ls - _es:.6e})")
            # Lifespan: sale day inside the op's booked day range.
            if _start is not None and sday < int(_start) - 1:
                life_bad += 1
                gaps.append(
                    f"spot margin row before op opened: day {sday} "
                    f"op {oid} opened day {_start}")
            if _end is not None and sday > int(_end):
                life_bad += 1
                gaps.append(
                    f"spot margin row after op {_end_kind}: day {sday} "
                    f"op {oid} {_end_kind} {_end}")
            # Content duplicate: actual-basis ordinary rows only.
            if (not r.get("true_up")
                    and str(r.get("output_basis")) == "actual"
                    and qty > TOL):
                _ckey = (oid, qty, rate, due, on_sold,
                         float(r["margin_paid_to_company"]))
                _content_seen.setdefault(_ckey, set()).add(sday)
        content_bad = 0
        for _ckey, _days in sorted(_content_seen.items()):
            if len(_days) > 1:
                content_bad += 1
                gaps.append(
                    f"spot margin content duplicate: op {_ckey[0]} "
                    f"qty {_ckey[1]:.6f} rate {_ckey[2]:.6f} due "
                    f"{_ckey[3]:.6f} on sale days {sorted(_days)}")
        # :23625 fix: exact-sum per (sale-day, operation, leg) --
        # ordinary + true-up legs == writer. Backstop for
        # conditional-headroom triples: a forgery that shifts a leg
        # between the ordinary row and the true-up row on the same
        # pair keeps every per-row bound but breaks the sum. 2b sums
        # over ordinary rows only (true-ups never carry 2b) and only
        # for sale days before the current day: the final day's 2b
        # is recorded on no row (terminal rows carry 2b 0.0 while
        # writer 2b > 0). Same scope as the aggregate above.
        for (_sday, _oid), (_sc, _sd, _ss) in sorted(
                _leg_pair_sum.items()):
            _lcw = float(_leg_cw.get((_sday, _oid), 0.0))
            _ldw = float(_leg_dw.get((_sday, _oid), 0.0))
            _lsw = float(_leg_sw.get((_sday, _oid), 0.0))
            if abs(_sc - _lcw) > TOL:
                leg_exact_bad += 1
                gaps.append(
                    f"spot margin leg exact-sum: day {_sday} op {_oid} "
                    f"contract rows {_sc:.6f} != writer {_lcw:.6f} "
                    f"(gap {_sc - _lcw:.6e})")
            if abs(_sd - _ldw) > TOL:
                leg_exact_bad += 1
                gaps.append(
                    f"spot margin leg exact-sum: day {_sday} op {_oid} "
                    f"distributor rows {_sd:.6f} != writer {_ldw:.6f} "
                    f"(gap {_sd - _ldw:.6e})")
            if abs(_ss - _lsw) > TOL:
                leg_exact_bad += 1
                gaps.append(
                    f"spot margin leg exact-sum: day {_sday} op {_oid} "
                    f"spot rows {_ss:.6f} != writer {_lsw:.6f} "
                    f"(gap {_ss - _lsw:.6e})")
            if _sday < _cur_day_v:
                _lbw = float(_leg_bw.get((_sday, _oid), 0.0))
                _sb = _leg_pair_2b_ord.get((_sday, _oid), 0.0)
                if abs(_sb - _lbw) > TOL:
                    leg_exact_bad += 1
                    gaps.append(
                        f"spot margin leg exact-sum: day {_sday} op "
                        f"{_oid} distributor_2b rows {_sb:.6f} != "
                        f"writer {_lbw:.6f} (gap {_sb - _lbw:.6e})")
        if leg_row_bad == 0:
            checks.append(
                "spot margin per-row per-leg: every row's leg columns "
                "within the writer bounds for its kind")
        if leg_exact_bad == 0:
            checks.append(
                "spot margin per-leg exact-sum: ordinary + true-up "
                "legs equal the writer dicts per (day, operation)")
        # :23601 fix 4 (register 3284-3324 Q1): ordinary/terminal
        # split from the booking calendar. The booking appends one
        # ordinary row per live op per day (companies.py _merge_day
        # :1222, loop :1245, generator/distributor kind branch :1250
        # never rows, row-append :1298, margin_due :1280); a true-up
        # row's day IS its sale day. booking_ran(sday, op) iff the
        # _merge_day booking for sale day sday ran: sday+1 <= current
        # day AND the op was live for _merge_day on day sday+1
        # (opened_day <= sday+1 <= end_live). end_live is the
        # timeline closure day for a "bankruptcy: ..." closure (the op
        # closes AFTER the margin loop, so it was live for _merge_day
        # that day) and for a "grain-starved: ..." closure (the food
        # step runs after the base chain containing _merge_day, so it
        # was live for _merge_day that day -- fix 4's before-bucket
        # for grain-starved is REFUTED by the re-gate 4 legs), and
        # closure day - 1 for any other closure reason (input-starved
        # backbone closures run BEFORE _merge_day that day); live ops
        # end at the current day. (A) ordinary row present on a
        # not-booking-ran pair is a named gap (X6: a forged ordinary
        # row on the terminal or closure pair). (B) ordinary row
        # absent on a booking-ran pair with sold > 0 is a named gap
        # (the mirror forgery: a deleted ordinary row + a full-qty
        # true-up row); sold == 0 pairs are excluded -- measured
        # 13925/94238 booking-ran pairs on the canonical run have
        # sold 0 and no row (generator/distributor kinds never row),
        # so an unconditional (B) false-positives. (C) true-up qty vs
        # the booking-derived split, only when a true-up row exists
        # (absence is coverage's domain): not-booking-ran -> qty ==
        # sold; booking-ran + capacity-basis ordinary row -> qty ==
        # sold - min(sold, capacity). booking-ran + actual-basis rows
        # skip the qty (basis unknown: F4), and pairs with no
        # lifespan source at all are named gaps. (ii) True-up due pin
        # (fix 5): every true-up row carries margin_due == 0.0
        # (companies.py:1479 hardcodes it); a nonzero due on a
        # true-up row is a named gap (X7); measured 53/53 genuine
        # true-up rows at 0.0 on the canonical run (39 terminal + 14
        # closure). (iii) Never-booked existence (fix 5):
        # booking_ran is False for generator/distributor-kind
        # companies (companies.py:1250) and no-registry-company pairs
        # (:1247) regardless of lifespan -- any ordinary row on such
        # a pair is a named never-booked gap (X8/X10); measured 0
        # genuine ordinary rows on 63 canonical / 46 150d / 17 90d
        # never-booked ops. Same predicate + TOL 1e-6 as the spot
        # recomputation.
        _split_reasons = _closure_reasons(self.cw)
        # :23601 fix 5 (iii): never-booked existence reads the
        # company registry (companies.py:1247/:1250). No registry
        # reachable, or an unpopulated registry (bare fixtures: the
        # world never stepped) -> the lookup is skipped and the split
        # falls back to the lifespan-only predicate; no gap is
        # invented from an absent registry.
        _split_registry = None
        try:
            _split_comp = self._find_obj("CompaniesWorld")
            _reg = getattr(_split_comp, "registry", None) \
                if _split_comp is not None else None
            # An unlinked registry (bare fixtures: the world never
            # stepped -- 3 seed companies exist but by_source is
            # empty, so company_for_source returns None for every op)
            # proves nothing about booking. The rule needs a linked
            # registry to distinguish "no company" from "no world".
            if _reg is not None and getattr(_reg, "by_source", None):
                _split_registry = _reg
        except Exception:
            _split_registry = None
        _never_booked_cache = {}
        _split_ord_qty = {}
        _split_ord_cnt = {}
        _split_ord_basis = {}
        _split_tu_qty = {}
        _split_tu_cnt = {}
        for r in margin_rows:
            _oid = str(r["operation_id"])
            _sday = int(r["day"]) if r.get("true_up") else int(r["day"]) - 1
            if r.get("true_up"):
                _split_tu_qty[(_sday, _oid)] = _split_tu_qty.get(
                    (_sday, _oid), 0.0) + float(r["sold_qty"])
                _split_tu_cnt[(_sday, _oid)] = _split_tu_cnt.get(
                    (_sday, _oid), 0) + 1
            else:
                _split_ord_qty[(_sday, _oid)] = _split_ord_qty.get(
                    (_sday, _oid), 0.0) + float(r["sold_qty"])
                _split_ord_cnt[(_sday, _oid)] = _split_ord_cnt.get(
                    (_sday, _oid), 0) + 1
                _split_ord_basis[(_sday, _oid)] = str(r.get("output_basis"))
        split_bad = 0
        _split_pairs = set(_split_ord_qty) | set(_split_tu_qty)
        for (_d, _o), _s in _sold_union.items():
            if float(_s) > TOL:
                _split_pairs.add((int(_d), str(_o)))
        for (_sday, _oid) in sorted(_split_pairs):
            _sold = float(_sold_union.get((_sday, _oid), 0.0))
            if _oid in _src_cache:
                _a, _c, _start, _end, _end_kind = _src_cache[_oid]
            else:
                _live = live_ops.get(_oid)
                if _live is not None:
                    _a = float(getattr(_live, "margin"))
                    _c = getattr(_live, "capacity", None)
                    _start = getattr(_live, "opened_day", None)
                    _end = _cur_day
                    _end_kind = "current day"
                else:
                    _pf = _permit_auth.get(_oid)
                    _a = _pf[0] if _pf is not None else None
                    _c = _pf[1] if _pf is not None else None
                    _start = _opened_map.get(_oid)
                    _end = _closed_map.get(_oid)
                    _end_kind = "closed day"
            if _end is not None and _end_kind == "closed day":
                _reason = _split_reasons.get(_oid)
                _end_live = (int(_end) if _reason is not None
                             and (_reason.startswith("bankruptcy:")
                                  or _reason.startswith("grain-starved:"))
                             else int(_end) - 1)
            elif _end is not None:
                _end_live = int(_end)
            else:
                _end_live = None
            if _start is None and _end is None:
                split_bad += 1
                gaps.append(
                    f"spot margin split: no lifespan source for pair "
                    f"day {_sday} op {_oid}")
                continue
            _ran = True
            if _sday + 1 > _cur_day:
                _ran = False
            elif _start is not None and _sday + 1 < int(_start):
                _ran = False
            elif _end_live is not None and _sday + 1 > _end_live:
                _ran = False
            # :23601 fix 5 (iii): a generator/distributor-kind
            # company (:1250) or a no-registry-company pair (:1247)
            # never gets a _merge_day row, regardless of lifespan.
            # No sold>0 guard on this clause (A): the X8 forgery is
            # sold == 0 by construction.
            _never_booked = False
            if _split_registry is not None:
                if _oid not in _never_booked_cache:
                    try:
                        _cc = _split_registry.company_for_source(_oid)
                    except Exception:
                        _cc = None
                    _never_booked_cache[_oid] = (
                        _cc is None
                        or getattr(_cc, "kind", None) in (
                            "generator", "distributor"))
                _never_booked = _never_booked_cache[_oid]
            if _never_booked:
                _ran = False
            if not _ran and _split_ord_cnt.get((_sday, _oid), 0) > 0:
                split_bad += 1
                if _never_booked:
                    gaps.append(
                        f"spot margin split: ordinary row present on "
                        f"never-booked pair day {_sday} op {_oid} "
                        f"sold_qty {_split_ord_qty[(_sday, _oid)]:.6f}")
                else:
                    gaps.append(
                        f"spot margin split: ordinary row present on "
                        f"terminal/closure pair day {_sday} op {_oid} "
                        f"sold_qty {_split_ord_qty[(_sday, _oid)]:.6f}")
            if (_ran and _sold > TOL
                    and _split_ord_cnt.get((_sday, _oid), 0) == 0):
                split_bad += 1
                gaps.append(
                    f"spot margin split: ordinary row absent on live "
                    f"pair day {_sday} op {_oid} sold {_sold:.6f}")
            if _split_tu_cnt.get((_sday, _oid), 0) > 0:
                if not _ran:
                    _exp = _sold
                    if abs(_split_tu_qty[(_sday, _oid)] - _exp) > TOL:
                        split_bad += 1
                        gaps.append(
                            f"spot margin split: true-up qty mismatch "
                            f"day {_sday} op {_oid} qty "
                            f"{_split_tu_qty[(_sday, _oid)]:.6f} != "
                            f"sold {_exp:.6f}")
                elif (_split_ord_cnt.get((_sday, _oid), 0) > 0
                        and _split_ord_basis.get((_sday, _oid)) == "capacity"
                        and _c is not None):
                    _exp = (_sold - _split_ord_qty.get((_sday,_oid),0.0)) if _ba4v else _sold - min(_sold, float(_c))
                    if abs(_split_tu_qty[(_sday, _oid)] - _exp) > TOL:
                        split_bad += 1
                        gaps.append(
                            f"spot margin split: true-up qty mismatch "
                            f"day {_sday} op {_oid} qty "
                            f"{_split_tu_qty[(_sday, _oid)]:.6f} != "
                            f"sold-min(sold, capacity) {_exp:.6f}")
        if rate_bad == 0:
            checks.append(
                "spot margin rate cross-check: all rows price at the "
                "live/permit margin")
        if field_bad == 0:
            checks.append(
                "spot margin rate field: every row carries the "
                "live/permit margin")
        if sign_bad == 0:
            checks.append(
                "spot margin sign: sold_qty >= 0 and "
                "sign(on_sold) == sign(rate)")
        if due_bad == 0:
            checks.append(
                "spot margin due: capacity-basis rows book "
                "due == capacity x authoritative rate")
        if tu_due_bad == 0:
            checks.append(
                "spot margin true-up due: every true-up row carries "
                "margin_due 0.0")
        if qty_bad == 0:
            checks.append(
                "spot margin sold_qty: capacity-basis rows net "
                "min(sold, capacity)")
        if life_bad == 0:
            checks.append(
                "spot margin lifespan: all rows inside the op booked "
                "day range")
        if content_bad == 0:
            checks.append(
                "spot margin content: no exact-content duplicate on "
                "actual-basis rows")
        if split_bad == 0:
            checks.append(
                "spot margin split: ordinary/terminal split matches "
                "the booking calendar")
        # Sponsor seed identity.
        if abs(self.mkt_seed_out_total - self.mkt_seed_in_total) > TOL:
            gaps.append("distributor sponsor seed identity broken")
        else:
            checks.append(
                f"sponsor seeds reconcile: "
                f"${self.mkt_seed_out_total:,.2f} out = in")
        # Distributor cash: the market layer does NOT own a
        # distributor company's cash exclusively -- backbone layers
        # move it too (insurance premiums are the observed case:
        # policies are sold to every registry company, including a
        # market distributor). A whole-run ledger identity would
        # therefore fail on legitimate backbone moves. What is
        # proved instead is the market-step window identity: for
        # every distributor-day, the company cash delta across the
        # market step alone equals the ledger delta across the
        # same step (minus storage and wages). Backbone moves fall
        # strictly inside base steps and are reported in the vault
        # as a measured backbone interaction, not hidden.
        worst_cash = 0.0
        for _day, _did, gap in self.market_cash_gaps:
            worst_cash = max(worst_cash, abs(gap))
        if worst_cash > TOL:
            gaps.append(
                f"market-step distributor cash worst gap {worst_cash:.6f}")
        else:
            checks.append(
                f"market-step distributor cash identity holds on "
                f"{len(self.market_cash_gaps)} distributor-days "
                f"(worst gap {worst_cash:.2e})")
        for d in self.distributors.values():
            reg = self._registry()
            comp = reg.companies.get(d.company_id) if reg else None
            if comp is None:
                gaps.append(f"distributor {d.name} company missing")
        # Quality bounds.
        bad_q = [q for q in self.quality.values()
                 if q < QUALITY_MIN - TOL or q > QUALITY_MAX + TOL]
        if bad_q:
            gaps.append(f"{len(bad_q)} enterprise qualities out of band")
        else:
            checks.append(
                f"enterprise quality in [{QUALITY_MIN}, {QUALITY_MAX}] "
                f"on {len(self.quality)} enterprises")
        return len(gaps) == 0, checks, gaps


def successor_contract_detector(terms):
    """Register 6165 detector over one pair-leg's terms, in order.

    The prior end day comes from the sequence itself and the
    recorded watermark is a claim to verify, because a checker
    that trusts the record's own labels sits silent on exactly
    the world it exists to catch. A renewal is sequence plus
    linkage, not the presence of a dict a tamper could omit.
    """
    fires = []

    def is_renewal(i):
        return (i > 0 and terms[i - 1]["end_cause"] == "renewed"
                and terms[i]["start_day"] == terms[i - 1]["end_actual"] + 1)

    for i, t in enumerate(terms):
        if is_renewal(i):
            r = t.get("renewal_of")
            if not r:
                fires.append(f"I4 term{i} renewal record missing")
            else:
                if t["daily_share"] > terms[i - 1]["daily_share"] + 1e-9:
                    fires.append(f"I4 term{i} raised")
                if abs(t["daily_share"] - min(
                        r["uncapped_share"],
                        terms[i - 1]["daily_share"])) > 1e-9:
                    fires.append(f"I4 term{i} cap")
        else:
            f = t.get("formation")
            if not f:
                fires.append(f"I3 term{i} formation record missing")
            else:
                if i > 0:
                    prior_end = terms[i - 1]["end_actual"]
                    if any(d <= prior_end for d in
                           f["earning_days"] + f["spot_days"]):
                        fires.append(
                            f"I1 term{i} input<=prior_end {prior_end}")
                    if (f.get("watermark") is not None
                            and f["watermark"] != prior_end
                            and terms[i - 1]["end_cause"] != "death"):
                        fires.append(f"I1 term{i} watermark mismatch")
                    if len([d for d in f["earning_days"]
                            if d > prior_end]) < 5:
                        fires.append(f"I2 term{i} earning<5")
                if abs(t["daily_share"] - f["trailing_qty"] / 30) > 1e-9:
                    fires.append(f"I3 term{i} share")
        for tr in t.get("tranches", []):
            if tr["qty"] > tr["undelivered_accrued_before"] + 1e-9:
                fires.append(f"I5 term{i} tranche>accrued d{tr['day']}")
        lots = t.get("lots", [])
        accrued = sum(l["qty"] for l in lots)
        recon = (sum(l["delivered"] for l in lots)
                 + sum(l["arrears"] for l in lots)
                 + sum(l["buyer_late"] for l in lots)
                 + sum(l["qty"] - l["delivered"] for l in lots
                       if not l["matured"]))
        if abs(accrued - recon) > 1e-9:
            fires.append(f"I5 term{i} lot recon")
        for name, rows in (("fee", t.get("fee_rows", [])),
                           ("credit", t.get("credit_rows", []))):
            ds = [r["lot_d"] for r in rows if r.get("lot_d") is not None]
            if len(ds) != len(set(ds)):
                fires.append(f"I6 term{i} {name} twice")
        lotq = {l["d"]: l["qty"] for l in lots}
        for r in t.get("fee_rows", []):
            if r["fee_base_qty"] > lotq.get(r["lot_d"], 0.0) + 1e-9:
                fires.append(f"I6 term{i} fee base>lot")
        if (t["delivered"] == 0 and t["booked_days"] >= 3
                and t["end_cause"] != "death"):
            fires.append(f"L3 term{i} empty {t['end_cause']}")
    bt = [t["end_actual"] for t in terms
          if t["end_cause"] == "breach_termination"]
    for i in range(len(bt) - 2):
        if bt[i + 2] - bt[i] < 90:
            fires.append(f"L1 breach x3 {bt[i:i + 3]}")
    phantom = [i for i, t in enumerate(terms)
               if t["end_cause"] == "breach_termination"
               and t["booked_days"]
               and t["delivered"] < 0.25 * t["daily_share"]
               * t["booked_days"]]
    if len(phantom) >= 2:
        fires.append(f"L2 phantom terms{phantom}")

    def rapid(i):
        t = terms[i]
        return (i > 0 and not is_renewal(i)
                and t["end_cause"] == "breach_termination"
                and t["end_actual"] - t["formed_day"] <= 10)

    for i in range(len(terms) - 1):
        if rapid(i) and rapid(i + 1):
            fires.append(f"L4 rapid {i},{i + 1}")
    return fires

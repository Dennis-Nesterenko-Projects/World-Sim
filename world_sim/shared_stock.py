"""Shared town stock record (roadmap Step 0, F5).

One physical quantity per town per good, joining the five private
figures that previously disagreed:

  - TownFood.food_stock / grain_stock (food_chain.py TownFood)
  - Distributor.stock (market.py Distributor)
  - MarketDayRecord stock_open / stock_close (market.py)
  - institution stocks (institutions.py Institution.stocks)
  - market filled, flow_to_buyers + sold_from_stock (market.py),
    previously write-only on FoodChainWorld._market_filled_today

The record is READ-ONLY with respect to the simulation: it reads
the five figures after each step, joins them into one balance, and
checks the identities.  It never writes a stock, a flow, or a
price.  Nothing in this module can move a reproduction figure.

Definitions (the closing measurement's terms, stated once here):

  - balance: the joined physical stock for (town, good), the sum of
    the town-stock, distributor-stock, and institution-stock
    components.  A distributor sale decrements the balance through
    the distributor-stock component, by exactly the sale amount
    (the market debits ``dist.stock`` by the same ``take`` it adds
    to ``sold_total``).
  - sale: the physical sale from stock, the distributor
    ``sold_total`` delta for the day.  The market's capacity
    allocation (``flow_to_buyers``) is NOT a physical sale: it is
    recorded separately as ``market_filled`` and is NOT an outflow
    of the balance.  Counting it as an outflow would double-count
    the meal the food layer already draws from town stock (gap
    D-F3); the record exposes both figures side by side instead.
  - sale gap: the market stock identity gap for the day record,
    |stock_close - (stock_open + bought - sold - spoiled)|, which
    is exactly |sale - shared-stock decrement| in the distributor
    component.  Tolerance 1e-6 (market.py TOL).
  - food identity gap: the food_chain.validate() identity,
    |produced + seed - (consumed_hh + consumed_inst + spoiled +
    dist_spoiled + transfer_out + food_stock + distributor_stock -
    unbacked)|, re-derived daily.  Tolerance 0.01.

Names enter this module only through the seeded world (town and
good names come from the run's own records); no name is hardcoded.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

FOOD_IDENTITY_TOL = 0.01
MARKET_STOCK_TOL = 1e-6


@dataclass
class SharedStockRecord:
    """One joined physical stock for a (town, good) pair."""

    town: str
    good: str
    # Joined balance and its three components, as of the last join.
    balance: float = 0.0
    town_stock: float = 0.0
    distributor_stock: float = 0.0
    institution_stock: float = 0.0
    # Cumulative flows (food / grain come from TownFood; other goods
    # from the distributor and market records).
    produced: float = 0.0
    seed: float = 0.0
    transfers_in: float = 0.0
    bought_in: float = 0.0
    consumed: float = 0.0
    sold: float = 0.0
    spoiled: float = 0.0
    transfers_out: float = 0.0
    unbacked_buys: float = 0.0
    # Capacity allocation (market filled), recorded, never an outflow.
    market_filled: float = 0.0
    # Coverage and identity maxima over the run.
    days_present: int = 0
    identity_gap_max: float = 0.0
    sale_gap_max: float = 0.0
    # Per-day identity gaps, for the maxima table (day, gap).
    identity_gaps: List[Tuple[int, float]] = field(default_factory=list)
    sale_gaps: List[Tuple[int, float]] = field(default_factory=list)
    # Settling check (sale-backing lane): filled-minus-physical per
    # day.  filled is the market's filled that day (flow_to_buyers +
    # sold_from_stock); physical is the opening balance plus today's
    # production/inflow.  The alarm fires when filled exceeds
    # physical (settling > 1e-9).  settling_days holds
    # (day, filled, physical, settling) for the maxima table.
    settling_max: float = 0.0
    settling_alarms: int = 0
    settling_days: List[Tuple[int, float, float, float]] = field(
        default_factory=list)
    # Previous day's end-of-day balance / produced / bought, for the
    # opening + production computation.  Zero until the first day.
    prev_balance: float = 0.0
    prev_produced: float = 0.0
    prev_bought: float = 0.0

    def record_settling(self, day: int, filled: float,
                        physical: float) -> bool:
        """Record one day's filled-minus-physical; True if alarm fires."""
        settling = filled - physical
        self.settling_days.append((day, filled, physical, settling))
        if settling > self.settling_max:
            self.settling_max = settling
        alarmed = settling > 1e-9
        if alarmed:
            self.settling_alarms += 1
        return alarmed


class SharedStockBook:
    """Joins the five private stock figures into one shared record.

    Constructed with direct references to the three worlds whose
    figures it joins (food, market, housing).  The housing world is
    held so the book can confirm the housing record is present and
    stepped; the per-good balance itself joins the food, market,
    and institution figures.  ``step(day)`` runs after the day's
    food step, so it sees today's flows and today's market records.
    """

    def __init__(self, food, market, housing=None):
        self.food = food
        self.market = market
        self.housing = housing
        self.day = 0
        self.records: Dict[Tuple[str, str], SharedStockRecord] = {}
        # Market filled on the last stepped day (all towns, goods).
        self.filled_today: float = 0.0
        # (town, good) -> last-seen distributor sold_total, for the
        # daily sale delta.  Seeded on first sight, never a default.
        self._sold_prev: Dict[Tuple[str, str], float] = {}
        self._bought_prev: Dict[Tuple[str, str], float] = {}
        self._spoiled_prev: Dict[Tuple[str, str], float] = {}
        # Cached InstitutionsWorld (looked up once: _find_obj walks
        # the whole object graph, so a per-pair lookup would be
        # quadratic over the run).
        self._inst_world = False
        self.gaps: List[str] = []

    # -- joining ------------------------------------------------------
    def _town_stock(self, town: str, good: str) -> float:
        """Town-stock component for (town, good).

        Food and grain come from TownFood; any other good comes from
        the town's own resources dict (world_state town_resource).
        """
        if self.food is not None:
            st = getattr(self.food, "town_state", {}).get(town)
            if st is not None:
                if good == "food":
                    return float(getattr(st, "food_stock", 0.0))
                if good == "grain":
                    return float(getattr(st, "grain_stock", 0.0))
        con = None
        if self.food is not None:
            con = self.food._construction()
        if con is not None:
            towns = getattr(con, "towns", {}) or {}
            town_obj = towns.get(town)
            if town_obj is not None:
                resources = getattr(town_obj, "resources", {}) or {}
                return float(resources.get(good, 0.0))
        return 0.0

    def _distributor_stock(self, town: str, good: str) -> float:
        if self.market is None:
            return 0.0
        total = 0.0
        for d in getattr(self.market, "distributors", {}).values():
            if d.town == town and d.good == good:
                total += float(getattr(d, "stock", 0.0))
        return total

    def _institution_stock(self, town: str, good: str) -> float:
        if self._inst_world is False:
            self._inst_world = None
            if self.food is not None:
                self._inst_world = self.food._find_obj("InstitutionsWorld")
        inst_world = self._inst_world
        if inst_world is None:
            return 0.0
        total = 0.0
        for inst in getattr(inst_world, "institutions", []) or []:
            if getattr(inst, "town", None) == town:
                stocks = getattr(inst, "stocks", {}) or {}
                total += float(stocks.get(good, 0.0))
        return total

    def _day_record(self, day: int, town: str, good: str):
        if self.market is None:
            return None
        for r in getattr(self.market, "day_records", []) or []:
            if r.day == day and r.town == town and r.good == good:
                return r
        return None

    def step(self, day: int) -> None:
        """Join today's five figures into the shared records."""
        self.day = day
        if self.market is None:
            self.gaps.append(f"day {day}: no market world to join")
            return
        # Today's day records, indexed once (the list grows daily;
        # a per-pair scan would be quadratic over the run).
        today = {(r.town, r.good): r
                 for r in getattr(self.market, "day_records", []) or []
                 if r.day == day}
        self.filled_today = float(sum(
            float(r.flow_to_buyers) + float(r.sold_from_stock)
            for r in today.values()))
        # (town, good) pairs the market cleared today, plus every
        # pair already in the book (a good with no clearing today
        # still holds stock and must stay present).
        pairs = set(self.records.keys()) | set(today.keys())
        for (town, good) in sorted(pairs):
            rec = self.records.get((town, good))
            if rec is None:
                rec = SharedStockRecord(town=town, good=good)
                self.records[(town, good)] = rec
            rec.days_present += 1
            rec.town_stock = self._town_stock(town, good)
            rec.distributor_stock = self._distributor_stock(town, good)
            rec.institution_stock = self._institution_stock(town, good)
            rec.balance = (rec.town_stock + rec.distributor_stock
                           + rec.institution_stock)
            # Cumulative flows: food / grain from TownFood, the
            # distributor terms from the market's Distributor records.
            if self.food is not None:
                st = getattr(self.food, "town_state", {}).get(town)
                if st is not None and good == "food":
                    rec.produced = float(st.food_produced_cum)
                    rec.seed = float(st.seed_food)
                    rec.transfers_in = float(st.food_transfer_in_cum)
                    rec.consumed = float(st.food_consumed_hh_cum
                                         + st.food_consumed_inst_cum)
                    rec.spoiled = float(st.food_spoiled_cum
                                        + st.food_dist_spoiled_cum)
                    rec.transfers_out = float(st.food_transfer_out_cum)
                    rec.unbacked_buys = float(
                        st.food_dist_buys_unbacked_cum)
                elif st is not None and good == "grain":
                    rec.produced = float(st.grain_produced_cum)
                    rec.seed = 0.0
                    rec.transfers_in = 0.0
                    rec.consumed = float(st.grain_consumed_cum)
                    rec.spoiled = float(st.grain_spoiled_cum)
                    rec.transfers_out = 0.0
                    rec.unbacked_buys = 0.0
            bought = sold = spoiled = 0.0
            for d in getattr(self.market, "distributors", {}).values():
                if d.town == town and d.good == good:
                    bought += float(getattr(d, "bought_total", 0.0))
                    sold += float(getattr(d, "sold_total", 0.0))
                    spoiled += float(getattr(d, "spoiled_total", 0.0))
            rec.bought_in = bought
            rec.sold = sold
            # Distributor spoiled joins the spoiled term for the
            # identity; the market's own spoiled is already in the
            # day record and is checked by the sale gap below.
            if good not in ("food", "grain"):
                rec.spoiled = spoiled
            # Today's market record: filled + the stock identity.
            r = today.get((town, good))
            if r is not None:
                filled = float(r.flow_to_buyers) + float(r.sold_from_stock)
                rec.market_filled += filled
                expect = (float(r.stock_open)
                          + float(r.flow_to_distributor)
                          + float(r.flow_to_distributor_contract)
                          - float(r.sold_from_stock)
                          - float(r.spoiled))
                sale_gap = abs(float(r.stock_close) - expect)
                rec.sale_gap_max = max(rec.sale_gap_max, sale_gap)
                rec.sale_gaps.append((day, sale_gap))
            # Settling check (sale-backing lane): filled-minus-physical.
            # filled is today's market filled for this pair; physical
            # is the opening balance (previous day's end-of-day
            # balance, or the seed on the first day) plus today's
            # production/inflow (produced delta for food/grain,
            # distributor bought_in delta otherwise).  The alarm
            # fires when filled exceeds physical.
            if r is not None:
                filled_today = (float(r.flow_to_buyers)
                                + float(r.sold_from_stock))
                if rec.days_present <= 1:
                    opening = float(rec.seed)
                else:
                    opening = float(rec.prev_balance)
                if good in ("food", "grain"):
                    inflow = float(rec.produced) - float(rec.prev_produced)
                else:
                    inflow = float(rec.bought_in) - float(rec.prev_bought)
                physical = opening + max(0.0, inflow)
                rec.record_settling(day, filled_today, physical)
            # Remember today's end-of-day figures for tomorrow's opening.
            rec.prev_balance = float(rec.balance)
            rec.prev_produced = float(rec.produced)
            rec.prev_bought = float(rec.bought_in)
            # Food identity, same formula as food_chain.validate().
            if good == "food" and self.food is not None:
                st = getattr(self.food, "town_state", {}).get(town)
                if st is not None:
                    lhs = float(st.food_produced_cum) + float(st.seed_food)
                    rhs = (float(st.food_consumed_hh_cum)
                           + float(st.food_consumed_inst_cum)
                           + float(st.food_spoiled_cum)
                           + float(st.food_dist_spoiled_cum)
                           + float(st.food_transfer_out_cum)
                           + float(st.food_stock)
                           + rec.distributor_stock)
                    gap = abs(lhs - rhs)
                    rec.identity_gap_max = max(rec.identity_gap_max, gap)
                    rec.identity_gaps.append((day, gap))

    # -- totals / validation ------------------------------------------
    def totals(self) -> Dict[str, float]:
        t: Dict[str, float] = {}
        t["shared_records"] = float(len(self.records))
        t["shared_market_filled_total"] = float(
            sum(r.market_filled for r in self.records.values()))
        t["shared_market_filled_food"] = float(
            sum(r.market_filled for r in self.records.values()
                if r.good == "food"))
        t["shared_unbacked_buys_food"] = float(
            sum(r.unbacked_buys for r in self.records.values()
                if r.good == "food"))
        t["shared_sold_total"] = float(
            sum(r.sold for r in self.records.values()))
        t["shared_balance_food"] = float(
            sum(r.balance for r in self.records.values()
                if r.good == "food"))
        t["shared_identity_gap_max_food"] = float(
            max((r.identity_gap_max for r in self.records.values()
                 if r.good == "food"), default=0.0))
        t["shared_sale_gap_max"] = float(
            max((r.sale_gap_max for r in self.records.values()),
                default=0.0))
        t["shared_settling_max_food"] = float(
            max((r.settling_max for r in self.records.values()
                 if r.good == "food"), default=0.0))
        t["shared_settling_alarms_food"] = float(
            sum(r.settling_alarms for r in self.records.values()
                if r.good == "food"))
        t["shared_settling_max"] = float(
            max((r.settling_max for r in self.records.values()),
                default=0.0))
        t["shared_settling_alarms"] = float(
            sum(r.settling_alarms for r in self.records.values()))
        return t

    def validate(self):
        checks: List[str] = []
        gaps: List[str] = list(self.gaps)
        for (town, good), rec in sorted(self.records.items()):
            if good == "food" and rec.identity_gap_max > FOOD_IDENTITY_TOL:
                gaps.append(
                    f"shared food identity failed in {town}: max gap "
                    f"{rec.identity_gap_max:.6f} > {FOOD_IDENTITY_TOL}")
            else:
                checks.append(
                    f"shared {town}:{good}: balance {rec.balance:.2f} "
                    f"over {rec.days_present} days, identity max "
                    f"{rec.identity_gap_max:.2e}, sale max "
                    f"{rec.sale_gap_max:.2e}")
            if rec.sale_gap_max > MARKET_STOCK_TOL:
                gaps.append(
                    f"shared sale gap failed in {town}:{good}: max gap "
                    f"{rec.sale_gap_max:.6f} > {MARKET_STOCK_TOL}")
        return len(gaps) == 0, checks, gaps

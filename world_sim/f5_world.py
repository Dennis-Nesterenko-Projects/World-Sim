"""F5 run world (roadmap Step 0, F5): the shared town stock record.

FertilityWorld over the live SpineWorld, plus the SharedStockBook
and the G1 price reader stepped after each day.  The spine already
steps HousingWorld (through InsuranceWorld in the base chain),
MarketWorld (the leg's base), and FoodChainWorld (the spine's food
leg) together on one shared object graph; F5World asserts all three
advanced each day instead of assuming it, and joins their figures
into the shared record.

Step order per day:
  1. fertility.step() -- the spine: base chain (market, housing,
     ...) then food, then border.
  2. book.step(day) -- join today's five figures (town stock,
     distributor stock, day record, institution stocks, market
     filled) into the shared record.
  3. g1.step(day) -- derive today's delivered price from the
     shared stock and queue it after the communication delay.

F5World writes nothing to any stock, flow, or price.  The book and
G1 are read-only joins and readers.  The 12 reproduction figures
therefore come from the spine alone, unchanged.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from world_sim.fertility import FertilityWorld
from world_sim.g1_price import G1PriceReader
from world_sim.shared_stock import SharedStockBook
from world_sim.spine import SpineWorld

SEED = 20261024


@dataclass
class F5DayRecord:
    """One day of the F5 run: the three worlds' days plus the joins."""

    day: int
    housing_day: int
    market_day: int
    food_day: int
    identity_gap_max_food: float = 0.0
    sale_gap_max: float = 0.0
    market_filled_day: float = 0.0
    g1_read: bool = False


class F5World:
    """FertilityWorld over SpineWorld, with the shared stock record."""

    def __init__(self, seed: int = SEED, countries=None):
        # Many-town F5 (register 6333): countries pass-through to
        # SpineWorld; None is the parent-exact first-entry world.
        self.seed = seed
        self.countries = list(countries) if countries is not None else None
        self.fertility = FertilityWorld(
            seed=seed, base=SpineWorld(seed=seed, countries=countries))
        self.spine = self.fertility.base
        self.food = self.spine.food
        self.market = self.food._market()
        self.housing = self.fertility._find_obj("HousingWorld")
        self.book = SharedStockBook(
            food=self.food, market=self.market, housing=self.housing,
            holders=getattr(self.food, "holders", None))
        self.g1 = G1PriceReader(book=self.book, root=self.fertility)
        self.day = 0
        self.records: List[F5DayRecord] = []
        self.events: List[str] = []
        self.gaps: List[str] = []

    # -- stepping ---------------------------------------------------------
    def step(self) -> None:
        self.fertility.step()
        self.day = self.fertility.day
        housing_day = int(getattr(self.housing, "day", -1)) \
            if self.housing is not None else -1
        market_day = int(getattr(self.market, "day", -1)) \
            if self.market is not None else -1
        food_day = int(getattr(self.food, "day", -1))
        if not (housing_day == self.day and market_day == self.day
                and food_day == self.day):
            self.gaps.append(
                f"day {self.day}: worlds out of step: housing "
                f"{housing_day}, market {market_day}, food {food_day}")
        self.book.step(self.day)
        self.g1.step(self.day)
        self._step_modules()
        # TC14 re-scoped tenth fix (eleventh panel 4215-4230), Q2 (a)
        # shed-after-all: first point after all hiring + demographics
        # refresh (ConstructionWorld exits first, its shed fires first
        # in the day; MarketWorld/TransportLeg hire after it). The
        # second shed catches post-shed hiring; no-op when
        # S <= pool - _POOL_SHED_HEADROOM (30.0).
        self.fertility.cw._shed_over_pool()
        filled_day = float(self.book.filled_today)
        book_totals = self.book.totals()
        self.records.append(F5DayRecord(
            day=self.day, housing_day=housing_day, market_day=market_day,
            food_day=food_day,
            identity_gap_max_food=float(
                book_totals.get("shared_identity_gap_max_food", 0.0)),
            sale_gap_max=float(book_totals.get("shared_sale_gap_max", 0.0)),
            market_filled_day=filled_day,
            g1_read=self.g1.read_days >= self.day))

    def _step_modules(self) -> None:
        """Step the CompaniesWorld module book once a day.

        Runs after the market day and the companies step are
        final for the day, so the module need signal (today's
        published unfilled share/qty) and the company cash are
        both final. In runs without the F5 chain the book exists
        but does not step.
        """
        comp = self.fertility._find_obj("CompaniesWorld")
        if comp is None or self.market is None:
            return
        comp.ensure_modules().step(self.day, comp, self.market)

    def run(self, days: int) -> "F5World":
        for _ in range(days):
            self.step()
        return self

    # -- totals / validation ----------------------------------------------
    def totals(self) -> Dict[str, float]:
        t: Dict[str, float] = dict(self.fertility.totals())
        # The fertility/spine totals chain does not propagate the
        # market totals (run_spine.py reads them separately), so
        # merge them here for the market-filled key.  Market keys
        # are market_-prefixed; no fertility/spine key collides.
        if self.market is not None:
            t.update(self.market.totals())
        # Distribution market lane: module totals (including the
        # market-trigger record) are observable in totals(). The
        # contracts lane adds the contract-trigger record the
        # same way. New mod_-prefixed keys only; no existing key
        # is changed.
        comp = self.fertility._find_obj("CompaniesWorld")
        if comp is not None:
            mod_book = getattr(comp, "modules", None)
            if mod_book is not None:
                t.update(mod_book.totals())
        t.update(self.book.totals())
        t.update(self.g1.totals())
        t["f5_day"] = float(self.day)
        t["f5_identity_gap_max_food"] = float(
            max((r.identity_gap_max_food for r in self.records),
                default=0.0))
        t["f5_sale_gap_max"] = float(
            max((r.sale_gap_max for r in self.records), default=0.0))
        t["f5_market_filled_total"] = float(
            sum(r.market_filled_day for r in self.records))
        t["f5_housing_check_errors"] = float(
            len(getattr(self.housing, "_daily_check_errors", [])
                or [])) if self.housing is not None else 0.0
        return t

    def validate(self) -> Tuple[bool, List[str], List[str]]:
        passed, checks, gaps = self.fertility.validate()
        checks = list(checks)
        gaps = list(gaps)
        gaps.extend(self.gaps)
        stepped = all(
            r.housing_day == r.day and r.market_day == r.day
            and r.food_day == r.day for r in self.records)
        if self.records and stepped:
            checks.append(
                f"f5: housing, market, food all stepped on "
                f"{len(self.records)} days")
        elif self.records:
            gaps.append("f5: housing, market, food did not all step")
        comp = self.fertility._find_obj("CompaniesWorld")
        if comp is not None:
            mod_book = getattr(comp, "modules", None)
            if mod_book is not None:
                _mp, mod_checks, mod_gaps = mod_book.validate()
                checks.extend(mod_checks)
                gaps.extend(mod_gaps)
        book_passed, book_checks, book_gaps = self.book.validate()
        checks.extend(book_checks)
        gaps.extend(book_gaps)
        g1_passed, g1_checks, g1_gaps = self.g1.validate()
        checks.extend(g1_checks)
        gaps.extend(g1_gaps)
        housing_errors = []
        if self.housing is not None:
            housing_errors = getattr(
                self.housing, "_daily_check_errors", []) or []
        if housing_errors:
            gaps.append(
                f"f5: housing daily check errors: {len(housing_errors)}")
        else:
            checks.append("f5: housing daily check clean")
        return len(gaps) == 0, checks, gaps

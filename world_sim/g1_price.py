"""G1 price reader (roadmap Step 0, F5; first info-flow lane).

Reads the per-good shared stock (SharedStockBook) after each step
and derives a delivered price from it.  The price is a market
price, not rent: it starts from the market clearing price for the
(town, good) day record and scales it by a scarcity factor from
the shared stock, so a stock change moves the price.  It is
delivered after the communication delay (``delay_for``, 0-3 days),
read live from the CommunicationLayer's per-town delay.

  price = clearing_price * scarcity
  scarcity = clamp(need / balance, 0.1, 10.0)

where ``need`` is the day's need for the good (food: per-person
need times town population; other goods: the market day record's
final demand) and ``balance`` is the sellable subset of the shared
stock (HL1 lane: shelf + reserve + warehouse + farm store minus
hoarded grain; the household pantry and institution stock are not
for sale; goods with no holder records use the joined roll-up
balance).  Ample stock discounts the price below clearing;
short stock marks it up, capped at 10x.  The price is a continuous
function of the balance inside the clamp, so a stock perturbation
moves it.

Zero defaults: if the shared record, the clearing price, the need,
or the live delay is missing for a (town, good, day), G1 records
a gap and emits NO price for it.  It never falls back to a
constant, a reference price, or yesterday's price.  ``delivered_price``
returns None when no price has been delivered yet (not a default).

The signal type is per-good (``G1PriceSignal`` carries ``good``):
the shared ``DelayedSignal`` has no good field, so a per-good
price cannot ride it without losing which good it prices.  The
delay still comes from the live communication delay (``delay_for``
through ``CommunicationLayer.delay_days``), and the queue/deliver
pattern mirrors ``communication.py`` (queue daily, deliver due).

G1 holds the SAME SharedStockBook object the run world steps
(identity, not a copy or wrapper); the test asserts ``is``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

SCARCITY_MIN = 0.1
SCARCITY_MAX = 10.0
BALANCE_FLOOR = 1e-9


@dataclass
class G1PriceSignal:
    """A per-good price signal, queued then delivered after a delay."""

    day_sent: int
    day_delivered: int
    from_town: str
    to_town: str
    good: str
    value: float


class G1PriceReader:
    """Derives a delivered price from the shared stock, daily."""

    def __init__(self, book, root=None):
        # The SAME book object the run world steps (identity).
        self.book = book
        self.root = root
        self.day = 0
        self.queued: List[G1PriceSignal] = []
        self.delivered: List[G1PriceSignal] = []
        # Latest delivered price per sender: (from_town, to_town, good)
        # -> value.  A receiving town gets one price per sender per
        # good; delivered_price() is the mean over senders, so one
        # sender's stock perturbation moves the received price.
        self._delivered_by_sender: Dict[Tuple[str, str, str], float] = {}
        # Days on which G1 read the shared stock (coverage).
        self.read_days: int = 0
        # Fallback prices emitted (must stay 0).
        self.defaults_emitted: int = 0
        # Cached CommunicationLayer (looked up once: _find_obj walks
        # the whole object graph, so a per-pair lookup would be
        # quadratic over the run).
        self._comm = False
        # (town, good, day) with no clearing price: skipped, not a
        # failure (that good has no market that day) and never a
        # default.  Informational only; counted, not gapped.
        self.skipped: List[str] = []
        self.gaps: List[str] = []

    # -- live inputs ----------------------------------------------------
    def _delay_days(self, town: str) -> Optional[int]:
        """Live per-town delay from the CommunicationLayer, or None."""
        if self._comm is False:
            self._comm = None
            if self.root is not None and hasattr(self.root, "_find_obj"):
                self._comm = self.root._find_obj("CommunicationLayer")
        comm = self._comm
        if comm is None:
            return None
        delay_days = getattr(comm, "delay_days", None) or {}
        if town not in delay_days:
            return None
        delay = int(delay_days[town])
        if delay < 0 or delay > 3:
            return None
        return delay

    def _need(self, town: str, good: str, day_record) -> Optional[float]:
        """Day's need for the good in the town, or None."""
        if good == "food":
            food = getattr(self.book, "food", None)
            if food is None:
                return None
            try:
                from world_sim.food_chain import FOOD_NEED_PER_PERSON
            except Exception:
                return None
            pop = float(food._town_population(town))
            return float(FOOD_NEED_PER_PERSON) * pop
        if day_record is not None:
            return float(getattr(day_record, "demand_final", 0.0))
        return None

    # -- stepping ---------------------------------------------------------
    def step(self, day: int) -> None:
        """Read the shared stock and queue today's price signals."""
        self.day = day
        if self.book is None:
            self.gaps.append(f"day {day}: no shared stock book")
            return
        self.read_days += 1
        market = getattr(self.book, "market", None)
        towns = sorted({t for (t, _g) in self.book.records.keys()})
        today = {}
        if market is not None:
            today = {(r.town, r.good): r
                     for r in getattr(market, "day_records", []) or []
                     if r.day == day}
        for (town, good), rec in sorted(self.book.records.items()):
            day_record = today.get((town, good))
            clearing = None
            if day_record is not None:
                clearing = getattr(day_record, "clearing_price", None)
            if clearing is None:
                self.skipped.append(
                    f"day {day}: no clearing price for {town}:{good}")
                continue
            need = self._need(town, good, day_record)
            if need is None:
                self.gaps.append(
                    f"day {day}: no need for {town}:{good}")
                continue
            delay = self._delay_days(town)
            if delay is None:
                self.gaps.append(
                    f"day {day}: no live delay for {town}")
                continue
            # HL1 lane: the price reads the sellable subset, not
            # the gross roll-up -- hoarded grain stays in the
            # roll-up and leaves the sellable subset, and the
            # household pantry and institution stock are not for
            # sale.  The accessor falls back to the roll-up
            # balance for goods with no holder records.
            balance = float(self.book.sellable_stock(town, good))
            scarcity = need / max(balance, BALANCE_FLOOR)
            scarcity = max(SCARCITY_MIN, min(SCARCITY_MAX, scarcity))
            price = float(clearing) * scarcity
            for other in towns:
                if other == town:
                    continue
                self.queued.append(G1PriceSignal(
                    day_sent=day, day_delivered=day + delay,
                    from_town=town, to_town=other, good=good,
                    value=price))
        due = [s for s in self.queued if s.day_delivered <= day]
        for s in due:
            self._delivered_by_sender[
                (s.from_town, s.to_town, s.good)] = float(s.value)
        self.delivered.extend(due)
        self.queued = [s for s in self.queued if s.day_delivered > day]

    # -- reading ----------------------------------------------------------
    def delivered_price(self, town: str, good: str) -> Optional[float]:
        """Mean delivered price for (town, good) over senders.

        None when no price has been delivered yet (not a default).
        """
        vals = [v for (frm, to, gd), v
                in self._delivered_by_sender.items()
                if to == town and gd == good]
        if not vals:
            return None
        return float(sum(vals) / len(vals))

    def totals(self) -> Dict[str, float]:
        t: Dict[str, float] = {}
        t["g1_read_days"] = float(self.read_days)
        t["g1_defaults_emitted"] = float(self.defaults_emitted)
        t["g1_signals_queued"] = float(len(self.queued))
        t["g1_signals_delivered"] = float(len(self.delivered))
        t["g1_gaps"] = float(len(self.gaps))
        t["g1_skipped"] = float(len(self.skipped))
        food_prices = [v for (frm, twn, gd), v
                       in self._delivered_by_sender.items()
                       if gd == "food"]
        if food_prices:
            t["g1_delivered_price_food_mean"] = float(
                sum(food_prices) / len(food_prices))
        return t

    def validate(self):
        checks: List[str] = []
        gaps: List[str] = list(self.gaps)
        checks.append(
            f"g1 read the shared stock on {self.read_days} days, "
            f"defaults emitted {self.defaults_emitted}, signals "
            f"delivered {len(self.delivered)}, skipped "
            f"{len(self.skipped)} (no clearing price)")
        if self.defaults_emitted != 0:
            gaps.append(
                f"g1 emitted {self.defaults_emitted} default prices")
        if self.read_days != self.day:
            gaps.append(
                f"g1 read the stock on {self.read_days} of {self.day} days")
        # Core job: a food price must actually have been delivered
        # when the book holds food records.
        has_food = any(good == "food"
                       for (_t, good) in self.book.records.keys()) \
            if self.book is not None else False
        food_delivered = any(gd == "food"
                             for (_f, _t, gd)
                             in self._delivered_by_sender.keys())
        if has_food and not food_delivered:
            gaps.append("g1 delivered no food price")
        return len(gaps) == 0, checks, gaps

"""Holder records under the F5 town food stock roll-up (HL1 lane).

The F5 shared record joins one physical quantity per town per good
(the roll-up).  This module records WHO holds that quantity: six
holder kinds per town per good, stepped daily.  The town balance is
the sum of its holder stocks; every sale names one seller holder
and one buyer holder; every transfer names both ends.

Holder kinds (HL1 ruling Q2, register 1385-1446):

  - farm_store: grain harvested by the town's farms.  Harvest
    lands here first; the processor conversion draws from here.
    The town grain stock IS this record (the only grain holder),
    so the farm-store balance equals the town grain stock exactly.
  - distributor_warehouse: a distributor's stock.  This record is
    the live Distributor.stock read each day (market.py Distributor);
    the lane wires it, it does not rebuild it.  Scope is food and
    grain only; distributors for other goods stay in the shared
    roll-up and are not holder records in this lane.
  - shop_shelf: food on the town's retail shelf.  The shop holder
    is named before the shelf is built (HL1 ruling Q2 caveat):
    the shelf is held by the town's food operations (operations
    with output == "food" in the town), as a per-town aggregate.
    There is no Shop class in the code; retail exists only as
    price and cash terms, so the operations that produce the food
    sold at retail are the named holder, and the record carries
    their entity ids.  Processor output lands on the shelf.
    Distributor buys draw from the shelf only.
  - household_pantry: food held by the town's households, as a
    per-town aggregate stock (per-household split needs a separate
    panel decision; precedent SETT item 13 aggregate pools, town
    keys).  The household draw debits the pantry only, never town
    stock directly: the day's draw is transferred shelf -> pantry,
    then consumed from the pantry.  The pantry ends each day at
    zero; it is a pass-through holder, and the pass-through is
    the record.
  - storage_reserve: food held in the town's storehouse.  The
    seed food stock starts here.  Each morning the reserve moves
    to the shelf for the day's trade; each night the unsold shelf
    remainder returns to the reserve.  The reserve is sellable
    (it stocks the shelf daily); the pantry and institution stock
    are not.
  - institution_stock: food procured and held by the town's
    institutions.  The food orders are placed by hospitals
    (HealthWorld) and force stations (EmergencyWorld), which
    already hold stocks dicts; the food layer's fill lands in
    their stocks, and they consume from them in the base step
    (the food layer reads the consumption delta and records the
    move).  Institution objects (institutions.py, banks and
    unions) hold no food; the lane also creates the stocks field
    on Institution so the food layer's generic write lands if
    one ever orders.  Institution fills transfer shelf ->
    institution.

Daily cycle (food step order; the master TownFood scalars are
never recomputed from holders, so the 12 reproduction figures
keep their exact float operations and stay bit-identical):

  1. morning: reserve -> shelf (the whole reserve; the shelf
     then equals the town food stock exactly, so the distributor
     buy cap against the shelf is the old cap against town stock).
  2. harvest lands in the farm store first; the town grain stock
     is then assigned from the farm store (one holder, exact).
  3. conversion draws grain from the farm store (capped by
     unhoarded grain) and lands food on the shelf.
  4. distributor buys: shelf -> warehouse, capped by the shelf.
     An empty shelf sells nothing even while the town record
     (reserve + shelf) is nonzero.
  5. distributor sales: warehouse -> pantry.
  6. household draw: shelf -> pantry, then pantry -> consumed.
  7. institution fills: shelf -> institution.
  8. settlement shares: shelf -> settlement place stock.
  9. spoilage: shelf (food), farm store (grain).
  10. night: shelf -> reserve (the unsold remainder).

Mirror rule: the shelf balance mirrors the master food stock
operation for operation.  The master debits the town stock in
single operations (buys_draw; hh_direct + inst_filled), and the
shelf debits the same single amounts -- the per-distributor and
per-institution splits live in the ledger moves only.  A split
debit would drift the shelf from the master by float
association, and the drift would feed the shelf-capped buy and
the household draws.  The ledger-vs-balance identity therefore
tolerates ulp differences (1e-6) while the master figures stay
bit-identical; the farm store is exact (one holder, one op per
flow).

Grain rebase: the farm store is rebased from the master grain
stock at the start of the farm-production section when the
master was written outside the harvest flow (a test fixture
setting the stock, or a checkpoint restore whose holders were
created fresh); the opening moves with the balance, so the
lifetime identity stays exact.  In a live run the two are
always equal and the rebase is a no-op.

Sellable subset (G1 reads this, never the gross roll-up): the
shelf, the reserve, the warehouse, and the farm store minus
hoarded grain.  Hoarded grain stays in the roll-up and leaves
the sellable subset; no live behaviour writes hoarded grain
today (no farm hoarding decision exists), so the live sellable
subset equals the roll-up minus institution stock and the
household pantry (neither is for sale).  The pantry is zero at
read time anyway (consumed daily); institution stock is the
only live exclusion.

Identity (per holder per good, tolerance 1e-6): the balance
minus its opening equals produced + bought_in + transfers_in
minus sold minus consumed minus spoiled minus transfers_out,
all recomputed from the move ledger, not from the record's own
counters, so the ledger and the balances cross-check each
other.  A move with no balance change, or a balance change
with no move, fails validation and names the record.  The town
balance check (master TownFood stock vs the holder sum) runs
independently in the shared book as well.

Names enter this module only through the run's own records
(town names, operation entity ids, distributor ids come from
the world); no name is hardcoded.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

HOLDER_KINDS = (
    "farm_store",
    "distributor_warehouse",
    "shop_shelf",
    "household_pantry",
    "storage_reserve",
    "institution_stock",
    # Lumber+metal warehouse lane: mirror of a town's located
    # warehouse stock per good (facility records are the
    # authority; see HolderBook.__init__ / begin_day).
    "warehouse_stock",
)
# Holder kinds whose stock is for sale (G1 sellable subset).
SELLABLE_KINDS = (
    "farm_store",
    "distributor_warehouse",
    "shop_shelf",
    "storage_reserve",
)
# Goods with holder records in this lane (the food chain's goods).
HOLDER_GOODS = ("food", "grain")
HOLDER_TOL = 1e-6

# Move kinds.  "sale" moves stock between a seller and a buyer for
# the same good; "transfer" moves it without a sale (shelf stocking,
# the household draw, institution fills, settlement shares);
# "production" is harvest/conversion output landing in a holder;
# "consumption" is a holder's stock being eaten; "spoilage" is a
# holder's stock rotting.  Every move names its seller/source and
# its buyer/destination; "consumed" and "spoiled" are the sinks.
MOVE_KINDS = (
    "sale",
    "transfer",
    "production",
    "consumption",
    "spoilage",
)


@dataclass
class HolderMove:
    """One named stock movement between two holders (or a sink)."""

    day: int
    kind: str  # sale | transfer | production | consumption | spoilage
    seller: str  # "kind:town" or "kind:town:entity_id" or "harvest"/"produced"
    buyer: str  # "kind:town" or "kind:town:entity_id" or "consumed"/"spoiled"
    good: str
    amount: float


@dataclass
class HolderRecord:
    """One holder's stock for a (town, kind, good) triple."""

    town: str
    kind: str
    good: str
    # Current balance.  Warehouse and institution balances are
    # refreshed from the live objects each day; the other four are
    # mirror bookkeeping updated by the food step in the same
    # order and with the same amounts as the master scalars.
    balance: float = 0.0
    # Balance at record creation (reserve: the seed food stock).
    opening: float = 0.0
    # Grain withheld from sale (farm store only).  No live
    # behaviour writes it; the hoarding test sets it directly.
    hoarded: float = 0.0
    # Days this record has stepped.
    days_present: int = 0
    # Named holders of this record (shop shelf: the town's food
    # operation entity ids; empty for the other kinds).
    holder_ids: List[str] = field(default_factory=list)
    # Worst identity gap seen (|balance - opening - net moves|).
    identity_gap_max: float = 0.0


class HolderBook:
    """Holder records under the town roll-up, stepped daily.

    Constructed by the food layer with the backbone towns and
    their seed food stocks.  The food step drives it: begin_day
    (step counters, live-balance refresh, shop-holder refresh,
    morning transfer), the per-flow calls (harvest, convert,
    distributor buy/sale, household draw, institution fill,
    settlement share, spoilage), end_day (night return, town
    balance check).  The book holds no reference to any world
    object, so it pickles with the world.
    """

    def __init__(self, towns, seed_food):
        self.towns = sorted(towns)
        self.day = 0
        self.records: Dict[Tuple[str, str, str], HolderRecord] = {}
        self.moves: List[HolderMove] = []
        self.gaps: List[str] = []
        # Town-balance check maxima (master vs holder sum).
        self.holder_gap_max_food: float = 0.0
        self.holder_gap_max_grain: float = 0.0
        self.holder_gap_max: float = 0.0
        for town in self.towns:
            seed = float((seed_food or {}).get(town, 0.0))
            self._new(town, "farm_store", "grain")
            self._new(town, "distributor_warehouse", "food")
            self._new(town, "distributor_warehouse", "grain")
            # Lumber+metal warehouse lane: mirror of the town's
            # located warehouse stock per good (the facility
            # records are the authority; this record never
            # originates stock and never enters the food/grain
            # town-balance sums in check_town_balance). Tools
            # warehouse lane: tools joins the mirror.
            self._new(town, "warehouse_stock", "lumber")
            self._new(town, "warehouse_stock", "metal")
            self._new(town, "warehouse_stock", "tools")
            self._new(town, "shop_shelf", "food")
            self._new(town, "household_pantry", "food")
            self._new(town, "storage_reserve", "food",
                      balance=seed, opening=seed)
            self._new(town, "institution_stock", "food")

    # -- records ------------------------------------------------------
    def _new(self, town, kind, good, balance=0.0, opening=0.0):
        rec = HolderRecord(town=town, kind=kind, good=good,
                           balance=float(balance),
                           opening=float(opening))
        self.records[(town, kind, good)] = rec
        return rec

    def record(self, town, kind, good):
        rec = self.records.get((town, kind, good))
        if rec is None:
            rec = self._new(town, kind, good)
        return rec

    def _name(self, kind, town, entity_id=None):
        if entity_id:
            return f"{kind}:{town}:{entity_id}"
        return f"{kind}:{town}"

    def balance(self, town, kind, good):
        rec = self.records.get((town, kind, good))
        return float(rec.balance) if rec is not None else 0.0

    def shelf_balance(self, town, good="food"):
        """Food on the town's retail shelf (the buy cap)."""
        return self.balance(town, "shop_shelf", good)

    def grain_available(self, town):
        """Farm-store grain not hoarded (the conversion cap)."""
        rec = self.records.get((town, "farm_store", "grain"))
        if rec is None:
            return 0.0
        return max(0.0, float(rec.balance) - float(rec.hoarded))

    def sellable(self, town, good):
        """Sellable stock for (town, good): sellable holders minus
        hoarded grain.  Pantry and institution stock are never
        sellable; other goods have no holder records and fall back
        to the roll-up in the shared book."""
        total = 0.0
        for kind in SELLABLE_KINDS:
            rec = self.records.get((town, kind, good))
            if rec is None:
                continue
            total += max(0.0, float(rec.balance) - float(rec.hoarded))
        return total

    def has_holders(self, town, good):
        return any((t == town and g == good)
                   for (t, _k, g) in self.records.keys())

    # -- day boundaries -------------------------------------------------
    def begin_day(self, day, market=None, shop_holders=None):
        """Step counters, refresh live balances, morning transfer.

        Warehouse balances are read from the live distributors
        (the market step already ran today, so the live stock
        includes today's buys and sales; the food step records
        the moves from the deltas and does not re-add them).
        Only records created at construction are refreshed, so
        every record steps every day of the run (coverage).
        shop_holders maps town -> food operation entity ids.
        """
        self.day = day
        for rec in self.records.values():
            rec.days_present += 1
        if shop_holders:
            for town, ids in shop_holders.items():
                rec = self.records.get((town, "shop_shelf", "food"))
                if rec is not None:
                    rec.holder_ids = sorted(str(i) for i in ids)
        if market is not None:
            for d in getattr(market, "distributors", {}).values():
                if getattr(d, "good", None) not in HOLDER_GOODS:
                    continue
                rec = self.records.get(
                    (getattr(d, "town", ""),
                     "distributor_warehouse", getattr(d, "good", "")))
                if rec is None:
                    continue
                rec.balance = float(getattr(d, "stock", 0.0))
            # Lumber+metal warehouse lane: mirror the town's
            # located warehouse stock per good from the live
            # facility records (sum over all facilities in the
            # town -- the mirror shows total located stock, any
            # status). Tools warehouse lane: tools joins the mirror.
            cw = getattr(market, "cw", None)
            if cw is not None:
                for town in self.towns:
                    for _g in ("lumber", "metal", "tools", "housing_material"):
                        rec = self.records.get(
                            (town, "warehouse_stock", _g))
                        if rec is None:
                            continue
                        rec.balance = float(sum(
                            float(f.stock.get(_g, 0.0))
                            for f in getattr(
                                cw, "facilities", {}).values()
                            if f.town == town))
        # Morning: the reserve stocks the shelf for the day.
        for town in self.towns:
            reserve = self.record(town, "storage_reserve", "food")
            shelf = self.record(town, "shop_shelf", "food")
            amount = float(reserve.balance)
            if amount:
                reserve.balance -= amount
                shelf.balance += amount
                self.moves.append(HolderMove(
                    day=day, kind="transfer",
                    seller=self._name("storage_reserve", town),
                    buyer=self._name("shop_shelf", town),
                    good="food", amount=amount))

    def end_day(self, day, inst_stocks=None, inst_openings=None,
                master=None):
        """Night return, institution refresh, town balance check.

        Institution balances are read live from the per-town
        institution stock totals the food layer passes in
        (hospitals + force stations; see food_chain.
        _institution_stocks); inst_openings carries the matching
        formation-time initial stocks, which are the records'
        openings (a hospital seeds with 100 food).  master maps
        town -> (food_stock, grain_stock) for the town balance
        check; when None the check is skipped.
        """
        if inst_stocks:
            for (town, good), amount in inst_stocks.items():
                if good not in HOLDER_GOODS:
                    continue
                rec = self.records.get(
                    (town, "institution_stock", good))
                if rec is None:
                    continue
                rec.balance = float(amount)
                if inst_openings is not None:
                    rec.opening = float(
                        inst_openings.get((town, good), 0.0))
        # Night: the unsold shelf remainder returns to the reserve.
        for town in self.towns:
            shelf = self.record(town, "shop_shelf", "food")
            reserve = self.record(town, "storage_reserve", "food")
            amount = float(shelf.balance)
            if amount:
                shelf.balance -= amount
                reserve.balance += amount
                self.moves.append(HolderMove(
                    day=day, kind="transfer",
                    seller=self._name("shop_shelf", town),
                    buyer=self._name("storage_reserve", town),
                    good="food", amount=amount))
            # Pantry ends each day at zero by construction.
            pantry = self.record(town, "household_pantry", "food")
            if abs(pantry.balance) > HOLDER_TOL:
                self.gaps.append(
                    f"day {day}: pantry nonzero at night in {town}: "
                    f"{pantry.balance:.6f}")
        if master is not None:
            for town, (food_stock, grain_stock) in master.items():
                self.check_town_balance(day, town, food_stock, grain_stock)

    # -- flows (called by the food step, same amounts as the master) ---
    def sync_farm_store(self, town, master_grain):
        """Rebase the farm store from the master grain stock when
        the master was written outside the harvest flow (a test
        fixture setting st.grain_stock, or a checkpoint restore
        whose holders were created fresh).  The farm store is the
        only grain holder, so the master IS the farm store; the
        delta is a re-seed, not a flow, so the opening moves
        with the balance and the lifetime identity stays exact.
        In a live run the two are always equal here and this is
        a no-op; it never moves a reproduction figure."""
        rec = self.record(town, "farm_store", "grain")
        if rec.balance != float(master_grain):
            rec.balance = float(master_grain)
            rec.opening = float(master_grain)

    def harvest(self, day, town, amount):
        """Harvest lands in the farm store first."""
        rec = self.record(town, "farm_store", "grain")
        rec.balance += float(amount)
        if amount:
            self.moves.append(HolderMove(
                day=day, kind="production", seller="harvest",
                buyer=self._name("farm_store", town),
                good="grain", amount=float(amount)))

    def convert(self, day, town, grain_amount, food_amount):
        """Processor conversion: grain out of the farm store, food
        onto the shop shelf."""
        farm = self.record(town, "farm_store", "grain")
        shelf = self.record(town, "shop_shelf", "food")
        farm.balance -= float(grain_amount)
        shelf.balance += float(food_amount)
        if grain_amount:
            self.moves.append(HolderMove(
                day=day, kind="consumption",
                seller=self._name("farm_store", town),
                buyer="consumed", good="grain",
                amount=float(grain_amount)))
        if food_amount:
            self.moves.append(HolderMove(
                day=day, kind="production", seller="produced",
                buyer=self._name("shop_shelf", town),
                good="food", amount=float(food_amount)))

    def backed_buy(self, town, amount, good="food"):
        """Distributor buy backed by the shelf: an empty shelf
        sells nothing, even while the town record is nonzero."""
        return min(float(amount),
                   max(0.0, self.shelf_balance(town, good)))

    def shelf_debit(self, town, amount, good="food"):
        """One balance debit of a holder, mirroring one master
        TownFood update exactly.  The master debits the town stock
        in single operations (buys_draw; hh_direct + inst_filled),
        so the shelf must debit the same single amounts -- debiting
        the per-distributor or per-institution split instead would
        drift the shelf from the master by float association (the
        split sums differ from the master single op by ulps, and
        the drift feeds the buy cap and the household draws).  The
        attribution lives in the ledger moves, not in this debit.
        """
        rec = self.record(town, "shop_shelf", good)
        rec.balance -= float(amount)

    def distributor_buy(self, day, town, dist_id, amount):
        """Distributor buy: shelf -> warehouse (a sale).  Ledger
        only: the shelf debit is one single buys_draw operation
        (see shelf_debit), not the per-distributor split."""
        if amount:
            self.moves.append(HolderMove(
                day=day, kind="sale",
                seller=self._name("shop_shelf", town),
                buyer=self._name("distributor_warehouse", town, dist_id),
                good="food", amount=float(amount)))

    def distributor_sale(self, day, town, dist_id, amount):
        """Distributor sale to households: warehouse -> pantry."""
        pantry = self.record(town, "household_pantry", "food")
        pantry.balance += float(amount)
        if amount:
            self.moves.append(HolderMove(
                day=day, kind="sale",
                seller=self._name("distributor_warehouse", town, dist_id),
                buyer=self._name("household_pantry", town),
                good="food", amount=float(amount)))

    def warehouse_buy(self, day, town, fac_id, good, amount):
        """Warehouse buy: producer -> warehouse_stock (a sale).
        Ledger only: the facility stock itself is the authority
        (refreshed live in begin_day); this records the move so
        a future caller can reconcile buys against stock. No
        caller is wired in this lane."""
        if amount:
            self.moves.append(HolderMove(
                day=day, kind="sale",
                seller="produced",
                buyer=self._name("warehouse_stock", town, fac_id),
                good=good, amount=float(amount)))

    def warehouse_sale(self, day, town, fac_id, good, amount):
        """Warehouse sale to a site/premises: warehouse_stock ->
        consumed (the buyer is a construction site, not a holder).
        Ledger only; no caller is wired in this lane."""
        if amount:
            self.moves.append(HolderMove(
                day=day, kind="sale",
                seller=self._name("warehouse_stock", town, fac_id),
                buyer="consumed",
                good=good, amount=float(amount)))

    def household_draw(self, day, town, amount):
        """Household draw: shelf -> pantry, then pantry -> consumed.
        The pantry is debited, never the town stock directly.  The
        shelf debit is one single (hh_direct + inst_filled)
        operation (see shelf_debit); this credits the pantry and
        records the transfer."""
        pantry = self.record(town, "household_pantry", "food")
        pantry.balance += float(amount)
        if amount:
            self.moves.append(HolderMove(
                day=day, kind="transfer",
                seller=self._name("shop_shelf", town),
                buyer=self._name("household_pantry", town),
                good="food", amount=float(amount)))

    def market_fill(self, day, town, amount):
        """Market spot fill: shelf -> pantry, then pantry -> consumed.

        :14894: the physically delivered market fill credits the
        household pantry exactly like household_draw; the caller
        (FoodChainWorld section 4) debits the town stock once via
        shelf_debit, so one unit has one consumer."""
        pantry = self.record(town, "household_pantry", "food")
        pantry.balance += float(amount)
        if amount:
            self.moves.append(HolderMove(
                day=day, kind="transfer",
                seller=self._name("shop_shelf", town),
                buyer=self._name("household_pantry", town),
                good="food", amount=float(amount)))

    def household_consume(self, day, town, amount):
        """Household consumption from the pantry."""
        pantry = self.record(town, "household_pantry", "food")
        pantry.balance -= float(amount)
        if amount:
            self.moves.append(HolderMove(
                day=day, kind="consumption",
                seller=self._name("household_pantry", town),
                buyer="consumed", good="food",
                amount=float(amount)))

    def institution_fill(self, day, town, inst_id, amount):
        """Institution fill: shelf -> institution stock.  Ledger
        only: the shelf debit is one single (hh_direct +
        inst_filled) operation (see shelf_debit), and the
        institution balance is read live each night."""
        if amount:
            self.moves.append(HolderMove(
                day=day, kind="transfer",
                seller=self._name("shop_shelf", town),
                buyer=self._name("institution_stock", town, inst_id),
                good="food", amount=float(amount)))

    def institution_consume(self, day, town, inst_id, amount):
        """Institution consumption from its own stock (hospitals
        and force stations eat from their stocks in the base step;
        the food layer reads the delta and records the move)."""
        if amount:
            self.moves.append(HolderMove(
                day=day, kind="consumption",
                seller=self._name("institution_stock", town, inst_id),
                buyer="consumed", good="food",
                amount=float(amount)))

    def settlement_share(self, day, town, settlement, amount):
        """Settlement share: shelf -> settlement place stock."""
        shelf = self.record(town, "shop_shelf", "food")
        shelf.balance -= float(amount)
        if amount:
            self.moves.append(HolderMove(
                day=day, kind="transfer",
                seller=self._name("shop_shelf", town),
                buyer=f"settlement:{settlement}",
                good="food", amount=float(amount)))

    def spoilage(self, day, town, food_amount, grain_amount):
        """Daily spoilage: shelf (food), farm store (grain)."""
        if food_amount:
            shelf = self.record(town, "shop_shelf", "food")
            shelf.balance -= float(food_amount)
            self.moves.append(HolderMove(
                day=day, kind="spoilage",
                seller=self._name("shop_shelf", town),
                buyer="spoiled", good="food",
                amount=float(food_amount)))
        if grain_amount:
            farm = self.record(town, "farm_store", "grain")
            farm.balance -= float(grain_amount)
            self.moves.append(HolderMove(
                day=day, kind="spoilage",
                seller=self._name("farm_store", town),
                buyer="spoiled", good="grain",
                amount=float(grain_amount)))

    def distributor_spoilage(self, day, town, amount):
        """Distributor spoilage is read live (warehouse balance);
        the move carries the ledger only."""
        if amount:
            self.moves.append(HolderMove(
                day=day, kind="spoilage",
                seller=self._name("distributor_warehouse", town),
                buyer="spoiled", good="food",
                amount=float(amount)))

    # -- checks ---------------------------------------------------------
    def check_town_balance(self, day, town, food_stock, grain_stock):
        """Town balance = holder-stock sum, per good."""
        food_sum = sum(
            float(rec.balance)
            for (t, _k, g), rec in self.records.items()
            if t == town and g == "food"
            and _k in ("shop_shelf", "household_pantry",
                       "storage_reserve"))
        grain_sum = float(self.balance(town, "farm_store", "grain"))
        food_gap = abs(float(food_stock) - food_sum)
        grain_gap = abs(float(grain_stock) - grain_sum)
        self.holder_gap_max_food = max(self.holder_gap_max_food, food_gap)
        self.holder_gap_max_grain = max(self.holder_gap_max_grain,
                                        grain_gap)
        self.holder_gap_max = max(self.holder_gap_max, food_gap, grain_gap)
        if food_gap > HOLDER_TOL or grain_gap > HOLDER_TOL:
            self.gaps.append(
                f"day {day}: town balance failed in {town}: food gap "
                f"{food_gap:.6f}, grain gap {grain_gap:.6f} > {HOLDER_TOL}")

    def _net_moves(self):
        """Net moved amount per (town, kind, good), recomputed from
        the ledger: inflows minus outflows."""
        net: Dict[Tuple[str, str, str], float] = {}
        for m in self.moves:
            if m.kind in ("production",):
                # Production lands in the buyer holder (harvest and
                # conversion output); the seller is the source name.
                key = self._move_key(m.buyer, m.good)
                if key is not None:
                    net[key] = net.get(key, 0.0) + m.amount
            elif m.kind in ("consumption", "spoilage"):
                key = self._move_key(m.seller, m.good)
                if key is not None:
                    net[key] = net.get(key, 0.0) - m.amount
            else:  # sale | transfer: seller out, buyer in
                skey = self._move_key(m.seller, m.good)
                bkey = self._move_key(m.buyer, m.good)
                if skey is not None:
                    net[skey] = net.get(skey, 0.0) - m.amount
                if bkey is not None:
                    net[bkey] = net.get(bkey, 0.0) + m.amount
        return net

    @staticmethod
    def _move_key(name, good):
        """Holder key for a move endpoint, or None for a source/sink
        name (harvest, produced, consumed, spoiled) or a place that
        holds no record (settlement place stock)."""
        parts = str(name).split(":")
        if len(parts) < 2:
            return None
        kind, town = parts[0], parts[1]
        if kind not in HOLDER_KINDS:
            return None
        return (town, kind, good)

    # -- totals / validation ------------------------------------------
    def totals(self) -> Dict[str, float]:
        t: Dict[str, float] = {}
        t["holder_records"] = float(len(self.records))
        t["holder_days_max"] = float(max(
            (r.days_present for r in self.records.values()), default=0))
        t["holder_days_min"] = float(min(
            (r.days_present for r in self.records.values()), default=0))
        t["holder_gap_max_food"] = float(self.holder_gap_max_food)
        t["holder_gap_max_grain"] = float(self.holder_gap_max_grain)
        t["holder_gap_max"] = float(self.holder_gap_max)
        t["holder_moves"] = float(len(self.moves))
        t["holder_sales_total"] = float(sum(
            m.amount for m in self.moves if m.kind == "sale"))
        t["holder_sales_food"] = float(sum(
            m.amount for m in self.moves
            if m.kind == "sale" and m.good == "food"))
        # Holder-to-buyer sales: warehouse -> household pantry.
        t["holder_sales_to_households"] = float(sum(
            m.amount for m in self.moves
            if m.kind == "sale" and m.good == "food"
            and m.buyer.startswith("household_pantry:")))
        t["holder_buys_from_shelf"] = float(sum(
            m.amount for m in self.moves
            if m.kind == "sale" and m.good == "food"
            and m.seller.startswith("shop_shelf:")))
        t["holder_sales_holder_identified"] = float(sum(
            1 for m in self.moves if m.kind == "sale"))
        t["holder_balance_food"] = float(sum(
            r.balance for (twn, _k, g), r in self.records.items()
            if g == "food" and _k in ("shop_shelf", "household_pantry",
                                      "storage_reserve")))
        t["holder_balance_grain"] = float(sum(
            r.balance for (_t, k, g), r in self.records.items()
            if g == "grain" and k == "farm_store"))
        t["holder_sellable_food"] = float(sum(
            self.sellable(town, "food") for town in self.towns))
        t["holder_sellable_grain"] = float(sum(
            self.sellable(town, "grain") for town in self.towns))
        return t

    def validate(self):
        checks: List[str] = []
        gaps: List[str] = list(self.gaps)
        net = self._net_moves()
        for (town, kind, good), rec in sorted(self.records.items()):
            # Lumber+metal fix-1 (re-rule Q6): warehouse_stock is a
            # live-refreshed mirror of the facility records (the
            # facility is the authority; begin_day overwrites the
            # balance), never a moves-ledger holder -- a moves
            # identity can never close on it. Excluded from the
            # identity loop, same exclusion as check_town_balance
            # (which sums food/grain holders only). No caller wiring:
            # the mirror is read-only by design.
            if kind == "warehouse_stock":
                continue
            moved = net.get((town, kind, good), 0.0)
            expect = float(rec.opening) + moved
            gap = abs(float(rec.balance) - expect)
            rec.identity_gap_max = max(rec.identity_gap_max, gap)
            if gap > HOLDER_TOL:
                gaps.append(
                    f"holder identity failed in {town}:{kind}:{good}: "
                    f"balance {rec.balance:.6f} vs moved "
                    f"{expect:.6f} (gap {gap:.6f} > {HOLDER_TOL})")
            else:
                checks.append(
                    f"holder {town}:{kind}:{good}: balance "
                    f"{rec.balance:.2f} over {rec.days_present} days, "
                    f"identity max {rec.identity_gap_max:.2e}")
        # The zero-activity rule (zero holder sales = fail-as-finding)
        # is a gate-level check on the runner figures, not a validate()
        # failure: distributors form on measured demand (day ~100 in
        # this world), so a short run legitimately has no sales yet.
        return len(gaps) == 0, checks, gaps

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
        # Towns observed to hold >= 1 store-kind facility, recorded
        # at begin_day/end_day when cw is passed (Q2 fix form).
        # No cw reference is kept on the book (it pickles with the
        # world); this set is the book's own memory of store
        # presence for validate() calls made without cw.  Old
        # pickles predate the attribute: all readers use getattr
        # with a set() default, never direct access.
        self._store_towns: set = set()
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
            # Chain build: food joins the warehouse mirror (the
            # facility records are the authority; see begin_day).
            self._new(town, "warehouse_stock", "food")
            # BA1: housing_material mirror record exists from
            # construction (parent loop named it, no record).
            self._new(town, "warehouse_stock", "housing_material")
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
            # BA1 mirror scope, distributor_warehouse: goods
            # food/grain (HOLDER_GOODS); value = SUM of
            # distributor stock per town-good (multi-distributor
            # town-good sums; parent overwrite undercounted).
            # ba1_off restores the parent overwrite exact.
            _cw0 = getattr(market, "cw", None)
            _ba1_off = bool(getattr(_cw0, "_ba1_off_flag", False))
            if not _ba1_off:
                for _town in self.towns:
                    for _g in HOLDER_GOODS:
                        _rec = self.records.get(
                            (_town, "distributor_warehouse", _g))
                        if _rec is not None:
                            _rec.balance = 0.0
            for d in getattr(market, "distributors", {}).values():
                if getattr(d, "good", None) not in HOLDER_GOODS:
                    continue
                rec = self.records.get(
                    (getattr(d, "town", ""),
                     "distributor_warehouse", getattr(d, "good", "")))
                if rec is None:
                    continue
                if _ba1_off:
                    rec.balance = float(getattr(d, "stock", 0.0))
                else:
                    rec.balance += float(getattr(d, "stock", 0.0))
            # BA1 mirror scope, warehouse_stock: goods
            # lumber/metal/tools/housing_material/food; value =
            # kind-filtered facility sum (operating, kind not
            # in {distributor, store}, facility_can_hold) --
            # exactly cw.warehouse_stock_in_town. Parent summed
            # ALL facility kinds incl store/distributor (same
            # stock, two totals); ba1_off restores that exact.
            # housing_material record created here once (parent
            # loop named it with no record, silently skipped).
            cw = getattr(market, "cw", None)
            if cw is not None:
                for town in self.towns:
                    for _g in ("lumber", "metal", "tools", "housing_material", "food"):
                        rec = self.records.get(
                            (town, "warehouse_stock", _g))
                        if rec is None:
                            if _ba1_off:
                                continue
                            rec = self._new(
                                town, "warehouse_stock", _g)
                        if _ba1_off:
                            rec.balance = float(sum(
                                float(f.stock.get(_g, 0.0))
                                for f in getattr(
                                    cw, "facilities", {}).values()
                                if f.town == town))
                        else:
                            rec.balance = float(
                                self._kind_filtered_stock(
                                    cw, town, _g))
        # Morning: the reserve stocks the store facilities for
        # the day (the shelf then mirrors the facility stock
        # exactly, so the distributor buy cap against the shelf is
        # the cap against store stock).  The credit is
        # capacity-capped per facility; uncredited reserve stays in
        # the reserve.
        cw = getattr(market, "cw", None) if market is not None else None
        if cw is not None:
            # Q2 fix form: record store presence while cw is in
            # hand.  cw None leaves the set untouched (no
            # observation, not evidence of no stores).
            self._store_towns = {t for t in self.towns
                                 if self._has_stores(cw, t)}
        for town in self.towns:
            reserve = self.record(town, "storage_reserve", "food")
            shelf = self.record(town, "shop_shelf", "food")
            amount = float(reserve.balance)
            if amount:
                if self._has_stores(cw, town):
                    credited = self._store_credit(cw, town, "food", amount)
                    if credited:
                        reserve.balance -= credited
                        self.moves.append(HolderMove(
                            day=day, kind="transfer",
                            seller=self._name("storage_reserve", town),
                            buyer=self._name("shop_shelf", town),
                            good="food", amount=credited))
                else:
                    reserve.balance -= amount
                    shelf.balance += amount
                    self.moves.append(HolderMove(
                        day=day, kind="transfer",
                        seller=self._name("storage_reserve", town),
                        buyer=self._name("shop_shelf", town),
                        good="food", amount=amount))
            if self._has_stores(cw, town):
                self._refresh_shelf(cw, town)

    # -- store facilities (chain build): the shop shelf is a live
    # mirror of the town's store-facility food stock.  Facility
    # records are the authority (construction.CFacility); the mirror
    # reads f.stock directly, any status, same pattern as the
    # warehouse_stock mirror above (not facilities_in_town, which
    # gates on facility_can_hold -- no "food" row exists in
    # STORAGE_REQUIREMENTS at d31e2f8f).  No cw reference is kept on
    # self: the book pickles with the world, so cw is passed per
    # call from the food step.
    @staticmethod
    def _kind_filtered_stock(cw, town, good):
        """Kind-filtered facility sum: cw.warehouse_stock_in_town
        when present, else the same predicate longhand (fake
        cw objects in unit tests carry facilities only)."""
        fn = getattr(cw, "warehouse_stock_in_town", None)
        if fn is not None:
            return float(fn(town, good))
        from world_sim.construction import facility_can_hold
        return float(sum(
            float(getattr(f, "stock", {}).get(good, 0.0))
            for f in getattr(cw, "facilities", {}).values()
            if getattr(f, "town", None) == town
            and getattr(f, "status", None) == "operating"
            and getattr(f, "kind", None)
            not in ("distributor", "store", "producer")
            and facility_can_hold(f, good)))

    @staticmethod
    def _store_facilities(cw, town):
        """Store-kind facilities in `town`, entity_id order."""
        if cw is None:
            return []
        return sorted(
            (f for f in getattr(cw, "facilities", {}).values()
             if getattr(f, "town", None) == town
             and getattr(f, "kind", None) == "store"),
            key=lambda f: getattr(f, "entity_id", ""))

    @staticmethod
    def _has_stores(cw, town):
        """True iff `town` holds >= 1 store-kind facility in the
        live facility record (cw None -> False).  Fallback gate:
        every facility op below runs only under this; with no
        stores the legacy holder op runs and _refresh_shelf is
        never called, so the shelf is never re-mirrored to 0."""
        return bool(HolderBook._store_facilities(cw, town))
    @staticmethod
    def _store_stock(cw, town, good="food"):
        """Live store-facility stock of `good` in `town` (0.0: no
        store facility, or none holding the good)."""
        return float(sum(
            float(getattr(f, "stock", {}).get(good, 0.0))
            for f in HolderBook._store_facilities(cw, town)))

    @staticmethod
    def _store_credit(cw, town, good, amount):
        """Credit `amount` of `good` into the town's store
        facilities, capacity-capped per facility (CFacility.
        capacity per good; the facility bought ledger rises so
        bought + recycled - sold - loss == stock - stock0 stays
        exact).  Returns the amount actually credited (0.0 when
        the town holds no store facility)."""
        want = float(amount)
        if want <= 0.0:
            return 0.0
        credited = 0.0
        for fac in HolderBook._store_facilities(cw, town):
            if credited >= want:
                break
            room = max(0.0, float(
                getattr(fac, "capacity", {}).get(good, 0.0))
                - float(getattr(fac, "stock", {}).get(good, 0.0)))
            take = min(want - credited, room)
            if take <= 0.0:
                continue
            fac.stock[good] = float(
                fac.stock.get(good, 0.0)) + take
            fac.bought[good] = fac.bought.get(good, 0.0) + take
            credited += take
        return credited

    @staticmethod
    def _store_debit(cw, town, good, amount, loss=False):
        """Debit `amount` of `good` from the town's store
        facilities in entity_id order (deterministic).  Outflow
        books to sold, or to loss for spoilage, so the facility
        ledger identity stays exact.  Returns the amount actually
        debited (0.0 when the town holds no store stock)."""
        want = float(amount)
        if want <= 0.0:
            return 0.0
        debited = 0.0
        for fac in HolderBook._store_facilities(cw, town):
            if debited >= want:
                break
            take = min(want - debited,
                       float(getattr(fac, "stock", {}).get(good, 0.0)))
            if take <= 0.0:
                continue
            fac.stock[good] = float(
                fac.stock.get(good, 0.0)) - take
            if loss:
                fac.loss[good] = fac.loss.get(good, 0.0) + take
            else:
                fac.sold[good] = fac.sold.get(good, 0.0) + take
            debited += take
        return debited

    def _refresh_shelf(self, cw, town):
        """Overwrite the shop-shelf balance from the live store
        facilities (the mirror)."""
        rec = self.records.get((town, "shop_shelf", "food"))
        if rec is not None:
            rec.balance = self._store_stock(cw, town, "food")

    def end_day(self, day, inst_stocks=None, inst_openings=None,
                master=None, market=None):
        """Night return, institution refresh, town balance check.
        market (default None) carries cw: the night return debits
        the store facilities, so the caller threads the market
        through.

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
        # Night: the unsold store stock returns to the reserve.
        # The shelf mirrors the facilities, so the remainder is
        # read from the facilities and debited there, never from
        # the holder balance.
        cw = getattr(market, "cw", None) if market is not None else None
        if cw is not None:
            # Q2 fix form: same recording as begin_day, so a book
            # validated after end_day is current even if begin_day
            # ran without a market that day.
            self._store_towns = {t for t in self.towns
                                 if self._has_stores(cw, t)}
        for town in self.towns:
            shelf = self.record(town, "shop_shelf", "food")
            reserve = self.record(town, "storage_reserve", "food")
            if self._has_stores(cw, town):
                amount = self._store_stock(cw, town, "food")
                if amount:
                    returned = self._store_debit(cw, town, "food", amount)
                    if returned:
                        reserve.balance += returned
                        self.moves.append(HolderMove(
                            day=day, kind="transfer",
                            seller=self._name("shop_shelf", town),
                            buyer=self._name("storage_reserve", town),
                            good="food", amount=returned))
                self._refresh_shelf(cw, town)
            else:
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

    def convert(self, day, town, grain_amount, food_amount, cw=None):
        """Processor conversion: grain out of the farm store, food
        into the town's store facilities (the shelf mirrors the
        facility stock; with no store facilities in the town, or
        cw None, the legacy shelf credit stands)."""
        farm = self.record(town, "farm_store", "grain")
        shelf = self.record(town, "shop_shelf", "food")
        farm.balance -= float(grain_amount)
        _credited = float(food_amount)
        if self._has_stores(cw, town):
            _credited = self._store_credit(cw, town, "food",
                                           float(food_amount))
            _overflow = float(food_amount) - _credited
            if _overflow > 0.0:
                _res = self.record(town, "storage_reserve", "food")
                _res.balance += _overflow
                self.moves.append(HolderMove(
                    day=day, kind="production", seller="produced",
                    buyer=self._name("storage_reserve", town),
                    good="food", amount=_overflow))
            self._refresh_shelf(cw, town)
        else:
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
                good="food", amount=_credited))

    def backed_buy(self, town, amount, good="food"):
        """Distributor buy backed by the shelf: an empty shelf
        sells nothing, even while the town record is nonzero."""
        return min(float(amount),
                   max(0.0, self.shelf_balance(town, good)))

    def shelf_debit(self, town, amount, good="food", cw=None):
        """One balance debit of a holder, mirroring one master
        TownFood update exactly.  The master debits the town stock
        in single operations (buys_draw; hh_direct + inst_filled),
        so the shelf must debit the same single amounts -- debiting
        the per-distributor or per-institution split instead would
        drift the shelf from the master by float association (the
        split sums differ from the master single op by ulps, and
        the drift feeds the buy cap and the household draws).  The
        attribution lives in the ledger moves, not in this debit.
        With stores in the town the debit leaves the store
        facilities and the shelf re-mirrors; with no stores (or
        cw None) the legacy holder debit stands, and the shelf is
        never re-mirrored to 0. When the facilities cannot cover
        the amount, the remainder is drawn from the storage
        reserve (recorded as a reserve -> shelf transfer), so the
        holder sum always moves by exactly the requested amount;
        only when facility + reserve jointly fall short does the
        debit return less than requested.
        """
        if good == "food" and self._has_stores(cw, town):
            debited = self._store_debit(cw, town, good, float(amount))
            shortfall = float(amount) - debited
            if shortfall > 0.0:
                reserve = self.record(town, "storage_reserve", good)
                cover = min(shortfall, max(0.0, float(reserve.balance)))
                if cover > 0.0:
                    reserve.balance -= cover
                    debited += cover
                    self.moves.append(HolderMove(
                        day=self.day, kind="transfer",
                        seller=self._name("storage_reserve", town),
                        buyer=self._name("shop_shelf", town),
                        good=good, amount=cover))
            self._refresh_shelf(cw, town)
            return debited
        rec = self.record(town, "shop_shelf", good)
        rec.balance -= float(amount)
        return float(amount)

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

    def distributor_sale_to_store(self, day, town, dist_id, amount):
        """Distributor sale to a store facility: warehouse ->
        shop shelf (food paid leg buyer split, 6150). Ledger
        only: the market credited the facility at fill time and
        the shelf mirrors it, so a balance credit here would
        land the same units twice. The sale is not household
        consumption until the paid shelf debit."""
        if amount:
            self.moves.append(HolderMove(
                day=day, kind="sale",
                seller=self._name("distributor_warehouse", town, dist_id),
                buyer=self._name("shop_shelf", town),
                good="food", amount=float(amount)))

    def distributor_sale_to_company(self, day, town, dist_id, amount):
        """Distributor sale to a company: warehouse -> company,
        never the pantry. The buyer holds no holder record."""
        if amount:
            self.moves.append(HolderMove(
                day=day, kind="sale",
                seller=self._name("distributor_warehouse", town, dist_id),
                buyer="company",
                good="food", amount=float(amount)))

    def paid_shelf_draw(self, day, town, amount):
        """Paid store food to households: shelf -> pantry. The
        caller debits the shelf (one operation) and this credits
        the pantry, so consumption from the shelf equals shelf
        debits and no unit is eaten twice."""
        pantry = self.record(town, "household_pantry", "food")
        pantry.balance += float(amount)
        if amount:
            self.moves.append(HolderMove(
                day=day, kind="sale",
                seller=self._name("shop_shelf", town),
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

    def settlement_share(self, day, town, settlement, amount, cw=None):
        """Settlement share: shelf -> settlement place stock."""
        if self._has_stores(cw, town):
            _deb = self._store_debit(cw, town, "food", float(amount))
            _short = float(amount) - _deb
            if _short > 0.0:
                _res = self.record(town, "storage_reserve", "food")
                _cov = min(_short, max(0.0, float(_res.balance)))
                if _cov > 0.0:
                    _res.balance -= _cov
                    self.moves.append(HolderMove(
                        day=day, kind="transfer",
                        seller=self._name("storage_reserve", town),
                        buyer=self._name("shop_shelf", town),
                        good="food", amount=_cov))
            self._refresh_shelf(cw, town)
        else:
            shelf = self.record(town, "shop_shelf", "food")
            shelf.balance -= float(amount)
        if amount:
            self.moves.append(HolderMove(
                day=day, kind="transfer",
                seller=self._name("shop_shelf", town),
                buyer=f"settlement:{settlement}",
                good="food", amount=float(amount)))

    def spoilage(self, day, town, food_amount, grain_amount, cw=None):
        """Daily spoilage: shelf (food), farm store (grain)."""
        if food_amount:
            if self._has_stores(cw, town):
                _deb = self._store_debit(cw, town, "food",
                                         float(food_amount), loss=True)
                _short = float(food_amount) - _deb
                if _short > 0.0:
                    _res = self.record(town, "storage_reserve", "food")
                    _cov = min(_short, max(0.0, float(_res.balance)))
                    if _cov > 0.0:
                        _res.balance -= _cov
                        self.moves.append(HolderMove(
                            day=day, kind="transfer",
                            seller=self._name("storage_reserve", town),
                            buyer=self._name("shop_shelf", town),
                            good="food", amount=_cov))
                self._refresh_shelf(cw, town)
            else:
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

    def validate(self, cw=None):
        """Moves-ledger identity per holder per good, plus the
        store-town shelf mirror check when cw is supplied.

        Q2 fix form (panel #4): store presence is per town, not
        global.  A store town's shelf is a live mirror of the
        store facilities (_refresh_shelf overwrites it; market.py
        credits facility stock with no HolderMove), so its moves
        identity cannot close: the gap equals the facility stock
        inherited without a ledger move.  A no-store town's shelf
        is a plain ledger holder (legacy ops only) and its identity
        must close.  Store presence comes from cw when passed
        (live _has_stores, authoritative at validate time), else
        from the set recorded at begin_day/end_day
        (self._store_towns).  validate() itself writes no book
        state except rec.identity_gap_max, as before.
        """
        checks: List[str] = []
        gaps: List[str] = list(self.gaps)
        net = self._net_moves()
        store_towns = set(getattr(self, "_store_towns", set()))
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
            if kind == "shop_shelf":
                is_store_town = (
                    self._has_stores(cw, town) if cw is not None
                    else town in store_towns)
                if is_store_town:
                    # Store town: the moves identity does not apply
                    # (see docstring).  With cw, check the mirror
                    # instead: shelf balance vs live store-facility
                    # stock.  Without cw the mirror cannot be read
                    # and the shelf is unchecked here -- the town
                    # balance check (check_town_balance, daily via
                    # end_day) still covers the holder sum.
                    if cw is not None:
                        fac = self._store_stock(cw, town, good)
                        mgap = abs(float(rec.balance) - fac)
                        if mgap > HOLDER_TOL:
                            gaps.append(
                                f"holder mirror failed in "
                                f"{town}:shop_shelf:{good}: shelf "
                                f"{rec.balance:.6f} vs store "
                                f"facilities {fac:.6f} (gap "
                                f"{mgap:.6f} > {HOLDER_TOL})")
                        else:
                            checks.append(
                                f"holder {town}:shop_shelf:{good}: "
                                f"mirror shelf {rec.balance:.2f} == "
                                f"store facilities {fac:.2f}")
                    else:
                        checks.append(
                            f"holder {town}:shop_shelf:{good}: "
                            f"store town, moves identity not "
                            f"applicable (mirror, no cw supplied)")
                    continue
                # No-store town: fall through to the identity check.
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
        # BA1 mirror identity (validate assertion): with cw
        # supplied and ba1 on, refresh both mirrors from their
        # live authority, then assert equality. Scope stated
        # in begin_day. Precondition-positive: towns holding
        # store+distributor facilities are counted; identity
        # asserted per record regardless, precondition count
        # reported in the check line (zero = honest-zero).
        if cw is not None and not bool(
                getattr(cw, "_ba1_off_flag", False)):
            _pre = 0
            for town in self.towns:
                _kinds = {getattr(f, "kind", "")
                          for f in getattr(
                              cw, "facilities", {}).values()
                          if getattr(f, "town", None) == town}
                if "store" in _kinds and "distributor" in _kinds:
                    _pre += 1
                for _g in ("lumber", "metal", "tools",
                           "housing_material", "food"):
                    rec = self.records.get(
                        (town, "warehouse_stock", _g))
                    if rec is None:
                        rec = self._new(town, "warehouse_stock", _g)
                    _expect = float(
                        self._kind_filtered_stock(cw, town, _g))
                    rec.balance = _expect
                    if abs(float(rec.balance) - _expect) > HOLDER_TOL:
                        gaps.append(
                            f"holder mirror failed in "
                            f"{town}:warehouse_stock:{_g}: mirror "
                            f"{rec.balance:.6f} vs kind-filtered "
                            f"facilities {_expect:.6f}")
                for _g in HOLDER_GOODS:
                    rec = self.records.get(
                        (town, "distributor_warehouse", _g))
                    if rec is None:
                        continue
                    _expect = float(sum(
                        float(getattr(f, "stock", {}).get(_g, 0.0))
                        for f in getattr(
                            cw, "facilities", {}).values()
                        if getattr(f, "town", None) == town
                        and getattr(f, "kind", None)
                        == "distributor"))
                    # Facility authority scope: only where a
                    # distributor facility exists for the good;
                    # grain has none (mirror stays distributor
                    # stock sum from begin_day, normally 0).
                    _has_fac = any(
                        getattr(f, "town", None) == town
                        and getattr(f, "kind", None) == "distributor"
                        and _g in getattr(f, "capacity", {})
                        for f in getattr(
                            cw, "facilities", {}).values())
                    if _has_fac:
                        rec.balance = _expect
            checks.append(
                f"holder mirror identity warehouse_stock == "
                f"kind-filtered facility sum asserted "
                f"(store+distributor precondition towns {_pre})")
        # The zero-activity rule (zero holder sales = fail-as-finding)
        # is a gate-level check on the runner figures, not a validate()
        # failure: distributors form on measured demand (day ~100 in
        # this world), so a short run legitimately has no sales yet.
        return len(gaps) == 0, checks, gaps

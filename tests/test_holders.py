"""Holder lane tests (HL1: holder records under the town roll-up).

Six holder kinds per town per good, stepped daily under the F5
town food stock roll-up: farm store, distributor warehouse, shop
shelf, household pantry, storage reserve, institution stock.  The
module fixture steps 150 days: food production first goes nonzero
on day 86 (seed 20261024), the first intermediation distributor
forms on day 93 (Wenland), Fenley follows on day 138 and Corshire
on day 170, so 150 days covers formation and nonzero
holder-to-buyer sales in Wenland and Fenley; Corshire's distributor
forms after the fixture horizon (see the hoarding test's town
selection).  The hoarding test runs last and mutates the
shared fixture, so it stays at the end of the file.
"""

import pytest

from world_sim.f5_world import F5World
from world_sim.holders import HolderBook, HolderMove
from tests.helpers import TOWNS

SEED = 20261024
FIXTURE_DAYS = 150
KINDS = ("farm_store", "distributor_warehouse", "shop_shelf",
         "household_pantry", "storage_reserve", "institution_stock")


@pytest.fixture(scope="module")
def hl_150():
    world = F5World(seed=SEED)
    for _ in range(FIXTURE_DAYS):
        world.step()
    return world


def _holder(world, town, kind, good):
    return world.food.holders.records[(town, kind, good)]


def test_holder_records_exist_for_six_kinds(hl_150):
    """All six holder kinds exist for food and grain in 3 towns."""
    holders = hl_150.food.holders
    assert len(holders.records) == 21
    for town in TOWNS:
        for kind, good in (("farm_store", "grain"),
                           ("distributor_warehouse", "food"),
                           ("distributor_warehouse", "grain"),
                           ("shop_shelf", "food"),
                           ("household_pantry", "food"),
                           ("storage_reserve", "food"),
                           ("institution_stock", "food")):
            assert (town, kind, good) in holders.records


def test_holder_coverage_three_towns_every_day(hl_150):
    """Every holder record steps every day of the run."""
    holders = hl_150.food.holders
    assert holders.day == FIXTURE_DAYS
    for rec in holders.records.values():
        assert rec.days_present == FIXTURE_DAYS
    assert hl_150.totals()["holder_days_min"] == FIXTURE_DAYS


def test_farm_store_equals_town_grain_stock(hl_150):
    """The farm store is the only grain holder: exact equality."""
    for town in TOWNS:
        st = hl_150.food.town_state[town]
        farm = _holder(hl_150, town, "farm_store", "grain")
        assert farm.balance == st.grain_stock


def test_town_food_balance_is_holder_sum(hl_150):
    """Town food stock = shelf + pantry + reserve within 1e-6."""
    for town in TOWNS:
        st = hl_150.food.town_state[town]
        total = sum(_holder(hl_150, town, kind, "food").balance
                    for kind in ("shop_shelf", "household_pantry",
                                 "storage_reserve"))
        assert abs(st.food_stock - total) <= 1e-6
    assert hl_150.totals()["holder_gap_max_food"] <= 1e-6
    assert hl_150.totals()["holder_gap_max_grain"] <= 1e-6
    assert hl_150.totals()["shared_holder_gap_max_food"] <= 1e-6
    assert hl_150.totals()["shared_holder_gap_max_grain"] <= 1e-6


def test_holder_identity_closes_per_holder(hl_150):
    """Each holder's balance equals its opening plus net moves."""
    passed, _checks, gaps = hl_150.food.holders.validate()
    assert passed, gaps
    passed, _checks, gaps = hl_150.validate()
    assert passed, gaps


def test_shop_holder_named_before_shelf(hl_150):
    """The shop shelf is held by the town's food operations."""
    for town in TOWNS:
        shelf = _holder(hl_150, town, "shop_shelf", "food")
        expected = sorted(
            e.entity_id for e in hl_150.food._construction().operations.values()
            if e.town == town and e.output == "food")
        assert shelf.holder_ids == expected
        assert len(shelf.holder_ids) > 0


def test_harvest_lands_in_farm_store_first(hl_150):
    """Harvest is credited to the farm store before the town stock.

    The farm store's production moves equal the town's cumulative
    grain production, and the source never adds to the town grain
    stock directly (it is assigned from the farm store).
    """
    import pathlib
    root = pathlib.Path(__file__).resolve().parents[1]
    food = (root / "world_sim" / "food_chain.py").read_text()
    assert "st.grain_stock += " not in food
    assert "st.grain_stock = holders.balance(" in food
    holders = hl_150.food.holders
    for town in TOWNS:
        st = hl_150.food.town_state[town]
        produced = sum(
            m.amount for m in holders.moves
            if m.kind == "production" and m.good == "grain"
            and m.buyer == f"farm_store:{town}")
        assert produced == pytest.approx(st.grain_produced_cum, abs=1e-6)


def test_household_draw_debits_pantry_only(hl_150):
    """The household draw passes through the pantry; the pantry
    ends each day at zero and its consumption equals total
    household consumption."""
    holders = hl_150.food.holders
    for town in TOWNS:
        pantry = _holder(hl_150, town, "household_pantry", "food")
        assert abs(pantry.balance) <= 1e-6
    consumed = sum(
        m.amount for m in holders.moves
        if m.kind == "consumption" and m.good == "food"
        and m.seller.startswith("household_pantry:"))
    # Backbone towns only: the totals key also counts settlement
    # consumption, and settlements hold no pantry records.
    backbone_consumed = sum(
        hl_150.food.town_state[town].food_consumed_hh_cum
        for town in TOWNS)
    assert consumed == pytest.approx(backbone_consumed, abs=1e-6)
    # The pantry was credited by shelf transfers and by
    # distributor sales (never by a direct town-stock debit).
    assert any(m.kind == "transfer"
               and m.seller.startswith("shop_shelf:")
               and m.buyer.startswith("household_pantry:")
               for m in holders.moves)
    assert any(m.kind == "sale"
               and m.seller.startswith("distributor_warehouse:")
               and m.buyer.startswith("household_pantry:")
               for m in holders.moves)


def test_distributor_sales_holder_identified(hl_150):
    """Every holder-to-buyer sale names its seller and its buyer,
    and the sale totals match the food layer's distributor figures."""
    holders = hl_150.food.holders
    sales = [m for m in holders.moves if m.kind == "sale"]
    assert len(sales) > 0
    for m in sales:
        assert m.seller.split(":")[0] in KINDS
        assert m.buyer.split(":")[0] in KINDS
        assert m.amount > 0.0
    t = hl_150.totals()
    assert t["holder_sales_to_households"] > 0.0
    # Step 6 fail panel (6295) decomposition identity: a
    # shelf->pantry sale leg now exists in-trajectory, so
    # holder totals decompose over both sale legs, never
    # a re-pin. buys_from_shelf = fc buys (shelf->dist)
    # + shelf->pantry; sales_to_households = fc sales
    # - dist->shelf + shelf->pantry.
    def _leg(seller, buyer):
        return sum(m.amount for m in sales
                   if m.seller.startswith(seller + ":")
                   and m.buyer.startswith(buyer + ":"))
    shelf_pantry = _leg("shop_shelf", "household_pantry")
    dist_shelf = _leg("distributor_warehouse", "shop_shelf")
    assert t["holder_sales_to_households"] == pytest.approx(
        t["fc_food_dist_sales"] - dist_shelf + shelf_pantry,
        abs=1e-6)
    assert t["holder_buys_from_shelf"] == pytest.approx(
        t["fc_food_dist_buys"] + shelf_pantry, abs=1e-6)


def test_institution_stock_created_and_filled(hl_150):
    """Per-institution stock now exists and accumulates fills.

    The food orders are placed by hospitals and force stations
    (not by Institution objects, which hold no food); the holder
    record sums their live stocks per backbone town.
    """
    total = 0.0
    health = hl_150.food._find_obj("HealthWorld")
    assert health is not None
    for hosp in health.hospitals.values():
        if hosp.town in TOWNS:
            total += float((hosp.stocks or {}).get("food", 0.0))
    emergency = hl_150.food._find_obj("EmergencyWorld")
    assert emergency is not None
    for st in emergency.stations.values():
        if st.town in TOWNS:
            total += float((st.stocks or {}).get("food", 0.0))
    inst_world = hl_150.food._find_obj("InstitutionsWorld")
    assert inst_world is not None
    for inst in inst_world.institutions:
        assert hasattr(inst, "stocks")
        if inst.town in TOWNS:
            total += float((inst.stocks or {}).get("food", 0.0))
    assert total > 0.0
    holders = hl_150.food.holders
    record_total = sum(
        _holder(hl_150, town, "institution_stock", "food").balance
        for town in TOWNS)
    assert record_total == pytest.approx(total, abs=1e-6)


def test_g1_reads_sellable_subset_not_rollup(hl_150):
    """G1 reads the sellable subset: the roll-up minus the
    pantry and institution stock (neither is for sale)."""
    book = hl_150.book
    for town in TOWNS:
        rec = book.records[(town, "food")]
        sellable = book.sellable_stock(town, "food")
        inst = _holder(hl_150, town, "institution_stock", "food").balance
        assert sellable == pytest.approx(rec.balance - inst, abs=1e-6)
        assert book.sellable_stock(town, "grain") == pytest.approx(
            _holder(hl_150, town, "farm_store", "grain").balance,
            abs=1e-6)


def test_empty_shelf_sells_nothing():
    """An empty shop sells nothing while the town record is nonzero.

    Unit probe on the holder book: before the morning transfer
    the shelf is empty and the reserve holds the town's stock,
    so the backed buy is zero; after the transfer the shelf is
    stocked and the same buy is fully backed.
    """
    book = HolderBook(towns=["Corshire"], seed_food={"Corshire": 500.0})
    assert book.balance("Corshire", "storage_reserve", "food") == 500.0
    assert book.shelf_balance("Corshire") == 0.0
    assert book.backed_buy("Corshire", 100.0) == 0.0
    book.begin_day(1)
    assert book.shelf_balance("Corshire") == 500.0
    assert book.backed_buy("Corshire", 100.0) == 100.0


def test_falsifier_town_decrement_without_holder_move():
    """A balance change with no move fails validation and names the
    record (town decrement with no holder decrement)."""
    book = HolderBook(towns=["Corshire"], seed_food={"Corshire": 500.0})
    book.begin_day(1)
    reserve = book.record("Corshire", "storage_reserve", "food")
    reserve.balance -= 10.0
    passed, _checks, gaps = book.validate()
    assert not passed
    assert any("storage_reserve" in g for g in gaps)


def test_falsifier_recorded_sale_without_stock_movement():
    """A sale move with no balance change fails validation (a
    recorded sale with zero stock movement anywhere)."""
    book = HolderBook(towns=["Corshire"], seed_food={"Corshire": 500.0})
    book.begin_day(1)
    book.moves.append(HolderMove(
        day=1, kind="sale", seller="shop_shelf:Corshire",
        buyer="distributor_warehouse:Corshire:dist_1",
        good="food", amount=10.0))
    passed, _checks, gaps = book.validate()
    assert not passed
    assert any("shop_shelf" in g for g in gaps)


def test_falsifier_seller_decrement_without_buyer():
    """A seller balance decrement with no buyer increment and no
    ledger entry fails validation and names the seller."""
    book = HolderBook(towns=["Corshire"], seed_food={"Corshire": 500.0})
    book.begin_day(1)
    shelf = book.record("Corshire", "shop_shelf", "food")
    shelf.balance -= 10.0
    passed, _checks, gaps = book.validate()
    assert not passed
    assert any("shop_shelf" in g for g in gaps)


def test_falsifier_holder_sum_differs_from_rollup():
    """A holder sum that differs from the town roll-up beyond 1e-6
    is recorded by the town balance check."""
    book = HolderBook(towns=["Corshire"], seed_food={"Corshire": 500.0})
    book.begin_day(1)
    book.check_town_balance(1, "Corshire", 500.0, 0.0)
    assert book.holder_gap_max_food == pytest.approx(0.0, abs=1e-9)
    book.check_town_balance(1, "Corshire", 400.0, 0.0)
    assert book.holder_gap_max_food == pytest.approx(100.0)
    assert any("town balance" in g for g in book.gaps)


class _EmptyCW:
    """Construction world with no facilities (no stores)."""

    def __init__(self):
        self.facilities = {}


class _StoreCW:
    """Construction world with one operating store facility."""

    def __init__(self, stock=40.0, capacity=100.0):
        from world_sim.construction import CFacility
        self.fac = CFacility(
            entity_id="st_1", town="T", kind="store",
            owner_id="st_1", owner_kind="company",
            capacity={"food": capacity},
            stock={"food": stock} if stock else {},
            provisions={"covered", "dry"})
        self.facilities = {"st_1": self.fac}


class _FakeMarket:
    def __init__(self, cw):
        self.cw = cw
        self.distributors = {}


def _fresh_book():
    return HolderBook(["T"], {"T": 0.0})


def test_store_fallback_morning_no_store_legacy():
    """Chain build (vi): with no store facilities the morning
    reserve->shelf credit is the legacy holder op, never 0."""
    hb = _fresh_book()
    hb.record("T", "storage_reserve", "food").balance = 100.0
    hb.begin_day(1, market=None)
    assert hb.balance("T", "shop_shelf", "food") == 100.0
    assert hb.balance("T", "storage_reserve", "food") == 0.0
    # Same with cw set but no store facilities in the town.
    hb = _fresh_book()
    hb.record("T", "storage_reserve", "food").balance = 100.0
    hb.begin_day(1, market=_FakeMarket(_EmptyCW()))
    assert hb.balance("T", "shop_shelf", "food") == 100.0
    assert hb.balance("T", "storage_reserve", "food") == 0.0


def test_store_fallback_morning_with_store_facility():
    cw = _StoreCW(stock=40.0)
    hb = _fresh_book()
    hb.record("T", "storage_reserve", "food").balance = 100.0
    hb.begin_day(1, market=_FakeMarket(cw))
    # Capacity-capped: 40 stock + 60 credited = 100 capacity;
    # the uncredited 40 stays in the reserve.
    assert cw.fac.stock["food"] == 100.0
    assert hb.balance("T", "shop_shelf", "food") == 100.0
    assert hb.balance("T", "storage_reserve", "food") == 40.0


def test_store_fallback_night_and_flows_no_store():
    """Night return + convert + shelf_debit + settlement_share +
    spoilage all fall back to the legacy holder op with no stores."""
    hb = _fresh_book()
    hb.record("T", "shop_shelf", "food").balance = 60.0
    hb.end_day(1, market=None)
    assert hb.balance("T", "shop_shelf", "food") == 0.0
    assert hb.balance("T", "storage_reserve", "food") == 60.0
    hb = _fresh_book()
    hb.record("T", "farm_store", "grain").balance = 50.0
    hb.convert(1, "T", 50.0, 30.0, cw=None)
    assert hb.balance("T", "farm_store", "grain") == 0.0
    assert hb.balance("T", "shop_shelf", "food") == 30.0
    hb.shelf_debit("T", 25.0, cw=None)
    assert hb.balance("T", "shop_shelf", "food") == 5.0
    hb.settlement_share(1, "T", "S1", 5.0, cw=None)
    assert hb.balance("T", "shop_shelf", "food") == 0.0
    hb.record("T", "shop_shelf", "food").balance = 80.0
    hb.spoilage(1, "T", 5.0, 0.0, cw=None)
    assert hb.balance("T", "shop_shelf", "food") == 75.0


def test_store_fallback_full_day_no_store_balance():
    """The attempt-1 divergence, closed: a full no-store day
    leaves the town balance exact (reserve 75.0, gaps [])."""
    hb = _fresh_book()
    hb.record("T", "storage_reserve", "food").balance = 100.0
    hb.begin_day(1, market=None)
    assert hb.balance("T", "shop_shelf", "food") == 100.0
    hb.shelf_debit("T", 25.0, cw=None)
    assert hb.balance("T", "shop_shelf", "food") == 75.0
    hb.end_day(1, market=None)
    assert hb.balance("T", "shop_shelf", "food") == 0.0
    assert hb.balance("T", "storage_reserve", "food") == 75.0
    hb.check_town_balance(1, "T", 75.0, 0.0)
    assert hb.gaps == []



def test_shelf_debit_reserve_backstop():
    """Chain build Q3 fix 2: when the store facilities cannot cover a
    shelf debit, the remainder comes from the storage reserve
    (recorded as a reserve -> shelf transfer); only when facility +
    reserve jointly fall short does the debit return less than
    requested (and the gap then correctly surfaces)."""
    cw = _StoreCW(stock=2.0)
    hb = _fresh_book()
    hb.begin_day(1, market=None)
    hb.record("T", "storage_reserve", "food").balance = 5.0
    assert hb.shelf_debit("T", 6.0, cw=cw) == 6.0
    assert cw.fac.stock["food"] == 0.0
    assert hb.balance("T", "storage_reserve", "food") == 1.0
    assert hb.balance("T", "shop_shelf", "food") == 0.0
    assert any(mv.kind == "transfer"
               and mv.seller == "storage_reserve:T"
               and mv.buyer == "shop_shelf:T"
               and mv.amount == 4.0 for mv in hb.moves)
    # Jointly short: only 3.0 exists, so the debit returns 3.0.
    cw = _StoreCW(stock=2.0)
    hb = _fresh_book()
    hb.begin_day(1, market=None)
    hb.record("T", "storage_reserve", "food").balance = 1.0
    assert hb.shelf_debit("T", 6.0, cw=cw) == 3.0
    assert cw.fac.stock["food"] == 0.0
    assert hb.balance("T", "storage_reserve", "food") == 0.0


def test_settlement_spoilage_convert_backstop():
    """Chain build Q3 fixes 2b/2c: settlement_share + spoilage draw
    the facility shortfall from the reserve (holder sum moves by
    exactly the requested amount); convert overflow goes to the
    reserve, never dropped."""
    # Settlement share: facility 2.0 + reserve 5.0, share 6.0.
    cw = _StoreCW(stock=2.0)
    hb = _fresh_book()
    hb.begin_day(1, market=None)
    hb.record("T", "storage_reserve", "food").balance = 5.0
    hb.settlement_share(1, "T", "S1", 6.0, cw=cw)
    assert cw.fac.stock["food"] == 0.0
    assert hb.balance("T", "storage_reserve", "food") == 1.0
    assert any(mv.kind == "transfer"
               and mv.seller == "storage_reserve:T"
               and mv.buyer == "shop_shelf:T"
               and mv.amount == 4.0 for mv in hb.moves)
    # Spoilage: facility 2.0 + reserve 5.0, spoil 6.0.
    cw = _StoreCW(stock=2.0)
    hb = _fresh_book()
    hb.begin_day(1, market=None)
    hb.record("T", "storage_reserve", "food").balance = 5.0
    hb.spoilage(1, "T", 6.0, 0.0, cw=cw)
    assert cw.fac.stock["food"] == 0.0
    assert hb.balance("T", "storage_reserve", "food") == 1.0
    assert cw.fac.loss["food"] == 2.0
    # Convert overflow: facility room 1.0 + output 5.0.
    cw = _StoreCW(stock=99.0)
    hb = _fresh_book()
    hb.begin_day(1, market=None)
    hb.record("T", "farm_store", "grain").balance = 50.0
    hb.convert(1, "T", 50.0, 5.0, cw=cw)
    assert hb.balance("T", "shop_shelf", "food") == 100.0
    assert hb.balance("T", "storage_reserve", "food") == 4.0
    prod = [mv for mv in hb.moves if mv.kind == "production"]
    assert sum(mv.amount for mv in prod) == 5.0


def _store_town_day():
    """Panel #4 §3 scenario 1: one scripted store-town day.

    Reserve 100.0, one store facility with 40.0 stock.  Morning
    credits 60.0 into the facility (capacity 100); convert adds
    30.0 food with the facility full (overflow 30.0 to the
    reserve); distributor buy 25.0 + shelf debits 25.0/10.0 +
    household draw/consume 10.0; spoilage 5.0; night return drains
    the facility to the reserve.  End: shelf 0.0, facility 0.0.
    The shelf's moves identity is off by exactly the 40.0 of
    pre-existing facility stock it inherited with no ledger move.
    """
    cw = _StoreCW(stock=40.0)
    hb = _fresh_book()
    hb.record("T", "storage_reserve", "food").balance = 100.0
    hb.begin_day(1, market=_FakeMarket(cw))
    hb.convert(1, "T", 50.0, 30.0, cw=cw)
    hb.distributor_buy(1, "T", "d1", 25.0)
    hb.shelf_debit("T", 25.0, cw=cw)
    hb.shelf_debit("T", 10.0, cw=cw)
    hb.household_draw(1, "T", 10.0)
    hb.household_consume(1, "T", 10.0)
    hb.spoilage(1, "T", 5.0, 0.0, cw=cw)
    hb.end_day(1, market=_FakeMarket(cw))
    return cw, hb


def test_store_town_shelf_mirror_not_moves_identity():
    """Panel #4 Q2: in a store town the shelf is a mirror, not a
    moves-ledger holder — validate() checks the mirror, never the
    moves identity, and the 40.0 inherited-stock gap is the proof
    the exclusion is load-bearing, not vacuous."""
    cw, hb = _store_town_day()
    _passed, checks, gaps = hb.validate(cw=cw)
    assert not any("shop_shelf" in g for g in gaps)
    assert any("mirror shelf 0.00 == store facilities 0.00" in c
               for c in checks)
    _passed2, checks2, gaps2 = hb.validate()
    assert not any("shop_shelf" in g for g in gaps2)
    assert any("moves identity not applicable" in c for c in checks2)
    rec = hb.record("T", "shop_shelf", "food")
    net = hb._net_moves().get(("T", "shop_shelf", "food"), 0.0)
    gap = abs(float(rec.balance) - (float(rec.opening) + net))
    assert gap == pytest.approx(40.0, abs=1e-6)


def test_store_town_shelf_mirror_tamper_fails():
    """Panel #4 Q2: an external facility write after end_day must
    fail the mirror check with cw, and stay invisible without cw
    (the (vi-b) coverage gap, documented not silent)."""
    cw, hb = _store_town_day()
    cw.fac.stock["food"] += 5.0
    passed, _checks, gaps = hb.validate(cw=cw)
    assert not passed
    assert any("shop_shelf" in g and "mirror" in g for g in gaps)
    _passed2, _checks2, gaps2 = hb.validate()
    assert not any("shop_shelf" in g for g in gaps2)


def test_hoarding_withholds_grain_while_town_sells():
    # 6457 live-branch: BA5 earner basis delays distributor
    # formation; at 150d no town has grain>0 and sold>0
    # (Fenley sold180.989 grain0, Wenland grain506.887
    # sold0); at 200d Wenland grain51.135 sold3.689.
    # Own 200-day world; shared hl_150 fixture untouched.
    hl_150 = F5World(seed=SEED)
    for _ in range(200):
        hl_150.step()
    """A hoarding farm withholds grain while the town still sells.

    Runs last: it mutates the shared fixture.  Hoard the whole
    farm store in one town, step one day, and check the town's
    processors consumed only newly harvested grain (none of the
    hoarded stock) and the hoarded grain is still in the roll-up.
    The hoard town is chosen by a schedule-independent
    precondition: among the towns whose distributors have sold
    food before the hoard day, the one whose farm store holds the
    most grain at day 150.  Farm/distributor formation timing
    shifts under modules, so the max-grain town overall may have
    sold nothing: under the flat-margin base Corshire holds
    6783.36 grain at day 150 but its distributors sold 0.0, while
    Fenley holds 2164.28 and sold 930.44.  The town-sells check is
    likewise schedule-independent: the chosen town's cumulative
    distributor food sales before the hoard day must be nonzero;
    sales on the hoard day itself may be 0.0.
    """
    holders = hl_150.food.holders
    # Schedule-independent hoard precondition: hoard in the town
    # whose farm store holds the most grain at day 150.  A fixed
    # town may hold 0.0 grain under modules (Fenley, day 150).
    # :23646 rebase (panel 3900-3940 Q2 guard (b)): the hoard town
    # is the max-grain town AMONG towns whose distributors have sold
    # food before the hoard day (Fenley: 2164.28 grain, 930.44 sold).
    town = max(
        (t for t in ("Corshire", "Fenley", "Wenland")
         if sum(d.sold_total for d in
                hl_150.market.distributors.values()
                if d.town == t and d.good == "food") > 0.0),
        key=lambda t: float(
            holders.record(t, "farm_store", "grain").balance))
    farm = holders.record(town, "farm_store", "grain")
    hoarded = float(farm.balance)
    farm.hoarded = hoarded
    assert hoarded > 0.0
    assert holders.grain_available(town) == 0.0
    assert holders.sellable(town, "grain") == pytest.approx(0.0)
    st_before = hl_150.food.town_state[town]
    produced_before = float(st_before.grain_produced_cum)
    consumed_before = float(st_before.grain_consumed_cum)
    sold_before = sum(
        d.sold_total for d in hl_150.market.distributors.values()
        if d.town == town and d.good == "food")
    # Schedule-independent town-sells precondition: the chosen
    # town's distributors sold food before the hoard day.  Sales
    # on the hoard day itself may be 0.0 under modules.
    assert sold_before > 0.0
    hl_150.step()
    st_after = hl_150.food.town_state[town]
    harvested = float(st_after.grain_produced_cum) - produced_before
    consumed = float(st_after.grain_consumed_cum) - consumed_before
    # Conversion used only newly harvested grain, none hoarded.
    assert consumed <= harvested + 1e-9
    # The hoarded grain is still in the roll-up (minus spoilage).
    assert float(st_after.grain_stock) >= hoarded * 0.99
    # The sellable subset still excludes the hoarded grain.
    assert holders.sellable(town, "grain") < float(
        _holder(hl_150, town, "farm_store", "grain").balance)

"""Penalty lane scenarios (register 6209-6212), PRE-REBASE/PRE-L5.

Constructed states, real paths: real _form_contracts over real pair
history, real _market_day Phase 1, real _maintain_contracts,
_close_distributor, _check_shortfall, _penalty and validate().
Nothing stubs the predicate, the split, or the fee, so a scenario
can't pass by agreeing with its own fake. The world shell is the
sponsor scenarios' bare form, with the dicts these paths read.

What these carry, and what they don't: after exclusion canonical
legacy fees may read $0 and the floor may never bind, so the floor,
the split and the window will probably all wear the scenario-carried
label in the proof. That's honest, not a defect. No test here asserts
a distributor survives or exists on a seed. Distributors still mostly
die, there are no food supply contracts by design, and no extra food
moves -- the lane only stops a fake contract confiscating handling,
floors what's left, and ends contracts when a party dies.
"""

from collections import deque
from types import SimpleNamespace

import pytest

from world_sim.companies import Company, CompanyRegistry
from world_sim.construction import CFacility, ConstructionWorld, TownLedger
from world_sim.market import (
    Contract, Distributor, MarketWorld, PairDay)

TOWN = "t0"


def _world():
    m = object.__new__(MarketWorld)
    cw = object.__new__(ConstructionWorld)
    cw.operations = {}
    cw.lines = {}
    cw.facilities = {}
    cw.sites = {}
    cw.towns = {TOWN: SimpleNamespace(population=0.0)}
    cw.ledgers = {TOWN: TownLedger(population=100000.0)}
    cw.sponsor_decisions = []
    cw._fallback_treasuries = {}
    cw.day = 0
    reg = CompanyRegistry()
    cw.company_registry = reg
    m.cw = cw
    m.base = SimpleNamespace(validate=lambda: (True, [], []))
    m.market_enabled = True
    m.events = []
    m._counter = 0
    m.day = 0
    m._init_state()
    return m, reg


def _company(reg, n, cash=10000.0, status="operating", source_id="",
             kind="construction"):
    comp = Company(
        entity_id=f"company_{n}", name=f"{TOWN} firm {n}", town=TOWN,
        kind=kind, source_id=source_id, cash=float(cash),
        cash_start=float(cash), status=status)
    reg.add(comp)
    return comp


def _op(m, reg, n, output, capacity, cash=10000.0, inputs=None,
        status="operating"):
    op = SimpleNamespace(
        entity_id=f"op_{n}", town=TOWN, output=output,
        kind="enterprise", capacity=float(capacity),
        condition=1.0, tool_stock=0.0, tool_required=0.0,
        inputs=dict(inputs or {}), effective_capacity=float(capacity))
    m.cw.operations[op.entity_id] = op
    return op, _company(reg, n, cash=cash, status=status,
                        source_id=op.entity_id)


def _distributor(m, reg, n, good="food", cash=10000.0, stock=0.0,
                 status="operating", path="arbitrage"):
    comp = _company(reg, n, cash=cash, kind="distributor")
    d = Distributor(
        dist_id=f"mktdist_{n}", company_id=comp.entity_id,
        name=comp.name, town=TOWN, good=good, formed_day=0,
        status=status, stock=float(stock), staff=2.0,
        staff_hired=2.0, formation_path=path, cash_ledger=float(cash))
    m.distributors[d.dist_id] = d
    return d, comp


def _pair(m, buyer_id, seller_id, good, days=10, qty=10.0, price=10.0):
    """Pair history that clears every formation gate: 10 fulfilled
    days, reliability 1.0, every day price-below."""
    m.pair_history[(buyer_id, seller_id, good, TOWN)] = deque(
        PairDay(day=20 + i, ordered=qty, fulfilled=qty, price_below=True)
        for i in range(days))
    m.history[(TOWN, good)] = deque(
        [(29, 0.0, 0.0, qty, price, False, False, 0.0)])


def _contract(m, buyer, seller, good="metal", share=10.0, price=10.0,
              start=1, cid="contract_1", **kw):
    c = Contract(
        contract_id=cid, buyer_id=buyer.entity_id, buyer_name=buyer.name,
        seller_id=seller.entity_id, seller_name=seller.name, town=TOWN,
        good=good, start_day=start, end_day=start + 60, price=price,
        volume=share * 60, daily_share=share, outstanding=share * 60,
        window_start=start, **kw)
    m.contracts[cid] = c
    return c


def _metal_day(seller_cap=10.0, buyer_cash=10000.0, seller_cash=10000.0,
               demand=10.0, share=10.0, off=False, seller_status="operating"):
    m, reg = _world()
    m._penalty_off = off
    _o, seller = _op(m, reg, 1, "metal", seller_cap, cash=seller_cash,
                     status=seller_status)
    _o, buyer = _op(m, reg, 2, "tools", demand, cash=buyer_cash,
                    inputs={"metal": 1.0})
    c = _contract(m, buyer, seller, share=share)
    m.day = 1
    m._market_day(TOWN, "metal", 1, {}, reg)
    return m, reg, c, buyer, seller


def _penalty_rows(m):
    return [r for r in m.transfer_tax_rows
            if r["kind"] in ("breach_fee", "shortfall_fee")]


# -- exclusion: food distributor seller, any buyer -------------------------


def test_food_distributor_pair_forms_nothing_metal_flow_forms_and_delivers():
    m, reg = _world()
    d, dcomp = _distributor(m, reg, 1)
    buyer = _company(reg, 2)
    _pair(m, buyer.entity_id, dcomp.entity_id, "food")
    m._form_contracts(30, reg)
    assert m.contracts == {}
    # The blocked counter is the anti-vacuous denominator: this pair
    # cleared reliability, days, price and volume, so it counts.
    assert m.legacy_blocked_by_eligibility == {
        "food_distributor_seller": 1}

    # Identical history, metal flow seller: the instrument works
    # where it belongs.
    m, reg = _world()
    _o, seller = _op(m, reg, 1, "metal", 10.0)
    _o, buyer = _op(m, reg, 2, "tools", 10.0, inputs={"metal": 1.0})
    _pair(m, buyer.entity_id, seller.entity_id, "metal")
    m._form_contracts(30, reg)
    assert len(m.contracts) == 1
    c = next(iter(m.contracts.values()))
    m.day = 31
    m._market_day(TOWN, "metal", 31, {}, reg)
    assert c.delivered > 0
    assert c.delivered == pytest.approx(c.daily_share)
    assert getattr(m, "legacy_blocked_by_eligibility", {}) == {}


def test_company_buyer_refused_too_and_store_buyer_refused():
    # Narrowing the exclusion to store buyers must go red here: the
    # defect isn't the store, it's opening stock that doesn't exist.
    for store in (False, True):
        m, reg = _world()
        _d, dcomp = _distributor(m, reg, 1)
        buyer = _company(reg, 2)
        if store:
            m.cw.facilities["store_1"] = CFacility(
                entity_id="store_1", town=TOWN, kind="store",
                owner_id=buyer.entity_id, owner_kind="company",
                capacity={"food": 1000.0}, stock={},
                provisions={"covered", "dry"}, status="operating")
        _pair(m, buyer.entity_id, dcomp.entity_id, "food")
        m._form_contracts(30, reg)
        assert m.contracts == {}, store
        assert m.legacy_blocked_by_eligibility[
            "food_distributor_seller"] == 1


def test_distributor_as_buyer_from_flow_seller_still_forms():
    m, reg = _world()
    _d, dcomp = _distributor(m, reg, 1)  # arbitrage, not intermediation
    _o, seller = _op(m, reg, 2, "food", 100.0)
    _pair(m, dcomp.entity_id, seller.entity_id, "food")
    m._form_contracts(30, reg)
    assert len(m.contracts) == 1


def test_non_food_distributor_seller_legal_and_loud():
    # Legal in code, STOP in a proof cell. The record is what makes
    # that STOP readable instead of remembered.
    m, reg = _world()
    _d, dcomp = _distributor(m, reg, 1, good="metal", stock=100.0)
    buyer = _company(reg, 2)
    _pair(m, buyer.entity_id, dcomp.entity_id, "metal")
    m._form_contracts(30, reg)
    assert len(m.contracts) == 1
    assert m.legacy_distributor_seller_formed == {"metal": 1}


def test_closed_food_distributor_record_still_ineligible():
    # Any status: cash distress closes the record and leaves the
    # company operating, so an operating-only read reopens the hole.
    m, reg = _world()
    _d, dcomp = _distributor(m, reg, 1, status="closed")
    buyer = _company(reg, 2)
    _pair(m, buyer.entity_id, dcomp.entity_id, "food")
    m._form_contracts(30, reg)
    assert m.contracts == {}
    assert m.legacy_blocked_by_eligibility[
        "food_distributor_seller"] == 1


def test_formation_with_closed_party_refused_explicitly():
    m, reg = _world()
    _o, seller = _op(m, reg, 1, "metal", 10.0, status="closed")
    buyer = _company(reg, 2)
    _pair(m, buyer.entity_id, seller.entity_id, "metal")
    m._form_contracts(30, reg)
    assert m.contracts == {}
    assert m.legacy_formation_closed_party == 1


# -- death, both routes -----------------------------------------------------


def test_preexisting_ineligible_terminates_in_maintenance_no_fee_no_window():
    m, reg = _world()
    _d, dcomp = _distributor(m, reg, 1, stock=10.0)
    buyer = _company(reg, 2)
    c = _contract(m, buyer, dcomp, good="food", share=5.0)
    c.window_share, c.window_ordered = 100.0, 0.0  # would bill if reached
    m._maintain_contracts(31, reg)  # window also elapsed
    assert c.status == "terminated"
    assert (c.end_cause, c.end_actual) == ("ineligible", 31)
    assert c.released == c.volume and c.outstanding == 0.0
    assert c.shortfall_windows == [] and c.window_rows == []
    assert _penalty_rows(m) == [] and m._penalty_log == []
    assert m.legacy_termination_counts == {"maintenance:ineligible": 1}


def test_maintenance_death_dead_seller_dead_buyer_missing_party():
    for case in ("seller", "buyer", "missing"):
        m, reg = _world()
        seller = _company(reg, 1, status="closed" if case == "seller"
                          else "operating")
        buyer = _company(reg, 2, status="closed" if case == "buyer"
                         else "operating")
        c = _contract(m, buyer, seller)
        if case == "missing":
            del reg.companies[seller.entity_id]
        m._maintain_contracts(5, reg)
        assert c.status == "terminated", case
        assert c.end_cause == "death"
        assert c.released == c.volume and c.outstanding == 0.0
        assert m.legacy_termination_counts == {"maintenance:death": 1}


def test_close_distributor_cash_distress_kills_legacy_company_still_operating():
    # The load-bearing site. Company status won't change, which is
    # exactly why maintenance can't see this death.
    m, reg = _world()
    d, dcomp = _distributor(m, reg, 1, good="metal", cash=50.0)
    buyer = _company(reg, 2)
    c = _contract(m, buyer, dcomp)
    other = _contract(m, buyer, dcomp, good="lumber", cid="contract_2")
    m._close_distributor(d, 5, reg)  # cash_distress by default
    assert d.status == "closed"
    assert dcomp.status == "operating"  # the point of the test
    assert c.status == "terminated" and c.end_cause == "death"
    assert m.legacy_termination_counts == {"close_distributor:death": 1}
    # Town+good matching: the lumber contract isn't this record's.
    assert other.status == "live"


def test_renewal_with_dead_party_unreachable():
    m, reg = _world()
    seller = _company(reg, 1, status="closed")
    buyer = _company(reg, 2)
    c = _contract(m, buyer, seller)
    _pair(m, buyer.entity_id, seller.entity_id, "metal")
    m._maintain_contracts(61, reg)  # past end_day: expiry would renew
    assert c.status == "terminated" and c.end_cause == "death"
    assert c.renegotiations == 0


def test_phase1_death_guard_counts_and_ineligible_still_settles():
    m, _reg, c, _b, _s = _metal_day(seller_status="closed")
    assert c.status == "terminated" and c.end_cause == "death"
    assert c.delivered == 0.0
    assert m.legacy_termination_counts == {"phase1:death": 1}

    # No Phase 1 skip for ineligibility: hand-built and driven
    # straight here, it settles. Formed count catches leaks.
    m, reg = _world()
    d, dcomp = _distributor(m, reg, 1, stock=10.0)
    _o, buyer = _op(m, reg, 2, "tools", 10.0, inputs={"food": 1.0})
    c = _contract(m, buyer, dcomp, good="food", share=5.0)
    m.day = 1
    m._market_day(TOWN, "food", 1, {}, reg)
    assert c.delivered == pytest.approx(5.0)
    assert c.status == "live"


# -- cause split ------------------------------------------------------------


def test_partial_avail_partial_cash_splits_exact():
    # Order 10, avail 6, buyer cash buys 4: seller missed 4, buyer 2.
    m, _reg, c, _b, _s = _metal_day(seller_cap=6.0, buyer_cash=40.0)
    assert c.delivered == pytest.approx(4.0)
    assert c.seller_missed == pytest.approx(4.0)
    assert c.buyer_missed == pytest.approx(2.0)
    assert c.breached == pytest.approx(6.0)
    assert c.seller_missed + c.buyer_missed == pytest.approx(c.breached)
    assert c.breaches == 1
    rows = _penalty_rows(m)
    assert len(rows) == 1
    assert rows[0]["missed_qty"] == pytest.approx(4.0)  # seller share only
    assert rows[0]["fee_assessed"] == pytest.approx(0.10 * 4.0 * 10.0)
    assert rows[0]["leg"] == "legacy" and rows[0]["tax"] == 0.0
    assert rows[0]["contract_id"] == c.contract_id
    assert len(m.legacy_arrears_rows) == 1
    assert m.legacy_arrears_rows[0]["qty"] == pytest.approx(2.0)
    # Funded ordered, both places: delivered + seller missed = 8.
    assert c.window_ordered == pytest.approx(8.0)
    ph = m.pair_history[(c.buyer_id, c.seller_id, "metal", TOWN)]
    assert ph[-1].ordered == pytest.approx(8.0)
    # Four-term identity exact.
    assert (c.delivered + c.outstanding + c.breached + c.released
            == pytest.approx(c.volume))


def test_broke_buyer_arrears_only_seller_fee_zero_no_breach():
    m, _reg, c, _b, seller = _metal_day(seller_cap=10.0, buyer_cash=0.0)
    assert c.delivered == 0.0
    assert c.seller_missed == 0.0 and c.buyer_missed == pytest.approx(10.0)
    assert c.breaches == 0 and c.status == "live"
    assert _penalty_rows(m) == [] and m.mkt_breach_fees_total == 0.0
    assert seller.cash == 10000.0
    assert m.legacy_arrears_rows[0]["qty"] == pytest.approx(10.0)
    assert c.window_ordered == 0.0  # unfunded units aren't ordered


def test_seller_miss_counts_as_ordered_for_buyer():
    m, _reg, c, _b, _s = _metal_day(seller_cap=6.0)
    assert c.delivered == pytest.approx(6.0)
    assert c.window_ordered == pytest.approx(10.0)
    assert c.window_share == pytest.approx(10.0)


def test_share_accrues_order_zero_not_when_not_reached():
    # Take-or-pay, kept: demand collapse accrues share. A contract
    # that isn't reached accrues nothing.
    m, reg = _world()
    _o, seller = _op(m, reg, 1, "metal", 10.0)
    buyer = _company(reg, 2)  # no operation, no demand item
    c = _contract(m, buyer, seller)
    future = _contract(m, buyer, seller, cid="contract_2", start=50)
    m.day = 1
    m._market_day(TOWN, "metal", 1, {}, reg)
    assert c.window_share == pytest.approx(10.0)
    assert c.window_ordered == 0.0
    assert future.window_share == 0.0


# -- floor, unpaid claim, validator -----------------------------------------


@pytest.mark.parametrize("cash,paid", [(100.0, 40.0), (15.0, 15.0),
                                       (0.0, 0.0), (-500.0, 0.0)])
def test_floor_partial_zero_negative_unpaid_exact_ledger(cash, paid):
    m, reg = _world()
    d, payer = _distributor(m, reg, 1, good="metal", cash=cash)
    payee = _company(reg, 2, cash=1000.0)
    m.day = 3
    row = m._penalty(payer, payee, 40.0, "breach_fee",
                     contract_id="contract_1", good="metal", town=TOWN,
                     missed_qty=40.0, contract_price=10.0)
    assert row["paid"] == paid and row["unpaid"] == 40.0 - paid
    assert row["paid"] + row["unpaid"] == row["fee_assessed"]
    assert row["payer_cash_before"] == cash
    assert payer.cash == cash - paid
    if cash >= 0:
        assert payer.cash >= 0  # never drives non-negative negative
    assert payee.cash == 1000.0 + paid
    assert d.cash_ledger == cash - paid  # ledger moves by paid
    assert m.mkt_breach_fees_total == paid  # totals take paid only
    # Unpaid is a claim row, exact, with everything liquidation needs.
    assert row["payer_id"] and row["payee_id"] and row["day"] == 3


def test_genuine_shortfall_fires_floored_and_window_row_unconditional():
    m, reg = _world()
    seller = _company(reg, 1)
    buyer = _company(reg, 2, cash=15.0)
    c = _contract(m, buyer, seller)
    c.window_share, c.window_ordered = 100.0, 10.0
    m.day = 31
    m._check_shortfall(c, 31, reg)  # missing 40, fee 40, cash 15
    assert c.shortfall_fees_paid == 15.0
    assert c.fees_unpaid_total == 25.0
    assert buyer.cash == 0.0
    assert c.window_rows[0]["fee"] == pytest.approx(40.0)
    assert c.window_rows[0]["unpaid"] == pytest.approx(25.0)
    rows = _penalty_rows(m)
    assert rows[0]["kind"] == "shortfall_fee"
    assert rows[0]["missed_qty"] == pytest.approx(40.0)

    # No firing, and share 0: rows still land, so denominators exist.
    c.window_share, c.window_ordered = 100.0, 100.0
    m._check_shortfall(c, 61, reg)
    c.window_share, c.window_ordered = 0.0, 0.0
    m._check_shortfall(c, 91, reg)
    assert len(c.window_rows) == 3 and len(c.shortfall_windows) == 3
    assert len(_penalty_rows(m)) == 1


def _validator_world():
    m, reg = _world()
    seller = _company(reg, 1, cash=15.0)
    buyer = _company(reg, 2)
    c = _contract(m, buyer, seller)
    m.day = 3
    row = m._penalty(seller, buyer, 40.0, "breach_fee",
                     contract_id=c.contract_id, good="metal", town=TOWN,
                     missed_qty=40.0, contract_price=10.0)
    c.breach_fees_paid += row["paid"]
    c.fees_unpaid_total += row["unpaid"]
    return m, c, row


def test_validator_recomputes_legacy_row_and_catches_shaving():
    m, _c, row = _validator_world()
    _ok, _checks, gaps = m.validate()
    assert not [g for g in gaps if "transfer tax" in g], gaps
    row["paid"] -= 0.001
    _ok, _checks, gaps = m.validate()
    assert [g for g in gaps if "transfer tax recomputation" in g]

    m, _c, row = _validator_world()
    row["tax"] = 0.01
    _ok, _checks, gaps = m.validate()
    assert [g for g in gaps if "transfer tax recomputation" in g]


def test_validator_catches_identity_break():
    m, c, _row = _validator_world()
    c.released += 1.0
    _ok, _checks, gaps = m.validate()
    assert [g for g in gaps if "identity off" in g]


def test_renewal_resets_split_with_breached():
    m, reg = _world()
    seller = _company(reg, 1)
    buyer = _company(reg, 2)
    c = _contract(m, buyer, seller)
    c.seller_missed, c.buyer_missed, c.breached = 4.0, 2.0, 6.0
    c.outstanding -= 6.0
    m.pair_history[(buyer.entity_id, seller.entity_id, "metal", TOWN)] = \
        deque(PairDay(day=40 + i, ordered=10.0, fulfilled=10.0,
                      price_below=True) for i in range(10))
    m.history[(TOWN, "metal")] = deque(
        [(50, 0.0, 0.0, 10.0, 10.0, False, False, 0.0)])
    m._expire_contract(c, 61, reg)
    assert c.status == "live" and c.renegotiations == 1
    assert (c.seller_missed, c.buyer_missed, c.breached) == (0.0, 0.0, 0.0)


# -- metal control and the off switch ---------------------------------------


def test_metal_nothing_binding_identical_on_and_off():
    # Controlled exact only. Canonical metal moves second-order
    # through cash, and asking exactness there fails correct code.
    outs = []
    for off in (False, True):
        m, reg, c, buyer, seller = _metal_day(
            seller_cap=20.0, demand=10.0, share=5.0, off=off)
        m.pair_history[(buyer.entity_id, seller.entity_id, "metal", TOWN)] = \
            deque(PairDay(day=40 + i, ordered=10.0, fulfilled=10.0,
                          price_below=True) for i in range(10))
        m.history[(TOWN, "metal")] = deque(
            [(50, 0.0, 0.0, 10.0, 10.0, False, False, 0.0)])
        before = (c.delivered, c.breach_fees_paid, c.window_ordered,
                  c.window_share, m.mkt_breach_fees_total)
        m._expire_contract(c, 61, reg)
        outs.append((before, c.status, c.price, c.volume,
                     c.renegotiations))
    assert outs[0] == outs[1]
    assert outs[0][0][0] == pytest.approx(5.0)


def test_penalty_off_restores_parent_whole():
    # Food contract forms, unfloored fee, no rows, old attribution,
    # dead party settles.
    m, reg = _world()
    m._penalty_off = True
    _d, dcomp = _distributor(m, reg, 1)
    buyer = _company(reg, 2)
    _pair(m, buyer.entity_id, dcomp.entity_id, "food")
    m._form_contracts(30, reg)
    assert len(m.contracts) == 1
    assert not hasattr(m, "legacy_blocked_by_eligibility")

    m, _reg, c, _b, seller = _metal_day(
        seller_cap=6.0, buyer_cash=40.0, seller_cash=5.0, off=True)
    # Old attribution: buyer cash cut inside the seller's breach,
    # fee on the whole 6.
    assert c.breach_fees_paid == pytest.approx(0.10 * 6.0 * 10.0)
    assert c.breaches == 1
    assert c.window_ordered == pytest.approx(10.0)
    assert _penalty_rows(m) == []
    assert not hasattr(m, "legacy_arrears_rows")
    assert c.seller_missed == 0.0 and c.buyer_missed == 0.0

    # Unfloored: $40 straight through $5, no tax row.
    m2, reg2 = _world()
    m2._penalty_off = True
    payer = _company(reg2, 1, cash=5.0)
    payee = _company(reg2, 2, cash=0.0)
    assert m2._penalty(payer, payee, 40.0, "breach_fee",
                       contract_id="contract_1", good="metal",
                       town=TOWN, missed_qty=40.0,
                       contract_price=10.0) is None
    assert payer.cash == -35.0 and _penalty_rows(m2) == []

    m, _reg, c, _b, _s = _metal_day(seller_status="closed", off=True)
    assert c.delivered > 0 and c.status == "live"
    assert not hasattr(m, "legacy_termination_counts")

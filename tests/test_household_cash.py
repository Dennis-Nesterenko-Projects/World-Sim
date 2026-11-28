"""Tests for household-cash pools (SETT item 13, side (a)).

Gates proved here: wage-cash trace per kind with conservation
(gross - withholding - net == 0.0 for proved kinds, net 0.0 for
ops/grid, flagged); every pool identity balances to $0.00;
pool figures publish from the first run via the publisher;
fills are zero-diff (base totals identical with/without the
wrapper); pools round-trip checkpoint by pickle. No threshold,
rate, or tax changes: pay-OUT rates are asserted unchanged.
"""
from world_sim.neutral_gen import (
    TOWN_GRAIN,
    TOWN_IRON,
)

import csv
import json
import pickle
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from world_sim.cash_debit import CashDebitReader
from world_sim.food_chain import FoodChainWorld
from world_sim.household_cash import (
    EDGE_FAMILY_TO_STORE,
    HouseholdCashLedger,
    HouseholdCashPool,
    HouseholdCashWorld,
    collect_day,
    pool_rows,
    write_daily_csv,
    write_snapshot_json,
)
from world_sim.safety_net import (
    PENSION_RATE,
    UNEMPLOYMENT_RATE,
    WELFARE_RATE,
)
from types import SimpleNamespace


# -- pool unit ------------------------------------------------------
def test_p1_wage_rows_pending_no_cash_moves():
    # P1 (annotation-only): per-payment rows resolve a recipient and
    # record a pending family credit of 0.0; no cash moves, no pool
    # is created, stored rows are unmodified.
    fam = SimpleNamespace(
        entity_id="family_0001", name="Test family",
        home_company_id="comp-1", town=TOWN_IRON, cash=10.0)
    bill = {"day": 1, "employer_id": "comp-1", "employer_name": "Op Co",
            "employer_kind": "ops", "town": TOWN_IRON,
            "workforce": 2.0, "wage_rate": 2.0, "amount": 4.0}
    ledger = HouseholdCashLedger()
    out = ledger.apply_wage_payment_traces(1, [bill], {TOWN_IRON: [fam]})
    assert len(out["rows"]) == 1
    assert out["unresolved"] == []
    assert len(out["pending"]) == 1
    assert out["pending"][0]["amount"] == 4.0
    assert out["pending"][0]["credited_to_family"] == 0.0
    assert out["pending"][0]["recipient_family_id"] == "family_0001"
    assert "credited_to_family" not in ledger.wage_payment_traces_today[0]
    assert fam.cash == 10.0
    assert ledger.pools == {}

def test_p1b_proved_wage_credits_family_not_pool():
    # P1b (ruled move): with the switch on, a proved-kind aggregate
    # trace stops crediting the pool, and the per-payment row credits
    # the named family net of withholding; ops rows stay record-only.
    fam = SimpleNamespace(
        entity_id="family_0001", name="Test family",
        home_company_id="comp-1", town=TOWN_IRON, cash=0.0)
    ledger = HouseholdCashLedger()
    ledger.wage_credit_to_families = True
    net = ledger.apply_wage_trace_entry(
        "services", TOWN_IRON, 100.0, 10.0, True, "proved")
    assert net == 90.0
    assert TOWN_IRON not in ledger.pools
    bills = [
        {"day": 1, "employer_id": "comp-1", "employer_name": "Svc Co",
         "employer_kind": "services", "town": TOWN_IRON,
         "workforce": 2.0, "wage_rate": 50.0, "amount": 100.0,
         "withholding": 10.0},
        {"day": 1, "employer_id": "comp-1", "employer_name": "Op Co",
         "employer_kind": "ops", "town": TOWN_IRON,
         "workforce": 1.0, "wage_rate": 7.0, "amount": 7.0,
         "withholding": 0.0},
    ]
    out = ledger.apply_wage_payment_traces(
        1, bills, {TOWN_IRON: [fam]}, credit_families=True)
    assert len(out["rows"]) == 2
    assert out["unresolved"] == []
    assert out["credited_total"] == 90.0
    assert out["pending"][0]["credited_to_family"] == 90.0
    assert out["pending"][1]["credited_to_family"] == 0.0
    assert fam.cash == 90.0

def test_p3_delete_pool_when_residual_zero():
    # P3: a pool deletes only at residual exactly 0.0 with a clean
    # identity gap; any other balance raises.
    ledger = HouseholdCashLedger()
    ledger.credit(TOWN_IRON, "wages_net", 100.0)
    ledger.debit(TOWN_IRON, "market_spending", 100.0)
    assert ledger.pools[TOWN_IRON].balance == 0.0
    assert ledger.pools[TOWN_IRON].identity_gap() == 0.0
    ledger.delete_pool_when_residual_zero(TOWN_IRON)
    assert TOWN_IRON not in ledger.pools
    assert TOWN_IRON in ledger.deleted_pools
    ledger.credit(TOWN_IRON, "wages_net", 50.0)
    try:
        ledger.delete_pool_when_residual_zero(TOWN_IRON)
    except ValueError:
        pass
    else:
        raise AssertionError("non-zero residual must raise")
    assert TOWN_IRON in ledger.pools


def test_g6_family_to_store_row():
    # G6 (mirrors test_cash_debit.py:36): a named family pays
    # the store at retail; the row carries payer family:<id>,
    # edge family_to_store, and a 0.0 identity gap.
    fam = SimpleNamespace(
        entity_id="family_0001", name="Test family",
        home_company_id="comp-1", town=TOWN_IRON, cash=100.0)
    ledger = HouseholdCashLedger()
    before = float(fam.cash)
    fam.cash -= 25.0
    row = ledger.record_family_to_store(
        1, TOWN_IRON, "st_1", "family_0001", 25.0, before, float(fam.cash))
    assert row["edge"] == EDGE_FAMILY_TO_STORE
    assert row["payer"] == "family:family_0001"
    assert row["payee"] == "store:st_1"
    assert row["amount"] == 25.0
    assert row["identity_gap"] == 0.0
    assert fam.cash == 75.0


def test_g6_family_to_store_mismatch_identity():
    # G6 (mirrors test_cash_debit.py:52): a row whose
    # before/after do not reconcile carries the gap; the row
    # identity is the ledger-level check, the summed live-value
    # check is the reader's family_to_store branch (Q5).
    ledger = HouseholdCashLedger()
    row = ledger.record_family_to_store(
        1, TOWN_IRON, "st_1", "family_0001", 26.0, 100.0, 75.0)
    assert row["identity_gap"] == 1.0


def test_g6_family_payers_spread_until_covered():
    # G6: the store payers are the town's families in entity_id
    # order, each paying min(cash, remaining) until the amount
    # is covered; a town that together holds less pays nothing
    # (shortfall is an event, never invented cash).
    world = HouseholdCashWorld.__new__(HouseholdCashWorld)
    fam1 = SimpleNamespace(entity_id="family_0001", town=TOWN_IRON, cash=10.0)
    fam2 = SimpleNamespace(entity_id="family_0002", town=TOWN_IRON, cash=20.0)
    fam3 = SimpleNamespace(entity_id="family_0003", town=TOWN_IRON, cash=100.0)
    world._families_by_town = lambda: {TOWN_IRON: [fam3, fam1, fam2]}
    payers = world._family_payers_for_town(TOWN_IRON, 25.0)
    assert [(f.entity_id, p) for f, p in payers] == [
        ("family_0001", 10.0), ("family_0002", 15.0)]
    assert world._family_payers_for_town(TOWN_IRON, 200.0) == []
    assert world._family_payers_for_town("NoSuchTown", 25.0) == []


class _G6Market:
    # Q5 reader-test stub, mirrors test_cash_debit.py _Market:
    # the reader reads cumulative store purchases + shadow +
    # day records from the market.
    def __init__(self, store_purchases_by_town):
        self.household_store_purchases_by_town = dict(
            store_purchases_by_town)
        self.day_records = []

    def household_shadow_by_town(self):
        return {}


def _g6_reader(store_purchases_by_town):
    led = HouseholdCashLedger()
    mkt = _G6Market(store_purchases_by_town)
    reader = CashDebitReader(
        ledger=led, market=mkt, safety_net=None, governments=None)
    return led, mkt, reader


def test_g6_family_to_store_reader_identity():
    # G6+Q5 (mirrors test_cash_debit.py:36): a named family pays
    # the store at retail; the reader's summed live-value check
    # holds exactly (family_to_store_vs_store_sales == 0.0) and
    # validate() passes.
    led, _mkt, reader = _g6_reader({TOWN_IRON: 25.0})
    fam = SimpleNamespace(
        entity_id="family_0001", name="Test family",
        home_company_id="comp-1", town=TOWN_IRON, cash=100.0)
    before = float(fam.cash)
    fam.cash -= 25.0
    row = led.record_family_to_store(
        1, TOWN_IRON, "st_1", "family_0001", 25.0, before, float(fam.cash))
    assert row["edge"] == EDGE_FAMILY_TO_STORE
    reader.step(1)
    assert reader.maxima["family_to_store_vs_store_sales"] == 0.0
    ok, _checks, gaps = reader.validate()
    assert ok, gaps


def test_g6_family_to_store_reader_mismatch():
    # G6+Q5 (mirrors test_cash_debit.py:52): a family store
    # payment that does not match the market's published
    # cumulative store purchases fails the reader loud (maxima
    # == 1.0, validate() False).
    led, _mkt, reader = _g6_reader({TOWN_IRON: 25.0})
    fam = SimpleNamespace(
        entity_id="family_0001", name="Test family",
        home_company_id="comp-1", town=TOWN_IRON, cash=100.0)
    before = float(fam.cash)
    fam.cash -= 26.0
    led.record_family_to_store(
        1, TOWN_IRON, "st_1", "family_0001", 26.0, before, float(fam.cash))
    reader.step(1)
    assert reader.maxima["family_to_store_vs_store_sales"] == 1.0
    ok, _checks, gaps = reader.validate()
    assert not ok
    assert gaps


def test_g6_family_to_store_reader_live_wiring():
    # G6+Q5 (mirrors test_cash_debit.py:70): LIVE wiring on the
    # G6-commit run. A real HouseholdCashWorld run (seed 20261024,
    # 277 days) records family_to_store rows from the live sites;
    # the live reader's family maxima holds exactly.
    world = HouseholdCashWorld(seed=20261024)
    world.run(277)
    rows = [r for r in world.ledger.debit_rows
            if r["edge"] == EDGE_FAMILY_TO_STORE]
    assert rows, "no family_to_store rows on the live run"
    assert world.reader.maxima["family_to_store_vs_store_sales"] == 0.0
    ok, _checks, gaps = world.reader.validate()
    assert ok, gaps


def test_pool_identity_and_deficit():
    pool = HouseholdCashPool(town=TOWN_IRON)
    pool.credit("pension", 100.0)
    pool.credit("wages_net", 50.0)
    pool.debit("market_spending", 200.0)
    assert pool.balance == -50.0
    assert pool.deficit == 50.0
    assert pool.identity_gap() == 0.0
    assert pool.balance_per_capita(100.0) == -0.5
    assert pool.balance_per_capita(0.0) is None
    assert pool.balance_per_recipient(0.0) is None
    assert pool.balance_per_recipient(25.0) == -2.0


def test_pool_rejects_unknown_and_negative():
    pool = HouseholdCashPool(town=TOWN_IRON)
    with pytest.raises(ValueError):
        pool.credit("households", 1.0)
    with pytest.raises(ValueError):
        pool.debit("wages_net", 1.0)
    with pytest.raises(ValueError):
        pool.credit("pension", -1.0)
    with pytest.raises(ValueError):
        pool.debit("market_spending", -1.0)


def test_pool_dict_round_trip():
    pool = HouseholdCashPool(town=TOWN_GRAIN)
    pool.credit("welfare", 12.5)
    pool.debit("market_spending", 2.5)
    restored = HouseholdCashPool.from_dict(pool.to_dict())
    assert restored.to_dict() == pool.to_dict()
    assert restored.identity_gap() == 0.0


def test_pay_out_rates_unchanged():
    assert WELFARE_RATE == 0.50
    assert PENSION_RATE == 1.00
    assert UNEMPLOYMENT_RATE == 0.80


# -- ledger / wage trace --------------------------------------------
def test_ledger_proved_and_unproved_trace():
    ledger = HouseholdCashLedger()
    ledger.begin_day(1)
    net = ledger.apply_wage_trace_entry(
        "services", TOWN_IRON, 100.0, 10.0, True, "proved")
    assert net == 90.0
    assert ledger.pools[TOWN_IRON].inflows["wages_net"] == 90.0
    net_ops = ledger.apply_wage_trace_entry(
        "ops", TOWN_IRON, 100.0, 10.0, False, "margin-netted")
    assert net_ops == 0.0
    assert ledger.pools[TOWN_IRON].inflows["wages_net"] == 90.0
    assert "ops" in ledger.wage_flags
    assert ledger.identities_ok()
    snap = ledger.snapshot(1, {TOWN_IRON: 100.0}, {TOWN_IRON: 10.0},
                           {TOWN_IRON: "test"})
    assert snap["identities_ok"] is True
    assert snap["pools"][0]["balance_per_capita"] == pytest.approx(0.9)
    assert snap["pools"][0]["population_source"] == "test"


def test_ledger_state_round_trip():
    ledger = HouseholdCashLedger()
    ledger.begin_day(2)
    ledger.credit(TOWN_GRAIN, "pension", 25.0)
    ledger.apply_wage_trace_entry("haulers", TOWN_GRAIN, 20.0, 2.0, True, "proved")
    restored = HouseholdCashLedger.from_state(ledger.to_state())
    assert restored.to_state() == ledger.to_state()
    assert restored.identities_ok()


def test_pool_keys_are_towns_never_households():
    world = HouseholdCashWorld(seed=20261024)
    world.run(5)
    assert set(world.ledger.pools) == set(world.places())
    assert all(isinstance(t, str) for t in world.ledger.pools)


# -- live chain: wage trace, fund identity, shadow -------------------
def test_live_wage_trace_present_kinds():
    world = HouseholdCashWorld(seed=20261024)
    # Capture the join's pending rows across the run (G2 family side).
    _pending_rows = []
    _orig_apply = world.ledger.apply_wage_payment_traces

    def _capturing_apply(day, bills, families_by_town, **kw):
        joined = _orig_apply(day, bills, families_by_town, **kw)
        _pending_rows.extend(dict(p) for p in joined.get("pending", []))
        return joined

    world.ledger.apply_wage_payment_traces = _capturing_apply
    world.run(30)
    assert world.validate()[0] is True
    cum = world._companies.wage_trace_cum
    assert cum["ops"][TOWN_IRON]["gross"] > 0.0
    assert cum["ops"][TOWN_IRON]["net_credited"] == 0.0
    assert cum["ops"][TOWN_IRON]["proved"] is False
    # Restated (panel ruling Q4, register 1660-1673): iterate only kinds
    # present in cum. Austerity removes service wage entries when paying
    # treasuries go negative, so "services" may be absent; it must be
    # absent only when a paying treasury is negative at day 30.
    present_kinds = [k for k in ("services", "utilities", "haulers") if k in cum]
    assert present_kinds, "no traced wage kind present at day 30"
    for kind in present_kinds:
        for town, rec in cum[kind].items():
            assert rec["proved"] is True
            assert rec["gross"] - rec["withholding"] - rec["net_credited"] == pytest.approx(0.0)
            assert rec["net_credited"] > 0.0
    if "services" not in cum:
        assert world._governments is not None
        assert any(
            g.treasury < 0 for g in world._governments.governments.values()
        ), "services absent with no negative paying treasury at day 30"
    # Grid trace exists only where a grid op levied; if present it
    # is unproved with zero gross.
    for town, rec in cum.get("grid", {}).items():
        assert rec["gross"] == 0.0
        assert rec["net_credited"] == 0.0
        assert rec["proved"] is False
    # P1b restatement (re-panel G1/G2; register 5683-5692): the proved-kind
    # pool credit stops when the switch is on, and the same nets land in
    # named families per payment. The pre-P1b invariant (pool wages_net
    # == proved nets) is the OLD behaviour; asserting it now would pin
    # the ruled-away credit. Builder addition B2.
    assert world.wage_credit_to_families is True
    for town, pool in world.ledger.pools.items():
        assert pool.inflows["wages_net"] == 0.0
    # Family-credited nets, accumulated per town from the join's pending
    # rows, equal the proved trace nets town by town (G2, 1e-6).
    credited_by_town = {}
    for _pend in _pending_rows:
        if _pend.get("employer_kind") not in ("services", "utilities", "haulers"):
            continue
        _t = str(_pend.get("town", ""))
        credited_by_town[_t] = credited_by_town.get(_t, 0.0) + float(
            _pend.get("credited_to_family", 0.0))
    for town in sorted(set(credited_by_town) | {
            t for kind in ("services", "utilities", "haulers")
            for t in cum.get(kind, {})}):
        expected = sum(
            rec["net_credited"]
            for kind in ("services", "utilities", "haulers")
            for t, rec in cum.get(kind, {}).items() if t == town)
        assert credited_by_town.get(town, 0.0) == pytest.approx(
            expected, abs=1e-6)


def test_live_fund_payments_equal_pool_fund_inflows():
    world = HouseholdCashWorld(seed=20261024)
    world.run(30)
    sn = world._safety_net
    pension_by_town = dict(sn.pension_fund.payments_by_town)
    unemp_by_town = dict(sn.unemployment_fund.payments_by_town)
    welfare_by_town = {t: f.payments_total for t, f in sn.welfare_funds.items()}
    for town, pool in world.ledger.pools.items():
        assert pool.inflows["pension"] == pytest.approx(pension_by_town.get(town, 0.0))
        assert pool.inflows["unemployment"] == pytest.approx(unemp_by_town.get(town, 0.0))
        assert pool.inflows["welfare"] == pytest.approx(welfare_by_town.get(town, 0.0))
    assert sum(p.inflows["pension"] for p in world.ledger.pools.values()) == pytest.approx(
        sn.pension_fund.payments_total)


def test_live_pool_identities_and_denominators():
    world = HouseholdCashWorld(seed=20261024)
    world.run(30)
    assert world.ledger.identities_ok()
    snap = world.history[-1]
    assert snap["identities_ok"] is True
    assert snap["pool_count"] == len(world.places())
    for row in snap["pools"]:
        assert row["identity_gap"] == pytest.approx(0.0, abs=1e-6)
        # Population denominator is the live refreshed town
        # population, never the seed table: the iron town moves.
        assert row["population"] > 0.0
        assert row["population_source"] in (
            "cw_town_population_refreshed", "safety_net_place_population")
    iron = [r for r in snap["pools"] if r["town"] == TOWN_IRON][0]
    assert iron["population"] != 12000.0
    assert iron["recipients_today"] > 0.0
    assert iron["balance_per_capita"] == pytest.approx(
        iron["balance"] / iron["population"])
    assert iron["balance_per_recipient"] == pytest.approx(
        iron["balance"] / iron["recipients_today"])


def test_live_market_shadow_identity():
    # P3: the pool no longer pays market shadow (unconditional debit
    # deleted); the market-side shadow total is unchanged, the pool
    # outflow is 0.0, and each unfunded day is recorded as an anomaly.
    world = HouseholdCashWorld(seed=20261024)
    world.run(30)
    by_town = world._market.household_shadow_by_town()
    assert sum(by_town.values()) == pytest.approx(world._market.mkt_shadow_total)
    shadow_out = sum(p.outflows["market_spending"] for p in world.ledger.pools.values())
    assert shadow_out == 0.0
    assert any("unfunded after P3" in a for a in world.ledger.anomalies)
    # Reader returns a copy: mutating it changes nothing live.
    by_town[TOWN_IRON] = 999999.0
    assert world._market.household_shadow_by_town()[TOWN_IRON] != 999999.0


def test_wrapper_is_zero_diff_on_base_totals():
    plain = FoodChainWorld(seed=20261024)
    plain.run(12)
    wrapped = HouseholdCashWorld(seed=20261024)
    wrapped.run(12)
    assert wrapped.base.totals() == plain.totals()
    assert wrapped.base.day == plain.day
    # Fund settlement is unchanged by the sink: fund totals match.
    assert wrapped._safety_net.pension_fund.payments_total == pytest.approx(
        _safety_net_of(plain).pension_fund.payments_total)


def _safety_net_of(world):
    seen = set()
    stack = [world]
    while stack:
        obj = stack.pop()
        if obj is None or id(obj) in seen:
            continue
        seen.add(id(obj))
        if type(obj).__name__ == "SafetyNetWorld":
            return obj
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
    raise AssertionError("SafetyNetWorld not found")


def test_determinism_two_runs_identical():
    first = HouseholdCashWorld(seed=20261024)
    first.run(10)
    second = HouseholdCashWorld(seed=20261024)
    second.run(10)
    assert first.history[-1] == second.history[-1]


def test_checkpoint_round_trip():
    world = HouseholdCashWorld(seed=20261024)
    world.run(5)
    before = world.ledger.to_state()
    restored = pickle.loads(pickle.dumps(world))
    assert restored.ledger.to_state() == before
    assert restored._safety_net.household_cash_sink is restored.ledger
    restored.run(3)
    assert restored.validate()[0] is True
    assert restored.ledger.identities_ok()


# -- publisher ---------------------------------------------------------
def test_publisher_writes_csv_and_json(tmp_path):
    ledger = HouseholdCashLedger()
    ledger.begin_day(1)
    ledger.credit(TOWN_IRON, "pension", 10.0)
    ledger.debit(TOWN_IRON, "market_spending", 4.0)
    snap = collect_day(ledger, 1, {TOWN_IRON: 50.0}, {TOWN_IRON: 5.0},
                       {TOWN_IRON: "test"})
    rows = pool_rows(snap)
    assert len(rows) == 1
    assert rows[0]["in_pension"] == 10.0
    assert rows[0]["out_market_spending"] == 4.0
    csv_path = tmp_path / "daily.csv"
    write_daily_csv(rows, csv_path)
    with open(csv_path, newline="") as fh:
        read_rows = list(csv.DictReader(fh))
    assert read_rows[0]["town"] == TOWN_IRON
    assert float(read_rows[0]["balance"]) == 6.0
    json_path = tmp_path / "snapshot.json"
    write_snapshot_json(snap, json_path)
    with open(json_path) as fh:
        loaded = json.load(fh)
    assert loaded["day"] == 1
    assert loaded["identities_ok"] is True
    assert loaded["pools"][0]["balance"] == 6.0


def test_record_store_payment_row():
    # FT lane C2: record_store_payment writes a pool_to_store row
    # (payer pool:<town>, payee store:<facility>, kind
    # store_payment) and returns the row dict, mirroring
    # record_mobilisation_debit.
    from world_sim.household_cash import HouseholdCashLedger
    led = HouseholdCashLedger()
    led.ensure_pool("Fenley")
    pool = led.pools["Fenley"]
    pool.credit("wages_net", 100.0)
    before = float(pool.balance)
    pool.debit("store_payment", 25.0)
    after = float(pool.balance)
    row = led.record_store_payment(
        1, "Fenley", "st_1", 25.0, before, after)
    assert row["edge"] == "pool_to_store"
    assert row["payer"] == "pool:Fenley"
    assert row["payee"] == "store:st_1"
    assert row["kind"] == "store_payment"
    assert row["amount"] == 25.0
    assert row["identity_gap"] == 0.0
    assert row in led.debit_rows


def test_live_step_debits_family_to_store_on_published_rows():
    # G6: LIVE step() wiring for the post-P3 replacement edge.
    # A real HouseholdCashWorld run (default FoodChainWorld base,
    # seed 20261024) publishes store food purchases from the live
    # sites; the wrapper's step() debits the town's families
    # (spread, entity_id order) and records family_to_store rows via
    # record_family_to_store, crediting the store owner via the
    # market store adapter. First row day 277 (Fenley, probed live
    # on the fix tree); the run covers exactly that day. See
    # test_cash_debit for the dust note: this test proves the
    # step() WIRING, not the magnitude. The pool pays nothing:
    # its store_payment outflow is 0.0 and the pool_to_store
    # reader maxima is frozen (no new pool_to_store rows); the
    # live check is family row totals == published, and the
    # reader's family_to_store maxima == 0.0 (Q5 branch).
    world = HouseholdCashWorld(seed=20261024)
    world.run(277)
    rows = [r for r in world.ledger.debit_rows
            if r["edge"] == EDGE_FAMILY_TO_STORE]
    assert rows, "no family_to_store rows on the live run"
    for r in rows:
        assert r["kind"] == "store_payment"
        assert r["payer"].startswith("family:")
        assert r["payee"].startswith("store:")
        assert r["identity_gap"] == 0.0
    # Family-paid total equals the published total; the pool pays 0.
    paid = sum(float(r["amount"]) for r in rows)
    pub = sum(world._market.household_store_purchases_by_town.values())
    assert paid == pub
    out = sum(p.outflows["store_payment"]
              for p in world.ledger.pools.values())
    assert out == 0.0
    assert world.reader.maxima["pool_to_store_vs_store_sales"] == 0.0
    assert world.reader.maxima["family_to_store_vs_store_sales"] == 0.0
    ok, _checks, gaps = world.reader.validate()
    assert ok, gaps

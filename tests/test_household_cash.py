"""Tests for household cash (SETT item 13, side (a)) — T3 form.

No pool exists: the household-cash pool class and ledger.pools were deleted
(Q5, register 5741-5749); fund payments credit named families
directly (or the level-matched treasury), and the ledger holds
trace/reader identities only. Gates proved here: wage-cash
trace per kind with conservation (gross - withholding - net ==
0.0 for proved kinds, net 0.0 for ops/grid, flagged); fund
debit-row sums equal the funds' paid totals per kind/town;
family_to_store rows equal the market's published store
purchases; fills are zero-diff except the Q5 vehicle effect (base totals identical
with/without the wrapper except vehicles / register_entries — fund-credited families buy vehicles); the ledger round-trips checkpoint
by pickle. No threshold, rate, or tax changes: pay-OUT rates
are asserted unchanged.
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

from world_sim.cash_debit import (
    EDGE_FUND_TO_FAMILY,
    EDGE_FUND_TO_TREASURY,
    EDGE_POOL_TO_MARKET,
    EDGE_POOL_TO_STORE,
    CashDebitReader,
)
from world_sim.food_chain import FoodChainWorld
from world_sim.household_cash import (
    EDGE_FAMILY_TO_STORE,
    HouseholdCashLedger,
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
    assert not hasattr(ledger, "pools")
    assert ledger.snapshot(1, {}, {}, {})["pools"] == []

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
    assert ledger.snapshot(1, {}, {}, {})["pools"] == []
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
    fam1 = SimpleNamespace(entity_id="family_0001", town=TOWN_IRON, cash=10.0, members=[1])
    fam2 = SimpleNamespace(entity_id="family_0002", town=TOWN_IRON, cash=20.0, members=[1])
    fam3 = SimpleNamespace(entity_id="family_0003", town=TOWN_IRON, cash=100.0, members=[1])
    world.ledger = SimpleNamespace(); world.day = 1
    world._families_by_town = lambda: {TOWN_IRON: [fam3, fam1, fam2]}
    payers = world._family_payers_for_town(TOWN_IRON, 25.0)
    # 6432 obsolete pro-rata form: 6430 cash-desc capacity
    # assignment, fam3 (cash 100) covers 25 alone; input order
    # permuted, result identical (attribute rule).
    assert [(f.entity_id, p) for f, p in payers] == [("family_0003", 25.0)]
    world._families_by_town = lambda: {TOWN_IRON: [fam1, fam2, fam3]}
    assert [(f.entity_id, p) for f, p in
            world._family_payers_for_town(TOWN_IRON, 25.0)] == [
        ("family_0003", 25.0)]
    assert abs(sum(p for _, p in payers) - 25.0) <= 1e-9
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
    # 360 days) records family_to_store rows from the live sites;
    # the live reader's family maxima holds exactly. First row
    # day 281 on the fix tip (probe: 102 rows / $48,626.50 by
    # day 360); 277 days sees zero rows.
    world = HouseholdCashWorld(seed=20261024)
    world.run(360)
    rows = [r for r in world.ledger.debit_rows
            if r["edge"] == EDGE_FAMILY_TO_STORE]
    assert rows, "no family_to_store rows on the live run"
    assert world.reader.maxima["family_to_store_vs_store_sales"] <= 1e-6
    ok, _checks, gaps = world.reader.validate()
    assert ok, gaps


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
    assert ledger.wage_trace_cum["services"][TOWN_IRON]["net_credited"] == 90.0
    net_ops = ledger.apply_wage_trace_entry(
        "ops", TOWN_IRON, 100.0, 10.0, False, "margin-netted")
    assert net_ops == 0.0
    assert ledger.wage_trace_cum["services"][TOWN_IRON]["net_credited"] == 90.0
    assert ledger.wage_trace_cum["ops"][TOWN_IRON]["net_credited"] == 0.0
    assert "ops" in ledger.wage_flags
    assert ledger.identities_ok()
    snap = ledger.snapshot(1, {TOWN_IRON: 100.0}, {TOWN_IRON: 10.0},
                           {TOWN_IRON: "test"})
    assert snap["identities_ok"] is True
    assert snap["pools"] == []
    assert {r["kind"]: r["net_credited"]
            for r in snap["wage_trace_today"]} == {"services": 90.0, "ops": 0.0}


def test_ledger_state_round_trip():
    ledger = HouseholdCashLedger()
    ledger.begin_day(2)
    ledger.apply_wage_trace_entry("haulers", TOWN_GRAIN, 20.0, 2.0, True, "proved")
    restored = HouseholdCashLedger.from_state(ledger.to_state())
    assert restored.to_state() == ledger.to_state()
    assert restored.identities_ok()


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
    # Lane B (6303): ops proved, net credited > 0, identity
    # gross = withholding + net + unpaid (closed/no-household
    # unpaid filed), debit == unnet == net.
    _ops = cum["ops"][TOWN_IRON]
    assert _ops["net_credited"] > 0.0
    assert _ops["proved"] is True
    assert abs(_ops["gross"] - _ops["withholding"]
               - _ops["net_credited"] - _ops["unpaid"]) <= 1e-6
    assert abs(_ops["debit"] - _ops["net_credited"]) <= 1e-6
    assert abs(_ops["unnet"] - _ops["debit"]) <= 1e-6
    # Restated (panel ruling Q4, register 1660-1673): iterate only kinds
    # present in cum. Austerity removes service wage entries when paying
    # treasuries go negative, so "services" may be absent; it must be
    # absent only when a paying treasury is negative at day 30.
    present_kinds = [k for k in ("services", "utilities", "haulers", "ops") if k in cum]
    assert present_kinds, "no traced wage kind present at day 30"
    for kind in present_kinds:
        for town, rec in cum[kind].items():
            assert rec["proved"] is True
            assert rec["gross"] - rec["withholding"] - rec["net_credited"] - rec.get("unpaid", 0.0) == pytest.approx(0.0, abs=1e-6)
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
    assert world.ledger.snapshot(30, {}, {}, {})["pools"] == []
    # Family-credited nets, accumulated per town from the join's pending
    # rows, equal the proved trace nets town by town (G2, 1e-6).
    credited_by_town = {}
    for _pend in _pending_rows:
        if _pend.get("employer_kind") not in ("services", "utilities", "haulers", "ops"):
            continue
        _t = str(_pend.get("town", ""))
        credited_by_town[_t] = credited_by_town.get(_t, 0.0) + float(
            _pend.get("credited_to_family", 0.0))
    for town in sorted(set(credited_by_town) | {
            t for kind in ("services", "utilities", "haulers", "ops")
            for t in cum.get(kind, {})}):
        expected = sum(
            rec["net_credited"]
            for kind in ("services", "utilities", "haulers", "ops")
            for t, rec in cum.get(kind, {}).items() if t == town)
        assert credited_by_town.get(town, 0.0) == pytest.approx(
            expected, abs=1e-6)


def test_live_fund_payments_equal_pool_fund_inflows():
    # T3: fund payments land as debit rows (edges fund_to_family /
    # fund_to_treasury), one row per town-day-kind; the per-kind
    # row sums equal the funds' paid totals per town. Welfare
    # funds never write payments_by_town (safety_net.py _welfare
    # accumulates payments_total only), so the welfare leg reads
    # payments_total per town fund; pension/unemployment read
    # payments_by_town.
    world = HouseholdCashWorld(seed=20261024)
    world.run(30)
    sn = world._safety_net
    pension_by_town = dict(sn.pension_fund.payments_by_town)
    unemp_by_town = dict(sn.unemployment_fund.payments_by_town)
    welfare_by_town = {t: f.payments_total for t, f in sn.welfare_funds.items()}
    rows = [r for r in world.ledger.debit_rows
            if r["edge"] in (EDGE_FUND_TO_FAMILY, EDGE_FUND_TO_TREASURY)]
    for town in sorted(set(pension_by_town) | set(unemp_by_town)
                       | set(welfare_by_town)):
        for kind, by_town in (("pension", pension_by_town),
                              ("unemployment", unemp_by_town),
                              ("welfare", welfare_by_town)):
            total = sum(float(r["amount"]) for r in rows
                        if r["town"] == town and r["kind"] == kind)
            assert total == pytest.approx(by_town.get(town, 0.0))
    assert sum(float(r["amount"]) for r in rows
               if r["kind"] == "pension") == pytest.approx(
        sn.pension_fund.payments_total)


def test_live_pool_identities_and_denominators():
    # T3: no pools exist; the snapshot carries pool_count 0 and
    # pools []. The live denominators (population, recipients)
    # are still proved via _populations_and_sources /
    # _recipients_today: the iron town's population is the live
    # refreshed figure, never the seed table.
    world = HouseholdCashWorld(seed=20261024)
    world.run(30)
    assert world.ledger.identities_ok()
    snap = world.history[-1]
    assert snap["identities_ok"] is True
    assert snap["pool_count"] == 0
    assert snap["pools"] == []
    pops, sources = world._populations_and_sources()
    assert pops[TOWN_IRON] > 0.0
    assert pops[TOWN_IRON] != 12000.0
    assert sources[TOWN_IRON] in (
        "cw_town_population_refreshed", "safety_net_place_population")
    recipients = world._recipients_today()
    assert recipients[TOWN_IRON] > 0.0


def test_live_market_shadow_identity():
    # P3: the pool no longer pays market shadow (unconditional debit
    # deleted); the market-side shadow total is unchanged, the pool
    # outflow is 0.0, and each unfunded day is recorded as an anomaly.
    world = HouseholdCashWorld(seed=20261024)
    world.run(30)
    by_town = world._market.household_shadow_by_town()
    assert sum(by_town.values()) == pytest.approx(world._market.mkt_shadow_total)
    assert world.ledger.snapshot(30, {}, {}, {})["total_outflows"] == 0.0
    assert not [r for r in world.ledger.debit_rows
                if r["edge"] == EDGE_POOL_TO_MARKET]
    # Step 5 MONEY (6290): shadow now paid by households to
    # named sellers; identity form, never anomaly-text pin.
    slot = world.ledger.shadow_settlement_cum["market_household"]
    assert slot["due"] == pytest.approx(
        world._market.mkt_shadow_total, rel=1e-6)
    assert slot["due"] == pytest.approx(
        slot["paid"] + slot["unpaid"], rel=1e-6)
    assert slot["paid"] > 0.0 or any(
        "Step5 MONEY" in a for a in world.ledger.anomalies)
    # Reader returns a copy: mutating it changes nothing live.
    by_town[TOWN_IRON] = 999999.0
    assert world._market.household_shadow_by_town()[TOWN_IRON] != 999999.0


def test_wrapper_is_zero_diff_on_base_totals():
    # Q5 exception (family-cash T3 re-rule panel #3): the blanket
    # zero-diff premise is refuted — fund credits land in named
    # families' cash (register 5741-5749) and families spend it.
    # Measured on fix tip d9e668e7 (12 days, seed 20261024):
    # 68 of 70 base totals identical; only vehicles 9.0 vs 4.0
    # and register_entries 36.0 vs 33.0 differ. Mechanism (probe
    # /home/dennis/rerule3-q1-probe.log): 17 families credited
    # $45,583.57 in 12 days; 7 vehicles end family-owned (4
    # closure resales + 3 new builds, both cash-gated,
    # vehicles.py:1092-1096 / :860-873); 3 more drivers hired
    # (driver_0035/0036/0039), net of driver-town churn.
    # No magnitude is pinned: the assert is the diff SET, not
    # the values — a pinned 9.0/4.0 or 36/33 would be a re-pin.
    plain = FoodChainWorld(seed=20261024)
    plain.run(12)
    wrapped = HouseholdCashWorld(seed=20261024)
    wrapped.run(12)
    wtot = wrapped.base.totals()
    ptot = plain.totals()
    assert set(wtot) == set(ptot)
    diff = {k for k in wtot if wtot[k] != ptot[k]}
    assert diff == {"vehicles", "register_entries"}, \
        f"wrapper moved base totals beyond the Q5 vehicle effect: {sorted(diff)}"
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
    # T3: no pools exist; the publisher writes a header-only CSV
    # (0 data rows) and a snapshot whose pools list is empty.
    ledger = HouseholdCashLedger()
    ledger.begin_day(1)
    snap = collect_day(ledger, 1, {TOWN_IRON: 50.0}, {TOWN_IRON: 5.0},
                       {TOWN_IRON: "test"})
    rows = pool_rows(snap)
    assert rows == []
    csv_path = tmp_path / "daily.csv"
    write_daily_csv(rows, csv_path)
    with open(csv_path, newline="") as fh:
        read_rows = list(csv.DictReader(fh))
    assert read_rows == []
    json_path = tmp_path / "snapshot.json"
    write_snapshot_json(snap, json_path)
    with open(json_path) as fh:
        loaded = json.load(fh)
    assert loaded["day"] == 1
    assert loaded["identities_ok"] is True
    assert loaded["pools"] == []


def test_live_step_debits_family_to_store_on_published_rows():
    # G6: LIVE step() wiring for the post-P3 replacement edge.
    # A real HouseholdCashWorld run (default FoodChainWorld base,
    # seed 20261024) publishes store food purchases from the live
    # sites; the wrapper's step() debits the town's families
    # (spread, entity_id order) and records family_to_store rows via
    # record_family_to_store, crediting the store owner via the
    # market store adapter. First row day 281 on the fix tip
    # (probe: 102 rows / $48,626.50 by day 360); the run covers
    # 360 days. See test_cash_debit for the dust note: this test
    # proves the step() WIRING, not the magnitude. The pool pays
    # nothing: no pool_to_store rows exist and the pool_to_store
    # reader maxima is frozen; the live check is family row totals
    # == published, and the reader's family_to_store maxima == 0.0
    # (Q5 branch).
    world = HouseholdCashWorld(seed=20261024)
    world.run(360)
    rows = [r for r in world.ledger.debit_rows
            if r["edge"] == EDGE_FAMILY_TO_STORE]
    assert rows, "no family_to_store rows on the live run"
    for r in rows:
        assert r["kind"] == "store_payment"
        assert r["payer"].startswith("family:")
        assert r["payee"].startswith("store:")
        assert r["identity_gap"] == 0.0
    # Family-paid + funded-partial base shortfall == published
    # (Grid C+D 6267; shortfall recorded in
    # food_reimbursement_rows, store bears it, 6151); pool 0.
    paid = sum(float(r["amount"]) for r in rows)
    pub = sum(world._market.household_store_purchases_by_town.values())
    _reimb = getattr(world._market, "food_reimbursement_rows", []) or []
    _short = sum(float(_r["base_shortfall"]) for _r in _reimb)
    _short_rows = sum(1 for _r in _reimb
                      if float(_r["base_shortfall"]) > 1e-9)
    # H3: household food store_credit is the third term.
    _hh = sum(float(_r.get("store_credit", 0.0)) for _r in _reimb)
    assert abs(paid + _hh + _short - pub) <= 1e-6, (paid, _hh, _short, pub)
    if _short > 1e-9:
        assert _short_rows > 0
    assert not [r for r in world.ledger.debit_rows
                if r["edge"] == EDGE_POOL_TO_STORE]
    assert world.reader.maxima["pool_to_store_vs_store_sales"] == 0.0
    assert world.reader.maxima["family_to_store_vs_store_sales"] <= 1e-6
    ok, _checks, gaps = world.reader.validate()
    assert ok, gaps

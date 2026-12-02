"""F3 tests: the real household-cash pay-IN debit ledger.

One per-town per-day debit row for each live edge:
treasury_to_fund (fund pay-in equals a named treasury debit),
fund_to_family (fund payment reaches the town's recipient
families directly, Q5 ruling register 5741-5749; fund
identity closes), fund_to_treasury (fund payment reaches the
level-matched treasury where the town has no families).
pool_to_market is DELETED by the ruled P3' move (family-cash
lane): the unconditional market debit is gone; the shadow diff
is recorded as an anomaly, never paid. The old fund-to-pool edge is DELETED
by the ruled T3 move (Q5 design panel, register 5775-5783):
the pools are gone; fund payments credit families or the
treasury directly.
"""

import pickle
from types import SimpleNamespace

import pytest

from world_sim.cash_debit import (
    EDGE_FUND_TO_FAMILY,
    EDGE_FUND_TO_TREASURY,
    EDGE_POOL_TO_MARKET,
    EDGE_TREASURY_TO_FUND,
    CashDebitReader,
    DebitRow,
    TreasuryDebitor,
)
from world_sim.f5_world import F5World
from world_sim.household_cash import HouseholdCashLedger, HouseholdCashWorld
from tests.helpers import TOWNS

SEED = 20261024
FIXTURE_DAYS = 150
TOL = 1e-6


@pytest.fixture(scope="module")
def f3_150():
    wrapped = HouseholdCashWorld(base=F5World(seed=SEED))
    for _ in range(FIXTURE_DAYS):
        wrapped.step()
    return wrapped


class _StubBase:
    """Minimal stand-in: step, day, places, cw. No chain worlds."""

    def __init__(self) -> None:
        self.day = 0
        self.cw = None
        self.step_calls = 0

    def step(self) -> None:
        self.day += 1
        self.step_calls += 1

    def places(self):
        return ["place-0"]


class _FakeGov:
    def __init__(self, gid, level, towns, treasury):
        self.entity_id = gid
        self.level = level
        self.towns = list(towns)
        self.name = f"gov-{gid}"
        self.treasury = float(treasury)
        self.start_treasury = float(treasury)
        self.revenue_total = 0.0
        self.spending_total = 0.0

    def add_spending(self, amount):
        self.treasury -= float(amount)
        self.spending_total += float(amount)


class _FakeFund:
    def __init__(self):
        self.contrib_by_town = {}
        self.payments_by_town = {}
        self.allocations_total = 0.0
        self.payments_total = 0.0
        self.balance = 0.0


class _FakeNet:
    def __init__(self):
        self.pension_fund = _FakeFund()
        self.unemployment_fund = _FakeFund()
        self.welfare_funds = {}

    def places(self):
        return []


class _FakeMarket:
    def __init__(self, shadow, records):
        self._shadow = dict(shadow)
        self.day_records = list(records)

    def household_shadow_by_town(self):
        return dict(self._shadow)


# -- ledger rows ---------------------------------------------------


def test_ledger_debit_records_a_row():
    # T3 re-scope (register 5775-5783): ledger.debit() + the pool
    # ledger are DELETED with the pools; the live record method is
    # record_fund_payment, defaulting to the family destination.
    ledger = HouseholdCashLedger()
    ledger.begin_day(3)
    ledger.record_fund_payment(
        day=3, town="test-town", kind="pension", amount=100.0,
        fund_before=1000.0, fund_after=900.0, payin=0.0)
    assert len(ledger.debit_rows) == 1
    row = ledger.debit_rows[0]
    assert row["day"] == 3
    assert row["town"] == "test-town"
    assert row["kind"] == "pension"
    assert row["amount"] == 100.0
    assert row["payer"] == "fund:pension:test-town"
    assert row["payee"] == "families:test-town"
    assert row["edge"] == EDGE_FUND_TO_FAMILY
    assert row["identity_gap"] == 0.0


def test_treasury_and_fund_rows_close():
    ledger = HouseholdCashLedger()
    ledger.record_treasury_debit(
        day=5, town="test-town", kind="pension", amount=40.0,
        gov_id="gov-c", gov_name="gov-gov-c",
        treasury_before=1000.0, treasury_after=960.0)
    ledger.record_fund_payment(
        day=5, town="test-town", kind="pension", amount=25.0,
        fund_before=100.0, fund_after=115.0, payin=40.0)
    assert len(ledger.debit_rows) == 2
    t_row, f_row = ledger.debit_rows
    assert t_row["edge"] == EDGE_TREASURY_TO_FUND
    assert t_row["payer"] == "treasury:gov-c"
    assert t_row["payee"] == "fund:pension:test-town"
    assert t_row["identity_gap"] == 0.0
    assert f_row["edge"] == EDGE_FUND_TO_FAMILY
    assert f_row["payer"] == "fund:pension:test-town"
    assert f_row["payee"] == "families:test-town"
    assert f_row["identity_gap"] == 0.0


def test_debit_row_round_trip():
    row = DebitRow(day=2, town="test-town", kind="welfare", amount=7.5,
                   payer="treasury:gov-t", payee="fund:welfare:test-town",
                   balance_before=10.0, balance_after=2.5,
                   source_counterpart="fund.payin", identity_gap=0.0,
                   edge=EDGE_TREASURY_TO_FUND)
    back = DebitRow.from_dict(row.to_dict())
    assert back == row


def test_ledger_state_keeps_rows():
    # T3 re-scope (register 5775-5783): ledger.debit() is DELETED
    # with the pools; state round-trip is exercised with the live
    # record_treasury_debit method instead.
    ledger = HouseholdCashLedger()
    ledger.begin_day(1)
    ledger.record_treasury_debit(
        day=1, town="test-town", kind="pension", amount=10.0,
        gov_id="gov-c", gov_name="gov-gov-c",
        treasury_before=1000.0, treasury_after=990.0)
    ledger.record_treasury_debit(
        day=1, town="test-town", kind="pension", amount=5.0,
        gov_id="gov-c", gov_name="gov-gov-c",
        treasury_before=990.0, treasury_after=985.0)
    restored = HouseholdCashLedger.from_state(ledger.to_state())
    assert restored.debit_rows == ledger.debit_rows
    assert restored.day == 1


# -- treasury debitor ----------------------------------------------


def test_treasury_debitor_resolves_named_governments():
    country = _FakeGov("gov-c", "country", [], 10000.0)
    state = _FakeGov("gov-s", "state", [], 5000.0)
    town = _FakeGov("gov-t", "town", ["Corshire"], 2000.0)
    govs = SimpleNamespace(
        governments={"gov-c": country, "gov-s": state, "gov-t": town})
    ledger = HouseholdCashLedger()
    ledger.begin_day(1)
    debitor = TreasuryDebitor(govs, ledger)
    assert debitor.debit(1, "pension", "Corshire", 100.0) == "gov-c"
    assert country.treasury == 9900.0
    assert debitor.debit(1, "unemployment", "Fenley", 50.0) == "gov-s"
    assert state.treasury == 4950.0
    assert debitor.debit(1, "welfare", "Corshire", 30.0) == "gov-t"
    assert town.treasury == 1970.0
    assert len(ledger.debit_rows) == 3
    # No town government for Fenley: no debit is invented.
    assert debitor.debit(1, "welfare", "Fenley", 20.0) is None
    assert debitor.unassigned_total == 20.0
    assert town.treasury == 1970.0
    assert state.treasury == 4950.0
    assert any(a["type"] == "treasury_unassigned"
               for a in ledger.anomalies)


# -- reader --------------------------------------------------------


def test_reader_rejects_mismatched_shadow():
    # T3 re-scope (register 5775-5783): ledger.debit() is DELETED
    # with the pools; the reader still reads debit_rows, so the
    # market row is appended directly as a DebitRow dict. The
    # reader leg under test (pool_to_market vs shadow) is unchanged.
    ledger = HouseholdCashLedger()
    ledger.begin_day(1)
    ledger.debit_rows.append(DebitRow(
        day=1, town="A", kind="market_spending", amount=40.0,
        payer="pool:A", payee="market:A",
        balance_before=40.0, balance_after=0.0,
        source_counterpart="pool.market", identity_gap=0.0,
        edge=EDGE_POOL_TO_MARKET).to_dict())
    market = _FakeMarket({"A": 50.0}, [])
    reader = CashDebitReader(ledger, market, _FakeNet(), None)
    reader.step(1)
    assert reader.maxima["pool_to_market_vs_shadow"] == 10.0
    assert reader.maxima["pool_to_market_vs_day_record"] == 40.0
    ok, _checks, gaps = reader.validate()
    assert ok is False
    assert gaps


def test_reader_accepts_matching_rows():
    # T3 re-scope (register 5775-5783): same as the mismatch test
    # above — ledger.debit() is DELETED; the market row is
    # appended directly as a DebitRow dict.
    ledger = HouseholdCashLedger()
    ledger.begin_day(1)
    ledger.debit_rows.append(DebitRow(
        day=1, town="A", kind="market_spending", amount=50.0,
        payer="pool:A", payee="market:A",
        balance_before=50.0, balance_after=0.0,
        source_counterpart="pool.market", identity_gap=0.0,
        edge=EDGE_POOL_TO_MARKET).to_dict())
    record = SimpleNamespace(day=1, good="food", town="A",
                             shadow_expenditure=50.0)
    market = _FakeMarket({"A": 50.0}, [record])
    reader = CashDebitReader(ledger, market, _FakeNet(), None)
    reader.step(1)
    assert reader.maxima["pool_to_market_vs_shadow"] == 0.0
    assert reader.maxima["pool_to_market_vs_day_record"] == 0.0
    ok, _checks, gaps = reader.validate()
    assert ok is True
    assert gaps == []


def test_wrapper_without_chain_reads_zero_days():
    wrapped = HouseholdCashWorld(base=_StubBase())
    wrapped.step()
    wrapped.step()
    assert wrapped.reader is not None
    assert wrapped.reader.totals()["days_read"] == 2
    assert wrapped.reader.totals()["rows"] == 0
    ok, _checks, _gaps = wrapped.validate()
    assert ok is True


# -- counterfactual (settling check 7) ------------------------------


def test_counterfactual_perturbed_payment_moves_treasury_debit():
    country = _FakeGov("gov-c", "country", [], 10000.0)
    govs = SimpleNamespace(governments={"gov-c": country})
    ledger = HouseholdCashLedger()
    ledger.begin_day(1)
    debitor = TreasuryDebitor(govs, ledger)
    debitor.debit(1, "pension", "Corshire", 100.0)
    assert country.treasury == 9900.0
    debitor.debit(1, "pension", "Corshire", 150.0)
    assert country.treasury == 9750.0
    rows = [r for r in ledger.debit_rows
            if r["edge"] == EDGE_TREASURY_TO_FUND]
    assert [r["amount"] for r in rows] == [100.0, 150.0]
    # The treasury delta between the two debits equals the
    # contribution delta exactly.
    assert rows[1]["balance_before"] - rows[1]["balance_after"] == 150.0


def test_counterfactual_duplicated_leg_breaks_identity():
    ledger = HouseholdCashLedger()
    ledger.begin_day(1)
    net = _FakeNet()
    net.pension_fund.contrib_by_town = {"A": 40.0}
    net.pension_fund.payments_by_town = {"A": 0.0}
    net.places = lambda: ["A"]
    ledger.record_treasury_debit(
        day=1, town="A", kind="pension", amount=40.0,
        gov_id="gov-c", gov_name="gov-gov-c",
        treasury_before=1000.0, treasury_after=960.0)
    ledger.record_treasury_debit(
        day=1, town="A", kind="pension", amount=40.0,
        gov_id="gov-c", gov_name="gov-gov-c",
        treasury_before=960.0, treasury_after=920.0)
    reader = CashDebitReader(ledger, _FakeMarket({}, []), net, None)
    reader.step(1)
    # Each copy alone equals the pay-in; the SUMMED rows are
    # twice the pay-in, so the aggregate check must fail.
    assert reader.maxima["treasury_vs_payin"] == 40.0
    ok, _checks, gaps = reader.validate()
    assert ok is False
    assert gaps

def test_unbacked_payin_is_anomaly_not_gap():
    # Regression: test_live_wage_trace_all_four_kinds failed
    # in the first full suite because the reader made
    # validate() False on settlement welfare, which has no
    # town treasury by construction. The pay-in is recorded
    # as an anomaly and in the payin_unbacked total; it must
    # not fail the world's validate().
    ledger = HouseholdCashLedger()
    ledger.begin_day(1)
    net = _FakeNet()
    fund = _FakeFund()
    fund.allocations_total = 25.0
    net.welfare_funds = {"S": fund}
    net.places = lambda: ["S"]
    reader = CashDebitReader(ledger, _FakeMarket({}, []), net, None)
    reader.step(1)
    assert reader.totals()["payin_unbacked"] == 25.0
    assert reader.totals()["payin_unbacked_rows"] == 1
    assert reader.totals()["anomalies"] == 1
    assert reader.totals()["gaps"] == 0
    ok, _checks, gaps = reader.validate()
    assert ok is True
    assert gaps == []


# -- 150-day wrapped run -------------------------------------------


def test_wrapper_totals_publishes_debit_rows(f3_150):
    totals = f3_150.totals()
    assert totals["debit_rows"] > 0
    assert totals["reader"] is not None
    assert totals["reader"]["days_read"] == FIXTURE_DAYS
    assert totals["reader"]["rows"] == totals["debit_rows"]
    edges = totals["debit_total_by_edge"]
    assert edges.get(EDGE_TREASURY_TO_FUND, 0.0) > 0.0
    assert edges.get(EDGE_FUND_TO_FAMILY, 0.0) > 0.0
    assert edges.get(EDGE_FUND_TO_TREASURY, 0.0) > 0.0
    assert "treasuries" in totals
    assert len(totals["treasuries"]) > 0


def test_market_spending_debit_deleted_after_p3(f3_150):
    # P3' re-scope (family-cash re-rule Q2, 2026-11-28): the ruled
    # P3' deletion removed the unconditional market debit, so the
    # live 150-day run carries ZERO pool_to_market rows. T3
    # re-scope (register 5775-5783): the old fund-to-pool amount
    # is gone with the pools; the live run's fund edges are
    # fund_to_family + fund_to_treasury. The old >0 asserts are
    # void; the deletion itself is the assertion now.
    # The maxima / day-record legs below still hold (both 0.0 /
    # empty on the live run).
    totals = f3_150.totals()
    reader = totals["reader"]
    assert reader["amount_by_edge"].get(EDGE_POOL_TO_MARKET, 0.0) == 0.0
    assert reader["rows_by_edge"].get(EDGE_POOL_TO_MARKET, 0) == 0
    # Contract leg (b1) is VOID with the debit deleted: no debit
    # exists to equal the shadow diff.
    assert reader["maxima"]["pool_to_market_vs_shadow"] <= TOL
    # Cross-check: debit equals the day-record shadow, except on
    # distributor closure days, where a closure sale adds shadow
    # after the record is written (market.py:1972-1988).
    divergent = set(reader["day_record_divergent_days"])
    closure_days = set()
    for ev in getattr(f3_150._market, "events", []):
        if "closes" in ev and ev.startswith("Day "):
            try:
                closure_days.add(int(ev.split(":")[0].split()[1]))
            except (ValueError, IndexError):
                pass
    assert divergent <= closure_days


def test_fund_payin_equals_treasury_debit(f3_150):
    totals = f3_150.totals()
    reader = totals["reader"]
    assert reader["maxima"]["treasury_vs_payin"] <= TOL
    assert reader["maxima"]["row_identity"] <= TOL
    kinds = reader["amount_by_kind"]
    assert kinds.get("pension", 0.0) > 0.0
    assert kinds.get("unemployment", 0.0) > 0.0
    assert kinds.get("welfare", 0.0) > 0.0
    # Unbacked pay-ins (settlement welfare, no town treasury)
    # must equal exactly what the debitor recorded as unassigned
    # (within float summation order, 1e-6).
    debitor = f3_150._treasury_debitor
    assert abs(reader["payin_unbacked"]
               - debitor.unassigned_total) <= TOL


def test_fund_payment_matches_pool_inflow(f3_150):
    # T3 re-scope (register 5775-5783): fund_vs_pool is DELETED
    # with the pools; the live maxima are fund_vs_family and
    # fund_vs_treasury, and the live edges are fund_to_family and
    # fund_to_treasury. Test name kept (stable id).
    totals = f3_150.totals()
    reader = totals["reader"]
    assert reader["maxima"]["fund_vs_family"] <= TOL
    assert reader["maxima"]["fund_vs_treasury"] <= TOL
    assert reader["maxima"]["fund_identity"] <= TOL
    assert reader["amount_by_edge"].get(EDGE_FUND_TO_FAMILY, 0.0) > 0.0
    assert reader["amount_by_edge"].get(EDGE_FUND_TO_TREASURY, 0.0) > 0.0


def test_wrapper_validate_folds_reader(f3_150):
    ok, checks, gaps = f3_150.validate()
    reader_ok, _c, _g = f3_150.reader.validate()
    assert ok == reader_ok
    if reader_ok:
        assert any("cash debit reader" in c for c in checks)
    else:
        assert gaps


def test_checkpoint_round_trip_keeps_rows(f3_150):
    blob = pickle.dumps(f3_150)
    restored = pickle.loads(blob)
    assert restored.ledger.debit_rows == f3_150.ledger.debit_rows
    assert restored.reader.totals() == f3_150.reader.totals()
    assert restored.ledger.to_state() == f3_150.ledger.to_state()

"""Unit tests for the distribution market lane.

The market trigger record names the triggering system
("market") and the market totals observed at attach; it is
read-only attribution, never allocation. Fake-company harness
mirrors tests/test_modules.py: no full world, the ModuleBook
drives stubs with the same attribute contract the live step
uses. Live 360-day firing is measured by
runners/run_dist_market.py, not here.
"""
from dataclasses import dataclass, field as dc_field

import pytest

from world_sim.market import MarketDayRecord
from world_sim.modules import (
    MODULE_INVESTMENT,
    MODULE_KINDS,
    MODULE_NEED_DAYS,
    NICHE_MIN_UNFILLED_SHARE,
    MarketTriggerRecord,
    ModuleBook,
    _market_day_snapshot,
    eligible_kinds_for_sector,
)

TOWNS = ("Corshire", "Fenley", "Wenland")


@dataclass
class FakeCompany:
    entity_id: str
    name: str
    town: str
    kind: str
    sector: str
    cash: float
    status: str = "operating"
    module_ids: list = dc_field(default_factory=list)
    distress_days: int = 0


class FakeMarket:
    def __init__(self, shares, qtys, enabled=True, day_records=None):
        self.unfilled_share_today = dict(shares)
        self.unfilled_qty_today = dict(qtys)
        self.market_enabled = enabled
        self.day_records = list(day_records) if day_records is not None else []

    def _towns(self):
        return list(TOWNS)


class FakeCompanies:
    def __init__(self, comps):
        self.companies = {c.entity_id: c for c in comps}
        # Live step reads companies_world.registry.companies.
        self.registry = self
        self.wage_traces = []

    def _record_wage_trace(self, *args, **kw):
        self.wage_traces.append((args, kw))


def _shares(value, kinds=MODULE_KINDS, towns=TOWNS):
    return {(t, k): value for t in towns for k in kinds}


def _qtys(value, kinds=MODULE_KINDS, towns=TOWNS):
    return {(t, k): value for t in towns for k in kinds}


def _drive(book, cw, market, days):
    for day in range(1, days + 1):
        book.step(day, cw, market)


def _trigger_book():
    book = ModuleBook(seed=20261024)
    comp = FakeCompany("c1", "C1", "Corshire", "construction",
                       "Timber", 1000.0)
    cw = FakeCompanies([comp])
    pref = book._ensure_preference("c1")
    pref.impulse = 0.0
    pref.growth_weight = 1.0
    pref.horizon_days = 90
    market = FakeMarket(_shares(1.0), _qtys(100.0))
    for day in range(1, 10):
        book.step(day, cw, market)
        assert book.attaches_total == 0
    book.step(10, cw, market)
    assert book.attaches_total == 1
    assert len(book.triggers) == 1
    return book, comp, cw, market


def test_trigger_recorded_on_live_market_attach():
    book, comp, _cw, _market = _trigger_book()
    trig = next(iter(book.triggers.values()))
    assert isinstance(trig, MarketTriggerRecord)
    assert trig.trigger_system == "market"
    assert trig.company_id == "c1"  # holder: the attaching Company
    assert trig.town == "Corshire"
    assert trig.kind == "furniture"
    assert trig.sector == "Timber"
    assert trig.day == 10
    assert trig.investment_paid == pytest.approx(630.0)
    assert trig.cash_before == pytest.approx(1000.0)
    assert trig.cash_after == pytest.approx(370.0)
    assert trig.unfilled_share == pytest.approx(1.0)
    assert trig.perceived_share == pytest.approx(1.0)
    assert trig.unfilled_qty == pytest.approx(100.0)
    assert trig.need_days_real == 10
    assert trig.perceived_streak == pytest.approx(10.0)
    # Fake market carries no day records: snapshot is Nones/zeros.
    assert trig.clearing_price is None
    assert trig.ask_mean is None
    assert trig.dist_buys_day == 0.0
    assert trig.dist_sales_day == 0.0
    # Trigger names its module; module names the same holder.
    mod = book.modules[trig.module_id]
    assert mod.company_id == trig.company_id
    assert mod.investment_paid == trig.investment_paid


def test_trigger_snapshot_reads_market_day_record():
    rec = MarketDayRecord(
        day=10, town="Corshire", good="furniture",
        clearing_price=15.0, ask_mean=14.0,
        flow_to_distributor=3.0, flow_to_distributor_contract=1.0,
        sold_from_stock=2.0)
    assert _market_day_snapshot(
        FakeMarket(_shares(1.0), _qtys(100.0), day_records=[rec]),
        "Corshire", "furniture", 10) == (15.0, 14.0, 4.0, 2.0)
    assert _market_day_snapshot(
        FakeMarket(_shares(1.0), _qtys(100.0), day_records=[rec]),
        "Corshire", "furniture", 9) == (None, None, 0.0, 0.0)
    assert _market_day_snapshot(
        FakeMarket(_shares(1.0), _qtys(100.0), day_records=[rec]),
        "Fenley", "furniture", 10) == (None, None, 0.0, 0.0)

    book = ModuleBook(seed=20261024)
    comp = FakeCompany("c1", "C1", "Corshire", "construction",
                       "Timber", 1000.0)
    cw = FakeCompanies([comp])
    pref = book._ensure_preference("c1")
    pref.impulse = 0.0
    pref.growth_weight = 1.0
    pref.horizon_days = 90
    market = FakeMarket(_shares(1.0), _qtys(100.0), day_records=[rec])
    _drive(book, cw, market, 10)
    trig = next(iter(book.triggers.values()))
    assert trig.clearing_price == pytest.approx(15.0)
    assert trig.ask_mean == pytest.approx(14.0)
    assert trig.dist_buys_day == pytest.approx(4.0)
    assert trig.dist_sales_day == pytest.approx(2.0)


def test_no_trigger_without_demand_signal():
    # Falsifier 1: zero unfilled share for 40 days, no attach.
    book = ModuleBook(seed=20261024)
    comp = FakeCompany("c1", "C1", "Corshire", "construction",
                       "Timber", 10000.0)
    cw = FakeCompanies([comp])
    pref = book._ensure_preference("c1")
    pref.impulse = 0.0
    pref.growth_weight = 1.0
    pref.horizon_days = 90
    market = FakeMarket(_shares(0.0), _qtys(0.0))
    _drive(book, cw, market, 40)
    assert book.attaches_total == 0
    assert len(book.triggers) == 0
    assert comp.cash == pytest.approx(10000.0)
    # Share below the 0.05 threshold also fires nothing.
    book = ModuleBook(seed=20261024)
    comp = FakeCompany("c1", "C1", "Corshire", "construction",
                       "Timber", 10000.0)
    cw = FakeCompanies([comp])
    pref = book._ensure_preference("c1")
    pref.impulse = 0.0
    pref.growth_weight = 1.0
    pref.horizon_days = 90
    market = FakeMarket(_shares(0.04), _qtys(100.0))
    _drive(book, cw, market, 40)
    assert book.attaches_total == 0
    assert len(book.triggers) == 0


def test_no_trigger_for_incompatible_kind():
    # Falsifier 2: an Energy firm may attach fuel only, even
    # when every kind shows full unfilled demand.
    assert eligible_kinds_for_sector("Energy") == ("fuel",)
    book = ModuleBook(seed=20261024)
    comp = FakeCompany("c1", "C1", "Corshire", "power",
                       "Energy", 10000.0)
    cw = FakeCompanies([comp])
    pref = book._ensure_preference("c1")
    pref.impulse = 0.0
    pref.growth_weight = 1.0
    pref.horizon_days = 90
    market = FakeMarket(_shares(1.0), _qtys(100.0))
    _drive(book, cw, market, 30)
    assert book.attaches_total == 1
    trig = next(iter(book.triggers.values()))
    assert trig.kind == "fuel"
    assert trig.kind in eligible_kinds_for_sector(trig.sector)
    for t in book.triggers.values():
        assert t.kind in eligible_kinds_for_sector(t.sector)


def test_food_never_triggers():
    # Falsifier 5: food is not a module kind; full food demand
    # attaches nothing and records no trigger.
    assert "food" not in MODULE_KINDS
    book = ModuleBook(seed=20261024)
    comp = FakeCompany("c1", "C1", "Corshire", "construction",
                       "Timber", 10000.0)
    cw = FakeCompanies([comp])
    pref = book._ensure_preference("c1")
    pref.impulse = 0.0
    pref.growth_weight = 1.0
    pref.horizon_days = 90
    shares = _shares(1.0)
    shares[("Corshire", "food")] = 1.0
    shares[("Fenley", "food")] = 1.0
    shares[("Wenland", "food")] = 1.0
    qtys = _qtys(100.0)
    qtys[("Corshire", "food")] = 100.0
    market = FakeMarket(shares, qtys)
    _drive(book, cw, market, 30)
    assert all(m.kind != "food" for m in book.modules.values())
    assert all(t.kind != "food" for t in book.triggers.values())
    ok, _checks, gaps = book.validate()
    assert ok and gaps == []


def test_no_trigger_on_disabled_layer_or_no_market():
    # Falsifier 6: a disabled market fires no trigger even when
    # its stale shares show full demand; no market, no trigger.
    book = ModuleBook(seed=20261024)
    comp = FakeCompany("c1", "C1", "Corshire", "construction",
                       "Timber", 10000.0)
    cw = FakeCompanies([comp])
    pref = book._ensure_preference("c1")
    pref.impulse = 0.0
    pref.growth_weight = 1.0
    pref.horizon_days = 90
    market = FakeMarket(_shares(1.0), _qtys(100.0), enabled=False)
    _drive(book, cw, market, 40)
    assert book.attaches_total == 0
    assert len(book.triggers) == 0

    book = ModuleBook(seed=20261024)
    comp = FakeCompany("c1", "C1", "Corshire", "construction",
                       "Timber", 10000.0)
    cw = FakeCompanies([comp])
    for day in range(1, 41):
        book.step(day, cw, None)
    assert book.attaches_total == 0
    assert len(book.triggers) == 0


def test_cash_identity_and_holder_sums():
    book, comp, _cw, _market = _trigger_book()
    for trig in book.triggers.values():
        assert abs(trig.cash_before - trig.cash_after
                   - trig.investment_paid) <= 1e-6
        assert trig.investment_paid >= MODULE_INVESTMENT
    trig_sum = sum(t.investment_paid for t in book.triggers.values())
    mod_sum = sum(m.investment_paid for m in book.modules.values())
    assert trig_sum == pytest.approx(book.investment_total)
    assert mod_sum == pytest.approx(book.investment_total)
    assert book.trigger_investment_total == pytest.approx(
        book.investment_total)
    totals = book.totals()
    assert totals["mod_market_triggers_total"] == 1.0
    assert totals["mod_market_trigger_investment_total"] == pytest.approx(
        630.0)
    assert totals["mod_market_trigger_first_day"] == 10.0
    assert totals["mod_market_trigger_last_day"] == 10.0
    assert totals["mod_market_trigger_clearing_seen"] == 0.0
    ok, _checks, gaps = book.validate()
    assert ok and gaps == []


def test_trigger_validate_catches_breach():
    book, _comp, _cw, _market = _trigger_book()
    trig = next(iter(book.triggers.values()))
    trig.cash_after = trig.cash_before  # investment vanished
    ok, _checks, gaps = book.validate()
    assert not ok
    assert any("cash identity" in g for g in gaps)
    trig.cash_after = trig.cash_before - trig.investment_paid
    trig.kind = "food"
    ok, _checks, gaps = book.validate()
    assert not ok
    assert any("kind is food" in g for g in gaps)

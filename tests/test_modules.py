"""Unit tests for the module lane (M1/M2/M4).

Fake-company harness: no full world, the ModuleBook drives
stubs with the same attribute contract the live step uses.
"""
from dataclasses import dataclass, field as dc_field, fields as dc_fields

import pytest

from world_sim.acquisitions import ACQ_PERIOD_DAYS, HORIZON_DAYS
from world_sim.companies import Company
from world_sim.market import (
    BASE_HANDLING,
    DISTRIBUTOR_SEED,
    NICHE_MIN_UNFILLED_SHARE,
    NICHE_MIN_UNMET_DAYS,
)
from world_sim.modules import (
    DISTRIBUTOR_SEED as MOD_DISTRIBUTOR_SEED,
    MODULE_COOLDOWN_DAYS,
    MODULE_HORIZON_MAX,
    MODULE_INVESTMENT,
    MODULE_KINDS,
    MODULE_NEED_DAYS,
    MODULE_REMOVAL_FRACTION,
    MODULE_STAFF,
    NICHE_MIN_UNFILLED_SHARE as MOD_NICHE_MIN_UNFILLED_SHARE,
    NICHE_MIN_UNMET_DAYS as MOD_NICHE_MIN_UNMET_DAYS,
    WAGE_PER_DAY,
    ModuleBook,
    eligible_kinds_for_sector,
    module_daily_profit,
    module_input_cost,
    module_investment,
    sector_good,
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
    def __init__(self, shares, qtys):
        self.unfilled_share_today = dict(shares)
        self.unfilled_qty_today = dict(qtys)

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


def test_constants_mirror_sources():
    assert MODULE_INVESTMENT == MOD_DISTRIBUTOR_SEED == DISTRIBUTOR_SEED == 500.0
    assert MOD_NICHE_MIN_UNFILLED_SHARE == NICHE_MIN_UNFILLED_SHARE == 0.05
    assert MODULE_NEED_DAYS == MOD_NICHE_MIN_UNMET_DAYS == NICHE_MIN_UNMET_DAYS == 10
    assert MODULE_COOLDOWN_DAYS == ACQ_PERIOD_DAYS == 30
    assert MODULE_HORIZON_MAX == HORIZON_DAYS == 90
    assert MODULE_REMOVAL_FRACTION == 0.10
    assert WAGE_PER_DAY == 2.0
    assert BASE_HANDLING == 0.50


def test_company_keeps_33_fields_plus_module_ids():
    names = [f.name for f in dc_fields(Company)]
    assert len(names) == 34
    assert "module_ids" in names
    assert len(set(names) - {"module_ids"}) == 33


def test_eligible_kinds_follow_transform_table():
    assert eligible_kinds_for_sector("Timber") == (
        "furniture", "housing_material", "lumber")
    assert eligible_kinds_for_sector("Metal") == (
        "housing_material", "metal", "tools")
    assert eligible_kinds_for_sector("Tools") == ("metal", "tools")
    assert eligible_kinds_for_sector("Energy") == ("fuel",)
    assert eligible_kinds_for_sector("Health") == ("medicine",)
    assert eligible_kinds_for_sector("general_goods") == ()
    assert eligible_kinds_for_sector("lantern") == ()
    for sector in ("Timber", "Metal", "Tools", "Energy", "Health",
                   "Textiles", "Furniture", "Construction"):
        assert "food" not in eligible_kinds_for_sector(sector)
    assert sector_good("Timber") == "lumber"
    assert sector_good("general_goods") is None


def test_attach_needs_full_investment_and_ten_day_streak():
    book = ModuleBook(seed=20261024)
    comp = FakeCompany("c1", "C1", "Corshire", "construction",
                       "Timber", 499.0)
    cw = FakeCompanies([comp])
    market = FakeMarket(_shares(1.0), _qtys(100.0))
    _drive(book, cw, market, 40)
    assert book.attaches_total == 0
    assert comp.cash == 499.0
    assert comp.module_ids == []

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
    assert len(comp.module_ids) == 1
    mod = book.modules[comp.module_ids[0]]
    assert mod.investment_paid == 630.0
    assert mod.investment_expected == 630.0
    assert mod.need_days_real_at_attach == 10
    assert mod.perceived_streak_at_attach == 10.0
    # Kind never mutates on attach.
    assert comp.kind == "construction"


def test_input_costs_and_daily_profit():
    assert module_input_cost("furniture") == pytest.approx(7.0)
    assert module_input_cost("tools") == pytest.approx(8.0)
    assert module_input_cost("housing_material") == pytest.approx(11.0)
    assert module_input_cost("metal") == pytest.approx(3.0)
    assert module_input_cost("lumber") == pytest.approx(1.0)
    assert module_input_cost("fuel") == pytest.approx(1.0)
    assert module_input_cost("medicine") == pytest.approx(3.0)
    assert module_input_cost("cloth") == pytest.approx(2.0)
    assert module_daily_profit("furniture") == pytest.approx(7.0)
    assert module_daily_profit("tools") == pytest.approx(15.0)
    assert module_daily_profit("housing_material") == pytest.approx(3.0)
    assert module_daily_profit("metal") == pytest.approx(3.0)
    assert module_daily_profit("lumber") == pytest.approx(4.0)
    assert module_daily_profit("fuel") == pytest.approx(2.0)
    assert module_daily_profit("medicine") == pytest.approx(13.0)
    assert module_daily_profit("cloth") == pytest.approx(10.0)
    # Investment: horizon x daily profit, floored at $500.
    assert module_investment("furniture", 90) == pytest.approx(630.0)
    assert module_investment("tools", 90) == pytest.approx(1350.0)
    assert module_investment("fuel", 30) == pytest.approx(500.0)
    assert module_investment("tools", 30) == pytest.approx(500.0)
    assert module_investment("medicine", 60) == pytest.approx(780.0)


def test_one_module_per_firm():
    book = ModuleBook(seed=20261024)
    comp = FakeCompany("c1", "C1", "Corshire", "construction",
                       "Timber", 10000.0)
    cw = FakeCompanies([comp])
    pref = book._ensure_preference("c1")
    pref.impulse = 0.0
    pref.growth_weight = 1.0
    pref.horizon_days = 90
    market = FakeMarket(_shares(1.0), _qtys(100.0))
    _drive(book, cw, market, 60)
    assert book.attaches_total == 1
    assert len(comp.module_ids) == 1


def test_impulse_scales_timing_and_never_bypasses_gate():
    # Impulse 1.0 with cash below the investment: zero attach.
    book = ModuleBook(seed=20261024)
    comp = FakeCompany("c1", "C1", "Corshire", "construction",
                       "Timber", 499.0)
    cw = FakeCompanies([comp])
    pref = book._ensure_preference("c1")
    pref.impulse = 1.0
    market = FakeMarket(_shares(1.0), _qtys(100.0))
    _drive(book, cw, market, 40)
    assert book.attaches_total == 0

    # Impulse 1.0 with cash: streak accrues 2/day, attach day 5.
    book = ModuleBook(seed=20261024)
    comp = FakeCompany("c1", "C1", "Corshire", "construction",
                       "Timber", 1000.0)
    cw = FakeCompanies([comp])
    pref = book._ensure_preference("c1")
    pref.impulse = 1.0
    pref.growth_weight = 1.0
    pref.horizon_days = 90
    market = FakeMarket(_shares(1.0), _qtys(100.0))
    for day in range(1, 5):
        book.step(day, cw, market)
        assert book.attaches_total == 0
    book.step(5, cw, market)
    assert book.attaches_total == 1
    mod = book.modules[comp.module_ids[0]]
    assert mod.need_days_real_at_attach == 5
    assert mod.perceived_streak_at_attach == 10.0


def test_cooldown_one_attach_per_30_days_per_firm():
    book = ModuleBook(seed=20261024)
    comp = FakeCompany("c1", "C1", "Corshire", "construction",
                       "Timber", 5000.0)
    cw = FakeCompanies([comp])
    pref = book._ensure_preference("c1")
    pref.impulse = 0.0
    pref.growth_weight = 1.0
    pref.horizon_days = 90
    market = FakeMarket(_shares(1.0), _qtys(100.0))
    _drive(book, cw, market, 10)
    assert book.attaches_total == 1
    # Need vanishes: the furniture module drops on day 20.
    market.unfilled_share_today = _shares(0.0)
    market.unfilled_qty_today = _qtys(0.0)
    for day in range(11, 20):
        book.step(day, cw, market)
        assert book.drops_total == 0
    book.step(20, cw, market)
    assert book.drops_total == 1
    # Need returns, but the 30-day cooldown blocks re-attach until day 40.
    market.unfilled_share_today = _shares(1.0)
    market.unfilled_qty_today = _qtys(100.0)
    for day in range(21, 40):
        book.step(day, cw, market)
        assert book.attaches_total == 1
    book.step(40, cw, market)
    assert book.attaches_total == 2
    assert len(book.modules) == 2
    kinds = [book.modules[mid].kind for mid in comp.module_ids]
    assert kinds == ["furniture"]


def test_drop_forfeits_investment_and_pays_removal():
    book = ModuleBook(seed=20261024)
    comp = FakeCompany("c1", "C1", "Corshire", "construction",
                       "Timber", 1000.0)
    cw = FakeCompanies([comp])
    pref = book._ensure_preference("c1")
    pref.impulse = 0.0
    pref.growth_weight = 1.0
    pref.horizon_days = 90
    market = FakeMarket(_shares(1.0), _qtys(100.0))
    _drive(book, cw, market, 10)
    assert book.attaches_total == 1
    # Need and demand vanish: zero share, zero leftover qty.
    market.unfilled_share_today = _shares(0.0)
    market.unfilled_qty_today = _qtys(0.0)
    for day in range(11, 20):
        book.step(day, cw, market)
        assert book.drops_total == 0
    book.step(20, cw, market)
    assert book.drops_total == 1
    mod = book.modules[comp.module_ids[0]] if comp.module_ids else \
        list(book.modules.values())[0]
    assert mod.status == "closed"
    assert mod.close_reason == "unprofitable"
    assert mod.removal_paid == 63.0
    # Stock spoiled: 1 unit/day days 11-20, none sold.
    assert mod.spoiled_total == 10.0
    # Input costs: 11 days x $7 (furniture consumes 1 lumber).
    assert mod.input_cost_total == pytest.approx(77.0)
    # Cash: 1000 - 630 attach + 16 revenue day 10 - 77 inputs
    # - 22 wages (days 10-20) - 63 removal.
    assert comp.cash == pytest.approx(224.0)
    assert comp.module_ids == []


def test_drop_blocked_when_cash_below_removal():
    book = ModuleBook(seed=20261024)
    comp = FakeCompany("c1", "C1", "Corshire", "construction",
                       "Timber", 1000.0)
    cw = FakeCompanies([comp])
    pref = book._ensure_preference("c1")
    pref.impulse = 0.0
    pref.growth_weight = 1.0
    pref.horizon_days = 90
    market = FakeMarket(_shares(1.0), _qtys(100.0))
    _drive(book, cw, market, 10)
    assert book.attaches_total == 1
    market.unfilled_share_today = _shares(0.0)
    market.unfilled_qty_today = _qtys(0.0)
    comp.cash = 10.0
    for day in range(11, 26):
        book.step(day, cw, market)
    assert book.drops_total == 0
    assert book.drops_blocked_total >= 1
    assert book.modules[comp.module_ids[0]].status == "operating"
    comp.cash = 1000.0
    book.step(26, cw, market)
    assert book.drops_total == 1


def test_sellable_stock_validate_and_totals():
    book = ModuleBook(seed=20261024)
    comp = FakeCompany("c1", "C1", "Corshire", "construction",
                       "Timber", 1000.0)
    cw = FakeCompanies([comp])
    pref = book._ensure_preference("c1")
    pref.impulse = 0.0
    pref.growth_weight = 1.0
    pref.horizon_days = 90
    market = FakeMarket(_shares(1.0), _qtys(0.0))
    _drive(book, cw, market, 11)
    assert book.attaches_total == 1
    # Two days of production, no sales: stock 2.0.
    assert book.sellable_stock() == {("Corshire", "furniture"): 2.0}
    ok, _checks, gaps = book.validate()
    assert ok and gaps == []
    totals = book.totals()
    assert totals["mod_modules_attached"] == 1.0
    assert totals["mod_modules_operating"] == 1.0
    assert totals["mod_produced_total"] == 2.0
    assert totals["mod_sold_total"] == 0.0
    assert totals["mod_input_cost_total"] == 14.0
    assert all(k.startswith("mod_") for k in totals)


def test_preferences_bounded_and_deterministic():
    def run_once():
        book = ModuleBook(seed=20261024)
        comps = [
            FakeCompany(f"c{i}", f"C{i}", "Corshire", "construction",
                        s, 10000.0)
            for i, s in enumerate(
                ["Timber", "Metal", "Tools", "Energy", "Health",
                 "general_goods", "Timber", "Metal"])]
        cw = FakeCompanies(comps)
        market = FakeMarket(_shares(1.0), _qtys(100.0))
        _drive(book, cw, market, 30)
        return book

    b1 = run_once()
    b2 = run_once()
    for pref in b1.preferences.values():
        assert 0.0 <= pref.impulse <= 1.0
        assert 30 <= pref.horizon_days <= 90
        assert 0.0 <= pref.growth_weight <= 1.0
    assert {k: (v.impulse, v.horizon_days, v.growth_weight)
            for k, v in b1.preferences.items()} == \
           {k: (v.impulse, v.horizon_days, v.growth_weight)
            for k, v in b2.preferences.items()}
    assert [(m.attached_day, m.kind) for m in b1.modules.values()] == \
           [(m.attached_day, m.kind) for m in b2.modules.values()]
    assert b1.attaches_total == b2.attaches_total
    assert b1.attaches_total >= 1

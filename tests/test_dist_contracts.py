"""Unit tests for the distribution contracts lane.

The contract trigger record names the triggering system
("contract") and the live contract observed at attach; it is
read-only attribution, never allocation. Fake-company harness
mirrors tests/test_dist_market.py: no full world, the ModuleBook
drives stubs with the same attribute contract the live step
uses. Live 360-day firing is measured by
runners/run_dist_contracts.py, not here.
"""
from dataclasses import dataclass, field as dc_field

import pytest

from world_sim.modules import (
    MODULE_INVESTMENT,
    MODULE_KINDS,
    MODULE_NEED_DAYS,
    NICHE_MIN_UNFILLED_SHARE,
    ContractTriggerRecord,
    MarketTriggerRecord,
    ModuleBook,
    _live_contract_for,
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


@dataclass
class FakeContract:
    contract_id: str
    buyer_id: str
    seller_id: str
    town: str
    good: str
    start_day: int
    end_day: int
    status: str = "live"  # live | expired | terminated | declined
    formation_price: float = 11.0
    formation_volume: float = 50.0


class FakeMarket:
    def __init__(self, shares, qtys, enabled=True, day_records=None,
                 contracts=None):
        self.unfilled_share_today = dict(shares)
        self.unfilled_qty_today = dict(qtys)
        self.market_enabled = enabled
        self.day_records = list(day_records) if day_records is not None else []
        self.contracts = dict(contracts) if contracts is not None else {}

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


def _live_furniture_contract():
    return FakeContract(
        "contract_0001", "c1", "c2", "Corshire", "furniture", 1, 60)


def _trigger_book(contract=None):
    book = ModuleBook(seed=20261024)
    comp = FakeCompany("c1", "C1", "Corshire", "construction",
                       "Timber", 1000.0)
    cw = FakeCompanies([comp])
    pref = book._ensure_preference("c1")
    pref.impulse = 0.0
    pref.growth_weight = 1.0
    pref.horizon_days = 90
    contracts = {"contract_0001": contract} if contract is not None else {}
    market = FakeMarket(_shares(1.0), _qtys(100.0), contracts=contracts)
    for day in range(1, 10):
        book.step(day, cw, market)
        assert book.attaches_total == 0
    book.step(10, cw, market)
    assert book.attaches_total == 1
    assert len(book.contract_triggers) + len(book.triggers) == 1
    return book, comp, cw, market


def test_contract_trigger_recorded_on_live_contract_attach():
    book, comp, _cw, _market = _trigger_book(_live_furniture_contract())
    assert len(book.contract_triggers) == 1
    assert len(book.triggers) == 0  # no MarketTriggerRecord inflated
    trig = next(iter(book.contract_triggers.values()))
    assert isinstance(trig, ContractTriggerRecord)
    assert trig.trigger_system == "contract"
    assert trig.company_id == "c1"  # holder: the attaching Company
    assert trig.town == "Corshire"
    assert trig.kind == "furniture"
    assert trig.sector == "Timber"
    assert trig.day == 10
    assert trig.contract_id == "contract_0001"
    assert trig.contract_role == "buyer"
    assert trig.contract_start_day == 1
    assert trig.contract_end_day == 60
    assert trig.formation_price == pytest.approx(11.0)
    assert trig.formation_volume == pytest.approx(50.0)
    assert trig.investment_paid == pytest.approx(630.0)
    assert trig.cash_before == pytest.approx(1000.0)
    assert trig.cash_after == pytest.approx(370.0)
    assert trig.unfilled_share == pytest.approx(1.0)
    assert trig.perceived_share == pytest.approx(1.0)
    assert trig.unfilled_qty == pytest.approx(100.0)
    assert trig.need_days_real == 10
    assert trig.perceived_streak == pytest.approx(10.0)
    # Trigger names its module; module names the same holder.
    mod = book.modules[trig.module_id]
    assert mod.company_id == trig.company_id
    assert mod.investment_paid == trig.investment_paid


def test_seller_role_trigger():
    contract = FakeContract(
        "contract_0002", "c2", "c1", "Corshire", "furniture", 1, 60)
    book, _comp, _cw, _market = _trigger_book(contract)
    trig = next(iter(book.contract_triggers.values()))
    assert trig.contract_role == "seller"
    assert trig.contract_id == "contract_0002"


def test_contract_for_other_kind_town_or_expired_is_market_trigger():
    # Contract for another kind: the attach is a market trigger.
    contract = FakeContract(
        "contract_0003", "c1", "c2", "Corshire", "lumber", 1, 60)
    book, _comp, _cw, _market = _trigger_book(contract)
    assert len(book.contract_triggers) == 0
    assert len(book.triggers) == 1
    assert next(iter(book.triggers.values())).trigger_system == "market"
    # Contract for another town: also a market trigger.
    contract = FakeContract(
        "contract_0004", "c1", "c2", "Fenley", "furniture", 1, 60)
    book, _comp, _cw, _market = _trigger_book(contract)
    assert len(book.contract_triggers) == 0
    assert len(book.triggers) == 1
    # Expired contract (term ended day 5): also a market trigger.
    contract = FakeContract(
        "contract_0005", "c1", "c2", "Corshire", "furniture", 1, 5)
    book, _comp, _cw, _market = _trigger_book(contract)
    assert len(book.contract_triggers) == 0
    assert len(book.triggers) == 1


def test_no_contract_trigger_for_non_company_actor():
    # Falsifier 4: a contract whose buyer is "household" names no
    # company party, so it can never trigger for the firm; a
    # contract between two other companies cannot trigger either.
    market = FakeMarket(_shares(1.0), _qtys(100.0), contracts={
        "contract_0006": FakeContract(
            "contract_0006", "household", "c2", "Corshire",
            "furniture", 1, 60),
        "contract_0007": FakeContract(
            "contract_0007", "c2", "c3", "Corshire", "furniture", 1, 60),
    })
    assert _live_contract_for(market, "c1", "Corshire", "furniture", 10) is None
    # Drive the step with only the household contract present: the
    # attach is a market trigger, never a contract trigger.
    book = ModuleBook(seed=20261024)
    comp = FakeCompany("c1", "C1", "Corshire", "construction",
                       "Timber", 1000.0)
    cw = FakeCompanies([comp])
    pref = book._ensure_preference("c1")
    pref.impulse = 0.0
    pref.growth_weight = 1.0
    pref.horizon_days = 90
    market = FakeMarket(_shares(1.0), _qtys(100.0), contracts={
        "contract_0006": FakeContract(
            "contract_0006", "household", "c2", "Corshire",
            "furniture", 1, 60)})
    _drive(book, cw, market, 10)
    assert book.attaches_total == 1
    assert len(book.contract_triggers) == 0
    assert len(book.triggers) == 1
    book, _comp, _cw, _market = _trigger_book()
    # _trigger_book drives with no contracts: market trigger only.
    assert len(book.contract_triggers) == 0
    assert len(book.triggers) == 1
    trig = next(iter(book.triggers.values()))
    assert isinstance(trig, MarketTriggerRecord)


def test_no_contract_trigger_without_demand_signal():
    # Falsifier 1: a live contract alone attaches nothing; the
    # demand gate still applies to every attach.
    book = ModuleBook(seed=20261024)
    comp = FakeCompany("c1", "C1", "Corshire", "construction",
                       "Timber", 10000.0)
    cw = FakeCompanies([comp])
    pref = book._ensure_preference("c1")
    pref.impulse = 0.0
    pref.growth_weight = 1.0
    pref.horizon_days = 90
    market = FakeMarket(_shares(0.0), _qtys(0.0), contracts={
        "contract_0001": _live_furniture_contract()})
    _drive(book, cw, market, 40)
    assert book.attaches_total == 0
    assert len(book.contract_triggers) == 0
    assert len(book.triggers) == 0
    assert comp.cash == pytest.approx(10000.0)


def test_no_trigger_for_incompatible_kind():
    # Falsifier 2: an Energy firm may attach fuel only, even when
    # it holds a live fuel contract and every kind shows demand.
    assert eligible_kinds_for_sector("Energy") == ("fuel",)
    book = ModuleBook(seed=20261024)
    comp = FakeCompany("c1", "C1", "Corshire", "power",
                       "Energy", 10000.0)
    cw = FakeCompanies([comp])
    pref = book._ensure_preference("c1")
    pref.impulse = 0.0
    pref.growth_weight = 1.0
    pref.horizon_days = 90
    market = FakeMarket(_shares(1.0), _qtys(100.0), contracts={
        "contract_0008": FakeContract(
            "contract_0008", "c1", "c2", "Corshire", "fuel", 1, 60)})
    _drive(book, cw, market, 30)
    assert book.attaches_total == 1
    trig = next(iter(book.contract_triggers.values()))
    assert trig.kind == "fuel"
    assert trig.kind in eligible_kinds_for_sector(trig.sector)


def test_food_never_triggers():
    # Falsifier 5: food is not a module kind; a live food contract
    # plus full food demand attaches nothing and records nothing.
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
    market = FakeMarket(shares, qtys, contracts={
        "contract_0009": FakeContract(
            "contract_0009", "c1", "c2", "Corshire", "food", 1, 60)})
    _drive(book, cw, market, 30)
    assert all(m.kind != "food" for m in book.modules.values())
    assert all(t.kind != "food" for t in book.triggers.values())
    assert all(t.kind != "food"
               for t in book.contract_triggers.values())
    ok, _checks, gaps = book.validate()
    assert ok and gaps == []


def test_no_trigger_on_disabled_layer_or_no_market():
    # Falsifier 6: a disabled market fires no trigger even with a
    # live contract and full demand; no market, no trigger.
    book = ModuleBook(seed=20261024)
    comp = FakeCompany("c1", "C1", "Corshire", "construction",
                       "Timber", 10000.0)
    cw = FakeCompanies([comp])
    pref = book._ensure_preference("c1")
    pref.impulse = 0.0
    pref.growth_weight = 1.0
    pref.horizon_days = 90
    market = FakeMarket(_shares(1.0), _qtys(100.0), enabled=False,
                        contracts={"contract_0001":
                                   _live_furniture_contract()})
    _drive(book, cw, market, 40)
    assert book.attaches_total == 0
    assert len(book.contract_triggers) == 0
    assert len(book.triggers) == 0

    book = ModuleBook(seed=20261024)
    comp = FakeCompany("c1", "C1", "Corshire", "construction",
                       "Timber", 10000.0)
    cw = FakeCompanies([comp])
    for day in range(1, 41):
        book.step(day, cw, None)
    assert book.attaches_total == 0
    assert len(book.contract_triggers) == 0
    assert len(book.triggers) == 0


def test_trigger_survives_contract_renewal():
    # Renewal in place (market.py _expire_contract) mutates the
    # live contract's term; the trigger record keeps the
    # attach-time term, so validation still passes afterwards.
    contract = _live_furniture_contract()
    book, _comp, _cw, _market = _trigger_book(contract)
    trig = next(iter(book.contract_triggers.values()))
    contract.start_day = 70
    contract.end_day = 130
    ok, _checks, gaps = book.validate()
    assert ok and gaps == []
    assert trig.contract_start_day == 1
    assert trig.contract_end_day == 60


def test_market_trigger_count_not_inflated():
    # One attach writes exactly one trigger, of exactly one system.
    book, _comp, _cw, _market = _trigger_book(_live_furniture_contract())
    assert book.attaches_total == 1
    assert len(book.contract_triggers) + len(book.triggers) == 1
    assert len(book.contract_triggers) == 1
    assert len(book.triggers) == 0
    totals = book.totals()
    assert totals["mod_contract_triggers_total"] == 1.0
    assert totals["mod_market_triggers_total"] == 0.0
    book2, _c2, _cw2, _m2 = _trigger_book()
    assert book2.attaches_total == 1
    assert len(book2.contract_triggers) + len(book2.triggers) == 1
    assert len(book2.contract_triggers) == 0
    assert len(book2.triggers) == 1


def test_cash_identity_and_holder_sums():
    book, comp, _cw, _market = _trigger_book(_live_furniture_contract())
    for trig in book.contract_triggers.values():
        assert abs(trig.cash_before - trig.cash_after
                   - trig.investment_paid) <= 1e-6
        assert trig.investment_paid >= MODULE_INVESTMENT
    trig_sum = sum(t.investment_paid
                   for t in book.contract_triggers.values())
    trig_sum += sum(t.investment_paid for t in book.triggers.values())
    mod_sum = sum(m.investment_paid for m in book.modules.values())
    assert trig_sum == pytest.approx(book.investment_total)
    assert mod_sum == pytest.approx(book.investment_total)
    assert book.trigger_investment_total == pytest.approx(
        book.investment_total)
    totals = book.totals()
    assert totals["mod_contract_triggers_total"] == 1.0
    assert totals["mod_contract_trigger_investment_total"] == pytest.approx(
        630.0)
    assert totals["mod_contract_trigger_first_day"] == 10.0
    assert totals["mod_contract_trigger_last_day"] == 10.0
    assert totals["mod_market_triggers_total"] == 0.0
    ok, _checks, gaps = book.validate()
    assert ok and gaps == []


def test_trigger_validate_catches_breach():
    book, _comp, _cw, _market = _trigger_book(_live_furniture_contract())
    trig = next(iter(book.contract_triggers.values()))
    trig.cash_after = trig.cash_before  # investment vanished
    ok, _checks, gaps = book.validate()
    assert not ok
    assert any("cash identity" in g for g in gaps)
    trig.cash_after = trig.cash_before - trig.investment_paid
    trig.kind = "food"
    ok, _checks, gaps = book.validate()
    assert not ok
    assert any("kind is food" in g for g in gaps)
    trig.kind = "furniture"
    trig.contract_role = "household"
    ok, _checks, gaps = book.validate()
    assert not ok
    assert any("not buyer or seller" in g for g in gaps)
    trig.contract_role = "buyer"
    trig.contract_id = ""
    ok, _checks, gaps = book.validate()
    assert not ok
    assert any("names no contract" in g for g in gaps)
    trig.contract_id = "contract_0001"
    trig.day = 61  # outside the 1-60 term
    ok, _checks, gaps = book.validate()
    assert not ok
    assert any("outside its contract term" in g for g in gaps)


def test_terminated_contract_is_market_trigger():
    # R1: a terminated contract whose (intact) term covers the
    # attach day never names a contract trigger; the attach is
    # a market trigger instead.
    contract = FakeContract(
        "contract_0010", "c1", "c2", "Corshire", "furniture", 1, 60,
        status="terminated")
    book, _comp, _cw, _market = _trigger_book(contract)
    assert len(book.contract_triggers) == 0
    assert len(book.triggers) == 1
    assert next(iter(book.triggers.values())).trigger_system == "market"
    assert _live_contract_for(
        _market, "c1", "Corshire", "furniture", 10) is None


def test_terminated_contract_loses_to_live_replacement():
    # R1: a terminated contract never beats a live replacement
    # on earliest-start pick; the live contract names the trigger.
    dead = FakeContract(
        "contract_0011", "c1", "c2", "Corshire", "furniture", 1, 60,
        status="terminated")
    live = FakeContract(
        "contract_0012", "c1", "c2", "Corshire", "furniture", 5, 65,
        status="live")
    book = ModuleBook(seed=20261024)
    comp = FakeCompany("c1", "C1", "Corshire", "construction",
                       "Timber", 1000.0)
    cw = FakeCompanies([comp])
    pref = book._ensure_preference("c1")
    pref.impulse = 0.0
    pref.growth_weight = 1.0
    pref.horizon_days = 90
    market = FakeMarket(_shares(1.0), _qtys(100.0), contracts={
        "contract_0011": dead, "contract_0012": live})
    assert _live_contract_for(
        market, "c1", "Corshire", "furniture", 10) is live
    for day in range(1, 10):
        book.step(day, cw, market)
        assert book.attaches_total == 0
    book.step(10, cw, market)
    assert book.attaches_total == 1
    assert len(book.contract_triggers) == 1
    trig = next(iter(book.contract_triggers.values()))
    assert trig.contract_id == "contract_0012"
    assert trig.contract_status_at_attach == "live"


def test_declined_and_expired_contracts_are_market_triggers():
    # R1 family: declined / expired contracts (renewal decline
    # or expiry leaves the term intact) never name a trigger.
    for status in ("declined", "expired"):
        contract = FakeContract(
            "contract_0013", "c1", "c2", "Corshire", "furniture", 1, 60,
            status=status)
        book, _comp, _cw, _market = _trigger_book(contract)
        assert len(book.contract_triggers) == 0
        assert len(book.triggers) == 1


def test_live_contract_for_prefers_earliest_live_start():
    # Earliest-start pick survives among live contracts only.
    early = FakeContract(
        "contract_0014", "c1", "c2", "Corshire", "furniture", 1, 60)
    late = FakeContract(
        "contract_0015", "c1", "c2", "Corshire", "furniture", 5, 65)
    market = FakeMarket(_shares(1.0), _qtys(100.0), contracts={
        "contract_0014": early, "contract_0015": late})
    assert _live_contract_for(
        market, "c1", "Corshire", "furniture", 10) is early


def test_validate_flags_non_live_status_snapshot():
    # Live reader: validate() reads the snapshotted attach-time
    # status, so a trigger naming a dead contract fails even
    # though its stored term still covers the attach day.
    book, _comp, _cw, _market = _trigger_book(_live_furniture_contract())
    trig = next(iter(book.contract_triggers.values()))
    assert trig.contract_status_at_attach == "live"
    ok, _checks, gaps = book.validate()
    assert ok and gaps == []
    for status in ("terminated", "declined", "expired"):
        trig.contract_status_at_attach = status
        ok, _checks, gaps = book.validate()
        assert not ok
        assert any("non-live" in g for g in gaps)
    trig.contract_status_at_attach = "live"
    ok, _checks, gaps = book.validate()
    assert ok and gaps == []


def test_renewed_legit_trigger_still_validates():
    # A8: renewal in place keeps status live and the snapshot
    # stays "live", so a renewed-legit trigger still validates
    # after its term is reset.
    contract = _live_furniture_contract()
    book, _comp, _cw, _market = _trigger_book(contract)
    trig = next(iter(book.contract_triggers.values()))
    contract.start_day = 70
    contract.end_day = 130
    assert contract.status == "live"
    assert trig.contract_status_at_attach == "live"
    ok, _checks, gaps = book.validate()
    assert ok and gaps == []
    assert trig.contract_start_day == 1
    assert trig.contract_end_day == 60

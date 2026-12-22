"""Unit tests for the distribution niche lane.

The niche trigger record names the triggering system ("niche")
and the niche condition observed at attach (cond1-cond4, the
formation path, the sponsor); it is read-only attribution,
never allocation. The attach is the one the demand gate
already picked (same company, kind, day, investment as the
market route would record); only the record type changes, so
no figure moves. Fake-company harness mirrors
tests/test_dist_contracts.py: no full world, the ModuleBook
drives stubs with the same attribute contract the live step
uses. Live 360-day firing is measured by
runners/run_dist_niche.py, not here.
"""
from dataclasses import dataclass, field as dc_field

import pytest

from world_sim.modules import (
    MODULE_INVESTMENT,
    MODULE_KINDS,
    MODULE_NEED_DAYS,
    NICHE_MIN_UNFILLED_SHARE,
    ModuleBook,
    NicheTriggerRecord,
    _live_contract_for,
    _niche_context_for,
    _niche_fired,
    _niche_scans_today,
    eligible_kinds_for_sector,
)
from tests.helpers import TOWNS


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


@dataclass
class FakeOp:
    entity_id: str
    effective_capacity: float = 10.0


@dataclass
class FakeDistributor:
    dist_id: str
    town: str
    good: str
    formed_day: int
    sponsor_id: str
    company_id: str


class FakeMarket:
    def __init__(self, shares, qtys, enabled=True, day_records=None,
                 contracts=None, niche_scans=None, distributors=None,
                 producers=None):
        self.unfilled_share_today = dict(shares)
        self.unfilled_qty_today = dict(qtys)
        self.market_enabled = enabled
        self.day_records = list(day_records) if day_records is not None else []
        self.contracts = dict(contracts) if contracts is not None else {}
        self.niche_scans = list(niche_scans) if niche_scans is not None else []
        self.distributors = dict(distributors) if distributors is not None else {}
        self._producers_map = dict(producers) if producers is not None else {}

    def _towns(self):
        return list(TOWNS)

    def _producers(self, town, good):
        return list(self._producers_map.get((town, good), []))


class FakeCompanies:
    def __init__(self, comps):
        self.companies = {c.entity_id: c for c in comps}
        # Live step reads companies_world.registry.companies.
        self.registry = self
        self.wage_traces = []

    def _record_wage_trace(self, *args, **kw):
        self.wage_traces.append((args, kw))

    def company_for_source(self, op_id):
        return self.companies.get(op_id)


def _shares(value, kinds=("lumber",), towns=TOWNS):
    return {(t, k): value for t in towns for k in kinds}


def _qtys(value, kinds=("lumber",), towns=TOWNS):
    return {(t, k): value for t in towns for k in kinds}


def _lumber_scan(day=10, town="Corshire", conds=(True, True, True, True),
                 path="arbitrage", formed=False, surplus_days=5):
    return {"day": day, "town": town, "good": "lumber",
            "unmet_days": 12, "surplus_days": surplus_days,
            "mean_unfilled": 6.31, "mean_demand": 40.0,
            "mean_shortage_price": 9.0, "mean_surplus_price": 7.0,
            "cond1": conds[0], "cond2": conds[1], "cond3": conds[2],
            "cond4": conds[3], "clearing_days": 2,
            "formation_path": path,
            "spread": 2.0, "cost": 1.5, "holding_days": 3.0,
            "formed": formed}


def _food_scan(day=10, town="Corshire"):
    return {"day": day, "town": town, "good": "food",
            "unmet_days": 12, "surplus_days": 0,
            "mean_unfilled": 800.0, "mean_demand": 900.0,
            "mean_shortage_price": None, "mean_surplus_price": None,
            "cond1": True, "cond2": False, "cond3": True,
            "cond4": False, "clearing_days": 0,
            "formation_path": "intermediation-shortage",
            "spread": None, "cost": None, "holding_days": None,
            "formed": False}


def _niche_book(scan=None, holder_cash=1000.0, sponsor_cash=100.0,
                contracts=None, distributors=None, shares_value=1.0,
                holder_sector="Timber"):
    """Drive to a day-10 lumber attach (or its absence).

    Holder c1 (Corshire, sector Timber) accrues a lumber streak
    and attaches on day 10 when the gate passes; sponsor c2 is
    the max-capacity lumber producer with too little cash to
    attach, so the single attach names c2 as sponsor.
    """
    book = ModuleBook(seed=20261024)
    holder = FakeCompany("c1", "C1", "Corshire", "construction",
                         holder_sector, holder_cash)
    sponsor = FakeCompany("c2", "C2", "Corshire", "construction",
                          "Timber", sponsor_cash)
    cw = FakeCompanies([holder, sponsor])
    for cid in ("c1", "c2"):
        pref = book._ensure_preference(cid)
        pref.impulse = 0.0
        pref.growth_weight = 1.0
        pref.horizon_days = 90
    market = FakeMarket(
        _shares(shares_value), _qtys(100.0),
        contracts=contracts or {},
        niche_scans=[scan] if scan is not None else [],
        distributors=distributors or {},
        producers={("Corshire", "lumber"): [FakeOp("c2", 100.0),
                                            FakeOp("c1", 10.0)]})
    for day in range(1, 10):
        book.step(day, cw, market)
        assert book.attaches_total == 0
    book.step(10, cw, market)
    return book, holder, sponsor, cw, market


def test_niche_trigger_recorded_on_condition_attach():
    book, holder, _sponsor, _cw, _market = _niche_book(_lumber_scan())
    assert book.attaches_total == 1
    assert len(book.niche_triggers) == 1
    assert len(book.triggers) == 0
    assert len(book.contract_triggers) == 0
    trig = next(iter(book.niche_triggers.values()))
    assert trig.trigger_system == "niche"
    assert trig.company_id == "c1"
    assert trig.town == "Corshire"
    assert trig.kind == "lumber"
    assert trig.sector == "Timber"
    assert trig.day == 10
    assert trig.cond1 and trig.cond2 and trig.cond3 and trig.cond4
    assert trig.formation_path == "arbitrage"
    assert trig.sponsor_id == "c2"
    assert trig.sponsor_name == "C2"
    assert trig.distributor_formed is False
    assert trig.distributor_id == ""
    assert trig.contract_id == ""
    assert trig.contract_status_at_attach == "none"
    assert trig.sponsor_contract_id == ""
    assert trig.sponsor_contract_status_at_attach == "none"
    assert trig.investment_paid == MODULE_INVESTMENT
    assert trig.cash_before - trig.cash_after == trig.investment_paid
    assert book.validate()[0] is True


def test_niche_holder_can_be_sponsor():
    book = ModuleBook(seed=20261024)
    comp = FakeCompany("c1", "C1", "Corshire", "construction",
                       "Timber", 1000.0)
    cw = FakeCompanies([comp])
    pref = book._ensure_preference("c1")
    pref.impulse = 0.0
    pref.growth_weight = 1.0
    pref.horizon_days = 90
    market = FakeMarket(
        _shares(1.0), _qtys(100.0),
        niche_scans=[_lumber_scan()],
        producers={("Corshire", "lumber"): [FakeOp("c1", 100.0)]})
    for day in range(1, 10):
        book.step(day, cw, market)
    book.step(10, cw, market)
    assert book.attaches_total == 1
    trig = next(iter(book.niche_triggers.values()))
    assert trig.company_id == "c1"
    assert trig.sponsor_id == "c1"


def test_niche_trigger_names_live_contracts_at_attach():
    holder_contract = FakeContract(
        "contract_0001", "c1", "c9", "Corshire", "lumber", 1, 60)
    sponsor_contract = FakeContract(
        "contract_0002", "c8", "c2", "Corshire", "lumber", 1, 60)
    contracts = {"contract_0001": holder_contract,
                 "contract_0002": sponsor_contract}
    book, _holder, _sponsor, _cw, _m = _niche_book(
        _lumber_scan(), contracts=contracts)
    assert book.attaches_total == 1
    assert len(book.niche_triggers) == 1
    # Niche takes precedence over the contract route, but the
    # live contracts are still snapshotted in the niche record.
    assert len(book.contract_triggers) == 0
    trig = next(iter(book.niche_triggers.values()))
    assert trig.contract_id == "contract_0001"
    assert trig.contract_status_at_attach == "live"
    assert trig.sponsor_contract_id == "contract_0002"
    assert trig.sponsor_contract_status_at_attach == "live"
    assert book.validate()[0] is True


def test_terminated_contract_is_not_holding():
    holder_contract = FakeContract(
        "contract_0001", "c1", "c9", "Corshire", "lumber", 1, 60,
        status="terminated")
    sponsor_contract = FakeContract(
        "contract_0002", "c8", "c2", "Corshire", "lumber", 1, 60,
        status="terminated")
    contracts = {"contract_0001": holder_contract,
                 "contract_0002": sponsor_contract}
    book, _h, _s, _cw, _m = _niche_book(_lumber_scan(), contracts=contracts)
    assert book.attaches_total == 1
    trig = next(iter(book.niche_triggers.values()))
    assert trig.contract_id == ""
    assert trig.contract_status_at_attach == "none"
    assert trig.sponsor_contract_id == ""
    assert trig.sponsor_contract_status_at_attach == "none"
    assert book.validate()[0] is True


def test_no_niche_trigger_without_demand_signal():
    book, _h, _s, _cw, _m = _niche_book(_lumber_scan(), shares_value=0.01)
    assert book.attaches_total == 0
    assert len(book.niche_triggers) == 0


def test_no_niche_trigger_for_incompatible_kind():
    # Holder in Energy: lumber is not an eligible kind, so the
    # niche scan cannot name an attach for it.
    book, _h, _s, _cw, _m = _niche_book(
        _lumber_scan(), holder_sector="Energy")
    assert len(book.niche_triggers) == 0
    assert "lumber" not in eligible_kinds_for_sector("Energy")


def test_food_niche_never_triggers():
    book, _h, _s, _cw, _m = _niche_book(_food_scan())
    assert len(book.niche_triggers) == 0
    assert all(m.kind != "food" for m in book.modules.values())
    # The lumber market attach still happens; only the niche
    # record is food-free.
    assert book.attaches_total == 1
    assert len(book.triggers) == 1


def test_no_niche_trigger_without_fired_condition():
    scan = _lumber_scan(conds=(True, False, True, True))
    book, _h, _s, _cw, _m = _niche_book(scan)
    assert len(book.niche_triggers) == 0
    # The attach still happens through the market route.
    assert book.attaches_total == 1
    assert len(book.triggers) == 1


def test_no_niche_trigger_when_scan_is_another_day():
    scan = _lumber_scan(day=11)
    book, _h, _s, _cw, _m = _niche_book(scan)
    assert len(book.niche_triggers) == 0
    assert book.attaches_total == 1
    assert len(book.triggers) == 1


def test_no_niche_trigger_for_other_town_scan():
    scan = _lumber_scan(town="Wenland")
    book, _h, _s, _cw, _m = _niche_book(scan)
    assert len(book.niche_triggers) == 0
    assert book.attaches_total == 1
    assert len(book.triggers) == 1


def test_no_trigger_on_disabled_layer_or_no_market():
    book = ModuleBook(seed=20261024)
    comp = FakeCompany("c1", "C1", "Corshire", "construction",
                       "Timber", 1000.0)
    cw = FakeCompanies([comp])
    market = FakeMarket(_shares(1.0), _qtys(100.0), enabled=False,
                        niche_scans=[_lumber_scan()])
    for day in range(1, 11):
        book.step(day, cw, market)
    assert book.attaches_total == 0
    assert len(book.niche_triggers) == 0
    book.step(11, cw, None)
    assert book.attaches_total == 0


def test_niche_trigger_does_not_inflate_counts():
    book, _h, _s, _cw, _m = _niche_book(_lumber_scan())
    total = (len(book.triggers) + len(book.contract_triggers)
             + len(book.niche_triggers))
    assert total == book.attaches_total == 1
    assert book.totals()["mod_niche_triggers_total"] == 1.0
    assert book.totals()["mod_market_triggers_total"] == 0.0
    assert book.totals()["mod_niche_trigger_first_day"] == 10.0
    assert book.totals()["mod_niche_trigger_last_day"] == 10.0


def test_cash_identity_and_holder_sums():
    book, _h, _s, _cw, _m = _niche_book(_lumber_scan())
    trig = next(iter(book.niche_triggers.values()))
    assert abs(trig.cash_before - trig.cash_after
               - trig.investment_paid) <= 1e-6
    niche_sum = sum(t.investment_paid for t in book.niche_triggers.values())
    assert abs(niche_sum - book.investment_total) <= 1e-6
    module_sum = sum(m.investment_paid for m in book.modules.values())
    assert abs(module_sum - book.investment_total) <= 1e-6


def test_validate_catches_niche_breach():
    book, _h, _s, _cw, _m = _niche_book(_lumber_scan())
    trig = next(iter(book.niche_triggers.values()))
    assert book.validate()[0] is True
    trig.perceived_share = 0.0
    ok, _checks, gaps = book.validate()
    assert ok is False
    assert any("no demand signal" in g for g in gaps)
    trig.perceived_share = 1.0
    trig.cond2 = False
    ok, _checks, gaps = book.validate()
    assert ok is False
    assert any("no fired condition" in g for g in gaps)
    trig.cond2 = True
    trig.formation_path = "intermediation-shortage"
    ok, _checks, gaps = book.validate()
    assert ok is False
    assert any("is not arbitrage" in g for g in gaps)
    trig.formation_path = "arbitrage"
    trig.contract_id = "contract_0001"
    trig.contract_status_at_attach = "terminated"
    ok, _checks, gaps = book.validate()
    assert ok is False
    assert any("not live at attach" in g for g in gaps)


def test_distributor_formed_named():
    dist = FakeDistributor("mktdist_0001", "Corshire", "lumber", 10,
                           "c2", "company_0999")
    book, _h, _s, _cw, _m = _niche_book(
        _lumber_scan(formed=True), distributors={"mktdist_0001": dist})
    assert book.attaches_total == 1
    trig = next(iter(book.niche_triggers.values()))
    assert trig.distributor_formed is True
    assert trig.distributor_id == "mktdist_0001"
    assert book.validate()[0] is True


def test_niche_fired_and_scans_today():
    assert _niche_fired(_lumber_scan()) is True
    assert _niche_fired(_lumber_scan(conds=(True, False, True, True))) is False
    assert _niche_fired(_food_scan()) is True
    assert _niche_fired(dict(_food_scan(), surplus_days=3)) is False
    market = FakeMarket(_shares(1.0), _qtys(100.0),
                        niche_scans=[_lumber_scan(day=9),
                                     _lumber_scan(day=10),
                                     _food_scan(day=10)])
    today = _niche_scans_today(market, 10)
    assert ("Corshire", "lumber") in today
    assert ("Corshire", "food") in today
    assert today[("Corshire", "lumber")]["day"] == 10
    day9 = _niche_scans_today(market, 9)
    assert list(day9) == [("Corshire", "lumber")]
    assert day9[("Corshire", "lumber")]["day"] == 9
    assert _niche_scans_today(market, 11) == {}


def test_niche_context_for_requires_sponsor():
    # Absent sponsor keys (off / hand-built): parent form, a
    # resolvable sponsor is required exactly as before 6250.
    # Published government keys: context exists with no
    # producer at all, sponsor and sponsor_contract None.
    book = ModuleBook(seed=20261024)
    comp = FakeCompany("c1", "C1", "Corshire", "construction",
                       "Timber", 1000.0)
    cw = FakeCompanies([comp])
    market = FakeMarket(_shares(1.0), _qtys(100.0),
                        niche_scans=[_lumber_scan()],
                        producers={("Corshire", "lumber"): []})
    today = _niche_scans_today(market, 10)
    assert today != {}
    assert _niche_context_for(market, cw.registry, comp, "lumber", 10,
                              today) is None
    scan = _lumber_scan(formed=True)
    gov_id = f"town_{scan['town'].lower()}"
    scan.update(sponsor_id=gov_id, sponsor_kind="government",
                sponsor_rule="government-backstop")
    market = FakeMarket(_shares(1.0), _qtys(100.0),
                        niche_scans=[scan],
                        producers={("Corshire", "lumber"): []})
    ctx = _niche_context_for(market, cw.registry, comp, "lumber", 10,
                             _niche_scans_today(market, 10))
    assert ctx is not None
    assert ctx["sponsor"] is None
    assert ctx["sponsor_contract"] is None
    assert ctx["sponsor_id"] == gov_id
    assert ctx["sponsor_kind"] == "government"
    assert ctx["sponsor_rule"] == "government-backstop"


def _context_scan(**sponsor_keys):
    scan = _lumber_scan(formed=True)
    scan.update(sponsor_keys)
    return scan


def _context_for(scan, comps, producers, contracts=None):
    holder = comps[0]
    cw = FakeCompanies(comps)
    market = FakeMarket(_shares(1.0), _qtys(100.0),
                        contracts=contracts or {},
                        niche_scans=[scan],
                        producers={("Corshire", "lumber"): producers})
    return _niche_context_for(market, cw.registry, holder, "lumber",
                              10, _niche_scans_today(market, 10))


def test_niche_context_names_runner_up_not_poor_max_capacity():
    holder = FakeCompany("c1", "C1", "Corshire", "construction",
                         "Timber", 1000.0)
    poor = FakeCompany("c2", "C2", "Corshire", "construction",
                       "Timber", 100.0)
    runner = FakeCompany("c3", "C3", "Corshire", "construction",
                         "Timber", 1000.0)
    contract = FakeContract("contract_0003", "c8", "c3", "Corshire",
                            "lumber", 1, 60)
    ctx = _context_for(
        _context_scan(sponsor_id="c3", sponsor_kind="company",
                      sponsor_rule="company-pick"),
        [holder, poor, runner],
        [FakeOp("c2", 100.0), FakeOp("c3", 10.0)],
        contracts={"contract_0003": contract})
    assert ctx is not None
    assert ctx["sponsor"] is runner
    assert ctx["sponsor_id"] == "c3"
    assert ctx["sponsor_kind"] == "company"
    assert ctx["sponsor_rule"] == "company-pick"
    assert ctx["sponsor_contract"] is contract


def test_niche_context_government_attach_record():
    scan = _context_scan(sponsor_kind="government",
                         sponsor_rule="government-backstop")
    gov_id = f"town_{scan['town'].lower()}"
    scan["sponsor_id"] = gov_id
    book, _h, _s, _cw, _m = _niche_book(scan)
    assert book.attaches_total == 1
    assert len(book.niche_triggers) == 1
    trig = next(iter(book.niche_triggers.values()))
    # The poor max-capacity producer c2 is never named.
    assert trig.sponsor_id == gov_id
    assert trig.sponsor_name == gov_id
    assert trig.sponsor_contract_id == ""
    assert trig.sponsor_contract_status_at_attach == "none"
    assert book.validate()[0] is True


def test_niche_context_unresolvable_company_id():
    holder = FakeCompany("c1", "C1", "Corshire", "construction",
                         "Timber", 1000.0)
    poor = FakeCompany("c2", "C2", "Corshire", "construction",
                       "Timber", 100.0)
    ctx = _context_for(
        _context_scan(sponsor_id="c_missing",
                      sponsor_kind="company",
                      sponsor_rule="company-pick"),
        [holder, poor], [FakeOp("c2", 100.0)])
    assert ctx is not None
    assert ctx["sponsor"] is None
    assert ctx["sponsor_contract"] is None
    assert ctx["sponsor_id"] == "c_missing"
    assert ctx["sponsor_kind"] == "company"
    assert ctx["sponsor_rule"] == "company-pick"


def test_niche_context_absent_keys_parent_form_exact():
    holder = FakeCompany("c1", "C1", "Corshire", "construction",
                         "Timber", 1000.0)
    poor = FakeCompany("c2", "C2", "Corshire", "construction",
                       "Timber", 100.0)
    ctx = _context_for(_lumber_scan(), [holder, poor],
                       [FakeOp("c2", 100.0), FakeOp("c1", 10.0)])
    assert ctx is not None
    assert ctx["sponsor"] is poor
    assert set(ctx) == {"scan", "distributor_id",
                        "distributor_formed", "sponsor",
                        "holder_contract", "sponsor_contract"}

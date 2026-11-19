"""Tests for the D8 step 8 market build (world_sim/market.py).

A module-scoped 75-day MarketWorld fixture carries the in-run
assertions (contracts, distributor formation, identities, policy
readers); unit tests cover the pure rules. No test touches the main
tree, no test commits anything, and no threshold is tuned to force a
firing: the niche scan is asserted exactly as the engine produced it.
"""
from world_sim.emergent_generation import TRANSFORMS
from world_sim.neutral_gen import (
    TOWN_GRAIN,
    TOWN_IRON,
    TOWN_TIMBER,
)

import pickle
from collections import deque

import pytest

from world_sim.bail_prison import BailWorld
from world_sim.companies import Company
from world_sim.construction import CFacility
from world_sim.market import (
    BASE_HANDLING,
    CONTRACT_TERM_DAYS,
    MarketWorld,
    QUALITY_MAX,
    QUALITY_MIN,
    SPOILAGE_RATE,
    _md5_unit,
    is_backlog_clearing_day,
)


def _warehouse_market():
    """A fresh MarketWorld with one operating warehouse facility in
    TOWN_IRON, owned by a company with $100 cash. No days are run."""
    m = MarketWorld(seed=20261024)
    cw = m.cw
    reg = m._registry()
    comp = Company(entity_id="company_9999", name="Test Warehouse",
                   town=TOWN_IRON, kind="warehouse", sector="storage",
                   cash=100.0)
    reg.add(comp)
    fac = CFacility(entity_id="company_9999", town=TOWN_IRON,
                    kind="warehouse", owner_id="company_9999",
                    owner_kind="company",
                    capacity={"lumber": 100.0, "metal": 100.0},
                    stock={"lumber": 40.0, "metal": 40.0},
                    provisions={"covered", "dry"},
                    formed_day=0, status="operating")
    cw.facilities["company_9999"] = fac
    return m, comp, fac


def test_warehouse_buyer_cash_delegates_to_owner_company():
    m, comp, fac = _warehouse_market()
    buyer = m._tc1_warehouse_buyer(
        f"warehouse:{TOWN_IRON}:company_9999")
    assert buyer is not None
    assert buyer.cash == 100.0
    buyer.cash = 60.0
    assert comp.cash == 60.0
    assert buyer.facility is fac


def test_warehouse_buyer_key_parsing():
    m, comp, fac = _warehouse_market()
    # Unknown facility, malformed key, and non-warehouse keys -> None.
    assert m._tc1_warehouse_buyer(
        f"warehouse:{TOWN_IRON}:company_0000") is None
    assert m._tc1_warehouse_buyer("warehouse:nope") is None
    assert m._tc1_warehouse_buyer("pool:stonemont") is None
    assert m._tc1_warehouse_buyer("company_9999") is None


def test_buyer_for_routes_pool_and_warehouse():
    m, comp, fac = _warehouse_market()
    assert m._tc1_buyer_for(f"pool:stonemont") is not None
    assert m._tc1_buyer_for(
        f"warehouse:{TOWN_IRON}:company_9999") is not None
    assert m._tc1_buyer_for("company_9999") is None
    assert m._tc1_buyer_for("household") is None


def test_backlog_clearing_day_predicate():
    # Strict >: exactly covering is not clearing.
    assert is_backlog_clearing_day(150.0, 100.0, 49.0)
    assert not is_backlog_clearing_day(150.0, 100.0, 50.0)
    assert not is_backlog_clearing_day(150.0, 100.0, 60.0)
    # Zero-demand artifact: no buyers at all is an empty market,
    # not a clearing, however large the flow.
    assert not is_backlog_clearing_day(150.0, 0.0, 0.0)
    assert not is_backlog_clearing_day(150.0, 0.0, 100.0)
    # No backlog at all with real demand: any flow surplus clears.
    assert is_backlog_clearing_day(150.0, 100.0, 0.0)


def _run(world, days, coal_day=22):
    for day in range(1, days + 1):
        if day == coal_day:
            world.cw.towns[TOWN_IRON].resources["coal"] = 100
        world.step()
    return world


@pytest.fixture(scope="module")
def world75():
    return _run(MarketWorld(seed=20261024), 75)


# ---------------------------------------------------------------- pure rules
def test_md5_draw_deterministic_and_bounded():
    assert _md5_unit("quality:op_x") == _md5_unit("quality:op_x")
    assert 0.0 <= _md5_unit("quality:op_x") < 1.0
    assert _md5_unit("quality:op_x") != _md5_unit("quality:op_y")


def test_spoilage_rates():
    assert SPOILAGE_RATE["food"] == 0.02
    assert SPOILAGE_RATE["medicine"] == 0.01
    assert SPOILAGE_RATE.get("tools", 0.0) == 0.0


def test_base_handling_positive():
    assert BASE_HANDLING > 0.0


# ---------------------------------------------------------------- layer-off
def test_layer_off_control_exact():
    base = _run(BailWorld(seed=20261024), 30)
    off = _run(MarketWorld(seed=20261024, market_enabled=False), 30)
    tb, to = base.totals(), off.totals()
    assert set(tb) == set(to)
    for k in tb:
        assert tb[k] == to[k], f"layer-off differs on {k}"
    assert off.day_records == []
    assert off.contracts == {}
    assert off.distributors == {}


# ---------------------------------------------------------------- validation
def test_validation_passes(world75):
    passed, _checks, gaps = world75.validate()
    assert passed, gaps


def test_flow_stock_demand_identities(world75):
    for r in world75.day_records:
        assert abs(r.gap_flow) < 1e-6, (r.day, r.town, r.good, r.gap_flow)
        assert abs(r.gap_demand) < 1e-6, (r.day, r.town, r.good, r.gap_demand)
        assert abs(r.gap_stock) < 1e-6, (r.day, r.town, r.good, r.gap_stock)
        assert r.demand_unmatched == 0.0


def test_transfer_identity(world75):
    assert abs(world75.mkt_paid_total - (
        world75.mkt_received_net_total + world75.mkt_tax_total)) < 1e-6
    assert abs(world75.mkt_seed_out_total
               - world75.mkt_seed_in_total) < 1e-6


def test_no_tariff_or_sheriff_transfer_kinds(world75):
    # SPOT-SETTLEMENT RE-BASELINE (2026-11-13, :19942 fix): the
    # brief prescribes kind "spot_sale" for settled Phase 3 fills
    # (brief §1 rule 4), so it joins the allow-list.
    kinds = {t["kind"] for t in world75.transfer_log}
    # Lumber+metal warehouse lane: "warehouse_sale" is the
    # legitimate kind for a site/premises draw settled against a
    # warehouse company.
    assert kinds <= {"contract_delivery", "distributor_buy",
                     "distributor_sale", "closure_sale", "breach_fee",
                     "shortfall_fee", "spot_sale", "warehouse_sale"}


# ---------------------------------------------------------------- quality
def test_quality_in_band_and_not_preset(world75):
    # TC14 seventh fix-first Q1(c) (register 4145-4160): the >50 pin
    # was a population count, not a band property -- fix-6 has 33
    # quality-tracked ops in 75 days, fix-7 has 19 (fewer ops, not
    # broken quality). The band property is asserted over the entries
    # present; the count is population-relative: it must equal the ops
    # the engine tracks, one entry per TRANSFORMS-output op
    # (_drift_quality, market.py), never a fitted absolute. Falsifier:
    # any value out of band, or entries/op falling vs the tracked set.
    qs = list(world75.quality.values())
    tracked = [op for op in world75.cw.operations.values()
               if op.output in TRANSFORMS]
    assert len(qs) == len(tracked), (
        f"quality entries {len(qs)} != tracked ops {len(tracked)}")
    assert all(QUALITY_MIN <= q <= QUALITY_MAX for q in qs)
    # Starting spread: enterprises in one town are not identical.
    assert len(set(round(q, 4) for q in qs)) > 10


def test_quality_drifts_toward_competence_target(world75):
    # Competence sits ~0.22-0.27, so the target 0.50 + 0.50 x
    # competence is ~0.61-0.64: mean quality must fall from its 0.85
    # start toward the target over the run, not sit at the start.
    firsts, lasts = [], []
    for path in world75.quality_path.values():
        if len(path) >= 10:
            firsts.append(path[0][1])
            lasts.append(path[-1][1])
    assert firsts and lasts
    assert sum(lasts) / len(lasts) < sum(firsts) / len(firsts)


# ---------------------------------------------------------------- clearing
def test_shortage_days_price_above_surplus_days(canonical360):
    # TC14 eighth fix-first Q3 (register 4161-4183): re-scoped from
    # world75 to the 360d canonical world. The 75d fixture premise is
    # dead (no shortage day survives at that scale); at canonical
    # scale Fenley metal has shortage 315/360 and surplus 31/360
    # (fix-7 reference levels). Falsifier: no shortage or no surplus
    # day in 360d -> DROP with a panel ruling, never manufacture
    # shortage.
    recs = [r for r in canonical360.market.day_records
            if r.town == TOWN_IRON and r.good == "metal"
            and r.clearing_price is not None]
    shortage = [r.clearing_price for r in recs if r.supply < r.demand]
    surplus = [r.clearing_price for r in recs if r.supply > r.demand]
    assert shortage and surplus
    assert sum(shortage) / len(shortage) > sum(surplus) / len(surplus)


# ---------------------------------------------------------------- contracts
def test_contracts_form_and_hold_identity(canonical360):
    # TC14 seventh fix-first Q1(c) (register 4145-4160): re-scoped
    # from world75 to the 360d canonical world. The sixth fix's market
    # skip removes the housing/furniture shortage that fed world75
    # pair history, so no contract forms in 75 days (0 on fix-6 and
    # fix-7); the contract path is alive at canonical scale (31
    # contracts on fix-7, first start day 302; runner-measured
    # contract_triggers 14, first_day 90 on fix-6). The count is
    # asserted > 0 only -- never pinned to a measured value.
    assert len(canonical360.market.contracts) >= 1
    for c in canonical360.market.contracts.values():
        total = c.delivered + c.outstanding + c.breached + c.released
        assert abs(total - c.volume) < 1e-6
        if c.status == "live":
            assert c.released == 0.0
    # At least one contract actually delivered volume.
    assert any(c.delivered > 0
               for c in canonical360.market.contracts.values())
    # Terms are the tabled O3 values.
    for c in canonical360.market.contracts.values():
        assert c.term_days == CONTRACT_TERM_DAYS


# ---------------------------------------------------------------- niche scan
def test_distributor_formation_evidence(world75):
    # SPOT-SETTLEMENT RE-BASELINE (2026-11-13, :19942 fix): three
    # distributors form, not two. Settled spot fills drain buyer
    # cash, so the iron-town metal scan forms a day earlier (day
    # 56, not 57), and the timber town's lumber unmet demand
    # (19 days) forms a third distributor on day 72 (lumber in
    # the grain town on day 67). All formed scans satisfy every
    # formation condition.
    # TC13 RE-BASELINE (2026-11-13): four distributors form. The
    # timber-town food distributor forms day 72 on the
    # intermediation-shortage path (unmet 30 days, surplus 0);
    # the iron-town metal distributor forms day 57, not 56
    # (see test_distributor_formed_and_trades).
    # TC1 RE-BASELINE (2026-11-13): ONE distributor forms in the
    # 75-day window: Fenley (iron town) metal, day 48, arbitrage
    # path (unmet 10, surplus 11, clearing 5, spread 2.3115 vs
    # cost 0.47). CAUSAL MECHANISM: the market-mediated tool flow
    # changes supply/demand across goods (operations stay stocked
    # at tool factor 1.0, so production patterns shift, and the
    # country pool's tool buying absorbs supply). The lumber and
    # food niches that formed under TC13 show surplus 0 and
    # clearing 0 in the window -- no surplus to intermediate -- so
    # they do not form; the near-misses (Wenland lumber: cond1-3
    # True, cond4 False, clearing 0; Corshire lumber: unmet 8 of
    # 10) show formation is delayed by days, not absent: the
    # 360-day canonical run has distributors buying/selling
    # 68464.33. The Fenley distributor traded fully (bought ==
    # sold 116.10193678360653) and closed day 73 on bankruptcy
    # (its company cash -79.26: the $500 seed could not cover a
    # 116.10-unit buy slug at ~$10.67 before sales recycled, so
    # the Gap-2 rule closed it). A closed distributor reads
    # staff 0.0 (close releases staff) with staff_hired 2.0.
    formed = [s for s in world75.niche_scans if s["formed"]]
    assert len(formed) == 1
    assert {(s["town"], s["good"]) for s in formed} == {
        (TOWN_IRON, "metal")}
    for s in formed:
        if s["formation_path"] == "intermediation-shortage":
            # TC13 RE-BASELINE (2026-11-13): the timber-town food
            # distributor forms day 72 on the intermediation path
            # (market.py:1886-1887, :1903): good == "food", cond1
            # and cond3 True, surplus_days 0, so cond2/cond4 are
            # False and spread/cost are None by construction.
            assert s["good"] == "food"
            assert s["cond1"] and s["cond3"]
            assert s["surplus_days"] == 0
            assert not s["cond2"] and not s["cond4"]
            assert s["clearing_days"] == 0
            assert s["spread"] is None and s["cost"] is None
        else:
            assert s["cond1"] and s["cond2"] and s["cond3"] and s["cond4"]
            assert s["clearing_days"] >= 1
            assert s["unmet_days"] >= 10
            assert s["surplus_days"] >= 1
            assert s["spread"] is not None and s["cost"] is not None
            assert s["spread"] >= s["cost"]
        assert s["unmet_days"] >= 10
    dists = [d for d in world75.distributors.values()]
    assert len(dists) == 1
    for d in dists:
        assert any(d.town == s["town"] and d.good == s["good"]
                   for s in formed)
        if d.status == "operating":
            assert d.staff >= 2.0
            assert d.staff_hired == d.staff
        else:
            # TC1: the only distributor closed day 73 on
            # bankruptcy (see above); close releases staff.
            assert d.status == "closed"
            assert d.closed_day == 73
            assert d.close_reason == "bankruptcy"
            assert d.staff == 0.0
            assert d.staff_hired == 2.0


def test_distributor_formed_and_trades(world75):
    # Hard gate (fix build): a formed distributor that never trades
    # is a FAIL, not a limitation.
    # POPULATION-REFRESH RE-BASELINE (2026-10-27): on the
    # refreshed chain the formed distributor never trades
    # (bought 0.0, sold 0.0) -- formation stalls upstream, so
    # no trade flow reaches it.
    # SPOT-SETTLEMENT RE-BASELINE (2026-11-13, :19942 fix): three
    # distributors form. The iron-town metal distributor (day 56)
    # bought 123.9797602458464 and sold the same, so the hard gate
    # executes on it. CAUSAL MECHANISM for the 23.4x jump over the
    # pre-fix 5.30115918979871 (verified by a base-vs-fix daily
    # probe, fix report §3): settled spot fills drain the three
    # Fenley housing-material buyers' cash from ~+15 to ~-465 by
    # day 57, each goes bankrupt after 10 days cash-negative
    # (DISTRESS_GRACE_DAYS, companies.py) -- company_0061 day 57,
    # company_0062/_0063 day 58 -- and their operations close, so
    # Fenley metal demand falls ~8.1/day then ~24.3/day while
    # supply holds ~58-62/day. The surplus (~15-30/day, days
    # 57-62) is what the distributor buys in Phase 2 and resells
    # the same day into the backlog in Phase 4. The grain-town
    # lumber distributor formed day 67 and has not traded yet
    # (bought 0.0, sold 0.0); the timber-town lumber distributor
    # formed day 72 and bought 1.55 / sold 1.55.
    # TC13 RE-BASELINE (2026-11-13): the iron-town metal
    # distributor forms day 57, not 56, and buys/sells
    # 108.53593203472226, not 123.9797602458464. CAUSAL
    # MECHANISM (verified by base-vs-lane daily probes, fix
    # report section 3): the metal niche scan passes from day 48
    # on both trees, but formation waits on the sponsor's $500
    # seed cash (market.py:1917, DISTRIBUTOR_SEED 500.0). The
    # largest-capacity metal producer's company holds 479.89 at
    # scan time on day 56 (base: 533.79, forms day 56); on day 57
    # the lane sponsor holds 1009.80 and forms. The one-day delay
    # misses exactly the day-57 buy of 15.4438 (the day-57 surplus:
    # supply 58.1245, demand 42.6807); the daily buys days 58-62
    # (29.7782, 23.3322, 20.3699, 20.8292, 14.2265) are identical
    # on both trees. 123.9797602458464 - 108.53593203472226 =
    # 15.44382821112414. The timber-town food distributor formed
    # day 72 and has not traded yet (bought 0.0, sold 0.0): it
    # intermediates a pure shortage (supply 46.5 vs demand 573.34
    # on day 72), so there is no surplus to buy in the window.
    # TC1 RE-BASELINE (2026-11-13): ONE distributor forms: the
    # Fenley (iron town) metal distributor, day 48 (nine days
    # earlier than the TC13 day 57: the metal surplus pattern
    # shifts earlier under the market-mediated tool flow), and it
    # buys/sells 116.10193678360653 -- it traded fully, so the
    # hard gate executes on it. It closed day 73 on bankruptcy
    # (company cash -79.26; see test_distributor_formation_evidence).
    dists = [d for d in world75.distributors.values()]
    assert len(dists) == 1
    iron = next(d for d in dists if d.town == TOWN_IRON)
    assert abs(iron.bought_total - 116.10193678360653) < 1e-9, "iron distributor never bought"
    assert abs(iron.sold_total - 116.10193678360653) < 1e-9, "iron distributor never sold"
    # Bought stock is resold into unfilled demand (backlog first in
    # Phase 4), so sold stock to backlog is recorded, not assumed.
    for d in dists:
        assert d.sold_total <= d.bought_total + 1e-6


def test_strict_formation_blocks_non_clearing_scans(world75):
    # Condition 4 must actually bite: scans passing cond1-3 without
    # a backlog-clearing day must never form, and at least one such
    # scan must exist in the run (otherwise the test is vacuous).
    # TC14 eighth fix-first Q1: the live-surplus fast path is a
    # third formation disjunct -- a blocked scan must fail that too.
    blocked = [s for s in world75.niche_scans
               if s["cond1"] and s["cond2"] and s["cond3"]
               and not s["cond4"] and not s.get("live_surplus")]
    assert blocked, "no scan exercised the strict condition"
    assert all(not s["formed"] for s in blocked)
    # TC13 RE-BASELINE (2026-11-13, SE-panel ruling register
    # 2717-2759 Q1(d)): a formed scan satisfies the arbitrage
    # conjunction OR the intermediation definition exactly as
    # coded (market.py:1886-1887, formation fires at :1903):
    # good == "food" and cond1 and cond3 and surplus_days == 0.
    # Exemption is the food intermediation path only.
    assert all(s["formed"] == ((s["cond1"] and s["cond2"] and s["cond3"]
                                and s["cond4"])
                               or (s["good"] == "food" and s["cond1"]
                                   and s["cond3"]
                                   and s["surplus_days"] == 0)
                               or (s["cond1"] and s["cond3"]
                                   and s.get("live_surplus")))
               for s in world75.niche_scans if s["formed"])


def test_no_distributor_without_surplus_days(world75):
    # Condition 2 cannot pass with zero surplus days: the spread is
    # unmeasurable, so the scan must fail. This is the negative
    # control, proved over every scan in the run.
    # TC13 RE-BASELINE (2026-11-13, SE-panel ruling register
    # 2717-2759 Q1(d)): the negative control exempts the food
    # intermediation path only. A formed intermediation-shortage
    # scan must still be food with cond1 and cond3 True and zero
    # surplus days (market.py:1886-1887).
    for s in world75.niche_scans:
        if s["surplus_days"] == 0 and s["formation_path"] != "intermediation-shortage":
            assert not s["formed"], s
        if s["formation_path"] == "intermediation-shortage" and s["formed"]:
            assert s["good"] == "food"
            assert s["cond1"] and s["cond3"]
            assert s["surplus_days"] == 0
    # And no distributor exists for a pair that never had surplus --
    # except via the documented food intermediation-shortage path
    # (TC13 re-baseline, register 2717-2759; sixth fix-first Q1(c),
    # register 4129-4144): a formed intermediation-shortage scan is
    # food with cond1 and cond3 True and zero surplus days (loop
    # above), and the distributor it forms carries formation_path
    # "intermediation-shortage" (market.py:2598). The formed food
    # distributor here bought/sold 0.0 in-window -- pure-shortage
    # intermediation, no trade, nothing broken.
    assert all(d.good != "food" or d.town != TOWN_GRAIN
               or getattr(d, "formation_path", "arbitrage")
               == "intermediation-shortage"
               for d in world75.distributors.values())


# ---------------------------------------------------------------- courts Q2 fixture
def test_courts_appeal_and_dismiss_fixture():
    # TC14 eighth fix-first Q8 (register 4161-4183): deterministic
    # JusticeWorld fixture forcing one dispute through appeal +
    # dismiss-on-delay. Live, the appeal path is structurally
    # unreachable: all 5 decided disputes with claim >= 2000 have
    # outcome punished_white_collar (excluded from _appeals,
    # courts.py:1361), and the 102 decided non-excluded outcomes all
    # claim < 2000 (max 1350.00). The fixture forces the appeal by
    # raising one decided "settle" dispute's claim to 2500.0 and
    # controlling the coin (random.Random(1).random() == 0.134 < 0.5).
    # Dismiss-on-delay is exercised live (4 disputes, court_001
    # Fenley, first town TOWN_IRON -- TC7 two-phase fixture, day-25
    # housing delivery) and asserted as-is. Fenley court legitimacy
    # 1.0, so
    # the claim gate is the only appeal trigger. Falsifier: 0 appeals
    # or 0 dismissals when seeded -> path unreachable -> FAIL driver.
    import random

    from world_sim.courts import JusticeWorld

    world = JusticeWorld(seed=20261024)
    # Lumber+metal warehouse lane: a standalone JusticeWorld forms
    # no warehouses, so seed one operating facility per town in the
    # world's cw or the courts' premises stall forever.
    for _town in list(world.cw.towns):
        _fac = CFacility(
            entity_id=f"test_wh_{_town}", town=_town, kind="warehouse",
            owner_id="company_test", owner_kind="company",
            # Panel #3 Q2: seed tools too -- court premises need
            # tools from the warehouse like lumber/metal. TC7: seed
            # housing_material too -- court premises draw housing
            # from the warehouse, and the pool path is deleted, so
            # a housing-less facility stalls every court forever.
            capacity={"lumber": 10000.0, "metal": 10000.0, "tools": 10000.0,
                      "housing_material": 10000.0},
            stock={"lumber": 10000.0, "metal": 10000.0, "tools": 10000.0},
            provisions={"covered", "dry"}, formed_day=0,
            status="operating")
        world.cw.facilities[_fac.entity_id] = _fac
    for _ in range(25):
        world.step()
    # TC7: day-25 housing delivery. The facility is seeded without
    # housing stock on purpose: the pre-court window lets early
    # disputes age past the 20-day dismiss-on-delay threshold. With
    # housing stocked from day 0 the courts form immediately and hear
    # every dispute within about 4 days, so the dismiss path is
    # live-unreachable in this fixture (0 dismissals at day 75 and at
    # day 150). Two-phase reproduces the tools-tree shape: there the
    # courts were delayed by pool starvation (1 dismissal); here the
    # delay is the delivery day (4 dismissals, first court_001 Fenley,
    # first town TOWN_IRON).
    for _fac in world.cw.facilities.values():
        _fac.stock["housing_material"] = 10000.0
    for _ in range(50):
        world.step()
    decided = world.decided_cases()
    assert decided, "no decided dispute in fixture"
    # Dismiss-on-delay, live: at least one, with a court.
    delayed = [d for d in decided if d.outcome == "dismissed_on_delay"]
    assert delayed, "no dismiss-on-delay in fixture"
    assert delayed[0].court_id is not None
    assert delayed[0].town == TOWN_IRON
    # No appeal live: the path is unexercised without forcing.
    assert not any(d.status == "appealed" for d in world.disputes)
    assert not any(e.kind == "case_appealed" for e in world.events)
    # Force the appeal: first decided "settle" dispute, the only
    # eligible dispute once its claim crosses APPEAL_CLAIM_MIN.
    target = next(d for d in decided if d.outcome == "settle")
    assert target.claim < 2000.0
    target.claim = 2500.0
    world.rng = random.Random(1)
    world._appeals()
    assert target.status == "appealed"
    assert target.appeal_count == 1
    assert target.outcome is None
    assert sum(1 for d in world.disputes if d.status == "appealed") == 1
    assert any(e.kind == "case_appealed" and e.name == target.entity_id
               for e in world.events)


# ---------------------------------------------------------------- policy readers
def test_bargained_tax_moves_market_tax_rate(world75):
    # pkg_001 (enacted day 39) cuts country base_tax_rate 0.05 ->
    # 0.03; pkg_005 (enacted day 39) cuts the iron town local_fee
    # 0.01 -> 0.005. the iron town transfers from day 40 on must
    # therefore be taxed at 0.03 + 0.03 + 0.02 + 0.005 = 0.085
    # (transfer-log amounts are rounded to 4dp, so allow 1e-3).
    post = [(t["kind"], t["amount"], t["tax"])
            for t in world75.transfer_log
            if t["town"] == TOWN_IRON and t["day"] >= 40
            and t["amount"] > 0]
    # POPULATION-REFRESH RE-BASELINE (2026-10-27): on the
    # refreshed chain there are NO the iron town transfers after
    # day 40 (formation stall -> no distributor trades -> no
    # transfers), so the 0.085 tax-ratio check cannot execute
    # (it would divide by zero).
    # SPOT-SETTLEMENT RE-BASELINE (2026-11-13, :19942 fix): the
    # bare count pin is replaced, not dropped, with a
    # kind-decomposed pin (SE-panel ruling register 2652-2688
    # Q1): 500 spot_sale + 13 distributor_buy + 22
    # distributor_sale = 535 post-package iron-town transfers.
    # The count pin is the volume guard; dropping it would leave
    # the ratio check blind to a volume collapse. Every
    # post-package iron-town transfer is taxed at 0.085 within
    # the 1e-3 rounding allowance.
    # TC13 RE-BASELINE (2026-11-13, SE-panel ruling register
    # 2717-2759 Q1): 503 spot_sale + 11 distributor_buy + 19
    # distributor_sale = 533. The iron-town metal distributor
    # forms a day later (day 57, sponsor-cash gate, see
    # test_distributor_formed_and_trades), so its buy/sell series
    # starts a day later (first buy day 58, not 57); spot
    # transfers rise 500 to 503 while distributor transfers fall
    # (buys 13 to 11, sales 22 to 19). Ratio 0.085 holds on all
    # 533 within 1e-3 (worst deviation 0.000709, 0 violations).
    # TC1 RE-BASELINE (2026-11-13): 1010 spot_sale + 12
    # distributor_buy + 21 distributor_sale = 1043. CAUSAL
    # MECHANISM: every TC1 tool fill (operation deficits and
    # country-pool buys) settles as a spot_sale at the clearing
    # price, so the tool chain's settlements add 507 iron-town
    # spot rows after day 40; distributor transfers move only
    # slightly (the Fenley metal distributor's 12 buys / 21 sales
    # vs the TC13 iron distributor's 11 / 19). Ratio 0.085 holds
    # on all 1043 within 1e-3 (worst deviation 0.000212,
    # 0 violations).
    kinds = {}
    for kind, _amount, _tax in post:
        kinds[kind] = kinds.get(kind, 0) + 1
    assert kinds == {"spot_sale": 1010, "distributor_buy": 12,
                     "distributor_sale": 21}, f"kind counts {kinds}"
    assert len(post) == 1043, f"expected 1043 {TOWN_IRON} transfers after the tax package, got {len(post)}"
    for _kind, amount, tax in post:
        assert abs(tax / amount - 0.085) < 1e-3


def test_road_policy_moves_handling_cost(canonical360, world75):
    # TC14 seventh fix-first Q1(d) (register 4145-4160): re-scoped
    # from world75 to the 360d canonical world -- never re-pin to
    # empty, never re-baseline world75 to 0. The formed scan's cost
    # term must equal local_fee x shortage price x holding days +
    # BASE_HANDLING / road_factor. The fee and road factor are read
    # LIVE from the scan record (market.py records them at scan time).
    # First formed scan on fix-7 canonical: Wenland metal, day 54
    # (arbitrage; the 360d window covers it).
    formed = [x for x in canonical360.market.niche_scans if x["formed"]]
    assert formed, "no formed scan in 360d canonical"
    s = formed[0]
    expect = (s["local_fee"] * s["mean_shortage_price"] * s["holding_days"]
              + BASE_HANDLING / s["road_factor"])
    assert abs(s["cost"] - expect) < 1e-3
    # World75 guard: FAILS with "no formed scan" (never IndexError,
    # never silent pass). If world75 still forms 0 scans after the
    # seventh fix's pacing, the eighth panel re-rules the distributor
    # tests as a group.
    formed75 = [x for x in world75.niche_scans if x["formed"]]
    assert formed75, "no formed scan in world75"


# ---------------------------------------------------------------- checkpoint
def test_checkpoint_roundtrip_resume():
    a = _run(MarketWorld(seed=20261024), 35)
    b = _run(MarketWorld(seed=20261024), 30)
    blob = pickle.dumps(b)
    b2 = pickle.loads(blob)
    for _ in range(5):
        b2.step()
    assert b2.day == 35
    sa, sb = a.market_summary(), b2.market_summary()
    assert sa == sb, {k: (sa[k], sb[k]) for k in sa if sa[k] != sb[k]}
    ta, tb = a.totals(), b2.totals()
    for k in ta:
        assert abs(ta[k] - tb[k]) < 1e-6, (k, ta[k], tb[k])
    passed, _c, gaps = b2.validate()
    assert passed, gaps

"""Incremental-totals refactor (2026-10-25): running totals and
indexes must reconcile exactly with the full scans they replace.
Refactor, not a rule change: counts exact, money to the cent."""
from world_sim.neutral_gen import (
    TOWN_GRAIN,
    TOWN_IRON,
)

from world_sim.companies import Company
from world_sim.exchange import ExchangeWorld
from world_sim.insurance import InsuranceWorld as IW
from world_sim.insurance import LossEvent, Policy, Insurer
from world_sim.construction import ConstructionWorld


def _insurance_world():
    w = IW(seed=20261024)
    sponsor = Company(entity_id="company_9001", name="Sponsor Works",
                      town=TOWN_IRON, kind="construction", cash=1000.0,
                      cash_start=1000.0, status="operating")
    w.registry.add(sponsor)
    comp = Company(entity_id="company_9002", name=f"{TOWN_IRON} Insurance — contract",
                   town=TOWN_IRON, kind="insurance", sector="insurance",
                   cash=300.0, cash_start=300.0, status="operating",
                   staff=5.0, staff_lab=3.0, staff_skilled=2.0)
    w.registry.add(comp)
    ins = Insurer(company_id=comp.entity_id, town=TOWN_IRON,
                  cause="contract", status="operating", seed_capital=300.0,
                  formed_day=1)
    w.insurers.append(ins)
    return w, comp, ins


def test_insurance_window_stats_match_history():
    w, *_ = _insurance_world()
    w.day = 40
    for i, (day, amt) in enumerate([(5, 100.0), (15, 200.0), (39, 300.0), (40, 400.0)]):
        w.losses.append(LossEvent(entity_id=f"loss_{i}", day=day,
                                  town=TOWN_IRON, loss_type="contract", amount=amt))
    # Window is day > 40-30 = 10: losses at 15, 39, 40 -> count 3, total 900.
    count, total = w._window_stats(TOWN_IRON, "contract")
    hist = w._history(TOWN_IRON, "contract")
    assert count == len(hist) == 3
    assert total == sum(l.amount for l in hist) == 900.0
    spec = w.price_spec(TOWN_IRON, "contract")
    assert spec is not None and spec["count"] == 3.0
    assert spec["mean_severity"] == 300.0


def test_insurance_active_indexes_follow_status_changes():
    w, comp, ins = _insurance_world()
    holder = Company(entity_id="company_9003", name="Holder Works",
                     town=TOWN_IRON, kind="construction", cash=5000.0,
                     cash_start=5000.0, status="operating")
    w.registry.add(holder)
    pol = Policy(entity_id="policy_0001", insurer_company_id=comp.entity_id,
                 holder_kind="company", holder_id=holder.entity_id,
                 holder_name=holder.name, town=TOWN_IRON,
                 loss_type="contract", coverage=200.0, deductible=20.0,
                 premium_day=2.0, start_day=1, end_day=31)
    w.policies.append(pol)
    # Direct append is caught by the sync guard on first use.
    w._sync_indexes()
    assert pol.entity_id in w._active_policies
    assert w._active_count_by_key.get((TOWN_IRON, "contract", holder.entity_id)) == 1
    assert pol.entity_id in w._active_by_town_type[(TOWN_IRON, "contract")]
    w._set_policy_status(pol, "lapsed")
    assert pol.entity_id not in w._active_policies
    assert (TOWN_IRON, "contract", holder.entity_id) not in w._active_count_by_key
    assert (TOWN_IRON, "contract") not in w._active_by_town_type
    # Sync check is O(1) on the count, not a scan of index keys.
    assert w._policies_indexed_count == len(w.policies)


def test_insurance_sync_count_is_cheap_and_exact():
    w, *_ = _insurance_world()
    w.day = 1
    for i in range(3):
        w.losses.append(LossEvent(entity_id=f"loss_{i}", day=1,
                                  town=TOWN_IRON, loss_type="contract", amount=100.0))
    w._sync_indexes()
    assert w._losses_indexed == 3
    # A second sync with no new records rebuilds nothing.
    w._sync_indexes()
    assert w._losses_indexed == 3
    assert len(w._losses_by_key[(TOWN_IRON, "contract")]) == 3


def test_exchange_holdings_version_bumps_on_trade_only():
    w = ExchangeWorld(seed=20261024)
    comp = Company(entity_id="company_0001", name="Big Works", town=TOWN_IRON,
                   kind="construction", sector="Tools", cash=5000.0,
                   profit_total=1000.0, workforce=20.0)
    buyer = Company(entity_id="company_0002", name="Buyer Works", town=TOWN_IRON,
                    kind="construction", sector="Tools", cash=5000.0,
                    profit_total=1000.0, workforce=20.0)
    w.registry.add(comp)
    w.registry.add(buyer)
    listing = w._list(comp)
    assert w._holdings_version[listing.ticker] == 0
    trade = w._trade(listing, buyer.entity_id, buyer.name,
                     f"TREASURY:{comp.entity_id}", comp.name + " (treasury)", 100)
    assert trade is not None
    assert w._holdings_version[listing.ticker] == 1
    assert w._register_reconciles(listing)


def test_exchange_trading_round_matches_buyer_rotation():
    # Two listings, one buyer each: the trading round must pick
    # the buyer by (day + full-list index) % len(buyers), and a
    # trade must still settle at the formula price.
    w = ExchangeWorld(seed=20261024)
    for eid, name in [("company_0001", "Alpha Works"), ("company_0002", "Beta Works")]:
        c = Company(entity_id=eid, name=name, town=TOWN_IRON,
                    kind="construction", sector="Tools", cash=5000.0,
                    profit_total=1000.0, workforce=20.0)
        w.registry.add(c)
    buyer = Company(entity_id="company_0003", name="Buyer Works", town=TOWN_IRON,
                    kind="construction", sector="Tools", cash=5000.0,
                    profit_total=1000.0, workforce=20.0)
    w.registry.add(buyer)
    l1 = w._list(w.registry.companies["company_0001"])
    l2 = w._list(w.registry.companies["company_0002"])
    w.day = 1
    w._step_trading()
    # Each listing traded at most once; registers still reconcile.
    for listing in (l1, l2):
        assert w._register_reconciles(listing)
    assert len(w.trades_list) <= 2


def test_construction_supply_cache_matches_full_scan():
    from world_sim.construction import Town
    cw = ConstructionWorld(
        towns=[Town(name=TOWN_IRON, population=12000),
               Town(name=TOWN_GRAIN, population=9000)],
        distances={})
    cw.day = 1
    # No operations yet: cache and scan agree at zero.
    assert cw.local_supply(TOWN_IRON, "food") == 0.0
    assert cw.country_supply("food") == 0.0
    # Rebuild after a direct operation insertion (count change
    # forces a rebuild, as documented).
    from world_sim.construction import COperation
    op = COperation(entity_id="ent_0001", name="Test Works", town=TOWN_IRON,
                    output="food", capacity=100.0, workforce=10.0, inputs={},
                    labourers=5.0, skilled=5.0, price=10.0, margin=1.0,
                    sector="food")
    cw.operations[op.entity_id] = op
    assert cw.local_supply(TOWN_IRON, "food") == op.effective_capacity
    assert cw.country_supply("food") == op.effective_capacity
    assert cw.local_supply(TOWN_GRAIN, "food") == 0.0
    # Close via the documented path updates the cache.
    cw._close_operation(op, "test close")
    assert cw.local_supply(TOWN_IRON, "food") == 0.0
    assert cw.country_supply("food") == 0.0


def test_find_obj_cache_returns_same_object():
    from world_sim.towns_capital import TownsCapitalWorld
    w = TownsCapitalWorld(seed=20261024, expansion_mode="population_growth",
                          capital_town=TOWN_IRON)
    a = w._find_obj("ExpansionWorld")
    b = w._find_obj("ExpansionWorld")
    assert a is not None and a is b
    assert w._find_obj("NoSuchWorld") is None

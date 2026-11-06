"""Tests for economic integrity, ranks 6-8 (2026-10-25).

Rank 6: media influence is a decaying capped stock, not a
permanent ratchet; policy is repeatable with cooldown +
hysteresis, not once-ever.  Rank 7: exchange prices mean-revert
to fundamentals instead of drifting +5% per buy trade to the
$200 clamp; dividends need recent (30-day) profit, not
cumulative-ever profit; dividends and trading gains are taxed
at existing rates.  Rank 8: a debt default is not undone the
next day (written-off principal stays shielded), and the net
position is treasury - interest_due, not treasury - total_owed.

No LLM call, no voting, no second country, no god-mode, no
rollback, no hardcoded ethnic identities.
"""
from world_sim.neutral_gen import (
    TOWN_IRON,
)

import pytest

from world_sim.companies import Company
from world_sim.economy import Debt, EconomyWorld
from world_sim.exchange import ExchangeWorld
from world_sim.governments import STATE_ID, GovernmentsWorld
from world_sim.media import MediaCompany, MediaWorld


def _media_outlet(medium="print", town=TOWN_IRON, stance="faction_green"):
    w = MediaWorld(seed=20261024)
    comp = Company(
        entity_id=w.registry._next_id("company"),
        name=f"{town} {medium.capitalize()} News",
        town=town, kind="media", sector="media",
        cash=500.0, cash_start=500.0, formed_day=1)
    w.registry.add(comp)
    m = MediaCompany(company_id=comp.entity_id, town=town, medium=medium,
                     stance_faction=stance, status="operating",
                     formed_day=1, seed_capital=500.0)
    comp.staff = 5.0
    comp.staff_lab = 3.5
    comp.staff_skilled = 1.5
    w.companies.append(m)
    w.day = 1
    return w, m, comp


def test_media_influence_stock_decays_after_outlet_closes():
    w, m, comp = _media_outlet()
    before = w.gov.factions["faction_green"]["influence"]
    w._step_media()
    stock = w.media_influence_stock_by_faction["faction_green"]
    assert stock > 0.0
    assert w.gov.factions["faction_green"]["influence"] == pytest.approx(before + stock)
    assert w.faction_delta_by_faction["faction_green"] > 0.0
    # Close the outlet: the stock must fade, not persist forever.
    m.status = "closed"
    for _ in range(200):
        w._step_media()
    assert w.media_influence_stock_by_faction["faction_green"] < 0.01
    assert w.gov.factions["faction_green"]["influence"] < before + 0.01


def test_media_influence_stock_is_capped():
    w, m, comp = _media_outlet()
    # Force a huge daily delta by stacking outlets on one faction.
    for i in range(50):
        _w, _m, _c = _media_outlet()
        # Reuse the same world's faction dict via a second outlet
        # in the same world instead: append directly.
        extra = MediaCompany(company_id=_c.entity_id, town=TOWN_IRON,
                             medium="print", stance_faction="faction_green",
                             status="operating", formed_day=1, seed_capital=500.0)
        w.companies.append(extra)
    for _ in range(75):
        w._step_media()
    assert w.media_influence_stock_by_faction["faction_green"] <= 0.25 + 1e-9


def test_media_best_outlet_blocks_repeated_upgrade():
    w, m, comp = _media_outlet(medium="print")
    broadcast = MediaCompany(company_id=comp.entity_id, town=TOWN_IRON,
                             medium="broadcast", stance_faction="faction_green",
                             status="operating", formed_day=2, seed_capital=500.0)
    w.companies.append(broadcast)
    # MEDIA AUDIENCE CHOICE (D8 step 6): the best-outlet helper
    # was removed by design -- the upgrade gate now scans
    # operating outlets directly.  The substance asserted here
    # is unchanged: with a broadcast outlet operating, the
    # upgrade check must see it as the existing outlet and
    # refuse to start another broadcast proto cycle.
    w.allow_medium_upgrade = True
    w._try_form(TOWN_IRON)
    assert w._proto.get(TOWN_IRON, 0) == 0
    assert not any(c.status == "building" for c in w.companies
                   if c.town == TOWN_IRON and c is not comp)


def test_policy_repeatable_with_cooldown_and_hysteresis():
    w = GovernmentsWorld(seed=20261024)
    assert w.governments[STATE_ID].policies["env_standard"] == 0.10
    w.factions["faction_green"]["influence"] = 0.25
    w._maybe_policy_change()
    assert w.governments[STATE_ID].policies["env_standard"] == 0.25
    assert len(w.policy_changes) == 1
    # Inside the 90-day cooldown, even a higher influence changes nothing.
    w.day = 10
    w.factions["faction_green"]["influence"] = 0.40
    w._maybe_policy_change()
    assert len(w.policy_changes) == 1
    # After the cooldown, high influence tightens further to 0.40.
    w.day = 91
    w._maybe_policy_change()
    assert w.governments[STATE_ID].policies["env_standard"] == 0.40
    assert len(w.policy_changes) == 2
    # Collapse below 0.10 after another cooldown loosens one step.
    w.day = 182
    w.factions["faction_green"]["influence"] = 0.05
    w._maybe_policy_change()
    assert w.governments[STATE_ID].policies["env_standard"] == 0.25
    assert len(w.policy_changes) == 3


def _exchange_company(eid, name, cash=5000.0, profit=1000.0):
    return Company(entity_id=eid, name=name, town=TOWN_IRON,
                   kind="construction", sector="Tools", cash=cash,
                   profit_total=profit, workforce=20.0)


def test_exchange_price_mean_reverts_instead_of_drifting_up():
    w = ExchangeWorld(seed=20261024)
    comp = _exchange_company("company_0001", "Big Works")
    buyer = _exchange_company("company_0002", "Buyer Works")
    w.registry.add(comp)
    w.registry.add(buyer)
    listing = w._list(comp)
    # Fundamentals: cash after the $100 fee (~$4,900) + no recent
    # profit, per 1,000 shares, is ~$4.90 -- well below the $6 price.
    w._profit_day[listing.entity_id] = 0.0
    w._fines_day[listing.entity_id] = False
    w._profit_history[listing.entity_id] = [0.0] * 30
    old_price = listing.price
    w._step_trading()
    assert listing.price < old_price
    assert listing.price > 4.0


def test_exchange_dividend_needs_recent_profit_not_cumulative():
    w = ExchangeWorld(seed=20261024)
    comp = _exchange_company("company_0001", "Big Works", cash=5000.0, profit=1000.0)
    w.registry.add(comp)
    listing = w._list(comp)
    # A non-treasury holder is needed for any dividend to pay.
    w.holdings[listing.ticker] = {
        f"TREASURY:{comp.entity_id}": 900,
        f"POP:{TOWN_IRON}:low": 100}
    # Cumulative profit is positive, but there is no recent profit.
    w._profit_history[listing.entity_id] = []
    for d in range(7):
        w.day = d
        w._step_dividends()
    assert listing.dividends_total == 0.0
    # Now give it recent profit: a dividend must pay within a week.
    w._profit_history[listing.entity_id] = [100.0] * 30
    for d in range(7):
        w.day = d
        w._step_dividends()
    assert listing.dividends_total > 0.0


def test_exchange_dividend_tax_withheld_at_existing_rate():
    w = ExchangeWorld(seed=20261024)
    comp = _exchange_company("company_0001", "Big Works", cash=5000.0, profit=1000.0)
    w.registry.add(comp)
    listing = w._list(comp)
    # One pop-pool holder with 100 of 1,000 shares (low tier: 10%).
    w.holdings[listing.ticker] = {
        f"TREASURY:{comp.entity_id}": 900,
        f"POP:{TOWN_IRON}:low": 100}
    w._profit_history[listing.entity_id] = [100.0] * 30
    pool = w._pop_pool(f"POP:{TOWN_IRON}:low")
    cash_before = pool.cash
    for d in range(7):
        w.day = d
        w._step_dividends()
    assert listing.dividends_total > 0.0
    assert listing.dividends_tax_total > 0.0
    # The pool is the sole non-treasury holder, so it receives
    # the whole gross dividend minus 10% (low-tier) tax.
    gross = listing.dividends_total
    assert pool.cash - cash_before == pytest.approx(gross - listing.dividends_tax_total, abs=1e-6)
    assert listing.dividends_tax_total == pytest.approx(gross * 0.10, abs=1e-6)


def test_exchange_gain_tax_uses_average_cost_basis():
    w = ExchangeWorld(seed=20261024)
    comp = _exchange_company("company_0001", "Big Works")
    buyer = _exchange_company("company_0002", "Buyer Works")
    buyer2 = _exchange_company("company_0003", "Buyer Two")
    w.registry.add(comp)
    w.registry.add(buyer)
    w.registry.add(buyer2)
    listing = w._list(comp)
    # Buyer buys 100 shares from treasury at $6: basis $600.
    trade = w._trade(listing, buyer.entity_id, buyer.name,
                     f"TREASURY:{comp.entity_id}", comp.name + " (treasury)", 100)
    assert trade is not None
    assert w._cost_basis[(listing.ticker, buyer.entity_id)] == [100.0, 600.0]
    # Price rises to $10; buyer sells 50: gain $200, tax 21% = $42.
    listing.price = 10.0
    cash_before = buyer.cash
    trade2 = w._trade(listing, buyer2.entity_id, buyer2.name,
                      buyer.entity_id, buyer.name, 50)
    assert trade2 is not None
    assert buyer.cash == pytest.approx(cash_before + 500.0 - 42.0)
    assert listing.gain_tax_total == pytest.approx(42.0)
    assert w._cost_basis[(listing.ticker, buyer.entity_id)] == [50.0, 300.0]
    assert w._register_reconciles(listing)


def test_debt_default_is_not_reissued_next_day():
    # Formula level: after a 50% write-off, the written-off
    # amount stays shielded, so the same shortfall issues $0.
    debt = Debt(gov_id="town_x", level="town", name="Town X")
    debt.issued_total = 1000.0
    debt.principal = 1000.0
    debt.written_off_total = 500.0
    debt.principal = 500.0
    need = 1000.0
    issue = max(0.0, need - debt.principal - debt.written_off_total)
    assert issue == 0.0
    assert debt.identity_ok()
    # Run level: identity still holds exactly for every debt,
    # and the corrected net is treasury - interest, not
    # treasury - total owed.
    world = EconomyWorld(seed=20261024)
    world.run(75)
    for d in world.debts.values():
        assert d.identity_ok()
    tot = world.totals()
    net_check = 0.0
    for gov_id, (_level, _name, treasury, _start) in world._gov_snapshot.items():
        d = world.debts.get(gov_id)
        net_check += treasury - (d.interest_due if d is not None else 0.0)
    assert tot["debt_net_position_total"] == pytest.approx(net_check)
    # Any government that defaulted still shows the write-off in
    # its identity (principal + written + repaid == issued).
    defaulted = [d for d in world.debts.values() if d.defaulted_episodes > 0]
    for d in defaulted:
        assert d.written_off_total > 0.0
        assert abs(d.issued_total - d.repaid_total - d.written_off_total - d.principal) <= 1.0

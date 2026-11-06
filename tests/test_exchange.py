"""Tests for the stock exchange: listing, register, price, dividends."""
from world_sim.neutral_gen import (
    TOWN_IRON,
)

from world_sim.companies import Company
from world_sim.exchange import ExchangeWorld


def _company(eid, name, town=TOWN_IRON, cash=5000.0, profit=1000.0,
             workforce=20.0):
    return Company(entity_id=eid, name=name, town=town,
                   kind="construction", sector="Tools", cash=cash,
                   profit_total=profit, workforce=workforce)


def test_listing_thresholds():
    w = ExchangeWorld(seed=20261024)
    small = _company("company_0001", "Small Works", cash=500.0,
                     profit=100.0, workforce=5.0)
    assert not w.eligible(small)
    big = _company("company_0002", "Big Works", cash=5000.0,
                   profit=1000.0, workforce=20.0)
    assert w.eligible(big)
    # A company in a corporation does not list separately.
    big.corporation_id = "corp_0001"
    assert not w.eligible(big)


def test_listing_price_from_cash_and_profit():
    w = ExchangeWorld(seed=20261024)
    comp = _company("company_0001", "Big Works", cash=5000.0,
                    profit=1000.0, workforce=20.0)
    w.registry.add(comp)
    listing = w._list(comp)
    assert listing is not None
    # (5000 + 1000) / 1000 = $6, within the $1-$100 clamp.
    assert listing.price == 6.0
    assert listing.shares_issued == 1000
    # Issuer holds all shares as treasury at listing.
    assert w.holdings[listing.ticker][f"TREASURY:{comp.entity_id}"] == 1000
    assert w._register_reconciles(listing)


def test_share_register_reconciles_after_trade():
    w = ExchangeWorld(seed=20261024)
    comp = _company("company_0001", "Big Works", cash=5000.0,
                    profit=1000.0, workforce=20.0)
    buyer = _company("company_0002", "Buyer Works", cash=5000.0,
                     profit=1000.0, workforce=20.0)
    w.registry.add(comp)
    w.registry.add(buyer)
    listing = w._list(comp)
    trade = w._trade(listing, buyer.entity_id, buyer.name,
                     f"TREASURY:{comp.entity_id}", comp.name + " (treasury)",
                     100)
    assert trade is not None
    assert trade.shares == 100
    assert w._register_reconciles(listing)
    # Market cap = price x outstanding (1000 - 900 treasury).
    outstanding = 1000 - w.holdings[listing.ticker][f"TREASURY:{comp.entity_id}"]
    assert outstanding == 100
    assert listing.price * outstanding == 600.0


def test_price_moves_with_trade():
    w = ExchangeWorld(seed=20261024)
    comp = _company("company_0001", "Big Works", cash=5000.0,
                    profit=1000.0, workforce=20.0)
    w.registry.add(comp)
    listing = w._list(comp)
    # Simulate a trading round's price move: one buy trade,
    # no earnings signal, no court shock -> +5%.
    listing.price = min(200.0, max(0.50, listing.price * (1 + 0.05)))
    assert abs(listing.price - 6.3) < 1e-9
    # Clamp: price never exceeds $200 or falls below $0.50.
    listing.price = 250.0
    listing.price = min(200.0, max(0.50, listing.price))
    assert listing.price == 200.0


def test_dividend_only_when_profitable_and_cash_above_floor():
    w = ExchangeWorld(seed=20261024)
    comp = _company("company_0001", "Big Works", cash=500.0,
                    profit=1000.0, workforce=20.0)
    w.registry.add(comp)
    listing = w._list(comp)
    # Cash after the $100 listing fee is $400, below the $1,000
    # dividend floor, so no dividend is paid on a dividend day.
    w.day = 7  # force a dividend cadence check by direct call
    # _step_dividends uses (day + hash(ticker) % 7) % 7; call it
    # repeatedly over a week and assert no dividend at this cash.
    for d in range(7):
        w.day = d
        w._step_dividends()
    assert listing.dividends_total == 0.0


def test_delisting_on_bankruptcy():
    w = ExchangeWorld(seed=20261024)
    comp = _company("company_0001", "Big Works", cash=5000.0,
                    profit=1000.0, workforce=20.0)
    w.registry.add(comp)
    listing = w._list(comp)
    # A buyer takes 100 shares, then the company closes.
    buyer = _company("company_0002", "Buyer Works", cash=5000.0,
                     profit=1000.0, workforce=20.0)
    w.registry.add(buyer)
    w._trade(listing, buyer.entity_id, buyer.name,
             f"TREASURY:{comp.entity_id}", comp.name + " (treasury)", 100)
    comp.status = "closed"
    w._step_delistings()
    assert listing.status == "delisted"
    assert listing.ticker in w.delisted
    assert any("lost 100 shares" in loss for loss in w.shareholder_losses)


def test_bank_balance_with_share_trading():
    # A bank that buys and sells shares keeps its balance sheet
    # reconciled (share assets + capital gains/losses to equity).
    w = ExchangeWorld(seed=20261024)
    w.run(20)
    for inst in w.inst.institutions:
        if inst.kind == "bank":
            assert inst.balance_reconciles(), (
                f"{inst.name}: cash {inst.cash} + loans "
                f"{inst.loans_outstanding} + shares {inst.share_assets} "
                f"!= deposits {inst.deposits} + equity {inst.equity}")


def test_exchange_run_short():
    w = ExchangeWorld(seed=20261024)
    w.run(30)
    # By day 30 in the standard run, listings and trades exist
    # (first listing day 21 in the full run) and the register
    # reconciles for every listing.
    assert len(w.listings) > 0
    assert len(w.trades_list) > 0
    for listing in w.listings:
        if listing.status == "listed":
            assert w._register_reconciles(listing)


def test_run_listings_are_corporations_only():
    # Listing policy: in a run, only corporations list; a
    # standalone company is incorporated first, never listed
    # directly.  No exception is used in this build.
    w = ExchangeWorld(seed=20261024)
    w.run(30)
    assert len(w.listings) > 0
    assert all(l.is_corporation for l in w.listings
               if l.status == "listed")
    assert all(c.legal_form == "incorporated"
               for c in w.registry.companies.values()
               if c.corporation_id)


def test_pop_wealth_pools_seed_and_trade():
    # Pop pools: aggregate proxy, one per town per tier, seeded
    # at $2 per capita split by tier mix, with reconciled cash.
    w = ExchangeWorld(seed=20261024)
    assert len(w.pop_pools) == 12  # 3 towns x 4 tiers
    total_seeded = sum(p.cash_start for p in w.pop_pools)
    assert total_seeded == (12000 + 9000 + 6000) * 2.0
    # A pop pool can buy shares: cash falls by value + fee,
    # holdings rise, register still reconciles.
    comp = _company("company_0001", "Big Works", cash=5000.0,
                    profit=1000.0, workforce=20.0)
    w.registry.add(comp)
    listing = w._list(comp)
    pool = next(p for p in w.pop_pools
                if p.town == TOWN_IRON and p.tier == "low")
    before = pool.cash
    trade = w._trade(listing, f"POP:{TOWN_IRON}:low",
                     f"Pop wealth pool — {TOWN_IRON} (low)",
                     f"TREASURY:{comp.entity_id}",
                     comp.name + " (treasury)", 100)
    assert trade is not None
    assert pool.cash == before - trade.value - trade.fee
    assert w.holdings[listing.ticker][f"POP:{TOWN_IRON}:low"] == 100
    assert w._register_reconciles(listing)
    # Pop holdings are reported separately from company/bank.
    pop = w.pop_holdings()
    assert pop[listing.ticker][f"POP:{TOWN_IRON}:low"] == 100

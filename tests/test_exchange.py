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


def _seed_eligible(w):
    # BA4 remedy 6455 live-branch fixture: margin-mint profit
    # abolished, canonical profit_total max0 listings0 through
    # day360. Disclosed fixture companies (eligible exact:
    # cash5000 profit1000 workforce20) reach incorporation/
    # listing/trading through live writers only.
    seeded = []
    for i in range(6):
        comp = _company(f"fixture_company_{i}",
                        f"fixture_company_{i}")
        assert w.eligible(comp)
        w.registry.add(comp)
        seeded.append(comp)
    assert len(seeded) == 6
    w.step()
    return seeded


def test_exchange_run_short():
    w = ExchangeWorld(seed=20261024)
    w.run(30)
    assert len(w.listings) == 0
    _seed_eligible(w)
    # Listings and trades exist through live incorporation
    # and the register reconciles for every listing.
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
    assert len(w.listings) == 0
    _seed_eligible(w)
    assert len(w.listings) > 0
    assert all(l.is_corporation for l in w.listings
               if l.status == "listed")
    assert all(c.legal_form == "incorporated"
               for c in w.registry.companies.values()
               if c.corporation_id)



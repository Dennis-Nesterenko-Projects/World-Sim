"""Tax incidence settling (register 6139).

Resale kinds exempt in _transfer, final successor retail taxed
once buyer-borne at the live rate, and the validator recomputes
both from charge-time tier inputs with its own kind set. Forced
fixtures carry the forms live runs cannot reach (distributor_sale
never fires live, cash binds only here); the live F5 runs in proof
carry existence. No build literal enters: rates come from the
fixture snapshot, figures reconcile against the same fixture.
"""
from types import SimpleNamespace as NS

import pytest

from world_sim.construction import CFacility
from world_sim.market import MarketWorld
from world_sim.neutral_gen import TOWN_IRON

TOL = 1e-6
TOWN = TOWN_IRON
RESALE = ("successor_warehouse_sale", "successor_store_sale",
          "distributor_buy", "distributor_sale")
TAXED = ("spot_sale", "warehouse_sale", "contract_delivery",
         "closure_sale", "food_transfer", "refuse_haul_fee")


class _Gov:
    def __init__(self):
        self.treasury = 0.0
        self.revenue_total = 0.0

    def add_revenue(self, amount):
        self.treasury += amount
        self.revenue_total += amount


def _govs():
    from world_sim.country_registry import default_registry
    entry = default_registry().entry_for_town(TOWN)
    ids = {"country": entry.government_id, "state": entry.state_id,
           "county": entry.town_county[TOWN],
           "town": f"town_{TOWN.lower()}"}
    return ids, {gid: _Gov() for gid in ids.values()}


def _store(fid="store_1", stock=10.0, basis=20.0, good="tools",
           owner="owner_1"):
    f = CFacility(entity_id=fid, town=TOWN, kind="store",
                  owner_id=owner, owner_kind="company",
                  capacity={good: 100.0}, stock={good: stock},
                  status="operating")
    f.bought[good] = stock
    f.cost_basis[good] = basis
    return f


def _market(stores=(), cash=(1000.0, 1000.0), country=0.05,
            town_fee=0.01):
    m = MarketWorld.__new__(MarketWorld)
    m.cw = NS(facilities={f.entity_id: f for f in stores})
    m._init_state()
    m.day = 5
    m._policy_snapshot = {TOWN: {
        "country": country, "state": 0.03, "county": 0.02,
        "town_fee": town_fee, "road_factor": 1.0}}
    fams, budgets = {}, {}
    for i, c in enumerate(cash):
        fid = f"fam_{i:02d}"
        fams[fid] = NS(entity_id=fid, town=TOWN, cash=float(c))
        budgets[fid] = NS(spending_total=0.0, spending_by_kind={})
    house = NS(families=fams, fam=NS(budgets=NS(household=budgets)))
    ids, govs = _govs()
    govw = NS(governments=govs)
    m._find_obj = lambda name: {"HousingWorld": house,
                                "GovernmentsWorld": govw}.get(name)
    m._competence = lambda town: 0.5
    m.base = NS(validate=lambda: (True, [], []))
    m.market_enabled = True
    reg = NS(companies={f.owner_id: NS(cash=0.0) for f in stores})
    return m, reg, house, ids, govs


def _items(demand=100.0):
    return [["household", 7.0, "backlog", ""],
            ["household", float(demand), "today"]]


def _tax_gaps(m):
    _ok, _c, gaps = m.validate()
    return [g for g in gaps if "tax recomputation" in g]


@pytest.mark.parametrize("kind", RESALE)
def test_resale_kinds_exempt_seller_whole(kind):
    m, _r, _h, _ids, govs = _market()
    buyer, seller = NS(cash=500.0), NS(cash=0.0)
    paid, tax = m._transfer(buyer, seller, 200.0, TOWN, kind)
    assert (paid, tax) == (200.0, 0.0)
    assert seller.cash == 200.0 and buyer.cash == 300.0
    assert all(g.treasury == 0.0 for g in govs.values())
    row, = m.transfer_tax_rows
    assert row["tax"] == 0.0 and row["net"] == 200.0
    # Unexempt charge-time tiers still recorded for recomputation.
    assert abs(sum(row["tier_rates"].values()) - 0.11) <= TOL
    assert _tax_gaps(m) == []


@pytest.mark.parametrize("kind", TAXED)
def test_taxed_kinds_keep_withholding_to_own_tiers(kind):
    m, _r, _h, ids, govs = _market()
    buyer, seller = NS(cash=500.0), NS(cash=0.0)
    paid, tax = m._transfer(buyer, seller, 200.0, TOWN, kind)
    assert abs(tax - 200.0 * 0.11) <= TOL
    assert abs(seller.cash - (paid - tax)) <= TOL
    row, = m.transfer_tax_rows
    for level, gid in ids.items():
        assert abs(govs[gid].treasury
                   - 200.0 * row["tier_rates"][level]) <= TOL, level
        assert abs(row["tier_credits"][level]
                   - govs[gid].treasury) <= TOL
    assert row["tier_skipped"] == {}
    assert _tax_gaps(m) == []


def test_successor_off_disables_exemption_anchor():
    # All-off is the pre-successor world exact: legacy
    # distributor_buy lives there and must stay taxed (fd46ed42).
    m, _r, _h, _ids, govs = _market()
    m.cw._successor_off_flag = True
    buyer, seller = NS(cash=500.0), NS(cash=0.0)
    _paid, tax = m._transfer(buyer, seller, 200.0, TOWN,
                             "distributor_buy")
    assert abs(tax - 22.0) <= TOL
    assert m.transfer_tax_rows[0]["exemption_disabled"] is True
    assert _tax_gaps(m) == []


def test_validator_bites_leak_forge_and_taxed_resale():
    m, _r, _h, _ids, _g = _market()
    m._transfer(NS(cash=500.0), NS(cash=0.0), 200.0, TOWN, "spot_sale")
    m._transfer(NS(cash=500.0), NS(cash=0.0), 200.0, TOWN,
                "distributor_buy")
    assert _tax_gaps(m) == []
    spot, resale = m.transfer_tax_rows
    # Quiet zeroing (the census scratch patch): must fail now.
    keep = dict(spot)
    spot.update(tax=0.0, net=200.0, tier_credits={})
    assert _tax_gaps(m)
    spot.update(keep)
    # Forged tier rate.
    spot["tier_rates"] = dict(spot["tier_rates"], country=0.09)
    assert _tax_gaps(m)
    spot.update(keep)
    # Tier credits that do not sum to the tax.
    spot["tier_credits"] = {"country": spot["tax"]}
    spot["tier_credits"]["country"] -= 1.0
    assert _tax_gaps(m)
    spot.update(keep)
    # Resale row taxed anyway: exact-zero assert, not tolerance.
    resale.update(tax=1e-9, net=200.0 - 1e-9,
                  tier_credits={"town": 1e-9})
    assert _tax_gaps(m)


def test_retail_tax_own_tiers_store_net_zero_purchases_base():
    s = _store(stock=10.0, basis=20.0)
    m, reg, house, ids, govs = _market([s])
    assert m._successor_retail(TOWN, "tools", 5, _items(), reg) == 10.0
    row, = m.successor_sales
    assert row["amount"] == 200.0 and abs(row["tax"] - 22.0) <= TOL
    assert reg.companies["owner_1"].cash == 200.0  # store net 0
    for level, gid in ids.items():
        assert abs(govs[gid].treasury
                   - 200.0 * row["tier_rates"][level]) <= TOL, level
    assert abs(sum(g.treasury for g in govs.values())
               - row["tax"]) <= TOL
    # Purchases publish sale value only; tax has its own row kind.
    assert m.household_store_purchases[(TOWN, "store_1")] == 200.0
    assert m.household_store_purchases_by_good[
        (TOWN, "store_1", "tools")] == 200.0
    pay, = m.successor_retail_payments
    assert abs(pay["amount"] - 200.0) <= TOL
    assert abs(pay["tax_amount"] - 22.0) <= TOL
    assert abs(pay["balance_before"] - pay["amount"]
               - pay["balance_mid"]) <= TOL
    assert abs(pay["balance_mid"] - pay["tax_amount"]
               - pay["balance_after"]) <= TOL
    assert _tax_gaps(m) == []
    # Dropped retail tax fails the validator, not just a test.
    row["tax"] = 0.0
    assert _tax_gaps(m)


def test_retail_rate_read_at_sale_time():
    a = _store("store_1", stock=5.0, basis=20.0)
    b = _store("store_2", stock=5.0, basis=20.0, owner="owner_2")
    m, reg, _h, _ids, _g = _market([a])
    m._successor_retail(TOWN, "tools", 5, _items(), reg)
    m.cw.facilities["store_2"] = b
    reg.companies["owner_2"] = NS(cash=0.0)
    m._policy_snapshot[TOWN]["country"] = 0.03  # policy cut
    m._successor_retail(TOWN, "tools", 6, _items(), reg)
    first, second = m.successor_sales
    assert abs(sum(first["tier_rates"].values()) - 0.11) <= TOL
    assert abs(sum(second["tier_rates"].values()) - 0.09) <= TOL
    assert abs(first["tax"] - first["amount"] * 0.11) <= TOL
    assert abs(second["tax"] - second["amount"] * 0.09) <= TOL
    assert _tax_gaps(m) == []  # earlier honest row never flagged


def test_funded_qty_includes_tax_marginal_unit():
    # Cash covers the whole base (10 x 20) but not base + tax:
    # the marginal units stay, nobody goes negative, credit 0.
    s = _store(stock=10.0, basis=20.0)
    m, reg, house, _ids, _g = _market([s], cash=(200.0, 0.0))
    qty = m._successor_retail(TOWN, "tools", 5, _items(), reg)
    assert abs(qty - 200.0 / 22.2) <= TOL
    assert 0.0 <= house.families["fam_00"].cash <= TOL
    ev, = m.successor_unfunded
    assert abs(ev["qty"] - (10.0 - qty)) <= TOL
    row, = m.successor_sales
    assert abs(row["family_debit"] - 200.0) <= TOL
    assert row["amount"] < 200.0 and row["tax"] > 0


def test_distributor_unit_margin_plus_handling_exact():
    # Basis + 0.50 in, no withholding out: +$0.50/unit exact.
    m, _r, _h, _ids, _g = _market()
    buyer, seller = NS(cash=10000.0), NS(cash=0.0)
    basis, qty = 18.90, 100.0
    paid, tax = m._transfer(buyer, seller, qty * (basis + 0.50), TOWN,
                            "successor_store_sale")
    assert tax == 0.0
    assert abs((seller.cash - qty * basis) / qty - 0.50) <= TOL


def test_cash_reader_tax_edge_reconciles_and_bites():
    from world_sim.cash_debit import CashDebitReader
    from world_sim.household_cash import HouseholdCashLedger
    s = _store(stock=10.0, basis=20.0)
    m, reg, _h, _ids, _g = _market([s])
    m._successor_retail(TOWN, "tools", 5, _items(), reg)
    ledger = HouseholdCashLedger()
    for p in m.successor_retail_payments:
        ledger.record_family_to_store(
            5, TOWN, p["facility_id"], p["family_id"], p["amount"],
            p["balance_before"], p["balance_mid"], good="tools")
        ledger.record_family_to_government_tax(
            5, TOWN, p["facility_id"], p["family_id"],
            p["tax_amount"], p["balance_mid"], p["balance_after"],
            good="tools")
    reader = CashDebitReader(ledger, m, None, None)
    reader.step(5)
    assert reader.gaps == [], reader.gaps
    assert reader.maxima["family_to_government_tax_vs_retail_tax"] <= TOL
    assert reader.maxima["family_to_store_vs_store_sales"] <= TOL
    # Tax term dropped from the ledger: reader branch never runs,
    # so assert the row set itself -- the live wrapper test in
    # the retail file pins presence; here a doctored amount must
    # fail the reader loud.
    ledger.debit_rows[-1]["amount"] += 1.0
    ledger.debit_rows[-1]["identity_gap"] = 0.0
    reader2 = CashDebitReader(ledger, m, None, None)
    reader2.step(5)
    assert any("family_to_government_tax" in g for g in reader2.gaps)


def test_legacy_checkpoint_defaults():
    m, _r, _h, _ids, _g = _market()
    del m.transfer_tax_rows
    m._transfer(NS(cash=500.0), NS(cash=0.0), 200.0, TOWN, "spot_sale")
    assert len(m.transfer_tax_rows) == 1
    # Pre-6139 retail row (no tier inputs) is skipped, not gapped.
    s = _store()
    m2, reg, _h2, _i2, _g2 = _market([s])
    m2._successor_retail(TOWN, "tools", 5, _items(), reg)
    for k in ("tier_rates", "tier_credits", "tier_skipped",
              "family_debit"):
        del m2.successor_sales[0][k]
    m2.successor_sales[0]["tax"] = 0.0
    assert _tax_gaps(m2) == []

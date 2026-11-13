"""Tests for the :19942 spot-market lane (spot sales move goods with
no payment; producer margin paid from capital instead).

The lane adds:

- record: per-pair spot settlement rows (MarketWorld.spot_settlements)
  plus per-operation margin rows (CompaniesWorld.spot_margin_rows),
  day-record fields spot_settled_qty / spot_settled_cash /
  spot_settled_tax / spot_seller_received / spot_unpaid_qty, and the
  SpotSettlements.csv / SpotMargin.csv vaults from
  runners/run_dist_contracts.py;
- live reader: MarketWorld.validate() alarms on any settlement
  identity break (cash != received + tax, or unpaid != 0) and on any
  margin identity break (paid != due - on_sold); totals() publishes
  the market_spot_* sums;
- chain step: Phase 3 spot fills to company buyers settle through
  _transfer at the clearing price (kind "spot_sale"); the backbone
  margin booking in CompaniesWorld._merge_day nets the margin on
  units already sold, so a sold unit is paid once, by its buyer;
- closing measurement: on a 360-day run every company-buyer spot
  fill settles, unpaid is 0.0 within 1e-6, and margin paid from
  capital plus margin on sold equals margin due within 1e-6.

Step order (proved live by the builder's probe on the canonical
composite): CompaniesWorld._merge_day runs BEFORE MarketWorld's
market day each day, so a booking nets the sales visible at booking
time: yesterday's. The one-day lag is the design's timing, not a
defect, and test_margin_netting_uses_previous_day_sales proves the
observable consequence.

revenue_total treatment (settled by this lane, build report §2.3):
spot receipts are NOT added to revenue_total. _transfer is cash-only
by design (zero revenue_total hits in market.py) and contract
-delivery receipts get the same treatment today, so spot matches the
existing precedent; the bracket base (profit_total) is driven only
by _levy_taxes profit-day inputs, so spot receipts never enter it.
Spot dollars are taxed once, at settlement (0.11 market rate); the
netted margin is taxed via _levy_taxes on the netted figure.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest

from world_sim.f5_world import F5World
from world_sim.market import MarketDayRecord, MarketWorld

SEED = 20261024
FIXTURE_DAYS = 90
TOL = 1e-6


@pytest.fixture(scope="module")
def f5_90():
    world = F5World(seed=SEED)
    for _ in range(FIXTURE_DAYS):
        world.step()
    return world


@pytest.fixture(scope="module")
def f5_90_control():
    world = F5World(seed=SEED)
    world.market._spot_settle_off = True
    for _ in range(FIXTURE_DAYS):
        world.step()
    return world


def test_spot_settlement_identity_on_f5_stack(f5_90):
    mkt = f5_90.market
    rows = mkt.spot_settlements
    assert rows, "no company-buyer spot fill settled in 90 days"
    totals = mkt.totals()
    assert totals["market_spot_unpaid_qty"] == pytest.approx(0.0, abs=TOL)
    assert totals["market_spot_settled_qty"] == pytest.approx(
        sum(float(r["qty"]) for r in rows if float(r["amount_paid"]) > 0),
        abs=TOL)
    # Recomputed from the rows alone: cash == received + tax.
    cash = sum(float(r["amount_paid"]) for r in rows)
    recv = sum(float(r["seller_received"]) for r in rows)
    tax = sum(float(r["tax"]) for r in rows)
    assert cash == pytest.approx(recv + tax, abs=TOL)
    assert totals["market_spot_settled_cash"] == pytest.approx(cash, abs=TOL)
    assert totals["market_spot_settled_tax"] == pytest.approx(tax, abs=TOL)
    assert totals["market_spot_seller_received"] == pytest.approx(
        recv, abs=TOL)
    _, _, gaps = mkt.validate()
    assert not any("spot settlement" in g for g in gaps)


def test_spot_margin_identity_on_f5_stack(f5_90):
    comp = f5_90.fertility._find_obj("CompaniesWorld")
    rows = comp.spot_margin_rows
    assert rows, "no margin row booked in 90 days"
    worst = 0.0
    for r in rows:
        gap = abs(float(r["margin_paid_from_capital"])
                  - (float(r["margin_due"]) - float(r["margin_on_sold"])))
        worst = max(worst, gap)
    assert worst <= TOL
    assert any(float(r["margin_on_sold"]) > 0 for r in rows), \
        "no margin on sold units netted in 90 days"
    _, _, gaps = f5_90.market.validate()
    assert not any("spot margin" in g for g in gaps)


def test_spot_sale_moves_cash_through_transfer_log(f5_90):
    mkt = f5_90.market
    log = [e for e in mkt.transfer_log if e["kind"] == "spot_sale"]
    assert log, "no spot_sale transfer logged in 90 days"
    assert len(log) == len(mkt.spot_settlements)
    # The log rounds amounts to 4dp; a sample row must match one.
    row = mkt.spot_settlements[0]
    assert any(abs(float(e["amount"]) - float(row["amount_paid"])) <= 5e-5
               and e["day"] == row["day"] for e in log)
    assert row["buyer_id"] != "household"
    assert float(row["amount_paid"]) > 0.0
    # Tax is a positive share of the gross, below it (the total
    # rate is 0.11 by default but policy packages may move it).
    assert 0.0 < float(row["tax"]) < float(row["amount_paid"])


def test_margin_netting_uses_previous_day_sales(f5_90):
    mkt = f5_90.market
    comp = f5_90.fertility._find_obj("CompaniesWorld")
    sold = dict(mkt.spot_sold_by_op)
    assert sold, "no spot-sold qty recorded in 90 days"
    by_day_op = {(int(r["day"]), str(r["operation_id"])): r
                 for r in comp.spot_margin_rows}
    checked = 0
    skipped = 0
    for (day, op_id), qty in sorted(sold.items()):
        if day + 1 > FIXTURE_DAYS:
            continue
        nxt = by_day_op.get((day + 1, op_id))
        if nxt is None:
            # The operation stopped being margin-booked (closed or
            # company gone) before the next day's merge: nothing to
            # net against, so nothing checkable here.
            skipped += 1
            continue
        assert float(nxt["sold_qty"]) == pytest.approx(qty, abs=TOL)
        checked += 1
    assert checked > 0, "no next-day margin row checked"
    assert checked + skipped == sum(
        1 for (day, _op) in sold if day + 1 <= FIXTURE_DAYS)


def test_pre_fix_control_shows_unpaid_and_full_margin(f5_90_control):
    mkt = f5_90_control.market
    rows = mkt.spot_settlements
    assert rows, "no company-buyer spot fill in 90 control days"
    assert all(float(r["amount_paid"]) == 0.0 for r in rows)
    totals = mkt.totals()
    assert totals["market_spot_unpaid_qty"] > 0.0
    assert totals["market_spot_settled_cash"] == pytest.approx(0.0, abs=TOL)
    comp = f5_90_control.fertility._find_obj("CompaniesWorld")
    mrows = comp.spot_margin_rows
    assert mrows, "no margin row booked in 90 control days"
    assert all(float(r["margin_on_sold"]) == 0.0 for r in mrows)
    for r in mrows:
        assert float(r["margin_paid_from_capital"]) == pytest.approx(
            float(r["margin_due"]), abs=TOL)
    _, _, gaps = mkt.validate()
    assert any("spot settlement" in g for g in gaps)


def test_tamper_spot_amount_fails_settlement_identity():
    mkt = MarketWorld(seed=SEED)
    mkt.day_records.append(MarketDayRecord(
        day=1, town="Fenley", good="metal",
        spot_settled_qty=5.0, spot_settled_cash=44.53119912375654,
        spot_settled_tax=4.788431903613219,
        spot_seller_received=38.74276722014332, spot_unpaid_qty=0.0))
    _, _, gaps = mkt.validate()
    assert any("spot settlement" in g and "Fenley" in g and "metal" in g
               for g in gaps)


def test_tamper_margin_row_fails_margin_identity():
    mkt = MarketWorld(seed=SEED)
    mkt.cw.spot_margin_rows = [{
        "day": 2, "operation_id": "ent_fenley_metal_2", "town": "Fenley",
        "output_basis": "capacity", "margin_rate": 1.0,
        "margin_due": 100.0, "sold_qty": 5.0, "margin_on_sold": 5.0,
        "margin_paid_from_capital": 96.0}]
    _, _, gaps = mkt.validate()
    assert any("spot margin" in g and "ent_fenley_metal_2" in g
               for g in gaps)


def test_household_shadow_unchanged(f5_90):
    mkt = f5_90.market
    assert not any(r["buyer_id"] == "household"
                   for r in mkt.spot_settlements)
    assert mkt.mkt_shadow_total > 0.0
    shadow = sum(float(r.shadow_expenditure) for r in mkt.day_records)
    assert shadow > 0.0
    assert mkt.totals()["market_spot_unpaid_qty"] == pytest.approx(
        0.0, abs=TOL)


def test_spot_settle_flag_defaults_off():
    mkt = MarketWorld(seed=SEED)
    assert mkt._spot_settle_off is False
    mkt.step()
    assert mkt._spot_settle_off is False

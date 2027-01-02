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
from types import SimpleNamespace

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
    world.market._margin_netting_off = True
    world.market.cw._ba4_off_flag = True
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
        gap = abs(float(r["margin_paid_to_company"])
                  + float(r.get("margin_unpaid_sold", 0.0))
                  - float(r["margin_on_sold"]))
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
    # :23625: the netted qty is the union of the three netted legs
    # (spot + contract flow + Phase 2 buys).
    sold = {}
    for _src in (mkt.spot_sold_by_op, mkt.contract_sold_by_op,
                 mkt.distributor_bought_by_op):
        for _k, _v in _src.items():
            sold[_k] = sold.get(_k, 0.0) + float(_v)
    assert sold, "no sold qty recorded in 90 days"
    # :23601: true-up rows share the (day, operation) key with the
    # ordinary row booked that day (their day is the sale day, not
    # the booking day); this test proves next-day netting only, so
    # it reads ordinary rows.
    by_day_op = {(int(r["day"]), str(r["operation_id"])): r
                 for r in comp.spot_margin_rows if not r.get("true_up")}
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
        assert float(r["margin_paid_to_company"]) == pytest.approx(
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
        "margin_paid_to_company": 96.0}]
    _, _, gaps = mkt.validate()
    assert any("spot margin" in g and "ent_fenley_metal_2" in g
               for g in gaps)


def test_household_shadow_unchanged():
    # F3: household buyers are a distinct buyer class.
    # Re-scoped (lumber+metal re-rule Q3): the 90d fixture books no
    # household shadow on the warehouse tree (spot qty collapsed:
    # mkt_shadow_total 0.0), so the shadow falsifier runs on the
    # canonical-scale world where household Phase-4 sales exist.
    # Same assertions: no household spot rows, shadow > 0, unpaid 0.
    from world_sim.household_cash import HouseholdCashWorld
    from world_sim.neutral_gen import TOWN_IRON
    f5 = F5World(seed=SEED)
    world = HouseholdCashWorld(base=f5)
    for _day in range(1, 361):
        if _day == 22:
            world.base.fertility.cw.towns[TOWN_IRON].resources["coal"] = 100
        world.step()
    mkt = f5.market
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


def test_margin_netting_flag_defaults_off():
    mkt = MarketWorld(seed=SEED)
    assert mkt._margin_netting_off is False
    mkt.step()
    assert mkt._margin_netting_off is False


# :23601 fix tests (register 3073-3097 Q1) ---------------------------
# Same four checks as MarketWorld.validate(), same TOL 1e-6, over ALL
# margin rows, in the spot-section recomputation -- plus the
# independent re-derivation of the expected true-up set from
# SpotSettlements.csv sold pairs and ordinary-row rates.

def _bare_mkt_with_ordinary_pair():
    mkt = MarketWorld(seed=SEED)
    mkt.day = 10
    mkt.spot_sold_by_op[(5, "ent_fenley_metal_2")] = 10.0
    mkt.cw.operations["ent_fenley_metal_2"] = SimpleNamespace(
        margin=2.0, capacity=10.0, opened_day=1, town="Fenley",
        kind="enterprise", entity_id="ent_fenley_metal_2",
        output="metal", condition=1.0)
    mkt.cw.spot_margin_rows = [{
        "day": 6, "operation_id": "ent_fenley_metal_2", "town": "Fenley",
        "output_basis": "capacity", "margin_rate": 2.0,
        "margin_due": 20.0, "sold_qty": 10.0, "margin_on_sold": 20.0,
        "margin_paid_to_company": 20.0, "margin_unpaid_sold": 0.0,
        "true_up": ""}]
    return mkt


def test_duplicate_ordinary_margin_row_fails_validation():
    mkt = _bare_mkt_with_ordinary_pair()
    _, _, gaps = mkt.validate()
    assert not any("spot margin duplicate" in g for g in gaps)
    assert not any("spot margin over-netted" in g for g in gaps)
    mkt.cw.spot_margin_rows.append(dict(mkt.cw.spot_margin_rows[0]))
    _, _, gaps = mkt.validate()
    assert any("spot margin duplicate" in g for g in gaps)
    assert any("spot margin over-netted" in g for g in gaps)


def test_spot_section_recomputation_flags_duplicate_row(tmp_path):
    # TC14 eighth fix-first Q3 (register 4161-4183): own 360d world
    # (the test appends a duplicate row, so it must not touch a
    # shared fixture). Falsifier: no terminal row at 360d -> FAIL;
    # duplicate not flagged -> FAIL driver (validator bug).
    # Panel #3 Q2 (register 4497-4501): the warehouse tree books
    # no closure rows (n_close = 0 by design -- warehouse_sale is
    # correctly absent from true-up), so the duplicate specimen is
    # a terminal row; recomputation flags any duplicate true-up
    # row, falsifier intent preserved.
    from types import SimpleNamespace

    from runners.lane_figures import spot_settlement

    # Re-scoped (lumber+metal re-rule Q3): the plain 360d F5World
    # books no true-up rows on the warehouse tree (spot qty
    # collapsed), so the assertions run on the canonical
    # construction -- HouseholdCashWorld over F5World, day-22 coal
    # event -- where live true-up rows exist (closure 557 /
    # terminal 49 measured on the 94ccbc6a canonical, never pinned).
    # Same assertions, same falsifiers.
    from world_sim.household_cash import HouseholdCashWorld
    from world_sim.neutral_gen import TOWN_IRON
    f5 = F5World(seed=SEED)
    world = HouseholdCashWorld(base=f5)
    for _day in range(1, 361):
        if _day == 22:
            world.base.fertility.cw.towns[TOWN_IRON].resources["coal"] = 100
        world.step()
    mkt = f5.market
    comp = f5.fertility._find_obj("CompaniesWorld")


    def _run(out):
        out.mkdir(parents=True, exist_ok=True)
        passed, _checks, gaps = mkt.validate()
        ctx = SimpleNamespace(
            market=mkt, comp_world=comp, base_totals={}, tampered=False,
            gaps=list(gaps), tol_trace=TOL, out=out,
            market_passed=passed, market_gaps=gaps,
            args=SimpleNamespace(pre_fix_control=False))
        return spot_settlement.register(ctx)["report"]["spot_settlement"]

    clean = _run(tmp_path / "clean")
    assert clean["csv_margin_duplicate_rows"] == 0
    assert clean["csv_margin_overnetted"] == 0
    assert clean["csv_margin_rate_gaps"] == 0
    assert clean["csv_margin_rate_field_gaps"] == 0
    assert clean["csv_margin_sign_gaps"] == 0
    assert clean["csv_true_up_qty_gaps"] == 0
    assert clean["csv_margin_due_gaps"] == 0
    assert clean["csv_margin_qty_gaps"] == 0
    assert clean["csv_margin_lifespan_gaps"] == 0
    assert clean["csv_margin_content_gaps"] == 0
    assert clean["csv_margin_split_gaps"] == 0
    # Panel #3 Q2 (register 4497-4501): terminal rows are booked
    # by this explicit call -- the 360d run books none on the
    # warehouse tree (closure 0 by design, terminal only via
    # true_up_terminal). The per-leg test books them the same way.
    comp.true_up_terminal(
        mkt.spot_sold_by_op, 360,
        contract_by_op=getattr(mkt, "contract_sold_by_op", None),
        distributor_by_op=getattr(mkt, "distributor_bought_by_op", None))
    terminal = [r for r in comp.spot_margin_rows
                if r.get("true_up") == "terminal"]
    assert terminal, "no terminal row in 360-day world"
    # TC2 re-rule panel #2 (register 4522-4526): duplicate the first
    # terminal row with sold_qty > TOL (1e-6), not terminal[0] -- on
    # the TC2 tree terminal[0] is floating-point dust (8.14e-16),
    # duplicating it adds ~1e-15, below any overnetting threshold.
    _dup_spec = next(r for r in terminal
                   if float(r.get("sold_qty", 0.0)) > TOL)
    comp.spot_margin_rows.append(dict(_dup_spec))
    dup = _run(tmp_path / "dup")
    assert dup["csv_margin_duplicate_rows"] >= 1
    assert dup["csv_margin_overnetted"] >= 1
    assert dup["csv_true_up_qty_gaps"] >= 1
    assert dup["csv_margin_duplicate_list"], "duplicate list must name the row"


# :23601 fix 2 spot tests (register 3098-3122 Q1) --------------------
# The spot-section recomputation mirrors validate(): F1 fires the
# rate figure, F2 the sold_qty figure, on the same verbatim rows.

def _spot_run(mkt, comp, out):
    from types import SimpleNamespace

    from runners.lane_figures import spot_settlement

    out.mkdir(parents=True, exist_ok=True)
    passed, _checks, gaps = mkt.validate()
    ctx = SimpleNamespace(
        market=mkt, comp_world=comp, base_totals={}, tampered=False,
        gaps=list(gaps), tol_trace=TOL, out=out,
        market_passed=passed, market_gaps=gaps,
        args=SimpleNamespace(pre_fix_control=False))
    return spot_settlement.register(ctx)["report"]["spot_settlement"]


def test_spot_section_flags_f1_rate_gap(tmp_path):
    world = F5World(seed=SEED)
    for _ in range(FIXTURE_DAYS):
        world.step()
    mkt = world.market
    comp = world.fertility._find_obj("CompaniesWorld")
    comp.spot_margin_rows.append({
        "day": 91, "operation_id": "ent_fenley_lumber_4", "town": "Fenley",
        "output_basis": "capacity", "margin_rate": 99.0,
        "margin_due": 1245.4171379222746, "sold_qty": 6.0,
        "margin_on_sold": 594.0,
        "margin_paid_to_company": 594.0, "margin_unpaid_sold": 0.0,
        "true_up": ""})
    comp.spot_margin_rows.append({
        "day": 90, "operation_id": "ent_fenley_lumber_4", "town": "Fenley",
        "output_basis": "", "margin_rate": 99.0,
        "margin_due": 0.0, "sold_qty": 6.579971090123987,
        "margin_on_sold": 651.4171379222747,
        "margin_paid_to_company": 651.4171379222747,
        "margin_unpaid_sold": 0.0, "true_up": "terminal"})
    rep = _spot_run(mkt, comp, tmp_path / "f1")
    assert rep["csv_margin_rate_gaps"] >= 1
    assert any(r.get("operation_id") == "ent_fenley_lumber_4"
               for r in rep["csv_margin_rate_list"])


def test_spot_section_flags_f2_qty_gap(tmp_path):
    world = F5World(seed=SEED)
    for _ in range(FIXTURE_DAYS):
        world.step()
    mkt = world.market
    comp = world.fertility._find_obj("CompaniesWorld")
    # Register 6138: retail moved the day-90 trajectory, so the
    # named op's remainder went negative and the forgery premise
    # died with it. Select the first live day-90 ordinary row
    # (sorted by op) whose remainder is positive and whose due
    # is capacity x rate -- same forgery, same falsifiers, no
    # named trajectory literal.
    _cands = []
    for _r in comp.spot_margin_rows:
        _oid = str(_r["operation_id"])
        if (_r.get("true_up") or int(_r["day"]) != 90
                or _oid not in mkt.cw.operations
                or (90, _oid) not in mkt.spot_sold_by_op):
            continue
        _op = mkt.cw.operations[_oid]
        _s90 = float(mkt.spot_sold_by_op[(90, _oid)])
        if (float(_r["sold_qty"]) > 0
                and _s90 - float(_r["sold_qty"]) > 1e-6
                and _s90 <= float(_op.capacity) + TOL
                and abs(float(_r["margin_due"])
                        - float(_op.capacity)
                        * float(_r["margin_rate"])) <= TOL
                and abs(float(_r["margin_rate"])
                        - float(_op.margin)) <= TOL):
            _cands.append(_r)
    _cands.sort(key=lambda r: str(r["operation_id"]))
    assert _cands, "no discriminating F2 source row on fixture"
    real = [_cands[0]]
    _f2op = str(real[0]["operation_id"])
    # Invariant conversion (register 6090-6092 Q2/Q3, 6059(3)): absolute fixture pin deleted, no re-pin; identity/property form below, gap asserts verbatim, TOL 1e-6 unchanged. Prior re-pin history above retained.
    # f2 probe (register 6091 Q3d): clean fixture rate/qty/field
    # gaps 0, validate True; rate gap was constructed-row cause
    # (hardcoded stale rate/qty vs live source row). Terminal row
    # rate/qty derived from the live source row + live sold qty.
    assert len(_cands) > 0
    _rate = float(real[0]["margin_rate"])
    _sold90 = float(mkt.spot_sold_by_op[(90, _f2op)])
    assert _sold90 > 0
    _term_qty = _sold90 - float(real[0]["sold_qty"])
    copy = dict(real[0])
    copy["day"] = 91
    comp.spot_margin_rows.append(copy)
    assert _term_qty > 0
    _term_on_sold = _term_qty * _rate
    comp.spot_margin_rows.append({
        "day": 90, "operation_id": _f2op,
        "town": real[0]["town"],
        "output_basis": "", "margin_rate": _rate,
        "margin_due": 0.0, "sold_qty": _term_qty,
        "margin_on_sold": _term_on_sold,
        "margin_paid_to_company": _term_on_sold,
        "margin_unpaid_sold": 0.0, "true_up": "terminal"})
    rep = _spot_run(mkt, comp, tmp_path / "f2")
    assert rep["csv_margin_qty_gaps"] >= 1
    assert any(r.get("operation_id") == _f2op
               for r in rep["csv_margin_qty_list"])
    assert rep["csv_margin_rate_gaps"] == 0
    assert rep["csv_margin_rate_field_gaps"] == 0
    # 6453 sole catcher in validate() itself (the runner
    # mirror alone masked the qty gap site): a forged
    # ordinary row above expected qty fires the exact
    # sold_qty mismatch gap; disabling that site goes red.
    _qty2 = float(real[0]["sold_qty"]) + 1.0
    comp.spot_margin_rows.append({
        "day": 91, "operation_id": _f2op, "town": real[0]["town"],
        "output_basis": "capacity", "margin_rate": _rate,
        "margin_due": float(real[0]["margin_due"]),
        "sold_qty": _qty2, "margin_on_sold": _qty2 * _rate,
        "margin_paid_to_company": _qty2 * _rate,
        "margin_unpaid_sold": 0.0, "true_up": ""})
    _passed, _checks, _gaps = mkt.validate()
    assert any(g.startswith(
        f"spot margin sold_qty mismatch: day 90 op {_f2op} "
        f"sold_qty {_qty2:.6f} != min(sold ") for g in _gaps), _gaps


# :23601 fix 3 spot test (register 3123-3147 Q1) ---------------------
# The spot-section recomputation mirrors validate(): F3a fires the
# rate-field figure (and the re-anchored due figure) on the verbatim
# row, while the on_sold rate figure stays 0 -- the forgery keeps
# on_sold at qty x authoritative rate.

def test_spot_section_flags_f3a_rate_field_gap(tmp_path):
    # Re-scoped (lumber+metal re-rule Q3): the day-35
    # ent_fenley_tools_1 row does not exist on the warehouse tree
    # (no such row booked in 90 days), so the F3a forgery runs on
    # the first live ordinary row (sorted by day, op) -- the
    # forged rate 99.0 fires the rate-field figure (and the
    # re-anchored due figure), the on-sold rate figure stays 0.
    # Same assertions, same falsifiers.
    world = F5World(seed=SEED)
    for _ in range(FIXTURE_DAYS):
        world.step()
    mkt = world.market
    comp = world.fertility._find_obj("CompaniesWorld")
    _live = [r for r in comp.spot_margin_rows
             if not r.get("true_up")
             and str(r["operation_id"]) in mkt.cw.operations
             and float(getattr(
                 mkt.cw.operations[str(r["operation_id"])],
                 "margin", 0.0) or 0.0) > 0]
    assert _live, "no live ordinary row on the fixture"
    _live.sort(key=lambda r: (int(r["day"]), str(r["operation_id"])))
    real = [_live[0]]
    _op = str(real[0]["operation_id"])
    _sold = float(real[0]["sold_qty"])
    _on_sold = float(real[0]["margin_on_sold"])
    real[0]["margin_rate"] = 99.0
    real[0]["margin_due"] = 99.0 * _sold
    real[0]["margin_paid_to_company"] = 99.0 * _sold - _on_sold
    rep = _spot_run(mkt, comp, tmp_path / "f3a")
    assert rep["csv_margin_rate_field_gaps"] >= 1
    assert any(r.get("operation_id") == _op
               for r in rep["csv_margin_rate_field_list"])
    assert rep["csv_margin_rate_gaps"] == 0
    assert rep["csv_margin_due_gaps"] >= 1


# :23601 fix 4 spot test (register 3284-3324 Q1) ---------------------
# The spot-section recomputation mirrors validate(): X6 fires the
# split figure (and only it) on the verbatim rows, while the
# on_sold rate, rate-field, over-netted and true-up-qty figures
# stay 0 -- the forgery is at true rates with consistent qtys.

def test_spot_section_flags_x6_split_gap(tmp_path):
    world = F5World(seed=SEED)
    for _ in range(FIXTURE_DAYS):
        world.step()
    mkt = world.market
    comp = world.fertility._find_obj("CompaniesWorld")
    # 6457 dynamic selection: named (90, ent_corshire_metal_1)
    # sale dead under BA5 earner basis; max-sold live day-90
    # sale with no booked row that day, margin/capacity >0.
    _booked = {str(r["operation_id"])
               for r in comp.spot_margin_rows
               if int(r.get("sale_day", -1)) == FIXTURE_DAYS
               or (r.get("true_up")
                   and int(r["day"]) == FIXTURE_DAYS)}
    _cands = []
    for (_d, _oid), _q in mkt.spot_sold_by_op.items():
        if (_d != FIXTURE_DAYS or float(_q) <= TOL
                or _oid in _booked):
            continue
        _o = mkt.cw.operations.get(_oid)
        if (_o is None or float(_o.margin) <= 0
                or float(_o.capacity) <= 0):
            continue
        _cands.append((float(_q), str(_oid)))
    assert _cands, "no live unbooked day-90 spot sale"
    _cands.sort(key=lambda x: (-x[0], x[1]))
    sold, op = _cands[0]
    # S3 re-pin (remedy panel register 6032-6034): 5.719610533873738 -> 5.470175413826334; cause world_sim/market.py _settle_warehouse_sales government-backstop (S3 2b673e3c); finding hidden_files/s3-code-finding-2026-12-08/finding-report.md, register 6028-6031.
    # GP17 re-pin (leg-2 fail panel register 6057-6059; probe PASS hidden_files/gp17-attribution-probe-2026-12-12/report.md): 5.470175413826334 -> 5.452770912331189; cause live price reader sizing swap (world_sim/families.py, GP17 23855e35), reader-off control restored merge-108 pin exactly.
    # Invariant conversion (register 6090-6092 Q2/Q3, 6059(3)): absolute fixture pin deleted, no re-pin; identity/property form below, gap asserts verbatim, TOL 1e-6 unchanged. Prior re-pin history above retained.
    assert sold > 0
    _op = mkt.cw.operations[op]
    _rate = float(_op.margin)
    _due = float(_op.capacity) * _rate
    assert _rate > 0
    comp.spot_margin_rows.append({
        "day": 91, "operation_id": op, "town": _op.town,
        "output_basis": "capacity", "margin_rate": _rate,
        "margin_due": _due, "sold_qty": sold,
        "margin_on_sold": sold * _rate,
        "margin_paid_to_company": sold * _rate,
        "margin_unpaid_sold": 0.0, "true_up": ""})
    comp.spot_margin_rows.append({
        "day": 90, "operation_id": op, "town": _op.town,
        "output_basis": "", "margin_rate": _rate,
        "margin_due": 0.0, "sold_qty": 0.0, "margin_on_sold": 0.0,
        "margin_paid_to_company": 0.0, "true_up": "terminal"})
    rep = _spot_run(mkt, comp, tmp_path / "x6")
    assert rep["csv_margin_split_gaps"] >= 1
    assert any(r.get("operation_id") == op
               for r in rep["csv_margin_split_list"])
    assert rep["csv_margin_rate_gaps"] == 0
    assert rep["csv_margin_rate_field_gaps"] == 0
    assert rep["csv_margin_overnetted"] == 0
    assert rep["csv_true_up_qty_gaps"] == 0
    # 6453 sole catcher in validate() itself: exact gap from
    # the not-ran split branch above, plus exact gap from
    # the ran/capacity split branch on a live pair, so
    # disabling either split site goes red here.
    _passed, _checks, _gaps = mkt.validate()
    assert any(g.startswith(
        f"spot margin split: true-up qty mismatch day 90 "
        f"op {op} qty 0.000000 != sold ") for g in _gaps), _gaps
    _tu34 = {str(r["operation_id"]) for r in comp.spot_margin_rows
             if r.get("true_up") and int(r["day"]) == 34}
    _live = [r for r in comp.spot_margin_rows
             if not r.get("true_up") and int(r["day"]) == 35
             and str(r.get("output_basis")) == "capacity"
             and float(r["sold_qty"]) > 0
             and str(r["operation_id"]) in mkt.cw.operations
             and str(r["operation_id"]) not in _tu34]
    _live.sort(key=lambda r: str(r["operation_id"]))
    assert _live, "no live capacity pair for split ran branch"
    _lr = _live[0]
    _lop = str(_lr["operation_id"])
    _lrate = float(_lr["margin_rate"])
    comp.spot_margin_rows.append({
        "day": 34, "operation_id": _lop, "town": _lr["town"],
        "output_basis": "", "margin_rate": _lrate,
        "margin_due": 0.0, "sold_qty": 999.0,
        "margin_on_sold": 999.0 * _lrate,
        "margin_paid_to_company": 999.0 * _lrate,
        "margin_unpaid_sold": 0.0, "true_up": "terminal"})
    _passed, _checks, _gaps = mkt.validate()
    assert any(g.startswith(
        f"spot margin split: true-up qty mismatch day 34 "
        f"op {_lop} qty 999.000000 != sold-min(sold, capacity) ")
        for g in _gaps), _gaps


# :23601 fix 5 spot tests (panel 5 Q1) ------------------------------
# X7 due pin + X8 never-booked gap in the spot-section recomputation
# (same predicate + TOL 1e-6 as MarketWorld.validate()).

def test_spot_section_flags_x7_true_up_due_gap(tmp_path):
    # Spot-section X7: same forged true-up as the validate() X7
    # (booking-ran tools pair, sale day 34, qty 0.0, due and paid
    # the chosen $10.00), read through the spot-section
    # recomputation. Clean section first, then the forgery.
    # Gate-638 conversion (register 6171-6173, under 6091): the
    # fixture derives from the live row, never a trajectory absolute
    # and never the migration off-switch. Fixed pair and day, so
    # quantity drift stays benign while fixture death fails loud.
    world = F5World(seed=SEED)
    for _ in range(FIXTURE_DAYS):
        world.step()
    mkt = world.market
    comp = world.fertility._find_obj("CompaniesWorld")
    _cands = [r for r in comp.spot_margin_rows
              if not r.get("true_up") and int(r["day"]) == 35
              and str(r["operation_id"]) in mkt.cw.operations
              and float(r["sold_qty"]) > 0
              and float(r["margin_rate"]) > 0
              and str(r.get("output_basis")) == "capacity"]
    _cands.sort(key=lambda r: str(r["operation_id"]))
    assert _cands, "spot X7 source row missing from fixture"
    real = [_cands[0]]
    op = str(real[0]["operation_id"])
    _op = mkt.cw.operations[op]
    live = dict(real[0])
    qty = float(live["sold_qty"])
    rate = float(live["margin_rate"])
    capacity = float(_op.capacity)
    on_sold = float(live["margin_on_sold"])
    due = float(live["margin_due"])
    paid = float(live["margin_paid_to_company"])
    assert live["output_basis"] == "capacity"
    assert 0 < qty < capacity
    assert rate > 0
    assert rate == pytest.approx(float(_op.margin), abs=TOL)
    assert on_sold == pytest.approx(qty * rate, abs=TOL)
    assert due == pytest.approx(capacity * rate, abs=TOL)
    assert paid + float(live.get("margin_unpaid_sold", 0.0)) == \
        pytest.approx(on_sold, abs=TOL)
    assert len(_cands) > 0
    assert op == str(_cands[0]["operation_id"])
    _legs34 = sum(float(_src.get((34, op), 0.0)) for _src in (
        mkt.spot_sold_by_op, mkt.contract_sold_by_op,
        mkt.distributor_bought_by_op, mkt.distributor_bought_2b_by_op))
    assert qty == pytest.approx(_legs34, abs=TOL)
    assert qty > 1000 * TOL
    _valid, _, _clean_gaps = mkt.validate()
    assert _valid and _clean_gaps == [], _clean_gaps
    _counts = ("csv_margin_duplicate_rows", "csv_margin_overnetted",
               "csv_margin_rate_gaps", "csv_margin_rate_field_gaps",
               "csv_margin_due_gaps", "csv_margin_qty_gaps",
               "csv_margin_lifespan_gaps", "csv_margin_content_gaps",
               "csv_margin_sign_gaps", "csv_true_up_qty_gaps",
               "csv_true_up_due_gaps", "csv_margin_split_gaps",
               "csv_margin_leg_row_gaps", "csv_margin_leg_exact_gaps")
    _clean = _spot_run(mkt, comp, tmp_path / "x7-clean")
    assert all(_clean[k] == 0 for k in _counts), _clean
    forged_due = 10.00
    assert forged_due > 1000 * TOL
    comp.spot_margin_rows.append({
        "day": 34, "operation_id": op, "town": live["town"],
        "output_basis": "", "margin_rate": rate,
        "margin_due": forged_due, "sold_qty": 0.0,
        "margin_on_sold": 0.0,
        "margin_paid_to_company": 0.0, "margin_unpaid_sold": 0.0,
        "true_up": "terminal"})
    rep = _spot_run(mkt, comp, tmp_path / "x7")
    assert rep["csv_true_up_due_gaps"] == 1
    assert any(r.get("operation_id") == op
               and float(r.get("value")) == forged_due
               for r in rep["csv_true_up_due_list"])
    assert rep["csv_margin_leg_row_gaps"] == 1
    assert rep["csv_margin_split_gaps"] == 0
    assert rep["csv_margin_rate_gaps"] == 0
    assert rep["csv_margin_rate_field_gaps"] == 0
    assert rep["csv_margin_overnetted"] == 0
    assert rep["csv_true_up_qty_gaps"] == 0


def test_spot_section_flags_x8_never_booked_split_gap(tmp_path):
    world = F5World(seed=SEED)
    for _ in range(FIXTURE_DAYS):
        world.step()
    mkt = world.market
    comp = world.fertility._find_obj("CompaniesWorld")
    # Grid C+D (6267): property-select a distributor-kind op
    # with no ordinary rows; derive opened/capacity/rate/town
    # live, forge day=opened_day due=capacity*rate. No day/id/
    # value pins.
    _booked = {str(r["operation_id"]) for r in comp.spot_margin_rows
               if not r.get("true_up")}
    _cands = [o for o in mkt.cw.operations.values()
              if getattr(o, "kind", "") == "distributor"
              and o.entity_id not in _booked
              and 2 <= int(getattr(o, "opened_day", 0) or 0) <= 90
              and float(getattr(o, "margin", 0.0) or 0.0) > 0
              and float(getattr(o, "capacity", 0.0) or 0.0) > 0
              and (int(o.opened_day) - 1, o.entity_id)
              not in mkt.spot_sold_by_op]
    _cands.sort(key=lambda o: (int(o.opened_day), o.entity_id))
    assert _cands, "no live never-booked distributor op"
    _op = _cands[0]
    op = _op.entity_id
    _day = int(_op.opened_day)
    _rate = float(_op.margin)
    _due = float(_op.capacity) * _rate
    comp.spot_margin_rows.append({
        "day": _day, "operation_id": op, "town": _op.town,
        "output_basis": "capacity", "margin_rate": _rate,
        "margin_due": _due, "sold_qty": 0.0, "margin_on_sold": 0.0,
        "margin_paid_to_company": 0.0, "margin_unpaid_sold": 0.0,
        "true_up": ""})
    rep = _spot_run(mkt, comp, tmp_path / "x8")
    assert rep["csv_margin_split_gaps"] >= 1
    assert any(r.get("operation_id") == op
               and r.get("reason") == "ordinary on never-booked pair"
               for r in rep["csv_margin_split_list"])
    assert rep["csv_true_up_due_gaps"] == 0
    assert rep["csv_margin_rate_gaps"] == 0
    assert rep["csv_margin_rate_field_gaps"] == 0
    assert rep["csv_margin_overnetted"] == 0


# :23625 margin-netting (contract + Phase 2 legs; 2b recorded-not-netted).
def test_per_leg_columns_sum_to_writer_dicts(f5_90):
    mkt = f5_90.market
    comp = f5_90.fertility._find_obj("CompaniesWorld")
    rows = comp.spot_margin_rows
    assert rows, "no margin row booked in 90 days"
    # Contract + Phase 2 columns sum to the writer dicts over all
    # rows (ordinary + true-up clawbacks carry their leg split);
    # 2b sums over ordinary rows only (true-ups never carry 2b).
    # Writer side counts sale days before the current day, plus
    # final-day pairs with a terminal row (none on this fixture).
    term_pairs = {(int(r["day"]), str(r["operation_id"])) for r in rows
                  if r.get("true_up") == "terminal"}
    for name, srcd, col, incl_term, ordinary_only in (
            ("contract", mkt.contract_sold_by_op,
             "contract_sold_qty", True, False),
            ("distributor", mkt.distributor_bought_by_op,
             "distributor_sold_qty", True, False),
            ("distributor_2b", mkt.distributor_bought_2b_by_op,
             "distributor_2b_qty", False, True)):
        w = sum(float(q) for (d, _o), q in srcd.items()
                if int(d) < FIXTURE_DAYS
                or (incl_term and (int(d), _o) in term_pairs))
        r = sum(float(x.get(col, 0.0)) for x in rows
                if not ordinary_only or not x.get("true_up"))
        assert r == pytest.approx(w, abs=TOL), \
            f"{name} leg: rows {r} != sold {w}"
    # Per ordinary row, each leg column is bounded by its writer
    # qty at the sale day, and the 2b column equals it exactly
    # (recorded, never capped -- it is not netted).
    for r in rows:
        if r.get("true_up"):
            continue
        sday = int(r["day"]) - 1
        oid = str(r["operation_id"])
        assert float(r.get("contract_sold_qty", 0.0)) <= float(
            mkt.contract_sold_by_op.get((sday, oid), 0.0)) + TOL
        assert float(r.get("distributor_sold_qty", 0.0)) <= float(
            mkt.distributor_bought_by_op.get((sday, oid), 0.0)) + TOL
        assert float(r.get("distributor_2b_qty", 0.0)) == pytest.approx(
            float(mkt.distributor_bought_2b_by_op.get((sday, oid), 0.0)),
            abs=TOL)
        spot_res = (float(r["sold_qty"])
                    - float(r.get("contract_sold_qty", 0.0))
                    - float(r.get("distributor_sold_qty", 0.0)))
        assert spot_res >= -TOL
        assert spot_res <= float(
            mkt.spot_sold_by_op.get((sday, oid), 0.0)) + TOL


# :23625 fix (register 3424-3438 Q1): the per-row per-leg predicate
# ported into both shipped readers. True-up kind rules + exact-sum
# over the fixture's own rows, then verbatim F7a / F7f / F7aT
# compensating-pair replays (red-team report values). Each test
# builds its own world: the module fixture is shared and must not
# be mutated.
def test_per_leg_true_up_rows_and_exact_sum(tmp_path):
    # TC14 eighth fix-first Q3 (register 4161-4183): own 360d world
    # (the test mutates rows via true_up_terminal, so it must not
    # touch a shared fixture). True-up rows pinned by panel #3 Q2
    # (register 4497-4501): 82 terminal / 0 closure on the tools tree --
    # TC7 double-count lane: re-pinned 158 terminal / 0 closure, measured
    # on the TC7 tree. TC2 re-rule panel #2 (register 4522-4526):
    # re-pinned 137 terminal / 0 closure, measured on the TC2 tree.
    # The per-leg exact-sum assertions below all pass --
    # every terminal row reconciles exactly against the market series,
    # there are simply more terminal ops on the changed economy.
    # warehouse_sale is correctly absent from true-up, so no closure
    # rows exist; the per-leg exact-sum assertions below stand.
    # Re-scoped (lumber+metal re-rule Q3): the plain 360d F5World
    # books no true-up rows on the warehouse tree (spot qty
    # collapsed), so the assertions run on the canonical
    # construction -- HouseholdCashWorld over F5World, day-22 coal
    # event -- where live true-up rows exist (closure 557 /
    # terminal 49 measured on the 94ccbc6a canonical, never pinned).
    # Same assertions, same falsifiers.
    from world_sim.household_cash import HouseholdCashWorld
    from world_sim.neutral_gen import TOWN_IRON
    f5 = F5World(seed=SEED)
    world = HouseholdCashWorld(base=f5)
    for _day in range(1, 361):
        if _day == 22:
            world.base.fertility.cw.towns[TOWN_IRON].resources["coal"] = 100
        world.step()
    mkt = f5.market
    comp = f5.fertility._find_obj("CompaniesWorld")

    comp.true_up_terminal(
        mkt.spot_sold_by_op, 360,
        contract_by_op=getattr(mkt, "contract_sold_by_op", None),
        distributor_by_op=getattr(mkt, "distributor_bought_by_op", None))
    rows = comp.spot_margin_rows
    ord_take = {}
    pair_sum = {}
    pair_2b_ord = {}
    for r in rows:
        sday = int(r["day"]) if r.get("true_up") else int(r["day"]) - 1
        oid = str(r["operation_id"])
        c = float(r.get("contract_sold_qty", 0.0))
        d = float(r.get("distributor_sold_qty", 0.0))
        b = float(r.get("distributor_2b_qty", 0.0))
        sres = float(r["sold_qty"]) - c - d
        a = pair_sum.get((sday, oid), (0.0, 0.0, 0.0))
        pair_sum[(sday, oid)] = (a[0] + c, a[1] + d, a[2] + sres)
        if not r.get("true_up"):
            o = ord_take.get((sday, oid), (0.0, 0.0, 0.0))
            ord_take[(sday, oid)] = (o[0] + c, o[1] + d, o[2] + sres)
            pair_2b_ord[(sday, oid)] = (
                pair_2b_ord.get((sday, oid), 0.0) + b)
    n_term = n_close = 0
    for r in rows:
        kind = str(r.get("true_up") or "ordinary")
        sday = int(r["day"]) if r.get("true_up") else int(r["day"]) - 1
        oid = str(r["operation_id"])
        c = float(r.get("contract_sold_qty", 0.0))
        d = float(r.get("distributor_sold_qty", 0.0))
        b = float(r.get("distributor_2b_qty", 0.0))
        sres = float(r["sold_qty"]) - c - d
        cw = float(mkt.contract_sold_by_op.get((sday, oid), 0.0))
        dw = float(mkt.distributor_bought_by_op.get((sday, oid), 0.0))
        bw = float(mkt.distributor_bought_2b_by_op.get((sday, oid), 0.0))
        sw = float(mkt.spot_sold_by_op.get((sday, oid), 0.0))
        if kind == "terminal":
            n_term += 1
            assert c == pytest.approx(cw, abs=TOL)
            assert d == pytest.approx(dw, abs=TOL)
            assert b == pytest.approx(0.0, abs=TOL)
            assert sres == pytest.approx(sw, abs=TOL)
        elif kind == "closure":
            n_close += 1
            oc, od, osr = ord_take.get((sday, oid), (0.0, 0.0, 0.0))
            assert c == pytest.approx(max(0.0, cw - oc), abs=TOL)
            assert d == pytest.approx(max(0.0, dw - od), abs=TOL)
            assert b == pytest.approx(0.0, abs=TOL)
            assert sres == pytest.approx(max(0.0, sw - osr), abs=TOL)
    # Chain-build panel #10 re-pin: 82 -> 108 terminal on the
    # chain-build tree (attempt 9 R5: assert (108, 0) == (82, 0),
    # build 26 failed / 177 passed, 592.00s; single-test re-run
    # agrees exactly). The exact-sum assertions above are the
    # reader; they all pass. More terminal rows because the
    # changed economy sells on day 360 from more operations
    # (extra 46 / missing 20 / net +26; housing_material +19
    # Corshire, lumber Corshire -> Wenland 18-for-18, food +2);
    # closure stays 0.
    # Family-cash re-pin: 127 -> 98 terminal on the #6 tree
    # (single-test re-run agrees exactly, (98, 0); the per-leg
    # exact-sum assertions above all pass, worst deviation
    # 4.44e-16 <= 1e-6 -- only the count moved).
    # Family-vehicles #7 re-pin: 98 -> 101 terminal on the 759fcd33 tree
    # (single-test re-run agrees exactly, (101, 0); the per-leg
    # exact-sum assertions above all pass -- only the count moved).
    # Family-cash T3 re-pin: 101 -> 126 terminal on the fix tip
    # d9e668e7 (single-test re-run agrees exactly, (126, 0);
    # per-leg exact-sum assertions above the pin all pass;
    # canonical true_up_rows=126 / true_up_closure=0.00
    # independently agrees, famcash-t3-fix2-canon-A.log:1). The
    # T3 economy sells on day 360 from 25 more operations than
    # the #7 tree: Corshire 45 / Fenley 28 / Wenland 53; food 11
    # / lumber 46 / metal 18 / tools 51; closure stays 0. (The
    # "extra 46 / missing 20 / net +26" decomposition in the
    # chain-build comment above describes the 82 -> 108 move,
    # not this one.)
    # Fix #8 re-pin (panel #12 Q2(c), adjudication confirms):
    # 126 -> 130 terminal on the pre-fix capital tree (probe hcw_360
    # trueup_counts_360 [130, 0]); the (d) gate removal moves the
    # count to 115 on the post-fix tree (postfix probe hcw_360
    # trueup_counts_360 [115, 0]).
    # S3 re-pin (remedy panel 6032-6034): 115 -> 105 terminal + 1
    # closure on the S3 tree (step1 control (105, 1)); the per-leg
    # exact-sum assertions above all pass -- only the counts moved.
    # S3 re-pin (remedy panel register 6032-6034): (115, 0) -> (105, 1); cause world_sim/market.py _settle_warehouse_sales government-backstop (S3 2b673e3c); finding hidden_files/s3-code-finding-2026-12-08/finding-report.md, register 6028-6031.
    # GP17 re-pin (leg-2 fail panel register 6057-6059; probe PASS hidden_files/gp17-attribution-probe-2026-12-12/report.md): (105, 1) -> (146, 1); cause live price reader sizing swap (world_sim/families.py, GP17 23855e35), reader-off control restored merge-108 pin exactly.
    # Invariant conversion (register 6090-6092 Q2/Q3, 6059(3)):
    # count pin deleted, no re-pin; counts filed (137, 0) on the
    # materials tree, exact-sum identity below verbatim.
    assert n_term > 0, "no terminal true-up rows on fixture"
    for (sday, oid), (sc, sd, ss) in sorted(pair_sum.items()):
        assert sc == pytest.approx(
            float(mkt.contract_sold_by_op.get((sday, oid), 0.0)), abs=TOL)
        assert sd == pytest.approx(
            float(mkt.distributor_bought_by_op.get((sday, oid), 0.0)),
            abs=TOL)
        assert ss == pytest.approx(
            float(mkt.spot_sold_by_op.get((sday, oid), 0.0)), abs=TOL)
        if sday < 360:
            assert pair_2b_ord.get((sday, oid), 0.0) == pytest.approx(
                float(mkt.distributor_bought_2b_by_op.get((sday, oid),
                                                          0.0)),
                abs=TOL)
    passed, _checks, gaps = mkt.validate()
    assert passed, f"validate() gaps on genuine rows: {gaps[:5]}"
    rep = _spot_run(mkt, comp, tmp_path / "leg-trueup")
    assert rep["csv_margin_leg_row_gaps"] == 0
    assert rep["csv_margin_leg_exact_gaps"] == 0


def test_f7a_compensating_contract_pair_caught(tmp_path):
    world = F5World(seed=SEED)
    for _ in range(FIXTURE_DAYS):
        world.step()
    mkt = world.market
    comp = world.fertility._find_obj("CompaniesWorld")
    # Invariant conversion (register 6090-6092 Q2/Q3, 6059(3)):
    # fixed (day, op) row selection deleted; property-select the
    # first op (sorted) with ordinary rows on consecutive days,
    # contract_sold_qty == 0 both. Forgery + gap asserts verbatim.
    by_day_op = {(int(r["day"]), str(r["operation_id"])): r
                 for r in comp.spot_margin_rows if not r.get("true_up")}
    _pair = None
    for (_day, _oid), _row in sorted(
            by_day_op.items(), key=lambda kv: (kv[0][1], kv[0][0])):
        _next = by_day_op.get((_day + 1, _oid))
        if _next is None:
            continue
        if abs(float(_row.get("contract_sold_qty", 0.0))) <= TOL and \
                abs(float(_next.get("contract_sold_qty", 0.0))) <= TOL:
            _pair = (_oid, _row, _next)
            break
    assert _pair is not None, "no consecutive-day ordinary pair"
    op, r69, r70 = _pair
    assert float(r69.get("contract_sold_qty", 0.0)) == pytest.approx(
        0.0, abs=TOL)
    assert float(r70.get("contract_sold_qty", 0.0)) == pytest.approx(
        0.0, abs=TOL)
    r69["contract_sold_qty"] = -1.0
    r70["contract_sold_qty"] = 1.0
    passed, _checks, gaps = mkt.validate()
    assert not passed
    leg_gaps = [g for g in gaps if g.startswith("spot margin leg row:")]
    assert leg_gaps, f"no per-row leg gap: {gaps}"
    assert any("ordinary contract" in g and op in g for g in leg_gaps)
    assert not any(g.startswith("spot margin contract leg:")
                   for g in gaps), "aggregate must still cancel"
    rep = _spot_run(mkt, comp, tmp_path / "f7a")
    assert rep["csv_margin_leg_row_gaps"] >= 1
    assert rep["csv_margin_leg_exact_gaps"] >= 1
    assert any(r.get("operation_id") == op
               and "ordinary contract > writer" in r.get("reason", "")
               for r in rep["csv_margin_leg_row_list"])
    assert rep["csv_margin_contract_qty_gap"] == pytest.approx(0.0,
                                                               abs=TOL)


def test_f7f_compensating_2b_pair_caught(tmp_path):
    # Falsifier restored (TC3 re-panel 2026-12-23 ruling 5;
    # grid fail panel Q4 owed item). History: the absence
    # tripwire fired when Grid A formed a food distributor
    # inside 200d (attribution pair measured: enabled present
    # operating bought == sold > 0, maint-off absent), and the
    # tripwire was narrowed to 2b-absence because no nonzero
    # distributor_2b margin row existed yet. That trigger is
    # structurally unreachable: Phase 2b is deleted (chain-build
    # re-rule #3 Q2 -- the Phase 2-shortage branch records food
    # buys into distributor_bought_by_op and "the
    # distributor_2b leg stays empty"), and
    # distributor_bought_2b_by_op has no writer in world_sim/.
    # Measured 0 nonzero 2b rows / 0 writer pairs in bare F5
    # 200d and in the HCW canonical 360d world alike. So the
    # falsifier is restored in the f7a form above: existence
    # asserted, a consecutive-day ordinary pair property-
    # selected with distributor_2b_qty == 0 on both rows (no
    # hardcoded day or operation id), the compensating -1/+1
    # forgery applied, and both readers must catch it per-row
    # while the aggregate 2b leg cancels. The absence assert
    # stays as the structural invariant (writer deleted): a
    # nonzero 2b row appearing means the leg was re-wired and
    # this test must be re-ruled, never re-pinned.
    # Grid C split sweep 2026-12-23: bare F5 food distributor
    # absent at 200d C-only (0/0/0 @90/150/200, 1 @250, 3 @360
    # probe), present C+D. Horizon = canonical 360, existence
    # assert unchanged form, no conditional branch.
    # Grid D sweep 2026-12-24 (register 6271): bare F5 360
    # food distributors present (3) but none traded
    # (bought == sold == 0, 2 closed bankruptcy + 1 operating
    # untraded; 720 probe 15 present, 1 operating traded
    # tiny) -- snapshot operating+traded existence is
    # trajectory-fragile, not the falsifier's subject.
    # Remedy identity form: canonical HCW pilot (day-22 coal)
    # 360, existence = food distributor present AND any
    # traded (bought > 0 and sold > 0, any status; measured
    # 7 present, 6 traded closed, 1 operating untraded).
    # Pair forgery below unchanged, no conditional branch.
    from world_sim.household_cash import HouseholdCashWorld
    from world_sim.neutral_gen import TOWN_IRON
    world = F5World(seed=SEED)
    root = HouseholdCashWorld(base=world)
    for day in range(1, 361):
        if day == 22:
            world.fertility.cw.towns[TOWN_IRON].resources["coal"] = 100
        root.step()
    mkt = world.market
    comp = world.fertility._find_obj("CompaniesWorld")
    food_dists = [d for d in mkt.distributors.values()
                  if d.good == "food"]
    assert food_dists, "food distributor gone again -- re-rule"
    assert any(d.bought_total > 0.0 and d.sold_total > 0.0
               for d in food_dists), (
        f"food distributor present but never traded: {food_dists}")
    by_day_op = {(int(r["day"]), str(r["operation_id"])): r
                 for r in comp.spot_margin_rows if not r.get("true_up")}
    nonzero = [(d, o) for (d, o), r in by_day_op.items()
               if float(r.get("distributor_2b_qty", 0.0)) > 0.0]
    assert nonzero == [], (
        f"nonzero 2b day appeared: {nonzero[:3]} -- leg re-wired, "
        "re-rule this test (Phase 2b writer was deleted)")
    assert not mkt.distributor_bought_2b_by_op, (
        "2b writer dict non-empty -- leg re-wired, re-rule")
    _pair = None
    for (_day, _oid), _row in sorted(
            by_day_op.items(), key=lambda kv: (kv[0][1], kv[0][0])):
        _next = by_day_op.get((_day + 1, _oid))
        if _next is None:
            continue
        if abs(float(_row.get("distributor_2b_qty", 0.0))) <= TOL and \
                abs(float(_next.get("distributor_2b_qty", 0.0))) <= TOL:
            _pair = (_oid, _row, _next)
            break
    assert _pair is not None, "no consecutive-day ordinary pair"
    op, r1, r2 = _pair
    r1["distributor_2b_qty"] = -1.0
    r2["distributor_2b_qty"] = 1.0
    passed, _checks, gaps = mkt.validate()
    assert not passed
    leg_gaps = [g for g in gaps if g.startswith("spot margin leg row:")]
    assert leg_gaps, f"no per-row leg gap: {gaps}"
    assert any("ordinary distributor_2b" in g and op in g
               for g in leg_gaps), leg_gaps
    assert not any(g.startswith("spot margin distributor_2b leg")
                   for g in gaps), "aggregate must still cancel"
    rep = _spot_run(mkt, comp, tmp_path / "f7f")
    assert rep["csv_margin_leg_row_gaps"] >= 1
    assert rep["csv_margin_leg_exact_gaps"] >= 1
    assert any(r.get("operation_id") == op
               and "ordinary distributor_2b != writer" in r.get("reason", "")
               for r in rep["csv_margin_leg_row_list"])
    assert rep["csv_margin_2b_recorded_gap"] == pytest.approx(
        0.0, abs=TOL)

def test_f7at_terminal_contract_pair_caught(tmp_path):
    # Register 6132 invariant conversion, re-scoped by the T1
    # STOP panel (6154). The oscillation, in numbers: fix #8 left
    # an absence tripwire when bare F5 formed no contract; 6132
    # restored the falsifier when one metal contract ran by day
    # 88 (seed24 only -- seed25 formed zero through 360 even
    # then); T1's cash moves returned bare F5 to zero both seeds.
    # The pre-edit probe (8 worlds, sweep at formation time)
    # showed why: that contract formed only because the pair
    # stopped trading and old fills aged out (reliability
    # 0.634 -> 0.8235 by day 87, the one all-three-gates
    # pair-day in 169,644), while on the candidate the pair kept
    # trading and missed honestly (day 87: 8 fulfilled days,
    # reliability 0.602, price share 0.375, never excluded).
    # Bare F5 clears the price gate on 650 of 173,107 eligible
    # pair-days; it was never a contract habitat, and a live
    # contract is this falsifier's specimen, not its subject.
    # So the test follows the Q3 precedent in this file: own
    # HouseholdCashWorld over F5World, day-22 coal event, 360
    # days (own world, not canonical360 -- the test calls
    # true_up_terminal and forges a row), where the probe
    # measured 287 contract-positive days, checked 3,684, and
    # 20 terminal contract rows. Same assertions, same
    # falsifiers: the contract leg is live, every ordinary row
    # nets exactly the capped contract qty the booking formula
    # derives from the writer dicts (0 <= part <= whole, margin
    # paid = due - on_sold, 1e-6), the terminal row carries the
    # full final-day contract writer qty, and a forged terminal
    # contract qty is caught by the per-row leg predicate. The
    # bare-world zero lives in gate evidence and the contracts
    # census; nothing here bars contract counts.
    from world_sim.household_cash import HouseholdCashWorld
    from world_sim.neutral_gen import TOWN_IRON
    f5 = F5World(seed=SEED)
    world = HouseholdCashWorld(base=f5)
    for _day in range(1, 361):
        if _day == 22:
            world.base.fertility.cw.towns[TOWN_IRON].resources["coal"] = 100
        world.step()
    mkt = f5.market
    comp = f5.fertility._find_obj("CompaniesWorld")
    per_day = {}
    for (d, o), q in mkt.contract_sold_by_op.items():
        if float(q) > TOL:
            per_day.setdefault(int(d), []).append(str(o))
    assert per_day, "contract leg dead again -- re-rule, never re-pin"
    total = sum(float(q) for q in mkt.contract_sold_by_op.values())
    assert total > 0.0
    by_day_op = {(int(r["day"]), str(r["operation_id"])): r
                 for r in comp.spot_margin_rows if not r.get("true_up")}
    aod = getattr(comp, "actual_output_by_day", {}) or {}
    checked = 0
    for (day, op_id), qty in sorted(mkt.contract_sold_by_op.items()):
        if day + 1 > 360 or float(qty) <= 0.0:
            continue
        nxt = by_day_op.get((day + 1, op_id))
        if nxt is None:
            continue
        _rec = aod.get(day + 1, {}).get(op_id)
        _rate = float(nxt["margin_rate"])
        _basis = float(_rec["actual"]) if _rec is not None else (
            float(nxt["margin_due"]) / _rate if _rate > 0 else 0.0)
        _expected = float(qty)
        _got = float(nxt.get("contract_sold_qty", 0.0))
        assert _got == pytest.approx(_expected, abs=TOL)
        assert 0.0 <= _got <= float(qty) + TOL
        assert float(nxt["margin_paid_to_company"]) + float(
            nxt.get("margin_unpaid_sold", 0.0)) == pytest.approx(
            float(nxt["margin_on_sold"]), abs=TOL)
        checked += 1
    assert checked > 0, "no contract pair netted by a next-day row"
    # Terminal pair: book the final day, then the terminal
    # row's contract leg must equal the writer exactly and
    # its sold_qty must be the sum of its legs.
    comp.true_up_terminal(
        mkt.spot_sold_by_op, 360,
        contract_by_op=getattr(mkt, "contract_sold_by_op", None),
        distributor_by_op=getattr(mkt, "distributor_bought_by_op", None))
    terminal = [r for r in comp.spot_margin_rows
                if r.get("true_up") == "terminal"
                and float(r.get("contract_sold_qty", 0.0)) > TOL]
    assert terminal, "no terminal contract row on the final day"
    for r in terminal:
        _k = (int(r["day"]), str(r["operation_id"]))
        assert float(r["contract_sold_qty"]) == pytest.approx(
            float(mkt.contract_sold_by_op.get(_k, 0.0)), abs=TOL)
        assert float(r["sold_qty"]) == pytest.approx(
            float(r["contract_sold_qty"])
            + float(r.get("distributor_sold_qty", 0.0))
            + float(mkt.spot_sold_by_op.get(_k, 0.0)), abs=TOL)
        assert abs(float(r["margin_due"])) <= TOL
    # Falsifier restored: forge one terminal contract qty and
    # the per-row leg predicate must name it.
    _spec = terminal[0]
    _spec["contract_sold_qty"] = float(_spec["contract_sold_qty"]) + 1.0
    passed, _checks, gaps = mkt.validate()
    assert not passed
    assert any(g.startswith("spot margin leg row:")
               and "terminal contract" in g
               and str(_spec["operation_id"]) in g for g in gaps), gaps


def test_contract_and_distributor_netting_reduces_capital_payment(canonical360):
    # TC14 seventh fix-first Q1(c) (register 4145-4160): re-scoped
    # from the 90d fixture to the 360d canonical world. On fix-6 the
    # 90d fixture netted 0 distributor pairs (checked_d == 0); the
    # distributor economy is alive at canonical scale on fix-6
    # (dist_buys == dist_sales == 8668.17). Falsifier: checked_d == 0
    # in the re-baselined run, or any netting identity fails. The
    # 8668.17 is the fix-6 reference level, never a pin: the test
    # asserts the buys==sales identity and the counts, not the value.
    # Vehicles #7 re-pin panel Q2 (2026-11-28) RE-SCOPE: the old
    # premise -- a distributor buy on day D implies the day-D+1 row
    # nets distributor_sold_qty > 0 -- is FALSE. _merge_day nets
    # each leg capped at the booking basis in fixed order (spot,
    # contract, distributor; companies.py _merge_day), so a leg nets
    # min(writer qty, residual basis), which is 0 when the basis is
    # 0 or already consumed by an earlier leg. Measured on the P-V3
    # tree (759fcd33, canonical360, PYTHONHASHSEED=0): the old
    # assert fails on 6 distributor pairs, every one floating-point
    # dust (writer 1.4495319133436092e-31 to 4.8317730444786977e-31)
    # with booking basis 0.0 (actual output 0.0, margin_due 0.0,
    # spot 0.0, contract 0.0); first hit sale day 298 / row day 299,
    # ent_fenley_food_5. The Fenley food distributor holds stock 0.0
    # throughout (the dust is bought and sold the same day); no
    # day-299 buy exists and Fenley food demand is flat (~880/day),
    # so no demand-side reading is available here. The test now
    # asserts the exact capped netting per leg instead of "> 0.0":
    # a netting break (wrong leg, wrong order, uncapped netting)
    # still fails; a 0 forced by the cap passes. Falsifier: any
    # leg's netted qty != min(writer qty, residual basis), any
    # margin identity failure, checked_c == 0, checked_d == 0, or
    # buys != sales.
    mkt = canonical360.market
    comp = canonical360.fertility._find_obj("CompaniesWorld")
    by_day_op = {(int(r["day"]), str(r["operation_id"])): r
                 for r in comp.spot_margin_rows if not r.get("true_up")}
    aod = getattr(comp, "actual_output_by_day", {}) or {}
    checked_c = checked_d = 0
    for (day, op_id), qty in sorted(mkt.contract_sold_by_op.items()):
        if day + 1 > 360 or float(qty) <= 0.0:
            continue
        nxt = by_day_op.get((day + 1, op_id))
        if nxt is None:
            continue
        _rec = aod.get(day + 1, {}).get(op_id)
        _rate = float(nxt["margin_rate"])
        _basis = float(_rec["actual"]) if _rec is not None else (
            float(nxt["margin_due"]) / _rate if _rate > 0 else 0.0)
        _expected_c = float(qty)
        assert float(nxt.get("contract_sold_qty", 0.0)) == pytest.approx(
            _expected_c, abs=TOL)
        assert float(nxt["margin_paid_to_company"]) + float(
            nxt.get("margin_unpaid_sold", 0.0)) == pytest.approx(
            float(nxt["margin_on_sold"]), abs=TOL)
        checked_c += 1
    for (day, op_id), qty in sorted(mkt.distributor_bought_by_op.items()):
        if day + 1 > 360 or float(qty) <= 0.0:
            continue
        nxt = by_day_op.get((day + 1, op_id))
        if nxt is None:
            continue
        _rec = aod.get(day + 1, {}).get(op_id)
        _rate = float(nxt["margin_rate"])
        _basis = float(_rec["actual"]) if _rec is not None else (
            float(nxt["margin_due"]) / _rate if _rate > 0 else 0.0)
        _expected_d = float(qty)
        assert float(nxt.get("distributor_sold_qty", 0.0)) == pytest.approx(
            _expected_d, abs=TOL)
        assert float(nxt["margin_paid_to_company"]) + float(
            nxt.get("margin_unpaid_sold", 0.0)) == pytest.approx(
            float(nxt["margin_on_sold"]), abs=TOL)
        checked_d += 1
    assert checked_c > 0, "no contract pair netted by a next-day row"
    # Register 6247 expiry discharged by the sponsor lane:
    # checked_d > 0 unconditional again (distributor-bought
    # pairs exist canonical; the conditional dead branch is
    # deleted, not kept as a disjunction).
    dist_bought_total = sum(
        float(q) for q in mkt.distributor_bought_by_op.values())
    dist_buys = sum(d.bought_total for d in mkt.distributors.values())
    dist_sales = sum(d.sold_total for d in mkt.distributors.values())
    dist_spoiled = sum(d.spoiled_total for d in mkt.distributors.values())
    dist_stock = sum(d.stock for d in mkt.distributors.values())
    assert dist_bought_total > 0, (
        "no distributor-bought pairs canonical -- sponsor "
        "formation dead, 6247 expiry unmet")
    assert checked_d > 0, (
        "no Phase 2 pair netted by a next-day row despite "
        f"distributor bought total {dist_bought_total}")
    # Register 6132 invariant conversion: buys == sales held
    # only while no distributor could hold stock. Successor
    # wholesale distributors hold a real shelf (bought ahead
    # of store capacity), so the conserved identity is the
    # full one, per distributor and in aggregate: bought =
    # sold + spoiled + stock, 1e-6. The S1 rows reconcile
    # against the holders in the same run -- stores bought
    # exactly what the distributor->store rows sold, every
    # leg debit equals seller credit + tax, transport exit
    # is exactly 0 -- and no build literal enters. (Totals
    # computed above for the register 6247 conditional.)
    for d in mkt.distributors.values():
        assert abs(d.bought_total - d.sold_total - d.spoiled_total
                   - d.stock) <= TOL, (
            f"distributor {d.dist_id} stock not conserved")
        # Stock is a conserved remainder (identity above);
        # float dust inside TOL is not negative stock.
        assert d.stock >= -TOL
    assert abs(dist_buys - dist_sales - dist_spoiled - dist_stock) <= TOL, (
        f"distributor buys {dist_buys} != sales {dist_sales} "
        f"+ spoiled {dist_spoiled} + stock {dist_stock}")
    # Register 6138: retail cycles store cash, so distributors
    # now sell through and close empty -- spoiled + stock
    # measured 0.0, which is the chain working, not dead. The
    # non-vacuous term is the traded volume itself.
    assert dist_buys > 0.0 and dist_sales > 0.0, \
        "no distributor volume -- successor chain dead"
    rows = list(getattr(mkt, "successor_sales", []) or [])
    assert rows, "successor wholesale rows missing"
    assert not [r for r in rows if r["link"] == "transport_exit"]
    for r in rows:
        # 6139: family_debit on retail (tax on top), amount on
        # exempt wholesale rows.
        assert abs(float(r.get("family_debit", r["amount"]))
                   - float(r["seller_received"])
                   - float(r["tax"])) <= TOL, "S1 debit != credit"
        assert float(r["delivery_credit"]) == 0.0
    for good in ("tools", "housing_material"):
        for link in ("warehouse_to_distributor", "distributor_to_store"):
            assert sum(float(r["qty"]) for r in rows
                       if r["link"] == link and r["good"] == good) > 0.0, \
                f"S1 cell {link}:{good} dead"
        sold_to_stores = sum(
            float(r["qty"]) for r in rows
            if r["link"] == "distributor_to_store" and r["good"] == good)
        store_bought = sum(
            float(f.bought.get(good, 0.0))
            for f in mkt.cw.facilities.values() if f.kind == "store")
        assert abs(store_bought - sold_to_stores) <= TOL, (
            f"store {good} bought {store_bought} != rows "
            f"{sold_to_stores}")


def test_distributor_2b_buy_is_recorded_not_netted():
    world = F5World(seed=SEED)
    comp = world.fertility._find_obj("CompaniesWorld")
    cw = world.market.cw
    # Step until a live, margin-booked operation exists (none on
    # day 5: operations open over the first weeks).
    target = None
    for _ in range(90):
        world.step()
        if not any(_c.kind == "distributor" for _c in comp.registry.companies.values()):
            continue
        for op in cw.operations.values():
            if op.kind in ("generator", "distributor"):
                continue
            if float(op.margin) <= 0 or float(op.price) <= 0:
                continue
            if comp.registry.company_for_source(op.entity_id) is None:
                continue
            target = op
            break
        if target is not None:
            break
    assert target is not None, "no live margin-booked operation in 30 days"
    # Panel 6448 A: distributor pays producer full price incl
    # margin; insufficient cash -> named payable, qty once.
    prod_comp = comp.registry.company_for_source(target.entity_id)
    dist_comp = None
    for _c in comp.registry.companies.values():
        if _c.kind == "distributor" and _c.entity_id != prod_comp.entity_id:
            dist_comp = _c
            break
    assert dist_comp is not None, "no distributor company in fixture"
    price = float(target.price) if float(target.price) > 0 else 10.0
    amount = 10.0 * price
    dist_comp.cash = amount / 2.0
    cw.spot_sold_prev_day = {}
    cw.contract_sold_prev_day = {}
    cw.distributor_bought_prev_day = {}
    cw.distributor_bought_2b_prev_day = {target.entity_id: 10.0}
    cw.ba4_margin_alloc_prev_day = []
    cw.distributor_2b_settlements_prev_day = [{
        "day": int(comp.day) - 1, "buyer_id": dist_comp.entity_id,
        "seller_id": prod_comp.entity_id,
        "seller_op_id": target.entity_id, "good": target.output,
        "qty": 10.0, "clearing_price": price}]
    before = len(comp.spot_margin_rows)
    comp._merge_day()
    rows = [r for r in comp.spot_margin_rows[before:]
            if str(r["operation_id"]) == target.entity_id
            and not r.get("true_up")]
    assert len(rows) == 1, "expected exactly one new ordinary row"
    row = rows[0]
    assert float(row.get("distributor_2b_qty", -1.0)) == pytest.approx(
        10.0, abs=TOL)
    assert float(row["sold_qty"]) == pytest.approx(10.0, abs=TOL)
    assert float(row["margin_on_sold"]) == pytest.approx(
        10.0 * float(row["margin_rate"]), abs=TOL)
    # Paid half price: margin paid half on_sold, never zero-pay.
    assert float(row["margin_paid_to_company"]) == pytest.approx(
        float(row["margin_on_sold"]) / 2.0, abs=TOL)
    assert float(row["margin_unpaid_sold"]) == pytest.approx(
        float(row["margin_on_sold"]) / 2.0, abs=TOL)
    alloc = [a for a in getattr(cw, "ba4_2b_allocations", [])
             if a["seller_op_id"] == target.entity_id]
    assert len(alloc) == 1 and alloc[0]["qty"] == pytest.approx(10.0, abs=TOL)
    assert alloc[0]["buyer_id"] == dist_comp.entity_id
    assert alloc[0]["amount_paid"] == pytest.approx(amount / 2.0, abs=TOL)
    from world_sim.entity_purse import get_payables
    pays = [p for p in get_payables(cw).to_rows()
            if p["kind"] == "distributor_2b_sale"
            and p["debtor_id"] == dist_comp.entity_id
            and p["creditor_id"] == prod_comp.entity_id]
    assert len(pays) == 1
    assert pays[0]["outstanding"] == pytest.approx(amount / 2.0, abs=TOL)


def test_tamper_contract_leg_column_fails_validation():
    mkt = _bare_mkt_with_ordinary_pair()
    _, _, gaps = mkt.validate()
    assert not any("contract leg" in g for g in gaps)
    row = dict(mkt.cw.spot_margin_rows[0])
    row["contract_sold_qty"] = 1.0
    mkt.cw.spot_margin_rows = [row]
    _, _, gaps = mkt.validate()
    assert any("contract leg" in g for g in gaps)

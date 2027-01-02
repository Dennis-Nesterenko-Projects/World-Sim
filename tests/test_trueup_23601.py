"""Tests for the :23601 terminal/closure margin true-up lane.

The lane adds:

- record: true-up margin rows in CompaniesWorld.spot_margin_rows
  (kind "closure" | "terminal", margin_due 0.0, margin_on_sold =
  sold qty x the operation's last margin rate, margin_paid_from
  _capital = -margin_on_sold), plus the "true_up" column on
  SpotMargin.csv. An ordinary row's day is its booking day; a
  true-up row's day is the SALE day it nets;
- live reader: MarketWorld.validate() gains the aggregate per-op
  identity (paid == due - on_sold over the whole run) and the
  coverage check (every (day, operation) sold qty is netted by a
  next-day ordinary row or a true-up row; pairs on the current day
  are the terminal true-up's domain and are excluded there -- the
  runner's spot-section recomputation requires full coverage
  including the final day);
- chain step: CompaniesWorld._merge_day books closure true-up rows
  for yesterday's sales of operations that closed before today's
  booking (coverage-rule based, not path-based: backbone closures
  and distress bankruptcies both leave the last sale day unnetted),
  and the runner calls CompaniesWorld.true_up_terminal exactly
  once after the day loop for the final day's sales;
- closing measurement: on a 360-day run coverage is 0 unnetted
  pairs, double-paid margin is 0.0 within 1e-6, and the true-up
  total equals the control run's leak (re-derived live on the
  dispatch HEAD 40789289: 3224.83 = final-day 2596.94 + closure
  627.89 over 56 pairs -- the brief's 943.23 was the :19942
  control at bde98fa9 and is stale; the mechanism is unchanged,
  only the trajectory moved under TC13/TC1).

Step order (proved live by the builder's 5-day probe on the
canonical chain): ConstructionWorld._allocation_and_closures,
then CompaniesWorld._merge_day, then MarketWorld._step_market,
every day. Backbone closures are visible to _merge_day the same
day; the margin loop nets yesterday's sales (one-day lag is the
design's timing); the market step sells today. So a backbone
closure on day D leaves day D-1 sales unnetted (booked by the
closure true-up on day D), and a distress bankruptcy in day D
_merge_day leaves day D sales unnetted (booked on day D+1).

Tax treatment (builder's choice, §4b.1): NO re-levy. The
clawback is a capital transfer, not a profit event: the company
cash debit and the capital credit move the same figure, and the
tax paid on the originally booked margin stays paid. Treasury
credits are unchanged from the pre-fix run.

Closed-company cash (builder's choice, §4b.2): _bankrupt's
"remaining cash written off" is a log line only; the cash balance
persists on the closed record, so the clawback debits it like on
any operating company. No money is created or destroyed.

Resume (builder's choice, §4b.4): checkpoints pickle the whole
world (checkpoint.py:447), so closure rows booked before a
checkpoint persist, and the booked-set dedup in both booking
paths means a resumed run never re-books them; the terminal
true-up runs once at the end of the resumed run's day loop.
Resume equality (A vs resume 12/12) is the verifier's proof.

Pre-fix control: the leak is measured by the unmodified runner
(control run base-A + the red-team join probe on 40789289), not
by a fixture test -- the pre-fix code cannot run inside this
file. The control shows 56 unnetted pairs totalling 3224.83.

:23601 fix (register 3073-3097 Q1, AMEND 5-0): reader-only class
fix in MarketWorld.validate() + the spot-section recomputation.
Four checks, same predicate and TOL 1e-6 in both, over ALL margin
rows: (1) uniqueness per (sale-day, operation, kind) + at most
one true-up row per (sale-day, operation); (2) over-netting per
(sale-day, operation); (3) rate cross-check per true-up row
against the operation's last ordinary-row rate (live operation's
margin where it never had a row); (4) sold_qty >= 0 and
sign(on_sold) == sign(rate). The A5 attacks below are verbatim
from the gate red-team report §A5 on the same 90-day fixture
(seed 20261024): duplicate day-56 ent_fenley_lumber_3 on_sold
53.942150851422134; forged day-50 ent_fenley_metal_2 qty 5.0 vs
sold 5.810734191028384, rate 1.5.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest

from types import SimpleNamespace

from world_sim.f5_world import F5World
from world_sim.market import MarketWorld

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
def f5_90_terminal():
    world = F5World(seed=SEED)
    for _ in range(FIXTURE_DAYS):
        world.step()
    comp = world.fertility._find_obj("CompaniesWorld")
    comp.true_up_terminal(
        world.market.spot_sold_by_op, FIXTURE_DAYS,
        contract_by_op=world.market.contract_sold_by_op,
        distributor_by_op=world.market.distributor_bought_by_op)
    return world


def test_closure_true_up_books_unnetted_sales():
    # TC14 eighth fix-first Q3 (register 4161-4183): own 360d world,
    # assertion reworded to the coverage rule -- a closure row books
    # unnetted sales for a (sale_day, op) pair, not "op closed"
    # (closure rows 691/498 at canonical scale are capped remainders
    # for LIVE ops, _book_closure_true_ups companies.py:1567+,
    # coverage-based).
    # Panel #3 Q2 (register 4497-4501): the closure-existence
    # falsifier is DROPPED -- the warehouse tree books no closure
    # rows by design (warehouse_sale correctly absent from true-up).
    # The coverage loop (ord_cov + tu_cov >= qty) + validate()
    # coverage gaps carry the weight; both pass on the build
    # canonical. The per-closure loop below iterates zero rows.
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

    rows = comp.spot_margin_rows
    assert rows, "no margin row booked in 360 days"
    closure = [r for r in rows if r.get("true_up") == "closure"]
    # Panel #3 Q2: no closure-existence falsifier (see header note).
    for r in closure:
        assert float(r["margin_due"]) == pytest.approx(0.0, abs=TOL)
        assert float(r["margin_paid_to_company"]) == pytest.approx(
            float(r["margin_on_sold"]), abs=TOL)
        assert float(r["margin_on_sold"]) == pytest.approx(
            float(r["sold_qty"]) * float(r["margin_rate"]), abs=TOL)
    ordinary = {}
    trueup = {}
    for r in rows:
        if r.get("true_up"):
            key = (int(r["day"]), str(r["operation_id"]))
            trueup[key] = trueup.get(key, 0.0) + float(r["sold_qty"])
        else:
            key = (int(r["day"]) - 1, str(r["operation_id"]))
            ordinary[key] = ordinary.get(key, 0.0) + float(r["sold_qty"])
    covered_only_by_trueup = 0
    # :23625: coverage is over the union of the three netted legs.
    sold_u = {}
    for _src in (mkt.spot_sold_by_op, mkt.contract_sold_by_op,
                 mkt.distributor_bought_by_op):
        for _k, _v in _src.items():
            sold_u[_k] = sold_u.get(_k, 0.0) + float(_v)
    for (day, op_id), qty in sorted(sold_u.items()):
        if day >= 360:
            continue
        qty = float(qty)
        ord_cov = ordinary.get((day, op_id), 0.0)
        tu_cov = trueup.get((day, op_id), 0.0)
        assert ord_cov + tu_cov >= qty - TOL, \
            f"day {day} op {op_id} sold {qty} never netted"
        if ord_cov < qty - TOL:
            covered_only_by_trueup += 1
    # Panel #3 Q2 (register 4497-4501): the covered-only-by-true-up
    # falsifier is DROPPED with the closure-existence falsifier --
    # on this tree ordinary rows fully cover every day<360 pair
    # (the loop above passes with tu_cov = 0), so no pair is
    # covered only by a true-up row by construction. The coverage
    # loop + validate() coverage gaps carry the weight.
    _, _, gaps = mkt.validate()
    assert not any("spot margin coverage" in g for g in gaps)


def test_terminal_true_up_nets_final_day_sales():
    # Re-scoped (lumber+metal re-rule Q3): the 90d fixture books no
    # terminal rows on the warehouse tree (no final-day sales at
    # day 90), so the terminal falsifier runs on the canonical-scale
    # world where final-day sales exist. Same assertions: every
    # final-day pair has a terminal row netting it exactly, leg
    # splits sum to the final-day writer totals, no 2b on terminal
    # rows, no coverage gaps.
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
        contract_by_op=mkt.contract_sold_by_op,
        distributor_by_op=mkt.distributor_bought_by_op)
    rows = comp.spot_margin_rows
    terminal = [r for r in rows if r.get("true_up") == "terminal"]
    assert terminal, "no terminal true-up row booked"
    assert all(int(r["day"]) == 360 for r in terminal)
    # :23625: final-day pairs are the union of the three netted legs.
    _sold_u = {}
    for _src in (mkt.spot_sold_by_op, mkt.contract_sold_by_op,
                 mkt.distributor_bought_by_op):
        for _k, _v in _src.items():
            _sold_u[_k] = _sold_u.get(_k, 0.0) + float(_v)
    final_pairs = {(op, qty) for (day, op), qty in _sold_u.items()
                   if day == 360 and float(qty) > 0.0}
    assert final_pairs, "no final-day sales recorded in 360 days"
    for op, qty in sorted(final_pairs):
        tu = [r for r in terminal if str(r["operation_id"]) == op]
        assert tu, f"final-day op {op} has no terminal row"
        assert sum(float(r["sold_qty"]) for r in tu) == pytest.approx(
            qty, abs=TOL)
        for r in tu:
            assert float(r["margin_due"]) == pytest.approx(0.0, abs=TOL)
            assert float(r["margin_paid_to_company"]) == pytest.approx(
                float(r["margin_on_sold"]), abs=TOL)
    # :23625: terminal rows carry the leg split; the contract +
    # Phase 2 columns sum to the final-day writer totals, and no
    # terminal row carries 2b (never netted, never clawed back).
    assert sum(float(r.get("contract_sold_qty", 0.0))
               for r in terminal) == pytest.approx(
        sum(float(q) for (d, _o), q in mkt.contract_sold_by_op.items()
            if d == 360), abs=TOL)
    assert sum(float(r.get("distributor_sold_qty", 0.0))
               for r in terminal) == pytest.approx(
        sum(float(q) for (d, _o), q in mkt.distributor_bought_by_op.items()
            if d == 360), abs=TOL)
    assert all(float(r.get("distributor_2b_qty", 0.0)) == pytest.approx(
        0.0, abs=TOL) for r in terminal)
    _, _, gaps = mkt.validate()
    assert not any("spot margin coverage" in g for g in gaps)


def test_aggregate_margin_identity_per_op(f5_90_terminal):
    comp = f5_90_terminal.fertility._find_obj("CompaniesWorld")
    rows = comp.spot_margin_rows
    by_op = {}
    for r in rows:
        oid = str(r["operation_id"])
        due, sold, paid = by_op.get(oid, (0.0, 0.0, 0.0))
        by_op[oid] = (due + float(r["margin_due"]),
                      sold + float(r["margin_on_sold"]),
                      paid + float(r["margin_paid_to_company"])
                      + float(r.get("margin_unpaid_sold", 0.0)))
    assert by_op, "no margin rows"
    worst = 0.0
    for oid, (due, sold, paid) in sorted(by_op.items()):
        gap = abs(paid - sold)
        worst = max(worst, gap)
        assert gap <= TOL, f"{oid} aggregate gap {gap:.6e}"
    assert worst <= TOL
    _, _, gaps = f5_90_terminal.market.validate()
    assert not any("spot margin aggregate" in g for g in gaps)


def test_coverage_check_flags_unnetted_pair():
    mkt = MarketWorld(seed=SEED)
    mkt.day = 10
    mkt.spot_sold_by_op[(5, "ent_fenley_metal_2")] = 10.0
    mkt.cw.operations["ent_fenley_metal_2"] = SimpleNamespace(
        margin=1.0, capacity=10.0, opened_day=1, town="Fenley", kind="enterprise", condition=1.0)
    mkt.cw.spot_margin_rows = []
    _, _, gaps = mkt.validate()
    assert any("spot margin coverage" in g and "ent_fenley_metal_2" in g
               and "day 5" in g for g in gaps)
    # A next-day ordinary row covering the qty clears the gap.
    mkt.cw.spot_margin_rows = [{
        "day": 6, "operation_id": "ent_fenley_metal_2", "town": "Fenley",
        "output_basis": "capacity", "margin_rate": 1.0,
        "margin_due": 10.0, "sold_qty": 10.0, "margin_on_sold": 10.0,
        "margin_paid_to_company": 10.0, "margin_unpaid_sold": 0.0,
        "true_up": ""}]
    _, _, gaps = mkt.validate()
    assert not any("spot margin coverage" in g for g in gaps)


def test_tamper_trueup_row_fails_margin_identity():
    mkt = MarketWorld(seed=SEED)
    mkt.day = 10
    mkt.cw.spot_margin_rows = [{
        "day": 5, "operation_id": "ent_fenley_metal_2", "town": "Fenley",
        "output_basis": "", "margin_rate": 1.0,
        "margin_due": 0.0, "sold_qty": 5.0,
        # True on_sold is 5.0; inflated by +1.0, as --tamper-trueup does.
        "margin_on_sold": 6.0,
        "margin_paid_to_company": 5.0, "margin_unpaid_sold": 0.0,
        "true_up": "closure"}]
    _, _, gaps = mkt.validate()
    assert any("spot margin" in g and "ent_fenley_metal_2" in g
               for g in gaps)
    # 6453 every margin gap site sole-caught by exact
    # message: per-row identity site and aggregate identity
    # site; widening either tolerance removes its message.
    assert any(g.startswith(
        "day 5 ent_fenley_metal_2: spot margin paid 5.000000 "
        "!= due 0.000000 - sold 6.000000") for g in gaps), gaps
    assert any(g.startswith(
        "spot margin aggregate identity: ent_fenley_metal_2 "
        "paid 5.000000 != due 0.000000 - on_sold 6.000000")
        for g in gaps), gaps


def test_terminal_true_up_dedup(f5_90_terminal):
    mkt = f5_90_terminal.market
    comp = f5_90_terminal.fertility._find_obj("CompaniesWorld")
    before = [r for r in comp.spot_margin_rows if r.get("true_up")]
    result = comp.true_up_terminal(mkt.spot_sold_by_op, FIXTURE_DAYS)
    assert result["rows_booked"] == 0
    after = [r for r in comp.spot_margin_rows if r.get("true_up")]
    assert len(after) == len(before)
    keys = [(int(r["day"]), str(r["operation_id"])) for r in after]
    assert len(set(keys)) == len(keys), "duplicate true-up row for a pair"


def test_no_true_up_row_for_covered_pairs(f5_90):
    mkt = f5_90.market
    comp = f5_90.fertility._find_obj("CompaniesWorld")
    rows = comp.spot_margin_rows
    ordinary = {}
    for r in rows:
        if r.get("true_up"):
            continue
        key = (int(r["day"]) - 1, str(r["operation_id"]))
        ordinary[key] = ordinary.get(key, 0.0) + float(r["sold_qty"])
    for (day, op_id), qty in sorted(mkt.spot_sold_by_op.items()):
        if day >= FIXTURE_DAYS:
            continue
        if ordinary.get((day, op_id), 0.0) >= float(qty) - TOL:
            assert not any(r.get("true_up") and int(r["day"]) == day
                           and str(r["operation_id"]) == op_id
                           for r in rows), \
                f"day {day} op {op_id} covered by an ordinary row and a true-up row"


# :23601 fix tests (register 3073-3097 Q1) ---------------------------
# Helpers: a minimal consistent bare world (ordinary row covers part
# of a sale day, a closure row covers the remainder) and the verbatim
# A5 attacks from the gate red-team report on the 90-day fixture.

def _bare_mkt_with_pair():
    mkt = MarketWorld(seed=SEED)
    mkt.day = 10
    mkt.spot_sold_by_op[(5, "ent_fenley_metal_2")] = 10.0
    mkt.cw.operations["ent_fenley_metal_2"] = SimpleNamespace(
        margin=2.0, capacity=6.0, opened_day=1, town="Fenley", kind="enterprise", condition=1.0)
    mkt.cw.spot_margin_rows = [
        {"day": 6, "operation_id": "ent_fenley_metal_2", "town": "Fenley",
         "output_basis": "capacity", "margin_rate": 2.0,
         "margin_due": 12.0, "sold_qty": 6.0, "margin_on_sold": 12.0,
         "margin_paid_to_company": 12.0, "margin_unpaid_sold": 0.0,
         "true_up": ""},
        {"day": 5, "operation_id": "ent_fenley_metal_2", "town": "Fenley",
         "output_basis": "", "margin_rate": 2.0,
         "margin_due": 0.0, "sold_qty": 4.0, "margin_on_sold": 8.0,
         "margin_paid_to_company": 8.0, "margin_unpaid_sold": 0.0,
         "true_up": "closure"}]
    return mkt


def _new_check_gaps(gaps):
    return [g for g in gaps if any(
        s in g for s in ("spot margin duplicate", "spot margin over-netted",
                         "spot margin rate", "spot margin sign",
                         "spot margin negative", "spot margin due",
                         "spot margin true-up due",
                         "spot margin sold_qty", "spot margin row before",
                         "spot margin row after", "spot margin content",
                         "spot margin split"))]


def _fixture_90():
    world = F5World(seed=SEED)
    for _ in range(FIXTURE_DAYS):
        world.step()
    return world


def _live_day90_op(mkt, comp):
    # 6457 dynamic selection: named (90, ent_corshire_metal_1)
    # sale dead under BA5 earner basis. Select max-sold live
    # day-90 spot sale with no booked row that day (ordinary
    # or true-up), margin/capacity >0. Same forgery asserts.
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
        _op = mkt.cw.operations.get(_oid)
        if (_op is None or float(_op.margin) <= 0
                or float(_op.capacity) <= 0):
            continue
        _cands.append((float(_q), str(_oid)))
    assert _cands, "no live unbooked day-90 spot sale"
    _cands.sort(key=lambda x: (-x[0], x[1]))
    return _cands[0][1], _cands[0][0]


def _live_terminal_row(mkt, comp):
    # 6457 dynamic selection: genuine terminal row day90
    # sold>TOL, rate/sold live-derived exact (closure-variant
    # form); max sold. Named metal_1 terminal row absent.
    _cands = []
    for _r in comp.spot_margin_rows:
        _oid = str(_r["operation_id"])
        if (_r.get("true_up") != "terminal"
                or int(_r["day"]) != FIXTURE_DAYS
                or float(_r["sold_qty"]) <= TOL
                or _oid not in mkt.cw.operations
                or (FIXTURE_DAYS, _oid)
                not in mkt.spot_sold_by_op):
            continue
        _op = mkt.cw.operations[_oid]
        if (abs(float(_r["margin_rate"])
                - float(_op.margin)) <= TOL
                and abs(float(_r["sold_qty"]) - float(
                    mkt.spot_sold_by_op[
                        (FIXTURE_DAYS, _oid)])) <= TOL):
            _cands.append(_r)
    assert _cands, "no live terminal row on fixture"
    _cands.sort(key=lambda r: (-float(r["sold_qty"]),
                               str(r["operation_id"])))
    return _cands[0]


def test_consistent_margin_rows_pass_new_checks():
    mkt = _bare_mkt_with_pair()
    _, _, gaps = mkt.validate()
    assert _new_check_gaps(gaps) == [], f"false positive: {gaps}"


def test_duplicate_trueup_row_fails_validation():
    # Fix #8 re-scope (panel #12 Q2(b) 2b; probe closure_rows_90
    # count 0): NO closure row exists on this tree by design
    # (panel #3 Q2), so the day-56 closure-row duplicate target
    # is absent. The duplicate mechanism is preserved on a
    # genuine terminal row booked by true_up_terminal(90):
    # (90, ent_corshire_metal_1), on_sold 16.957543782861638
    # S3 re-pin (remedy panel register 6032-6034): 17.73079265500859 -> 16.957543782861638; cause world_sim/market.py _settle_warehouse_sales government-backstop (S3 2b673e3c); finding hidden_files/s3-code-finding-2026-12-08/finding-report.md, register 6028-6031.
    # (measured live, /tmp/measure_term.py). A5(i) shape
    # unchanged: exact duplicate of a genuine true-up row fails
    # with duplicate + over-netted.
    world = _fixture_90()
    mkt = world.market
    comp = world.fertility._find_obj("CompaniesWorld")
    comp.true_up_terminal(mkt.spot_sold_by_op, FIXTURE_DAYS)
    target = [_live_terminal_row(mkt, comp)]
    assert len(target) == 1, "duplicate target row missing from fixture"
    # GP17 re-pin (leg-2 fail panel register 6057-6059; probe PASS hidden_files/gp17-attribution-probe-2026-12-12/report.md): 16.957543782861638 -> 16.90358982822669; cause live price reader sizing swap (world_sim/families.py, GP17 23855e35), reader-off control restored merge-108 pin exactly.
    # Invariant conversion (register 6090-6092 Q2/Q3, 6059(3)): absolute fixture pin deleted, no re-pin; identity/property form below, gap asserts verbatim, TOL 1e-6 unchanged. Prior re-pin history above retained.
    assert float(target[0]["sold_qty"]) > 0
    assert float(target[0]["margin_on_sold"]) > 0
    assert float(target[0]["margin_on_sold"]) == pytest.approx(
        float(target[0]["sold_qty"]) * float(target[0]["margin_rate"]),
        abs=TOL)
    comp.spot_margin_rows.append(dict(target[0]))
    _, _, gaps = world.market.validate()
    assert any("spot margin duplicate" in g for g in gaps)
    assert any("spot margin over-netted" in g for g in gaps)


def test_forged_trueup_row_fails_validation():
    # A5(ii) verbatim: consistent forged row, wrong qty/rate.
    # S3 re-pin (remedy panel register 6032-6034): 10.126459804591313 -> 10.116809765480728; cause world_sim/market.py _settle_warehouse_sales government-backstop (S3 2b673e3c); finding hidden_files/s3-code-finding-2026-12-08/finding-report.md, register 6028-6031.
    world = _fixture_90()
    mkt = world.market
    # Invariant conversion (register 6090-6092 Q2/Q3, 6059(3)): absolute fixture pin deleted, no re-pin; identity/property form below, gap asserts verbatim, TOL 1e-6 unchanged. Prior re-pin history above retained.
    _pairs = [(d, o) for (d, o), q in sorted(mkt.spot_sold_by_op.items())
              if d == 50 and float(q) > 0 and o in mkt.cw.operations]
    assert _pairs, "no day-50 sold pair"
    assert len(_pairs) > 0
    _fop = _pairs[0][1]
    assert _fop == sorted(o for _d, o in _pairs)[0]
    sold = mkt.spot_sold_by_op[(50, _fop)]
    assert sold > 0
    comp = world.fertility._find_obj("CompaniesWorld")
    _op = mkt.cw.operations[_fop]
    _forged_rate = float(_op.margin) / 2.0
    _forged_qty = float(sold) / 2.0
    _forged_on_sold = _forged_qty * _forged_rate
    comp.spot_margin_rows.append({
        "day": 50, "operation_id": _fop,
        "town": _op.town,
        "output_basis": "", "margin_rate": _forged_rate,
        "margin_due": 0.0, "sold_qty": _forged_qty,
        "margin_on_sold": _forged_on_sold,
        "margin_paid_to_company": _forged_on_sold,
        "margin_unpaid_sold": 0.0,
        "true_up": "closure"})
    _, _, gaps = mkt.validate()
    # No duplicate: the forged row is the only true-up row for the
    # pair (the ordinary row covered it fully, so no real closure
    # row exists). Over-netting + rate cross-check catch it.
    assert not any("spot margin duplicate" in g for g in gaps)
    assert any("spot margin over-netted" in g for g in gaps)
    assert any("spot margin rate" in g for g in gaps)


def test_rate_forged_trueup_row_fails_validation():
    # Mutated in place: same qty, wrong rate, self-consistent
    # on_sold/paid. Evades uniqueness, over-netting, per-row and
    # aggregate identities; only the rate cross-check catches it.
    mkt = _bare_mkt_with_pair()
    rows = mkt.cw.spot_margin_rows
    closure = [r for r in rows if r.get("true_up") == "closure"][0]
    closure["margin_rate"] = 2.5
    closure["margin_on_sold"] = 10.0
    closure["margin_paid_to_company"] = 10.0
    _, _, gaps = mkt.validate()
    assert any("spot margin rate" in g for g in gaps)
    assert not any("spot margin duplicate" in g for g in gaps)
    assert not any("spot margin over-netted" in g for g in gaps)
    assert not any("spot margin sign" in g for g in gaps)


def test_redated_duplicate_trueup_row_fails_validation():
    # A copy of the closure row re-dated +1 day: row-day uniqueness
    # misses it; sale-day keying + over-netting catches it.
    mkt = _bare_mkt_with_pair()
    mkt.spot_sold_by_op[(6, "ent_fenley_metal_2")] = 4.0
    mkt.cw.spot_margin_rows.append({
        "day": 7, "operation_id": "ent_fenley_metal_2", "town": "Fenley",
        "output_basis": "capacity", "margin_rate": 2.0,
        "margin_due": 12.0, "sold_qty": 4.0, "margin_on_sold": 8.0,
        "margin_paid_to_company": 8.0, "margin_unpaid_sold": 0.0,
        "true_up": ""})
    _, _, gaps = mkt.validate()
    assert _new_check_gaps(gaps) == [], f"clean setup must pass: {gaps}"
    closure = [r for r in mkt.cw.spot_margin_rows
               if r.get("true_up") == "closure"][0]
    redated = dict(closure)
    redated["day"] = 6
    mkt.cw.spot_margin_rows.append(redated)
    _, _, gaps = mkt.validate()
    assert any("spot margin over-netted" in g for g in gaps)
    assert not any("spot margin duplicate" in g for g in gaps)


def test_compensating_pair_trueup_rows_fail_validation():
    # +qty and -qty forged rows: sums cancel, so over-netting
    # misses; the negative qty (sign), the second true-up row
    # (uniqueness) and the wrong rate (3.0 vs live margin 2.0) catch
    # the pair -- corrected profile, register 3098-3122 §2.2.
    mkt = _bare_mkt_with_pair()
    rows = mkt.cw.spot_margin_rows
    rows.append({"day": 5, "operation_id": "ent_fenley_metal_2",
                 "town": "Fenley", "output_basis": "", "margin_rate": 3.0,
                 "margin_due": 0.0, "sold_qty": 5.0, "margin_on_sold": 15.0,
                 "margin_paid_to_company": 15.0,
                 "margin_unpaid_sold": 0.0, "true_up": "closure"})
    rows.append({"day": 5, "operation_id": "ent_fenley_metal_2",
                 "town": "Fenley", "output_basis": "", "margin_rate": 3.0,
                 "margin_due": 0.0, "sold_qty": -5.0, "margin_on_sold": -15.0,
                 "margin_paid_to_company": -15.0,
                 "margin_unpaid_sold": 0.0, "true_up": "closure"})
    _, _, gaps = mkt.validate()
    assert any("spot margin sign" in g or "spot margin negative" in g
               for g in gaps)
    assert any("spot margin duplicate" in g for g in gaps)
    assert any("spot margin rate mismatch" in g for g in gaps)
    assert not any("spot margin over-netted" in g for g in gaps)


def test_trueup_row_without_ordinary_row_uses_live_op_rate():
    # No ordinary row for the op: the rate source is the live
    # operation's margin (the source the terminal booking uses).
    mkt = MarketWorld(seed=SEED)
    mkt.day = 10
    mkt.spot_sold_by_op[(5, "ent_probe_op")] = 10.0
    mkt.cw.spot_margin_rows = [{
        "day": 5, "operation_id": "ent_probe_op", "town": "Fenley",
        "output_basis": "", "margin_rate": 2.5,
        "margin_due": 0.0, "sold_qty": 10.0, "margin_on_sold": 25.0,
        "margin_paid_to_company": 25.0, "margin_unpaid_sold": 0.0,
        "true_up": "closure"}]
    _, _, gaps = mkt.validate()
    assert any("spot margin rate: no rate source" in g for g in gaps)
    mkt.cw.operations["ent_probe_op"] = SimpleNamespace(
        margin=2.5, town="Fenley", kind="enterprise", condition=1.0)
    _, _, gaps = mkt.validate()
    assert not any("spot margin rate" in g for g in gaps)
    mkt.cw.operations["ent_probe_op"] = SimpleNamespace(
        margin=3.0, town="Fenley", kind="enterprise", condition=1.0)
    _, _, gaps = mkt.validate()
    assert any("spot margin rate mismatch" in g for g in gaps)


# :23601 fix 2 tests (register 3098-3122 Q1) ------------------------
# F1/F2 verbatim from the re-gate red-team report on the 90-day
# fixture; the live-op rate source re-proof; focused due/qty and
# lifespan checks on a bare world. A true-up row's day IS its sale
# day, so the F1/F2 terminal rows are dated day 90 (they net sale
# day 90); the forged ordinary rows are dated day 91 (they net sale
# day 90). No mkt.day bump is needed: every sale day is <= 90.

def test_f1_wrong_rate_ordinary_row_fails_validation():
    # F1 verbatim: forged ordinary row with rate 99.0 (true 3.1) plus
    # a terminal row priced off it. The rate cross-check against the
    # live op margin catches it; the last-ordinary-row rate would not
    # (the forgery IS the last ordinary row). The forged row also
    # trips the due and sold_qty checks (due 541.55 != 10.4 x 99.0;
    # qty 6.0 != min(sold 5.47, cap 10.4)); only the rate gap is
    # asserted here.
    # S3 test-side remedy (remedy panel register 6032-6034): re-based
    # from (90, ent_fenley_lumber_4), whose S3 value is None (row
    # ABSENT, step1 log:60-61) to the live day-90 sale (90,
    # ent_corshire_metal_1), sold 5.470175413826334; same rate
    # cross-check falsifier, no world_sim/ change; finding
    # hidden_files/s3-code-finding-2026-12-08/finding-report.md,
    # register 6028-6031.
    world = _fixture_90()
    mkt = world.market
    _f1op, sold = _live_day90_op(
        mkt, world.fertility._find_obj("CompaniesWorld"))
    # GP17 re-pin (leg-2 fail panel register 6057-6059; probe PASS hidden_files/gp17-attribution-probe-2026-12-12/report.md): 5.470175413826334 -> 5.452770912331189; cause live price reader sizing swap (world_sim/families.py, GP17 23855e35), reader-off control restored merge-108 pin exactly.
    # Invariant conversion (register 6090-6092 Q2/Q3, 6059(3)): absolute fixture pin deleted, no re-pin; identity/property form below, gap asserts verbatim, TOL 1e-6 unchanged. Prior re-pin history above retained.
    assert sold > 0
    op = mkt.cw.operations[_f1op]
    assert float(op.margin) > 0
    comp = world.fertility._find_obj("CompaniesWorld")
    _forged_qty = float(sold) + 0.5
    _term_qty = float(sold) - _forged_qty
    _due = float(sold) * 99.0
    comp.spot_margin_rows.append({
        "day": 91, "operation_id": _f1op,
        "town": op.town,
        "output_basis": "capacity", "margin_rate": 99.0,
        "margin_due": _due, "sold_qty": _forged_qty,
        "margin_on_sold": _forged_qty * 99.0,
        "margin_paid_to_company": _forged_qty * 99.0,
        "margin_unpaid_sold": 0.0,
        "true_up": ""})
    comp.spot_margin_rows.append({
        "day": 90, "operation_id": _f1op,
        "town": op.town,
        "output_basis": "", "margin_rate": 99.0,
        "margin_due": 0.0, "sold_qty": _term_qty,
        "margin_on_sold": _term_qty * 99.0,
        "margin_paid_to_company": _term_qty * 99.0,
        "margin_unpaid_sold": 0.0,
        "true_up": "terminal"})
    valid, _, gaps = mkt.validate()
    assert not valid
    assert any("spot margin rate mismatch" in g
               and _f1op in g for g in gaps)


def test_f2_shifted_duplicate_ordinary_row_fails_validation():
    # F2 verbatim: a copy of the day-90 ordinary row for
    # ent_fenley_tools_15 re-dated to day 91, plus a remainder
    # terminal row for sale day 90. The copy claims the day-89 qty
    # (1.7876...) on sale day 90, whose sold qty is 2.8026... and
    # capacity 10.0: the sold_qty check catches it (1.7876 !=
    # min(2.8026, 10.0)). The due check passes on the copy
    # (149.3 == 10.0 x 14.93) and the rate check passes (the copy
    # keeps the true rate), so only the sold_qty leg fires.
    # S3 re-pin (remedy panel register 6032-6034): 1.7953524266849628 -> 2.802676317118331; cause world_sim/market.py _settle_warehouse_sales government-backstop (S3 2b673e3c); finding hidden_files/s3-code-finding-2026-12-08/finding-report.md, register 6028-6031.
    # Day-89 qty also moved: real-row sold_qty 1.7736580346424298 -> 1.7876620097626663 (measured live, S3 tree).
    world = _fixture_90()
    mkt = world.market
    # GP17 re-pin (leg-2 fail panel register 6057-6059; probe PASS hidden_files/gp17-attribution-probe-2026-12-12/report.md): 2.802676317118331 -> 2.790641306177413; cause live price reader sizing swap (world_sim/families.py, GP17 23855e35), reader-off control restored merge-108 pin exactly.
    # Invariant conversion (register 6090-6092 Q2/Q3, 6059(3)): absolute fixture pin deleted, no re-pin; identity/property form below, gap asserts verbatim, TOL 1e-6 unchanged. Prior re-pin history above retained.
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
    sold = float(mkt.spot_sold_by_op[(90, _f2op)])
    assert sold > 0
    # GP17 re-pin derived (register 6057-6059): 1.7876620097626663 -> 1.7756269988217461; same cause, proof-measured live.
    # f2 probe (register 6091 Q3d): clean fixture gaps 0; stale
    # hardcoded rate/qty was the cause. Identities + live derive.
    assert float(real[0]["sold_qty"]) > 0
    assert float(real[0]["margin_on_sold"]) == pytest.approx(
        float(real[0]["sold_qty"]) * float(real[0]["margin_rate"]),
        abs=TOL)
    _op = mkt.cw.operations[_f2op]
    assert float(real[0]["margin_rate"]) == pytest.approx(
        float(_op.margin), abs=TOL)
    assert float(real[0]["margin_due"]) == pytest.approx(
        float(_op.capacity) * float(real[0]["margin_rate"]), abs=TOL)
    assert len(_cands) > 0
    _rate = float(real[0]["margin_rate"])
    _term_qty = float(sold) - float(real[0]["sold_qty"])
    copy = dict(real[0])
    copy["day"] = 91
    copy["sold_qty"] = float(sold)
    copy["margin_on_sold"] = float(sold) * _rate
    copy["margin_paid_to_company"] = float(sold) * _rate
    copy["margin_unpaid_sold"] = 0.0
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
    valid, _, gaps = mkt.validate()
    assert not valid
    assert any("spot margin sold_qty mismatch" in g
               and _f2op in g for g in gaps)
    assert not any("spot margin duplicate" in g for g in gaps)
    assert not any("spot margin rate" in g for g in gaps)


def test_rate_source_live_op_no_ordinary_row_fixture():
    # Rate-source re-proof (fix 1 §3 item 5, re-run under fix 2).
    # Re-scoped (lumber+metal re-rule Q3): ent_fenley_power_
    # distribution_1 never forms on the warehouse tree, and the 90d
    # fixture holds NO never-booked op at all (probe2: 21 ops, all
    # kind construction, 0 power_distribution) -- so the fabricated
    # pair uses a live never-booked op selected at test time on the
    # canonical-scale world (360d, HouseholdCashWorld over F5World,
    # day-22 coal event; probe3: 262 candidates, incl.
    # ent_corshire_power_distribution_1, distributor kind, margin
    # 2.0, capacity 8.96, opened_day 61). Predicate: registry
    # company None or kind generator/distributor, live margin > 0,
    # capacity >= 1.0, sold 0 on every day in all three legs, no
    # ordinary row, opened_day <= 354; prefer a power_distribution
    # op. The fabricated sale day's sold qty is set to 1.0 (same
    # fixture construction as the bare pair) and the row nets exactly
    # it. A row priced at the live margin passes every new check
    # EXCEPT the fix-5 never-booked gap: generator/distributor kinds
    # never get a _merge_day row (companies.py:1250), so any ordinary
    # row on the pair is a named gap (X8). The same row priced at
    # margin + 0.5 fails with a rate gap plus the never-booked gap
    # -- no due, sold_qty, lifespan, over-netted or duplicate gap
    # fires alongside them.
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
    _reg = getattr(comp, "registry", None)
    assert _reg is not None, "no registry on the canonical world"
    _cands = []
    for _o in sorted(mkt.cw.operations.values(),
                     key=lambda o: o.entity_id):
        try:
            _cc = _reg.company_for_source(_o.entity_id)
        except Exception:
            _cc = None
        if _cc is not None and getattr(_cc, "kind", None) not in (
                "generator", "distributor"):
            continue
        if float(getattr(_o, "margin", 0.0) or 0.0) <= 0:
            continue
        if float(getattr(_o, "capacity", 0.0) or 0.0) < 1.0:
            continue
        if int(getattr(_o, "opened_day", 999)) > 354:
            continue
        if any(float(q) > 0
               for (d, oid), q in mkt.spot_sold_by_op.items()
               if oid == _o.entity_id):
            continue
        if any(float(q) > 0
               for (d, oid), q in mkt.contract_sold_by_op.items()
               if oid == _o.entity_id):
            continue
        if any(float(q) > 0
               for (d, oid), q in mkt.distributor_bought_by_op.items()
               if oid == _o.entity_id):
            continue
        if any(not r.get("true_up")
               and str(r["operation_id"]) == _o.entity_id
               for r in comp.spot_margin_rows):
            continue
        _cands.append(_o)
    assert _cands, "no live never-booked op on the canonical world"
    _pd = [o for o in _cands if "power_distribution" in o.entity_id]
    op = _pd[0] if _pd else _cands[0]
    _op_id = op.entity_id
    _margin = float(op.margin)
    _cap = float(op.capacity)
    _sale = int(getattr(op, "opened_day", 0)) + 5
    mkt.spot_sold_by_op[(_sale, _op_id)] = 1.0
    comp.spot_margin_rows.append({
        "day": _sale + 1,
        "operation_id": _op_id,
        "town": str(getattr(op, "town", "Fenley")),
        "output_basis": "capacity", "margin_rate": _margin,
        "margin_due": _cap * _margin, "sold_qty": 1.0,
        "margin_on_sold": _margin,
        "margin_paid_to_company": _margin, "margin_unpaid_sold": 0.0,
        "true_up": ""})
    _, _, gaps = mkt.validate()
    # Fix 5 (iii): the consistent row fires ONLY the never-booked
    # gap -- the rate source still reads the live margin 2.0, and
    # no rate/due/qty/lifespan/over-netted/duplicate gap fires.
    _new = _new_check_gaps(gaps)
    assert len(_new) == 1, f"expected only the never-booked gap: {_new}"
    assert any("spot margin split: ordinary row present on "
               "never-booked pair" in g
               and _op_id in g for g in _new)
    _wrong = _margin + 0.5
    comp.spot_margin_rows[-1]["margin_rate"] = _wrong
    comp.spot_margin_rows[-1]["margin_on_sold"] = _wrong
    comp.spot_margin_rows[-1]["margin_due"] = _cap * _wrong
    comp.spot_margin_rows[-1]["margin_paid_to_company"] = _wrong
    valid, _, gaps = mkt.validate()
    assert not valid
    _new = _new_check_gaps(gaps)
    # Fix 3 profile: the wrong rate fires the field check (2.5 !=
    # live 2.0), the on_sold rate check (2.5 != 1.0 x 2.0), AND the
    # re-anchored due check (_cap x 2.5 != _cap x 2.0) -- all three
    # are the rate source firing; the never-booked gap (fix 5) fires
    # alongside them because the row sits on a distributor pair.
    assert any("spot margin rate field mismatch" in g for g in _new)
    assert any("spot margin rate mismatch" in g for g in _new)
    assert any("spot margin due mismatch" in g for g in _new)
    assert any("spot margin split: ordinary row present on "
               "never-booked pair" in g for g in _new)
    assert all(any(s in g for s in ("spot margin rate",
                                    "spot margin due",
                                    "spot margin split")) for g in _new)
    assert any(_op_id in g for g in _new)
    assert not any("spot margin over-netted" in g for g in gaps)
    assert not any("spot margin duplicate" in g for g in gaps)


def test_due_and_sold_qty_checks_catch_stale_booking():
    # Fix 2 §3: an ordinary capacity-basis row whose due is not
    # capacity x rate, and one whose sold_qty is not min(sold, cap),
    # each fail with a named gap; the clean pair passes.
    mkt = _bare_mkt_with_pair()
    rows = mkt.cw.spot_margin_rows
    ordinary = [r for r in rows if not r.get("true_up")][0]
    ordinary["margin_due"] = 99.0
    _, _, gaps = mkt.validate()
    assert any("spot margin due mismatch" in g for g in gaps)
    ordinary["margin_due"] = 12.0
    ordinary["sold_qty"] = 5.0
    ordinary["margin_on_sold"] = 10.0
    ordinary["margin_paid_to_company"] = 10.0
    _, _, gaps = mkt.validate()
    assert any("spot margin sold_qty mismatch" in g for g in gaps)


def test_lifespan_check_flags_row_outside_op_days():
    # Fix 2 §3: a row dated before the op opened and one dated after
    # the current day each fail with a named lifespan gap; rate, due
    # and sold_qty all pass on both rows, so only lifespan fires.
    mkt = MarketWorld(seed=SEED)
    mkt.day = 10
    mkt.spot_sold_by_op[(3, "ent_fenley_metal_2")] = 4.0
    mkt.spot_sold_by_op[(11, "ent_fenley_metal_2")] = 4.0
    mkt.cw.operations["ent_fenley_metal_2"] = SimpleNamespace(
        margin=2.0, capacity=6.0, opened_day=5, town="Fenley", kind="enterprise", condition=1.0)
    mkt.cw.spot_margin_rows = [
        {"day": 4, "operation_id": "ent_fenley_metal_2", "town": "Fenley",
         "output_basis": "capacity", "margin_rate": 2.0,
         "margin_due": 12.0, "sold_qty": 4.0, "margin_on_sold": 8.0,
         "margin_paid_to_company": 8.0, "margin_unpaid_sold": 0.0,
         "true_up": ""},
        {"day": 12, "operation_id": "ent_fenley_metal_2", "town": "Fenley",
         "output_basis": "capacity", "margin_rate": 2.0,
         "margin_due": 12.0, "sold_qty": 4.0, "margin_on_sold": 8.0,
         "margin_paid_to_company": 8.0, "margin_unpaid_sold": 0.0,
         "true_up": ""}]
    _, _, gaps = mkt.validate()
    assert any("spot margin row before op opened" in g for g in gaps)
    assert any("spot margin row after op current day" in g for g in gaps)


# :23601 fix 3 tests (register 3123-3147 Q1) ------------------------
# F3a/b/c/d verbatim from the re-gate 2 red-team report §5 on the
# 90-day fixture; F4 verbatim is NOT a closing test -- it still
# evades after this fix and is the F4 gap's (:23888) proof. In
# every F3 variant on_sold stays at qty x authoritative rate, so
# the on_sold rate check passes and only the field check (plus the
# re-anchored due check, where the row is capacity-basis) fires.
# The field gap name is "spot margin rate field mismatch", which
# does NOT contain "spot margin rate mismatch" as a substring.

def test_f3a_rate_field_only_ordinary_row_fails_validation():
    # F3a: live op, qty > 0. Real capacity-basis ordinary row for
    # the tools operation on day 35 (sale day 34). Forge only the
    # rate field to the chosen false rate 99.0, with due and paid
    # following as deltas from the captured row; qty and on_sold
    # stay untouched, so the on_sold rate check passes and the
    # field check plus the due check fire.
    # Gate-638 conversion (register 6171-6173, under 6091): the
    # fixture derives from the live row, never a trajectory absolute
    # and never the migration off-switch. Fixed pair and day, so
    # quantity drift stays benign while fixture death fails loud.
    world = _fixture_90()
    mkt = world.market
    comp = world.fertility._find_obj("CompaniesWorld")
    _cands = [r for r in comp.spot_margin_rows
              if not r.get("true_up") and int(r["day"]) == 35
              and str(r["operation_id"]) in mkt.cw.operations
              and float(r["sold_qty"]) > 0
              and float(r["margin_rate"]) > 0
              and str(r.get("output_basis")) == "capacity"]
    _cands.sort(key=lambda r: str(r["operation_id"]))
    assert _cands, "F3a source row missing from fixture"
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
    assert qty > 0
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
    forged_rate = 99.0
    assert abs(forged_rate - rate) > 1000 * TOL
    forged_due = capacity * forged_rate
    assert abs(forged_due - due) > 1000 * TOL
    real[0]["margin_rate"] = forged_rate
    real[0]["margin_due"] = forged_due
    # paid unchanged: identity paid+unpaid=on_sold holds
    valid, _, gaps = mkt.validate()
    assert not valid
    assert len(gaps) == 2, gaps
    assert any("spot margin rate field mismatch" in g and op in g
               and f"{forged_rate:.6f}" in g for g in gaps)
    assert any("spot margin due mismatch" in g and op in g
               and f"margin_due {forged_due:.6f}" in g for g in gaps)
    assert not any("spot margin rate mismatch" in g for g in gaps)


def test_f3b_qty_zero_rate_field_fails_validation():
    # F3b verbatim: live op, qty 0 -- the qty-0 vacuity. Real
    # capacity-basis ordinary row ent_fenley_iron_ore_1 day 12
    # (qty 0.0, on_sold 0.0, live margin 0.3, capacity 18.4):
    # rate 0.3->99.0, due 5.52->1821.6, paid 5.52->1821.6. The
    # on_sold check is vacuous at qty 0 (0 == 0 x auth); only the
    # field check (plus the re-anchored due check) fires.
    world = _fixture_90()
    mkt = world.market
    op = mkt.cw.operations["ent_fenley_iron_ore_1"]
    assert float(op.margin) == pytest.approx(0.3, abs=TOL)
    assert float(op.capacity) == pytest.approx(18.4, abs=TOL)
    comp = world.fertility._find_obj("CompaniesWorld")
    real = [r for r in comp.spot_margin_rows
            if not r.get("true_up") and int(r["day"]) == 12
            and str(r["operation_id"]) == "ent_fenley_iron_ore_1"]
    assert len(real) == 1, "F3b source row missing from fixture"
    assert float(real[0]["sold_qty"]) == pytest.approx(0.0, abs=TOL)
    assert float(real[0]["margin_rate"]) == pytest.approx(0.3, abs=TOL)
    assert float(real[0]["margin_due"]) == pytest.approx(5.52, abs=TOL)
    assert float(real[0]["margin_on_sold"]) == pytest.approx(0.0, abs=TOL)
    assert float(real[0]["margin_paid_to_company"]) == pytest.approx(
        0.0, abs=TOL)
    real[0]["margin_rate"] = 99.0
    real[0]["margin_due"] = 1821.6
    real[0]["margin_paid_to_company"] = 0.0
    valid, _, gaps = mkt.validate()
    assert not valid
    assert any("spot margin rate field mismatch" in g
               and "ent_fenley_iron_ore_1" in g for g in gaps)
    assert not any("spot margin rate mismatch" in g for g in gaps)


def test_f3c_closed_op_rate_field_fails_validation():
    # TC14 eighth fix-first Q2 (register 4161-4183): RE-SCOPED to a
    # constructed validator fixture. The canonical anchor is DROPPED:
    # closure rows 691/498 are capped remainders for LIVE ops
    # (_book_closure_true_ups, companies.py:1567+, coverage-based),
    # so no genuinely closed anchor op exists at canonical scale.
    # Build one: pick an op with capacity-basis ordinary rows, close
    # it on day D (last ordinary sale day + 1, with zero writer
    # entries for (D, op)), append a zero closure true-up row + a
    # closure timeline entry (reason "bankruptcy: company insolvent"
    # -- bankruptcy closes AFTER _merge_day, so a closure-day row is
    # in-bounds), remove the op from operations (rate authority then
    # falls back to the permit join, market.py:_permit_for), then run
    # the machinery orphan sweep so the op's live machine re-homes to
    # the town depot instead of failing the clean assert. Assert
    # validate() passes clean, then forge an ordinary row (day D+1,
    # rate auth+5) and assert the field + due gaps fire and the
    # rate-mismatch + duplicate gaps do not. Falsifier: rewritten
    # test fails to flag forgery, or passes on a forged clean
    # fixture, or no closed op constructible -> DROP with a panel
    # ruling (ninth panel).
    from world_sim.construction import LogEntry

    world = _fixture_90()
    mkt = world.market
    comp = world.fertility._find_obj("CompaniesWorld")
    rows = comp.spot_margin_rows
    # Capacity-basis ordinary rows, grouped by op.
    by_op = {}
    for r in rows:
        if r.get("true_up") or str(r.get("output_basis")) != "capacity":
            continue
        if float(r.get("margin_rate", 0.0)) <= 0:
            continue
        by_op.setdefault(str(r["operation_id"]), []).append(r)
    assert by_op, "no capacity-basis op in 90-day fixture"
    op_id = None
    anchor = None
    closure_day = None
    for cand in sorted(by_op):
        if cand not in mkt.cw.operations:
            continue  # already closed/removed in fixture
        ordinary = by_op[cand]
        last = max(ordinary, key=lambda r: int(r["day"]))
        D = int(last["day"])  # last ordinary sale day + 1
        # Zero writer entries for (D, op) and no ordinary row for
        # sale day D, so the zero closure row's legs are all 0.
        if (float(mkt.spot_sold_by_op.get((D, cand), 0.0)) != 0.0
                or float(mkt.contract_sold_by_op.get((D, cand), 0.0)) != 0.0
                or float(mkt.distributor_bought_by_op.get((D, cand), 0.0)) != 0.0):
            continue
        if any(not r.get("true_up") and int(r["day"]) - 1 == D
               and str(r["operation_id"]) == cand for r in rows):
            continue
        # Panel 6448 D attribution: BA2 orphan-facility gap is a
        # genuine bite when op deleted; select anchor with zero
        # producer facilities instead of masking facility state.
        if any(str(getattr(_f, "entity_id", "")).startswith(
                f"{cand}:producer:")
               for _f in getattr(mkt.cw, "facilities", {}).values()):
            continue
        margin = float(last["margin_rate"])
        op_id = cand
        anchor = (margin, float(last["margin_due"]) / margin,
                  str(last["town"]))
        closure_day = D
        break
    assert op_id is not None, "no closable anchor op in fixture"
    margin, capacity, town = anchor
    op = mkt.cw.operations[op_id]
    assert op_id in mkt.cw.operations
    # Genuinely close it: timeline entry + zero closure true-up row,
    # then remove the op (rate authority falls back to the permit
    # join). The closure row's sale day is the closure day itself.
    # The timeline entry goes on the CONSTRUCTION world's timeline
    # (market.py _op_lifespans reads cw.timeline); the row goes on
    # the CompaniesWorld's spot_margin_rows.
    mkt.cw.timeline.append(LogEntry(
        closure_day, "closure", op.name,
        "bankruptcy: company insolvent",
        op_id, town))
    comp.spot_margin_rows.append({
        "day": closure_day, "operation_id": op_id,
        "town": town, "output_basis": "capacity",
        "margin_rate": margin, "margin_due": 0.0,
        "sold_qty": 0.0, "margin_on_sold": 0.0,
        "margin_paid_to_company": 0.0,
        "contract_sold_qty": 0.0, "distributor_sold_qty": 0.0,
        "distributor_2b_qty": 0.0, "true_up": "closure"})
    del mkt.cw.operations[op_id]
    # Panel 6448 D: no facility close/stock masking. Forged bite
    # below must fire on rate/due gaps alone, clean fixture exact.
    # #6 re-rule Q2 (2026-11-28): deleting the anchor op orphans its
    # live machine (machine_0031 on ent_fenley_iron_ore_1 -- and all
    # 3 constructible anchors own exactly one live machine each, so
    # no machine-less anchor exists; a machine-owner guard cannot
    # pick). Run the production orphan sweep (machinery.py _orphans,
    # the same sweep MachineryWorld.step runs): the machine moves to
    # the town depot (depot_0100, Fenley) instead of failing the
    # clean-fixture assert on a self-inflicted gap. Probed live on
    # f14978b5: valid=True, gaps=[] after the sweep.
    _mw = world.fertility._find_obj("MachineryWorld")
    if _mw is not None:
        _mw._orphans()
    valid, _, gaps = mkt.validate()
    assert valid, f"clean constructed fixture fails: {gaps[:5]}"
    # Forge an ordinary row on the closure day (day closure_day + 1,
    # sale day closure_day): rate auth + 5, due capacity x forged.
    forged_rate = margin + 5.0
    forged_due = capacity * forged_rate
    comp.spot_margin_rows.append({
        "day": closure_day + 1, "operation_id": op_id,
        "town": town, "output_basis": "capacity",
        "margin_rate": forged_rate, "margin_due": forged_due,
        "sold_qty": 0.0,
        "margin_on_sold": 0.0, "margin_paid_to_company": 0.0,
        "margin_unpaid_sold": 0.0,
        "true_up": ""})
    valid, _, gaps = mkt.validate()
    assert not valid
    assert any("spot margin rate field mismatch" in g
               and op_id in g for g in gaps)
    assert any("spot margin due mismatch" in g
               and op_id in g for g in gaps)
    assert not any("spot margin rate mismatch" in g for g in gaps)
    assert not any("spot margin duplicate" in g for g in gaps)

def test_f3d_trueup_row_rate_field_fails_validation():
    # Fix #8 re-scope (panel #12 Q2(b) 2b; probe closure_rows_90
    # count 0): NO closure row exists on this tree by design
    # (panel #3 Q2), so the day-56 closure-row target is absent.
    # Rate-field-only mutation runs on the live day-35 tools_1
    # ordinary row instead (rate 14.26->99.0, on_sold and paid
    # unchanged). The field check is the only new check that
    # fires; the mechanism is unchanged, only the row kind.
    world = _fixture_90()
    mkt = world.market
    comp = world.fertility._find_obj("CompaniesWorld")
    real = [r for r in comp.spot_margin_rows
            if not r.get("true_up") and int(r["day"]) == 35
            and str(r["operation_id"]) == "ent_fenley_tools_1"]
    assert len(real) == 1, "F3d source row missing from fixture"
    assert float(real[0]["margin_rate"]) == pytest.approx(14.27, abs=TOL)  # 6457 legit trajectory pin
    real[0]["margin_rate"] = 99.0
    valid, _, gaps = mkt.validate()
    assert not valid
    assert any("spot margin rate field mismatch" in g
               and "ent_fenley_tools_1" in g for g in gaps)
    assert not any("spot margin rate mismatch" in g for g in gaps)
    assert not any("spot margin duplicate" in g for g in gaps)
    assert not any("spot margin over-netted" in g for g in gaps)


def test_f4_actual_basis_due_forgery_still_evades():
    # Fix #8 re-scope (panel #12 Q2(b) 2b; probe f4): NO
    # actual-basis ordinary row exists on this tree in 90d
    # (actual_basis_rows [], live_day61_row null) -- the F4 proof
    # fixture (ent_fenley_farm_1 day 61) is absent, so the
    # evasion cannot be demonstrated on a live row. The test now
    # asserts the measured absence (a tripwire: it fails if an
    # actual-basis row appears, and the F4 proof form must then
    # be restored). The F4 gap (:23888) itself is unchanged --
    # no actual-basis due source exists, so no shipped check
    # fires on such a row.
    world = _fixture_90()
    mkt = world.market
    comp = world.fertility._find_obj("CompaniesWorld")
    actual = [r for r in comp.spot_margin_rows
              if not r.get("true_up")
              and str(r.get("output_basis")) == "actual"]
    # Grid C+D (6267): tripwire fired -- actual-basis rows
    # live under C+D. Grid C split sweep 2026-12-23: absent
    # C-only. Conditional-on-cause form: live branch identity
    # longhand + forged row reds validate(); absent branch
    # measured absence with look-counters (ordinary rows live,
    # validate clean) -- D lane re-fires live branch automatic.
    if not actual:
        ordinary = [r for r in comp.spot_margin_rows
                    if not r.get("true_up")]
        assert ordinary, "no ordinary row to look at"
        _valid, _checks, _gaps = mkt.validate()
        assert _valid, _gaps
        return
    for r in actual:
        assert abs(float(r["margin_on_sold"])
                   - float(r["sold_qty"])
                   * float(r["margin_rate"])) <= TOL, r
        assert abs(float(r["margin_paid_to_company"])
                   + float(r.get("margin_unpaid_sold", 0.0))
                   - float(r["margin_on_sold"])) <= TOL, r
    _valid, _checks, _gaps = mkt.validate()
    assert _valid, _gaps
    _forged = dict(actual[0])
    _forged["day"] = FIXTURE_DAYS + 1
    _forged["margin_paid_to_company"] = (
        float(_forged["margin_paid_to_company"]) + 10.0)
    comp.spot_margin_rows.append(_forged)
    _valid, _checks, _gaps = mkt.validate()
    assert not _valid
    assert any("spot margin paid" in g
               and str(_forged["operation_id"]) in g
               for g in _gaps), _gaps


def test_x6_forged_ordinary_row_on_terminal_pair_fails_validation():
    # Fix #8 re-scope (panel #12 Q2(b) 2b): (90,
    # ent_corshire_lumber_9) does not exist (no sale day 90)
    # and no earlier lumber_9 day works (a genuine ordinary
    # row already exists for every live sale day). Target is
    # now (90, ent_corshire_metal_1), a live day-90 sale with
    # no ordinary row (fixture ends day 90). Forged ordinary
    # row day 91 (qty = sold, rate 3.1, due = cap x auth 32.24,
    # on_sold = qty x rate, paid = due - on_sold) + forged
    # terminal row day 90 qty 0.0. Sale day 90, sold 5.470175413826334, auth 3.1, cap 10.4.
    # S3 re-pin (remedy panel register 6032-6034): 5.719610533873738 -> 5.470175413826334; cause world_sim/market.py _settle_warehouse_sales government-backstop (S3 2b673e3c); finding hidden_files/s3-code-finding-2026-12-08/finding-report.md, register 6028-6031.
    world = _fixture_90()
    mkt = world.market
    # Invariant conversion (register 6090-6092 Q2/Q3, 6059(3)): absolute fixture pin deleted, no re-pin; identity/property form below, gap asserts verbatim, TOL 1e-6 unchanged. Prior re-pin history above retained.
    _x6op, sold = _live_day90_op(
        mkt, world.fertility._find_obj("CompaniesWorld"))
    op = mkt.cw.operations[_x6op]
    assert float(op.margin) > 0
    assert float(op.capacity) > 0
    # GP17 re-pin (leg-2 fail panel register 6057-6059; probe PASS hidden_files/gp17-attribution-probe-2026-12-12/report.md): 5.470175413826334 -> 5.452770912331189; cause live price reader sizing swap (world_sim/families.py, GP17 23855e35), reader-off control restored merge-108 pin exactly.
    assert sold > 0
    comp = world.fertility._find_obj("CompaniesWorld")
    _rate = float(op.margin)
    _due = float(op.capacity) * _rate
    comp.spot_margin_rows.append({
        "day": 91, "operation_id": _x6op,
        "town": op.town, "output_basis": "capacity",
        "margin_rate": _rate, "margin_due": _due, "sold_qty": sold,
        "margin_on_sold": sold * _rate,
        "margin_paid_to_company": sold * _rate,
        "margin_unpaid_sold": 0.0, "true_up": ""})
    comp.spot_margin_rows.append({
        "day": 90, "operation_id": _x6op,
        "town": op.town, "output_basis": "", "margin_rate": _rate,
        "margin_due": 0.0, "sold_qty": 0.0, "margin_on_sold": 0.0,
        "margin_paid_to_company": 0.0, "true_up": "terminal"})
    valid, _, gaps = mkt.validate()
    assert not valid
    assert any("spot margin split: ordinary row present on "
               "terminal/closure pair" in g
               and _x6op in g for g in gaps)
    assert any("spot margin split: true-up qty mismatch" in g
               and _x6op in g for g in gaps)
    assert not any("spot margin rate" in g for g in gaps)
    assert not any("spot margin over-netted" in g for g in gaps)
    assert not any("spot margin duplicate" in g for g in gaps)


def test_x6c_zeroed_terminal_row_plus_forged_ordinary_fails_validation():
    # Fix #8 re-scope (panel #12 Q2(b) 2b): the (90,
    # ent_corshire_lumber_9) terminal row does not exist (no
    # sale day 90). Genuine terminal row first for (90,
    # ent_corshire_metal_1) (op total paid 1414.367792536591), then zero it + add the
    # day-91 ordinary row; pair paid 1446.6077925365908, delta +32.24 = cap x auth.
    world = _fixture_90()
    mkt = world.market
    comp = world.fertility._find_obj("CompaniesWorld")
    comp.true_up_terminal(mkt.spot_sold_by_op, FIXTURE_DAYS)
    term = [_live_terminal_row(mkt, comp)]
    op = str(term[0]["operation_id"])
    assert len(term) == 1, "X6c terminal row missing from fixture"
    # S3 re-pin (remedy panel register 6032-6034): 5.719610533873738 -> 5.470175413826334; cause world_sim/market.py _settle_warehouse_sales government-backstop (S3 2b673e3c); finding hidden_files/s3-code-finding-2026-12-08/finding-report.md, register 6028-6031.
    # Paid sums also moved (same cause, measured live): paid_before 1411.873926731853 -> 1408.972936320907, paid_after 1444.113926731853 -> 1441.212936320907.
    # GP17 re-pin (leg-2 fail panel register 6057-6059; probe PASS hidden_files/gp17-attribution-probe-2026-12-12/report.md): 5.470175413826334 -> 5.452770912331189; cause live price reader sizing swap (world_sim/families.py, GP17 23855e35), reader-off control restored merge-108 pin exactly.
    # Invariant conversion (register 6090-6092 Q2/Q3, 6059(3)): absolute fixture pin deleted, no re-pin; identity/property form below, gap asserts verbatim, TOL 1e-6 unchanged. Prior re-pin history above retained.
    assert float(term[0]["sold_qty"]) > 0
    assert float(term[0]["margin_on_sold"]) == pytest.approx(
        float(term[0]["sold_qty"]) * float(term[0]["margin_rate"]),
        abs=TOL)
    _op = mkt.cw.operations[op]
    assert float(term[0]["margin_rate"]) == pytest.approx(
        float(_op.margin), abs=TOL)
    paid_before = sum(float(r["margin_paid_to_company"])
                      for r in comp.spot_margin_rows
                      if str(r["operation_id"]) == op)
    # GP17 re-pin derived (register 6057-6059): 1408.972936320907 -> 1409.2769506192233; same cause, proof-measured live.
    _due = float(_op.capacity) * float(_op.margin)
    term[0]["sold_qty"] = 0.0
    term[0]["margin_on_sold"] = 0.0
    term[0]["margin_paid_to_company"] = 0.0
    sold = float(mkt.spot_sold_by_op[(90, op)])
    _rate = float(_op.margin)
    comp.spot_margin_rows.append({
        "day": 91, "operation_id": op, "town": _op.town,
        "output_basis": "capacity", "margin_rate": _rate,
        "margin_due": _due, "sold_qty": sold,
        "margin_on_sold": sold * _rate,
        "margin_paid_to_company": sold * _rate,
        "margin_unpaid_sold": 0.0, "true_up": ""})
    paid_after = sum(float(r["margin_paid_to_company"])
                     for r in comp.spot_margin_rows
                     if str(r["operation_id"]) == op)
    # GP17 re-pin derived (register 6057-6059): 1441.212936320907 -> 1441.5169506192233; same cause, proof-measured live.
    assert paid_after - paid_before == pytest.approx(0.0, abs=TOL)
    valid, _, gaps = mkt.validate()
    assert not valid
    assert any("spot margin split: ordinary row present on "
               "terminal/closure pair" in g and op in g for g in gaps)
    assert any("spot margin split: true-up qty mismatch" in g
               and op in g for g in gaps)


def test_closure_variant_forged_ordinary_row_fails_validation():
    # Fix #8 re-scope (panel #12 Q2(b) 2b; probe closure_rows_90
    # count 0): NO closure row exists on this tree by design
    # (panel #3 Q2), so the genuine closure-row target
    # (ent_fenley_lumber_3 day 56) is absent. The split forgery
    # runs against a genuine terminal row booked by
    # true_up_terminal(90): (90, ent_corshire_metal_10), sold
    # 6.311740862107309, rate 2.43,
    # on_sold 15.33753029492076 (measured live,
    # /tmp/measure_term_postfix.py). Same split forgery, same asserts; the
    # variant now covers the terminal true-up kind.
    world = _fixture_90()
    mkt = world.market
    comp = world.fertility._find_obj("CompaniesWorld")
    comp.true_up_terminal(mkt.spot_sold_by_op, FIXTURE_DAYS)
    # Grid C+D (6267): property-select a terminal row day 90
    # sold>0 whose rate/sold derive live; no named target.
    # Step 7 ECOLOGY (6298): epsilon sold rows (~1e-15)
    # sort first and validator does not pair them; select
    # sold>TOL identity-form, gap asserts verbatim.
    _tcands = []
    for _r in comp.spot_margin_rows:
        _oid = str(_r["operation_id"])
        if (_r.get("true_up") != "terminal"
                or int(_r["day"]) != FIXTURE_DAYS
                or float(_r["sold_qty"]) <= TOL
                or _oid not in mkt.cw.operations
                or (FIXTURE_DAYS, _oid) not in mkt.spot_sold_by_op):
            continue
        _o = mkt.cw.operations[_oid]
        if (abs(float(_r["margin_rate"]) - float(_o.margin)) <= TOL
                and abs(float(_r["sold_qty"]) - float(
                    mkt.spot_sold_by_op[(FIXTURE_DAYS, _oid)])) <= TOL):
            _tcands.append(_r)
    _tcands.sort(key=lambda r: str(r["operation_id"]))
    assert _tcands, "no live terminal variant target row"
    term = [_tcands[0]]
    op = str(term[0]["operation_id"])
    # S3 re-pin (remedy panel register 6032-6034): 5.719610533873738 -> 6.311740862107309; cause world_sim/market.py _settle_warehouse_sales government-backstop (S3 2b673e3c); finding hidden_files/s3-code-finding-2026-12-08/finding-report.md, register 6028-6031.
    # Rate and on_sold also moved (same cause, measured live): rate 2.44 -> 2.43, on_sold 13.955849702651921 -> 15.33753029492076.
    # GP17 re-pin (leg-2 fail panel register 6057-6059; probe PASS hidden_files/gp17-attribution-probe-2026-12-12/report.md): 6.311740862107309 -> 6.291658744997526; cause live price reader sizing swap (world_sim/families.py, GP17 23855e35), reader-off control restored merge-108 pin exactly.
    # Invariant conversion (register 6090-6092 Q2/Q3, 6059(3)): absolute fixture pin deleted, no re-pin; identity/property form below, gap asserts verbatim, TOL 1e-6 unchanged. Prior re-pin history above retained.
    assert float(term[0]["sold_qty"]) > 0
    _op = mkt.cw.operations[op]
    assert float(term[0]["margin_rate"]) == pytest.approx(
        float(_op.margin), abs=TOL)
    # GP17 re-pin derived (register 6057-6059): 15.33753029492076 -> 15.288730750343989; same cause, proof-measured live.
    assert float(term[0]["margin_on_sold"]) == pytest.approx(
        float(term[0]["sold_qty"]) * float(term[0]["margin_rate"]),
        abs=TOL)
    sold = float(mkt.spot_sold_by_op[(90, op)])
    assert sold == pytest.approx(float(term[0]["sold_qty"]), abs=TOL)
    # GP17 re-pin (leg-2 fail panel register 6057-6059; probe PASS hidden_files/gp17-attribution-probe-2026-12-12/report.md): 6.311740862107309 -> 6.291658744997526; cause live price reader sizing swap (world_sim/families.py, GP17 23855e35), reader-off control restored merge-108 pin exactly.
    assert sold > 0
    term[0]["sold_qty"] = 0.0
    term[0]["margin_on_sold"] = 0.0
    term[0]["margin_paid_to_company"] = 0.0
    # Forged row built at the TRUE rate (2.43 on the S3 tree; was 2.44):
    # the split forgery must stay rate-clean, else the rate gap fires
    # and the test's "no rate gap" assert fails. Same S3 re-pin cause.
    _rate = float(term[0]["margin_rate"])
    _due = float(_op.capacity) * _rate
    comp.spot_margin_rows.append({
        "day": 91, "operation_id": op, "town": _op.town,
        "output_basis": "capacity", "margin_rate": _rate,
        "margin_due": _due, "sold_qty": sold,
        "margin_on_sold": sold * _rate,
        "margin_paid_to_company": sold * _rate,
        "margin_unpaid_sold": 0.0, "true_up": ""})
    valid, _, gaps = mkt.validate()
    assert not valid
    assert any("spot margin split: ordinary row present on "
               "terminal/closure pair" in g and op in g for g in gaps)
    assert any("spot margin split: true-up qty mismatch" in g
               and op in g for g in gaps)
    assert not any("spot margin rate" in g for g in gaps)
    assert not any("spot margin over-netted" in g for g in gaps)


def test_mirror_deleted_ordinary_row_fails_validation():
    # Mirror forgery (clause B): delete the ordinary row on a
    # booking-ran live pair with sold > 0 and add a full-qty
    # true-up row. Tools operation, ordinary row day 35, sale
    # day 34. The true-up IS the captured ordinary row with only
    # the forgery's defining changes, so full qty means captured
    # qty by construction. Only the split (B) gap fires.
    # Gate-638 conversion (register 6171-6173, under 6091): the
    # fixture derives from the live row, never a trajectory absolute
    # and never the migration off-switch. Fixed pair and day, so
    # quantity drift stays benign while fixture death fails loud.
    world = _fixture_90()
    mkt = world.market
    comp = world.fertility._find_obj("CompaniesWorld")
    _cands = [r for r in comp.spot_margin_rows
              if not r.get("true_up") and int(r["day"]) == 35
              and str(r["operation_id"]) in mkt.cw.operations
              and float(r["sold_qty"]) > 0
              and float(r["margin_rate"]) > 0
              and str(r.get("output_basis")) == "capacity"]
    _cands.sort(key=lambda r: str(r["operation_id"]))
    assert _cands, "mirror source row missing from fixture"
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
    assert qty > 0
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
    comp.spot_margin_rows.remove(real[0])
    forged = dict(live)
    forged.update({"day": 34, "output_basis": "", "margin_due": 0.0,
                   "margin_paid_to_company": on_sold,
                   "margin_unpaid_sold": 0.0,
                   "true_up": "closure"})
    comp.spot_margin_rows.append(forged)
    valid, _, gaps = mkt.validate()
    assert not valid
    assert len(gaps) == 1, gaps
    assert any("spot margin split: ordinary row absent on live pair" in g
               and op in g and f"sold {qty:.6f}" in g for g in gaps)
    assert not any("ordinary row present" in g for g in gaps)
    assert not any("spot margin rate" in g for g in gaps)
    assert not any("spot margin over-netted" in g for g in gaps)


# :23601 fix 5 tests (panel 5 Q1) ----------------------------------
# X7 / X7c / X8 / X10 verbatim from the re-gate 4 red-team report
# §7. All at true rates, so no other shipped check fires -- only
# the fix-5 checks catch them: the true-up due pin (X7/X7c) and
# the never-booked existence gap (X8/X10).

def test_x7_forged_trueup_row_nonzero_due_fails_validation():
    # X7: booking-ran tools pair, sale day 34, genuine
    # capacity-basis ordinary row day 35 present. Forge ONE
    # true-up row day 34 at the live rate (qty 0.0, due and paid
    # the chosen $10.00, on_sold 0.0, true_up "terminal"). The
    # $10.00 doesn't depend on qty; only the fixture derives live.
    # Gate-638 conversion (register 6171-6173, under 6091): the
    # fixture derives from the live row, never a trajectory absolute
    # and never the migration off-switch. Fixed pair and day, so
    # quantity drift stays benign while fixture death fails loud.
    world = _fixture_90()
    mkt = world.market
    comp = world.fertility._find_obj("CompaniesWorld")
    _cands = [r for r in comp.spot_margin_rows
              if not r.get("true_up") and int(r["day"]) == 35
              and str(r["operation_id"]) in mkt.cw.operations
              and float(r["sold_qty"]) > 0
              and float(r["margin_rate"]) > 0
              and str(r.get("output_basis")) == "capacity"]
    _cands.sort(key=lambda r: str(r["operation_id"]))
    assert _cands, "X7 source row missing from fixture"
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
    assert qty > 0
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
    forged_due = 10.00
    assert forged_due > 1000 * TOL
    paid_before = sum(float(r["margin_paid_to_company"])
                      for r in comp.spot_margin_rows
                      if str(r["operation_id"]) == op)
    comp.spot_margin_rows.append({
        "day": 34, "operation_id": op, "town": live["town"],
        "output_basis": "", "margin_rate": rate,
        "margin_due": forged_due, "sold_qty": 0.0,
        "margin_on_sold": 0.0,
        "margin_paid_to_company": 0.0, "margin_unpaid_sold": 0.0,
        "true_up": "terminal"})
    paid_after = sum(float(r["margin_paid_to_company"])
                     for r in comp.spot_margin_rows
                     if str(r["operation_id"]) == op)
    assert paid_after - paid_before == pytest.approx(0.0, abs=TOL)
    valid, _, gaps = mkt.validate()
    assert not valid
    assert len(gaps) == 2, gaps
    assert any("spot margin true-up due" in g and op in g
               and f"margin_due {forged_due:.6f}" in g for g in gaps)
    assert any("spot margin leg row" in g and op in g for g in gaps)
    assert not any("spot margin split" in g for g in gaps)
    assert not any("spot margin rate" in g for g in gaps)
    assert not any("spot margin over-netted" in g for g in gaps)
    assert not any("spot margin duplicate" in g for g in gaps)


def test_x7c_forged_trueup_row_cap_rate_due_fails_validation():
    # X7c: same pair as X7, forged due and paid = live capacity
    # x live rate (longhand from the captured operation and row,
    # never a booking helper), qty 0.0.
    # Gate-638 conversion (register 6171-6173, under 6091): the
    # fixture derives from the live row, never a trajectory absolute
    # and never the migration off-switch. Fixed pair and day, so
    # quantity drift stays benign while fixture death fails loud.
    world = _fixture_90()
    mkt = world.market
    comp = world.fertility._find_obj("CompaniesWorld")
    _cands = [r for r in comp.spot_margin_rows
              if not r.get("true_up") and int(r["day"]) == 35
              and str(r["operation_id"]) in mkt.cw.operations
              and float(r["sold_qty"]) > 0
              and float(r["margin_rate"]) > 0
              and str(r.get("output_basis")) == "capacity"]
    _cands.sort(key=lambda r: str(r["operation_id"]))
    assert _cands, "X7c source row missing from fixture"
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
    assert qty > 0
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
    forged_due = capacity * rate
    assert forged_due > 1000 * TOL
    paid_before = sum(float(r["margin_paid_to_company"])
                      for r in comp.spot_margin_rows
                      if str(r["operation_id"]) == op)
    comp.spot_margin_rows.append({
        "day": 34, "operation_id": op, "town": live["town"],
        "output_basis": "", "margin_rate": rate,
        "margin_due": forged_due, "sold_qty": 0.0,
        "margin_on_sold": 0.0,
        "margin_paid_to_company": 0.0, "margin_unpaid_sold": 0.0,
        "true_up": "terminal"})
    paid_after = sum(float(r["margin_paid_to_company"])
                     for r in comp.spot_margin_rows
                     if str(r["operation_id"]) == op)
    assert paid_after - paid_before == pytest.approx(0.0, abs=TOL)
    valid, _, gaps = mkt.validate()
    assert not valid
    assert len(gaps) == 2, gaps
    assert any("spot margin true-up due" in g and op in g
               and f"margin_due {forged_due:.6f}" in g for g in gaps)
    assert any("spot margin leg row" in g and op in g for g in gaps)
    assert not any("spot margin split" in g for g in gaps)
    assert not any("spot margin rate" in g for g in gaps)
    assert not any("spot margin over-netted" in g for g in gaps)
    assert not any("spot margin duplicate" in g for g in gaps)


def test_x8_forged_ordinary_row_on_never_booked_pair_fails_validation():
    # X8 verbatim: ent_fenley_power_distribution_1 (distributor
    # kind), sale day 25, sold 0.0, live margin 2.0, capacity 9.6,
    # opened day 26, town Fenley; _merge_day never books a row
    # (companies.py:1250). Forge ONE ordinary row day 26 (qty 0.0,
    # rate 2.0, due = cap x rate = 19.20, on_sold 0.0, paid 19.20,
    # output_basis "capacity"). Money claimed +$19.20.
    world = _fixture_90()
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
    assert (_day - 1, op) not in mkt.spot_sold_by_op
    assert not any(not r.get("true_up")
                   and str(r["operation_id"]) == op
                   for r in comp.spot_margin_rows)
    paid_before = sum(float(r["margin_paid_to_company"])
                      for r in comp.spot_margin_rows
                      if str(r["operation_id"]) == op)
    comp.spot_margin_rows.append({
        "day": _day, "operation_id": op, "town": _op.town,
        "output_basis": "capacity", "margin_rate": _rate,
        "margin_due": _due, "sold_qty": 0.0, "margin_on_sold": 0.0,
        "margin_paid_to_company": 0.0, "margin_unpaid_sold": 0.0,
        "true_up": ""})
    paid_after = sum(float(r["margin_paid_to_company"])
                     for r in comp.spot_margin_rows
                     if str(r["operation_id"]) == op)
    assert paid_after - paid_before == pytest.approx(0.0, abs=TOL)
    valid, _, gaps = mkt.validate()
    assert not valid
    assert any("spot margin split: ordinary row present on "
               "never-booked pair" in g and op in g for g in gaps)
    assert not any("spot margin true-up due" in g for g in gaps)
    assert not any("spot margin rate" in g for g in gaps)
    assert not any("spot margin over-netted" in g for g in gaps)
    assert not any("spot margin duplicate" in g for g in gaps)


def test_x10_opened_day_edge_forged_ordinary_row_fails_validation():
    # X10 verbatim: the opened-day edge of the same hole as X8.
    # Same op, same forged row day 26 (sale day 25 = opened_day -
    # 1): the lifespan rule explicitly blesses the boundary day,
    # so no lifespan gap fires -- only the never-booked gap
    # catches it. Population 12 (one per gen/dist op).
    world = _fixture_90()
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
    valid, _, gaps = mkt.validate()
    assert not valid
    assert any("spot margin split: ordinary row present on "
               "never-booked pair" in g and op in g for g in gaps)
    assert not any("spot margin row before op opened" in g
                   for g in gaps)
    assert not any("spot margin rate" in g for g in gaps)

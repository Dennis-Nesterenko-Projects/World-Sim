"""Settling tests for the materials-pool replacement (last generic
pool, register 6087-6089 RE-AUTHORIZE).

Settling check, verbatim amended (step-0 re-rule Q2): "on both
seeds 20261024 and 20261025 the 360-day settling run shows
facility-record stocks greater than 0 and facility-record sales
greater than 0 at the producer to warehouse link and drawn
quantities greater than 0 at the warehouse to site link for each
of lumber, metal, tools, and housing_material on each seed, and
drawn quantities greater than 0 in aggregate across the two seeds
at the warehouse to premises link for each of lumber, metal, and
housing_material, with the per-seed premises quantities filed
exactly including any zero, successful warehouse draws for grid
and generator maintenance greater than 0 where the parent shows 0
on each seed, with stock in equal to stock out plus stock
consumed exact to 1e-6 per facility per good, and zero reads or
writes of materials_stock_by_country or any successor aggregate;
the warehouse to premises tools link, and the distributor, store,
and household building-goods links, are filed at 0 and claimed by
no part of this lane."

Harness: F5World + HouseholdCashWorld canonical 360d, day-22 coal
event, both seeds. Link split is test-side wrap of
draw_from_warehouses classified by caller (dispatch Q7); no
production signature change. MATERIALS_SEED env restricts the
module fixture to one seed (tamper legs); unset runs both.

S7 line form amended by the L3b STOP panel (register 6183): the
per-seed line-success bar was merge-time divergence evidence, and
the L3b probe measured the denominator it never had -- threshold
1607/1657 line-days, stock-sufficient 1/0, payable all,
intersection 1/0, success 1 (day 66)/0, seed 20261025 missing by
0.017 tools. The test now bars threshold line-days > 0 and
opportunity-days == line-success-days exact from independent
counters, files canonical line success exact including zero, and
a real-path scenario carries the branch's existence teeth.
"""
import copy
import hashlib
import inspect
import json
import os
import pickle
import re
from collections import Counter, defaultdict
from pathlib import Path

import pytest

from world_sim.construction import (
    GRID_CONDITION_DECAY_LINE, GRID_MAINTENANCE_THRESHOLD, MAT_PRICES,
    STORAGE_REQUIREMENTS, CFacility, CLine, COperation,
    ConstructionWorld, facility_can_hold)
from world_sim.neutral_gen import PRIMARY_COUNTRY_ID, TOWN_IRON

SEEDS = (20261024, 20261025)
GOODS = ("lumber", "metal", "tools", "housing_material")
PREMISES_GOODS = ("lumber", "metal", "housing_material")
TOL = 1e-6
PREMISES_FILES = {"trades.py", "institutions.py", "courts.py",
                  "services.py"}


def _run(seed):
    from world_sim.f5_world import F5World
    from world_sim.household_cash import HouseholdCashWorld
    qty = defaultdict(float)
    calls = Counter()
    captures = []  # pending-sale rows added per draw, link-tagged
    maint = {"attempts": Counter(), "success": Counter()}
    orig_draw = ConstructionWorld.draw_from_warehouses
    orig_maint = ConstructionWorld._maintain
    orig_grid = ConstructionWorld._grid_maintenance
    # Register 6183/6186: line decision counters live in the
    # harness permanently, derived independently of production's
    # gate. The wrap pre-scans raw lines and facility records, sums
    # town stock directly (operating, can-hold from
    # STORAGE_REQUIREMENTS, distributor/store shelves excluded;
    # never warehouse_stock_in_town, never production's ok),
    # subtracts generator draws captured during that same call for
    # exact line-loop opening stock, then replays line draws in
    # call order. Distributor cash isn't debited in-call, so the
    # pre-scan cash is the decision cash. Invert or narrow the
    # production predicate and counters diverge from the timeline.
    line_counters = Counter()
    opportunity_days = []
    success_days = []
    call_events = []
    in_grid_call = {"active": False}

    def _town_stock(cw):
        stock = defaultdict(float)
        for fac in cw.facilities.values():
            if (fac.status != "operating"
                    or fac.kind in ("distributor", "store")):
                continue
            for good in ("tools", "metal"):
                required = STORAGE_REQUIREMENTS.get(
                    good, {}).get(fac.kind)
                if (required is not None
                        and required <= set(fac.provisions)):
                    stock[(fac.town, good)] += float(
                        fac.stock.get(good, 0.0))
        return dict(stock)

    def wrap_grid(self):
        lines = [{"dest": l.dest_town, "capacity": float(l.capacity),
                  "condition": max(
                      0.0, l.condition - GRID_CONDITION_DECAY_LINE)}
                 for l in self.lines.values()]
        distributors = {}
        for op in self.operations.values():
            if op.kind == "distributor" and op.town not in distributors:
                distributors[op.town] = float(op.cash)
        stock = _town_stock(self)
        timeline_before = len(self.timeline)
        del call_events[:]
        in_grid_call["active"] = True
        try:
            orig_grid(self)
        finally:
            in_grid_call["active"] = False
        line_events = []
        for ev in call_events:
            if ev.get("asset_id") in self.lines:
                line_events.append(ev)
            elif ev["caller"] in ("_maintain", "_grid_maintenance",
                                  "_grid_maint_execute"):
                key = (ev["town"], ev["good"])
                stock[key] = stock.get(key, 0.0) - ev["drawn"]
        line_counters["calls"] += 1
        line_counters["lines_max"] = max(
            line_counters["lines_max"], len(lines))
        day_opportunity = 0
        cursor = 0
        for line in lines:
            line_counters["line_days"] += 1
            if line["condition"] > GRID_MAINTENANCE_THRESHOLD:
                continue
            line_counters["threshold_line_days"] += 1
            line_counters["attempts"] += 1
            deficit = 1.0 - line["condition"]
            need = {"tools": deficit * line["capacity"] * 0.05,
                    "metal": deficit * line["capacity"] * 0.02}
            stocked = all(
                stock.get((line["dest"], g), 0.0) >= need[g] - 1e-9
                for g in need)
            cost = sum(need[g] * MAT_PRICES[g] for g in need)
            cash = distributors.get(line["dest"])
            payable = cash is None or cash >= cost - 1e-9
            line_counters["stock_line_days"] += stocked
            line_counters["payable_line_days"] += payable
            line_counters["no_distributor_line_days"] += cash is None
            # Grid A: obj/distributor cash gate deleted, sponsor
            # payer via warehouse sale; payable is diagnostic
            # only, stocked whole repair is the opportunity.
            if stocked:
                line_counters["intersection_line_days"] += 1
                day_opportunity += 1
                pair = line_events[cursor:cursor + 2]
                if len(pair) == 2 and all(
                        e["town"] == line["dest"] for e in pair):
                    for ev in pair:
                        stock[(ev["town"], ev["good"])] -= ev["drawn"]
                    cursor += 2
                    line_counters["intersection_with_draws"] += 1
                else:
                    line_counters["intersection_without_draws"] += 1
        line_counters["unconsumed_line_draws"] += (
            len(line_events) - cursor)
        line_success = sum(
            1 for e in self.timeline[timeline_before:]
            if e.kind == "grid_maintenance"
            and str(e.reason).startswith("line maintenance"))
        line_counters["line_success"] += line_success
        if day_opportunity:
            opportunity_days.append(self.day)
        if line_success:
            success_days.append(self.day)

    draw_kwargs = []

    def wrap_draw(self, *args, **kwargs):
        # Fail panel Q2: signature-transparent double. Prod
        # purpose/asset_id/maintenance kwargs are attribution;
        # record them, never reject or swallow silently.
        town, good = args[0], args[1]
        draw_kwargs.append(dict(kwargs))
        if kwargs.get("purpose") == "grid_maintenance":
            assert kwargs.get("asset_id"), (
                "grid maintenance draw without asset_id")
        before = len(self._warehouse_sales_pending)
        drawn = orig_draw(self, *args, **kwargs)
        frame = inspect.currentframe().f_back
        fn = frame.f_code.co_name
        fname = os.path.basename(frame.f_code.co_filename)
        if fn == "_advance_one_site":
            link = "site"
        elif fn == "_advance_one_premises" and fname in PREMISES_FILES:
            link = "premises"
        elif fn in ("_maintain", "_grid_maintenance",
                    "_grid_maint_execute"):
            link = "maintain"
        else:
            link = "other"
        if in_grid_call["active"]:
            call_events.append({"caller": fn, "town": town,
                                "good": good, "drawn": drawn,
                                "asset_id": kwargs.get("asset_id")})
        qty[f"{link}:{good}"] += drawn
        calls[f"{link}:{good}"] += 1
        for row in self._warehouse_sales_pending[before:]:
            captures.append({"link": link, **dict(row)})
        return drawn

    def wrap_maint(self, kind, obj):
        maint["attempts"][kind] += 1
        ok = orig_maint(self, kind, obj)
        if ok:
            maint["success"][kind] += 1
        return ok

    ConstructionWorld.draw_from_warehouses = wrap_draw
    ConstructionWorld._maintain = wrap_maint
    ConstructionWorld._grid_maintenance = wrap_grid
    try:
        f5 = F5World(seed=seed)
        world = HouseholdCashWorld(base=f5)
        cw = f5.fertility.cw
        market = f5.market
        for day in range(1, 361):
            if day == 22:
                try:
                    cw.towns[TOWN_IRON].resources["coal"] = 100
                except Exception:
                    pass
            world.step()
    finally:
        ConstructionWorld.draw_from_warehouses = orig_draw
        ConstructionWorld._maintain = orig_maint
        ConstructionWorld._grid_maintenance = orig_grid
    facs = list(cw.facilities.values())
    identity_err = 0.0
    capacity_violations = 0
    stock_not_can_hold = 0
    for fac in facs:
        for good in GOODS:
            stock = float(fac.stock.get(good, 0.0))
            lhs = (float(fac.bought.get(good, 0.0))
                   + float(fac.recycled.get(good, 0.0))
                   - float(fac.sold.get(good, 0.0))
                   - float(fac.loss.get(good, 0.0)))
            identity_err = max(identity_err, abs(lhs - stock))
            if stock < -TOL or stock > float(
                    fac.capacity.get(good, 0.0)) + TOL:
                capacity_violations += 1
            if stock > 0.0 and not facility_can_hold(fac, good):
                stock_not_can_hold += 1
    # Cash: match pending captures to settlement rows (multiset on
    # facility/town/good/qty); debit == seller credit + tax exact.
    sales = list(getattr(market, "warehouse_sales", []) or [])
    sale_pool = defaultdict(list)
    for row in sales:
        sale_pool[(row["facility_id"], row["town"], row["good"],
                   float(row["qty"]))].append(row)
    cash = defaultdict(lambda: {"debit": 0.0, "credit": 0.0,
                                "qty": 0.0, "matched": 0})
    unmatched = 0
    for cap in captures:
        key = (cap["facility_id"], cap["town"], cap["good"],
               float(cap["qty"]))
        if sale_pool.get(key):
            row = sale_pool[key].pop()
            slot = cash[cap["link"]]
            slot["debit"] += float(row["amount"])
            slot["credit"] += (float(row["seller_received"])
                               + float(row["tax"]))
            slot["qty"] += float(row["qty"])
            slot["matched"] += 1
        else:
            unmatched += 1
    # Producer -> warehouse cash: warehouse-buyer spot rows.
    producer = {g: {"qty": 0.0, "debit": 0.0, "credit": 0.0}
                for g in GOODS}
    for row in getattr(market, "spot_settlements", []) or []:
        if (str(row.get("buyer_id", "")).startswith("warehouse:")
                and row.get("good") in producer
                and float(row.get("amount_paid", 0.0)) > 0.0):
            slot = producer[row["good"]]
            slot["qty"] += float(row["qty"])
            slot["debit"] += float(row["amount_paid"])
            slot["credit"] += (float(row["seller_received"])
                               + float(row["tax"]))
    grid_success = sum(
        1 for e in cw.timeline if e.kind == "grid_maintenance")
    food = f5.spine.food
    validate_report = cw.validate()
    summary = {
        "seed": seed,
        "draw_qty": dict(sorted(qty.items())),
        "draw_calls": dict(sorted(calls.items())),
        "grid_maint_draws": sum(
            1 for k in draw_kwargs
            if k.get("purpose") == "grid_maintenance"
            and k.get("asset_id")),
        "facility_stock": {g: sum(float(f.stock.get(g, 0.0))
                                  for f in facs) for g in GOODS},
        "facility_bought": {g: sum(float(f.bought.get(g, 0.0))
                                   for f in facs) for g in GOODS},
        "facility_sold": {g: sum(float(f.sold.get(g, 0.0))
                                 for f in facs) for g in GOODS},
        "store_building_goods": {
            g: sum(float(f.stock.get(g, 0.0)) + float(f.bought.get(g, 0.0))
                   + float(f.sold.get(g, 0.0))
                   for f in facs if f.kind == "store") for g in GOODS},
        # Successor S1 (register 6132): per-holder shelf sums
        # and the wholesale rows of the same run, so the
        # converted check reconciles holders against rows
        # instead of asserting a filed zero.
        "holder_goods": {
            kind: {g: {k: sum(float(getattr(f, k).get(g, 0.0))
                              for f in facs if f.kind == kind)
                       for k in ("stock", "bought", "sold", "loss",
                                 "recycled", "capacity")}
                   for g in GOODS}
            for kind in ("store", "distributor", "warehouse")},
        "successor": {
            f"{link}:{g}": {
                "qty": sum(float(r["qty"]) for r in
                           getattr(market, "successor_sales", []) or []
                           if r["link"] == link and r["good"] == g),
                "amount": sum(float(r["amount"]) for r in
                              getattr(market, "successor_sales", []) or []
                              if r["link"] == link and r["good"] == g),
                "debit_gap": max(
                    (abs(float(r.get("family_debit", r["amount"]))
                         - float(r["seller_received"]) - float(r["tax"]))
                     for r in getattr(market, "successor_sales", []) or []
                     if r["link"] == link and r["good"] == g),
                    default=0.0)}
            for link in ("warehouse_to_distributor",
                         "distributor_to_store", "transport_exit",
                         "store_to_household")
            for g in GOODS},
        "identity_err": identity_err,
        "capacity_violations": capacity_violations,
        "stock_not_can_hold": stock_not_can_hold,
        "maintain_attempts": dict(maint["attempts"]),
        "maintain_success": dict(maint["success"]),
        "grid_line_success": grid_success - maint["success"].get(
            "generator", 0),
        "line_counters": dict(line_counters),
        "line_opportunity_days": opportunity_days,
        "line_success_days": success_days,
        "cash_by_link": {k: dict(v) for k, v in sorted(cash.items())},
        "cash_unmatched": unmatched,
        "producer_cash": producer,
        "pending_end": len(cw._warehouse_sales_pending),
        "seeding_totals": cw.tc1_seeding_totals(),
        "legacy_pending": {k: dict(v) for k, v in
                           cw._legacy_materials_pending.items()},
        "farms": sum(1 for o in cw.operations.values()
                     if o.kind == "farm"),
        "food_produced": float(sum(
            s.food_produced_cum for s in food.town_state.values())),
        "validate_passed": bool(validate_report.passed),
        "validate_gaps": list(validate_report.gaps),
        "validate_checks_n": len(validate_report.checks),
        "operations_n": len(cw.operations),
        "sponsor_decisions_n": len(cw.sponsor_decisions),
        "absent": {
            name: not hasattr(cw, name) for name in (
                "materials_stock_by_country", "materials_stock",
                "pool_stock", "materials_of", "tools_pool_draw_total")},
    }
    summary["md5"] = hashlib.md5(json.dumps(
        {k: v for k, v in summary.items() if k != "md5"},
        sort_keys=True, default=str).encode()).hexdigest()
    return summary


@pytest.fixture(scope="module")
def runs():
    env = os.environ.get("MATERIALS_SEED")
    seeds = (int(env),) if env else SEEDS
    return {seed: _run(seed) for seed in seeds}


def _check_e1(run):
    """E1 per-seed links; raises AssertionError naming the link."""
    for good in GOODS:
        assert run["facility_stock"][good] > 0.0, (
            f"producer->warehouse stock {good} = 0 seed {run['seed']}")
        assert run["facility_bought"][good] > 0.0, (
            f"producer->warehouse bought {good} = 0 seed {run['seed']}")
        assert run["facility_sold"][good] > 0.0, (
            f"warehouse sales {good} = 0 seed {run['seed']}")
        assert run["draw_qty"].get(f"site:{good}", 0.0) > 0.0, (
            f"warehouse->site {good} = 0 seed {run['seed']}")
        prod = run["producer_cash"][good]
        assert prod["qty"] > 0.0 and prod["debit"] > 0.0, (
            f"producer cash {good} = 0 seed {run['seed']}")
        assert abs(prod["debit"] - prod["credit"]) <= 1e-6, (
            f"producer debit != credit {good} seed {run['seed']}")
    # Premises tools filed 0, asserted exact both seeds.
    assert run["draw_qty"].get("premises:tools", 0.0) == 0.0, (
        f"premises tools != 0 seed {run['seed']} "
        "(definition changed outside closed set)")
    for link in ("site", "premises", "maintain"):
        slot = run["cash_by_link"].get(
            link, {"debit": 0.0, "credit": 0.0})
        assert abs(slot["debit"] - slot["credit"]) <= 1e-6, (
            f"{link} cash debit != credit seed {run['seed']}")
    site_cash = run["cash_by_link"].get("site", {"debit": 0.0})
    assert site_cash["debit"] > 0.0, (
        f"site cash debit = 0 seed {run['seed']}")


@pytest.mark.parametrize("seed", SEEDS)
def test_s1_e1_links_per_seed(runs, seed):
    if seed not in runs:
        pytest.skip("single-seed tamper mode")
    _check_e1(runs[seed])


def test_s1_premises_aggregate_across_seeds(runs):
    # Per-seed quantities filed exact including zero (parent:
    # seed20261024 0/0/0, seed20261025 45.0/30.0/45.0); aggregate
    # across seeds > 0 per actual premises good binds.
    for good in PREMISES_GOODS:
        per_seed = {seed: runs[seed]["draw_qty"].get(
            f"premises:{good}", 0.0) for seed in runs}
        assert sum(per_seed.values()) > 0.0, (
            f"premises aggregate {good} = 0 per-seed {per_seed}")
    for seed, run in runs.items():
        assert run["draw_qty"].get("premises:tools", 0.0) == 0.0, seed


@pytest.mark.parametrize("seed", SEEDS)
def test_s7_maintain_grid_divergence_per_seed(runs, seed):
    if seed not in runs:
        pytest.skip("single-seed tamper mode")
    run = runs[seed]
    # Parent success 0 both seeds (E0/step-0). Generator > 0 still
    # binds per seed. The line bar takes the register 6183 form:
    # canonical line success is filed exact including zero (L3b:
    # 1 on 20261024 day 66, 0 on 20261025, closest tools shortfall
    # 0.017), threshold line-days > 0 binds so the run can't pass
    # because nothing degraded, and opportunity-days must equal
    # line-success-days exactly -- an opportunity production
    # missed, or a success the independent counters can't see,
    # both fail here. Existence teeth for the branch live in
    # test_s7_line_maintenance_scenario below; nobody claims line
    # maintenance happens canonically per seed.
    assert run["maintain_attempts"].get("generator", 0) > 0, seed
    assert run["maintain_success"].get("generator", 0) > 0, (
        f"S7 generator maintenance success = 0 seed {seed}")
    counters = run["line_counters"]
    filed = {"seed": seed, "line_success": run["grid_line_success"],
             "counters": counters,
             "opportunity_days": run["line_opportunity_days"],
             "success_days": run["line_success_days"]}
    assert counters.get("lines_max", 0) > 0, filed
    assert counters.get("threshold_line_days", 0) > 0, (
        f"S7 no line ever degraded seed {seed}: {filed}")
    assert run["line_opportunity_days"] == run["line_success_days"], (
        f"S7 opportunity-days != line-success-days: {filed}")
    assert counters.get("intersection_without_draws", 0) == 0, filed
    assert counters.get("unconsumed_line_draws", 0) == 0, filed
    assert counters.get("line_success", 0) == run["grid_line_success"], (
        filed)
    assert run["grid_maint_draws"] > 0, (
        f"no purpose=grid_maintenance draw recorded seed {seed}")
    assert run["draw_qty"].get("maintain:tools", 0.0) > 0.0, seed
    assert run["draw_qty"].get("maintain:metal", 0.0) > 0.0, seed
    slot = run["cash_by_link"].get("maintain", {"debit": 0.0})
    assert slot["debit"] > 0.0, f"maintain cash debit = 0 seed {seed}"


@pytest.mark.parametrize("seed", SEEDS)
def test_e2_e3_absence_identity_capacity_per_seed(runs, seed):
    if seed not in runs:
        pytest.skip("single-seed tamper mode")
    run = runs[seed]
    assert all(run["absent"].values()), run["absent"]
    assert all(v == 0.0 for v in run["seeding_totals"].values()), (
        run["seeding_totals"])
    assert run["legacy_pending"] == {}, run["legacy_pending"]
    assert run["identity_err"] <= TOL, run["identity_err"]
    assert run["capacity_violations"] == 0
    assert run["stock_not_can_hold"] == 0
    # Register 6132 invariant conversion: the filed zero was
    # this lane's scope fence, and successor S1 is the lane
    # that builds the distributor and store building-goods
    # links. Lumber and metal stay exactly 0 on store shelves
    # (wholesale scope is tools + housing_material only).
    # Tools and housing reconcile in the same run: every
    # link cell live, transport exit exactly 0, stores
    # bought exactly what the rows sold and sold nothing
    # onward (retail is a later lane), stock conserved per
    # holder inside capacity. Identity and capacity above
    # already cover every facility and good; no literal
    # from the build enters here.
    for good in ("lumber", "metal"):
        assert run["store_building_goods"][good] == 0.0, (
            good, run["store_building_goods"])
        assert run["successor"][f"distributor_to_store:{good}"]["qty"] \
            == 0.0
    for good in ("tools", "housing_material"):
        for link in ("warehouse_to_distributor", "distributor_to_store"):
            cell = run["successor"][f"{link}:{good}"]
            assert cell["qty"] > 0.0 and cell["amount"] > 0.0, (
                link, good, cell)
            assert cell["debit_gap"] <= TOL, (link, good, cell)
        assert run["successor"][f"transport_exit:{good}"]["qty"] == 0.0
        store = run["holder_goods"]["store"][good]
        sold_rows = run["successor"][f"distributor_to_store:{good}"]["qty"]
        assert abs(store["bought"] - sold_rows) <= TOL, (good, store)
        # Register 6138: retail is the lane that sells the shelf
        # onward, so sold reconciles against the retail rows and
        # the shelf may end empty. Identity, never a literal.
        retail = run["successor"][f"store_to_household:{good}"]
        assert retail["qty"] > 0.0 and retail["amount"] > 0.0, (
            good, retail)
        assert retail["debit_gap"] <= TOL
        assert abs(store["sold"] - retail["qty"]) <= TOL, (good, store)
        assert abs(store["stock"] - (store["bought"] + store["recycled"]
                                     - store["sold"]
                                     - store["loss"])) <= TOL
        assert 0.0 <= store["stock"] <= store["capacity"] + TOL
        dist = run["holder_goods"]["distributor"][good]
        assert dist["bought"] > 0.0, (good, dist)
        assert abs(dist["stock"] - (dist["bought"] + dist["recycled"]
                                    - dist["sold"]
                                    - dist["loss"])) <= TOL
        assert 0.0 <= dist["stock"] <= dist["capacity"] + TOL
        assert dist["sold"] >= sold_rows - TOL, (good, dist)
    # Register 6247: 6246 partition form verbatim, both seeds,
    # no seed branch (seed25 full strength via same form).
    # Orphan gaps are sponsor-owned; every other bucket reds,
    # count reported never pinned. Expiry: when the
    # sponsor/formation lane lands, restore validate().passed
    # + gaps == [] or re-rule; orphan expectation gaps 4 -> 0.
    assert run["operations_n"] > 0, f"0 operations seed {seed}; vacuous"
    assert run["sponsor_decisions_n"] > 0, \
        f"0 sponsor decisions seed {seed}; vacuous"
    assert run["validate_checks_n"] > 0, \
        f"0 validate checks seed {seed}; vacuous"

    def _bucket(gap):
        if str(gap).endswith("has no downstream buyer"):
            return "no downstream buyer"
        return str(gap)

    buckets = Counter(_bucket(g) for g in run["validate_gaps"])
    assert run["validate_passed"] == (run["validate_gaps"] == []), (
        f"validate passed/gaps inconsistent seed {seed}: "
        f"passed={run['validate_passed']} "
        f"gaps={len(run['validate_gaps'])} buckets={dict(buckets)}")
    assert set(buckets) <= {"no downstream buyer"}, (
        f"non-orphan validate gaps seed {seed}: "
        f"gaps={len(run['validate_gaps'])} buckets={dict(buckets)}")
    assert run["md5"], seed


@pytest.mark.parametrize("seed", SEEDS)
def test_s2_farm_l5_per_seed(runs, seed):
    if seed not in runs:
        pytest.skip("single-seed tamper mode")
    assert runs[seed]["farms"] > 0, seed
    assert runs[seed]["food_produced"] > 0.0, seed


def test_s4_no_pool_residue_static():
    # Zero live pool references in world_sim. Exclusions: the ruled
    # migration in construction.py must name the legacy keys to
    # detect/delete them (pop / membership / docstring lines), and
    # comment-only history lines. Everything else is a reader or
    # writer and fails.
    root = Path(__file__).resolve().parent.parent / "world_sim"
    patterns = (r"\.materials_stock\b", r"\bpool_stock\s*\(",
                r"\bmaterials_of\s*\(", r"\bSEED_STOCK\b",
                r"\b_ensure_pools\b", r"\b_tc1_seed_warehouses\b",
                r"\btools_pool_draw_total\b",
                r"\bmaterials_stock_by_country\b")
    hits = []
    for path in sorted(root.rglob("*.py")):
        for i, line in enumerate(
                path.read_text().splitlines(), 1):
            stripped = line.strip()
            if stripped.startswith("#"):
                continue
            if path.name == "construction.py" and (
                    'd.pop("materials_stock' in line
                    or 'd.pop("tools_pool_draw_total"' in line
                    or '"materials_stock' in line
                    or "materials_stock" in line
                    and ("pre-border" in line or "post-border" in line)):
                continue
            for pat in patterns:
                if re.search(pat, line):
                    hits.append(f"{path.name}:{i}: {stripped[:100]}")
    assert hits == [], hits


def test_s6_tamper_checks_bite(runs):
    # A check that cannot fail is not a check: zeroing each link in
    # a copy of the measured summary must break _check_e1 / S7 /
    # premises aggregate exactly as a production tamper would.
    seed = sorted(runs)[0]
    base = runs[seed]
    _check_e1(base)
    for link_good in ("site:lumber", "site:tools"):
        tampered = copy.deepcopy(base)
        tampered["draw_qty"][link_good] = 0.0
        with pytest.raises(AssertionError):
            _check_e1(tampered)
    tampered = copy.deepcopy(base)
    tampered["facility_bought"]["metal"] = 0.0
    with pytest.raises(AssertionError):
        _check_e1(tampered)
    tampered = copy.deepcopy(base)
    tampered["draw_qty"]["premises:tools"] = 1.0
    with pytest.raises(AssertionError):
        _check_e1(tampered)
    assert base["maintain_success"].get("generator", 0) > 0


def test_migration_legacy_drain():
    # Legacy checkpoint shapes drain into same-country facilities:
    # capacity-capped, recycled booking, remainder pending,
    # unknown good recorded loss, consumed folded, capital
    # residual relocated, pickle flag set then cleared by step-top
    # migration form.
    from world_sim.country_registry import FIRST_ENTRY
    from world_sim.emergent_generation import Town
    towns = [Town(t, FIRST_ENTRY.town_population[t],
                  dict(FIRST_ENTRY.town_resources[t]))
             for t in FIRST_ENTRY.towns]
    cw = ConstructionWorld(towns, seed=20261024)
    town = towns[0].name
    fac = CFacility(
        entity_id="test_wh_migration", town=town, kind="warehouse",
        owner_id="company_test", owner_kind="company",
        capacity={"lumber": 10.0, "tools": 100.0},
        stock={"lumber": 4.0}, provisions={"covered", "dry"},
        formed_day=0, status="operating")
    cw.facilities[fac.entity_id] = fac
    cw.__dict__["materials_stock_by_country"] = {
        PRIMARY_COUNTRY_ID: {"lumber": 20.0, "tools": 5.0,
                             "unobtainium": 3.0}}
    cw.__dict__["materials_stock"] = {"metal": 2.0}
    cw.__dict__["materials_consumed"] = {"lumber": 7.0}
    cw.__dict__["capital_by_country"] = {PRIMARY_COUNTRY_ID: 50.0}
    cw._migrate_legacy_state()
    assert not hasattr(cw, "materials_stock_by_country")
    assert not hasattr(cw, "materials_stock")
    assert not hasattr(cw, "capital_by_country")
    # Lumber: room 6 of 20 lands, remainder 14 stays pending.
    assert fac.stock["lumber"] == 10.0
    assert fac.recycled["lumber"] == 6.0
    assert cw._legacy_materials_pending[PRIMARY_COUNTRY_ID][
        "lumber"] == 14.0
    # Tools land whole; metal has no capacity row here, stays
    # pending; unknown good is recorded loss, never pending.
    assert fac.stock["tools"] == 5.0
    assert fac.recycled["tools"] == 5.0
    assert cw._legacy_materials_pending[PRIMARY_COUNTRY_ID][
        "metal"] == 2.0
    assert cw._legacy_materials_recorded_loss[PRIMARY_COUNTRY_ID][
        "unobtainium"] == 3.0
    assert cw.materials_consumed_by_country[PRIMARY_COUNTRY_ID][
        "lumber"] == 7.0
    residuals = [r for r in cw.sponsor_decisions
                 if r.decision_kind == "residual"]
    assert len(residuals) == 1 and residuals[0].amount == 50.0
    # Identity holds on the drained facility.
    for good in ("lumber", "tools"):
        lhs = (fac.bought.get(good, 0.0) + fac.recycled.get(good, 0.0)
               - fac.sold.get(good, 0.0) - fac.loss.get(good, 0.0))
        assert abs(lhs - (fac.stock[good]
                          - (4.0 if good == "lumber" else 0.0))) <= TOL
    # Pickle round-trip flags migration; fresh world is a no-op.
    cw2 = pickle.loads(pickle.dumps(
        ConstructionWorld(towns, seed=20261024)))
    assert cw2._pending_legacy_migration is True
    cw2._migrate_legacy_state()
    assert cw2._pending_legacy_migration is False
    assert cw2._legacy_materials_pending == {}


def _line_scenario(stock_factor=2.0, cash_factor=10.0):
    """Real-path line maintenance setup (register 6183).

    Scenario inputs derive from the production constants, never
    from a canonical run: one degraded line at the threshold, one
    operating destination warehouse stocked relative to the
    longhand need, one destination distributor with a sponsor, so
    the distributor payer path is the one under test. Scenario
    stock never counts as canonical evidence.
    """
    from world_sim.country_registry import FIRST_ENTRY
    from world_sim.emergent_generation import Town
    towns = [Town(x, FIRST_ENTRY.town_population[x],
                  dict(FIRST_ENTRY.town_resources[x]))
             for x in FIRST_ENTRY.towns]
    cw = ConstructionWorld(towns, seed=20261024)
    source, dest = towns[0].name, towns[1].name
    capacity = 100.0  # chosen scenario input
    decayed = GRID_MAINTENANCE_THRESHOLD - GRID_CONDITION_DECAY_LINE
    deficit = 1.0 - decayed
    need = {"tools": deficit * capacity * 0.05,
            "metal": deficit * capacity * 0.02}
    cost = sum(need[g] * MAT_PRICES[g] for g in need)
    fac = CFacility(
        entity_id="test_wh_line", town=dest, kind="warehouse",
        owner_id="company_test", owner_kind="company",
        capacity={g: need[g] * 4.0 for g in need},
        stock={g: need[g] * stock_factor for g in need},
        bought={g: need[g] * stock_factor for g in need},
        provisions=set(STORAGE_REQUIREMENTS["tools"]["warehouse"]),
        formed_day=0, status="operating")
    cw.facilities[fac.entity_id] = fac
    dist = COperation(
        entity_id="test_distributor", name="test distributor",
        town=dest, output="power", inputs={}, capacity=capacity,
        workforce=0.0, labourers=0.0, skilled=0.0, price=0.0,
        margin=0.0, sector="energy", kind="distributor",
        cash=cost * cash_factor)
    dist.sponsor_id = "company_sponsor"
    dist.sponsor_kind = "company"
    cw.operations[dist.entity_id] = dist
    line = CLine(entity_id="test_line", name="test line",
                 source_town=source, dest_town=dest,
                 capacity=capacity, length=1.0,
                 condition=GRID_MAINTENANCE_THRESHOLD)
    cw.lines[line.entity_id] = line
    return cw, fac, line, need, decayed


def test_s7_line_maintenance_scenario():
    # Register 6183 existence teeth: this file is the line
    # branch's only suite coverage, and the canonical conditional
    # alone would pass if someone deleted the branch on a
    # trajectory where both seeds miss. Live _grid_maintenance,
    # real facility record, distributor payer.
    cw, fac, line, need, decayed = _line_scenario()
    cw._grid_maintenance()
    assert line.condition == 1.0
    for good in need:
        assert abs(fac.stock[good] - need[good]) <= TOL, good
        assert abs(fac.sold[good] - need[good]) <= TOL, good
        # Facility identity holds on the drawn record.
        assert abs((fac.bought[good] - fac.sold[good])
                   - fac.stock[good]) <= TOL, good
    pending = {(r["good"]): r for r in cw._warehouse_sales_pending}
    assert set(pending) == set(need)
    for good, row in pending.items():
        assert abs(float(row["qty"]) - need[good]) <= TOL
        assert row["facility_id"] == fac.entity_id
        assert row["town"] == line.dest_town
        assert row["payer_kind"] == "company"
        assert row["payer_id"] == "company_sponsor"
    entries = [e for e in cw.timeline
               if e.kind == "grid_maintenance"
               and e.entity_id == line.entity_id]
    assert len(entries) == 1
    assert str(entries[0].reason).startswith("line maintenance")
    # Negative case, short stock: no draw, no sale rows, the line
    # stays degraded at exactly its decayed condition.
    cw, fac, line, need, decayed = _line_scenario(stock_factor=0.5)
    before = dict(fac.stock)
    cw._grid_maintenance()
    assert line.condition == decayed
    assert fac.stock == before
    assert cw._warehouse_sales_pending == []
    assert not [e for e in cw.timeline
                if e.kind == "grid_maintenance"]
    # Grid A conversion (register 6258/6233, identity form): the
    # distributor cash gate is DELETED -- stock suffices and the
    # line repairs despite distributor cash below list cost; the
    # sponsor pays the warehouse sale at settlement.
    cw, fac, line, need, decayed = _line_scenario(cash_factor=0.5)
    cw._grid_maintenance()
    assert line.condition == 1.0
    for good in need:
        assert abs(fac.sold[good] - need[good]) <= TOL, good
    assert {(r["good"], r.get("purpose"))
            for r in cw._warehouse_sales_pending} == {
        ("tools", "grid_maintenance"),
        ("metal", "grid_maintenance")}

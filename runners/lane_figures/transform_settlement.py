"""Transform-16020 recomputation: draw/credit identity for transform inputs.

Reads the in-run records written by ConstructionWorld.step()
(cw._t16_draw_day) and CompaniesWorld._merge_day (cw._t16_credit_rows)
and verifies, with no re-derivation from code:
  (a) per (day, operation, input): recorded draw cost == credited cost;
  (b) per input total: sum(draws) == sum(credits);
  (c) stock end-of-day >= 0 for every (town, input) snapshot;
  (d) per input total: sum(draws) <= sum(production) (a stock is fed
      only by production; it starts at 0.0);
  (e) draws exist (> 0) for every in-scope input.
  (f) the recorded shortfall has a consequence: each op's recorded
      fulfillment re-derives from its draws, each derated row's qty
      equals (1 - fulfillment) * eff, and every pool-added op with
      fulfillment < 1 has a derated row (re-rule 4332-4339 Q4(a)).
Totals are computed here from the per-input sums, never hand-added
(first build's report mis-added them: A $1,329,928.73 / B
$1,282,582.21 vs the records' A $1,361,929.93 / B $1,311,143.20).
Grain production is the farm harvest recorded in the day record; the
food layer owns the grain stock and floors it at 0.0.
"""
from world_sim.emergent_generation import TRANSFORMS, RESOURCE_PRICES

T16_IN_SCOPE_INPUTS = ("grain", "coal", "iron_ore", "timber", "metal", "lumber")


def unit_cost(item):
    """$ per unit of one in-scope input (same pricing as _margin)."""
    if item in RESOURCE_PRICES:
        return float(RESOURCE_PRICES[item])
    return float(TRANSFORMS[item][1])


def verify_records(draw_day, credit_rows, tol=1e-6):
    """Verify the draw/credit identity on plain records.

    draw_day: {day: {entity_id: {"draws": {input: {"qty", "cost",
    "supplier_town", "supplier_eid"}}, "cost_total": float},
    "cost_total": float, "shortfall": {input: float},
    "stock_eod": {"town|input": float}, "production":
    {(town, input): float} or {"town|input": float}}};
    credit_rows: [{day, operation_id, town, input, qty, cost,
    supplier_town, supplier_eid, supplier_company_id}].
    Returns a dict of check results; every boolean is True on pass.
    """
    # JSON round-trip turns the int day keys into strings; normalise
    # them (and the credit rows' days) to int so a re-loaded record
    # verifies identically to the live one.
    draw_day = {int(day): rec for day, rec in (draw_day or {}).items()}
    credit_rows = credit_rows or []
    credits = {}
    for r in credit_rows:
        key = (int(r["day"]), str(r["operation_id"]), str(r["input"]))
        credits[key] = credits.get(key, 0.0) + float(r["cost"])
    per_input_draw = {}
    per_input_draw_qty = {}
    per_input_credit = {}
    per_input_production = {}
    per_input_shortfall = {}
    stock_min = {}
    mismatches = []
    days = sorted(draw_day)
    for day in days:
        rec = draw_day[day]
        for key, qty in (rec.get("production", {}) or {}).items():
            if isinstance(key, (list, tuple)):
                town, item = key[0], key[1]
            else:
                town, item = key.split("|", 1)
            per_input_production[item] = (
                per_input_production.get(item, 0.0) + float(qty))
        for key, qty in (rec.get("stock_eod", {}) or {}).items():
            town, item = key.split("|", 1)
            val = float(qty)
            if val < stock_min.get((town, item), float("inf")):
                stock_min[(town, item)] = val
        for item, qty in (rec.get("shortfall", {}) or {}).items():
            per_input_shortfall[item] = (
                per_input_shortfall.get(item, 0.0) + float(qty))
        for eid, ent in (rec.get("draws", {}) or {}).items():
            for item, d in (ent.get("draws", {}) or {}).items():
                cost = float(d["cost"])
                per_input_draw[item] = per_input_draw.get(item, 0.0) + cost
                per_input_draw_qty[item] = (
                    per_input_draw_qty.get(item, 0.0) + float(d["qty"]))
                got = credits.get((day, eid, item), 0.0)
                if abs(got - cost) > tol:
                    mismatches.append({
                        "day": day, "op": eid, "input": item,
                        "draw": cost, "credit": got})
    for r in credit_rows:
        item = str(r["input"])
        per_input_credit[item] = (
            per_input_credit.get(item, 0.0) + float(r["cost"]))
    total_gap = {
        item: per_input_draw.get(item, 0.0) - per_input_credit.get(item, 0.0)
        for item in set(per_input_draw) | set(per_input_credit)}
    stock_negative = {
        "%s|%s" % (town, item): val
        for (town, item), val in stock_min.items() if val < -tol}
    # Draws vs production in UNITS (qty), not $: the draw cost
    # is qty x unit price, so a cost-vs-units comparison is a unit
    # error. A stock starts at 0.0 and is fed only by production,
    # so total drawn qty can never exceed total produced qty.
    overdrawn = {
        item: per_input_draw_qty.get(item, 0.0)
        - per_input_production.get(item, 0.0)
        for item in per_input_draw_qty
        if per_input_draw_qty.get(item, 0.0)
        > per_input_production.get(item, 0.0) + tol}
    # Transform-16020 fix (re-rule 4332-4339 Q4(a)): the recorded
    # shortfall must have a consequence. Re-derive each op's
    # fulfillment from its draws (drawn / demanded per in-scope
    # non-grain input, binding = min) and check the recorded
    # fulfillment matches; check each derated row's qty equals
    # (1 - fulfillment) * eff; and check every pool-added op with
    # fulfillment < 1 has a derated row (no missing derate).
    # Pool-added outputs are lumber/metal/housing_material (tools
    # is pre-fix only and is not checked here).
    derate_mismatches = []
    for day in days:
        rec = draw_day[day]
        draws = rec.get("draws", {}) or {}
        fulfillment = rec.get("fulfillment", {}) or {}
        derated = rec.get("derated", {}) or {}
        for eid, f in fulfillment.items():
            ful = float(f["fulfillment"])
            eff = float(f["eff"])
            out = str(f["output"])
            recomputed = 1.0
            for item, qty in TRANSFORMS[out][0].items():
                if item not in T16_IN_SCOPE_INPUTS or item == "grain":
                    continue
                demand = eff * float(qty)
                if demand <= 0:
                    continue
                ent = draws.get(eid) or {}
                drawn = float(
                    (ent.get("draws", {}).get(item) or {}).get("qty", 0.0))
                recomputed = min(recomputed, drawn / demand)
            if abs(recomputed - ful) > tol:
                derate_mismatches.append({
                    "day": day, "op": eid, "kind": "fulfillment",
                    "recorded": ful, "recomputed": recomputed})
            if ful < 1.0 and out in ("lumber", "metal", "housing_material"):
                if eid not in derated:
                    derate_mismatches.append({
                        "day": day, "op": eid, "kind": "missing_derate",
                        "fulfillment": ful})
        for eid, d in derated.items():
            ful = float(d["fulfillment"])
            eff = float(d["eff"])
            dq = float(d["derated_qty"])
            if abs(dq - (1.0 - ful) * eff) > tol:
                derate_mismatches.append({
                    "day": day, "op": eid, "kind": "derated_qty",
                    "recorded": dq, "expected": (1.0 - ful) * eff})
            if ful >= 1.0:
                derate_mismatches.append({
                    "day": day, "op": eid, "kind": "derated_but_full",
                    "fulfillment": ful})
    return {
        "days": days,
        "per_input_draw": per_input_draw,
        "per_input_draw_qty": per_input_draw_qty,
        "per_input_credit": per_input_credit,
        "per_input_production": per_input_production,
        "per_input_shortfall": per_input_shortfall,
        "total_gap": total_gap,
        "total_draw": sum(per_input_draw.values()),
        "total_credit": sum(per_input_credit.values()),
        "derate_ok": not derate_mismatches,
        "derate_mismatches": derate_mismatches,
        "mismatches": mismatches,
        "stock_negative": stock_negative,
        "overdrawn": overdrawn,
        "draw_eq_credit": (not mismatches) and all(
            abs(gap) <= tol for gap in total_gap.values()),
        "stock_nonnegative": not stock_negative,
        "draws_le_production": not overdrawn,
        "draws_present": {
            item: per_input_draw.get(item, 0.0) > 0.0
            for item in T16_IN_SCOPE_INPUTS},
    }


def _draw_day_of(cw):
    """The per-day draw record: _t16_draw_day is a method on the
    class (it lazily creates the record), so call it; a plain
    dict attribute (old shape) is used as-is."""
    dd = getattr(cw, "_t16_draw_day", None)
    if callable(dd):
        return dd()
    return dd or {}


def verify_transform_settlement(cw, tol=1e-6):
    """Verify the draw/credit identity on a live (post-run) cw."""
    return verify_records(
        _draw_day_of(cw),
        getattr(cw, "_t16_credit_rows", None) or [], tol=tol)


def dump_records(cw, path):
    """Save the draw/credit records as JSON (tuple keys stringified)."""
    import json
    draw_day = _draw_day_of(cw)
    serialised = {}
    for day, rec in draw_day.items():
        entry = dict(rec)
        prod = {}
        for key, val in (rec.get("production", {}) or {}).items():
            if isinstance(key, (list, tuple)):
                prod["%s|%s" % (key[0], key[1])] = val
            else:
                prod[key] = val
        entry["production"] = prod
        entry.pop("_supplier_cache", None)
        serialised[str(day)] = entry
    payload = {"draw_day": serialised,
               "credit_rows": getattr(cw, "_t16_credit_rows", None) or []}
    with open(path, "w") as fh:
        json.dump(payload, fh, sort_keys=True)
    return path


def register(ctx):
    """Lane-figures contract for runners/run_dist_contracts.py:
    every module under runners/lane_figures/ must expose
    register(ctx) returning exactly figures / report / csvs.
    This module adds NO keys (the runner's _FIGURES_KEY_ORDER /
    _REPORT_KEY_ORDER are fixed), so it returns empty figures /
    report / csvs -- but it VALIDATES the draw/credit identity
    on the canonical run's ConstructionWorld first and raises
    on failure, so a broken identity fails the canonical run
    loudly instead of passing silently. No records (a context
    without a ConstructionWorld) is a no-op, not a failure.
    """
    cw = getattr(ctx, "cw", None)
    if cw is None:
        return {"figures": {}, "report": {}, "csvs": []}
    result = verify_transform_settlement(cw)
    if not result["days"]:
        return {"figures": {}, "report": {}, "csvs": []}
    if not (result["draw_eq_credit"] and result["stock_nonnegative"]
            and result["draws_le_production"]):
        raise ValueError(
            "transform settlement identity failed: "
            f"draw_eq_credit={result['draw_eq_credit']} "
            f"stock_nonnegative={result['stock_nonnegative']} "
            f"draws_le_production={result['draws_le_production']} "
            f"mismatches={result['mismatches'][:3]} "
            f"overdrawn={result['overdrawn']}")
    return {"figures": {}, "report": {}, "csvs": []}


def run_canonical_and_verify(seed=20261024, days=360):
    """Run the canonical composite (F5World + HouseholdCashWorld,
    day-22 coal event, same shape as runners/run_dist_contracts.py)
    and verify the transform settlement identity on it."""
    from world_sim.f5_world import F5World
    from world_sim.household_cash import HouseholdCashWorld
    from world_sim.neutral_gen import TOWN_IRON
    f5 = F5World(seed=seed)
    world = HouseholdCashWorld(base=f5)
    cw = f5.fertility.cw
    for day in range(1, days + 1):
        if day == 22:
            try:
                cw.towns[TOWN_IRON].resources["coal"] = 100
            except Exception:
                pass
            f5.events.append("Day 22: SCRIPTED RUN SCENARIO (labelled).")
        world.step()
    result = verify_transform_settlement(cw)
    result["seed"] = seed
    result["days_run"] = days
    result["ops_day_end"] = len(cw.operations)
    return result, cw


if __name__ == "__main__":
    import json
    import sys
    _seed = int(sys.argv[1]) if len(sys.argv) > 1 else 20261024
    _days = int(sys.argv[2]) if len(sys.argv) > 2 else 360
    _res, _cw = run_canonical_and_verify(seed=_seed, days=_days)
    dump_records(_cw, "/home/dennis/t16f2-verify-%d-records.json" % _seed)
    print(json.dumps(_res, indent=2, sort_keys=True, default=str))
    _ok = (_res["draw_eq_credit"] and _res["stock_nonnegative"]
           and _res["draws_le_production"] and _res["derate_ok"]
           and all(_res["draws_present"].values()))
    print("T16-VERIFY", "PASS" if _ok else "FAIL")
    sys.exit(0 if _ok else 1)

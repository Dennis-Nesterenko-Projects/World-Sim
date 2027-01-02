"""Spot-settlement measurement for the distribution-contracts runner.

Moved verbatim from runners/run_dist_contracts.py at b385cee1
(spot measurement :611-681, SpotSettlements.csv write :783-797, SpotMargin.csv write :798-812). Owns the figures keys "market_validation_passed" and "market_validation_gaps" (values copied from ctx; the validate call stays in main()) and the report section "spot_settlement". Writes SpotSettlements.csv and SpotMargin.csv itself.
"""
from __future__ import annotations

import csv


# Lane2 rebuild (register 6366): recorded-link permit authority,
# mirrored from world_sim/market.py _recorded_permit_auth, not
# imported, so the recomputation stays an independent reader of
# the same live state. The former ordinal permit join (n-th site
# takes n-th approved permit) is deleted, not kept as a fallback:
# its premise is false (site counter burns on failed attempts,
# queued permits build out of order; spot-margin census
# 2026-12-28), and it diverged from validate() on closed,
# sponsorless, ambiguous and tail-ordinal ops.
def _recorded_permit_auth(cw):
    """{op_id: (margin, capacity)} via the recorded found-row link.

    Capacity is scaled by 0.8 for approved_with_conditions, matching
    _process_permits (cap = app.capacity * factor). An op is absent
    (caller records a named no-source gap, no fallback) when its
    sponsor_decisions found rows carry no permit_id
    (sponsorless/direct/test site), more than one distinct
    permit_id (ambiguous), or a permit that is missing or not
    approved. Duplicate same-permit found rows are harmless.
    Permit entity_id is unique in production (sole constructor
    construction.py _apply_for_permit stamps
    permit_<town>_<output>_<day>_<len(permits)> and appends;
    permits is append-only), so the by-id dict below never
    collides; a synthetic duplicate resolves last-wins exactly as
    in market.py, never diverging from validate().
    """
    permits = {}
    for permit in list(getattr(cw, "permits", None) or []):
        pid = str(getattr(permit, "entity_id", "") or "")
        if pid:
            permits[pid] = permit
    linked = {}
    for row in list(getattr(cw, "sponsor_decisions", None) or []):
        if getattr(row, "decision_kind", None) != "found":
            continue
        site_id = str(getattr(row, "site_id", "") or "")
        permit_id = str(getattr(row, "permit_id", "") or "")
        if not site_id.startswith("site_") or not permit_id:
            continue
        op_id = "ent_" + site_id[len("site_"):]
        linked.setdefault(op_id, set()).add(permit_id)
    auth = {}
    for op_id, permit_ids in linked.items():
        if len(permit_ids) != 1:
            continue
        permit = permits.get(next(iter(permit_ids)))
        if permit is None or getattr(permit, "status", None) not in (
                "approved", "approved_with_conditions"):
            continue
        factor = 0.8 if permit.status == \
            "approved_with_conditions" else 1.0
        auth[op_id] = (float(permit.margin),
                       float(permit.capacity) * factor)
    return auth


def _op_lifespans(cw):
    """({op_id: opened_day}, {op_id: closure_day}) from the timeline."""
    opened, closed = {}, {}
    for e in list(getattr(cw, "timeline", None) or []):
        kind = getattr(e, "kind", None)
        eid = str(getattr(e, "entity_id", "") or "")
        if not eid:
            continue
        if kind == "construction_opened":
            opened.setdefault(eid, int(getattr(e, "day", 0)))
        elif kind == "closure":
            closed.setdefault(eid, int(getattr(e, "day", 0)))
    return opened, closed


def _closure_reasons(cw):
    """{op_id: closure reason} from the timeline (duplicated, not
    imported from market.py, so the recomputation stays an
    independent reader). The reason prefix is the closure path,
    measured per call site against _merge_day (fix 5, probe-fix5
    grid 0 gaps on canonical 360d + 150d + 90d): "bankruptcy: ..."
    closes AFTER the margin loop; "grain-starved: ..." closes AFTER
    _merge_day (food step runs after the base chain containing it);
    "input-starved: ..." closes BEFORE _merge_day. Unrecognized
    reasons default to the pre-_merge_day bound; none exists on any
    measured fixture."""
    reasons = {}
    for e in list(getattr(cw, "timeline", None) or []):
        if getattr(e, "kind", None) != "closure":
            continue
        eid = str(getattr(e, "entity_id", "") or "")
        if eid and eid not in reasons:
            reasons[eid] = str(getattr(e, "reason", "") or "")
    return reasons


def register(ctx):
    market = ctx.market
    comp_world = ctx.comp_world
    base_totals = ctx.base_totals
    args = ctx.args
    tampered = ctx.tampered
    gaps = ctx.gaps
    TOL_TRACE = ctx.tol_trace
    out = ctx.out
    market_passed = ctx.market_passed
    market_gaps = ctx.market_gaps
    # -- :19942 spot settlement measurement ---------------------------
    # Recomputed from the §2.1 record rows alone (the verifier's
    # channel), independent of the builder's code path.
    spot_rows = list(market.spot_settlements) if market is not None else []
    margin_rows = (list(comp_world.spot_margin_rows)
                   if comp_world is not None else [])
    spot_groups = {}
    for r in spot_rows:
        key = (int(r["day"]), str(r["town"]), str(r["good"]))
        g = spot_groups.setdefault(key, {"cash": 0.0, "recv": 0.0,
                                         "tax": 0.0, "qty": 0.0,
                                         "unpaid": 0.0})
        g["cash"] += float(r["amount_paid"])
        g["recv"] += float(r["seller_received"])
        g["tax"] += float(r["tax"])
        if float(r["amount_paid"]) > 0:
            g["qty"] += float(r["qty"])
        else:
            g["unpaid"] += float(r["qty"])
    spot_cash_gap = max(
        (abs(g["cash"] - (g["recv"] + g["tax"]))
         for g in spot_groups.values()), default=0.0)
    spot_csv_unpaid = sum(g["unpaid"] for g in spot_groups.values())
    spot_margin_gap = max(
        (abs(float(m["margin_paid_to_company"])
             + float(m.get("margin_unpaid_sold", 0.0))
             - float(m["margin_on_sold"]))
         if "margin_unpaid_sold" in m else
         abs(float(m["margin_paid_to_company"])
             - (float(m["margin_due"]) - float(m["margin_on_sold"])))
         for m in margin_rows), default=0.0)
    # :23601 aggregate + coverage + true-up recomputation.
    _by_op = {}
    _netted = {}
    _tu_terminal = 0.0
    _tu_closure = 0.0
    _tu_rows = 0
    for m in margin_rows:
        _oid = str(m["operation_id"])
        _due, _sold, _paid = _by_op.get(_oid, (0.0, 0.0, 0.0))
        _by_op[_oid] = (_due + float(m["margin_due"]),
                        _sold + float(m["margin_on_sold"]),
                        _paid + float(m["margin_paid_to_company"]))
        _d = int(m["day"])
        if m.get("true_up"):
            _tu_rows += 1
            if m["true_up"] == "terminal":
                _tu_terminal += float(m["margin_on_sold"])
            elif m["true_up"] == "closure":
                _tu_closure += float(m["margin_on_sold"])
            _netted[(_d, _oid)] = _netted.get((_d, _oid), 0.0) + float(m["sold_qty"])
        else:
            _netted[(_d - 1, _oid)] = _netted.get((_d - 1, _oid), 0.0) + float(m["sold_qty"])
    _unpaid_by_op = {}
    for m in margin_rows:
        if "margin_unpaid_sold" in m:
            _k = str(m["operation_id"])
            _unpaid_by_op[_k] = _unpaid_by_op.get(_k, 0.0) + float(m["margin_unpaid_sold"])
    _tu_agg_worst = 0.0
    for _oid in _by_op:
        _due, _sold, _paid = _by_op[_oid]
        _unpaid = _unpaid_by_op.get(_oid, 0.0)
        _has_new = _oid in _unpaid_by_op
        _tu_agg_worst = max(_tu_agg_worst,
                            abs(_paid + _unpaid - _sold) if _has_new
                            else abs(_paid - (_due - _sold)))
    # :23625: the sold reference is the union of the three netted
    # legs (spot + contract flow + Phase 2 buys). Phase 2b is NOT
    # in the union: recorded, never netted (panel 3410-3423, B 5-0).
    _spot_by_op = market.spot_sold_by_op if market is not None else {}
    _contract_by_op = (getattr(market, "contract_sold_by_op", None) or {}
                       if market is not None else {})
    _dist2_by_op = (getattr(market, "distributor_bought_by_op", None) or {}
                    if market is not None else {})
    _dist2b_by_op = (getattr(market, "distributor_bought_2b_by_op", None)
                     or {} if market is not None else {})
    _sold_by_op = {}
    for _src in (_spot_by_op, _contract_by_op, _dist2_by_op):
        for (_d, _o), _q in _src.items():
            _sold_by_op[(int(_d), str(_o))] = _sold_by_op.get(
                (int(_d), str(_o)), 0.0) + float(_q)
    _tu_unnetted = 0
    _tu_unnetted_list = []
    for (d, _oid), _qty in sorted(_sold_by_op.items()):
        if float(_qty) <= 0.0:
            continue
        if _netted.get((int(d), str(_oid)), 0.0) < float(_qty) - TOL_TRACE:
            _tu_unnetted += 1
            if len(_tu_unnetted_list) < 10:
                _tu_unnetted_list.append({"day": int(d), "operation_id": str(_oid),
                                          "sold_qty": float(_qty)})
    # :23601 fix (register 3073-3097 Q1): same four checks as
    # MarketWorld.validate(), same TOL 1e-6, over ALL margin rows.
    # Sale-day keying: true-up row day = sale day; ordinary row day
    # D nets sale day D-1. The expected true-up set is re-derived
    # from independent sources -- SpotSettlements.csv sold pairs for
    # qty, the operation's ordinary-row rate for the rate -- not by
    # re-summing spot_margin_rows. no_double_payment stays per-row.
    _sold_settle = {}
    for r in spot_rows:
        _k = (int(r["day"]), str(r["seller_op_id"]))
        _sold_settle[_k] = _sold_settle.get(_k, 0.0) + float(r["qty"])
    # :23625: the settlement-channel mirror -- contract flow
    # deliveries + Phase 2 buys, same (day, seller_op_id) keying.
    # Phase 2b settlements are excluded: never netted.
    if market is not None:
        for _r in (list(getattr(market, "contract_settlements", None)
                        or [])
                   + list(getattr(market, "distributor_settlements",
                                  None) or [])):
            _k = (int(_r["day"]), str(_r["seller_op_id"]))
            _sold_settle[_k] = _sold_settle.get(_k, 0.0) + float(_r["qty"])
    _ord_cov = {}
    for m in margin_rows:
        if m.get("true_up"):
            continue
        _oid = str(m["operation_id"])
        _sday = int(m["day"]) - 1
        _ord_cov[(_sday, _oid)] = (_ord_cov.get((_sday, _oid), 0.0)
                                    + float(m["sold_qty"]))
    # :23625 fix (register 3424-3438 Q1): per-leg extension of
    # _ord_cov for the closure remainders -- ordinary takes per
    # (sale-day, operation) as (contract, distributor, spot
    # residual) -- plus per-pair leg sums for the exact-sum form.
    # Same predicate + TOL as MarketWorld.validate(); the writer
    # dicts exist only when market is present, so the checks below
    # are gated on market is not None like the aggregate at :663.
    _ord_leg_cov = {}
    _leg_pair_sum_r = {}
    _leg_pair_2b_ord_r = {}
    for m in margin_rows:
        _oid = str(m["operation_id"])
        _sday = int(m["day"]) if m.get("true_up") else int(m["day"]) - 1
        _lc = float(m.get("contract_sold_qty", 0.0))
        _ld = float(m.get("distributor_sold_qty", 0.0))
        _lb = float(m.get("distributor_2b_qty", 0.0))
        _ls = float(m["sold_qty"]) - _lc - _ld
        _lk = (_sday, _oid)
        _a = _leg_pair_sum_r.get(_lk, (0.0, 0.0, 0.0))
        _leg_pair_sum_r[_lk] = (_a[0] + _lc, _a[1] + _ld, _a[2] + _ls)
        if not m.get("true_up"):
            _o = _ord_leg_cov.get(_lk, (0.0, 0.0, 0.0))
            _ord_leg_cov[_lk] = (_o[0] + _lc, _o[1] + _ld, _o[2] + _ls)
            _leg_pair_2b_ord_r[_lk] = (
                _leg_pair_2b_ord_r.get(_lk, 0.0) + _lb)
    _live_ops = {}
    _permit_auth = {}
    _opened_map = {}
    _closed_map = {}
    _cur_day = 0
    if market is not None:
        _cw = getattr(market, "cw", None)
        if _cw is not None:
            _live_ops = getattr(_cw, "operations", None) or {}
            _permit_auth = _recorded_permit_auth(_cw)
            _opened_map, _closed_map = _op_lifespans(_cw)
            _cur_day = max(int(getattr(market, "day", 0) or 0),
                           int(getattr(_cw, "day", 0) or 0))
    _dup_list = []
    _over_list = []
    _rate_list = []
    _sign_list = []
    _tu_qty_list = []
    _dup_count = 0
    _over_count = 0
    _rate_count = 0
    _sign_count = 0
    _seen_keys = {}
    _tu_seen = {}
    for m in margin_rows:
        _oid = str(m["operation_id"])
        _sday = int(m["day"]) if m.get("true_up") else int(m["day"]) - 1
        _kind = str(m.get("true_up") or "ordinary")
        _k = (_sday, _oid, _kind)
        _seen_keys[_k] = _seen_keys.get(_k, 0) + 1
        if m.get("true_up"):
            _tk = (_sday, _oid)
            _tu_seen[_tk] = _tu_seen.get(_tk, 0) + 1
    for (_sday, _oid, _kind), _n in sorted(_seen_keys.items()):
        if _n > 1:
            _dup_count += 1
            if len(_dup_list) < 10:
                _dup_list.append({"day": _sday, "operation_id": _oid,
                                  "kind": _kind, "count": _n})
    for (_sday, _oid), _n in sorted(_tu_seen.items()):
        if _n > 1:
            _dup_count += 1
            if len(_dup_list) < 10:
                _dup_list.append({"day": _sday, "operation_id": _oid,
                                  "kind": "true-up", "count": _n})
    for (_sday, _oid), _total in sorted(_netted.items()):
        _sold = float(_sold_by_op.get((_sday, _oid), 0.0))
        if _total > _sold + TOL_TRACE:
            _over_count += 1
            if len(_over_list) < 10:
                _over_list.append({"day": _sday, "operation_id": _oid,
                                   "netted": _total, "sold": _sold})
    # :23601 fix 3 (register 3123-3147 Q1): rate-field cross-check on
    # EVERY margin row (ordinary + true-up), qty-independent:
    # margin_rate == authoritative rate within TOL. The on_sold check
    # alone is vacuous at qty 0 and never reads the row's own rate
    # field (F3). The due check is re-anchored to live capacity x
    # authoritative rate -- NEVER the row's own rate field (the
    # row-rate form self-verifies against a forged rate and is
    # deleted, not kept). New figure: csv_margin_rate_field_gaps.
    # CSV-alone path (market None) keeps the intra-op single-rate
    # consistency fallback; a fully consistent rate-field forgery
    # evades that path by construction (ruling open limitation).
    _field_count = 0
    _field_list = []
    _due_count = 0
    _due_list = []
    _tu_due_count = 0
    _tu_due_list = []
    _qty_count = 0
    _qty_list = []
    _life_count = 0
    _life_list = []
    _content_seen = {}
    _src_cache = {}
    _rates_by_op = {}
    _tu_qty_by_pair = {}
    _leg_row_count = 0
    _leg_row_list = []
    _leg_exact_count = 0
    _leg_exact_list = []
    for m in margin_rows:
        _oid = str(m["operation_id"])
        _qty = float(m["sold_qty"])
        _rate = float(m["margin_rate"])
        _on_sold = float(m["margin_on_sold"])
        _due = float(m["margin_due"])
        _sday = int(m["day"]) if m.get("true_up") else int(m["day"]) - 1
        if _qty < -TOL_TRACE:
            _sign_count += 1
            if len(_sign_list) < 10:
                _sign_list.append({"day": int(m["day"]),
                                   "operation_id": _oid,
                                   "sold_qty": _qty})
        elif _qty > TOL_TRACE:
            _s_on = 1 if _on_sold > TOL_TRACE else (
                -1 if _on_sold < -TOL_TRACE else 0)
            _s_rate = 1 if _rate > TOL_TRACE else (
                -1 if _rate < -TOL_TRACE else 0)
            if _s_on != _s_rate:
                _sign_count += 1
                if len(_sign_list) < 10:
                    _sign_list.append({"day": int(m["day"]),
                                       "operation_id": _oid,
                                       "margin_on_sold": _on_sold,
                                       "margin_rate": _rate})
        # Per-op sources, cached.
        if _oid not in _src_cache:
            _live = _live_ops.get(_oid)
            if _live is not None:
                _src_cache[_oid] = (
                    float(getattr(_live, "margin")),
                    getattr(_live, "capacity", None),
                    getattr(_live, "opened_day", None),
                    _cur_day, "current day")
            else:
                _pf = _permit_auth.get(_oid)
                _src_cache[_oid] = (
                    (_pf[0] if _pf is not None else None),
                    (_pf[1] if _pf is not None else None),
                    _opened_map.get(_oid),
                    _closed_map.get(_oid), "closed day")
        _auth, _cap, _start, _end, _end_kind = _src_cache[_oid]
        _rates_by_op.setdefault(_oid, set()).add(_rate)
        if market is not None:
            if _auth is None:
                _rate_count += 1
                if len(_rate_list) < 10:
                    _rate_list.append({"day": int(m["day"]),
                                       "operation_id": _oid,
                                       "reason": "no rate source"})
            else:
                if abs(_rate - _auth) > TOL_TRACE:
                    _field_count += 1
                    if len(_field_list) < 10:
                        _field_list.append({"day": int(m["day"]),
                                            "operation_id": _oid,
                                            "reason": "rate field mismatch",
                                            "value": _rate - _auth})
                if abs(_on_sold - _qty * _auth) > TOL_TRACE:
                    _rate_count += 1
                    if len(_rate_list) < 10:
                        _rate_list.append({"day": int(m["day"]),
                                           "operation_id": _oid,
                                           "margin_on_sold": _on_sold,
                                           "sold_qty": _qty, "rate": _auth})
        # Due + sold_qty: ordinary capacity-basis rows only. Booking:
        # due = basis x rate, sold_qty = min(sold, basis); the sold x
        # rate due form is EXCLUDED (measured 76414/80313 gaps on the
        # canonical run). The due check is anchored on the
        # AUTHORITATIVE rate (fix 3): capacity x the row's own rate
        # self-verifies against a forged rate and does not ship in
        # any form. Sold here is settlements-derived (_sold_settle).
        if (market is not None and not m.get("true_up")
                and str(m.get("output_basis")) == "capacity"
                and _cap is not None):
            _capf = float(_cap)
            if abs(_due - _capf * _auth) > TOL_TRACE:
                _due_count += 1
                if len(_due_list) < 10:
                    _due_list.append({"day": int(m["day"]),
                                      "operation_id": _oid,
                                      "reason": "due mismatch",
                                      "value": _due - _capf * _auth})
            _sold = float(_sold_settle.get((_sday, _oid), 0.0))
            if abs(_qty - (_sold if "margin_unpaid_sold" in m else min(_sold, _capf))) > TOL_TRACE:
                _qty_count += 1
                if len(_qty_list) < 10:
                    _qty_list.append({"day": int(m["day"]),
                                      "operation_id": _oid,
                                      "reason": "sold_qty mismatch",
                                      "value": _qty - (_sold if "margin_unpaid_sold" in m else min(_sold, _capf))})
        # :23601 fix 5 (ii): true-up due pin -- same predicate
        # as MarketWorld.validate(); needs only the row, so it runs
        # in both paths (market present and CSV-alone).
        if m.get("true_up") and abs(_due) > TOL_TRACE:
            _tu_due_count += 1
            if len(_tu_due_list) < 10:
                _tu_due_list.append({"day": int(m["day"]),
                                     "operation_id": _oid,
                                     "reason": "true-up due nonzero",
                                     "value": _due})
        # :23625 fix: per-row per-leg bounds -- same predicate +
        # TOL as MarketWorld.validate(). Gated on market is not
        # None: the writer dicts exist only on the live market (the
        # CSV-alone path has no writer source, like the aggregate
        # at :663). An unknown true_up kind falls through to the
        # closure rule -- no row kind skips the check.
        if market is not None:
            _lk = (_sday, _oid)
            _lc = float(m.get("contract_sold_qty", 0.0))
            _ld = float(m.get("distributor_sold_qty", 0.0))
            _lb = float(m.get("distributor_2b_qty", 0.0))
            _ls = _qty - _lc - _ld
            _lcw = float(_contract_by_op.get(_lk, 0.0))
            _ldw = float(_dist2_by_op.get(_lk, 0.0))
            _lbw = float(_dist2b_by_op.get(_lk, 0.0))
            _lsw = float(_spot_by_op.get(_lk, 0.0))
            _lkind = str(m.get("true_up") or "ordinary")
            _lg = []
            if _lkind == "ordinary":
                if _lc > _lcw + TOL_TRACE:
                    _lg.append(("ordinary contract > writer", _lc - _lcw))
                if _ld > _ldw + TOL_TRACE:
                    _lg.append(("ordinary distributor > writer",
                                _ld - _ldw))
                if abs(_lb - _lbw) > TOL_TRACE:
                    _lg.append(("ordinary distributor_2b != writer",
                                _lb - _lbw))
                if _ls < -TOL_TRACE or _ls > _lsw + TOL_TRACE:
                    _lg.append(
                        ("ordinary spot residual outside [0, writer]",
                         _ls - _lsw))
            elif _lkind == "terminal":
                if abs(_lc - _lcw) > TOL_TRACE:
                    _lg.append(("terminal contract != writer", _lc - _lcw))
                if abs(_ld - _ldw) > TOL_TRACE:
                    _lg.append(("terminal distributor != writer",
                                _ld - _ldw))
                if abs(_lb) > TOL_TRACE:
                    _lg.append(("terminal distributor_2b != 0.0", _lb))
                if abs(_ls - _lsw) > TOL_TRACE:
                    _lg.append(("terminal spot residual != writer",
                                _ls - _lsw))
            else:
                _oc, _od, _os = _ord_leg_cov.get(_lk, (0.0, 0.0, 0.0))
                _ec = max(0.0, _lcw - _oc)
                _ed = max(0.0, _ldw - _od)
                _es = max(0.0, _lsw - _os)
                if abs(_lc - _ec) > TOL_TRACE:
                    _lg.append(
                        ("closure contract != max(0, writer-ordinary)",
                         _lc - _ec))
                if abs(_ld - _ed) > TOL_TRACE:
                    _lg.append(
                        ("closure distributor != max(0, writer-ordinary)",
                         _ld - _ed))
                if abs(_lb) > TOL_TRACE:
                    _lg.append(("closure distributor_2b != 0.0", _lb))
                if abs(_ls - _es) > TOL_TRACE:
                    _lg.append(
                        ("closure spot residual != max(0, writer-ordinary)",
                         _ls - _es))
            for _reason, _value in _lg:
                _leg_row_count += 1
                if len(_leg_row_list) < 10:
                    _leg_row_list.append({"day": _sday,
                                          "operation_id": _oid,
                                          "kind": _lkind,
                                          "reason": _reason,
                                          "value": _value})
        # Lifespan: sale day inside the op's booked day range.
        if market is not None:
            if _start is not None and _sday < int(_start) - 1:
                _life_count += 1
                if len(_life_list) < 10:
                    _life_list.append({"day": _sday, "operation_id": _oid,
                                       "reason": "row before op opened",
                                       "value": _sday - int(_start)})
            if _end is not None and _sday > int(_end):
                _life_count += 1
                if len(_life_list) < 10:
                    _life_list.append({
                        "day": _sday, "operation_id": _oid,
                        "reason": ("row after op closed"
                                   if _end_kind == "closed day"
                                   else "row after current day"),
                        "value": _sday - int(_end)})
        # Content duplicate: actual-basis ordinary rows only.
        if (not m.get("true_up")
                and str(m.get("output_basis")) == "actual"
                and _qty > TOL_TRACE):
            _ckey = (_oid, _qty, _rate, _due, _on_sold,
                     float(m["margin_paid_to_company"]))
            _content_seen.setdefault(_ckey, set()).add(_sday)
        if m.get("true_up"):
            _tk = (_sday, _oid)
            _tu_qty_by_pair[_tk] = _tu_qty_by_pair.get(_tk, 0.0) + _qty
    # CSV-alone path (market None): intra-op single-rate consistency.
    if market is None:
        for _oid, _rates in sorted(_rates_by_op.items()):
            if len(_rates) > 1:
                _rate_count += 1
                if len(_rate_list) < 10:
                    _rate_list.append({"day": -1, "operation_id": _oid,
                                       "reason": "inconsistent rates",
                                       "value": max(_rates) - min(_rates)})
    _content_count = 0
    _content_list = []
    for _ckey, _days in sorted(_content_seen.items()):
        if len(_days) > 1:
            _content_count += 1
            if len(_content_list) < 10:
                _content_list.append({"day": min(_days),
                                      "operation_id": _ckey[0],
                                      "reason": "content duplicate",
                                      "value": float(len(_days))})
    _tu_qty_count = 0
    for (_sday, _oid), _actual in sorted(_tu_qty_by_pair.items()):
        _expected = (float(_sold_settle.get((_sday, _oid), 0.0))
                     - float(_ord_cov.get((_sday, _oid), 0.0)))
        if abs(_actual - _expected) > TOL_TRACE:
            _tu_qty_count += 1
            if len(_tu_qty_list) < 10:
                _tu_qty_list.append({"day": _sday, "operation_id": _oid,
                                     "true_up_qty": _actual,
                                     "expected_qty": _expected})
    # :23625 fix: exact-sum per (sale-day, operation, leg) --
    # ordinary + true-up legs == writer. Same predicate + TOL as
    # MarketWorld.validate(). Gated on market is not None (writer
    # dicts exist only on the live market). 2b sums over ordinary
    # rows only, sale days before the current day only -- the final
    # day's 2b is recorded on no row.
    if market is not None:
        for (_sday, _oid), (_sc, _sd, _ss) in sorted(
                _leg_pair_sum_r.items()):
            _lcw = float(_contract_by_op.get((_sday, _oid), 0.0))
            _ldw = float(_dist2_by_op.get((_sday, _oid), 0.0))
            _lsw = float(_spot_by_op.get((_sday, _oid), 0.0))
            _eg = []
            if abs(_sc - _lcw) > TOL_TRACE:
                _eg.append(("contract rows != writer", _sc - _lcw))
            if abs(_sd - _ldw) > TOL_TRACE:
                _eg.append(("distributor rows != writer", _sd - _ldw))
            if abs(_ss - _lsw) > TOL_TRACE:
                _eg.append(("spot rows != writer", _ss - _lsw))
            if _sday < _cur_day:
                _lbw = float(_dist2b_by_op.get((_sday, _oid), 0.0))
                _sb = _leg_pair_2b_ord_r.get((_sday, _oid), 0.0)
                if abs(_sb - _lbw) > TOL_TRACE:
                    _eg.append(("distributor_2b rows != writer",
                                _sb - _lbw))
            for _reason, _value in _eg:
                _leg_exact_count += 1
                if len(_leg_exact_list) < 10:
                    _leg_exact_list.append({"day": _sday,
                                            "operation_id": _oid,
                                            "reason": _reason,
                                            "value": _value})
    # :23601 fix 4 (register 3284-3324 Q1): ordinary/terminal split
    # from the booking calendar -- same predicate + TOL 1e-6 as
    # MarketWorld.validate(). (A) ordinary row on a
    # not-booking-ran pair; (B) ordinary row absent on a
    # booking-ran pair with sold > 0 (sold == 0 pairs excluded:
    # measured 13925/94238 booking-ran pairs on the canonical run
    # have sold 0 and no row -- generator/distributor kinds never
    # row); (C) true-up qty vs the booking-derived split, only
    # when a true-up row exists. Fix 5 (i): grain-starved moves to
    # the after bucket (end_live = closure day). Fix 5 (ii):
    # true-up due pin (margin_due == 0.0 on true-up rows, X7).
    # Fix 5 (iii): never-booked existence -- a gen/dist-kind or
    # no-registry-company pair never ran booking, any ordinary row
    # on it is a named never-booked gap (X8/X10). Sold here is
    # settlements-derived
    # (_sold_settle), the reader's independent source; validate()
    # reads the live market record. CSV-alone path (market None)
    # ships only the terminal-day clause: the terminal rows' day
    # IS the final day (true_up_terminal is called once with it)
    # and the final day's booking never ran, so no ordinary row
    # may net it. Closure pairs are NOT pinned here (a capped
    # booking-ran pair legitimately carries both an ordinary row
    # and a closure row); the full predicate in validate() is the
    # backstop. No terminal rows -> clause skipped (a run with no
    # final-day sales has no terminal pair to forge).
    _split_count = 0
    _split_list = []
    if market is not None:
        _split_reasons = _closure_reasons(_cw) if _cw is not None else {}
        # :23601 fix 5 (iii): never-booked existence reads the
        # company registry via comp_world; absent registry -> the
        # lookup is skipped, no gap invented.
        _sp_registry = None
        try:
            _sp_reg = getattr(comp_world, "registry", None)
            # Unlinked registry (bare fixtures / CSV-alone stubs:
            # by_source empty) proves nothing about booking; see
            # market.py.
            if _sp_reg is not None and getattr(_sp_reg, "by_source", None):
                _sp_registry = _sp_reg
        except Exception:
            _sp_registry = None
        _sp_never_booked_cache = {}
        _sp_ord_cnt = {}
        _sp_ord_qty = {}
        _sp_ord_basis = {}
        _sp_tu_qty = {}
        _sp_tu_cnt = {}
        for m in margin_rows:
            _oid = str(m["operation_id"])
            _sday = int(m["day"]) if m.get("true_up") else int(m["day"]) - 1
            if m.get("true_up"):
                _sp_tu_qty[(_sday, _oid)] = _sp_tu_qty.get(
                    (_sday, _oid), 0.0) + float(m["sold_qty"])
                _sp_tu_cnt[(_sday, _oid)] = _sp_tu_cnt.get(
                    (_sday, _oid), 0) + 1
            else:
                _sp_ord_cnt[(_sday, _oid)] = _sp_ord_cnt.get(
                    (_sday, _oid), 0) + 1
                _sp_ord_qty[(_sday, _oid)] = _sp_ord_qty.get(
                    (_sday, _oid), 0.0) + float(m["sold_qty"])
                _sp_ord_basis[(_sday, _oid)] = str(m.get("output_basis"))
        _sp_pairs = set(_sp_ord_cnt) | set(_sp_tu_cnt)
        for (_d, _o), _s in _sold_settle.items():
            if float(_s) > TOL_TRACE:
                _sp_pairs.add((int(_d), str(_o)))
        for (_sday, _oid) in sorted(_sp_pairs):
            _sold = float(_sold_settle.get((_sday, _oid), 0.0))
            if _oid in _src_cache:
                _a, _c, _start, _end, _end_kind = _src_cache[_oid]
            else:
                _live = _live_ops.get(_oid)
                if _live is not None:
                    _a = float(getattr(_live, "margin"))
                    _c = getattr(_live, "capacity", None)
                    _start = getattr(_live, "opened_day", None)
                    _end = _cur_day
                    _end_kind = "current day"
                else:
                    _pf = _permit_auth.get(_oid)
                    _a = _pf[0] if _pf is not None else None
                    _c = _pf[1] if _pf is not None else None
                    _start = _opened_map.get(_oid)
                    _end = _closed_map.get(_oid)
                    _end_kind = "closed day"
            if _end is not None and _end_kind == "closed day":
                _reason = _split_reasons.get(_oid)
                _end_live = (int(_end) if _reason is not None
                             and (_reason.startswith("bankruptcy:")
                                  or _reason.startswith("grain-starved:"))
                             else int(_end) - 1)
            elif _end is not None:
                _end_live = int(_end)
            else:
                _end_live = None
            if _start is None and _end is None:
                _split_count += 1
                if len(_split_list) < 10:
                    _split_list.append({"day": _sday, "operation_id": _oid,
                                        "reason": "no lifespan source",
                                        "value": 0.0})
                continue
            _ran = True
            if _sday + 1 > _cur_day:
                _ran = False
            elif _start is not None and _sday + 1 < int(_start):
                _ran = False
            elif _end_live is not None and _sday + 1 > _end_live:
                _ran = False
            # :23601 fix 5 (iii): gen/dist-kind or no-registry
            # company -> booking never ran, regardless of lifespan.
            _sp_never_booked = False
            if _sp_registry is not None:
                if _oid not in _sp_never_booked_cache:
                    try:
                        _cc = _sp_registry.company_for_source(_oid)
                    except Exception:
                        _cc = None
                    _sp_never_booked_cache[_oid] = (
                        _cc is None
                        or getattr(_cc, "kind", None) in (
                            "generator", "distributor"))
                _sp_never_booked = _sp_never_booked_cache[_oid]
            if _sp_never_booked:
                _ran = False
            if not _ran and _sp_ord_cnt.get((_sday, _oid), 0) > 0:
                _split_count += 1
                if len(_split_list) < 10:
                    _split_list.append({
                        "day": _sday, "operation_id": _oid,
                        "reason": ("ordinary on never-booked pair"
                                   if _sp_never_booked else
                                   "ordinary on terminal/closure pair"),
                        "value": 0.0})
            if (_ran and _sold > TOL_TRACE
                    and _sp_ord_cnt.get((_sday, _oid), 0) == 0):
                _split_count += 1
                if len(_split_list) < 10:
                    _split_list.append({"day": _sday, "operation_id": _oid,
                                        "reason": "ordinary absent on live pair",
                                        "value": _sold})
            if _sp_tu_cnt.get((_sday, _oid), 0) > 0:
                if not _ran:
                    _exp = _sold
                    if abs(_sp_tu_qty[(_sday, _oid)] - _exp) > TOL_TRACE:
                        _split_count += 1
                        if len(_split_list) < 10:
                            _split_list.append({"day": _sday, "operation_id": _oid,
                                                "reason": "true-up qty != sold",
                                                "value": _sp_tu_qty[(_sday, _oid)] - _exp})
                elif (_sp_ord_cnt.get((_sday, _oid), 0) > 0
                        and _sp_ord_basis.get((_sday, _oid)) == "capacity"
                        and _c is not None):
                    _exp = (_sold - _sp_ord_qty.get((_sday,_oid),0.0)) if _unpaid_by_op else _sold - min(_sold, float(_c))
                    if abs(_sp_tu_qty[(_sday, _oid)] - _exp) > TOL_TRACE:
                        _split_count += 1
                        if len(_split_list) < 10:
                            _split_list.append({"day": _sday, "operation_id": _oid,
                                                "reason": "true-up qty != sold-min(sold,cap)",
                                                "value": _sp_tu_qty[(_sday, _oid)] - _exp})
    else:
        _term_days = [int(m["day"]) for m in margin_rows
                      if m.get("true_up") == "terminal"]
        if _term_days:
            _term_day = max(_term_days)
            for m in margin_rows:
                if m.get("true_up"):
                    continue
                _sday = int(m["day"]) - 1
                if _sday == _term_day:
                    _split_count += 1
                    if len(_split_list) < 10:
                        _split_list.append({"day": _sday,
                                            "operation_id": str(m["operation_id"]),
                                            "reason": "ordinary on terminal pair",
                                            "value": 0.0})
    # :23625 per-leg identity: the row columns must sum to the
    # writer dicts per leg (contract + Phase 2 over ALL rows incl.
    # true-up clawbacks, which carry their leg split; 2b over
    # ordinary rows only -- true-ups never carry 2b, it is never
    # netted). Writer side counts sale days before the current day,
    # plus final-day pairs that have a terminal row (the terminal
    # true-up covers them); 2b counts sale days before the current
    # day only. Same predicate + TOL as MarketWorld.validate().
    _term_pairs_r = {(int(m["day"]), str(m["operation_id"]))
                     for m in margin_rows
                     if m.get("true_up") == "terminal"}
    _leg_rows_r = {"contract": 0.0, "distributor": 0.0,
                   "distributor_2b": 0.0}
    for _m in margin_rows:
        _leg_rows_r["contract"] += float(_m.get("contract_sold_qty", 0.0))
        _leg_rows_r["distributor"] += float(
            _m.get("distributor_sold_qty", 0.0))
        if not _m.get("true_up"):
            _leg_rows_r["distributor_2b"] += float(
                _m.get("distributor_2b_qty", 0.0))
    _leg_gaps_r = {}
    for _name, _src_r, _col_r, _incl in (
            ("contract", _contract_by_op, "contract", True),
            ("distributor", _dist2_by_op, "distributor", True),
            ("distributor_2b", _dist2b_by_op, "distributor_2b", False)):
        _w_r = 0.0
        for (_d, _o), _q in _src_r.items():
            if int(_d) < _cur_day or (
                    _incl and (int(_d), str(_o)) in _term_pairs_r):
                _w_r += float(_q)
        _leg_gaps_r[_col_r] = (abs(_leg_rows_r[_col_r] - _w_r)
                               if market is not None else 0.0)
    _leg_contract_gap = _leg_gaps_r["contract"]
    _leg_dist2_gap = _leg_gaps_r["distributor"]
    _leg_2b_gap = _leg_gaps_r["distributor_2b"]
    spot = {
        "mode": "pre-fix-control" if args.pre_fix_control else "post-fix",
        "tampered": tampered,
        "settlement_rows": len(spot_rows),
        "margin_rows": len(margin_rows),
        "totals": {
            "settled_qty": base_totals.get("market_spot_settled_qty"),
            "settled_cash": base_totals.get("market_spot_settled_cash"),
            "settled_tax": base_totals.get("market_spot_settled_tax"),
            "seller_received": base_totals.get(
                "market_spot_seller_received"),
            "unpaid_qty": base_totals.get("market_spot_unpaid_qty"),
        },
        "csv_settled_qty": sum(g["qty"] for g in spot_groups.values()),
        "csv_unpaid_qty": spot_csv_unpaid,
        "csv_settled_cash": sum(g["cash"] for g in spot_groups.values()),
        "csv_settled_tax": sum(g["tax"] for g in spot_groups.values()),
        "csv_seller_received": sum(g["recv"] for g in spot_groups.values()),
        "csv_cash_identity_worst_gap": spot_cash_gap,
        "csv_margin_identity_worst_gap": spot_margin_gap,
        "csv_margin_aggregate_worst_gap": _tu_agg_worst,
        "csv_coverage_unnetted": _tu_unnetted,
        "csv_coverage_unnetted_list": _tu_unnetted_list,
        "csv_margin_duplicate_rows": _dup_count,
        "csv_margin_duplicate_list": _dup_list,
        "csv_margin_overnetted": _over_count,
        "csv_margin_overnetted_list": _over_list,
        "csv_margin_rate_gaps": _rate_count,
        "csv_margin_rate_list": _rate_list,
        "csv_margin_rate_field_gaps": _field_count,
        "csv_margin_rate_field_list": _field_list,
        "csv_margin_due_gaps": _due_count,
        "csv_margin_due_list": _due_list,
        "csv_margin_qty_gaps": _qty_count,
        "csv_margin_qty_list": _qty_list,
        "csv_margin_lifespan_gaps": _life_count,
        "csv_margin_lifespan_list": _life_list,
        "csv_margin_content_gaps": _content_count,
        "csv_margin_content_list": _content_list,
        "csv_margin_sign_gaps": _sign_count,
        "csv_margin_sign_list": _sign_list,
        "csv_true_up_qty_gaps": _tu_qty_count,
        "csv_true_up_qty_list": _tu_qty_list,
        "csv_true_up_due_gaps": _tu_due_count,
        "csv_true_up_due_list": _tu_due_list,
        "csv_margin_split_gaps": _split_count,
        "csv_margin_split_list": _split_list,
        "contract_sold_qty_total": sum(
            float(v) for v in _contract_by_op.values()),
        "distributor_bought_qty_total": sum(
            float(v) for v in _dist2_by_op.values()),
        "distributor_2b_qty_total": sum(
            float(v) for v in _dist2b_by_op.values()),
        "csv_margin_contract_qty_gap": _leg_contract_gap,
        "csv_margin_distributor_qty_gap": _leg_dist2_gap,
        "csv_margin_2b_recorded_gap": _leg_2b_gap,
        "csv_margin_leg_row_gaps": _leg_row_count,
        "csv_margin_leg_row_list": _leg_row_list,
        "csv_margin_leg_exact_gaps": _leg_exact_count,
        "csv_margin_leg_exact_list": _leg_exact_list,
        "true_up_rows": _tu_rows,
        "true_up_terminal_total": _tu_terminal,
        "true_up_closure_total": _tu_closure,
        "true_up_total": _tu_terminal + _tu_closure,
        "margin_paid_to_company_total": sum(
            float(m["margin_paid_to_company"]) for m in margin_rows),
        "margin_due_total": sum(float(m["margin_due"])
                                for m in margin_rows),
        "margin_on_sold_total": sum(float(m["margin_on_sold"])
                                    for m in margin_rows),
        "transfer_tax_total": base_totals.get("market_transfer_tax"),
        "transfer_paid_total": base_totals.get("market_transfer_paid"),
        "first_settlement": (dict(spot_rows[0]) if spot_rows else None),
        # Runner-level proxies; the verifier proves the full
        # no-double-taxation claim from the CSVs plus treasury
        # revenue_total movement.
        "all_company_fills_settle": bool(
            not args.pre_fix_control and spot_csv_unpaid <= TOL_TRACE
            and spot_cash_gap <= TOL_TRACE),
        "no_double_payment": bool(spot_margin_gap <= TOL_TRACE),
        "no_double_taxation": bool(
            abs(float(base_totals.get("market_spot_settled_tax") or 0.0)
                - sum(g["tax"] for g in spot_groups.values()))
            <= TOL_TRACE
            and not any("spot settlement" in g or "spot margin" in g
                        for g in gaps)),
    }

    with open(out / "SpotSettlements.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["day", "town", "good", "buyer_id", "seller_id",
                    "seller_op_id", "vintage", "qty", "clearing_price",
                    "amount_paid", "tax", "seller_received"])
        for r in spot_rows:
            w.writerow([int(r["day"]), str(r["town"]), str(r["good"]),
                        str(r["buyer_id"]), str(r["seller_id"]),
                        str(r["seller_op_id"]), str(r["vintage"]),
                        repr(float(r["qty"])),
                        (repr(float(r["clearing_price"]))
                         if r["clearing_price"] is not None else ""),
                        repr(float(r["amount_paid"])),
                        repr(float(r["tax"])),
                        repr(float(r["seller_received"]))])
    with open(out / "SpotMargin.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["day", "operation_id", "town", "output_basis",
                    "margin_rate", "margin_due", "sold_qty",
                    "margin_on_sold", "margin_paid_to_company",
                    "true_up", "contract_sold_qty",
                    "distributor_sold_qty", "distributor_2b_qty"])
        for m in margin_rows:
            w.writerow([int(m["day"]), str(m["operation_id"]),
                        str(m["town"]), str(m["output_basis"]),
                        repr(float(m["margin_rate"])),
                        repr(float(m["margin_due"])),
                        repr(float(m["sold_qty"])),
                        repr(float(m["margin_on_sold"])),
                        repr(float(m["margin_paid_to_company"])),
                        str(m.get("true_up", "")),
                        repr(float(m.get("contract_sold_qty", 0.0))),
                        repr(float(m.get("distributor_sold_qty", 0.0))),
                        repr(float(m.get("distributor_2b_qty", 0.0)))])
    # TC13 CSV vault (floats written with repr() so the exact
    # figure survives a read-back).
    return {
        "figures": {
            "market_validation_passed": market_passed,
            "market_validation_gaps": market_gaps,
        },
        "report": {"spot_settlement": spot},
        "csvs": [str(out / "SpotSettlements.csv"),
                 str(out / "SpotMargin.csv")],
    }

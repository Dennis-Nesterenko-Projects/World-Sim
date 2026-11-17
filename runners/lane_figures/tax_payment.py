"""Tax-payment measurement for the distribution-contracts runner.

Moved verbatim from runners/run_dist_contracts.py at b385cee1
(tax measurement :277-320, tax_payment report section :743-760, TaxPayments.csv write :813-824). Owns the figures keys "gov_tax_validation_passed" and "gov_tax_validation_gaps" and the report section "tax_payment". Writes TaxPayments.csv itself.
"""
from __future__ import annotations

import csv


def register(ctx):
    gov = ctx.gov
    TOL_TRACE = ctx.tol_trace
    tampered_tax = ctx.tampered_tax
    out = ctx.out
    # TC13 tax-payment measurement: recomputed from the §2.1 record
    # rows alone (the verifier's channel), independent of the
    # builder's code path. Rows with an enterprise, due > 0, and
    # paid == 0 are zero-cash enterprise-days: tax_paid is
    # min(due, cash), so a positive due paid at zero means the
    # enterprise held no cash visible at payment time.
    tax_rows = list(getattr(gov, "tax_payments", []) or [])
    tax_rev_by_day = dict(
        getattr(gov, "fiscal_tax_revenue_by_day", {}) or {})
    tax_row_gap = max(
        (abs(float(r.tax_due)
             - (float(r.tax_paid) + float(r.tax_uncollected)))
         for r in tax_rows), default=0.0)
    tax_credit_gap = 0.0
    tax_per_level_worst_gap = 0.0
    tax_per_level_gap_list = []
    tax_paid_total = 0.0
    tax_due_total = 0.0
    tax_uncollected_total = 0.0
    tax_payers_total = 0
    tax_zero_cash_days = []
    for _d in sorted({int(r.day) for r in tax_rows}):
        _drows = [r for r in tax_rows if int(r.day) == _d]
        _paid = sum(float(r.tax_paid) for r in _drows)
        _credited = sum((tax_rev_by_day.get(_d) or {}).values())
        tax_credit_gap = max(tax_credit_gap, abs(_paid - _credited))
        tax_paid_total += _paid
        tax_due_total += sum(float(r.tax_due) for r in _drows)
        tax_uncollected_total += sum(float(r.tax_uncollected)
                                     for r in _drows)
        tax_payers_total += len(
            {r.enterprise for r in _drows
             if float(r.tax_paid) > 0 and r.enterprise})
        for r in _drows:
            if (r.enterprise and float(r.tax_due) > 0
                    and float(r.tax_paid) == 0.0):
                tax_zero_cash_days.append(
                    {"day": int(r.day), "enterprise": r.enterprise,
                     "operation": r.operation,
                     "tax_due": float(r.tax_due)})
        # :23639 per-level paid split, same predicate as validate():
        # per (day, level) rows' paid_<level> vs that level's treasury
        # fiscal credit, plus the row-internal paid_* sum identity.
        _rev_day = tax_rev_by_day.get(_d) or {}
        for _lv, _fld in (("country", "paid_country"),
                          ("state", "paid_state"),
                          ("county", "paid_county"),
                          ("town", "paid_town")):
            _lvl_paid = sum(float(getattr(r, _fld)) for r in _drows)
            _lvl_cred = float(_rev_day.get(_lv) or 0.0)
            _lvl_gap = abs(_lvl_paid - _lvl_cred)
            tax_per_level_worst_gap = max(tax_per_level_worst_gap, _lvl_gap)
            if _lvl_gap > TOL_TRACE:
                tax_per_level_gap_list.append(
                    f"day {_d}: tax {_fld} {_lvl_paid:.6f} != treasury "
                    f"fiscal credit {_lv} {_lvl_cred:.6f}")
        for r in _drows:
            _split = (float(r.paid_country) + float(r.paid_state)
                      + float(r.paid_county) + float(r.paid_town))
            _split_gap = abs(_split - float(r.tax_paid))
            tax_per_level_worst_gap = max(tax_per_level_worst_gap,
                                          _split_gap)
            if _split_gap > TOL_TRACE:
                tax_per_level_gap_list.append(
                    f"day {_d}: {r.operation} paid_country + paid_state + "
                    f"paid_county + paid_town {_split:.6f} != tax_paid "
                    f"{float(r.tax_paid):.6f}")
    # :23632 tax-coverage reader, same predicate as validate(): every
    # (day, operation) in the fiscal step's per-day census must have a
    # row, and a day with a nonzero treasury fiscal credit but no rows
    # is an orphaned credit. TOL 1e-6.
    tax_census = dict(getattr(gov, "tax_census_by_day", {}) or {})
    tax_row_keys = {(int(r.day), r.operation) for r in tax_rows}
    tax_row_days = {int(r.day) for r in tax_rows}
    tax_coverage_list = []
    tax_row_due = {}
    for _r in tax_rows:
        _k = (int(_r.day), _r.operation)
        tax_row_due[_k] = tax_row_due.get(_k, 0.0) + float(_r.tax_due)
    for _d in sorted(tax_census):
        for _op, _due in sorted(tax_census[_d].items()):
            if (_d, _op) not in tax_row_keys:
                tax_coverage_list.append(
                    f"tax coverage day {_d}: operation {_op} in taxable "
                    f"census but no tax row (expected due {float(_due):.6f})")
            elif abs(float(_due) - tax_row_due[(_d, _op)]) > TOL_TRACE:
                # :23632 fix (a): census due must equal the row due.
                tax_coverage_list.append(
                    f"tax coverage day {_d}: operation {_op} census due "
                    f"{float(_due):.6f} != tax row due "
                    f"{tax_row_due[(_d, _op)]:.6f}")
    for _d in sorted(tax_rev_by_day):
        if _d in tax_row_days:
            continue
        _credited = sum((tax_rev_by_day.get(_d) or {}).values())
        if abs(_credited) > TOL_TRACE:
            tax_coverage_list.append(
                f"tax coverage day {_d}: treasury fiscal credit "
                f"{_credited:.6f} with no tax rows (orphaned credit)")
    # :23632 fix (a2): a genuine row never has uncollected < 0
    # (paid = min(due, cash) <= due).
    for _r in tax_rows:
        if float(_r.tax_uncollected) < -TOL_TRACE:
            tax_coverage_list.append(
                f"tax coverage day {int(_r.day)}: operation "
                f"{_r.operation} tax_uncollected "
                f"{float(_r.tax_uncollected):.6f} < 0")
    # :23632 fix (b): per-(company, day) fiscal-paid ledger anchor
    # (see validate() for the vouching rule: the forward check fires
    # only where the census cannot already see the deletion).
    tax_ledger = getattr(gov, "tax_fiscal_paid_by_company_day", None)
    if tax_ledger is not None:
        tax_ledger = dict(tax_ledger)
        tax_paid_by_company_day = {}
        for _r in tax_rows:
            if not _r.enterprise:
                continue
            _k = (_r.enterprise, int(_r.day))
            tax_paid_by_company_day[_k] = (
                tax_paid_by_company_day.get(_k, 0.0) + float(_r.tax_paid))
        tax_vouched = set()
        tax_comp_op = {}
        tax_cw = getattr(getattr(gov, "unified", None), "cw", None)
        tax_comp_reg = getattr(tax_cw, "company_registry", None)
        if tax_comp_reg is not None:
            for _d, _ops in tax_census.items():
                for _op in _ops:
                    _c = tax_comp_reg.company_for_source(_op)
                    if _c is not None:
                        tax_vouched.add((_c.entity_id, _d))
                        tax_comp_op[_c.entity_id] = _op
        for _d in sorted(tax_ledger):
            for _comp, _led in sorted(tax_ledger[_d].items()):
                if (_comp, _d) in tax_vouched:
                    # :23639 fix (panel 3835-3881 Q2): see
                    # validate() -- skip only when no row
                    # exists for (day, op); rows-present is
                    # keyed on (day, op), not enterprise.
                    _op = tax_comp_op.get(_comp)
                    if _op is None or (_d, _op) not in tax_row_keys:
                        continue
                _rows_paid = tax_paid_by_company_day.get((_comp, _d), 0.0)
                if abs(float(_led) - _rows_paid) > TOL_TRACE:
                    tax_coverage_list.append(
                        f"tax coverage day {_d}: company {_comp} fiscal "
                        f"paid ledger {float(_led):.6f} != tax rows paid "
                        f"{_rows_paid:.6f}")
        for (_comp, _d), _rows_paid in sorted(
                tax_paid_by_company_day.items()):
            if _d not in tax_ledger or _comp not in tax_ledger[_d]:
                if abs(_rows_paid) > TOL_TRACE:
                    tax_coverage_list.append(
                        f"tax coverage day {_d}: company {_comp} tax rows "
                        f"paid {_rows_paid:.6f} with no fiscal paid ledger "
                        f"entry")
    # :23646 fix 2 (second fix-first panel, register 3963-3986 Q1):
    # due-vs-spot recomputation, same predicate as validate(). The
    # flat due for (day, op) must equal
    # rate_sum_recorded(day, country, town) x the op's prior-day
    # netted margin, recomputed from spot_margin_rows (booking rows
    # only, day == row day - 1, missing -> 0.0). The rate moves live;
    # a missing record skips that (day, op)
    # (RATE-HISTORY-UNAVAILABLE, ruled ceiling). TOL 1e-6.
    tax_fm_cw = getattr(getattr(gov, "unified", None), "cw", None)
    tax_fm_spot = getattr(tax_fm_cw, "spot_margin_rows", None) or []
    tax_fm_netted = {}
    for _s in tax_fm_spot:
        if str(_s.get("true_up", "")) != "":
            continue
        _sk = (int(_s.get("day", -1)), str(_s.get("operation_id", "")))
        tax_fm_netted[_sk] = (tax_fm_netted.get(_sk, 0.0)
                             + float(_s.get("margin_paid_from_capital", 0.0)))
    tax_fm_rates = dict(getattr(gov, "tax_rate_sum_by_day", {}) or {})
    # :23646 fix 3 (third fix-first panel, register 3987-3994 Q1):
    # the rate-record key comes from the OP, never from the tax
    # row (TOWN-RELABEL, ledger 440 — same shape as validate()).
    # Town from cw.operations[op].town by direct dict lookup;
    # country from the town->country map (country_registry.
    # country_of_town via gov._registry()); spot rows never govern
    # the key. Closed op -> SKIP, counted in
    # tax_fm_skipped_closed. Unattributed town -> fail loud (gap),
    # never a silent PRIMARY_COUNTRY_ID fallback. Missing record
    # -> skip (RATE-HISTORY-UNAVAILABLE, ruled ceiling). TOL_TRACE.
    tax_fm_ops = getattr(tax_fm_cw, "operations", None) or {}
    _reg_fn = getattr(gov, "_registry", None)
    tax_fm_reg = _reg_fn() if callable(_reg_fn) else None
    tax_fm_skipped_closed = 0
    for (_d, _op), _due in sorted(tax_row_due.items()):
        _op_obj = tax_fm_ops.get(_op)
        if _op_obj is None:
            tax_fm_skipped_closed += 1
            continue
        _town = _op_obj.town
        _country = (tax_fm_reg.country_of_town(_town)
                    if tax_fm_reg is not None else None)
        if _country is None:
            tax_coverage_list.append(
                f"tax coverage day {_d}: operation {_op} town {_town} "
                f"has no country record")
            continue
        _rate = (tax_fm_rates.get(_d) or {}).get(_country, {}).get(_town)
        if _rate is None:
            continue
        _expected = _rate * tax_fm_netted.get((_d - 1, _op), 0.0)
        if abs(float(_due) - _expected) > TOL_TRACE:
            # Panel #4 Q2(7) pin: the second number is _expected
            # (rate x prior-day netted), labelled "prior-day
            # netted" for historical reasons. Pinned as-is:
            # correcting it would churn every asserted string
            # in the tests + live probes + forge scripts for
            # zero detection value; V==R holds and the compared
            # value is _expected.
            tax_coverage_list.append(
                f"tax coverage day {_d}: operation {_op} flat due "
                f"{float(_due):.6f} != {_rate:g} x prior-day netted "
                f"{_expected:.6f}")
    # R1 follow-up lane 3-1-1 (panel 4281-4299 Q1): rate-history
    # replay, same predicate as validate(). The §3.1 flat-due check
    # above recomputes the expected due from the RECORDED
    # charge-time rate sum, so a pre-fiscal lowering of the rate
    # SOURCE moves record and charge together and escapes (R1 probe:
    # halved source rate 0.11 -> 0.055 escapes with zero gaps;
    # escaped day-360 tax 757.3008403238555). This reader replays
    # the enacted rate history instead: construction-time defaults
    # from the registry entry.tax_rates, advanced forward through
    # the append-only policy_changes log (sole writer
    # _apply_policy_change), and compares the replayed rate sum per
    # (day, country, town) against the recorded sum. A source patch
    # bypassing enactment leaves policy_changes silent, so replay
    # vs record diverges and the gap fires. A change enacted on day
    # D lands before the day-D fiscal step (step():
    # _maybe_policy_change + _bargaining_rounds run before
    # _fiscal_step), so it applies from day D onward. State/county
    # legs have no enactment log (fixed entry.tax_rates): registry
    # tax_rates are fixed construction data; a forge there is
    # construction-data forgery, outside §3.1's remit.
    # policy_changes keys "{level} {policy}" carry no government
    # id: the government is resolved from the paired policy_change
    # GovEvent (government name + day + "{policy} {old} -> {new}"
    # in the reason text). Events are consumed in order;
    # policy_changes and gov_events are appended together in
    # _apply_policy_change, so order matches even when two
    # governments change the same policy on the same day. A change
    # with no matching event is skipped for its scope from its day
    # onward, never silently passed. A forge rewriting policy state
    # + policy_changes consistently is indistinguishable from
    # legitimate bargaining; enacted cuts are logged and pass §3.1
    # by design. Gaps only — no report key, so a clean run is
    # byte-identical to the pre-lane output. TOL_TRACE, same
    # predicate in validate().
    r1_rates = dict(getattr(gov, "tax_rate_sum_by_day", {}) or {})
    r1_reg = tax_fm_reg
    if r1_reg is not None:
        r1_changes = sorted(
            (c for c in (getattr(gov, "policy_changes", None) or [])
             if str(c.get("policy", "")) in (
                 "country base_tax_rate", "town local_fee")),
            key=lambda c: int(c.get("day", 0)))
        r1_events = []
        for _ev in (getattr(gov, "gov_events", None) or []):
            if getattr(_ev, "kind", None) != "policy_change":
                continue
            r1_events.append([int(getattr(_ev, "day", 0)),
                              str(getattr(_ev, "name", "")),
                              str(getattr(_ev, "reason", "") or "")])
        r1_gov_by_name = {}
        for _gid, _gov in (getattr(gov, "governments", None) or {}).items():
            r1_gov_by_name[_gov.name] = (_gid, _gov.level)
        r1_cleg = {}
        r1_tleg = {}
        for _cid, _entry in r1_reg.entries.items():
            r1_cleg[_cid] = float(_entry.tax_rates["country"])
            for _town in _entry.towns:
                r1_tleg[(_cid, _town)] = float(_entry.tax_rates["town"])
        r1_skip_country = {}
        r1_skip_town = {}
        r1_ci = 0
        for _day in sorted(r1_rates):
            while (r1_ci < len(r1_changes)
                   and int(r1_changes[r1_ci].get("day", 0)) <= _day):
                _ch = r1_changes[r1_ci]
                r1_ci += 1
                _pol = str(_ch.get("policy", ""))
                _bare = _pol.split(" ", 1)[1]
                _cday = int(_ch.get("day", 0))
                _new = float(_ch.get("new", 0.0))
                _old = _ch.get("old")
                _resolved = None
                for _ei, (_eday, _ename, _ersn) in enumerate(r1_events):
                    if _eday != _cday or not _ename.endswith(" " + _bare):
                        continue
                    if f"{_bare} {_old} -> {_new}" not in _ersn:
                        continue
                    _resolved = _ename[: -len(" " + _bare)]
                    del r1_events[_ei]
                    break
                if _resolved is None or _resolved not in r1_gov_by_name:
                    if _pol == "country base_tax_rate":
                        for _cid in r1_reg.entries:
                            r1_skip_country[_cid] = min(
                                r1_skip_country.get(_cid, _cday), _cday)
                    else:
                        for _cid, _entry in r1_reg.entries.items():
                            for _town in _entry.towns:
                                r1_skip_town[(_cid, _town)] = min(
                                    r1_skip_town.get((_cid, _town), _cday),
                                    _cday)
                    continue
                _gid, _level = r1_gov_by_name[_resolved]
                if _pol == "country base_tax_rate" and _level == "country":
                    for _cid, _entry in r1_reg.entries.items():
                        if _entry.government_id == _gid:
                            r1_cleg[_cid] = _new
                elif _pol == "town local_fee" and _level == "town":
                    for _cid, _entry in r1_reg.entries.items():
                        for _town in _entry.towns:
                            if _entry.town_government_id(_town) == _gid:
                                r1_tleg[(_cid, _town)] = _new
                else:
                    if _pol == "country base_tax_rate":
                        for _cid in r1_reg.entries:
                            r1_skip_country[_cid] = min(
                                r1_skip_country.get(_cid, _cday), _cday)
                    else:
                        for _cid, _entry in r1_reg.entries.items():
                            for _town in _entry.towns:
                                r1_skip_town[(_cid, _town)] = min(
                                    r1_skip_town.get((_cid, _town), _cday),
                                    _cday)
            for _country in sorted(r1_rates[_day]):
                _entry = r1_reg.entries.get(_country)
                if _entry is None:
                    continue
                _state = float(_entry.tax_rates["state"])
                _county = float(_entry.tax_rates["county"])
                for _town in sorted(r1_rates[_day][_country]):
                    if (_country, _town) not in r1_tleg:
                        continue
                    if (_day >= r1_skip_country.get(_country, 1 << 30)
                            or _day >= r1_skip_town.get(
                                (_country, _town), 1 << 30)):
                        continue
                    _exp = (r1_cleg[_country] + _state + _county
                            + r1_tleg[(_country, _town)])
                    _rec = r1_rates[_day][_country][_town]
                    if abs(_exp - _rec) > TOL_TRACE:
                        tax_coverage_list.append(
                            f"tax coverage day {_day}: rate history "
                            f"{_country} {_town} expected {_exp:g} != "
                            f"recorded {_rec:g}")
    # New-data lane (panel 4064-4078 Q1-Q5): independent actual-output
    # record cross-check, same predicate as validate(). The record is
    # written by _merge_day at booking time from food_actual_prev /
    # capacity -- never from spot_margin_rows -- so a post-booking
    # forgery of the spot row cannot move the record. Iterate the
    # RECORD's keys (town/country at write time, no op lookup):
    # op-deletion cannot swallow the gap (Q4 condition). At most one
    # gap per record entry. A missing rate record never gates this
    # check (Q5): it reads no rate record. TOL_TRACE, same predicate
    # in validate().
    nd_record = getattr(tax_fm_cw, "actual_output_by_day", None) or {}
    nd_spot_due = {}
    for _s in tax_fm_spot:
        if str(_s.get("true_up", "")) != "":
            continue
        _ak = (int(_s.get("day", -1)), str(_s.get("operation_id", "")))
        nd_spot_due[_ak] = (nd_spot_due.get(_ak, 0.0)
                            + float(_s.get("margin_due", 0.0)))
    nd_spot_sold = {}
    for _s in tax_fm_spot:
        if str(_s.get("true_up", "")) != "":
            continue
        _ak = (int(_s.get("day", -1)), str(_s.get("operation_id", "")))
        _sq, _mos, _mpfc = nd_spot_sold.get(_ak, (0.0, 0.0, 0.0))
        nd_spot_sold[_ak] = (
            _sq + float(_s.get("sold_qty", 0.0)),
            _mos + float(_s.get("margin_on_sold", 0.0)),
            _mpfc + float(_s.get("margin_paid_from_capital", 0.0)))
    nd_max_tax_day = max((_d for (_d, _o) in tax_row_due), default=0)
    # New-data tombstone fix (re-rule panel 4265-4280 Q1(a)):
    # {op: (closure_day, reason)} from the timeline (record data,
    # never cw.operations). A closed op gets no TaxPayment row for
    # the fiscal day after its last booking, so branch 3 must not
    # fire on the closure boundary. Bound is reason-dependent
    # (market.py _closure_reasons): input-starved closes BEFORE
    # _merge_day -> skip iff _fday >= closure_day; grain-starved /
    # bankruptcy close AFTER _merge_day -> skip iff _fday >
    # closure_day. Unrecognized reasons default to the pre-
    # _merge_day bound (>=). Branches 1+2 are never skipped.
    nd_closed = {}
    for _e in list(getattr(tax_fm_cw, "timeline", None) or []):
        if getattr(_e, "kind", None) != "closure":
            continue
        _eid = str(getattr(_e, "entity_id", "") or "")
        if _eid and _eid not in nd_closed:
            nd_closed[_eid] = (int(getattr(_e, "day", 0)),
                               str(getattr(_e, "reason", "") or ""))
    for _rday in sorted(nd_record):
        for _rop in sorted(nd_record[_rday]):
            _rent = nd_record[_rday][_rop]
            _actual = float(_rent.get("actual", 0.0))
            if _actual <= 0.0:
                continue
            _mrate = float(_rent.get("margin_rate", 0.0))
            _fday = int(_rday) + 1
            _claimed = float(tax_row_due.get((_fday, _rop), 0.0))
            _nd_cb = nd_closed.get(_rop)
            _nd_skip_b3 = False
            if _nd_cb is not None:
                _cday, _creason = _nd_cb
                if (_creason.startswith("grain-starved")
                        or _creason.startswith("bankruptcy")):
                    _nd_skip_b3 = _fday > _cday
                else:
                    _nd_skip_b3 = _fday >= _cday
            if (_rday, _rop) not in nd_spot_due:
                tax_coverage_list.append(
                    f"tax coverage day {_fday}: operation {_rop} "
                    f"actual-output booking row missing, actual "
                    f"{_actual:.6f} x margin_rate {_mrate:g}, claimed "
                    f"due {_claimed:.6f}")
            elif abs(nd_spot_due[(_rday, _rop)]
                     - _actual * _mrate) > TOL_TRACE:
                tax_coverage_list.append(
                    f"tax coverage day {_fday}: operation {_rop} "
                    f"actual-output margin_due "
                    f"{nd_spot_due[(_rday, _rop)]:.6f} != actual "
                    f"{_actual:.6f} x margin_rate {_mrate:g}")
            elif (_mrate > 0.0 and _fday <= nd_max_tax_day
                  and (_fday, _rop) not in tax_row_due
                  and not _nd_skip_b3):
                tax_coverage_list.append(
                    f"tax coverage day {_fday}: operation {_rop} "
                    f"actual-output tax row missing, actual "
                    f"{_actual:.6f} x margin_rate {_mrate:g}, claimed "
                    f"due 0.000000")
    # R2 follow-up lane (panel 4281-4299 Q2): sold-legs
    # cross-check, separate `if` after branch 2 -- never an
    # elif. Same predicate as validate(): the record's sold legs
    # are written at booking time from the same computed values
    # as the spot row, so a post-booking forgery of the spot row
    # (lower paid, inflate on_sold, margin_due unchanged -- the
    # R2 escape shape) cannot move the record. The check fires
    # only where the margin_due check (branch 2) passes: a
    # margin_due mismatch is already branch 2's gap, and a
    # moved/deleted row is already branch 1/2's gap, so gating
    # on branch 2 passing keeps the tombstone grid's gap counts
    # unchanged. The record is the anchor: spot legs vs record
    # legs, TOL_TRACE, same predicate in validate(). At most one
    # gap per record entry, naming all three sold legs.
    for _rday in sorted(nd_record):
        for _rop in sorted(nd_record[_rday]):
            _rent = nd_record[_rday][_rop]
            if (_rday, _rop) not in nd_spot_sold:
                continue
            if ("sold_qty" not in _rent
                    or "margin_on_sold" not in _rent
                    or "margin_paid_from_capital" not in _rent):
                continue
            _actual = float(_rent.get("actual", 0.0))
            _mrate = float(_rent.get("margin_rate", 0.0))
            if (abs(nd_spot_due.get((_rday, _rop), 0.0)
                    - _actual * _mrate) > TOL_TRACE):
                continue
            _sq, _mos, _mpfc = nd_spot_sold[(_rday, _rop)]
            _rsq = float(_rent.get("sold_qty", 0.0))
            _rmos = float(_rent.get("margin_on_sold", 0.0))
            _rmpfc = float(_rent.get("margin_paid_from_capital", 0.0))
            if (abs(_sq - _rsq) > TOL_TRACE
                    or abs(_mos - _rmos) > TOL_TRACE
                    or abs(_mpfc - _rmpfc) > TOL_TRACE):
                _fday = int(_rday) + 1
                tax_coverage_list.append(
                    f"tax coverage day {_fday}: operation {_rop} "
                    f"{_rent.get('country', '')} "
                    f"{_rent.get('town', '')} sold legs mismatch: "
                    f"sold_qty spot {_sq:.6f} != record {_rsq:.6f}; "
                    f"margin_on_sold spot {_mos:.6f} != record "
                    f"{_rmos:.6f}; margin_paid_from_capital spot "
                    f"{_mpfc:.6f} != record {_rmpfc:.6f}")
    tax_gaps = []
    if tax_row_gap > TOL_TRACE:
        tax_gaps.append(f"tax row identity worst gap {tax_row_gap:.6f}")
    if tax_credit_gap > TOL_TRACE:
        tax_gaps.append(f"tax paid-vs-credited worst gap {tax_credit_gap:.6f}")
    tax_gaps.extend(tax_coverage_list)
    tax_gaps.extend(tax_per_level_gap_list)
    tax_passed = not tax_gaps
    tax_payment = {
            "mode": "post-fix",
            "tampered": tampered_tax,
            "payment_rows": len(tax_rows),
            "totals": {
                "tax_due": tax_due_total,
                "tax_paid": tax_paid_total,
                "tax_uncollected": tax_uncollected_total,
                "tax_payers": tax_payers_total,
            },
            "csv_row_identity_worst_gap": tax_row_gap,
            "csv_paid_vs_credited_worst_gap": tax_credit_gap,
            "tax_coverage_gaps": len(tax_coverage_list),
            "tax_coverage_gap_list": tax_coverage_list,
            "tax_coverage_skipped_closed_op_rows": tax_fm_skipped_closed,
            "tax_per_level_worst_gap": tax_per_level_worst_gap,
            "tax_per_level_gaps": len(tax_per_level_gap_list),
            "tax_per_level_gap_list": tax_per_level_gap_list,
            "zero_cash_enterprise_days": len(tax_zero_cash_days),
            "zero_cash_enterprise_days_sample": tax_zero_cash_days[:10],
            "closing": bool(
                tax_row_gap <= TOL_TRACE
                and tax_credit_gap <= TOL_TRACE),
    }
    with open(out / "TaxPayments.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["day", "enterprise", "operation", "town", "country",
                    "tax_due", "tax_paid", "tax_uncollected",
                    "paid_country", "paid_state", "paid_county", "paid_town"])
        for r in tax_rows:
            w.writerow([int(r.day), str(r.enterprise),
                        str(r.operation), str(r.town), str(r.country),
                        repr(float(r.tax_due)), repr(float(r.tax_paid)),
                        repr(float(r.tax_uncollected)),
                        repr(float(r.paid_country)), repr(float(r.paid_state)),
                        repr(float(r.paid_county)), repr(float(r.paid_town))])
    # TC1 CSV vault (floats written with repr() so the exact
    # figure survives a read-back). One row per town per stepped
    # day, single-sourced from the §2.1 records.
    return {
        "figures": {
            "gov_tax_validation_passed": tax_passed,
            "gov_tax_validation_gaps": tax_gaps,
        },
        "report": {"tax_payment": tax_payment},
        "csvs": [str(out / "TaxPayments.csv")],
    }

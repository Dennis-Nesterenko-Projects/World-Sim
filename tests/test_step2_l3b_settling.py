"""Step 2 L3b settling: hunger seam both directions, preset deleted.

Register 6179-6182. The flat daily preset leaves the live path;
operating settlements compete in the hunger channel only, inside
the existing k*remaining*max_differential outflow, and voluntary
return allocates k*migrants_by_origin*positive differential per
origin stock. Wage is never read for a settlement, grievance is
absent-recorded, and every voluntary origin is capped by
min(backbone stock, cohort total). Founding keeps the 400 charter
preset by live-remaining shares. Canonical inflow is a filed zero
(settlement hunger sits at 1.0), return is dust, and settlements
stagnate at founding size until Step 3; magnitude is filed in
proof, never barred or tuned here. Hand-written hunger dicts
below are unit arithmetic only, labelled where they appear.
"""
import pytest

from world_sim.demographics import (
    COHORTS, L3_PROPENSITIES, DemographicsWorld, l3_cohort_vector)
from world_sim.expansion import (
    INITIAL_MIGRANTS, L3_MOBILITY_K, MIN_YOUNGEST_SETTLEMENT_POP,
    PERSONS_PER_UNIT, ExpansionWorld, Settlement)
from world_sim.neutral_gen import COUNTY_IRON_ID, COUNTY_IRON_NAME
from world_sim.services import TOWNS

TOL = 1e-6
K = L3_MOBILITY_K


def _settlement(sid="settlement_test_1", name="settlement_test_1",
                population=400.0, mbo=None, status="operating",
                housing=110.0):
    return Settlement(
        settlement_id=sid, name=name, county_id=COUNTY_IRON_ID,
        county_name=COUNTY_IRON_NAME, origins=tuple(TOWNS),
        dominant_origin=TOWNS[0], status=status,
        population=population, migrants_by_origin=mbo or {},
        housing_total=housing)


def _quiet(w, hunger=None):
    """Unit setup: equal wages/grievance, hand hunger dict."""
    w.cw.wage_blended_by_town = {t: 2.0 for t in TOWNS}
    w._grievance = lambda t: 0.5
    if hunger is None:
        if hasattr(w.cw, "food_hunger_share_prev"):
            del w.cw.food_hunger_share_prev
    else:
        w.cw.food_hunger_share_prev = hunger
    return w


def test_constants_frozen_and_flat_preset_off_only():
    assert K == 1.0 / 360.0
    assert INITIAL_MIGRANTS == 400.0
    assert MIN_YOUNGEST_SETTLEMENT_POP == 1000.0
    assert L3_PROPENSITIES == {"children": 1.0, "young_working": 2.0,
                               "prime_working": 1.5, "older_working": 0.5,
                               "elderly": 0.25}
    # Live steps: a settlement draws no daily rows at all.
    demo = DemographicsWorld(seed=20261024)
    for _ in range(30):
        demo.step()
    assert not [r for r in demo.exp.migration_flow if r["kind"] == "daily"]
    # _l3b_off brings the flat request back whole.
    off = DemographicsWorld(seed=20261024)
    off.exp._l3b_off = True
    for _ in range(30):
        off.step()
    daily = [r for r in off.exp.migration_flow if r["kind"] == "daily"]
    assert daily and all(r["requested"] == 4.0 for r in daily)
    assert not [r for r in off.exp.migration_flow
                if r["kind"] in ("voluntary_inflow", "voluntary_return")]
    assert all("origin_cap_persons" not in r
               for r in off.exp.migration_flow)


def test_eligibility_guard_pop0_closed_absent():
    # Unit arithmetic: the emptied settlement publishes hunger 0.0
    # (need 0), which without the guard is the maximal fake pull.
    w = ExpansionWorld(seed=20261024)
    ok = _settlement(sid="s_ok", name="s_ok", population=400.0)
    empty = _settlement(sid="s_empty", name="s_empty", population=0.0)
    closed = _settlement(sid="s_closed", name="s_closed", population=400.0,
                         status="closed")
    nokey = _settlement(sid="s_nokey", name="s_nokey", population=400.0)
    w.settlements.extend([ok, empty, closed, nokey])
    _quiet(w, {TOWNS[0]: 1.0, TOWNS[1]: 1.0, TOWNS[2]: 1.0,
               "s_ok": 0.2, "s_empty": 0.0, "s_closed": 0.0})
    req, rec = w._l3_channel_requests(w._l3_snapshot())
    dests = {r["destination_id"] for r in req}
    assert "s_ok" in dests
    assert not dests & {"s_empty", "s_closed", "s_nokey"}
    reasons = {e["settlement_id"]: e["reason"] for e in rec["l3b"]["excluded"]}
    assert reasons == {"s_empty": "population_zero",
                       "s_closed": "not_operating", "s_nokey": "absent"}
    assert rec["l3b"]["eligible_hunger"] == ["s_ok"]
    inflow = rec["l3b"]["hunger_inflow"]
    assert inflow["eligible_settlement_days"] == 1
    assert inflow["evaluated"] == 3 and inflow["positive"] == 3


def test_inflow_seam_inside_existing_outflow_no_vacant_cap():
    # Unit arithmetic on a snapshot, labelled: settlements share
    # the origin's hunger outflow, they never add to it.
    w = ExpansionWorld(seed=20261024)
    s = _settlement(population=400.0, housing=100.0)  # vacant 0
    w.settlements.append(s)
    _quiet(w, {TOWNS[0]: 0.9, TOWNS[1]: 0.5, TOWNS[2]: 0.5,
               s.name: 0.1})
    snap = w._l3_snapshot()
    req, _ = w._l3_channel_requests(snap)
    hunger = [r for r in req if r["channel"] == "hunger"
              and r["origin_id"] == TOWNS[0]]
    rem = snap[TOWNS[0]]["remaining"]
    assert sum(r["requested"] for r in hunger) == pytest.approx(K * rem * 0.8)
    by = {r["destination_id"]: r for r in hunger}
    assert by[s.settlement_id]["kind"] == "voluntary_inflow"
    assert by[s.settlement_id]["requested"] == pytest.approx(
        K * rem * 0.8 * 0.8 / 1.6)
    assert by[TOWNS[1]]["requested"] == pytest.approx(K * rem * 0.8 * 0.4 / 1.6)
    # Towns-only comparison: total outflow rises only through the
    # larger max differential, never through settlement count.
    w.settlements.append(_settlement(sid="s2", name="s2", population=400.0))
    w.cw.food_hunger_share_prev["s2"] = 0.1
    req2, _ = w._l3_channel_requests(w._l3_snapshot())
    hunger2 = [r for r in req2 if r["channel"] == "hunger"
               and r["origin_id"] == TOWNS[0]]
    assert sum(r["requested"] for r in hunger2) == pytest.approx(K * rem * 0.8)
    # No settlement vacant cap: allocation moves the full request
    # into a settlement with zero vacant units.
    w._l3_allocate(req, snap)
    row = [r for r in req if r["kind"] == "voluntary_inflow"
           and r["origin_id"] == TOWNS[0]][0]
    assert row["destination_cap_persons"] is None
    assert row["moved"] == pytest.approx(row["requested"])
    assert all(r["differential"] > 0 for r in req
               if r["kind"] == "voluntary_inflow")


def test_wage_never_settlement_grievance_absent_and_loud():
    w = ExpansionWorld(seed=20261024)
    s = _settlement()
    w.settlements.append(s)
    calls = []
    w._grievance = lambda t: calls.append(t) or 0.9
    # Settlement wage read would be huge if anyone asked.
    w.cw.wage_blended_by_town = {**{t: 2.0 for t in TOWNS}, s.name: 99.0,
                                 s.settlement_id: 99.0}
    w.cw.food_hunger_share_prev = {t: 1.0 for t in TOWNS} | {s.name: 1.0}
    req, rec = w._l3_channel_requests(w._l3_snapshot())
    assert not [r for r in req if r["destination_id"] == s.settlement_id]
    assert set(calls) <= set(TOWNS)  # _grievance never on a settlement
    ex = rec["l3b"]["settlement_exclusions"]
    assert ex["wage"] == {"count": 1,
                          "reason": "wage_not_offer_composition_artefact",
                          "evaluated": 0}
    assert ex["grievance"]["present"] is False
    assert ex["grievance"]["reason"] == "no_settlement_grievance_writer"
    assert ex["grievance"]["evaluated"] == 0
    assert ex["grievance"]["eligible_pair_days"] == 3
    # Grievance fallback naming an eligible town is loud.
    w.grievance_fallback_towns = [TOWNS[1]]
    with pytest.raises(ValueError):
        w._l3_channel_requests(w._l3_snapshot())


def test_earth_absent_records_look_counters():
    w = ExpansionWorld(seed=20261024)
    w.settlements.append(_settlement())
    _quiet(w, None)
    req, rec = w._l3_channel_requests(w._l3_snapshot())
    assert not [r for r in req
                if r["kind"] in ("voluntary_inflow", "voluntary_return")]
    for key in ("hunger_inflow", "voluntary_return"):
        r = rec["l3b"][key]
        assert r["present"] is False and r["reason"] == "no_food_layer"
        assert r["evaluated"] == 0 and r["eligible_settlement_days"] == 1
        assert r["eligible_pair_days"] == 3
    assert rec["channels"]["hunger"]["present"] is False


def test_cohort_cap_crash_shape_two_kinds_exact():
    # The 720d crash shape: cohort stock ~3.5 under requests
    # across two kinds. The shared cap lands the sum on the cohort
    # total exact, pro-rata, and no cohort row can raise.
    w = ExpansionWorld(seed=20261024)
    snap = w._l3_snapshot()
    snap[TOWNS[0]]["cohort_total"] = 3.5
    snap[TOWNS[0]]["cohort_provider_present"] = True

    def req(d, amt, kind, dest_kind="town"):
        return {"origin_id": TOWNS[0], "destination_id": d,
                "dest_kind": dest_kind, "kind": kind, "channel": "hunger",
                "requested": amt, "differential": 0.5, "signal_origin": 1.0,
                "signal_destination": 0.5, "max_differential": 0.5,
                "differential_sum": 0.5}
    rs = w._l3_allocate(
        [req(TOWNS[1], 4.0, "inter_town"),
         req("s1", 3.0, "voluntary_inflow", "settlement")], snap)
    assert sum(r["moved"] for r in rs) == pytest.approx(3.5)
    assert [r["moved"] for r in rs] == pytest.approx([2.0, 1.5])
    assert all(r["cap_reason"] == "cohort_stock" for r in rs)
    assert all(r["origin_cap_persons"] == 3.5
               and r["origin_cap_kind"] == "cohort_stock" for r in rs)
    counts = {c: 0.7 for c in COHORTS}
    for r in rs:  # rows apply in order, stock never exceeded
        v = l3_cohort_vector(counts, r["moved"])
        counts = {c: counts[c] - v[c] for c in COHORTS}
    assert sum(counts.values()) == pytest.approx(0.0, abs=TOL)
    # Settlement origin: min(population, cohort), same identity.
    s = _settlement(population=400.0)
    w.settlements.append(s)
    snap = w._l3_snapshot()
    snap[s.settlement_id]["cohort_total"] = 10.0
    r = {"origin_id": s.settlement_id, "destination_id": TOWNS[0],
         "dest_kind": "town", "kind": "voluntary_return",
         "channel": "hunger", "requested": 40.0, "differential": 0.5,
         "signal_origin": 1.0, "signal_destination": 0.5,
         "max_differential": 0.5, "differential_sum": 0.5}
    w._l3_allocate([r], snap)
    assert r["moved"] == pytest.approx(10.0)
    assert r["origin_cap_kind"] == "cohort_stock"
    snap[s.settlement_id]["cohort_total"] = 999.0
    r2 = dict(r, requested=800.0)
    w._l3_allocate([r2], snap)
    assert r2["origin_cap_kind"] == "population"
    assert r2["origin_cap_persons"] == 400.0


def test_cohort_provider_timing_and_standalone_absent():
    demo = DemographicsWorld(seed=20261024)
    for _ in range(5):
        demo.step()
    before = {t: sum(demo.cohorts[t].counts.values()) for t in TOWNS}
    demo.step()
    rec = demo.exp.l3_day_records[-1]
    assert rec["l3b"]["cohort_provider_present"] is True
    for t in TOWNS:  # snapshot read d-1 cohorts exact, no lag fudge
        assert rec["snapshot"][t]["cohort_total"] == pytest.approx(before[t])
    w = ExpansionWorld(seed=20261024)  # standalone: absent, recorded
    snap = w._l3_snapshot()
    assert snap[TOWNS[0]]["cohort_total"] is None
    assert snap[TOWNS[0]]["cohort_provider_present"] is False


def _return_world():
    demo = DemographicsWorld(seed=20261024)
    exp = demo.exp
    s = _settlement(population=0.0)
    exp.settlements.append(s)
    exp._move_migrants(s, {TOWNS[0]: 300.0, TOWNS[1]: 100.0,
                           TOWNS[2]: 100.0}, kind="initial")
    demo._l3_apply_flow_rows()
    return demo, exp, s


def test_return_per_origin_stock_vacant_shared_and_reconciles():
    demo, exp, s = _return_world()
    # Unit hunger: settlement 1.0, t0 still 1.0, t1 .8, t2 .5.
    _quiet(exp, {TOWNS[0]: 1.0, TOWNS[1]: 0.8, TOWNS[2]: 0.5, s.name: 1.0})
    demo._l3b_publish_cohort_totals()
    plan = exp._l3_plan_day()
    exp._l3_apply_inter_town(plan)
    exp._l3b_apply_settlement_flows(plan)
    rows = [r for r in exp.migration_flow if r["kind"] == "voluntary_return"]
    by = {r["destination_id"]: r for r in rows}
    # Nobody returns to hunger-1.0 t0 just because t2 looks better.
    assert set(by) == {TOWNS[1], TOWNS[2]}
    assert by[TOWNS[1]]["requested"] == pytest.approx(K * 100.0 * 0.2)
    assert by[TOWNS[2]]["requested"] == pytest.approx(K * 100.0 * 0.5)
    # Per-origin form diverges from best-town and pro-rata-pop forms.
    assert by[TOWNS[1]]["requested"] != pytest.approx(K * 500.0 * 0.5 * 0.2 / 0.7)
    assert all(r["moved"] <= r["mbo_stock_snapshot"] for r in rows)
    moved = sum(r["moved"] for r in rows)
    assert s.population == pytest.approx(500.0 - moved)
    assert s.population == pytest.approx(sum(s.migrants_by_origin.values()))
    assert by[TOWNS[2]]["vacant_units_occupied"] == pytest.approx(
        by[TOWNS[2]]["moved"] / PERSONS_PER_UNIT)
    assert s.housing_total == 110.0  # housing does not shrink
    demo._l3_apply_flow_rows()
    assert demo.migration_flow_reconciliation()["residual"] <= TOL
    assert exp.l3_validate_flow()["residual"] <= TOL
    for r in rows:
        assert sum(r["cohort_moved"].values()) == pytest.approx(r["moved"])
    total = sum(exp.remaining_population(t) for t in TOWNS) + s.population
    assert total == pytest.approx(27000.0, abs=TOL)


def test_return_vacant_cap_pro_rata_with_inter_town():
    demo, exp, s = _return_world()
    _quiet(exp, {TOWNS[0]: 1.0, TOWNS[1]: 1.0, TOWNS[2]: 0.0, s.name: 1.0})
    demo._l3b_publish_cohort_totals()
    snap = exp._l3_snapshot()
    req, _ = exp._l3_channel_requests(snap)
    dest = [r for r in req if r["destination_id"] == TOWNS[2]]
    assert {r["kind"] for r in dest} == {"inter_town", "voluntary_return"}
    snap[TOWNS[2]]["vacant"] = 0.25  # one person of room, shared
    exp._l3_allocate(req, snap)
    assert sum(r["moved"] for r in dest) == pytest.approx(1.0)
    assert all("vacant" in r["cap_reason"] for r in dest)
    shares = [r["moved"] / r["requested"] for r in dest]
    assert shares[0] == pytest.approx(shares[1])


def test_return_off_separable():
    demo, exp, s = _return_world()
    _quiet(exp, {TOWNS[0]: 1.0, TOWNS[1]: 0.8, TOWNS[2]: 0.5, s.name: 1.0})
    exp._l3b_return_off = True
    demo._l3b_publish_cohort_totals()
    req, rec = exp._l3_channel_requests(exp._l3_snapshot())
    assert not [r for r in req if r["kind"] == "voluntary_return"]
    assert rec["l3b"]["voluntary_return"]["positive"] == 2  # still looked
    assert rec["l3b"]["return_off"] is True


def test_close_day_return_then_forced_no_negativity():
    demo, exp, s = _return_world()
    _quiet(exp, {TOWNS[0]: 0.5, TOWNS[1]: 0.5, TOWNS[2]: 0.5, s.name: 1.0})
    demo._l3b_publish_cohort_totals()
    plan = exp._l3_plan_day()
    exp._l3_apply_inter_town(plan)
    exp._l3b_apply_settlement_flows(plan)
    assert [r for r in exp.migration_flow if r["kind"] == "voluntary_return"]
    # Forced close later the same day, outside the cohort cap, on
    # exactly the stock return left behind.
    left = s.population
    exp._close_settlement(s, "treasury distress")
    forced = [r for r in exp.migration_flow if r["kind"] == "return"]
    assert sum(r["moved"] for r in forced) == pytest.approx(left)
    demo._l3_apply_flow_rows()
    tc = demo.settlement_cohorts[s.name]
    assert all(v >= -TOL for v in tc.counts.values())
    assert tc.total == pytest.approx(0.0, abs=TOL)
    assert demo.migration_flow_reconciliation()["residual"] <= TOL
    assert sum(exp.remaining_population(t) for t in TOWNS) == pytest.approx(
        27000.0, abs=TOL)


def test_founding_live_remaining_shares_and_excess():
    w = ExpansionWorld(seed=20261024)
    cand = _settlement(sid="s_cand", name="s_cand", population=0.0,
                       status="building", housing=0.0)
    cand.days_in_stage = 99
    w._candidate = cand
    w.migrants_by_origin[TOWNS[0]] = 6000.0  # t0 half emptied
    _quiet(w, None)
    plan = w._l3_plan_day()
    initial = [r for r in plan["requests"].values() if r["kind"] == "initial"]
    by = {r["origin_id"]: r for r in initial}
    rem = {TOWNS[0]: 6000.0, TOWNS[1]: 9000.0, TOWNS[2]: 6000.0}
    for t in TOWNS:
        assert by[t]["requested"] == pytest.approx(400.0 * rem[t] / 21000.0)
        assert by[t]["initial_planned_persons"] == 400.0
        assert by[t]["founding_share_basis"] == "live_remaining"
        assert by[t]["crowding_excess_persons"] == pytest.approx(
            rem[t] - PERSONS_PER_UNIT
            * plan["snapshot"][t]["occupied_pop"])
    assert sum(r["requested"] for r in initial) == pytest.approx(400.0)
    # Pinned shares would bill t0 for 177.78 it no longer has.
    assert by[TOWNS[0]]["requested"] < 400.0 * 12000.0 / 27000.0 - 50.0
    assert not [r for r in plan["requests"].values() if r["kind"] == "daily"]
    w._l3b_off = True
    pinned = w._initial_migrants(cand)
    assert pinned[TOWNS[0]] == pytest.approx(177.78, abs=0.01)


def test_opening_day_key_absent_recorded():
    demo = DemographicsWorld(seed=20261024)
    for _ in range(40):
        demo.step()
        if demo.exp.settlements:
            break
    assert demo.exp.settlements
    formed = demo.exp.settlements[0].formed_day
    rec = [r for r in demo.exp.l3_day_records if r["day"] == formed][0]
    assert rec["l3b"]["candidate"]["eligible"] is False
    assert rec["l3b"]["candidate"]["hunger_key_present"] is False
    assert rec["l3b"]["candidate"]["reason"] == "absent"


def test_real_path_return_through_live_food_chain():
    """Settlement founded through the live lifecycle, then one
    town fed through the live chain (stock setup, chain computes
    unmet need and publishes hunger). Return must fire only to
    origins with a positive differential, amounts longhand from
    the row's own stock/differential/caps."""
    from world_sim.f5_world import F5World
    from world_sim.household_cash import HouseholdCashWorld
    f5 = F5World(seed=20261025)
    w = HouseholdCashWorld(base=f5)
    seen, stack, demo = set(), [f5], None
    while stack:
        o = stack.pop()
        if o is None or id(o) in seen or isinstance(
                o, (str, int, float, bool, dict, list, tuple, set)):
            continue
        seen.add(id(o))
        if type(o).__name__ == "DemographicsWorld":
            demo = o
            break
        for a in ("base", "exp", "demo", "fertility", "spine", "food",
                  "market", "housing", "cw"):
            x = getattr(o, a, None)
            if x is not None:
                stack.append(x)
    exp = demo.exp
    for _ in range(30):
        w.step()
        if exp.settlements and exp.settlements[0].status == "operating":
            break
    assert exp.settlements, "settlement never founded"
    s = exp.settlements[0]
    w.step()
    fed = TOWNS[2]
    st = f5.food.town_state[fed]
    st.food_stock += 200000.0  # supply lever; live chain does the rest
    w.step()  # chain publishes hunger for the fed town
    hd = exp.cw.food_hunger_share_prev
    assert hd[s.name] > hd[fed], (hd[s.name], hd[fed])
    n = len(exp.migration_flow)
    w.step()  # expansion reads yesterday's published hunger
    rows = [r for r in exp.migration_flow[n:]
            if r["kind"] == "voluntary_return"]
    assert rows
    assert all(r["differential"] > 0 for r in rows)
    assert {r["destination_id"] for r in rows} <= {
        t for t in TOWNS if hd[s.name] - hd[t] > 0}
    for r in rows:
        # Births-refill: the basis is allocated live stock, and
        # the row carries the ledger beside it.
        assert r["requested"] == pytest.approx(
            K * r["live_basis_snapshot"] * r["differential"], rel=1e-9)
        assert "mbo_stock_snapshot" in r
        assert r["moved"] == pytest.approx(
            r["requested"] * r["origin_cap_factor"]
            * r["destination_cap_factor"], rel=1e-9)
        assert sum(r["cohort_moved"].values()) == pytest.approx(
            r["moved"], abs=TOL)
    assert not [r for r in exp.migration_flow if r["kind"] == "daily"]

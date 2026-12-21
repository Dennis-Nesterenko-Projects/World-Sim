"""Step 2 L3a settling: inter-town migration in both named worlds.

Register 6145-6149, 6168-6170. Wage and grievance run in
earth_chain and F5+HouseholdCash; hunger runs only where the food
layer exists (F5), and earth records an explicit absent state,
never 0.0. All voluntary movers are age-selected with the origin
vector on arrivals, rental fuel is fixed, and settlement close
returns people in full. The settlement flat inflow is still a
preset and still most of the movers. Families do not move,
voluntary return and settlement distress do not exist here, and
magnitude is filed in proof, never barred or tuned here.

Unit/fixture tests; 360-day dual-world evidence is the proof and
gate probe. Parent anchors below are the binding re-E0 at
d33d6c6b, recorded so a reader can see what _l3_off owes.
"""
import pytest

from world_sim.demographics import (
    COHORTS, DemographicsWorld, l3_cohort_vector)
from world_sim.expansion import (
    L3_MOBILITY_K, PERSONS_PER_UNIT, ExpansionWorld, Settlement)
from world_sim.neutral_gen import COUNTY_IRON_ID, COUNTY_IRON_NAME
from world_sim.services import TOWNS

TOL = 1e-6
OFF_ANCHORS = {
    "earth": {20261024: (27086.405722173426, "a3a1f82e880f463448f68cb4f9382f94"),
              20261025: (27086.405722173426, "2c12891f6dc2bc0531d9afa4a7fd42ce")},
    "f5": {20261024: (27004.9002741727, "baa81e4d54f33ab7c437f42f46c8dc30"),
           20261025: (27006.671666458737, "ec54b7a99b9a8a2438de811e17cecedd")},
}


def _settlement(sid="test_0001", name="settlement_test", population=0.0,
                mbo=None):
    return Settlement(
        settlement_id=sid, name=name, county_id=COUNTY_IRON_ID,
        county_name=COUNTY_IRON_NAME, origins=tuple(TOWNS),
        dominant_origin=TOWNS[0], status="operating",
        population=population, migrants_by_origin=mbo or {})


def _wages(w, values):
    w.cw.wage_blended_by_town = dict(zip(TOWNS, values))


def test_channel_arithmetic_max_split_and_no_threshold():
    # Unit arithmetic on published inputs, labelled as such.
    w = ExpansionWorld(seed=20261024)
    _wages(w, [2.0, 2.2, 2.4])  # diffs t0->t1 .1, t0->t2 .2
    w._grievance = lambda t: 0.5
    snap = w._l3_snapshot()
    req, rec = w._l3_channel_requests(snap)
    wage = [r for r in req if r["channel"] == "wage"
            and r["origin_id"] == TOWNS[0]]
    assert len(wage) == 2
    total = L3_MOBILITY_K * 12000.0 * 0.2
    assert sum(r["requested"] for r in wage) == pytest.approx(total)
    by_dest = {r["destination_id"]: r for r in wage}
    assert by_dest[TOWNS[2]]["requested"] == pytest.approx(total * 2 / 3)
    assert by_dest[TOWNS[1]]["requested"] == pytest.approx(total / 3)
    assert all(r["differential"] > 0 for r in req)
    assert rec["channels"]["wage"]["positive"] == 3
    assert rec["channels"]["crowding"]["driver"] is False
    assert not [r for r in req if r["channel"] == "crowding"]
    # Dust differential still flows: no deadband.
    _wages(w, [2.0, 2.000002, 2.0])
    req, _ = w._l3_channel_requests(w._l3_snapshot())
    assert any(0 < r["requested"] < 0.001 for r in req
               if r["channel"] == "wage")
    # Reversing the live wage inputs reverses direction.
    _wages(w, [2.4, 2.2, 2.0])
    req, _ = w._l3_channel_requests(w._l3_snapshot())
    origins = {r["origin_id"] for r in req if r["channel"] == "wage"}
    assert TOWNS[0] not in origins and TOWNS[2] in origins
    # Doubling a differential raises flow before caps.
    _wages(w, [2.0, 2.2, 2.0])
    a = sum(r["requested"] for r in w._l3_channel_requests(
        w._l3_snapshot())[0] if r["channel"] == "wage")
    _wages(w, [2.0, 2.4, 2.0])
    b = sum(r["requested"] for r in w._l3_channel_requests(
        w._l3_snapshot())[0] if r["channel"] == "wage")
    assert b > a


def test_hunger_absent_never_zero_and_settlement_keys_excluded():
    w = ExpansionWorld(seed=20261024)
    if hasattr(w.cw, "food_hunger_share_prev"):
        del w.cw.food_hunger_share_prev
    _, rec = w._l3_channel_requests(w._l3_snapshot())
    h = rec["channels"]["hunger"]
    assert h["present"] is False and h["evaluated"] == 0
    assert h["eligible_pair_days"] == 6 and h["reason"] == "no_food_layer"
    # Empty dict is unpublished, the same absent state.
    w.cw.food_hunger_share_prev = {}
    _, rec = w._l3_channel_requests(w._l3_snapshot())
    assert rec["channels"]["hunger"]["present"] is False
    # Present dict: settlement keys at 1.0 are excluded by the
    # pinned-town predicate, never iterated as places.
    w.cw.food_hunger_share_prev = {TOWNS[0]: 1.0, TOWNS[1]: 0.5,
                                   TOWNS[2]: 0.5, "settlement_x": 1.0}
    req, rec = w._l3_channel_requests(w._l3_snapshot())
    assert rec["hunger_excluded_settlement_keys"] == 1
    places = {r["origin_id"] for r in req} | {r["destination_id"] for r in req}
    assert "settlement_x" not in places
    assert any(r["channel"] == "hunger" and r["origin_id"] == TOWNS[0]
               for r in req)
    # Missing an eligible town is a wiring defect, loud.
    w.cw.food_hunger_share_prev = {TOWNS[0]: 1.0}
    with pytest.raises(ValueError):
        w._l3_channel_requests(w._l3_snapshot())


def test_within_country_predicate():
    w = ExpansionWorld(seed=20261024)
    _wages(w, [2.0, 3.0, 4.0])
    w._l3_country = lambda t: "a" if t == TOWNS[0] else "b"
    req, rec = w._l3_channel_requests(w._l3_snapshot())
    assert rec["channels"]["wage"]["eligible_pair_days"] == 2
    assert all(TOWNS[0] not in (r["origin_id"], r["destination_id"])
               for r in req)


def test_shared_caps_pro_rata_vacant_and_remaining():
    w = ExpansionWorld(seed=20261024)
    snap = w._l3_snapshot()
    def req(o, d, amt, kind="inter_town", dest_kind="town"):
        return {"origin_id": o, "destination_id": d, "dest_kind": dest_kind,
                "kind": kind, "channel": "wage", "requested": amt,
                "differential": 0.1, "signal_origin": 1.0,
                "signal_destination": 1.1, "max_differential": 0.1,
                "differential_sum": 0.1}
    # Vacant cap: destination room shared in proportion.
    snap[TOWNS[2]]["vacant"] = 25.0  # 100 persons
    rs = w._l3_allocate([req(TOWNS[0], TOWNS[2], 300.0),
                         req(TOWNS[1], TOWNS[2], 100.0)], snap)
    assert [r["moved"] for r in rs] == pytest.approx([75.0, 25.0])
    assert all(r["cap_reason"] == "vacant" for r in rs)
    # Remaining cap shared across channels and settlement flow;
    # rental binds nothing even at zero.
    snap = w._l3_snapshot()
    snap[TOWNS[0]]["remaining"] = 100.0
    snap[TOWNS[0]]["rental_pop"] = 0.0
    rs = w._l3_allocate([req(TOWNS[0], TOWNS[1], 150.0),
                         req(TOWNS[0], "s1", 50.0, "daily", "settlement")],
                        snap)
    assert [r["moved"] for r in rs] == pytest.approx([75.0, 25.0])
    assert all(r["cap_reason"] == "remaining" for r in rs)


def test_housing_actual_occupancy_pro_rata_family_untouched():
    w = ExpansionWorld(seed=20261024)
    s = _settlement(); w.settlements.append(s)
    st = w.housing.stocks[TOWNS[0]]
    fam = (st.rental_family, st.owner_family)
    occupied = st.rental_pop + st.owner_pop
    rental0, total0, vacant0 = st.rental_pop, st.total, st.vacant
    moved = w._move_migrants(s, {TOWNS[0]: 1200.0}, kind="daily")
    assert moved == 1200.0  # rental (450 units) does not bind
    row = w.migration_flow[-1]
    units = occupied * 1200.0 / 12000.0
    assert row["rental_units_freed"] + row["owner_units_freed"] == \
        pytest.approx(units)
    assert row["rental_units_freed"] == pytest.approx(
        units * rental0 / occupied)
    assert row["owner_units_freed"] > 0
    assert (st.rental_family, st.owner_family) == fam
    assert st.total == total0 and st.vacant == pytest.approx(vacant0 + units)
    assert st.check() is None
    assert row["cap_reason"] == "none" and row["channel"] is None
    # Emptying a town frees exactly its pop stock, no more.
    w2 = ExpansionWorld(seed=20261024)
    s2 = _settlement(); w2.settlements.append(s2)
    st2 = w2.housing.stocks[TOWNS[0]]
    occ2 = st2.rental_pop + st2.owner_pop
    w2._move_migrants(s2, {TOWNS[0]: 12000.0}, kind="daily")
    assert st2.rental_pop + st2.owner_pop == pytest.approx(0.0, abs=TOL)
    assert w2.migration_flow[-1]["rental_units_freed"] + \
        w2.migration_flow[-1]["owner_units_freed"] == pytest.approx(occ2)


def test_cohort_vector_selective_caps_and_loud():
    counts = {"children": 2200.0, "young_working": 2400.0,
              "prime_working": 2600.0, "older_working": 1400.0,
              "elderly": 1400.0}
    v = l3_cohort_vector(counts, 100.0)
    assert sum(v.values()) == pytest.approx(100.0)
    origin_young = (counts["young_working"] + counts["prime_working"]) / 10000
    assert (v["young_working"] + v["prime_working"]) / 100 > origin_young
    assert v["elderly"] / 100 < counts["elderly"] / 10000
    flat = l3_cohort_vector(counts, 100.0, selective=False)
    assert flat["elderly"] == pytest.approx(14.0)
    # Binding per-cohort cap with reallocation, total exact.
    small = dict(counts, young_working=10.0)
    v = l3_cohort_vector(small, 4000.0)
    assert v["young_working"] == pytest.approx(10.0)
    assert sum(v.values()) == pytest.approx(4000.0)
    assert all(v[c] <= small[c] + TOL for c in COHORTS)
    with pytest.raises(ValueError):
        l3_cohort_vector(counts, 10001.0)
    # Forced actual mix can carry backbone above cohort stock.
    v = l3_cohort_vector(counts, 10010.0, selective=False, cap_at_stock=False)
    assert sum(v.values()) == pytest.approx(10010.0)


def test_rows_apply_once_exact_vector_and_legacy_watermark():
    demo = DemographicsWorld(seed=20261024)
    exp = demo.exp
    s = _settlement(); exp.settlements.append(s)
    before = {c: demo.cohorts[TOWNS[0]].counts[c] for c in COHORTS}
    exp._move_migrants(s, {TOWNS[0]: 400.0}, kind="initial")
    applied = demo._l3_apply_flow_rows()
    assert len(applied) == 1
    row = applied[0]
    assert sum(row["cohort_moved"].values()) == pytest.approx(400.0)
    tc = demo.settlement_cohorts[s.name]
    for c in COHORTS:  # arrivals == departures, exact per row
        assert tc.counts[c] == pytest.approx(row["cohort_moved"][c])
        assert demo.cohorts[TOWNS[0]].counts[c] == pytest.approx(
            before[c] - row["cohort_moved"][c])
    assert demo._l3_apply_flow_rows() == []  # watermark holds
    # Legacy load: no watermark attribute pins to existing rows
    # in step(), so old rows are never re-applied.
    demo2 = DemographicsWorld(seed=20261024)
    exp2 = demo2.exp; s2 = _settlement(); exp2.settlements.append(s2)
    exp2._move_migrants(s2, {TOWNS[0]: 40.0}, kind="initial")
    demo2._l3_apply_flow_rows()
    del demo2._l3_watermark
    total = demo2.settlement_cohorts[s2.name].total
    demo2.step()
    assert demo2._l3_watermark == len(exp2.migration_flow)
    assert demo2.settlement_cohorts[s2.name].total > total  # new rows only


def test_close_returns_full_stock_when_clamp_would_bite():
    demo = DemographicsWorld(seed=20261024)
    exp = demo.exp
    s = _settlement(); exp.settlements.append(s)
    exp._move_migrants(s, {TOWNS[0]: 300.0, TOWNS[1]: 100.0}, kind="initial")
    # t0 receives more inter-town migrants than it sent out, so
    # its net mbo (300-500) sits below the 300 the settlement owes.
    plan_snap = exp._l3_snapshot()
    r = {"origin_id": TOWNS[1], "destination_id": TOWNS[0],
         "dest_kind": "town", "kind": "inter_town", "channel": "wage",
         "requested": 500.0, "moved": 500.0, "differential": 0.1,
         "signal_origin": 1.0, "signal_destination": 1.1,
         "max_differential": 0.1, "differential_sum": 0.1,
         "destination_cap_persons": 99999.0, "origin_request_total": 500.0,
         "destination_request_total": 500.0, "origin_cap_factor": 1.0,
         "destination_cap_factor": 1.0, "cap_reason": "none"}
    exp._l3_apply_inter_town({"snapshot": plan_snap,
                              "requests": {("x",): r}})
    assert exp.migrants_by_origin[TOWNS[0]] == pytest.approx(-200.0)
    demo._l3_apply_flow_rows()
    # No vacant room at close: people still return, units filed.
    st = exp.housing.stocks[TOWNS[0]]
    st.rental_pop += st.vacant; st.vacant = 0.0
    exp._close_settlement(s, "treasury distress")
    rows = [x for x in exp.migration_flow if x["kind"] == "return"]
    assert sum(x["moved"] for x in rows) == pytest.approx(400.0)
    t0 = [x for x in rows if x["destination_id"] == TOWNS[0]][0]
    assert t0["moved"] == 300.0
    assert t0["vacant_units_occupied"] + t0["unhoused_units"] == \
        pytest.approx(300.0 / PERSONS_PER_UNIT)
    assert t0["unhoused_units"] > 0 and st.vacant >= 0
    total = sum(exp.remaining_population(t) for t in TOWNS) + s.population
    assert total == pytest.approx(27000.0, abs=TOL)
    assert exp.l3_validate_flow()["residual"] <= TOL
    demo._l3_apply_flow_rows()
    assert demo.migration_flow_reconciliation()["residual"] <= TOL
    # Stock above the ledger is settlement-born people since
    # births-refill, not drift: the rows move all 100, allocated
    # by the positive shares. What's still loud is people with
    # no shares and no founding rows at all.
    s2 = _settlement(sid="s2", name="Drift", population=100.0,
                     mbo={TOWNS[0]: 90.0})
    exp.settlements.append(s2)
    exp._close_settlement(s2, "treasury distress")
    s2rows = [x for x in exp.migration_flow
              if x["kind"] == "return" and x["origin_id"] == "s2"]
    assert sum(x["moved"] for x in s2rows) == pytest.approx(100.0)
    s3 = _settlement(sid="s3", name="Orphan", population=100.0)
    exp.settlements.append(s3)
    with pytest.raises(ValueError):
        exp._close_settlement(s3, "treasury distress")


def test_merge_moves_record_whole_town_books_untouched():
    demo = DemographicsWorld(seed=20261024); exp = demo.exp
    a = _settlement(sid="a", name="A Town"); b = _settlement(sid="b", name="B Town")
    exp.settlements.extend([a, b])
    exp._move_migrants(a, {TOWNS[0]: 120.0}, kind="initial")
    exp._move_migrants(b, {TOWNS[1]: 500.0}, kind="initial")
    demo._l3_apply_flow_rows()
    mbo = dict(exp.migrants_by_origin)
    exp._merge_settlement(a, b)
    assert exp.migrants_by_origin == mbo
    assert b.population == 620.0 and b.migrants_by_origin[TOWNS[0]] == 120.0
    demo._l3_apply_flow_rows()
    assert demo.settlement_cohorts[b.name].total == pytest.approx(620.0)
    assert exp.l3_validate_flow()["residual"] <= TOL


def test_off_restores_rental_fuel_clamp_and_l2_keys():
    w = ExpansionWorld(seed=20261024); w._l3_off = True
    s = _settlement(); w.settlements.append(s)
    w.housing.stocks[TOWNS[0]].rental_pop = 0.0
    assert w._move_migrants(s, {TOWNS[0]: 4.0}, kind="daily") == 0.0
    row = w.migration_flow[-1]
    assert row["cap_reason"] == "rental" and "row_id" not in row
    assert "channel" not in row
    assert w._available_rental_migrants() == pytest.approx(
        sum(w.housing.stocks[t].rental_pop for t in TOWNS) * PERSONS_PER_UNIT)
    # Replenishment live only under off.
    w2 = ExpansionWorld(seed=20261024)
    st = w2.housing.stocks[TOWNS[0]]; st.rental_pop -= 100.0; st.vacant += 100.0
    w2._replenish_step(); assert w2.replenished_units_total == 0.0
    w2._l3_off = True; w2._replenish_step()
    assert w2.replenished_units_total > 0


def test_step_channels_delta_check_and_controls():
    for config in ("on", "seloff", "caponly", "off"):
        demo = DemographicsWorld(seed=20261024)
        if config == "off": demo.exp._l3_off = True
        if config == "seloff": demo.exp._l3_selectivity_off = True
        if config == "caponly": demo.exp._l3_cap_only = True
        for _ in range(30):
            demo.step()
        rows = demo.exp.migration_flow
        inter = [r for r in rows if r["kind"] == "inter_town"]
        if config in ("off", "caponly"):
            assert inter == []
        else:
            assert inter and all(r["differential"] > 0 for r in inter)
            assert max(c["max_abs"] for c in demo.l3_delta_checks) <= TOL
            assert demo.exp.l3_validate_flow()["residual"] <= TOL
            assert demo.migration_flow_residual <= TOL
            for r in rows:
                assert sum(r["cohort_moved"].values()) == pytest.approx(
                    r["moved"], abs=TOL)
        total = sum(demo.exp.remaining_population(t) for t in TOWNS) + \
            sum(s.population for s in demo.exp.settlements)
        # Live stock is 27,000 plus the snapshot's natural change;
        # the legacy off config keeps 27,000 exactly.
        snap = demo.exp._births_live_snapshot()
        expected = 27000.0 + (snap["global_natural"] if snap else 0.0)
        assert total == pytest.approx(expected, abs=1e-6)


def test_selectivity_off_towns_stay_identical_short():
    demo = DemographicsWorld(seed=20261024)
    demo.exp._l3_selectivity_off = True
    for _ in range(30):
        demo.step()
    shares = [[demo.cohorts[t].counts[c] / demo.cohorts[t].total
               for c in COHORTS] for t in TOWNS]
    for i in range(len(COHORTS)):
        assert max(s[i] for s in shares) - min(s[i] for s in shares) < 1e-9


def test_real_path_hunger_fixture():
    """E3: hunger comes through the live food chain, not a dict.

    One town's food and grain stock are zeroed as scenario setup
    while seed stock still covers the others; the live chain
    computes unmet need and publishes hunger_prev, then the next
    full step must move hunger migrants out of the hungry town.
    This proves wiring, caps and the cohort vector under a real
    differential — not that hunger migration is sized right."""
    from world_sim.food_chain import FoodChainWorld
    w = FoodChainWorld(seed=20261024)
    seen, stack, exp = set(), [w], None
    while stack:
        o = stack.pop()
        if o is None or id(o) in seen:
            continue
        seen.add(id(o))
        if type(o).__name__ == "ExpansionWorld":
            exp = o; break
        for a in ("base", "exp", "demo", "fertility", "spine", "food"):
            x = getattr(o, a, None)
            if x is not None and not isinstance(x, (str, int, float, dict, list)):
                stack.append(x)
    assert exp is not None
    for _ in range(3):
        w.step()
    hungry = TOWNS[0]
    st = w.town_state[hungry]
    st.food_stock = 0.0; st.grain_stock = 0.0
    w.step()  # live chain publishes hunger for the drained town
    hd = w.cw.food_hunger_share_prev
    assert hd[hungry] > max(hd[t] for t in TOWNS[1:])
    n = len(exp.migration_flow)
    w.step()  # expansion reads yesterday's published hunger
    rows = [r for r in exp.migration_flow[n:]
            if r.get("channel") == "hunger" and r["moved"] > 0]
    assert rows and all(r["origin_id"] == hungry for r in rows)
    assert all(r["differential"] > 0 for r in rows)
    assert all(sum(r["cohort_moved"].values()) == pytest.approx(r["moved"], abs=TOL)
               for r in rows)

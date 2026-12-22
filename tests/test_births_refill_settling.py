"""Births-refill settling: live backbone stock, leak dead.

Register 6193-6197. The founding fact is that the cap never bound
(0 of 8,053 origin-days) while closure deleted +4.647 (F5) /
+15.363 (earth, per seed) people and the identity held to 1e-11,
so these tests bar identities and existence, never magnitudes.
Trajectory tests step a real DemographicsWorld; scenario tests
construct natural change by hand and say so, because E0 showed
the share edges never occur live (2,946 settlement-days, no
negative share). No threshold moves here, and a hand natural
term is unit arithmetic, not a claim about fertility.

Backbone readers now read living stock through yesterday, and
closure and merge move actual people. Readers of pinned
TOWN_POPULATION still read the day-1 base, so population isn't
live everywhere, and nothing here claims it is.
"""
import pytest

from world_sim.construction import ConstructionWorld
from world_sim.demographics import DemographicsWorld
from world_sim.emergent_generation import NEEDS
from world_sim.expansion import (
    L3_MOBILITY_K, ExpansionWorld, Settlement)
from world_sim.fixture_conservation import (
    CHECK_TOTAL_TOLERANCE, check_population_identity)
from world_sim.neutral_gen import COUNTY_IRON_ID, COUNTY_IRON_NAME
from world_sim.population_refresh import refresh_town_populations
from world_sim.services import TOWNS

TOL = 1e-6
K = L3_MOBILITY_K


def _settlement(sid="settlement_test_1", name=None, population=0.0,
                mbo=None, status="operating", housing=110.0):
    return Settlement(
        settlement_id=sid, name=name or sid, county_id=COUNTY_IRON_ID,
        county_name=COUNTY_IRON_NAME, origins=tuple(TOWNS),
        dominant_origin=TOWNS[0], status=status,
        population=population, migrants_by_origin=mbo or {},
        housing_total=housing)


def _world(migrants=None, sid="settlement_test_1"):
    """Demo plus one settlement filled through real flow rows."""
    demo = DemographicsWorld(seed=20261024)
    s = _settlement(sid=sid)
    demo.exp.settlements.append(s)
    demo.exp._move_migrants(
        s, migrants or {TOWNS[0]: 300.0, TOWNS[1]: 100.0},
        kind="initial")
    demo._l3_apply_flow_rows()
    return demo, demo.exp, s


def _natural(tc, amount):
    """Hand natural change, labelled: counters and counts together."""
    if amount >= 0:
        tc.births_total += amount
        tc.counts["children"] += amount
    else:
        tc.deaths_total += -amount
        tc.ageing_deaths_total = (
            getattr(tc, "ageing_deaths_total", 0.0) - amount)
        tc.counts["elderly"] += amount


def _publish(demo, day=1):
    demo.day = day
    demo.exp.day = day
    demo._l3b_publish_cohort_totals()
    demo._births_publish_natural()


def _rows(exp, kind, sid=None):
    return [r for r in exp.migration_flow if r["kind"] == kind
            and (sid is None or sid in (r["origin_id"],
                                        r["destination_id"]))]


# ---------------------------------------------------------------- B1

def test_daily_identities_live_and_record_is_remaining():
    demo = DemographicsWorld(seed=20261024)
    prev = None
    worst = 0.0
    settlements_seen = set()
    for day in range(1, 91):
        demo.step()
        snap = demo.exp._births_live_snapshot()
        assert snap is not None and snap["day"] == day
        # Day start, from the plan snapshot: live stock was the
        # cohort total per place, towns and settlements both.
        rec = demo.exp.l3_day_records[-1]
        for key, entry in rec["snapshot"].items():
            if entry.get("cohort_total") is not None:
                worst = max(worst, abs(
                    entry["remaining"] - entry["cohort_total"]))
        for t in TOWNS:
            tc = demo.cohorts[t]
            n_today = (tc.births_total - tc.deaths_total) - snap["natural"][t]
            worst = max(worst, abs(
                tc.total - demo.exp.remaining_population(t) - n_today))
            # The record is live remaining exactly, not approx.
            assert demo.cw.towns[t].population == \
                demo.exp.remaining_population(t)
        for s in demo.exp.settlements:
            if s.status != "operating":
                continue
            settlements_seen.add(s.settlement_id)
            tc = demo.settlement_cohorts[s.name]
            n_today = ((tc.births_total - tc.deaths_total)
                       - snap["natural"][s.settlement_id])
            worst = max(worst, abs(tc.total - s.population - n_today))
        backbone = (sum(demo.exp.remaining_population(t) for t in TOWNS)
                    + sum(s.population for s in demo.exp.settlements))
        worst = max(worst, abs(backbone - 27000.0 - snap["global_natural"]))
        worst = max(worst, abs(
            demo.canonical_population_total - 27000.0
            - demo.total_births + demo.total_deaths))
        _rows_out, _verdict, prev = check_population_identity(demo, day, prev)
        assert prev["settlement_verdict"] is True
    assert settlements_seen, "no settlement operated; identity was vacuous"
    assert worst <= TOL
    ok, _checks, gaps = demo.validate()
    assert ok, gaps


def test_close_inside_step_conserves_and_keeps_history():
    # Real path: treasury distress closes it during the step, on
    # stock that ingested natural change that morning.
    demo, exp, s = _world()
    prev = None
    for day in range(1, 21):
        demo.step()
        _r, _v, prev = check_population_identity(demo, day, prev)
    tc = demo.settlement_cohorts[s.name]
    natural_before = tc.births_total - tc.deaths_total
    assert natural_before > 0
    s.gov_treasury = -6000.0
    s.lifecycle_distress_days = 29
    demo.step()
    assert s.status == "closed" and s.population == 0.0
    _r, _v, prev = check_population_identity(demo, 21, prev)
    assert prev["settlement_verdict"] is True
    (rec,) = demo.settlement_retirements
    assert rec["kind"] == "close"
    assert rec["live_at_call"] == pytest.approx(400.0 + natural_before)
    assert rec["actual_moved"] == pytest.approx(rec["live_at_call"])
    assert abs(rec["cohort_total_at_removal"]) <= TOL
    assert rec["natural"] == pytest.approx(natural_before)
    rows = _rows(exp, "return", s.settlement_id)
    assert sum(r["moved"] for r in rows) == pytest.approx(rec["live_at_call"])
    by = {r["destination_id"]: r["moved"] for r in rows}
    assert by[TOWNS[0]] == pytest.approx(3.0 * by[TOWNS[1]])
    # History stays in the totals, so the global identity closes
    # on the closure day itself, not just at snapshots.
    assert demo.canonical_population_total == pytest.approx(
        27000.0 + demo.total_births - demo.total_deaths, abs=TOL)
    assert exp.l3_validate_flow()["residual"] <= TOL
    assert demo.migration_flow_reconciliation()["residual"] <= TOL
    ok, _c, gaps = demo.validate()
    assert ok, gaps


# ---------------------------------------------------------------- B2

def test_negative_natural_closure_returns_fewer_than_ledger():
    demo, exp, s = _world()
    _natural(demo.settlement_cohorts[s.name], -25.0)
    _publish(demo)
    assert s.population == pytest.approx(375.0)
    exp._close_settlement(s, "treasury distress")
    rows = _rows(exp, "return", s.settlement_id)
    assert sum(r["moved"] for r in rows) == pytest.approx(375.0)
    demo._l3_apply_flow_rows()
    demo._retire_settlement_cohorts(s)
    (rec,) = demo.settlement_retirements
    assert abs(rec["cohort_total_at_removal"]) <= TOL
    assert rec["natural"] == pytest.approx(-25.0)
    assert demo.canonical_population_total == pytest.approx(
        27000.0 + demo.total_births - demo.total_deaths, abs=TOL)


def test_merge_both_signs_host_gains_everyone_own_counter_stays():
    for guest_natural in (40.0, -30.0):
        demo, exp, guest = _world({TOWNS[0]: 300.0})
        host = _settlement(sid="settlement_host")
        exp.settlements.append(host)
        exp._move_migrants(host, {TOWNS[1]: 500.0}, kind="initial")
        demo._l3_apply_flow_rows()
        _natural(demo.settlement_cohorts[guest.name], guest_natural)
        _natural(demo.settlement_cohorts[host.name], 10.0)
        _publish(demo)
        town_books = dict(exp.migrants_by_origin)
        exp._merge_settlement(guest, host)
        assert exp.migrants_by_origin == town_books
        assert host.population == pytest.approx(510.0 + 300.0 + guest_natural)
        # Ledger only, negatives included by construction; the
        # guest's natural change arrived through the flow.
        assert host.migrants_by_origin[TOWNS[0]] == pytest.approx(300.0)
        assert exp._births_applied[host.settlement_id] == pytest.approx(10.0)
        assert guest.settlement_id not in exp._births_applied
        demo._l3_apply_flow_rows()
        demo._retire_settlement_cohorts(guest)
        (rec,) = demo.settlement_retirements
        assert rec["kind"] == "merge"
        assert rec["actual_moved"] == pytest.approx(300.0 + guest_natural)
        assert abs(rec["cohort_total_at_removal"]) <= TOL
        assert demo.settlement_cohorts[host.name].total == pytest.approx(
            host.population)
        assert demo.migration_flow_reconciliation()["residual"] <= TOL
        assert demo.canonical_population_total == pytest.approx(
            27000.0 + demo.total_births - demo.total_deaths, abs=TOL)


def test_negative_share_gets_nothing_and_founding_fallback():
    demo, exp, s = _world()
    s.migrants_by_origin = {TOWNS[0]: 500.0, TOWNS[1]: -100.0}
    _natural(demo.settlement_cohorts[s.name], 20.0)
    _publish(demo)
    before = dict(exp.migrants_by_origin)
    exp._close_settlement(s, "treasury distress")
    rows = _rows(exp, "return", s.settlement_id)
    assert [r["destination_id"] for r in rows] == [TOWNS[0]]
    assert rows[0]["moved"] == pytest.approx(420.0)
    assert exp.migrants_by_origin[TOWNS[1]] == before[TOWNS[1]]

    demo, exp, s = _world()
    s.migrants_by_origin = {TOWNS[0]: -10.0, TOWNS[1]: 0.0}
    _publish(demo)
    exp._close_settlement(s, "treasury distress")
    by = {r["destination_id"]: r["moved"]
          for r in _rows(exp, "return", s.settlement_id)}
    assert by == pytest.approx({TOWNS[0]: 300.0, TOWNS[1]: 100.0})


def test_no_shares_no_founding_is_loud_zero_and_negative():
    w = ExpansionWorld(seed=20261024)
    orphan = _settlement(population=100.0)
    w.settlements.append(orphan)
    with pytest.raises(ValueError, match="no positive migrant shares"):
        w._close_settlement(orphan, "treasury distress")
    empty = _settlement(sid="settlement_empty", population=0.0,
                        mbo={TOWNS[0]: 100.0})
    w.settlements.append(empty)
    w._close_settlement(empty, "treasury distress")
    assert _rows(w, "return", "settlement_empty") == []
    (pending,) = w._births_pending_retirements
    assert pending["live_at_call"] == 0.0 and pending["actual_moved"] == 0.0
    bad = _settlement(sid="settlement_bad", population=-5.0,
                      mbo={TOWNS[0]: 100.0})
    w.settlements.append(bad)
    with pytest.raises(ValueError, match="negative beyond dust"):
        w._close_settlement(bad, "treasury distress")


def test_war_deaths_counted_once_inside_deaths():
    demo, exp, s = _world()
    demo.queue_war_deaths(s.name, 10.0, day=1, engagement_id="test-1")
    demo.consume_pending_war_deaths()
    _publish(demo)
    snap = exp._births_live_snapshot()
    assert snap["natural"][s.settlement_id] == pytest.approx(-10.0)
    assert s.population == pytest.approx(390.0)
    exp._close_settlement(s, "treasury distress")
    demo._l3_apply_flow_rows()
    demo._retire_settlement_cohorts(s)
    (rec,) = demo.settlement_retirements
    assert rec["war_deaths_total"] == pytest.approx(10.0)
    assert rec["deaths_total"] == pytest.approx(10.0)
    assert demo.total_war_deaths == pytest.approx(10.0)
    assert demo.canonical_population_total == pytest.approx(
        27000.0 + demo.total_births - demo.total_deaths, abs=TOL)


def test_reformation_keeps_first_life_history():
    demo, exp, s = _world()
    _natural(demo.settlement_cohorts[s.name], 20.0)
    _publish(demo, day=1)
    exp._close_settlement(s, "treasury distress")
    demo._l3_apply_flow_rows()
    demo._retire_settlement_cohorts(s)
    births_first = demo.total_births
    assert births_first >= 20.0
    # Second life, same settlement: applied natural moved to
    # retired at the close, so the first ingest can't inherit a
    # negative delta from the first life.
    s.status = "operating"
    s.migrants_by_origin = {}
    exp._move_migrants(s, {TOWNS[0]: 200.0}, kind="initial")
    demo._l3_apply_flow_rows()
    _natural(demo.settlement_cohorts[s.name], 5.0)
    _publish(demo, day=2)
    assert s.population == pytest.approx(205.0)
    assert demo.total_births == pytest.approx(births_first + 5.0)
    assert demo.migration_flow_reconciliation()["residual"] <= TOL
    assert demo.canonical_population_total == pytest.approx(
        27000.0 + demo.total_births - demo.total_deaths, abs=TOL)


def test_voluntary_return_basis_is_allocated_live_stock():
    demo, exp, s = _world()
    _natural(demo.settlement_cohorts[s.name], 100.0)
    _publish(demo)
    exp.cw.wage_blended_by_town = {t: 2.0 for t in TOWNS}
    exp._grievance = lambda t: 0.5
    exp.cw.food_hunger_share_prev = {
        TOWNS[0]: 0.5, TOWNS[1]: 0.5, TOWNS[2]: 0.5, s.name: 1.0}
    req, _rec = exp._l3_channel_requests(exp._l3_snapshot())
    ret = {r["destination_id"]: r for r in req
           if r["kind"] == "voluntary_return"}
    # Live 500 over ledger 300/100: basis 375/125, both numbers
    # on the request, settlement-born people included.
    assert ret[TOWNS[0]]["mbo_stock_snapshot"] == pytest.approx(300.0)
    assert ret[TOWNS[0]]["live_basis_snapshot"] == pytest.approx(375.0)
    assert ret[TOWNS[0]]["requested"] == pytest.approx(K * 375.0 * 0.5)
    assert ret[TOWNS[1]]["requested"] == pytest.approx(K * 125.0 * 0.5)


# ---------------------------------------------------------------- B3

def test_ceiling_gone_where_it_can_bind():
    # Constructed origin: request between the old backbone cap
    # and the live cap. Live runs never came near this (largest
    # request 1.52% of cap), so the scenario carries the claim.
    def request(amt):
        return {"origin_id": TOWNS[0], "destination_id": "settlement_x",
                "dest_kind": "settlement", "kind": "voluntary_inflow",
                "channel": "hunger", "requested": amt,
                "differential": 0.5, "signal_origin": 1.0,
                "signal_destination": 0.5, "max_differential": 0.5,
                "differential_sum": 0.5}
    demo = DemographicsWorld(seed=20261024)
    _natural(demo.cohorts[TOWNS[0]], 1000.0)
    _publish(demo)
    snap = demo.exp._l3_snapshot()
    assert snap[TOWNS[0]]["remaining"] == pytest.approx(13000.0)
    r = request(12500.0)
    demo.exp._l3_allocate([r], snap)
    assert r["moved"] == pytest.approx(12500.0)
    assert r["origin_cap_persons"] == pytest.approx(13000.0)

    off = DemographicsWorld(seed=20261024)
    off.exp._births_off = True
    _natural(off.cohorts[TOWNS[0]], 1000.0)
    _publish(off)
    snap = off.exp._l3_snapshot()
    assert snap[TOWNS[0]]["remaining"] == pytest.approx(12000.0)
    r = request(12500.0)
    off.exp._l3_allocate([r], snap)
    assert r["moved"] == pytest.approx(12000.0)


# ---------------------------------------------------------------- B4

def test_controlled_refresh_bit_exact_and_final_demand_same():
    demo = DemographicsWorld(seed=20261024)
    demo.exp.migrants_by_origin[TOWNS[0]] = 123.456
    demo.exp.migrants_by_origin[TOWNS[1]] = -45.6789
    _natural(demo.cohorts[TOWNS[0]], 37.25)
    _natural(demo.cohorts[TOWNS[1]], -11.125)
    _publish(demo)
    refresh_town_populations(demo.exp, demo)
    shared = ConstructionWorld(towns=list(demo.cw.towns.values()),
                               seed=20261024)
    for t in TOWNS:
        old = ((demo.exp._town_population(t)
                - demo.exp.migrants_by_origin.get(t, 0.0))
               + demo.natural_change_by_town(t))
        assert demo.cw.towns[t].population == old  # bit for bit
        assert shared.final_demand(t, "food") == \
            old * NEEDS["food"][0]


def test_fixture_b_resync_onto_cohorts_still_fails():
    demo = DemographicsWorld(seed=20261024)
    prev = None
    for day in range(1, 5):
        demo.step()
        _r, _v, prev = check_population_identity(demo, day, prev)
    demo.step()
    t = TOWNS[0]
    demo.cw.towns[t].population = demo.cohorts[t].total  # the resync
    rows, _v, _p = check_population_identity(demo, 5, prev)
    row = [r for r in rows if r.kind == "backbone" and r.town == t][0]
    assert abs(row.diff) > CHECK_TOTAL_TOLERANCE
    snap = demo.exp._births_live_snapshot()
    n_today = ((demo.cohorts[t].births_total
                - demo.cohorts[t].deaths_total) - snap["natural"][t])
    assert row.diff == pytest.approx(n_today, abs=1e-9)


# ---------------------------------------------------------------- B5

def test_standalone_absent_and_loud_failures():
    w = ExpansionWorld(seed=20261024)
    for _ in range(15):
        w.step()
    assert w._births_live_snapshot() is None  # absent, never 0.0
    total = (sum(w.remaining_population(t) for t in TOWNS)
             + sum(s.population for s in w.settlements))
    assert total == pytest.approx(27000.0, abs=TOL)

    armed = ExpansionWorld(seed=20261024)
    armed._births_provider_expected = True
    with pytest.raises(ValueError, match="absent in an armed"):
        armed.step()

    demo = DemographicsWorld(seed=20261024)
    demo.step()
    stale = dict(demo.exp._births_snapshot)
    demo.exp._births_snapshot = stale  # day 1 stamp, next step is 2
    with pytest.raises(ValueError, match="stamped day"):
        demo.exp.step()

    demo = DemographicsWorld(seed=20261024)
    demo.step()
    snap = demo.exp._births_snapshot
    snap["day"] = demo.exp.day + 1
    del snap["natural"][TOWNS[0]]
    with pytest.raises(ValueError, match="missing live places"):
        demo.exp.step()


def test_off_restores_the_leak_whole():
    demo, exp, s = _world()
    exp._births_off = True
    _natural(demo.settlement_cohorts[s.name], 20.0)
    _publish(demo)
    assert exp._births_live_snapshot() is None
    assert s.population == pytest.approx(400.0)  # backbone-only
    exp._close_settlement(s, "treasury distress")
    assert sum(r["moved"] for r in _rows(exp, "return")) == \
        pytest.approx(400.0)
    demo._l3_apply_flow_rows()
    demo._retire_settlement_cohorts(s)
    (rec,) = demo.settlement_retirements
    # The parent's wrong numbers, exact: 20 people deleted, and
    # their births gone from the totals with them.
    assert rec["cohort_total_at_removal"] == pytest.approx(20.0)
    assert "live_at_call" not in rec
    assert demo.total_births == pytest.approx(0.0)


def test_tc1_gap_partition_has_teeth():
    """Register 6199 tamper: a partition helper is exactly the
    kind of code that quietly classifies everything as expected,
    so both directions go red here on synthetic state. A
    sponsor-debit gap isn't an orphan and must fail as
    correctness; a grain orphan claimed for a town with a live
    food processor must fail the recomputed-set equality (the
    processor consumes grain, so the state has no orphan)."""
    from types import SimpleNamespace

    from tests.test_tc1_tool_restock_settling import (
        _assert_validate_gaps_partitioned)

    def op(eid, output, town="t0", kind="farm", inputs=None):
        return SimpleNamespace(entity_id=eid, output=output, town=town,
                               kind=kind, inputs=inputs or {})

    farm = op("ent_farm_1", "grain")
    orphan_gap = "ent_farm_1: intermediate grain has no downstream buyer"
    bare = SimpleNamespace(operations={"ent_farm_1": farm}, sites={})
    assert _assert_validate_gaps_partitioned(bare, [orphan_gap]) == 1
    assert _assert_validate_gaps_partitioned(
        SimpleNamespace(operations={}, sites={}), []) == 0
    with pytest.raises(AssertionError, match="correctness"):
        _assert_validate_gaps_partitioned(
            bare, [orphan_gap,
                   "ent_farm_1: sponsor debit does not reconcile"])
    live_processor = SimpleNamespace(
        operations={"ent_farm_1": farm,
                    "ent_food_1": op("ent_food_1", "food",
                                     kind="processor",
                                     inputs={"grain": 1.0})},
        sites={})
    with pytest.raises(AssertionError, match="recomputed"):
        _assert_validate_gaps_partitioned(live_processor, [orphan_gap])
    # An orphan in TC1's own goods fails even when the state agrees.
    lumber = SimpleNamespace(
        operations={"ent_lumber_1": op("ent_lumber_1", "lumber",
                                       kind="sawmill")},
        sites={})
    with pytest.raises(AssertionError, match="own goods"):
        _assert_validate_gaps_partitioned(
            lumber,
            ["ent_lumber_1: intermediate lumber has no downstream buyer"])


def test_births_state_survives_a_real_checkpoint_round_trip(tmp_path):
    """Register 6227-6228: births' own round-trip, public
    checkpoint API only, internals never opened.

    The saved state is non-vacuous by assertion, not by hope: a
    town and the live settlement both carry nonzero natural
    change, and a scenario closure (treasury distress through the
    real step, canonical closures don't fire before day 497) puts
    a retirement record with natural and war components in the
    saved state beside it. The resumed run then has to equal the
    uninterrupted run exactly on the births fields and the
    canonical identity for 15 days, long enough that a stale or
    wrong-day snapshot, a dropped retirement record, or a
    double-applied natural term shows. Coverage is exactly that:
    nonzero natural, scenario closure, 15-day resume. One test
    doesn't certify every resume path.
    """
    from pathlib import Path

    from world_sim.checkpoint import load_checkpoint, save_checkpoint
    from world_sim.neutral_gen import CAPITAL_TOWN

    demo, exp, s = _world()
    host = _settlement(sid="settlement_test_2")
    exp.settlements.append(host)
    exp._move_migrants(host, {TOWNS[0]: 200.0, TOWNS[2]: 200.0},
                       kind="initial")
    demo._l3_apply_flow_rows()
    for _day in range(1, 21):
        demo.step()
    # Scenario closure through the real step, same lever as the
    # close-conservation test above.
    s.gov_treasury = -6000.0
    s.lifecycle_distress_days = 29
    demo.step()
    assert s.status == "closed" and host.status == "operating"
    (rec,) = demo.settlement_retirements
    snap = exp._births_live_snapshot()
    assert snap is not None and snap["day"] == demo.day
    assert any(snap["natural"][t] != 0.0 for t in TOWNS), \
        "no town carries natural change; save would be vacuous"
    assert exp._births_applied[host.settlement_id] != 0.0, \
        "live settlement applied natural is zero; vacuous"
    assert rec["natural"] != 0.0 and "war_deaths_total" in rec
    assert exp._births_retired_applied[s.settlement_id] != 0.0

    info = save_checkpoint(
        tmp_path / "ckpt", demo, {"timings": [(demo.day, 0.01)]},
        seed=20261024, expansion_mode=exp.expansion_mode,
        capital_town=CAPITAL_TOWN)
    assert info["day"] == demo.day and info["size_bytes"] > 0
    loaded, _harness, _meta = load_checkpoint(Path(info["path"]))

    def fields(d):
        e = d.exp
        return {
            "day": d.day,
            "canonical": d.canonical_population_total,
            "totals": (d.total_births, d.total_deaths,
                       d.total_war_deaths, d.total_retirements),
            "snapshot": e._births_snapshot,
            "applied": dict(e._births_applied),
            "retired_applied": dict(e._births_retired_applied),
            "retirements": [dict(r) for r in d.settlement_retirements],
            "settlements": {
                x.settlement_id: (x.status, x.population,
                                  dict(x.migrants_by_origin))
                for x in e.settlements},
            "towns": {t: (e.remaining_population(t),
                          d.cw.towns[t].population,
                          d.cohorts[t].total) for t in TOWNS},
        }

    assert fields(loaded) == fields(demo)
    for _ in range(15):
        demo.step()
        loaded.step()
        assert fields(loaded) == fields(demo)
    # The identity the dropped record would break, on the resume.
    assert loaded.canonical_population_total == pytest.approx(
        27000.0 + loaded.total_births - loaded.total_deaths, abs=TOL)
    ok, _c, gaps = loaded.validate()
    assert ok, gaps


_COLD_SCRIPT = """
import pickle, sys
from pathlib import Path
sys.path.insert(0, r"{worktree}")
from world_sim.checkpoint import load_checkpoint
from world_sim.services import TOWNS


def fields(d):
    e = d.exp
    return {
        "day": d.day,
        "canonical": d.canonical_population_total,
        "totals": (d.total_births, d.total_deaths,
                   d.total_war_deaths, d.total_retirements),
        "snapshot": e._births_snapshot,
        "applied": dict(e._births_applied),
        "retired_applied": dict(e._births_retired_applied),
        "retirements": [dict(r) for r in d.settlement_retirements],
        "settlements": {
            x.settlement_id: (x.status, x.population,
                              dict(x.migrants_by_origin))
            for x in e.settlements},
        "towns": {t: (e.remaining_population(t),
                      d.cw.towns[t].population,
                      d.cohorts[t].total) for t in TOWNS},
    }


ckpt = sys.argv[1]
expected = pickle.loads(Path(sys.argv[2]).read_bytes())
loaded, _harness, _meta = load_checkpoint(Path(ckpt))
assert fields(loaded) == expected[0]
for want in expected[1:]:
    loaded.step()
    assert fields(loaded) == want
assert abs(loaded.canonical_population_total
           - (27000.0 + loaded.total_births
              - loaded.total_deaths)) <= 1e-6
ok, _c, gaps = loaded.validate()
assert ok, gaps
Path(sys.argv[3]).write_text("ok")
"""


def _births_fields(d):
    e = d.exp
    return {
        "day": d.day,
        "canonical": d.canonical_population_total,
        "totals": (d.total_births, d.total_deaths,
                   d.total_war_deaths, d.total_retirements),
        "snapshot": e._births_snapshot,
        "applied": dict(e._births_applied),
        "retired_applied": dict(e._births_retired_applied),
        "retirements": [dict(r) for r in d.settlement_retirements],
        "settlements": {
            x.settlement_id: (x.status, x.population,
                              dict(x.migrants_by_origin))
            for x in e.settlements},
        "towns": {t: (e.remaining_population(t),
                      d.cw.towns[t].population,
                      d.cohorts[t].total) for t in TOWNS},
    }


def test_births_state_survives_cold_subprocess_round_trip(tmp_path):
    """Register 6230/6245: cold twin of the warm round-trip above.

    Same non-vacuous saved state (nonzero natural in a town,
    nonzero applied natural on the live settlement, scenario
    closure retirement record with natural and war components),
    same 15-day resume span, same exact fields. The difference:
    load and resume run in a fresh subprocess, so state that
    only survives through in-process object identity -- a
    class-level cache, a module global, a shared reference the
    warm load quietly reuses -- reds here. Public checkpoint
    API only; coverage is exactly this state and span.
    """
    import os
    import pickle
    import subprocess
    import sys
    from pathlib import Path

    from world_sim.checkpoint import save_checkpoint
    from world_sim.neutral_gen import CAPITAL_TOWN

    demo, exp, s = _world()
    host = _settlement(sid="settlement_test_2")
    exp.settlements.append(host)
    exp._move_migrants(host, {TOWNS[0]: 200.0, TOWNS[2]: 200.0},
                       kind="initial")
    demo._l3_apply_flow_rows()
    for _day in range(1, 21):
        demo.step()
    s.gov_treasury = -6000.0
    s.lifecycle_distress_days = 29
    demo.step()
    assert s.status == "closed" and host.status == "operating"
    (rec,) = demo.settlement_retirements
    snap = exp._births_live_snapshot()
    assert snap is not None and snap["day"] == demo.day
    assert any(snap["natural"][t] != 0.0 for t in TOWNS), \
        "no town carries natural change; save would be vacuous"
    assert exp._births_applied[host.settlement_id] != 0.0, \
        "live settlement applied natural is zero; vacuous"
    assert rec["natural"] != 0.0 and "war_deaths_total" in rec
    assert exp._births_retired_applied[s.settlement_id] != 0.0

    info = save_checkpoint(
        tmp_path / "ckpt", demo, {"timings": [(demo.day, 0.01)]},
        seed=20261024, expansion_mode=exp.expansion_mode,
        capital_town=CAPITAL_TOWN)
    assert info["day"] == demo.day and info["size_bytes"] > 0

    expected = [_births_fields(demo)]
    for _ in range(15):
        demo.step()
        expected.append(_births_fields(demo))
    expected_path = tmp_path / "expected.pkl"
    expected_path.write_bytes(pickle.dumps(expected))

    worktree = Path(__file__).resolve().parents[1]
    script = tmp_path / "cold_script.py"
    script.write_text(
        _COLD_SCRIPT.replace("{worktree}", str(worktree)))
    done = tmp_path / "cold.done"
    env = dict(os.environ, PYTHONHASHSEED="0")
    subprocess.run(
        [sys.executable, str(script), str(info["path"]),
         str(expected_path), str(done)],
        check=True, cwd=str(worktree), env=env)
    assert done.read_text() == "ok"

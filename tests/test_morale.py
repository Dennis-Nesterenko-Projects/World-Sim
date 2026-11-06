"""Morale build tests (design §15, audit §16).

Morale is per-force, war-module state keyed by force_id
(Q-M10 recommended reading). It multiplies OUTSIDE
effectiveness in combat_power; loyalty stays inside
effectiveness; no interaction term; loyalty gets NO
recovery path. Range [0.40, 1.10], start 1.00.
"""
from world_sim.neutral_gen import (
    COUNTRY_NAME,
    TOWN_IRON,
    PRIMARY_COUNTRY_ID,
)

import pickle

from world_sim.population_groups import PopulationGroup
from world_sim.security import RadicalGroup, SUPPRESSED_SIZE
from world_sim.security_forces import Deployment, Force
from world_sim.war import (
    Engagement,
    MoraleState,
    SkirmishState,
    WarLayer,
    combat_power,
)


# ---------------------------------------------------------------- stubs
class StubDemo:
    def __init__(self):
        self.settlement_cohorts = {}
        self.pending_war_deaths = []


class StubSec:
    def __init__(self):
        self.day = 1
        self.forces = {}
        self.deployments = []
        self.events = []
        self.cw = None
        self.war_parent_groups = []
        self.war_replacement_group_ids = set()
        self.demo = StubDemo()
        self.cohorts = {}

    def _place_population(self, town):
        return 10000.0


def police(town=TOWN_IRON, trained=16.0, force_id=f"police_{TOWN_IRON.lower()}",
           loyalty=0.90):
    """Police force: trained 16 x 0.85 quality x 0.90 loyalty
    x 0.90 equipment = 11.016; patrol = 11.016 x 0.25 = 2.754."""
    return Force(force_id=force_id, kind="police", town=town,
                 target_staff=40.0, status="operating",
                 trained=trained, loyalty=loyalty, readiness=0.65,
                 equipment_condition=0.90, has_base=True,
                 cash=2000.0,
                 stocks={"food": 500.0, "fuel": 500.0,
                         "equipment": 500.0, "vehicles": 5.0,
                         "uniforms": 100.0, "consumables": 100.0},
                 consumed={})


def military(trained=30.0, force_id=f"military_{PRIMARY_COUNTRY_ID}", loyalty=0.95):
    return Force(force_id=force_id, kind="military", town=COUNTRY_NAME,
                 target_staff=60.0, status="operating",
                 trained=trained, loyalty=loyalty, readiness=0.65,
                 equipment_condition=0.90, has_base=True,
                 cash=5000.0,
                 stocks={"food": 500.0, "fuel": 500.0,
                         "equipment": 500.0, "vehicles": 5.0,
                         "uniforms": 100.0, "consumables": 100.0},
                 consumed={})


def insurgent(size=10.0, support=0.0, secrecy=0.6, location=TOWN_IRON,
              entity_id="rad_1"):
    return RadicalGroup(entity_id=entity_id, name="cell",
                        kind="insurgent", size=size, secrecy=secrecy,
                        support=support, location=location,
                        parent_ids=["g1"])


def lone(secrecy=0.13, location=TOWN_IRON, entity_id="rad_lone"):
    return RadicalGroup(entity_id=entity_id, name="actor",
                        kind="lone_actor", size=1.0, secrecy=secrecy,
                        support=0.3, location=location,
                        parent_ids=["g1"])


# ---------------------------------------------------------------- basics
def test_morale_starts_at_one_and_is_lazy():
    layer = WarLayer()
    assert layer.morale_of("nobody") == 1.0
    # Reading a fresh force creates no state: no-war worlds
    # stay exactly as they were.
    assert layer.morale == {}


def test_morale_clamps_floor_and_cap():
    layer = WarLayer()
    assert layer._apply_morale("f1", 0.5) == 1.10
    assert layer._apply_morale("f1", -2.0) == 0.40
    # Floor is load-bearing: 0.40/1.10 = 0.364 > 0.25 rout share.
    assert 0.40 / 1.10 > 0.25


def test_casualty_delta_formula_and_cap():
    layer = WarLayer()
    assert layer._casualty_delta(2.0, 16.0) == -0.0375  # -0.30 x 2/16
    assert layer._casualty_delta(10.0, 10.0) == -0.20  # capped
    assert layer._casualty_delta(5.0, 0.0) == 0.0
    assert layer._casualty_delta(0.0, 16.0) == 0.0


def test_cp_decomposition_with_lowered_morale():
    # CP = effectiveness x posture x line_state x morale,
    # morale outside effectiveness, no interaction term.
    assert combat_power(11.016, 1.25, 1.0, 0.6) == round(
        11.016 * 1.25 * 1.0 * 0.6, 4)
    assert combat_power(11.016, 1.25, 1.0, 1.0) == round(11.016 * 1.25, 4)


def test_no_morale_state_created_without_war():
    sec = StubSec()
    layer = WarLayer()
    layer.step(sec)
    assert layer.morale == {}
    assert layer.recent_routs == []


# ---------------------------------------------------------------- shootout ends
def test_shootout_contested_casualty_delta_and_engaged_stock():
    sec = StubSec()
    f = police()
    sec.forces[f.force_id] = f
    layer = WarLayer()
    r = insurgent(size=10.0, support=0.0, secrecy=0.6)
    layer._shootout(sec, r, f, "arrest", 1, f.patrol_effectiveness())
    eng = layer.engagements[0]
    assert eng.end_kind == "contested"
    assert eng.engaged_stock_b == 16.0  # M-C5: police full trained
    assert eng.engaged_stock_a == 10.0
    assert eng.morale_b_start == 1.0
    assert eng.morale_b_end == 0.9625  # -0.30 x (2.0/16.0)
    assert eng.morale_a_end == 1.0  # radicals carry no morale


def test_shootout_prevail_suppressed_bonus():
    # Lone eff 1.95 in CP band 1.7212..6.885, ratio 0.57:
    # patrol prevails, lone suppressed (0.65 < 1.0) -> +0.08.
    sec = StubSec()
    f = police()
    sec.forces[f.force_id] = f
    layer = WarLayer()
    r = lone(secrecy=0.13)
    layer._shootout(sec, r, f, "arrest", 1, f.patrol_effectiveness())
    eng = layer.engagements[0]
    assert eng.end_kind == "suppressed"
    assert eng.detained_a == 0.35
    assert eng.morale_b_end == 1.08


def test_shootout_prevail_detained_bonus():
    # Insurgent capability 2.0 in band, ratio 0.58: patrol
    # prevails, size 10 -> 6.5 stays above suppression -> detained.
    sec = StubSec()
    f = police()
    sec.forces[f.force_id] = f
    layer = WarLayer()
    r = insurgent(size=10.0, support=0.0, secrecy=0.0)  # cap 2.0
    layer._shootout(sec, r, f, "arrest", 1, f.patrol_effectiveness())
    eng = layer.engagements[0]
    assert eng.end_kind == "detained"
    assert eng.detained_a == 3.5
    assert eng.morale_b_end == 1.05  # +0.05 prevail, no casualties


def test_shootout_escaped_no_morale_move():
    sec = StubSec()
    f = police()
    sec.forces[f.force_id] = f
    layer = WarLayer()
    r = lone(secrecy=0.4590)  # eff 6.885, ratio 2.0 -> escaped
    layer._shootout(sec, r, f, "arrest", 1, f.patrol_effectiveness())
    eng = layer.engagements[0]
    assert eng.end_kind == "escaped"
    assert eng.morale_b_end == 1.0
    assert eng.killed_b == 0.0 and eng.broken_b == 0.0


def test_morale_band_moves_with_morale():
    # Q-M9: a demoralized patrol's band narrows and shifts
    # down. At morale 1.0, capability 6.885 is in band; at
    # morale 0.5 (CP 1.7212, band 0.8606..3.4425) it is out.
    sec = StubSec()
    f = police()
    sec.forces[f.force_id] = f
    layer = WarLayer()
    layer._apply_morale(f.force_id, -0.5)
    assert layer.morale_of(f.force_id) == 0.5
    r = lone(secrecy=0.4590)
    layer._shootout(sec, r, f, "arrest", 1, f.patrol_effectiveness())
    assert layer.engagements == []


def test_loyalty_untouched_by_morale_moves():
    # Sympathy 0.0: backlash drops nothing (needs > 0.30),
    # so loyalty stays 0.90 while morale falls.
    sec = StubSec()
    f = police()
    sec.forces[f.force_id] = f
    layer = WarLayer()
    r = insurgent(size=10.0, support=0.0, secrecy=0.6)
    layer._shootout(sec, r, f, "arrest", 1, f.patrol_effectiveness())
    assert f.loyalty == 0.90
    assert layer.morale_of(f.force_id) == 0.9625


# ---------------------------------------------------------------- skirmish ends
def _started_skirmish():
    """Police + support-0.8 insurgent via layer.step: skirmish
    starts and fights round 1."""
    sec = StubSec()
    f = police()
    sec.forces[f.force_id] = f
    layer = WarLayer()
    r = insurgent(size=10.0, support=0.8, secrecy=0.6)
    layer.radicals[r.entity_id] = r
    layer.step(sec)
    eng = layer.engagements[0]
    assert eng.scale == "skirmish"
    return sec, f, layer, r, eng


def test_skirmish_end_fields_and_engaged_stock():
    sec, f, layer, r, eng = _started_skirmish()
    assert eng.engaged_stock_b == 16.0  # police committed = trained
    assert eng.engaged_stock_a == 10.0
    r.size = 4.0  # below suppression on the next round
    sec.day = 2
    layer.step(sec)
    assert eng.status == "ended"
    assert eng.end_kind == "suppressed"
    assert eng.morale_a_end == 1.0
    # Casualty delta on engagement totals + 0.08 suppression
    # victory, computed from the record itself.
    expected = round(1.0 + layer._casualty_delta(
        eng.killed_b + eng.broken_b, eng.engaged_stock_b) + 0.08, 4)
    assert eng.morale_b_end == expected


def test_skirmish_force_rout_delta_and_routed_side():
    sec, f, layer, r, eng = _started_skirmish()
    # Catastrophic effectiveness collapse after round 1:
    # CP falls below 25% of start for 2 rounds -> rout.
    f.trained = 0.5
    sec.day = 2
    layer.step(sec)
    sec.day = 3
    layer.step(sec)
    assert eng.status == "ended"
    assert eng.end_kind == "rout"
    assert eng.routed_side == "b"
    casualty = layer._casualty_delta(
        eng.killed_b + eng.broken_b, eng.engaged_stock_b)
    assert eng.morale_b_end == round(1.0 + casualty - 0.15, 4)


def test_skirmish_radical_rout_is_force_victory():
    sec, f, layer, r, eng = _started_skirmish()
    # Collapse the radical's capability (support + secrecy
    # to zero) without touching its size: CP_a falls below
    # 25% of start for 2 rounds, size stays above
    # suppression, so the end is a radical rout, not a
    # suppression. Round-1 withdrawal is dodged because
    # round 2+ uses acts_count >= 2 -> military.
    r.support = 0.0
    r.secrecy = 0.0
    sec.day = 2
    layer.step(sec)
    sec.day = 3
    layer.step(sec)
    assert eng.status == "ended"
    assert eng.end_kind == "rout"
    assert eng.routed_side == "a"
    casualty = layer._casualty_delta(
        eng.killed_b + eng.broken_b, eng.engaged_stock_b)
    assert eng.morale_b_end == round(1.0 + casualty + 0.10, 4)


def test_separation_loyal_but_demoralized():
    """Dennis's case: loyalty >= 0.90 with morale <= 0.60
    simultaneously, loyalty unmoved by the events that
    moved morale. Three rout episodes (sympathy 0.30, so
    backlash drops nothing: the rule needs sympathy > 0.30)
    against a force reconstituted between episodes (trained
    restored; Q-M5 uplift is NOT implemented, so refilling
    restores numbers, not spirit)."""
    sec = StubSec()
    f = police()
    sec.forces[f.force_id] = f
    layer = WarLayer()
    for i in range(3):
        r = insurgent(size=18.0, support=0.3, secrecy=0.6,
                      entity_id=f"rad_sep_{i}")
        layer.radicals[r.entity_id] = r
        sec.day = 1 + i * 10
        layer.step(sec)
        eng = layer.engagements[-1]
        assert eng.scale == "skirmish"
        f.trained = 0.5  # collapse -> rout over the next 2 rounds
        sec.day += 1
        layer.step(sec)
        sec.day += 1
        layer.step(sec)
        assert eng.end_kind == "rout" and eng.routed_side == "b"
        r.suppressed = True  # cell goes quiet; next episode is fresh
        f.trained = 16.0  # reconstituted (numbers only, no uplift)
    assert f.loyalty == 0.90
    assert layer.morale_of(f.force_id) <= 0.60


# ---------------------------------------------------------------- contagion
def _fake_skirmish(layer, force_id, place):
    eng = Engagement(engagement_id="eng_fake", scale="skirmish",
                     day_started=1, place=place, side_a="rad_x",
                     side_b=force_id, cp_a_start=10.0, cp_b_start=10.0)
    state = SkirmishState(engagement=eng, radical_id="rad_x",
                          force_id=force_id, committed_staff=10.0,
                          cp_a_start=10.0, cp_b_start=10.0, start_day=1)
    layer.active_skirmishes["rad_x"] = state
    return eng


def test_rout_contagion_immediate_and_joiner():
    sec = StubSec()
    f1 = police(force_id="pol_a")
    f2 = police(town=TOWN_IRON, force_id="pol_b")
    sec.forces[f1.force_id] = f1
    sec.forces[f2.force_id] = f2
    layer = WarLayer()
    _fake_skirmish(layer, "pol_b", TOWN_IRON)
    layer._record_rout(sec, f1, TOWN_IRON, 5)
    assert layer.morale_of("pol_b") == 0.95  # immediate leg
    assert layer.morale_of("pol_a") == 1.0  # routed force excluded
    # Joiner leg: a third force starting in town within 7
    # days takes -0.05 once, not twice.
    f3 = police(force_id="pol_c")
    layer._apply_pending_contagion(f3, TOWN_IRON, 6)
    assert layer.morale_of("pol_c") == 0.95
    layer._apply_pending_contagion(f3, TOWN_IRON, 7)
    assert layer.morale_of("pol_c") == 0.95


def test_contagion_window_expiry_and_no_chain():
    sec = StubSec()
    f1 = police(force_id="pol_a")
    sec.forces[f1.force_id] = f1
    layer = WarLayer()
    layer._record_rout(sec, f1, TOWN_IRON, 5)
    f2 = police(force_id="pol_b")
    layer._apply_pending_contagion(f2, TOWN_IRON, 13)  # 8 days on
    assert layer.morale_of("pol_b") == 1.0  # window is 7 days
    # A contagion drop is not itself a rout: it records no
    # new rout event.
    assert len(layer.recent_routs) == 1


# ---------------------------------------------------------------- daily drivers
def _daily_sec(force, deployments=None):
    sec = StubSec()
    sec.forces[force.force_id] = force
    sec.deployments = deployments or []
    return sec


def test_shortage_gate_and_cap_in_field():
    # Isolate the shortage driver from the field-time driver:
    # the force "fought" each day (shootout day counts as
    # engaged for the shortage gate) but holds no active
    # skirmish, so the field clock never starts.
    f = military()
    f.shortage_factor_today = 0.5
    layer = WarLayer()
    sec = _daily_sec(f)
    for day in range(1, 16):
        sec.day = day
        layer._fought_today = {f.force_id}
        layer._morale_daily(sec)
    # Days 1-3: gate, no move. Days 4-13: -0.01/day = -0.10
    # cap. Days 14-15: capped, no further move.
    assert layer.morale_of(f.force_id) == 0.90


def test_shortage_counter_resets():
    f = military()
    layer = WarLayer()
    _fake_skirmish(layer, f.force_id, TOWN_IRON)
    sec = _daily_sec(f)
    f.shortage_factor_today = 0.5
    for day in (1, 2, 3):
        sec.day = day
        layer._morale_daily(sec)
    assert layer.morale_of(f.force_id) == 1.0  # gate not yet passed
    f.shortage_factor_today = 1.0  # good day resets the streak
    sec.day = 4
    layer._morale_daily(sec)
    f.shortage_factor_today = 0.5
    for day in (5, 6, 7):  # three short days again: still gated
        sec.day = day
        layer._morale_daily(sec)
    assert layer.morale_of(f.force_id) == 1.0


def test_garrison_shortage_leaves_morale_untouched():
    # M-C7: garrison shortage moves readiness (a _step_force
    # behaviour), never morale. Ten hungry garrison days:
    # morale unmoved.
    f = military()
    f.shortage_factor_today = 0.5
    layer = WarLayer()
    sec = _daily_sec(f)
    for day in range(1, 11):
        sec.day = day
        layer._morale_daily(sec)
    assert layer.morale_of(f.force_id) == 1.0
    assert layer.morale == {}  # no state created at all


def test_field_time_grace_and_cap():
    f = military()
    layer = WarLayer()
    _fake_skirmish(layer, f.force_id, TOWN_IRON)
    sec = _daily_sec(f)
    for day in range(1, 21):
        sec.day = day
        layer._morale_daily(sec)
    # 7 grace days, then -0.01/day capped at -0.10.
    assert layer.morale_of(f.force_id) == 0.90
    # Leaving the field resets the clock.
    layer.active_skirmishes = {}
    for day in range(21, 31):
        sec.day = day
        layer._morale_daily(sec)
    # At rest, supplied, based, not distressed: +0.02/day
    # back toward 1.00 (10 days x 0.02 = 0.20 > 0.10 gap).
    assert layer.morale_of(f.force_id) == 1.0


def test_recovery_rate_and_blocks():
    # +0.02/day toward 1.00: a -0.30 shock clears in 15 days.
    f = military()
    layer = WarLayer()
    layer._apply_morale(f.force_id, -0.30)
    sec = _daily_sec(f)
    for day in range(1, 16):
        sec.day = day
        layer._morale_daily(sec)
    assert layer.morale_of(f.force_id) == 1.0
    # Distressed blocks recovery (it freezes, never reverses).
    layer._apply_morale(f.force_id, -0.20)
    f.status = "distressed"
    for day in range(16, 21):
        sec.day = day
        layer._morale_daily(sec)
    assert layer.morale_of(f.force_id) == 0.80
    # Hungry blocks recovery too.
    f.status = "operating"
    f.shortage_factor_today = 0.5
    for day in range(21, 26):
        sec.day = day
        layer._morale_daily(sec)
    assert layer.morale_of(f.force_id) == 0.80
    # Deployed blocks recovery too.
    f.shortage_factor_today = 1.0
    sec.deployments = [Deployment(deployment_id="d1", kind="relief",
                                  town=COUNTRY_NAME, start_day=26,
                                  days_remaining=5, staff=10.0)]
    for day in range(26, 31):
        sec.day = day
        layer._morale_daily(sec)
    assert layer.morale_of(f.force_id) == 0.80


def test_elation_decays_regardless_of_fighting():
    # M-C2 recommended reading: elation fades with time
    # alone, even while engaged.
    f = military()
    layer = WarLayer()
    _fake_skirmish(layer, f.force_id, TOWN_IRON)
    layer._apply_morale(f.force_id, 0.10)
    sec = _daily_sec(f)
    for day in range(1, 6):
        sec.day = day
        layer._morale_daily(sec)
    assert layer.morale_of(f.force_id) == 1.0


def test_morale_persists_through_pickle():
    # M-C3: plain containers pickle with the world graph.
    layer = WarLayer()
    layer._apply_morale("pol_a", -0.25)
    st = layer.morale["pol_a"]
    st.shortage_streak = 2
    st.applied_rout_ids.add("rout_0001")
    layer.recent_routs.append({"rout_id": "rout_0001", "town": TOWN_IRON,
                               "day": 5, "force_id": "pol_a"})
    restored = pickle.loads(pickle.dumps(layer))
    assert restored.morale["pol_a"].value == 0.75
    assert restored.morale["pol_a"].shortage_streak == 2
    assert restored.morale["pol_a"].applied_rout_ids == {"rout_0001"}
    assert restored.recent_routs[0]["town"] == TOWN_IRON

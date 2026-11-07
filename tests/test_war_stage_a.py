"""War Stage A tests: shootout band, skirmish floor, killed/broken
split, gap-7 formation in a live-chain step, casualty records,
broken-stock recovery, no-stacking (audit C4), C1 consistency,
and the battle-escalation hook (gap W2: flag only, no merger).

These tests run in the Government & law worktree, where
DemographicsWorld has NO pending_war_deaths attribute yet
(People builder owns it), so the layer's local fallback list
is the expected target unless a test supplies a stub demo
carrying the list.
"""
from world_sim.neutral_gen import (
    TOWN_IRON,
)

from world_sim.demographics import COHORTS, TownCohorts
from world_sim.population_groups import PopulationGroup
from world_sim.security import RadicalGroup, SUPPRESSED_SIZE
from world_sim.security_forces import Force, SecurityForcesWorld
from world_sim.war import (
    WarLayer,
    combat_power,
    split_cohorts,
    split_killed_broken,
)


# ---------------------------------------------------------------- stubs
class StubDemo:
    """Demographics stand-in. With pending_war_deaths present it
    mimics the People builder's queue; without it the layer
    must fall back to its local list."""

    def __init__(self, with_queue=True):
        self.settlement_cohorts = {}
        if with_queue:
            self.pending_war_deaths = []


class StubSec:
    def __init__(self, demo=None):
        self.day = 1
        self.forces = {}
        self.events = []
        self.cw = None
        self.war_parent_groups = []
        self.war_replacement_group_ids = set()
        self.demo = demo if demo is not None else StubDemo()
        self.cohorts = {}

    def _place_population(self, town):
        return 10000.0


def police(town=TOWN_IRON, trained=16.0, force_id=f"police_{TOWN_IRON.lower()}"):
    """Police force with exact effectiveness: trained 16 x 0.85
    quality x 0.90 loyalty x 0.90 equipment = 11.016; patrol =
    11.016 x 0.25 = 2.754."""
    return Force(force_id=force_id, kind="police", town=town,
                 target_staff=40.0, status="operating",
                 trained=trained, loyalty=0.90, readiness=0.65,
                 equipment_condition=0.90, has_base=True,
                 cash=2000.0,
                 stocks={"food": 500.0, "fuel": 500.0,
                         "equipment": 500.0, "vehicles": 5.0,
                         "uniforms": 100.0, "consumables": 100.0},
                 consumed={})


def insurgent(size=10.0, support=0.5, secrecy=0.6, location=TOWN_IRON,
              entity_id="rad_1", parent_ids=None):
    return RadicalGroup(entity_id=entity_id, name="cell",
                        kind="insurgent", size=size, secrecy=secrecy,
                        support=support, location=location,
                        parent_ids=parent_ids or ["g1"])


def lone(size=1.0, secrecy=0.3672, location=TOWN_IRON,
         entity_id="rad_lone", parent_ids=None):
    return RadicalGroup(entity_id=entity_id, name="actor",
                        kind="lone_actor", size=size, secrecy=secrecy,
                        support=0.3, location=location,
                        parent_ids=parent_ids or ["g1"])


def parent(size=100.0, grievance=0.9, cohesion=0.8, resentment=0.7,
           status="displaced", entity_id="g1"):
    return PopulationGroup(entity_id=entity_id, name="parent",
                           size=size, grievance=grievance,
                           cohesion=cohesion, location=TOWN_IRON,
                           resentment=resentment, status=status)


# ---------------------------------------------------------------- pure
def test_combat_power_formula():
    assert combat_power(10.0, 1.25, 1.0) == 12.5
    assert combat_power(10.0, 1.0, 0.75) == 7.5


def test_combat_power_morale_slot_behaviour_neutral():
    # Design §15 slot: default morale 1.0 leaves §2 values
    # untouched; an explicit morale multiplies independently.
    assert combat_power(10.0, 1.25, 1.0) == 12.5
    assert combat_power(10.0, 1.25, 1.0, morale=1.0) == 12.5
    assert combat_power(10.0, 1.25, 1.0, morale=0.8) == 10.0
    assert combat_power(10.0, 1.25, 1.0, morale=1.1) == 13.75


def test_engagement_records_morale_slot_defaults():
    sec = StubSec()
    f = police()
    sec.forces[f.force_id] = f
    layer = WarLayer()
    r = insurgent(size=10.0, support=0.0, secrecy=0.6)
    layer._shootout(sec, r, f, "arrest", 1, f.patrol_effectiveness())
    eng = layer.engagements[0]
    assert eng.morale_a_start == 1.0
    assert eng.morale_b_start == 1.0
    # Morale build: start fields still read 1.0 (fresh force),
    # but end fields now move -- this contested shootout costs
    # the force 2.0 losses over engaged stock 16.0, so the
    # casualty delta is -0.30 x (2.0 / 16.0) = -0.0375.
    # (Audit §16 item M-C6: end fields exist; Stage A's
    # "always 1.0" reading held only while morale never
    # moved.) Radical side carries no morale (§15.1).
    assert eng.morale_a_end == 1.0
    assert eng.morale_b_end == 0.9625


def test_split_killed_broken_skirmish_ratio():
    killed, broken = split_killed_broken(10.0, 0.40)
    assert (killed, broken) == (4.0, 6.0)


def test_split_killed_broken_shootout_ratio():
    killed, broken = split_killed_broken(2.0, 0.5)
    assert (killed, broken) == (1.0, 1.0)


def test_split_cohorts_waterfall_with_counts():
    counts = {"prime_working": 30.0, "older_working": 20.0,
              "young_working": 1000.0, "children": 500.0,
              "elderly": 500.0}
    out = split_cohorts(100.0, counts)
    assert out == {"prime_working": 30.0, "older_working": 20.0,
                   "young_working": 50.0}


def test_split_cohorts_uses_real_cohort_names_only():
    out = split_cohorts(5.0, None)
    assert set(out) <= set(COHORTS)
    assert out == {"prime_working": 5.0}


# ---------------------------------------------------------------- band
def test_shootout_band_low_edge_inclusive():
    # Morale build (Q-M9 recommended reading, audit M-C4):
    # the band is now CP-based, not effectiveness-based.
    # Patrol CP = 2.754 x 1.25 (home defender) x 1.0 x 1.0
    # morale = 3.4425; band = 1.7212..6.885. Lone eff =
    # 15 x 0.1148 = 1.722, just inside the low edge.
    sec = StubSec()
    f = police()
    sec.forces[f.force_id] = f
    layer = WarLayer()
    r = lone(secrecy=0.1148)
    layer._shootout(sec, r, f, "arrest", 1, f.patrol_effectiveness())
    assert len(layer.engagements) == 1
    eng = layer.engagements[0]
    assert eng.band_low == 1.7212
    assert eng.capability == 1.722
    assert eng.contact_effectiveness == 2.754


def test_shootout_band_just_below_low_edge_no_engagement():
    sec = StubSec()
    f = police()
    sec.forces[f.force_id] = f
    layer = WarLayer()
    r = lone(secrecy=0.1147)  # eff 1.7205 < 1.7212
    layer._shootout(sec, r, f, "arrest", 1, f.patrol_effectiveness())
    assert layer.engagements == []


def test_shootout_band_high_edge_inclusive():
    # High edge 6.885. Lone eff = 15 x 0.4590 = 6.885.
    sec = StubSec()
    f = police()
    sec.forces[f.force_id] = f
    layer = WarLayer()
    r = lone(secrecy=0.4590)
    layer._shootout(sec, r, f, "arrest", 1, f.patrol_effectiveness())
    assert len(layer.engagements) == 1
    eng = layer.engagements[0]
    assert eng.band_high == 6.885
    assert eng.end_kind == "escaped"  # ratio 6.885/3.4425 = 2.0 > 1.5


def test_shootout_band_just_above_high_edge_no_engagement():
    sec = StubSec()
    f = police()
    sec.forces[f.force_id] = f
    layer = WarLayer()
    r = lone(secrecy=0.4591)  # eff 6.8865 > 6.885
    layer._shootout(sec, r, f, "arrest", 1, f.patrol_effectiveness())
    assert layer.engagements == []


def test_shootout_contested_losses_replace_response_reduction():
    # Audit C4: losses REPLACE the arrest 0.35 reduction.
    # Size 10 -> 8 after contested losses, NOT 8 x 0.65.
    sec = StubSec()
    f = police()
    sec.forces[f.force_id] = f
    layer = WarLayer()
    # eff: cap 10 x (0.4+0.1) = 5.0, x (0.5+0.6) = 5.5 in band;
    # ratio 5.5 / 3.4425 = 1.598... wait: CP_b = patrol x 1.25.
    # CP_b = 2.754 x 1.25 = 3.4425; ratio 5.5/3.4425 = 1.598 > 1.5
    # would escape, so use support 0.0: cap 4.0, eff 4.4, ratio 1.278.
    # eff: cap 10 x 0.4 = 4.0, x (0.5+0.6) = 4.4 in band;
    # ratio 4.4 / 3.4425 = 1.278 -> contested.
    r = insurgent(size=10.0, support=0.0, secrecy=0.6)
    layer._shootout(sec, r, f, "arrest", 1, f.patrol_effectiveness())
    assert len(layer.engagements) == 1
    eng = layer.engagements[0]
    assert eng.end_kind == "contested"
    assert eng.killed_a == 1.0 and eng.broken_a == 1.0
    assert eng.killed_b == 1.0 and eng.broken_b == 1.0
    assert r.size == 8.0  # 10 - 2, no 0.35 reduction stacked
    assert f.trained == 14.0
    assert f.broken == 1.0
    assert len(f.broken_entries) == 1


def test_shootout_c1_uses_effective_capability_not_raw():
    # Insurgent secrecy 0.6 makes effective = raw x 1.1.
    sec = StubSec()
    f = police()
    sec.forces[f.force_id] = f
    layer = WarLayer()
    r = insurgent(size=10.0, support=0.0, secrecy=0.6)
    assert r.capability() == 4.0
    assert r.effective_capability() == 4.4
    layer._shootout(sec, r, f, "arrest", 1, f.patrol_effectiveness())
    eng = layer.engagements[0]
    assert eng.capability == 4.4  # effective, never raw
    assert eng.cp_a_start == 4.4


def test_shootout_detained_is_not_killed():
    # Ratio < 0.67: patrol prevails, detained, zero killed/broken.
    # CP band 1.7212..6.885 (Q-M9); lone eff 15 x 0.13 = 1.95
    # is inside it, ratio 1.95/3.4425 = 0.57 < 0.67.
    sec = StubSec()
    f = police()
    sec.forces[f.force_id] = f
    layer = WarLayer()
    r = lone(secrecy=0.13)  # eff 1.95, CP_a 1.95, ratio 0.57
    layer._shootout(sec, r, f, "arrest", 1, f.patrol_effectiveness())
    eng = layer.engagements[0]
    assert eng.end_kind == "suppressed"  # lone 1 x 0.65 = 0.65 < 1
    assert eng.detained_a == 0.35
    assert eng.killed_a == 0.0 and eng.broken_a == 0.0
    assert r.suppressed is True


def test_engagement_record_fields():
    sec = StubSec()
    f = police()
    sec.forces[f.force_id] = f
    layer = WarLayer()
    r = insurgent(size=10.0, support=0.0, secrecy=0.6)
    layer._shootout(sec, r, f, "arrest", 3, f.patrol_effectiveness())
    eng = layer.engagements[0]
    assert eng.scale == "shootout"
    assert eng.day_started == 3
    assert eng.place == TOWN_IRON
    assert eng.side_a == "rad_1" and eng.side_b == f"police_{TOWN_IRON.lower()}"
    assert eng.cp_a_start > 0 and eng.cp_b_start > 0
    assert eng.war_id is None  # Stage A: sub-war only


# ---------------------------------------------------------------- skirmish
def _skirmish_sec():
    sec = StubSec()
    f = police()
    sec.forces[f.force_id] = f
    return sec, f


def test_skirmish_floor_exactly_10_starts():
    sec, f = _skirmish_sec()
    layer = WarLayer()
    # cap 10 x 1.2 = 12.0 -> arrest; eff 12 x 1.1 = 13.2 > patrol.
    r = insurgent(size=10.0, support=0.8, secrecy=0.6)
    layer.radicals[r.entity_id] = r
    sec.day = 1
    layer.step(sec)
    assert len(layer.engagements) == 1
    eng = layer.engagements[0]
    assert eng.scale == "skirmish"
    assert eng.rounds_fought == 1
    # 40/60 split (4-decimal rounding: compare approximately).
    assert abs(eng.killed_a / (eng.killed_a + eng.broken_a) - 0.4) < 0.01
    assert abs(eng.killed_b / (eng.killed_b + eng.broken_b) - 0.4) < 0.01
    # Deployment-pattern cost only (audit C6): 16 staff x $2.
    assert f.deployment_total == 32.0
    assert f.cash == 2000.0 - 32.0


def test_skirmish_floor_below_10_does_not_start():
    sec, f = _skirmish_sec()
    layer = WarLayer()
    r = insurgent(size=9.9, support=0.8, secrecy=0.6)
    layer.radicals[r.entity_id] = r
    sec.day = 1
    layer.step(sec)
    # Below floor: no skirmish; the ladder gives investigate
    # (cap 11.88 < 12), so no shootout either.
    assert layer.engagements == []
    assert layer.active_skirmishes == {}


def test_skirmish_no_demotion_below_floor():
    # Audit C5: a skirmish shrinking below 10 stays a skirmish
    # until suppressed below 5.0.
    sec, f = _skirmish_sec()
    layer = WarLayer()
    r = insurgent(size=10.0, support=0.8, secrecy=0.6)
    layer.radicals[r.entity_id] = r
    sec.day = 1
    layer.step(sec)
    eng = layer.engagements[0]
    assert eng.scale == "skirmish"
    r.size = 8.0  # below floor, above suppression
    sec.day = 2
    layer.step(sec)
    assert layer.active_skirmishes != {}  # still a skirmish
    assert eng.rounds_fought == 2


def test_skirmish_battle_eligible_flag_only_no_merger():
    # Gap W2: size >= 50 sets the flag; the skirmish continues
    # and no battle object or merge is created.
    sec, f = _skirmish_sec()
    layer = WarLayer()
    r = insurgent(size=60.0, support=0.8, secrecy=0.6)
    layer.radicals[r.entity_id] = r
    sec.day = 1
    layer.step(sec)
    eng = layer.engagements[0]
    assert eng.scale == "skirmish"
    assert eng.battle_eligible is True
    assert eng.status == "active"
    assert layer.active_skirmishes != {}


def test_skirmish_displacement_pressure_from_round_7_only():
    sec, f = _skirmish_sec()
    layer = WarLayer()
    r = insurgent(size=60.0, support=0.8, secrecy=0.6)
    layer.radicals[r.entity_id] = r
    sec.day = 1
    layer.step(sec)
    eng = layer.engagements[0]
    assert eng.displaced == 0.0  # round 1
    for day in range(2, 7):
        sec.day = day
        layer.step(sec)
    assert eng.displaced == 0.0  # rounds 2-6
    sec.day = 7
    layer.step(sec)
    assert eng.displaced == 50.0  # 0.005 x 10000, recorded only


def test_skirmish_exhausted_at_14_rounds():
    sec, f = _skirmish_sec()
    layer = WarLayer()
    r = insurgent(size=200.0, support=0.8, secrecy=0.6)
    layer.radicals[r.entity_id] = r
    for day in range(1, 16):
        sec.day = day
        layer.step(sec)
        if layer.engagements and layer.engagements[0].status == "ended":
            break
    eng = layer.engagements[0]
    assert eng.rounds_fought == 14
    assert eng.end_kind == "exhausted"


# ---------------------------------------------------------------- broken
def test_broken_recovery_splits_rejoin_and_desert():
    sec, f = _skirmish_sec()
    layer = WarLayer()
    f.broken = 2.0
    f.broken_entries = [{"count": 2.0, "day": 0}]
    layer.broken_recovery(sec, 6)
    assert f.broken == 2.0  # not yet due
    layer.broken_recovery(sec, 7)
    assert f.broken == 0.0
    assert f.broken_entries == []
    assert sum(c.count for c in f.trainees) == 1  # 50% rejoin
    assert len(layer.displaced_stock) == 1
    assert layer.displaced_stock[0]["count"] == 1.0
    assert layer.displaced_stock[0]["deserter"] is True


# ---------------------------------------------------------------- gap 7
def test_conflict_source_displaced_is_replacement():
    sec = StubSec()
    layer = WarLayer()
    assert layer.conflict_reached_replacement(sec, parent()) is True
    p = parent(status="active")
    assert layer.conflict_reached_replacement(sec, p) is False
    sec.war_replacement_group_ids = {"g1"}
    assert layer.conflict_reached_replacement(sec, p) is True


def test_gap7_formation_fires_in_live_chain_step():
    sec = SecurityForcesWorld(seed=20261024)
    sec.step()  # forms forces
    iron_police = None
    for f in sec.forces.values():
        if f.kind == "police" and f.town == TOWN_IRON:
            iron_police = f
    assert iron_police is not None
    # Make the town police an operating unit so the war layer
    # has a responder (premises/training not yet complete).
    iron_police.status = "operating"
    iron_police.trained = 16.0
    sec.war_parent_groups = [parent()]
    sec.step()
    layer = sec.war_layer
    assert layer is not None
    assert len(layer.radicals) == 1
    radical = next(iter(layer.radicals.values()))
    assert radical.kind == "insurgent"
    # Formed at 25.0 (max(5, 100 x 0.25)), replenished x1.15
    # the same day, minus round-1 skirmish losses: above 25.
    assert radical.size > 25.0
    # Same step: size 25 >= floor + act + police -> skirmish.
    assert len(layer.engagements) >= 1
    assert layer.engagements[0].scale == "skirmish"
    # Casualty records exist. On merged master the People half's
    # DemographicsWorld queue exists, so the war layer routes there
    # (war.py:460 duck-type); the local list is only the fallback
    # when no demo queue is present (as in the Gov&law worktree).
    demo_queue = getattr(getattr(sec, "demo", None), "pending_war_deaths", None)
    records = demo_queue if demo_queue else layer.pending_war_deaths_local
    assert records != []
    for rec in records:
        assert rec["cohort"] in COHORTS
        assert rec["town"] == TOWN_IRON
        assert rec["engagement_id"] == layer.engagements[0].engagement_id


def test_casualty_queue_uses_people_queue_when_present():
    sec = StubSec(demo=StubDemo(with_queue=True))
    f = police()
    sec.forces[f.force_id] = f
    layer = WarLayer()
    r = insurgent(size=10.0, support=0.0, secrecy=0.6)
    layer._shootout(sec, r, f, "arrest", 1, f.patrol_effectiveness())
    assert len(sec.demo.pending_war_deaths) == 2  # 1 killed each side
    assert layer.pending_war_deaths_local == []
    for rec in sec.demo.pending_war_deaths:
        assert rec["cohort"] in COHORTS
        assert rec["count"] == 1.0


def test_casualty_queue_falls_back_without_people_queue():
    sec = StubSec(demo=StubDemo(with_queue=False))
    f = police()
    sec.forces[f.force_id] = f
    layer = WarLayer()
    r = insurgent(size=10.0, support=0.0, secrecy=0.6)
    layer._shootout(sec, r, f, "arrest", 1, f.patrol_effectiveness())
    assert layer.pending_war_deaths_local != []
    assert len(layer.pending_war_deaths_local) == 2


def test_cohort_counts_reads_demo_backbone_cohorts():
    # Q3 attribution fix: _cohort_counts must see the demo's
    # backbone cohorts, not only settlements. Before the fix a
    # backbone town's people were invisible here, split_cohorts
    # fell back to its uncapped waterfall, and deaths were
    # queued against a town with no one alive (LongRun day 1554).
    sec = StubSec()
    tc = TownCohorts(name=TOWN_IRON)
    tc.counts["prime_working"] = 30.0
    tc.counts["young_working"] = 70.0
    sec.demo.cohorts = {TOWN_IRON: tc}
    layer = WarLayer()
    assert layer._cohort_counts(sec, TOWN_IRON) == {
        "children": 0.0, "elderly": 0.0, "older_working": 0.0,
        "prime_working": 30.0, "young_working": 70.0}


def test_emit_casualties_queues_nothing_for_zero_population_town():
    # Day-1554 shape at emit time: a zero-population backbone
    # town attributes no deaths, because the split caps every
    # cohort at 0. Nothing is queued, nothing is invented.
    sec = StubSec()
    tc = TownCohorts(name=TOWN_IRON)
    sec.demo.cohorts = {TOWN_IRON: tc}
    layer = WarLayer()
    layer.emit_casualties(sec, TOWN_IRON, 0.0016, "eng_2785", 1554)
    assert sec.demo.pending_war_deaths == []
    assert layer.pending_war_deaths_local == []


def test_emit_casualties_caps_at_live_population():
    # A readable town caps the queued total at its live
    # population: 100 killed against 30 living people queues 30.
    sec = StubSec()
    tc = TownCohorts(name=TOWN_IRON)
    tc.counts["prime_working"] = 30.0
    sec.demo.cohorts = {TOWN_IRON: tc}
    layer = WarLayer()
    layer.emit_casualties(sec, TOWN_IRON, 100.0, "eng_q3", 1)
    total = sum(r["count"] for r in sec.demo.pending_war_deaths)
    assert total == 30.0
    assert layer.pending_war_deaths_local == []


def test_war_step_noop_without_parents_or_radicals():
    sec = SecurityForcesWorld(seed=20261024)
    sec.step()
    assert sec.war_layer is not None
    assert sec.war_layer.radicals == {}
    assert sec.war_layer.engagements == []
    assert sec.forces != {}  # existing behaviour unchanged


def test_lone_actor_formation_and_cooldown():
    sec = StubSec()
    layer = WarLayer()
    # Isolated route: effective >= 0.90, resentment >= 0.65,
    # cohesion <= 0.40. Parent size 1, grievance 0.9, cohesion
    # 0.3, resentment 0.7 -> lone size 1.
    p = parent(size=1.0, grievance=0.9, cohesion=0.3,
               resentment=0.7, status="active")
    sec.war_parent_groups = [p]
    sec.day = 1
    layer.formation_pass(sec, 1)
    assert len(layer.radicals) == 1
    assert next(iter(layer.radicals.values())).kind == "lone_actor"
    # Cooldown: no second lone actor within 5 days.
    sec.day = 2
    layer.formation_pass(sec, 2)
    assert len(layer.radicals) == 1

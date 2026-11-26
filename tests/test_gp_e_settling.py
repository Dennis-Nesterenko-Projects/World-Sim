"""GP-E settling tests (register 5328-5337): bargaining (GP4) +
experience (GP11, re-framed) + first-strike + trajectory (GP8) +
termination (Q7).

Harness: the GP-A/GP-D BorderCoreWorld two-country harness, 360 days,
both seeds (20261024 + 20261025), wrapped in HouseholdCashWorld. The
canonical runner is inert here by construction (<2 registry entries),
so the canonical md5 cannot move through this path. Constructed
decisive cases (GP-B precedent) on live code settle what the live
harness cannot reach: a non-zero stake (appended settlement), a
reject (strong recipient force), the first-strike branch flip, and
the ceasefire breach (rigged breach days).

GP11 target registry: experience (R6). Writer record_combat_experience
fires at engagement end (shootout via _finish_shootout_morale,
skirmish via the end block); reader experience_mitigation cuts the
force's skirmish losses. Surrenders were considered and rejected:
its line_cut input has no live supplier (no live sieges).
"""
from world_sim.border_core import BorderCoreWorld
from world_sim.country_registry import generate_second_entry
from world_sim.governments import GP_E_INITIATION_MARGIN
from world_sim.household_cash import HouseholdCashWorld
from world_sim.neutral_gen import TOWN_IRON
from world_sim.security import RadicalGroup
from world_sim.security_forces import Force
from world_sim.war import (
    ATTACKER_POSTURE,
    DEFENDER_POSTURE,
    GP_E_FIRST_STRIKE_BONUS,
    PEACE_VIOLATION_DAYS,
    SKIRMISH_DAILY_LOSS_CAP_SHARE,
    SKIRMISH_INTENSITY,
    SKIRMISH_KILLED_SHARE,
    WarLayer,
    combat_power,
    declare_civil_war,
    record_combat_experience,
    split_killed_broken,
)

SEED_A = 20261024
SEED_B = 20261025


# ---------------------------------------------------------------- harness
def _harness(seed):
    """(border world, HouseholdCashWorld wrap, GovernmentsWorld)."""
    world = BorderCoreWorld(seed, countries=[generate_second_entry(seed)])
    hcw = HouseholdCashWorld(base=world)
    govw = world.base._find_obj("GovernmentsWorld")
    return world, hcw, govw


def _countries(govw):
    return [e.country_id for e in govw._registry().entries_in_order()]


def _layer_setup(seed):
    """Harness + the harness's own SecurityForcesWorld, given the live
    WarLayer _step_war would create (GP-D _gp3_setup pattern)."""
    world, hcw, govw = _harness(seed)
    sec = govw.unified._find_outer_world("SecurityForcesWorld")
    assert sec is not None, "harness has no SecurityForcesWorld"
    sec.war_layer = WarLayer()
    return world, hcw, govw, sec


def _rig_tension(world, govw, a, b, day=5):
    govw.day = day
    world._ensure_tension_state()
    world.tension_levels[(a, b)] = 0.9


def _add_settlement(world, a, b, day=5, value=1000.0):
    world.settlements.append(
        {"day": day, "value_dollars": value, "direction": (a, b)})


class StubDemo:
    def __init__(self):
        self.settlement_cohorts = {}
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


def _police(town=TOWN_IRON, trained=16.0,
            force_id=f"police_{TOWN_IRON.lower()}"):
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


def _insurgent(size=10.0, support=0.5, secrecy=0.6, location=TOWN_IRON,
               entity_id="rad_1", parent_ids=None):
    return RadicalGroup(entity_id=entity_id, name="cell",
                        kind="insurgent", size=size, secrecy=secrecy,
                        support=support, location=location,
                        parent_ids=parent_ids or ["g1"])


# ---------------------------------------------------------------- GP4
def test_gp4_propose_creates_pending_offer_both_seeds():
    """GP4/Q1: the filed treaty trigger re-firing on a live treaty
    proposes one pending offer (dyad + terms + day)."""
    for seed in (SEED_A, SEED_B):
        world, _hcw, govw, sec = _layer_setup(seed)
        a, b = _countries(govw)
        _add_settlement(world, a, b, day=5, value=1000.0)
        _rig_tension(world, govw, a, b, day=5)
        govw._step_posture_and_treaties()
        offers = [o for o in govw.offers if o.dyad == (a, b)]
        assert len(offers) == 1, (seed, offers)
        o = offers[0]
        assert o.kind == "propose"
        assert o.day_sent == 5 and o.day_delivered == 6
        row = govw.posture_for(a, b)
        assert o.stake_share == round(row.p, 6)
        assert o.side_payment == round(1000.0 * GP_E_INITIATION_MARGIN, 2)
        assert o.side_payment == 50.0
        assert o.sender_actor == a
        assert o.content_id.startswith(f"bargain:5:{a}:{b}:")
        assert o.provenance == f"GovernmentsWorld:{a}:5"
        assert len(sec.war_layer.war_rounds.power_trajectories) >= 2


def test_gp4_accept_applies_settlement_and_ends_war_both_seeds():
    """GP4/Q1+Q2+Q7: on the delivery day the recipient accepts (its
    war payoff does not beat the deal by the margin); the accept
    writes the settlement terms into the live treaty field by field
    and ends the active skirmish with end_kind 'settled'."""
    for seed in (SEED_A, SEED_B):
        world, _hcw, govw, sec = _layer_setup(seed)
        layer = sec.war_layer
        a, b = _countries(govw)
        entries = govw._registry().entries_in_order()
        town_a = entries[0].towns[0]
        # Live skirmish in a's first town (starts on the step).
        f = _police(town=town_a)
        sec.forces[f.force_id] = f
        r = _insurgent(size=10.0, support=0.8, secrecy=0.6,
                       location=town_a)
        layer.radicals[r.entity_id] = r
        sec.day = 5
        layer.step(sec)
        assert len(layer.engagements) == 1
        eng = layer.engagements[0]
        assert eng.scale == "skirmish" and eng.status == "active"
        _add_settlement(world, a, b, day=5, value=1000.0)
        _rig_tension(world, govw, a, b, day=5)
        govw._step_posture_and_treaties()
        offers = [o for o in govw.offers if o.dyad == (a, b)]
        assert len(offers) == 1 and offers[0].kind == "propose"
        govw.day = 6
        govw._step_posture_and_treaties()
        assert offers[0].kind == "accept", (seed, offers[0])
        treaty = govw.treaty_for(a, b)
        assert treaty is not None
        assert treaty.terms["stake_share"] == offers[0].stake_share
        assert treaty.terms["side_payment"] == 50.0
        assert eng.status == "ended"
        assert eng.end_kind == "settled"
        assert eng.day_ended == 6


def test_gp4_reject_leaves_engagement_advancing_both_seeds():
    """GP4/Q1: the recipient rejects when its war payoff beats the
    deal by the margin (a strong force in b's towns); the skirmish
    stays active and advances one more round the next day."""
    for seed in (SEED_A, SEED_B):
        world, _hcw, govw, sec = _layer_setup(seed)
        layer = sec.war_layer
        a, b = _countries(govw)
        entries = govw._registry().entries_in_order()
        town_a, town_b = entries[0].towns[0], entries[1].towns[0]
        # Weak force in a's town (fights the skirmish), strong force
        # in b's towns (lifts b's projected power share).
        f_a = _police(town=town_a)
        sec.forces[f_a.force_id] = f_a
        f_b = _police(town=town_b, trained=100.0,
                      force_id="police_strong")
        sec.forces[f_b.force_id] = f_b
        r = _insurgent(size=10.0, support=0.8, secrecy=0.6,
                       location=town_a)
        layer.radicals[r.entity_id] = r
        sec.day = 5
        layer.step(sec)
        eng = layer.engagements[0]
        assert eng.scale == "skirmish" and eng.status == "active"
        assert eng.rounds_fought == 1
        _add_settlement(world, a, b, day=5, value=1000.0)
        _rig_tension(world, govw, a, b, day=5)
        govw._step_posture_and_treaties()
        offers = [o for o in govw.offers if o.dyad == (a, b)]
        assert len(offers) == 1 and offers[0].kind == "propose"
        govw.day = 6
        govw._step_posture_and_treaties()
        assert offers[0].kind == "reject", (seed, offers[0])
        assert eng.status == "active"
        sec.day = 7
        layer.step(sec)
        assert eng.status == "active"
        assert eng.rounds_fought == 2


def test_gp4_accept_vs_reject_diverge_both_seeds():
    """GP4: accept vs reject diverge on the engagement status field
    (ended/settled vs active) under the same setup, differing only
    in the recipient's force strength."""
    for seed in (SEED_A, SEED_B):
        statuses = []
        for strong_b in (False, True):
            world, _hcw, govw, sec = _layer_setup(seed)
            layer = sec.war_layer
            a, b = _countries(govw)
            entries = govw._registry().entries_in_order()
            town_a, town_b = entries[0].towns[0], entries[1].towns[0]
            f_a = _police(town=town_a)
            sec.forces[f_a.force_id] = f_a
            if strong_b:
                f_b = _police(town=town_b, trained=100.0,
                              force_id="police_strong")
                sec.forces[f_b.force_id] = f_b
            r = _insurgent(size=10.0, support=0.8, secrecy=0.6,
                           location=town_a)
            layer.radicals[r.entity_id] = r
            sec.day = 5
            layer.step(sec)
            eng = layer.engagements[0]
            _add_settlement(world, a, b, day=5, value=1000.0)
            _rig_tension(world, govw, a, b, day=5)
            govw._step_posture_and_treaties()
            govw.day = 6
            govw._step_posture_and_treaties()
            statuses.append((govw.offers[0].kind, eng.status,
                             eng.end_kind))
        assert statuses[0] == ("accept", "ended", "settled"), (
            seed, statuses)
        assert statuses[1][0] == "reject" and statuses[1][1] == "active", (
            seed, statuses)
        assert statuses[0][1] != statuses[1][1]


# ---------------------------------------------------------------- GP11
def test_gp11_experience_writer_fires_on_live_path():
    """GP11 (re-framed): one live shootout via WarLayer.step writes
    exactly one experience record (battles_survived 1, 0.05).
    Insurgent cap 12.35 (arrest), size 9.5 (no skirmish), eff 6.79
    in the band, ratio 1.97 -> escaped."""
    sec = StubSec()
    f = _police()
    sec.forces[f.force_id] = f
    layer = WarLayer()
    r = _insurgent(size=9.5, support=0.9, secrecy=0.05)
    assert r.capability() == 12.35
    assert r.effective_capability() == 6.7925
    layer.radicals[r.entity_id] = r
    sec.day = 1
    layer.step(sec)
    assert len(layer.engagements) == 1
    assert layer.engagements[0].scale == "shootout"
    exp = layer.war_rounds.experience
    assert len(exp) == 1, exp
    assert exp[0].force_id == f.force_id
    assert exp[0].battles_survived == 1
    assert exp[0].experience == 0.05


def test_gp11_experience_registry_grows_by_one_per_engagement():
    """GP11: two live shootouts write exactly two records; the
    second accumulates (battles_survived 2, experience 0.10). The
    first radical is suppressed after day 1 so it does not fight
    again on day 2."""
    sec = StubSec()
    f = _police()
    sec.forces[f.force_id] = f
    layer = WarLayer()
    r1 = _insurgent(size=9.5, support=0.9, secrecy=0.05,
                    entity_id="rad_1")
    layer.radicals[r1.entity_id] = r1
    sec.day = 1
    layer.step(sec)
    assert len(layer.war_rounds.experience) == 1
    r1.suppressed = True
    r2 = _insurgent(size=9.5, support=0.9, secrecy=0.05,
                    entity_id="rad_2")
    layer.radicals[r2.entity_id] = r2
    sec.day = 2
    layer.step(sec)
    exp = layer.war_rounds.experience
    assert len(exp) == 2, exp
    assert exp[0].battles_survived == 1
    assert exp[0].experience == 0.05
    assert exp[1].battles_survived == 2
    assert exp[1].experience == 0.10


def test_gp11_experience_mitigates_losses_on_vs_off():
    """GP11: the reader changes an outcome. Two identical round-1
    skirmishes, one force with a prior experience record (0.05) and
    one without: the veteran's killed_b is 5% lower (the filed
    mitigation), the rookie's is unmitigated."""
    results = []
    for veteran in (False, True):
        sec = StubSec()
        f = _police()
        sec.forces[f.force_id] = f
        layer = WarLayer()
        if veteran:
            record_combat_experience(layer, f.force_id, True)
        r = _insurgent(size=10.0, support=0.8, secrecy=0.6)
        layer.radicals[r.entity_id] = r
        sec.day = 1
        layer.step(sec)
        eng = layer.engagements[0]
        assert eng.scale == "skirmish" and eng.rounds_fought == 1
        results.append(eng.killed_b)
    rookie, veteran = results
    assert veteran < rookie
    assert abs(veteran / rookie - 0.95) < 1e-3, results


# ---------------------------------------------------------------- GP8
def test_gp8_first_strike_bonus_flips_shootout_branch(monkeypatch):
    """GP8/Q5: the bonus flips the shootout branch. Insurgent eff
    4.95 vs patrol CP 3.4425: ratio 1.438 contested without the
    bonus, 1.582 escaped with it. cp_a_start keeps the base power."""
    sec = StubSec()
    f = _police()
    sec.forces[f.force_id] = f
    layer = WarLayer()
    # Bonus OFF (monkeypatched to 1.0): contested.
    r = _insurgent(size=10.0, support=0.05, secrecy=0.6)
    assert r.effective_capability() == 4.95
    monkeypatch.setattr(
        "world_sim.war.GP_E_FIRST_STRIKE_BONUS", 1.0)
    layer._shootout(sec, r, f, "arrest", 1, f.patrol_effectiveness())
    eng = layer.engagements[0]
    assert eng.end_kind == "contested"
    assert eng.first_strike_bonus == 1.0
    assert eng.cp_a_start == 4.95
    # Bonus ON (filed 1.10): escaped.
    monkeypatch.setattr(
        "world_sim.war.GP_E_FIRST_STRIKE_BONUS",
        GP_E_FIRST_STRIKE_BONUS)
    layer2 = WarLayer()
    r2 = _insurgent(size=10.0, support=0.05, secrecy=0.6)
    layer2._shootout(sec, r2, f, "arrest", 1, f.patrol_effectiveness())
    eng2 = layer2.engagements[0]
    assert eng2.end_kind == "escaped"
    assert eng2.first_strike_bonus == GP_E_FIRST_STRIKE_BONUS
    assert eng2.cp_a_start == 4.95


def test_gp8_bonus_first_round_only_skirmish():
    """GP8/Q5: the bonus applies on round 1 only. Round-1 killed_b
    matches the bonussed loss formula (from the pre-round state);
    the round-2 increment matches the unbonussed formula computed
    from the post-round-1 state."""
    sec = StubSec()
    f = _police()
    sec.forces[f.force_id] = f
    layer = WarLayer()
    r = _insurgent(size=10.0, support=0.8, secrecy=0.6)
    layer.radicals[r.entity_id] = r
    # Round 1 expectation (bonus on), from the pre-round state.
    cp_a = combat_power(r.effective_capability(), ATTACKER_POSTURE,
                        1.0, 1.0)
    cp_b = combat_power(f.effectiveness(), DEFENDER_POSTURE, 1.0, 1.0)
    stock_b = float(f.trained)
    total = cp_a * GP_E_FIRST_STRIKE_BONUS + cp_b
    loss_b = min(SKIRMISH_INTENSITY * cp_a * GP_E_FIRST_STRIKE_BONUS
                 / total * stock_b,
                 SKIRMISH_DAILY_LOSS_CAP_SHARE * stock_b)
    want_killed_b, _ = split_killed_broken(loss_b, SKIRMISH_KILLED_SHARE)
    sec.day = 1
    layer.step(sec)
    eng = layer.engagements[0]
    assert eng.scale == "skirmish"
    assert eng.rounds_fought == 1
    assert eng.first_strike_bonus == GP_E_FIRST_STRIKE_BONUS
    assert eng.killed_b == want_killed_b, (eng.killed_b, want_killed_b)
    # Round 2 expectation (bonus off), from the post-round-1 state.
    k1 = eng.killed_b
    cp_a2 = combat_power(r.effective_capability(), ATTACKER_POSTURE,
                         1.0, 1.0)
    cp_b2 = combat_power(f.effectiveness(), DEFENDER_POSTURE, 1.0, 1.0)
    stock_b2 = float(f.trained)
    total2 = cp_a2 + cp_b2
    loss_b2 = min(SKIRMISH_INTENSITY * cp_a2 / total2 * stock_b2,
                  SKIRMISH_DAILY_LOSS_CAP_SHARE * stock_b2)
    want_killed_b2, _ = split_killed_broken(loss_b2, SKIRMISH_KILLED_SHARE)
    sec.day = 2
    layer.step(sec)
    assert eng.rounds_fought == 2
    assert eng.killed_b - k1 == want_killed_b2, (
        eng.killed_b - k1, want_killed_b2)


def test_gp8_trajectory_up_vs_down_changes_initiation_both_seeds():
    """GP8/Q6: the trajectory direction changes the initiation
    outcome. A strong force in a's towns lifts a's projected share
    above the treaty share by the margin -> declare_war fires
    (cost 240.0 on staff 4.0, treasury -300.0 with the demand);
    the reverse force balance -> no initiation, treasury -60.0."""
    for seed in (SEED_A, SEED_B):
        outcomes = []
        for strong_a in (True, False):
            world, hcw, govw, sec = _layer_setup(seed)
            layer = sec.war_layer
            a, b = _countries(govw)
            entries = govw._registry().entries_in_order()
            town_a, town_b = entries[0].towns[0], entries[1].towns[0]
            f_a = _police(town=town_a, trained=100.0 if strong_a else 16.0,
                          force_id="police_a")
            f_b = _police(town=town_b, trained=16.0 if strong_a else 100.0,
                          force_id="police_b")
            sec.forces[f_a.force_id] = f_a
            sec.forces[f_b.force_id] = f_b
            gov_a = govw.governments[entries[0].government_id]
            gov_a.staff = 4.0
            t0 = gov_a.treasury
            _rig_tension(world, govw, a, b, day=5)
            govw._step_posture_and_treaties()
            traj = [r for r in layer.war_rounds.power_trajectories
                    if r.dyad == (a, b)]
            assert len(traj) == 1, (seed, traj)
            outcomes.append((
                len(layer.war_rounds.declaration_costs),
                round(t0 - gov_a.treasury, 4),
                traj[0].share_a))
        costs_on, drop_on, share_on = outcomes[0]
        costs_off, drop_off, share_off = outcomes[1]
        assert share_on > share_off
        assert costs_on == 1 and drop_on == 300.0, outcomes
        assert costs_off == 0 and drop_off == 60.0, outcomes


# ---------------------------------------------------------------- Q7
def test_gp7_termination_ceasefire_on_suppressed_insurgent():
    """Q7: a CivilWar in stage 'war' whose insurgent is suppressed
    ends in a ceasefire on the next WarLayer.step; no violation row."""
    sec = StubSec()
    layer = WarLayer()
    r = _insurgent(size=10.0, support=0.5, secrecy=0.6)
    r.suppressed = True
    layer.radicals[r.entity_id] = r
    cw = declare_civil_war(layer, "country_a", r.entity_id, ["aim"])
    cw.stage = "war"
    sec.day = 3
    layer.step(sec)
    assert cw.stage == "ceasefire"
    assert layer.war_rounds.peace_violations == []


def test_gp7_termination_frozen_on_breach():
    """Q7 (constructed decisive case): a CivilWar in stage
    'ceasefire' whose insurgent acts again accrues breach days and
    freezes at the filed threshold (7), filing one violated row."""
    sec = StubSec()
    layer = WarLayer()
    r = _insurgent(size=10.0, support=0.5, secrecy=0.6)
    r.acts = 1  # acted after the ceasefire
    layer.radicals[r.entity_id] = r
    cw = declare_civil_war(layer, "country_a", r.entity_id, ["aim"])
    cw.stage = "ceasefire"
    war_id = f"country_a:{r.entity_id}"
    layer._gp_e_ceasefire_acts[war_id] = 0
    layer._gp_e_breach_days[war_id] = [1, 2, 3, 4, 5, 6]
    sec.day = 7
    layer.step(sec)
    assert cw.stage == "frozen"
    viols = layer.war_rounds.peace_violations
    assert len(viols) == 1, viols
    assert viols[0].war_id == war_id
    assert viols[0].term == "ceasefire"
    assert viols[0].broken_days == PEACE_VIOLATION_DAYS
    assert viols[0].violated is True

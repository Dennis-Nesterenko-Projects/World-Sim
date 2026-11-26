"""GP-F settling tests (register 5358-5367): dyadic sanction (GP14)
+ per-dyad reputation (GP19) + radical-act leak (GP20).

Harness: the GP-A/GP-D/GP-E BorderCoreWorld two-country harness,
360 days, both seeds (20261024 + 20261025), wrapped in
HouseholdCashWorld so the F3 ledger is reachable from the sanction
writer. The canonical runner is inert here by construction (<2
registry entries), so the canonical md5 cannot move through this
path. Constructed decisive cases (GP-B precedent) on live code
settle what the live harness cannot reach: the violation (the live
harness peaks at 2 trailing-7 breach days), the sanction reader on
the second-entry importer (no factions: the normal tariff path never
moves its rates), and the leak (the canonical runner attaches no
graph).

Q7 (register :1304) applies to all three: each settling check shows
an OUTCOME change, not a score delta alone. GP19's reader flips a
permit DECISION; GP14's reader forces a trade move; GP20 names the
decision its belief reader changes (the actor packet's beliefs, read
by ContextRetriever.build into the decision packet — the leak moves
the packet from empty to containing the act belief).
"""
from types import SimpleNamespace

from world_sim.border_core import BorderCoreWorld
from world_sim.cash_debit import EDGE_TREASURY_TO_MOBILISATION
from world_sim.country_registry import generate_second_entry
from world_sim.governments import (
    GP_D_ALLIANCE_RELIABILITY_ABANDON_STEP,
    GP_D_ALLIANCE_RELIABILITY_FLOOR,
    GP_D_ALLIANCE_RELIABILITY_HONOUR_STEP,
    GP_D_ALLIANCE_RELIABILITY_INITIAL,
    GP_D_MOBILISATION_RATE,
    GP_D_VIOLATION_REPUTATION_DECREMENT,
    RoutedPermit,
    TreatyRecord,
)
from world_sim.household_cash import HouseholdCashWorld
from world_sim.neutral_gen import TOWN_IRON
from world_sim.security import RadicalGroup
from world_sim.security_forces import Force
from world_sim.war import (
    DECLARATION_FIRST_MONTH_DAYS,
    DEFENDER_POSTURE,
    LINE_HOME,
    PEACE_VIOLATION_DAYS,
    WarLayer,
    combat_power,
    form_alliance,
)
from world_sim.core.graphs import InformationGraph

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


def _gp3_accord(govw, a, b):
    govw.treaties.append(TreatyRecord(
        parties=(a, b), kind="accord",
        terms={"stake_share": 0.5, "side_payment": 0.0},
        formed_day=1, tension_at_formation=0.6,
        p_at_formation=0.5, c_at_formation=0.4))


def _rig_tension(world, govw, a, b, day=5):
    govw.day = day
    world._ensure_tension_state()
    world.tension_levels[(a, b)] = 0.9


def _add_settlement(world, a, b, day=5, value=1000.0):
    world.settlements.append(
        {"day": day, "value_dollars": value, "direction": (a, b)})


def _mobilisation_rows(hcw):
    return [r for r in hcw.ledger.debit_rows
            if r["edge"] == EDGE_TREASURY_TO_MOBILISATION]


def _ref_app():
    return RoutedPermit(
        "ref", "Reference High-risk Site", (TOWN_IRON,),
        "town_facility", "metal", "Metal", 0.30, 25.0, 2.6,
        submitted_day=0, decision_day=0)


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


def _insurgent(size=9.5, support=0.9, secrecy=0.05, location=TOWN_IRON,
               entity_id="rad_1", parent_ids=None):
    return RadicalGroup(entity_id=entity_id, name="cell",
                        kind="insurgent", size=size, secrecy=secrecy,
                        support=support, location=location,
                        parent_ids=parent_ids or ["g1"])


# ---------------------------------------------------------------- GP14
def test_gp14_impose_on_violation_both_seeds():
    """GP14/Q1+Q3 (constructed decisive case -- the live harness
    peaks at 2 trailing-7 breach days): seven tariff-up days in the
    window write one dyadic sanction (sender, target, sender cost,
    target cost, compliance condition) with an F3 row for the sender
    cost; six days write none."""
    for seed in (SEED_A, SEED_B):
        world, hcw, govw, sec = _layer_setup(seed)
        a, b = _countries(govw)
        entries = govw._registry().entries_in_order()
        _gp3_accord(govw, a, b)
        gov_a = govw.governments[entries[0].government_id]
        gov_a.staff = 4.0
        govw.day = 10
        _add_settlement(world, a, b, day=5, value=1000.0)
        for d in range(4, 10):
            world.tariff_moves.append({
                "day": d, "country": b, "good": "grain",
                "direction": "up"})
        govw._step_posture_and_treaties()
        assert govw.sanctions == [], (seed, govw.sanctions)
        assert sec.war_layer.war_rounds.peace_violations == []
        world.tariff_moves.append({
            "day": 10, "country": b, "good": "grain",
            "direction": "up"})
        govw._step_posture_and_treaties()
        assert len(sec.war_layer.war_rounds.peace_violations) == 1
        assert len(govw.sanctions) == 1, (seed, govw.sanctions)
        s = govw.sanctions[0]
        assert s.dyad == (a, b)
        assert s.day == 10
        assert s.sender_cost == (4.0 * GP_D_MOBILISATION_RATE
                                 * DECLARATION_FIRST_MONTH_DAYS)
        assert s.sender_cost == 60.0
        assert s.target_cost == 50.0  # 1000.0 trade x one 0.05 step
        assert s.compliance_condition == "tariff_up"
        assert s.broken_days == PEACE_VIOLATION_DAYS
        assert s.status == "active"
        assert s.day_lifted is None
        assert set(s.terms) >= {"stake_share", "side_payment",
                                "tariff_up"}
        assert s.sender_actor == a
        assert s.content_id == f"sanction:10:{a}:{b}:1"
        assert s.provenance == f"GovernmentsWorld:{a}:10"
        rows = _mobilisation_rows(hcw)
        assert len(rows) == 1 and rows[0]["amount"] == 60.0, (
            seed, rows)
        assert rows[0]["town"] == a
        assert rows[0]["identity_gap"] <= 1e-6
        # One sanction per episode: a third step writes no second.
        govw._step_posture_and_treaties()
        assert len(govw.sanctions) == 1, (seed, govw.sanctions)


def test_gp14_trade_blocking_reader_second_entry():
    """GP14/Q2: the sanction block forces the second-entry
    importer's tariffs up one step on every good even though it has
    no factions (the normal path never moves its rates: they start
    at 0 and stay 0 without a sanction). The moves are logged with
    the sanction's content id."""
    world, hcw, govw, sec = _layer_setup(SEED_A)
    a, b = _countries(govw)
    entries = govw._registry().entries_in_order()
    _gp3_accord(govw, b, a)
    gov_b = govw.governments[entries[1].government_id]
    gov_b.staff = 4.0
    govw.day = 10
    _add_settlement(world, b, a, day=5, value=1000.0)
    for d in range(4, 11):
        world.tariff_moves.append({
            "day": d, "country": a, "good": "grain",
            "direction": "up"})
    govw._step_posture_and_treaties()
    assert len(govw.sanctions) == 1
    s = govw.sanctions[0]
    assert s.dyad == (b, a) and s.status == "active"
    assert {k: v for k, v in world.tariffs.items()
            if k[0] == b} == {}
    world._move_tariffs()
    raised = {k: v for k, v in world.tariffs.items() if k[0] == b}
    assert len(raised) == 9, (raised,)
    assert set(raised.values()) == {0.05}
    marked = [m for m in world.tariff_moves if m.get("sanction")]
    assert len(marked) == 9, (marked,)
    assert all(m["sanction"] == s.content_id for m in marked)
    assert all(m["direction"] == "up" for m in marked)


def test_gp14_lift_when_breach_clears():
    """GP14/Q3: when the breach clears (the rigged moves age out of
    the trailing window) the active sanction lifts, with the lift
    day recorded and no cost charged."""
    world, hcw, govw, sec = _layer_setup(SEED_A)
    a, b = _countries(govw)
    entries = govw._registry().entries_in_order()
    _gp3_accord(govw, a, b)
    gov_a = govw.governments[entries[0].government_id]
    gov_a.staff = 4.0
    govw.day = 10
    _add_settlement(world, a, b, day=5, value=1000.0)
    for d in range(4, 11):
        world.tariff_moves.append({
            "day": d, "country": b, "good": "grain",
            "direction": "up"})
    govw._step_posture_and_treaties()
    assert len(govw.sanctions) == 1
    assert govw.sanctions[0].status == "active"
    world.tariff_moves.clear()
    govw._step_posture_and_treaties()
    assert govw.sanctions[0].status == "lifted"
    assert govw.sanctions[0].day_lifted == 10
    assert len(_mobilisation_rows(hcw)) == 1  # impose only


def test_gp14_sanction_moves_not_a_breach():
    """GP14/Q2: a sanction's own forced tariff rise is the response
    to a breach, not a breach — the breach detector skips
    sanction-marked moves, so the counterparty accrues no breach
    days from them and imposes no counter-sanction."""
    world, hcw, govw, sec = _layer_setup(SEED_A)
    a, b = _countries(govw)
    entries = govw._registry().entries_in_order()
    _gp3_accord(govw, a, b)
    _gp3_accord(govw, b, a)
    gov_a = govw.governments[entries[0].government_id]
    gov_a.staff = 4.0
    govw.day = 10
    _add_settlement(world, a, b, day=5, value=1000.0)
    for d in range(4, 11):
        world.tariff_moves.append({
            "day": d, "country": b, "good": "grain",
            "direction": "up"})
    govw._step_posture_and_treaties()
    assert len(govw.sanctions) == 1
    assert govw.sanctions[0].dyad == (a, b)
    # Day 11: the sanction forces a's tariffs up inside the
    # trailing window; the rigged days age out (window [5, 11]).
    world.day = 11
    govw.day = 11
    world._move_tariffs()
    marked = [m for m in world.tariff_moves
              if m.get("sanction") and m["day"] == 11]
    assert marked, "no sanction move on day 11"
    assert all(m["country"] == a for m in marked)
    govw._step_posture_and_treaties()
    assert govw._gp_d_breach_days.get((b, a)) in ([], None), (
        govw._gp_d_breach_days.get((b, a)),)
    assert [s for s in govw.sanctions if s.dyad == (b, a)] == []
    # The original sanction lifts: its breach aged to 6 days.
    assert govw.sanctions[0].status == "lifted"
    assert govw.sanctions[0].day_lifted == 11


def test_gp14_tamper_dead_sanction_writer(monkeypatch):
    """GP14 tamper: with the sanction writer dead, the violation
    still fires but no sanction exists — the impose check fails,
    proving the record depends on the writer."""
    world, hcw, govw, sec = _layer_setup(SEED_A)
    a, b = _countries(govw)
    entries = govw._registry().entries_in_order()
    _gp3_accord(govw, a, b)
    gov_a = govw.governments[entries[0].government_id]
    gov_a.staff = 4.0
    govw.day = 10
    _add_settlement(world, a, b, day=5, value=1000.0)
    for d in range(4, 11):
        world.tariff_moves.append({
            "day": d, "country": b, "good": "grain",
            "direction": "up"})
    monkeypatch.setattr(govw, "_gp_f_step_dyad",
                        lambda *args, **kwargs: None)
    govw._step_posture_and_treaties()
    assert len(sec.war_layer.war_rounds.peace_violations) == 1
    assert govw.sanctions == []


# ---------------------------------------------------------------- GP19
def test_gp19_formation_initial_value_both_seeds():
    """GP19/Q4: treaty formation writes the initial per-dyad
    reputation — b's standing as seen by a starts at b's live
    single-authority reputation."""
    for seed in (SEED_A, SEED_B):
        world, _hcw, govw, sec = _layer_setup(seed)
        a, b = _countries(govw)
        entries = govw._registry().entries_in_order()
        gov_b = govw.governments[entries[1].government_id]
        rep_at_formation = float(gov_b.reputation)
        _rig_tension(world, govw, a, b, day=5)
        govw._step_posture_and_treaties()
        formed = [t for t in govw.treaties if t.parties == (a, b)]
        assert len(formed) == 1, (seed, formed)
        rec = govw.dyad_reputation_for(a, b)
        assert rec is not None, (seed, govw.dyad_reputations)
        assert rec.value == rep_at_formation
        assert rec.day == 5 and rec.event == "formation"
        assert len(govw.dyad_reputations) == 1


def test_gp19_violation_cut_both_seeds():
    """GP19/Q4+Q7: the violation cut lands on the (a, b) dyad record
    too — b's standing as seen by a falls by the filed decrement —
    while the single-authority cut is kept (GP-D asserts it)."""
    for seed in (SEED_A, SEED_B):
        world, _hcw, govw, sec = _layer_setup(seed)
        a, b = _countries(govw)
        entries = govw._registry().entries_in_order()
        _gp3_accord(govw, a, b)
        govw.day = 10
        gov_b = govw.governments[entries[1].government_id]
        rep_before = gov_b.reputation
        for d in range(4, 11):
            world.tariff_moves.append({
                "day": d, "country": b, "good": "grain",
                "direction": "up"})
        govw._step_posture_and_treaties()
        assert len(sec.war_layer.war_rounds.peace_violations) == 1
        assert gov_b.reputation == max(
            0.30, rep_before - GP_D_VIOLATION_REPUTATION_DECREMENT)
        rec = govw.dyad_reputation_for(a, b)
        assert rec is not None, (seed, govw.dyad_reputations)
        assert rec.value == max(
            0.30, rep_before - GP_D_VIOLATION_REPUTATION_DECREMENT)
        assert rec.day == 10 and rec.event == "violation"
        # One record per ordered dyad, updated in place.
        assert len([r for r in govw.dyad_reputations
                    if r.dyad == (a, b)]) == 1


def _shootout_setup(seed):
    """Fresh harness govw + a police force in country B's first town
    + an insurgent radical in the same town, sized so the shootout
    takes the ESCAPE branch with and without the alliance factor
    (ratio 1.75 bare, 1.59 allied, escape threshold 1.5)."""
    _world, _hcw, govw = _harness(seed)
    countries = _countries(govw)
    a, b = countries
    town_b = govw._registry().entries_in_order()[1].towns[0]
    force = Force(force_id="force_test_police", kind="police",
                  town=town_b, target_staff=100.0, trained=100.0)
    base_eff = force.patrol_effectiveness()
    cp_b = combat_power(base_eff, DEFENDER_POSTURE, LINE_HOME, 1.0)
    eff_cap = round(1.75 * cp_b, 4)
    size = round(eff_cap / 0.9, 4)
    radical = RadicalGroup(entity_id="rad_test", name="test",
                           kind="insurgent", size=size, secrecy=0.5,
                           support=0.5, location=town_b)
    return govw, a, b, force, radical, cp_b


def test_gp19_honour_rises_dyad():
    """GP19/Q4: honour writes the per-dyad reputation too — the
    honoured country's standing with each ally rises by the filed
    honour step (0.60 -> 0.65 when no record exists yet)."""
    govw, a, b, force, radical, cp_b = _shootout_setup(SEED_A)
    layer = WarLayer()
    form_alliance(layer, "alliance:test", [a, b], "terms", [])
    sec = SimpleNamespace(gov=govw, events=[])
    layer._shootout(sec, radical, force, "low", 10, 1.0)
    assert layer.war_rounds.alliances[0].reliability == (
        GP_D_ALLIANCE_RELIABILITY_INITIAL
        + GP_D_ALLIANCE_RELIABILITY_HONOUR_STEP)
    rec = govw.dyad_reputation_for(a, b)
    assert rec is not None
    assert rec.value == 0.65
    assert rec.day == 10 and rec.event == "honour"
    assert govw.dyad_reputation_for(b, a) is None


def test_gp19_abandon_cuts_dyad():
    """GP19/Q4: abandon writes the per-dyad reputation too — the
    abandoner's standing with each ally falls by the same 0.02 as
    the single-authority cut (0.60 -> 0.58)."""
    govw, a, b, force, radical, cp_b = _shootout_setup(SEED_A)
    entries = govw._registry().entries_in_order()
    gov_b = govw.governments[entries[1].government_id]
    rep_before = gov_b.reputation
    layer = WarLayer()
    form_alliance(layer, "alliance:test", [a, b], "terms", [],
                  reliability=GP_D_ALLIANCE_RELIABILITY_FLOOR - 0.10)
    sec = SimpleNamespace(gov=govw, events=[])
    layer._shootout(sec, radical, force, "low", 10, 1.0)
    assert layer.war_rounds.alliances[0].reliability == (
        GP_D_ALLIANCE_RELIABILITY_FLOOR - 0.10
        - GP_D_ALLIANCE_RELIABILITY_ABANDON_STEP)
    assert gov_b.reputation == max(0.30, rep_before - 0.02)
    rec = govw.dyad_reputation_for(a, b)
    assert rec is not None
    assert rec.value == max(0.30, rep_before - 0.02)
    assert rec.day == 10 and rec.event == "abandon"


def test_gp19_reader_flips_permit_decision_both_seeds():
    """GP19/Q7: the reader changes an OUTCOME, not a score. With no
    dyad record the permit scores on the single-authority
    reputation (delayed, 0.5035); with the dyad reputation at 0.30
    the same permit is denied (0.3835). The dyadic term replaces
    the single-authority term (same 0.40 weight); a dyad reputation
    of 1.0 lifts it to approved_with_conditions (0.6635)."""
    for seed in (SEED_A, SEED_B):
        world, _hcw, govw = _harness(seed)
        a, b = _countries(govw)
        town_gov = govw.governments[f"town_{TOWN_IRON.lower()}"]
        app = _ref_app()
        d0, s0, _ = govw.score_routed(app, town_gov)
        assert (d0, round(s0, 4)) == ("delayed", 0.5035), (seed, d0, s0)
        govw.write_dyad_reputation(a, b, 0.30, 5, "probe")
        d1, s1, _ = govw.score_routed(app, town_gov, dyad=(a, b))
        assert (d1, round(s1, 4)) == ("denied", 0.3835), (seed, d1, s1)
        govw.write_dyad_reputation(a, b, 1.0, 5, "probe")
        d2, s2, _ = govw.score_routed(app, town_gov, dyad=(a, b))
        assert (d2, round(s2, 4)) == ("approved_with_conditions", 0.6635), (
            seed, d2, s2)
        # Domestic callers keep the single-authority term.
        d3, s3, _ = govw.score_routed(app, town_gov)
        assert (d3, round(s3, 4)) == ("delayed", 0.5035), (seed, d3, s3)


def test_gp19_reader_flips_trader_permit_both_seeds():
    """GP19/Q7 through the live dyad caller: _trader_permit passes
    the ordered dyad, so a dyad reputation of 0.30 flips the live
    trader permit from approved_with_conditions (0.6565) to delayed
    (0.5365); 1.0 lifts it to approved (0.8165)."""
    for seed in (SEED_A, SEED_B):
        world, _hcw, govw = _harness(seed)
        a, b = _countries(govw)
        entries = govw._registry().entries_in_order()
        town_a = entries[0].towns[0]
        exporter = SimpleNamespace(entity_id="trader_1", name="Trader",
                                   workforce=25.0)
        p0 = world._trader_permit(exporter, town_a, b, "food", 100.0)
        assert p0 is not None
        assert (p0.decision, round(p0.score, 4)) == (
            "approved_with_conditions", 0.6565), (seed, p0.decision,
                                                  p0.score)
        govw.write_dyad_reputation(a, b, 0.30, 5, "probe")
        world.permits.clear()
        p1 = world._trader_permit(exporter, town_a, b, "food", 100.0)
        assert (p1.decision, round(p1.score, 4)) == (
            "delayed", 0.5365), (seed, p1.decision, p1.score)
        govw.write_dyad_reputation(a, b, 1.0, 5, "probe")
        world.permits.clear()
        p2 = world._trader_permit(exporter, town_a, b, "food", 100.0)
        assert (p2.decision, round(p2.score, 4)) == (
            "approved", 0.8165), (seed, p2.decision, p2.score)


def test_gp19_tamper_dead_dyad_writer(monkeypatch):
    """GP19 tamper: with the dyad writer dead, treaty formation
    writes no per-dyad record — the reader has nothing to read and
    the per-dyad reputation does not exist."""
    world, _hcw, govw, sec = _layer_setup(SEED_A)
    a, b = _countries(govw)
    monkeypatch.setattr(govw, "write_dyad_reputation",
                        lambda *args, **kwargs: None)
    _rig_tension(world, govw, a, b, day=5)
    govw._step_posture_and_treaties()
    formed = [t for t in govw.treaties if t.parties == (a, b)]
    assert len(formed) == 1
    assert govw.dyad_reputation_for(a, b) is None
    assert govw.dyad_reputations == []


# ---------------------------------------------------------------- GP20
def _leak_setup(graph=True):
    """StubSec + police + one insurgent radical that acts on day 1
    (capability 12.35, effective 6.7925, patrol 2.754). With graph,
    the layer's information_graph is a live InformationGraph."""
    sec = StubSec()
    f = _police()
    sec.forces[f.force_id] = f
    layer = WarLayer()
    if graph:
        layer.information_graph = InformationGraph()
    r = _insurgent()
    assert r.capability() == 12.35
    assert r.effective_capability() == 6.7925
    layer.radicals[r.entity_id] = r
    return sec, layer, r


def test_gp20_leak_writes_belief():
    """GP20/Q5+Q6: one live radical act reaches the InformationGraph
    through the collection step — one attributed signal (day +
    location + act-kind only, no group identity) and one belief
    (target = sending town, component signal, confidence 0.50)."""
    sec, layer, r = _leak_setup(graph=True)
    graph = layer.information_graph
    sec.day = 1
    layer.step(sec)
    assert r.acts == 1
    assert len(layer.leak_signals) == 1
    sig = layer.leak_signals[0]
    assert sig.kind == "radical_act:insurgent"
    assert sig.value == 0.75
    assert sig.from_town == TOWN_IRON and sig.to_town == TOWN_IRON
    assert sig.day_sent == 1 and sig.day_delivered == 1
    assert sig.sender_actor == TOWN_IRON
    assert sig.content_id == f"leak:1:{TOWN_IRON}:insurgent"
    assert sig.provenance == f"WarLayer:{TOWN_IRON}:1"
    # Q6 boundary: no group identity anywhere in the signal.
    assert r.entity_id not in (sig.sender_actor, sig.content_id,
                               sig.provenance)
    assert not hasattr(sig, "entity_id")
    beliefs = graph.get_all_beliefs(TOWN_IRON)
    assert len(beliefs) == 1, beliefs
    bl = beliefs[0]
    assert bl.target_entity_id == TOWN_IRON
    assert bl.target_component == "signal"
    assert bl.target_attribute == "radical_act:insurgent"
    assert bl.believed_value == 0.75
    assert bl.confidence == 0.50
    assert bl.observer_id == TOWN_IRON
    assert bl.is_accurate is True
    assert bl.recorded_at == 1.0


def test_gp20_no_graph_no_leak():
    """GP20/Q5: with no graph attached the act still fires but no
    leak is written — the canonical runner attaches no graph, so
    the leak is inert there by construction."""
    sec, layer, r = _leak_setup(graph=False)
    sec.day = 1
    layer.step(sec)
    assert r.acts == 1
    assert layer.leak_signals == []


def test_gp20_reader_returns_leak():
    """GP20/Q7: the reader changes what the decision packet
    contains. ContextRetriever.build reads get_all_beliefs(location)
    into the actor packet; before the leak the packet is empty, after
    it the packet carries the act belief. The decision the reader
    feeds is the actor's context packet (simulation.py:176)."""
    sec, layer, r = _leak_setup(graph=True)
    graph = layer.information_graph
    assert graph.get_all_beliefs(TOWN_IRON) == []
    sec.day = 1
    layer.step(sec)
    packet = graph.get_all_beliefs(TOWN_IRON)
    assert len(packet) == 1
    assert packet[0].target_attribute == "radical_act:insurgent"
    assert packet[0].believed_value == 0.75


def test_gp20_tamper_dead_collection(monkeypatch):
    """GP20 tamper: with the collection step dead, the act still
    fires but no signal and no belief exist — the leak check fails,
    proving the belief depends on the writer."""
    import world_sim.security as _sec_mod
    monkeypatch.setattr(_sec_mod, "collect_radical_act_leak",
                        lambda *args, **kwargs: None)
    sec, layer, r = _leak_setup(graph=True)
    graph = layer.information_graph
    sec.day = 1
    layer.step(sec)
    assert r.acts == 1
    assert layer.leak_signals == []
    assert graph.get_all_beliefs(TOWN_IRON) == []

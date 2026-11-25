"""GP-D settling tests (register 5177-5186, re-rule 5187-5196):
demand signal (GP12) + alliance (GP7) + violation (GP3).

Harness: the GP-A BorderCoreWorld two-country harness, 360 days,
both seeds (20261024 + 20261025), wrapped in HouseholdCashWorld so
the F3 ledger is reachable from the demand writer. The canonical
runner is inert here by construction (<2 registry entries), so the
canonical md5 cannot move through this path. The violation cannot
fire on the live harness (probe: max trailing-7 breach count is 2),
so GP3 settles on a constructed decisive case (GP-B precedent) on
live code, with the harness's own SecurityForcesWorld given the live
WarLayer _step_war would create. The news leg is proven on the
harness's own MediaWorld (found by the same lookup the demand writer
uses, and in the base walk, so _step_tension reads the signal live).
"""
from types import SimpleNamespace

from world_sim.border_core import BorderCoreWorld, TraderPermit
from world_sim.cash_debit import EDGE_TREASURY_TO_MOBILISATION
from world_sim.country_registry import generate_second_entry
from world_sim.governments import (
    GP_A_TREATY_TENSION_T,
    GP_D_ALLIANCE_RELIABILITY_ABANDON_STEP,
    GP_D_ALLIANCE_RELIABILITY_FLOOR,
    GP_D_ALLIANCE_RELIABILITY_HONOUR_STEP,
    GP_D_ALLIANCE_RELIABILITY_INITIAL,
    GP_D_MOBILISATION_RATE,
    GP_D_VIOLATION_REPUTATION_DECREMENT,
    DemandRecord,
    TreatyRecord,
)
from world_sim.household_cash import HouseholdCashLedger, HouseholdCashWorld
from world_sim.security import RadicalGroup
from world_sim.security_forces import Force
from world_sim.war import (
    ATTACKER_POSTURE,
    DEFENDER_POSTURE,
    LINE_HOME,
    PEACE_VIOLATION_DAYS,
    WarLayer,
    alliance_coordination,
    combat_power,
    form_alliance,
)

SEED_A = 20261024
SEED_B = 20261025


def _harness(seed):
    """(border world, HouseholdCashWorld wrap, GovernmentsWorld)."""
    world = BorderCoreWorld(seed, countries=[generate_second_entry(seed)])
    hcw = HouseholdCashWorld(base=world)
    govw = world.base._find_obj("GovernmentsWorld")
    return world, hcw, govw


def _countries(govw):
    return [e.country_id for e in govw._registry().entries_in_order()]


def _harness_360(seed):
    world, hcw, govw = _harness(seed)
    for _ in range(360):
        hcw.step()
    return world, hcw, govw


def _mobilisation_rows(hcw):
    return [r for r in hcw.ledger.debit_rows
            if r["edge"] == EDGE_TREASURY_TO_MOBILISATION]


# ---------------------------------------------------------------- GP12
def test_gp12_demand_record_both_seeds():
    """GP12: >=1 dyadic demand record per seed, public flag set,
    mobilisation cost > 0, attribution fields assigned, unique
    content ids."""
    for seed in (SEED_A, SEED_B):
        _world, _hcw, govw = _harness_360(seed)
        assert govw.demands, (seed, "zero demands is a FINDING")
        seen_ids = set()
        for d in govw.demands:
            a, b = d.dyad
            assert a != b
            assert d.sender == a
            assert d.public is True
            assert d.mobilisation_cost > 0.0
            assert d.sender_actor == a
            assert d.content_id.startswith(f"demand:{d.day}:{a}:{b}:")
            assert d.provenance == f"GovernmentsWorld:{a}:{d.day}"
            assert d.content_id not in seen_ids
            seen_ids.add(d.content_id)


def test_gp12_f3_row_identity_both_seeds():
    """GP12/Q2: one F3 row per demand, same amount, identity_gap
    within 1e-6, payer treasury:<gov>, payee mobilisation:<country>,
    and the reader validates clean."""
    for seed in (SEED_A, SEED_B):
        _world, hcw, govw = _harness(seed)
        for _ in range(360):
            hcw.step()
        rows = _mobilisation_rows(hcw)
        assert len(rows) == len(govw.demands), (seed, len(rows),
                                                len(govw.demands))
        for d, row in zip(govw.demands, rows):
            assert row["town"] == d.sender
            assert row["kind"] == "mobilisation"
            assert row["amount"] == d.mobilisation_cost
            assert row["payee"] == f"mobilisation:{d.sender}"
            assert row["payer"].startswith("treasury:")
            assert row["identity_gap"] <= 1e-6, (seed, row)
        ok, _checks, _gaps = hcw.reader.validate()
        assert ok is True, (seed, hcw.reader.validate())


def test_gp12_mobilisation_cost_formula():
    """GP12/Q2: the debit is staff x filed rate x first-month days.
    Constructed case: staff pinned to 4.0, tension rigged above the
    filed threshold, ledger live via the wrap."""
    from world_sim.war import DECLARATION_FIRST_MONTH_DAYS
    world, hcw, govw = _harness(SEED_A)
    countries = _countries(govw)
    a, b = countries[0], countries[1]
    govw.day = 5
    gov_a = govw.governments[
        govw._registry().entries_in_order()[0].government_id]
    gov_a.staff = 4.0
    world._ensure_tension_state()
    world.tension_levels[(a, b)] = 0.9
    govw._step_posture_and_treaties()
    assert len(govw.demands) == 1, govw.demands
    want = 4.0 * GP_D_MOBILISATION_RATE * DECLARATION_FIRST_MONTH_DAYS
    assert govw.demands[0].mobilisation_cost == want, (
        govw.demands[0].mobilisation_cost, want)
    rows = _mobilisation_rows(hcw)
    assert len(rows) == 1 and rows[0]["amount"] == want


def test_gp12_public_news_both_seeds():
    """GP12/Q1b: a public demand files an attributed NewsSignal on
    the harness's own MediaWorld, and the live _news_grievance
    reader sums it for the dyad once delivered."""
    for seed in (SEED_A, SEED_B):
        world, hcw, govw = _harness(seed)
        # The harness's own MediaWorld, found by the same lookup
        # the demand writer uses (it is also in the base walk, so
        # _step_tension reads the signal live).
        media = govw.unified._find_outer_world("MediaWorld")
        assert media is not None, (seed, "no MediaWorld on harness")
        for _ in range(360):
            hcw.step()
        assert govw.demands, (seed, "zero demands is a FINDING")
        for d in govw.demands:
            # The demand signal is the delivered row whose sender
            # actor is the demand sender and whose sent day is the
            # demand day; its grievance is the dyad tension the
            # writer read (the previous day's tension level).
            # _step_media moves delivered signals from news_queued
            # to news_delivered (media.py:845-863), so the 360-day
            # assertion reads news_delivered.
            mine = [s for s in media.news_delivered
                    if s.sender_actor == d.sender
                    and s.day_sent == d.day]
            assert mine, (seed, d, len(media.news_delivered))
            sig = mine[0]
            assert sig.content_id.startswith("news:")
            assert sig.provenance.startswith("MediaWorld:")
            prev = [r for r in world.tension_records
                    if r.pair == d.dyad and r.day == d.day - 1]
            assert prev, (seed, d)
            assert abs(sig.grievance - prev[0].level) <= 1e-6, (
                seed, sig, prev[0])
            # Deliver it the way _step_media does, then the live
            # reader must sum it for the dyad.
            media.news_delivered.append(sig)
            day = sig.day_delivered
            start = day - 7 + 1
            value = world._news_grievance(d.dyad[0], d.dyad[1], day,
                                          start, media)
            assert value > 0.0, (seed, d, value)


def test_gp12_demand_blocks_accord():
    """GP12/Q1a: a demand inside the trailing window blocks accord
    formation for the dyad; without it the accord forms."""
    for with_demand in (True, False):
        world, _hcw, govw = _harness(SEED_A)
        countries = _countries(govw)
        a, b = countries[0], countries[1]
        govw.day = 5
        world._ensure_tension_state()
        world.tension_levels[(a, b)] = 0.9
        if with_demand:
            govw.demands.append(DemandRecord(
                dyad=(a, b), day=5, sender=a, public=True,
                mobilisation_cost=30.0, sender_actor=a,
                content_id="demand:5:x:y:1",
                provenance="GovernmentsWorld:x:5"))
        govw._step_posture_and_treaties()
        formed = [t for t in govw.treaties if t.parties == (a, b)]
        if with_demand:
            assert formed == [], formed
        else:
            assert len(formed) == 1 and formed[0].kind == "accord", (
                formed,)


# ---------------------------------------------------------------- GP7
def test_gp7_alliance_forms_both_seeds():
    """GP7/Q3: >=1 alliance treaty per seed, upgraded in place from
    an accord (alliance_day strictly after formed_day, terms keep
    stake_share + side_payment)."""
    for seed in (SEED_A, SEED_B):
        _world, _hcw, govw = _harness_360(seed)
        allies = [t for t in govw.treaties if t.kind == "alliance"]
        assert allies, (seed, "zero alliances is a FINDING")
        for t in allies:
            assert t.alliance_day is not None
            assert t.alliance_day > t.formed_day
            assert set(t.terms) >= {"stake_share", "side_payment"}


def test_gp7_alliance_materialised_from_treaty():
    """GP7/Q3: WarLayer.step materialises one Alliance record per
    live alliance treaty (deduped by alliance_id, filed initial
    reliability). The materialiser is called directly here; the
    step wiring is the same call at the top of WarLayer.step."""
    _world, _hcw, govw = _harness_360(SEED_A)
    allies = [t for t in govw.treaties if t.kind == "alliance"]
    assert allies
    layer = WarLayer()
    sec = SimpleNamespace(gov=govw)
    layer._gp_d_materialise_alliances(sec)
    assert len(layer.war_rounds.alliances) == len(allies)
    rec = layer.war_rounds.alliances[0]
    assert rec.members == list(allies[0].parties)
    assert rec.reliability == GP_D_ALLIANCE_RELIABILITY_INITIAL
    assert rec.alliance_id == (
        f"alliance:{allies[0].parties[0]}:{allies[0].parties[1]}"
        f":{allies[0].formed_day}")
    layer._gp_d_materialise_alliances(sec)
    assert len(layer.war_rounds.alliances) == len(allies)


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


def test_gp7_honour_multiplies_combat_power():
    """GP7/Q4: inside the live _shootout path, a live Alliance at
    the filed initial reliability multiplies the allied side's
    combat power by alliance_coordination(2) and raises reliability
    by the filed honour step; without an alliance the factor is 1.0."""
    for seed in (SEED_A, SEED_B):
        govw, a, b, force, radical, cp_b = _shootout_setup(seed)
        layer0 = WarLayer()
        sec0 = SimpleNamespace(gov=govw, events=[])
        layer0._shootout(sec0, radical, force, "low", 10, 1.0)
        eng0 = layer0.engagements[0]
        assert eng0.cp_b_start == cp_b, (seed, eng0.cp_b_start, cp_b)
        govw, a, b, force, radical, cp_b = _shootout_setup(seed)
        layer1 = WarLayer()
        form_alliance(layer1, "alliance:test", [a, b],
                      "stake_share=0.5, side_payment=0.0", [])
        sec1 = SimpleNamespace(gov=govw, events=[])
        layer1._shootout(sec1, radical, force, "low", 10, 1.0)
        eng1 = layer1.engagements[0]
        assert abs(eng1.cp_b_start - cp_b * alliance_coordination(2)) \
            < 1e-9, (seed, eng1.cp_b_start, cp_b)
        assert eng1.cp_b_start > eng0.cp_b_start
        assert layer1.war_rounds.alliances[0].reliability == (
            GP_D_ALLIANCE_RELIABILITY_INITIAL
            + GP_D_ALLIANCE_RELIABILITY_HONOUR_STEP)


def test_gp7_abandon_cuts_reliability_and_reputation():
    """GP7/Q4: below the filed floor the alliance abandons -- the
    factor is 1.0, reliability falls by the filed abandon step, and
    the force country's government reputation falls by 0.02
    (floor 0.30)."""
    govw, a, b, force, radical, cp_b = _shootout_setup(SEED_A)
    entries = govw._registry().entries_in_order()
    gov_b = govw.governments[entries[1].government_id]
    rep_before = gov_b.reputation
    layer = WarLayer()
    form_alliance(layer, "alliance:test", [a, b], "terms", [],
                  reliability=GP_D_ALLIANCE_RELIABILITY_FLOOR - 0.10)
    sec = SimpleNamespace(gov=govw, events=[])
    layer._shootout(sec, radical, force, "low", 10, 1.0)
    eng = layer.engagements[0]
    assert eng.cp_b_start == cp_b
    assert layer.war_rounds.alliances[0].reliability == (
        GP_D_ALLIANCE_RELIABILITY_FLOOR - 0.10
        - GP_D_ALLIANCE_RELIABILITY_ABANDON_STEP)
    assert gov_b.reputation == max(0.30, rep_before - 0.02)


def test_gp7_honour_transfer_paired_with_f3_row():
    """GP7/Q4: at honour time a nonzero side_payment moves as a
    paired treasury debit + revenue credit with an F3 row on the
    mobilisation edge. The engaged country pays its ally."""
    govw, a, b, force, radical, cp_b = _shootout_setup(SEED_A)
    govw.treaties.append(TreatyRecord(
        parties=(a, b), kind="alliance",
        terms={"stake_share": 0.5, "side_payment": 50.0},
        formed_day=1, tension_at_formation=0.6,
        p_at_formation=0.5, c_at_formation=0.4))
    layer = WarLayer()
    form_alliance(layer, "alliance:test", [a, b],
                  "stake_share=0.5, side_payment=50.0", [])
    ledger = HouseholdCashLedger()
    sec = SimpleNamespace(gov=govw, events=[])
    entries = govw._registry().entries_in_order()
    sender = govw.governments[entries[1].government_id]
    receiver = govw.governments[entries[0].government_id]
    t_sender = sender.treasury
    t_receiver = receiver.treasury
    factor = layer._gp_d_alliance_factor(sec, force, 10, ledger=ledger)
    assert factor == alliance_coordination(2)
    assert sender.treasury == t_sender - 50.0
    assert receiver.treasury == t_receiver + 50.0
    rows = [r for r in ledger.debit_rows
            if r["edge"] == EDGE_TREASURY_TO_MOBILISATION]
    assert len(rows) == 1 and rows[0]["amount"] == 50.0
    assert rows[0]["identity_gap"] <= 1e-6
    assert rows[0]["payee"] == f"mobilisation:{b}"


# ---------------------------------------------------------------- GP3
def _gp3_setup(seed):
    """Border harness + the harness's own SecurityForcesWorld, given
    the live WarLayer _step_war would create. The border harness
    carries a SecurityForcesWorld (found by the same lookup the
    breach detector uses); its war_layer is None until _step_war
    runs, so the test creates it -- the live lazy-creation step."""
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


def test_gp3_violation_tariff_both_seeds():
    """GP3/Q5/Q6 (constructed decisive case -- the live harness
    peaks at 2 trailing-7 breach days): seven tariff-up days in the
    window write one violation naming the tariff clause and cut the
    violator's reputation by the filed decrement, once only."""
    for seed in (SEED_A, SEED_B):
        world, _hcw, govw, sec = _gp3_setup(seed)
        a, b = _countries(govw)
        entries = govw._registry().entries_in_order()
        _gp3_accord(govw, a, b)
        govw.day = 10
        gov_b = govw.governments[entries[1].government_id]
        rep_before = gov_b.reputation
        for d in range(4, 10):
            world.tariff_moves.append({
                "day": d, "country": b, "good": "grain",
                "direction": "up"})
        govw._step_posture_and_treaties()
        assert sec.war_layer.war_rounds.peace_violations == []
        assert gov_b.reputation == rep_before
        world.tariff_moves.append({
            "day": 10, "country": b, "good": "grain",
            "direction": "up"})
        govw._step_posture_and_treaties()
        viols = sec.war_layer.war_rounds.peace_violations
        assert len(viols) == 1, viols
        v = viols[0]
        assert v.war_id == f"{a}:{b}:1"
        assert v.term == "tariff_up"
        assert v.broken_days == PEACE_VIOLATION_DAYS
        assert v.violated is True
        assert gov_b.reputation == max(
            0.30, rep_before - GP_D_VIOLATION_REPUTATION_DECREMENT)
        treaty = govw.treaty_for(a, b)
        assert treaty.terms["tariff_up"] == float(
            PEACE_VIOLATION_DAYS)
        govw._step_posture_and_treaties()
        assert len(sec.war_layer.war_rounds.peace_violations) == 1
        assert gov_b.reputation == max(
            0.30, rep_before - GP_D_VIOLATION_REPUTATION_DECREMENT)


def test_gp3_violation_permit_denied_clause():
    """GP3/Q5: seven permit-denial days name the permit clause
    instead of the tariff clause."""
    world, _hcw, govw, sec = _gp3_setup(SEED_A)
    a, b = _countries(govw)
    entries = govw._registry().entries_in_order()
    _gp3_accord(govw, a, b)
    govw.day = 10
    town_a = entries[0].towns[0]
    for d in range(4, 11):
        world.permits[f"perm_{d}"] = TraderPermit(
            trader_id=f"t{d}", exporter_town=town_a,
            imp_country=b, sector="grain", authority_id="x",
            routing_level="country", decision="denied",
            last_scored_day=d)
    govw._step_posture_and_treaties()
    viols = sec.war_layer.war_rounds.peace_violations
    assert len(viols) == 1, viols
    assert viols[0].term == "permit_denied"
    assert viols[0].broken_days == PEACE_VIOLATION_DAYS
    assert viols[0].war_id == f"{a}:{b}:1"

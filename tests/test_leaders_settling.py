"""People-first leaders settling tests (register 6072-6074 design,
6105-6108 dispatch AUTHORIZE-CONDITIONAL).

Settling verbatim (S1): "On both seeds 20261024 and 20261025 the
360-day settling run shows leader contact records greater than 0 and
leader pair records greater than 0 between current country-head
holders, every pair value within [0,1] and exactly reproducible to
1e-6 by replaying the contact log with filed 0.05 steps and
0.01-per-day decay toward prior, at least one of the three ruled
decision readers evaluating with a nonzero pair term, sender_person
equal to the sending holder entity_id on every demand, bargain, and
sanction record written, and zero new persons, zero preset pairs,
and zero aggregate leader-sentiment pool reads or writes; event
kinds that never fire on the parent are filed at 0 and claimed by
no part of this lane."

Harness: BorderCoreWorld(seed, countries=[generate_second_entry
(seed)]) wrapped HouseholdCashWorld, 360 days, seeds 20261024 /
20261025 (E0 stack, register 6106 Q7). Live kinds on parent 7/12;
sanction_impose / sanction_lift / violation / honour / abandon
fired 0 on parent, filed unclaimed, rigged-harness only below.
S6 scope: live-written records only; harness-constructed records
keep sender_person "" (6106 Q6). Holder ids always read from
construction; zero invented names. Pair seeding is harness-only
direct LeaderPairRecord writes (6107 Q8 S3).
"""
from functools import lru_cache
from pathlib import Path

import pytest

from world_sim.border_core import BorderCoreWorld
from world_sim.country_registry import generate_second_entry
from world_sim.governments import (
    BargainOffer,
    DemandRecord,
    DyadicSanctionRecord,
    LeaderPairRecord,
    OfficeHolder,
    TreatyRecord,
)
from world_sim.household_cash import HouseholdCashWorld
from world_sim.war import WarLayer, record_power_trajectory

SEEDS = (20261024, 20261025)
FIELDS = ("trust", "friendship", "grudge", "rivalry")
PRIORS = {"trust": 0.50, "friendship": 0.0, "grudge": 0.0,
          "rivalry": 0.0}
# Q1 table encoded independently of the implementation table, so a
# table tamper in governments.py fails replay/writer checks here.
# kind -> ((direction, field, sign), ...); ab = pa->pb, ba = pb->pa.
TABLE = {
    "formation": (("ab", "trust", 1), ("ab", "friendship", 1)),
    "upgrade": (("ab", "trust", 1), ("ab", "friendship", 1)),
    "demand": (("ba", "grudge", 1), ("ba", "rivalry", 1),
               ("ab", "rivalry", 1)),
    "propose": (("ab", "friendship", 1),),
    "accept": (("ba", "trust", 1), ("ba", "friendship", 1),
               ("ab", "trust", 1), ("ab", "friendship", 1)),
    "reject": (("ab", "grudge", 1), ("ab", "rivalry", 1),
               ("ba", "rivalry", 1)),
    "sanction_impose": (("ba", "grudge", 1), ("ba", "rivalry", 1),
                        ("ab", "grudge", 1)),
    "sanction_lift": (("ab", "trust", 1), ("ba", "trust", 1),
                      ("ba", "friendship", 1)),
    "violation": (("ab", "trust", -1), ("ab", "grudge", 1)),
    "honour": (("ab", "trust", 1), ("ab", "friendship", 1)),
    "abandon": (("ab", "trust", -1), ("ab", "grudge", 1)),
    "initiation": (("ab", "rivalry", 1), ("ba", "grudge", 1),
                   ("ba", "rivalry", 1)),
}


def _harness(seed=SEEDS[0]):
    world = BorderCoreWorld(
        seed, countries=[generate_second_entry(seed)])
    hcw = HouseholdCashWorld(base=world)
    govw = world.base._find_obj("GovernmentsWorld")
    return world, hcw, govw


def _countries(govw):
    return [e.country_id
            for e in govw._registry().entries_in_order()]


def _by_id(govw):
    return {e.country_id: e
            for e in govw._registry().entries_in_order()}


def _holders(govw):
    a, b = _countries(govw)
    return (govw._country_holder_person(a),
            govw._country_holder_person(b))


def _seed_pair(govw, pa, pb, **values):
    rec = LeaderPairRecord(pair=(pa, pb), **values)
    govw.leader_pairs.append(rec)
    return rec


@lru_cache(maxsize=None)
def _live(seed):
    """One 360-day live run per seed, shared read-only. Wraps count
    nonzero-term reader evaluations and capture sender_person vs
    the sending holder at the write instant (contact call lands
    immediately after the record append)."""
    _world, hcw, govw = _harness(seed)
    nonzero = [0]
    captures = []
    orig_term = govw._leader_pair_term_countries
    orig_contact = govw._record_leader_contact

    def term(a, b):
        value = orig_term(a, b)
        if value != 0.0:
            nonzero[0] += 1
        return value

    def contact(kind, a, b, day):
        orig_contact(kind, a, b, day)
        store = {"demand": govw.demands, "propose": govw.offers,
                 "sanction_impose": govw.sanctions}.get(kind)
        if store:
            captures.append(
                (kind, store[-1].sender_person,
                 govw._country_holder_person(a)))

    govw._leader_pair_term_countries = term
    govw._record_leader_contact = contact
    for _ in range(360):
        hcw.step()
    return govw, nonzero[0], tuple(captures)


def _replay(govw, final_day=360):
    """E3: replay contact log with filed steps/decay; returns
    {pair: {field: value}} at final_day end."""
    state = {}
    last_day = {}
    for rec in govw.leader_contacts:
        pair = rec.pair
        if pair not in state:
            state[pair] = dict(PRIORS)
            last_day[pair] = rec.day
        for _ in range(rec.day - last_day[pair]):
            for f in FIELDS:
                state[pair][f] += (PRIORS[f] - state[pair][f]) * 0.01
        for field_name, sign in _record_fields(govw, rec):
            state[pair][field_name] = min(
                1.0, max(0.0, state[pair][field_name] + sign * 0.05))
        last_day[pair] = rec.day
    for pair in state:
        for _ in range(final_day - last_day[pair]):
            for f in FIELDS:
                state[pair][f] += (PRIORS[f] - state[pair][f]) * 0.01
    return state


def _record_fields(govw, rec):
    """Fields this one contact record applied: TABLE rows for its
    kind whose direction matches the record pair orientation.
    Orientation is recovered from the event's record group: same
    kind+day+dyad records appear in table direction order."""
    rows = TABLE[rec.kind]
    directions = []
    for d, _f, _s in rows:
        if d not in directions:
            directions.append(d)
    if len(directions) == 1:
        return [(f, s) for _d, f, s in rows]
    # Consecutive group containing rec, in seq order. Two-direction
    # kinds fire at most once per dyad per day on live paths
    # (demand/initiation once ever, one offer resolve per dyad-day,
    # sanction zero-live), so the group is one event.
    start = rec.seq
    while start > 0:
        prev = govw.leader_contacts[start - 1]
        if (prev.kind, prev.day, prev.dyad) == (
                rec.kind, rec.day, rec.dyad):
            start -= 1
        else:
            break
    index = rec.seq - start
    direction = directions[index]
    return [(f, s) for d, f, s in rows if d == direction]


# ---------------------------------------------------------------- S1/S7
@pytest.mark.parametrize("seed", SEEDS)
def test_s1_s7_live_settling_per_seed(seed):
    govw, nonzero_readers, _captures = _live(seed)
    assert govw.day == 360
    # S7 legs > 0; zero = STOP+panel, never seed/lower (O7).
    assert len(govw.leader_contacts) > 0
    assert len(govw.leader_pairs) > 0
    assert nonzero_readers > 0
    # Zero preset pairs: every pair was created by a contact.
    assert {r.pair for r in govw.leader_pairs} == {
        r.pair for r in govw.leader_contacts}
    assert [r.seq for r in govw.leader_contacts] == list(
        range(len(govw.leader_contacts)))
    for rec in govw.leader_pairs:
        assert rec.pair[0] and rec.pair[1]
        assert rec.pair[0] != rec.pair[1]
        for f in FIELDS:
            assert 0.0 <= getattr(rec, f) <= 1.0
        assert rec.last_contact_day == max(
            r.day for r in govw.leader_contacts if r.pair == rec.pair)
    for rec in govw.leader_contacts:
        assert rec.kind in TABLE
        assert 1 <= rec.day <= 360
    # E3 replay exact 1e-6.
    replayed = _replay(govw)
    assert set(replayed) == {r.pair for r in govw.leader_pairs}
    for rec in govw.leader_pairs:
        for f in FIELDS:
            assert abs(replayed[rec.pair][f]
                       - getattr(rec, f)) <= 1e-6, (seed, rec, f)


@pytest.mark.parametrize("seed", SEEDS)
def test_s6_sender_person_live_per_seed(seed):
    govw, _nonzero, captures = _live(seed)
    assert captures, seed
    kinds = {k for k, _sp, _holder in captures}
    assert "demand" in kinds and "propose" in kinds
    for kind, sender_person, holder in captures:
        assert sender_person == holder and sender_person, kind
    for rec in list(govw.demands) + list(govw.offers) \
            + list(govw.sanctions):
        assert getattr(rec, "sender_person", "") != ""
        assert rec.sender_actor == rec.dyad[0]


# ---------------------------------------------------------------- writers
def test_writer_table_exact_counts_and_deltas():
    _world, _hcw, govw = _harness()
    a, b = _countries(govw)
    pa, pb = _holders(govw)
    assert pa and pb and pa != pb
    for kind, rows in TABLE.items():
        govw.leader_pairs.clear()
        govw.leader_contacts.clear()
        if kind in ("formation", "violation", "honour", "abandon"):
            govw.write_dyad_reputation(a, b, 0.8, 4, kind)
        else:
            govw._record_leader_contact(kind, a, b, 4)
        directions = []
        for d, _f, _s in rows:
            if d not in directions:
                directions.append(d)
        assert len(govw.leader_contacts) == len(directions), kind
        for rec, direction in zip(govw.leader_contacts, directions):
            want_pair = (pa, pb) if direction == "ab" else (pb, pa)
            assert rec.pair == want_pair and rec.kind == kind
            assert rec.dyad == (a, b) and rec.day == 4
            pair_rec = govw.leader_pair_for(*want_pair)
            assert pair_rec is not None
            assert pair_rec.last_contact_day == 4
            for f in FIELDS:
                delta = sum(s * 0.05 for d, ff, s in rows
                            if d == direction and ff == f)
                want = min(1.0, max(0.0, PRIORS[f] + delta))
                assert getattr(pair_rec, f) == want, (kind, f)


def test_zero_live_kinds_rigged_wiring():
    """Sanction impose/lift rigged on live code (0 live on parent,
    filed unclaimed); hook kinds exact-count (double-count guard)."""
    _world, _hcw, govw = _harness()
    a, b = _countries(govw)
    pa, _pb = _holders(govw)
    by_id = _by_id(govw)
    gov_a = govw.governments[by_id[a].government_id]
    gov_a.staff = 4.0
    govw.treaties.append(TreatyRecord(
        parties=(a, b), kind="alliance",
        terms={"tariff_up": 7.0}, formed_day=1,
        tension_at_formation=0.9, p_at_formation=0.5,
        c_at_formation=0.5, alliance_day=2))
    govw._gp_d_breach_days[(a, b)] = list(range(3, 10))
    govw._gp_f_step_dyad(a, b, by_id, 10, 1000.0)
    assert len(govw.sanctions) == 1
    assert govw.sanctions[0].sender_person == pa
    assert govw.sanctions[0].sender_actor == a
    assert [r.kind for r in govw.leader_contacts] == [
        "sanction_impose", "sanction_impose"]
    govw._gp_d_breach_days[(a, b)] = []
    govw._gp_f_step_dyad(a, b, by_id, 11, 1000.0)
    assert govw.sanctions[0].status == "lifted"
    assert [r.kind for r in govw.leader_contacts] == [
        "sanction_impose", "sanction_impose",
        "sanction_lift", "sanction_lift"]


def test_upgrade_rigged_wiring():
    world, _hcw, govw = _harness()
    a, b = _countries(govw)
    by_id = _by_id(govw)
    for cid in (a, b):
        govw.governments[by_id[cid].government_id].treasury = 100000.0
    govw.treaties.append(TreatyRecord(
        parties=(a, b), kind="accord",
        terms={"stake_share": 0.5, "side_payment": 0.0},
        formed_day=1, tension_at_formation=0.9,
        p_at_formation=0.5, c_at_formation=0.5))
    govw.day = 5
    world._ensure_tension_state()
    world.tension_levels[(a, b)] = 0.9
    world.settlements.append(
        {"day": 5, "value_dollars": 1000.0, "direction": (a, b)})
    govw._step_posture_and_treaties()
    treaty = govw.treaty_for(a, b)
    assert treaty.kind == "alliance" and treaty.alliance_day == 5
    upgrades = [r for r in govw.leader_contacts
                if r.kind == "upgrade"]
    assert len(upgrades) == 1 and upgrades[0].dyad == (a, b)


# ---------------------------------------------------------------- S2-S5
def test_s2_succession_reset():
    _world, _hcw, govw = _harness()
    a, b = _countries(govw)
    pa, pb = _holders(govw)
    _seed_pair(govw, pa, pb, trust=1.0, friendship=1.0)
    assert govw._leader_pair_term_countries(a, b) == 0.05
    # Holder swap: an existing construction person (state holder)
    # takes the country office; new holder reads prior term 0.
    by_id = _by_id(govw)
    gov_b = govw.governments[by_id[b].government_id]
    state_holder = govw.governments[by_id[b].state_id].holder
    assert state_holder.entity_id != pb
    gov_b.holder = OfficeHolder(
        state_holder.entity_id, state_holder.name,
        gov_b.holder.office, gov_b.holder.influence,
        gov_b.holder.approval)
    assert govw._leader_pair_term_countries(a, b) == 0.0
    assert govw.leader_pair_for(pa, pb) is not None  # retained
    govw.write_dyad_reputation(a, b, 0.8, 3, "formation")
    new_pair = govw.leader_pair_for(pa, state_holder.entity_id)
    assert new_pair is not None
    assert new_pair.trust == 0.55 and new_pair.friendship == 0.05


def _rig_trigger(world, govw, a, b, tension):
    by_id = _by_id(govw)
    for cid in (a, b):
        gov = govw.governments[by_id[cid].government_id]
        gov.treasury = 100000.0
        gov.staff = 4.0
    govw.day = 5
    world._ensure_tension_state()
    world.tension_levels[(a, b)] = tension
    world.settlements.append(
        {"day": 5, "value_dollars": 1000.0, "direction": (a, b)})


def test_s3_r1_trigger_flips_both_directions():
    # Friendship term +0.05 forms a treaty raw tension 0.48 misses.
    for seeded, want in ((True, True), (False, False)):
        world, _hcw, govw = _harness()
        a, b = _countries(govw)
        pa, pb = _holders(govw)
        if seeded:
            _seed_pair(govw, pa, pb, trust=1.0, friendship=1.0)
        _rig_trigger(world, govw, a, b, 0.48)
        govw._step_posture_and_treaties()
        row = govw.posture_for(a, b)
        assert 0.20 <= row.p <= 0.80 and 0.30 <= row.c <= 0.90
        assert (govw.treaty_for(a, b) is not None) == want
    # Grudge term -0.05 blocks a treaty raw tension 0.52 forms;
    # demand leg reads raw tension and still fires + attributes.
    for seeded, want in ((True, False), (False, True)):
        world, _hcw, govw = _harness()
        a, b = _countries(govw)
        pa, pb = _holders(govw)
        if seeded:
            _seed_pair(govw, pa, pb, trust=0.0, grudge=1.0,
                       rivalry=1.0)
        _rig_trigger(world, govw, a, b, 0.52)
        govw._step_posture_and_treaties()
        assert (govw.treaty_for(a, b) is not None) == want
        demands = [d for d in govw.demands if d.dyad == (a, b)]
        assert len(demands) == 1
        assert demands[0].sender_person == pa
        assert demands[0].sender_actor == a


def test_s3_r2_reject_flips_both_directions():
    # (war_b, seeded pair b->a values or None, want kind)
    cases = [
        (0.57, None, "reject"),
        (0.57, {"trust": 1.0, "friendship": 1.0}, "accept"),
        (0.53, None, "accept"),
        (0.53, {"trust": 0.0, "grudge": 1.0, "rivalry": 1.0},
         "reject"),
    ]
    for war_b, values, want in cases:
        _world, _hcw, govw = _harness()
        a, b = _countries(govw)
        pa, pb = _holders(govw)
        if values:
            _seed_pair(govw, pb, pa, **values)
        layer = WarLayer()
        record_power_trajectory(layer, (b, a), 5, war_b, 1.0 - war_b,
                                war_b, 0.5, 0.5)
        offer = BargainOffer(
            dyad=(a, b), day_sent=5, day_delivered=6, kind="propose",
            stake_share=0.5, side_payment=0.0, sender_actor=a,
            sender_person=pa)
        govw.offers.append(offer)
        govw._gp_e_resolve_offer(offer, layer, _by_id(govw), 6)
        assert offer.kind == want, (war_b, values)
        assert offer.sender_person == pa  # proposer retained
        contacts = [r for r in govw.leader_contacts
                    if r.kind == want]
        assert len(contacts) == 2


def test_s3_r3_initiation_flips_both_directions():
    # (war_value, seeded pair a->b values or None, want declared)
    cases = [
        (0.57, None, True),
        (0.57, {"trust": 1.0, "friendship": 1.0}, False),
        (0.53, None, False),
        (0.53, {"trust": 0.0, "grudge": 1.0, "rivalry": 1.0}, True),
    ]
    for war_value, values, want in cases:
        _world, _hcw, govw = _harness()
        a, b = _countries(govw)
        pa, pb = _holders(govw)
        if values:
            _seed_pair(govw, pa, pb, **values)
        by_id = _by_id(govw)
        govw.governments[by_id[a].government_id].staff = 4.0
        govw.treaties.append(TreatyRecord(
            parties=(a, b), kind="alliance",
            terms={"stake_share": 0.5}, formed_day=1,
            tension_at_formation=0.9, p_at_formation=0.5,
            c_at_formation=0.5, alliance_day=2))
        layer = WarLayer()
        record_power_trajectory(
            layer, (a, b), 5, war_value, 1.0 - war_value,
            war_value, 0.5, 0.5)
        govw._gp_e_maybe_initiate(a, b, by_id, 6, layer)
        assert ((a, b) in govw._gp_e_initiated_dyads) == want, (
            war_value, values)
        contacts = [r for r in govw.leader_contacts
                    if r.kind == "initiation"]
        assert len(contacts) == (2 if want else 0)


def test_s4_decay_monotonic_and_contact_clock():
    _world, _hcw, govw = _harness()
    a, b = _countries(govw)
    pa, pb = _holders(govw)
    rec = _seed_pair(govw, pa, pb, trust=1.0, friendship=1.0,
                     grudge=1.0, rivalry=1.0, last_contact_day=2)
    expected = {f: getattr(rec, f) for f in FIELDS}
    previous = dict(expected)
    for _ in range(10):
        govw._decay_leader_pairs()
        for f in FIELDS:
            expected[f] += (PRIORS[f] - expected[f]) * 0.01
            value = getattr(rec, f)
            assert value == expected[f]
            assert abs(value - PRIORS[f]) < abs(
                previous[f] - PRIORS[f])
            previous[f] = value
    assert rec.last_contact_day == 2  # decay never touches clock
    govw._record_leader_contact("propose", a, b, 7)
    assert rec.last_contact_day == 7


def test_s5_no_contact_absent_and_fallbacks():
    _world, _hcw, govw = _harness()
    a, b = _countries(govw)
    pa, pb = _holders(govw)
    assert govw.leader_pairs == [] and govw.leader_contacts == []
    assert govw._leader_pair_term_countries(a, b) == 0.0
    assert govw._leader_pair_term(pa, pb) == 0.0
    assert govw._country_holder_person("no_such_country") == ""
    assert govw._leader_pair_term_countries("no_such_country", b) \
        == 0.0
    assert govw._leader_pair_term("", pb) == 0.0
    assert govw._leader_pair_term(pa, pa) == 0.0
    # Self-pair: one person heads both countries -> no pair/record.
    by_id = _by_id(govw)
    gov_b = govw.governments[by_id[b].government_id]
    gov_a = govw.governments[by_id[a].government_id]
    gov_b.holder = OfficeHolder(
        pa, gov_a.holder.name, gov_b.holder.office,
        gov_b.holder.influence, gov_b.holder.approval)
    assert govw._leader_pair_term_countries(a, b) == 0.0
    govw._record_leader_contact("demand", a, b, 4)
    assert govw.leader_pairs == [] and govw.leader_contacts == []


def test_prior_term_zero_and_clamp_bounds():
    _world, _hcw, govw = _harness()
    a, b = _countries(govw)
    pa, pb = _holders(govw)
    rec = _seed_pair(govw, pa, pb)
    assert govw._leader_pair_term(pa, pb) == 0.0
    for day in range(1, 31):
        govw._record_leader_contact("propose", a, b, day)
    assert rec.friendship == 1.0
    for day in range(31, 61):
        govw.write_dyad_reputation(a, b, 0.5, day, "violation")
    assert rec.trust == 0.0 and rec.grudge == 1.0
    assert -0.05 <= govw._leader_pair_term(pa, pb) <= 0.05


def test_sender_person_defaults_and_old_checkpoint():
    _world, _hcw, govw = _harness()
    a, b = _countries(govw)
    demand = DemandRecord(dyad=(a, b), day=1, sender=a, public=True,
                          mobilisation_cost=1.0)
    offer = BargainOffer(dyad=(a, b), day_sent=1, day_delivered=2,
                         kind="propose", stake_share=0.5,
                         side_payment=0.0)
    sanction = DyadicSanctionRecord(
        dyad=(a, b), day=1, sender_cost=1.0, target_cost=1.0,
        terms={}, compliance_condition="tariff_up", broken_days=7,
        status="active")
    for rec in (demand, offer, sanction):
        assert rec.sender_person == ""
        del rec.sender_person
        assert getattr(rec, "sender_person", "") == ""
    # Pre-lane checkpoint: stores absent -> lazy-init, term 0.
    del govw.leader_pairs
    del govw.leader_contacts
    assert govw._leader_pair_term_countries(a, b) == 0.0
    govw._decay_leader_pairs()
    govw._record_leader_contact("propose", a, b, 4)
    assert len(govw.leader_pairs) == 1
    assert len(govw.leader_contacts) == 1


def test_static_mechanism_shape():
    import world_sim.governments as gov_mod
    src = Path(gov_mod.__file__).read_text()
    # Exactly three reader call sites + the definition.
    assert src.count("_leader_pair_term_countries(") == 4
    # Hook-only formation/violation: no explicit contact calls.
    assert '_record_leader_contact(\n                "formation"' \
        not in src
    assert '"formation", a, b, day' not in src
    assert '"violation", a, b, day' not in src
    assert 'event in ("formation", "violation", "honour", ' \
        '"abandon")' in src
    # Decay placement: day += 1, decay, unified.step() in order.
    step_src = src[src.index("    def step(self) -> None:"):]
    assert step_src.index("self.day += 1") < step_src.index(
        "self._decay_leader_pairs()") < step_src.index(
        "self.unified.step()")
    # No aggregate sentiment store, no RNG in the mechanism.
    assert "sentiment" not in src
    mech = src[src.index("    # -- people-first leaders"):]
    mech = mech[:mech.index("    def write_dyad_reputation")]
    assert "random" not in mech

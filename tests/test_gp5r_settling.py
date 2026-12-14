"""GP5-r settling (register 6060-6065): private type + prior +
signal update + initiation reader.

Settling: "One actor holds a private type and a prior and updates
it on a signal or a battle outcome." Signal leg built; battle leg
struck by ruling (no dyadic battle-outcome record exists).

Form (majority): type = true projected-power share_b
(PrivateTypeRecord, core/graphs.py, excluded from beliefs/packet,
opponent-read forbidden, snapshot/restore carry); prior seed
0.5 @ 0.50, component private_type, attribute share,
is_accurate=False; update v'=(c*v+e*x)/(c+e), c'=c+(1-c)e,
e=confidence_for_provenance, observe/observe_signal unchanged,
zero new scalars; evidence = delivered faction-kind DelayedSignal
sender=counterpart, once per content_id (value = global mean
faction influence: climate evidence, not a sender measurement;
the actor can be wrong); caller = GovernmentsWorld dyad step,
graph owned by GovernmentsWorld; reader war_value=1-posterior
once confidence > 0.50, else parent share_a, margin 0.05.

Harness: BorderCoreWorld two-country + HouseholdCashWorld wrap,
30 days, seeds 20261024/20261025 (probe2 harness).
"""
import hashlib
import json
from pathlib import Path

from world_sim.agents.memory import (
    UNKNOWN_PROVENANCE_CONFIDENCE, confidence_for_provenance,
    seed_private_type_prior, update_private_type_prior)
from world_sim.border_core import BorderCoreWorld
from world_sim.communication import DelayedSignal
from world_sim.core.graphs import GraphManager, InformationGraph
from world_sim.country_registry import generate_second_entry
from world_sim.household_cash import HouseholdCashWorld
from world_sim.security_forces import Force
from world_sim.war import WarLayer

SEEDS = (20261024, 20261025)
DAYS = 30
_CACHE = {}


def _run(seed, days=DAYS):
    key = (seed, days)
    if key in _CACHE:
        return _CACHE[key]
    world = BorderCoreWorld(seed, countries=[generate_second_entry(seed)])
    hcw = HouseholdCashWorld(base=world)
    govw = world.base._find_obj("GovernmentsWorld")
    reg = govw._registry()
    entries = reg.entries_in_order()
    for _ in range(days):
        hcw.step()
    comm = world.base._find_obj("CommunicationLayer")
    sec = govw.unified._find_outer_world("SecurityForcesWorld")
    layer = sec.war_layer if sec is not None else None
    graph = govw.information_graph
    out = {
        "countries": [e.country_id for e in entries],
        "country_of": {t: reg.country_of_town(t)
                       for t in reg.towns_in_order()},
        "counts": dict(govw._gp5r_counts),
        "seen": set(govw._gp5r_seen_signal_ids),
        "delivered": [(s.kind, s.sender_actor, s.to_town, s.value,
                       s.provenance, s.content_id)
                      for s in comm.signals_delivered],
        "types": {(k[0], k[1]): v.value
                  for k, v in graph._private_types.items()},
        "priors": {(o, r.target_entity_id): (r.believed_value,
                                             r.confidence,
                                             r.is_accurate,
                                             r.target_component,
                                             r.target_attribute)
                   for o, d in graph._beliefs.items()
                   for r in d.values()},
        "beliefs_by_actor": {o: [(r.target_entity_id,
                                  r.target_component,
                                  r.target_attribute)
                                 for r in graph.get_all_beliefs(o)]
                             for o in graph._beliefs},
        "trajectories": (len(layer.war_rounds.power_trajectories)
                         if layer is not None else 0),
        "initiated": sorted(govw._gp_e_initiated_dyads),
    }
    _CACHE[key] = out
    return out


def _mapped(rows, country_of, countries):
    return [r for r in rows if r[0] == "faction"
            and country_of[r[2]] in countries
            and r[1] in countries
            and country_of[r[2]] != r[1]]


# ---------------------------------------------------------------- S1/E1
def test_s1_type_and_prior_present_both_seeds():
    for seed in SEEDS:
        r = _run(seed)
        a, b = r["countries"]
        assert set(r["types"]) == {(a, b), (b, a)}, seed
        assert set(r["priors"]) == {(a, b), (b, a)}, seed
        for (obs, tgt), (v, c, acc, comp, attr) in r["priors"].items():
            assert comp == "private_type" and attr == "share"
            assert acc is False
            assert 0.0 <= v <= 1.0 and c > UNKNOWN_PROVENANCE_CONFIDENCE
            assert (tgt, obs) in r["types"]  # type behind target
        # Prior can be wrong: differs from the true type.
        assert any(r["priors"][(o, t)][0] != r["types"][(t, o)]
                   for (o, t) in r["priors"]), seed
        # Type values are complementary projected shares.
        assert abs(r["types"][(a, b)] + r["types"][(b, a)] - 1.0) < 1e-9
        # Privacy structural: beliefs carry priors only, no type
        # record is a belief.
        for obs, rows in r["beliefs_by_actor"].items():
            assert all(comp == "private_type" for _, comp, _ in rows)


def test_s1_snapshot_restore_carries_types_and_priors():
    graph = InformationGraph()
    from world_sim.core.graphs import PrivateTypeRecord
    graph.record_private_type(PrivateTypeRecord(
        actor_id="actor_a", counterpart_id="actor_b", value=0.25,
        day=3.0))
    seed_private_type_prior(graph, "actor_b", "actor_a", 3.0)
    update_private_type_prior(graph, "actor_b", "actor_a", 0.2,
                              "CommunicationLayer:T:1:delay=1", 4.0)
    manager = GraphManager()
    manager.information_graph = graph
    snap = manager.snapshot()
    assert len(snap["private_types"]) == 1
    restored = GraphManager()
    restored.restore(snap)
    rec = restored.information_graph.get_private_type("actor_a",
                                                      "actor_b")
    assert rec is not None and rec.value == 0.25 and rec.day == 3.0
    prior = restored.information_graph.get_belief(
        "actor_b", "actor_a", "private_type", "share")
    assert prior is not None and prior.is_accurate is False
    # Pre-GP5-r snapshot (no private_types key) restores empty.
    old = {k: v for k, v in snap.items() if k != "private_types"}
    restored2 = GraphManager()
    restored2.restore(old)
    assert restored2.information_graph._private_types == {}


# ---------------------------------------------------------------- S2/E3
def test_s2_live_signal_update_exact_arithmetic_both_seeds():
    for seed in SEEDS:
        r = _run(seed)
        consumed_rows = [row for row in r["delivered"]
                         if row[5] in r["seen"]]
        mapped = _mapped(consumed_rows, r["country_of"],
                         set(r["countries"]))
        # Recompute the posterior chain per ordered dyad from the
        # delivered mapped signals, ruled arithmetic exact.
        state = {}
        for kind, sender, to_town, value, prov, cid in mapped:
            obs = r["country_of"][to_town]
            v, c = state.get((obs, sender),
                             (0.5, UNKNOWN_PROVENANCE_CONFIDENCE))
            e = confidence_for_provenance(prov)
            x = min(1.0, max(0.0, value))
            state[(obs, sender)] = ((c * v + e * x) / (c + e),
                                    c + (1.0 - c) * e)
        assert set(state) == set(r["priors"]), seed
        for key, (v, c) in state.items():
            pv, pc = r["priors"][key][0], r["priors"][key][1]
            assert pv == v and pc == c, (seed, key, pv, v, pc, c)
            assert pv != 0.5, (seed, key)  # prior moved live


def test_s2_single_update_form_exact_not_overwrite():
    graph = InformationGraph()
    assert seed_private_type_prior(graph, "obs", "tgt", 1.0)
    assert not seed_private_type_prior(graph, "obs", "tgt", 1.0)
    e = confidence_for_provenance("CommunicationLayer:T:1:delay=1")
    assert e == 0.8
    rec = update_private_type_prior(
        graph, "obs", "tgt", 0.2, "CommunicationLayer:T:1:delay=1",
        2.0)
    assert rec.believed_value == (0.50 * 0.5 + e * 0.2) / (0.50 + e)
    assert rec.believed_value == 0.3153846153846154
    assert rec.confidence == 0.50 + (1.0 - 0.50) * e == 0.9
    assert rec.believed_value != 0.2  # not verbatim overwrite
    assert 0.2 < rec.believed_value < 0.5  # strictly between
    assert rec.is_accurate is False
    # Evidence at the prior value moves nothing (falsifier shape).
    rec2 = update_private_type_prior(
        graph, "obs", "tgt", rec.believed_value,
        "CommunicationLayer:T:2:delay=1", 3.0)
    assert rec2.believed_value == rec.believed_value


def test_e3_reconciliation_exact_both_seeds():
    for seed in SEEDS:
        r = _run(seed)
        counts = r["counts"]
        assert counts["consumed"] == counts["updated"] + counts["skipped"]
        assert counts["consumed"] == len(r["seen"])
        consumed_rows = [row for row in r["delivered"]
                         if row[5] in r["seen"]]
        assert counts["consumed"] == len(consumed_rows)
        mapped = _mapped(consumed_rows, r["country_of"],
                         set(r["countries"]))
        assert counts["updated"] == len(mapped), seed
        assert counts["updated"] > 0
        each = {(r["country_of"][row[2]], row[1]) for row in mapped}
        assert len(each) == 2  # both directions updated
        assert counts["seeds"] == 2
        assert counts["type_writes"] == 2 * r["trajectories"]
        assert r["trajectories"] > 0


# ---------------------------------------------------------------- S4
def test_s4_determinism_md5_a_eq_b():
    for seed in SEEDS:
        digests = []
        for _ in range(2):
            _CACHE.pop((seed, DAYS), None)
            r = _run(seed)
            payload = json.dumps({
                "counts": r["counts"],
                "types": {f"{k[0]}|{k[1]}": v
                          for k, v in sorted(r["types"].items())},
                "priors": {f"{k[0]}|{k[1]}": v
                           for k, v in sorted(r["priors"].items())},
            }, sort_keys=True, default=str)
            digests.append(hashlib.md5(payload.encode()).hexdigest())
        assert digests[0] == digests[1], seed


# ---------------------------------------------------------------- S5
def test_s5_writer_and_reader_grep_exact():
    root = Path(__file__).resolve().parent.parent / "world_sim"
    record_belief_callers = {}
    private_type_readers = {}
    observe_signal_callers = {}
    for path in sorted(root.rglob("*.py")):
        text = path.read_text()
        rel = str(path.relative_to(root))
        for needle, store in (
                (".record_belief(", record_belief_callers),
                ("get_private_type(", private_type_readers),
                (".observe_signal(", observe_signal_callers)):
            n = text.count(needle)
            if n:
                store[rel] = n
    # Parent writers (observe, observe_signal, restore, security
    # leak) + ruled seed/update writer in memory.py. Nothing else.
    assert record_belief_callers == {
        "agents/memory.py": 4,
        "core/graphs.py": 1,
        "security.py": 1,
    }, record_belief_callers
    # Opponent-read forbidden: only the graphs.py definition site
    # (def line counts once) reads get_private_type in production.
    assert private_type_readers == {"core/graphs.py": 1}, \
        private_type_readers
    # observe_signal production callers stay zero.
    assert observe_signal_callers == {}, observe_signal_callers


# ---------------------------------------------------------------- S7/S6
def _initiation_case(seed, signal_value):
    """Constructed decisive case on live code (GP-E pattern):
    neutral forces, rigged tension, one stubbed delivered faction
    signal sender=b to a's town (or None = no signal control)."""
    world = BorderCoreWorld(seed, countries=[generate_second_entry(seed)])
    hcw = HouseholdCashWorld(base=world)
    govw = world.base._find_obj("GovernmentsWorld")
    sec = govw.unified._find_outer_world("SecurityForcesWorld")
    assert sec is not None
    sec.war_layer = WarLayer()
    layer = sec.war_layer
    entries = govw._registry().entries_in_order()
    a, b = entries[0].country_id, entries[1].country_id
    town_a, town_b = entries[0].towns[0], entries[1].towns[0]
    for town, fid in ((town_a, "force_a"), (town_b, "force_b")):
        sec.forces[fid] = Force(
            force_id=fid, kind="police", town=town, target_staff=40.0,
            status="operating", trained=16.0, loyalty=0.90,
            readiness=0.65, equipment_condition=0.90, has_base=True,
            cash=2000.0,
            stocks={"food": 500.0, "fuel": 500.0, "equipment": 500.0,
                    "vehicles": 5.0, "uniforms": 100.0,
                    "consumables": 100.0},
            consumed={})
    gov_a = govw.governments[entries[0].government_id]
    gov_a.staff = 4.0
    t0 = gov_a.treasury
    if signal_value is not None:
        media = govw.unified._find_outer_world("MediaWorld")
        assert media is not None
        media.fam.comm.signals_delivered = [DelayedSignal(
            day_sent=4, day_delivered=5, from_town=town_b,
            to_town=town_a, kind="faction", value=signal_value,
            sender_actor=b, content_id="sig:faction:stub:1",
            provenance=f"CommunicationLayer:{town_b}:4:delay=1")]
    govw.day = 5
    world._ensure_tension_state()
    world.tension_levels[(a, b)] = 0.9
    govw._step_posture_and_treaties()
    prior = govw.information_graph.get_belief(
        a, b, "private_type", "share")
    traj = [r for r in layer.war_rounds.power_trajectories
            if r.dyad == (a, b)]
    treaty = govw.treaty_for(a, b)
    return {
        "a": a, "b": b,
        "initiated_ab": (a, b) in govw._gp_e_initiated_dyads,
        "treasury_drop": round(t0 - gov_a.treasury, 4),
        "prior_v": prior.believed_value if prior else None,
        "prior_c": prior.confidence if prior else None,
        "share_a": traj[-1].share_a if traj else None,
        "deal": (float(treaty.terms.get("stake_share", 0.5))
                 if treaty is not None else None),
        "counts": dict(govw._gp5r_counts),
    }


def test_s7_initiation_flip_both_directions_both_seeds():
    for seed in SEEDS:
        low = _initiation_case(seed, 0.2)   # b believed weak
        high = _initiation_case(seed, 0.9)  # b believed strong
        # Exact posterior figures, ruled arithmetic.
        assert low["prior_v"] == 0.3153846153846154
        assert high["prior_v"] == 0.7461538461538462
        assert low["prior_c"] == high["prior_c"] == 0.9
        war_low = 1.0 - low["prior_v"]
        war_high = 1.0 - high["prior_v"]
        assert war_low == 0.6846153846153846
        assert war_high == 0.25384615384615383
        assert low["deal"] is not None and high["deal"] is not None
        assert war_low - low["deal"] >= 0.05, (seed, low)
        assert war_high - high["deal"] < 0.05, (seed, high)
        # Flip observed on live initiation + treasury.
        assert low["initiated_ab"] is True, (seed, low)
        assert high["initiated_ab"] is False, (seed, high)
        assert low["treasury_drop"] > high["treasury_drop"], \
            (seed, low, high)
        assert low["counts"]["updated"] == 1
        assert high["counts"]["updated"] == 1


def test_s6_false_signal_moves_prior_and_decision_wrong_way():
    # Signal value the sender did not send (constructed): the
    # reader consumes the signal, not the true share. True share
    # is identical in both cases; only the signal differs.
    for seed in SEEDS:
        low = _initiation_case(seed, 0.2)
        high = _initiation_case(seed, 0.9)
        assert low["share_a"] == high["share_a"], seed
        assert low["initiated_ab"] != high["initiated_ab"], seed
        # No-signal control: seed alone keeps parent arithmetic.
        control = _initiation_case(seed, None)
        assert control["prior_c"] == UNKNOWN_PROVENANCE_CONFIDENCE
        assert control["prior_v"] == 0.5
        assert control["counts"]["updated"] == 0

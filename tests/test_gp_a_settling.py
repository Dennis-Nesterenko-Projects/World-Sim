"""GP-A settling checks (GP1/GP2/GP18) — harness split per the
re-rule panel (register 4858-4868).

GP1/GP2 prove on the two-country BorderCoreWorld harness, 360 days,
seeds 20261024 + 20261025, constructed IN-TEST (run_border.py has no
--seed flag; SEED is fixed 20261024). GP18 proves on the canonical
runner (seed 20261024) for live delivered signals. No GP1/GP2 claim
here cites the canonical runner. Dyads come from the registry
(entries_in_order), never hardcoded — seed B's second country is
wenmont, not kelhart.
"""
import pytest

from world_sim.border_core import BorderCoreWorld
from world_sim.country_registry import generate_second_entry
from world_sim.f5_world import F5World
from world_sim.household_cash import HouseholdCashWorld
from world_sim.governments import (
    GP_A_DISCOUNT_FACTOR,
    GP_A_TREATY_TENSION_T,
    GP_A_POSTURE_P_RANGE,
    GP_A_POSTURE_C_RANGE,
    GP_A_POSTURE_SCORE_WEIGHT,
    RoutedPermit,
)
from world_sim.communication import CommunicationLayer
from world_sim.media import NewsSignal

SEED_A = 20261024
SEED_B = 20261025
DAYS = 360


def _harness(seed: int, days: int = DAYS) -> BorderCoreWorld:
    world = BorderCoreWorld(seed=seed, countries=[generate_second_entry(seed)])
    for _ in range(days):
        world.step()
    return world


def _gov(world: BorderCoreWorld):
    return world.base._find_obj("GovernmentsWorld")


def _dyads(govw):
    cids = [e.country_id for e in govw._registry().entries_in_order()]
    return [(a, b) for a in cids for b in cids if a != b]


@pytest.fixture(scope="module")
def harness_360():
    """One 360-day harness run per seed, shared by the GP1/GP2
    assertions (read-only)."""
    return {seed: _harness(seed) for seed in (SEED_A, SEED_B)}


def test_gp1_posture_rows_both_seeds(harness_360):
    """GP1 existence: >=1 PostureRecord row per ordered dyad per
    stepped day, both seeds; values in [0, 1]; one filed discount."""
    for seed, world in harness_360.items():
        govw = _gov(world)
        assert govw is not None
        for dyad in _dyads(govw):
            rows = [r for r in govw.posture_records if r.dyad == dyad]
            assert len(rows) == DAYS, (seed, dyad, len(rows))
            assert sorted(r.day for r in rows) == list(range(1, DAYS + 1))
            for r in rows:
                assert 0.0 <= r.p <= 1.0
                assert 0.0 <= r.c <= 1.0
                assert r.stake >= 0.0
                assert r.discount_factor == GP_A_DISCOUNT_FACTOR


def test_gp1_reader_uses_record(harness_360):
    """GP1 reader: score_routed prices the latest PostureRecord
    into the permit decision (breakdown "posture"/"treaty" keys);
    domestic callers (dyad=None) get exactly 0.0 both terms."""
    for seed, world in harness_360.items():
        govw = _gov(world)
        entries = govw._registry().entries_in_order()
        town = entries[0].towns[0]
        gov = govw.governments[entries[0].government_id]
        app = RoutedPermit(
            entity_id="gp_a_reader_probe", facility="GP-A reader probe",
            towns=(town,), kind="town_facility", output="good",
            sector="Manufacturing", risk=0.05, workforce=10.0, margin=1.0)
        for dyad in _dyads(govw):
            _, _, breakdown = govw.score_routed(app, gov, dyad=dyad)
            row = govw.posture_for(*dyad)
            assert row is not None
            assert breakdown["posture"] == round(
                (row.p - 0.5) * GP_A_POSTURE_SCORE_WEIGHT, 3)
            assert breakdown["treaty"] == (
                0.05 if govw.treaty_for(*dyad) is not None else 0.0)
        _, _, domestic = govw.score_routed(app, gov)
        assert domestic["posture"] == 0.0
        assert domestic["treaty"] == 0.0


def test_gp2_treaties_form_both_seeds(harness_360):
    """GP2 existence + firing-only-on-conditions: >=1 treaty per
    re-set trigger, both seeds; every treaty formed with tension
    > T and p/c inside the filed ranges; at most one live treaty
    per ordered dyad."""
    for seed, world in harness_360.items():
        govw = _gov(world)
        assert govw.treaties, (seed, "zero treaties is a FINDING, not a pass")
        seen = set()
        for t in govw.treaties:
            assert t.parties[0] != t.parties[1]
            assert t.kind in ("accord", "alliance")
            assert set(t.terms) >= {"stake_share", "side_payment"}
            assert t.tension_at_formation > GP_A_TREATY_TENSION_T
            assert GP_A_POSTURE_P_RANGE[0] <= t.p_at_formation <= GP_A_POSTURE_P_RANGE[1]
            assert GP_A_POSTURE_C_RANGE[0] <= t.c_at_formation <= GP_A_POSTURE_C_RANGE[1]
            # The writer reads the previous day's tension level
            # (gov steps before border._step_tension each day).
            prev = [r for r in world.tension_records
                    if r.pair == t.parties and r.day == t.formed_day - 1]
            assert prev and prev[0].level == t.tension_at_formation
            row = [r for r in govw.posture_records
                   if r.dyad == t.parties and r.day == t.formed_day]
            assert row and row[0].p == t.p_at_formation
            assert row and row[0].c == t.c_at_formation
            assert t.parties not in seen
            seen.add(t.parties)


def test_gp2_trade_zero_diagnostic(harness_360):
    """Re-set trigger diagnostic: settlements/deliveries/stake
    0 on the 360-day harness both seeds; BA4 remedy 6455
    exact permits/crossings reached (permit identity live,
    precondition permits>0, never vacuous zero)."""
    for seed, world in harness_360.items():
        govw = _gov(world)
        assert world.settlements == []
        assert sum(s.delivered_qty for s in world.shipments.values()) == 0.0
        assert len(world.permits) == 1, seed
        # 6457 re-anchor: crossings 3 both seeds.
        assert len(world.crossings) == 3, seed
        assert all(r.stake == 0.0 for r in govw.posture_records)


def test_gp18_attribution_canonical():
    """GP18 on the canonical runner: every live delivered signal
    (both channels) carries sender actor, content id, provenance;
    content ids are unique per channel."""
    world = HouseholdCashWorld(base=F5World(seed=SEED_A))
    for _ in range(30):
        world.step()
    comm = world._find_obj("CommunicationLayer")
    assert comm is not None
    delivered = list(comm.signals_delivered)
    assert delivered, "no DelayedSignal delivered in 30 canonical days"
    ids = set()
    for sig in delivered:
        assert sig.sender_actor, sig
        assert sig.content_id, sig
        assert sig.provenance, sig
        assert sig.content_id not in ids
        ids.add(sig.content_id)
    fert = world.base.fertility
    media = fert._find_obj("MediaWorld")
    assert media is not None
    news = list(media.news_delivered)
    assert news, "no NewsSignal delivered in 30 canonical days"
    nids = set()
    for sig in news:
        assert sig.sender_actor, sig
        assert sig.content_id, sig
        assert sig.provenance, sig
        assert sig.content_id not in nids
        nids.add(sig.content_id)


def test_gp18_news_feed_reader():
    """GP18 -> Q4: _step_tension's attributed-news read. On the
    standalone harness no MediaWorld is reachable, so every
    TensionRecord carries news_grievance 0.0 (ruled bound). The
    helper sums delivered attributed news correctly when one is
    supplied: sender_actor == a, to_town in b, in-window only."""
    world = _harness(SEED_A, days=30)
    govw = _gov(world)
    entries = govw._registry().entries_in_order()
    a, b = entries[0].country_id, entries[1].country_id
    assert all(r.news_grievance == 0.0 for r in world.tension_records)
    town_b = entries[1].towns[0]
    town_a = entries[0].towns[0]

    class _Media:
        news_delivered = [
            NewsSignal(day_sent=2, day_delivered=3, from_town=town_a,
                       to_town=town_b, grievance=3.0, sender_actor=a,
                       content_id="n1", provenance="MediaWorld"),
            NewsSignal(day_sent=2, day_delivered=3, from_town=town_a,
                       to_town=town_b, grievance=5.0, sender_actor="other",
                       content_id="n2", provenance="MediaWorld"),
            NewsSignal(day_sent=2, day_delivered=3, from_town=town_a,
                       to_town=town_a, grievance=7.0, sender_actor=a,
                       content_id="n3", provenance="MediaWorld"),
            NewsSignal(day_sent=0, day_delivered=0, from_town=town_a,
                       to_town=town_b, grievance=11.0, sender_actor=a,
                       content_id="n4", provenance="MediaWorld"),
        ]

    assert world._news_grievance(a, b, 5, 1, _Media()) == 3.0
    assert world._news_grievance(a, b, 5, 1, None) == 0.0


def test_tamper_posture_writer_breaks_gp1(monkeypatch):
    """Tamper: a dead posture writer leaves zero rows — the GP1
    check fails (not vacuous)."""
    from world_sim.governments import GovernmentsWorld
    monkeypatch.setattr(GovernmentsWorld, "_step_posture_and_treaties",
                        lambda self: None)
    world = _harness(SEED_A, days=30)
    assert _gov(world).posture_records == []


def test_tamper_treaty_writer_breaks_gp2(monkeypatch):
    """Tamper: an unsatisfiable trigger leaves zero treaties — the
    GP2 check fails (not vacuous)."""
    monkeypatch.setattr("world_sim.governments.GP_A_TREATY_TENSION_T", 2.0)
    world = _harness(SEED_A, days=30)
    assert _gov(world).treaties == []


def test_tamper_attribution_writer_breaks_gp18(monkeypatch):
    """Tamper: a dead signal writer leaves zero delivered signals —
    the GP18 check fails (not vacuous)."""
    monkeypatch.setattr(CommunicationLayer, "step",
                        lambda self, day: None)
    world = HouseholdCashWorld(base=F5World(seed=SEED_A))
    for _ in range(5):
        world.step()
    assert world._find_obj("CommunicationLayer").signals_delivered == []

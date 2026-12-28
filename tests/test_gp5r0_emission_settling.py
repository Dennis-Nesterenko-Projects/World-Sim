"""GP5-r0 settling (re-panel register 6063-6065): cross-country
DelayedSignal emission. Emission town universe = registry
towns_in_order() (fallback TOWNS), delay .get(town, 1); values,
kinds, content_id and provenance formulas unchanged; zero new
scalars. Values stay global means (climate evidence, not a sender
measurement; the actor can be wrong).

Harness: BorderCoreWorld two-country (3+2 towns) + HouseholdCashWorld
wrap, 30 days, seeds 20261024/20261025. Per kind per emission day:
20 ordered pairs (cross-country 12, same-country 8). Delay 1, so
30 stepped days deliver emission days 1..29 and queue day 30.
"""
import hashlib
import json
from pathlib import Path

from world_sim.border_core import BorderCoreWorld
from world_sim.communication import CommunicationLayer
from world_sim.country_registry import default_registry, generate_second_entry
from world_sim.household_cash import HouseholdCashWorld
from world_sim.services import TOWNS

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
    towns_by_country = {e.country_id: list(e.towns) for e in entries}
    for _ in range(days):
        hcw.step()
    comm = world.base._find_obj("CommunicationLayer")
    fam = world.base._find_obj("FamiliesWorld")

    def rows(sigs):
        return [(s.day_sent, s.day_delivered, s.from_town, s.to_town,
                 s.kind, s.value, s.sender_actor, s.content_id,
                 s.provenance) for s in sigs]

    out = {
        "countries": [e.country_id for e in entries],
        "towns_by_country": towns_by_country,
        "towns": reg.towns_in_order(),
        "country_of": {t: reg.country_of_town(t)
                       for t in reg.towns_in_order()},
        "delivered": rows(comm.signals_delivered),
        "queued": rows(comm.signals_queued),
        "delay_days": dict(comm.delay_days),
        "consumed": fam._price_signals_consumed,
        "cursor": fam._signals_cursor,
        "family_values": sorted(
            (fid, f.town, f.trust_signal, f.latest_delivered_price)
            for fid, f in fam.families.items()),
    }
    _CACHE[key] = out
    return out


def _cross(rows, country_of, kind=None):
    return [r for r in rows
            if country_of[r[2]] != country_of[r[3]]
            and (kind is None or r[4] == kind)]


def test_e1_cross_country_exact_both_seeds():
    for seed in SEEDS:
        r = _run(seed)
        a, b = r["countries"]
        na, nb = len(r["towns_by_country"][a]), len(r["towns_by_country"][b])
        assert (na, nb) == (3, 2), (seed, na, nb)
        delivered_days = DAYS - 1  # delay 1: day-30 emission still queued
        for kind in ("faction", "price"):
            rows = [x for x in r["delivered"] if x[4] == kind]
            assert len(rows) == 20 * delivered_days, (seed, kind, len(rows))
            cross = _cross(rows, r["country_of"])
            assert len(cross) == 12 * delivered_days, (seed, kind)
            assert len(rows) - len(cross) == 8 * delivered_days, (seed, kind)
            for src, dst in ((a, b), (b, a)):
                n = sum(1 for x in cross
                        if r["country_of"][x[2]] == src
                        and r["country_of"][x[3]] == dst)
                assert n == na * nb * delivered_days, (seed, kind, src, dst, n)
                assert n > 0
        # Attribution: sender_actor == country of from_town, every row.
        for row in r["delivered"] + r["queued"]:
            assert row[6] == r["country_of"][row[2]], (seed, row)
            assert row[1] - row[0] == 1, (seed, row)  # delay 1 exact
        ids = [row[7] for row in r["delivered"] + r["queued"]]
        assert len(ids) == len(set(ids)), seed  # content_id unique
        assert {row[4] for row in r["delivered"]} == {"faction", "price"}


def test_e2_one_country_sequence_identical():
    """1-entry registry: emission sequence is the parent TOWNS x TOWNS
    sequence exact (pairs, order, content_id, provenance, sender)."""
    from world_sim.families import FamiliesWorld
    w = FamiliesWorld(seed=SEEDS[0])
    for _ in range(20):
        w.step()
    comm = w.comm
    reg = default_registry()
    assert reg.towns_in_order() == list(TOWNS)
    got = [(s.day_sent, s.from_town, s.to_town, s.kind, s.content_id,
            s.provenance, s.sender_actor)
           for s in comm.signals_delivered + comm.signals_queued]
    want = []
    seq = 0
    for day in range(1, 21):
        for town in TOWNS:
            for other in TOWNS:
                if other == town:
                    continue
                for kind in ("faction", "price"):
                    want.append((
                        day, town, other, kind,
                        f"sig:{kind}:{day}:{town}:{other}:{seq}",
                        f"CommunicationLayer:{town}:{day}:delay=1",
                        reg.country_of_town(town)))
                    seq += 1
    assert got == want


def test_e2_fallback_towns_when_registry_unresolvable():
    comm = CommunicationLayer.__new__(CommunicationLayer)
    comm.gov = None
    assert comm._emission_towns() == list(TOWNS)

    class _GovNone:
        def _registry(self):
            return None

    class _GovNoFn:
        def _registry(self):
            return object()

    comm.gov = _GovNone()
    assert comm._emission_towns() == list(TOWNS)
    comm.gov = _GovNoFn()
    assert comm._emission_towns() == list(TOWNS)


def test_e3_delivered_queued_consumed_exact_both_seeds():
    for seed in SEEDS:
        r = _run(seed)
        # Emitted exact: 20 pairs x 2 kinds x 30 days.
        assert len(r["delivered"]) + len(r["queued"]) == 40 * DAYS, seed
        assert len(r["delivered"]) == 40 * (DAYS - 1), seed
        assert len(r["queued"]) == 40, seed
        for kind in ("faction", "price"):
            d = sum(1 for x in r["delivered"] if x[4] == kind)
            q = sum(1 for x in r["queued"] if x[4] == kind)
            assert (d, q, d + q) == (580, 20, 600), (seed, kind, d, q)
        cross = _cross(r["delivered"], r["country_of"])
        assert len(cross) + (len(r["delivered"]) - len(cross)) \
            == len(r["delivered"]), seed
        # Families consumption exact; consumed rise vs parent (174 at
        # 30d) is the declared by-design 2-country count move.
        price_delivered = sum(1 for x in r["delivered"] if x[4] == "price")
        assert r["consumed"] == price_delivered == 580, seed
        assert r["cursor"] == len(r["delivered"]), seed
        # Values global: one distinct value per (day_sent, kind) across
        # every sender, so last-wins family values cannot move.
        by_day_kind = {}
        for row in r["delivered"] + r["queued"]:
            by_day_kind.setdefault((row[0], row[4]), set()).add(row[5])
        assert all(len(v) == 1 for v in by_day_kind.values()), seed
        # Lane1 (Stage A panel 2026-12-28): second-country towns
        # carry a live delay_days key (registry telecom/delay loops).
        second = r["towns_by_country"][r["countries"][1]]
        assert all(t in r["delay_days"] for t in second), seed
        assert set(r["delay_days"]) == {
            t for towns in r["towns_by_country"].values()
            for t in towns}, seed


def test_s4_determinism_md5():
    digests = []
    for _ in range(2):
        _CACHE.pop((SEEDS[0], DAYS), None)
        r = _run(SEEDS[0])
        blob = json.dumps(
            {"delivered": r["delivered"], "queued": r["queued"],
             "family_values": r["family_values"]},
            sort_keys=True).encode()
        digests.append(hashlib.md5(blob).hexdigest())
    assert digests[0] == digests[1], digests


def test_s5_signals_delivered_writers():
    root = Path(__file__).resolve().parent.parent / "world_sim"
    writers = []
    for path in sorted(root.rglob("*.py")):
        for i, line in enumerate(path.read_text().splitlines(), 1):
            if "signals_delivered.append" in line \
                    or "signals_delivered.extend" in line:
                writers.append(f"{path.name}:{i}")
    assert len(writers) == 1 and writers[0].startswith("communication.py:"), \
        writers


def test_s6_tamper_town_universe_revert_fails_e1(monkeypatch):
    monkeypatch.setattr(CommunicationLayer, "_emission_towns",
                        lambda self: list(TOWNS))
    _CACHE.pop((SEEDS[0], 5), None)
    try:
        r = _run(SEEDS[0], days=5)
    finally:
        _CACHE.pop((SEEDS[0], 5), None)
    assert _cross(r["delivered"], r["country_of"], "faction") == []


def test_s6_tamper_attribution_break_fails_e1(monkeypatch):
    monkeypatch.setattr(CommunicationLayer, "_country_of_town",
                        lambda self, town: "")
    _CACHE.pop((SEEDS[0], 5), None)
    try:
        r = _run(SEEDS[0], days=5)
    finally:
        _CACHE.pop((SEEDS[0], 5), None)
    bad = [row for row in r["delivered"]
           if row[6] != r["country_of"][row[2]]]
    assert bad, "attribution tamper did not bite"

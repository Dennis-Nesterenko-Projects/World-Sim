"""Tests for the Tier A item 10 media news queue buckets.

Buckets are a lookup reorganisation only: delivery order, timing,
and grievance spread must match the old scan-in-list-order pass
exactly. In particular:
- delivery happens at the START of _step_media, before emission, so
  a delay-0 signal emitted today is first deliverable tomorrow;
- due signals deliver in emission order, even when their delivery
  days are out of order (a later-emitted signal with an earlier
  delivery day must NOT jump ahead of an earlier-emitted one, or
  the float accumulation in the spread changes in the last bits);
- bucket boundaries (due today vs tomorrow, empty queues) behave;
- a world unpickled from a pre-bucket checkpoint rebuilds buckets
  from news_queued and keeps stepping exactly.
"""
from world_sim.neutral_gen import (
    TOWN_GRAIN,
    TOWN_IRON,
    TOWN_TIMBER,
)

import pickle

from world_sim.media import (
    MediaCompany, MediaWorld, NewsSignal,
    GRIEVANCE_SPREAD_CAP, GRIEVANCE_SPREAD_FACTOR,
)
from world_sim.services import TOWNS


def _world_with_outlet(medium="print", town=TOWN_IRON):
    from world_sim.companies import Company
    w = MediaWorld(seed=20261024)
    comp = Company(
        entity_id=w.registry._next_id("company"),
        name=f"{town} {medium.capitalize()} News",
        town=town, kind="media", sector="media",
        cash=500.0, cash_start=500.0, formed_day=1)
    w.registry.add(comp)
    m = MediaCompany(company_id=comp.entity_id, town=town, medium=medium,
                     stance_faction="faction_green", status="operating",
                     formed_day=1, seed_capital=500.0)
    comp.staff = 5.0
    comp.staff_lab = 3.5
    comp.staff_skilled = 1.5
    w.companies.append(m)
    w.day = 1
    return w, m, comp


def _grievance_high_capital(town):
    """Module-level (picklable) grievance stub: high in the iron town."""
    return 0.80 if town == TOWN_IRON else 0.10


def _quiet(w):
    """Stop outlets emitting new signals: close them (delivery of
    already-queued signals still runs in _step_media)."""
    for m in w.companies:
        m.status = "closed"


def _spread_add(grievance):
    return min(GRIEVANCE_SPREAD_CAP, grievance * GRIEVANCE_SPREAD_FACTOR)


def test_delivery_in_emission_order_not_delivery_day_order():
    # Emission order deliberately disagrees with delivery-day order:
    # sig1 is emitted first but delivers last; sig2 is emitted
    # second but delivers first. The old scan delivered in list
    # (emission) order; buckets must reproduce that, not day order.
    w, _, _ = _world_with_outlet()
    _quiet(w)
    w._queue_news(NewsSignal(day_sent=1, day_delivered=5,
                             from_town=TOWN_IRON, to_town=TOWN_GRAIN,
                             grievance=0.80))
    w._queue_news(NewsSignal(day_sent=2, day_delivered=3,
                             from_town=TOWN_IRON, to_town=TOWN_TIMBER,
                             grievance=0.70))
    w._queue_news(NewsSignal(day_sent=3, day_delivered=5,
                             from_town=TOWN_IRON, to_town=TOWN_GRAIN,
                             grievance=0.60))
    assert [s.to_town for s in w.news_queued] == [
        TOWN_GRAIN, TOWN_TIMBER, TOWN_GRAIN]
    w.day = 5
    w._step_media()
    assert [s.to_town for s in w.news_delivered] == [
        TOWN_GRAIN, TOWN_TIMBER, TOWN_GRAIN]
    assert w.news_queued == []
    assert w.spread_events == 3
    # Spread total accumulated in emission order, exactly.
    expected = 0.0
    for g in (0.80, 0.70, 0.60):
        expected += _spread_add(g)
    assert w.spread_grievance_total == expected
    # And the per-key res accumulation also follows emission order:
    # the grain town received sig1 then sig3.
    key = (TOWN_GRAIN, f"media_news_{TOWN_IRON}")
    gr, res = w.cw.applicant_grievance[key]
    assert gr == max(_spread_add(0.80), _spread_add(0.60))
    assert res == _spread_add(0.80) * 0.5 + _spread_add(0.60) * 0.5


def test_bucket_boundaries_and_empty_queue():
    w, _, _ = _world_with_outlet()
    _quiet(w)
    # Empty queue: stepping must not raise, and buckets stay empty.
    w.day = 1
    w._step_media()
    assert w.news_queued == [] and w.news_delivered == []
    # Due today drains; due tomorrow stays.
    w._queue_news(NewsSignal(day_sent=1, day_delivered=2,
                             from_town=TOWN_IRON, to_town=TOWN_GRAIN,
                             grievance=0.50))
    w._queue_news(NewsSignal(day_sent=1, day_delivered=3,
                             from_town=TOWN_IRON, to_town=TOWN_TIMBER,
                             grievance=0.50))
    w.day = 2
    w._step_media()
    assert len(w.news_delivered) == 1
    assert w.news_delivered[0].to_town == TOWN_GRAIN
    assert len(w.news_queued) == 1
    # A bucket for a past day (e.g. after a missed step) still drains.
    w.day = 9
    w._step_media()
    assert w.news_queued == []
    assert len(w.news_delivered) == 2


def test_delay_zero_signal_not_delivered_same_step():
    # Current semantics, pinned: delivery runs before emission in
    # _step_media, so a delay-0 signal emitted today is first
    # deliverable tomorrow. Buckets must not "fix" this into
    # same-day delivery.
    w, _, _ = _world_with_outlet()
    w.gov.town_grievance = _grievance_high_capital
    w.fam.comm.delay_days = {t: 0 for t in TOWNS}
    w.day = 1
    w._step_media()
    assert len(w.news_queued) == 2
    assert w.spread_events == 0
    w.day = 2
    w._step_media()
    # Day-1 signals delivered; the outlet also emitted 2 fresh
    # delay-0 signals during the day-2 step, still queued.
    assert w.spread_events == 2
    assert len(w.news_delivered) == 2
    assert len(w.news_queued) == 2
    w.day = 3
    w._step_media()
    assert w.spread_events == 4
    assert len(w.news_delivered) == 4


def test_prebucket_checkpoint_rebuild_stays_exact():
    # Simulate a world unpickled from a pre-bucket checkpoint:
    # buckets and counter gone, and queued signals stripped of seq
    # (their __dict__ entries removed -- note the class default 0
    # still shows, which is exactly why the rebuild renumbers by
    # list position instead of trusting seq).
    w, _, _ = _world_with_outlet()
    w.gov.town_grievance = _grievance_high_capital
    w.fam.comm.delay_days = {t: 1 for t in TOWNS}
    w.day = 1
    w._step_media()
    assert len(w.news_queued) == 2
    blob = pickle.dumps(w)
    w2 = pickle.loads(blob)
    del w2._news_buckets
    del w2._news_seq
    for sig in w2.news_queued:
        sig.__dict__.pop("seq", None)
    # Twin uninterrupted world for comparison.
    w3, _, _ = _world_with_outlet()
    w3.gov.town_grievance = _grievance_high_capital
    w3.fam.comm.delay_days = {t: 1 for t in TOWNS}
    w3.day = 1
    w3._step_media()
    # Step both; the rebuilt world must match the twin exactly.
    for day in (2, 3):
        w2.day = day
        w2._step_media()
        w3.day = day
        w3._step_media()
    assert w2.spread_events == w3.spread_events
    assert w2.spread_grievance_total == w3.spread_grievance_total
    assert len(w2.news_queued) == len(w3.news_queued)
    assert len(w2.news_delivered) == len(w3.news_delivered)
    # News reconciliation holds in the rebuilt world (overall
    # validate() is not asserted: this synthetic forced-outlet
    # world never ran the full chain, so it fails unrelated
    # checks -- grid state, proto-institutions -- on base too).
    _, checks, _ = w2.validate()
    assert any("news signals reconcile" in c for c in checks)
    # And a normal pickle round-trip (buckets present) also works.
    w4 = pickle.loads(pickle.dumps(w3))
    w4.day = 4
    w4._step_media()
    _, checks4, _ = w4.validate()
    assert any("news signals reconcile" in c for c in checks4)


def test_bucket_matches_old_scan_on_a_live_run():
    # 30-day MediaWorld run: the validate news reconciliation
    # (filed = queued + delivered) must hold every day, and bucket
    # totals must equal list totals at every snapshot.
    w = MediaWorld(seed=20261024)
    for _ in range(30):
        w.step()
        queued = len(w.news_queued)
        bucket_total = sum(len(b) for b in w._news_buckets.values())
        assert bucket_total == queued
        # Only the news reconciliation is asserted here: a
        # standalone MediaWorld run shows transient validate gaps
        # in unrelated layers (proto-institutions day 1, lumber /
        # metal buyers days 24+) on the BASE code too, so overall
        # validate() is not expected to pass every intermediate day.
        _, checks, _ = w.validate()
        assert any("news signals reconcile" in c for c in checks)

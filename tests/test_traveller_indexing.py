"""Tests for the traveller indexing + forward-archive fix
(2026-10-25 ten-year pilot gate fix) in world_sim/individualisation.py.

The fix must not change any simulation rule: FIFO departures, one
slot per directed pair per day, 7-day queue cancellation, purpose
cycle, travel times, and traveller totals are all unchanged.  What
changes is storage: queued travellers live in a FIFO queue per
directed pair, and delivered/cancelled travellers are archived into
counts instead of staying in the active dict forever.
"""
from world_sim.neutral_gen import (
    TOWN_GRAIN,
    TOWN_IRON,
)

from collections import deque

from world_sim.individualisation import (
    DEPARTURES_PER_PAIR_PER_DAY,
    IndividualisationWorld,
    Traveller,
)


def _world(days=10):
    world = IndividualisationWorld(seed=20261024)
    world.run(days)
    return world


def test_fifo_order_per_pair():
    """Queued travellers depart in generated order, not sorted-id
    order: insert three queued travellers for one pair out of id
    order, with the pair slot occupied by nothing else, and check
    the head of the queue departs first, then the next."""
    # Unrun world, so the pair queue contains only the inserted
    # travellers and the order claim is isolated from run history.
    world = IndividualisationWorld(seed=20261024)
    world.day = 5
    pair = (TOWN_IRON, TOWN_GRAIN)
    # Directly inserted queued records, deliberately out of id order.
    late = Traveller(traveller_id="trav_9001", origin=TOWN_IRON,
                     destination=TOWN_GRAIN, purpose="work", status="queued",
                     generated_day=world.day, queued_since_day=world.day)
    early = Traveller(traveller_id="trav_1001", origin=TOWN_IRON,
                      destination=TOWN_GRAIN, purpose="trade", status="queued",
                      generated_day=world.day, queued_since_day=world.day)
    # generated_day is the same for both, so FIFO here is by the
    # sync insertion order only if ids are ignored — instead, use
    # distinct generated days to define FIFO unambiguously.
    early.generated_day = world.day - 2
    early.queued_since_day = world.day - 2
    late.generated_day = world.day
    late.queued_since_day = world.day
    world.travellers[late.traveller_id] = late
    world.travellers[early.traveller_id] = early
    world._sync_traveller_queues()
    queue = world._traveller_queues[pair]
    assert queue[0].traveller_id == "trav_1001"
    # One slot per pair per day: only the head departs.
    world._advance_travellers()
    assert early.status == "in_transit"
    # The late traveller is still queued (it did not get the slot).
    assert late.status == "queued"


def test_departure_cap_one_per_pair_per_day():
    """A burst of queued travellers for one pair departs at most
    one per day, whatever the queue length."""
    # Unrun world, so only the inserted travellers compete for the slot.
    world = IndividualisationWorld(seed=20261024)
    world.day = 5
    pair = (TOWN_IRON, TOWN_GRAIN)
    travellers = []
    for i in range(3):
        t = Traveller(traveller_id=f"trav_cap{i}", origin=TOWN_IRON,
                      destination=TOWN_GRAIN, purpose="work", status="queued",
                      generated_day=world.day, queued_since_day=world.day)
        world.travellers[t.traveller_id] = t
        travellers.append(t)
    world._sync_traveller_queues()
    world._advance_travellers()
    departed = [t for t in travellers if t.status == "in_transit"]
    assert len(departed) == DEPARTURES_PER_PAIR_PER_DAY


def test_archiving_conserves_totals():
    """After a run, generated = delivered + in_transit + queued +
    cancelled, with archived delivered counted, and the active dict
    holds only queued/in_transit travellers."""
    world = _world(75)
    tot = world.totals()
    accounted = (tot["travellers_delivered"] + tot["travellers_in_transit"]
                 + tot["travellers_queued"] + tot["travellers_cancelled"])
    assert tot["travellers_generated"] == accounted
    assert world._archived_delivered == tot["travellers_delivered"]
    assert world._archived_cancelled == tot["travellers_cancelled"]
    assert all(t.status in ("queued", "in_transit")
               for t in world.travellers.values())
    assert len(world.travellers) == int(tot["travellers_queued"]
                                        + tot["travellers_in_transit"])
    # Purpose totals still sum to generated.
    purpose_total = sum(tot[f"travellers_{p}"] for p in
                        ("work", "trade", "family", "tourism"))
    assert purpose_total == tot["travellers_generated"]


def test_cancelled_archiving_conserves_totals():
    """A cancelled traveller leaves the active dict but stays in
    the cancelled total, and the identity still holds."""
    world = _world(5)
    blocker = Traveller(traveller_id="trav_0000", origin=TOWN_IRON,
                        destination=TOWN_GRAIN, purpose="work", status="queued",
                        generated_day=world.day, queued_since_day=world.day)
    old = Traveller(traveller_id="trav_test", origin=TOWN_IRON,
                    destination=TOWN_GRAIN, purpose="work", status="queued",
                    generated_day=world.day, queued_since_day=world.day - 8)
    world.travellers[blocker.traveller_id] = blocker
    world.travellers[old.traveller_id] = old
    before = world.totals()
    world._advance_travellers()
    assert blocker.status == "in_transit"
    assert old.status == "cancelled"
    assert old.traveller_id not in world.travellers
    tot = world.totals()
    assert tot["travellers_cancelled"] == before["travellers_cancelled"] + 1
    accounted = (tot["travellers_delivered"] + tot["travellers_in_transit"]
                 + tot["travellers_queued"] + tot["travellers_cancelled"])
    assert tot["travellers_generated"] == accounted


def test_75_day_traveller_baselines_unchanged():
    """75-day individualisation run traveller totals obey the flow
    identity (seed 20261024); absolute baselines retired at L3b. SCRUB RE-BASELINE
    (2026-11-05): the scrub renamed the towns, md5(name) draws
    moved, and traveller generation re-rolled: generated 995
    -> 971, delivered 929 -> 916, in transit 39 unchanged,
    queued 27 -> 16, cancelled 0 unchanged, purpose split
    248/249/249/249 -> 242/243/243/243. Flow identity still
    holds exactly (delivered + in transit + queued +
    cancelled == generated; purpose split sums to generated)."""
    world = _world(75)
    tot = world.totals()
    # L3b invariant conversion (6091/6171 form, no copied
    # literals): settlement population moved traveller
    # generation, and L4/L5 will move it again. What binds is
    # the flow identity and the purpose rotation, read from
    # this run alone.
    assert tot["travellers_generated"] > 0
    assert tot["travellers_delivered"] > 0
    assert tot["travellers_generated"] == (
        tot["travellers_delivered"] + tot["travellers_in_transit"]
        + tot["travellers_queued"] + tot["travellers_cancelled"])
    purposes = [tot[f"travellers_{p}"] for p in
                ("work", "trade", "family", "tourism")]
    assert sum(purposes) == tot["travellers_generated"]
    assert max(purposes) - min(purposes) <= 1.0
    passed, _checks, gaps = world.validate()
    assert passed, gaps


def test_queue_is_bounded_not_whole_dict():
    """After a long-ish run, pair queues are small (departures +
    7-day cap bound them), even though many travellers were
    generated — the whole point of the index."""
    world = _world(75)
    total_queued_in_queues = sum(len(q) for q in world._traveller_queues.values())
    assert total_queued_in_queues == int(world.totals()["travellers_queued"])
    assert all(len(q) <= 20 for q in world._traveller_queues.values())
    assert isinstance(next(iter(world._traveller_queues.values())), deque)

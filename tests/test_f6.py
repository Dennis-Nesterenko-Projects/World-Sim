"""F6 tests: the adjudicated verdict record and its live reader.

One frozen entry per decided dispute (entity_id, town, kind,
outcome, decided_day), fed at the decision sites, surviving
the archive window. The reader computes daily stepped totals
by outcome and town FROM the record and reconciles three
integer-exact identities against the courts world. No new
dispute kinds, no verdict re-decision, no governance, no
threshold change is tested here: the closed kind/outcome sets
are the ones the live courts code already writes.
"""

import pickle

import pytest

from world_sim.courts import (
    ARCHIVE_WINDOW_DAYS,
    Court,
    JusticeWorld,
)
from world_sim.f5_world import F5World
from world_sim.household_cash import HouseholdCashWorld
from world_sim.neutral_gen import TOWN_IRON
from world_sim.services import TOWNS
from world_sim.verdict_record import (
    DISPUTE_KINDS,
    VERDICT_OUTCOMES,
    VerdictEntry,
    VerdictReader,
    VerdictRecord,
)

SEED = 20261024
FIXTURE_DAYS = 150


@pytest.fixture(scope="module")
def f6_150():
    """Standalone courts world, 150 days, reader stepped daily."""
    courts = JusticeWorld(seed=SEED)
    reader = VerdictReader(
        record=courts.verdict_record,
        courts=courts,
        archive_window_days=ARCHIVE_WINDOW_DAYS,
    )
    for day in range(1, FIXTURE_DAYS + 1):
        courts.step()
        reader.step(day)
    return courts, reader


def _entry(**over):
    base = {
        "entity_id": "dispute_0001",
        "town": TOWN_IRON,
        "kind": "contract",
        "outcome": "award",
        "decided_day": 10,
    }
    base.update(over)
    return VerdictEntry(**base)


# -- record --------------------------------------------------------


def test_entry_is_frozen_and_validates_closed_sets():
    entry = _entry()
    assert entry.to_dict() == {
        "entity_id": "dispute_0001",
        "town": TOWN_IRON,
        "kind": "contract",
        "outcome": "award",
        "decided_day": 10,
    }
    assert VerdictEntry.from_dict(entry.to_dict()) == entry
    with pytest.raises(ValueError):
        _entry(kind="invented_kind")
    with pytest.raises(ValueError):
        _entry(outcome="invented_outcome")
    with pytest.raises(ValueError):
        _entry(decided_day=0)
    with pytest.raises(ValueError):
        _entry(entity_id="")
    assert set(DISPUTE_KINDS) == {
        "permit", "contract", "loan", "labour",
        "petty_crime", "white_collar",
    }
    assert set(VERDICT_OUTCOMES) == {
        "dismissed_on_delay", "punished_white_collar",
        "punished_petty", "acquitted", "permit_reversed",
        "permit_upheld", "award", "settle", "dismiss",
    }


def test_append_upserts_by_entity_id_and_withdraw_removes():
    record = VerdictRecord()
    assert record.append(_entry()) is True
    assert len(record) == 1
    # Re-decision after appeal supersedes: still one entry.
    assert record.append(_entry(outcome="settle", decided_day=14)) is False
    assert len(record) == 1
    assert record.get("dispute_0001").outcome == "settle"
    assert record.get("dispute_0001").decided_day == 14
    assert record.append(_entry(entity_id="dispute_0002")) is True
    assert len(record) == 2
    assert record.withdraw("dispute_0001") is True
    assert record.withdraw("dispute_0001") is False
    assert len(record) == 1
    assert "dispute_0001" not in record


def test_counts_and_fingerprint_are_deterministic():
    record = VerdictRecord()
    record.append(_entry())
    record.append(_entry(entity_id="dispute_0002", outcome="dismiss",
                         decided_day=12))
    assert record.count_by_outcome() == {"award": 1, "dismiss": 1}
    assert record.count_by_town() == {TOWN_IRON: 2}
    assert record.count_by_kind() == {"contract": 2}
    first = record.fingerprint()
    twin = VerdictRecord.from_state(record.to_state())
    assert twin == record
    assert twin.fingerprint() == first
    record.append(_entry(entity_id="dispute_0003", outcome="award",
                         decided_day=13))
    assert record.fingerprint() != first
    blob = pickle.dumps(record)
    assert pickle.loads(blob) == record


# -- reader --------------------------------------------------------


def test_reader_raises_before_first_step():
    record = VerdictRecord()
    record.append(_entry())
    reader = VerdictReader(record=record)
    with pytest.raises(ValueError):
        reader.totals()


def test_reader_steps_daily_totals_from_the_record():
    record = VerdictRecord()
    reader = VerdictReader(record=record)
    row = reader.step(10)
    assert row.total == 0 and row.decided_today == 0
    record.append(_entry())
    record.append(_entry(entity_id="dispute_0002", outcome="dismiss",
                         decided_day=11))
    row = reader.step(11)
    assert row.total == 2 and row.decided_today == 1
    assert row.by_outcome == {"award": 1, "dismiss": 1}
    assert row.by_town == {TOWN_IRON: 2}
    totals = reader.totals()
    assert totals["days_read"] == 2
    assert totals["verdicts_total"] == 2
    assert totals["verdict_days_nonzero"] == 1
    assert totals["money_touched"] == "none"
    ok, _checks, gaps = reader.validate()
    assert ok is True
    assert gaps == []


def test_reader_reconciles_live_plus_archive_exactly():
    # Stub courts: 1 live decided, 1 archived, by hand.
    from types import SimpleNamespace

    live = SimpleNamespace(
        entity_id="dispute_0001", town=TOWN_IRON, kind="contract",
        outcome="award", decided_day=200, status="decided",
    )
    courts = SimpleNamespace(
        decided_cases=lambda: [live],
        decided_total=2,
        _archived_disputes=1,
        _archived_by_outcome={"settle": 1},
        _archived_by_town={TOWN_IRON: 1},
        _archived_by_kind={"contract": 1},
    )
    record = VerdictRecord()
    record.append(_entry(decided_day=200))
    record.append(_entry(entity_id="dispute_0002", outcome="settle",
                         decided_day=5))
    reader = VerdictReader(
        record=record, courts=courts,
        archive_window_days=ARCHIVE_WINDOW_DAYS,
    )
    reader.step(200)
    rec = reader.reconcile(200)
    assert rec["total_diff"] == 0
    assert rec["outcome_diff"] == 0
    assert rec["town_diff"] == 0
    # decided_day 5 is past the window on day 200: the archived
    # subset is exactly the one archived dispute.
    assert rec["archive_total_diff"] == 0
    assert rec["archive_outcome_diff"] == 0
    assert rec["archive_town_diff"] == 0
    assert rec["identity"] is True
    ok, _checks, gaps = reader.validate()
    assert ok is True
    assert gaps == []


# -- appeal loop ---------------------------------------------------


class _ZeroRng:
    """Deterministic draw below every appeal threshold."""

    def random(self):
        return 0.0


def test_appeal_withdraws_then_redecision_reappends_once():
    world = JusticeWorld(seed=SEED)
    town_court = Court(
        entity_id="court_test", town=TOWN_IRON, jurisdiction="town",
        name=f"Town Court — {TOWN_IRON} — Disputes", status="operating",
        charter_day=1, formed_day=1, staff=6.0, legitimacy=0.30)
    world.courts.append(town_court)
    state_court = Court(
        entity_id="court_state", town=TOWN_IRON, jurisdiction="state",
        name=f"State Court — {TOWN_IRON} — Disputes", status="operating",
        charter_day=1, formed_day=1, staff=6.0, legitimacy=0.90)
    world.courts.append(state_court)
    world.day = 10
    dispute = world._file_dispute(
        "contract", TOWN_IRON, "Plaintiff Co", "Defendant Co",
        "Metal", "Tools", 5000.0, "test contract", 0.5)
    # Claim 5000 needs a county court; none operates, so the case
    # waits for the 5-day fallback to the highest operating court
    # (the state court) and is heard on day 15.
    world.day = 15
    world._hear_cases()
    assert dispute.status == "decided"
    assert dispute.outcome == "settle"
    assert len(world.verdict_record) == 1
    entry = world.verdict_record.get(dispute.entity_id)
    assert entry.outcome == "settle" and entry.decided_day == 15
    # Appeal: the verdict leaves the record while appealed.
    world.rng = _ZeroRng()
    world._appeals()
    assert dispute.status == "appealed"
    assert dispute.outcome is None
    assert len(world.verdict_record) == 0
    # Re-hearing at the next jurisdiction up re-decides it once.
    world.day = 19
    world._hear_cases()
    assert dispute.status == "decided"
    assert dispute.outcome is not None
    assert len(world.verdict_record) == 1
    entry = world.verdict_record.get(dispute.entity_id)
    assert entry.decided_day == 19
    assert entry.outcome == dispute.outcome


# -- 150-day live run ----------------------------------------------


def test_record_matches_live_decided_field_for_field(f6_150):
    courts, _reader = f6_150
    record = courts.verdict_record
    assert len(record) == courts.decided_total
    assert len({e.entity_id for e in record.entries}) == len(record)
    live = {d.entity_id: d for d in courts.decided_cases()}
    for entry in record.entries:
        if entry.entity_id in live:
            dispute = live[entry.entity_id]
            assert entry.town == dispute.town
            assert entry.kind == dispute.kind
            assert entry.outcome == dispute.outcome
            assert entry.decided_day == dispute.decided_day
    # Every live decided dispute is in the record exactly once.
    assert {e.entity_id for e in record.entries} >= set(live)


def test_record_survives_archive_window(f6_150):
    courts, reader = f6_150
    record = courts.verdict_record
    assert courts._archived_disputes > 0
    past = record.archived_subset(
        FIXTURE_DAYS, ARCHIVE_WINDOW_DAYS)
    assert len(past) == courts._archived_disputes
    from collections import Counter

    assert dict(Counter(e.outcome for e in past)) == dict(
        courts._archived_by_outcome)
    assert dict(Counter(e.town for e in past)) == dict(
        courts._archived_by_town)
    assert dict(Counter(e.kind for e in past)) == dict(
        courts._archived_by_kind)


def test_reader_reconciles_every_day_and_steps(f6_150):
    courts, reader = f6_150
    assert len(reader.rows) == FIXTURE_DAYS
    totals = reader.totals()
    assert totals["verdicts_total"] == len(courts.verdict_record)
    assert totals["verdict_days_nonzero"] > 0
    assert totals["verdict_days_changed"] > 0
    assert totals["reconciliation"]["identity"] is True
    assert totals["reconciliation"]["total_diff"] == 0
    assert totals["reconciliation"]["outcome_diff"] == 0
    assert totals["reconciliation"]["town_diff"] == 0
    assert totals["reconciliation"]["archive_total_diff"] == 0
    assert totals["reconciliation"]["archive_outcome_diff"] == 0
    assert totals["reconciliation"]["archive_town_diff"] == 0
    ok, _checks, gaps = reader.validate()
    assert ok is True
    assert gaps == []
    # No town outside the live town set ever appears in the record.
    assert set(reader.totals()["by_town"]) <= set(TOWNS)


def test_record_is_deterministic_across_identical_runs():
    def _fingerprint(days):
        courts = JusticeWorld(seed=SEED)
        for _ in range(days):
            courts.step()
        return courts.verdict_record.fingerprint(), courts.decided_total

    first = _fingerprint(FIXTURE_DAYS)
    second = _fingerprint(FIXTURE_DAYS)
    assert first == second


def test_chain_courts_world_carries_a_record():
    wrapped = HouseholdCashWorld(base=F5World(seed=SEED))
    chain_courts = wrapped.base.fertility._find_obj("JusticeWorld")
    assert chain_courts is not None
    assert isinstance(chain_courts.verdict_record, VerdictRecord)
    for _ in range(5):
        wrapped.step()
    assert len(chain_courts.verdict_record) == chain_courts.decided_total

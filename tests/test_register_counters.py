"""Tests for optimisation Tier A item 2: MissingGaps register
stage/end-to-end counters counted during the existing rebuild.

The counters are reporting-only integers. Every assertion here
compares them against an independent full scan of the register,
which is the behaviour the old code computed on every call.
No numbers are invented: run numbers come from the worlds
actually stepped below."""
from world_sim.neutral_gen import (
    TOWN_GRAIN,
    TOWN_IRON,
)

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from world_sim.missing_gaps import MissingGapsWorld, RegisterCase


def _full_scan(w):
    counts = {}
    e2e = 0
    for c in w.register.values():
        counts[c.stage] = counts.get(c.stage, 0) + 1
        if c.end_to_end:
            e2e += 1
    return counts, e2e


def _assert_counters_match(w):
    counts, e2e = _full_scan(w)
    for stage in ("investigation", "court", "prison", "closed"):
        assert w.register_stage_count(stage) == counts.get(stage, 0), stage
    assert w.register_prison_count() == counts.get("prison", 0)
    assert w.register_end_to_end == e2e
    assert sum(counts.values()) == len(w.register)
    tot = w.totals()
    assert tot["register_cases"] == float(len(w.register))
    assert tot["register_investigation"] == float(counts.get("investigation", 0))
    assert tot["register_court"] == float(counts.get("court", 0))
    assert tot["register_closed"] == float(counts.get("closed", 0))
    assert tot["register_prison"] == float(counts.get("prison", 0))
    assert tot["register_end_to_end"] == float(e2e)


def test_counters_match_full_scan_every_day():
    """Stage-changing overwrites happen as cases progress
    investigation -> court -> prison -> closed, and archived
    entries are carried as frozen copies; the counters must
    track both, every day, not just at the end."""
    w = MissingGapsWorld(seed=20261024)
    for _ in range(75):
        w.step()
        _assert_counters_match(w)


def test_totals_identical_with_and_without_counter_path():
    w = MissingGapsWorld(seed=20261024)
    for _ in range(75):
        w.step()
    before = w.totals()
    # Force the independent full-scan path, then read totals again:
    # the counter path and the rebuild path must agree exactly.
    w._register_counts_rebuild()
    after = w.totals()
    for key in ("register_cases", "register_prison", "register_end_to_end",
                "register_investigation", "register_court", "register_closed"):
        assert after[key] == before[key], key
    _assert_counters_match(w)


def test_pre_counter_checkpoint_rebuild_and_resume():
    """A world unpickled from a pre-counter checkpoint has no
    _register_stage_counts attribute; the first counter read
    rebuilds it once, and stepping onward keeps it exact."""
    w = MissingGapsWorld(seed=20261024)
    for _ in range(30):
        w.step()
    del w._register_stage_counts
    # First read rebuilds from the full scan.
    _assert_counters_match(w)
    # Stepping onward maintains the rebuilt counters incrementally.
    for _ in range(10):
        w.step()
        _assert_counters_match(w)


def test_rebuild_after_manual_addition_and_removal():
    """The rebuild cross-check itself must handle entries being
    added and removed (the fallback path, not the step path:
    the step path only ever overwrites or carries entries)."""
    w = MissingGapsWorld(seed=20261024)
    for _ in range(15):
        w.step()
    w.register["synthetic-1"] = RegisterCase(
        case_id="synthetic-1", town=TOWN_IRON, origin="patrol",
        stage="prison", outcome="pending", filed_day=15)
    w.register["synthetic-2"] = RegisterCase(
        case_id="synthetic-2", town=TOWN_GRAIN, origin="courts_only",
        stage="closed", outcome="decided", filed_day=15, end_to_end=True)
    w._register_counts_rebuild()
    counts, e2e = _full_scan(w)
    assert w.register_stage_count("prison") == counts["prison"]
    assert w.register_stage_count("closed") == counts["closed"]
    assert w.register_end_to_end == e2e
    del w.register["synthetic-1"]
    del w.register["synthetic-2"]
    w._register_counts_rebuild()
    _assert_counters_match(w)


def test_counters_are_integers_only():
    w = MissingGapsWorld(seed=20261024)
    for _ in range(30):
        w.step()
    for stage in ("investigation", "court", "prison", "closed"):
        v = w.register_stage_count(stage)
        assert isinstance(v, int)
    assert isinstance(w.register_prison_count(), int)
    assert isinstance(w.register_end_to_end, int)

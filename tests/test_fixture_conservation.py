"""Targeted tests for the F3/F4 fixture conservation checker (SE
panel D20 harness design Q3, 4-2).

Serial only, no xdist: the builder reads the shared seed
directory and steps the named chain. Run with
PYTHONHASHSEED=0. No full-suite run belongs to this step.
The checker is check-only: it reads demo.fixture_cohorts,
asserts nothing, and returns rows plus a verdict.
"""

import csv

from world_sim import earth_world
from world_sim.earth_chain import build_earth_chain
from world_sim.fixture_conservation import (
    CHECK_SHARE_TOLERANCE,
    CHECK_TOTAL_TOLERANCE,
    check_fixture_conservation,
    write_fixture_conservation_csv,
)


def _step_and_check(demo, economy, day):
    economy.step()
    return check_fixture_conservation(demo, day)


def test_three_days_rows_within_tolerance():
    """3 days stepped; 32 rows a day, diffs within 1e-6, verdict True."""
    economy, _, _, _, demo = build_earth_chain()
    pinned = earth_world.pinned_populations()
    for day in (1, 2, 3):
        rows, verdict = _step_and_check(demo, economy, day)
        assert verdict is True
        assert len(rows) == 32
        assert {row.town for row in rows} == set(pinned)
        for row in rows:
            assert row.day == day
            tc = demo.fixture_cohorts[row.town]
            assert row.total == tc.total
            assert row.expected == (pinned[row.town]
                                    + tc.births_total - tc.deaths_total)
            assert abs(row.diff) <= CHECK_TOTAL_TOLERANCE
            assert abs(sum(row.shares.values()) - 1.0) <= CHECK_SHARE_TOLERANCE


def test_csv_writer_round_trips_exact_diff(tmp_path):
    """CSV holds header + 32 rows; parsed diffs equal the row diffs."""
    economy, _, _, _, demo = build_earth_chain()
    rows, verdict = _step_and_check(demo, economy, 1)
    assert verdict is True
    path = tmp_path / "FixtureConservation.csv"
    write_fixture_conservation_csv(path, rows)
    with open(path, newline="", encoding="utf-8") as handle:
        parsed = list(csv.reader(handle))
    assert parsed[0] == ["day", "town", "total", "expected", "diff"]
    assert len(parsed) == 33
    for line, row in zip(parsed[1:], rows):
        assert int(line[0]) == row.day
        assert line[1] == row.town
        assert float(line[2]) == row.total
        assert float(line[3]) == row.expected
        assert float(line[4]) == row.diff


def test_tampered_total_fails_verdict_with_exact_diff():
    """Perturbed total: verdict False, that row's diff is the tamper."""
    economy, _, _, _, demo = build_earth_chain()
    rows, verdict = _step_and_check(demo, economy, 1)
    assert verdict is True
    town = rows[0].town
    demo.fixture_cohorts[town].counts["children"] += 5.0
    rows, verdict = check_fixture_conservation(demo, 1)
    assert verdict is False
    tampered = [row for row in rows if row.town == town][0]
    assert abs(tampered.diff - 5.0) < 1e-9
    others = [row for row in rows if row.town != town]
    assert all(abs(row.diff) <= CHECK_TOTAL_TOLERANCE for row in others)


def test_empty_store_yields_no_rows_and_false_verdict():
    """An emptied fixture store never reads as conservation holding."""
    _, _, _, _, demo = build_earth_chain()
    demo.fixture_cohorts = {}
    rows, verdict = check_fixture_conservation(demo, 1)
    assert rows == []
    assert verdict is False

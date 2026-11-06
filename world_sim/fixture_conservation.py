"""Fixture-cohort conservation checker (F3/F4, SE panel D20 harness
design Q3, 4-2).

Check-only: reads demo.fixture_cohorts, asserts nothing, returns
rows plus a boolean verdict. The D20 harness calls
check_fixture_conservation() after each step, outside timed
time, and records the rows in FixtureConservation.csv (360 x 32
rows: day, town, total, expected, diff). Harness wiring (the
per-step call, the RunSummary verdict line) belongs to the later
D20 harness build, not this module.

Identity (exact, from code): a fixture cohort total moves only
through step_day (world_sim/demographics.py). Ageing reshuffles
cohorts and preserves the total; births add to children;
deaths subtract; no migration reconciliation ever touches
fixture cohorts (demographics.py step, fixture loop); war
deaths can never debit a fixture town (consume_pending_war_deaths
raises ValueError for an unknown place, and fixture towns are
unknown there). Births and deaths are observable outside the
step as the cumulative counters tc.births_total and
tc.deaths_total (accumulated in TownCohorts.step_day), so:

    expected = pinned + births_total - deaths_total

Pinned populations come from demo._fixture_pinned, recorded at
seeding; the frozen manifest (world_sim.earth_world
pinned_populations, lazy import) is the fallback, matching the
fallback in DemographicsWorld.validate().

Tolerances are the panel-decided check tolerances (Q3), not
model constants: 1e-6 on totals, 1e-9 on shares.

Shares: post-step cohort shares DRIFT from INITIAL_SHARES by
design (ageing moves people between cohorts, births land in
children, deaths hit cohorts unevenly), so the daily check must
NOT re-assert INITIAL_SHARES. That construction-time check is
assert_cohorts_seeded's job, and the panel forbids re-running
it daily. The daily 1e-9 share check is the partition
identity: the per-cohort shares of a town must sum to 1.0
within 1e-9 (when the town total is positive).
"""

import csv
import os
from dataclasses import dataclass, field
from typing import Any, Dict, List, Sequence, Tuple

# Panel-decided check tolerances (D20 harness design Q3).
CHECK_TOTAL_TOLERANCE = 1e-6
CHECK_SHARE_TOLERANCE = 1e-9


@dataclass(frozen=True)
class FixtureConservationRow:
    """One town on one post-step day: observed total vs expected."""

    day: int
    town: str
    total: float
    expected: float
    diff: float
    # Per-cohort shares (counts[c] / total) as observed; empty
    # when the town total is zero. Recorded for the share
    # partition check, not written to the CSV vault file.
    shares: Dict[str, float] = field(default_factory=dict)


def _pinned_populations(demo: Any) -> Dict[str, float]:
    """Pinned populations: the seeding record, else the manifest."""
    pinned = getattr(demo, "_fixture_pinned", None) or {}
    if pinned:
        return {str(name): float(value) for name, value in pinned.items()}
    from world_sim.earth_world import pinned_populations

    return {str(name): float(value)
            for name, value in pinned_populations().items()}


def check_fixture_conservation(
    demo: Any, day: int
) -> Tuple[List[FixtureConservationRow], bool]:
    """Check fixture conservation for one post-step day.

    Reads demo.fixture_cohorts only, never demo.cohorts.
    Returns (rows, verdict). Rows cover every town in the
    store, sorted by name for determinism. Verdict is True
    only when every row's |diff| is within 1e-6, every
    row's shares sum to 1.0 within 1e-9 (positive totals),
    and the row set covers every pinned town. An empty
    store yields no rows and verdict False: a missing store
    must never read as conservation holding.
    """
    cohorts = getattr(demo, "fixture_cohorts", {}) or {}
    pinned = _pinned_populations(demo)
    rows: List[FixtureConservationRow] = []
    verdict = True
    for name in sorted(cohorts):
        tc = cohorts[name]
        total = float(tc.total)
        expected = (float(pinned.get(name, 10000.0))
                    + float(tc.births_total) - float(tc.deaths_total))
        diff = total - expected
        if total > 0:
            shares = {c: float(v) / total
                      for c, v in dict(tc.counts).items()}
            if abs(sum(shares.values()) - 1.0) > CHECK_SHARE_TOLERANCE:
                verdict = False
        else:
            shares = {}
        if abs(diff) > CHECK_TOTAL_TOLERANCE:
            verdict = False
        rows.append(FixtureConservationRow(
            day=int(day), town=str(name), total=total,
            expected=expected, diff=diff, shares=shares))
    if not rows or {row.town for row in rows} != set(pinned):
        verdict = False
    return rows, verdict


_CSV_HEADER = ["day", "town", "total", "expected", "diff"]


def write_fixture_conservation_csv(path: Any,
                                   rows: Sequence[FixtureConservationRow]
                                   ) -> None:
    """Append rows to the FixtureConservation.csv vault file.

    The header is written once, when the file is new or
    empty; later calls append. Floats are written with
    repr() so the exact diff survives a read-back. The
    harness accumulates rows across days and calls this
    after each step (or once at the end); either way the
    file holds one header plus one row per town per day.
    """
    path = os.fspath(path)
    fresh = (not os.path.exists(path)) or os.path.getsize(path) == 0
    with open(path, "a", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        if fresh:
            writer.writerow(_CSV_HEADER)
        for row in rows:
            writer.writerow([row.day, row.town, repr(row.total),
                             repr(row.expected), repr(row.diff)])

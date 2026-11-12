"""Settlement population-identity record tests (gaps-log :14958).

Record-only unit tests on a synthetic settled/unsettled
settlement set. The demo is a fake: one backbone town, one
fixture town, one settlement, with the counters and the
backbone populations advanced by hand between the day-1 and
day-2 calls exactly as the live step would advance them
(outflow from the backbone town is the settlement's inflow;
births and deaths accrue only in the counters). Settlement
and town names here are generic test labels, the same pattern
as tests/test_pop_identity.py ("Test Settlement"); no world
names are written in this file.

Covered (brief section 2.1, as amended by the SE-panel ruling,
register 2273-2307): settlement rows, one per
demo.settlement_cohorts entry per day, orphans included; diff
is the identity-A diff (fixture-row definition), not the
lag-explicit identity B; conservation; share partition; the
daily migration-conservation aggregate; the retirement-delta
check; the tamper probe; the empty-store-on-a-formed-run rule.
"""

import csv
from types import SimpleNamespace

from world_sim.demographics import INITIAL_SHARES, TownCohorts
from world_sim.fixture_conservation import (
    CHECK_SHARE_TOLERANCE,
    CHECK_TOTAL_TOLERANCE,
    check_population_identity,
    write_population_identity_csv,
)

ORIGIN = "Origin Town"
FIXTURE = "Fixture Town"
SETTLEMENT = "Test Settlement"


def _cohorts(name, total, births=0.0, deaths=0.0):
    """TownCohorts at INITIAL_SHARES, counts summing to total."""
    tc = TownCohorts(name=name)
    for cohort, share in INITIAL_SHARES.items():
        tc.counts[cohort] = total * share
    residual = total - sum(tc.counts.values())
    tc.counts["children"] += residual
    tc.births_total = float(births)
    tc.deaths_total = float(deaths)
    return tc


def _rescale(tc, total):
    """Proportionally rescale cohorts to a new total (drift-free)."""
    old = tc.total
    factor = total / old
    for cohort in tc.counts:
        tc.counts[cohort] *= factor
    tc.counts["children"] += total - sum(tc.counts.values())


class _FakeDemo:
    """Minimal demo the record reads: backbone + fixture + settlement."""

    def __init__(self):
        self.fixture_tc = _cohorts(FIXTURE, 5000.0)
        self.backbone_tc = _cohorts(ORIGIN, 9700.0)
        self.settlement_tc = _cohorts(SETTLEMENT, 300.0)
        self.town = SimpleNamespace(population=9700.0)
        self.settlement = SimpleNamespace(
            name=SETTLEMENT, status="operating", population=300.0)
        self.exp = SimpleNamespace(
            _migration_base={ORIGIN: 10000.0},
            cw=SimpleNamespace(towns={ORIGIN: self.town}),
            settlements=[self.settlement],
        )
        self.exp._union_towns = lambda: [ORIGIN]
        self._remaining = {ORIGIN: 9700.0}
        self.exp.remaining_population = lambda town: self._remaining[town]
        self.fixture_cohorts = {FIXTURE: self.fixture_tc}
        self._fixture_pinned = {FIXTURE: 5000.0}
        self.cohorts = {ORIGIN: self.backbone_tc}
        self.settlement_cohorts = {SETTLEMENT: self.settlement_tc}
        self.settlement_retirements = []
        self.natural_change_by_town = (
            lambda town: (self.cohorts[town].births_total
                          - self.cohorts[town].deaths_total))

    def advance_day2_settled(self):
        """Day 2: settlement gains 10.0 migrants, net +1.5 natural."""
        _rescale(self.fixture_tc, 5000.3)
        self.fixture_tc.births_total = 0.4
        self.fixture_tc.deaths_total = 0.1
        self._remaining[ORIGIN] = 9690.0
        _rescale(self.backbone_tc, 9690.75)
        self.backbone_tc.births_total = 1.0
        self.backbone_tc.deaths_total = 0.25
        self.town.population = 9690.0
        self.settlement.population = 310.0
        _rescale(self.settlement_tc, 311.5)
        self.settlement_tc.births_total = 2.0
        self.settlement_tc.deaths_total = 0.5

    def advance_day2_retired(self):
        """Day 2: settlement merged, host regains its 300.0 people."""
        self._remaining[ORIGIN] = 10000.0
        _rescale(self.backbone_tc, 10000.0)
        self.town.population = 10000.0
        self.settlement.status = "merged"
        self.settlement.population = 0.0


def _settlement_rows(rows):
    return [r for r in rows if r.kind == "settlement"]


def test_settlement_rows_pass_on_synthetic_settled_set():
    """Two settled days: verdict True, 1 settlement row a day, exact fields."""
    demo = _FakeDemo()
    rows, verdict, prev = check_population_identity(demo, 1, None)
    assert verdict is True
    assert len(rows) == 3
    assert [r.kind for r in rows] == ["backbone", "fixture", "settlement"]
    assert prev["settlement_migration_aggregate"] == 0.0
    assert prev["settlement_retirements_checked"] == 0
    assert prev["settlement_verdict"] is True
    day1 = _settlement_rows(rows)[0]
    assert day1.town == SETTLEMENT
    assert day1.town_population == 300.0
    assert day1.remaining == 0.0
    assert day1.natural_change == 0.0
    assert day1.expected == 300.0
    assert day1.accounted_change == 300.0
    assert abs(day1.diff) <= CHECK_TOTAL_TOLERANCE

    demo.advance_day2_settled()
    rows, verdict, prev = check_population_identity(demo, 2, prev)
    assert verdict is True
    assert len(rows) == 3
    assert prev["settlement_migration_aggregate"] == 0.0
    assert prev["settlement_retirements_checked"] == 0
    assert prev["settlement_verdict"] is True
    day2 = _settlement_rows(rows)[0]
    assert day2.remaining == 300.0
    assert day2.natural_change == 1.5
    assert day2.town_population == 310.0
    assert day2.expected == 311.5
    assert day2.accounted_change == 11.5
    assert abs(day2.diff) <= CHECK_TOTAL_TOLERANCE
    assert abs(day2.cohort_sum - day2.expected) <= CHECK_TOTAL_TOLERANCE


def test_settlement_diff_is_identity_a_not_lag_explicit():
    """A 10.0 migration delta passes: diff is identity A, not lag-explicit B.

    The literal lag-explicit form (population minus prior
    population, natural change cancelling) would read 10.0 and
    fail every moving settlement; the ruled diff is the
    identity-A diff, which is 0.0 on a settled day.
    """
    demo = _FakeDemo()
    _, verdict, prev = check_population_identity(demo, 1, None)
    assert verdict is True
    demo.advance_day2_settled()
    rows, verdict, _prev = check_population_identity(demo, 2, prev)
    assert verdict is True
    row = _settlement_rows(rows)[0]
    literal_b = row.town_population - row.remaining
    assert abs(literal_b - 10.0) < 1e-9
    assert abs(row.diff) <= CHECK_TOTAL_TOLERANCE


def test_tampered_settlement_cohort_fails_with_exact_diff():
    """Perturbed settlement total: verdict False, that row's diff is the tamper."""
    demo = _FakeDemo()
    _, verdict, prev = check_population_identity(demo, 1, None)
    assert verdict is True
    demo.advance_day2_settled()
    demo.settlement_tc.counts["children"] += 1.0
    rows, verdict, prev = check_population_identity(demo, 2, prev)
    assert verdict is False
    assert prev["settlement_verdict"] is False
    tampered = _settlement_rows(rows)[0]
    assert abs(tampered.diff - 1.0) < 1e-9
    others = [r for r in rows if r.kind != "settlement"]
    assert all(abs(r.diff) <= CHECK_TOTAL_TOLERANCE for r in others)


def test_orphan_settlement_cohort_fails():
    """Retire-off mechanism at unit scale: cohorts kept, backbone at 0.0.

    The merged settlement's cohorts keep stepping (total 301.5)
    while its backbone population reads 0.0, so the identity-A
    diff is the orphaned total (300.0) and the record fails.
    The orphan row exists: orphans are in the row set.
    """
    demo = _FakeDemo()
    _, verdict, prev = check_population_identity(demo, 1, None)
    assert verdict is True
    demo.advance_day2_retired()
    _rescale(demo.settlement_tc, 301.5)
    demo.settlement_tc.births_total = 2.0
    demo.settlement_tc.deaths_total = 0.5
    rows, verdict, prev = check_population_identity(demo, 2, prev)
    assert verdict is False
    assert prev["settlement_verdict"] is False
    assert prev["settlement_migration_aggregate"] == 0.0
    orphan_rows = _settlement_rows(rows)
    assert len(orphan_rows) == 1
    assert orphan_rows[0].town_population == 0.0
    assert abs(orphan_rows[0].diff - 300.0) < 1e-9


def test_operating_settlement_without_cohorts_fails():
    """Empty settlement store on a run that formed settlements: verdict False."""
    demo = _FakeDemo()
    demo.settlement_cohorts = {}
    rows, verdict, prev = check_population_identity(demo, 1, None)
    assert verdict is False
    assert prev["settlement_verdict"] is False
    assert _settlement_rows(rows) == []


def _retirement_record(delta_applied):
    return {
        "day": 2,
        "settlement": SETTLEMENT,
        "closure_reason": "merged",
        "merged_into": ORIGIN,
        "closed_day": 2,
        "cohort_total_before": 300.0,
        "backbone_population_before": 300.0,
        "final_delta": -300.0,
        "delta_applied": delta_applied,
        "cohort_total_at_removal": 0.0,
        "births_total": 0.0,
        "deaths_total": 0.0,
    }


def test_retirement_delta_check_passes():
    """Retired settlement: arithmetic closes, day change equals the delta."""
    demo = _FakeDemo()
    _, verdict, prev = check_population_identity(demo, 1, None)
    assert verdict is True
    assert prev["settlement_retirements_checked"] == 0
    demo.advance_day2_retired()
    demo.settlement_cohorts = {}
    demo.settlement_retirements = [_retirement_record(-300.0)]
    rows, verdict, prev = check_population_identity(demo, 2, prev)
    assert verdict is True
    assert prev["settlement_retirements_checked"] == 1
    assert prev["settlement_verdict"] is True
    assert _settlement_rows(rows) == []


def test_retirement_delta_tamper_fails():
    """Retirement record with a wrong applied delta fails the record."""
    demo = _FakeDemo()
    _, verdict, prev = check_population_identity(demo, 1, None)
    assert verdict is True
    demo.advance_day2_retired()
    demo.settlement_cohorts = {}
    demo.settlement_retirements = [_retirement_record(-299.0)]
    _rows, verdict, prev = check_population_identity(demo, 2, prev)
    assert verdict is False
    assert prev["settlement_verdict"] is False
    assert prev["settlement_retirements_checked"] == 1


def test_settlement_identity_csv_round_trips(tmp_path):
    """CSV holds header + 3 rows; the settlement row parses back exact."""
    demo = _FakeDemo()
    rows, verdict, _prev = check_population_identity(demo, 1, None)
    assert verdict is True
    path = tmp_path / "PopulationIdentity.csv"
    write_population_identity_csv(path, rows)
    with open(path, newline="", encoding="utf-8") as handle:
        parsed = list(csv.reader(handle))
    assert parsed[0] == ["day", "kind", "town", "cohort_sum", "expected",
                         "town_population", "remaining", "natural_change",
                         "accounted_change", "diff"]
    assert len(parsed) == 4
    by_kind = {line[1]: line for line in parsed[1:]}
    row = _settlement_rows(rows)[0]
    line = by_kind["settlement"]
    assert int(line[0]) == row.day
    assert line[2] == row.town
    assert float(line[3]) == row.cohort_sum
    assert float(line[4]) == row.expected
    assert float(line[5]) == row.town_population
    assert float(line[6]) == row.remaining
    assert float(line[7]) == row.natural_change
    assert float(line[9]) == row.diff

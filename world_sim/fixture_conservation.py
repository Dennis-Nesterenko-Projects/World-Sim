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

F2 POPULATION IDENTITY (roadmap Step 0, SE panel ruling
2026-11-08, register 940-971): check_population_identity
extends check_fixture_conservation with the backbone join.
One PopulationIdentityRow per town per stepped day, for the
union of backbone towns (demo.cohorts) and fixture towns
(demo.fixture_cohorts). Field mapping to the ruling: town,
cohort_sum is the ruling's "fixture cohort sum" (the town's
cohort-store total: demo.cohorts for backbone towns,
demo.fixture_cohorts for fixture towns), expected, town_population
(live stepped Town.population), remaining, natural_change,
accounted_change, diff.

THE ONE-STEP LAG (measured, not assumed): refresh_town_populations
writes Town.population from the cohorts' day d-1 values, because
DemographicsWorld.step() refreshes BEFORE the cohorts step_day
(tribunal Q-PR-1). Post-step, the live cohort total therefore
exceeds Town.population by exactly the day's net natural change
n(d) = births(d) - deaths(d) (probe, Earth chain days 1-5:
0.056-0.113 per town per day, ~0.25/day across the three
backbone towns). A raw post-step equality between the cohort
sum and Town.population CANNOT hold within 1e-6, and the
ruling's settling check 1 as literally worded cannot pass.
The lane implements the lag-explicit form: identity B compares
Town.population against remaining + natural_change - n(d),
where n(d) is read from the independent birth/death counters
(the reader's prior-day state), never from the residual.
A resync of Town.population onto the cohort total then FAILS
identity B by exactly n(d) -- the check fails on any resync.
Threshold 1e-6 is fixed here before stepping (CHECK_TOTAL_TOLERANCE);
no term is computed from the residual (settling check 4).

Checks per row (verdict True only when every row passes):
- identity A (fixture towns): |total - (pinned + births -
  deaths)| <= 1e-6, shares partition within 1e-9 (inherited
  from check_fixture_conservation, single-sourced through it).
- identity A-live (backbone towns): |cohort_sum - expected|
  <= 1e-6, where expected = remaining + natural_change
  (the refresh-join expectation; the live cohort sum must
  equal it -- settling check 1, lag-explicit per town).
- identity B (backbone towns): |diff| <= 1e-6, where diff =
  town_population - (remaining + natural_change - n(d)).
- conservation (every town): |accounted_change - balance|
  <= 1e-6, where accounted_change = n(d) + remaining delta
  (inflows minus outflows for day d; fixture towns have no
  migration, so theirs is n(d) alone) and balance is the
  observed cohort-sum change since the prior day.
An empty fixture store yields verdict False (settling check 5,
inherited); an empty backbone store on a backbone world does
likewise. Day 1 baselines come from construction: counters
start at 0.0, cohorts seed at remaining(0) =
_expansion._migration_base, fixture totals seed at pinned.
A first call on any day other than day 1 cannot establish
its baseline and yields verdict False rather than a silent
pass. No term is ever a resync: the reader reads only.

TIER 1 SETTLEMENT ROWS (gaps-log :14958, SE-panel ruling
register 2273-2307): check_population_identity also emits
one row per entry in demo.settlement_cohorts per stepped
day, orphans included, kind "settlement". diff is the
identity-A diff, mirroring fixture rows: cohort_sum -
expected, where expected = settlement.population +
births_total - deaths_total. The lag-explicit identity B
applies to backbone rows only: settlements have no lagged
population copy (population_refresh.py:41-43), so no
lag-explicit check applies to settlement rows. remaining
is the prior-day settlement population, natural_change the
day's births minus deaths from the counters,
accounted_change natural_change plus the settlement
population delta, balance the observed cohort-sum change.
Two daily aggregate checks ride with the rows: migration
conservation (backbone remaining deltas plus settlement
population deltas sum to 0 within 1e-6) and the
retirement-delta check per record in
demo.settlement_retirements. The settlement verdict (rows
+ aggregates + retirements) is stashed in the returned
prev state as settlement_verdict, alongside
settlement_migration_aggregate and
settlement_retirements_checked; the overall verdict still
requires every backbone and fixture check too.

BIRTHS-REFILL FORMS (register 6193-6197). When the births
snapshot is armed, backbone stock R already carries natural
change through yesterday, so the identities re-derive instead
of widening: A-live expected = R + n(d); identity B diff =
Town.population - R, and a resync onto the cohorts still fails
it by exactly n(d); accounted = (R delta - n(d-1)) + n(d),
because today's stock delta contains yesterday's ingested
natural increment and today's flows, so prev state carries the
prior day_net (day 1: n(0) = 0). The migration aggregate strips
the same ingest term per place and must still come to zero,
while the migrant-ledger total is stated separately against
the retired natural that day, read from the records: closure
rows return live stock against a smaller ledger, so the ledger
gains exactly the closed settlement's natural change, and a
leak would read as a shortfall there. The retirement check
becomes cohort residual at removal 0 within 1e-6 and
actual_moved = live_at_call; the old delta_applied arithmetic
already failed on any closure day, which 360-day harnesses
never reached. Unarmed and off worlds keep every parent form
exact, fake demos included.
"""

import csv
import os
from dataclasses import dataclass, field
from typing import Any, Dict, List, Sequence, Tuple

from world_sim.world_state import town_population as read_town_population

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


# ---------------------------------------------------------------------
# F2 population identity (roadmap Step 0)
# ---------------------------------------------------------------------


@dataclass(frozen=True)
class PopulationIdentityRow:
    """One town on one post-step day: cohort sum vs Town.population.

    kind is "backbone" (demo.cohorts, has a Town object),
    "fixture" (demo.fixture_cohorts, no Town object by design),
    or "settlement" (demo.settlement_cohorts; an orphan entry
    keeps its row with town_population 0.0 when no settlement
    object carries the name).
    Backbone rows carry every field; fixture rows carry the
    cohort side only (town_population, remaining, and
    natural_change are None) and their diff is the identity-A
    diff. cohort_sum is the ruling's "fixture cohort sum".
    accounted_change is the day's inflows minus outflows
    (net natural change plus the remaining delta; fixture
    towns have no migration term). diff is the identity-B
    diff for backbone rows (lag-corrected, see module header).
    For fixture and settlement rows diff is the identity-A
    diff (cohort_sum - expected).
    """

    day: int
    town: str
    cohort_sum: float
    expected: float
    town_population: float | None
    remaining: float | None
    natural_change: float | None
    accounted_change: float | None
    diff: float
    kind: str = "backbone"


def _backbone_handles(demo: Any) -> Tuple[Any, Any, Dict[str, Any]] | None:
    """(expansion, construction world, live cohorts) or None.

    None when the demo carries no backbone world at all
    (no exp attribute): a fixture-only demo. An exp with an
    empty cohorts store is NOT None -- it is a missing
    backbone store, and the caller fails the verdict on it.
    """
    exp = getattr(demo, "exp", None)
    if exp is None:
        return None
    cohorts = getattr(demo, "cohorts", None) or {}
    cw = getattr(exp, "cw", None) or getattr(demo, "cw", None)
    return exp, cw, cohorts


def _effective_retired_names(demo: Any) -> set:
    """Names with a retirement record not cleared by re-formation.

    (:24009 reform-delete fix.) The retirement audit list stays
    append-only; a re-formation appends a clear record in
    demo.settlement_retirement_clears naming the retirement
    record it clears (settlement + retirement day). A name is
    prune-effective retired only while it holds an uncleared
    record: a cleared name re-enters the departed memory, and
    a second-life retire re-writes a fresh (uncleared) record
    and prunes again. Old pickles lack the clears attribute
    and default to empty, reproducing the pre-fix prune.
    """
    retirements = getattr(demo, "settlement_retirements", None) or []
    clears = getattr(demo, "settlement_retirement_clears", None) or []
    cleared = {
        (str(c.get("settlement")),
         int(c.get("cleared_retirement_day", -1)))
        for c in clears
    }
    return {
        str(rec["settlement"]) for rec in retirements
        if (str(rec["settlement"]), int(rec.get("day", -1))) not in cleared
    }


def check_population_identity(
    demo: Any, day: int, prev: Dict[str, Any] | None = None
) -> Tuple[List[PopulationIdentityRow], bool, Dict[str, Any]]:
    """Check the F2 population identity for one post-step day.

    Identity A comes single-sourced from
    check_fixture_conservation (fixture rows reuse its rows
    and verdict). Identity B and the conservation check cover
    the backbone towns (see module header for the lag).

    prev is the prior call's returned state, or None on the
    first call. A first call is only valid on day 1 (fresh
    world: counters at 0.0, cohorts seeded at remaining(0),
    fixture totals seeded at pinned); a first call on any
    later day yields verdict False. Returns (rows, verdict,
    new_prev). Rows cover the union of backbone, fixture,
    and settlement rows, sorted by (kind, town) for
    determinism: backbone rows first, then fixture, then
    settlement rows. Verdict is True only when every row
    passes its checks, the fixture town set equals the pinned
    set, and no store is missing. new_prev also carries the
    settlement verdict and the day's migration aggregate and
    retirement count (settlement_verdict,
    settlement_migration_aggregate,
    settlement_retirements_checked), plus the A14 departed-names
    memory (settlement_departed_names: names that held a cohorts
    entry in a prior call, or were recorded at formation in
    demo.settlement_formations, not yet retired). The reader reads only;
    it never writes demo state and never resyncs.
    """
    fixture_rows, fixture_verdict = check_fixture_conservation(demo, day)
    pinned = _pinned_populations(demo)
    rows: List[PopulationIdentityRow] = []
    verdict = bool(fixture_verdict)
    first_call = prev is None
    if first_call and int(day) != 1:
        verdict = False
    prev_fixture = (prev or {}).get("fixture", {})
    prev_backbone = (prev or {}).get("backbone", {})
    _prev_day_net = (prev or {}).get("births_day_net", {}) or {}
    _new_day_net: Dict[str, Dict[str, float]] = {
        "backbone": {}, "settlement": {}}
    _handles0 = _backbone_handles(demo)
    _bsnap = None
    if _handles0 is not None and hasattr(
            _handles0[0], "_births_live_snapshot"):
        _bsnap = _handles0[0]._births_live_snapshot()
    _births = _bsnap is not None
    _bnat = (_bsnap.get("natural") or {}) if _births else {}
    new_fixture: Dict[str, Tuple[float, float, float]] = {}
    new_backbone: Dict[str, Tuple[float, float, float, float]] = {}

    # Fixture rows: identity A (diff from the fixture check)
    # plus the conservation check (balance = total change).
    fixture_cohorts = getattr(demo, "fixture_cohorts", {}) or {}
    for f_row in fixture_rows:
        tc = fixture_cohorts[f_row.town]
        births = float(tc.births_total)
        deaths = float(tc.deaths_total)
        if first_call:
            day_net = births - deaths
            prev_total = float(pinned.get(f_row.town, 0.0))
        else:
            old_births, old_deaths, old_total = prev_fixture.get(
                f_row.town, (0.0, 0.0, float(pinned.get(f_row.town, 0.0))))
            day_net = (births - old_births) - (deaths - old_deaths)
            prev_total = old_total
        accounted = day_net
        balance = float(tc.total) - prev_total
        if abs(accounted - balance) > CHECK_TOTAL_TOLERANCE:
            verdict = False
        new_fixture[f_row.town] = (births, deaths, float(tc.total))
        rows.append(PopulationIdentityRow(
            day=int(day), town=f_row.town, cohort_sum=float(tc.total),
            expected=f_row.expected, town_population=None,
            remaining=None, natural_change=None,
            accounted_change=accounted, diff=f_row.diff,
            kind="fixture"))

    # Backbone rows: identity A-live, identity B (lag-corrected),
    # conservation. The lag term n(d) comes from the counters.
    handles = _backbone_handles(demo)
    if handles is not None:
        exp, cw, cohorts = handles
        if not cohorts:
            verdict = False
        base_map = getattr(exp, "_migration_base", None) or {}
        for town in sorted(cohorts):
            tc = cohorts[town]
            cohort_sum = float(tc.total)
            births = float(tc.births_total)
            deaths = float(tc.deaths_total)
            remaining = float(exp.remaining_population(town))
            natural_now = float(demo.natural_change_by_town(town))
            town_population = read_town_population(cw.towns[town])
            if first_call:
                day_net = births - deaths
                prev_remaining = float(base_map.get(town, remaining))
                prev_cohort = float(base_map.get(town, cohort_sum))
            else:
                old = prev_backbone.get(town)
                if old is None:
                    verdict = False
                    continue
                old_births, old_deaths, old_rem, old_cohort = old
                day_net = (births - old_births) - (deaths - old_deaths)
                prev_remaining = old_rem
                prev_cohort = old_cohort
            if _births and town in _bnat:
                expected = remaining + day_net
                diff = town_population - remaining
                _n_prev = float((_prev_day_net.get("backbone") or {})
                                .get(town, 0.0))
                accounted = (remaining - prev_remaining - _n_prev) + day_net
            else:
                expected = remaining + natural_now
                diff = town_population - (remaining + natural_now - day_net)
                accounted = day_net + (remaining - prev_remaining)
            _new_day_net["backbone"][town] = day_net
            balance = cohort_sum - prev_cohort
            if abs(cohort_sum - expected) > CHECK_TOTAL_TOLERANCE:
                verdict = False
            if abs(diff) > CHECK_TOTAL_TOLERANCE:
                verdict = False
            if abs(accounted - balance) > CHECK_TOTAL_TOLERANCE:
                verdict = False
            if cohort_sum > 0:
                shares = {c: float(v) / cohort_sum
                          for c, v in dict(tc.counts).items()}
                if abs(sum(shares.values()) - 1.0) > CHECK_SHARE_TOLERANCE:
                    verdict = False
            new_backbone[town] = (births, deaths, remaining, cohort_sum)
            rows.append(PopulationIdentityRow(
                day=int(day), town=str(town), cohort_sum=cohort_sum,
                expected=expected, town_population=town_population,
                remaining=remaining, natural_change=natural_now,
                accounted_change=accounted, diff=diff, kind="backbone"))
    # Settlement rows (Tier 1, gaps-log :14958): one row per
    # entry in demo.settlement_cohorts per stepped day, orphans
    # included. An orphan is a cohorts entry whose settlement
    # object is gone or sits at population 0.0; it still gets a
    # row (town_population 0.0), which is what catches the
    # --retire-off orphan cohorts. diff is the identity-A diff,
    # mirroring fixture rows. The lag-explicit identity B
    # applies to backbone rows only.
    settlement_cohorts = getattr(demo, "settlement_cohorts", {}) or {}
    settlements_by_name: Dict[str, Any] = {}
    if handles is not None:
        for sett in getattr(exp, "settlements", None) or []:
            settlements_by_name[str(getattr(sett, "name", ""))] = sett
    prev_settlement = (prev or {}).get("settlement", {})
    new_settlement: Dict[str, Tuple[float, float, float, float]] = {}
    settlement_verdict = True
    # A run that formed settlements but holds no record for an
    # operating settlement fails, never passes.
    for sett in settlements_by_name.values():
        if (getattr(sett, "status", "") == "operating"
                and str(getattr(sett, "name", "")) not in settlement_cohorts):
            settlement_verdict = False
            verdict = False
    for name in sorted(settlement_cohorts):
        tc = settlement_cohorts[name]
        cohort_sum = float(tc.total)
        births = float(tc.births_total)
        deaths = float(tc.deaths_total)
        settlement = settlements_by_name.get(name)
        if settlement is not None:
            town_population = float(getattr(settlement, "population", 0.0))
        else:
            town_population = 0.0
        if first_call:
            day_net = births - deaths
            prev_pop = 0.0
            prev_cohort = 0.0
        else:
            old = prev_settlement.get(name)
            if old is None:
                # Newly formed since the prior call: prior
                # population and prior cohort total are both 0.0
                # (cohorts are created in step with the
                # formation delta); the counters hold only this
                # day's births and deaths.
                day_net = births - deaths
                prev_pop = 0.0
                prev_cohort = 0.0
            else:
                old_births, old_deaths, old_pop, old_cohort = old
                day_net = (births - old_births) - (deaths - old_deaths)
                prev_pop = old_pop
                prev_cohort = old_cohort
        _sid = getattr(settlement, "settlement_id", None)
        if _births and _sid in _bnat:
            expected = town_population + day_net
            _n_prev = float((_prev_day_net.get("settlement") or {})
                            .get(name, 0.0))
            accounted = (town_population - prev_pop - _n_prev) + day_net
        else:
            expected = town_population + births - deaths
            accounted = day_net + (town_population - prev_pop)
        diff = cohort_sum - expected
        _new_day_net["settlement"][name] = day_net
        balance = cohort_sum - prev_cohort
        if abs(cohort_sum - expected) > CHECK_TOTAL_TOLERANCE:
            settlement_verdict = False
            verdict = False
        if abs(diff) > CHECK_TOTAL_TOLERANCE:
            settlement_verdict = False
            verdict = False
        if abs(accounted - balance) > CHECK_TOTAL_TOLERANCE:
            settlement_verdict = False
            verdict = False
        if cohort_sum > 0:
            shares = {c: float(v) / cohort_sum
                      for c, v in dict(tc.counts).items()}
            if abs(sum(shares.values()) - 1.0) > CHECK_SHARE_TOLERANCE:
                settlement_verdict = False
                verdict = False
        new_settlement[name] = (births, deaths, town_population, cohort_sum)
        rows.append(PopulationIdentityRow(
            day=int(day), town=str(name), cohort_sum=cohort_sum,
            expected=expected, town_population=town_population,
            remaining=prev_pop, natural_change=day_net,
            accounted_change=accounted, diff=diff, kind="settlement"))

    # Migration conservation (daily aggregate): the sum of
    # backbone remaining deltas plus the sum of settlement
    # population deltas equals 0 within 1e-6 -- what leaves
    # backbone towns enters settlements. The deltas are the
    # backbone population changes themselves (net of
    # births/deaths by construction: births and deaths live in
    # the cohorts, never in remaining/population), read from
    # live state, never from a residual. A settlement absent
    # from the live list counts at population 0.0, so a removed
    # settlement's final delta is still counted.
    migration_aggregate = 0.0
    if handles is not None:
        base_map = getattr(exp, "_migration_base", None) or {}
        for town in sorted(cohorts):
            remaining_now = float(exp.remaining_population(town))
            if first_call:
                remaining_prev = float(base_map.get(town, remaining_now))
            elif town in prev_backbone:
                remaining_prev = prev_backbone[town][2]
            else:
                remaining_prev = float(base_map.get(town, remaining_now))
            migration_aggregate += remaining_now - remaining_prev
            if _births:
                migration_aggregate -= float(
                    (_prev_day_net.get("backbone") or {}).get(town, 0.0))
        for name in sorted(set(settlements_by_name)
                           | set(prev_settlement)
                           | set(settlement_cohorts)):
            settlement = settlements_by_name.get(name)
            if settlement is not None:
                pop_now = float(getattr(settlement, "population", 0.0))
            else:
                pop_now = 0.0
            if name in prev_settlement:
                pop_prev = prev_settlement[name][2]
            else:
                pop_prev = 0.0
            migration_aggregate += pop_now - pop_prev
            if _births:
                migration_aggregate -= float(
                    (_prev_day_net.get("settlement") or {}).get(name, 0.0))
    if abs(migration_aggregate) > CHECK_TOTAL_TOLERANCE:
        settlement_verdict = False
        verdict = False
    # Migrant-ledger aggregate against retired natural (births
    # only). Flows are zero-sum in the ledger except closure,
    # whose rows return live stock while the ledger removed is
    # smaller by the settlement's natural change; merge moves
    # ledger to host whole. Expected comes from the records,
    # never from the residual.
    _ledger_total = None
    _retired_natural_day = 0.0
    if _births and handles is not None:
        _mbo = getattr(exp, "migrants_by_origin", {}) or {}
        _ledger_total = (
            sum(float(exp._town_population(t)) - float(_mbo.get(t, 0.0))
                for t in sorted(cohorts))
            + sum(sum(float(v) for v in
                      (getattr(st, "migrants_by_origin", {}) or {}).values())
                  for st in getattr(exp, "settlements", None) or []))
        _retired_natural_day = sum(
            float(rec.get("natural", 0.0))
            for rec in (getattr(demo, "settlement_retirements", None) or [])
            if int(rec.get("day", -1)) == int(day)
            and rec.get("kind") == "close")
        if first_call:
            _ledger_prev = sum(
                float((getattr(exp, "_migration_base", None) or {})
                      .get(t, exp._town_population(t)))
                for t in sorted(cohorts))
        else:
            _ledger_prev = (prev or {}).get("births_migrant_ledger_total")
        if _ledger_prev is not None and abs(
                (_ledger_total - float(_ledger_prev))
                - _retired_natural_day) > CHECK_TOTAL_TOLERANCE:
            settlement_verdict = False
            verdict = False

    # Retirement-delta check (per record in
    # demo.settlement_retirements): the recorded arithmetic
    # must close at 1e-6, the retirement day's cohort change
    # must equal delta_applied at 1e-6, and a retired
    # settlement's cohorts must be absent from live accounting.
    retirements = getattr(demo, "settlement_retirements", None) or []
    retirements_checked = 0
    for rec in retirements:
        retirements_checked += 1
        if _births and "live_at_call" in rec:
            # The leak check, plain: nothing left in the cohorts,
            # and the rows moved everyone who was there.
            if abs(float(rec["cohort_total_at_removal"])
                   ) > CHECK_TOTAL_TOLERANCE:
                settlement_verdict = False
                verdict = False
            if abs(float(rec.get("actual_moved", 0.0))
                   - float(rec["live_at_call"])) > CHECK_TOTAL_TOLERANCE:
                settlement_verdict = False
                verdict = False
        else:
            if abs(float(rec["cohort_total_before"])
                   + float(rec["delta_applied"])
                   - float(rec["cohort_total_at_removal"])
                   ) > CHECK_TOTAL_TOLERANCE:
                settlement_verdict = False
                verdict = False
            if int(rec.get("day", -1)) == int(day):
                old = prev_settlement.get(rec["settlement"])
                if old is not None:
                    if abs((float(rec["cohort_total_at_removal"]) - old[3])
                           - float(rec["delta_applied"])
                           ) > CHECK_TOTAL_TOLERANCE:
                        settlement_verdict = False
                        verdict = False
        if rec["settlement"] in settlement_cohorts and not (
                _births
                and rec["settlement"] not in _effective_retired_names(demo)):
            settlement_verdict = False
            verdict = False

    # Departed-settlement check (Tier 1, gaps-log :14958 fix;
    # A14 memory, gaps-log :23593): a settlement that left
    # operating must have either a live cohorts entry or a
    # retirement record for that settlement. Departed means
    # present in the prior call's settlement state, or in the
    # settlements list with status != operating. A deleted
    # cohorts entry with no retirement record passes every
    # other check silently, so this check fails
    # settlement_verdict (and verdict) for it. No day-match
    # requirement: any retirement record for that settlement
    # satisfies the check. The A14 memory carries departed
    # names across calls in a separate key (never folded into
    # the settlement prev dict: the migration loop reads
    # prev_settlement[name][2], so a stale carried pop would
    # debit the migration aggregate daily). Seeded from prev
    # settlement state (names that held a cohorts entry) AND
    # from the formation trace (demo.settlement_formations,
    # names recorded at formation in DemographicsWorld.step —
    # gaps-log :23849 first-appearance fix), unioned daily,
    # pruned when an uncleared retirement record appears
    # (:24009 reform-delete fix: a re-formation clears the
    # record it supersedes, see _effective_retired_names).
    # The formation leg closes the same-day form-and-delete
    # window: a name formed and deleted before its first record
    # call is in the trace although no prior call ever saw it.
    retired_names = _effective_retired_names(demo)
    departed_prev = set((prev or {}).get("settlement_departed_names", []))
    formations = set(getattr(demo, "settlement_formations", None) or [])
    departed_new = (departed_prev | set(prev_settlement) | formations) - retired_names
    departed_names = departed_new | {
        name for name, sett in settlements_by_name.items()
        if getattr(sett, "status", "") != "operating"
    }
    for name in sorted(departed_names):
        if name not in settlement_cohorts and name not in retired_names:
            settlement_verdict = False
            verdict = False

    if not rows:
        verdict = False
    rows.sort(key=lambda r: (r.kind, r.town))
    new_prev = {"fixture": new_fixture, "backbone": new_backbone,
                "settlement": new_settlement,
                "settlement_departed_names": sorted(departed_new),
                "settlement_migration_aggregate": migration_aggregate,
                "settlement_retirements_checked": retirements_checked,
                "settlement_verdict": settlement_verdict}
    if _births:
        new_prev["births_day_net"] = _new_day_net
        new_prev["births_migrant_ledger_total"] = _ledger_total
        new_prev["births_retired_natural_day"] = _retired_natural_day
    return rows, verdict, new_prev


def reconstruct_identity_prev(demo: Any, exp: Any,
                              identity_csv_path: Any,
                              day: int) -> Dict[str, Any]:
    """Rebuild the identity prev state for a resume at `day`.

    Returns the exact prev dict the day-`day` call of
    check_population_identity should receive: the day-(`day`-1)
    new_prev, rebuilt from persisted state, not from memory.

    Fixture, backbone, and settlement tuples come from live
    demo state at the resume point (the state after day
    `day`-1 stepped, before day `day` steps): fixture cohort
    counters, backbone cohort counters plus
    exp.remaining_population, settlement cohort counters plus
    settlement populations. The departed-names list comes
    from the vault (the union of settlement-row towns over
    days 1..`day`-2 in PopulationIdentity.csv) UNION the
    formation trace (demo.settlement_formations, persisted
    demo state — a name formed on day `day`-1 is in the
    day-(`day`-1) call's departed list via the trace, and the
    trace at the resume point holds exactly the formations
    through day-1), minus names with an uncleared retirement
    record in demo.settlement_retirements (persisted in demo
    state; a re-formation clears the record it supersedes via
    demo.settlement_retirement_clears — :24009 reform-delete
    fix, see _effective_retired_names).
    That is exactly the carried list the record would hold:
    seeded from names that held a cohorts entry in a prior
    call plus names recorded at formation, unioned daily,
    pruned on an uncleared retirement record. Days 1..`day`-2, not
    1..`day`-1: a name that first held cohorts on day
    `day`-1 enters the memory only via the day-`day` call's
    own union with prev settlement state — or via the trace,
    which the re-seed reads from live demo state. The caller proves
    the reconstruction by comparing it against the saved
    in-memory prev: equal on every key, no more, no fewer
    names. Pure reader: it writes no demo state.
    """
    handles = _backbone_handles(demo)
    if handles is not None:
        _exp, _cw, cohorts = handles
        new_backbone = {
            town: (float(tc.births_total), float(tc.deaths_total),
                   float(exp.remaining_population(town)),
                   float(tc.total))
            for town, tc in sorted(cohorts.items())
        }
    else:
        new_backbone = {}
    fixture_cohorts = getattr(demo, "fixture_cohorts", {}) or {}
    new_fixture = {
        town: (float(tc.births_total), float(tc.deaths_total),
               float(tc.total))
        for town, tc in sorted(fixture_cohorts.items())
    }
    settlement_cohorts = getattr(demo, "settlement_cohorts", {}) or {}
    settlements_by_name = {}
    for sett in getattr(exp, "settlements", None) or []:
        settlements_by_name[str(getattr(sett, "name", ""))] = sett
    new_settlement = {}
    for name in sorted(settlement_cohorts):
        tc = settlement_cohorts[name]
        settlement = settlements_by_name.get(name)
        if settlement is not None:
            town_population = float(getattr(settlement, "population", 0.0))
        else:
            town_population = 0.0
        new_settlement[name] = (
            float(tc.births_total), float(tc.deaths_total),
            town_population, float(tc.total))
    retired_names = _effective_retired_names(demo)
    departed = set()
    with open(identity_csv_path, newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            if row.get("kind") != "settlement":
                continue
            if int(row["day"]) >= int(day) - 1:
                continue
            departed.add(str(row["town"]))
    # First-appearance leg (:23849): union the formation trace
    # (persisted demo state). The trace at the resume point
    # holds exactly the formations through day-1, which is
    # what the day-(day-1) call seeded from; a vault-only
    # re-seed would miss a name formed on day-1. getattr:
    # demos resumed from pre-lane pickles predate the trace.
    departed |= set(getattr(demo, "settlement_formations", None) or [])
    departed -= retired_names
    out = {"fixture": new_fixture, "backbone": new_backbone,
           "settlement": new_settlement,
           "settlement_departed_names": sorted(departed)}
    _bsnap = (exp._births_live_snapshot()
              if hasattr(exp, "_births_live_snapshot") else None)
    if _bsnap is not None:
        # Prior day_net re-derives from the counters minus the
        # snapshot, which froze natural through the day before.
        _nat = _bsnap.get("natural") or {}
        _cohorts = getattr(demo, "cohorts", {}) or {}
        out["births_day_net"] = {
            "backbone": {
                t: float((tc.births_total - tc.deaths_total)
                         - float(_nat.get(t, 0.0)))
                for t, tc in sorted(_cohorts.items())},
            "settlement": {
                name: float((tc.births_total - tc.deaths_total)
                            - float(_nat.get(
                                getattr(settlements_by_name.get(name),
                                        "settlement_id", None), 0.0)))
                for name, tc in sorted(settlement_cohorts.items())},
        }
        _mbo = getattr(exp, "migrants_by_origin", {}) or {}
        out["births_migrant_ledger_total"] = (
            sum(float(exp._town_population(t)) - float(_mbo.get(t, 0.0))
                for t in sorted(_cohorts))
            + sum(sum(float(v) for v in
                      (getattr(st, "migrants_by_origin", {}) or {}).values())
                  for st in getattr(exp, "settlements", None) or []))
    return out


_IDENTITY_CSV_HEADER = [
    "day", "kind", "town", "cohort_sum", "expected", "town_population",
    "remaining", "natural_change", "accounted_change", "diff",
]


def _identity_field(row: PopulationIdentityRow, name: str) -> str:
    value = getattr(row, name)
    return "" if value is None else repr(float(value))


def write_population_identity_csv(path: Any,
                                  rows: List[PopulationIdentityRow]
                                  ) -> None:
    """Append PopulationIdentity rows to the vault CSV file.

    Same append/header-once contract as
    write_fixture_conservation_csv. Floats are written with
    repr() so the exact diff survives a read-back; None
    fields (fixture rows carry no Town.population, remaining,
    or natural_change) are written empty.
    """
    path = os.fspath(path)
    fresh = (not os.path.exists(path)) or os.path.getsize(path) == 0
    with open(path, "a", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        if fresh:
            writer.writerow(_IDENTITY_CSV_HEADER)
        for row in rows:
            writer.writerow([
                row.day, row.kind, row.town,
                _identity_field(row, "cohort_sum"),
                _identity_field(row, "expected"),
                _identity_field(row, "town_population"),
                _identity_field(row, "remaining"),
                _identity_field(row, "natural_change"),
                _identity_field(row, "accounted_change"),
                _identity_field(row, "diff"),
            ])


# ---------------------------------------------------------------------
# C1 Class B vault conservation (register 4772-4778)
# ---------------------------------------------------------------------

VAULT_CONSERVATION_HEADER = ["leg", "town", "total", "expected", "diff"]

# The legs' own live-code tolerances (people): demographics.py
# cohort leg, expansion.py population legs, towns_capital.py
# expansion-ledger leg all gap at abs(diff) > 1.0.
VAULT_CONSERVATION_TOLERANCES = {
    "cohort": 1.0,
    "expansion": 1.0,
    "expansion_ledger": 1.0,
}


def summarise_vault_conservation(rows, statuses=None):
    """Per-leg summary of Class B Conservation.csv rows.

    rows: sequence of (leg, town, total, expected, diff).
    statuses: optional dict leg -> "MEASURED" |
    "NOT_MEASURABLE_BY_CONSTRUCTION", as reported by the emitter
    (register 4834-4841 (a2)). When omitted, a leg with rows is
    MEASURED and a leg without rows is NOT_MEASURED (the CSV
    alone cannot tell absent-by-construction from
    absent-by-omission). Returns one entry per ruled leg ({rows,
    max_abs_diff, tolerance, verdict, status}) plus "verdict"
    overall: True only when at least one leg is MEASURED and
    every MEASURED leg's max|diff| is within tolerance
    (any-row-fail aggregation, register 4776). A
    NOT_MEASURABLE_BY_CONSTRUCTION leg neither passes nor fails
    the verdict; a leg with no rows and no status is NOT_MEASURED
    and fails it.
    """
    summary = {}
    for leg, tolerance in VAULT_CONSERVATION_TOLERANCES.items():
        leg_rows = [r for r in rows if r[0] == leg]
        if statuses is not None:
            status = statuses.get(leg, "NOT_MEASURED")
        else:
            status = "MEASURED" if leg_rows else "NOT_MEASURED"
        if leg_rows:
            max_abs = max(abs(float(r[4])) for r in leg_rows)
            summary[leg] = {
                "rows": len(leg_rows),
                "max_abs_diff": max_abs,
                "tolerance": tolerance,
                "verdict": bool(max_abs <= tolerance),
                "status": status,
            }
        else:
            summary[leg] = {
                "rows": 0,
                "max_abs_diff": None,
                "tolerance": tolerance,
                "verdict": False,
                "status": status,
            }
    measured = [leg for leg in VAULT_CONSERVATION_TOLERANCES
                if summary[leg]["status"] == "MEASURED"]
    summary["verdict"] = bool(
        measured and all(summary[leg]["verdict"] for leg in measured))
    return summary


def read_vault_conservation(path):
    """Read a Conservation.csv back into (rows, summary)."""
    rows = []
    with open(path, newline="", encoding="utf-8") as handle:
        reader = csv.reader(handle)
        header = next(reader, None)
        if header != VAULT_CONSERVATION_HEADER:
            return [], summarise_vault_conservation([])
        for line in reader:
            if not line:
                continue
            rows.append((line[0], line[1], float(line[2]),
                         float(line[3]), float(line[4])))
    return rows, summarise_vault_conservation(rows)


def write_vault_conservation_csv(path, rows):
    """Write Conservation.csv (overwrite; one run per vault dir).

    Schema leg,town,total,expected,diff; floats via repr() so
    the exact diff survives a read-back.
    """
    path = os.fspath(path)
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(VAULT_CONSERVATION_HEADER)
        for leg, town, total, expected, diff in rows:
            writer.writerow([leg, town, repr(float(total)),
                             repr(float(expected)), repr(float(diff))])

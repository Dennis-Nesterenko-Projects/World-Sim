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
    check_population_identity,
    write_fixture_conservation_csv,
    write_population_identity_csv,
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


# ---------------------------------------------------------------------
# F2 population identity (roadmap Step 0, SE panel ruling 2026-11-08)
# ---------------------------------------------------------------------


def _step_and_check_identity(economy, demo, day, prev):
    economy.step()
    return check_population_identity(demo, day, prev)


def test_population_identity_three_days_all_pass():
    """3 days stepped; 35 rows a day (3 backbone + 32 fixture), verdict True.

    Backbone rows: cohort sum equals remaining + natural change,
    lag-corrected Town.population diff within 1e-6, conservation
    (accounted change vs observed cohort-sum change) within 1e-6.
    Natural-change term nonzero from day 1 (settling check 3).
    """
    economy, _, _, _, demo = build_earth_chain()
    pinned = earth_world.pinned_populations()
    prev = None
    prior_cohort = {}
    for day in (1, 2, 3):
        rows, verdict, prev = _step_and_check_identity(economy, demo, day, prev)
        assert verdict is True
        assert len(rows) == 35
        backbone = [r for r in rows if r.kind == "backbone"]
        fixture = [r for r in rows if r.kind == "fixture"]
        assert len(backbone) == 3
        assert len(fixture) == 32
        assert {r.town for r in fixture} == set(pinned)
        for row in backbone:
            assert abs(row.cohort_sum - row.expected) <= CHECK_TOTAL_TOLERANCE
            assert abs(row.diff) <= CHECK_TOTAL_TOLERANCE
            assert row.town_population == demo.exp.cw.towns[row.town].population
            assert row.natural_change is not None and row.natural_change != 0.0
            balance = row.cohort_sum - prior_cohort.get(row.town, row.cohort_sum)
            if day > 1:
                assert abs(row.accounted_change - balance) <= CHECK_TOTAL_TOLERANCE
            prior_cohort[row.town] = row.cohort_sum
        for row in fixture:
            assert row.town_population is None
            assert row.remaining is None
            assert row.natural_change is None
            assert abs(row.diff) <= CHECK_TOTAL_TOLERANCE


def test_population_identity_csv_round_trips(tmp_path):
    """CSV holds header + 35 rows; diffs parse back exact; None fields empty."""
    economy, _, _, _, demo = build_earth_chain()
    rows, verdict, _prev = _step_and_check_identity(economy, demo, 1, None)
    assert verdict is True
    path = tmp_path / "PopulationIdentity.csv"
    write_population_identity_csv(path, rows)
    with open(path, newline="", encoding="utf-8") as handle:
        parsed = list(csv.reader(handle))
    assert parsed[0] == ["day", "kind", "town", "cohort_sum", "expected",
                         "town_population", "remaining", "natural_change",
                         "accounted_change", "diff"]
    assert len(parsed) == 36
    by_town = {row.town: row for row in rows}
    for line in parsed[1:]:
        row = by_town[line[2]]
        assert int(line[0]) == row.day
        assert line[1] == row.kind
        assert float(line[3]) == row.cohort_sum
        assert float(line[4]) == row.expected
        assert float(line[9]) == row.diff
        if row.kind == "fixture":
            assert line[5] == "" and line[6] == "" and line[7] == ""
        else:
            assert float(line[5]) == row.town_population
            assert float(line[6]) == row.remaining
            assert float(line[7]) == row.natural_change


def test_tampered_town_population_fails_with_exact_diff():
    """Perturbed Town.population: verdict False, that row's diff is the tamper."""
    economy, _, _, _, demo = build_earth_chain()
    _, _, prev = _step_and_check_identity(economy, demo, 1, None)
    economy.step()
    town = sorted(demo.cohorts)[0]
    demo.exp.cw.towns[town].population += 5.0
    rows, verdict, _prev = check_population_identity(demo, 2, prev)
    assert verdict is False
    tampered = [r for r in rows if r.town == town and r.kind == "backbone"][0]
    assert abs(tampered.diff - 5.0) < 1e-9
    others = [r for r in rows if r.town != town]
    assert all(abs(r.diff) <= CHECK_TOTAL_TOLERANCE for r in others)


def test_resynced_town_population_fails():
    """Town.population resynced onto the cohort total FAILS (lag check).

    The resync closes the raw gap but breaks the lag-corrected
    identity B by exactly the day's net natural change (~0.05-0.12),
    far above 1e-6. A resync must never read as the join holding.
    """
    economy, _, _, _, demo = build_earth_chain()
    _, _, prev = _step_and_check_identity(economy, demo, 1, None)
    economy.step()
    for town, tc in demo.cohorts.items():
        demo.exp.cw.towns[town].population = float(tc.total)
    rows, verdict, _prev = check_population_identity(demo, 2, prev)
    assert verdict is False
    for row in rows:
        if row.kind == "backbone":
            assert 1e-6 < abs(row.diff) < 1.0


def test_tampered_cohort_total_fails():
    """Perturbed live cohort total: verdict False, cohort-minus-expected is the tamper."""
    economy, _, _, _, demo = build_earth_chain()
    _, _, prev = _step_and_check_identity(economy, demo, 1, None)
    economy.step()
    town = sorted(demo.cohorts)[0]
    demo.cohorts[town].counts["children"] += 5.0
    rows, verdict, _prev = check_population_identity(demo, 2, prev)
    assert verdict is False
    tampered = [r for r in rows if r.town == town and r.kind == "backbone"][0]
    assert abs((tampered.cohort_sum - tampered.expected) - 5.0) < 1e-9


def test_population_identity_empty_fixture_store_false():
    """Emptied fixture store: verdict False (settling check 5)."""
    economy, _, _, _, demo = build_earth_chain()
    economy.step()
    demo.fixture_cohorts = {}
    _rows, verdict, _prev = check_population_identity(demo, 1, None)
    assert verdict is False


def test_population_identity_empty_backbone_store_false():
    """Emptied backbone store on a backbone world: verdict False."""
    economy, _, _, _, demo = build_earth_chain()
    economy.step()
    demo.cohorts = {}
    rows, verdict, _prev = check_population_identity(demo, 1, None)
    assert verdict is False
    assert all(r.kind == "fixture" for r in rows)
    assert len(rows) == 32


def test_population_identity_first_call_after_day_one_false():
    """A first call on day 2 cannot establish its baseline: verdict False."""
    economy, _, _, _, demo = build_earth_chain()
    economy.step()
    economy.step()
    rows, verdict, _prev = check_population_identity(demo, 2, None)
    assert verdict is False
    assert len(rows) == 35


# ---------------------------------------------------------------------
# C1 Class B vault conservation (register 4772-4778, as repaired
# register 4834-4841 (a2): the helper computes the legs from live
# world state; no validate() capture exists any more)
# ---------------------------------------------------------------------

from runners.run_evidence_common import emit_vault_conservation
from world_sim.exchange import ExchangeWorld
from world_sim.fixture_conservation import (
    VAULT_CONSERVATION_HEADER,
    read_vault_conservation,
    summarise_vault_conservation,
)
from world_sim.towns_capital import TownsCapitalWorld


def _towns_capital_world():
    return TownsCapitalWorld(seed=20261024,
                             expansion_mode="population_growth")


def test_c1_helper_computes_cohort_rows(tmp_path):
    """Helper computes the legs from live state, no validate() needed.

    The earth chain's demographics top reaches the cohort +
    expansion legs; the towns-capital wrapper reaches the
    expansion-ledger leg. The earth chain itself carries no
    TownsCapitalWorld, so its ledger row is the helper's
    reimplementation from the ExpansionWorld (the DE form).
    Two consecutive validate() calls return identical (passed,
    checks, gaps) and store no capture attribute anywhere (the
    capture writes were moved into the helper). The helper's rows
    equal total - expected recomputed from the live cohort store,
    and the per-leg statuses are MEASURED / NOT_MEASURABLE_BY_CONSTRUCTION.
    """
    _economy, _a, _b, _c, demo = build_earth_chain()
    first = demo.validate()
    second = demo.validate()
    assert first == second
    assert not hasattr(demo, "_c1_capture")
    assert not hasattr(demo.exp, "_c1_capture")
    summary = emit_vault_conservation(tmp_path, demo)
    assert summary["status"] == "MEASURED"
    assert summary["legs"]["cohort"]["status"] == "MEASURED"
    assert summary["legs"]["expansion"]["status"] == "MEASURED"
    assert summary["legs"]["expansion_ledger"]["status"] == "MEASURED"
    assert summary["legs"]["cohort"]["rows"] >= 1
    assert summary["legs"]["expansion"]["rows"] >= 1
    assert summary["legs"]["expansion_ledger"]["rows"] == 1
    assert summary["located"]["TownsCapitalWorld"] is False
    assert summary["verdict"] is True
    path = tmp_path / "Conservation.csv"
    rows, read_summary = read_vault_conservation(path)
    assert len(rows) == summary["rows"]
    assert read_summary["verdict"] == summary["verdict"]
    for leg, town, total, expected, diff in rows:
        assert leg in ("cohort", "expansion", "expansion_ledger")
        assert diff == total - expected
    cohort_rows = [r for r in rows if r[0] == "cohort"]
    assert cohort_rows
    for _leg, town, total, expected, diff in cohort_rows:
        tc = demo.cohorts[town]
        assert total == float(tc.total)
        assert expected == (demo.exp.remaining_population(town)
                            + tc.births_total - tc.deaths_total)
        assert diff == total - expected
    exp_rows = [r for r in rows if r[0] == "expansion"]
    assert exp_rows and exp_rows[-1][1] == "ALL"
    with open(path, newline="", encoding="utf-8") as handle:
        parsed = list(csv.reader(handle))
    assert parsed[0] == VAULT_CONSERVATION_HEADER
    assert len(parsed) == summary["rows"] + 1
    world = _towns_capital_world()
    world.validate()
    assert not hasattr(world, "_c1_capture")
    tc_summary = emit_vault_conservation(tmp_path / "tc", world)
    assert tc_summary["status"] == "MEASURED"
    assert tc_summary["legs"]["expansion_ledger"]["rows"] == 1
    assert tc_summary["legs"]["expansion_ledger"]["status"] == "MEASURED"
    assert tc_summary["verdict"] is True


def test_c1_helper_no_demo_case(tmp_path):
    """World with no Demographics/Expansion/TownsCapital object:
    all three legs NOT_MEASURABLE_BY_CONSTRUCTION, header-only
    CSV, verdict False (ExchangeWorld is a NONE top: it contains
    none of the three objects, so no population quantity exists
    for the helper to measure)."""
    world = ExchangeWorld(seed=20261024)
    summary = emit_vault_conservation(tmp_path, world)
    assert summary["status"] == "NOT_MEASURED"
    assert summary["verdict"] is False
    assert summary["rows"] == 0
    assert summary["located"] == {
        "DemographicsWorld": False,
        "ExpansionWorld": False,
        "TownsCapitalWorld": False,
    }
    for leg in ("cohort", "expansion", "expansion_ledger"):
        assert summary["legs"][leg]["status"] == \
            "NOT_MEASURABLE_BY_CONSTRUCTION"
        assert summary["legs"][leg]["rows"] == 0
    path = tmp_path / "Conservation.csv"
    with open(path, newline="", encoding="utf-8") as handle:
        parsed = list(csv.reader(handle))
    assert parsed == [VAULT_CONSERVATION_HEADER]


def test_c1_helper_ledger_reimplementation_matches_tc(tmp_path):
    """Ledger rows from the TownsCapitalWorld path equal the
    reimplemented rows from the bare ExpansionWorld path, on the
    same expansion object: the DE/E reimplementation is the same
    arithmetic as TownsCapitalWorld.expansion_population_total()
    plus the same baseline rule."""
    world = _towns_capital_world()
    exp = world._find_obj("ExpansionWorld")
    assert exp is not None
    tc_total = world.expansion_population_total()
    tc_summary = emit_vault_conservation(tmp_path / "tc", world)
    tc_ledger = [r for r in
                 read_vault_conservation(tmp_path / "tc"
                                         / "Conservation.csv")[0]
                 if r[0] == "expansion_ledger"]
    assert len(tc_ledger) == 1
    assert tc_ledger[0][2] == float(tc_total)
    exp_summary = emit_vault_conservation(tmp_path / "exp", exp)
    assert exp_summary["legs"]["cohort"]["status"] == \
        "NOT_MEASURABLE_BY_CONSTRUCTION"
    assert exp_summary["legs"]["expansion"]["status"] == "MEASURED"
    assert exp_summary["legs"]["expansion_ledger"]["status"] == "MEASURED"
    exp_ledger = [r for r in
                  read_vault_conservation(tmp_path / "exp"
                                          / "Conservation.csv")[0]
                  if r[0] == "expansion_ledger"]
    assert len(exp_ledger) == 1
    assert exp_ledger[0] == tc_ledger[0]
    assert tc_summary["legs"]["expansion_ledger"]["max_abs_diff"] == \
        exp_summary["legs"]["expansion_ledger"]["max_abs_diff"]


def test_c1_validate_and_emit_are_read_only(tmp_path):
    """World state identical after validate() + emit (no capture
    attribute is stored anywhere any more)."""
    world = _towns_capital_world()
    demo = world._find_obj("DemographicsWorld")
    exp = world._find_obj("ExpansionWorld")

    def snapshot():
        return {
            "cohort_totals": {t: tc.total
                              for t, tc in demo.cohorts.items()},
            "cohort_counts": {t: dict(tc.counts)
                              for t, tc in demo.cohorts.items()},
            "remaining": {t: exp.remaining_population(t)
                          for t in exp._union_towns()},
            "ledger_total": world.expansion_population_total(),
            "total_population": demo.total_population,
        }

    before = snapshot()
    world.validate()
    emit_vault_conservation(tmp_path, world)
    assert snapshot() == before
    assert not hasattr(world, "_c1_capture")
    assert not hasattr(demo, "_c1_capture")
    assert not hasattr(exp, "_c1_capture")

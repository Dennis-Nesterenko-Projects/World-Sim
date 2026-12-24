"""Tests for the 30-day situation-report run (run_situation.py).

The run itself is fast (a 30-day IntegrationWorld run), so these
tests run it into temporary vaults rather than asserting on a
pre-existing vault: that proves the run completes, the daily files
exist, the report has its required sections, and the same seed gives
the same numbers.
"""
from world_sim.neutral_gen import (
    TOWN_GRAIN,
    TOWN_IRON,
    TOWN_TIMBER,
)

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from runners.run_situation import DAYS, SEED, absence_records, run


def test_thirty_day_run_completes_with_daily_files(tmp_path):
    result = run(vault=tmp_path / "vault")
    assert result["passed"] is True
    assert result["gaps"] == []
    assert len(result["snapshots"]) == DAYS
    days_dir = tmp_path / "vault" / "Reports" / "Days"
    files = sorted(days_dir.glob("Day_*.md"))
    assert len(files) == DAYS
    assert files[0].name == "Day_001.md"
    assert files[-1].name == "Day_030.md"


def test_situation_report_structure(tmp_path):
    result = run(vault=tmp_path / "vault")
    text = (tmp_path / "vault" / "Reports" / "Situation.md").read_text()
    # Day-by-day: all 30 day headings.
    for day in range(1, DAYS + 1):
        assert f"### Day {day}\n" in text
    # Town-by-town. Gate 643 retro-scan (register 6188): the
    # settlement used to be a constructed county-plus-ordinal
    # name; it now comes from the run's own closing cohorts,
    # with a look-counter so an empty settlement set fails
    # instead of passing.
    settlements = [p for p in result["snapshots"][-1]["cohorts"]
                   if p not in (TOWN_IRON, TOWN_GRAIN, TOWN_TIMBER)]
    assert len(settlements) > 0
    for town in (TOWN_IRON, TOWN_GRAIN, TOWN_TIMBER, *settlements):
        assert town in text
    # System-by-system sections.
    for section in ("Population and demographics",
                    "Construction and operations",
                    "Governments and factions",
                    "Companies, corporations, and the stock exchange",
                    "Taxes and utilities", "Housing", "Insurance",
                    "Transport, vehicles, and infrastructure",
                    "Media and communication",
                    "Security, emergency, health, and education",
                    "Safety net", "Environment and weather",
                    "Religion and culture", "Innovation",
                    "Individualisation", "Integration itself"):
        assert f"### {section}" in text
    # Comparison section with the run-length caveat, stated plainly.
    assert "What changed vs the 75-day integration run" in text
    assert "NOT directly comparable" in text
    # The day-22 coal event is labelled, not moved earlier.
    assert "day-22" in text.lower() or "day 22" in text.lower()
    assert "300" in text and "100" in text


def test_daily_totals_reconcile_with_end_totals(tmp_path):
    result = run(vault=tmp_path / "vault")
    snapshots = result["snapshots"]
    last = snapshots[-1]
    # Final-day snapshot equals the end state: operations, capital,
    # and the integrated deaths register are cumulative, so the last
    # snapshot is the end total, and cumulative counters never fall.
    assert last["operations"] >= snapshots[0]["operations"]
    assert last["integration"]["deaths_all_cause_total"] >= \
        snapshots[0]["integration"]["deaths_all_cause_total"]
    for key in ("cases",):
        values = [s.get("HealthWorld", {}).get(key, 0.0) for s in snapshots]
        assert values == sorted(values), "health cases must not decrease"
    # Traveller accounting identity at day 30.
    indiv = last["IndividualisationWorld"]
    assert indiv["travellers_generated"] == (
        indiv["travellers_delivered"] + indiv["travellers_in_transit"]
        + indiv["travellers_queued"] + indiv["travellers_cancelled"])
    # Deaths register identity at day 30.
    integ = last["integration"]
    assert abs((integ["deaths_disease_total"] + integ["deaths_emergency_total"]
                + integ["deaths_other_total"])
               - integ["deaths_all_cause_total"]) < 1e-6


def test_same_seed_gives_same_situation_numbers(tmp_path):
    first = run(vault=tmp_path / "first")
    second = run(vault=tmp_path / "second")
    text_first = (tmp_path / "first" / "Reports" / "Situation.md").read_text()
    text_second = (tmp_path / "second" / "Reports" / "Situation.md").read_text()
    assert text_first == text_second
    assert first["snapshots"][-1]["operations"] == \
        second["snapshots"][-1]["operations"]
    assert first["snapshots"][-1]["capital"] == \
        second["snapshots"][-1]["capital"]
    assert SEED == 20261024
    assert DAYS == 30


def test_thirty_day_absences_are_reported_not_filled(tmp_path):
    result = run(vault=tmp_path / "vault")
    last = result["snapshots"][-1]
    # These are window effects of a 30-day run, documented in the
    # report: they must be zero here, not filled with 75-day numbers.
    # FIX #5 RE-PIN (follow-on panel #7, register 5944-5951): debt
    # is not zero — branch routes site costs to treasuries, the
    # treasury goes negative within 30 days, debt issues by design
    # (economy.py _step_borrowing); re-confirmed on the fixed tree.
    # FIX #7 RE-PIN (panel #10, register 5967-5974): debt
    # re-measured on the 9aae7629 tree via fix10-repin-probe.py.
    assert last["EducationWorld"]["graduates"] == 0.0
    assert last["SafetyNetWorld"]["claimants_active"] == 0
    # INVARIANT CONVERSION (register 6099-6101, 6059(3) third
    # move; absolute re-pin rejected): seeding deletion is the
    # sole mover (round-2 attribution: seed-restore reproduced
    # prior pin 931.3460303812963 exact, absences zero; every
    # other variant build-exact inert). Build value
    # 200.27402504543394 filed. Intent: debt issues by design
    # (not zero, not filled), amount incidental; absences and
    # text asserts verbatim around this line.
    # Grid C+D (6267): debt conditional-on-cause. Borrowing
    # trigger = a treasury net position negative in the window;
    # look-counter = entity-days examined. No trigger -> debt
    # absence verbatim; trigger -> debt issues by design.
    _trigger_days = 0
    _looked = 0
    for _s in result["snapshots"]:
        for _k, _v in _s["EconomyWorld"].items():
            if _k.startswith("debt_net_") and _k != \
                    "debt_net_position_total":
                _looked += 1
                if float(_v) < 0.0:
                    _trigger_days += 1
    assert _looked > 0
    if _trigger_days:
        assert last["EconomyWorld"]["debt_issued_total"] > 0.0
    else:
        assert last["EconomyWorld"]["debt_issued_total"] == 0.0
    assert last["EconomyWorld"]["dissolutions"] == 0.0
    # L4 runner rider: records, not sentences. The old asserts
    # checked three hardcoded strings in the report, which
    # proved only that nobody had edited them -- and the
    # borrowing sentence beside them had already gone false.
    # Editing the report's wording must not fail this test;
    # forging a snapshot record must.
    records = absence_records(result["snapshots"])
    settlements = [p for p in last["cohorts"]
                   if p not in (TOWN_IRON, TOWN_GRAIN, TOWN_TIMBER)]
    assert settlements, "no settlement cohort to look at"
    assert records["settlements"] == sorted(settlements)
    assert records["settlements_operating"] == \
        last["expansion"]["settlements_operating"]
    assert records["graduates"] == 0.0
    assert records["graduates_first_day"] is None
    assert records["claimants_active"] == 0
    assert records["claimants_first_day"] is None
    assert records["dissolutions"] == 0.0
    if _trigger_days:
        assert records["debt_issued_total"] > 0.0
        assert 1 <= records["debt_first_day"] <= DAYS
    else:
        assert records["debt_issued_total"] == 0.0
        assert records["debt_first_day"] is None
    # Every snapshot agrees, not just the last one.
    assert all(s["EducationWorld"]["graduates"] == 0.0
               for s in result["snapshots"])
    assert all(s["SafetyNetWorld"]["claimants_active"] == 0
               for s in result["snapshots"])

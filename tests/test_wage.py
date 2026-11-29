"""Wage lane leg 1: per-person wage trace (gaps-log:15651).

One wage payment traces from a named employer to a named person
or family record, amount conserved within 1e-6. The trace is a
record of a payment that already happens, not a new payroll:
the blended-wage computation stays intact and no paid amount
changes. Names on rows come from live company/family records
only; no invented names appear in this file.
"""

from types import SimpleNamespace

import pytest

from world_sim.f5_world import F5World
from world_sim.household_cash import HouseholdCashWorld
from world_sim.wage_service import (
    make_wage_payment_trace,
    resolve_trace_recipient,
    sum_trace_by_town,
    trace_rows_for_bills,
)


def _fam(fid, town, home=""):
    return SimpleNamespace(entity_id=fid, name="fam " + fid,
                           town=town, home_company_id=home)


def test_row_amount_must_equal_workforce_times_rate():
    row = make_wage_payment_trace(
        7, "company_0001", "employer", "ops", "Fenley",
        10.0, 2.0, 20.0, "family_0001", "family")
    assert row["amount"] == 20.0
    assert row["recipient_kind"] == "family"
    with pytest.raises(ValueError):
        make_wage_payment_trace(
            7, "company_0001", "employer", "ops", "Fenley",
            10.0, 2.0, 20.5, "family_0001", "family")
    with pytest.raises(ValueError):
        make_wage_payment_trace(
            7, "company_0001", "employer", "ops", "Fenley",
            -1.0, 2.0, -2.0, "family_0001", "family")


def test_recipient_prefers_home_company_then_first_by_id():
    fams = {"Fenley": [_fam("family_0002", "Fenley"),
                       _fam("family_0001", "Fenley",
                            home="company_0009")]}
    assert resolve_trace_recipient(
        "company_0009", "Fenley", fams).entity_id == "family_0001"
    assert resolve_trace_recipient(
        "company_9999", "Fenley", fams).entity_id == "family_0001"
    assert resolve_trace_recipient(
        "company_9999", "Wenland", fams) is None
    assert resolve_trace_recipient(
        "company_9999", "Fenley", {}) is None


def test_rows_conserve_per_town_and_list_unresolved():
    bills = [
        {"employer_id": "company_0001", "employer_name": "e1",
         "employer_kind": "ops", "town": "Fenley", "workforce": 10.0,
         "wage_rate": 2.0, "amount": 20.0},
        {"employer_id": "company_0002", "employer_name": "e2",
         "employer_kind": "ops", "town": "Wenland", "workforce": 5.0,
         "wage_rate": 2.0, "amount": 10.0},
        {"employer_id": "company_0003", "employer_name": "e3",
         "employer_kind": "ops", "town": "Corshire", "workforce": 5.0,
         "wage_rate": 2.0, "amount": 10.0},
    ]
    fams = {"Fenley": [_fam("family_0001", "Fenley")],
            "Wenland": [_fam("family_0002", "Wenland")]}
    rows, unresolved = trace_rows_for_bills(3, bills, fams)
    assert len(rows) == 2
    assert len(unresolved) == 1  # Corshire has no family record
    assert unresolved[0]["employer_id"] == "company_0003"
    assert sum_trace_by_town(rows) == {"Fenley": 20.0, "Wenland": 10.0}
    assert all(r["recipient_family_id"] for r in rows)
    assert all(r["day"] == 3 for r in rows)


def test_removing_trace_removes_traced_payment():
    # Counterfactual (settling check 7): no bills, no rows.
    rows, unresolved = trace_rows_for_bills(
        3, [], {"Fenley": [_fam("family_0001", "Fenley")]})
    assert rows == [] and unresolved == []
    # Bills but no families: rows empty, all bills unresolved.
    rows, unresolved = trace_rows_for_bills(
        3, [{"employer_id": "company_0001", "employer_name": "e1",
             "employer_kind": "ops", "town": "Fenley",
             "workforce": 10.0, "wage_rate": 2.0, "amount": 20.0}], {})
    assert rows == [] and len(unresolved) == 1


def test_live_trace_conserved_vs_ops_bill():
    # Live run world, 25 days: operations exist from ~day 11, so
    # traced payments exist and sum per town per day to the wage
    # bills booked at the companies.py wage-bill sites, and per
    # kind per town to the aggregate traces booked in the same step.
    world = HouseholdCashWorld(base=F5World(seed=20261024))
    housing = world.base.housing
    fams_by_town = {}
    max_diff = 0.0
    total_rows = 0
    for _ in range(25):
        world.step()
        bills = world._companies.wage_payment_bills_today
        rows = world.wage_payment_traces_today
        total_rows += len(rows)
        bill_by_town: dict = {}
        for b in bills:
            bill_by_town[b["town"]] = bill_by_town.get(b["town"], 0.0) \
                + float(b["amount"])
        row_by_town = sum_trace_by_town(rows)
        assert set(row_by_town) == set(bill_by_town)
        for town in bill_by_town:
            max_diff = max(max_diff, abs(
                row_by_town[town] - bill_by_town[town]))
        # Against the aggregate traces booked in the same step, PER
        # KIND (#6 re-rule Q2, 2026-11-28): rows carry every bill
        # kind (ops / services / utilities / haulers), but the old
        # assert compared the all-kinds row sum against the
        # ops-only gross -- it fails the first day any non-ops bill
        # is nonzero (day 25 Fenley: the first haulers bill,
        # company_0057 'Fenley Waste Hauling', $4.1082, traced
        # exactly under 'haulers'). Per-kind sums conserve exactly;
        # kinds with no bills ('module', 'grid') carry no rows and
        # are outside this billed-payment comparison, as before.
        row_by_kind_town: dict = {}
        for row in rows:
            key = (row.get("employer_kind", "?"), row["town"])
            row_by_kind_town[key] = row_by_kind_town.get(
                key, 0.0) + float(row["amount"])
        trace = world._companies.wage_trace_today
        for (kind, town), total in row_by_kind_town.items():
            rec = (trace.get(kind) or {}).get(town)
            assert rec is not None, (kind, town)
            assert abs(total - float(rec["gross"])) <= 1e-6
        for row in rows:
            fam = housing.fam.families.get(row["recipient_family_id"])
            assert fam is not None
            assert fam.town == row["town"]
            assert row["employer_name"]  # named live employer
    assert total_rows > 0
    assert max_diff <= 1e-6

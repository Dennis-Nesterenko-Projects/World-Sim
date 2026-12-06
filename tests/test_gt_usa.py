"""GT USA standalone pilot tests. New tests only; no existing test modified."""
from world_sim.neutral_gen import (
    TOWN_IRON,
)

import math

from world_sim.bail_prison import BailWorld
from world_sim.gt_usa import (
    CALIB_PROVENANCE,
    FEDERAL_RECEIPT_MIX,
    GT_USA_World,
    PAYER_SHARES,
    UNFILLED_CALIB,
    USA_PROFILE,
)
from world_sim.ground_truth_pilot import route_payer_bill, validate_shares


def test_profile_strong_county_and_coastal_flag():
    assert USA_PROFILE.country_code == "USA"
    assert USA_PROFILE.county_shape == "strong"
    assert USA_PROFILE.county_function_live("property_tax")
    assert USA_PROFILE.county_function_live("courts")
    assert USA_PROFILE.county_function_live("jails")
    assert USA_PROFILE.county_function_live("police")
    assert USA_PROFILE.coastal_town == "coastal"
    world = GT_USA_World(seed=20261024)


def test_payer_and_federal_mix_shares_sum_to_one():
    validate_shares(PAYER_SHARES)
    validate_shares(FEDERAL_RECEIPT_MIX)
    # Private insurance is the largest MEPS payer share by construction.
    assert max(PAYER_SHARES, key=PAYER_SHARES.get) == "private_insurance"
    # Federal mix is derived from published $m amounts, not invented:
    # individual 898549 + corp 191437 + social 864814, total 2162724.
    assert abs(FEDERAL_RECEIPT_MIX["individual_income_tax"]
               - 898549.0 / 2162724.0) < 1e-12


def test_payer_routing_identity():
    amounts, gap = route_payer_bill(1000.0, PAYER_SHARES)
    assert abs(1000.0 - math.fsum(amounts.values())) < 1e-9
    assert abs(amounts["private_insurance"] - 401.0) < 1e-9
    assert abs(amounts["medicare"] - 257.0) < 1e-9


def test_calib_provenance_and_unfilled_listed():
    # Every filled CALIB value carries library section + publisher +
    # URL + vintage; unfilled placeholders are listed, not invented.
    assert "CALIB:US-payer-shares" in CALIB_PROVENANCE
    section, source, publisher, url, vintage = CALIB_PROVENANCE[
        "CALIB:US-payer-shares"]
    assert "meps.ahrq.gov" in url
    assert "2010" in vintage
    assert any("connected-share" in k for k in UNFILLED_CALIB)
    assert any("cb-mandate" in k for k in UNFILLED_CALIB)
    assert any("tax-legs" in k for k in UNFILLED_CALIB)


def test_academia_hook_day1_state():
    world = GT_USA_World(seed=20261024)
    world.step()
    assert world.cw.academia_stage == 4
    assert world.cw.academia_students == 600.0
    assert world.cw.academia_faculty == 60.0
    assert world.cw.academia_town == TOWN_IRON
    assert world.cw.academia_university_id == f"uni_{TOWN_IRON.lower()}"
    assert len(world.cw.academia_departments) == 6


def test_layer_off_control_exact_75():
    pilot = GT_USA_World(seed=20261024, enabled=False)
    pilot.run(75)
    bail = BailWorld(seed=20261024)
    bail.run(75)
    assert pilot.base.totals() == bail.totals()
    assert len(pilot.cw.operations) == len(bail.cw.operations)
    # Capital-pool replacement: compare the cumulative
    # sponsor-paid totals (sum + row counts; SponsorDecision rows
    # are dataclasses, so equality is deterministic per seed).
    def _paid(cw):
        return (sum(float(r.amount) for r in cw.sponsor_decisions
                    if r.decision_kind in ("daily", "seed", "premises",
                                           "subsidy", "topup")),
                len(cw.sponsor_decisions))
    assert _paid(pilot.cw) == _paid(bail.cw)


def test_enabled_75_validate_and_shadow_balance():
    world = GT_USA_World(seed=20261024)
    world.run(75)
    passed, _checks, gaps = world.validate()
    assert passed
    assert [g for g in gaps if "gt_usa" in g or "shadow" in g] == []
    assert world.ledger.balance_gaps() == []
    tot = world.totals()
    assert tot["register_prison"] == tot["security_prison"]
    assert tot["gt_usa_county_divergences"] == 0.0
    assert tot["gt_usa_graduates_total"] == 1500.0
    assert tot["gt_usa_payer_billed"] > 0.0
    # Payer dominance check (outcome, not input): private largest.
    assert tot["gt_usa_payer_private_insurance"] > tot["gt_usa_payer_medicare"]
    assert tot["gt_usa_payer_private_insurance"] > tot["gt_usa_payer_medicaid_chip"]


def test_enabled_75_determinism_same_process():
    a = GT_USA_World(seed=20261024)
    a.run(75)
    b = GT_USA_World(seed=20261024)
    b.run(75)
    assert a.totals() == b.totals()
    assert len(a.ledger.entries) == len(b.ledger.entries)

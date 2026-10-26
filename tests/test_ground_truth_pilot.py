"""Phase 0 tests: schema, shadow-ledger identity, county audit,
overlay audit-hook coverage, CALIB placeholders. All synthetic data;
no existing module is touched, no CALIB value is filled here."""

import pytest

from vespera.ground_truth_pilot import (
    ACADEMIA_STAGE_READERS,
    CALIB_BY_DOMAIN,
    CALIB_PLACEHOLDERS,
    CoastalFlags,
    CountyActivity,
    CountyAudit,
    CountryProfile,
    Overlay2010,
    ShadowEntry,
    ShadowLedger,
    award_floor_binding,
    compute_tax_leg_amounts,
    compute_transfer,
    entitlement_amount,
    outlet_formation_outcome,
    render_summary_sections,
    route_payer_bill,
    superannuation_accrual,
    tax_leg_shares,
    telecom_rebase,
    unfilled_calib,
    validate_shares,
)


def _usa_profile():
    return CountryProfile(
        country_code="USA",
        county_shape="strong",
        towns=("capital", "coastal", "agricultural"),
        coastal_town="coastal",
        calib_refs=("CALIB:US-payer-shares", "CALIB:US-tax-legs"),
    )


# --- schema ---------------------------------------------------------------

def test_county_shapes():
    strong = CountryProfile("USA", "strong", ("capital",), "capital")
    thin = CountryProfile("CAN", "thin_shell", ("capital",), "capital")
    local = CountryProfile("AUS", "local_only", ("capital",), "capital")
    assert strong.county_function_live("courts")
    assert strong.county_function_live("jails")
    assert strong.county_function_live("police")
    assert not thin.county_function_live("courts")
    assert not thin.county_function_live("jails")
    assert not thin.county_function_live("police")
    assert thin.county_function_live("water")
    assert not local.county_function_live("courts")
    assert not local.county_function_live("jails")
    assert not local.county_function_live("police")
    assert local.county_function_live("rates")
    # USA property tax and Australian rates are distinct labels.
    assert not local.county_function_live("property_tax")
    assert not strong.county_function_live("rates")


def test_profile_validation():
    with pytest.raises(ValueError):
        CountryProfile("XXX", "strong", ("capital",), "capital")
    with pytest.raises(ValueError):
        CountryProfile("USA", "nope", ("capital",), "capital")
    with pytest.raises(ValueError):
        CountryProfile("USA", "strong", ("capital",), "coastal")
    with pytest.raises(ValueError):
        CountryProfile("USA", "strong", ("capital",), "capital",
                       calib_refs=("CALIB:not-a-placeholder",))


# --- shadow ledger ----------------------------------------------------------

def test_payer_routing_identity():
    amounts, gap = route_payer_bill(
        1000.0, {"employer": 0.5, "government": 0.3, "household": 0.2})
    assert abs(sum(amounts.values()) - 1000.0) < 1e-6
    assert abs(gap) < 1e-6
    assert amounts["employer"] == 500.0


def test_payer_routing_rejects_bad_shares():
    with pytest.raises(ValueError):
        route_payer_bill(100.0, {"a": 0.5, "b": 0.4})
    with pytest.raises(ValueError):
        route_payer_bill(100.0, {"a": 1.2, "b": -0.2})


def test_tax_legs_identity_and_round_trip():
    amounts, gap = compute_tax_leg_amounts(
        10000.0, {"federal": 0.6, "state": 0.25, "local": 0.15})
    assert abs(gap) < 1e-6
    shares = tax_leg_shares(amounts)
    assert abs(shares["federal"] - 0.6) < 1e-9
    assert abs(sum(shares.values()) - 1.0) < 1e-9


def test_ledger_balance_and_shadow_labelling():
    ledger = ShadowLedger()
    amounts, _ = route_payer_bill(
        500.0, {"public": 0.8, "household": 0.2})
    ledger.add(ShadowEntry("payer", "capital", 10, amounts,
                           billed_total=500.0, basis="hospital fees"))
    assert ledger.balance_gaps() == []
    assert ledger.totals_by_kind()["payer"] == pytest.approx(500.0)
    rendered = ledger.render()
    assert "shadow" in rendered
    # A broken entry is reported, not hidden.
    ledger.add(ShadowEntry("payer", "capital", 11, {"public": 100.0},
                           billed_total=200.0, basis="hospital fees"))
    gaps = ledger.balance_gaps()
    assert len(gaps) == 1 and abs(gaps[0][2] - 100.0) < 1e-6


def test_entitlement_award_super_transfer():
    assert entitlement_amount(100.0, 0.5, None) == 50.0
    assert entitlement_amount(100.0, 0.5, 40.0) == 40.0
    binds, gap = award_floor_binding(2.0, 2.5)
    assert binds and gap == 0.5
    assert not award_floor_binding(3.0, 2.5)[0]
    ent, fund = superannuation_accrual(1000.0, 0.09)
    assert ent == fund == 90.0  # adopted entitlement + fund form
    assert compute_transfer(1000.0, 0.25) == 250.0
    with pytest.raises(ValueError):
        compute_transfer(1000.0, 1.5)


# --- county audit -----------------------------------------------------------

def test_county_audit_divergence_detection():
    thin = CountryProfile("CAN", "thin_shell", ("capital",), "capital")
    audit = CountyAudit(thin)
    audit.record(CountyActivity(
        5, "capital", "courts", 250.0, "county court activity"))
    audit.record(CountyActivity(
        5, "capital", "water", 100.0, "regional water"))
    divs = audit.divergences()
    assert len(divs) == 1 and divs[0].function == "courts"
    count, total, by_function = audit.summary()
    assert count == 1 and total == 250.0 and by_function == {"courts": 250.0}
    # Same activity under a strong profile diverges nowhere.
    strong_audit = CountyAudit(_usa_profile())
    strong_audit.record(CountyActivity(5, "capital", "courts", 250.0))
    assert strong_audit.divergences() == []


# --- coastal flags ----------------------------------------------------------

def test_coastal_flags_profile_only():
    flags = CoastalFlags()
    flags.set_coastal("coastal")
    assert flags.is_coastal("coastal")
    assert not flags.is_coastal("capital")  # default False, never assumed
    assert "no port forms" in flags.render()


# --- overlay ------------------------------------------------------------------

def test_overlay_academia_stage_and_reader_coverage():
    overlay = Overlay2010()
    assert overlay.academia_start_stage == 4
    readers = overlay.audit_readers()
    files_lines = {(r["file"], r["line"]) for r in readers}
    # The two gate readers the spec conditions the overlay on.
    assert ("vespera/communication.py", "223") in files_lines
    assert ("vespera/communication.py", "226") in files_lines
    # Progression, site-parameter, reporting, and separate-state readers.
    categories = {r["category"] for r in readers}
    assert {"gate", "progression", "site-parameter", "reporting",
            "separate-state"} <= categories
    effects = overlay.start_stage_effects()
    assert any("emergent academia" in e.lower() or "UNAFFECTED" in e for e in effects)
    assert any("NOT represented" in e for e in effects)


def test_telecom_rebase_placeholder_not_invented():
    baseline = 123.0
    value, status = telecom_rebase(baseline)
    assert value == baseline and status == "NOT_REBASED_CALIB_UNFILLED"
    value, status = telecom_rebase(baseline, lambda x: x * 2.0)
    assert value == 246.0 and status == "REBASED"


def test_outlet_gate_is_label_only():
    assert outlet_formation_outcome("online")
    assert outlet_formation_outcome("social")
    assert not outlet_formation_outcome("landline")
    assert not outlet_formation_outcome("print")


# --- CALIB ---------------------------------------------------------------------

def test_calib_placeholders_43_and_unfilled():
    assert len(CALIB_PLACEHOLDERS) == 43
    assert len(set(CALIB_PLACEHOLDERS)) == 43  # no duplicates
    assert sum(len(v) for v in CALIB_BY_DOMAIN.values()) == 43
    assert CALIB_BY_DOMAIN["money_banking"] == (
        "CALIB:US-deposit-cap", "CALIB:CA-deposit-cap", "CALIB:AU-deposit-cap",
        "CALIB:US-cb-mandate", "CALIB:CA-cb-mandate", "CALIB:AU-cb-mandate")
    assert unfilled_calib() == CALIB_PLACEHOLDERS  # Phase 0 fills none
    for spot in ("CALIB:US-payer-shares", "CALIB:AU-super-accrual",
                 "CALIB:telecom-rebase-formula", "CALIB:AU-GST-redistribution-form"):
        assert spot in CALIB_PLACEHOLDERS


# --- summary sections -----------------------------------------------------------

def test_summary_sections_and_determinism():
    profile = _usa_profile()
    ledger = ShadowLedger()
    amounts, _ = route_payer_bill(200.0, {"employer": 0.7, "household": 0.3})
    ledger.add(ShadowEntry("payer", "capital", 1, amounts,
                           billed_total=200.0, basis="hospital fees"))
    audit = CountyAudit(profile)
    coastal = CoastalFlags()
    coastal.set_coastal("coastal")
    overlay = Overlay2010()
    first = render_summary_sections(profile, ledger, audit, coastal, overlay)
    second = render_summary_sections(profile, ledger, audit, coastal, overlay)
    assert first == second  # insertion order only, no hash-order output
    for heading in ("Country profile", "Shadow ledgers", "County-function audit",
                    "Coastal flags", "2010 overlay", "What this pilot does NOT do"):
        assert heading in first
    assert "never summed with backbone totals" in first
    assert "row 9.5 ABSENT" in first

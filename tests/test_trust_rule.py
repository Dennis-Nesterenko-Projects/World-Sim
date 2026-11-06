"""Trust rule (D16) + unconditional sanction: state machine tests.

Government trust only; construction-authority trust is untouched by
this rule (its +0.02/day reversion lives in construction.py).
"""
from world_sim.neutral_gen import (
    COUNTY_IRON_ID,
    TOWN_IRON,
)
from world_sim.country_registry import FIRST_ENTRY

import pytest

from world_sim.corruption import CorruptionWorld, CorruptDecision
from world_sim.governments import (
    Government, GovernmentsWorld, OfficeHolder, trust_state)
from world_sim.migration_settlement import (
    MigrationSettlementWorld, SettlementCorruptDecision)


def _gov(trust=0.60):
    return Government(
        f"town_{TOWN_IRON.lower()}", f"{TOWN_IRON} Town", "town", (TOWN_IRON,),
        OfficeHolder("h1", "Mayor Test", "Mayor", 0.60, 0.60),
        1000.0, 1000.0, trust=trust)


def _advance(govw, gov, day):
    govw.day = day
    govw._advance_government_trust(gov)


def test_record_sanction_fields_and_frozen():
    gov = _gov()
    gov.record_sanction(day=10, holder_name="Mayor Test", fine_unpaid=75.0)
    assert gov.trust == pytest.approx(0.45)
    assert gov.trust_pre_sanction == pytest.approx(0.60)
    assert gov.trust_scar_cap == pytest.approx(0.55)
    assert gov.trust_sanction_day == 10
    assert gov.trust_cooldown_until == 40
    assert gov.trust_clean_days == 0
    assert gov.trust_fine_open is True
    assert gov.trust_scar_holder == "Mayor Test"
    assert trust_state(gov, 10) == "frozen"
    assert trust_state(gov, 39) == "frozen"


def test_fine_paid_in_full_freezes_only_through_cooldown():
    gov = _gov()
    gov.record_sanction(day=0, holder_name="Mayor Test", fine_unpaid=0.0)
    assert gov.trust_fine_open is False
    assert trust_state(gov, 29) == "frozen"
    assert trust_state(gov, 30) == "scarred"


def test_frozen_blocks_reversion_then_scarred_recovery():
    govw = GovernmentsWorld(seed=20261024)
    gov = govw.governments[f"town_{TOWN_IRON.lower()}"]
    gov.record_sanction(day=0, holder_name="Mayor Test", fine_unpaid=0.0)
    for day in range(1, 30):
        _advance(govw, gov, day)
        assert gov.trust == pytest.approx(0.45), day
    # Scarred recovery: +0.005/day toward the 0.55 cap.
    for day in range(30, 50):
        _advance(govw, gov, day)
    assert gov.trust == pytest.approx(0.55)
    assert gov.trust_clean_days == 20
    # Stays at the cap while clean days accumulate.
    for day in range(50, 120):
        _advance(govw, gov, day)
    assert gov.trust == pytest.approx(0.55)
    assert trust_state(gov, 119) == "cap_lifted"
    # Post-lift recovery at +0.005/day toward 0.60, then reset clean.
    for day in range(120, 130):
        _advance(govw, gov, day)
    assert gov.trust == pytest.approx(0.60)
    assert trust_state(gov, 130) == "clean"
    assert gov.trust_sanction_day is None
    assert gov.trust_scar_cap is None
    assert gov.trust_clean_days == 0


def test_second_sanction_ratchets_cap_via_min():
    gov = _gov()
    gov.record_sanction(day=0, holder_name="Mayor Test", fine_unpaid=0.0)
    assert gov.trust_scar_cap == pytest.approx(0.55)
    # Simulate a scarred authority re-sanctioned at trust 0.50:
    # naive cap 0.45, which is below the old cap either way.
    gov.trust = 0.50
    gov.record_sanction(day=40, holder_name="Mayor Test", fine_unpaid=0.0)
    assert gov.trust_scar_cap == pytest.approx(0.45)
    assert gov.trust == pytest.approx(0.35)
    assert gov.trust_clean_days == 0
    assert gov.trust_cooldown_until == 70
    # The min() guarantee itself: an artificially high pre-sanction
    # trust must never raise an existing lower cap.
    gov.trust_scar_cap = 0.40
    gov.trust = 0.60
    gov.record_sanction(day=80, holder_name="Mayor Test", fine_unpaid=0.0)
    assert gov.trust_scar_cap == pytest.approx(0.40)


def test_o4_writeoff_ends_freeze_at_sanction_plus_60():
    govw = GovernmentsWorld(seed=20261024)
    gov = govw.governments[f"town_{TOWN_IRON.lower()}"]
    gov.record_sanction(day=0, holder_name="Mayor Test", fine_unpaid=150.0)
    for day in range(1, 60):
        _advance(govw, gov, day)
        assert trust_state(gov, day) == "frozen", day
        assert gov.trust == pytest.approx(0.45), day
    _advance(govw, gov, 60)
    assert gov.trust_fine_open is False
    assert gov.trust_fine_writeoff_day == 60
    assert trust_state(gov, 60) == "scarred"
    assert gov.trust == pytest.approx(0.455)
    assert any(e.kind == "trust_fine_writeoff" for e in govw.gov_events)


def test_scar_survives_holder_replacement():
    gov = _gov()
    gov.record_sanction(day=5, holder_name="Mayor Test", fine_unpaid=10.0)
    gov.holder = OfficeHolder("h2", "Successor Test", "Mayor", 0.60, 0.60)
    assert gov.trust_scar_cap == pytest.approx(0.55)
    assert gov.trust_sanction_day == 5
    assert gov.trust_scar_holder == "Mayor Test"  # audit history kept
    assert trust_state(gov, 10) == "frozen"
    # Unpaid fine: cooldown ends day 35, but the fine-open freeze
    # runs to sanction_day + 60 (O4 cap) before scarred recovery.
    assert trust_state(gov, 40) == "frozen"
    assert trust_state(gov, 65) == "scarred"


def test_pre_rule_checkpoint_compat():
    gov = _gov(trust=0.50)
    for attr in ("trust_sanction_day", "trust_cooldown_until",
                 "trust_pre_sanction", "trust_scar_cap", "trust_fine_open",
                 "trust_fine_writeoff_day", "trust_clean_days",
                 "trust_scar_holder", "trust_scar_day", "trust_cap_lifted"):
        if hasattr(gov, attr):
            delattr(gov, attr)
    assert trust_state(gov, 10) == "clean"
    govw = GovernmentsWorld(seed=20261024)
    govw.day = 10
    govw._advance_government_trust(gov)  # must not crash
    assert gov.trust == pytest.approx(0.52)  # old +0.02 reversion
    # And record_sanction on a stripped object works.
    gov.record_sanction(day=10, holder_name="Mayor Test", fine_unpaid=0.0)
    assert gov.trust_scar_cap == pytest.approx(0.47)


def test_routed_permit_trust_frozen_skip():
    govw = GovernmentsWorld(seed=20261024)
    gov = govw.governments[f"town_{TOWN_IRON.lower()}"]
    gov.record_sanction(day=0, holder_name="Mayor Test", fine_unpaid=0.0)
    govw.day = 3
    app = govw._new_routed("Test Workshop", (TOWN_IRON,),
                           "town_facility", "tools", "Tools",
                           0.05, 20.0, 2.8)
    app.decision_day = 3
    # Bureaucracy (D8 step 7): decisions are capacity-gated, so the
    # authority needs staff before the queue processor can decide.
    # The substance here is the frozen-trust skip, unchanged.
    gov.staff = 2.0
    govw._decide_routed()
    assert app.status != "pending"
    assert gov.trust == pytest.approx(0.45)  # no approval bonus, no dip
    # Control: an unsanctioned government moves trust on decision.
    govw2 = GovernmentsWorld(seed=20261024)
    gov2 = govw2.governments[f"town_{TOWN_IRON.lower()}"]
    govw2.day = 3
    app2 = govw2._new_routed("Test Workshop", (TOWN_IRON,),
                             "town_facility", "tools", "Tools",
                             0.05, 20.0, 2.8)
    app2.decision_day = 3
    gov2.staff = 2.0
    govw2._decide_routed()
    assert gov2.trust != pytest.approx(0.60)


def test_corruption_convict_unconditional_with_zero_fine():
    corr = CorruptionWorld(seed=20261024)
    gov = corr.gov.governments[f"town_{TOWN_IRON.lower()}"]
    before_revenue = gov.revenue_total
    dec = CorruptDecision(
        decision_id="test_001", day=10, town=TOWN_IRON,
        kind="permit_flip", payer_company_id="c1", payer_name="Payer",
        authority_id=f"town_{TOWN_IRON.lower()}", holder_name="Mayor Test",
        payment=50.0, status="detected", investigation_days_remaining=0)
    corr.day = 10
    corr._convict(dec)
    # Empty benefit pot: fine_paid 0, yet the sanction still fires.
    assert dec.fine_paid == 0.0
    assert dec.fine_unpaid > 0.0
    assert gov.trust == pytest.approx(0.45)
    assert gov.trust_scar_cap == pytest.approx(0.55)
    assert gov.trust_fine_open is True
    assert corr._sanctioned_until[f"town_{TOWN_IRON.lower()}"] == 40
    assert gov.revenue_total == before_revenue  # no revenue from $0 paid
    assert corr.gov_fine_revenue.get(f"town_{TOWN_IRON.lower()}", 0.0) == 0.0
    assert corr.fines_unpaid_total == pytest.approx(dec.fine_unpaid)


def test_settlement_convict_trust_cut_is_minus_015():
    mig = MigrationSettlementWorld(seed=20261024)
    govw = mig._find_obj("GovernmentsWorld")
    authority = govw.governments[COUNTY_IRON_ID]
    dec = SettlementCorruptDecision(
        decision_id="stest_001", day=10, town="Test Settlement",
        authority_id=COUNTY_IRON_ID,
        holder_name=f"County Executive {FIRST_ENTRY.county_holders[COUNTY_IRON_ID][1]}",
        payment=50.0, status="detected", investigation_days_remaining=1)
    mig.settlement_corruption.append(dec)
    mig.day = 10
    mig._step_corruption()
    assert dec.status == "convicted"
    assert dec.fine_paid == 0.0  # empty benefit pot
    assert authority.trust == pytest.approx(0.45)  # -0.15, not -0.05
    assert authority.trust_scar_cap == pytest.approx(0.55)
    assert authority.trust_fine_open is True


def test_trust_fallback_060_unchanged_and_firewalled():
    corr = CorruptionWorld(seed=20261024)
    # Missing government and missing construction authority: the
    # 0.60 fallback is unchanged, and no scar record is created for
    # a government that does not exist (the fallback never writes
    # into a Government.trust field).
    assert corr._authority_trust("Nowhere", "permit_flip") == pytest.approx(0.60)
    assert "town_nowhere" not in corr.gov.governments

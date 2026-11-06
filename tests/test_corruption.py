"""Tests for corruption as a modelled system (world_sim/corruption.py).

No run numbers are asserted from the full 75-day run here
except the ones the run itself produces in test_full_run;
the unit tests below drive the layer directly so they do
not depend on backbone trajectory.
"""
from world_sim.neutral_gen import (
    TOWN_IRON,
)

from world_sim.corruption import (
    CorruptionWorld,
    md5_draw,
)
from world_sim.services import TOWNS


def _world():
    return CorruptionWorld(seed=20261024)


def _stepped(days=30):
    w = _world()
    for _ in range(days):
        w.step()
    return w


def test_md5_draw_is_deterministic_and_bounded():
    assert md5_draw(f"corrupt-form|{TOWN_IRON}|12") == md5_draw(f"corrupt-form|{TOWN_IRON}|12")
    assert 0.0 <= md5_draw("anything") < 1.0
    assert md5_draw("a") != md5_draw("b")


def test_detection_probability_moves_with_oversight_media_courts():
    w = _world()
    # High oversight (trusted authorities) -> lower detection
    # probability than low oversight, all else equal, because
    # the (1 - oversight) term dominates the media/court terms
    # only through oversight; here we isolate oversight by
    # holding media/courts at their fresh-world values (none).
    gov = w.gov.governments[f"town_{TOWN_IRON.lower()}"]
    gov.trust = 1.0
    w.cw.authorities[TOWN_IRON].trust = 1.0
    p_high = w._detection_probability(TOWN_IRON, "permit_flip")
    gov.trust = 0.0
    w.cw.authorities[TOWN_IRON].trust = 0.0
    p_low = w._detection_probability(TOWN_IRON, "permit_flip")
    assert 0.03 <= p_high <= 0.40
    assert 0.03 <= p_low <= 0.40
    assert p_low > p_high
    # Media credibility raises detection probability.
    w2 = _world()
    p_none = w2._detection_probability(TOWN_IRON, "permit_flip")
    # Fake an operating outlet with full credibility.
    class _Outlet:
        town = TOWN_IRON
        status = "operating"
        credibility = 1.0
    w2.media.companies.append(_Outlet())
    p_media = w2._detection_probability(TOWN_IRON, "permit_flip")
    assert p_media > p_none


def test_tax_waiver_hook_waives_but_does_not_defer():
    w = _world()
    comp = w.comp
    # A standalone company object via the registry's own type.
    from world_sim.companies import Company
    c = Company(entity_id="company_test_waiver", name="Test Works",
                town=TOWN_IRON, kind="construction", cash=1000.0,
                cash_start=1000.0, profit_total=0.0, tax_paid_total=0.0)
    comp.corruption_tax_waivers.add(c.entity_id)
    comp._levy_taxes(c, 100.0, 0.0, 0.0)
    # Corporate due was 21% of 100 = 21: waived, not taken.
    assert c.cash == 1000.0
    assert c.tax_paid_total == 21.0
    assert comp.corruption_tax_waived[c.entity_id] == 21.0
    assert c.entity_id not in comp.corruption_tax_waivers
    # A second levy with no new profit charges nothing extra:
    # the waiver was a waiver, not a deferral.
    comp._levy_taxes(c, 0.0, 0.0, 0.0)
    assert c.cash == 1000.0
    assert c.tax_paid_total == 21.0


def test_utility_privatisation_by_payment_is_distinct_from_policy():
    w = _stepped(30)
    utils = [u for u in w.comp.utilities
             if u.status == "operating" and u.ownership == "public"]
    assert utils, "expected a still-public utility after 30 days"
    util = utils[0]
    town = util.town
    payer = w._payer_for(town, "utility_privatisation")
    assert payer is not None
    authority = w._authority_gov(town, "utility_privatisation")
    cash_before = payer.cash
    dec = w._make_decision(town, "utility_privatisation", payer, authority)
    assert dec is not None
    # The layer flips the alphabetically first public utility in
    # the town, which need not be utils[0] in list order.
    flipped = next(u for u in w.comp.utilities
                   if u.town == town and u.kind == dec.utility_kind)
    assert flipped.ownership == "private"
    assert flipped.price_multiplier == 1.20
    assert flipped.privatised_day == w.day
    assert payer.cash == cash_before - dec.payment
    assert w.benefit_ledger[authority.entity_id] >= dec.payment
    assert (town, dec.utility_kind) in w._corrupt_privatised
    assert dec.outcome_changed is True
    # Policy-privatised utilities are exactly the private ones
    # this layer did not flip.
    policy = w.policy_privatised_utilities()
    assert all((u.town, u.kind) not in w._corrupt_privatised for u in policy)


def test_permit_flip_reapplication_gets_corrupt_bonus_and_pays():
    w = _stepped(20)
    # Find a town with a denied permit past its cooldown.
    made = None
    for town in TOWNS:
        payer = w._payer_for(town, "permit_flip")
        authority = w._authority_gov(town, "permit_flip")
        if payer is None or authority is None:
            continue
        dec = w._make_decision(town, "permit_flip", payer, authority)
        if dec is not None:
            made = (town, payer, dec)
            break
    assert made is not None, "expected at least one flippable denied permit"
    town, payer, dec = made
    assert dec.new_permit_id
    assert dec.source_permit_id
    new = next(p for p in w.cw.permits if p.entity_id == dec.new_permit_id)
    assert new.appeal_bonus == 0.30
    assert dec.payer_cash_before - dec.payer_cash_after == dec.payment
    assert w.payments_total >= dec.payment


def test_conviction_fines_from_benefit_ledger_and_sanctions_holder():
    w = _stepped(30)
    utils = [u for u in w.comp.utilities
             if u.status == "operating" and u.ownership == "public"]
    assert utils
    util = utils[0]
    town = util.town
    payer = w._payer_for(town, "utility_privatisation")
    authority = w._authority_gov(town, "utility_privatisation")
    dec = w._make_decision(town, "utility_privatisation", payer, authority)
    assert dec is not None
    gov = w.gov.governments[authority.entity_id]
    treasury_before = gov.treasury
    influence_before = gov.holder.influence
    approval_before = gov.holder.approval
    trust_before = gov.trust
    w._convict(dec)
    assert dec.status == "convicted"
    assert dec.fine_due == 2.0 * dec.payment
    assert dec.fine_paid + dec.fine_unpaid == dec.fine_due
    assert gov.treasury == treasury_before + dec.fine_paid
    assert gov.holder.influence <= influence_before
    assert gov.holder.approval <= approval_before
    assert gov.trust <= trust_before
    assert w._sanctioned_until[authority.entity_id] > w.day
    # Sanctioned authority cannot be bribed again during cooldown:
    # _try_form skips it for its own kinds, so a fresh decision
    # for that authority id must not appear from _make_decision
    # via the sanction path — checked here through the cooldown map.
    assert w._sanctioned_until[authority.entity_id] == w.day + 30


def test_payment_identity_holds_after_decisions():
    w = _stepped(30)
    if not w.decisions:
        # Drive one decision directly if the run produced none.
        for town in TOWNS:
            payer = w._payer_for(town, "utility_privatisation")
            authority = w._authority_gov(town, "utility_privatisation")
            if payer is not None and authority is not None:
                if w._make_decision(town, "utility_privatisation", payer, authority):
                    break
    assert w.decisions
    held = sum(w.benefit_ledger.values())
    assert abs(w.payments_total - (held + w.fines_paid_total)) < 1.0
    deducted = sum(d.payer_cash_before - d.payer_cash_after for d in w.decisions)
    assert abs(deducted - w.payments_total) < 1.0
    for dec in w.decisions:
        assert dec.town in TOWNS  # single country the first entry only, no new towns


def test_short_runs_are_deterministic():
    w1 = _world()
    w2 = _world()
    for _ in range(20):
        w1.step()
        w2.step()
    assert len(w1.decisions) == len(w2.decisions)
    assert abs(w1.payments_total - w2.payments_total) < 1e-6
    assert [d.kind for d in w1.decisions] == [d.kind for d in w2.decisions]


def test_full_run():
    w = _world().run(75)
    passed, _checks, gaps = w.validate()
    assert passed, gaps
    assert w.decisions, "expected at least one corrupt decision in 75 days"
    assert w.payments_total > 0
    # At least one decision type changed a real outcome.
    assert any(d.outcome_changed for d in w.decisions)
    # Detection is a process, not a label: some decisions are
    # detected or convicted, or the run ends with undetected ones
    # reported as such — either way the statuses are real states.
    assert all(d.status in ("active", "detected", "convicted") for d in w.decisions)

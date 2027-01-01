"""Lane2 spot-margin recorded-link join + Kahan transfer identity.

Register 6341 + 6366 rebuild (figures reader parity). Root
(census 2026-12-28): closed-op margin authority
was an ordinal permit join whose premise is false (site counter
burns on failed attempts, queued permits build out of order), so
rows booked at the op's own margin/capacity validated against a
neighbour permit or no permit. Authority is now the recorded
sponsor_decisions found-row link (site_id -> permit_id) written at
site creation. Transfer totals use compensated summation so the
1e-6 absolute identity holds after ~1e6 adds. Synthetic t0 ids
only (name-scrub).
"""
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from runners.lane_figures.spot_settlement import (
    _recorded_permit_auth as _figures_permit_auth)
from world_sim.market import (
    MarketWorld, _kahan_add, _recorded_permit_auth)

SEED = 20261024


def _permit(pid, margin, capacity, status="approved"):
    # town/output/decision_day ride along so an ordinal-join
    # tamper of the figures reader resolves (to the wrong permit)
    # instead of crashing: the parity tests must go red on values.
    return SimpleNamespace(entity_id=pid, margin=margin,
                           capacity=capacity, status=status,
                           town="t0", output="metal", decision_day=1)


def _found(site_id, permit_id):
    return SimpleNamespace(decision_kind="found", site_id=site_id,
                           permit_id=permit_id)


def _cw(permits, rows):
    return SimpleNamespace(permits=permits, sponsor_decisions=rows,
                           towns={"t0": object()})


def test_recorded_link_tail_ordinal_resolves():
    # Op ordinal 9 with a single permit: ordinal join had no source
    # (counter burns); recorded link resolves exact margin/capacity.
    cw = _cw([_permit("permit-1", 0.37, 13.0)],
             [_found("site_t0_metal_9", "permit-1")])
    assert _recorded_permit_auth(cw) == {
        "ent_t0_metal_9": (0.37, 13.0)}


def test_recorded_link_conditions_factor():
    cw = _cw([_permit("permit-1", 0.37, 10.0,
                      "approved_with_conditions")],
             [_found("site_t0_metal_2", "permit-1")])
    assert _recorded_permit_auth(cw)["ent_t0_metal_2"] == (0.37, 8.0)


def test_recorded_link_sponsorless_absent():
    cw = _cw([_permit("permit-1", 0.37, 13.0)],
             [_found("site_t0_metal_9", "")])
    assert _recorded_permit_auth(cw) == {}


def test_recorded_link_ambiguous_absent():
    cw = _cw([_permit("permit-1", 0.37, 13.0),
              _permit("permit-2", 0.41, 8.0)],
             [_found("site_t0_metal_9", "permit-1"),
              _found("site_t0_metal_9", "permit-2")])
    assert _recorded_permit_auth(cw) == {}


def test_recorded_link_duplicate_same_permit_ok():
    cw = _cw([_permit("permit-1", 0.37, 13.0)],
             [_found("site_t0_metal_9", "permit-1"),
              _found("site_t0_metal_9", "permit-1")])
    assert _recorded_permit_auth(cw) == {
        "ent_t0_metal_9": (0.37, 13.0)}


def test_recorded_link_missing_or_unapproved_absent():
    cw = _cw([_permit("permit-1", 0.37, 13.0, "denied")],
             [_found("site_t0_metal_9", "permit-1"),
              _found("site_t0_metal_8", "permit-gone")])
    assert _recorded_permit_auth(cw) == {}


def _bare_closed_op_mkt(rate):
    mkt = MarketWorld(seed=SEED)
    mkt.day = 10
    mkt.cw.permits = [_permit("permit-1", 0.37, 13.0)]
    mkt.cw.sponsor_decisions = [_found("site_t0_metal_9", "permit-1")]
    mkt.spot_sold_by_op[(5, "ent_t0_metal_9")] = 10.0
    mkt.cw.spot_margin_rows = [{
        "day": 5, "operation_id": "ent_t0_metal_9", "town": "t0",
        "output_basis": "", "margin_rate": rate,
        "margin_due": 0.0, "sold_qty": 10.0,
        "margin_on_sold": 10.0 * rate,
        "margin_paid_to_company": 10.0 * rate, "margin_unpaid_sold": 0.0,
        "true_up": "closure"}]
    return mkt


def test_closed_op_row_validates_via_recorded_link():
    _, _, gaps = _bare_closed_op_mkt(0.37).validate()
    assert not any("spot margin rate" in g for g in gaps)


def test_closed_op_forged_rate_still_red():
    _, _, gaps = _bare_closed_op_mkt(0.41).validate()
    assert any("spot margin rate field mismatch" in g for g in gaps)
    assert any("spot margin rate mismatch" in g for g in gaps)


def test_closed_op_sponsorless_no_source_red():
    mkt = _bare_closed_op_mkt(0.37)
    mkt.cw.sponsor_decisions = [_found("site_t0_metal_9", "")]
    _, _, gaps = mkt.validate()
    assert any("spot margin rate: no rate source" in g for g in gaps)


def test_kahan_identity_holds_where_naive_breaks():
    # Stage A shape: ~1e6-scale total, many small adds, split
    # paid = net + tax per transfer. Naive accumulation drifts
    # past 1e-6; compensated stays within it.
    paid_n = net_n = tax_n = 0.0
    paid = net = tax = 0.0
    paid_c = net_c = tax_c = 0.0
    for i in range(300000):
        amount = 31.41592653589793 + (i % 7) * 0.01
        fee = amount * 0.0987654321
        paid_n += amount
        net_n += amount - fee
        tax_n += fee
        paid, paid_c = _kahan_add(paid, paid_c, amount)
        net, net_c = _kahan_add(net, net_c, amount - fee)
        tax, tax_c = _kahan_add(tax, tax_c, fee)
    assert abs(paid - (net + tax)) <= 1e-6
    assert abs(paid_n - (net_n + tax_n)) > abs(paid - (net + tax))


# -- figures parity (register 6366 rebuild): the lane_figures
# spot_settlement reader mirrors market._recorded_permit_auth as
# an independent duplication; the deleted ordinal join diverged
# from validate() on every case below except the clean control.

def test_figures_clean_control():
    cw = _cw([_permit("permit-1", 0.37, 13.0)],
             [_found("site_t0_metal_1", "permit-1")])
    assert _figures_permit_auth(cw) == {
        "ent_t0_metal_1": (0.37, 13.0)}


def test_figures_ordinal_shifted_closed_op():
    # Op ordinal 1 linked to permit-2; the ordinal join returned
    # permit-1 (the neighbour), the recorded link returns its own.
    cw = _cw([_permit("permit-1", 0.11, 5.0),
              _permit("permit-2", 0.37, 13.0)],
             [_found("site_t0_metal_1", "permit-2")])
    assert _figures_permit_auth(cw) == {
        "ent_t0_metal_1": (0.37, 13.0)}


def test_figures_tail_ordinal_resolves():
    cw = _cw([_permit("permit-1", 0.37, 13.0)],
             [_found("site_t0_metal_9", "permit-1")])
    assert _figures_permit_auth(cw) == {
        "ent_t0_metal_9": (0.37, 13.0)}


def test_figures_sponsorless_absent_no_fallback():
    # A permit exists at the op's ordinal position; sponsorless
    # still means absent (named no-source gap at the caller),
    # never an ordinal fallback.
    cw = _cw([_permit("permit-1", 0.37, 13.0)],
             [_found("site_t0_metal_1", "")])
    assert _figures_permit_auth(cw) == {}


def test_figures_ambiguous_absent():
    cw = _cw([_permit("permit-1", 0.37, 13.0),
              _permit("permit-2", 0.41, 8.0)],
             [_found("site_t0_metal_1", "permit-1"),
              _found("site_t0_metal_1", "permit-2")])
    assert _figures_permit_auth(cw) == {}


def test_figures_missing_or_unapproved_absent():
    cw = _cw([_permit("permit-1", 0.37, 13.0, "denied"),
              _permit("permit-2", 0.41, 8.0, "pending")],
             [_found("site_t0_metal_1", "permit-1"),
              _found("site_t0_metal_2", "permit-2"),
              _found("site_t0_metal_3", "permit-gone")])
    assert _figures_permit_auth(cw) == {}


def test_figures_conditions_factor():
    cw = _cw([_permit("permit-1", 0.37, 10.0,
                      "approved_with_conditions")],
             [_found("site_t0_metal_2", "permit-1")])
    assert _figures_permit_auth(cw) == {
        "ent_t0_metal_2": (0.37, 8.0)}


def test_figures_duplicate_same_permit_found_rows_ok():
    cw = _cw([_permit("permit-1", 0.37, 13.0)],
             [_found("site_t0_metal_9", "permit-1"),
              _found("site_t0_metal_9", "permit-1")])
    assert _figures_permit_auth(cw) == {
        "ent_t0_metal_9": (0.37, 13.0)}


def test_figures_duplicate_permit_entity_id_last_wins_parity():
    # #14: production entity_id is unique (sole constructor stamps
    # len(permits), append-only), so this is synthetic only. Both
    # readers resolve it last-wins identically; figures must never
    # diverge from validate() on it.
    cw = _cw([_permit("permit-1", 0.11, 5.0),
              _permit("permit-1", 0.37, 13.0)],
             [_found("site_t0_metal_1", "permit-1")])
    assert _figures_permit_auth(cw) == {
        "ent_t0_metal_1": (0.37, 13.0)}
    assert _figures_permit_auth(cw) == _recorded_permit_auth(cw)


def test_figures_parity_table_vs_market():
    # Same fake cw through both readers, explicit expected value
    # per case (equality alone would pass both-wrong).
    cases = {
        "clean": (
            _cw([_permit("permit-1", 0.37, 13.0)],
                [_found("site_t0_metal_1", "permit-1")]),
            {"ent_t0_metal_1": (0.37, 13.0)}),
        "ordinal_shifted": (
            _cw([_permit("permit-1", 0.11, 5.0),
                 _permit("permit-2", 0.37, 13.0)],
                [_found("site_t0_metal_1", "permit-2")]),
            {"ent_t0_metal_1": (0.37, 13.0)}),
        "tail_ordinal": (
            _cw([_permit("permit-1", 0.37, 13.0)],
                [_found("site_t0_metal_9", "permit-1")]),
            {"ent_t0_metal_9": (0.37, 13.0)}),
        "sponsorless": (
            _cw([_permit("permit-1", 0.37, 13.0)],
                [_found("site_t0_metal_1", "")]),
            {}),
        "ambiguous": (
            _cw([_permit("permit-1", 0.37, 13.0),
                 _permit("permit-2", 0.41, 8.0)],
                [_found("site_t0_metal_1", "permit-1"),
                 _found("site_t0_metal_1", "permit-2")]),
            {}),
        "missing": (
            _cw([], [_found("site_t0_metal_1", "permit-gone")]),
            {}),
        "unapproved": (
            _cw([_permit("permit-1", 0.37, 13.0, "denied")],
                [_found("site_t0_metal_1", "permit-1")]),
            {}),
        "conditions": (
            _cw([_permit("permit-1", 0.37, 10.0,
                         "approved_with_conditions")],
                [_found("site_t0_metal_2", "permit-1")]),
            {"ent_t0_metal_2": (0.37, 8.0)}),
        "duplicate_found_rows": (
            _cw([_permit("permit-1", 0.37, 13.0)],
                [_found("site_t0_metal_9", "permit-1"),
                 _found("site_t0_metal_9", "permit-1")]),
            {"ent_t0_metal_9": (0.37, 13.0)}),
        "duplicate_permit_entity_id": (
            _cw([_permit("permit-1", 0.11, 5.0),
                 _permit("permit-1", 0.37, 13.0)],
                [_found("site_t0_metal_1", "permit-1")]),
            {"ent_t0_metal_1": (0.37, 13.0)}),
        "non_found_row_ignored": (
            _cw([_permit("permit-1", 0.37, 13.0)],
                [SimpleNamespace(decision_kind="daily",
                                 site_id="site_t0_metal_1",
                                 permit_id="permit-1")]),
            {}),
        "sponsorless_null": (
            _cw([_permit("permit-1", 0.37, 13.0)],
                [_found("site_t0_metal_1", None)]),
            {}),
        "sponsorless_whitespace": (
            _cw([_permit("permit-1", 0.37, 13.0)],
                [_found("site_t0_metal_1", "  ")]),
            {}),
        "sponsorless_sentinel": (
            _cw([_permit("permit-1", 0.37, 13.0)],
                [_found("site_t0_metal_1", "none")]),
            {}),
        "sponsorless_absent_attr": (
            _cw([_permit("permit-1", 0.37, 13.0)],
                [SimpleNamespace(decision_kind="found",
                                 site_id="site_t0_metal_1")]),
            {}),
        "ambiguous_order_reversed": (
            _cw([_permit("permit-2", 0.41, 8.0),
                 _permit("permit-1", 0.37, 13.0)],
                [_found("site_t0_metal_1", "permit-2"),
                 _found("site_t0_metal_1", "permit-1")]),
            {}),
        "stale_permit_status_revoked": (
            _cw([_permit("permit-1", 0.37, 13.0, "revoked")],
                [_found("site_t0_metal_1", "permit-1")]),
            {}),
        "wrong_op_row_no_leak": (
            _cw([_permit("permit-1", 0.37, 13.0)],
                [_found("site_t0_metal_2", "permit-1")]),
            {"ent_t0_metal_2": (0.37, 13.0)}),
        "order_tiebreak_permits_and_rows_reversed": (
            _cw([_permit("permit-2", 0.41, 10.0,
                         "approved_with_conditions"),
                 _permit("permit-1", 0.37, 13.0)],
                [_found("site_t0_metal_8", "permit-2"),
                 _found("site_t0_metal_9", "permit-1")]),
            {"ent_t0_metal_9": (0.37, 13.0),
             "ent_t0_metal_8": (0.41, 8.0)}),
        "closed_tail_residual_beyond_permits": (
            _cw([_permit("permit-1", 0.37, 13.0)],
                [_found("site_t0_metal_42", "permit-1"),
                 _found("site_t0_metal_43", "")]),
            {"ent_t0_metal_42": (0.37, 13.0)}),
        "mixed_ops": (
            _cw([_permit("permit-1", 0.37, 13.0),
                 _permit("permit-2", 0.41, 10.0,
                         "approved_with_conditions")],
                [_found("site_t0_metal_9", "permit-1"),
                 _found("site_t0_metal_8", "permit-2"),
                 _found("site_t0_metal_7", "")]),
            {"ent_t0_metal_9": (0.37, 13.0),
             "ent_t0_metal_8": (0.41, 8.0)}),
    }
    for name, (cw, expected) in cases.items():
        assert _figures_permit_auth(cw) == expected, name
        assert _recorded_permit_auth(cw) == expected, name


# -- breaker closure (registers 6342/6348/6357): link tampers at
# validate() level + Kahan compensation checkpoint resume. Each
# tamper asserts its named gap/diff; untampered control asserted
# clean in the same test (specificity, not just sensitivity).

def test_link_forged_permit_id_red():
    mkt = _bare_closed_op_mkt(0.37)
    _, _, gaps = mkt.validate()
    assert not any("spot margin rate" in g for g in gaps)
    mkt.cw.permits.append(_permit("permit-2", 0.41, 8.0))
    mkt.cw.sponsor_decisions = [_found("site_t0_metal_9", "permit-2")]
    _, _, gaps = mkt.validate()
    assert any("spot margin rate mismatch" in g for g in gaps)


def test_link_deleted_found_row_no_source_red():
    mkt = _bare_closed_op_mkt(0.37)
    mkt.cw.sponsor_decisions = []
    _, _, gaps = mkt.validate()
    assert any("spot margin rate: no rate source" in g for g in gaps)


def test_link_ambiguous_found_rows_no_source_red():
    mkt = _bare_closed_op_mkt(0.37)
    mkt.cw.permits.append(_permit("permit-2", 0.41, 8.0))
    mkt.cw.sponsor_decisions = [
        _found("site_t0_metal_9", "permit-1"),
        _found("site_t0_metal_9", "permit-2")]
    _, _, gaps = mkt.validate()
    assert any("spot margin rate: no rate source" in g for g in gaps)


def test_closed_op_forged_due_and_on_sold_red():
    mkt = _bare_closed_op_mkt(0.37)
    _, _, gaps = mkt.validate()
    assert not any("spot margin true-up due" in g for g in gaps)
    assert not any("spot margin rate mismatch" in g for g in gaps)
    mkt.cw.spot_margin_rows[0]["margin_due"] = 1.0
    _, _, gaps = mkt.validate()
    assert any("spot margin true-up due" in g for g in gaps)
    mkt = _bare_closed_op_mkt(0.37)
    mkt.cw.spot_margin_rows[0]["margin_on_sold"] += 1.0
    _, _, gaps = mkt.validate()
    assert any("spot margin rate mismatch" in g for g in gaps)


def _transfer_mkt(n):
    mkt = MarketWorld(seed=SEED)
    buyer = SimpleNamespace(cash=1e12)
    seller = SimpleNamespace(cash=0.0)
    for i in range(n):
        mkt._transfer(buyer, seller,
                      31.41592653589793 + (i % 7) * 0.01,
                      "t0", "spot_sale")
    return mkt, buyer, seller


def test_kahan_comp_pickle_resume_identity():
    # Compensation state rides the checkpoint pickle (instance
    # dict); resumed totals continue bit-identical to uninterrupted,
    # identity holds across the resume boundary, per-kind too.
    import pickle
    mkt, buyer, seller = _transfer_mkt(2000)
    assert any(getattr(mkt, a) != 0.0 for a in (
        "_mkt_paid_comp", "_mkt_received_comp", "_mkt_tax_comp"))
    resumed = pickle.loads(pickle.dumps(mkt))
    for a in ("_mkt_paid_comp", "_mkt_received_comp",
              "_mkt_tax_comp", "_mkt_paid_by_kind_comp",
              "_mkt_received_by_kind_comp",
              "_mkt_tax_by_kind_comp"):
        assert getattr(resumed, a) == getattr(mkt, a), a
    buyer2 = SimpleNamespace(cash=buyer.cash)
    seller2 = SimpleNamespace(cash=seller.cash)
    for i in range(2000):
        amount = 17.17171717171717 + (i % 5) * 0.01
        mkt._transfer(buyer, seller, amount, "t0", "spot_sale")
        resumed._transfer(buyer2, seller2, amount, "t0", "spot_sale")
    for a in ("mkt_paid_total", "mkt_received_net_total",
              "mkt_tax_total", "mkt_paid_by_kind",
              "mkt_received_by_kind", "mkt_tax_by_kind"):
        assert getattr(resumed, a) == getattr(mkt, a), a
    assert abs(resumed.mkt_paid_total
               - (resumed.mkt_received_net_total
                  + resumed.mkt_tax_total)) <= 1e-6
    # Legacy pre-Lane2 checkpoint: comp attrs absent -> lazy 0.0,
    # transfer still books (bounded pre-ckpt error named panel).
    for a in ("_mkt_paid_comp", "_mkt_received_comp",
              "_mkt_tax_comp", "_mkt_paid_by_kind_comp",
              "_mkt_received_by_kind_comp",
              "_mkt_tax_by_kind_comp"):
        delattr(resumed, a)
    paid, tax = resumed._transfer(
        buyer2, seller2, 100.0, "t0", "spot_sale")
    assert paid == 100.0 and tax > 0.0
    assert hasattr(resumed, "_mkt_paid_comp")


def test_kahan_comp_tamper_bites_identity():
    # Comp itself is sub-ulp residual; a reset alone cannot move
    # identity past tol. Sensitivity form: comp shifted by >>tol
    # must move the identity diff by ~that shift on next transfer.
    mkt, buyer, seller = _transfer_mkt(2000)
    diff0 = abs(mkt.mkt_paid_total
                - (mkt.mkt_received_net_total + mkt.mkt_tax_total))
    assert diff0 <= 1e-6
    mkt._mkt_paid_comp += 0.01
    mkt._transfer(buyer, seller, 31.41592653589793,
                  "t0", "spot_sale")
    diff1 = abs(mkt.mkt_paid_total
                - (mkt.mkt_received_net_total + mkt.mkt_tax_total))
    assert diff1 > 1e-6
    assert abs(diff1 - 0.01) < 1e-6

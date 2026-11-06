"""Tests for bail + prison fix (package 3 of 3).

Rule-change tests: these assert the NEW rules, not old
baselines.  No existing test is modified here.

Bail rules under test (world_sim/bail_prison.py): amount =
base by kind (petty $150, white $750) x (1 + md5 flight
risk), capped $2,000; posting window arrested/court;
bondsman forms only with an operating court + >=10 set
in 30 days, fee 10%, posts only when cash covers the
amount; verdict (prison/acquitted) resolves posted bail
as refunded unless the 10% FTA draw fails (forfeited,
verdict unchanged); dismissal/closure refunds; unposted
at resolution expires.  Bail never writes a security
case stage or outcome.

Prison fix under test (world_sim/security_forces.py
oversight branch): a bribe flip of a prison-stage case
increments that town's prison releases by 1; flips of
arrested/court cases add no release.  Proved case-by-
case in the package diagnostic: pre-fix day 360
register 15 vs security 18, gap 3, exactly 3 prison
flips; post-fix register 15 = security 15.
"""
from world_sim.neutral_gen import (
    TOWN_IRON,
)

import pickle

import pytest

from world_sim.bail_prison import (
    BAIL_CAP,
    BAIL_BASE,
    BOND_FEE_RATE,
    BOND_FORM_MIN_SET_30D,
    FTA_RATE,
    BailPrisonWorld,
    BailRecord,
    md5_draw,
)
from world_sim.security_forces import (
    OversightCase,
    SecurityCase,
    SecurityForcesWorld,
    md5_offset,
)


def _amount(kind, case_id):
    flight = md5_draw(f"bail-flight-{case_id}")
    return round(min(BAIL_CAP, BAIL_BASE[kind] * (1.0 + flight)), 2)


def test_bail_amount_bounds_and_cap():
    for i in range(200):
        cid = f"case_amt_{i}"
        assert 150.0 <= _amount("petty_crime", cid) <= 300.0
        assert 750.0 <= _amount("white_collar", cid) <= 1500.0
        assert _amount("petty_crime", cid) <= BAIL_CAP
        assert _amount("white_collar", cid) <= BAIL_CAP
    assert BAIL_CAP == 2000.0
    assert FTA_RATE == 0.10
    assert BOND_FEE_RATE == 0.10


def _case_id_with(pred, prefix):
    for i in range(1000):
        cid = f"{prefix}_{i}"
        if pred(cid):
            return cid
    raise AssertionError("no case id found")


def _posted_case(world, sec, case_id, kind="petty_crime"):
    """Inject an arrested case, set + post its bail, return record."""
    case = SecurityCase(
        case_id=case_id, town=TOWN_IRON, kind=kind,
        source="patrol", filed_day=0, stage="arrested")
    sec.cases[case_id] = case
    world.day = 5
    world._step_bail()
    rec = world.bail_records[case_id]
    assert rec.status == "posted", f"bail not posted: {rec}"
    return rec, case


def test_bail_post_court_release_and_refund_on_verdict():
    world = BailPrisonWorld(seed=20261024)
    sec = world._sec()
    assert sec is not None
    # A petty case whose amount self-posts (<= $240 limit) and
    # whose FTA draw passes (refund, not forfeit).
    cid = _case_id_with(
        lambda c: _amount("petty_crime", c) <= 240.0
        and md5_draw(f"fta-{c}") >= FTA_RATE, "refund")
    rec, case = _posted_case(world, sec, cid)
    assert rec.poster == "self"
    assert rec.amount <= 240.0
    case.stage = "court"
    world.day = 6
    world._step_bail()
    assert rec.court_day == 6
    assert rec.released_days == 1
    case.stage = "prison"
    world.day = 7
    world._step_bail()
    assert rec.status == "refunded"
    assert world.bail_refunded_total == pytest.approx(rec.amount)
    assert world.bail_summary()["bail_escrow_held"] == pytest.approx(0.0)


def test_bail_forfeit_on_fta_and_refund_on_dismissal():
    world = BailPrisonWorld(seed=20261024)
    sec = world._sec()
    cid = _case_id_with(
        lambda c: _amount("petty_crime", c) <= 240.0
        and md5_draw(f"fta-{c}") < FTA_RATE, "forfeit")
    rec, case = _posted_case(world, sec, cid)
    case.stage = "acquitted"
    world.day = 6
    world._step_bail()
    # Verdict stands (acquitted) but bail is forfeited for
    # post-verdict non-appearance; no second verdict is made.
    assert case.stage == "acquitted"
    assert rec.status == "forfeited"
    assert world.bail_forfeiture_fund == pytest.approx(rec.amount)
    # Dismissal refunds, never forfeits.
    cid2 = _case_id_with(
        lambda c: _amount("petty_crime", c) <= 240.0, "dismiss")
    rec2, case2 = _posted_case(world, sec, cid2)
    case2.stage = "dismissed"
    world.day = 7
    world._step_bail()
    assert rec2.status == "refunded"


def test_bondsman_forms_only_with_court_and_history_and_posts():
    world = BailPrisonWorld(seed=20261024)
    sec = world._sec()
    world._court_operating = lambda town, s: True
    # 9 set in 30 days: not enough.
    for i in range(9):
        world.bail_records[f"hist_{i}"] = BailRecord(
            bail_id=f"b_{i}", case_id=f"hist_{i}", town=TOWN_IRON,
            kind="petty_crime", amount=150.0, flight_risk=0.0,
            setter="court", set_day=10)
    world.day = 15
    world._form_bondsmen(sec)
    assert len(world.bondsmen) == 0
    # 10th set: forms.
    world.bail_records["hist_9"] = BailRecord(
        bail_id="b_9", case_id="hist_9", town=TOWN_IRON,
        kind="petty_crime", amount=150.0, flight_risk=0.0,
        setter="court", set_day=10)
    world._form_bondsmen(sec)
    assert len(world.bondsmen) == 1
    bm = world.bondsmen[0]
    assert bm.cash == 500.0
    # Bondsman posts a petty bail: cash 500 - 150 + 15 fee = 365.
    case = SecurityCase(
        case_id="bond_case", town=TOWN_IRON, kind="petty_crime",
        source="patrol", filed_day=0, stage="arrested")
    sec.cases["bond_case"] = case
    world.day = 16
    world._step_bail()
    rec = world.bail_records["bond_case"]
    assert rec.status == "posted" and rec.poster == "bondsman"
    assert rec.fee == pytest.approx(round(rec.amount * 0.10, 2))
    # Bondsman cash identity (other arrested cases that day may
    # also have posted via this bondsman, so assert the identity,
    # not a single-post cash figure).
    assert bm.cash == pytest.approx(
        bm.seed + bm.fees_total + bm.returns_total - bm.posts_total)
    assert bm.posts_total >= rec.amount
    assert bm.fees_total >= rec.fee
    # A bondsman with cash below the amount cannot post.
    bm.cash = 100.0
    case2 = SecurityCase(
        case_id="bond_case2", town=TOWN_IRON, kind="white_collar",
        source="patrol", filed_day=0, stage="arrested")
    sec.cases["bond_case2"] = case2
    world.day = 17
    world._step_bail()
    rec2 = world.bail_records["bond_case2"]
    assert rec2.status == "set"  # white-collar amount > limit, no post


def test_prison_flip_counts_release_and_other_flips_do_not():
    world = SecurityForcesWorld(seed=20261024)
    world.step()  # form forces / prisons
    force = next(f for f in world.forces.values()
                 if f.kind == "police" and f.town == TOWN_IRON)
    prison = next(p for p in world.prisons.values()
                  if p.town == TOWN_IRON)
    prison.admissions = 1
    prison.releases = 0
    # Prison-stage flip: release must be counted.
    case = SecurityCase(
        case_id="flip_prison", town=TOWN_IRON, kind="petty_crime",
        source="patrol", filed_day=1, stage="prison",
        sentence_days=10, release_day=20)
    world.cases["flip_prison"] = case
    oid = next(f"ov_{i}" for i in range(1000)
               if md5_offset(f"oversight-verdict-ov_{i}") < 0.50)
    world.oversight_cases.append(OversightCase(
        oversight_id=oid, force_id=force.force_id, town=TOWN_IRON,
        kind="bribe_influence", filed_day=1, investigation_remaining=1,
        outcome="pending"))
    world._advance_oversight()
    assert case.stage == "dismissed" and case.dismissed_bribe
    assert prison.releases == 1
    assert prison.admissions - prison.releases == 0
    # Arrested-stage flip: no release (never admitted).
    case2 = SecurityCase(
        case_id="flip_arrested", town=TOWN_IRON, kind="petty_crime",
        source="patrol", filed_day=1, stage="arrested")
    world.cases["flip_arrested"] = case2
    oid2 = next(f"ov2_{i}" for i in range(1000)
                if md5_offset(f"oversight-verdict-ov2_{i}") < 0.50)
    world.oversight_cases.append(OversightCase(
        oversight_id=oid2, force_id=force.force_id, town=TOWN_IRON,
        kind="bribe_influence", filed_day=1, investigation_remaining=1,
        outcome="pending"))
    world._advance_oversight()
    assert case2.stage == "dismissed"
    assert prison.releases == 1


def test_bail_world_75_day_run_validates_and_bail_triggers():
    world = BailPrisonWorld(seed=20261024)
    world.run(75)
    passed, _checks, gaps = world.validate()
    assert passed and gaps == []
    s = world.bail_summary()
    assert s["bail_set"] > 10
    assert s["bail_posted"] > 5
    assert s["bail_refunded"] + s["bail_forfeited"] > 0
    assert s["bail_released_days"] > 0
    tot = world.totals()
    assert tot["register_prison"] == tot["security_prison"]


def test_bail_world_pickles():
    world = BailPrisonWorld(seed=20261024)
    world.run(10)
    data = pickle.dumps(world)
    restored = pickle.loads(data)
    assert restored.day == world.day
    assert restored.bail_set_count == world.bail_set_count
    assert restored.totals()["register_prison"] == \
        world.totals()["register_prison"]

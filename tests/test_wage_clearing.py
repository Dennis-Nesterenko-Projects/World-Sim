"""Labour-market wage clearing: rule, bounds, effect channel, and
backbone non-breakage.  No existing test file is modified by this file.

Rule (world_sim/wage_clearing.py): target = base x (1 + 0.60 x (0.75 -
free_share)), clipped to [0.60, 1.60] x base; the clearing wage moves
toward its target by at most 1% of the current wage per day; skilled
and professional use the skilled free share, unskilled uses the lab
free share.  The effect channel is EconomyWorld.band_wage, which the
base step reads daily for its wage bill -- so a wrapper-set wage
takes effect in the NEXT day's bill (one-day lag, stated in the
module header), not the same day's.
"""
from world_sim.neutral_gen import (
    TOWN_GRAIN,
    TOWN_IRON,
    TOWN_TIMBER,
)

from types import SimpleNamespace

from world_sim.wage_clearing import (
    BASE_BAND_WAGE,
    MAX_DAILY_MOVE,
    NEUTRAL_FREE_SHARE,
    WageClearingWorld,
    adjust_wage,
    free_shares_from_ledgers,
    target_wage,
)


def _ledgers(sk_free, sk_pool, lab_free, lab_pool):
    # One ledger whose pools are exactly the requested totals:
    # labour_pool x 0.30 + graduates = sk_pool, labour_pool x 0.70 = lab_pool.
    labour = lab_pool / 0.70
    return {"Town": SimpleNamespace(
        labour_pool=labour, free_skilled=sk_free, free_lab=lab_free,
        graduates_skilled_pool=sk_pool - labour * 0.30)}


def test_target_slack_below_base_tight_above_base():
    # Free share above neutral -> slack -> target below base.
    assert target_wage("skilled", 0.975) < BASE_BAND_WAGE["skilled"]
    # Free share below neutral -> tight -> target above base.
    assert target_wage("skilled", 0.53) > BASE_BAND_WAGE["skilled"]
    # Exactly neutral -> exactly base.
    assert target_wage("skilled", NEUTRAL_FREE_SHARE) == BASE_BAND_WAGE["skilled"]


def test_target_clipped_to_floor_and_cap():
    assert target_wage("skilled", 1.0) >= 0.60 * BASE_BAND_WAGE["skilled"]
    assert target_wage("skilled", 0.0) <= 1.60 * BASE_BAND_WAGE["skilled"]
    # With free share in [0, 1] the effective target range is
    # [0.85, 1.45] x base (asymmetric because neutral is 0.75, not
    # 0.50); the [0.60, 1.60] clip is a wider safety bound that a
    # valid free share can never reach.
    assert target_wage("unskilled", 1.0) == round(0.85 * 1.50, 4)
    assert target_wage("unskilled", 0.0) == round(1.45 * 1.50, 4)


def test_adjust_capped_at_one_percent_and_moves_toward_target():
    assert adjust_wage(2.50, 3.00) == round(2.50 * 1.01, 4)
    assert adjust_wage(2.50, 1.00) == round(2.50 * 0.99, 4)
    # A target within 1% is reached exactly.
    assert adjust_wage(2.50, 2.51) == 2.51
    assert adjust_wage(2.50, 2.50) == 2.50


def test_free_shares_pool_weighted_and_zero_pool_neutral():
    ledgers = _ledgers(100.0, 1000.0, 700.0, 1000.0)
    shares = free_shares_from_ledgers(ledgers)
    assert shares["skilled"] == 0.10
    assert shares["lab"] == 0.70
    empty = free_shares_from_ledgers({})
    assert empty["skilled"] == NEUTRAL_FREE_SHARE
    assert empty["lab"] == NEUTRAL_FREE_SHARE


def test_wrapper_retired():
    # The wrapper is retired, not kept as a second authority:
    # instantiation must fail loudly, directing to the backbone.
    import pytest

    from world_sim.bail_prison import BailPrisonWorld

    with pytest.raises(RuntimeError):
        WageClearingWorld(seed=20261024)
    # The backbone chain itself carries the wage now.
    world = BailPrisonWorld(seed=20261024)
    assert world._find_obj("EconomyWorld") is not None


def _world_days(days):
    # Backbone chain (BailPrisonWorld): the economy layer owns the
    # wage, publishes it on cw, and records wage_history per day.
    from world_sim.bail_prison import BailPrisonWorld

    world = BailPrisonWorld(seed=20261024)
    for _day in range(1, days + 1):
        world.step()
    return world


def _economy(world):
    return world._find_obj("EconomyWorld")


def test_backbone_economy_publishes_wage_after_step():
    world = _world_days(5)
    econ = _economy(world)
    assert econ is not None
    # cw published bands equal the operative bands (one vintage).
    cw_bands = econ.cw.wage_bands
    assert cw_bands is not None
    for band in ("unskilled", "skilled", "professional"):
        assert cw_bands[band] == econ.band_wage[band]
    # Day 1 free shares are very high (slack), so the day-1 NEXT
    # wage falls below base; history has one record per day.
    assert len(econ.wage_history) == 5
    assert econ.wage_history[0]["next"]["skilled"] < BASE_BAND_WAGE["skilled"]
    # Blended wages are published per backbone town.
    blended = econ.cw.wage_blended_by_town
    assert set(blended) == {TOWN_IRON, TOWN_GRAIN, TOWN_TIMBER}


def test_backbone_wages_within_floor_cap_and_daily_move_cap_15_days():
    world = _world_days(15)
    econ = _economy(world)
    prev = None
    for h in econ.wage_history:
        assert 0.0 <= h["free_skilled_share"] <= 1.0
        assert 0.0 <= h["free_lab_share"] <= 1.0
        for band, base in (("unskilled", 1.50), ("skilled", 2.50),
                           ("professional", 4.00)):
            wage = h["operative"][band]
            assert 0.60 * base <= wage <= 1.60 * base
        if prev is not None:
            for band in ("unskilled", "skilled", "professional"):
                cur, old = h["operative"][band], prev["operative"][band]
                assert abs(cur - old) / old <= MAX_DAILY_MOVE + 0.001
        prev = h


def test_backbone_determinism_15_days():
    a = _world_days(15)
    b = _world_days(15)
    ea, eb = _economy(a), _economy(b)
    assert ea.wage_history == eb.wage_history
    assert ea.band_wage == eb.band_wage


def test_backbone_validate_passes_15_days():
    world = _world_days(15)
    passed, checks, gaps = world.validate()
    assert passed, gaps
    assert not [g for g in gaps if g.startswith("wage")]

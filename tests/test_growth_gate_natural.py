"""Settlement growth gate tests natural increase (ruling (a)).

Dennis 2026-10-27, option (a): _growth_ready must test NATURAL
increase, not war deaths. Both legs use natural figures, because
day 74 failed on the TOTAL leg (27004.24 < 27,005 with natural net
still +18.55) — a births-only fix would have fixed nothing.

Formula (towns_capital.py _growth_ready):
  war           = sum(applied_total over war_deaths_applied)
                  (the DURABLE applied log; pending deaths affect
                  neither leg; missing/empty log means war == 0)
  natural_total = total_population + war  (>= 27,005, UNCHANGED bar)
  natural_deaths = total_deaths - war
  gate          = natural_total >= 27,005 AND births > natural_deaths

Guards: the 27,005 bar is untouched, no threshold is retuned, and a
no-war chain behaves exactly as the old gate.
"""
from world_sim.neutral_gen import (
    TOWN_GRAIN,
)

from types import SimpleNamespace

from world_sim.towns_capital import POP_GROWTH_TOTAL_MIN, TownsCapitalWorld

_MISSING = object()


def _gate(total, births, deaths, applied=_MISSING, pending=None):
    """Call _growth_ready against a stub DemographicsWorld."""
    world = object.__new__(TownsCapitalWorld)
    demo = SimpleNamespace(total_population=total,
                           total_births=births,
                           total_deaths=deaths)
    if applied is not _MISSING:
        demo.war_deaths_applied = applied
    if pending is not None:
        demo.pending_war_deaths = pending
    world._find_obj = lambda name: demo if name == "DemographicsWorld" \
        else None
    return world._growth_ready()


def _old_gate(total, births, deaths):
    return total >= POP_GROWTH_TOTAL_MIN and births > deaths


def test_bar_unchanged():
    assert POP_GROWTH_TOTAL_MIN == 27_005.0


def test_war_deaths_do_not_block_natural_growth():
    # Day-74 shape: real total below the bar, natural total above
    # it, births above natural deaths. Old gate: False. New: True.
    assert _gate(total=27004.0, births=100.0, deaths=90.0,
                 applied=[{"applied_total": 20.0}]) is True
    assert _old_gate(27004.0, 100.0, 90.0) is False


def test_natural_shrinkage_blocks_even_without_war():
    assert _gate(total=27004.0, births=50.0, deaths=60.0,
                 applied=[]) is False


def test_total_above_bar_but_births_below_natural_deaths():
    assert _gate(total=27100.0, births=50.0, deaths=60.0,
                 applied=[]) is False


def test_war_deaths_do_not_create_growth():
    # Births below natural deaths stays False even when war deaths
    # are large: the gate never passes on war deaths alone.
    assert _gate(total=27000.0, births=50.0, deaths=200.0,
                 applied=[{"applied_total": 150.0}]) is False


def test_no_war_identical_to_old_gate():
    cases = [
        (27004.0, 100.0, 90.0),
        (27005.0, 100.0, 90.0),
        (27100.0, 50.0, 60.0),
        (27005.0, 60.0, 60.0),
        (26999.0, 10.0, 5.0),
        (28000.0, 0.0, 0.0),
    ]
    for total, births, deaths in cases:
        assert _gate(total, births, deaths, applied=[]) \
            == _old_gate(total, births, deaths), \
            (total, births, deaths)


def test_pending_deaths_ignored():
    # A queued-but-unapplied death is in neither total_deaths nor
    # the applied log, so it must not move the gate either way.
    pending = [{"count": 500.0, "town": TOWN_GRAIN, "day": 70,
                "engagement_id": "eng_9999"}]
    assert _gate(total=27004.0, births=100.0, deaths=90.0,
                 applied=[], pending=pending) \
        == _old_gate(27004.0, 100.0, 90.0)


def test_missing_applied_log_defaults_to_zero():
    # A DemographicsWorld without the war-deaths record (no-war
    # chain, old pickle) behaves exactly as the old gate.
    assert _gate(total=27100.0, births=100.0, deaths=90.0) is True
    assert _gate(total=27004.0, births=100.0, deaths=90.0) is False


def test_demo_missing_returns_false():
    world = object.__new__(TownsCapitalWorld)
    world._find_obj = lambda name: None
    assert world._growth_ready() is False


# ---------------------------------------------------------------- live chain
# ABSENCE (SETT item 4b rename-only, population-refresh re-baseline 2026-10-27):
# engagements, radicals, and queued war deaths no longer fire on the refreshed
# chain (0 engagements, 0 radicals: no input-starved closures under refreshed
# populations, hence no displaced groups, no insurgents, no engagements).
# This test records that absence; it does NOT re-prove Stage A acceptance.
def test_live_chain_engagements_absent_on_refreshed_chain():
    """Absence on the refreshed chain: the gate change must not disturb the
    parent-supply chain. Plain 75-day SecurityForcesWorld run,
    seed 20261024, no hook. Engagements, radicals, and queued war
    deaths must all be absent (0 each)."""
    from world_sim.security_forces import SecurityForcesWorld

    sec = SecurityForcesWorld(seed=20261024)
    assert getattr(sec, "war_parent_groups", None) in (None, [])
    for _ in range(75):
        sec.step()
    layer = sec.war_layer
    assert layer is not None
    # POPULATION-REFRESH RE-BASELINE (2026-10-27): on the
    # refreshed chain this test's preservation purpose CANNOT
    # execute -- engagements, radicals, and queued war deaths
    # are all 0 (no input-starved closures under refreshed
    # populations, hence no displaced groups, no insurgents,
    # no engagements). The assertions below record that
    # refreshed fact; they do NOT re-prove Stage A acceptance.
    # The Stage A acceptance figures (first displaced day 56,
    # 12 engagements) no longer reproduce on the refreshed
    # chain, and a 75-day Stage A re-measurement on the
    # refreshed chain is owed before war mechanics are cited
    # as acceptance-proved on the new chain.
    assert len(layer.engagements) == 0
    assert len(layer.radicals) == 0
    assert len(getattr(sec.demo, "pending_war_deaths", []) or []) == 0
    assert getattr(sec, "war_parent_groups", None) in (None, [])

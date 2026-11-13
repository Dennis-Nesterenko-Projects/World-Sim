"""Grievance-truth audit (D8 step 4) tests.

Rules pinned here:
- No silent 0.5 fallback anywhere: an unmeasured grievance read
  returns 0.0 WITH a flag (grievance_fallback_used + town list).
- One grievance per settlement: migration measured is the single
  truth; integration is a pass-through of the security hook
  (one-day lagged vintage); traits reads the hook, never the
  integration dict; security reads the hook. On the operative
  vintage all three agree exactly.
- The 0.50 integration proxy is deleted: a settlement with zero
  welfare/unplaced pressure does not read 0.50.
- Trust state-machine code is untouched by the audit: day-75
  trust values match the trust build exactly.
"""
from world_sim.neutral_gen import (
    COUNTY_GRAIN_ID,
    COUNTY_IRON_ID,
    STATE_ID,
    TOWN_GRAIN,
    TOWN_IRON,
    TOWN_TIMBER,
)
from world_sim.country_registry import FIRST_ENTRY

from world_sim.bail_prison import BailWorld
from world_sim.corruption import CorruptionWorld
from world_sim.emergency import EmergencyWorld
from world_sim.health import HealthWorld
from world_sim.population_traits import PopulationTraitsWorld
from world_sim.religion import ReligionCultureWorld


def _run(days):
    world = BailWorld(seed=20261024)
    cw = world.cw
    for day in range(1, days + 1):
        if day == 22:
            cw.towns[TOWN_IRON].resources["coal"] = 100
        world.step()
    return world


def test_fallback_is_zero_with_flag_not_silent_half():
    # Unknown town: gov raises, hook misses, cw raises -> fallback.
    for world in (HealthWorld(seed=20261024),
                  EmergencyWorld(seed=20261024),
                  ReligionCultureWorld(seed=20261024),
                  PopulationTraitsWorld(seed=20261024)):
        assert world._grievance("Nowhere Town") == 0.0
        assert world.grievance_fallback_used is True
        assert "Nowhere Town" in world.grievance_fallback_towns


def test_corruption_trust_fallback_labelled_and_read_only():
    world = CorruptionWorld(seed=20261024)
    assert world._authority_trust("Nowhere Town", "town") == 0.60
    assert world.trust_fallback_used is True
    # No government object was created or mutated by the fallback.
    assert world._authority_gov("Nowhere Town", "town") is None


def test_settlement_readers_agree_on_operative_vintage():
    world = _run(35)
    mig = world._find_obj("SettlementBackboneWorld")
    integ = world._find_obj("IntegrationWorld")
    traits = world._find_obj("PopulationTraitsWorld")
    sec = world._find_obj("SecurityForcesWorld")
    assert mig.settlement_grievance_by_town, "settlement must exist by day 35"
    for town, prev in mig.settlement_grievance_prev_by_town.items():
        # Integration pass-through == traits stored == prev vintage,
        # at the 4-decimal rounding town_grievance uses (traits
        # stores its grievance rounded to 4dp; integration stores
        # the full float, so it matches exactly).
        assert integ.settlement_grievance_by_town[town] == prev
        stored = {getattr(tr, "town", None): float(getattr(tr, "grievance", 0.0))
                  for tr in traits.traits.values()}
        assert round(stored[town], 4) == round(prev, 4)
        # Security hook == current measured dict (next day's vintage).
        assert sec.settlement_grievance_by_town[town] == \
            mig.settlement_grievance_by_town[town]
        # The deleted proxy can never produce this: no 0.50 baseline.
        assert integ.settlement_grievance_fallback_used[town] is False


def test_zero_pressure_settlement_reads_zero_not_half():
    # Direct unit check of the deleted proxy: integration with an
    # empty hook and no gov reads 0.0 flagged, not 0.50 + shares.
    from world_sim.integration import IntegrationWorld
    world = IntegrationWorld(seed=20261024)
    world.step()
    for town, value in world.settlement_grievance_by_town.items():
        assert 0.0 <= value <= 1.0
        # Standalone integration has no migration layer, so every
        # non-backbone entry is the labelled fallback -- and no
        # entry carries the old 0.50 baseline.
        if town not in (TOWN_IRON, TOWN_GRAIN, TOWN_TIMBER):
            assert value == 0.0
            assert world.settlement_grievance_fallback_used[town] is True


def test_75_day_validate_and_trust_remeasurement():
    world = _run(75)
    valid, checks, gaps = world.validate()
    assert valid is True
    assert gaps == []
    assert any("grievance three-reader equality" in c for c in checks)
    # Trust re-measurement on the audited chain: identical to the
    # trust builder's day-75 snapshot for every government.
    from world_sim.governments import trust_state
    govw = world._find_obj("GovernmentsWorld")
    # BUREAUCRACY UPDATE (D8 step 7, Class R, 2026-10-26):
    # the timber town 0.30 -> 0.25 and the grain town 0.15 -> 0.10: each
    # town stagnated once in this chain, and stagnation cuts
    # trust 0.05 once. All other governments unchanged, and
    # the trust state machine itself is untouched (frozen
    # states still frozen, clean states still clean).
    # POPULATION-REFRESH RE-BASELINE (2026-10-27):
    # the iron county 0.0 -> 0.03, the timber town
    # 0.25 -> 0.10. Refreshed populations re-roll the
    # stagnation/trust trajectory; the trust state machine
    # itself is untouched (frozen states still frozen,
    # clean states still clean).
    # SCRUB RE-BASELINE (2026-11-05): the scrub renamed the
    # towns, md5(name) draws moved, and the stagnation/trust
    # trajectory re-rolled: iron county 0.03 -> 0.02, grain
    # county 0.30 -> 0.15, state 0.65 -> 0.60, timber town
    # 0.10 -> 0.25, iron town 0.46 -> 0.31, grain town
    # 0.10 -> 0.25. Country 0.65 unchanged. The trust state
    # machine itself is untouched (frozen states still frozen,
    # clean states still clean).
    # TC1 RE-BASELINE (2026-11-13, SE-panel ruling register 2845-2887 Q1):
    # state 0.60 -> 0.65, timber town (Corshire) 0.25 -> 0.30, grain town
    # (Wenland) 0.25 -> 0.30. The frozen-op economy re-rolls the
    # stagnation/trust trajectory: the state and the timber/grain towns
    # each take one fewer 0.05 stagnation cut. The trust state machine is
    # untouched (frozen states still frozen, clean states still clean).
    expected = {
        FIRST_ENTRY.government_id: (0.65, "clean"),
        COUNTY_IRON_ID: (0.02, "frozen"),
        COUNTY_GRAIN_ID: (0.15, "frozen"),
        STATE_ID: (0.65, "clean"),
        f"town_{TOWN_TIMBER.lower()}": (0.30, "frozen"),
        f"town_{TOWN_IRON.lower()}": (0.31, "frozen"),
        f"town_{TOWN_GRAIN.lower()}": (0.30, "frozen"),
    }
    for gid, (trust, state) in expected.items():
        gov = govw.governments[gid]
        assert round(gov.trust, 4) == trust, gid
        assert trust_state(gov, govw.day) == state, gid
    tot = world.totals()
    # BUREAUCRACY UPDATE (D8 step 7, Class R, 2026-10-26):
    # bail 40/15 -> 44/14, prison 5 = 5 -> 4 = 4.  Queue delays
    # re-roll court timing (when charters decide, which cases
    # land where), so bail/prison counts move by a few cases --
    # the same re-roll class as the trust moves above, and the
    # register/security identity still holds exactly.
    # POPULATION-REFRESH RE-BASELINE (2026-10-27): bail
    # 44/14 -> 50/17, prison 4 = 4 -> 5 = 5. Same re-roll
    # class as the trust moves above; the register/security
    # identity still holds exactly.
    # SCRUB RE-BASELINE (2026-11-05): bail 50/17 -> 46/18,
    # prison 5 = 5 -> 6 = 6. Same re-roll class; the
    # register/security identity still holds exactly.
    # TC1 RE-BASELINE (2026-11-13, SE-panel ruling register 2845-2887 Q1):
    # bail 46/18 -> 40/13, prison 6 = 6 -> 3 = 3. Fewer court cases
    # (84 vs 105) mean fewer bail settings/postings and fewer prison
    # sentences; the register/security identity still holds exactly.
    assert tot["bail_set"] == 40.0 and tot["bail_posted"] == 13.0
    assert tot["register_prison"] == tot["security_prison"] == 3.0

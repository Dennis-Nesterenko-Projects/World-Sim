"""Fertility responding to measured conditions: factor directions,
bounds, combined clamp, hook, and wrapper non-breakage.  No existing
test file is modified by this file.
"""

from world_sim.demographics import TownCohorts
from world_sim.fertility import (
    COMBINED_CEILING,
    COMBINED_FLOOR,
    FACTOR_SPECS,
    FertilityWorld,
    combined_multiplier,
    compute_factors,
)


def _neutral_signals():
    return {name: spec[1] for name, spec in FACTOR_SPECS.items()}


def _worse_signals():
    # Bad-when-high signals at 1.0, good-when-high at 0.0.
    out = {}
    for name, spec in FACTOR_SPECS.items():
        out[name] = 0.0 if spec[4] == "up" else 1.0
    return out


def _better_signals():
    out = {}
    for name, spec in FACTOR_SPECS.items():
        out[name] = 1.0 if spec[4] == "up" else 0.0
    return out


def test_neutral_signals_give_all_ones():
    factors = compute_factors(_neutral_signals())
    assert all(v == 1.0 for v in factors.values())
    assert combined_multiplier(factors) == 1.0


def test_each_factor_worsening_never_raises_it():
    base = compute_factors(_neutral_signals())
    worse = compute_factors(_worse_signals())
    for name in FACTOR_SPECS:
        assert worse[name] <= base[name], name


def test_each_factor_improving_never_lowers_it():
    base = compute_factors(_neutral_signals())
    better = compute_factors(_better_signals())
    for name in FACTOR_SPECS:
        assert better[name] >= base[name], name


def test_bounds_hold_at_extremes():
    for signals in (_worse_signals(), _better_signals()):
        factors = compute_factors(signals)
        for name, (slope, neutral, lo, hi, _d) in FACTOR_SPECS.items():
            assert lo <= factors[name] <= hi, (name, factors[name])


def test_combined_clamped():
    assert combined_multiplier(compute_factors(_worse_signals())) >= COMBINED_FLOOR
    assert combined_multiplier(compute_factors(_better_signals())) <= COMBINED_CEILING
    # Forcing an extreme product through the clamp itself.
    assert combined_multiplier({k: 0.5 for k in FACTOR_SPECS}) == COMBINED_FLOOR
    assert combined_multiplier({k: 2.0 for k in FACTOR_SPECS}) == COMBINED_CEILING


def test_hook_scales_births_and_default_is_unchanged():
    tc = TownCohorts(name="Test")
    tc.counts = {"children": 100.0, "young_working": 1000.0,
                 "prime_working": 1000.0, "older_working": 500.0,
                 "elderly": 200.0}
    before = tc.births_total
    tc.step_day()
    base_births = tc.births_total - before
    assert base_births > 0
    tc2 = TownCohorts(name="Test")
    tc2.counts = dict(tc.counts)
    tc2.counts["children"] -= base_births  # undo tc's births for comparison
    tc2.fertility_multiplier = 0.5
    before2 = tc2.births_total
    tc2.step_day()
    # Second step_day also ages/deaths, so compare births added, not
    # totals: halved multiplier must give (nearly) halved births for
    # the same fertile band, modulo the ageing step between runs.
    # Instead, do the clean comparison: same counts, two multipliers.
    a = TownCohorts(name="A")
    a.counts = {"children": 100.0, "young_working": 1000.0,
                "prime_working": 1000.0, "older_working": 500.0,
                "elderly": 200.0}
    b = TownCohorts(name="B")
    b.counts = dict(a.counts)
    b.fertility_multiplier = 0.5
    a.step_day()
    b.step_day()
    assert abs(b.births_total - 0.5 * a.births_total) < 1e-9


def test_wrapper_runs_15_days_and_validates():
    world = FertilityWorld(seed=20261024)
    world.run(15)
    assert len(world.history) == 15
    assert all(COMBINED_FLOOR <= h.combined <= COMBINED_CEILING
               for h in world.history)
    passed, _checks, gaps = world.validate()
    assert passed and not gaps


def test_wrapper_births_differ_from_base_rate_but_do_not_explode():
    world = FertilityWorld(seed=20261024)
    world.run(15)
    actual = sum(h.births_today for h in world.history)
    counter = sum(h.counterfactual_births_today for h in world.history)
    assert actual > 0 and counter > 0
    # Combined multiplier is bounded, so actual must stay within
    # [0.70, 1.30] x counterfactual over the run.
    assert 0.70 * counter - 1e-6 <= actual <= 1.30 * counter + 1e-6


def test_new_settlement_keeps_default_multiplier_first_day():
    # G-H: a settlement created during a base step keeps the default
    # 1.0 for its first day and picks the multiplier up the next day.
    # Stub base spawns one cohort mid-step on day 1; the stub
    # DemographicsWorld is found by _find_obj on its type name.
    from types import SimpleNamespace

    class DemographicsWorld:
        def __init__(self):
            self.cohorts = {}
            self.settlement_cohorts = {}
            self.total_births = 0.0

    def _counts():
        return {"children": 100.0, "young_working": 1000.0,
                "prime_working": 1000.0, "older_working": 500.0,
                "elderly": 200.0}

    class StubBase:
        def __init__(self, demo):
            self.day = 0
            self.demo = demo
            self.cw = SimpleNamespace(ledgers={})
            self._spawned = False

        def step(self):
            self.day += 1
            if not self._spawned:
                spawned = TownCohorts(name="NewTown")
                spawned.counts = _counts()
                self.demo.settlement_cohorts["NewTown"] = spawned
                self._spawned = True
            cohorts = (list(self.demo.cohorts.values()) +
                       list(self.demo.settlement_cohorts.values()))
            for tc in cohorts:
                tc.step_day()
            self.demo.total_births = sum(tc.births_total for tc in cohorts)

        def totals(self):
            return {}

        def validate(self):
            return True, ["stub"], []

    demo = DemographicsWorld()
    old = TownCohorts(name="OldTown")
    old.counts = _counts()
    demo.cohorts["OldTown"] = old
    world = FertilityWorld(seed=20261024, base=StubBase(demo))
    world.step()
    spawned = demo.settlement_cohorts["NewTown"]
    assert spawned.fertility_multiplier == 1.0
    assert old.fertility_multiplier == world.history[0].combined
    world.step()
    assert spawned.fertility_multiplier == world.history[1].combined
    assert len(world.history) == 2
    passed, _checks, gaps = world.validate()
    assert passed and not gaps


def test_determinism_15_days():
    a = FertilityWorld(seed=20261024)
    a.run(15)
    b = FertilityWorld(seed=20261024)
    b.run(15)
    assert [(h.combined, round(h.births_today, 9)) for h in a.history] == \
           [(h.combined, round(h.births_today, 9)) for h in b.history]

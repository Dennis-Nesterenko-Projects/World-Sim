"""Population trait tracking layer: bounds, hooks, and real writes.

No operator-set dial is asserted anywhere here: traits are only
ever read after steps, never set to a chosen value by a test,
except for the hook-guard tests below, which set a HOOK dict
(the mechanism the trait layer uses) to prove the hook changes
a decision -- that is the trait layer's own wiring, not an
operator dial for a trait value.
"""
from world_sim.neutral_gen import (
    TOWN_GRAIN,
    TOWN_IRON,
    TOWN_TIMBER,
)

from world_sim.population_groups import EmergentGroupEngine, PopulationGroup
from world_sim.population_traits import PopulationTraitsWorld, clamp


def _world(days):
    w = PopulationTraitsWorld(seed=20261024)
    for _ in range(days):
        w.step()
    return w


def test_traits_bounded_and_present_per_town():
    w = _world(10)
    assert set(w.traits) >= {TOWN_IRON, TOWN_GRAIN, TOWN_TIMBER}
    for tr in w.traits.values():
        for key in ("competence", "learning_capacity", "reactivity",
                    "fear", "radicalisation_pressure", "grievance"):
            assert 0.0 <= getattr(tr, key) <= 1.0, (tr.town, key, getattr(tr, key))
        assert 1.0 <= tr.media_multiplier <= 1.75
        assert -0.10 <= tr.threshold_shift <= 0.0
        assert 0.0 <= tr.rescue_bonus <= 0.15


def test_group_formation_threshold_hook_changes_a_decision():
    # Default (no shift): effective grievance 0.54 is below 0.55.
    engine = EmergentGroupEngine()
    parent = PopulationGroup(entity_id="p1", name="Workers", size=100.0,
                             grievance=0.54, cohesion=0.70, location=TOWN_IRON)
    assert engine.evaluate(parent, 50.0, {"quota_push"}, day=1) is None
    # Trait shift -0.10 (fear 1, reactivity 0): threshold 0.45, forms.
    engine.threshold_shift_by_town[TOWN_IRON] = -0.10
    group = engine.evaluate(parent, 50.0, {"quota_push"}, day=2)
    assert group is not None
    assert group.effective_grievance() >= 0.45


def test_emergency_rescue_hook_changes_probability():
    w = _world(5)
    emerg = w.base._find_obj("EmergencyWorld")
    assert emerg is not None
    emerg.rescue_risk_bonus_by_town[TOWN_IRON] = 0.0
    base = emerg.incident_probability("rescue", TOWN_IRON)
    emerg.rescue_risk_bonus_by_town[TOWN_IRON] = 0.10
    assert emerg.incident_probability("rescue", TOWN_IRON) == clamp(base + 0.10, 0.0, 1.0)


def test_trait_wiring_sets_all_three_hooks_from_trait_state():
    w = _world(10)
    uw = w.base._find_obj("UnifiedWorld")
    media = w.base._find_obj("MediaWorld")
    emerg = w.base._find_obj("EmergencyWorld")
    assert uw is not None and media is not None and emerg is not None
    for town, tr in w.traits.items():
        # The trait world applies modifiers before each step; after
        # the last step the stored hook values are the previous
        # day's (one-day lag, by design), so refresh once and check
        # the hooks now match the current trait state exactly.
        w._apply_modifiers()
        assert uw.engine.threshold_shift_by_town[town] == tr.threshold_shift
        assert media.faction_delta_multiplier_by_town[town] == tr.media_multiplier
        assert emerg.rescue_risk_bonus_by_town[town] == tr.rescue_bonus


def test_permit_counter_matches_trait_stimulus_totals():
    w = _world(20)
    cw = w.cw
    approved = sum(d.get("approved", 0) for d in cw.permit_decisions_by_town.values())
    denied = sum(d.get("denied", 0) for d in cw.permit_decisions_by_town.values())
    assert approved > 0 and denied > 0
    assert w._stimulus_totals.get("permit_approved", 0) == approved
    assert w._stimulus_totals.get("permit_denied", 0) == denied


def test_competence_is_derived_and_rises_with_graduates():
    w = _world(40)
    # First primary graduation is day 33, so by day 40 at least one
    # backbone town has a positive skill index and competence.
    assert w.totals()["trait_competence_mean"] > 0.0
    assert w.totals()["trait_competence_max"] <= 1.0


def test_group_traits_derive_from_town_and_group_grievance():
    w = _world(20)
    assert len(w.group_traits) >= 1  # parent group, at minimum
    for gt in w.group_traits.values():
        assert 0.0 <= gt.radicalisation_pressure <= 1.0
        assert gt.fear == w.traits[gt.town].fear
        # Group radicalisation = town pressure + 0.5*(eff - 0.5), clamped.
        expected = clamp(w.traits[gt.town].radicalisation_pressure
                         + 0.50 * (gt.effective_grievance - 0.50), 0.0, 1.0)
        assert abs(gt.radicalisation_pressure - expected) < 0.001


def test_trait_determinism_and_validation():
    a = _world(20)
    b = _world(20)
    assert a.totals()["trait_fear_mean"] == b.totals()["trait_fear_mean"]
    assert a.totals()["trait_radicalisation_pressure_mean"] == \
        b.totals()["trait_radicalisation_pressure_mean"]
    passed, _checks, gaps = a.validate()
    assert passed, gaps


def test_security_totals_are_read_as_properties_not_methods():
    # Regression: security_forces totals are @property, not methods.
    # Calling them raised TypeError, which the old try/except turned
    # into 0, so deployment/oversight stimuli never fed traits.
    w = _world(75)
    sec = w._find("SecurityForcesWorld")
    assert sec is not None
    assert isinstance(sec.deployments_total, int)
    assert isinstance(sec.oversight_total, int)
    assert sec.deployments_total > 0
    assert w._prev_deployments == sec.deployments_total
    assert w._prev_oversight == sec.oversight_total


def test_no_radical_group_is_spawned_by_trait_layer():
    w = _world(20)
    # The trait layer tracks a continuous pressure score; it must
    # not resurrect the standalone security.py RadicalGroup type.
    from world_sim import security as _sec  # noqa: F401
    assert not any(type(g).__name__ == "RadicalGroup"
                   for g in w.group_traits.values())
    assert all(0.0 <= g.radicalisation_pressure <= 1.0
               for g in w.group_traits.values())

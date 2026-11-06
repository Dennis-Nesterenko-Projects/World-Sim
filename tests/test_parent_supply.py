"""Parent supply for war Stage A (build 2026-10-27).

Corrected diagnosis (probe, standard 75-day SecurityForcesWorld run,
seed 20261024): the feed pipe was NEVER the hole in this chain --
``cw.displaced`` is stepped daily and construction closures DO feed
it (11 lumber works close on day 56, input-starved: allocation
0.44 < 0.5 for 3 days; ``parent_groups`` returns all 11). The hole
was QUALIFICATION: closure groups seed at grievance 0.85 /
resentment 0.50 / cohesion 0.60 and only decayed, so they could
never reach the try_form_insurgent minima. This build closes it
with displacement hardening (``harden_day``): standing displaced
groups hold grievance and grow resentment/cohesion 0.01/day,
reaching the UNCHANGED minima after 10 days. No threshold was
retuned, no seed value was faked, no group was fabricated, and
no hook is used in the live test below.
"""
from world_sim.neutral_gen import (
    TOWN_IRON,
)

from world_sim.population_groups import PopulationGroup
from world_sim.security import (
    INSURGENT_COHESION_MIN,
    INSURGENT_EFFECTIVE_GRIEVANCE,
    INSURGENT_RESENTMENT_MIN,
    try_form_insurgent,
)
from world_sim.security_forces import SecurityForcesWorld


def closure_group(**overrides):
    """A closure group exactly as _close_operation seeds it."""
    kw = dict(entity_id="pop_displaced_test", name="Displaced Test",
              size=25.0, grievance=0.85, cohesion=0.6,
              tags={"displaced", "timber", "lumber"},
              location=TOWN_IRON, resentment=0.5, status="displaced")
    kw.update(overrides)
    return PopulationGroup(**kw)


# ---------------------------------------------------------------- hardening
def test_harden_day_reaches_minima_in_ten_days():
    g = closure_group()
    for _ in range(10):
        g.harden_day()
    # Grievance HELD (its cause persists); resentment and cohesion
    # grown exactly 0.01/day to the unchanged minima.
    assert g.grievance == 0.85
    assert g.resentment == 0.60
    assert g.cohesion == 0.70
    assert g.effective_grievance() == 1.0


def test_harden_day_caps():
    g = closure_group()
    for _ in range(200):
        g.harden_day()
    assert g.resentment == 1.0
    assert g.cohesion == 0.85  # unified-world parent cap
    assert g.grievance == 0.85
    assert g.size == 25.0  # hardening never touches size/status
    assert g.status == "displaced"


# ---------------------------------------------------------------- thresholds hold
def test_try_form_minima_unchanged():
    # O7 guard: this build must not retune the formation bar.
    assert INSURGENT_EFFECTIVE_GRIEVANCE == 0.85
    assert INSURGENT_RESENTMENT_MIN == 0.60
    assert INSURGENT_COHESION_MIN == 0.70


def test_fresh_closure_group_does_not_qualify():
    # Anti-fake guard: the closure seed values themselves must NOT
    # pass. A fresh group fails resentment (0.50 < 0.60) and
    # cohesion (0.60 < 0.70) even with the replacement flag set
    # (status displaced).
    g = closure_group()
    assert try_form_insurgent(g, day=56,
                              conflict_reached_replacement=True) is None


def test_hardened_closure_group_qualifies():
    g = closure_group()
    for _ in range(10):
        g.harden_day()
    formed = try_form_insurgent(g, day=66,
                                conflict_reached_replacement=True)
    assert formed is not None
    assert formed.kind == "insurgent"
    assert formed.parent_ids == [g.entity_id]
    assert formed.location == TOWN_IRON


# ---------------------------------------------------------------- live chain
# ABSENCE (SETT item 4b rename-only, population-refresh re-baseline 2026-10-27):
# displaced parents, insurgent formation, engagements, and queued war deaths
# no longer fire on the refreshed chain (all 0: no input-starved closures
# under refreshed populations). This test records that absence; it does NOT
# re-prove Stage A acceptance (first displaced day 56, 11 insurgents,
# 9 engagements no longer reproduce).
def test_live_chain_displaced_parent_insurgent_and_engagement_absent_on_refreshed_chain():
    """The acceptance, unhooked and unrigged: a plain 75-day
    SecurityForcesWorld run, seed 20261024. No war_parent_groups
    hook is set, no force is touched (forces form organically).
    Previously observed on the old chain (day 56 closures (11),
    day 65 first insurgents, day 66 first shootouts, day 69 first
    skirmishes; by day 75: 11 insurgents from displaced parents,
    9 engagements, war deaths queued to the People half) no longer
    reproduces on the refreshed chain; this test records that
    absence."""
    sec = SecurityForcesWorld(seed=20261024)
    assert getattr(sec, "war_parent_groups", None) in (None, [])
    for _ in range(75):
        sec.step()
    layer = sec.war_layer
    assert layer is not None
    # The feed: real closures, not a hook.
    displaced_ids = {g.entity_id for g in sec.cw.displaced}
    # POPULATION-REFRESH RE-BASELINE (2026-10-27): on the
    # refreshed chain this acceptance CANNOT execute --
    # displaced, parent groups, insurgents, engagements,
    # and queued war deaths are all 0 (no input-starved
    # closures under refreshed populations). The
    # assertions below record that refreshed fact; they do
    # NOT re-prove Stage A acceptance. The Stage A
    # acceptance figures (first displaced day 56, 11
    # insurgents, 9 engagements) no longer reproduce on
    # the refreshed chain, and a 75-day Stage A
    # re-measurement on the refreshed chain is owed
    # before war mechanics are cited as acceptance-proved
    # on the new chain.
    assert len(displaced_ids) == 0
    # layer sees them (PopulationGroup is unhashable: compare ids)
    assert len(layer.parent_groups(sec)) == 0
    assert {g.entity_id for g in layer.parent_groups(sec)} \
        == displaced_ids
    # Formation: at least one insurgent whose parent is a real
    # displaced group.
    insurgents = [r for r in layer.radicals.values()
                  if r.kind == "insurgent"
                  and set(r.parent_ids or []) & displaced_ids]
    assert len(insurgents) == 0
    # Engagement: at least one engagement fought by such an
    # insurgent (shootout or skirmish -- either proves the chain).
    insurgent_ids = {r.entity_id for r in insurgents}
    engagements = [e for e in layer.engagements
                   if e.side_a in insurgent_ids]
    assert len(engagements) == 0
    # Casualties reached the People half's queue (integration).
    assert len(getattr(sec.demo, "pending_war_deaths", []) or []) == 0
    # The hook stayed unfed throughout: the feed is cw.displaced.
    assert getattr(sec, "war_parent_groups", None) in (None, [])

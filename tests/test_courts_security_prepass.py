"""Tests for optimisation Tier A item 8: courts + security per-method
pre-pass indexes.

The pre-passes are method locals, never persistent state, so there is
no checkpoint/pickle behaviour to test. What these tests pin is the
exactness that makes the pre-passes safe:

- _hear_cases assigns by first-match jurisdiction, with the fallback
  as the highest operating court.
- A court going stagnant mid-method changes the lookup for later
  courts, so the lookup is rebuilt per court iteration, not once
  per method (a method-start map would fail this test).
- _update_protos counts filed + appealed (not decided) disputes and
  takes the dominant kind over disputes of every status in town.
- _advance_cases finds a police force regardless of status, while
  _import_backbone_crimes requires an operating force.
- _decide_case still recounts open disputes live (safer variant):
  covered by the gate pilot's full decision sequence, not faked here.
"""
from world_sim.neutral_gen import (
    TOWN_IRON,
)

from types import SimpleNamespace

from world_sim.courts import Court, JusticeWorld, Dispute, jurisdiction_for_claim
from world_sim.security_forces import (
    Prison,
    SecurityCase,
    SecurityForcesWorld,
)


def _court(entity_id, town, jurisdiction, staff=10.0, legitimacy=0.65):
    return Court(
        entity_id=entity_id, town=town, jurisdiction=jurisdiction,
        name=f"{jurisdiction} court {town} {entity_id}", status="operating",
        charter_day=1, formed_day=1, staff=staff, legitimacy=legitimacy)


def _dispute(entity_id, town, claim, filed_day, is_white_collar=False):
    return Dispute(
        entity_id=entity_id, kind="contract", town=town,
        plaintiff="Alice", defendant="Bob",
        plaintiff_sector="Retail", defendant_sector="Retail",
        claim=claim, cause="test", filed_day=filed_day, merit=0.5,
        is_white_collar=is_white_collar)


def test_hear_cases_assigns_by_first_match_jurisdiction():
    world = JusticeWorld(seed=20261024)
    world.day = 10
    town_court = _court("court_town", TOWN_IRON, "town")
    county_court = _court("court_county", TOWN_IRON, "county")
    state_court = _court("court_state", TOWN_IRON, "state")
    world.courts = [town_court, county_court, state_court]
    small = _dispute("d_small", TOWN_IRON, 500.0, filed_day=10)
    mid = _dispute("d_mid", TOWN_IRON, 5000.0, filed_day=10)
    big = _dispute("d_big", TOWN_IRON, 20000.0, filed_day=10)
    world.disputes = [small, mid, big]
    world._hear_cases()
    assert small.court_id == "court_town"
    assert mid.court_id == "court_county"
    assert big.court_id == "court_state"
    # Sanity: the assignment matches the live lookup, not just the test's
    # expectation table.
    assert world._court_for(jurisdiction_for_claim(500.0), TOWN_IRON).entity_id == "court_town"
    assert world._court_for(jurisdiction_for_claim(5000.0), TOWN_IRON).entity_id == "court_county"
    assert world._court_for(jurisdiction_for_claim(20000.0), TOWN_IRON).entity_id == "court_state"


def test_hear_cases_fallback_uses_highest_operating_court():
    world = JusticeWorld(seed=20261024)
    world.day = 10
    state_court = _court("court_state", TOWN_IRON, "state")
    world.courts = [state_court]
    # Small claim: town jurisdiction, no town court -> fallback after
    # 5 waiting days, but not yet dismissed (20 days).
    old = _dispute("d_old", TOWN_IRON, 500.0, filed_day=4)
    world.disputes = [old]
    world._hear_cases()
    assert old.court_id == "court_state"


def test_stagnation_rebuilds_lookup_for_later_courts():
    """A method-start _court_for map would fail this test: court A
    stagnates at the end of its own iteration, so court B must become
    the target for the dispute A could not hear."""
    world = JusticeWorld(seed=20261024)
    world.day = 10
    # A: capacity 2 (staff 1 x 2 cases/staff/day), legitimacy below the
    # failure threshold, so it stagnates after its iteration.
    court_a = _court("court_a", TOWN_IRON, "town", staff=1.0, legitimacy=0.10)
    court_b = _court("court_b", TOWN_IRON, "town", staff=10.0)
    world.courts = [court_a, court_b]
    disputes = [_dispute(f"d_{i}", TOWN_IRON, 500.0, filed_day=10)
                for i in range(3)]
    world.disputes = disputes
    world._hear_cases()
    assert court_a.status == "stagnant"
    heard_by_a = [d for d in disputes if d.court_id == "court_a"]
    heard_by_b = [d for d in disputes if d.court_id == "court_b"]
    assert len(heard_by_a) == 2
    assert len(heard_by_b) == 1


def test_update_protos_counts_filed_and_appealed_not_decided():
    world = JusticeWorld(seed=20261024)
    world.day = 10
    world.cw.operations = {
        f"op_{i}": SimpleNamespace(town=TOWN_IRON,
                                   kind="enterprise")
        for i in range(5)
    }
    disputes = []
    for i in range(3):
        d = _dispute(f"d_filed_{i}", TOWN_IRON, 500.0, filed_day=10)
        d.status = "filed"
        disputes.append(d)
    appealed = _dispute("d_appealed", TOWN_IRON, 500.0, filed_day=10)
    appealed.status = "appealed"
    disputes.append(appealed)
    decided = _dispute("d_decided", TOWN_IRON, 500.0, filed_day=10)
    decided.status = "decided"
    disputes.append(decided)
    # Dominant kind over every status in town: contract 4 (filed x3 +
    # appealed) vs loan 1 (decided) -> contract, with the decided
    # dispute counted for kind but not for unresolved.
    decided.kind = "loan"
    world.disputes = disputes
    world._update_protos()
    proto = world.protos.get((TOWN_IRON, "town"))
    assert proto is not None
    assert proto.unresolved == 4
    assert proto.cause == "contract"
    assert proto.active_days == 1


def test_advance_cases_police_lookup_has_no_status_filter():
    world = SecurityForcesWorld(seed=20261024)
    force = world._form_force("police", TOWN_IRON)
    force.status = "distressed"  # not operating: _advance_cases must still find it
    force.trained = 40.0
    case = SecurityCase(case_id="case_0001", town=TOWN_IRON,
                        kind="petty_crime", source="patrol", filed_day=1,
                        stage_day=1)
    world.cases[case.case_id] = case
    world.day = 2
    world._advance_cases()
    assert case.stage == "investigation"


def test_import_backbone_crimes_requires_operating_force():
    world = SecurityForcesWorld(seed=20261024)
    force = world._form_force("police", TOWN_IRON)
    force.status = "building"  # not operating: dispute must NOT import yet
    dispute = SimpleNamespace(entity_id="d_1", town=TOWN_IRON,
                              kind="petty_crime", is_crime=True)
    world.comp = SimpleNamespace(base=SimpleNamespace(disputes=[dispute]))
    world.day = 5
    world._import_backbone_crimes()
    assert world.cases == {}
    assert "d_1" not in world._imported_dispute_ids
    force.status = "operating"
    world._import_backbone_crimes()
    assert len(world.cases) == 1
    imported = next(iter(world.cases.values()))
    assert imported.backbone_dispute_id == "d_1"
    # Second import is a no-op (already imported).
    world._import_backbone_crimes()
    assert len(world.cases) == 1


def test_advance_cases_releases_via_first_prison_in_town():
    world = SecurityForcesWorld(seed=20261024)
    force = world._form_force("police", TOWN_IRON)
    force.status = "operating"
    # _form_force already creates the town's (first) prison; a second
    # prison must NOT receive the release (first-wins, like next()).
    prison = next(p for p in world.prisons.values() if p.town == TOWN_IRON)
    prison.admissions = 1
    late_prison = Prison(prison_id="prison_late", force_id=force.force_id,
                         town=TOWN_IRON, capacity=100.0)
    world.prisons[late_prison.prison_id] = late_prison
    case = SecurityCase(case_id="case_0001", town=TOWN_IRON,
                        kind="petty_crime", source="patrol", filed_day=1,
                        stage="prison", stage_day=1, sentence_days=5,
                        release_day=6, outcome="convicted")
    world.cases[case.case_id] = case
    world.day = 6
    world._advance_cases()
    assert case.stage == "closed"
    assert case.outcome == "released"
    assert prison.releases == 1
    assert late_prison.releases == 0

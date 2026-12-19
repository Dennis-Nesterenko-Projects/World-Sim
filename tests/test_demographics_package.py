"""Tests for the demographic package (ranks 3, 4, 5)."""
from world_sim.neutral_gen import (
    TOWN_IRON,
)

import pickle

import world_sim.demographics as demo_mod
from world_sim.demographics import COHORTS, INITIAL_SHARES, TownCohorts
from world_sim.demographics_package import DemographicsPackageWorld
from world_sim.education import EducationWorld
from world_sim.families import FamiliesWorld


def _town(total=10000.0):
    tc = TownCohorts(name="TestTown")
    for cohort in COHORTS:
        tc.counts[cohort] = total * INITIAL_SHARES[cohort]
    return tc


def test_fertile_births_not_total_births():
    # At initial shares, fertile = 0.50 of total, so fertile
    # births at 0.024/fertile/year equal old crude births at
    # 0.012/total/year on day 1, then diverge with ageing.
    tc = _town()
    before = tc.total
    flows = tc.step_day()
    fertile = before * 0.50
    expected = fertile * 0.024 / 360.0
    # Ageing/deaths move the fertile stock slightly before
    # births are computed, so allow 1% tolerance.
    assert flows["births"] == __import__("pytest").approx(expected, rel=0.01)
    assert flows["births"] > 0


def test_fertile_births_suppressed_by_crude_rate_patch():
    old = demo_mod.BIRTH_RATE_ANNUAL
    demo_mod.BIRTH_RATE_ANNUAL = 0.0
    try:
        tc = _town()
        flows = tc.step_day()
        assert flows["births"] == 0.0
    finally:
        demo_mod.BIRTH_RATE_ANNUAL = old


def test_migration_with_origin_mix_seeds_new_place_at_origin():
    tc = TownCohorts(name="NewTown")
    origin = {"children": 0.10, "young_working": 0.30, "prime_working": 0.30,
              "older_working": 0.15, "elderly": 0.15}
    moved = tc.apply_migration_with_mix(400.0, origin)
    assert moved == 400.0
    for cohort, share in origin.items():
        assert tc.counts[cohort] / tc.total == __import__("pytest").approx(share)
    # Arrivals to an existing place shift the mix toward origin.
    tc2 = _town(1000.0)
    before_shares = {c: tc2.counts[c] / tc2.total for c in COHORTS}
    tc2.apply_migration_with_mix(100.0, origin)
    assert tc2.total == __import__("pytest").approx(1100.0)
    assert tc2.counts["children"] / tc2.total < before_shares["children"]
    assert tc2.counts["young_working"] / tc2.total > before_shares["young_working"]


def test_unique_enrolment_no_regraduation():
    w = EducationWorld(seed=20261024).run(75)
    tot = w.totals()
    # Identity: enrolled + graduates == enrolled cum (unique).
    assert abs(tot["enrolled"] + tot["graduates"] - tot["enrolled_cum"]) < 1.0
    # Old inflation: 13,544 enrolled cum / 8,443 graduates in
    # 75 days against ~5,940 children.  Unique enrolment
    # must be far below the old enrolled cum, and graduates
    # must not exceed enrolled cum.
    assert tot["graduates"] <= tot["enrolled_cum"] + 1.0
    assert tot["enrolled_cum"] < 10000.0
    # Capacity expanded at least once (persistent unplaced
    # demand is the expansion trigger).
    assert tot["expansions"] >= 1
    assert tot["expansion_spend"] > 0


def test_capacity_history_recorded():
    w = EducationWorld(seed=20261024).run(75)
    expanded = [s for s in w.schools.values() if s.expansions_cum >= 1]
    assert expanded, "no school expanded in 75 days"
    for school in expanded:
        assert len(school.capacity_history) >= 2
        assert school.capacity_history[-1][1] == school.capacity


def test_package_world_75_days_no_term_successions():
    w = DemographicsPackageWorld(seed=20261024)
    for day in range(1, 76):
        if day == 22:
            w.cw.towns[TOWN_IRON].resources["coal"] = 100
        w.step()
    counts = w.succession_counts_by_trigger()
    assert counts["ageing_retirement"] >= 1, counts
    assert counts["ageing_death"] == 0
    fam = w._find_obj("FamiliesWorld")
    assert not any("headship term" in r for f in fam.families.values()
                   for r in f.succession_history)
    passed, _checks, gaps = w.validate()
    assert passed, gaps


def test_settlement_seed_mix_recorded_and_drift_is_real():
    # A settlement cohort records its formation-day origin
    # mix; the package deviation is measured against that
    # seed, not against the origins' current mix (which
    # drifts in step and used to read 1.4e-16 after 75
    # days of real drift).
    w = DemographicsPackageWorld(seed=20261024)
    for day in range(1, 76):
        if day == 22:
            w.cw.towns[TOWN_IRON].resources["coal"] = 100
        w.step()
    demo = w._find_obj("DemographicsWorld")
    assert demo.settlement_cohorts, "no settlement formed in 75 days"
    for name, tc in demo.settlement_cohorts.items():
        assert tc.seed_mix, f"no seed mix recorded for {name}"
        assert abs(sum(tc.seed_mix.values()) - 1.0) < 1e-9
        # L3a: founders are age-selected, so the seed mix is
        # younger than initial shares by mechanism, not near them.
        young = tc.seed_mix["young_working"] + tc.seed_mix["prime_working"]
        assert young > INITIAL_SHARES["young_working"] + INITIAL_SHARES["prime_working"]
        assert tc.seed_mix["elderly"] < INITIAL_SHARES["elderly"]
    dev = w.settlement_origin_deviation()
    assert dev, "no deviation reported"
    # Real drift over ~46 days since formation: small
    # but nonzero (the old current-origin comparison
    # read 1.4e-16 here, which hid the drift).
    for name, d in dev.items():
        assert 0.0 < d < 0.05, (name, d)


def test_package_walk_finds_all_four_layers():
    # Regression: a base-only walk silently returned None
    # for FamiliesWorld (held as .fam), so ageing
    # retirements no-opped every day and the 75-day test
    # showed 0 retirements.  All four layers must resolve.
    w = DemographicsPackageWorld(seed=20261024)
    for name in ("DemographicsWorld", "EducationWorld",
                 "FamiliesWorld", "IntegrationWorld"):
        assert w._find_obj(name) is not None, name


def test_package_determinism_and_pickle():
    a = DemographicsPackageWorld(seed=20261024).run(20)
    b = DemographicsPackageWorld(seed=20261024).run(20)
    assert a.totals() == b.totals()
    blob = pickle.dumps(a)
    c = pickle.loads(blob)
    assert c.totals() == a.totals()


def test_member_churn_and_dissolve_and_merge_forced():
    w = FamiliesWorld(seed=20261024)
    for _ in range(10):
        w.step()
    fam = next(iter(w.families.values()))
    # Force a kin below the leave threshold; churn moves
    # them to another family in the same town (if any).
    kin = next(m for m in fam.members if m.person_id != fam.head_person_id)
    kin.relationship = 0.10
    before_leaves = w.member_leaves
    w._member_churn()
    assert w.member_leaves > before_leaves
    assert kin not in fam.members
    # Force dissolution: 1 member, no office, no holdings.
    victim = next(f for f in w.families.values() if len(f.members) > 1)
    victim.members = [victim.members[0]]
    victim.office = ""
    victim.office_gov_id = ""
    victim.controls = []
    # Remove any share holdings for this family.
    for listing in w.base.listings:
        held = w.base.holdings.get(listing.ticker, {})
        held.pop(f"FAM:{victim.entity_id}", None)
    before = w.families_dissolved
    w._dissolve_and_merge()
    assert w.families_dissolved > before
    assert victim.entity_id not in w.families


def test_kin_alienation_and_home_closure_triggers_forced():
    # These triggers did not fire in the 360-day
    # diagnostic (relationships drift slowly; home
    # closures are rare), so they are proved by forcing
    # the condition, not by waiting for a run to hit them.
    w = FamiliesWorld(seed=20261024)
    for _ in range(10):
        w.step()
    # Kin alienation: all non-head kin below 0.50, head
    # fresh so the backstop cannot fire first.
    fam = next(f for f in w.families.values() if len(f.members) > 1)
    fam.head_since_day = w.day
    for m in fam.members:
        if m.person_id != fam.head_person_id:
            m.relationship = 0.40
    before = len(fam.succession_history)
    w._step_families()
    assert len(fam.succession_history) > before
    assert "kin alienation" in fam.succession_history[-1]
    # Home-company closure: give a second family a home
    # company (pop families with one take longer than 10
    # days to form, so the link is set directly for this
    # forced test), then close that company.
    fam2 = next((f for f in w.families.values()
                 if f.entity_id != fam.entity_id
                 and len(f.members) > 1), None)
    assert fam2 is not None, "no second multi-member family"
    home = next(c for c in w.registry.companies.values()
                if c.status == "operating")
    fam2.home_company_id = home.entity_id
    home.status = "closed"
    fam2.head_since_day = w.day
    before2 = len(fam2.succession_history)
    w._step_families()
    assert len(fam2.succession_history) > before2
    assert "home company closed" in fam2.succession_history[-1]


def test_approval_inherited_not_reset():
    w = FamiliesWorld(seed=20261024)
    for _ in range(10):
        w.step()
    fam = next((f for f in w.families.values() if f.office), None)
    assert fam is not None, "no office family in 10 days"
    gov = w.gov.governments.get(fam.office_gov_id)
    assert gov is not None
    old_approval = float(gov.holder.approval)
    heir = max((m for m in fam.members if m.person_id != fam.head_person_id),
               key=lambda m: m.relationship)
    heir.relationship = 0.90
    w._succeed(fam, "test succession")
    expected = max(0.0, min(1.0, 0.5 * old_approval + 0.5 * 0.90))
    assert float(gov.holder.approval) == __import__("pytest").approx(expected)
    assert float(gov.holder.approval) != 0.60 or expected == 0.60


def test_founder_drifts_after_succession():
    from world_sim.communication import DelayedSignal
    w = FamiliesWorld(seed=20261024)
    for _ in range(10):
        w.step()
    fam = next(iter(w.families.values()))
    founder = next(m for m in fam.members
                   if m.person_id == fam.founder_person_id)
    # Make the founder a non-head member by succeeding.
    # The founder is usually members[0]; old code drifted
    # members[1:] only, so a founder at index 0 never
    # drifted after succession.  New code drifts by
    # person_id, excluding only the current head.
    if founder.person_id == fam.head_person_id:
        w._succeed(fam, "test succession")
    assert founder.person_id != fam.head_person_id
    before = founder.relationship
    # Deliver a faction signal with value 0.0 for the
    # family's town on the next step day: drift is
    # (0.0 - 0.5) * 0.01 = -0.005 for non-head members.
    # comm.step is neutralised for this one step so no
    # real signal delivered the same day can overwrite
    # ours (the drift loop keeps the LAST signal per town).
    next_day = w.day + 1
    orig_comm_step = w.comm.step
    w.comm.step = lambda day: None
    try:
        w.comm.signals_delivered.append(DelayedSignal(
            day_sent=w.day, day_delivered=next_day,
            from_town=fam.town, to_town=fam.town,
            kind="faction", value=0.0))
        w.step()
    finally:
        w.comm.step = orig_comm_step
    assert w.day == next_day
    assert founder.relationship == __import__("pytest").approx(
        max(0.0, before - 0.005))

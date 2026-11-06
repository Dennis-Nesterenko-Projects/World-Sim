"""Tests for world_sim/innovation.py — R&D labs, projects, patents."""
from world_sim.neutral_gen import (
    TOWN_GRAIN,
    TOWN_IRON,
    TOWN_TIMBER,
)

from world_sim.innovation import (
    BRANCHES, Lab, Patent, Project, InnovationWorld, md5_offset,
)


def _world(days=10):
    world = InnovationWorld(seed=20261024)
    world.run(days)
    return world


def test_formation_and_budget_identity():
    world = _world(10)
    for town in (TOWN_IRON, TOWN_GRAIN, TOWN_TIMBER):
        assert any(l.town == town for l in world.labs.values())
    for lab in world.labs.values():
        assert lab.cash_identity_ok(), lab.lab_id
    assert world.totals()["labs_operating"] >= 3


def test_researcher_pipeline():
    world = _world(3)
    lab = next(l for l in world.labs.values() if l.town == TOWN_IRON)
    assert lab.status == "operating"
    assert lab.researchers_trained == 0.0
    world2 = _world(15)
    lab2 = next(l for l in world2.labs.values() if l.town == TOWN_IRON)
    assert lab2.researchers_graduates > 0
    assert lab2.researchers_trained > 0


def test_project_progress_and_breakthrough_rule():
    world = _world(10)
    lab = next(l for l in world.labs.values() if l.town == TOWN_IRON)
    lab.researchers_trained = lab.researchers_target
    lab.researchers_graduates = int(lab.researchers_target)
    lab.researchers_quality_total = lab.researchers_graduates * 0.9
    proj = Project(project_id="proj_x", lab_id=lab.lab_id, town=TOWN_IRON,
                   branch="health", progress=29.0)
    world.projects[proj.project_id] = proj
    world._complete_project(lab, proj)
    assert proj.outcome == "breakthrough"
    assert len(world.patents) == 1
    # Low effectiveness -> incremental, no patent.
    lab2 = Lab(lab_id="lab_low", town=TOWN_GRAIN, status="operating",
               researchers_trained=1.0, researchers_target=4.0,
               researchers_graduates=1, researchers_quality_total=0.9)
    proj2 = Project(project_id="proj_y", lab_id="lab_low", town=TOWN_GRAIN,
                    branch="health", progress=30.0)
    world.projects[proj2.project_id] = proj2
    world._complete_project(lab2, proj2)
    assert proj2.outcome in ("incremental", "failure")
    assert proj2.outcome != "breakthrough"


def test_incremental_outcome():
    # Effectiveness 0.50 * 0.90 = 0.45: in [0.35, 0.60) -> incremental,
    # and an incremental result files no patent.
    world = _world(10)
    lab = Lab(lab_id="lab_inc", town=TOWN_GRAIN, status="operating",
              researchers_trained=2.0, researchers_target=4.0,
              researchers_graduates=2, researchers_quality_total=1.8)
    proj = Project(project_id="proj_inc", lab_id="lab_inc", town=TOWN_GRAIN,
                   branch="transport", progress=30.0)
    world.projects[proj.project_id] = proj
    before = len(world.patents)
    world._complete_project(lab, proj)
    assert proj.outcome == "incremental"
    assert len(world.patents) == before


def test_patent_grant_reject_rule():
    world = _world(10)
    lab = next(l for l in world.labs.values() if l.town == TOWN_IRON)
    patent = Patent(patent_id="pat_rule", lab_id=lab.lab_id, town=TOWN_IRON,
                    branch="health", novelty=0.90,
                    examination_days_remaining=1)
    world.patents[patent.patent_id] = patent
    world._advance_lab(lab)
    assert patent.status == "granted"
    assert patent.granted_day is not None
    patent2 = Patent(patent_id="pat_rule2", lab_id=lab.lab_id,
                     town=TOWN_IRON, branch="health", novelty=0.05,
                     examination_days_remaining=1)
    world.patents[patent2.patent_id] = patent2
    world._advance_lab(lab)
    assert patent2.status == "rejected"


def test_licensing_royalty_identity():
    world = _world(10)
    lab = next(l for l in world.labs.values() if l.town == TOWN_IRON)
    patent = Patent(patent_id="pat_lic", lab_id=lab.lab_id, town=TOWN_IRON,
                    branch="health", status="granted", term_remaining=5)
    world.patents[patent.patent_id] = patent
    before = patent.royalties_total
    world._advance_lab(lab)
    assert patent.royalties_total == before + 1.50
    assert lab.cash_identity_ok(), lab.lab_id
    assert abs(sum(p.royalties_total for p in world.patents.values())
               - sum(l.licensing_total for l in world.labs.values())) <= 1.0


def test_productivity_effect_and_cap():
    world = _world(10)
    assert world.productivity_by_town[TOWN_IRON] == 1.0
    lab = next(l for l in world.labs.values() if l.town == TOWN_IRON)
    for i in range(12):
        world.patents[f"pat_cap{i}"] = Patent(
            patent_id=f"pat_cap{i}", lab_id=lab.lab_id, town=TOWN_IRON,
            branch="health", status="granted")
    world._update_productivity()
    assert world.productivity_by_town[TOWN_IRON] == 1.20


def test_distress_closure():
    world = _world(10)
    lab = next(l for l in world.labs.values() if l.town == TOWN_IRON)
    lab.cash = -100.0
    lab.distress_days = 9
    lab.researchers_trained = 0.0
    world._advance_lab(lab)
    assert lab.status == "closed"


def test_branch_cycling():
    world = _world(10)
    lab = next(l for l in world.labs.values() if l.town == TOWN_IRON)
    # The lab already started one project during the run, so the
    # next project is whatever branch follows in the cycle — the
    # check is that consecutive projects differ and follow the
    # BRANCHES order, not that a mid-run lab starts at branch 0.
    first = world._start_project(lab)
    idx = BRANCHES.index(first.branch)
    world._complete_project(lab, first)
    second = world._start_project(lab)
    assert second.branch == BRANCHES[(idx + 1) % len(BRANCHES)]
    assert second.branch != first.branch


def test_md5_determinism():
    a = _world(10)
    b = _world(10)
    assert a.totals() == b.totals()
    assert md5_offset("patent:1") == md5_offset("patent:1")


def test_full_world_validation():
    world = _world(10)
    passed, checks, gaps = world.validate()
    assert passed, gaps
    assert checks

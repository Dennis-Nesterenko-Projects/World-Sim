"""Optimisation Tier A item 3: innovation patents/projects index.

The index and incremental totals must return exactly the values a
full scan returns, on every day of a run, including after patent
grant/expiry and project completion. No existing test is modified.
"""
from world_sim.neutral_gen import (
    TOWN_GRAIN,
    TOWN_IRON,
)

import json
import os
import pickle
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from world_sim.innovation import (BRANCHES, InnovationWorld, Lab, Patent,
                                Project)

ROOT = os.path.join(os.path.dirname(__file__), "..")


def _full_scan_totals(world):
    """Patent/project totals recomputed from the raw dicts."""
    out = {}
    out["projects_started"] = float(len(world.projects))
    out["projects_completed"] = float(sum(
        1 for p in world.projects.values() if p.status == "completed"))
    out["projects_active"] = float(sum(
        1 for p in world.projects.values() if p.status == "active"))
    for outcome in ("breakthrough", "incremental", "failure"):
        out[f"projects_{outcome}"] = float(sum(
            1 for p in world.projects.values() if p.outcome == outcome))
    out["patents_filed"] = float(len(world.patents))
    for status in ("pending", "granted", "rejected", "expired"):
        out[f"patents_{status}"] = float(sum(
            1 for p in world.patents.values() if p.status == status))
    out["licensing_total"] = float(sum(
        p.royalties_total for p in world.patents.values()))
    for branch in BRANCHES:
        out[f"breakthroughs_{branch}"] = float(sum(
            1 for p in world.projects.values()
            if p.branch == branch and p.outcome == "breakthrough"))
    return out


def _check_totals(world):
    totals = world.totals()
    expected = _full_scan_totals(world)
    for key, value in expected.items():
        assert totals[key] == value, (key, totals[key], value)


def test_index_matches_full_scan_and_totals_every_day():
    world = InnovationWorld(seed=20261024)
    for _ in range(75):
        world.step()
        # Per-lab lists: exactly the filtered full scan, in order.
        for lab_id, lst in world._patents_by_lab.items():
            expected = [p for p in world.patents.values()
                        if p.lab_id == lab_id]
            assert lst == expected
            assert all(p is q for p, q in zip(lst, expected))
        # Active-project dict: exactly the scan's first active.
        for lab_id, proj in world._active_project_by_lab.items():
            assert proj.status == "active" and proj.lab_id == lab_id
        for lab in world.labs.values():
            assert world._active_project(lab) == next(
                (p for p in world.projects.values()
                 if p.lab_id == lab.lab_id and p.status == "active"), None)
        # Productivity counter: exactly the scan's count.
        for town in world.places():
            expected = sum(
                1 for p in world.patents.values()
                if p.town == town and p.status in ("granted", "expired"))
            assert world._granted_plus_expired_by_town.get(town, 0) \
                == expected
            assert world.productivity_by_town[town] == round(
                1.0 + min(0.20, 0.02 * expected), 4)
        _check_totals(world)
    # The 75-day run must actually exercise patents and projects.
    assert world.totals()["patents_filed"] > 0
    assert world.totals()["projects_completed"] > 0
    assert world.totals()["patents_granted"] > 0


def _world_with_lab():
    world = InnovationWorld(seed=20261024)
    lab = Lab(lab_id="lab_test", town=TOWN_IRON, status="operating",
              researchers_trained=0.0, researchers_target=2.0,
              cash=1000.0, seed=1000.0)
    world.labs[lab.lab_id] = lab
    return world, lab


def test_grant_rejection_and_expiry_move_counters():
    world, lab = _world_with_lab()
    # Pending patent, one examination day left, high novelty -> grant.
    patent = Patent(patent_id="pat_a", lab_id=lab.lab_id,
                    town=TOWN_IRON, branch="health",
                    novelty=0.9, examination_days_remaining=1)
    world.patents[patent.patent_id] = patent
    world._sync_indexes()
    assert world.totals()["patents_pending"] == 1.0
    world._advance_lab(lab)
    assert patent.status == "granted"
    assert world.totals()["patents_pending"] == 0.0
    assert world.totals()["patents_granted"] == 1.0
    assert world._granted_plus_expired_by_town[TOWN_IRON] == 1
    # Pending patent, low novelty -> rejection.
    patent2 = Patent(patent_id="pat_b", lab_id=lab.lab_id,
                     town=TOWN_IRON, branch="health",
                     novelty=0.1, examination_days_remaining=1)
    world.patents[patent2.patent_id] = patent2
    world._sync_indexes()
    world._advance_lab(lab)
    assert patent2.status == "rejected"
    assert world.totals()["patents_rejected"] == 1.0
    # Granted patent, one term day left -> expiry, licensing accrues,
    # and the granted-plus-expired town count does not move.
    patent.term_remaining = 1
    before_lic = world.totals()["licensing_total"]
    world._advance_lab(lab)
    assert patent.status == "expired"
    assert world.totals()["patents_granted"] == 0.0
    assert world.totals()["patents_expired"] == 1.0
    assert world._granted_plus_expired_by_town[TOWN_IRON] == 1
    assert world.totals()["licensing_total"] == before_lic + 1.50
    _check_totals(world)


def test_direct_append_rebuilds_index():
    world = InnovationWorld(seed=20261024)
    world.run(30)
    before = world.totals()["patents_filed"]
    patent = Patent(patent_id="pat_direct", lab_id="lab_direct",
                    town=TOWN_GRAIN, branch="transport", novelty=0.5)
    world.patents[patent.patent_id] = patent
    # No tracked path was used, so totals() must rebuild and see it.
    assert world.totals()["patents_filed"] == before + 1.0
    assert world.totals()["patents_pending"] == (
        _full_scan_totals(world)["patents_pending"])
    assert world._patents_by_lab["lab_direct"] == [patent]
    project = Project(project_id="proj_direct", lab_id="lab_direct",
                      town=TOWN_GRAIN, branch="transport")
    project.status = "completed"
    project.outcome = "breakthrough"
    world.projects[project.project_id] = project
    totals = world.totals()
    expected = _full_scan_totals(world)
    assert totals["projects_completed"] == expected["projects_completed"]
    assert totals["projects_breakthrough"] == \
        expected["projects_breakthrough"]
    assert totals["breakthroughs_transport"] == \
        expected["breakthroughs_transport"]


def test_deleted_indexes_and_pickle_round_trip_rebuild():
    world = InnovationWorld(seed=20261024)
    world.run(40)
    for attr in ("_patents_by_lab", "_active_project_by_lab",
                 "_granted_plus_expired_by_town", "_patents_status",
                 "_projects_outcome", "_breakthroughs_branch",
                 "_idx_counts", "_projects_completed", "_projects_active",
                 "_licensing_total"):
        delattr(world, attr)
    # totals() and a further step must rebuild and stay exact.
    _check_totals(world)
    world.step()
    _check_totals(world)
    blob = pickle.dumps(world)
    loaded = pickle.loads(blob)
    _check_totals(loaded)
    # Loaded index lists must point at the loaded graph's objects.
    for lab_id, lst in loaded._patents_by_lab.items():
        assert lst == [p for p in loaded.patents.values()
                       if p.lab_id == lab_id]
        assert all(p is loaded.patents[p.patent_id] for p in lst)
    loaded.step()
    _check_totals(loaded)


_PILOT = (
    "import json, sys; sys.path.insert(0, sys.argv[1]); "
    "from world_sim.innovation import InnovationWorld; "
    "w = InnovationWorld(seed=20261024); w.run(15); "
    "t = w.totals(); "
    "print(json.dumps({k: t[k] for k in sorted(t) if k.startswith("
    "('patents_', 'projects_', 'licensing_', 'labs_'))}, sort_keys=True))"
)


def _run_pilot(hashseed):
    env = dict(os.environ)
    env["PYTHONHASHSEED"] = str(hashseed)
    result = subprocess.run(
        [sys.executable, "-c", _PILOT, ROOT],
        capture_output=True, text=True, env=env, timeout=600)
    assert result.returncode == 0, result.stdout + result.stderr
    return json.loads(result.stdout.strip().splitlines()[-1])


def test_multi_seed_determinism():
    # Dicts/lists only: no set-of-strings or hash() ordering, so
    # two hash seeds must reproduce the same snapshot exactly.
    assert _run_pilot(0) == _run_pilot(42)

"""Population refresh (Path 2, tribunal Q-PR-1) + mapping table + Q-PR-11.

Acceptance for the population-refresh foundation item (Step 2 cycle
complete, base b96a9a1). R1-R7 per the tribunal rulings; the draft's
literal identities are NOT tested (they corrupt remaining_population
on day 2 without base-pinning). The ruled identity is:

    armed:   Town.population(t) = remaining_population(t)
    unarmed: Town.population(t) = remaining_population(t)
                                  + natural_change(t)

Births-refill (register 6193-6197) moved natural change into
remaining itself, so the armed refresh writes live remaining
alone and the old formula would double-count. The migration base
stays pinned at creation, _town_population reads the base, and
the record still trails the cohorts by exactly today's natural
increment (one-cohort-step lag).

No existing test file is modified by this build; all tests here are
new. The refresh runs only under a DemographicsWorld step (the only
layer that owns cohorts); expansion-only worlds are unchanged.
"""
from world_sim.neutral_gen import (
    TOWN_GRAIN,
    TOWN_IRON,
    TOWN_TIMBER,
)

import ast
import json
import pickle
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

import pytest

from world_sim.construction import ConstructionWorld
from world_sim.demographics import DemographicsWorld
from world_sim.emergent_generation import NEEDS
from world_sim.population_refresh import (
    PHASE1B_STEP3_GATE,
    RESOURCE_MAPPING,
    refresh_town_populations,
)
from world_sim.towns_capital import POP_GROWTH_TOTAL_MIN
from world_sim.world_state import town_population

WORKTREE = Path(__file__).resolve().parents[1]
WORLD_SIM_DIR = WORKTREE / "world_sim"
SEED = 20261024
TOWNS = [TOWN_IRON, TOWN_GRAIN, TOWN_TIMBER]
SEED_POPS = {TOWN_IRON: 12000.0, TOWN_GRAIN: 9000.0, TOWN_TIMBER: 6000.0}


def make_world(refresh=True):
    world = DemographicsWorld(seed=SEED)
    world.population_refresh_enabled = refresh
    return world


def towns_of(world):
    return world.exp._union_towns()


def pops_of(world):
    return {t: world.cw.towns[t].population for t in towns_of(world)}


def remaining_of(world):
    return {t: world.exp.remaining_population(t) for t in towns_of(world)}


def natural_of(world):
    return {t: world.natural_change_by_town(t) for t in towns_of(world)}


def cohort_totals_of(world):
    return {t: world.cohorts[t].total for t in towns_of(world)}


# ---------------------------------------------------------------- R1


def test_r1_identity_direct():
    """After a refresh, pop == live remaining, every town.

    Remaining already carries natural change through yesterday,
    so cohorts exceed the record by today's increment alone.
    """
    world = make_world(refresh=False)
    world.run(10)
    refresh_town_populations(world.exp, world)
    remaining = remaining_of(world)
    snap = world.exp._births_live_snapshot()
    for town in towns_of(world):
        assert pops_of(world)[town] == remaining[town]
        n_today = natural_of(world)[town] - snap["natural"][town]
        assert cohort_totals_of(world)[town] == pytest.approx(
            remaining[town] + n_today, rel=1e-9)


def test_r1_lazy_base_pinning_for_pre_refresh_worlds():
    """A world without _migration_base (pre-refresh pickle) pins its
    base lazily at first refresh from live population -- which, on a
    never-refreshed world, is the seed value, so the base is correct
    and the identity holds."""
    world = make_world(refresh=False)
    world.run(10)
    assert pops_of(world) == SEED_POPS
    del world.exp._migration_base
    refresh_town_populations(world.exp, world)
    assert world.exp._migration_base == SEED_POPS
    remaining = remaining_of(world)
    for town in towns_of(world):
        assert pops_of(world)[town] == remaining[town]


def test_r1_identity_live_with_lag():
    """Live run: day-d refreshed value uses day d-1 natural change."""
    world = make_world(refresh=True)
    world.run(14)
    natural_before = natural_of(world)
    world.step()
    remaining_now = remaining_of(world)
    snap = world.exp._births_live_snapshot()
    for town in towns_of(world):
        # The snapshot froze yesterday's natural change, and the
        # record is the live stock built from it.
        assert snap["natural"][town] == pytest.approx(
            natural_before[town], rel=1e-9)
        assert pops_of(world)[town] == remaining_now[town]


# ---------------------------------------------------------------- R7


def test_r7_refresh_neutrality():
    """Refresh ON == refresh OFF for cohorts, remaining, validation
    inputs, migrants, and settlements. Only Town.population differs."""
    on = make_world(refresh=True)
    off = make_world(refresh=False)
    on.run(20)
    off.run(20)
    for town in towns_of(on):
        assert remaining_of(on)[town] == pytest.approx(
            remaining_of(off)[town], rel=1e-9
        )
        assert cohort_totals_of(on)[town] == pytest.approx(
            cohort_totals_of(off)[town], rel=1e-9
        )
    assert on.total_population == pytest.approx(off.total_population, rel=1e-9)
    assert on.total_births == pytest.approx(off.total_births, rel=1e-9)
    assert on.total_deaths == pytest.approx(off.total_deaths, rel=1e-9)
    assert on.exp.migrants_by_origin == off.exp.migrants_by_origin
    assert [
        (s.name, s.population, s.status) for s in on.exp.settlements
    ] == [(s.name, s.population, s.status) for s in off.exp.settlements]
    # And the refresh actually ran in the ON world.
    assert pops_of(on)[TOWN_IRON] != pytest.approx(SEED_POPS[TOWN_IRON])
    assert pops_of(off) == SEED_POPS


# ---------------------------------------------------------------- R2


def test_r2_per_ledger():
    """Town identity exact; settlement identity asserted separately
    (settlement populations untouched by refresh); the two are never
    summed into one conserved ledger by any test here."""
    on = make_world(refresh=True)
    off = make_world(refresh=False)
    on.run(14)
    off.run(14)
    # Lagged identity: day-15 refreshed values use day-14 natural change.
    natural_before = natural_of(on)
    on.step()
    off.step()
    remaining = remaining_of(on)
    # Town ledger: refreshed origins == live remaining, exactly.
    # The snapshot carries day-14 natural change inside remaining.
    snap = on.exp._births_live_snapshot()
    assert all(snap["natural"][t] == pytest.approx(natural_before[t])
               for t in towns_of(on))
    assert sum(pops_of(on).values()) == sum(remaining.values())
    # Settlement ledger: separate, and identical ON vs OFF.
    assert [
        (s.name, s.population) for s in on.exp.settlements
    ] == [(s.name, s.population) for s in off.exp.settlements]


# ---------------------------------------------------------------- R3


def test_r3_same_day_visibility():
    """Formation reads on day d use day-d refreshed values."""
    world = make_world(refresh=True)
    shared = ConstructionWorld(
        towns=list(world.cw.towns.values()), seed=SEED
    )
    per_capita_food = NEEDS["food"][0]
    day0 = pops_of(world)
    world.run(20)
    day20 = pops_of(world)
    assert day20[TOWN_IRON] != pytest.approx(day0[TOWN_IRON])
    for town in towns_of(world):
        # final_demand reads the shared Town objects live.
        assert shared.final_demand(town, "food") == pytest.approx(
            day20[town] * per_capita_food, rel=1e-9
        )
        # Phase 1 accessor returns the refreshed value.
        assert town_population(world.cw.towns[town]) == pytest.approx(
            day20[town], rel=1e-9
        )


# ---------------------------------------------------------------- R4


def test_r4_gate_untouched():
    """Growth-gate inputs identical ON vs OFF; the 27,005 bar unchanged."""
    assert POP_GROWTH_TOTAL_MIN == 27_005.0
    on = make_world(refresh=True)
    off = make_world(refresh=False)
    on.run(15)
    off.run(15)
    assert on.total_population == pytest.approx(off.total_population, rel=1e-9)
    assert on.total_births == pytest.approx(off.total_births, rel=1e-9)
    assert on.total_deaths == pytest.approx(off.total_deaths, rel=1e-9)
    assert on.war_deaths_applied == off.war_deaths_applied


# ---------------------------------------------------------------- R5


_R5_SCRIPT = '''
import json, pickle, sys
from pathlib import Path
sys.path.insert(0, r"{worktree}")
from world_sim.demographics import DemographicsWorld

mode, path = sys.argv[1], Path(sys.argv[2])
if mode == "save":
    world = DemographicsWorld(seed=20261024)
    world.run(10)
    path.write_bytes(pickle.dumps(world))
    out = {{"pops": {{t: world.cw.towns[t].population
                     for t in world.exp._union_towns()}}}}
    Path(str(path) + ".json").write_text(json.dumps(out))
else:
    world = pickle.loads(path.read_bytes())
    before = json.loads(Path(str(path) + ".json").read_text())
    pops = {{t: world.cw.towns[t].population
             for t in world.exp._union_towns()}}
    assert pops == before["pops"], (pops, before["pops"])
    # Post-resume refresh correctness (base survived the round trip):
    # record day d-1 natural, step once, assert the lagged identity.
    towns = list(world.exp._union_towns())
    assert towns, "town union empty; resume identity vacuous"
    natural_before = {{t: world.natural_change_by_town(t)
                       for t in towns}}
    natural_total = sum(abs(v) for v in natural_before.values())
    assert natural_total > 0, (
        "natural change zero; armed/unarmed identities coincide",
        natural_total)
    world.step()
    for t in towns:
        got = world.cw.towns[t].population
        # Armed identity (register 6245): remaining already
        # carries natural change through yesterday.
        want = world.exp.remaining_population(t)
        assert abs(got - want) <= 1e-9 * max(1.0, abs(want)), (
            t, got, want, natural_before[t])
    Path(str(path) + ".done").write_text("ok")
'''


def test_r5_resume_across_subprocesses(tmp_path):
    """Refreshed values survive a pickle resume, and refresh stays
    correct after resume (the pinned base survived with the graph)."""
    script = tmp_path / "r5_script.py"
    script.write_text(_R5_SCRIPT.format(worktree=str(WORKTREE)))
    blob = tmp_path / "world.pkl"
    subprocess.run(
        [sys.executable, str(script), "save", str(blob)],
        check=True, cwd=str(WORKTREE),
    )
    subprocess.run(
        [sys.executable, str(script), "resume", str(blob)],
        check=True, cwd=str(WORKTREE),
    )
    assert (tmp_path / "world.pkl.done").read_text() == "ok"


# ---------------------------------------------------------------- R6


def test_r6_determinism():
    """Same seed -> same refreshed values; no builtin hash() or RNG in
    the new module."""
    a = make_world(refresh=True)
    b = make_world(refresh=True)
    a.run(20)
    b.run(20)
    assert pops_of(a) == pops_of(b)
    text = (WORLD_SIM_DIR / "population_refresh.py").read_text()
    assert "hash(" not in text
    assert "import random" not in text


# ---------------------------------------------------------------- mapping table


def test_mapping_table_complete_and_rateless():
    """Every registry resource plus water/soil has a row; every row
    has all seven fields; no row contains a numeric rate."""
    from world_sim.country_registry import default_registry

    reg = default_registry()
    needed = set()
    for entry in reg.entries.values():
        needed.update(entry.town_resources[TOWN_IRON].keys())
    needed.update(["water", "soil"])
    assert needed <= set(RESOURCE_MAPPING)
    fields = {
        "rate_field",
        "potential_field",
        "environment_stock",
        "depletes",
        "formation_reads",
        "stock_location_now",
        "stock_location_after_step3",
    }
    for resource, row in RESOURCE_MAPPING.items():
        assert set(row) == fields, resource
        for value in row.values():
            assert value is None or isinstance(value, str), resource
    gate = "\n".join(PHASE1B_STEP3_GATE)
    for needle in (
        "ONE live",
        "CAPPED",
        "ValueError",
        "reason and actor",
        "mapping-table conformance",
        "zero-diff",
        "determinism",
    ):
        assert needle in gate


# ---------------------------------------------------------------- Q-PR-11a


def _is_towns_iter(node):
    return (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr in ("values", "items")
        and isinstance(node.func.value, ast.Attribute)
        and node.func.value.attr == "towns"
    )


def _targets(target):
    out = set()
    if isinstance(target, ast.Name):
        out.add(target.id)
    elif isinstance(target, ast.Tuple):
        for elt in target.elts:
            out |= _targets(elt)
    return out


def _scan_loop_town_reads():
    """(file, attr) -> read-site count for attribute reads on loop
    variables bound by iterating .towns.values()/.items(), covering
    For loops, comprehensions/generators, and lambda keys over the
    same iterables. Each attribute node is counted once (dedup by
    node id), so reads nested inside another towns-iterating
    construct are not double-counted. OUT OF SCOPE by design (not
    hidden): local aliases (t = self.towns[town]) and result uses
    (largest.population after a max()), which are direct-index reads
    via alias, not loop bodies."""
    found = Counter()
    seen = set()
    for path in sorted(WORLD_SIM_DIR.glob("*.py")):
        tree = ast.parse(path.read_text())

        def collect(node, targets):
            for sub in ast.walk(node):
                if (
                    isinstance(sub, ast.Attribute)
                    and sub.attr in ("population", "resources", "water_supply")
                    and isinstance(sub.value, ast.Name)
                    and sub.value.id in targets
                    and id(sub) not in seen
                ):
                    seen.add(id(sub))
                    found[(path.name, sub.attr)] += 1

        for node in ast.walk(tree):
            if isinstance(node, ast.For) and _is_towns_iter(node.iter):
                targets = _targets(node.target)
                for stmt in node.body + node.orelse:
                    collect(stmt, targets)
            elif isinstance(node, (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):
                targets = set()
                for gen in node.generators:
                    if _is_towns_iter(gen.iter):
                        targets |= _targets(gen.target)
                if targets:
                    collect(node, targets)
            elif isinstance(node, ast.Call):
                for arg in node.args:
                    if _is_towns_iter(arg):
                        for kw in node.keywords:
                            if isinstance(kw.value, ast.Lambda):
                                targets = {
                                    a.arg for a in kw.value.args.args
                                }
                                collect(kw.value.body, targets)
    return found


# Pinned on master b96a9a1 (population-refresh build): the
# loop-variable inventory the Phase 1 guard does not see. The guard
# fails only when this inventory CHANGES; a migrated site moves its
# count out in the same change, exactly like UNMIGRATED.
LOOP_VARIABLE_INVENTORY = Counter(
    {
        ("budgets.py", "population"): 1,
        ("construction.py", "population"): 2,
        ("construction.py", "resources"): 7,
        ("emergent_generation.py", "population"): 3,
        ("emergent_generation.py", "resources"): 2,
        ("emergent_generation.py", "water_supply"): 2,
        ("exchange.py", "population"): 1,
        ("history_gen.py", "population"): 1,
        ("history_gen.py", "resources"): 1,
        ("housing.py", "population"): 1,
        ("unified_world.py", "population"): 1,
    }
)


def test_loop_variable_guard_inventory():
    found = _scan_loop_town_reads()
    assert found == LOOP_VARIABLE_INVENTORY, (
        "Loop-variable town-read inventory changed. Added: "
        f"{dict(found - LOOP_VARIABLE_INVENTORY)}; removed/migrated: "
        f"{dict(LOOP_VARIABLE_INVENTORY - found)}."
    )


# ---------------------------------------------------------------- guards


def test_no_writer_no_earth_assumption():
    """Path 2: no adjust_resource call and no resources write in the
    new module; no Earth town names and no grid-cell town reads."""
    text = (WORLD_SIM_DIR / "population_refresh.py").read_text()
    assert "adjust_resource(" not in text
    # Real resource writes only; the docstring's "[...]" placeholder
    # for "no direct writes" is not a write site.
    assert re.search(r"\.resources\[(?!\.\.\.)[^\]]+\]\s*=", text) is None
    for banned in (
        "earth_grid",
        "EarthGrid",
        "cell_for_town",
        "attach_town",
        TOWN_IRON,
        TOWN_GRAIN,
        TOWN_TIMBER,
    ):
        assert banned not in text
    # Q-PR-11b (TC14 Q7, 2026-11-15): town_energy_supply is a
    # JUSTIFIED EXCLUSION, documented in the module header. The ground
    # is now the DELETION: Town.energy_supply was deleted (TC14 Q3),
    # so there is no per-town supply field left to read, and grid
    # delivered power is the only power number (via grid_state).
    # The 2026-10-27 ground ("live readers exist at
    # emergent_generation.py try_form/validate") is stale -- those
    # reads were deleted with the cap.
    assert "town_energy_supply" in text
    assert "JUSTIFIED EXCLUSION" in text
    assert "Town.energy_supply was DELETED" in text

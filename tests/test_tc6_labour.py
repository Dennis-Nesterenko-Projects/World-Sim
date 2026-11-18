"""TC6 labour-settling tests (design panel 4420-4429, gaps-log:14973).

Every layer hire debits the town ledger at intake (direct counter
debit); releases mirror the debit exactly. Short canonical runs
(30 days, fast) plus unit checks on the ledger helpers and a
source-level enumeration gate. The full 360-day bar (excess 0,
diagnostic agreement, military 150/150/0, tamper) is measured by
runners/run_tc6_settling.py, not by this file.
"""
from pathlib import Path

import pytest

from world_sim.construction import TownLedger
from world_sim.f5_world import F5World
from world_sim.household_cash import HouseholdCashWorld
from world_sim.neutral_gen import TOWN_IRON
from world_sim.services import TOWNS

SEED = 20261024
TOL = 1e-6
LAYERS = ("security", "emergency", "health", "education",
          "infrastructure", "religion", "innovation")


def _canonical(days, seed=SEED):
    """HouseholdCashWorld over F5World, stepped `days` days."""
    f5 = F5World(seed=seed)
    world = HouseholdCashWorld(base=f5)
    for day in range(1, days + 1):
        if day == 22:
            try:
                world.base.fertility.cw.towns[TOWN_IRON].resources["coal"] = 100
            except Exception:  # noqa: BLE001 - labelled event guard
                pass
        world.step()
    return world, f5


@pytest.fixture(scope="module")
def canonical30():
    return _canonical(30)


def test_ledger_helpers_debit_release_and_settlement_ledger():
    f5 = F5World(seed=SEED)
    world = HouseholdCashWorld(base=f5)
    cw = f5.fertility.cw
    # Settlement ledger creation (first creator wins, frozen pop).
    led = cw.ensure_settlement_ledger("Testville", 1000.0)
    assert led.population == 1000.0
    assert led.labour_pool == pytest.approx(450.0)
    assert cw.ensure_settlement_ledger("Testville", 2000.0) is led
    assert led.population == 1000.0
    # Direct debit + release, floored at 0 (no negative ledger).
    cw.debit_labour("Testville", 10.0, 5.0)
    assert led.employed_lab == pytest.approx(10.0)
    assert led.employed_skilled == pytest.approx(5.0)
    cw.release_labour("Testville", 4.0, 2.0)
    assert led.employed_lab == pytest.approx(6.0)
    assert led.employed_skilled == pytest.approx(3.0)
    cw.release_labour("Testville", 100.0, 100.0)
    assert led.employed_lab == pytest.approx(0.0)
    assert led.employed_skilled == pytest.approx(0.0)
    # Missing ledger without a population is a loud failure.
    with pytest.raises(KeyError):
        cw.debit_labour("Nowhere", 1.0, 1.0)
    # TownLedger identity: free_* are headroom arithmetic.
    t = TownLedger(population=1000.0)
    assert t.free_lab == pytest.approx(450.0 * 0.70)
    assert t.free_skilled == pytest.approx(450.0 * 0.30)


def test_market_hire_staff_gated_on_free_skilled():
    f5 = F5World(seed=SEED)
    world = HouseholdCashWorld(base=f5)
    market = f5.market
    cw = f5.fertility.cw
    town = "Fenley"
    led = cw.ledgers[town]
    # Set the skilled headroom to exactly 2.0, then hire 100.
    led.employed_skilled = (
        led.labour_pool * 0.30 + led.graduates_skilled_pool
        - led.construction_skilled - led.faculty - 2.0)
    assert led.free_skilled == pytest.approx(2.0)
    before = led.employed_skilled
    hired = market._hire_staff(town, 100.0)
    assert hired == pytest.approx(2.0)
    assert led.employed_skilled == pytest.approx(before + 2.0)
    assert led.free_skilled == pytest.approx(0.0)
    # Missing ledger: returns 0, never a silent direct set.
    assert market._hire_staff("Nowhere", 10.0) == 0.0
    # Release only debited staff: over-release floors at 0.
    market._release_staff(town, 100000.0)
    assert led.employed_skilled == pytest.approx(0.0)


def test_force_mirror_release_matches_ledger():
    _, f5 = _canonical(30)
    fert = f5.fertility
    sec = fert._find_obj("SecurityForcesWorld")
    cw = fert.cw
    force = None
    for f in sec.forces.values():
        if f.town in TOWNS and (f.hired_lab + f.hired_sk) > 1.0:
            force = f
            break
    assert force is not None
    led = cw.ledgers[force.town]
    lab0, sk0 = force.hired_lab, force.hired_sk
    emp_lab0, emp_sk0 = led.employed_lab, led.employed_skilled
    sec._release_force_mirror(force, 1.0)
    assert force.hired_lab == pytest.approx(lab0 - 0.10)
    assert force.hired_sk == pytest.approx(sk0 - 0.90)
    assert led.employed_lab == pytest.approx(emp_lab0 - 0.10)
    assert led.employed_skilled == pytest.approx(emp_sk0 - 0.90)


def test_settling_identity_30d(canonical30):
    """30-day bar: total employment <= supply, diagnostic agrees."""
    _, f5 = canonical30
    fert = f5.fertility
    integ = fert._find_obj("IntegrationWorld")
    cw = fert.cw
    assert integ is not None
    for town, supply in integ.labour_supply_by_town.items():
        claims = integ.labour_claims_by_town.get(town, {})
        led = cw.ledgers.get(town)
        assert led is not None, f"{town} has no TownLedger (estimate, not a count)"
        employed = led.employed_lab + led.employed_skilled
        construction = led.construction_lab + led.construction_skilled
        faculty = led.faculty
        landlord = float(claims.get("individual_landlord", 0.0))
        total = employed + construction + faculty + landlord
        excess = max(0.0, total - float(supply))
        assert excess <= TOL, f"{town}: excess {excess}"
        # Diagnostic agreement: shortage == excess.
        shortage = float(integ.labour_shortage_by_town.get(town, 0.0))
        assert abs(shortage - excess) <= TOL, f"{town}: shortage {shortage} vs excess {excess}"
        # Residual non-negative (mirrors never exceed the ledger).
        assert town not in integ.labour_residual_negative_by_town
    # Military: claim is the target, allocated is the debited mirror.
    assert integ.military_claim == pytest.approx(150.0)
    assert integ.military_allocated <= integ.military_claim + TOL
    assert integ.military_shortage == pytest.approx(
        integ.military_claim - integ.military_allocated)
    assert integ.military_allocated > 0.0
    # Dist-shortage staff published on cw == operating distributors.
    market = f5.market
    published = dict(
        getattr(cw, "distributor_shortage_staff_by_town", {}) or {})
    actual = {}
    for d in (getattr(market, "distributors", {}) or {}).values():
        if (d.formation_path == "intermediation-shortage"
                and d.status == "operating"):
            actual[d.town] = actual.get(d.town, 0.0) + float(d.staff_hired)
    for town, v in actual.items():
        assert published.get(town, 0.0) == pytest.approx(v)
    for town, v in published.items():
        assert actual.get(town, 0.0) == pytest.approx(v)


def test_hire_paths_debit_and_labourpool_runners_only():
    root = Path(__file__).resolve().parents[1]
    sim = root / "world_sim"
    # Every escaping hire path now debits (E1-E8).
    debit_files = {
        "security_forces.py": "_debit_force",
        "health.py": "debit_labour",
        "education.py": "debit_labour",
        "emergency.py": "debit_labour",
        "infrastructure.py": "debit_labour",
        "religion.py": "debit_labour",
        "innovation.py": "debit_labour",
        "market.py": "free_skilled",
    }
    for name, marker in debit_files.items():
        assert marker in (sim / name).read_text(), name
    # E8 direct-set branch is gone.
    assert "hired = float(need)" not in (sim / "market.py").read_text()
    # LabourPool: runners-only (DELETE-as-live-concept, option (c)).
    for path in sim.glob("*.py"):
        if path.name == "conflict.py":
            continue
        assert "LabourPool" not in path.read_text(), path.name
    # Split literal so this file does not match its own scan.
    needle = "attempt_" + "replacement"
    hits = []
    for base in (root / "world_sim", root / "runners", root / "tests"):
        for path in base.rglob("*.py"):
            if "__pycache__" in path.parts:
                continue
            if needle in path.read_text():
                hits.append(path)
    for path in hits:
        assert (path.parent.name == "runners"
                or path.name in ("test_conflict.py", "conflict.py")), path

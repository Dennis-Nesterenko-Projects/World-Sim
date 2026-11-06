"""Wage-backbone completion (D8 step 2, Class R): one wage authority.

Tests for design §7.5 beyond the pure-rule tests in
test_wage_clearing.py (which now test the re-exported rule from
wage_service plus the wrapper's retirement):

* the published-wage readers return the exact town wage, the mean
  for a town with no published wage (settlements), and the flat
  $2.00 only when nothing is published at all;
* the blended wage is the skill-weighted mean of the band wages
  (the economy's own _band_shares mix), never a fourth wage;
* personal-withholding headcount uses ACTUAL workforce, not wage
  bill / $2 (regression test: it fails on the old derivation at
  any non-$2 wage bill);
* lag: the operative wage on day D is exactly the wage published
  at the end of day D-1, for every layer (promotion happens
  before base.step(), so inner layers, the economy bill, and
  outer layers all read one vintage);
* read-site guard: every converted module calls the published
  reader, and the three literal $2.0 reads are gone.
"""
from world_sim.neutral_gen import (
    TOWN_GRAIN,
    TOWN_IRON,
    TOWN_TIMBER,
)

from types import SimpleNamespace

import pytest

from world_sim.wage_service import (
    BASE_BAND_WAGE,
    blended_wage,
    published_band_wage,
    published_blended_wage,
)


def _cw(blended=None, bands=None):
    cw = SimpleNamespace()
    if blended is not None:
        cw.wage_blended_by_town = blended
    if bands is not None:
        cw.wage_bands = bands
    return cw


def test_published_blended_exact_mean_and_flat_fallback():
    cw = _cw({TOWN_IRON: 1.80, TOWN_GRAIN: 1.60, TOWN_TIMBER: 1.40})
    assert published_blended_wage(cw, TOWN_IRON) == 1.80
    # A settlement (or any town with no published wage) reads the
    # MEAN of the published blended wages — documented fallback,
    # not a town-specific wage.
    assert published_blended_wage(cw, "NewSettlement") == pytest.approx(
        (1.80 + 1.60 + 1.40) / 3)
    # Nothing published at all (standalone layer test, pre-backbone
    # checkpoint): the flat $2.00 fallback, as before.
    assert published_blended_wage(_cw(), TOWN_IRON) == 2.0
    assert published_blended_wage(None, TOWN_IRON) == 2.0


def test_published_band_exact_and_base_fallback():
    cw = _cw(bands={"unskilled": 1.44, "skilled": 2.40, "professional": 3.84})
    assert published_band_wage(cw, "skilled") == 2.40
    assert published_band_wage(_cw(), "skilled") == BASE_BAND_WAGE["skilled"]


def test_blended_is_skill_weighted_mean_not_a_fourth_wage():
    # At fallback skill 0.50: 0.05 x 4.00 + 0.225 x 2.50 + 0.725 x 1.50.
    assert blended_wage(BASE_BAND_WAGE, 0.50) == pytest.approx(1.85)
    # At skill 0.0 the economy's mix is all-unskilled, so the
    # blended wage IS the unskilled band — consistent with the
    # economy's own wage bill, which uses the same mix.
    assert blended_wage(BASE_BAND_WAGE, 0.0) == BASE_BAND_WAGE["unskilled"]
    # At skill 1.0: 0.10 x 4.00 + 0.45 x 2.50 + 0.45 x 1.50.
    assert blended_wage(BASE_BAND_WAGE, 1.0) == pytest.approx(2.20)


def test_headcount_uses_actual_workforce_not_wage_bill_over_two():
    # Regression test for the companies.py:881 derivation.  Two
    # identical companies (workforce 100) with DIFFERENT wage bills
    # ($250 vs $150) must withhold IDENTICALLY: the old code gave
    # 125 vs 75 phantom/actual workers and different withholding.
    # profit_day 0 isolates personal withholding (corporate due 0).
    from world_sim.companies import CompaniesWorld, Company

    def _withheld(wage_bill):
        w = CompaniesWorld(seed=20261024)
        comp = Company(entity_id="company_headcount", name="Headcount Works",
                       town=TOWN_IRON, kind="construction", cash=100000.0)
        comp.workforce = 100.0
        w.registry.add(comp)
        before = comp.taxes_total
        w._levy_taxes(comp, 0.0, wage_bill, 0.0)
        return comp.taxes_total - before

    withheld_250 = _withheld(250.0)
    withheld_150 = _withheld(150.0)
    assert withheld_250 > 0.0  # withholding actually happens (not vacuous)
    assert withheld_250 == withheld_150
    # Grid-style path (wage_bill_day 0) still withholds nothing.
    assert _withheld(0.0) == 0.0


def test_lag_operative_equals_yesterday_published():
    from world_sim.bail_prison import BailPrisonWorld

    world = BailPrisonWorld(seed=20261024)
    econ = world._find_obj("EconomyWorld")
    for _ in range(4):
        world.step()
    hist = econ.wage_history
    assert len(hist) == 4
    # Day D's operative bands are day D-1's published NEXT bands.
    for prev, cur in zip(hist, hist[1:]):
        assert cur["operative"] == prev["next"]
        assert cur["next_blended"] is not None
    # And the cw publish matches the operative bands today.
    for band in ("unskilled", "skilled", "professional"):
        assert econ.cw.wage_bands[band] == econ.band_wage[band]


def test_read_site_guard_every_converted_module_calls_reader():
    # Design §7.5 allows a grep guard for the §1b–§1e read sites.
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent / "world_sim"
    converted = ["companies.py", "construction.py", "services.py",
                 "insurance.py", "property.py", "transport.py",
                 "media.py", "expansion.py", "migration_settlement.py",
                 "communication.py", "courts.py", "trades.py"]
    for name in converted:
        text = (root / name).read_text()
        assert "_wage_for" in text, f"{name} does not call the wage reader"
    # The three literal $2.0 wage reads a constant grep misses are gone.
    for name, literal in (("communication.py", "comp.staff * 2.0"),
                          ("courts.py", "court.staff * 2.0"),
                          ("trades.py", "school.instructors * 2.0")):
        assert literal not in (root / name).read_text(), \
            f"{name} still has literal wage {literal}"

"""Runner tests: run_border figures (border-fix lane, panel Q2).

Regression: _border_figures raised NameError at run_border.py:139
(PRIMARY_COUNTRY_ID not defined) on the first delivered cross-border
shipment in a two-country run. Single-country runs never hit it: no
delivered cross-border shipments exist there.
"""
import json

import pytest

from runners.run_border import _border_figures, run
from world_sim.border_core import BorderCoreWorld, BorderShipment
from world_sim.country_registry import generate_second_entry
from world_sim.neutral_gen import (
    PRIMARY_COUNTRY_ID,
    SECOND_COUNTRY_ID,
)


def _two_country():
    return BorderCoreWorld(
        seed=20261024, countries=[generate_second_entry(20261024)])


def _one_country():
    return BorderCoreWorld(seed=20261024)


def _delivered(shipment_id, good, qty, exp_country, imp_country):
    return BorderShipment(
        shipment_id=shipment_id,
        good=good,
        qty=qty,
        origin="origin-town",
        dest="dest-town",
        crossing="crossing-1",
        exp_country=exp_country,
        imp_country=imp_country,
        exporter_id="exporter-1",
        importer_id="importer-1",
        status="delivered",
        delivered_qty=qty,
    )


def test_border_figures_two_country_delivered_volumes():
    """First delivered cross-border shipment, both directions: the
    previously crashing path (NameError at run_border.py:139)."""
    world = _two_country()
    world.shipments["s1"] = _delivered(
        "s1", "metal", 12.5, PRIMARY_COUNTRY_ID, SECOND_COUNTRY_ID)
    world.shipments["s2"] = _delivered(
        "s2", "metal", 7.0, SECOND_COUNTRY_ID, PRIMARY_COUNTRY_ID)
    figures = _border_figures(world)
    assert figures["shipments_by_status"] == {"delivered": 2}
    assert figures["shipments_by_class"] == {"spot": 2}
    volumes = figures["volumes"]["metal"]
    assert volumes[f"{PRIMARY_COUNTRY_ID}->{SECOND_COUNTRY_ID}"] == \
        pytest.approx(12.5)
    assert volumes[f"{SECOND_COUNTRY_ID}->{PRIMARY_COUNTRY_ID}"] == \
        pytest.approx(7.0)


def test_border_figures_one_country_no_deliveries():
    """Single-country world: no cross-border shipments, empty volumes,
    no crash."""
    world = _one_country()
    figures = _border_figures(world)
    assert figures["volumes"] == {}
    assert figures["shipments_by_status"] == {}


def test_run_second_entry_completes(tmp_path):
    """End-to-end: the two-country evidence run completes and writes
    figures with delivered cross-border volumes (75 days, seed
    20261024)."""
    vault = tmp_path / "Border_Vault_TwoCountry"
    run(days=75, vault=vault, second_entry=True)
    figures = json.loads((vault / "figures.json").read_text())
    assert figures["validation_passed"] is True
    assert figures["border"]["shipments_by_status"]["delivered"] > 0
    assert figures["border"]["volumes"]


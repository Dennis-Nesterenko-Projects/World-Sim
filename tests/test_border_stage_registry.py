"""_stage must register route legs in the country registry (D7 fix).

_stage fetched the market (company) registry, which has no `routes`
table, so staging any shipment crashed with AttributeError. The fix
fetches the country registry, matching _form_crossing.
"""
from world_sim.neutral_gen import (
    PRIMARY_COUNTRY_ID,
    SECOND_BORDER_TOWN,
    SECOND_COUNTRY_ID,
    TOWN_TIMBER,
)

import types

from world_sim.country_registry import generate_second_entry
from world_sim.border_core import BorderCoreWorld


def _world_with_crossing():
    w = BorderCoreWorld(
        seed=20261024, countries=[generate_second_entry(20261024)])
    w._form_crossing(TOWN_TIMBER, PRIMARY_COUNTRY_ID, SECOND_BORDER_TOWN, SECOND_COUNTRY_ID,
                     11.0)
    return w


def _priced():
    return {"landed_unit": 10.0, "p_exp": 9.0, "p_imp": 11.0,
            "rate": 1.0, "tariff_rate": 0.05, "freight_imp": 2.0,
            "delay_unit": 1.0}


def test_stage_registers_legs_in_country_registry(monkeypatch):
    """Staging writes both legs to the country registry route table."""
    w = _world_with_crossing()
    crossing = next(iter(w.crossings.values()))
    exporter = types.SimpleNamespace(entity_id="comp_exp")
    importer = types.SimpleNamespace(entity_id="comp_imp")
    permit = types.SimpleNamespace(decision="approved")
    monkeypatch.setattr(w.base, "_fleet_cap", lambda: 10.0)
    monkeypatch.setattr(w, "_exporter_company",
                        lambda town, good: exporter)
    monkeypatch.setattr(w, "_importer_company",
                        lambda town, good: (importer, "distributor"))
    monkeypatch.setattr(w, "_trader_permit", lambda *a, **k: permit)
    result = w._stage(PRIMARY_COUNTRY_ID, SECOND_COUNTRY_ID, TOWN_TIMBER, SECOND_BORDER_TOWN,
                      "metal", 8.0, 6.0, crossing, _priced())
    assert result.startswith("staged:")
    routes = w._registry().routes
    assert (TOWN_TIMBER, crossing.node_id) in routes
    assert (crossing.node_id, SECOND_BORDER_TOWN) in routes
    assert routes[(TOWN_TIMBER, crossing.node_id)].country_a == PRIMARY_COUNTRY_ID
    assert routes[(crossing.node_id, SECOND_BORDER_TOWN)].country_b == SECOND_COUNTRY_ID
    assert not hasattr(w._market()._registry(), "routes")

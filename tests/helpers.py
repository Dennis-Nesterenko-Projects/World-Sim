"""Shared test helpers (F1 consolidation, register 4622-4626).

Canonical copies of literals/fixtures duplicated byte-identically across
test modules. Explicit imports only.
"""
from world_sim.governments import GovernmentsWorld


TOWNS = ("Corshire", "Fenley", "Wenland")


OCEAN_FIELDS_17 = [
    "sst_mean", "sst_min", "sst_max", "current_cells", "sea_level_m",
    "ice_cells", "ice_cover_mean", "fish_total", "reef_total", "ph_mean",
    "heat_total", "uptake_total", "emitted_total", "remainder_total",
    "sediment_total", "coast_cells", "day",
]


def _fresh():
    return GovernmentsWorld(seed=20261024)

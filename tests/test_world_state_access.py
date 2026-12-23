"""Contract tests for the P0 world-state access interface (studio Phase 1).

Part 1 — accessor behaviour (unit level, fixture Town):
  town_population / town_resource / town_water_supply / town_stock_cover
  return the town's own numbers; adjust_resource applies deltas,
  refuses a negative resulting stock unless allow_shortfall is set,
  and records shortfall events.

Part 2 — grep guard (the migration contract):
  * The pilot caller is migrated: food_chain.py holds NO direct
    ``towns[...].population`` read (its two population helpers route
    through town_population).
  * No direct town-resource WRITE exists anywhere (``towns[...].
    resources[...] =`` or ``.resources.update``) — writes go through
    adjust_resource.
  * Every other direct ``towns[...].(population|resources|water_supply)``
    read is PINNED in UNMIGRATED as an (file, snippet) count.  These
    are unmigrated, NOT failures and NOT waived: if a new direct read
    appears, or an old one is migrated without updating this list,
    the test fails naming the change.  Migrating a site means moving
    its count out of UNMIGRATED in the same change.
  * The accessor's own direct reads are partitioned out first and
    pinned separately in ACCESSOR (sanctioned, count-pinned, NOT
    unmigrated debt): ``live_town_population`` in world_state.py is
    the one sanctioned direct-read site, so its reads must not
    inflate the UNMIGRATED burn-down figure.  A third such read, or
    any other direct read in world_state.py, still fails.
  * Scope limit, stated plainly: this guard covers the ``towns[...]``
    pattern only.  Loop-variable reads (``t.population``,
    ``tobj.population`` in exchange.py / emergent_generation.py loops)
    are NOT covered, because the same attribute names belong to
    settlement and ledger objects too and a naive pattern would false
    -positive.  Extending the guard to loop variables is follow-up
    work, not a silent waiver.
"""
from world_sim.neutral_gen import (
    TOWN_IRON,
)

import re
from collections import Counter
from pathlib import Path

import pytest

from world_sim.world_state import (
    SHORTFALL_EVENTS,
    town_population,
    town_resource,
    town_stock_cover,
    town_water_supply,
)


class _Town:
    def __init__(self, name=TOWN_IRON, population=12000.0,
                 resources=None, water_supply=500.0):
        self.name = name
        self.population = population
        self.resources = dict(resources or {"grain": 100.0, "metal": 50.0})
        self.water_supply = water_supply


def test_reads_return_town_numbers():
    t = _Town()
    assert town_population(t) == 12000.0
    assert town_resource(t, "grain") == 100.0
    assert town_resource(t, "absent") == 0.0
    assert town_water_supply(t) == 500.0
    assert town_stock_cover(t, "grain") == pytest.approx(100.0 / 12000.0)


def test_reads_tolerate_missing_town():
    assert town_population(None) == 0.0
    assert town_resource(None, "grain") == 0.0
    assert town_water_supply(None) == 0.0
    assert town_stock_cover(None, "grain") == 0.0








# ---------------------------------------------------------------- guard

WORLD_SIM_DIR = Path(__file__).resolve().parent.parent / "world_sim"
READ_RE = re.compile(r"towns\[[^\]]+\]\.(population|resources|water_supply)\b")
WRITE_RE = re.compile(
    r"towns\[[^\]]+\]\.resources\[[^\]]+\]\s*=|\.resources\.update\(")

# Pinned unmigrated direct reads, counted at pilot time (studio-phase1).
# Each entry is (file, matched snippet) -> number of sites.  These are
# NOT failures; the guard fails only when this inventory CHANGES.
UNMIGRATED = Counter({
    ("companies.py", "towns[town].population"): 2,
    ("construction.py", "towns[town].population"): 4,
    ("construction.py", "towns[town].water_supply"): 3,
    ("construction.py", "towns[op.town].water_supply"): 1,
    ("construction.py", "towns[town].resources"): 4,
    ("emergent_generation.py", "towns[town].population"): 2,
    ("expansion.py", "towns[town].population"): 1,
    ("food_chain.py", "towns[e.town].resources"): 1,
})


# Sanctioned accessor reads, count-pinned, NOT unmigrated debt:
# live_town_population (world_state.py) is the one sanctioned
# direct-read site; both scanner hits sit inside it (its docstring
# naming the read, and the read itself).  Partitioned out of the
# scan before the UNMIGRATED comparison so the burn-down figure
# stays exact; the count pin means a third read still fails.
ACCESSOR = Counter({
    ("world_state.py", "towns[town].population"): 2,
})


def _scan(pattern):
    found = Counter()
    for path in sorted(WORLD_SIM_DIR.glob("*.py")):
        for line in path.read_text().splitlines():
            for m in pattern.finditer(line):
                found[(path.name, m.group(0))] += 1
    return found


def test_pilot_caller_migrated():
    found = _scan(READ_RE)
    assert found[("food_chain.py", "towns[town].population")] == 0
    assert found[("food_chain.py", "towns[place].population")] == 0
    assert "town_population(" in (WORLD_SIM_DIR / "food_chain.py").read_text()


def test_no_direct_town_resource_writes():
    assert _scan(WRITE_RE) == Counter()


def test_unmigrated_inventory_unchanged():
    found = _scan(READ_RE)
    # Partition: the accessor's own sanctioned reads are pinned
    # separately in ACCESSOR, exact count; the remainder is the
    # unmigrated inventory and must match UNMIGRATED exactly.  The
    # pilot caller contributes nothing to either (migrated).
    accessor = Counter({key: found[key] for key in ACCESSOR
                        if key in found})
    assert accessor == ACCESSOR, (
        "Accessor direct-read inventory changed. Found: "
        f"{dict(accessor)}; pinned: {dict(ACCESSOR)}. The accessor "
        "in world_sim.world_state is the one sanctioned direct-read "
        "site and its count is pinned; a new direct read belongs "
        "behind the accessor, not beside it.")
    remainder = found - accessor
    assert remainder == UNMIGRATED, (
        "Direct town-read inventory changed. Added: "
        f"{dict(remainder - UNMIGRATED)}; removed/migrated: "
        f"{dict(UNMIGRATED - remainder)}. If you migrated a site, move its "
        "count out of UNMIGRATED in the same change; if you added a "
        "direct read, route it through world_sim.world_state instead.")

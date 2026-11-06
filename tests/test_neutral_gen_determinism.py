"""Neutral-generator determinism test (scrub lane 1).

The neutral generator (world_sim/neutral_gen.py) must produce
byte-identical output under differing PYTHONHASHSEED with seed
20261024: generation runs once at construction from seeded
primitives, never from hash() or set iteration. Each subprocess
dumps a canonical JSON of both entries' kwargs plus the generated
tables; the sha256 must be identical across PYTHONHASHSEED 0, 1, 42.
"""

import hashlib
import json
import os
import subprocess
import sys

DUMP_SCRIPT = (
    "import json, sys; sys.path.insert(0, '.'); "
    "from world_sim.neutral_gen import ("
    "first_entry_kwargs, second_entry_kwargs, GEOGRAPHY, FACTIONS, "
    "CHARACTERS, PLACES); "
    "norm = lambda o: ({str(k): norm(v) for k, v in sorted(o.items(), key=lambda kv: str(kv[0]))} if isinstance(o, dict) else [norm(x) for x in o] if isinstance(o, (list, tuple)) else o); "
    "print(json.dumps(norm({'first': first_entry_kwargs(20261024), "
    "'second': second_entry_kwargs(20261024), "
    "'geography': GEOGRAPHY, 'factions': FACTIONS, "
    "'characters': CHARACTERS, 'places': PLACES}), "
    "sort_keys=True, default=str))"
)

ROOT = __import__("pathlib").Path(__file__).resolve().parent.parent


def _dump(pythonhashseed):
    env = dict(os.environ)
    env["PYTHONHASHSEED"] = str(pythonhashseed)
    out = subprocess.run(
        [sys.executable, "-c", DUMP_SCRIPT],
        cwd=ROOT, capture_output=True, text=True, env=env, check=True)
    return hashlib.sha256(out.stdout.encode("utf-8")).hexdigest()


def test_neutral_generator_deterministic_across_hashseeds():
    hashes = {_dump(seed) for seed in (0, 1, 42)}
    assert len(hashes) == 1, f"generator output varies by PYTHONHASHSEED: {hashes}"


def test_neutral_generator_first_entry_numerics_pinned():
    # Numeric structure is fixed: same populations, resources, routes,
    # treasuries, tax rates as the old entry, in the same order.
    from world_sim.country_registry import FIRST_ENTRY
    from world_sim.neutral_gen import TOWN_GRAIN, TOWN_IRON, TOWN_TIMBER

    assert FIRST_ENTRY.town_population == {
        TOWN_IRON: 12000.0, TOWN_GRAIN: 9000.0, TOWN_TIMBER: 6000.0}
    assert FIRST_ENTRY.route_km == {
        (TOWN_IRON, TOWN_GRAIN): 120.0,
        (TOWN_IRON, TOWN_TIMBER): 180.0,
        (TOWN_GRAIN, TOWN_TIMBER): 90.0}
    assert FIRST_ENTRY.treasury_starts == {
        "country": 120000.0, "state": 30000.0,
        "county": 15000.0, "town": 5000.0}
    assert FIRST_ENTRY.tax_rates == {
        "country": 0.05, "state": 0.03, "county": 0.02, "town": 0.01}

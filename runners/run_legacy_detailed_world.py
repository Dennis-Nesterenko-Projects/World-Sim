"""Super-detailed World-Sim world: government factions, counties/towns/suburbs,
facilities, and split worker groups, with a branching drought cascade.

NEW script and NEW vault only. It does not touch run_legacy_demo.py,
run_demo_weather_vault.py, vault/, or Vespera_Vault/.

No LLM is called and no voting system is built. Government "response" here
is a deterministic, scripted Day-2 event plus deterministic faction-tension
recalculation -- the rule-based seam the existing engine already provides.

Run:  python run_legacy_detailed_world.py
Vault: Detailed_Vault/ (next to this script)
"""
from __future__ import annotations
import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parent.parent))
from world_sim.paths import EVIDENCE_ROOT, REPO_ROOT, RUNS_ROOT, VAULTS_ROOT

import os
from pathlib import Path

from world_sim.neutral_gen import (
    CHARACTERS,
    COUNTRY_NAME,
    COUNTY_GRAIN_ID,
    COUNTY_IRON_ID,
    FACTIONS,
    GEOGRAPHY,
    PLACES,
    REGION_NAME,
    TOWN_GRAIN,
    TOWN_IRON,
    TOWN_TIMBER,
)
from world_sim.simulation import LegacyDemoOrchestrator
from world_sim.core.envelope import EntityEnvelope, Component
from world_sim.core.types import scalar_val
from world_sim.core.relationships import Relationship, Directionality
from world_sim.core.events import SimulationEvent, StateMutation
from world_sim.persistence.rollups import summarize_period

VAULT = VAULTS_ROOT / "Detailed_Vault"

# ---------------------------------------------------------------- helpers
_rel_counter = [0]


def comp(ctype, **specs):
    """specs: name=(value, unit, min_val, max_val) or plain value."""
    attrs = {}
    for name, spec in specs.items():
        if isinstance(spec, tuple):
            value, unit, lo, hi = spec
            attrs[name] = scalar_val(value, unit=unit, min_val=lo, max_val=hi)
        else:
            attrs[name] = scalar_val(float(spec))
    return Component(component_type=ctype, attributes=attrs)


def add(world, eid, etype, name, parent=None, components=(), importance=0.5):
    ent = EntityEnvelope(entity_id=eid, entity_type=etype, name=name,
                         parent_entity=parent, importance=importance)
    for c in components:
        ent.attach_component(c)
    world.add_entity(ent)
    return ent


def rel(world, source, target, rtype, strength=0.9):
    _rel_counter[0] += 1
    world.add_relationship(Relationship(
        relationship_id=f"rel_{_rel_counter[0]:03d}",
        relationship_type=rtype, source=source, target=target,
        directionality=Directionality.DIRECTED, strength=strength))


def getv(em, eid, ctype, attr):
    ent = em.get_entity(eid)
    if ent is None:
        return None
    c = ent.get_component(ctype)
    if c is None:
        return None
    return c.get(attr)


def mut(eid, ctype, attr, value, reason=""):
    return StateMutation(entity_id=eid, component_type=ctype,
                         attribute=attr, target_value=float(value), reason=reason)


def maybe(em, out, eid, ctype, attr, value, reason=""):
    """Append a mutation only if it actually moves the value (>0.01).

    This keeps the engine's dirty-queue cascade from re-firing on
    identical values until it hits its depth/iteration caps.
    """
    old = getv(em, eid, ctype, attr)
    if old is None or abs(float(old) - float(value)) > 0.01:
        out.append(mut(eid, ctype, attr, value, reason))


# ---------------------------------------------------------------- ids
# Entity ids and display names derive from the neutral generator tables
# (world_sim/neutral_gen): GEOGRAPHY / PLACES / FACTIONS / CHARACTERS,
# keyed by role. No invented name literal appears here.
_GEO_BY_TYPE = {}
for _row in GEOGRAPHY:
    _GEO_BY_TYPE.setdefault(_row[1], []).append(_row)
CONTINENT_EID = _GEO_BY_TYPE["continent"][0][0]
REGION_EID = _GEO_BY_TYPE["region"][0][0]
COUNTRY_EID = _GEO_BY_TYPE["country"][0][0]
# The registry's government_id IS the country id ("country_<id>"), a
# record key, not a distinct entity id: using it here collided with
# the country geography entity added above. The government entity
# takes its own derived id, as before the scrub ("government_<name>").
GOV_EID = "government_" + COUNTRY_NAME.lower()
TOWN_IRON_EID = f"town_{TOWN_IRON.lower()}"
TOWN_GRAIN_EID = f"town_{TOWN_GRAIN.lower()}"
TOWN_TIMBER_EID = f"town_{TOWN_TIMBER.lower()}"
SUBURB_EIDS = [row[0] for row in _GEO_BY_TYPE["suburb"]]
RESERVOIR_EID = next(row[0] for row in PLACES if row[1] == "reservoir")
DAM_EID = next(row[0] for row in PLACES if row[0].startswith("dam_"))
GRID_EID = next(row[0] for row in PLACES if row[0].startswith("grid_"))
TREATMENT_EID = next(row[0] for row in PLACES if row[0].startswith("treatment_"))
HOSPITAL_EID = next(row[0] for row in PLACES if "Hospital" in row[2])
SCHOOL_EID = next(row[0] for row in PLACES if "School" in row[2])
MARKET_EID = next(row[0] for row in PLACES if "Market" in row[2])
FARMS = [row[0] for row in PLACES if row[1] == "farm"]
RESIDENTS = [f"pop_{TOWN_IRON.lower()}_residents",
             f"pop_{TOWN_GRAIN.lower()}_residents",
             f"pop_{TOWN_TIMBER.lower()}_residents"]
RES_IRON_EID, RES_GRAIN_EID, RES_TIMBER_EID = RESIDENTS
FACTION_BASE_TENSION = {
    "faction_industrial": 0.20,
    "faction_agrarian": 0.25,
    "faction_fiscal": 0.15,
    "faction_labour": 0.30,
    "faction_green": 0.25,
}


def build_world():
    os.makedirs(VAULT, exist_ok=True)
    world = LegacyDemoOrchestrator(vault_path=str(VAULT), world_seed=20261024)

    # ------------------------------------------------ geography
    # Coordinates are this runner's own layout (same positions as the
    # original table), keyed by role; ids and names come from GEOGRAPHY.
    _coords = {
        "continent": (0.0, 0.0),
        "region": (4.0, 7.0),
        "country": (5.0, 7.0),
        COUNTY_IRON_ID: (5.5, 7.5),
        COUNTY_GRAIN_ID: (6.0, 6.5),
        TOWN_IRON_EID: (5.6, 7.6),
        TOWN_GRAIN_EID: (6.1, 6.6),
        TOWN_TIMBER_EID: (5.2, 7.2),
    }
    for eid, etype, name, parent in GEOGRAPHY:
        if etype == "suburb":
            add(world, eid, etype, name, parent)
            continue
        # Eager dict.get default would raise for etypes with no entry
        # ("county", "town") even when the eid itself is keyed; look
        # the eid up first, fall back to the etype only on a miss.
        xy = _coords.get(eid)
        if xy is None:
            xy = _coords[etype]
        x, y = xy
        comps = [comp("geography", x=(x, "degrees", None, None),
                      y=(y, "degrees", None, None))]
        importance = 0.5
        if etype in ("continent", "region"):
            importance = 0.9
        if etype == "region":
            comps.append(comp("weather", cloud_cover=(0.15, "fraction", 0.0, 1.0),
                              precipitation=(0.0, "mcm", 0.0, None),
                              evaporation=(0.0, "mcm", 0.0, None)))
        if etype == "country":
            importance = 0.95
            comps.append(comp("economy", gdp_index=(100.0, "index", 0.0, None),
                              treasury=(120.0, "million_usd", 0.0, None)))
        add(world, eid, etype, name, parent, comps, importance=importance)

    # ------------------------------------------------ government + factions
    add(world, GOV_EID, "government", f"Government of {COUNTRY_NAME}",
        COUNTRY_EID,
        [comp("governance", emergency_reserves=(120.0, "million_usd", 0.0, None),
              faction_tension=(0.20, "index", 0.0, 1.0))], importance=0.95)
    for eid, name, influence, _sectors, _opp, _wf in FACTIONS:
        add(world, eid, "faction", name, GOV_EID,
            [comp("faction", influence=(influence, "fraction", 0.0, 1.0),
                  tension=(0.20, "index", 0.0, 1.0))], importance=0.7)

    # ------------------------------------------------ named characters only
    # Everyone else is a generic population group (see below).
    for eid, name, parent, influence, approval in CHARACTERS:
        add(world, eid, "person", name, parent,
            [comp("leadership", influence=(influence, "fraction", 0.0, 1.0),
                  approval=(approval, "fraction", 0.0, 1.0))], importance=0.7)

    # ------------------------------------------------ facilities
    _farm_spec = [comp("agriculture", crop_yield=(100.0, "tons", 0.0, 150.0),
                       irrigation_available=(1.0, "fraction", 0.0, 1.0))]
    _facility_specs = {
        RESERVOIR_EID: [comp("hydrology", storage=(100.0, "mcm", 0.0, 100.0))],
        DAM_EID: [comp("energy", generation_mw=(500.0, "mw", 0.0, 500.0))],
        GRID_EID: [comp("energy", electricity_price=(50.0, "usd_mwh", 10.0, 500.0))],
        "water_utility": [comp("market", water_price=(50.0, "usd_mcm", 10.0, 500.0),
                               water_supply=(100.0, "mcm", 0.0, 200.0))],
        TREATMENT_EID: [comp("treatment", throughput_percent=(100.0, "percent", 0.0, 100.0))],
        "steel_plant": [comp("industry", production_rate=(100.0, "percent", 0.0, 100.0),
                             employment=(2400.0, "workers", 0.0, None))],
        "bottling_plant": [comp("industry", production_rate=(100.0, "percent", 0.0, 100.0),
                                water_cost=(50.0, "usd_mcm", 0.0, 500.0),
                                profit_margin=(28.0, "percent", -20.0, 50.0),
                                employment=(430.0, "workers", 0.0, None))],
        HOSPITAL_EID: [comp("services", capacity_percent=(100.0, "percent", 0.0, 100.0))],
        SCHOOL_EID: [comp("services", capacity_percent=(100.0, "percent", 0.0, 100.0))],
        MARKET_EID: [comp("commerce", food_price=(100.0, "index", 0.0, 500.0))],
        "rail_depot": [comp("logistics", throughput_percent=(100.0, "percent", 0.0, 100.0))],
    }
    for farm in FARMS:
        _facility_specs[farm] = _farm_spec
    _facility_importance = {RESERVOIR_EID: 0.85, GRID_EID: 0.8,
                            "water_utility": 0.8, "steel_plant": 0.85,
                            "bottling_plant": 0.8}
    for eid, etype, name, parent in PLACES:
        add(world, eid, etype, name, parent, _facility_specs[eid],
            importance=_facility_importance.get(eid, 0.5))

    # ------------------------------------------------ population groups (generic)
    # Steel: 1800 labourers + 450 technicians + 150 management = 2400.
    # Bottling: 320 line + 80 technicians + 30 management = 430.
    def workforce(eid, name, parent, workers, income):
        add(world, eid, "population_group", name, parent,
            [comp("workforce", workers=(workers, "workers", 0.0, None),
                  avg_income=(income, "usd", 0.0, None),
                  grievance=(0.10, "index", 0.0, 1.0))])

    def residents(eid, name, parent, population, income):
        add(world, eid, "population_group", name, parent,
            [comp("society", population=(population, "people", 0.0, None),
                  household_income=(income, "usd", 0.0, None),
                  political_grievance=(0.10, "index", 0.0, 1.0))])

    workforce("pop_steel_labourers", "Steel Labourers", "steel_plant", 1800, 3800)
    workforce("pop_steel_technicians", "Steel Technicians", "steel_plant", 450, 5200)
    workforce("pop_steel_management", "Steel Management", "steel_plant", 150, 8200)
    workforce("pop_bottling_line", "Bottling Line Workers", "bottling_plant", 320, 3400)
    workforce("pop_bottling_technicians", "Bottling Technicians", "bottling_plant", 80, 4900)
    workforce("pop_bottling_management", "Bottling Management", "bottling_plant", 30, 7800)
    workforce("pop_farm_labourers", "Farm Labourers", FARMS[0], 520, 3000)
    workforce("pop_farm_supervisors", "Farm Supervisors", FARMS[0], 60, 4600)
    workforce("pop_hospital_staff", "Hospital Staff", HOSPITAL_EID, 180, 4400)
    workforce("pop_school_staff", "School Staff", SCHOOL_EID, 45, 4100)
    workforce("pop_market_traders", "Market Traders", MARKET_EID, 120, 3400)
    residents(RES_IRON_EID, f"{TOWN_IRON} Residents", TOWN_IRON_EID, 12000, 4000)
    residents(RES_GRAIN_EID, f"{TOWN_GRAIN} Residents", TOWN_GRAIN_EID, 9000, 3900)
    residents(RES_TIMBER_EID, f"{TOWN_TIMBER} Residents", TOWN_TIMBER_EID, 6000, 3600)

    # ------------------------------------------------ relationships
    rel(world, REGION_EID, COUNTRY_EID, "contains")
    rel(world, COUNTRY_EID, COUNTY_IRON_ID, "contains")
    rel(world, COUNTRY_EID, COUNTY_GRAIN_ID, "contains")
    rel(world, COUNTY_IRON_ID, TOWN_IRON_EID, "contains")
    rel(world, COUNTY_IRON_ID, TOWN_TIMBER_EID, "contains")
    rel(world, COUNTY_GRAIN_ID, TOWN_GRAIN_EID, "contains")
    for eid, _etype, _name, parent in GEOGRAPHY:
        if _etype == "suburb":
            rel(world, parent, eid, "contains")

    rel(world, GOV_EID, COUNTRY_EID, "governs", 1.0)
    for fid, _name, _inf, _sec, _opp, _wf in FACTIONS:
        rel(world, fid, GOV_EID, "faction_of", 0.9)
    for eid, _name, parent, _inf, _app in CHARACTERS:
        if parent == GOV_EID:
            rel(world, eid, GOV_EID, "leads", 1.0)
        elif parent.startswith("faction_"):
            rel(world, eid, parent, "leads")
        elif parent.startswith("town_"):
            rel(world, eid, parent, "mayor_of")
        else:
            rel(world, eid, parent, "directs")

    rel(world, RESERVOIR_EID, DAM_EID, "water_supply")
    rel(world, RESERVOIR_EID, TREATMENT_EID, "water_supply")
    rel(world, RESERVOIR_EID, "bottling_plant", "water_supply")
    rel(world, RESERVOIR_EID, "water_utility", "water_supply")
    for farm in FARMS:
        rel(world, RESERVOIR_EID, farm, "irrigation_supply")
    rel(world, DAM_EID, GRID_EID, "transmission")
    rel(world, GRID_EID, "steel_plant", "power_supply")
    rel(world, GRID_EID, "bottling_plant", "power_supply")
    rel(world, GRID_EID, HOSPITAL_EID, "power_supply")
    rel(world, GRID_EID, SCHOOL_EID, "power_supply")
    rel(world, GRID_EID, MARKET_EID, "power_supply")
    rel(world, "steel_plant", "rail_depot", "freight")
    for farm in FARMS:
        rel(world, farm, MARKET_EID, "food_supply")
    rel(world, TREATMENT_EID, TOWN_GRAIN_EID, "water_supply")
    rel(world, TREATMENT_EID, TOWN_IRON_EID, "water_supply")

    for gid, plant in [
        ("pop_steel_labourers", "steel_plant"), ("pop_steel_technicians", "steel_plant"),
        ("pop_steel_management", "steel_plant"),
        ("pop_bottling_line", "bottling_plant"), ("pop_bottling_technicians", "bottling_plant"),
        ("pop_bottling_management", "bottling_plant"),
        ("pop_farm_labourers", FARMS[0]), ("pop_farm_supervisors", FARMS[0]),
        ("pop_hospital_staff", HOSPITAL_EID), ("pop_school_staff", SCHOOL_EID),
        ("pop_market_traders", MARKET_EID),
    ]:
        rel(world, gid, plant, "employed_by")

    rel(world, RES_IRON_EID, TOWN_IRON_EID, "resides_in")
    rel(world, RES_GRAIN_EID, TOWN_GRAIN_EID, "resides_in")
    rel(world, RES_TIMBER_EID, TOWN_TIMBER_EID, "resides_in")
    rel(world, RES_IRON_EID, GOV_EID, "subject_to_jurisdiction", 0.7)
    rel(world, RES_GRAIN_EID, GOV_EID, "subject_to_jurisdiction", 0.7)
    rel(world, RES_TIMBER_EID, GOV_EID, "subject_to_jurisdiction", 0.7)
    return world




# ---------------------------------------------------------------- cascade
def cascade_model(em, state_store, gm, dirty_item, current_time):
    out = []
    eid = dirty_item.entity_id

    if eid == RESERVOIR_EID:
        storage = getv(em, RESERVOIR_EID, "hydrology", "storage")
        maybe(em, out, "water_utility", "market", "water_supply", storage, "reservoir constrains supply")
        maybe(em, out, "water_utility", "market", "water_price",
              min(500.0, 50.0 + max(0.0, 100.0 - storage) * 1.8), "buying-up raises water price")
        maybe(em, out, DAM_EID, "energy", "generation_mw",
              storage / 100.0 * 500.0, "low storage cuts hydro generation")
        maybe(em, out, TREATMENT_EID, "treatment", "throughput_percent",
              storage, "low storage cuts treatment throughput")
        for farm in FARMS:
            maybe(em, out, farm, "agriculture", "irrigation_available",
                  min(1.0, storage / 50.0), "reservoir constrains irrigation")
            maybe(em, out, farm, "agriculture", "crop_yield",
                  max(20.0, storage), "irrigation constrains yield")

    elif eid == "water_utility":
        price = getv(em, "water_utility", "market", "water_price")
        excess = max(0.0, price - 50.0)
        maybe(em, out, "bottling_plant", "industry", "water_cost", price, "water price is bottling input cost")
        maybe(em, out, "bottling_plant", "industry", "production_rate",
              max(25.0, 100.0 - excess * 0.45), "expensive water cuts bottling output")
        maybe(em, out, "bottling_plant", "industry", "profit_margin",
              max(-5.0, 28.0 - excess * 0.28), "expensive water squeezes bottling margin")

    elif eid == DAM_EID:
        gen = getv(em, DAM_EID, "energy", "generation_mw")
        maybe(em, out, GRID_EID, "energy", "electricity_price",
              min(500.0, 50.0 + max(0.0, 500.0 - gen) * 0.4), "hydro deficit raises power price")

    elif eid == GRID_EID:
        price = getv(em, GRID_EID, "energy", "electricity_price")
        excess = max(0.0, price - 50.0)
        maybe(em, out, "steel_plant", "industry", "production_rate",
              max(20.0, 100.0 - excess * 0.35), "expensive power cuts steel output")
        cap = max(50.0, 100.0 - excess * 0.20)
        maybe(em, out, HOSPITAL_EID, "services", "capacity_percent", cap, "power price cuts services")
        maybe(em, out, SCHOOL_EID, "services", "capacity_percent", cap, "power price cuts services")

    elif eid == "steel_plant":
        prod = getv(em, "steel_plant", "industry", "production_rate")
        f = prod / 100.0
        maybe(em, out, "steel_plant", "industry", "employment", f * 2400.0, "output sets steel employment")
        maybe(em, out, "pop_steel_labourers", "workforce", "workers", f * 1800.0, "steel output sets jobs")
        maybe(em, out, "pop_steel_technicians", "workforce", "workers", f * 450.0, "steel output sets jobs")
        maybe(em, out, "pop_steel_management", "workforce", "workers", 120.0 + f * 30.0, "management shrinks last")
        maybe(em, out, "pop_steel_labourers", "workforce", "avg_income", 3800.0 * (0.75 + 0.25 * f), "short hours cut pay")
        maybe(em, out, "pop_steel_technicians", "workforce", "avg_income", 5200.0 * (0.80 + 0.20 * f), "short hours cut pay")
        maybe(em, out, "pop_steel_management", "workforce", "avg_income", 8200.0 * (0.90 + 0.10 * f), "management pay cushioned")
        maybe(em, out, "pop_steel_labourers", "workforce", "grievance", min(1.0, 0.10 + (1 - f) * 0.60), "job/pay loss raises grievance")
        maybe(em, out, "pop_steel_technicians", "workforce", "grievance", min(1.0, 0.08 + (1 - f) * 0.40), "job/pay loss raises grievance")
        maybe(em, out, RES_IRON_EID, "society", "household_income",
              4000.0 * (0.75 + 0.25 * f), "steel town income follows the plant")
        maybe(em, out, RES_IRON_EID, "society", "political_grievance",
              min(1.0, 0.10 + (1 - f) * 0.90), "steel town grievance follows the plant")
        maybe(em, out, "rail_depot", "logistics", "throughput_percent", prod, "steel output sets freight")

    elif eid == "bottling_plant":
        prod = getv(em, "bottling_plant", "industry", "production_rate")
        f = prod / 100.0
        maybe(em, out, "bottling_plant", "industry", "employment", f * 430.0, "output sets bottling employment")
        maybe(em, out, "pop_bottling_line", "workforce", "workers", f * 320.0, "bottling output sets jobs")
        maybe(em, out, "pop_bottling_technicians", "workforce", "workers", f * 80.0, "bottling output sets jobs")
        maybe(em, out, "pop_bottling_management", "workforce", "workers", 25.0 + f * 5.0, "management shrinks last")
        maybe(em, out, "pop_bottling_line", "workforce", "avg_income", 3400.0 * (0.75 + 0.25 * f), "short hours cut pay")
        maybe(em, out, "pop_bottling_technicians", "workforce", "avg_income", 4900.0 * (0.80 + 0.20 * f), "short hours cut pay")
        maybe(em, out, "pop_bottling_management", "workforce", "avg_income", 7800.0 * (0.90 + 0.10 * f), "management pay cushioned")
        maybe(em, out, "pop_bottling_line", "workforce", "grievance", min(1.0, 0.10 + (1 - f) * 0.60), "job/pay loss raises grievance")
        price = getv(em, "water_utility", "market", "water_price") or 50.0
        maybe(em, out, RES_GRAIN_EID, "society", "household_income",
              3900.0 * (0.78 + 0.22 * f), "grain town income follows bottling")
        maybe(em, out, RES_GRAIN_EID, "society", "political_grievance",
              min(1.0, 0.10 + (1 - f) * 0.60 + max(0.0, price - 50.0) / 500.0),
              "bottling losses plus dear water raise grievance")

    elif eid in FARMS:
        yields = [getv(em, farm, "agriculture", "crop_yield") for farm in FARMS]
        avg_yield = sum(yields) / len(yields)
        f = avg_yield / 100.0
        maybe(em, out, "pop_farm_labourers", "workforce", "workers", f * 520.0, "yield sets farm jobs")
        maybe(em, out, "pop_farm_supervisors", "workforce", "workers", f * 60.0, "yield sets farm jobs")
        maybe(em, out, "pop_farm_labourers", "workforce", "avg_income", 3000.0 * (0.70 + 0.30 * f), "yield sets farm pay")
        maybe(em, out, "pop_farm_supervisors", "workforce", "avg_income", 4600.0 * (0.85 + 0.15 * f), "yield sets farm pay")
        maybe(em, out, "pop_farm_labourers", "workforce", "grievance", min(1.0, 0.10 + (1 - f) * 0.60), "yield loss raises grievance")
        maybe(em, out, MARKET_EID, "commerce", "food_price",
              min(300.0, 100.0 + max(0.0, 100.0 - avg_yield) * 0.9), "low yields raise food prices")
        maybe(em, out, RES_TIMBER_EID, "society", "household_income",
              3600.0 * (0.75 + 0.25 * f), "farm town income follows yields")
        maybe(em, out, RES_TIMBER_EID, "society", "political_grievance",
              min(1.0, 0.10 + (1 - f) * 0.70), "farm town grievance follows yields")

    elif eid == MARKET_EID:
        food = getv(em, MARKET_EID, "commerce", "food_price")
        maybe(em, out, "pop_market_traders", "workforce", "avg_income",
              3400.0 * (0.90 + 0.10 * food / 100.0), "food prices lift trader takings a little")

    elif eid in (HOSPITAL_EID, SCHOOL_EID):
        cap = getv(em, eid, "services", "capacity_percent")
        staff = "pop_hospital_staff" if eid == HOSPITAL_EID else "pop_school_staff"
        maybe(em, out, staff, "workforce", "grievance",
              min(1.0, 0.10 + (100.0 - cap) / 100.0 * 0.50), "service strain raises staff grievance")

    elif eid in RESIDENTS or eid == GOV_EID:
        grievances = [getv(em, r, "society", "political_grievance") for r in RESIDENTS]
        worst = max(g for g in grievances if g is not None)
        maybe(em, out, GOV_EID, "governance", "faction_tension",
              min(1.0, 0.20 + worst * 0.60), "town grievance raises faction tension")
        for fid, base in FACTION_BASE_TENSION.items():
            maybe(em, out, fid, "faction", "tension",
                  min(1.0, base + worst * 0.50), "town grievance raises faction tension")
    return out


# ---------------------------------------------------------------- snapshots
def snapshot(world):
    em = world.entity_manager
    farms = {farm: getv(em, farm, "agriculture", "crop_yield") for farm in FARMS}
    return {
        "reservoir_storage_mcm": getv(em, RESERVOIR_EID, "hydrology", "storage"),
        "water_supply_mcm": getv(em, "water_utility", "market", "water_supply"),
        "water_price": getv(em, "water_utility", "market", "water_price"),
        "dam_generation_mw": getv(em, DAM_EID, "energy", "generation_mw"),
        "electricity_price": getv(em, GRID_EID, "energy", "electricity_price"),
        "bottling_production_pct": getv(em, "bottling_plant", "industry", "production_rate"),
        "bottling_profit_margin_pct": getv(em, "bottling_plant", "industry", "profit_margin"),
        "bottling_water_cost": getv(em, "bottling_plant", "industry", "water_cost"),
        "steel_production_pct": getv(em, "steel_plant", "industry", "production_rate"),
        "steel_employment": getv(em, "steel_plant", "industry", "employment"),
        "farm_yields_tons": farms,
        "avg_farm_yield_tons": sum(farms.values()) / len(farms),
        "food_price_index": getv(em, MARKET_EID, "commerce", "food_price"),
        "steel_labourers_workers": getv(em, "pop_steel_labourers", "workforce", "workers"),
        "steel_labourers_income": getv(em, "pop_steel_labourers", "workforce", "avg_income"),
        "bottling_line_workers": getv(em, "pop_bottling_line", "workforce", "workers"),
        "bottling_line_income": getv(em, "pop_bottling_line", "workforce", "avg_income"),
        "farm_labourers_workers": getv(em, "pop_farm_labourers", "workforce", "workers"),
        "farm_labourers_income": getv(em, "pop_farm_labourers", "workforce", "avg_income"),
        "iron_town_income": getv(em, RES_IRON_EID, "society", "household_income"),
        "iron_town_grievance": getv(em, RES_IRON_EID, "society", "political_grievance"),
        "grain_town_income": getv(em, RES_GRAIN_EID, "society", "household_income"),
        "grain_town_grievance": getv(em, RES_GRAIN_EID, "society", "political_grievance"),
        "timber_town_income": getv(em, RES_TIMBER_EID, "society", "household_income"),
        "timber_town_grievance": getv(em, RES_TIMBER_EID, "society", "political_grievance"),
        "government_reserves": getv(em, GOV_EID, "governance", "emergency_reserves"),
        "government_faction_tension": getv(em, GOV_EID, "governance", "faction_tension"),
    }


def print_snapshot(label, snap):
    print(f"\n--- {label} ---")
    for key, value in snap.items():
        if isinstance(value, dict):
            print(f"  {key}: " + ", ".join(f"{k}={v:.1f}" for k, v in value.items()))
        elif isinstance(value, float):
            print(f"  {key}: {value:.2f}")
        else:
            print(f"  {key}: {value}")


def faction_tensions(world):
    em = world.entity_manager
    out = {}
    for fid in FACTION_BASE_TENSION:
        ent = em.get_entity(fid)
        out[ent.name if ent else fid] = getv(em, fid, "faction", "tension")
    return out


def _event_link(event):
    safe = event.name.replace(" ", "_").replace(":", "").replace("/", "_")
    return f"[[Events/Day_{int(event.time):04d}_{safe}|{event.name}]]"


def write_daily_report(world, day, committed, snap):
    """One note per simulated day in Reports/Days/.

    Reuses the existing rollup summariser (summarize_period) for the
    day's events/transitions, then adds the day's headline state numbers
    -- which the weekly/monthly rollups do not carry -- and the
    faction/government picture. The existing exporter only writes
    weekly/monthly rollups, so daily notes are written here, in the
    new Detailed_Vault only, and are not deleted by sync_to_obsidian
    (it never touches Reports/Days/).
    """
    days_dir = VAULT / "Reports" / "Days"
    days_dir.mkdir(parents=True, exist_ok=True)
    report = summarize_period(world.committed_history,
                              world.state_store.get_history(), day, day + 1)
    transitions = [r for r in world.state_store.get_history()
                   if int(r.simulation_time) == day]
    tensions = faction_tensions(world)
    lines = [
        "---", "report_type: daily_report", f"period_day: {day}", "---",
        f"# Day {day} Report", "",
        f"Simulation day **{day}**.",
        f"- **Committed events**: `{len(report['events'])}`",
        f"- **State transitions**: `{len(transitions)}`",
        "",
        "## Headline State",
        f"- **Reservoir storage**: `{snap['reservoir_storage_mcm']:.2f} mcm`",
        f"- **Water supply**: `{snap['water_supply_mcm']:.2f} mcm`",
        f"- **Water price**: `{snap['water_price']:.2f} usd_mcm`",
        f"- **Hydro generation**: `{snap['dam_generation_mw']:.2f} mw`",
        f"- **Electricity price**: `{snap['electricity_price']:.2f} usd_mwh`",
        f"- **Bottling production**: `{snap['bottling_production_pct']:.2f} percent` "
        f"(margin `{snap['bottling_profit_margin_pct']:.2f} percent`, "
        f"water cost `{snap['bottling_water_cost']:.2f} usd_mcm`)",
        f"- **Steel production**: `{snap['steel_production_pct']:.2f} percent` "
        f"(employment `{snap['steel_employment']:.0f} workers`)",
        f"- **Farm yields**: " + ", ".join(
            f"{k} `{v:.1f} tons`" for k, v in snap["farm_yields_tons"].items()),
        f"- **Average farm yield**: `{snap['avg_farm_yield_tons']:.2f} tons`",
        f"- **Food price index**: `{snap['food_price_index']:.2f}`",
        f"- **Steel labourers**: `{snap['steel_labourers_workers']:.0f} workers` at "
        f"`{snap['steel_labourers_income']:.0f} usd`",
        f"- **Bottling line workers**: `{snap['bottling_line_workers']:.0f} workers` at "
        f"`{snap['bottling_line_income']:.0f} usd`",
        f"- **Farm labourers**: `{snap['farm_labourers_workers']:.0f} workers` at "
        f"`{snap['farm_labourers_income']:.0f} usd`",
        f"- **{TOWN_IRON} residents**: `{snap["iron_town_income"]:.0f} usd`, "
        f"grievance `{snap["iron_town_grievance"]:.2f}`",
        f"- **{TOWN_GRAIN} residents**: `{snap["grain_town_income"]:.0f} usd`, "
        f"grievance `{snap["grain_town_grievance"]:.2f}`",
        f"- **{TOWN_TIMBER} residents**: `{snap["timber_town_income"]:.0f} usd`, "
        f"grievance `{snap["timber_town_grievance"]:.2f}`",
        "",
        "## Government and Factions",
        f"- **Emergency reserves**: `{snap['government_reserves']:.2f} million_usd`",
        f"- **Government faction tension**: `{snap['government_faction_tension']:.2f}`",
    ]
    for name, tension in tensions.items():
        lines.append(f"- **{name} tension**: `{tension:.2f}`")
    lines += ["", "## Events This Day"]
    day_events = [e for e in committed if int(e.time) == day] or report["events"]
    if day_events:
        for event in day_events:
            lines.append(f"- Day {event.time:.0f}: {_event_link(event)} "
                         f"({event.event_type}, source `{event.source}`) -- {event.description}")
    else:
        lines.append("- No committed events this day.")
    lines += ["", "## Event Types"]
    if report["event_types"]:
        lines.extend(f"- `{kind}`: `{count}`" for kind, count in sorted(report["event_types"].items()))
    else:
        lines.append("- No committed events in this period.")
    lines += ["", "## State Transitions This Day"]
    if transitions:
        for tr in transitions:
            lines.append(f"- **{tr.entity_id}** (`{tr.component_type}.{tr.attribute}`): "
                         f"`{tr.old_value}` -> `{tr.new_value}`")
    else:
        lines.append("- No state transitions this day.")
    lines.append("")
    path = days_dir / f"Day_{day:04d}.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    return str(path)


def write_weekly_report(world, before, after_drought, after_response):
    """Run-specific weekly summary, alongside the exporter's Week_001.md.

    Covers simulation days 0-6 (both run days fall in it), reusing
    summarize_period, and carries the before/drought/response numbers
    that the generic weekly rollup does not.
    """
    weeks_dir = VAULT / "Reports" / "Weeks"
    weeks_dir.mkdir(parents=True, exist_ok=True)
    report = summarize_period(world.committed_history,
                              world.state_store.get_history(), 0, 7)
    tensions = faction_tensions(world)
    lines = [
        "---", "report_type: weekly_report", "period_start: 0", "period_end: 6", "---",
        "# Week 1 -- Detailed World Run", "",
        "Simulation days **0-6**. This run covers two simulated days: "
        "Day 1, the severe drought, and Day 2, the government subsidy response.",
        f"- **Committed events**: `{len(report['events'])}`",
        f"- **State transitions in week**: `{len(report['transitions'])}`",
        "",
        "## Drought Cascade: Before -> After Drought -> After Response",
        "| Measure | Before | After drought | After response |",
        "|---|---|---|---|",
        f"| Reservoir storage (mcm) | {before['reservoir_storage_mcm']:.2f} | {after_drought['reservoir_storage_mcm']:.2f} | {after_response['reservoir_storage_mcm']:.2f} |",
        f"| Water price | {before['water_price']:.2f} | {after_drought['water_price']:.2f} | {after_response['water_price']:.2f} |",
        f"| Electricity price | {before['electricity_price']:.2f} | {after_drought['electricity_price']:.2f} | {after_response['electricity_price']:.2f} |",
        f"| Bottling production (%) | {before['bottling_production_pct']:.2f} | {after_drought['bottling_production_pct']:.2f} | {after_response['bottling_production_pct']:.2f} |",
        f"| Bottling margin (%) | {before['bottling_profit_margin_pct']:.2f} | {after_drought['bottling_profit_margin_pct']:.2f} | {after_response['bottling_profit_margin_pct']:.2f} |",
        f"| Steel production (%) | {before['steel_production_pct']:.2f} | {after_drought['steel_production_pct']:.2f} | {after_response['steel_production_pct']:.2f} |",
        f"| Avg farm yield (tons) | {before['avg_farm_yield_tons']:.2f} | {after_drought['avg_farm_yield_tons']:.2f} | {after_response['avg_farm_yield_tons']:.2f} |",
        f"| Steel labourer income | {before['steel_labourers_income']:.0f} | {after_drought['steel_labourers_income']:.0f} | {after_response['steel_labourers_income']:.0f} |",
        f"| Grain town grievance | {before["grain_town_grievance"]:.2f} | {after_drought["grain_town_grievance"]:.2f} | {after_response["grain_town_grievance"]:.2f} |",
        f"| Iron town grievance | {before["iron_town_grievance"]:.2f} | {after_drought["iron_town_grievance"]:.2f} | {after_response["iron_town_grievance"]:.2f} |",
        f"| Government reserves | {before['government_reserves']:.2f} | {after_drought['government_reserves']:.2f} | {after_response['government_reserves']:.2f} |",
        f"| Government faction tension | {before['government_faction_tension']:.2f} | {after_drought['government_faction_tension']:.2f} | {after_response['government_faction_tension']:.2f} |",
        "",
        "## Government and Faction Response",
        f"Day 2 was the Government of {COUNTRY_NAME} emergency water and energy subsidy: "
        "water price -40 and electricity price -30, paid from emergency reserves (-20). "
        "It eased bottling and steel output but did not restore the reservoir, "
        "so production stayed below pre-drought levels.",
    ]
    for name, tension in tensions.items():
        lines.append(f"- **{name} tension**: `{tension:.2f}`")
    lines += ["", "## Events This Week"]
    if report["events"]:
        for event in report["events"]:
            lines.append(f"- Day {event.time:.0f}: {_event_link(event)} ({event.event_type})")
    else:
        lines.append("- No committed events in this period.")
    lines.append("")
    path = weeks_dir / "Week_001_Detailed_Run.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    return str(path)


def run():
    world = build_world()
    world.register_deterministic_system(cascade_model)

    before = snapshot(world)
    print_snapshot("BEFORE DROUGHT", before)

    drought = SimulationEvent(
        event_id="evt_drought_detailed_001", time=1.0, event_type="severe_drought",
        name=f"Severe Drought in {REGION_NAME} Region",
        description=(f"Precipitation collapses across {REGION_NAME}. Households and firms "
                     "buy up water, the reservoir is drawn down, and water and power "
                     "prices rise through the whole supply chain."),
        source="hazard", affected_entities=[RESERVOIR_EID],
        immediate_effects=[StateMutation(
            entity_id=RESERVOIR_EID, component_type="hydrology",
            attribute="storage", delta=-60.0, reason="drought drawdown")],
        significance=0.95)
    world.schedule_event(drought)
    committed = world.step()
    print(f"\nDay 1: drought step committed {len(committed)} event(s): "
          f"{[e.event_id for e in committed]}")
    after_drought = snapshot(world)
    print_snapshot("AFTER DROUGHT (before government response)", after_drought)
    print(f"Daily report: {write_daily_report(world, 1, committed, after_drought)}")

    # Day 2: the government itself acts -- a scripted, deterministic event,
    # not an LLM decision. It subsidises water and power from reserves.
    response = SimulationEvent(
        event_id="evt_gov_response_002", time=2.0, event_type="government_response",
        name="Government Emergency Water and Energy Subsidy",
        description=("Facing rising grievance and faction tension, the Government of "
                     f"{COUNTRY_NAME} subsidises water and electricity from emergency reserves. "
                     "This eases, but does not erase, the drought cascade."),
        source="agent", actor_id=GOV_EID,
        causal_parents=["evt_drought_detailed_001"],
        affected_entities=["water_utility", GRID_EID, GOV_EID],
        immediate_effects=[
            StateMutation(entity_id="water_utility", component_type="market",
                          attribute="water_price", delta=-40.0, reason="water subsidy"),
            StateMutation(entity_id=GRID_EID, component_type="energy",
                          attribute="electricity_price", delta=-30.0, reason="energy subsidy"),
            StateMutation(entity_id=GOV_EID, component_type="governance",
                          attribute="emergency_reserves", delta=-20.0, reason="subsidy cost"),
        ],
        significance=0.85)
    world.schedule_event(response)
    committed2 = world.step()
    print(f"\nDay 2: government response step committed {len(committed2)} event(s): "
          f"{[e.event_id for e in committed2]}")
    after_response = snapshot(world)
    print_snapshot("AFTER GOVERNMENT RESPONSE", after_response)
    print(f"Daily report: {write_daily_report(world, 2, committed2, after_response)}")

    world.sync_to_obsidian()
    print(f"Weekly report: {write_weekly_report(world, before, after_drought, after_response)}")
    print(f"\nExported Detailed_Vault to {VAULT}")
    print(f"Entities: {len(world.entity_manager.list_entities())}, "
          f"committed events: {len(world.committed_history)}")
    return world, before, after_drought, after_response


if __name__ == "__main__":
    run()

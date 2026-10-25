"""Super-detailed Vespera world: government factions, counties/towns/suburbs,
facilities, and split worker groups, with a branching drought cascade.

NEW script and NEW vault only. It does not touch run_demo.py,
run_stochastic_demo.py, vault/, or Vespera_Vault/.

No LLM is called and no voting system is built. Government "response" here
is a deterministic, scripted Day-2 event plus deterministic faction-tension
recalculation -- the rule-based seam the existing engine already provides.

Run:  python run_detailed_world.py
Vault: Detailed_Vault/ (next to this script)
"""
from __future__ import annotations

import os
from pathlib import Path

from vespera.simulation import VesperaWorld
from vespera.core.envelope import EntityEnvelope, Component
from vespera.core.types import scalar_val
from vespera.core.relationships import Relationship, Directionality
from vespera.core.events import SimulationEvent, StateMutation
from vespera.persistence.rollups import summarize_period

ROOT = Path(__file__).resolve().parent
VAULT = ROOT / "Detailed_Vault"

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
FARMS = ["farm_northfield", "farm_lakeside", "farm_harrow"]
RESIDENTS = ["pop_ironbridge_residents", "pop_lakeside_residents", "pop_harrow_residents"]
FACTION_BASE_TENSION = {
    "faction_industrial": 0.20,
    "faction_agrarian": 0.25,
    "faction_fiscal": 0.15,
    "faction_labour": 0.30,
    "faction_green": 0.25,
}


def build_world():
    os.makedirs(VAULT, exist_ok=True)
    world = VesperaWorld(vault_path=str(VAULT), world_seed=20261024)

    # ------------------------------------------------ geography
    add(world, "continent_aurelia", "continent", "Aurelia", None,
        [comp("geography", x=(0.0, "degrees", None, None), y=(0.0, "degrees", None, None))],
        importance=0.9)
    add(world, "region_meridian", "region", "Meridian Region", "continent_aurelia",
        [comp("geography", x=(4.0, "degrees", None, None), y=(7.0, "degrees", None, None)),
         comp("weather", cloud_cover=(0.15, "fraction", 0.0, 1.0),
              precipitation=(0.0, "mcm", 0.0, None), evaporation=(0.0, "mcm", 0.0, None))],
        importance=0.9)
    add(world, "country_valdris", "country", "Valdris", "region_meridian",
        [comp("geography", x=(5.0, "degrees", None, None), y=(7.0, "degrees", None, None)),
         comp("economy", gdp_index=(100.0, "index", 0.0, None),
              treasury=(120.0, "million_usd", 0.0, None))],
        importance=0.95)
    add(world, "county_northfield", "county", "Northfield County", "country_valdris",
        [comp("geography", x=(5.5, "degrees", None, None), y=(7.5, "degrees", None, None))])
    add(world, "county_southport", "county", "Southport County", "country_valdris",
        [comp("geography", x=(6.0, "degrees", None, None), y=(6.5, "degrees", None, None))])
    add(world, "town_ironbridge", "town", "Ironbridge", "county_northfield",
        [comp("geography", x=(5.6, "degrees", None, None), y=(7.6, "degrees", None, None))])
    add(world, "town_lakeside", "town", "Lakeside", "county_southport",
        [comp("geography", x=(6.1, "degrees", None, None), y=(6.6, "degrees", None, None))])
    add(world, "town_harrowfield", "town", "Harrowfield", "county_northfield",
        [comp("geography", x=(5.2, "degrees", None, None), y=(7.2, "degrees", None, None))])
    for eid, name, town in [
        ("suburb_ironworks", "Ironworks Suburb", "town_ironbridge"),
        ("suburb_northgate", "Northgate Suburb", "town_ironbridge"),
        ("suburb_lakeshore", "Lakeshore Suburb", "town_lakeside"),
        ("suburb_harbourview", "Harbourview Suburb", "town_lakeside"),
        ("suburb_greenfield", "Greenfield Suburb", "town_harrowfield"),
    ]:
        add(world, eid, "suburb", name, town)

    # ------------------------------------------------ government + factions
    add(world, "government_valdris", "government", "Government of Valdris",
        "country_valdris",
        [comp("governance", emergency_reserves=(120.0, "million_usd", 0.0, None),
              faction_tension=(0.20, "index", 0.0, 1.0))], importance=0.95)
    factions = [
        ("faction_industrial", "Industrial Bloc", 0.28),
        ("faction_agrarian", "Agrarian League", 0.22),
        ("faction_fiscal", "Fiscal Conservatives", 0.18),
        ("faction_labour", "Labour Alliance", 0.20),
        ("faction_green", "Green Accord", 0.12),
    ]
    for eid, name, influence in factions:
        add(world, eid, "faction", name, "government_valdris",
            [comp("faction", influence=(influence, "fraction", 0.0, 1.0),
                  tension=(0.20, "index", 0.0, 1.0))], importance=0.7)

    # ------------------------------------------------ named characters only
    # Everyone else is a generic population group (see below).
    persons = [
        ("person_elena_voss", "Chancellor Elena Voss", "government_valdris", 0.90, 0.62),
        ("person_marcus_thorne", "Marcus Thorne, Industrial Bloc Leader", "faction_industrial", 0.75, 0.58),
        ("person_ada_lindqvist", "Ada Lindqvist, Agrarian League Leader", "faction_agrarian", 0.72, 0.61),
        ("person_hugo_reyes", "Hugo Reyes, Fiscal Conservative Leader", "faction_fiscal", 0.70, 0.55),
        ("person_mara_okonkwo", "Mara Okonkwo, Labour Alliance Leader", "faction_labour", 0.74, 0.66),
        ("person_jonas_berg", "Jonas Berg, Green Accord Leader", "faction_green", 0.68, 0.60),
        ("person_tomas_keller", "Mayor Tomas Keller of Ironbridge", "town_ironbridge", 0.65, 0.57),
        ("person_priya_nair", "Mayor Priya Nair of Lakeside", "town_lakeside", 0.65, 0.64),
        ("person_samuel_ortiz", "Mayor Samuel Ortiz of Harrowfield", "town_harrowfield", 0.62, 0.59),
        ("person_ingrid_halvorsen", "Ingrid Halvorsen, Steel Works Director", "steel_plant", 0.70, 0.60),
        ("person_kenji_tanaka", "Kenji Tanaka, Bottling Plant Director", "bottling_plant", 0.68, 0.58),
        ("person_lucia_fernandez", "Lucia Fernandez, Farm Cooperative Director", "farm_northfield", 0.66, 0.63),
        ("person_amara_haddad", "Dr. Amara Haddad, Hospital Director", "hospital_ironbridge", 0.66, 0.71),
        ("person_ruth_adler", "Principal Ruth Adler, Harrowfield High", "school_harrowfield", 0.60, 0.68),
    ]
    for eid, name, parent, influence, approval in persons:
        add(world, eid, "person", name, parent,
            [comp("leadership", influence=(influence, "fraction", 0.0, 1.0),
                  approval=(approval, "fraction", 0.0, 1.0))], importance=0.7)

    # ------------------------------------------------ facilities
    add(world, "reservoir_meridian", "reservoir", "Meridian Reservoir", "town_lakeside",
        [comp("hydrology", storage=(100.0, "mcm", 0.0, 100.0))], importance=0.85)
    add(world, "dam_meridian", "facility", "Meridian Hydro Dam", "town_lakeside",
        [comp("energy", generation_mw=(500.0, "mw", 0.0, 500.0))])
    add(world, "grid_valdris", "infrastructure", "Valdris Power Grid", "country_valdris",
        [comp("energy", electricity_price=(50.0, "usd_mwh", 10.0, 500.0))], importance=0.8)
    add(world, "water_utility", "infrastructure", "Meridian Water Authority", "country_valdris",
        [comp("market", water_price=(50.0, "usd_mcm", 10.0, 500.0),
              water_supply=(100.0, "mcm", 0.0, 200.0))], importance=0.8)
    add(world, "treatment_lakeside", "facility", "Lakeside Water Treatment Works", "town_lakeside",
        [comp("treatment", throughput_percent=(100.0, "percent", 0.0, 100.0))])
    add(world, "steel_plant", "facility", "Ironbridge Steel Works", "town_ironbridge",
        [comp("industry", production_rate=(100.0, "percent", 0.0, 100.0),
              employment=(2400.0, "workers", 0.0, None))], importance=0.85)
    add(world, "bottling_plant", "facility", "Clearwater Bottling Plant", "town_lakeside",
        [comp("industry", production_rate=(100.0, "percent", 0.0, 100.0),
              water_cost=(50.0, "usd_mcm", 0.0, 500.0),
              profit_margin=(28.0, "percent", -20.0, 50.0),
              employment=(430.0, "workers", 0.0, None))], importance=0.8)
    farm_specs = [
        ("farm_northfield", "Northfield Grain Farm", "town_harrowfield"),
        ("farm_lakeside", "Lakeside Vegetable Farm", "town_lakeside"),
        ("farm_harrow", "Harrowfield Dairy Farm", "town_harrowfield"),
    ]
    for eid, name, town in farm_specs:
        add(world, eid, "farm", name, town,
            [comp("agriculture", crop_yield=(100.0, "tons", 0.0, 150.0),
                  irrigation_available=(1.0, "fraction", 0.0, 1.0))])
    add(world, "hospital_ironbridge", "facility", "Ironbridge General Hospital", "town_ironbridge",
        [comp("services", capacity_percent=(100.0, "percent", 0.0, 100.0))])
    add(world, "school_harrowfield", "facility", "Harrowfield High School", "town_harrowfield",
        [comp("services", capacity_percent=(100.0, "percent", 0.0, 100.0))])
    add(world, "market_lakeside", "facility", "Lakeside Central Market", "town_lakeside",
        [comp("commerce", food_price=(100.0, "index", 0.0, 500.0))])
    add(world, "rail_depot", "facility", "Ironbridge Rail Depot", "town_ironbridge",
        [comp("logistics", throughput_percent=(100.0, "percent", 0.0, 100.0))])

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
    workforce("pop_farm_labourers", "Farm Labourers", "farm_northfield", 520, 3000)
    workforce("pop_farm_supervisors", "Farm Supervisors", "farm_northfield", 60, 4600)
    workforce("pop_hospital_staff", "Hospital Staff", "hospital_ironbridge", 180, 4400)
    workforce("pop_school_staff", "School Staff", "school_harrowfield", 45, 4100)
    workforce("pop_market_traders", "Market Traders", "market_lakeside", 120, 3400)
    residents("pop_ironbridge_residents", "Ironbridge Residents", "town_ironbridge", 12000, 4000)
    residents("pop_lakeside_residents", "Lakeside Residents", "town_lakeside", 9000, 3900)
    residents("pop_harrow_residents", "Harrowfield Residents", "town_harrowfield", 6000, 3600)

    # ------------------------------------------------ relationships
    rel(world, "region_meridian", "country_valdris", "contains")
    rel(world, "country_valdris", "county_northfield", "contains")
    rel(world, "country_valdris", "county_southport", "contains")
    rel(world, "county_northfield", "town_ironbridge", "contains")
    rel(world, "county_northfield", "town_harrowfield", "contains")
    rel(world, "county_southport", "town_lakeside", "contains")
    rel(world, "town_ironbridge", "suburb_ironworks", "contains")
    rel(world, "town_ironbridge", "suburb_northgate", "contains")
    rel(world, "town_lakeside", "suburb_lakeshore", "contains")
    rel(world, "town_lakeside", "suburb_harbourview", "contains")
    rel(world, "town_harrowfield", "suburb_greenfield", "contains")

    rel(world, "government_valdris", "country_valdris", "governs", 1.0)
    for fid, _, _ in factions:
        rel(world, fid, "government_valdris", "faction_of", 0.9)
    rel(world, "person_elena_voss", "government_valdris", "leads", 1.0)
    rel(world, "person_marcus_thorne", "faction_industrial", "leads")
    rel(world, "person_ada_lindqvist", "faction_agrarian", "leads")
    rel(world, "person_hugo_reyes", "faction_fiscal", "leads")
    rel(world, "person_mara_okonkwo", "faction_labour", "leads")
    rel(world, "person_jonas_berg", "faction_green", "leads")
    rel(world, "person_tomas_keller", "town_ironbridge", "mayor_of")
    rel(world, "person_priya_nair", "town_lakeside", "mayor_of")
    rel(world, "person_samuel_ortiz", "town_harrowfield", "mayor_of")
    rel(world, "person_ingrid_halvorsen", "steel_plant", "directs")
    rel(world, "person_kenji_tanaka", "bottling_plant", "directs")
    rel(world, "person_lucia_fernandez", "farm_northfield", "directs")
    rel(world, "person_amara_haddad", "hospital_ironbridge", "directs")
    rel(world, "person_ruth_adler", "school_harrowfield", "directs")

    rel(world, "reservoir_meridian", "dam_meridian", "water_supply")
    rel(world, "reservoir_meridian", "treatment_lakeside", "water_supply")
    rel(world, "reservoir_meridian", "bottling_plant", "water_supply")
    rel(world, "reservoir_meridian", "water_utility", "water_supply")
    for farm in FARMS:
        rel(world, "reservoir_meridian", farm, "irrigation_supply")
    rel(world, "dam_meridian", "grid_valdris", "transmission")
    rel(world, "grid_valdris", "steel_plant", "power_supply")
    rel(world, "grid_valdris", "bottling_plant", "power_supply")
    rel(world, "grid_valdris", "hospital_ironbridge", "power_supply")
    rel(world, "grid_valdris", "school_harrowfield", "power_supply")
    rel(world, "grid_valdris", "market_lakeside", "power_supply")
    rel(world, "steel_plant", "rail_depot", "freight")
    for farm in FARMS:
        rel(world, farm, "market_lakeside", "food_supply")
    rel(world, "treatment_lakeside", "town_lakeside", "water_supply")
    rel(world, "treatment_lakeside", "town_ironbridge", "water_supply")

    for gid, plant in [
        ("pop_steel_labourers", "steel_plant"), ("pop_steel_technicians", "steel_plant"),
        ("pop_steel_management", "steel_plant"),
        ("pop_bottling_line", "bottling_plant"), ("pop_bottling_technicians", "bottling_plant"),
        ("pop_bottling_management", "bottling_plant"),
        ("pop_farm_labourers", "farm_northfield"), ("pop_farm_supervisors", "farm_northfield"),
        ("pop_hospital_staff", "hospital_ironbridge"), ("pop_school_staff", "school_harrowfield"),
        ("pop_market_traders", "market_lakeside"),
    ]:
        rel(world, gid, plant, "employed_by")
    rel(world, "pop_ironbridge_residents", "town_ironbridge", "resides_in")
    rel(world, "pop_lakeside_residents", "town_lakeside", "resides_in")
    rel(world, "pop_harrow_residents", "town_harrowfield", "resides_in")
    rel(world, "pop_ironbridge_residents", "government_valdris", "subject_to_jurisdiction", 0.7)
    rel(world, "pop_lakeside_residents", "government_valdris", "subject_to_jurisdiction", 0.7)
    rel(world, "pop_harrow_residents", "government_valdris", "subject_to_jurisdiction", 0.7)
    return world


# ---------------------------------------------------------------- cascade
def cascade_model(em, state_store, gm, dirty_item, current_time):
    out = []
    eid = dirty_item.entity_id

    if eid == "reservoir_meridian":
        storage = getv(em, "reservoir_meridian", "hydrology", "storage")
        maybe(em, out, "water_utility", "market", "water_supply", storage, "reservoir constrains supply")
        maybe(em, out, "water_utility", "market", "water_price",
              min(500.0, 50.0 + max(0.0, 100.0 - storage) * 1.8), "buying-up raises water price")
        maybe(em, out, "dam_meridian", "energy", "generation_mw",
              storage / 100.0 * 500.0, "low storage cuts hydro generation")
        maybe(em, out, "treatment_lakeside", "treatment", "throughput_percent",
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

    elif eid == "dam_meridian":
        gen = getv(em, "dam_meridian", "energy", "generation_mw")
        maybe(em, out, "grid_valdris", "energy", "electricity_price",
              min(500.0, 50.0 + max(0.0, 500.0 - gen) * 0.4), "hydro deficit raises power price")

    elif eid == "grid_valdris":
        price = getv(em, "grid_valdris", "energy", "electricity_price")
        excess = max(0.0, price - 50.0)
        maybe(em, out, "steel_plant", "industry", "production_rate",
              max(20.0, 100.0 - excess * 0.35), "expensive power cuts steel output")
        cap = max(50.0, 100.0 - excess * 0.20)
        maybe(em, out, "hospital_ironbridge", "services", "capacity_percent", cap, "power price cuts services")
        maybe(em, out, "school_harrowfield", "services", "capacity_percent", cap, "power price cuts services")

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
        maybe(em, out, "pop_ironbridge_residents", "society", "household_income",
              4000.0 * (0.75 + 0.25 * f), "steel town income follows the plant")
        maybe(em, out, "pop_ironbridge_residents", "society", "political_grievance",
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
        maybe(em, out, "pop_lakeside_residents", "society", "household_income",
              3900.0 * (0.78 + 0.22 * f), "lakeside income follows bottling")
        maybe(em, out, "pop_lakeside_residents", "society", "political_grievance",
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
        maybe(em, out, "market_lakeside", "commerce", "food_price",
              min(300.0, 100.0 + max(0.0, 100.0 - avg_yield) * 0.9), "low yields raise food prices")
        maybe(em, out, "pop_harrow_residents", "society", "household_income",
              3600.0 * (0.75 + 0.25 * f), "farm town income follows yields")
        maybe(em, out, "pop_harrow_residents", "society", "political_grievance",
              min(1.0, 0.10 + (1 - f) * 0.70), "farm town grievance follows yields")

    elif eid == "market_lakeside":
        food = getv(em, "market_lakeside", "commerce", "food_price")
        maybe(em, out, "pop_market_traders", "workforce", "avg_income",
              3400.0 * (0.90 + 0.10 * food / 100.0), "food prices lift trader takings a little")

    elif eid in ("hospital_ironbridge", "school_harrowfield"):
        cap = getv(em, eid, "services", "capacity_percent")
        staff = "pop_hospital_staff" if eid == "hospital_ironbridge" else "pop_school_staff"
        maybe(em, out, staff, "workforce", "grievance",
              min(1.0, 0.10 + (100.0 - cap) / 100.0 * 0.50), "service strain raises staff grievance")

    elif eid in RESIDENTS or eid == "government_valdris":
        grievances = [getv(em, r, "society", "political_grievance") for r in RESIDENTS]
        worst = max(g for g in grievances if g is not None)
        maybe(em, out, "government_valdris", "governance", "faction_tension",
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
        "reservoir_storage_mcm": getv(em, "reservoir_meridian", "hydrology", "storage"),
        "water_supply_mcm": getv(em, "water_utility", "market", "water_supply"),
        "water_price": getv(em, "water_utility", "market", "water_price"),
        "dam_generation_mw": getv(em, "dam_meridian", "energy", "generation_mw"),
        "electricity_price": getv(em, "grid_valdris", "energy", "electricity_price"),
        "bottling_production_pct": getv(em, "bottling_plant", "industry", "production_rate"),
        "bottling_profit_margin_pct": getv(em, "bottling_plant", "industry", "profit_margin"),
        "bottling_water_cost": getv(em, "bottling_plant", "industry", "water_cost"),
        "steel_production_pct": getv(em, "steel_plant", "industry", "production_rate"),
        "steel_employment": getv(em, "steel_plant", "industry", "employment"),
        "farm_yields_tons": farms,
        "avg_farm_yield_tons": sum(farms.values()) / len(farms),
        "food_price_index": getv(em, "market_lakeside", "commerce", "food_price"),
        "steel_labourers_workers": getv(em, "pop_steel_labourers", "workforce", "workers"),
        "steel_labourers_income": getv(em, "pop_steel_labourers", "workforce", "avg_income"),
        "bottling_line_workers": getv(em, "pop_bottling_line", "workforce", "workers"),
        "bottling_line_income": getv(em, "pop_bottling_line", "workforce", "avg_income"),
        "farm_labourers_workers": getv(em, "pop_farm_labourers", "workforce", "workers"),
        "farm_labourers_income": getv(em, "pop_farm_labourers", "workforce", "avg_income"),
        "ironbridge_income": getv(em, "pop_ironbridge_residents", "society", "household_income"),
        "ironbridge_grievance": getv(em, "pop_ironbridge_residents", "society", "political_grievance"),
        "lakeside_income": getv(em, "pop_lakeside_residents", "society", "household_income"),
        "lakeside_grievance": getv(em, "pop_lakeside_residents", "society", "political_grievance"),
        "harrow_income": getv(em, "pop_harrow_residents", "society", "household_income"),
        "harrow_grievance": getv(em, "pop_harrow_residents", "society", "political_grievance"),
        "government_reserves": getv(em, "government_valdris", "governance", "emergency_reserves"),
        "government_faction_tension": getv(em, "government_valdris", "governance", "faction_tension"),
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
        f"- **Ironbridge residents**: `{snap['ironbridge_income']:.0f} usd`, "
        f"grievance `{snap['ironbridge_grievance']:.2f}`",
        f"- **Lakeside residents**: `{snap['lakeside_income']:.0f} usd`, "
        f"grievance `{snap['lakeside_grievance']:.2f}`",
        f"- **Harrowfield residents**: `{snap['harrow_income']:.0f} usd`, "
        f"grievance `{snap['harrow_grievance']:.2f}`",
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
        f"| Lakeside grievance | {before['lakeside_grievance']:.2f} | {after_drought['lakeside_grievance']:.2f} | {after_response['lakeside_grievance']:.2f} |",
        f"| Ironbridge grievance | {before['ironbridge_grievance']:.2f} | {after_drought['ironbridge_grievance']:.2f} | {after_response['ironbridge_grievance']:.2f} |",
        f"| Government reserves | {before['government_reserves']:.2f} | {after_drought['government_reserves']:.2f} | {after_response['government_reserves']:.2f} |",
        f"| Government faction tension | {before['government_faction_tension']:.2f} | {after_drought['government_faction_tension']:.2f} | {after_response['government_faction_tension']:.2f} |",
        "",
        "## Government and Faction Response",
        "Day 2 was the Government of Valdris emergency water and energy subsidy: "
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
        name="Severe Drought in Meridian Region",
        description=("Precipitation collapses across Meridian. Households and firms "
                     "buy up water, the reservoir is drawn down, and water and power "
                     "prices rise through the whole supply chain."),
        source="hazard", affected_entities=["reservoir_meridian"],
        immediate_effects=[StateMutation(
            entity_id="reservoir_meridian", component_type="hydrology",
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
                     "Valdris subsidises water and electricity from emergency reserves. "
                     "This eases, but does not erase, the drought cascade."),
        source="agent", actor_id="government_valdris",
        causal_parents=["evt_drought_detailed_001"],
        affected_entities=["water_utility", "grid_valdris", "government_valdris"],
        immediate_effects=[
            StateMutation(entity_id="water_utility", component_type="market",
                          attribute="water_price", delta=-40.0, reason="water subsidy"),
            StateMutation(entity_id="grid_valdris", component_type="energy",
                          attribute="electricity_price", delta=-30.0, reason="energy subsidy"),
            StateMutation(entity_id="government_valdris", component_type="governance",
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

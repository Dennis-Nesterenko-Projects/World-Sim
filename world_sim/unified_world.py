"""Unify the worlds into ONE world.

This module does NOT rewrite the existing systems. It composes them:

* ``world_sim.construction.ConstructionWorld`` is the backbone: permits,
  construction sites, materials/tools/capital, mines, academia,
  generators, lines, distributors and the grid. Its step order is
  kept (tool wear -> grid maintenance -> grid allocation -> closures
  -> site advance -> formation -> factions -> margins -> academia ->
  graduates -> permits), because grid allocation must happen before
  production that day, and permits must be decided before a site
  can start building.
* ``run_supply_chain.build_world()`` supplies the field lantern
  chain (steel -> housing/spring/fastener, cardboard ->
  packaging, assembly -> distribution -> store). Its nodes keep
  their original ids; only their town mapping and their
  power/water factor are unified (see below).
* ``world_sim.population_groups`` / ``world_sim.conflict`` /
  ``world_sim.security`` supply the emergent-group, demand and
  security arc for the assembly workforce.
* ``world_sim.agents.llm_seam`` supplies the one-actor bounded
  director decision. No real LLM is called; the run uses
  MockGateway (labelled as a stand-in) for the accepted decision
  and GarbageGateway (labelled) for the rejection proof.

SINGLE IDENTITY AND GEOGRAPHY
------------------------------
One entity per place, person and faction. All names are generated
once at construction by world_sim.neutral_gen (seeded primitives,
cached); no name literal lives in this module. The id mapping is:

* Geography (all worlds used the same names, different ids in the
  old scripts): the generated continent, region, country, two
  counties (the iron county contains the iron and timber towns,
  the grain county contains the grain town), three towns, and five
  suburbs (two in the iron town, two in the grain town, one in
  the timber town). The construction world's plain town names
  map to the generated town ids.
* Named characters and factions: exactly the detailed world's
  14 persons and 5 factions, with the same ids and influences.
  No second copy is created by the construction or lantern worlds.
* Facilities, reduced form (stated plainly, not hidden): the
  detailed world's grain-town reservoir / hydro dam are retained as
  named infrastructure, but their simulation model in the unified
  world IS the construction grid: town water_supply gates hydro
  formation (water >= 400) and hydro generators represent dam
  output. The detailed world's power grid is not a second
  grid; it is the unified grid. The iron town's steel works is
  represented by the lantern steel supplier plus the unified metal
  works, not by a third duplicate plant. The bottling plant,
  the three farms, the hospital, the high school, the central
  market and the rail depot are retained as named places; their
  day-to-day production is covered by the unified food / medicine /
  etc. enterprises, not by a separate detailed-world model. That
  is the documented reduction for this milestone.

POPULATION RECONCILIATION
--------------------------
Construction town populations are the base: iron town 12,000,
grain town 9,000, timber town 6,000 (27,000 total), labour pool
45% = 12,150. The detailed world's resident groups (12,000 /
9,000 / 6,000) are the SAME people, not an addition. The lantern
workforce (343 workers) is NOT added on top: at init, lantern
workers are injected into the construction town ledgers as
employed labourers/skilled, split by group name (Technicians,
Management and Dispatch count as skilled, all other lantern
groups as labourers). Construction recruitment then sees the
reduced free pool, so construction and lantern genuinely compete
for labour. The detailed world's large plant workforces (steel
2,400, bottling 430, farms 580, etc.) are NOT added: they are
the detailed world's headcounts for plants that, in the unified
world, are represented by much smaller emergent enterprises plus
the lantern chain. Adding them would double-count the same
towns several times over; the adjustment is logged in the run
summary and in ``reconcile()``.

The construction ledger itself is approximate in two documented
ways, and the reconciliation accounts for both: (1) displaced
workers remain available for rehire, so the free pool still
counts them; (2) graduates are added to the skilled pool on top
of the population, while students stay counted. Hence the
reconciliation identity used here is:

  employed + construction + faculty + students + non-labour
  + free_labour + natural_change  ~=  population + settlements
  + graduates_pool + displaced_ledger

within the tolerance in ``validate()`` (2%). ``free_labour`` is
the ledger free_lab + free_skilled. ``settlements`` is the
population of the operating settlements: people who left the
backbone towns, so they belong on the expected side with the
live towns. ``natural_change`` is cumulative births minus
deaths in the backbone towns: the live towns embed it via the
population refresh (Town.population = live remaining since
births-refill, remaining + natural only unarmed/off),
while the frozen ledger categories partition the original
population, so it belongs on the accounted side. Without the
natural term the residual is the whole cumulative natural
change and breaches 2% after ~6 sim-years; with it the
residual is one day's refresh lag (~0.25), relative ~1e-5.
This is an accounting check on the ledger counters, not a
claim that every resident is individually tracked.

SHARED STOCKS
-------------
Construction materials/tools and lantern inventory are NOT three
separate stocks for the same good. The country tools stock in
the construction world IS the shared tools stock: lantern
enterprises draw tool wear from it every day (0.02 tools per
lantern worker per day, the construction world's wear rate,
applied to workforce rather than capacity, because lantern nodes
track workforce, not capacity). If the stock cannot cover the
day's wear, the assembly tool factor falls (1.0 / 0.85 / 0.70)
and assembly output falls with it. Construction sites consume
the same stock earlier in the same day (inside the construction
step), so a construction tool shortage hits lantern production
the same day, and lantern tool draws leave less for tomorrow's
sites. Lumber/metal/housing stocks are construction stocks;
lantern steel/cardboard inventories remain per-node (the lantern
chain's own inventory model), with the steel supplier's output
capped by unified mine supply in ``_lantern_steel_cap`` -- see
below. That cap is the second shared-resource link: if no
iron/coal mine is operating, the lantern steel supplier cannot
produce at full base capacity.

STEP ORDER (one day, one step() call moves everything)
------------------------------------------------------
1. Apply yesterday's emergent-group, conflict and shared-tool
   multipliers to the lantern nodes (reset, then re-apply).
2. Construction step: permits, construction, grid allocation,
   academia, graduates (in the construction world's own order).
3. Grid -> lantern: each lantern node's power_water_factor is
   set to its town's grid power factor from step 2.
4. Shared tools: lantern tool wear is drawn from the shared
   tools stock; the assembly tool factor is set for today.
5. Lantern step_day: production, transport, sales, wages.
6. Population / demands / seam / security: assembly quota
   pressure updates the parent group, the emergent engine is
   evaluated, a demand + seam decision is made when a group
   first forms, a garbage seam decision is proved once, and
   police/army patrol state is recorded.
7. Cross-system interaction records are updated from today's
   permits, grid state, tool factor, graduates and seam log.

No voting system, no LLM call, no hardcoded ethnic / union /
faction names, no families/dynasties, no god-mode force/spawn
notes. Faction sector support below is political (the industrial
faction supports industrial sectors, etc.), not an ethnic list.
"""

from __future__ import annotations

import gc
import math
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from world_sim.agents.llm_seam import (
    ActorScope, GarbageGateway, MockGateway, build_director_context,
    decide_via_seam, make_request,
)
from world_sim.conflict import ConflictState, Decision, generate_demands
from world_sim.construction import (
    CFaction, ConstructionWorld, Town,
)
from world_sim.population_groups import EmergentGroupEngine, PopulationGroup
from world_sim.security import make_military, make_police
from world_sim.supply_chain import SupplyChainWorld

# ------------------------------------------------------------------ geography
# REGISTRY (D8 step 10): the town list is built from the single-source
# first registry entry (same populations, resources, and supplies,
# in the same order as the old literals); TOWN_OF_COUNTY is a view
# onto the entry's county map, not a third copy. All names below
# are generated once at construction by world_sim.neutral_gen and
# re-exported here under the old attribute names, so existing
# importers (governments, families, trades, runners) keep working.
from world_sim.country_registry import FIRST_ENTRY as _FIRST_ENTRY
from world_sim.neutral_gen import (
    CHARACTERS,
    COUNTRY_ID,
    COUNTRY_NAME,
    DIRECTOR_NAME,
    DISTANCES,
    GEOGRAPHY,
    MAYOR_OF_TOWN,
    NODE_TOWNS,
    PLACES as NAMED_PLACES,
    TOWN_GRAIN,
    TOWN_IRON,
    TOWN_NAMES,
    TOWN_TIMBER,
    first_factions,
)

TOWNS = [
    Town(t, _FIRST_ENTRY.town_population[t],
         dict(_FIRST_ENTRY.town_resources[t]),
         water_supply=_FIRST_ENTRY.water_supply[t])
    for t in _FIRST_ENTRY.towns
]
TOWN_OF_COUNTY = _FIRST_ENTRY.county_towns


# ------------------------------------------------------------------ factions
@dataclass
class PrimaryFaction:
    entity_id: str
    name: str
    influence: float
    supported_sectors: Tuple[str, ...] = ()
    opposes_high_risk: bool = False
    supports_workforce: bool = False


PRIMARY_FACTIONS = [
    PrimaryFaction(entity_id, name, influence, sectors, opposes, supports)
    for entity_id, name, influence, sectors, opposes, supports
    in first_factions()
]
SKILLED_MARKERS = ("Technician", "Management", "Dispatch")
LANTERN_TOOL_WEAR_PER_WORKER = 0.02
QUOTA_START = 55.0
GARBAGE_DAY = 30


class UnifiedConstructionWorld(ConstructionWorld):
    """ConstructionWorld plus the first entry's factions in permit
    decisions.

    The construction world's own _interested_parties already counts
    same-sector incumbents, downstream buyers, emergent factions and
    resident opposition. This override adds the first entry's
    factions on top, without touching construction.py: a faction
    adds support (influence x 0.10) for a sector it supports, the
    labour faction adds support (influence x 0.05) for
    workforce-heavy sites (>= 20 workers), and the green faction
    adds opposition (influence x 0.10) for high-risk sites
    (risk >= 0.30). The per-application contribution is stored on
    the application object (primary_support / primary_opposition)
    so the run can report it next to the construction score
    breakdown, which already includes it in net_interested. In
    addition, the central government backs inter-town power lines
    (+0.10 support) as country infrastructure (the generated grid
    entity); this was needed in the unified run because line
    permits to low-trust towns otherwise scored 0.37-0.40 forever
    (Energy reputation at its 0.30 floor, trust ~0.1-0.2) and no
    line ever opened.
    """

    def __init__(self, towns, seed=20261024, distances=None,
                 import_enabled=False, primary_factions=None,
                 town_country=None):
        super().__init__(towns, seed=seed, distances=distances,
                         import_enabled=import_enabled,
                         town_country=town_country)
        self.primary_factions: List[PrimaryFaction] = (
            list(primary_factions) if primary_factions is not None
            else [PrimaryFaction(f.entity_id, f.name, f.influence,
                                 f.supported_sectors, f.opposes_high_risk,
                                 f.supports_workforce)
                  for f in PRIMARY_FACTIONS])

    def _risk_for(self, app) -> float:
        if app.kind == "generator":
            return {"coal": 0.30, "hydro": 0.15, "solar": 0.05,
                    "wind": 0.10, "gas": 0.20}.get(app.generator_type, 0.15)
        if app.output in ("metal", "fuel", "energy") or app.kind in ("mine", "energy"):
            return 0.30
        if app.output in ("tools", "housing_material", "furniture"):
            return 0.15
        return 0.05

    def primary_contribution(self, app) -> Tuple[float, float]:
        support, opposition = 0.0, 0.0
        risk = self._risk_for(app)
        for fac in self.primary_factions:
            if app.sector in fac.supported_sectors:
                support = min(0.30, support + fac.influence * 0.10)
            if fac.supports_workforce and app.workforce >= 20:
                support = min(0.30, support + fac.influence * 0.05)
            if fac.opposes_high_risk and risk >= 0.30:
                opposition = min(0.30, opposition + fac.influence * 0.10)
        # Central-government backing for inter-town grid lines:
        # the grid is a country infrastructure entity, so the
        # central government supports lines as national infrastructure
        # (+0.10), independent of faction sector support. This is a
        # motivation, not a scripted approval: a line still needs a
        # score >= 0.40 (delay, then conditions after two delays)
        # and can still be denied below that.
        if app.kind == "power_line":
            support = min(0.30, support + 0.10)
        return support, opposition

    def _interested_parties(self, app):
        base_support, base_opposition = super()._interested_parties(app)
        vs, vo = self.primary_contribution(app)
        # Stored for reporting; the construction score breakdown
        # already includes these inside net_interested.
        app.primary_support = vs  # type: ignore[attr-defined]
        app.primary_opposition = vo  # type: ignore[attr-defined]
        return (min(0.30, base_support + vs),
                min(0.30, base_opposition + vo))


@dataclass
class UnifiedEvent:
    day: int
    kind: str
    name: str
    reason: str
    town: str = ""


class UnifiedWorld:
    """One world: construction + lantern + population + security + seam."""

    def __init__(self, seed: int = 20261024, registry=None):
        self.seed = seed
        self.day = 0
        # REGISTRY (D8 step 10, phase 2): towns, populations,
        # resources, supplies, and abstract distances come from the
        # registry entries in registry order — first entry first,
        # then any extra country. registry=None is the legacy
        # first-entry-only world (same Town list, same order, same
        # distances object values as the old module literals).
        from world_sim.country_registry import default_registry
        reg = registry if registry is not None else default_registry()
        self.registry = reg
        self.town_list = []
        for entry in reg.entries.values():
            for t in entry.towns:
                self.town_list.append(Town(
                    t, entry.town_population[t],
                    dict(entry.town_resources[t]),
                    water_supply=entry.water_supply[t]))
        distances = {}
        for entry in reg.entries.values():
            distances.update(entry.abstract_distances)
        self.cw = UnifiedConstructionWorld(
            [Town(t.name, t.population, dict(t.resources),
                  water_supply=t.water_supply)
             for t in self.town_list], seed=seed, distances=distances,
            import_enabled=False,
            # Border-trade fix F1b: per-country authority ramp
            # (see ConstructionWorld.__init__).  The registry is
            # the town->country map, in registry order.
            town_country={t: entry.country_id
                          for entry in reg.entries.values()
                          for t in entry.towns})
        # Publish the registry on the shared cw (same object
        # GovernmentsWorld publishes; see its __init__).
        self.cw.country_registry = reg
        # Lantern chain, reused (not rebuilt): importing the run
        # script is safe -- its run() is guarded by __main__.
        from runners.run_supply_chain import build_world as build_lantern
        self.lantern: SupplyChainWorld = build_lantern()
        self.lantern_towns = dict(NODE_TOWNS)
        self.lantern_workforce_by_town: Dict[str, float] = {}
        # Inject lantern workers into the construction ledgers.
        for grp in self.lantern.workforce:
            town = self.lantern_towns[grp.node_id]
            self.lantern_workforce_by_town[town] = (
                self.lantern_workforce_by_town.get(town, 0.0) + grp.workers)
            led = self.cw.ledgers[town]
            if any(m in grp.name for m in SKILLED_MARKERS):
                led.employed_skilled += grp.workers
            else:
                led.employed_lab += grp.workers
        self.lantern_workforce_total = sum(
            self.lantern_workforce_by_town.values())
        # Population / conflict / security state.
        self.engine = EmergentGroupEngine()
        self.parent = PopulationGroup(
            entity_id="pop_assembly_workforce", name="assembly workforce",
            size=48.0, grievance=0.35, cohesion=0.60, location=TOWN_IRON,
            employer_node_id="node_assembly",
            affiliations=["employed_by:node_assembly",
                          f"resides_in:{TOWN_IRON}"])
        self.quota = QUOTA_START
        self.consecutive_shortfall = 0
        self._last_tags: set = set()
        self.conflict: Optional[ConflictState] = None
        self.seam_log: List[Dict] = []
        self.seam_done = False
        self.garbage_done = False
        self.police = make_police()
        self.army = make_military()
        self.events: List[UnifiedEvent] = []
        self.cross_system: List[Dict] = []
        self._pending_wage_multiplier = 1.0
        self._tool_factor = 1.0
        # TC1: lantern tool-draw counters (single-sourced with the
        # §2.4 lantern identity): cumulative draw and per-day draws.
        self.tools_lantern_draw_total: float = 0.0
        self.tools_lantern_draw_by_day: Dict[int, float] = {}
        self._last_lantern_record = None
        self._graduates_recorded = False
        self._primary_permit_recorded = False
        self._grid_lantern_recorded = False
        self._shared_tool_recorded = False

    # -- helpers ------------------------------------------------------
    def town_names(self) -> List[str]:
        # Registry towns in registry order; pre-registry pickles
        # (no town_list attr) fall back to the first-entry module list.
        towns = getattr(self, "town_list", None)
        if towns is not None:
            return [t.name for t in towns]
        return [t.name for t in TOWNS]

    def lantern_tool_factor(self) -> float:
        """Assembly tool factor from the shared tools stock alone.

        1.0 if the stock covers a full day's lantern wear,
        0.85 if it covers part of it, 0.70 if it covers none.
        The stock itself is drawn in step(); this pure function is
        what tests use to prove construction spending moves it.
        """
        wear = self.lantern_workforce_total * LANTERN_TOOL_WEAR_PER_WORKER
        # Materials-pool replacement: assembly-town facility stock
        # (any can-hold facility, warehouse_stock_in_town), no pool.
        stock = self.cw.warehouse_stock_in_town(
            self.lantern_towns["node_assembly"], "tools")
        if stock >= wear:
            return 1.0
        if stock > 0:
            return 0.85
        return 0.70

    def _lantern_steel_cap(self) -> float:
        """Lantern steel supplier base capacity, capped by unified
        mine supply: if no iron/coal mine operates, steel production
        is limited to the primitive 50 units/day that the seed
        stockpile represents; with mines, full base capacity.
        This is the shared-resource link on the steel side, and it
        is a cap, not a second inventory: the supplier still draws
        its own per-node steel_stock inventory for recipes.
        """
        iron = self.cw._mine_supply("iron_ore")
        coal = self.cw._mine_supply("coal")
        if iron > 0 and coal > 0:
            return 170.0
        return 50.0

    def _find_outer_world(self, type_name: str):
        """Find an outer wrapping world by type name, via the shared cw.

        UnifiedWorld is the innermost world: it holds no pointer
        to the worlds that wrap it (ExpansionWorld,
        DemographicsWorld), and those worlds are built after it.
        The shared ConstructionWorld is the one object every
        layer aliases, so a wrapping world is found by scanning
        for an object of the named type whose .cw is this
        world's cw. Positive hits are cached per cw identity
        and re-verified on every use; a miss is never cached, so
        a world wrapped after the first call is found on the
        next. Returns None when no such world exists (bare
        UnifiedWorld: no settlements, no natural change).
        """
        cache = getattr(self, "_outer_world_cache", None)
        if cache is None:
            cache = {}
            self._outer_world_cache = cache
        found = cache.get(type_name)
        if found is not None:
            if getattr(found, "cw", None) is self.cw:
                return found
            cache.pop(type_name, None)
        for obj in gc.get_objects():
            if type(obj).__name__ != type_name:
                continue
            try:
                if getattr(obj, "cw", None) is self.cw:
                    cache[type_name] = obj
                    return obj
            except Exception:
                continue
        return None

    def _settlement_population_total(self) -> float:
        """Population of the operating settlements (RV1-RV4 fix).

        People who left the backbone towns for settlements.
        Closed and merged settlements hold 0.0 by construction
        (population returns to origins on close, moves to the
        host on merge), so operating-only and all-settlements
        sums agree; operating-only states the intent. 0.0 when
        no ExpansionWorld wraps this world, and 0.0 when no
        DemographicsWorld wraps it: without the population
        refresh the towns keep their fixture populations, so
        the settlers are still counted there and adding them
        here double-counts them (RV verifier FAIL, 3 tests).
        """
        exp = self._find_outer_world("ExpansionWorld")
        if exp is None:
            return 0.0
        if self._find_outer_world("DemographicsWorld") is None:
            return 0.0
        return sum(float(s.population) for s in exp.settlements
                   if s.status == "operating")

    def _natural_change_total(self) -> float:
        """Cumulative births minus deaths, backbone towns (RV1-RV4 fix).

        The live towns embed this via the population refresh,
        while the frozen ledger categories partition the
        original population. Backbone cohorts only: settlement
        cohorts carry their own natural change, which is in
        neither the live towns nor the settlement populations.
        0.0 when no DemographicsWorld wraps this world.
        """
        demo = self._find_outer_world("DemographicsWorld")
        if demo is None:
            return 0.0
        return sum(float(demo.natural_change_by_town(t))
                   for t in demo.cohorts)

    def reconcile(self) -> Dict[str, float]:
        """Ledger reconciliation (see module docstring)."""
        ledgers = self.cw.ledgers
        employed = sum(l.employed_lab + l.employed_skilled for l in ledgers.values())
        construction = sum(l.construction_lab + l.construction_skilled for l in ledgers.values())
        faculty = sum(l.faculty for l in ledgers.values())
        students = sum(l.students for l in ledgers.values())
        free_labour = sum(l.free_lab + l.free_skilled for l in ledgers.values())
        graduates_pool = sum(l.graduates_skilled_pool for l in ledgers.values())
        displaced_ledger = sum(l.displaced_lab + l.displaced_skilled for l in ledgers.values())
        # Registry (phase 2): ledger towns are the union, so the
        # population baseline must be the union too — cw.towns
        # carries exactly the registry towns. First-entry-only: the
        # same three populations, the same sum.
        population = sum(t.population for t in self.cw.towns.values())
        labour_pool = sum(l.labour_pool for l in ledgers.values())
        non_labour = sum(l.non_labour_population for l in ledgers.values())
        # Settlements into expected (RV1-RV4 fix): the settlers
        # left the backbone towns, so they belong with the live
        # towns on the expected side.
        settlements = self._settlement_population_total()
        # Natural change into accounted (RV1-RV4 fix, full): the
        # live towns embed cumulative births minus deaths via the
        # refresh, while the frozen ledgers partition the original
        # population, so it belongs on the accounted side.
        natural_change = self._natural_change_total()
        accounted = (employed + construction + faculty + students
                     + non_labour + free_labour + natural_change)
        expected = population + settlements + graduates_pool + displaced_ledger
        return {
            "population": population, "labour_pool": labour_pool,
            "employed": employed, "construction": construction,
            "faculty": faculty, "students": students,
            "free_labour": free_labour, "non_labour": non_labour,
            "graduates_pool": graduates_pool,
            "displaced_ledger": displaced_ledger,
            "settlements": settlements,
            "natural_change": natural_change,
            "accounted": accounted, "expected": expected,
            "difference": accounted - expected,
            "relative_difference": (abs(accounted - expected) / expected) if expected else 0.0,
        }

    def validate(self):
        """Cross-system causal closure. Returns (passed, checks, gaps)."""
        checks: List[str] = []
        gaps: List[str] = []
        # No duplicated geography / characters / factions.
        names = [g[2] for g in GEOGRAPHY] + [c[1] for c in CHARACTERS] + \
                [f.name for f in PRIMARY_FACTIONS]
        if len(names) != len(set(names)):
            gaps.append("duplicated geography/character/faction name")
        town_set = set(self.town_names())
        for op in self.cw.operations.values():
            if op.town not in town_set:
                gaps.append(f"{op.entity_id}: worker town {op.town} not in unified towns")
        for nid, town in self.lantern_towns.items():
            if town not in town_set:
                gaps.append(f"lantern node {nid}: town {town} not in unified towns")
        # Construction world's own closure (suppliers, buyers, labour).
        cw_val = self.cw.validate()
        gaps.extend(cw_val.gaps)
        checks.extend(cw_val.checks)
        # Permits: every application has a known status.
        for app in self.cw.permits:
            if app.status not in ("pending", "delayed", "approved",
                                  "approved_with_conditions", "denied"):
                gaps.append(f"permit {app.entity_id}: unknown status {app.status}")
        # Grid: every town has a delivered/shortfall figure.
        for town in town_set:
            st = self.cw.grid_state.get(town)
            if not st:
                gaps.append(f"town {town}: no grid state")
            else:
                checks.append(f"{town}: grid demand {st['demand']:.0f}, "
                              f"delivered {st['delivered']:.0f}, "
                              f"shortfall {st['shortfall']:.0f}")
        # Graduates: destinations must sum to total.
        if self.cw.graduates_total > 0:
            dest = sum(self.cw.graduate_destinations.values())
            if abs(dest - self.cw.graduates_total) > 1e-6:
                gaps.append("graduates destinations do not sum to total")
        # Lantern chain present and priced.
        asm = self.lantern.nodes.get("node_assembly")
        store = self.lantern.nodes.get("node_store")
        if asm is None or store is None:
            gaps.append("lantern assembly/store node missing")
        elif self.lantern.store_price(store) <= 0:
            gaps.append("lantern store price is not positive")
        # Workforce reconciliation within 2%.
        rec = self.reconcile()
        checks.append(f"workforce reconciliation: accounted {rec['accounted']:.0f} "
                      f"vs expected {rec['expected']:.0f} "
                      f"(relative difference {rec['relative_difference']:.3f})")
        if rec["relative_difference"] > 0.02:
            gaps.append(f"workforce reconciliation off by {rec['relative_difference']:.3f} (> 0.02)")
        checks.append(f"operations: {len(self.cw.operations)}, "
                      f"lantern nodes: {len(self.lantern.nodes)}, "
                      f"permits: {len(self.cw.permits)}, "
                      f"graduates: {self.cw.graduates_total:.0f}")
        return len(gaps) == 0, checks, gaps

    # -- seam ---------------------------------------------------------
    def _do_seam(self, gateway, request_id: str, group, demand_total: float,
                 threat: str) -> Dict:
        asm = self.lantern.nodes["node_assembly"]
        context = build_director_context(
            output_today=self._last_lantern_record.production.get("node_assembly", 0.0)
            if self._last_lantern_record else 0.0,
            quota=self.quota,
            assembly_inventory=dict(asm.inventory.snapshot()),
            company_cash=self.lantern.companies["co_assembly"].cash,
            workforce=[{"group_id": g.entity_id, "name": g.name,
                        "workers": g.workers, "wage_per_day": g.wage_per_day}
                       for g in self.lantern.workforce
                       if g.node_id == "node_assembly"],
            group={"group_id": group.entity_id, "name": group.name,
                   "size": group.size, "influence": group.influence,
                   "tags": sorted(group.tags), "grievance": group.grievance,
                   "cohesion": group.cohesion, "resentment": group.resentment},
            demand={"items": [], "total_cost": demand_total},
            displaced=None,
            security_threat=threat)
        scope = ActorScope(
            company_cash=self.lantern.companies["co_assembly"].cash,
            force_budgets={self.police.entity_id: self.police.budget,
                           self.army.entity_id: self.army.budget})
        request = make_request(request_id, float(self.day), context)
        decision = decide_via_seam(gateway, request, scope)
        applied = decision.applied
        effects = {}
        if not decision.rejected:
            for eff in applied.expected_effects:
                effects[eff.attribute] = eff.target_value
        log = {"day": self.day, "request_id": request_id,
               "gateway": applied.model_id,
               "action": applied.selected_action,
               "rejected": decision.rejected,
               "errors": list(decision.errors),
               "effects": effects}
        self.seam_log.append(log)
        return log

    def _apply_seam_effects(self, log: Dict) -> None:
        """Apply an ACCEPTED seam decision to unified state only.

        Rejected decisions are never applied here: the caller passes
        the fallback (refuse, no effects) instead, which changes
        nothing. This is the validation-before-state-change rule.
        """
        if log["rejected"]:
            return
        eff = log["effects"]
        if "quota" in eff:
            self.quota = float(eff["quota"])
        if "wage_multiplier" in eff:
            self._pending_wage_multiplier = float(eff["wage_multiplier"])
        # rehire_count: no displaced group exists yet in the unified
        # arc at seam time, so it is recorded as a commitment, not
        # silently applied to a group that does not exist.

    # -- one day ------------------------------------------------------
    def step(self) -> None:
        # S6-X1: live formation-gate wiring for UnifiedWorld
        # runs (same idempotent attach as EnvironmentWorld).
        # No Earth layers means no-op, so first-entry runs are
        # behaviour-identical. Never in __init__: it has no
        # Earth layers to pass.
        from world_sim.town_gates import attach_formation_gates
        attach_formation_gates(self)
        self.day += 1
        day = self.day
        # 1. Lantern multipliers from yesterday's state (reset first).
        for nd in self.lantern.nodes.values():
            nd.output_multiplier = 1.0
            nd.wage_multiplier = 1.0
        for group in self.engine.active.values():
            if group.employer_node_id in self.lantern.nodes:
                nd = self.lantern.nodes[group.employer_node_id]
                nd.output_multiplier *= group.output_factor
                nd.wage_multiplier *= group.wage_demand
        if self._pending_wage_multiplier != 1.0:
            self.lantern.nodes["node_assembly"].wage_multiplier *= self._pending_wage_multiplier
        # 2. Construction step (permits, construction, grid, academia).
        permits_before = len(self.cw.permits)
        self.cw.step()
        assert self.cw.day == day, "construction day drifted from unified day"
        # Primary-faction -> permit record: first decided permit
        # today with a non-zero primary-faction contribution.
        if not self._primary_permit_recorded:
            for app in self.cw.permits:
                if app.status in ("approved", "approved_with_conditions", "denied") \
                        and (getattr(app, "primary_support", 0.0) != 0.0
                             or getattr(app, "primary_opposition", 0.0) != 0.0):
                    # Only count permits decided today or earlier
                    # with a recorded contribution; the first such
                    # permit is the proof, even if decided earlier.
                    self.cross_system.append({
                        "type": "primary_permit", "day": app.decision_day,
                        "permit": app.entity_id, "town": app.town,
                        "output": app.output, "status": app.status,
                        "score": app.score, "breakdown": dict(app.score_breakdown),
                        "primary_support": getattr(app, "primary_support", 0.0),
                        "primary_opposition": getattr(app, "primary_opposition", 0.0),
                    })
                    self._primary_permit_recorded = True
                    break
        # 3. Grid -> lantern.
        for nid, town in self.lantern_towns.items():
            st = self.cw.grid_state.get(town, {})
            self.lantern.nodes[nid].power_water_factor = st.get("power_factor", 1.0)
        # Steel cap from unified mine supply.
        steel = self.lantern.nodes["node_steel"]
        steel.base_capacity = self._lantern_steel_cap()
        # 4. Shared tools: lantern wear bought from assembly-town
        # warehouses (materials-pool replacement; payer = town
        # government, clearing + delivery fee at settlement --
        # queued forever on this market-absent chain, filed
        # diagnostic; no facility in town -> draw 0, factor 0.70).
        wear = self.lantern_workforce_total * LANTERN_TOOL_WEAR_PER_WORKER
        _assembly_town = self.lantern_towns["node_assembly"]
        stock_before = self.cw.warehouse_stock_in_town(
            _assembly_town, "tools")
        self._tool_factor = self.lantern_tool_factor()
        drawn = self.cw.draw_from_warehouses(
            _assembly_town, "tools", min(wear, stock_before),
            "government", f"town_{_assembly_town.lower()}")
        # TC1: record the draw for the §2.4 lantern identity.
        self.tools_lantern_draw_total += drawn
        self.tools_lantern_draw_by_day[day] = (
            self.tools_lantern_draw_by_day.get(day, 0.0) + drawn)
        if self._tool_factor < 1.0:
            self.lantern.nodes["node_assembly"].output_multiplier *= self._tool_factor
            self.events.append(UnifiedEvent(
                day, "shared_tool_shortage", "Assembly Plant",
                f"shared tools stock {stock_before:.1f} < wear {wear:.1f}: "
                f"assembly tool factor {self._tool_factor:.2f} (construction "
                f"sites drew from the same stock earlier today)",
                TOWN_IRON))
            if not self._shared_tool_recorded:
                self.cross_system.append({
                    "type": "shared_tools", "day": day,
                    "stock_before": stock_before, "wear": wear,
                    "tool_factor": self._tool_factor})
                self._shared_tool_recorded = True
        # 5. Lantern day.
        record = self.lantern.step_day(day, halted_ids=set())
        self._last_lantern_record = record
        output = record.production.get("node_assembly", 0.0)
        store_price = record.prices.get("node_store", 0.0)
        # Grid -> lantern record: first day with a real shortfall
        # (power factor < 0.9) in the iron town.
        iron_pf = self.cw.grid_state.get(TOWN_IRON, {}).get("power_factor", 1.0)
        if not self._grid_lantern_recorded and iron_pf < 0.9:
            self.cross_system.append({
                "type": "grid_lantern", "day": day,
                "capital_power_factor": iron_pf,
                "lantern_output": output, "quota": self.quota,
                "store_price": store_price,
                "grid_delivered": self.cw.grid_state.get(TOWN_IRON, {}).get("delivered", 0.0),
                "grid_demand": self.cw.grid_state.get(TOWN_IRON, {}).get("demand", 0.0),
            })
            self._grid_lantern_recorded = True
        # 6. Population / demands / seam / security.
        shortfall = max(0.0, (self.quota - output) / self.quota) if self.quota else 0.0
        if shortfall > 0:
            self.consecutive_shortfall += 1
            self.parent.grievance = min(0.90, self.parent.grievance + 0.12 + 0.18 * shortfall)
        else:
            self.consecutive_shortfall = 0
            self.parent.grievance = max(0.30, self.parent.grievance - 0.08)
        self.parent.cohesion = min(0.85, 0.60 + 0.10 * self.consecutive_shortfall)
        tags = set()
        if shortfall > 0.20:
            tags = {"quota_push", "shortage"}
        elif shortfall > 0:
            tags = {"quota_push"}
        if tags:
            self._last_tags = set(tags)
        candidate = int(self.parent.size * self.parent.grievance * self.parent.cohesion)
        before = {g.entity_id for g in self.engine.active.values()}
        group = self.engine.evaluate(self.parent, float(candidate),
                                     set(tags) if tags else set(self._last_tags), day)
        formed_today = group is not None and group.entity_id not in before
        if formed_today and self.conflict is None:
            demand = generate_demands(group)
            self.conflict = ConflictState(group_id=group.entity_id,
                                          group_name=group.name, demand=demand)
            self.events.append(UnifiedEvent(
                day, "emergent_group", group.name,
                f"formed by threshold rule: {group.size:.0f} members, "
                f"influence {group.influence:.2f}, output factor "
                f"{group.output_factor:.2f}; demand ${demand.total_cost:,.0f} "
                f"from tags {sorted(group.tags)}", TOWN_IRON))
            # Seam decision (accepted, MockGateway stand-in, labelled).
            threat = "low" if self.engine.active else "none"
            log = self._do_seam(MockGateway("pragmatic"),
                                f"req_unified_day{day}", group, demand.total_cost, threat)
            self._apply_seam_effects(log)
            decision = Decision(action=log["action"],
                                reason=f"unified seam decision ({log['gateway']}): "
                                       f"effects {log['effects']}",
                                demand=demand)
            self.conflict.advance(decision, group)
            self.events.append(UnifiedEvent(
                day, "seam_decision", f"Director {DIRECTOR_NAME}",
                f"seam action {log['action']} via {log['gateway']} "
                f"(stand-in, NOT a model), rejected={log['rejected']}, "
                f"effects {log['effects']}; quota now {self.quota:.0f}, "
                f"conflict stage {self.conflict.stage}", TOWN_IRON))
            self.seam_done = True
            self.cross_system.append({
                "type": "seam_decision", "day": day, "action": log["action"],
                "gateway": log["gateway"], "effects": log["effects"],
                "quota_after": self.quota, "demand_cost": demand.total_cost,
                "group": group.name})
        # Garbage seam proof, once, on day 30 (or the first day after
        # a group exists, if day 30 has passed without one).
        if not self.garbage_done and day >= GARBAGE_DAY:
            grp = next(iter(self.engine.active.values()), self.parent)
            log = self._do_seam(GarbageGateway(), f"req_unified_garbage_day{day}",
                                grp, 0.0, "low" if self.engine.active else "none")
            # Fallback is the rule-based decision (negotiate at
            # influence >= 0.40, refuse below it); nothing from
            # the garbage response is applied (see _apply_seam_effects
            # guard: rejected decisions change no state).
            self._apply_seam_effects(log)
            self.events.append(UnifiedEvent(
                day, "seam_rejection", f"Director {DIRECTOR_NAME}",
                f"garbage seam response rejected in full, fallback "
                f"{log['action']} applied; errors: {log['errors']}",
                TOWN_IRON))
            self.garbage_done = True
            self.cross_system.append({
                "type": "seam_rejection", "day": day,
                "errors": log["errors"], "fallback": log["action"]})
        # Security: police/army are present from day 1; patrol
        # effectiveness is recorded, and a response is available
        # (not deployed) while no radical group exists.
        if day == 1 or formed_today:
            self.events.append(UnifiedEvent(
                day, "security_patrol", f"{TOWN_IRON} Police",
                f"patrol effectiveness {self.police.patrol_effectiveness():.1f} "
                f"(capacity {self.police.capacity:.0f}, loyalty "
                f"{self.police.loyalty:.2f}, budget ${self.police.budget:,.0f}); "
                f"{COUNTRY_NAME} Army Detachment patrol "
                f"{self.army.patrol_effectiveness():.1f} (capacity "
                f"{self.army.capacity:.0f}, loyalty {self.army.loyalty:.2f}, "
                f"budget ${self.army.budget:,.0f}); no radical group active, "
                f"response available not deployed", TOWN_IRON))
        # Academia -> workforce record: first day graduates exist.
        if not self._graduates_recorded and self.cw.graduates_total > 0:
            self.cross_system.append({
                "type": "academia_workforce", "day": day,
                "graduates": self.cw.graduates_total,
                "destinations": dict(self.cw.graduate_destinations),
                "academia_town": self.cw.academia_town,
                "graduates_skilled_pool": sum(
                    l.graduates_skilled_pool for l in self.cw.ledgers.values())})
            self._graduates_recorded = True
            self.events.append(UnifiedEvent(
                day, "graduates", f"{COUNTRY_NAME} University",
                f"graduates total {self.cw.graduates_total:.0f}, "
                f"destinations {self.cw.graduate_destinations}; skilled pool "
                f"now hireable by construction and lantern enterprises",
                self.cw.academia_town))
        # Displaced groups from construction closures are already in
        # cw.displaced; their lifecycle (hardening while standing
        # displaced, decay otherwise) is handled inside cw.step().

    def run(self, days: int) -> "UnifiedWorld":
        for _ in range(days):
            self.step()
        return self

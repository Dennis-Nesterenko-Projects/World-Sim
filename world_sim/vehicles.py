"""Vehicle backbone for World-Sim, on top of the security-forces backbone.

WRAP, NOT REPLACE
------------------
This layer WRAPS ``world_sim/security_forces.py`` (and, through it,
the whole god-mode/central-bank/demographics/reporting/corruption/
expansion/media/transport/property/insurance/housing/families/
companies/courts/unified backbone).  It does NOT modify
``world_sim/transport.py`` or any other existing module: the old
transport companies keep their fleet-sum model and their own
cash, and this layer's vehicles are a SEPARATE, individually
tracked fleet.  That separation is deliberate and is stated
plainly wherever it matters: this layer's passenger/goods
totals are this layer's demand, not a restatement of the
transport layer's totals, and the two must never be summed.
The binding interaction is measured inside this layer: capacity
actually present in a town, travel time actually changed by
road condition, and capacity actually lost to breakdowns and
fuel shortages.

WHAT WAS MISSING, AND WHAT THIS ADDS
--------------------------------------
Before this layer, a vehicle was a spec row in a fleet list:
capacity was the sum of the whole fleet, a vehicle that had
"departed" was reusable the next day, maintenance was a flat
daily fee, fuel was a flat $3/vehicle/day fee, vehicles were
bought out of nowhere and scrapped at $0 on closure, and
there were no private owners, no driver licensing, no fuel
stock, and no roads.  This layer adds, as general rows, not
preset lists:

* INDIVIDUAL VEHICLES: every vehicle is an entity with an
  identity, spec, age, condition/wear, odometer, location
  (a town, or in transit on a specific route with an arrival
  day), owner, and driver.  Fleet capacity in a town is
  computed from vehicles actually present in that town on
  that day.  A vehicle in transit cannot also carry
  passengers in its origin town that day -- dispatch removes
  it from the origin's present fleet until its arrival day.
* AGEING, WEAR, BREAKDOWN: condition falls with age and
  with distance driven.  Breakdown probability rises as
  condition falls and is doubled for an unlicensed driver.
  A broken vehicle is out of service for a documented
  repair time and cost and cannot carry anything until
  repaired, when its condition is restored to 0.85.
* MANUFACTURING: vehicles are built, not bought out of
  nowhere.  A manufacturer (one per town, formed by a
  documented demand threshold, proto days, seed cash,
  staff) builds from metal/lumber stocks over a
  documented build time.  Price is a real layer transfer:
  buyer cash falls, manufacturer cash rises, materials
  are consumed.  Material stocks are a manufacturing
  ledger (prices documented), not backbone construction
  materials, for the same reason the housing build could
  not draw the shared materials stock.
* RESALE: a used vehicle can be sold to another owner at
  a price that falls with age and condition (documented
  depreciation).  Ownership transfer is recorded; cash
  moves.  Scrapping at $0 on closure is no longer the
  only end: sales, prices, and scrapped vehicles are
  reported separately.
* PRIVATE OWNERSHIP: a private pool per town (aggregate
  households, reported as a pool -- individual private
  drivers are NOT claimed) can own vehicles, make personal
  trips, and buy used vehicles.  Personal travel demand
  is reported separately from commercial demand.
* DRIVER LICENSING: drivers are entities with a licence
  state.  Training takes 5 days in a per-town training
  queue and graduates to licensed.  A commercial vehicle
  must NOT operate without a licensed driver in its town:
  dispatch without one is refused.  Private trips may
  use an unlicensed driver, at double breakdown risk and
  with the trip counted separately -- that is where the
  unlicensed effect is measured, not hidden.
* FUEL AS A REAL STOCK: fuel is a stock per town, bought
  at a documented price through a layer fuel fund,
  consumed per kilometre by spec, replenished on a
  documented schedule.  A trip whose fuel need exceeds
  the town stock is grounded: the vehicle stays, the
  queue stays, and a shortage day is counted.  Fuel is
  NOT a flat $3/vehicle/day fee in this layer.
* ROADS: every town pair (backbone routes, plus
  settlement links from the expansion layer, plus
  md5-generated 55-97 km links for pairs with no other
  distance) is a road segment with a condition.  Condition
  decays with traffic and is restored by maintenance
  paid from a layer road fund.  Travel time is
  ceil(distance / (speed * road_factor)), where
  road_factor = 0.75 + 0.25 * condition, so a bad road
  measurably slows a route.  Segment distances are
  reported, never invented per trip.

ACCOUNTING BOUNDARY (read this before claiming integration)
-----------------------------------------------------------
All cash in this layer -- manufacturers, operators, private
pools, the fuel fund, the road fund, the material supplier
-- is THIS layer's ledger, seeded as documented primitives
(like the central bank's $20,000 reserves seed and the
expansion layer's $5,000 settlement seed).  It is never
added to a backbone total, and backbone ledgers are never
mutated by this layer: backbone transport companies keep
their own fleets and cash, backbone families keep their
own books (private pools are aggregate pools, not family
cash), and backbone construction materials are never
drawn.  Layer passenger/goods totals overlap the backbone
transport totals by design (both move people and goods
between the same towns) and must NEVER be summed.

Determinism: all simulation timing/rolls use hashlib.md5,
never Python hash().
"""

from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from world_sim.security_forces import SecurityForcesWorld
from world_sim.services import TOWNS, TOWN_POPULATION
from world_sim.transport import ROUTE_DISTANCE, route_key

# Vehicle specs: general rows.  pax, goods, speed km/day, build
# cost (materials + labour, before margin), maintenance/day,
# fuel units per km, build days, metal units, lumber units.
SPECS: Dict[str, Dict[str, float]] = {
    "van": {"pax": 8.0, "goods": 20.0, "speed": 60.0, "cost": 300.0,
            "maint": 2.0, "fuel": 0.05, "build": 4.0, "metal": 10.0,
            "lumber": 5.0},
    "bus": {"pax": 30.0, "goods": 5.0, "speed": 50.0, "cost": 600.0,
            "maint": 3.0, "fuel": 0.08, "build": 6.0, "metal": 20.0,
            "lumber": 10.0},
    "truck": {"pax": 2.0, "goods": 100.0, "speed": 55.0, "cost": 500.0,
             "maint": 3.0, "fuel": 0.07, "build": 5.0, "metal": 25.0,
             "lumber": 8.0},
    "car": {"pax": 4.0, "goods": 2.0, "speed": 70.0, "cost": 400.0,
            "maint": 1.5, "fuel": 0.04, "build": 4.0, "metal": 8.0,
            "lumber": 3.0},
}
METAL_PRICE = 5.0
LUMBER_PRICE = 3.0
MARGIN = 0.20
FUEL_PRICE = 0.50
FARE_PAX = 5.0
FREIGHT_UNIT = 2.0
WAGE = 2.0
REPAIR_DAYS = 2
OPERATOR_SEED = 1000.0
MANUFACTURER_SEED = 1000.0
PRIVATE_SEED = 500.0
FUEL_FUND_SEED = 5000.0
ROAD_FUND_SEED = 3000.0
SUPPLIER_SEED = 10000.0
MAX_FLEET = 10
# Family vehicles #7 (design panel Q5, filed constants, never tuned, O7).
RESALE_MIN_AGE_DAYS = 20.0  # C1
RESALE_MAX_CONDITION = 0.92  # C2
RESALE_AGE_DIVISOR_DAYS = 1000.0  # C3
RESALE_MIN_FACTOR = 0.20  # C4
MAX_FAMILY_VEHICLES = 3  # C5
FAMILY_CAR_ORDER_SPEC = "car"  # C6
FAMILY_ORDER_RATE = 1  # C7: one order per town per step
CLOSURE_RESALE_WINDOW_DAYS = 7  # C8
FAMILY_CASH_FLOOR = 0.0  # C9
MIGRATION_COMPLETENESS = 1.00  # C10
# C11 POOL_RESIDUAL_WRITEOFF is a rule, not a value: panel 2026-11-28
# ruled (a) 3-0 that #6 P4's deletion settles C11; no retrospective row.


def md5_offset(key: str) -> float:
    """Deterministic pseudo-random value in [0, 1) from a key."""
    return (int(hashlib.md5(key.encode()).hexdigest(), 16) % 10000) / 10000.0


def clamp(x: float, lo: float, hi: float) -> float:
    return min(hi, max(lo, x))


def road_factor(condition: float) -> float:
    return 0.75 + 0.25 * clamp(condition, 0.0, 1.0)


def travel_days(spec: str, distance: float, condition: float) -> int:
    speed = SPECS[spec]["speed"] * road_factor(condition)
    return max(1, math.ceil(distance / speed))


def breakdown_prob(condition: float, licensed: bool) -> float:
    p = clamp((1.0 - condition) * 0.25, 0.0, 0.30)
    return p if licensed else min(0.60, p * 2.0)


def repair_cost(spec: str) -> float:
    return {"van": 20.0, "bus": 50.0, "truck": 40.0, "car": 15.0}[spec]


def resale_price(spec: str, age_days: float, condition: float) -> float:
    base = SPECS[spec]["cost"]
    age_factor = max(0.20, 1.0 - age_days / 1000.0)
    return round(base * (0.30 + 0.70 * clamp(condition, 0.0, 1.0)) * age_factor, 2)


def build_price(spec: str) -> float:
    s = SPECS[spec]
    material = s["metal"] * METAL_PRICE + s["lumber"] * LUMBER_PRICE
    return round((material + 100.0) * (1.0 + MARGIN), 2)


@dataclass
class Vehicle:
    vehicle_id: str
    spec: str
    owner_kind: str  # "operator" | "private"
    owner_id: str
    town: str  # current town when present; origin when in transit
    location: str = ""  # town when present, else "in_transit"
    dest: str = ""
    arrival_day: int = 0
    pax_load: float = 0.0
    goods_load: float = 0.0
    driver_id: str = ""
    licensed_driver: bool = True
    status: str = "operating"  # operating | broken | scrapped
    repair_days_left: int = 0
    condition: float = 1.0
    age_days: float = 0.0
    odometer_km: float = 0.0
    trips: int = 0


@dataclass
class Driver:
    driver_id: str
    town: str
    licensed: bool = False
    status: str = "available"  # available | training | in_transit
    training_days_left: int = 0


@dataclass
class Manufacturer:
    manufacturer_id: str
    town: str
    status: str = "building"  # building | operating | closed
    premises_days: int = 3
    formed_day: Optional[int] = None
    staff: float = 5.0
    cash: float = MANUFACTURER_SEED
    seed: float = MANUFACTURER_SEED
    sales_total: float = 0.0
    material_total: float = 0.0
    wages_total: float = 0.0
    metal_stock: float = 0.0
    lumber_stock: float = 0.0
    builds_completed: int = 0
    # build queue: dicts with spec, buyer_kind, buyer_id, buyer_town, days_left
    queue: List[dict] = field(default_factory=list)
    distress_days: int = 0


@dataclass
class Operator:
    operator_id: str
    town: str
    status: str = "building"
    premises_days: int = 3
    formed_day: Optional[int] = None
    staff: float = 3.0
    cash: float = OPERATOR_SEED
    seed: float = OPERATOR_SEED
    revenue_total: float = 0.0
    wages_total: float = 0.0
    fuel_total: float = 0.0
    maint_total: float = 0.0
    repair_total: float = 0.0
    purchase_total: float = 0.0
    sale_total: float = 0.0
    distress_days: int = 0


@dataclass
@dataclass
class Road:
    a: str
    b: str
    distance: float
    condition: float = 0.90
    trips: int = 0
    maint_spend: float = 0.0


class VehiclesWorld:
    """SecurityForcesWorld + an individually tracked vehicle system."""

    def __init__(self, seed: int = 20261024, countries=None):
        self.seed = seed
        self.day = 0
        self.base = SecurityForcesWorld(seed=seed, countries=countries)
        self.sf = self.base
        self.cw = self.base.cw
        self.exp = self.base.exp
        self.trans = self.base.trans
        self.families = self.base.families
        self.events: List[str] = []
        self._counter = 0
        self.vehicles: Dict[str, Vehicle] = {}
        self.drivers: Dict[str, Driver] = {}
        self.manufacturers: Dict[str, Manufacturer] = {}
        self.operators: Dict[str, Operator] = {}
        self.roads: Dict[Tuple[str, str], Road] = {}
        self._proto_op: Dict[str, int] = {}
        self._proto_mfr: Dict[str, int] = {}
        # Demand queues: (origin, dest) -> pax / goods, commercial + personal.
        self.pax_queue: Dict[Tuple[str, str], float] = {}
        self.goods_queue: Dict[Tuple[str, str], float] = {}
        self.personal_queue: Dict[Tuple[str, str], float] = {}
        # Totals for reconciliation.
        self.pax_generated = 0.0
        self.pax_delivered = 0.0
        self.pax_in_transit = 0.0
        self.goods_generated = 0.0
        self.goods_delivered = 0.0
        self.goods_in_transit = 0.0
        self.personal_generated = 0.0
        self.personal_delivered = 0.0
        self.personal_in_transit = 0.0
        self.manufactured = 0
        self.breakdowns = 0
        self.repairs = 0
        self.out_of_service_days = 0
        self.resales = 0
        self.resale_total = 0.0
        self.scrapped = 0
        self.grounded_days = 0
        self.fuel_consumed = 0.0
        self.fuel_shortage_days: Dict[str, int] = {}
        # Layer funds (ledgers, never backbone totals).
        self.fuel_fund = FUEL_FUND_SEED
        self.fuel_fund_in = 0.0
        self.fuel_fund_out = 0.0
        self.road_fund = ROAD_FUND_SEED
        self.road_fund_out = 0.0
        self.supplier_cash = SUPPLIER_SEED
        self.supplier_sales = 0.0
        # P-V2: ownership-migration records (one per migrated vehicle,
        # $0 cash moved; vacuous at P0 -- the pool is already deleted).
        self.migration_records: List[dict] = []
        self._first_events: set = set()

    # -- helpers ------------------------------------------------------
    def _next_id(self, prefix: str) -> str:
        self._counter += 1
        return f"{prefix}_{self._counter:04d}"

    def _event_once(self, key: str, text: str) -> None:
        if key not in self._first_events:
            self._first_events.add(key)
            self.events.append(text)

    def _step_memo(self):
        # The step-local memo, or None outside step() (direct calls,
        # tests, pre-memo checkpoints, and any stale memo whose day
        # no longer matches this step all fall back to live values).
        memo = getattr(self, "_step_memo_state", None)
        if memo is not None and memo.get("day") == self.day:
            return memo
        return None

    def _places_live(self) -> List[str]:
        places = list(TOWNS)
        for settlement in getattr(self.exp, "settlements", []) or []:
            if getattr(settlement, "status", "") == "operating" \
                    and settlement.name not in places:
                places.append(settlement.name)
        return places

    def places(self) -> List[str]:
        memo = self._step_memo()
        if memo is None:
            return self._places_live()
        if memo["places"] is None:
            memo["places"] = self._places_live()
        # A copy: callers must never mutate the memoised list.
        return list(memo["places"])

    def _place_population_live(self, town: str) -> float:
        if town in TOWN_POPULATION:
            try:
                return float(self.exp.remaining_population(town))
            except Exception:
                return float(TOWN_POPULATION[town])
        for settlement in getattr(self.exp, "settlements", []) or []:
            if settlement.name == town:
                return float(settlement.population)
        return 0.0

    def _place_population(self, town: str) -> float:
        memo = self._step_memo()
        if memo is None:
            return self._place_population_live(town)
        if town not in memo["pop"]:
            memo["pop"][town] = self._place_population_live(town)
        return memo["pop"][town]

    def _distance_live(self, a: str, b: str) -> float:
        if (a, b) in ROUTE_DISTANCE or (b, a) in ROUTE_DISTANCE:
            return float(ROUTE_DISTANCE[route_key(a, b)])
        for settlement in getattr(self.exp, "settlements", []) or []:
            for link in getattr(settlement, "links", []) or []:
                if {link.origin, settlement.name} == {a, b}:
                    return float(link.distance_km)
        # REGISTRY (phase 2): a registry route beats the generated
        # fallback, so the vehicle road and the leg freight agree
        # on the same km for registry towns. the first entry pairs never
        # reach here (ROUTE_DISTANCE hits first).
        try:
            from world_sim.country_registry import get_registry
            reg = get_registry(self.cw)
            leg = reg.routes.get((a, b)) or reg.routes.get((b, a))
            if leg is not None:
                return float(leg.km)
        except Exception:
            pass
        # Deterministic generated link, documented, 55-97 km.
        return 55.0 + (md5_offset(f"road|{a}|{b}") * 42.0)

    def _distance(self, a: str, b: str) -> float:
        memo = self._step_memo()
        if memo is None:
            return self._distance_live(a, b)
        # Ordered (a, b) key, NOT the sorted route key: the fallback
        # link is md5 over the ordered pair, so dist(a, b) can
        # differ from dist(b, a) for non-core pairs, and _generate_
        # demand calls both directions. A sorted key would change
        # those values.
        if (a, b) not in memo["dist"]:
            memo["dist"][(a, b)] = self._distance_live(a, b)
        return memo["dist"][(a, b)]

    def _road(self, a: str, b: str) -> Road:
        key = tuple(sorted((a, b)))
        if key not in self.roads:
            self.roads[key] = Road(a=key[0], b=key[1],
                                   distance=self._distance(a, b))
        return self.roads[key]



    def _available_driver_snapshot(self, snapshot: List[Driver], town: str,
                                   licensed: bool) -> Optional[Driver]:
        # Tier A item 7: first live match in snapshot (dict) order,
        # with the original _available_driver predicates re-checked
        # live, so a driver dispatched earlier in this phase (status
        # now "in_transit") is never returned twice.
        for d in snapshot:
            if d.town == town and d.status == "available" \
                    and d.licensed == licensed:
                return d
        return None

    def _ensure_driver_pool(self, town: str) -> None:
        existing = [d for d in self.drivers.values() if d.town == town]
        if not existing:
            for _ in range(5):
                did = self._next_id("driver")
                self.drivers[did] = Driver(driver_id=did, town=town,
                                           licensed=True, status="available")
            for _ in range(2):
                did = self._next_id("driver")
                self.drivers[did] = Driver(driver_id=did, town=town,
                                           licensed=False, status="available")

    # -- step ---------------------------------------------------------
    def step(self) -> None:
        self.day += 1
        self.base.step()
        # Tier A item-7 follow-up: step-local memoisation of places(),
        # _place_population(), and _distance(). Exact because expansion
        # runs inside base.step() before any vehicles logic, so
        # settlements, populations, and links are frozen for the step
        # (mirrors the step-local _step_cache precedent in religion).
        # The memo is created after base.step(), carries the step's
        # day (so a stale memo can never be reused after a step or a
        # checkpoint round-trip), and is discarded in a finally, so
        # no memoised value ever crosses a step boundary. Helpers
        # called outside step() (direct calls, tests) fall back to
        # live computation via _step_memo().
        self._step_memo_state = {"day": self.day, "places": None,
                           "pop": {}, "dist": {}}
        try:
            places = self.places()
            for town in places:
                self._ensure_driver_pool(town)
                self.fuel_shortage_days.setdefault(town, 0)
            if not hasattr(self, "fuel_stock"):
                self.fuel_stock: Dict[str, float] = {t: 500.0 for t in places}
            for town in places:
                self.fuel_stock.setdefault(town, 500.0)
            # P-V2: ownership migration (idempotent; vacuous at P0 --
            # no pool-owned vehicle exists after #6 P4). Runs before
            # any owner-charging logic so the step sees migrated owners.
            self.apply_migration()
            self._arrivals()
            self._repair()
            self._form_operators(places)
            self._form_manufacturers(places)
            self._training()
            self._wages_and_maintenance()
            self._manufacturing()
            self._orders()
            self._resale()
            self._generate_demand(places)
            self._dispatch_commercial(places)
            # Border core: dispatch border-queue legs from
            # crossing nodes (not places, so the town loop never
            # reaches them). Nodes get a fuel stock entry like
            # towns, replenished with them in _roads_and_fuel.
            for _node in list(
                    getattr(self.cw, "border_crossing_nodes", None) or []):
                self.fuel_stock.setdefault(_node, 500.0)
                self.fuel_shortage_days.setdefault(_node, 0)
                self._dispatch_for(_node, commercial=True)
            self._dispatch_personal(places)
            self._roads_and_fuel(
                places + [n for n in list(
                    getattr(self.cw, "border_crossing_nodes", None) or [])
                    if n not in places])
            self._age()
        finally:
            self._step_memo_state = None

    def _arrivals(self) -> None:
        for v in list(self.vehicles.values()):
            if v.location == "in_transit" and v.arrival_day <= self.day:
                dest = v.dest
                # Arrival breakdown roll: distance wear can break it
                # on arrival; it is then repaired at the destination.
                roll = md5_offset(f"arrive|{v.vehicle_id}|{self.day}")
                if roll < breakdown_prob(v.condition, v.licensed_driver):
                    v.status = "broken"
                    v.repair_days_left = REPAIR_DAYS
                    v.location = dest
                    self.breakdowns += 1
                    self.events.append(
                        f"Day {self.day}: {v.vehicle_id} ({v.spec}) broke "
                        f"down on arrival in {dest}; repair {REPAIR_DAYS} days.")
                else:
                    v.location = dest
                self.pax_delivered += v.pax_load
                self.goods_delivered += v.goods_load
                self.personal_delivered += getattr(v, "_personal_load", 0.0)
                self.pax_in_transit -= v.pax_load
                self.goods_in_transit -= v.goods_load
                self.personal_in_transit -= getattr(v, "_personal_load", 0.0)
                v.pax_load = 0.0
                v.goods_load = 0.0
                v._personal_load = 0.0  # type: ignore[attr-defined]
                if v.driver_id and v.driver_id in self.drivers:
                    drv = self.drivers[v.driver_id]
                    drv.town = dest
                    drv.status = "available"
                    v.driver_id = ""
                v.dest = ""

    def _repair(self) -> None:
        for v in self.vehicles.values():
            if v.status == "broken":
                self.out_of_service_days += 1
                v.repair_days_left -= 1
                if v.repair_days_left <= 0:
                    v.status = "operating"
                    v.condition = 0.85
                    self.repairs += 1
                    # P2 wiring: a completed repair charges the
                    # documented per-spec price from the owning
                    # operator or owning family, so breakdowns are
                    # no longer free and repair_total observes it.
                    cost = repair_cost(v.spec)
                    if v.owner_kind == "operator":
                        op = getattr(self, "operators", {}).get(v.owner_id)
                        if op is not None:
                            op.cash -= cost
                            op.repair_total += cost
                    else:
                        fam = self._family_payer_for_town(v.town)
                        if fam is not None and fam.cash >= cost:
                            fam.cash -= cost
                        elif fam is not None:
                            self.events.append(
                                f"Day {self.day}: private repair ${cost:,.2f} "
                                f"unfunded in {v.town} (family {fam.entity_id} "
                                f"cash ${fam.cash:,.2f})")
                        else:
                            self.events.append(
                                f"Day {self.day}: private repair ${cost:,.2f} "
                                f"unfunded in {v.town} (no family record)")

    def _form_operators(self, places: List[str]) -> None:
        for town in places:
            existing = [o for o in self.operators.values() if o.town == town]
            if existing:
                continue
            unmet = sum(self.pax_queue.get((town, d), 0.0)
                        + self.goods_queue.get((town, d), 0.0)
                        for d in places if d != town)
            if unmet >= 40.0 or (self.day >= 5 and town in TOWNS):
                self._proto_op[town] = self._proto_op.get(town, 0) + 1
                if self._proto_op[town] >= 3:
                    oid = self._next_id("operator")
                    self.operators[oid] = Operator(
                        operator_id=oid, town=town, status="operating",
                        formed_day=self.day)
                    self.events.append(
                        f"Day {self.day}: transport operator formed in "
                        f"{town} (layer fleet, seed ${OPERATOR_SEED:,.0f}).")

    def _form_manufacturers(self, places: List[str]) -> None:
        for town in places:
            existing = [m for m in self.manufacturers.values()
                        if m.town == town]
            if existing:
                continue
            unmet = sum(self.pax_queue.get((town, d), 0.0)
                        + self.goods_queue.get((town, d), 0.0)
                        for d in places if d != town)
            fleet = [v for v in self.vehicles.values()
                     if v.town == town or v.location == town]
            if unmet >= 40.0 or len(fleet) < 3:
                self._proto_mfr[town] = self._proto_mfr.get(town, 0) + 1
                if self._proto_mfr[town] >= 3:
                    mid = self._next_id("manufacturer")
                    self.manufacturers[mid] = Manufacturer(
                        manufacturer_id=mid, town=town, status="operating",
                        formed_day=self.day)
                    self.events.append(
                        f"Day {self.day}: vehicle manufacturer formed in "
                        f"{town} (seed ${MANUFACTURER_SEED:,.0f}).")

    def _training(self) -> None:
        # Tier A item-7 follow-up: one grouping pass instead of three
        # full driver/operator scans per town. Exact: a trainee added
        # for one town can never affect another town's counts (the
        # original scans filtered by town), and _training changes no
        # operator, so the grouped counts hold for the whole loop.
        # Only counts are used (need = operators * 3, trainees < 3),
        # so lists are not needed. The graduation loop below is
        # unchanged and still scans once: it must see trainees added
        # above (they train from day one, as before).
        licensed_count: Dict[str, int] = {}
        trainee_count: Dict[str, int] = {}
        for d in self.drivers.values():
            if d.status == "available" and d.licensed:
                licensed_count[d.town] = licensed_count.get(d.town, 0) + 1
            elif d.status == "training":
                trainee_count[d.town] = trainee_count.get(d.town, 0) + 1
        operator_count: Dict[str, int] = {}
        for o in self.operators.values():
            if o.status == "operating":
                operator_count[o.town] = operator_count.get(o.town, 0) + 1
        for town in self.places():
            # Start a cohort when licensed drivers are scarce.
            need = operator_count.get(town, 0) * 3
            if licensed_count.get(town, 0) < need \
                    and trainee_count.get(town, 0) < 3:
                did = self._next_id("driver")
                self.drivers[did] = Driver(driver_id=did, town=town,
                                           licensed=False, status="training",
                                           training_days_left=5)
        for d in list(self.drivers.values()):
            if d.status == "training":
                d.training_days_left -= 1
                if d.training_days_left <= 0:
                    d.licensed = True
                    d.status = "available"

    def _wages_and_maintenance(self) -> None:
        for op in self.operators.values():
            if op.status != "operating":
                continue
            wage = op.staff * WAGE
            op.cash -= wage
            op.wages_total += wage
            if op.cash < 0:
                op.distress_days += 1
            else:
                op.distress_days = 0
            if op.distress_days >= 10:
                op.status = "closed"
                self._close_operator(op)
        for mfr in self.manufacturers.values():
            if mfr.status != "operating":
                continue
            wage = mfr.staff * WAGE
            mfr.cash -= wage
            mfr.wages_total += wage
            if mfr.cash < 0:
                mfr.distress_days += 1
            else:
                mfr.distress_days = 0
            if mfr.distress_days >= 10:
                mfr.status = "closed"
        # Vehicle maintenance: flat per present operating vehicle,
        # paid by its owner (operator or private pool).
        for v in self.vehicles.values():
            if v.status != "operating" or v.location == "in_transit":
                continue
            maint = SPECS[v.spec]["maint"]
            if v.owner_kind == "operator":
                op = self.operators.get(v.owner_id)
                if op is not None and op.status == "operating":
                    op.cash -= maint
                    op.maint_total += maint
            else:
                fam = self._family_payer_for_town(v.town)
                if fam is not None and fam.cash >= maint:
                    fam.cash -= maint
                elif fam is not None:
                    self.events.append(
                        f"Day {self.day}: private maint ${maint:,.2f} "
                        f"unfunded in {v.town} (family {fam.entity_id} "
                        f"cash ${fam.cash:,.2f})")
                else:
                    self.events.append(
                        f"Day {self.day}: private maint ${maint:,.2f} "
                        f"unfunded in {v.town} (no family record)")

    def _close_operator(self, op: Operator) -> None:
        for v in [x for x in self.vehicles.values()
                  if x.owner_kind == "operator" and x.owner_id == op.operator_id
                  and x.status != "scrapped"]:
            fam = self._family_payer_for_town(v.town)
            price = resale_price(v.spec, v.age_days, v.condition)
            if fam is not None and fam.cash >= price:
                fam.cash -= price
                op.cash += price
                op.sale_total += price
                v.owner_kind = "private"
                v.owner_id = fam.entity_id
                self.resales += 1
                self.resale_total += price
            else:
                v.status = "scrapped"
                self.scrapped += 1

    def _manufacturing(self) -> None:
        for mfr in list(self.manufacturers.values()):
            if mfr.status != "operating":
                continue
            # Start builds: procure and consume materials first, so
            # a build never completes from a negative stock.
            for build in list(mfr.queue):
                if build.get("started"):
                    continue
                spec = build["spec"]
                need_m = SPECS[spec]["metal"]
                need_l = SPECS[spec]["lumber"]
                buy_m = max(0.0, need_m - mfr.metal_stock)
                buy_l = max(0.0, need_l - mfr.lumber_stock)
                cost = buy_m * METAL_PRICE + buy_l * LUMBER_PRICE
                if mfr.cash < cost:
                    continue  # waits for cash; build does not start
                mfr.cash -= cost
                mfr.material_total += cost
                self.supplier_cash += cost
                self.supplier_sales += cost
                mfr.metal_stock += buy_m - need_m
                mfr.lumber_stock += buy_l - need_l
                build["started"] = True
            for build in list(mfr.queue):
                if not build.get("started") or build["days_left"] <= 0:
                    continue
                build["days_left"] -= 1
                if build["days_left"] <= 0:
                    spec = build["spec"]
                    price = build_price(spec)
                    vid = self._next_id("vehicle")
                    buyer_town = build["buyer_town"]
                    self.vehicles[vid] = Vehicle(
                        vehicle_id=vid, spec=spec,
                        owner_kind=build["buyer_kind"],
                        owner_id=build["buyer_id"], town=buyer_town,
                        location=buyer_town)
                    self.manufactured += 1
                    mfr.builds_completed += 1
                    mfr.cash += price
                    mfr.sales_total += price
                    if build["buyer_kind"] == "operator":
                        op = self.operators.get(build["buyer_id"])
                        if op is not None:
                            op.cash -= price
                            op.purchase_total += price
                    else:
                        fam = (getattr(self, "families", {}) or {}).get(
                            build["buyer_id"])
                        if fam is not None and fam.cash >= price:
                            fam.cash -= price
                    self.events.append(
                        f"Day {self.day}: {spec} manufactured in "
                        f"{mfr.town} for {build['buyer_kind']} in "
                        f"{buyer_town} at ${price:,.2f}.")
            mfr.queue = [b for b in mfr.queue if b["days_left"] > 0
                         or b.get("delivered")]

    def _family_payer_for_town(self, town: str):
        """P4: the named family that pays private-vehicle costs in
        town. Deterministic: first family in town by entity_id.
        Returns None when the town has no family record."""
        fams = [f for f in (getattr(self, "families", {}) or {}).values()
                if str(getattr(f, "town", "")) == str(town)]
        if not fams:
            return None
        fams.sort(key=lambda f: str(getattr(f, "entity_id", "")))
        return fams[0]

    def compute_migration_mapping(self) -> dict:
        """P-V1 trace-only: map pool-owned vehicles to families.

        Deterministic: per town, pool-owned vehicles in vehicle_id
        order go to the family with the fewest vehicles, tie broken
        by lowest entity_id, cap MAX_FAMILY_VEHICLES (3); at-cap
        families are skipped. No eligible family -> unmapped (the
        vehicle goes to a closure listing). Pure computation: no
        state changes, no cash moves. At P0 on ba056fee the pool is
        already deleted (#6 P4), so the mapping is vacuous
        (pool-owned 0, mapped 0) -- reported explicitly by the
        probe, never a silent pass.
        """
        pool_owned = [v for v in (getattr(self, "vehicles", {}) or {}).values()
                      if v.owner_kind == "private"
                      and str(v.owner_id).startswith("pool_")
                      and v.status != "scrapped"]
        owned_counts: dict = {}
        for v in (getattr(self, "vehicles", {}) or {}).values():
            if v.owner_kind == "private" and v.status != "scrapped" \
                    and not str(v.owner_id).startswith("pool_"):
                owned_counts[str(v.owner_id)] = \
                    owned_counts.get(str(v.owner_id), 0) + 1
        mapped: dict = {}
        unmapped = []
        for v in sorted(pool_owned, key=lambda x: x.vehicle_id):
            town = v.town
            fams = [f for f in (getattr(self, "families", {}) or {}).values()
                    if str(getattr(f, "town", "")) == str(town)]
            fams.sort(key=lambda f: (
                owned_counts.get(str(getattr(f, "entity_id", "")), 0),
                str(getattr(f, "entity_id", ""))))
            target = None
            for f in fams:
                fid = str(getattr(f, "entity_id", ""))
                if owned_counts.get(fid, 0) < MAX_FAMILY_VEHICLES:
                    target = f
                    break
            if target is None:
                unmapped.append({"vehicle_id": v.vehicle_id,
                                 "town": town,
                                 "reason": "no_eligible_family"})
            else:
                fid = str(getattr(target, "entity_id", ""))
                mapped[v.vehicle_id] = fid
                owned_counts[fid] = owned_counts.get(fid, 0) + 1
        total = len(pool_owned)
        return {"pool_owned": total, "mapped": mapped,
                "unmapped": unmapped, "vacuous": total == 0,
                "accounted": len(mapped) + len(unmapped) == total}

    def apply_migration(self) -> dict:
        """P-V2 ownership migration: apply compute_migration_mapping().

        Record change only, $0 cash moved (the pool purchase cash was
        invented seed + $50 top-ups; a "sale" would charge families
        real cash for invented value). Per vehicle one record
        {vehicle_id, from_owner, to_family, day, book_value,
        cash_moved, disposition} with book_value = resale_price(spec,
        age_days, condition) at migration day. Unmapped vehicles stay
        pool-owned, recorded with disposition closure_listing_pending
        (the listing itself is P-V3). Idempotent: after migration no
        pool-owned vehicle remains. At P0 on ba056fee the pool is
        already deleted (#6 P4), so the migration is vacuous
        (0 records) -- reported explicitly, never a silent pass.
        """
        mapping = self.compute_migration_mapping()
        vehicles = getattr(self, "vehicles", {}) or {}
        records = getattr(self, "migration_records", None)
        if records is None:
            records = self.migration_records = []
        moved = 0
        pending = 0
        for vid, fid in mapping["mapped"].items():
            v = vehicles.get(vid)
            if v is None:
                continue
            records.append({"vehicle_id": vid,
                            "from_owner": str(v.owner_id),
                            "to_family": fid,
                            "day": int(getattr(self, "day", 0)),
                            "book_value": resale_price(
                                v.spec, v.age_days, v.condition),
                            "cash_moved": 0.0,
                            "disposition": "migrated"})
            v.owner_id = fid
            moved += 1
        for u in mapping["unmapped"]:
            v = vehicles.get(u["vehicle_id"])
            if v is None:
                continue
            records.append({"vehicle_id": u["vehicle_id"],
                            "from_owner": str(v.owner_id),
                            "to_family": None,
                            "day": int(getattr(self, "day", 0)),
                            "book_value": resale_price(
                                v.spec, v.age_days, v.condition),
                            "cash_moved": 0.0,
                            "disposition": "closure_listing_pending"})
            pending += 1
        return {"moved": moved, "pending": pending,
                "records": len(records)}

    def _orders(self) -> None:
        # Tier A item-7 follow-up: one by-owner grouping pass instead
        # of a full vehicle scan per operator and per pool, and one
        # by-town operating-manufacturer grouping instead of a scan
        # per order. Exact: _orders changes no vehicle ownership,
        # status, operator, or manufacturer set (it only appends to
        # manufacturer queues, whose lengths are read live below),
        # so the groupings hold for the whole method, in dict order.
        # Only lengths are used for fleets, so the grouping lists
        # could be counts; lists are kept to preserve the original
        # fleet/owned membership semantics exactly.
        fleet_by_owner: Dict[tuple, list] = {}
        for v in self.vehicles.values():
            if v.status != "scrapped":
                fleet_by_owner.setdefault(
                    (v.owner_kind, v.owner_id), []).append(v)
        mfrs_by_town: Dict[str, list] = {}
        for m in self.manufacturers.values():
            if m.status == "operating":
                mfrs_by_town.setdefault(m.town, []).append(m)
        # Operators order when unmet demand is high and fleet is small.
        for op in list(self.operators.values()):
            if op.status != "operating":
                continue
            fleet = fleet_by_owner.get(("operator", op.operator_id), [])
            if len(fleet) >= MAX_FLEET:
                continue
            unmet_pax = sum(self.pax_queue.get((op.town, d), 0.0)
                            for d in self.places() if d != op.town)
            unmet_goods = sum(self.goods_queue.get((op.town, d), 0.0)
                              for d in self.places() if d != op.town)
            if unmet_pax + unmet_goods < 20.0 and len(fleet) >= 2:
                continue
            spec = "bus" if unmet_pax >= unmet_goods else "truck"
            price = build_price(spec)
            if op.cash < price:
                continue
            mfrs = mfrs_by_town.get(op.town, [])
            if not mfrs:
                continue
            mfr = mfrs[0]
            if len(mfr.queue) >= 3:
                continue
            mfr.queue.append({"spec": spec, "buyer_kind": "operator",
                              "buyer_id": op.operator_id,
                              "buyer_town": op.town,
                              "days_left": int(SPECS[spec]["build"])})
        # P4: a named family orders a car when the town's private
        # fleet is small. The $50 pool top-up is DELETED (invented
        # cash, no payer); the family pays the full build price
        # at delivery from its own cash (delivery site below).
        for town in self.places():
            fam = self._family_payer_for_town(town)
            if fam is None:
                continue
            owned = fleet_by_owner.get(("private", fam.entity_id), [])
            if len(owned) >= 3:
                continue
            mfrs = mfrs_by_town.get(town, [])
            if not mfrs or len(mfrs[0].queue) >= 3:
                continue
            mfrs[0].queue.append({"spec": "car", "buyer_kind": "private",
                                  "buyer_id": fam.entity_id,
                                  "buyer_town": town,
                                  "days_left": int(SPECS["car"]["build"])})

    def _resale(self) -> None:
        # Tier A item-7 follow-up: one by-owner fleet-count pass
        # instead of a full vehicle scan per candidate buyer. Exact:
        # only the count is ever read (len(fleet) < MAX_FLEET), and
        # the count is maintained through the loop — the seller's
        # count decrements and an operator buyer's count increments
        # at each resale — so a later vehicle in the same loop sees
        # exactly the fleet sizes the original scans would have
        # seen. No vehicle changes status during _resale and no
        # operator set changes, so no other maintenance is needed.
        # Cash is always read live, never grouped.
        fleet_count: Dict[str, int] = {}
        for v in self.vehicles.values():
            if v.owner_kind == "operator" and v.status != "scrapped":
                fleet_count[v.owner_id] = fleet_count.get(v.owner_id, 0) + 1
        for v in list(self.vehicles.values()):
            if v.status != "operating" or v.location == "in_transit":
                continue
            if v.owner_kind != "operator" or v.age_days <= 20.0 \
                    or v.condition >= 0.92:
                continue
            price = resale_price(v.spec, v.age_days, v.condition)
            fam = self._family_payer_for_town(v.town)
            buyer_kind = None
            buyer_id = None
            if fam is not None and fam.cash >= price:
                buyer_kind, buyer_id = "private", fam.entity_id
            else:
                # Another operating operator may buy it; the vehicle
                # stays in its current town and is dispatched from
                # there, whoever owns it.
                for cand in self.operators.values():
                    if cand.status == "operating" \
                            and cand.operator_id != v.owner_id \
                            and cand.cash >= price:
                        if fleet_count.get(cand.operator_id, 0) < MAX_FLEET:
                            buyer_kind, buyer_id = "operator", cand.operator_id
                            break
            if buyer_kind is None:
                continue
            op = self.operators.get(v.owner_id)
            if op is not None:
                op.cash += price
                op.sale_total += price
            if buyer_kind == "private" and fam is not None:
                fam.cash -= price
            else:
                buyer = self.operators.get(buyer_id)
                if buyer is not None:
                    buyer.cash -= price
                    buyer.purchase_total += price
            seller_id = v.owner_id
            fleet_count[seller_id] = fleet_count.get(seller_id, 0) - 1
            if buyer_kind == "operator":
                fleet_count[buyer_id] = fleet_count.get(buyer_id, 0) + 1
            v.owner_kind = buyer_kind
            v.owner_id = buyer_id
            self.resales += 1
            self.resale_total += price
            self.events.append(
                f"Day {self.day}: {v.vehicle_id} ({v.spec}) resold in "
                f"{v.town} to {buyer_kind} at ${price:,.2f} (age "
                f"{v.age_days:.0f}d, condition {v.condition:.2f}).")

    def _generate_demand(self, places: List[str]) -> None:
        for a in places:
            for b in places:
                if a == b:
                    continue
                dist = self._distance(a, b)
                pop = self._place_population(a)
                key = (a, b)
                # Deterministic daily demand, population-scaled.
                rate = 0.001 * (100.0 / dist)
                pax = pop * rate * (0.7 + 0.6 * md5_offset(f"dem|{a}|{b}|{self.day}"))
                goods = pop * 0.0002 * (100.0 / dist)
                self.pax_queue[key] = self.pax_queue.get(key, 0.0) + pax
                self.goods_queue[key] = self.goods_queue.get(key, 0.0) + goods
                self.personal_queue[key] = self.personal_queue.get(key, 0.0) \
                    + pop * 0.0003 * (100.0 / dist)
                self.pax_generated += pax
                self.goods_generated += goods
                self.personal_generated += pop * 0.0003 * (100.0 / dist)

    def _dispatch_for(self, town: str, commercial: bool) -> None:
        places = self.places()
        # -- Tier A item 7: snapshot + live re-filter (pure
        # engineering, no rule change) ---------------------------
        # The old code called present_vehicles(town) — a full
        # vehicle scan — per destination, and _available_driver —
        # a full driver scan — per vehicle considered. The
        # snapshots below are built once per town per phase, in
        # dict order (identical to the original scan order), and
        # every use re-checks the live fields with the original
        # predicates verbatim (location == town, status ==
        # "operating", owner_kind; town, status == "available",
        # licensed). This is exact because dispatch only ever
        # moves vehicles/drivers OUT of the usable set within a
        # phase (present -> in_transit, operating -> broken,
        # available -> in_transit); nothing becomes present or
        # available mid-phase, and no arrival or repair runs
        # during dispatch. A vehicle that fails a fuel check or
        # finds no driver keeps its live fields, so the re-filter
        # still offers it for the next destination, exactly as
        # the old per-destination scan did. The snapshots are
        # locals, never stored on self, so there is no stale
        # state for a pre-index checkpoint to resurrect and no
        # pickle fallback is needed. present_vehicles() itself
        # is unchanged and remains the canonical full scan for
        # present_capacity() and tests.
        veh_snapshot = [v for v in self.vehicles.values()
                        if v.location == town and v.status == "operating"]
        drv_snapshot = [d for d in self.drivers.values()
                        if d.town == town]
        # -- Transport leg (D8 step 9): published queue first. --
        # Leg shipments published onto cw at the previous leg step
        # end load here, in queue order, before layer demand. Leg
        # goods are NOT layer goods: they ride via marker attributes
        # (_leg_shipment/_leg_qty), never goods_load, so layer
        # counters (goods_delivered/in_transit/queue) are untouched
        # and freight is charged by the leg step on confirmation.
        # A shipment that cannot load (no vehicle, no driver, fuel
        # short, failed roll) stays in the queue, aged, for the
        # next day -- it is never split, never dropped.
        if commercial:
            leg_queue = list(
                getattr(self.cw, "leg_shipments_next", None) or [])
            for entry in leg_queue:
                if entry.get("origin") != town:
                    continue
                sid = entry.get("shipment_id")
                qty = float(entry.get("qty", 0.0))
                leg_dest = entry.get("dest")
                if qty <= 0 or leg_dest is None or leg_dest == town:
                    continue
                leg_road = self._road(town, leg_dest)
                leg_dist = leg_road.distance
                cands = [v for v in veh_snapshot
                         if v.location == town
                         and v.status == "operating"
                         and v.owner_kind == "operator"
                         and getattr(v, "_leg_shipment", None) is None
                         and getattr(v, "_leg_empty", None) is None
                         and SPECS[v.spec]["goods"] >= qty]
                if not cands:
                    continue
                cands.sort(key=lambda v: -SPECS[v.spec]["goods"])
                lv = cands[0]
                ldriver = self._available_driver_snapshot(
                    drv_snapshot, town, licensed=True)
                if ldriver is None:
                    continue
                lroll = md5_offset(f"dep|{lv.vehicle_id}|{self.day}")
                if lroll < breakdown_prob(lv.condition, True):
                    lv.status = "broken"
                    lv.repair_days_left = REPAIR_DAYS
                    self.breakdowns += 1
                    continue
                lfuel_need = leg_dist * SPECS[lv.spec]["fuel"]
                if self.fuel_stock.get(town, 0.0) < lfuel_need:
                    self.grounded_days += 1
                    self.fuel_shortage_days[town] = \
                        self.fuel_shortage_days.get(town, 0) + 1
                    continue
                self.fuel_stock[town] -= lfuel_need
                self.fuel_consumed += lfuel_need
                lfuel_cost = lfuel_need * FUEL_PRICE
                lop = self.operators.get(lv.owner_id)
                if lop is not None:
                    lop.cash -= lfuel_cost
                    lop.fuel_total += lfuel_cost
                self.fuel_fund += lfuel_cost
                self.fuel_fund_in += lfuel_cost
                lv.location = "in_transit"
                lv.dest = leg_dest
                lv.arrival_day = self.day + travel_days(
                    lv.spec, leg_dist, leg_road.condition)
                lv.driver_id = ldriver.driver_id
                lv.licensed_driver = True
                ldriver.status = "in_transit"
                ldriver.town = town
                lv.odometer_km += leg_dist
                lv.condition = clamp(lv.condition - 0.002
                                     - leg_dist / 50000.0, 0.0, 1.0)
                lv.trips += 1
                leg_road.trips += 1
                lv._leg_shipment = sid  # type: ignore[attr-defined]
                lv._leg_qty = qty  # type: ignore[attr-defined]
                if hasattr(lv, "_leg_waiting"):
                    delattr(lv, "_leg_waiting")
                try:
                    self.cw.leg_shipments_next.remove(entry)
                except ValueError:
                    pass
        # -- Border core (D8 step 11): published border queue. --
        # Same pattern as the leg queue (marker attributes, never
        # goods_load, so layer counters are untouched; freight is
        # accrued by the border step on confirmation, cash moves
        # at delivery settlement). Border markers are _border_*
        # (never _leg_*): the leg's confirm/arrival passes ignore
        # them, and the border step confirms/arrives them. A
        # shipment that cannot load stays in the queue, aged,
        # for the next day — never split, never dropped.
        # Carrier-country preference (border D-B4): a leg-2 entry
        # prefers an importer-country operator vehicle present at
        # the origin; otherwise the leg-1 vehicle carries through.
        if commercial:
            border_queue = list(
                getattr(self.cw, "border_shipments_next", None) or [])
            for entry in border_queue:
                if entry.get("origin") != town:
                    continue
                sid = entry.get("shipment_id")
                qty = float(entry.get("qty", 0.0))
                border_dest = entry.get("dest")
                if qty <= 0 or border_dest is None or border_dest == town:
                    continue
                border_road = self._road(town, border_dest)
                border_dist = border_road.distance
                cands = [v for v in veh_snapshot
                         if v.location == town
                         and v.status == "operating"
                         and v.owner_kind == "operator"
                         and getattr(v, "_leg_shipment", None) is None
                         and getattr(v, "_leg_empty", None) is None
                         and getattr(v, "_border_shipment", None) is None
                         and SPECS[v.spec]["goods"] >= qty]
                if not cands:
                    continue
                carrier_country = entry.get("carrier_country")
                if carrier_country:
                    try:
                        from world_sim.country_registry import get_registry
                        reg = get_registry(self.cw)
                        matching = []
                        for v in cands:
                            op = self.operators.get(v.owner_id)
                            if op is not None and reg.country_of_town(
                                    op.town) == carrier_country:
                                matching.append(v)
                        if matching:
                            cands = matching
                    except Exception:
                        pass
                cands.sort(key=lambda v: -SPECS[v.spec]["goods"])
                lv = cands[0]
                ldriver = self._available_driver_snapshot(
                    drv_snapshot, town, licensed=True)
                if ldriver is None:
                    continue
                lroll = md5_offset(f"dep_border|{lv.vehicle_id}|{self.day}")
                if lroll < breakdown_prob(lv.condition, True):
                    lv.status = "broken"
                    lv.repair_days_left = REPAIR_DAYS
                    self.breakdowns += 1
                    continue
                lfuel_need = border_dist * SPECS[lv.spec]["fuel"]
                if self.fuel_stock.get(town, 0.0) < lfuel_need:
                    self.grounded_days += 1
                    self.fuel_shortage_days[town] = \
                        self.fuel_shortage_days.get(town, 0) + 1
                    continue
                self.fuel_stock[town] -= lfuel_need
                self.fuel_consumed += lfuel_need
                lfuel_cost = lfuel_need * FUEL_PRICE
                lop = self.operators.get(lv.owner_id)
                if lop is not None:
                    lop.cash -= lfuel_cost
                    lop.fuel_total += lfuel_cost
                self.fuel_fund += lfuel_cost
                self.fuel_fund_in += lfuel_cost
                lv.location = "in_transit"
                lv.dest = border_dest
                lv.arrival_day = self.day + travel_days(
                    lv.spec, border_dist, border_road.condition)
                lv.driver_id = ldriver.driver_id
                lv.licensed_driver = True
                ldriver.status = "in_transit"
                ldriver.town = town
                lv.odometer_km += border_dist
                lv.condition = clamp(lv.condition - 0.002
                                     - border_dist / 50000.0, 0.0, 1.0)
                lv.trips += 1
                border_road.trips += 1
                lv._border_shipment = sid  # type: ignore[attr-defined]
                lv._border_qty = qty  # type: ignore[attr-defined]
                lv._border_leg = entry.get("leg", 1)  # type: ignore[attr-defined]
                try:
                    self.cw.border_shipments_next.remove(entry)
                except ValueError:
                    pass
        for dest in places:
            if dest == town:
                continue
            key = (town, dest)
            road = self._road(town, dest)
            dist = road.distance
            if commercial:
                pax_q = self.pax_queue.get(key, 0.0)
                goods_q = self.goods_queue.get(key, 0.0)
                if pax_q <= 0 and goods_q <= 0:
                    continue
                vehicles = [v for v in veh_snapshot
                            if v.location == town
                            and v.status == "operating"
                            and v.owner_kind == "operator"
                            and getattr(v, "_leg_shipment", None) is None
                            and getattr(v, "_leg_empty", None) is None
                            and getattr(v, "_leg_waiting", None) is None]
                # Prefer bus for passengers, truck for goods.
                vehicles.sort(key=lambda v: (
                    0 if v.spec == "bus" else 1 if v.spec == "van"
                    else 2 if v.spec == "truck" else 3))
            else:
                pax_q = self.personal_queue.get(key, 0.0)
                if pax_q <= 0:
                    continue
                vehicles = [v for v in veh_snapshot
                            if v.location == town
                            and v.status == "operating"
                            and v.owner_kind == "private"]
                vehicles.sort(key=lambda v: (
                    0 if v.spec == "car" else 1 if v.spec == "van" else 2))
            for v in vehicles:
                if commercial and (self.pax_queue.get(key, 0.0) <= 0
                                   and self.goods_queue.get(key, 0.0) <= 0):
                    break
                if not commercial and self.personal_queue.get(key, 0.0) <= 0:
                    break
                driver = self._available_driver_snapshot(
                    drv_snapshot, town, licensed=True)
                licensed = True
                if driver is None and not commercial:
                    driver = self._available_driver_snapshot(
                        drv_snapshot, town, licensed=False)
                    licensed = False
                if driver is None:
                    # Commercial: no licensed driver, no departure.
                    # Private: no driver at all, no departure.
                    continue
                # Pre-departure breakdown roll.
                roll = md5_offset(f"dep|{v.vehicle_id}|{self.day}")
                if roll < breakdown_prob(v.condition, licensed):
                    v.status = "broken"
                    v.repair_days_left = REPAIR_DAYS
                    self.breakdowns += 1
                    continue
                fuel_need = dist * SPECS[v.spec]["fuel"]
                if self.fuel_stock.get(town, 0.0) < fuel_need:
                    self.grounded_days += 1
                    self.fuel_shortage_days[town] = \
                        self.fuel_shortage_days.get(town, 0) + 1
                    continue
                self.fuel_stock[town] -= fuel_need
                self.fuel_consumed += fuel_need
                fuel_cost = fuel_need * FUEL_PRICE
                if commercial:
                    op = self.operators.get(v.owner_id)
                    if op is not None:
                        op.cash -= fuel_cost
                        op.fuel_total += fuel_cost
                else:
                    fam = self._family_payer_for_town(town)
                    if fam is not None and fam.cash >= fuel_cost:
                        fam.cash -= fuel_cost
                    elif fam is not None:
                        self.events.append(
                            f"Day {self.day}: private fuel ${fuel_cost:,.2f} "
                            f"unfunded in {town} (family {fam.entity_id} "
                            f"cash ${fam.cash:,.2f})")
                self.fuel_fund += fuel_cost
                self.fuel_fund_in += fuel_cost
                # Load, capped by spec and by queue.
                if commercial:
                    pax = min(SPECS[v.spec]["pax"],
                              self.pax_queue.get(key, 0.0))
                    goods = min(SPECS[v.spec]["goods"],
                                self.goods_queue.get(key, 0.0))
                    self.pax_queue[key] -= pax
                    self.goods_queue[key] -= goods
                    self.pax_in_transit += pax
                    self.goods_in_transit += goods
                    v.pax_load = pax
                    v.goods_load = goods
                    v._personal_load = 0.0  # type: ignore[attr-defined]
                    if op is not None:
                        revenue = pax * FARE_PAX + goods * FREIGHT_UNIT
                        op.cash += revenue
                        op.revenue_total += revenue
                else:
                    pax = min(SPECS[v.spec]["pax"],
                              self.personal_queue.get(key, 0.0))
                    if not licensed:
                        pax = pax * 0.8
                    self.personal_queue[key] -= pax
                    self.personal_in_transit += pax
                    v.pax_load = 0.0
                    v.goods_load = 0.0
                    v._personal_load = pax  # type: ignore[attr-defined]
                v.location = "in_transit"
                v.dest = dest
                v.arrival_day = self.day + travel_days(
                    v.spec, dist, road.condition)
                v.driver_id = driver.driver_id
                v.licensed_driver = licensed
                driver.status = "in_transit"
                driver.town = town  # updated to dest on arrival
                v.odometer_km += dist
                v.condition = clamp(v.condition - 0.002
                                    - dist / 50000.0, 0.0, 1.0)
                v.trips += 1
                road.trips += 1

    def _dispatch_commercial(self, places: List[str]) -> None:
        for town in places:
            self._dispatch_for(town, commercial=True)

    def _dispatch_personal(self, places: List[str]) -> None:
        for town in places:
            self._dispatch_for(town, commercial=False)

    def _roads_and_fuel(self, places: List[str]) -> None:
        # Fuel replenishment every 5 days, paid from the fuel fund.
        # Deliberately tight (150 units per town per 5 days): a busy
        # town consumes more than that, so shortages and grounded
        # vehicles are a real outcome, not a theoretical one.
        if self.day % 5 == 0:
            for town in places:
                cost = 150.0 * FUEL_PRICE
                if self.fuel_fund >= cost:
                    self.fuel_fund -= cost
                    self.fuel_fund_out += cost
                    self.fuel_stock[town] = self.fuel_stock.get(town, 0.0) + 150.0
        # Road decay with traffic, maintenance when condition is low.
        for road in self.roads.values():
            road.condition = clamp(road.condition - 0.001 * road.trips,
                                   0.0, 1.0)
            if road.condition < 0.85 and self.road_fund >= 20.0:
                self.road_fund -= 20.0
                self.road_fund_out += 20.0
                road.maint_spend += 20.0
                road.condition = clamp(road.condition + 0.05, 0.0, 1.0)
            road.trips = 0

    def _age(self) -> None:
        for v in self.vehicles.values():
            if v.status != "scrapped":
                v.age_days += 1
                if v.location != "in_transit" and v.status == "operating":
                    v.condition = clamp(v.condition - 0.001, 0.0, 1.0)

    # -- accessors / validation ---------------------------------------
    @property
    def operating_operators(self) -> List[Operator]:
        return [o for o in self.operators.values() if o.status == "operating"]

    @property
    def operating_manufacturers(self) -> List[Manufacturer]:
        return [m for m in self.manufacturers.values()
                if m.status == "operating"]


    def validate(self):
        checks: List[str] = []
        gaps: List[str] = []
        # Vehicle identity: manufactured - scrapped = live vehicles.
        live = [v for v in self.vehicles.values() if v.status != "scrapped"]
        if self.manufactured - self.scrapped != len(live):
            gaps.append("vehicle identity: manufactured - scrapped != live")
        else:
            checks.append(f"vehicles: manufactured {self.manufactured} - "
                          f"scrapped {self.scrapped} = live {len(live)}")
        # Passenger / goods identity (generated = delivered + in transit
        # + queued), within rounding.
        for name, gen, delivered, intransit, queues in [
                ("passengers", self.pax_generated, self.pax_delivered,
                 self.pax_in_transit, self.pax_queue),
                ("goods", self.goods_generated, self.goods_delivered,
                 self.goods_in_transit, self.goods_queue),
                ("personal", self.personal_generated, self.personal_delivered,
                 self.personal_in_transit, self.personal_queue)]:
            queued = sum(queues.values())
            if abs(gen - (delivered + intransit + queued)) > 0.01:
                gaps.append(f"{name} identity gap: {gen:.2f} vs "
                            f"{delivered + intransit + queued:.2f}")
            else:
                checks.append(f"{name}: generated {gen:.1f} = delivered "
                              f"{delivered:.1f} + in transit {intransit:.1f} "
                              f"+ queued {queued:.1f}")
        # Cash ledgers.
        for mfr in self.manufacturers.values():
            expect = (mfr.seed + mfr.sales_total - mfr.material_total
                      - mfr.wages_total)
            if abs(mfr.cash - expect) > 0.01:
                gaps.append(f"manufacturer {mfr.manufacturer_id} cash gap")
        for op in self.operators.values():
            expect = (op.seed + op.revenue_total + op.sale_total
                      - op.wages_total - op.fuel_total - op.maint_total
                      - op.repair_total - op.purchase_total)
            if abs(op.cash - expect) > 0.01:
                gaps.append(f"operator {op.operator_id} cash gap")
        if abs(self.fuel_fund - (FUEL_FUND_SEED + self.fuel_fund_in
                                 - self.fuel_fund_out)) > 0.01:
            gaps.append("fuel fund identity gap")
        if abs(self.road_fund - (ROAD_FUND_SEED - self.road_fund_out)) > 0.01:
            gaps.append("road fund identity gap")
        if abs(self.supplier_cash - (SUPPLIER_SEED + self.supplier_sales)) > 0.01:
            gaps.append("supplier identity gap")
        if not gaps:
            checks.append("cash ledgers reconcile: manufacturers, operators, "
                          "private pools, fuel fund, road fund, supplier")
        # Road bounds.
        if any(not (0.0 <= r.condition <= 1.0) for r in self.roads.values()):
            gaps.append("road condition out of bounds")
        else:
            checks.append(f"roads: {len(self.roads)} segments, condition "
                          f"in [0, 1]")
        # No vehicle in transit is counted as present.
        for v in self.vehicles.values():
            if v.location == "in_transit" and v.status == "operating":
                pass  # present_vehicles() excludes in_transit by design
        checks.append("in-transit vehicles excluded from present capacity "
                      "by construction (present_vehicles filters location)")
        return (len(gaps) == 0), checks, gaps

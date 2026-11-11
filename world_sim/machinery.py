"""Heavy machinery for World-Sim, on top of the population-traits world.

DESIGN (written first, before the implementation)
--------------------------------------------------
Dennis's scope, in his words and clarifications: machine
production chain, machine ownership by construction /
mining / farming enterprises AND factories ("Factories
have their own machinery that needs to come from
somewhere and be transported as well"), machine wear /
replacement, oversize transport / delivery -- including
closing the known delivery-leg gap where a newly built
vehicle currently appears in the buyer's town with no
delivery leg.  Design note from earlier pilots: machinery
demand must be per-enterprise, not per-town flat.

WHAT WAS MISSING, AND WHAT THIS ADDS
--------------------------------------
Before this layer there was no heavy machinery as its
own class.  The closest things were trucks (a vehicle
spec: 2 pax, 100 goods units, 55 km/day, $500, 25 metal
+ 8 lumber, 5-day build) and tools as an abstract input
(0.50 tools/worker, $25/tool, wear) -- neither is a
machine an enterprise owns, wears out, or has delivered.
Vehicles came from one manufacturer per town buying
metal at $5/unit and lumber at $3/unit from a supplier
ledger; the buyer paid build price + 20% margin; and a
newly built vehicle APPEARED in the buyer's town with no
delivery leg.  God-mode tungsten-cube hauling demand
(963 loads at 20 t/truckload) was reported only, with no
hauling moving anything in-run (tests only).  This layer
adds the missing class, on the same documented ledger
pattern as the vehicle layer, and it does NOT touch the
vehicle layer (see the delivery-leg follow-on below).

MACHINE KINDS -- DERIVED FROM OWNER WORK, NOT A CATALOGUE
----------------------------------------------------------
There is no catalogue of brand types.  A machine's class
is derived from what its owner enterprise DOES, read
from the backbone operation's own fields (kind, sector,
output) every day:

  * kind == "mine" (resource coal / iron_ore / timber)
    -> "extraction": the machine that digs / cuts.
  * sector == "Construction" (output housing_material)
    -> "earthmoving": the machine that moves earth and
    lifts / places material on a site.
  * sector == "Food" (output food)
    -> "agricultural": the machine that cultivates and
    harvests.  These are the sim's farms: backbone food
    enterprises, the only food-producing enterprises the
    backbone has.
  * kind == "enterprise" in any other transforming
    sector (Metal, Tools, Timber, Furniture, Textiles,
    Health/medicine) -> "plant": the factory machine
    inside a plant that transforms inputs into goods.
  * kind == "generator" / "distributor" / "energy"
    (power plants, power lines) -> NO machine in this
    layer.  Their plant is the generator / line itself,
    already a backbone entity with its own condition
    field; giving it a second machine would double-count
    the same plant.  This exclusion is stated, not hidden,
    and it is why the eligible count is below the raw
    operation count (see the run report).

So the four classes are work functions, not products:
an enterprise that changes sector or kind changes what
class it orders next, and a new sector appearing in a
future backbone run orders "plant" machines by the same
rule, without a code change.

MACHINE SPECS (general rows, same price logic as vehicles)
------------------------------------------------------------
Build price = (metal * $5 + lumber * $3 + $100 labour)
x 1.20 margin -- exactly the vehicle build-price
formula, so a machine price is comparable to a vehicle
price and is not a new price regime.  Weight is what
drives the oversize rule (see below).  Speed is the
heavy-haul speed for oversize machines and the truck
speed for normal ones.  Wear is per operating day.

  class          metal lumber weight speed build maint fuel/km repair wear/day
  earthmoving      30     10     30 t  30     5     $4     0.15     $60    0.004
  extraction       40     12     45 t  30     6     $5     0.20     $80    0.005
  agricultural     15      8     12 t  55     4     $2     0.08     $30    0.003
  plant            25      8     25 t  30     5     $4     0.12     $50    0.004

That gives build prices: earthmoving $336.00, extraction
$403.20, agricultural $238.80, plant $298.80.

PRODUCTION
----------
A machinery manufacturer is a layer entity (one per town
at most, formed by demand, proto days, seed cash, staff),
exactly on the vehicle-manufacturer pattern, but it is a
MACHINERY manufacturer, not the vehicle manufacturer:
the two layers are separate ledgers and are never merged.
Formation: a town with at least 3 eligible enterprises
that still need a machine increments a proto counter;
at 3 proto days a manufacturer forms (seed $1,000, staff
5, wage $2/day).  A manufacturer builds from metal /
lumber stocks: it procures what it lacks from a layer
supplier (metal $5, lumber $3, supplier seed $10,000),
consumes the materials at build start, and completes
after the class build days.  Build queue max 3, as in
the vehicle layer.  On completion the buyer pays the
build price to the manufacturer -- and the machine does
NOT appear in the buyer's town (see Delivery).

OWNERSHIP -- PER ENTERPRISE, INDIVIDUALLY TRACKED
---------------------------------------------------
Every machine is an individual entity: id, class,
owner enterprise id, town (current town when present,
origin when in transit), location (a town, or
"in_transit"), destination and arrival day when in
transit, condition, age, odometer, status, loads, and
delivery fee.  Owner accounts are a layer ledger, one
per eligible enterprise, seeded $1,000 (the same scale
as a vehicle operator seed) -- backbone operations do
not carry individual cash for non-generator enterprises
(their cash field is $0.00), so a layer account is the
only honest place for machine cash, and it is labelled
as such.  Target machines per enterprise: 1, plus 1
more per 50 workforce above the first 50 (so a 20-worker
enterprise targets 1; the rule scales, it does not flat-
rate a town).  An enterprise orders when owned +
in-transit + queued < target and its account can pay
the build price.  It orders first from a manufacturer
in its own town, then from the nearest other town's
manufacturer (by road distance) -- cross-town ordering
is what creates delivery legs; same-town-only ordering
is the reason the vehicle layer never needed one.

Resale: an operating machine older than 20 days with
condition below 0.92 may be resold to another eligible
enterprise in the SAME town whose account can pay the
resale price (same depreciation as vehicles:
base * (0.30 + 0.70 * condition) * max(0.20, 1 - age /
1000)).  A resale is a local transfer, recorded, with
cash moving -- no delivery leg is needed inside one town,
and none is invented.  If the owner enterprise leaves
the backbone operations (closure / starvation), its
machines are NOT deleted: they move to the town's
machinery pool (owner_kind "pool") and may be bought
by an eligible enterprise in that town at the resale
price; they remain counted, and validate() counts them.

WEAR, BREAKDOWN, REPAIR, REPLACEMENT, SCRAP
--------------------------------------------
An operating, present machine wears 0.003-0.005 per day
by class (see specs).  Each day it also faces a
breakdown roll on the vehicle formula: probability
clamp((1 - condition) * 0.25, 0, 0.30) from an md5
offset, so a worn machine breaks more often.  A broken
machine is out of service for 2 days (REPAIR_DAYS, as in
vehicles), pays the class repair cost from its owner's
account, and is restored to condition 0.85.  A machine
is SCRAPPED, never silently deleted, when either its
age exceeds 1,000 days or its condition falls to 0.10
or below at a breakdown: the owner receives scrap value
(weight * $2.00 per tonne, a documented primitive) and
the machine's status becomes "scrapped" and stays
counted in the manufactured - scrapped = live identity.
A scrapped machine creates replacement demand the next
day by the same target rule (owned < target), so
replacement is demand, not a scripted repurchase.
Scrap in a 75-day run is expected to be 0 (age and wear
cannot reach the scrap bounds in 75 days) -- that zero
is reported, and scrap is proved in unit tests by
forcing wear / age, not by waiting 1,000 days.

DELIVERY -- THE LEG THAT WAS MISSING
---------------------------------------
On build completion the machine is dispatched, not
placed: location "in_transit", origin = manufacturer
town, dest = buyer town, loads and speed by the oversize
rule (below), arrival day = today + travel days, where
travel days = ceil(distance / (speed * road_factor))
and road_factor = 0.75 + 0.25 * road condition, exactly
the vehicle travel formula.  Same-town delivery is still
a leg: 1 day in transit (local haul), recorded as such,
not instant placement.  On arrival the machine's
location becomes the destination town, its odometer
gains the distance, and an arrival breakdown roll (same
probability formula) may break it at the destination,
where it is then repaired.  While in transit a machine
is NOT counted as present in either town, NOT usable by
its owner, and NOT available for resale.  The delivery
fee (loads * distance * $0.20 per load-km) is paid by
the buyer to the layer haul fund on dispatch; fuel cost
(distance * fuel/km * $0.50) is paid out of the haul
fund on dispatch, so the haul fund identity is seed +
fees - fuel costs.  Roads are this layer's own segments
(same distances as the transport routes, condition
starting 0.90, decaying 0.001 per trip per day,
maintained $20 from the haul fund below 0.85 for +0.05,
as in the vehicle layer) -- the vehicle layer's roads
are not in this wrap chain, so they cannot be reused,
and reusing them by assertion would be false.

OVERSIZE TRANSPORT
------------------
Normal truck load = 20 tonnes per load (the god-mode
tungsten-cube arithmetic: 19,250 tonnes / 20 t = 963
loads, used here as a reference case in tests, not
in-run).  A machine is oversize iff weight > 20 t:
earthmoving (30 t, 2 loads), extraction (45 t, 3 loads),
plant (25 t, 2 loads) are oversize; agricultural (12 t,
1 load) is not.  Oversize machines travel at heavy-haul
speed 30 km/day (not truck 55 km/day), need a
heavy-haul movement (recorded as haul_kind
"heavy_haul" vs "truck"), and pay the delivery fee on
all their loads.  So the iron town -> the grain town (120 km)
takes 4 days oversize on a perfect road (120 / 30) and
5 days at condition 0.90 (factor 0.975, 120 / 29.25 =
4.11 -> 5); the iron town -> the timber town (180 km) takes
6 days perfect, 7 days at 0.90; the grain town -> the timber town
(90 km) takes 3 days perfect, 4 days at 0.90.  The
tungsten cube is NOT hauled in-run: it is a god-mode
spawned object, not a machine, and hauling it would
need a god-mode object registry this layer does not
own -- the 963-load arithmetic is proved in tests as
the load formula, not claimed as an in-run haul.

WHAT THIS LAYER DOES NOT DO (stated, not hidden)
--------------------------------------------------
* It does NOT write into backbone operation capacity,
  workforce, or cash.  A machine factor per enterprise
  (1 + 0.05 per operating present machine, capped at
  1.20) is computed and REPORTED as a layer index, the
  same way innovation productivity is a layer index:
  wiring it into backbone capacity would be a backbone
  rule change, and it is not claimed here.  A future
  milestone may wire it, with its own calibration.
* It does NOT reach settlements in-run: owner
  enterprises are backbone operations, and backbone
  operations exist only in the iron town / the grain town /
  the timber town (the second-audit rank-2 limitation:
  backbone layers iterate only the three towns).
  Manufacturers and machines in a settlement are
  latent -- the code iterates places() including
  settlements, but with no eligible enterprise there,
  no manufacturer forms and no machine is ordered.
* It does NOT give newly built VEHICLES a delivery
  leg.  That is a NAMED FOLLOW-ON.  Corrected MF1
  headline: VehiclesWorld steps on BOTH the BailWorld
  wrap chain AND the earth chain.  The earth chain
  builds EconomyWorld, run_d20.py:308 steps it,
  EconomyWorld.step at economy.py:849 calls
  self.base.step() at :851, cascading through
  vehicles.py:487 and security_forces.py:1249, and
  WarLayer steps daily but no-ops without radicals or
  parents.  The remaining blocker is inside vehicles.py:
  orders are same-town-only (a manufacturer is only
  chosen when manufacturer.town == buyer town), so there
  is no cross-town vehicle order for a leg to attach to.
  Fixing it means changing vehicles.py ordering +
  manufacturing semantics (a rule change to a different
  milestone's system, with its own test updates).
  Neither is done silently inside this milestone, and
  world_sim/vehicles.py is untouched here.

ACCOUNTING BOUNDARY (read before claiming integration)
-------------------------------------------------------
All cash here -- manufacturers, owner accounts, town
pools, the supplier, the haul fund -- is THIS layer's
ledger, seeded as documented primitives (like the
vehicle layer's seeds and the central bank's reserves
seed).  It is never added to a backbone total, and no
backbone ledger is mutated: backbone operations keep
their own cash (generator / distributor cash is
untouched), backbone families keep their own books,
and backbone construction materials are never drawn.
Layer machine counts must never be summed with vehicle
counts (a machine is not a vehicle, and the two fleets
are separate).

Determinism: all rolls use hashlib.md5, never Python
hash().  No id()-keyed caches: every lookup is by
string id or town name, so a pickled world unpickles
with the same lookups.  This world must still pickle
as-is for checkpoint/resume (see world_sim/checkpoint.py):
it is a plain object graph of dataclasses, dicts,
lists, and sets, with no file handles, locks, or
lambdas stored in it.
"""

from __future__ import annotations
from world_sim.neutral_gen import (
    CAPITAL_TOWN,
    TOWN_IRON,
)

import hashlib
import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from world_sim.population_traits import PopulationTraitsWorld
from world_sim.services import TOWNS
from world_sim.transport import ROUTE_DISTANCE

# Machine specs: general rows by WORK CLASS, not brand types.
# metal/lumber units, weight tonnes, speed km/day, build days,
# maintenance $/day, fuel units/km, repair $, wear/day.
SPECS: Dict[str, Dict[str, float]] = {
    "earthmoving": {"metal": 30.0, "lumber": 10.0, "weight": 30.0,
                    "speed": 30.0, "build": 5.0, "maint": 4.0,
                    "fuel": 0.15, "repair": 60.0, "wear": 0.004},
    "extraction": {"metal": 40.0, "lumber": 12.0, "weight": 45.0,
                   "speed": 30.0, "build": 6.0, "maint": 5.0,
                   "fuel": 0.20, "repair": 80.0, "wear": 0.005},
    "agricultural": {"metal": 15.0, "lumber": 8.0, "weight": 12.0,
                     "speed": 55.0, "build": 4.0, "maint": 2.0,
                     "fuel": 0.08, "repair": 30.0, "wear": 0.003},
    "plant": {"metal": 25.0, "lumber": 8.0, "weight": 25.0,
              "speed": 30.0, "build": 5.0, "maint": 4.0,
              "fuel": 0.12, "repair": 50.0, "wear": 0.004},
}
METAL_PRICE = 5.0
LUMBER_PRICE = 3.0
LABOUR_COST = 100.0
MARGIN = 0.20
FUEL_PRICE = 0.50
TRUCK_LOAD_TONNES = 20.0
HEAVY_HAUL_SPEED = 30.0
REPAIR_DAYS = 2
REPAIR_CONDITION = 0.85
SCRAP_AGE_DAYS = 1000.0
SCRAP_CONDITION = 0.10
SCRAP_VALUE_PER_TONNE = 2.0
DELIVERY_FEE_PER_LOAD_KM = 0.20
MANUFACTURER_SEED = 1000.0
OWNER_SEED = 1000.0
SUPPLIER_SEED = 10000.0
HAUL_FUND_SEED = 3000.0
WAGE = 2.0
MANUFACTURER_STAFF = 5.0
MAX_QUEUE = 3
PROTO_DAYS = 3
PROTO_DEMAND_MIN = 3
RESALE_MIN_AGE = 20.0
RESALE_MAX_CONDITION = 0.92


def md5_offset(key: str) -> float:
    return (int(hashlib.md5(key.encode()).hexdigest(), 16) % 10000) / 10000.0


def clamp(x: float, lo: float, hi: float) -> float:
    return min(hi, max(lo, x))


def route_key(a: str, b: str) -> Tuple[str, str]:
    return (a, b) if (a, b) in ROUTE_DISTANCE else (b, a)


def road_factor(condition: float) -> float:
    return 0.75 + 0.25 * clamp(condition, 0.0, 1.0)


def build_price(cls: str) -> float:
    s = SPECS[cls]
    material = s["metal"] * METAL_PRICE + s["lumber"] * LUMBER_PRICE
    return round((material + LABOUR_COST) * (1.0 + MARGIN), 2)


def resale_price(cls: str, age_days: float, condition: float) -> float:
    base = build_price(cls)
    age_factor = max(0.20, 1.0 - age_days / 1000.0)
    return round(base * (0.30 + 0.70 * clamp(condition, 0.0, 1.0)) * age_factor, 2)


def scrap_value(cls: str) -> float:
    return round(SPECS[cls]["weight"] * SCRAP_VALUE_PER_TONNE, 2)


def loads_for(cls: str) -> int:
    """Loads at 20 t per truckload; the tungsten-cube
    reference case: 19250 / 20 = 962.5 -> 963 loads."""
    return max(1, math.ceil(SPECS[cls]["weight"] / TRUCK_LOAD_TONNES))


def loads_for_weight(weight_tonnes: float) -> int:
    return max(1, math.ceil(weight_tonnes / TRUCK_LOAD_TONNES))


def is_oversize(cls: str) -> bool:
    return SPECS[cls]["weight"] > TRUCK_LOAD_TONNES


def breakdown_prob(condition: float) -> float:
    return clamp((1.0 - condition) * 0.25, 0.0, 0.30)


def travel_days(cls: str, distance: float, condition: float) -> int:
    speed = SPECS[cls]["speed"] * road_factor(condition)
    return max(1, math.ceil(distance / speed))


def machine_class_for(operation) -> Optional[str]:
    """Derive a machine class from a backbone operation's
    own fields.  Returns None for generators/distributors
    (their plant is already a backbone entity)."""
    kind = getattr(operation, "kind", "enterprise")
    if kind in ("generator", "distributor", "energy"):
        return None
    if kind == "mine":
        return "extraction"
    sector = getattr(operation, "sector", "")
    if sector == "Construction":
        return "earthmoving"
    if sector == "Food":
        return "agricultural"
    if kind == "enterprise":
        return "plant"
    return None


def target_machines(operation) -> int:
    """1 per enterprise, +1 per 50 workforce above 50."""
    wf = float(getattr(operation, "workforce", 0.0) or 0.0)
    return 1 + int(max(0.0, wf - 50.0) // 50)


@dataclass
class Machine:
    machine_id: str
    cls: str  # earthmoving | extraction | agricultural | plant
    owner_kind: str  # "enterprise" | "pool"
    owner_id: str  # backbone operation entity_id, or pool id
    town: str  # current town when present; origin when in transit
    location: str = ""  # town when present, else "in_transit"
    dest: str = ""
    origin: str = ""
    arrival_day: int = 0
    haul_kind: str = ""  # "truck" | "heavy_haul"
    loads: int = 1
    delivery_fee: float = 0.0
    status: str = "operating"  # operating | broken | scrapped
    repair_days_left: int = 0
    condition: float = 1.0
    age_days: float = 0.0
    odometer_km: float = 0.0
    delivered_day: Optional[int] = None
    last_resale_day: int = -100


@dataclass
class MachineryManufacturer:
    manufacturer_id: str
    town: str
    status: str = "operating"
    formed_day: Optional[int] = None
    staff: float = MANUFACTURER_STAFF
    cash: float = MANUFACTURER_SEED
    seed: float = MANUFACTURER_SEED
    sales_total: float = 0.0
    material_total: float = 0.0
    wages_total: float = 0.0
    metal_stock: float = 0.0
    lumber_stock: float = 0.0
    builds_completed: int = 0
    queue: List[dict] = field(default_factory=list)
    distress_days: int = 0


@dataclass
class OwnerAccount:
    owner_id: str  # backbone operation entity_id
    town: str
    cls: str
    cash: float = OWNER_SEED
    seed: float = OWNER_SEED
    purchase_total: float = 0.0
    sale_total: float = 0.0
    scrap_total: float = 0.0
    maint_total: float = 0.0
    repair_total: float = 0.0
    delivery_total: float = 0.0


@dataclass
class TownPool:
    pool_id: str
    town: str
    cash: float = 0.0
    sale_total: float = 0.0


@dataclass
class Road:
    a: str
    b: str
    distance: float
    condition: float = 0.90
    trips: int = 0
    maint_spend: float = 0.0


class MachineryWorld:
    """PopulationTraitsWorld + individually tracked heavy machinery."""

    def __init__(self, seed: int = 20261024,
                 expansion_mode: str = "population_growth",
                 capital_town: str = CAPITAL_TOWN, countries=None):
        self.seed = seed
        self.day = 0
        self.base = PopulationTraitsWorld(seed=seed,
                                          expansion_mode=expansion_mode,
                                          capital_town=capital_town, countries=countries)
        self.cw = self.base.cw
        self.events: List[str] = []
        self._counter = 0
        self.machines: Dict[str, Machine] = {}
        self.manufacturers: Dict[str, MachineryManufacturer] = {}
        self.owner_accounts: Dict[str, OwnerAccount] = {}
        self.pools: Dict[str, TownPool] = {}
        self.roads: Dict[Tuple[str, str], Road] = {}
        self._proto_mfr: Dict[str, int] = {}
        self.manufactured = 0
        self.delivered = 0
        self.breakdowns = 0
        self.repairs = 0
        self.out_of_service_days = 0
        self.resales = 0
        self.resale_total = 0.0
        self.scrapped = 0
        self.scrap_total = 0.0
        self.replacements_ordered = 0
        self.supplier_cash = SUPPLIER_SEED
        self.supplier_sales = 0.0
        self.haul_fund = HAUL_FUND_SEED
        self.haul_fees_in = 0.0
        self.haul_fuel_out = 0.0
        self.haul_maint_out = 0.0
        self.fuel_consumed = 0.0
        self._first_events: set = set()
        self._scrap_owners: set = set()

    # -- helpers ------------------------------------------------------
    def _next_id(self, prefix: str) -> str:
        self._counter += 1
        return f"{prefix}_{self._counter:04d}"

    def _event_once(self, key: str, text: str) -> None:
        if key not in self._first_events:
            self._first_events.add(key)
            self.events.append(text)

    def places(self) -> List[str]:
        try:
            return list(self.base.places())
        except Exception:
            return list(TOWNS)

    def _operations(self):
        try:
            return self.cw.operations
        except Exception:
            return {}

    def _eligible(self):
        """Backbone operations that need a machine, by id."""
        out = {}
        for oid, op in (self._operations() or {}).items():
            cls = machine_class_for(op)
            if cls is not None:
                out[oid] = (op, cls)
        return out

    def _distance(self, a: str, b: str) -> float:
        if a == b:
            return 0.0
        if (a, b) in ROUTE_DISTANCE or (b, a) in ROUTE_DISTANCE:
            return float(ROUTE_DISTANCE[route_key(a, b)])
        # Settlement links from the expansion layer, else the
        # same deterministic generated link the vehicle layer
        # documents (55-97 km).
        try:
            exp = self.base._find_obj("ExpansionWorld")
            for settlement in getattr(exp, "settlements", []) or []:
                for link in getattr(settlement, "links", []) or []:
                    if {link.origin, settlement.name} == {a, b}:
                        return float(link.distance_km)
        except Exception:
            pass
        return 55.0 + (md5_offset(f"road|{a}|{b}") * 42.0)

    def _road(self, a: str, b: str) -> Road:
        key = tuple(sorted((a, b)))
        if key not in self.roads:
            self.roads[key] = Road(a=key[0], b=key[1],
                                   distance=self._distance(a, b))
        return self.roads[key]

    def present_machines(self, town: str) -> List[Machine]:
        return [m for m in self.machines.values()
                if m.location == town and m.status != "scrapped"]

    def machines_in_transit(self) -> List[Machine]:
        return [m for m in self.machines.values()
                if m.location == "in_transit" and m.status != "scrapped"]

    def _account_for(self, op, cls: str) -> OwnerAccount:
        acc = self.owner_accounts.get(op.entity_id)
        if acc is None:
            acc = OwnerAccount(owner_id=op.entity_id, town=op.town, cls=cls)
            self.owner_accounts[op.entity_id] = acc
        return acc

    def _owned_count(self, owner_id: str) -> int:
        return sum(1 for m in self.machines.values()
                   if m.owner_id == owner_id and m.owner_kind == "enterprise"
                   and m.status != "scrapped")

    def _queued_count(self, owner_id: str) -> int:
        n = 0
        for mfr in self.manufacturers.values():
            for b in mfr.queue:
                if b.get("buyer_id") == owner_id and b.get("days_left", 0) > 0:
                    n += 1
        return n

    def machine_factor(self, owner_id: str) -> float:
        """Layer index only (NOT a backbone write): 1 + 0.05
        per operating present machine, capped at 1.20."""
        n = sum(1 for m in self.machines.values()
                if m.owner_id == owner_id and m.owner_kind == "enterprise"
                and m.location != "in_transit" and m.status == "operating")
        return round(min(1.20, 1.0 + 0.05 * n), 4)

    # -- step ---------------------------------------------------------
    def step(self) -> None:
        self.base.step()
        self.day = self.base.day
        places = self.places()
        for town in places:
            if town not in self.pools:
                self.pools[town] = TownPool(pool_id=f"pool_{town}", town=town)
        self._arrivals()
        self._repair_and_scrap()
        self._orphans()
        self._form_manufacturers(places)
        self._wages_and_maintenance()
        self._manufacturing()
        self._orders()
        self._resale()
        self._roads()
        self._age_and_wear()

    def _arrivals(self) -> None:
        for m in list(self.machines.values()):
            if m.location != "in_transit" or m.status == "scrapped":
                continue
            if m.arrival_day > self.day:
                continue
            dest = m.dest
            dist = self._distance(m.origin, dest) if m.origin != dest else 0.0
            roll = md5_offset(f"mach_arrive|{m.machine_id}|{self.day}")
            if roll < breakdown_prob(m.condition):
                m.status = "broken"
                m.repair_days_left = REPAIR_DAYS
                self.breakdowns += 1
                # Arrival breakdown pays the class repair cost at
                # breakdown time, exactly like a breakdown in use
                # (see _age_and_wear); repair itself is free.
                acc = self.owner_accounts.get(m.owner_id)
                cost = SPECS[m.cls]["repair"]
                if m.owner_kind == "enterprise" and acc is not None:
                    acc.cash -= cost
                    acc.repair_total += cost
                elif m.owner_kind == "pool":
                    # Pool repair is a pool cost, on the same
                    # net-ledger convention as pool maintenance.
                    pool = self.pools.get(dest)
                    if pool is not None:
                        pool.cash -= cost
                        pool.sale_total -= cost
                self.events.append(
                    f"Day {self.day}: {m.machine_id} ({m.cls}) broke down "
                    f"on arrival in {dest}; repair {REPAIR_DAYS} days "
                    f"at ${cost:,.2f}.")
            m.location = dest
            m.town = dest
            m.odometer_km += dist
            m.delivered_day = self.day
            m.dest = ""
            m.origin = ""
            self.delivered += 1
            self.events.append(
                f"Day {self.day}: {m.machine_id} ({m.cls}, {m.loads} loads, "
                f"{m.haul_kind}) delivered to {dest}.")

    def _repair_and_scrap(self) -> None:
        for m in list(self.machines.values()):
            if m.status == "broken":
                self.out_of_service_days += 1
                m.repair_days_left -= 1
                if m.repair_days_left <= 0:
                    m.status = "operating"
                    m.condition = REPAIR_CONDITION
                    self.repairs += 1
            elif m.status == "operating":
                # Scrap at the bounds, never silent deletion.
                if m.age_days >= SCRAP_AGE_DAYS or m.condition <= SCRAP_CONDITION:
                    self._scrap(m, reason="age" if m.age_days >= SCRAP_AGE_DAYS else "wear")

    def _scrap(self, m: Machine, reason: str) -> None:
        value = scrap_value(m.cls)
        m.status = "scrapped"
        self.scrapped += 1
        self.scrap_total += value
        if m.owner_kind == "enterprise":
            acc = self.owner_accounts.get(m.owner_id)
            if acc is not None:
                acc.cash += value
                acc.scrap_total += value
        elif m.owner_kind == "pool":
            pool = self.pools.get(m.town)
            if pool is not None:
                pool.cash += value
                pool.sale_total += value
        if m.owner_kind == "enterprise":
            # Replacement demand: the next order this enterprise
            # places is counted as a replacement, not a first buy.
            self._scrap_owners.add(m.owner_id)
        self.events.append(
            f"Day {self.day}: {m.machine_id} ({m.cls}) scrapped ({reason}, "
            f"age {m.age_days:.0f}d, condition {m.condition:.2f}) for "
            f"${value:,.2f} to its owner.")

    def _orphans(self) -> None:
        """Owner enterprise gone from backbone operations: its
        machines move to the town pool, counted, never deleted."""
        eligible = self._eligible()
        for m in list(self.machines.values()):
            if m.owner_kind != "enterprise" or m.status == "scrapped":
                continue
            if m.owner_id in eligible:
                continue
            # In-transit machines STAY in transit to their
            # destination (they still arrive, and delivered
            # is then a clean arrival count); only their
            # owner changes, to the DESTINATION town's pool.
            # Diverting them instantly to a town would have
            # made present machines appear without a delivery,
            # which is exactly the gap this layer closes.
            town = m.dest if m.location == "in_transit" else m.town
            pool = self.pools.get(town)
            if pool is None:
                pool = TownPool(pool_id=f"pool_{town}", town=town)
                self.pools[town] = pool
            m.owner_kind = "pool"
            m.owner_id = pool.pool_id
            self.events.append(
                f"Day {self.day}: {m.machine_id} ({m.cls}) orphaned "
                f"(owner left backbone operations); moved to {town} pool.")

    def _form_manufacturers(self, places: List[str]) -> None:
        eligible = self._eligible()
        for town in places:
            if any(m.town == town and m.status == "operating"
                   for m in self.manufacturers.values()):
                continue
            need = 0
            for oid, (op, _cls) in eligible.items():
                if op.town != town:
                    continue
                if self._owned_count(oid) + self._queued_count(oid) < target_machines(op):
                    need += 1
            if need >= PROTO_DEMAND_MIN:
                self._proto_mfr[town] = self._proto_mfr.get(town, 0) + 1
                if self._proto_mfr[town] >= PROTO_DAYS:
                    mid = self._next_id("mach_mfr")
                    self.manufacturers[mid] = MachineryManufacturer(
                        manufacturer_id=mid, town=town, status="operating",
                        formed_day=self.day)
                    self.events.append(
                        f"Day {self.day}: machinery manufacturer formed in "
                        f"{town} (seed ${MANUFACTURER_SEED:,.0f}).")

    def _wages_and_maintenance(self) -> None:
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
        for m in self.machines.values():
            if m.status != "operating" or m.location == "in_transit":
                continue
            maint = SPECS[m.cls]["maint"]
            if m.owner_kind == "enterprise":
                acc = self.owner_accounts.get(m.owner_id)
                if acc is not None:
                    acc.cash -= maint
                    acc.maint_total += maint
            else:
                # Pool machines: maintenance is a pool cost.
                # The pool's ledger is a single net figure
                # (sale_total): sales add to it, maintenance
                # subtracts from it, so cash == sale_total
                # is the pool identity checked in validate().
                pool = self.pools.get(m.town)
                if pool is not None:
                    pool.cash -= maint
                    pool.sale_total -= maint

    def _manufacturing(self) -> None:
        for mfr in list(self.manufacturers.values()):
            if mfr.status != "operating":
                continue
            for build in list(mfr.queue):
                if build.get("started"):
                    continue
                cls = build["cls"]
                need_m = SPECS[cls]["metal"]
                need_l = SPECS[cls]["lumber"]
                buy_m = max(0.0, need_m - mfr.metal_stock)
                buy_l = max(0.0, need_l - mfr.lumber_stock)
                cost = buy_m * METAL_PRICE + buy_l * LUMBER_PRICE
                if mfr.cash < cost:
                    continue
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
                    cls = build["cls"]
                    price = build_price(cls)
                    buyer_town = build["buyer_town"]
                    # Dispatch, not placement: the delivery leg.
                    if mfr.town == buyer_town:
                        dist = 0.0
                        days = 1
                        road_cond = 0.90
                    else:
                        road = self._road(mfr.town, buyer_town)
                        dist = road.distance
                        road_cond = road.condition
                        days = travel_days(cls, dist, road_cond)
                        road.trips += 1
                    loads = loads_for(cls)
                    haul_kind = "heavy_haul" if is_oversize(cls) else "truck"
                    fee = round(loads * dist * DELIVERY_FEE_PER_LOAD_KM, 2) if dist > 0 else 0.0
                    fuel = dist * SPECS[cls]["fuel"]
                    fuel_cost = round(fuel * FUEL_PRICE, 2)
                    self.fuel_consumed += fuel
                    self.haul_fuel_out += fuel_cost
                    # Fee is charged at dispatch, even for a
                    # same-town 1-day local haul (fee $0 there,
                    # since distance is 0 -- stated, not hidden).
                    acc = self.owner_accounts.get(build["buyer_id"])
                    if acc is not None and fee > 0:
                        acc.cash -= fee
                        acc.delivery_total += fee
                        self.haul_fund += fee
                        self.haul_fees_in += fee
                    # Haul fuel is paid out of the haul fund.
                    self.haul_fund -= fuel_cost
                    mid = self._next_id("machine")
                    self.machines[mid] = Machine(
                        machine_id=mid, cls=cls, owner_kind="enterprise",
                        owner_id=build["buyer_id"], town=mfr.town,
                        location="in_transit", dest=buyer_town,
                        origin=mfr.town, arrival_day=self.day + days,
                        haul_kind=haul_kind, loads=loads, delivery_fee=fee)
                    self.manufactured += 1
                    mfr.builds_completed += 1
                    mfr.cash += price
                    mfr.sales_total += price
                    if acc is not None:
                        acc.cash -= price
                        acc.purchase_total += price
                    self.events.append(
                        f"Day {self.day}: {cls} machine dispatched from "
                        f"{mfr.town} to {buyer_town} ({loads} loads, "
                        f"{haul_kind}, {dist:.0f} km, arrival day "
                        f"{self.day + days}, fee ${fee:,.2f}) at "
                        f"${price:,.2f}.")
            mfr.queue = [b for b in mfr.queue if b["days_left"] > 0]

    def _orders(self) -> None:
        eligible = self._eligible()
        for oid, (op, cls) in eligible.items():
            acc = self._account_for(op, cls)
            target = target_machines(op)
            have = self._owned_count(oid) + self._queued_count(oid)
            if have >= target:
                continue
            price = build_price(cls)
            if acc.cash < price:
                continue
            # Prefer same-town manufacturer, then nearest other town.
            mfrs = [m for m in self.manufacturers.values()
                    if m.status == "operating" and len(m.queue) < MAX_QUEUE]
            if not mfrs:
                continue
            same = [m for m in mfrs if m.town == op.town]
            if same:
                mfr = same[0]
            else:
                mfr = min(mfrs, key=lambda m: self._distance(op.town, m.town))
            if oid in self._scrap_owners:
                self.replacements_ordered += 1
                self._scrap_owners.discard(oid)
            mfr.queue.append({"cls": cls, "buyer_kind": "enterprise",
                              "buyer_id": oid, "buyer_town": op.town,
                              "days_left": int(SPECS[cls]["build"])})

    def _resale(self) -> None:
        eligible = self._eligible()
        for m in list(self.machines.values()):
            if m.status != "operating" or m.location == "in_transit":
                continue
            if m.owner_kind != "enterprise" or m.age_days <= RESALE_MIN_AGE \
                    or m.condition >= RESALE_MAX_CONDITION \
                    or (self.day - m.last_resale_day) < 30:
                continue
            price = resale_price(m.cls, m.age_days, m.condition)
            # Buyer: another eligible enterprise in the same town.
            buyer = None
            for oid, (op, _cls) in eligible.items():
                if oid == m.owner_id or op.town != m.town:
                    continue
                acc = self.owner_accounts.get(oid)
                if acc is not None and acc.cash >= price:
                    buyer = (oid, acc)
                    break
            if buyer is None and m.owner_kind == "enterprise":
                # Pool-owned machines are bought by enterprises too;
                # that path is handled below by the pool branch.
                continue
            if buyer is None:
                continue
            seller_acc = self.owner_accounts.get(m.owner_id)
            if seller_acc is not None:
                seller_acc.cash += price
                seller_acc.sale_total += price
            buyer[1].cash -= price
            buyer[1].purchase_total += price
            m.owner_kind = "enterprise"
            m.owner_id = buyer[0]
            m.last_resale_day = self.day
            self.resales += 1
            self.resale_total += price
            self.events.append(
                f"Day {self.day}: {m.machine_id} ({m.cls}) resold in "
                f"{m.town} at ${price:,.2f} (age {m.age_days:.0f}d, "
                f"condition {m.condition:.2f}).")
        # Pool machines: an eligible enterprise in the same town
        # may buy a pool machine at the resale price.
        for m in list(self.machines.values()):
            if m.status != "operating" or m.location == "in_transit":
                continue
            if m.owner_kind != "pool":
                continue
            price = resale_price(m.cls, m.age_days, m.condition)
            for oid, (op, _cls) in eligible.items():
                if op.town != m.town:
                    continue
                acc = self.owner_accounts.get(oid)
                if acc is not None and acc.cash >= price:
                    pool = self.pools.get(m.town)
                    if pool is not None:
                        pool.cash += price
                        pool.sale_total += price
                    acc.cash -= price
                    acc.purchase_total += price
                    m.owner_kind = "enterprise"
                    m.owner_id = oid
                    m.last_resale_day = self.day
                    self.resales += 1
                    self.resale_total += price
                    self.events.append(
                        f"Day {self.day}: pool machine {m.machine_id} "
                        f"({m.cls}) bought in {m.town} at ${price:,.2f}.")
                    break

    def _roads(self) -> None:
        for road in self.roads.values():
            road.condition = clamp(road.condition - 0.001 * road.trips,
                                   0.0, 1.0)
            if road.condition < 0.85 and self.haul_fund >= 20.0:
                self.haul_fund -= 20.0
                self.haul_maint_out += 20.0
                road.maint_spend += 20.0
                road.condition = clamp(road.condition + 0.05, 0.0, 1.0)
            road.trips = 0

    def _age_and_wear(self) -> None:
        for m in self.machines.values():
            if m.status == "scrapped":
                continue
            m.age_days += 1
            if m.location != "in_transit" and m.status == "operating":
                m.condition = clamp(m.condition - SPECS[m.cls]["wear"], 0.0, 1.0)
                # Daily breakdown roll for present operating machines.
                roll = md5_offset(f"mach_use|{m.machine_id}|{self.day}")
                if roll < breakdown_prob(m.condition):
                    m.status = "broken"
                    m.repair_days_left = REPAIR_DAYS
                    self.breakdowns += 1
                    acc = self.owner_accounts.get(m.owner_id)
                    cost = SPECS[m.cls]["repair"]
                    if m.owner_kind == "enterprise" and acc is not None:
                        acc.cash -= cost
                        acc.repair_total += cost
                    elif m.owner_kind == "pool":
                        pool = self.pools.get(m.town)
                        if pool is not None:
                            pool.cash -= cost
                            pool.sale_total -= cost
                    self.events.append(
                        f"Day {self.day}: {m.machine_id} ({m.cls}) broke "
                        f"down in use in {m.town}; repair {REPAIR_DAYS} days "
                        f"at ${cost:,.2f}.")

    # -- totals / validation --------------------------------------------
    def totals(self) -> Dict[str, float]:
        t: Dict[str, float] = dict(self.base.totals())
        live = [m for m in self.machines.values() if m.status != "scrapped"]
        t["mach_manufactured"] = float(self.manufactured)
        t["mach_live"] = float(len(live))
        t["mach_operating"] = float(sum(1 for m in live if m.status == "operating"))
        t["mach_broken"] = float(sum(1 for m in live if m.status == "broken"))
        t["mach_in_transit"] = float(len(self.machines_in_transit()))
        t["mach_delivered"] = float(self.delivered)
        t["mach_scrapped"] = float(self.scrapped)
        t["mach_replacements_ordered"] = float(self.replacements_ordered)
        t["mach_resales"] = float(self.resales)
        t["mach_resale_total"] = float(self.resale_total)
        t["mach_scrap_total"] = float(self.scrap_total)
        t["mach_breakdowns"] = float(self.breakdowns)
        t["mach_repairs"] = float(self.repairs)
        t["mach_out_of_service_days"] = float(self.out_of_service_days)
        t["mach_manufacturers"] = float(len([m for m in self.manufacturers.values()
                                            if m.status == "operating"]))
        t["mach_manufacturers_total"] = float(len(self.manufacturers))
        t["mach_eligible_enterprises"] = float(len(self._eligible()))
        t["mach_owner_accounts"] = float(len(self.owner_accounts))
        t["mach_fuel_consumed"] = float(self.fuel_consumed)
        t["mach_haul_fund"] = float(self.haul_fund)
        t["mach_supplier_cash"] = float(self.supplier_cash)
        for cls in SPECS:
            t[f"mach_{cls}"] = float(sum(1 for m in live if m.cls == cls))
            t[f"mach_{cls}_in_transit"] = float(sum(
                1 for m in self.machines_in_transit() if m.cls == cls))
            t[f"mach_{cls}_delivered"] = float(sum(
                1 for m in live if m.cls == cls and m.delivered_day is not None))
        for town in self.places():
            t[f"mach_present_{town}"] = float(len(self.present_machines(town)))
        return t

    def validate(self):
        passed, checks, gaps = self.base.validate()
        checks = list(checks)
        gaps = list(gaps)
        live = [m for m in self.machines.values() if m.status != "scrapped"]
        if self.manufactured - self.scrapped != len(live):
            gaps.append("machine identity: manufactured - scrapped != live")
        else:
            checks.append(f"machines: manufactured {self.manufactured} - "
                          f"scrapped {self.scrapped} = live {len(live)}")
        # Every live machine's owner is an enterprise, a pool, or
        # (in transit) its buyer enterprise.
        for m in live:
            if m.owner_kind not in ("enterprise", "pool"):
                gaps.append(f"machine {m.machine_id} has unknown owner kind")
                break
        else:
            checks.append("machine owners are enterprises or town pools")
        # No in-transit machine is counted as present.
        for town in self.places():
            present = self.present_machines(town)
            if any(m.location == "in_transit" for m in present):
                gaps.append(f"in-transit machine counted present in {town}")
                break
        else:
            checks.append("in-transit machines excluded from present machines")
        # Cash ledgers.
        for mfr in self.manufacturers.values():
            expect = (mfr.seed + mfr.sales_total - mfr.material_total
                      - mfr.wages_total)
            if abs(mfr.cash - expect) > 0.01:
                gaps.append(f"machinery manufacturer {mfr.manufacturer_id} cash gap")
        for acc in self.owner_accounts.values():
            expect = (acc.seed + acc.sale_total + acc.scrap_total
                      - acc.purchase_total - acc.maint_total
                      - acc.repair_total - acc.delivery_total)
            if abs(acc.cash - expect) > 0.01:
                gaps.append(f"machine owner account {acc.owner_id} cash gap")
        for pool in self.pools.values():
            # Pool cash = sale_total (which nets maintenance
            # charged as a negative sale_total in _wages, and
            # pool purchases are recorded as +sale_total on
            # sale to an enterprise; see _wages_and_maintenance).
            if abs(pool.cash - pool.sale_total) > 0.01:
                gaps.append(f"machinery pool {pool.pool_id} cash gap")
        if abs(self.supplier_cash - (SUPPLIER_SEED + self.supplier_sales)) > 0.01:
            gaps.append("machinery supplier identity gap")
        if abs(self.haul_fund - (HAUL_FUND_SEED + self.haul_fees_in
                                 - self.haul_fuel_out - self.haul_maint_out)) > 0.01:
            gaps.append("haul fund identity gap")
        if not gaps:
            checks.append("machinery cash ledgers reconcile: manufacturers, "
                          "owner accounts, pools, supplier, haul fund")
        for m in live:
            if not (0.0 <= m.condition <= 1.0):
                gaps.append(f"machine {m.machine_id} condition out of bounds")
                break
        else:
            checks.append("machine conditions in [0, 1]")
        passed = passed and not gaps
        return passed, checks, gaps

    def run(self, days: int) -> "MachineryWorld":
        for _ in range(days):
            self.step()
        return self

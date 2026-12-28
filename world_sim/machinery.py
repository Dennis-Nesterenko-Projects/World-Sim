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
machines are NOT deleted: they move to the town's depot
(owner_kind "depot", a CFacility kind "depot" owned by
the town government) and may be bought by an eligible
enterprise in that town at the resale price, the receipt
going to the town treasury; they remain counted, and
validate() counts them.  A depot machine unsold 30 days
after listing is scrapped via _scrap, its scrap value
credited to the town treasury.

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
All cash here -- manufacturers, owner accounts, the
supplier, the haul fund -- is THIS layer's ledger, seeded
as documented primitives (like the vehicle layer's seeds
and the central bank's reserves seed).  Depot cash is NOT
a layer ledger: a depot machine's maintenance and repair
are charged to the town government's treasury through the
F2 debit ledger (treasury_to_depot), a depot resale is
paid by the buyer enterprise into the town treasury, and
a depot scrap value is credited to the town treasury
(depot_to_treasury).  No depot cash is invented, pooled,
or held off-ledger.  Depot money is never added to a
backbone total, and no backbone ledger is mutated:
backbone operations keep their own cash (generator /
distributor cash is untouched), backbone families keep
their own books, and backbone construction materials are
never drawn.  Layer machine counts must never be summed
with vehicle counts (a machine is not a vehicle, and the
two fleets are separate).

Determinism: all rolls use hashlib.md5, never Python
hash().  No id()-keyed caches: every lookup is by
string id or town name, so a pickled world unpickles
with the same lookups.  This world must still pickle
as-is for checkpoint/resume (see world_sim/checkpoint.py):
it is a plain object graph of dataclasses, dicts,
lists, and sets, with no file handles, locks, or
lambdas stored in it.

DEPOT LANE (pool-programme item #5, replacing the town pool)
--------------------------------------------------------
The town machinery pool is REPLACED, not deleted-and-
forgotten: an orphaned machine goes to a depot, a
CFacility kind "depot" owned by the town government,
capacity 100 machines, formed on the first orphan in a
town (born operating/empty, formation free).  Machines
are counted rows on the depot (machine_stock per class,
machine_ids), never a stock float: stock["machinery"]
must never exist on any depot.  A standing-authorization
motion ("depot_upkeep") is auto-queued at formation and
decided at session day +3 by live economics (total
resale value vs expected 30-day upkeep); charges are
provisionally lawful from formation while pending.  A
refusal scraps the depot's machines and closes the depot.
Depot maintenance/repair is charged to the town treasury
(F2 DebitRow, edge treasury_to_depot); a depot resale is
paid by the buyer enterprise into the treasury; a depot
scrap value is credited to the treasury (edge
depot_to_treasury).  A depot listing expires 30 days
after listing (sound machines only); expiry scraps the
machine.  validate() closes the depot identities to
1e-6.  Orphans: zero in 360 days on both seeds at the
build parent (probe4) and zero in 720 days on seed A
(probe5) -- the depot path is exercised in-run only when
an eligible enterprise leaves backbone operations, which
does not happen in those runs; it is proved in unit tests
and tamper probes by constructed orphans.
"""

from __future__ import annotations
from world_sim.households import shadow_wage
from world_sim.neutral_gen import (
    CAPITAL_TOWN,
    TOWN_IRON,
)

import hashlib
import math
from collections import Counter
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from world_sim.population_traits import PopulationTraitsWorld
from world_sim.services import TOWNS
from world_sim.transport import ROUTE_DISTANCE, route_key

from world_sim.cash_debit import CashDebitReader, TreasuryDebitor
from world_sim.construction import CFacility
from world_sim.household_cash import HouseholdCashLedger
from world_sim.voting import (
    MOTION_LEAD_DAYS,
    CouncilSession,
    CouncilVoteRecord,
    MotionQueueEntry,
    council_seats,
)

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
# Depot lane (pool-programme item #5, dispatch panel register
# 5622-5630): an unsold depot listing expires 30 days after
# listing; a depot facility holds at most 100 machines.
UNSOLD_WINDOW_DAYS = 30.0
DEPOT_CAPACITY_MACHINES = 100


def md5_offset(key: str) -> float:
    return (int(hashlib.md5(key.encode()).hexdigest(), 16) % 10000) / 10000.0


def clamp(x: float, lo: float, hi: float) -> float:
    return min(hi, max(lo, x))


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
    owner_kind: str  # "enterprise" | "depot"
    owner_id: str  # backbone operation entity_id, or depot facility entity_id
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
    # Depot lane: the day the machine was first listed for resale
    # (first offer, or arrival day for an in-transit divert).
    # None while unlisted. The 30-day unsold window runs from
    # this day; a machine that sells on first offer has its
    # listing closed as sold the same day.
    listed_day: Optional[int] = None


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
class DepotDecision:
    """F1: the standing-authorization decision for one depot.

    Filed as a "depot_upkeep" motion (voting.py MOTION_TYPES) at
    depot formation; decided at session_day (filed_day + 3) by a
    live economic rule: total resale value of the depot's machines
    vs their expected 30-day upkeep. Charges are provisionally
    lawful from formation while the motion is pending. A refusal
    scraps the depot's machines (reason "refused") and closes the
    depot. One decision per depot; the vote is a unanimous body
    vote (v1 has no member-level voting), recorded as a
    CouncilVoteRecord with quorum from council_seats("town", pop).
    """
    decision_id: str
    council_id: str
    motion_id: str
    motion_type: str  # "depot_upkeep"
    town: str
    facility_id: str
    capacity_machines: int = DEPOT_CAPACITY_MACHINES
    machine_ids: List[str] = field(default_factory=list)
    filed_day: int = 0
    session_day: int = 0
    status: str = "pending"  # pending | decided
    deferral_count: int = 0
    last_deferral_day: int = -1
    vote_record_id: Optional[str] = None
    quorum_met: Optional[bool] = None
    decision: Optional[str] = None  # "accept" | "refuse"
    decision_day: Optional[int] = None


@dataclass
class DepotListing:
    """F3: one depot machine listed for resale.

    The listing is created when the machine is first offered
    (a sale on first offer closes it as sold the same day, so
    every resale row matches a sold listing); for an in-transit
    divert it is created at arrival. The listing clock starts
    at listing_day and expires at window_expiry_day =
    listing_day + 30; expiry scraps the machine via _scrap
    (reason "window") unless it already sold or was scrapped
    for age/wear first.
    """
    listing_id: str
    machine_id: str
    cls: str
    town: str
    facility_id: str
    listing_day: int
    price: float
    seller: str  # f"depot:{facility_id}"
    buyer_id: Optional[str] = None
    status: str = "listed"  # listed | sold | scrapped
    window_expiry_day: int = 0
    sale_day: Optional[int] = None
    sale_price: Optional[float] = None
    # Age/condition at sale: validate() recomputes the resale
    # price from these (tamper (e): a resale row whose amount
    # differs from resale_price(cls, age, condition) is caught).
    age_at_sale: Optional[float] = None
    condition_at_sale: Optional[float] = None


@dataclass
class ScrapRow:
    """F4: one scrapped machine, named (the old _scrap wrote
    counters + an event string only). The scrap value is credited
    to the machine's owner: the owner account for an enterprise
    machine, the town treasury for a depot machine (credit_to
    f"treasury:{gov_id}", a depot_scrap_credit row on the F2
    DebitRow shape). reason: age | wear | window | refused.
    "window" is a sound machine scrapped at the 30-day listing
    expiry; "refused" is a machine scrapped when its depot's
    standing-authorization motion was refused."""
    machine_id: str
    cls: str
    town: str
    reason: str  # age | wear | window | refused
    age_days: float
    condition: float
    value: float
    owner_kind: str  # "enterprise" | "depot"
    owner_id: str
    credit_to: Optional[str]  # f"treasury:{gov_id}" for depot, None for enterprise
    day: int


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
        # Depot lane (pool-programme item #5): depot facilities
        # live in self.cw.facilities (ConstructionWorld), never
        # here -- the facility record is the depot authority.
        # This world holds only the depot decision/listing/scrap
        # records and its own debit ledger + reader.
        self.depot_decisions: Dict[str, DepotDecision] = {}
        self.depot_listings: Dict[str, DepotListing] = {}
        self.scrap_rows: List[ScrapRow] = []
        # Cumulative depot cash flow per town, by kind
        # (depot_repair / depot_maint / depot_resale /
        # depot_scrap_credit): the CashDebitReader diffs these
        # per day against the summed depot rows.
        self.depot_flow_cum: Dict[str, Dict[str, float]] = {}
        self.depot_unassigned: float = 0.0
        self.depot_unassigned_rows: List[Dict] = []
        self.depot_ledger = HouseholdCashLedger()
        self._governments = None
        self._debitor = None
        self.depot_reader = None
        try:
            self._governments = self.base._find("GovernmentsWorld")
        except Exception:
            self._governments = None
        if self._governments is not None:
            self._debitor = TreasuryDebitor(
                self._governments, self.depot_ledger)
            # The depot ledger holds depot rows only: pass
            # market=None, safety_net=None so the reader never
            # reads the live safety-net fund pay-ins (which have
            # no depot row and would flag as unbacked).
            self.depot_reader = CashDebitReader(
                self.depot_ledger, market=None, safety_net=None,
                governments=self._governments, machinery=self)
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

    # -- depot lane (pool-programme item #5) -------------------------
    def _town_population(self, town: str) -> float:
        """Live town population for council sizing, via the
        expansion layer: same-day remaining_population
        (pinned-reader lane; the pinned base only under
        cw._pinned_off). 0.0 when the expansion world is not
        reachable (a __new__ test world)."""
        try:
            exp = self.base._find("ExpansionWorld")
            if exp is not None:
                if getattr(getattr(self, "cw", None),
                           "_pinned_off", False):
                    return float(exp._town_population(town))
                return float(exp.remaining_population(town))
        except Exception:
            pass
        return 0.0

    def _town_gov(self, town: str):
        """The town government containing this town, or None."""
        gov_world = getattr(self, "_governments", None)
        if gov_world is None:
            return None
        matches = [g for g in gov_world.governments.values()
                   if g.level == "town" and town in g.towns]
        return matches[0] if len(matches) == 1 else None

    def _voting_records(self):
        """The VotingRecords owned by GovernmentsWorld (the
        motions / sessions / votes live on the world, not on the
        individual Government). None when no governments world
        is reachable."""
        gov_world = getattr(self, "_governments", None)
        if gov_world is None:
            return None
        return getattr(gov_world, "voting", None)

    def _depot_facilities(self, town: str) -> List[CFacility]:
        """Operating depot facilities in this town (the
        STORAGE_REQUIREMENTS machinery row admits depots only)."""
        cw = getattr(self, "cw", None)
        if cw is None:
            return []
        try:
            facs = cw.facilities_in_town(town, "machinery")
        except Exception:
            facs = []
        return [f for f in facs
                if getattr(f, "kind", None) == "depot"
                and getattr(f, "status", None) == "operating"]

    def _depot_facilities_all(self) -> List[CFacility]:
        """Every depot facility in the construction world, any
        status (operating + closed). Empty when no construction
        world is reachable."""
        cw = getattr(self, "cw", None)
        if cw is None:
            return []
        try:
            facs = cw.facilities.values()
        except Exception:
            return []
        return [f for f in facs if getattr(f, "kind", None) == "depot"]

    def _depot_machine_count(self, facility) -> int:
        """Live depot-owned machines on this facility (counted
        rows, never f.stock)."""
        return sum(1 for m in self.machines.values()
                   if m.owner_kind == "depot"
                   and m.owner_id == facility.entity_id
                   and m.status != "scrapped")

    def _depot_for(self, town: str):
        """The operating depot in town with room for one more
        machine, chartering an additional depot (Q1d) when every
        operating depot is full or none exists. None only when
        no construction world is reachable."""
        for fac in self._depot_facilities(town):
            if self._depot_machine_count(fac) < DEPOT_CAPACITY_MACHINES:
                return fac
        return self._charter_depot(town)

    def _charter_depot(self, town: str):
        """Form a depot facility (Q1a): born operating/empty, no
        cash, formation free. The standing-authorization motion
        is auto-queued at formation (bar amendment 2)."""
        cw = getattr(self, "cw", None)
        if cw is None:
            return None
        gov = self._town_gov(town)
        facility_id = self._next_id("depot")
        facility = CFacility(
            entity_id=facility_id, town=town, kind="depot",
            owner_id=gov.entity_id if gov is not None else "",
            owner_kind="government",
            capacity={"machinery": float(DEPOT_CAPACITY_MACHINES)},
            stock={},
            provisions={"covered"},
            formed_day=self.day, status="operating")
        cw.facilities[facility_id] = facility
        self.events.append(
            f"Day {self.day}: depot {facility_id} formed in {town} "
            f"(capacity {DEPOT_CAPACITY_MACHINES} machines).")
        self._file_depot_motion(facility)
        return facility

    def _file_depot_motion(self, facility) -> None:
        """Auto-queue the standing-authorization motion at depot
        formation. The motion is filed into the GovernmentsWorld's
        voting records (the motions live on the world, not on the
        individual Government); the decision is taken at
        session_day by _decide_depot_motions. A depot in a town
        with no town government gets no motion (no council exists
        to file with); validate() flags a depot with no motion."""
        gov = self._town_gov(facility.town)
        if gov is None:
            self.events.append(
                f"Day {self.day}: depot {facility.entity_id} in "
                f"{facility.town} has no town government; no "
                f"standing-authorization motion filed.")
            return
        voting = self._voting_records()
        if voting is None:
            return
        motion_id = f"motion_depot_{facility.entity_id}"
        session_day = self.day + MOTION_LEAD_DAYS
        try:
            voting.add_motion(MotionQueueEntry(
                motion_id=motion_id, council_id=gov.entity_id,
                motion_type="depot_upkeep", filed_day=self.day,
                session_day=session_day))
            voting.add_session(CouncilSession(
                session_id=f"session_{motion_id}",
                council_id=gov.entity_id, session_day=session_day,
                motion_ids=[motion_id]))
        except ValueError:
            return
        decision = DepotDecision(
            decision_id=f"decision_{motion_id}",
            council_id=gov.entity_id, motion_id=motion_id,
            motion_type="depot_upkeep", town=facility.town,
            facility_id=facility.entity_id,
            capacity_machines=DEPOT_CAPACITY_MACHINES,
            filed_day=self.day, session_day=session_day)
        self.depot_decisions[facility.entity_id] = decision
        self.events.append(
            f"Day {self.day}: standing-authorization motion "
            f"{motion_id} filed for depot {facility.entity_id} "
            f"(session day {session_day}).")

    def _depot_book_add(self, facility, m: Machine) -> None:
        facility.machine_stock[m.cls] = (
            facility.machine_stock.get(m.cls, 0) + 1)
        if m.machine_id not in facility.machine_ids:
            facility.machine_ids.append(m.machine_id)

    def _depot_book_remove(self, facility, m: Machine) -> None:
        if m.cls in facility.machine_stock:
            facility.machine_stock[m.cls] = max(
                0, facility.machine_stock[m.cls] - 1)
            if facility.machine_stock[m.cls] == 0:
                del facility.machine_stock[m.cls]
        if m.machine_id in facility.machine_ids:
            facility.machine_ids.remove(m.machine_id)

    def _close_listing(self, machine_id: str, status: str,
                       sale_day=None, sale_price=None) -> None:
        listing = self.depot_listings.get(machine_id)
        if listing is not None and listing.status == "listed":
            listing.status = status
            listing.sale_day = sale_day
            listing.sale_price = sale_price

    def _charge_depot_treasury(self, town: str, facility_id: str,
                               kind: str, amount: float):
        """Charge a depot repair/maint amount to the town gov
        treasury (F2). Atomic: add_spending + DebitRow together
        via the TreasuryDebitor. A charge with no town government
        records an unassigned row (no debit invented) and returns
        None. The reader's live-value leg is fed from
        depot_flow_cum, incremented only when the row is written."""
        amount = float(amount)
        if amount == 0.0:
            return None
        debitor = getattr(self, "_debitor", None)
        gov_id = None
        if debitor is not None:
            gov_id = debitor.debit_depot(
                day=self.day, kind=kind, town=town, amount=amount,
                facility_id=facility_id)
        if gov_id is None:
            self.depot_unassigned += amount
            self.depot_unassigned_rows.append(
                {"day": int(self.day), "kind": kind, "town": town,
                 "facility_id": facility_id, "amount": amount})
            return None
        per_town = self.depot_flow_cum.setdefault(town, {})
        per_town[kind] = per_town.get(kind, 0.0) + amount
        return gov_id

    def _credit_depot_scrap(self, town: str, facility_id: str,
                            amount: float):
        """Credit a depot scrap value to the town gov treasury
        (F4). Atomic: add_revenue + depot_scrap_credit row. No
        town government -> the credit is recorded as unassigned
        (no recipient invented) and returns None."""
        amount = float(amount)
        if amount == 0.0:
            return None
        gov = self._town_gov(town)
        ledger = getattr(self, "depot_ledger", None)
        if gov is None or ledger is None:
            self.depot_unassigned += amount
            self.depot_unassigned_rows.append(
                {"day": int(self.day), "kind": "depot_scrap_credit",
                 "town": town, "facility_id": facility_id,
                 "amount": amount})
            return None
        before = float(gov.treasury)
        gov.add_revenue(amount)
        after = float(gov.treasury)
        ledger.record_depot_scrap_credit(
            day=self.day, town=town, amount=amount,
            gov_id=gov.entity_id, gov_name=gov.name,
            treasury_before=before, treasury_after=after,
            facility_id=facility_id)
        per_town = self.depot_flow_cum.setdefault(town, {})
        per_town["depot_scrap_credit"] = (
            per_town.get("depot_scrap_credit", 0.0) + amount)
        return gov.entity_id

    def _resale_to_treasury(self, town: str, facility_id: str,
                            buyer_acc, amount: float):
        """Sell a depot machine to a buyer enterprise (F3, bar
        amendment 3): buyer cash -= price, treasury += price,
        depot_resale row (payer enterprise:<buyer_id>, payee
        treasury:<gov_id>). Returns the gov id, or None when no
        town government exists (the buyer still pays -- the
        machine leaves the depot -- but the receipt is
        unassigned, never invented)."""
        amount = float(amount)
        gov = self._town_gov(town)
        ledger = getattr(self, "depot_ledger", None)
        buyer_before = float(buyer_acc.cash)
        buyer_acc.cash -= amount
        buyer_acc.purchase_total += amount
        buyer_after = float(buyer_acc.cash)
        if gov is None or ledger is None:
            self.depot_unassigned += amount
            self.depot_unassigned_rows.append(
                {"day": int(self.day), "kind": "depot_resale",
                 "town": town, "facility_id": facility_id,
                 "amount": amount})
            return None
        gov.add_revenue(amount)
        ledger.record_depot_resale(
            day=self.day, town=town, amount=amount,
            buyer_id=buyer_acc.owner_id, gov_id=gov.entity_id,
            gov_name=gov.name, buyer_before=buyer_before,
            buyer_after=buyer_after, facility_id=facility_id)
        per_town = self.depot_flow_cum.setdefault(town, {})
        per_town["depot_resale"] = (
            per_town.get("depot_resale", 0.0) + amount)
        return gov.entity_id

    def _decide_depot_motions(self) -> None:
        """Decide standing-authorization motions whose session_day
        is today (F1). The rule is live economics: total resale
        value of the depot's machines vs their expected 30-day
        upkeep (maint x 30 + repair x P(>=1 breakdown in 30d)).
        Accept iff resale >= upkeep. The vote is a unanimous body
        vote (v1 has no member-level voting); the CouncilVoteRecord
        carries quorum from council_seats("town", pop). A refusal
        scraps the depot's machines (reason "refused") and closes
        the depot."""
        for facility_id, decision in list(self.depot_decisions.items()):
            if decision.status != "pending":
                continue
            # Missed-session catch-up: a session day skipped
            # (facility not operating that day) must not leave
            # the motion pending forever while maint charges
            # accrue unlawful. Decide on the first operating
            # day at/after session_day; deferral counted.
            if getattr(self, "_depot_catchup_off", False):
                if decision.session_day != self.day:
                    continue
            elif decision.session_day > self.day:
                continue
            cw = getattr(self, "cw", None)
            facility = None
            if cw is not None:
                facility = cw.facilities.get(facility_id)
            if facility is None or facility.status != "operating":
                # Count once per day, only a real non-operating
                # facility, never in off mode (exact parent).
                if (facility is not None
                        and not getattr(self, "_depot_catchup_off",
                                        False)
                        and decision.last_deferral_day != self.day):
                    decision.deferral_count += 1
                    decision.last_deferral_day = self.day
                continue
            machines = [m for m in self.machines.values()
                        if m.owner_kind == "depot"
                        and m.owner_id == facility_id
                        and m.status != "scrapped"]
            resale = sum(resale_price(m.cls, m.age_days, m.condition)
                         for m in machines)
            upkeep = 0.0
            for m in machines:
                p = breakdown_prob(m.condition)
                upkeep += (SPECS[m.cls]["maint"] * 30.0
                           + SPECS[m.cls]["repair"]
                           * (1.0 - (1.0 - p) ** 30))
            accept = resale >= upkeep
            gov = self._town_gov(decision.town)
            seats = 0
            if gov is not None:
                seats = council_seats(
                    "town", self._town_population(decision.town))
            vote = None
            if gov is not None and seats > 0:
                voting = self._voting_records()
                if voting is not None:
                    vote = CouncilVoteRecord(
                        gov_id=gov.entity_id, council_id=gov.entity_id,
                        session_day=self.day,
                        motion_id=decision.motion_id,
                        motion_type="depot_upkeep",
                        yes=seats if accept else 0,
                        no=0 if accept else seats,
                        abstain=0, absent=0, filled_seats=seats,
                        outcome="pass" if accept else "fail")
                    vote_id = f"vote_{decision.motion_id}"
                    try:
                        voting.add_council_vote(vote_id, vote)
                    except ValueError:
                        vote = None
                    else:
                        decision.vote_record_id = vote_id
                        decision.quorum_met = vote.quorum_met
            decision.machine_ids = [m.machine_id for m in machines]
            decision.decision = "accept" if accept else "refuse"
            decision.decision_day = self.day
            decision.status = "decided"
            self.events.append(
                f"Day {self.day}: depot {facility_id} standing "
                f"authorization {'accepted' if accept else 'refused'} "
                f"(resale ${resale:,.2f} vs 30d upkeep "
                f"${upkeep:,.2f}, quorum {decision.quorum_met}).")
            if not accept:
                for m in list(machines):
                    self._scrap(m, reason="refused")
                facility.status = "closed"

    def _expire_listings(self) -> None:
        """Scrap sound depot machines whose 30-day listing window
        expired (F3/F4, Q1b). The window governs SOUND machines
        only: age >= 1000d / condition <= 0.10 scrap first via
        _repair_and_scrap, which runs earlier in the step."""
        for listing in list(self.depot_listings.values()):
            if listing.status != "listed":
                continue
            if self.day - listing.listing_day < UNSOLD_WINDOW_DAYS:
                continue
            m = self.machines.get(listing.machine_id)
            if m is None or m.status == "scrapped":
                continue
            if m.age_days >= SCRAP_AGE_DAYS or m.condition <= SCRAP_CONDITION:
                continue
            self._scrap(m, reason="window")


    # -- step ---------------------------------------------------------
    def step(self) -> None:
        self.base.step()
        self.day = self.base.day
        places = self.places()
        self._arrivals()
        self._decide_depot_motions()
        self._repair_and_scrap()
        self._orphans()
        self._form_manufacturers(places)
        self._wages_and_maintenance()
        self._manufacturing()
        self._orders()
        self._resale()
        self._roads()
        self._age_and_wear()
        self._expire_listings()
        # The depot debit reader: recomputes every depot row
        # against the live depot flow for this day. Its gaps feed
        # validate() below.
        reader = getattr(self, "depot_reader", None)
        ledger = getattr(self, "depot_ledger", None)
        if ledger is not None:
            ledger.day = self.day
        if reader is not None:
            reader.step(self.day)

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
                cost = SPECS[m.cls]["repair"]
                if m.owner_kind == "enterprise":
                    acc = self.owner_accounts.get(m.owner_id)
                    if acc is not None:
                        acc.cash -= cost
                        acc.repair_total += cost
                elif m.owner_kind == "depot":
                    # Depot arrival repair is charged to the
                    # DESTINATION town gov treasury (Q1e).
                    self._charge_depot_treasury(
                        dest, m.owner_id, "depot_repair", cost)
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
            if m.owner_kind == "depot" and m.listed_day is None:
                # In-transit divert: the listing clock starts at
                # ARRIVAL (delivered_day), not at the divert -- a
                # machine cannot sell in transit (Q1e, F3).
                m.listed_day = self.day
                price = resale_price(m.cls, m.age_days, m.condition)
                self.depot_listings[m.machine_id] = DepotListing(
                    listing_id=f"listing_{m.machine_id}",
                    machine_id=m.machine_id, cls=m.cls, town=dest,
                    facility_id=m.owner_id, listing_day=self.day,
                    price=price, seller=f"depot:{m.owner_id}",
                    window_expiry_day=int(
                        self.day + UNSOLD_WINDOW_DAYS))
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
        """Scrap a machine, never silently delete it (F4). The
        scrap value is credited to the owner: the owner account
        for an enterprise machine, the town treasury for a depot
        machine (a depot_scrap_credit row on the F2 DebitRow
        shape). A named ScrapRow is recorded for every scrap.
        Depot machines leave the depot book and their listing
        closes as scrapped."""
        value = scrap_value(m.cls)
        town = m.town
        credit_to = None
        if m.owner_kind == "enterprise":
            acc = self.owner_accounts.get(m.owner_id)
            if acc is not None:
                acc.cash += value
                acc.scrap_total += value
        elif m.owner_kind == "depot":
            facility_id = m.owner_id
            gov = self._town_gov(town)
            credit_to = f"treasury:{gov.entity_id}" if gov is not None else None
            self._credit_depot_scrap(town, facility_id, value)
            cw = getattr(self, "cw", None)
            if cw is not None:
                facility = cw.facilities.get(facility_id)
                if facility is not None:
                    self._depot_book_remove(facility, m)
            self._close_listing(m.machine_id, "scrapped")
        m.status = "scrapped"
        self.scrapped += 1
        self.scrap_total += value
        self.scrap_rows.append(ScrapRow(
            machine_id=m.machine_id, cls=m.cls, town=town,
            reason=reason, age_days=float(m.age_days),
            condition=float(m.condition), value=value,
            owner_kind=m.owner_kind, owner_id=m.owner_id,
            credit_to=credit_to, day=self.day))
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
        machines move to the town's depot (Q1a), counted, never
        deleted. In-transit machines STAY in transit to their
        destination (they still arrive, and delivered is then a
        clean arrival count); only their owner changes, to the
        DESTINATION town's depot (Q1e). Diverting them instantly
        to a town would have made present machines appear without
        a delivery, which is exactly the gap this layer closes.
        The listing clock starts at routing for a present orphan
        only when it is first offered (see _resale); for an
        in-transit divert it starts at arrival (see _arrivals)."""
        eligible = self._eligible()
        for m in list(self.machines.values()):
            if m.owner_kind != "enterprise" or m.status == "scrapped":
                continue
            if m.owner_id in eligible:
                continue
            town = m.dest if m.location == "in_transit" else m.town
            depot = self._depot_for(town)
            if depot is None:
                # No construction world reachable (a __new__ test
                # world without one): the machine stays
                # enterprise-owned and validate() flags the
                # orphan without a depot. Never invented here.
                self.events.append(
                    f"Day {self.day}: {m.machine_id} ({m.cls}) orphaned "
                    f"(owner left backbone operations); no depot "
                    f"reachable in {town}.")
                continue
            m.owner_kind = "depot"
            m.owner_id = depot.entity_id
            self._depot_book_add(depot, m)
            self.events.append(
                f"Day {self.day}: {m.machine_id} ({m.cls}) orphaned "
                f"(owner left backbone operations); moved to depot "
                f"{depot.entity_id} in {town}.")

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
            shadow_wage(self, mfr.town, "machinery", getattr(mfr, "entity_id", ""), wage, mfr.staff, "flat_wage")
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
            elif m.owner_kind == "depot":
                # Depot machines: maintenance is charged to the
                # town gov treasury from depot ownership (routing
                # / arrival) until sale or scrap (Q1b). The
                # listing clock governs sale/scrap, not the maint
                # start: an unlisted depot machine is still owned
                # by the depot, and its upkeep is still paid.
                self._charge_depot_treasury(
                    m.town, m.owner_id, "depot_maint", maint)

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
        # Depot machines: an eligible enterprise in the same town
        # may buy a depot machine at the resale price, with the
        # age/condition/cooldown gates the pool branch lacked.
        # The buyer pays the town treasury (F3, bar amendment 3);
        # the machine leaves the depot book and its listing closes
        # as sold. No buyer: the listing clock starts at the first
        # failed resale attempt (Q1b).
        for m in list(self.machines.values()):
            if m.status != "operating" or m.location == "in_transit":
                continue
            if m.owner_kind != "depot":
                continue
            if m.age_days <= RESALE_MIN_AGE \
                    or m.condition >= RESALE_MAX_CONDITION \
                    or (self.day - m.last_resale_day) < 30:
                continue
            price = resale_price(m.cls, m.age_days, m.condition)
            # The listing is created when the machine is first
            # offered (a sale on first offer still closes a
            # listing as sold, so every resale row matches one);
            # the clock starts at the first offer, or at arrival
            # for an in-transit divert (see _arrivals).
            if m.listed_day is None:
                m.listed_day = self.day
            if m.machine_id not in self.depot_listings:
                self.depot_listings[m.machine_id] = DepotListing(
                    listing_id=f"listing_{m.machine_id}",
                    machine_id=m.machine_id, cls=m.cls,
                    town=m.town, facility_id=m.owner_id,
                    listing_day=self.day, price=price,
                    seller=f"depot:{m.owner_id}",
                    window_expiry_day=int(
                        self.day + UNSOLD_WINDOW_DAYS))
            buyer = None
            for oid, (op, _cls) in eligible.items():
                if op.town != m.town:
                    continue
                acc = self.owner_accounts.get(oid)
                if acc is not None and acc.cash >= price:
                    buyer = (oid, acc)
                    break
            if buyer is None:
                continue
            facility_id = m.owner_id
            self._resale_to_treasury(m.town, facility_id, buyer[1], price)
            cw = getattr(self, "cw", None)
            if cw is not None:
                facility = cw.facilities.get(facility_id)
                if facility is not None:
                    self._depot_book_remove(facility, m)
            listing = self.depot_listings.get(m.machine_id)
            if listing is not None and listing.status == "listed":
                listing.status = "sold"
                listing.buyer_id = buyer[0]
                listing.sale_day = self.day
                listing.sale_price = price
                listing.age_at_sale = float(m.age_days)
                listing.condition_at_sale = float(m.condition)
            m.owner_kind = "enterprise"
            m.owner_id = buyer[0]
            m.last_resale_day = self.day
            m.listed_day = None
            self.resales += 1
            self.resale_total += price
            self.events.append(
                f"Day {self.day}: depot machine {m.machine_id} "
                f"({m.cls}) sold in {m.town} at ${price:,.2f} "
                f"(age {m.age_days:.0f}d, condition {m.condition:.2f}).")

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
                    cost = SPECS[m.cls]["repair"]
                    if m.owner_kind == "enterprise":
                        acc = self.owner_accounts.get(m.owner_id)
                        if acc is not None:
                            acc.cash -= cost
                            acc.repair_total += cost
                    elif m.owner_kind == "depot":
                        # Depot breakdown repair is charged to the
                        # town gov treasury (Q1b).
                        self._charge_depot_treasury(
                            m.town, m.owner_id, "depot_repair", cost)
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
        # Depot lane (pool-programme item #5).
        depot_machines = [m for m in live if m.owner_kind == "depot"]
        t["mach_depots"] = float(len(self._depot_facilities_all()))
        t["mach_depot_machines"] = float(len(depot_machines))
        t["mach_depot_listings"] = float(sum(
            1 for li in self.depot_listings.values()
            if li.status == "listed"))
        t["mach_depot_decisions"] = float(len(self.depot_decisions))
        t["mach_depot_decisions_accepted"] = float(sum(
            1 for d in self.depot_decisions.values()
            if d.decision == "accept"))
        t["mach_depot_decisions_refused"] = float(sum(
            1 for d in self.depot_decisions.values()
            if d.decision == "refuse"))
        t["mach_depot_repair_paid"] = float(sum(
            kinds.get("depot_repair", 0.0)
            for kinds in self.depot_flow_cum.values()))
        t["mach_depot_maint_paid"] = float(sum(
            kinds.get("depot_maint", 0.0)
            for kinds in self.depot_flow_cum.values()))
        t["mach_depot_resale_received"] = float(sum(
            kinds.get("depot_resale", 0.0)
            for kinds in self.depot_flow_cum.values()))
        t["mach_depot_scrap_credited"] = float(sum(
            kinds.get("depot_scrap_credit", 0.0)
            for kinds in self.depot_flow_cum.values()))
        t["mach_depot_unassigned"] = float(self.depot_unassigned)
        t["mach_scrap_rows"] = float(len(self.scrap_rows))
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
        # Every live machine's owner is an enterprise or a depot.
        for m in live:
            if m.owner_kind not in ("enterprise", "depot"):
                gaps.append(f"machine {m.machine_id} has unknown owner kind")
                break
        else:
            checks.append("machine owners are enterprises or depots")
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
        if abs(self.supplier_cash - (SUPPLIER_SEED + self.supplier_sales)) > 0.01:
            gaps.append("machinery supplier identity gap")
        if abs(self.haul_fund - (HAUL_FUND_SEED + self.haul_fees_in
                                 - self.haul_fuel_out - self.haul_maint_out)) > 0.01:
            gaps.append("haul fund identity gap")
        # Depot identities (pool-programme item #5, bar tolerance
        # 1e-6 -- the depot edge uses cash_debit.TOLERANCE, NOT
        # Government.reconciles() tol 0.01).
        depot_rows = []
        ledger = getattr(self, "depot_ledger", None)
        if ledger is not None:
            depot_rows = list(getattr(ledger, "debit_rows", []) or [])
        for row in depot_rows:
            if abs(float(row.get("identity_gap", 0.0))) > 1e-6:
                gaps.append(
                    f"depot row day {row.get('day')} "
                    f"{row.get('edge')} {row.get('town')} "
                    f"{row.get('kind')}: identity gap "
                    f"{float(row.get('identity_gap', 0.0)):.3e}")
                break
        # Depot count identity: per-facility live count == book
        # (machine_ids) == machine_stock sum; count <= capacity;
        # stock["machinery"] must never exist (tamper (b)).
        for fac in self._depot_facilities_all():
            live_count = self._depot_machine_count(fac)
            book = list(getattr(fac, "machine_ids", []) or [])
            stock_sum = sum(
                int(v) for v in
                (getattr(fac, "machine_stock", {}) or {}).values())
            if "machinery" in (getattr(fac, "stock", {}) or {}):
                gaps.append(
                    f"depot {fac.entity_id}: stock['machinery'] exists")
            if live_count != len(book) or live_count != stock_sum:
                gaps.append(
                    f"depot {fac.entity_id}: live {live_count} != "
                    f"book {len(book)} != stock sum {stock_sum}")
            if live_count > int(
                    (getattr(fac, "capacity", {}) or {}).get(
                        "machinery", DEPOT_CAPACITY_MACHINES)):
                gaps.append(
                    f"depot {fac.entity_id}: live {live_count} over "
                    f"capacity")
            for cls in (getattr(fac, "machine_stock", {}) or {}):
                if cls not in SPECS:
                    gaps.append(
                        f"depot {fac.entity_id}: unknown class {cls!r} "
                        f"in machine_stock")
            for mid in book:
                m = self.machines.get(mid)
                if m is None or m.status == "scrapped" \
                        or m.owner_kind != "depot" \
                        or m.owner_id != fac.entity_id:
                    gaps.append(
                        f"depot {fac.entity_id}: book id {mid} is not "
                        f"a live depot machine on this facility")
                    break
        # Orphan completeness: no live enterprise-owned machine
        # has a dead owner (every orphan is depot-owned); and
        # every live depot-owned machine is on exactly one depot
        # facility's book (tamper (c): free holding -- a machine
        # in a depot with no record).
        eligible = self._eligible()
        for m in live:
            if m.owner_kind == "enterprise" and m.owner_id not in eligible:
                gaps.append(
                    f"machine {m.machine_id} is enterprise-owned by "
                    f"a dead owner (orphan without a depot)")
                break
        for m in live:
            if m.owner_kind != "depot":
                continue
            cw = getattr(self, "cw", None)
            fac = None
            if cw is not None:
                fac = cw.facilities.get(m.owner_id)
            if fac is None or getattr(fac, "kind", None) != "depot":
                gaps.append(
                    f"machine {m.machine_id} is depot-owned by "
                    f"{m.owner_id}, which is no depot facility")
                break
            if m.machine_id not in (getattr(fac, "machine_ids", []) or []):
                gaps.append(
                    f"machine {m.machine_id} is depot-owned by "
                    f"{fac.entity_id} but is not on its book")
                break
        # Motion/decision completeness (F1, tamper (a)): every
        # depot has a decision (motion filed at formation); a
        # decided depot has a vote record with quorum; charges
        # are lawful only while the motion is pending within its
        # window or after an acceptance.
        for fac in self._depot_facilities_all():
            decision = self.depot_decisions.get(fac.entity_id)
            if decision is None:
                gaps.append(
                    f"depot {fac.entity_id} has no standing-"
                    f"authorization decision")
                continue
            if decision.status == "decided":
                if decision.vote_record_id is None \
                        or decision.quorum_met is not True:
                    gaps.append(
                        f"depot {fac.entity_id}: decision without "
                        f"a quorum vote record")
        for row in depot_rows:
            if str(row.get("kind")) not in ("depot_repair", "depot_maint"):
                continue
            payee = str(row.get("payee", ""))
            if not payee.startswith("depot:"):
                continue
            facility_id = payee.split("depot:", 1)[1]
            decision = self.depot_decisions.get(facility_id)
            day = int(row.get("day", -1))
            lawful = False
            if decision is not None:
                # Provisionally lawful while pending (incl.
                # deferred past session_day); accept lawful;
                # refuse lawful only before decision_day.
                if decision.status == "pending":
                    lawful = True
                elif decision.status == "decided" \
                        and decision.decision == "accept":
                    lawful = True
                elif decision.status == "decided" \
                        and decision.decision == "refuse" \
                        and decision.decision_day is not None \
                        and day < decision.decision_day:
                    lawful = True
            if not lawful:
                gaps.append(
                    f"depot charge day {day} {row.get('kind')} for "
                    f"{facility_id} without a lawful decision")
                break
        # Depot treasury identity: summed rows == live flow, per
        # town and kind (repair/maint paid, resale received,
        # scrap credited).
        for town, kinds in self.depot_flow_cum.items():
            for kind, want in kinds.items():
                got = sum(float(r.get("amount", 0.0)) for r in depot_rows
                          if str(r.get("town")) == town
                          and str(r.get("kind")) == kind)
                if abs(got - want) > 1e-6:
                    gaps.append(
                        f"depot flow {town} {kind}: rows sum "
                        f"{got:.2f} != live {want:.2f}")
        # Resale rows (tamper (e)): every sold listing has a
        # matching depot_resale row (day, town, buyer, price) and
        # every row matches a sold listing; the sale price equals
        # resale_price(cls, age, condition) at sale.
        sold = Counter()
        for li in self.depot_listings.values():
            if li.status != "sold":
                continue
            sold[(int(li.sale_day), str(li.town), str(li.buyer_id),
                  float(li.sale_price))] += 1
            if li.age_at_sale is None or li.condition_at_sale is None:
                gaps.append(
                    f"depot listing {li.listing_id}: sold without "
                    f"age/condition at sale")
                continue
            want = resale_price(li.cls, li.age_at_sale,
                                li.condition_at_sale)
            if abs(float(li.sale_price) - want) > 1e-6:
                gaps.append(
                    f"depot listing {li.listing_id}: sale price "
                    f"{li.sale_price:.2f} != resale_price "
                    f"{want:.2f}")
        rowed = Counter()
        for row in depot_rows:
            if str(row.get("kind")) != "depot_resale":
                continue
            payer = str(row.get("payer", ""))
            buyer = payer.split("enterprise:", 1)[1] \
                if payer.startswith("enterprise:") else payer
            rowed[(int(row.get("day", -1)), str(row.get("town")),
                   buyer, float(row.get("amount", 0.0)))] += 1
        # Step 4 TRADE (6288): a machine resold then
        # relisted overwrites its sold listing (keyed by
        # machine_id); rows accumulate per sale event.
        # Identity: every sold listing has a matching row
        # (sold componentwise <= rowed); excess rows are
        # prior sales of relisted machines, named.
        if any(sold[k] > rowed.get(k, 0) for k in sold):
            gaps.append(
                f"depot resale rows != sold listings "
                f"({sum(rowed.values())} rows, {sum(sold.values())} "
                f"listings)")
        # Scrap rows (F4, tamper (f)): every scrap has a named
        # row with the right value; a sound listed machine is
        # scrapped only after its 30-day window (refusal excepted).
        if len(self.scrap_rows) != self.scrapped:
            gaps.append(
                f"scrap rows {len(self.scrap_rows)} != scrapped "
                f"{self.scrapped}")
        for sr in self.scrap_rows:
            m = self.machines.get(sr.machine_id)
            if m is None or m.status != "scrapped":
                gaps.append(
                    f"scrap row {sr.machine_id} is not a scrapped "
                    f"machine")
                break
            if abs(sr.value - scrap_value(sr.cls)) > 1e-6:
                gaps.append(
                    f"scrap row {sr.machine_id}: value "
                    f"{sr.value:.2f} != scrap_value "
                    f"{scrap_value(sr.cls):.2f}")
                break
            if sr.reason == "age" and sr.age_days < SCRAP_AGE_DAYS:
                gaps.append(
                    f"scrap row {sr.machine_id}: reason age with "
                    f"age {sr.age_days:.0f}d < {SCRAP_AGE_DAYS:.0f}d")
                break
            if sr.reason == "wear" and sr.condition > SCRAP_CONDITION:
                gaps.append(
                    f"scrap row {sr.machine_id}: reason wear with "
                    f"condition {sr.condition:.2f} > "
                    f"{SCRAP_CONDITION:.2f}")
                break
            listing = self.depot_listings.get(sr.machine_id)
            if listing is not None and sr.reason != "refused" \
                    and sr.age_days < SCRAP_AGE_DAYS \
                    and sr.condition > SCRAP_CONDITION \
                    and sr.day - listing.listing_day < UNSOLD_WINDOW_DAYS:
                gaps.append(
                    f"scrap row {sr.machine_id}: sound listed "
                    f"machine scrapped before its 30-day window")
                break
        # Unassigned depot cash: a depot charge/credit/resale with
        # no town government is a gap (it never fires in-run:
        # depots form only in towns with governments).
        if abs(self.depot_unassigned) > 1e-6:
            gaps.append(
                f"depot unassigned cash {self.depot_unassigned:.2f}")
        # The depot debit reader's identities.
        reader = getattr(self, "depot_reader", None)
        if reader is not None:
            rok, _rchecks, rgaps = reader.validate()
            if not rok:
                gaps.append("depot debit reader identities fail")
                gaps.extend(rgaps)
            else:
                checks.append("depot debit reader identities hold")
        if not gaps:
            checks.append("machinery cash ledgers reconcile: manufacturers, "
                          "owner accounts, supplier, haul fund, depots")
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

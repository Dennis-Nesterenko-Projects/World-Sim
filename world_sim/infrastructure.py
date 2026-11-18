"""Rail, air, ports, intra-town transit, and postal service for World-Sim,
on top of the environment backbone.

WRAP, PLUS A DOCUMENTED ACCOUNTING BOUNDARY
---------------------------------------------
This layer WRAPS ``world_sim/environment.py`` (and, through it, the
safety-net / education / health / emergency / wiring / vehicle /
security-forces / god-mode / central-bank / demographics / reporting /
corruption / expansion / media / transport / property / insurance /
housing / families / companies / courts / unified backbone).  It
follows the school / hospital / station pattern: real institutions
with their own staff, capacity, and ledgers — but it does NOT rewrite
backbone ledgers.

WHAT WAS MISSING, AND WHAT THIS ADDS
---------------------------------------
Before this layer, the first entry had inter-town road transport only
(transport companies with fleet-sum fleets, plus the separate
individual-vehicle layer).  There was no rail, no air route, no
port, no way to move within a town except by walking, and no
postal service: letters and parcels had no system at all, and
telecom/media carried all information instantly (or with a
1-day delay).  A town's only link to another town was a road
company, and a resident's only link within their town was
nothing at all.

This layer adds, per town and per town pair (backbone towns
plus operating expansion settlements, created lazily as they
appear):

* RAIL — one line per unordered town pair, with stations at
  both ends (a station is part of the line, not a separate
  facility).  Capacity per day: 60 passengers, 150 goods
  (documented spec rows, not a preset route list claimed
  as real routes).  Demand per pair per day: passengers
  (pop_a + pop_b) * 0.003 * (100 / distance_km), goods
  (pop_a + pop_b) * 0.008.  Fare $5/passenger, $2/good.
* AIR — one route per unordered town pair, with an airport
  in each town (one airport per town, shared by all its
  routes).  Capacity per route per day: 30 passengers,
  30 goods.  Demand per pair per day: passengers
  (pop_a + pop_b) * 0.001 * (100 / distance_km), goods
  (pop_a + pop_b) * 0.002.  Fare $20/passenger, $5/good.
* PORTS — one port per town (a harbour facility; a port
  in an inland town is a river/lake harbour in this
  abstract layer, documented as such — the layer does not
  claim a coastline for every town).  Capacity 80 goods
  per day.  Demand per town per day: population * 0.01
  goods.  Fee $3/good.
* INTRA-TOWN TRANSIT — one transit system per town
  (bus routes within the town, stops and frequency
  abstracted into vehicles x trips x seats, not a preset
  route list).  Capacity per day: 3 vehicles x 4 trips
  x 30 seats = 360 rides, scaled by effectiveness.
  Demand per town per day: population * 0.03 rides.
  Fare $1/ride.  Riders who cannot board do not queue:
  they are unmet that day (they walk), and unmet demand
  lowers the town's labour-access index (see below).
* POSTAL — one post office per town.  Mail per town per
  day: population * 0.015 items.  Capacity per day:
  staff_target (6) x 25 items, scaled by effectiveness.
  Fee $0.50/item.  Mail is delivered oldest-first;
  mail older than 7 days is returned undeliverable
  (counted separately, never claimed as delivered).

FORMATION (never scripted for a specific entity)
-------------------------------------------------
A facility starts in proto when its town (or both towns
of a pair) first appears in places() and its demand
index exceeds its threshold (rail/air: pair population
>= 1,000; port/transit/postal: town population >= 500
— every town in the run clears these, so formation is
a threshold outcome, not a scripted date).  Proto
lasts: rail 3 days, airport 5 days, port 4 days,
transit 2 days, postal 2 days, air route 4 days; then
the facility operates.  Original towns therefore
operate from around day 3-6; a settlement's facilities
start when
the settlement itself becomes operating (days 20/38
in the backbone) and operate after their proto days.

STAFF, EFFECTIVENESS, WEATHER
-------------------------------
Staff targets: rail 12 per line, airport 10 per town,
port 8 per town, transit 6 per town, postal 6 per
town.  Recruitment is capped by both the target and
the town ledger's free_lab / free_skilled (TC6 debit at
intake, released on closure).
Training: rail 5 days, airport 7, port 3, transit 3,
postal 2.  Effectiveness = (trained / target) *
quality, quality = 0.75 + 0.20 * md5_offset(facility).
Capacity is scaled by effectiveness, so a staff
shortage actually limits passengers, freight, rides,
and mail.  Heavy rain (>= 4.0, the environment layer's
storm threshold, read-only) scales capacity by 0.85
that day in that town (0.85 for a pair if either end
is stormy).

BINDING EFFECTS — WHAT ACTUALLY CHANGES
------------------------------------------
1. Capacity binds: rail, air, and port demand exceeds
   capacity in the larger towns, so passengers and
   goods queue (reported as generated / delivered /
   queued, never as delivered when they were not).
2. Intra-town transit binds: unmet riders lower the
   labour-access index = 1 - 0.30 * (unmet / demand)
   that day, averaged over the run per town and
   reported as a layer outcome (NOT written into
   backbone labour ledgers).
3. Postal delay binds: average delivery time =
   delivered-weighted days in queue, reported per
   town; it is a layer communication outcome, NOT
   written into the telecom delay (which stays 0-1
   days in its own layer).

ACCOUNTING BOUNDARY (read this before claiming more)
------------------------------------------------------
Facility cash, staff, queues, and outcomes are THIS
layer's ledgers, seeded as documented primitives
($5,000 per facility).  They are never added to
backbone totals, and backbone ledgers are never
mutated: backbone operations, transport companies,
vehicle fleets, and telecom delays are READ (for
demand proxies and weather), never written.  Facility
vehicles/vessels/aircraft are documented spec rows
(trains, aircraft, harbour craft counts per facility),
not backbone vehicles, and must never be summed with
them.  Passengers and mail are aggregate counts by
town / mode / route only — no named individual
passenger or mail recipient is modelled.

No real LLM call, no voting, no god-mode interventions
in this run, no rollback, no second country (the first entry
only).  Determinism: hashlib.md5, never Python hash(),
for every threshold and timing.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from world_sim.environment import EnvironmentWorld
from world_sim.services import TOWNS, TOWN_POPULATION
from world_sim.transport import ROUTE_DISTANCE, route_key

# -- formation ---------------------------------------------------------
PROTO_DAYS = {"rail": 3, "airport": 5, "port": 4, "transit": 2, "postal": 2, "air": 4}
TRAIN_DAYS = {"rail": 5, "airport": 7, "port": 3, "transit": 3, "postal": 2, "air": 5}
STAFF_TARGET = {"rail": 12, "airport": 10, "port": 8, "transit": 6, "postal": 6, "air": 10}
SEED_CASH = 5000.0
# -- capacity (per day, before effectiveness scaling) -------------------
RAIL_PAX_CAP, RAIL_GOODS_CAP = 60.0, 150.0
AIR_PAX_CAP, AIR_GOODS_CAP = 30.0, 30.0
PORT_GOODS_CAP = 80.0
TRANSIT_VEHICLES, TRANSIT_TRIPS, TRANSIT_SEATS = 3, 4, 30
POSTAL_ITEMS_PER_STAFF = 25.0
POSTAL_MAX_AGE = 7  # days, then returned undeliverable
# -- fares / fees --------------------------------------------------------
FARE = {"rail_pax": 5.0, "rail_goods": 2.0, "air_pax": 20.0,
        "air_goods": 5.0, "port_goods": 3.0, "transit": 1.0,
        "postal": 0.50}
VAR_COST = {"rail_pax": 0.5, "rail_goods": 0.5, "air_pax": 2.0,
            "air_goods": 2.0, "port_goods": 1.0, "transit": 0.2,
            "postal": 0.1}
WAGE_PER_STAFF_DAY = 2.0
STORM_RAIN = 4.0
STORM_FACTOR = 0.85
DISTRESS_CLOSE_DAYS = 30




def md5_offset(key: str) -> float:
    digest = hashlib.md5(key.encode("utf-8")).hexdigest()
    return int(digest[:8], 16) / 0xFFFFFFFF


@dataclass
class Facility:
    kind: str  # rail | airport | port | transit | postal
    town: str  # town, or first town of a pair
    other: str = ""  # second town of a pair, else ""
    status: str = "proto"  # proto | operating | closed
    proto_day: int = 0  # day proto started
    opened_day: int = 0
    staff_trained: float = 0.0
    staff_trainees: float = 0.0  # stored as (count, days_remaining) pairs
    trainees: List[List[float]] = field(default_factory=list)
    # TC6 mirrors (design panel 4420-4429): amounts this facility
    # has debited from the town ledgers (70/30 lab/skilled), and
    # the per-town split for pair facilities (hired_by_town[town]
    # = [lab, sk]). Debit at trainee intake, release on closure.
    hired_lab: float = 0.0
    hired_sk: float = 0.0
    hired_by_town: Dict[str, List[float]] = field(default_factory=dict)
    quality: float = 0.85
    cash: float = SEED_CASH
    revenue: float = 0.0
    costs: float = 0.0
    distress_days: int = 0
    # queues / cumulative counters
    pax_queue: float = 0.0
    goods_queue: float = 0.0
    pax_generated: float = 0.0
    pax_delivered: float = 0.0
    goods_generated: float = 0.0
    goods_delivered: float = 0.0
    mail_queue: List[List[float]] = field(default_factory=list)  # [day, amount]
    mail_generated: float = 0.0
    mail_delivered: float = 0.0
    mail_expired: float = 0.0
    mail_delay_days: float = 0.0  # delivered-weighted sum
    transit_unmet: float = 0.0
    labour_access_sum: float = 0.0
    labour_access_days: int = 0

    @property
    def key(self) -> str:
        return f"{self.kind}:{self.town}:{self.other}" if self.other else f"{self.kind}:{self.town}"

    @property
    def target(self) -> float:
        return float(STAFF_TARGET[self.kind])

    def effectiveness(self) -> float:
        if self.target <= 0:
            return 0.0
        return (self.staff_trained / self.target) * self.quality

    def staff_total(self) -> float:
        return self.staff_trained + sum(c for c, _ in self.trainees)


class InfrastructureWorld:
    """EnvironmentWorld + rail, air, ports, intra-town transit, postal.

    Backbone ledgers are mutated ONLY by the TC6 labour debit
    (staff debited at intake, released on closure).
    """

    def __init__(self, seed: int = 20261024, countries=None):
        self.seed = seed
        self.day = 0
        self.base = EnvironmentWorld(seed=seed, countries=countries)
        self.cw = self.base.cw
        self.exp = self.base.exp
        self.demo = self.base.demo
        self.events: List[str] = []
        self._first_events: set = set()
        self.facilities: Dict[str, Facility] = {}

    def _event_once(self, key: str, text: str) -> None:
        if key not in self._first_events:
            self._first_events.add(key)
            self.events.append(text)

    # -- places / read-only backbone reads ---------------------------
    def places(self) -> List[str]:
        return self.base.places()

    def _place_population(self, town: str) -> float:
        return self.base._place_population(town)

    def _labour_cap(self, town: str) -> float:
        try:
            return float(self.base._labour_cap(town))
        except Exception:
            return float(self._place_population(town) * 0.45)

    def _distance(self, a: str, b: str) -> float:
        if (a, b) in ROUTE_DISTANCE or (b, a) in ROUTE_DISTANCE:
            return float(ROUTE_DISTANCE[route_key(a, b)])
        for settlement in getattr(self.exp, "settlements", []) or []:
            for link in getattr(settlement, "links", []) or []:
                if {link.origin, settlement.name} == {a, b}:
                    return float(link.distance_km)
        return 55.0 + (md5_offset(f"road|{a}|{b}") * 42.0)

    def _stormy(self, town: str) -> bool:
        te = getattr(self.base, "env", {}).get(town)
        if te is None:
            return False
        return float(te.rainfall) >= STORM_RAIN

    def _weather_factor(self, towns: List[str]) -> float:
        return STORM_FACTOR if any(self._stormy(t) for t in towns) else 1.0

    # -- formation ------------------------------------------------------
    def _ensure(self, kind: str, town: str, other: str = "") -> Facility:
        key = f"{kind}:{town}:{other}" if other else f"{kind}:{town}"
        if key not in self.facilities:
            quality = 0.75 + 0.20 * md5_offset(f"infra-quality:{key}")
            self.facilities[key] = Facility(kind=kind, town=town, other=other,
                                            proto_day=self.day, quality=quality)
        return self.facilities[key]

    def _step_formation(self, places: List[str]) -> None:
        for town in places:
            pop = self._place_population(town)
            if pop >= 500:
                self._ensure("airport", town)
                self._ensure("port", town)
                self._ensure("transit", town)
                self._ensure("postal", town)
        for i, a in enumerate(places):
            for b in places[i + 1:]:
                if self._place_population(a) + self._place_population(b) >= 1000:
                    self._ensure("rail", a, b)
                    # Air routes need no separate facility: an airport
                    # serves every pair, but air demand is tracked per
                    # pair on the first town's airport record via
                    # air pair keys below.
                    self._ensure("air", a, b)

    # -- staff ------------------------------------------------------------
    def _release_facility_mirror(self, fac: Facility) -> None:
        """TC6: release the facility's whole mirror (closure)."""
        for town, (lab, sk) in list(fac.hired_by_town.items()):
            self.cw.release_labour(town, lab, sk)
        fac.hired_by_town = {}
        fac.hired_lab = 0.0
        fac.hired_sk = 0.0

    def _step_staff(self, fac: Facility) -> None:
        if fac.status == "closed":
            return
        # Graduate trainees.
        still: List[List[float]] = []
        for count, days_left in fac.trainees:
            if days_left <= 1:
                fac.staff_trained += count
            else:
                still.append([count, days_left - 1])
        fac.trainees = still
        # TC6 E5: recruit up to target, capped by the town
        # ledger's free_lab + free_skilled, debited whole at once
        # per facility in step order (70/30 lab/skilled). Pair
        # facilities (rail/air) split the debit 50/50 across
        # fac.town/fac.other. No rate-limit: bulk intake is the
        # layer's design (targets <= 12).
        if fac.cash < 0:
            return
        need = max(0.0, fac.target - fac.staff_total())
        if need <= 0:
            return
        towns = [fac.town] if not fac.other else [fac.town, fac.other]
        hired_total = 0.0
        for town in towns:
            share = need / len(towns)
            led = self.cw.ledgers.get(town)
            if led is None:
                led = self.cw.ensure_settlement_ledger(
                    town, self._labour_cap(town) / 0.45)
            lab = min(share * 0.70, led.free_lab)
            sk = min(share * 0.30, led.free_skilled)
            if lab <= 0 and sk <= 0:
                continue
            self.cw.debit_labour(town, lab, sk)
            fac.hired_lab += lab
            fac.hired_sk += sk
            cur = fac.hired_by_town.get(town)
            if cur is None:
                fac.hired_by_town[town] = [lab, sk]
            else:
                cur[0] += lab
                cur[1] += sk
            hired_total += lab + sk
        if hired_total > 0:
            fac.trainees.append([hired_total, float(TRAIN_DAYS[fac.kind])])

    # -- one facility, one day --------------------------------------------
    def _step_facility(self, fac: Facility) -> None:
        if fac.status == "proto":
            if self.day - fac.proto_day >= PROTO_DAYS[fac.kind]:
                fac.status = "operating"
                fac.opened_day = self.day
                self._event_once(f"open:{fac.key}",
                                 f"Day {self.day}: {fac.kind} operating in "
                                 f"{fac.town}" + (f" — {fac.other}" if fac.other else ""))
            return
        if fac.status != "operating":
            return
        if fac.kind == "postal":
            # Postal has its own exact daily-revenue step; routing
            # through the generic branch would double-count staff
            # and misstate revenue.  _step_postal does staff itself.
            self._step_postal(fac)
            return
        self._step_staff(fac)
        eff = fac.effectiveness()
        pop = self._place_population(fac.town)
        wages = fac.staff_total() * WAGE_PER_STAFF_DAY
        revenue = 0.0
        var_cost = 0.0
        if fac.kind == "rail":
            pop_b = self._place_population(fac.other)
            dist = self._distance(fac.town, fac.other)
            wf = self._weather_factor([fac.town, fac.other])
            pax_dem = (pop + pop_b) * 0.003 * (100.0 / dist)
            goods_dem = (pop + pop_b) * 0.008
            fac.pax_queue += pax_dem
            fac.goods_queue += goods_dem
            fac.pax_generated += pax_dem
            fac.goods_generated += goods_dem
            pax_del = min(fac.pax_queue, RAIL_PAX_CAP * eff * wf)
            goods_del = min(fac.goods_queue, RAIL_GOODS_CAP * eff * wf)
            fac.pax_queue -= pax_del
            fac.goods_queue -= goods_del
            fac.pax_delivered += pax_del
            fac.goods_delivered += goods_del
            revenue = pax_del * FARE["rail_pax"] + goods_del * FARE["rail_goods"]
            var_cost = pax_del * VAR_COST["rail_pax"] + goods_del * VAR_COST["rail_goods"]
        elif fac.kind == "air":
            pop_b = self._place_population(fac.other)
            dist = self._distance(fac.town, fac.other)
            wf = self._weather_factor([fac.town, fac.other])
            pax_dem = (pop + pop_b) * 0.001 * (100.0 / dist)
            goods_dem = (pop + pop_b) * 0.002
            fac.pax_queue += pax_dem
            fac.goods_queue += goods_dem
            fac.pax_generated += pax_dem
            fac.goods_generated += goods_dem
            pax_del = min(fac.pax_queue, AIR_PAX_CAP * eff * wf)
            goods_del = min(fac.goods_queue, AIR_GOODS_CAP * eff * wf)
            fac.pax_queue -= pax_del
            fac.goods_queue -= goods_del
            fac.pax_delivered += pax_del
            fac.goods_delivered += goods_del
            revenue = pax_del * FARE["air_pax"] + goods_del * FARE["air_goods"]
            var_cost = pax_del * VAR_COST["air_pax"] + goods_del * VAR_COST["air_goods"]
        elif fac.kind == "port":
            wf = self._weather_factor([fac.town])
            goods_dem = pop * 0.01
            fac.goods_queue += goods_dem
            fac.goods_generated += goods_dem
            goods_del = min(fac.goods_queue, PORT_GOODS_CAP * eff * wf)
            fac.goods_queue -= goods_del
            fac.goods_delivered += goods_del
            revenue = goods_del * FARE["port_goods"]
            var_cost = goods_del * VAR_COST["port_goods"]
        elif fac.kind == "transit":
            wf = self._weather_factor([fac.town])
            demand = pop * 0.03
            cap = TRANSIT_VEHICLES * TRANSIT_TRIPS * TRANSIT_SEATS * eff * wf
            delivered = min(demand, cap)
            unmet = demand - delivered
            fac.pax_generated += demand
            fac.pax_delivered += delivered
            fac.transit_unmet += unmet
            access = 1.0 - 0.30 * (unmet / demand) if demand > 0 else 1.0
            fac.labour_access_sum += access
            fac.labour_access_days += 1
            revenue = delivered * FARE["transit"]
            var_cost = delivered * VAR_COST["transit"]
        fac.revenue += revenue
        fac.costs += wages + var_cost
        fac.cash += revenue - wages - var_cost
        if fac.cash < 0:
            fac.distress_days += 1
            if fac.distress_days >= DISTRESS_CLOSE_DAYS:
                # TC6: release the whole mirror before closing.
                self._release_facility_mirror(fac)
                fac.status = "closed"
                self._event_once(f"close:{fac.key}",
                                 f"Day {self.day}: {fac.kind} closed in {fac.town}")
        else:
            fac.distress_days = 0

    # -- step / run ---------------------------------------------------------
    def step(self) -> None:
        self.day += 1
        self.base.step()
        self.day = self.base.day
        places = self.places()
        self._step_formation(places)
        for fac in list(self.facilities.values()):
            self._step_facility(fac)

    def _step_postal(self, fac: Facility) -> None:
        """Postal step with exact daily revenue (see _step_facility)."""
        self._step_staff(fac)
        eff = fac.effectiveness()
        pop = self._place_population(fac.town)
        wf = self._weather_factor([fac.town])
        demand = pop * 0.015
        fac.mail_queue.append([float(self.day), demand])
        fac.mail_generated += demand
        cap = fac.target * POSTAL_ITEMS_PER_STAFF * eff * wf
        remaining = cap
        today_delivered = 0.0
        new_queue: List[List[float]] = []
        for qday, amount in fac.mail_queue:
            if remaining <= 0:
                new_queue.append([qday, amount])
                continue
            take = min(amount, remaining)
            remaining -= take
            today_delivered += take
            fac.mail_delay_days += take * (self.day - qday + 1)
            if amount - take > 0:
                new_queue.append([qday, amount - take])
        fac.mail_queue = new_queue
        kept: List[List[float]] = []
        for qday, amount in fac.mail_queue:
            if self.day - qday > POSTAL_MAX_AGE:
                fac.mail_expired += amount
            else:
                kept.append([qday, amount])
        fac.mail_queue = kept
        fac.mail_delivered += today_delivered
        wages = fac.staff_total() * WAGE_PER_STAFF_DAY
        revenue = today_delivered * FARE["postal"]
        var_cost = today_delivered * VAR_COST["postal"]
        fac.revenue += revenue
        fac.costs += wages + var_cost
        fac.cash += revenue - wages - var_cost
        if fac.cash < 0:
            fac.distress_days += 1
            if fac.distress_days >= DISTRESS_CLOSE_DAYS:
                # TC6: release the whole mirror before closing.
                self._release_facility_mirror(fac)
                fac.status = "closed"
                self._event_once(f"close:{fac.key}",
                                 f"Day {self.day}: postal closed in {fac.town}")
        else:
            fac.distress_days = 0

    def run(self, days: int) -> "InfrastructureWorld":
        for _ in range(days):
            self.step()
        return self

    # -- totals / validation --------------------------------------------------
    def _by_kind(self, kind: str) -> List[Facility]:
        return [f for f in self.facilities.values() if f.kind == kind]

    def totals(self) -> Dict[str, float]:
        out: Dict[str, float] = {}
        for kind in ("rail", "air", "airport", "port", "transit", "postal"):
            facs = self._by_kind(kind)
            out[f"{kind}_formed"] = float(len(facs))
            out[f"{kind}_operating"] = float(sum(1 for f in facs if f.status == "operating"))
            out[f"{kind}_cash"] = float(sum(f.cash for f in facs))
        for kind in ("rail", "air"):
            facs = self._by_kind(kind)
            out[f"{kind}_pax_generated"] = float(sum(f.pax_generated for f in facs))
            out[f"{kind}_pax_delivered"] = float(sum(f.pax_delivered for f in facs))
            out[f"{kind}_pax_queued"] = float(sum(f.pax_queue for f in facs))
            out[f"{kind}_goods_generated"] = float(sum(f.goods_generated for f in facs))
            out[f"{kind}_goods_delivered"] = float(sum(f.goods_delivered for f in facs))
            out[f"{kind}_goods_queued"] = float(sum(f.goods_queue for f in facs))
        ports = self._by_kind("port")
        out["port_goods_generated"] = float(sum(f.goods_generated for f in ports))
        out["port_goods_delivered"] = float(sum(f.goods_delivered for f in ports))
        out["port_goods_queued"] = float(sum(f.goods_queue for f in ports))
        transits = self._by_kind("transit")
        out["transit_rides_generated"] = float(sum(f.pax_generated for f in transits))
        out["transit_rides_delivered"] = float(sum(f.pax_delivered for f in transits))
        out["transit_unmet"] = float(sum(f.transit_unmet for f in transits))
        if transits and sum(f.labour_access_days for f in transits) > 0:
            out["labour_access_avg"] = float(
                sum(f.labour_access_sum for f in transits)
                / sum(f.labour_access_days for f in transits))
        else:
            out["labour_access_avg"] = 0.0
        posts = self._by_kind("postal")
        out["mail_generated"] = float(sum(f.mail_generated for f in posts))
        out["mail_delivered"] = float(sum(f.mail_delivered for f in posts))
        out["mail_expired"] = float(sum(f.mail_expired for f in posts))
        out["mail_queued"] = float(sum(sum(a for _d, a in f.mail_queue) for f in posts))
        if sum(f.mail_delivered for f in posts) > 0:
            out["mail_avg_delay_days"] = float(
                sum(f.mail_delay_days for f in posts)
                / sum(f.mail_delivered for f in posts))
        else:
            out["mail_avg_delay_days"] = 0.0
        out["total_cash"] = float(sum(f.cash for f in self.facilities.values()))
        out["total_revenue"] = float(sum(f.revenue for f in self.facilities.values()))
        out["total_costs"] = float(sum(f.costs for f in self.facilities.values()))
        out["total_staff_trained"] = float(sum(f.staff_trained for f in self.facilities.values()))
        return out

    def first_operating(self) -> Dict[str, int]:
        out: Dict[str, int] = {}
        for fac in self.facilities.values():
            if fac.status == "operating" and fac.opened_day:
                label = f"{fac.kind}:{fac.town}" + (f"—{fac.other}" if fac.other else "")
                if label not in out or fac.opened_day < out[label]:
                    out[label] = fac.opened_day
        return out

    def validate(self):
        checks: List[str] = []
        gaps: List[str] = []
        passed, base_checks, base_gaps = self.base.validate()
        checks.extend(base_checks)
        gaps.extend(base_gaps)
        for fac in self.facilities.values():
            # Cash identity: seed + revenue - costs == cash.
            expected = SEED_CASH + fac.revenue - fac.costs
            if abs(fac.cash - expected) > 1.0:
                gaps.append(f"cash {fac.key}: {fac.cash:.2f} != seed+rev-cost {expected:.2f}")
            if fac.staff_total() > fac.target + 1e-6:
                gaps.append(f"staff {fac.key}: {fac.staff_total():.1f} > target {fac.target}")
            for name, val in (("pax_queue", fac.pax_queue), ("goods_queue", fac.goods_queue),
                              ("pax_generated", fac.pax_generated),
                              ("goods_generated", fac.goods_generated)):
                if val < -1e-6:
                    gaps.append(f"negative {fac.key}/{name}: {val}")
            if fac.kind in ("rail", "air", "port"):
                gen = fac.pax_generated + fac.goods_generated
                delivered = fac.pax_delivered + fac.goods_delivered
                queued = fac.pax_queue + fac.goods_queue
                if abs(gen - delivered - queued) > 1.0:
                    gaps.append(f"flow {fac.key}: gen {gen:.1f} != del {delivered:.1f} + q {queued:.1f}")
            if fac.kind == "postal":
                queued = sum(a for _d, a in fac.mail_queue)
                if abs(fac.mail_generated - fac.mail_delivered - fac.mail_expired - queued) > 1.0:
                    gaps.append(f"mail flow {fac.key}: gen {fac.mail_generated:.1f} != "
                                f"del {fac.mail_delivered:.1f} + exp {fac.mail_expired:.1f} + q {queued:.1f}")
        tot = self.totals()
        checks.append(f"infrastructure totals: {tot}")
        checks.append(f"first operating: {self.first_operating()}")
        return (len(gaps) == 0 and passed), checks, gaps

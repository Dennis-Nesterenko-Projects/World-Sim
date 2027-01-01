"""Transport, travellers, and accommodation for World-Sim, on top of
the property backbone.

WHAT WAS MISSING, AND WHAT THIS ADDS
-------------------------------------
Inter-town movement was an abstract line (a grid line, a
supply-chain transport link with capacity/lead time for one
product chain) and there were no travellers, no passenger
transport companies, and no lodging.  This layer adds, as
general markets, not preset lists:

  * Transport companies — vehicle/driver companies that
    form organically when unmet inter-town travel demand
    from their home town crosses a threshold, via proto
    days + sponsor seed capital + premises + drivers hired
    from the town labour pool, exactly as insurers,
    property firms, and utilities formed before them.
    A company is a Company with its own cash account,
    billing, wages, fuel/maintenance, corporate tax, and
    distress/closure (staff released, vehicles scrapped
    at $0 in this build, documented as a simplification).
  * Inter-town routes — every unordered town pair is a
    route (3 routes for 3 towns), with a documented
    distance.  Passengers and general freight move on a
    route with travel time = ceil(distance / vehicle
    speed) days, capacity, and a price that moves with
    demand/capacity, clamped, never fixed.  Passengers
    travel for a documented purpose (work, trade, family,
    tourism); goods are general inter-town freight.
  * Travellers — aggregate traveller pools by origin,
    destination, and purpose, reported separately from
    resident population.  Travellers are NOT individual
    named persons in this build; individual traveller
    identities are not claimed.
  * Accommodation — inns/hotels/guesthouses as general
    spec rows (rooms, staff, price), forming organically
    when unmet room-nights cross a threshold, with
    occupancy, price moving with demand/occupancy,
    revenue, wages, maintenance, and tax, all reconciled.

GOODS TRANSPORT — NO SILENT DUPLICATION
----------------------------------------
The lantern supply chain already has its own transport
links for one product chain (node to node, with capacity
and lead time).  This layer does NOT replace that chain
and does NOT convert its freight into construction
materials: general freight units shipped here are
reconciled as shipped = delivered + in transit + queued,
and are delivered to enterprises in the destination town
as freight, not added to the construction materials
stock.  Adding them to that stock would double-count
materials and break the backbone, as the housing build
found with a 1-unit shared-stock draw.  The two systems
are therefore reported separately and never merged.

BINDING INTERACTION — WHY TRANSPORT MATTERS
---------------------------------------------
Visitors actually change the destination town: each day,
the previous day's visitor arrivals set a visitor factor
on the services layer (a minimal, backward-compatible
hook in services._demand, default 1.0 when absent):
factor = 1 + min(0.20, arrivals_yesterday * 0.005).
Meals, entertainment, and other population services in
the destination town therefore see higher demand when
visitors arrive, and lower demand when they do not.
Work trips are day trips (commuters/traders return
home), so they do NOT move the town workforce ledger —
no migration is claimed.  Goods delivered and room
nights are the other measured interactions.

VEHICLE REUSE — DOCUMENTED SIMPLIFICATION
--------------------------------------------
A vehicle departs once per day and its passengers/freight
spend travel_days in transit.  The vehicle itself is
reusable the next day (fleet rotation is abstracted, as
within-town distribution is abstracted for the grid).
This overstates fleet utilisation versus a model with
return legs; it is stated here so it is not mistaken
for a round-trip model.

TAX, STAFF, FORMATION
----------------------
Transport and accommodation companies pay corporate tax
(flat 21% on cumulative profit, incremental, capped at
cash, split 5/3/2/1, as with landlord companies and
property firms).  Drivers/staff are hired from the town
pool via the services hire helper and released on
closure.  Formation thresholds, seeds, premises, and
staff counts are documented below, not preset company
names: names are generated from town + role.

LIMITATIONS, STATED PLAINLY
----------------------------
- Travellers are aggregate pools, not named individuals.
- One transport company per home town at a time, and
  one accommodation company per town at a time, in this
  build (a replacement may form if the first closes),
  documented simplifications, not market claims.
- Vehicles are scrapped at $0 on closure (no resale
  market is modelled); vehicle purchase cost is tracked
  in the company balance so cash still reconciles.
- No real LLM call, no voting, no second country, no
  god-mode, no rollback, no ageing, no hardcoded ethnic
  identities, family names, company names, vehicle lists,
  or route lists.  Deterministic offsets use hashlib.md5,
  never Python hash().
"""

from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from world_sim.households import shadow_wage
from world_sim.companies import Company, corporate_tax
from world_sim.property import PropertyWorld
from world_sim.country_registry import FIRST_ENTRY
from world_sim.services import TOWNS, TOWN_POPULATION
from world_sim.wage_service import published_blended_wage as _wage_for
from world_sim.world_state import live_town_population

# Routes: unordered town pairs -> distance (sim km).
# REGISTRY (D8 step 10): view onto the first entry entry, not a literal.
ROUTE_DISTANCE = FIRST_ENTRY.route_km

# Passenger demand per capita per day, by purpose.
PURPOSE_RATES: Dict[str, float] = {
    "work": 0.0015,
    "trade": 0.0005,
    "family": 0.0008,
    "tourism": 0.0010,
}
# Nights of lodging needed per arrival, by purpose.
STAY_NIGHTS: Dict[str, int] = {"work": 0, "trade": 1, "family": 1, "tourism": 2}
PURPOSE_ORDER = ("work", "trade", "family", "tourism")

# Vehicle specs: general rows, not a preset vehicle list.
# pax capacity, goods capacity, speed (km/day), purchase cost,
# maintenance cost per operating day.
VEHICLE_SPECS: Dict[str, Dict[str, float]] = {
    "van": {"pax": 8.0, "goods": 20.0, "speed": 60.0, "cost": 300.0, "maint": 2.0},
    "bus": {"pax": 30.0, "goods": 5.0, "speed": 50.0, "cost": 600.0, "maint": 3.0},
    "truck": {"pax": 2.0, "goods": 100.0, "speed": 55.0, "cost": 500.0, "maint": 3.0},
}
GOODS_PER_OPERATION = 0.4  # general freight units per operation per day

TRANSPORT_UNMET_MIN = 40.0
TRANSPORT_SEED = 1000.0
ACCOM_SEED = 500.0
ACCOM_UNMET_MIN = 10.0
ACCOM_ROOMS = 20.0
PROTO_DAYS = 3
PREMISES_DAYS = 3
TRANSPORT_STAFF = 3
ACCOM_STAFF = 5
STAFF_SKILLED_SHARE = 0.20
ACCOM_SKILLED_SHARE = 0.30
FUEL_PER_VEHICLE_DAY = 3.0
ACCOM_MAINT_PER_ROOM = 0.50
DISTRESS_GRACE_DAYS = 10
BASE_FARE = 5.0
BASE_FREIGHT = 2.0
BASE_ROOM_PRICE = 8.0
MAX_FLEET = 10


def clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))




def route_key(a: str, b: str) -> Tuple[str, str]:
    return (a, b) if (a, b) in ROUTE_DISTANCE else (b, a)


def travel_days(spec: str, a: str, b: str) -> int:
    dist = ROUTE_DISTANCE[route_key(a, b)]
    return max(1, math.ceil(dist / VEHICLE_SPECS[spec]["speed"]))


@dataclass
class Vehicle:
    spec: str
    bought_day: int = 0


@dataclass
class TransportCompany:
    company_id: str
    town: str
    status: str = "building"
    premises_days_remaining: int = PREMISES_DAYS
    formed_day: Optional[int] = None
    failed_day: Optional[int] = None
    seed_capital: float = 0.0
    vehicles: List[Vehicle] = field(default_factory=list)
    staff_lab: float = 0.0
    staff_skilled: float = 0.0
    revenue_total: float = 0.0
    fare_revenue_total: float = 0.0  # H2: pax fares only, freight excluded
    wages_total: float = 0.0
    maint_total: float = 0.0
    fuel_total: float = 0.0
    vehicle_cost_total: float = 0.0
    taxes_total: float = 0.0
    backbone_in_total: float = 0.0
    backbone_out_total: float = 0.0
    distress_days: int = 0
    trips_total: int = 0
    pax_carried: float = 0.0
    goods_carried: float = 0.0


@dataclass
class Accommodation:
    company_id: str
    town: str
    status: str = "building"
    premises_days_remaining: int = PREMISES_DAYS
    formed_day: Optional[int] = None
    failed_day: Optional[int] = None
    seed_capital: float = 0.0
    rooms: float = ACCOM_ROOMS
    staff_lab: float = 0.0
    staff_skilled: float = 0.0
    revenue_total: float = 0.0
    wages_total: float = 0.0
    maint_total: float = 0.0
    taxes_total: float = 0.0
    backbone_in_total: float = 0.0
    backbone_out_total: float = 0.0
    distress_days: int = 0
    room_nights_delivered: float = 0.0
    room_nights_unmet: float = 0.0
    room_nights_demanded: float = 0.0


@dataclass
class InTransit:
    delivery_day: int
    origin: str
    dest: str
    purpose: str
    pax: float
    goods: float
    company_id: str


@dataclass
class StayingGuest:
    purpose: str
    nights_remaining: int
    count: float


class TransportWorld:
    """PropertyWorld + transport companies, routes, travellers, lodging."""

    def __init__(self, seed: int = 20261024, countries=None):
        self.seed = seed
        self.day = 0
        self.prop = PropertyWorld(seed=seed, countries=countries)
        self.ins = self.prop.ins
        self.housing = self.prop.housing
        self.fam = self.prop.fam
        self.comp = self.prop.comp
        self.cw = self.prop.cw
        self.svc = self.prop.svc
        self.gov = self.prop.gov
        self.inst = self.prop.inst
        self.registry = self.prop.registry
        self.families = self.prop.families
        self.events: List[str] = []
        self.companies: List[TransportCompany] = []
        self.accommodations: List[Accommodation] = []
        self.in_transit: List[InTransit] = []
        self.staying: Dict[str, List[StayingGuest]] = {t: [] for t in TOWNS}
        # Demand queues: (origin, dest) -> purpose -> pax, plus goods.
        self.pax_queue: Dict[Tuple[str, str], Dict[str, float]] = {}
        self.goods_queue: Dict[Tuple[str, str], float] = {}
        for a in TOWNS:
            for b in TOWNS:
                if a != b:
                    self.pax_queue[(a, b)] = {p: 0.0 for p in PURPOSE_ORDER}
                    self.goods_queue[(a, b)] = 0.0
        self._counter = 0
        self._proto: Dict[str, int] = {}
        self._accom_proto: Dict[str, int] = {}
        self._first_events: set = set()
        # Totals for reconciliation.
        self.pax_generated = 0.0
        self.pax_delivered = 0.0
        self.goods_generated = 0.0
        self.goods_delivered = 0.0
        self.arrivals_by_town: Dict[str, float] = {t: 0.0 for t in TOWNS}
        self.arrivals_yesterday: Dict[str, float] = {t: 0.0 for t in TOWNS}
        self.arrivals_by_purpose: Dict[str, float] = {p: 0.0 for p in PURPOSE_ORDER}
        self.goods_delivered_by_town: Dict[str, float] = {t: 0.0 for t in TOWNS}
        self.fare_total = 0.0
        # Step 2 L4: last fare actually charged per
        # (company_id, origin, dest), recorded in
        # _step_movement. State only; nothing in transport
        # reads it back, so the trajectory cannot move.
        self.last_fare: Dict[Tuple[str, str, str], float] = {}
        self.freight_total = 0.0

    def _next_id(self, prefix: str) -> str:
        self._counter += 1
        return f"{prefix}_{self._counter:04d}"

    def _event_once(self, key: str, text: str) -> None:
        if key not in self._first_events:
            self._first_events.add(key)
            self.events.append(text)

    # -- helpers ------------------------------------------------------
    def _company_for_town(self, town: str) -> Optional[TransportCompany]:
        for c in self.companies:
            if c.town == town and c.status in ("operating", "distressed"):
                return c
        return None

    def _accom_for_town(self, town: str) -> Optional[Accommodation]:
        for a in self.accommodations:
            if a.town == town and a.status in ("operating", "distressed"):
                return a
        return None

    def _pay_tax(self, comp: Company, profit_day: float) -> float:
        if profit_day != 0:
            comp.profit_total += profit_day
        due = corporate_tax(comp.profit_total)
        pay = due - comp.tax_paid_total
        if pay > 0:
            pay = min(pay, max(0.0, comp.cash))
            if pay > 0:
                comp.cash -= pay
                comp.taxes_total += pay
                comp.tax_paid_total += pay
                try:
                    self.comp._pay_tax_to_governments(
                        comp.town, pay, bracket_key="corporate_flat_21pct")
                except Exception:
                    pass
                return pay
        return 0.0

    def _dest_weights(self, origin: str) -> Dict[str, float]:
        weights = {}
        total = 0.0
        for dest in TOWNS:
            if dest == origin:
                continue
            w = 1.0 / ROUTE_DISTANCE[route_key(origin, dest)]
            weights[dest] = w
            total += w
        return {d: w / total for d, w in weights.items()}

    # -- demand generation --------------------------------------------
    def _generate_demand(self) -> None:
        for origin in TOWNS:
            weights = self._dest_weights(origin)
            ops = sum(1 for e in self.cw.operations.values() if e.town == origin)
            for dest, w in weights.items():
                for purpose, rate in PURPOSE_RATES.items():
                    amt = (live_town_population(
                               self.cw, origin, "transport",
                               TOWN_POPULATION[origin]) * rate * w)
                    self.pax_queue[(origin, dest)][purpose] += amt
                    self.pax_generated += amt
                g = ops * GOODS_PER_OPERATION * w
                self.goods_queue[(origin, dest)] += g
                self.goods_generated += g

    # -- formation ------------------------------------------------------
    def _unmet_from(self, town: str) -> float:
        pax = sum(sum(self.pax_queue[(town, d)].values()) for d in TOWNS if d != town)
        goods = sum(self.goods_queue[(town, d)] for d in TOWNS if d != town)
        return max(pax, goods)

    def _try_form_company(self, town: str) -> None:
        if self._company_for_town(town) is not None:
            return
        if any(c.town == town and c.status == "building" for c in self.companies):
            return
        if self._unmet_from(town) < TRANSPORT_UNMET_MIN:
            return
        self._proto[town] = self._proto.get(town, 0) + 1
        if self._proto[town] < PROTO_DAYS:
            return
        cands = [c for c in self.registry.companies.values()
                 if c.town == town and c.status == "operating"
                 and c.kind != "insurance" and c.cash >= TRANSPORT_SEED]
        if not cands:
            return
        cands.sort(key=lambda c: (-c.cash, c.entity_id))
        sponsor = cands[0]
        sponsor.cash -= TRANSPORT_SEED
        name = f"{town} Transport"
        comp = Company(
            entity_id=self.registry._next_id("company"), name=name,
            town=town, kind="transport", sector="transport",
            cash=TRANSPORT_SEED, cash_start=TRANSPORT_SEED,
            formed_day=self.day)
        self.registry.add(comp)
        self.companies.append(TransportCompany(
            company_id=comp.entity_id, town=town, status="building",
            seed_capital=TRANSPORT_SEED))
        self.events.append(
            f"day {self.day}: transport company premises building in {town}: "
            f"{name} (sponsor {sponsor.name} transferred "
            f"${TRANSPORT_SEED:,.2f} seed capital)")

    def _try_form_accom(self, town: str) -> None:
        if self._accom_for_town(town) is not None:
            return
        if any(a.town == town and a.status == "building" for a in self.accommodations):
            return
        # Unmet room-nights yesterday, from the staying pool:
        # approximated by yesterday's unmet count stored on the
        # town's last accommodation attempt — instead use a
        # direct signal: arrivals yesterday and no rooms.
        # The binding signal is unmet demand recorded below.
        if self._accom_proto.get(f"{town}_unmet", 0.0) < ACCOM_UNMET_MIN:
            return
        if self.arrivals_yesterday.get(town, 0.0) < 5.0:
            return
        self._accom_proto[town] = self._accom_proto.get(town, 0) + 1
        if self._accom_proto[town] < PROTO_DAYS:
            return
        cands = [c for c in self.registry.companies.values()
                 if c.town == town and c.status == "operating"
                 and c.kind != "insurance" and c.cash >= ACCOM_SEED]
        if not cands:
            return
        cands.sort(key=lambda c: (-c.cash, c.entity_id))
        sponsor = cands[0]
        sponsor.cash -= ACCOM_SEED
        name = f"{town} Inn"
        comp = Company(
            entity_id=self.registry._next_id("company"), name=name,
            town=town, kind="accommodation", sector="accommodation",
            cash=ACCOM_SEED, cash_start=ACCOM_SEED,
            formed_day=self.day)
        self.registry.add(comp)
        self.accommodations.append(Accommodation(
            company_id=comp.entity_id, town=town, status="building",
            seed_capital=ACCOM_SEED))
        self.events.append(
            f"day {self.day}: accommodation premises building in {town}: "
            f"{name} (sponsor {sponsor.name} transferred "
            f"${ACCOM_SEED:,.2f} seed capital)")

    def _step_formation(self) -> None:
        # BA3 6435: sponsor seed debits are paired book legs
        # on the sponsor wrapper (backbone_out), never silent.
        from world_sim.entity_purse import ba3_off as _b3off
        _ba3_on = not _b3off(self)
        _before = {}
        for _w in (list(self.companies) + list(self.accommodations)
                   if _ba3_on else []):
            _c = self.registry.companies.get(_w.company_id)
            if _c is not None:
                _before[_w.company_id] = _c.cash
        for town in sorted(TOWNS):
            self._try_form_company(town)
            self._try_form_accom(town)
        for _w in (list(self.companies) + list(self.accommodations)
                   if _ba3_on else []):
            if True:
                _c = self.registry.companies.get(_w.company_id)
                if _c is not None:
                    _d = _c.cash - _before.get(_w.company_id, _w.seed_capital)
                    if _d < 0:
                        _w.backbone_out_total += -_d
                    elif _d > 0:
                        _w.backbone_in_total += _d
        for tc in list(self.companies):
            if tc.status != "building":
                continue
            tc.premises_days_remaining -= 1
            if tc.premises_days_remaining > 0:
                continue
            comp = self.registry.companies[tc.company_id]
            lab, sk = self.svc._hire_staff(tc.town, TRANSPORT_STAFF, STAFF_SKILLED_SHARE)
            tc.staff_lab, tc.staff_skilled = lab, sk
            comp.staff_lab, comp.staff_skilled = lab, sk
            comp.staff = lab + sk
            comp.workforce = comp.staff
            if comp.staff > 0:
                tc.status = "operating"
                tc.formed_day = self.day
                # First vehicle: a van, paid from seed.
                comp.cash -= VEHICLE_SPECS["van"]["cost"]
                tc.vehicle_cost_total += VEHICLE_SPECS["van"]["cost"]
                tc.vehicles.append(Vehicle(spec="van", bought_day=self.day))
                self.events.append(
                    f"day {self.day}: transport company operating in {tc.town}: "
                    f"{comp.name} (staff {comp.staff:.0f}, first vehicle van)")
            else:
                tc.status = "closed"
                tc.failed_day = self.day
                comp.status = "closed"
        for acc in list(self.accommodations):
            if acc.status != "building":
                continue
            acc.premises_days_remaining -= 1
            if acc.premises_days_remaining > 0:
                continue
            comp = self.registry.companies[acc.company_id]
            lab, sk = self.svc._hire_staff(acc.town, ACCOM_STAFF, ACCOM_SKILLED_SHARE)
            acc.staff_lab, acc.staff_skilled = lab, sk
            comp.staff_lab, comp.staff_skilled = lab, sk
            comp.staff = lab + sk
            comp.workforce = comp.staff
            if comp.staff > 0:
                acc.status = "operating"
                acc.formed_day = self.day
                self.events.append(
                    f"day {self.day}: accommodation operating in {acc.town}: "
                    f"{comp.name} (staff {comp.staff:.0f}, rooms {acc.rooms:.0f})")
            else:
                acc.status = "closed"
                acc.failed_day = self.day
                comp.status = "closed"

    # -- movement -------------------------------------------------------
    def _fleet_capacity(self, tc: TransportCompany) -> Tuple[float, float]:
        pax = sum(VEHICLE_SPECS[v.spec]["pax"] for v in tc.vehicles)
        goods = sum(VEHICLE_SPECS[v.spec]["goods"] for v in tc.vehicles)
        return pax, goods

    def _maybe_buy_vehicle(self, tc: TransportCompany) -> None:
        if len(tc.vehicles) >= MAX_FLEET:
            return
        comp = self.registry.companies[tc.company_id]
        pax_cap, goods_cap = self._fleet_capacity(tc)
        pax_q = sum(sum(self.pax_queue[(tc.town, d)].values()) for d in TOWNS if d != tc.town)
        goods_q = sum(self.goods_queue[(tc.town, d)] for d in TOWNS if d != tc.town)
        if pax_q <= pax_cap and goods_q <= goods_cap:
            return
        # Choose spec by which queue is more underserved.
        if goods_q > goods_cap and goods_q >= pax_q:
            spec = "truck"
        elif pax_q > pax_cap * 1.5:
            spec = "bus"
        else:
            spec = "van"
        cost = VEHICLE_SPECS[spec]["cost"]
        if comp.cash < cost + 200.0:
            return
        lab, sk = self.svc._hire_staff(tc.town, 1, STAFF_SKILLED_SHARE)
        if lab + sk <= 0:
            return
        tc.staff_lab += lab
        tc.staff_skilled += sk
        comp.staff_lab += lab
        comp.staff_skilled += sk
        comp.staff = comp.staff_lab + comp.staff_skilled
        comp.workforce = comp.staff
        comp.cash -= cost
        tc.vehicle_cost_total += cost
        tc.vehicles.append(Vehicle(spec=spec, bought_day=self.day))
        self.events.append(
            f"day {self.day}: {comp.name} buys a {spec} "
            f"(${(cost):,.2f}, fleet {len(tc.vehicles)})")

    def _step_movement(self) -> None:
        for tc in list(self.companies):
            if tc.status not in ("operating", "distressed"):
                continue
            comp = self.registry.companies[tc.company_id]
            pax_cap, goods_cap = self._fleet_capacity(tc)
            if pax_cap <= 0 and goods_cap <= 0:
                continue
            dests = [d for d in TOWNS if d != tc.town]
            total_pax_q = sum(sum(self.pax_queue[(tc.town, d)].values()) for d in dests)
            total_goods_q = sum(self.goods_queue[(tc.town, d)] for d in dests)
            for dest in dests:
                q = self.pax_queue[(tc.town, dest)]
                qp = sum(q.values())
                qg = self.goods_queue[(tc.town, dest)]
                alloc_pax = pax_cap * (qp / total_pax_q) if total_pax_q > 0 else 0.0
                alloc_goods = goods_cap * (qg / total_goods_q) if total_goods_q > 0 else 0.0
                if alloc_pax <= 0 and alloc_goods <= 0:
                    continue
                fare = clamp(BASE_FARE * (0.8 + 0.4 * (qp / alloc_pax if alloc_pax > 0 else 1.0)), 3.0, 12.0)
                freight = clamp(BASE_FREIGHT * (0.8 + 0.4 * (qg / alloc_goods if alloc_goods > 0 else 1.0)), 1.0, 5.0)
                # Load passengers, purpose order work, trade, family, tourism.
                loaded_pax_by_purpose: Dict[str, float] = {}
                remaining = alloc_pax
                for purpose in PURPOSE_ORDER:
                    if remaining <= 0:
                        break
                    take = min(q[purpose], remaining)
                    if take > 0:
                        q[purpose] -= take
                        remaining -= take
                        loaded_pax_by_purpose[purpose] = take
                loaded_goods = min(qg, alloc_goods)
                self.goods_queue[(tc.town, dest)] -= loaded_goods
                revenue = 0.0
                for purpose, amt in loaded_pax_by_purpose.items():
                    revenue += amt * fare
                    # Travel time uses the largest vehicle on the
                    # route as a fleet-average proxy: use the
                    # median spec — here the first vehicle.
                    # To keep travel time spec-sensitive without
                    # per-vehicle routing, use the fleet's
                    # slowest vehicle (conservative).
                    slowest = max(tc.vehicles, key=lambda v: travel_days(v.spec, tc.town, dest))
                    self.in_transit.append(InTransit(
                        delivery_day=self.day + travel_days(slowest.spec, tc.town, dest),
                        origin=tc.town, dest=dest, purpose=purpose,
                        pax=amt, goods=0.0, company_id=tc.company_id))
                if loaded_goods > 0:
                    slowest = max(tc.vehicles, key=lambda v: travel_days(v.spec, tc.town, dest))
                    self.in_transit.append(InTransit(
                        delivery_day=self.day + travel_days(slowest.spec, tc.town, dest),
                        origin=tc.town, dest=dest, purpose="freight",
                        pax=0.0, goods=loaded_goods, company_id=tc.company_id))
                    revenue += loaded_goods * freight
                if revenue > 0:
                    tc.fare_revenue_total = getattr(
                        tc, "fare_revenue_total", 0.0) + sum(
                        amt * fare for amt in
                        loaded_pax_by_purpose.values())
                    comp.cash += revenue
                    comp.revenue_total += revenue
                    tc.revenue_total += revenue
                    tc.trips_total += 1
                    tc.pax_carried += sum(loaded_pax_by_purpose.values())
                    tc.goods_carried += loaded_goods
                    self.fare_total += sum(loaded_pax_by_purpose.values()) * fare
                    if loaded_pax_by_purpose:
                        # L4: a fare passengers actually paid on
                        # this route today. Goods-only routes do
                        # not record the no-queue fallback fare.
                        _lf = getattr(self, "last_fare", None)
                        if _lf is None:
                            _lf = self.last_fare = {}
                        _lf[(tc.company_id, tc.town, dest)] = fare
                    self.freight_total += loaded_goods * freight
                    self._event_once(
                        f"route_{tc.town}_{dest}",
                        f"day {self.day}: first route {tc.town} -> {dest}: "
                        f"{comp.name}, fare ${fare:,.2f}, freight ${freight:,.2f}")

    def _step_arrivals(self) -> None:
        today_arrivals: Dict[str, float] = {t: 0.0 for t in TOWNS}
        for entry in list(self.in_transit):
            if entry.delivery_day > self.day:
                continue
            self.in_transit.remove(entry)
            if entry.pax > 0:
                self.pax_delivered += entry.pax
                self.arrivals_by_town[entry.dest] += entry.pax
                self.arrivals_by_purpose[entry.purpose] += entry.pax
                today_arrivals[entry.dest] += entry.pax
                nights = STAY_NIGHTS.get(entry.purpose, 0)
                if nights > 0:
                    self.staying[entry.dest].append(
                        StayingGuest(purpose=entry.purpose,
                                     nights_remaining=nights, count=entry.pax))
            if entry.goods > 0:
                self.goods_delivered += entry.goods
                self.goods_delivered_by_town[entry.dest] += entry.goods
        self.arrivals_yesterday = dict(today_arrivals)

    # -- accommodation ----------------------------------------------------
    def _step_accommodation(self) -> None:
        for acc in list(self.accommodations):
            if acc.status not in ("operating", "distressed"):
                continue
            comp = self.registry.companies[acc.company_id]
            guests = self.staying[acc.town]
            demand = sum(g.count for g in guests)
            acc.room_nights_demanded += demand
            rooms_left = acc.rooms
            new_staying: List[StayingGuest] = []
            delivered = 0.0
            unmet = 0.0
            for g in guests:
                take = min(g.count, rooms_left)
                if take > 0:
                    delivered += take
                    rooms_left -= take
                left = g.count - take
                if left > 0:
                    unmet += left
                    # Unmet guests leave: their remaining nights
                    # are lost sales, not a backlog.
                if take > 0 and g.nights_remaining > 1:
                    new_staying.append(StayingGuest(
                        purpose=g.purpose, nights_remaining=g.nights_remaining - 1,
                        count=take))
                # Guests whose last night was delivered leave;
                # unmet guests leave regardless.
            self.staying[acc.town] = new_staying
            price = clamp(BASE_ROOM_PRICE * (0.8 + 0.4 * (demand / acc.rooms if acc.rooms > 0 else 1.0)), 5.0, 14.0)
            revenue = delivered * price
            maint = acc.rooms * ACCOM_MAINT_PER_ROOM
            # Wage backbone: accommodation town's operative wage.
            wages = comp.staff * _wage_for(self.cw, acc.town)
            comp.cash += revenue - wages - maint
            comp.revenue_total += revenue
            acc.revenue_total += revenue
            acc.wages_total += wages
            shadow_wage(self, acc.town, "accommodation", getattr(comp, "entity_id", ""), wages, comp.staff, "published_blended")
            acc.maint_total += maint
            acc.room_nights_delivered += delivered
            acc.room_nights_unmet += unmet
            profit_day = revenue - wages - maint
            tax = self._pay_tax(comp, profit_day)
            acc.taxes_total += tax
            if comp.cash < 0:
                acc.distress_days += 1
                acc.status = "distressed"
                if acc.distress_days >= DISTRESS_GRACE_DAYS:
                    self._close_accom(acc)
            else:
                acc.distress_days = 0
                acc.status = "operating"
        # Towns WITHOUT accommodation: record unmet room-nights
        # so a future accommodation can form on real demand.
        for town in TOWNS:
            if self._accom_for_town(town) is None:
                guests = self.staying[town]
                demand = sum(g.count for g in guests)
                # No rooms: all demand is unmet, guests leave.
                if demand > 0:
                    self._accom_proto[f"{town}_unmet"] = \
                        self._accom_proto.get(f"{town}_unmet", 0.0) + demand
                    self.staying[town] = []
                    # Count these as unmet for reporting via a
                    # town-level total stored on the proto dict
                    # (reported in Transport.md, not as a company).

    def _close_accom(self, acc: Accommodation) -> None:
        comp = self.registry.companies[acc.company_id]
        try:
            self.svc._release_staff(acc.town, acc.staff_lab, acc.staff_skilled)
        except Exception:
            pass
        comp.status = "closed"
        acc.status = "closed"
        acc.failed_day = self.day
        self.events.append(
            f"day {self.day}: accommodation CLOSED in {acc.town}: {comp.name}")

    def _close_company(self, tc: TransportCompany) -> None:
        comp = self.registry.companies[tc.company_id]
        try:
            self.svc._release_staff(tc.town, tc.staff_lab, tc.staff_skilled)
        except Exception:
            pass
        comp.status = "closed"
        tc.status = "closed"
        tc.failed_day = self.day
        self.events.append(
            f"day {self.day}: transport company CLOSED in {tc.town}: {comp.name} "
            f"(fleet {len(tc.vehicles)} scrapped at $0)")

    def _step_company_costs(self) -> None:
        for tc in list(self.companies):
            if tc.status not in ("operating", "distressed"):
                continue
            comp = self.registry.companies[tc.company_id]
            # Wage backbone: carrier town's operative wage.
            wages = comp.staff * _wage_for(self.cw, tc.town)
            maint = sum(VEHICLE_SPECS[v.spec]["maint"] for v in tc.vehicles)
            fuel = len(tc.vehicles) * FUEL_PER_VEHICLE_DAY
            comp.cash -= wages + maint + fuel
            comp.wages_total += wages
            tc.wages_total += wages
            shadow_wage(self, tc.town, "carriers", getattr(comp, "entity_id", ""), wages, comp.staff, "published_blended")
            tc.maint_total += maint
            tc.fuel_total += fuel
            # Tax is incremental: pass only today's margin increment.
            increment = (tc.revenue_total - tc.wages_total - tc.maint_total - tc.fuel_total) - getattr(tc, "_last_taxed_margin", 0.0)
            setattr(tc, "_last_taxed_margin", tc.revenue_total - tc.wages_total - tc.maint_total - tc.fuel_total)
            today_profit = increment
            tax = self._pay_tax(comp, today_profit)
            tc.taxes_total += tax
            if comp.cash < 0:
                tc.distress_days += 1
                tc.status = "distressed"
                if tc.distress_days >= DISTRESS_GRACE_DAYS:
                    self._close_company(tc)
            else:
                tc.distress_days = 0
                tc.status = "operating"

    # -- one day --------------------------------------------------------
    def step(self) -> None:
        # Snapshot transport/accommodation cash before backbone.
        cash_before: Dict[str, float] = {}
        for tc in self.companies:
            comp = self.registry.companies.get(tc.company_id)
            if comp is not None:
                cash_before[tc.company_id] = comp.cash
        for acc in self.accommodations:
            comp = self.registry.companies.get(acc.company_id)
            if comp is not None:
                cash_before[acc.company_id] = comp.cash
        # Visitor factor for today's backbone services demand,
        # from yesterday's arrivals (like income_factor).
        try:
            self.svc.visitor_factor_by_town = {
                t: 1.0 + min(0.20, self.arrivals_yesterday.get(t, 0.0) * 0.005)
                for t in TOWNS}
        except Exception:
            pass
        self.day = self.prop.day + 1
        self.prop.step()
        self.day = self.prop.day
        for tc in self.companies:
            comp = self.registry.companies.get(tc.company_id)
            if comp is None or tc.company_id not in cash_before:
                continue
            delta = comp.cash - cash_before[tc.company_id]
            if delta < 0:
                tc.backbone_out_total += -delta
            elif delta > 0:
                tc.backbone_in_total += delta
        for acc in self.accommodations:
            comp = self.registry.companies.get(acc.company_id)
            if comp is None or acc.company_id not in cash_before:
                continue
            delta = comp.cash - cash_before[acc.company_id]
            if delta < 0:
                acc.backbone_out_total += -delta
            elif delta > 0:
                acc.backbone_in_total += delta
        self._generate_demand()
        self._step_formation()
        for tc in list(self.companies):
            if tc.status == "operating":
                self._maybe_buy_vehicle(tc)
        self._step_movement()
        self._step_arrivals()
        self._step_accommodation()
        self._step_company_costs()

    def run(self, days: int) -> "TransportWorld":
        for _ in range(days):
            self.step()
        return self

    # -- validation -----------------------------------------------------
    def validate(self):
        checks: List[str] = []
        gaps: List[str] = []
        passed, base_checks, base_gaps = self.prop.validate()
        checks.extend(base_checks)
        gaps.extend(base_gaps)
        # Passenger reconciliation: generated = delivered +
        # in transit + queued (within rounding).
        queued_pax = sum(sum(q.values()) for q in self.pax_queue.values())
        in_transit_pax = sum(e.pax for e in self.in_transit)
        lhs = self.pax_generated
        rhs = self.pax_delivered + in_transit_pax + queued_pax
        if abs(lhs - rhs) > 1.0:
            gaps.append(f"passenger reconciliation off by {lhs - rhs:,.2f} "
                        f"(generated {lhs:,.2f}, delivered {self.pax_delivered:,.2f}, "
                        f"in transit {in_transit_pax:,.2f}, queued {queued_pax:,.2f})")
        else:
            checks.append(f"passengers reconcile: generated {lhs:,.2f} = delivered "
                          f"{self.pax_delivered:,.2f} + in transit {in_transit_pax:,.2f} "
                          f"+ queued {queued_pax:,.2f}")
        queued_goods = sum(self.goods_queue.values())
        in_transit_goods = sum(e.goods for e in self.in_transit)
        lhs_g = self.goods_generated
        rhs_g = self.goods_delivered + in_transit_goods + queued_goods
        if abs(lhs_g - rhs_g) > 1.0:
            gaps.append(f"goods reconciliation off by {lhs_g - rhs_g:,.2f}")
        else:
            checks.append(f"goods reconcile: generated {lhs_g:,.2f} = delivered "
                          f"{self.goods_delivered:,.2f} + in transit {in_transit_goods:,.2f} "
                          f"+ queued {queued_goods:,.2f}")
        from world_sim.entity_purse import ba3_off as _b3off
        # Company balances.
        for tc in self.companies:
            comp = self.registry.companies.get(tc.company_id)
            if comp is None:
                gaps.append(f"transport company {tc.company_id}: company missing")
                continue
            # BA4 remedy 6455: backbone delta already captures
            # sponsor debits inside prop.step(); subtract only
            # outside-window sponsor seed (media/border), never
            # sponsor_seed_out_total a second time.
            expected = (tc.seed_capital + tc.revenue_total - tc.wages_total
                        - tc.maint_total - tc.fuel_total - tc.vehicle_cost_total
                        - tc.taxes_total + tc.backbone_in_total - tc.backbone_out_total
                        - (0.0 if _b3off(self) else float(getattr(comp, "sponsor_seed_outside_total", 0.0))))
            if tc.status != "closed" and abs(comp.cash - expected) > 1.0:
                gaps.append(f"{comp.name}: transport balance off by "
                            f"${comp.cash - expected:,.2f} (cash ${comp.cash:,.2f}, "
                            f"expected ${expected:,.2f})")
            else:
                checks.append(f"{comp.name} ({tc.town}, {tc.status}): cash "
                              f"${comp.cash:,.2f}, fleet {len(tc.vehicles)}, "
                              f"pax {tc.pax_carried:,.0f}, goods {tc.goods_carried:,.0f}")
            if tc.status == "operating" and comp.staff <= 0:
                gaps.append(f"{comp.name}: operating with no staff")
        for acc in self.accommodations:
            comp = self.registry.companies.get(acc.company_id)
            if comp is None:
                gaps.append(f"accommodation {acc.company_id}: company missing")
                continue
            expected = (acc.seed_capital + acc.revenue_total - acc.wages_total
                        - acc.maint_total - acc.taxes_total
                        + acc.backbone_in_total - acc.backbone_out_total
                        - (0.0 if _b3off(self) else float(getattr(comp, "sponsor_seed_outside_total", 0.0))))
            if acc.status != "closed" and abs(comp.cash - expected) > 1.0:
                gaps.append(f"{comp.name}: accommodation balance off by "
                            f"${comp.cash - expected:,.2f} (cash ${comp.cash:,.2f}, "
                            f"expected ${expected:,.2f})")
            else:
                checks.append(f"{comp.name} ({acc.town}, {acc.status}): cash "
                              f"${comp.cash:,.2f}, rooms {acc.rooms:.0f}, "
                              f"room-nights delivered {acc.room_nights_delivered:,.0f}, "
                              f"unmet {acc.room_nights_unmet:,.0f}")
        checks.append(f"transport companies operating: "
                      f"{len([c for c in self.companies if c.status == 'operating'])}")
        checks.append(f"accommodations operating: "
                      f"{len([a for a in self.accommodations if a.status == 'operating'])}")
        checks.append(f"visitor arrivals total: {sum(self.arrivals_by_town.values()):,.0f}")
        return len(gaps) == 0, checks, gaps

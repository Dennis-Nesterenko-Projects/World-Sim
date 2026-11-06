"""Individualisation for World-Sim, on top of the innovation backbone.

WRAP, PLUS A DOCUMENTED ACCOUNTING BOUNDARY
---------------------------------------------
This layer WRAPS ``world_sim/innovation.py`` (and, through it,
religion / economy / infrastructure / environment /
safety-net / education / health / emergency / wiring /
vehicles / security-forces / god-mode / central-bank /
demographics / reporting / corruption / expansion / media
/ transport / property / insurance / housing / families /
companies / courts / unified backbone).  It follows the
health / education / innovation pattern: real records
around a previously aggregate quantity, with a reconciled
budget, and measured outcomes — but it does NOT rewrite
backbone ledgers.

WHAT WAS MISSING, AND WHAT THIS ADDS
---------------------------------------
Before this layer, three quantities were aggregate pools
only, with the gap stated plainly in earlier milestones:

* Pop landlords: the property milestone states pop
  landlords were NOT built — only family landlords (one
  unit, the iron town, in the property run) and landlord
  companies existed.  A pop household with wealth could
  not buy a unit and rent it out as an individual.
* Individual travellers: the transport milestone states
  travellers are aggregate pools by origin / destination
  / purpose, not named individuals.  A trip had no
  individual record, no queue position, and no delivery
  outcome of its own.
* Tenants: the property milestone states tenant identity
  is aggregate (a pop household), not an individual
  tenant.  A rented unit had no tenant record, no
  tenancy duration, and no move-out.

This layer adds, per town (backbone towns plus operating
expansion settlements):

* Pop landlords as individual records, NOT a preset
  landlord list and NOT using any real or family name as
  if it were simulated.  A landlord's identity is its
  town and its generated id.  A landlord forms from a
  documented condition: the town is in places() and the
  town's operating landlords are below a documented
  target — max(1, population // 4000) — so the iron town
  (12,000) targets 3, the grain town (9,000) targets 2,
  the timber town (6,000) targets 1, and a settlement
  (about 1,000) targets 1.  At most one new landlord
  forms per town per day, so the original towns reach
  target on days 3-5 and settlements on their first
  days in places().  Each landlord owns exactly one
  unit (one unit per landlord, as with family landlords
  in the property run).
* A landlord unit: purchase price $500.00, a documented
  primitive in line with the property run's single
  family-landlord purchase ($504.74).  Seed cash is
  $1,000.00.  Where the existing housing / banking
  systems reach, a landlord in the iron town — the only
  town with an operating commercial bank in backbone
  runs — buys with a mortgage: 80% of price ($400.00),
  rate 0.03 + 0.04 * md5_offset(landlord id) (0.03-0.07,
  inside the housing run's 3.00-7.63% mortgage range),
  repaid $1.00/day (interest at rate / 360 per day,
  principal the remainder, final payment capped at
  balance + interest).  Landlords elsewhere pay cash
  (mortgage $0.00) — it is NOT claimed that every
  landlord has a mortgage.  Down payment is
  price - mortgage, so cash after purchase is
  seed - down payment.
* Daily landlord flows, one flow counted once: rent
  $1.90/day per occupied unit (the housing run's end
  rent, $1.90 / $1.90 / $1.88, rounded to a documented
  proxy), maintenance $0.10/day, personal rent tax
  15% of rent (personal rent tax, NOT the corporate
  21% — as with the family landlord in the property
  run, whose rent was taxed personally, not at the
  corporate rate), and the mortgage payment where one
  exists.  Cash identity, checked in validation:
    cash = seed - down_payment + rent_total
           - mortgage_paid_total - tax_total
           - maintenance_total
  Rent, tax, mortgage, and maintenance are this layer's
  cash; they are never added to a backbone company,
  family, or government total.
* Individual tenants, one per occupied landlord unit:
  a tenant record is created when a landlord forms and
  again the day after a tenancy ends.  Tenancy duration
  is 30 + int(30 * md5_offset(tenant id)) days (30-59),
  a compressed sim term, documented as such — not a
  real tenancy length.  While active, the tenant pays
  the same $1.90/day rent the landlord receives (one
  flow, both sides recorded, never two incomes); when
  the duration ends the tenant moves out, the unit is
  vacant until the next tenant arrives, and vacant days
  are counted.  If a landlord is sold, its tenant moves
  out the same day.
* Individual travellers as individual records, NOT
  named individuals (a traveller's identity is its
  generated id, origin, destination, and purpose).
  Purposes cycle work, trade, family, tourism, in that
  order, as in the transport run's purpose split.
  Distances use the transport layer's route distances
  where known — the iron town-the grain town 120 km,
  the iron town-the timber town 180 km, the grain town-the timber town
  90 km — and a documented 90 km proxy for any other
  pair (settlement pairs).  Travel time is
  ceil(distance / 60) days at the transport spec's van
  speed of 60 km/day, so original pairs take 2, 3, and
  2 days.  Generation per pair per day is a documented
  md5 rule: md5_offset(pair:day) < 0.20 -> 2 travellers,
  < 0.70 -> 1 traveller, otherwise 0 (mean 0.9/day/
  pair).  Departures per pair per day are capped at 1
  (one vehicle slot, a documented proxy), so a burst
  of 2 queues one traveller; queued travellers depart
  first-in-first-out, and a traveller queued more than
  7 days is cancelled.  Trips run in BOTH directions
  per pair, as in the transport run.  Trip accounting,
  checked in validation:
    generated = delivered + in_transit + queued
                + cancelled

  PERFORMANCE INDEXING (2026-10-25, ten-year pilot
  gate fix — NO rule change within the tested range).
  The pre-fix _advance_travellers re-sorted the ENTIRE
  traveller dict for every directed pair, every day
  (at 180 days: 161.1/242.6 s profiled, 99,997
  sorted() calls), because delivered/cancelled
  travellers were never removed.  This layer now keeps
  one FIFO queue per directed pair: generation appends
  to the pair's queue, departures pop from its head,
  and delivered/cancelled travellers are FORWARD-
  ARCHIVED out of the active dict into counts (forward
  pruning only, explicitly NOT rollback).  Totals are
  computed from active travellers plus archived counts,
  so generated = delivered + in_transit + queued +
  cancelled still holds exactly, and the destination
  service-demand index is computed from an archived
  delivered-by-destination count, not a rescan.
  CONSEQUENCE, STATED PLAINLY: after archiving, an
  individual delivered/cancelled traveller record is
  NO LONGER individually retrievable from
  self.travellers (only its aggregate counts survive:
  status totals, purpose totals, delivered-by-pair and
  delivered-by-destination counts).  Active travellers
  (queued / in_transit) remain individual records.
  ORDER NOTE: the pre-fix code sorted queued
  travellers by traveller_id string, which coincides
  with generated order only while ids stay below
  10000 (zero-padded 4 digits); beyond that, string
  order diverges from generated order.  This fix
  implements the documented FIFO-by-generated-order
  rule, so a 75-day run (995 travellers, all ids
  < 10000) is identical to the cent/count, while a
  very long run's per-traveller departure order
  follows generated order rather than the old string
  sort.  No generation rate, purpose cycle, travel
  time, departure cap, or cancellation rule is changed.
* Distress / closure: a landlord whose cash is negative
  for 10 consecutive days is sold (status "sold", unit
  sold, tenant moved out, no further flows).  In the
  run every landlord nets positive daily (rent $1.90
  minus tax $0.285 minus maintenance $0.10 minus, in
  the iron town only, mortgage $1.00 = $0.515-$1.515/day),
  so sale is proved in tests only, not from a run
  sale — stated plainly in the run summary.

BINDING EFFECTS — LAYER INDICES, NEVER BACKBONE WRITES
--------------------------------------------------------
Individualisation changes three layer indices, never a
backbone total:

* Housing: layer vacant units per town =
  max(0, vacant_proxy - rented_units), where
  vacant_proxy = (population * 0.27) * 0.124 — the
  housing run's stock ratio (7,348 units for 27,000
  people, about 0.27 per person) times its end vacancy
  (about 12.4%).  Each operating pop landlord unit is
  one rented unit, so rented units lower layer vacancy
  by one each.  This is a layer index, NOT a backbone
  housing-stock write, and it is never summed with
  family-landlord or landlord-company units.
* Transport: layer destination service-demand index per
  town = 1.0 + min(0.20, 0.005 * arrivals_in_town),
  where arrivals are individual-traveller deliveries.
  This is a layer index, distinct from the backbone
  transport layer's visitor factor, and is NEVER added
  to it — the same arrival is never counted twice.
* Tenancy: vacant landlord days reduce rent collected
  (a vacant unit earns $0.00 that day), so tenant
  turnover measurably lowers landlord income in-run.

ACCOUNTING BOUNDARY (read this before claiming more)
------------------------------------------------------
Pop landlord cash, rent, tax, mortgages, tenant records,
traveller records, and the three layer indices are THIS
layer's ledgers, seeded as documented primitives (like
the hospital, school, lab, and organisation seeds).
They are never added to backbone totals, and backbone
ledgers are never mutated: town population is READ,
never written; individual travellers are never summed
with backbone transport passengers; pop landlords are
never summed with family landlords or landlord
companies; tenants are never summed with aggregate pop
households.  Individuals are records by town / type
with generated ids only — no real person names, no
family names, and no company names are used.

No real LLM call, no voting, no god-mode interventions
in this run, no rollback, no second country (the first entry
only).  Determinism: hashlib.md5, never Python hash(),
for every threshold and timing.
"""

from __future__ import annotations
from world_sim.neutral_gen import (
    TOWN_GRAIN,
    TOWN_IRON,
    TOWN_TIMBER,
)

import hashlib
from collections import deque
from dataclasses import dataclass, field
from itertools import combinations
from math import ceil
from typing import Dict, List, Optional, Tuple

from world_sim.innovation import InnovationWorld
from world_sim.services import TOWNS, TOWN_POPULATION

SEED_CASH = 1000.0
PURCHASE_PRICE = 500.0
MORTGAGE_SHARE = 0.80
MORTGAGE_PAYMENT = 1.00
RENT_PER_DAY = 1.90
MAINTENANCE_PER_DAY = 0.10
PERSONAL_RENT_TAX_RATE = 0.15
DISTRESS_GRACE_DAYS = 10
DEPARTURES_PER_PAIR_PER_DAY = 1
QUEUE_CANCEL_DAYS = 7
VAN_SPEED_KM_PER_DAY = 60.0
PURPOSES = ("work", "trade", "family", "tourism")
DISTANCES = {
    tuple(sorted((TOWN_IRON, TOWN_GRAIN))): 120.0,
    tuple(sorted((TOWN_IRON, TOWN_TIMBER))): 180.0,
    tuple(sorted((TOWN_GRAIN, TOWN_TIMBER))): 90.0,
}
DEFAULT_DISTANCE = 90.0
STOCK_PER_PERSON = 0.27
VACANCY_RATE_PROXY = 0.124


def clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))


def md5_offset(key: str) -> float:
    digest = hashlib.md5(key.encode("utf-8")).hexdigest()
    return int(digest[:8], 16) / 0xFFFFFFFF


@dataclass
class PopLandlord:
    landlord_id: str
    town: str
    status: str = "operating"  # operating | sold
    formed_day: Optional[int] = None
    sold_day: Optional[int] = None
    unit_id: str = ""
    purchase_price: float = PURCHASE_PRICE
    mortgage_initial: float = 0.0
    mortgage_balance: float = 0.0
    mortgage_rate: float = 0.0
    down_payment: float = PURCHASE_PRICE
    seed: float = SEED_CASH
    cash: float = 0.0
    rent_total: float = 0.0
    mortgage_paid_total: float = 0.0
    tax_total: float = 0.0
    maintenance_total: float = 0.0
    vacant_days: int = 0
    distress_days: int = 0
    tenant_id: Optional[str] = None

    def cash_identity_ok(self, tol: float = 0.01) -> bool:
        expected = (self.seed - self.down_payment + self.rent_total
                    - self.mortgage_paid_total - self.tax_total
                    - self.maintenance_total)
        return abs(self.cash - expected) <= tol


@dataclass
class Tenant:
    tenant_id: str
    landlord_id: str
    town: str
    status: str = "active"  # active | moved
    started_day: Optional[int] = None
    moved_day: Optional[int] = None
    duration_days: int = 30
    tenancy_days: int = 0
    rent_paid_total: float = 0.0


@dataclass
class Traveller:
    traveller_id: str
    origin: str
    destination: str
    purpose: str
    status: str = "queued"  # queued | in_transit | delivered | cancelled
    generated_day: Optional[int] = None
    queued_since_day: Optional[int] = None
    departure_day: Optional[int] = None
    arrival_day: Optional[int] = None
    delivered_day: Optional[int] = None
    travel_days: int = 2


class IndividualisationWorld:
    """InnovationWorld + pop landlords, tenants, individual travellers."""

    def __init__(self, seed: int = 20261024, countries=None):
        self.seed = seed
        self.day = 0
        self.base = InnovationWorld(seed=seed, countries=countries)
        self.cw = self.base.cw
        self.events: List[str] = []
        self.landlords: Dict[str, PopLandlord] = {}
        self.tenants: Dict[str, Tenant] = {}
        # Active travellers ONLY (queued / in_transit, plus any
        # record inserted directly with another status).  Delivered
        # and cancelled travellers are forward-archived into the
        # counts below (see the header note); they are not kept here.
        self.travellers: Dict[str, Traveller] = {}
        # FIFO queue per directed pair (origin, destination), in
        # generated order.  Generation appends; departures pop the
        # head.  _traveller_queued_ids is the membership set for
        # the queues, so a directly-inserted queued record (tests
        # do this) can be synced into its pair's queue once.
        self._traveller_queues: Dict[Tuple[str, str], deque] = {}
        self._traveller_queued_ids: set = set()
        self._archived_delivered: int = 0
        self._archived_cancelled: int = 0
        self._archived_purpose: Dict[str, int] = {p: 0 for p in PURPOSES}
        self._delivered_by_destination: Dict[str, int] = {}
        self._delivered_by_pair: Dict[Tuple[str, str], int] = {}
        self._counter = 0
        self._tenant_counter = 0
        self._traveller_counter = 0
        self._first_events: set = set()
        self._landlord_targets: Dict[str, int] = {}
        self.service_index_by_town: Dict[str, float] = {}
        self.vacant_layer_by_town: Dict[str, float] = {}

    def _event_once(self, key: str, text: str) -> None:
        if key not in self._first_events:
            self._first_events.add(key)
            self.events.append(text)

    # -- places / read-only backbone reads ---------------------------
    def places(self) -> List[str]:
        try:
            return list(self.base.places())
        except Exception:
            return list(TOWNS)

    def _place_population(self, town: str) -> float:
        try:
            return float(self.base._place_population(town))
        except Exception:
            return float(TOWN_POPULATION.get(town, 0.0))

    # -- landlords / tenants ------------------------------------------
    def _landlord_target(self, town: str) -> int:
        if town not in self._landlord_targets:
            pop = self._place_population(town)
            self._landlord_targets[town] = max(1, int(pop // 4000))
        return self._landlord_targets[town]

    def _new_tenant(self, landlord: PopLandlord) -> Tenant:
        self._tenant_counter += 1
        tenant_id = f"tenant_{self._tenant_counter:04d}"
        tenant = Tenant(
            tenant_id=tenant_id, landlord_id=landlord.landlord_id,
            town=landlord.town, started_day=self.day,
            duration_days=30 + int(30 * md5_offset(tenant_id)))
        self.tenants[tenant_id] = tenant
        landlord.tenant_id = tenant_id
        return tenant

    def _move_out(self, tenant: Tenant) -> None:
        tenant.status = "moved"
        tenant.moved_day = self.day
        landlord = self.landlords.get(tenant.landlord_id)
        if landlord is not None and landlord.tenant_id == tenant.tenant_id:
            landlord.tenant_id = None

    def _form_landlord(self, town: str) -> PopLandlord:
        self._counter += 1
        landlord_id = f"landlord_{self._counter:04d}"
        mortgage = 0.0
        rate = 0.0
        if town == TOWN_IRON:
            mortgage = PURCHASE_PRICE * MORTGAGE_SHARE
            rate = 0.03 + 0.04 * md5_offset(landlord_id)
        down = PURCHASE_PRICE - mortgage
        landlord = PopLandlord(
            landlord_id=landlord_id, town=town, formed_day=self.day,
            unit_id=f"unit_{landlord_id}", mortgage_initial=mortgage,
            mortgage_balance=mortgage, mortgage_rate=rate,
            down_payment=down, cash=SEED_CASH - down)
        self.landlords[landlord_id] = landlord
        self._new_tenant(landlord)
        self._event_once(
            f"landlord_{town}",
            f"Day {self.day}: first pop landlord in {town} "
            f"(mortgage ${mortgage:,.2f})")
        return landlord

    def _advance_landlord(self, landlord: PopLandlord) -> None:
        if landlord.status != "operating":
            return
        tenant = self.tenants.get(landlord.tenant_id) if landlord.tenant_id else None
        if tenant is None:
            # Vacant unit: the day is counted vacant, a new tenant
            # arrives today but starts paying rent tomorrow, so no
            # rent is charged for a vacant day.
            landlord.vacant_days += 1
            tenant = self._new_tenant(landlord)
            if landlord.cash < 0:
                landlord.distress_days += 1
            else:
                landlord.distress_days = 0
            return
        if tenant.status == "active":
            rent = RENT_PER_DAY
            tax = rent * PERSONAL_RENT_TAX_RATE
            landlord.rent_total += rent
            landlord.tax_total += tax
            landlord.maintenance_total += MAINTENANCE_PER_DAY
            tenant.rent_paid_total += rent
            tenant.tenancy_days += 1
            payment = 0.0
            if landlord.mortgage_balance > 0:
                interest = landlord.mortgage_balance * landlord.mortgage_rate / 360.0
                payment = min(MORTGAGE_PAYMENT,
                              landlord.mortgage_balance + interest)
                landlord.mortgage_balance -= (payment - interest)
                landlord.mortgage_paid_total += payment
            landlord.cash += rent - tax - MAINTENANCE_PER_DAY - payment
            if tenant.tenancy_days >= tenant.duration_days:
                self._move_out(tenant)
        if landlord.cash < 0:
            landlord.distress_days += 1
        else:
            landlord.distress_days = 0
        if landlord.distress_days >= DISTRESS_GRACE_DAYS:
            landlord.status = "sold"
            landlord.sold_day = self.day
            if landlord.tenant_id:
                tenant2 = self.tenants.get(landlord.tenant_id)
                if tenant2 is not None and tenant2.status == "active":
                    self._move_out(tenant2)
            self.events.append(
                f"Day {self.day}: pop landlord sold in {landlord.town} "
                f"(distress: cash negative 10 consecutive days)")

    # -- travellers ------------------------------------------------------
    def _pair_distance(self, origin: str, destination: str) -> float:
        return DISTANCES.get(tuple(sorted((origin, destination))),
                             DEFAULT_DISTANCE)

    def _generate_travellers(self) -> None:
        # Both directions per pair: a town pair has trips each way,
        # as in the transport run (all 3 town pairs, both directions).
        # Without this, trips would only flow alphabetically forward
        # and the alphabetically first town would never receive.
        places = sorted(self.places())
        for first, second in combinations(places, 2):
            for origin, destination in ((first, second), (second, first)):
                offset = md5_offset(
                    f"traveller:{origin}:{destination}:{self.day}")
                count = 2 if offset < 0.20 else (1 if offset < 0.70 else 0)
                for _ in range(count):
                    self._traveller_counter += 1
                    purpose = PURPOSES[self._traveller_counter % len(PURPOSES)]
                    distance = self._pair_distance(origin, destination)
                    traveller = Traveller(
                        traveller_id=f"trav_{self._traveller_counter:04d}",
                        origin=origin, destination=destination,
                        purpose=purpose,
                        generated_day=self.day, queued_since_day=self.day,
                        travel_days=ceil(distance / VAN_SPEED_KM_PER_DAY))
                    self.travellers[traveller.traveller_id] = traveller
                    queue = self._traveller_queues.setdefault(
                        (origin, destination), deque())
                    queue.append(traveller)
                    self._traveller_queued_ids.add(traveller.traveller_id)

    @staticmethod
    def _traveller_sort_key(traveller: Traveller):
        """FIFO order: generated day, then the numeric part of
        the generated id (which is the generation counter,
        monotonic in generated order).  A non-numeric id sorts
        last, after numeric ids.  Queued-since day is NOT the
        sort key: for generated travellers it equals generated
        day, and for a directly-inserted record it must not let
        an old queued record jump ahead of an earlier-generated
        record that occupies the pair's departure slot (the
        existing cancellation test covers exactly that case)."""
        try:
            num = int(traveller.traveller_id.rsplit("_", 1)[-1])
        except (ValueError, IndexError):
            num = 10 ** 12
        return (traveller.generated_day or 0, num, traveller.traveller_id)

    def _sync_traveller_queues(self) -> None:
        """Sync any queued record that is in the active dict but
        not yet in its pair's queue (only records inserted
        directly, bypassing generation, e.g. in tests).  Normal
        generated travellers are already queued, so this pass
        only inserts the unsynced ones, in FIFO order, into
        their (small, bounded) pair queues.  It scans the active
        dict once — active travellers are only queued /
        in_transit, so this is bounded, unlike the pre-fix
        per-pair re-sort of the ever-growing full dict."""
        for traveller in list(self.travellers.values()):
            if traveller.status == "queued":
                if traveller.traveller_id in self._traveller_queued_ids:
                    continue
                queue = self._traveller_queues.setdefault(
                    (traveller.origin, traveller.destination), deque())
                key = self._traveller_sort_key(traveller)
                idx = len(queue)
                for i, existing in enumerate(queue):
                    if self._traveller_sort_key(existing) > key:
                        idx = i
                        break
                queue.insert(idx, traveller)
                self._traveller_queued_ids.add(traveller.traveller_id)
            elif traveller.traveller_id in self._traveller_queued_ids:
                queue = self._traveller_queues.get(
                    (traveller.origin, traveller.destination))
                if queue is not None:
                    try:
                        queue.remove(traveller)
                    except ValueError:
                        pass
                self._traveller_queued_ids.discard(traveller.traveller_id)

    def _archive_traveller(self, traveller: Traveller) -> None:
        """Forward-archive a delivered/cancelled traveller out of
        the active dict into counts.  Forward pruning only, NOT
        rollback: the aggregate counts are never removed, and
        the traveller's individual record is no longer
        retrievable after this (see the header note)."""
        if traveller.status == "delivered":
            self._archived_delivered += 1
            self._delivered_by_destination[traveller.destination] = (
                self._delivered_by_destination.get(traveller.destination, 0) + 1)
            pair = (traveller.origin, traveller.destination)
            self._delivered_by_pair[pair] = self._delivered_by_pair.get(pair, 0) + 1
        elif traveller.status == "cancelled":
            self._archived_cancelled += 1
        self._archived_purpose[traveller.purpose] = (
            self._archived_purpose.get(traveller.purpose, 0) + 1)
        self.travellers.pop(traveller.traveller_id, None)

    def delivered_by_pair_counts(self) -> Dict[Tuple[str, str], int]:
        """Delivered travellers per directed pair, archived plus
        any still-active delivered record (directly inserted)."""
        out = dict(self._delivered_by_pair)
        for traveller in self.travellers.values():
            if traveller.status == "delivered":
                pair = (traveller.origin, traveller.destination)
                out[pair] = out.get(pair, 0) + 1
        return out

    def _advance_travellers(self) -> None:
        # Arrivals first, so a delivered traveller frees nothing else
        # (departures are per-pair slots, not a shared pool).
        # Arriving travellers are archived immediately into counts.
        self._sync_traveller_queues()
        for traveller in list(self.travellers.values()):
            if (traveller.status == "in_transit"
                    and traveller.arrival_day is not None
                    and traveller.arrival_day <= self.day):
                traveller.status = "delivered"
                traveller.delivered_day = self.day
                self._archive_traveller(traveller)
        # Departures: one slot per directed pair per day, FIFO by
        # generated order (pop from the pair queue's head).  Both
        # directions must be served, or reverse-direction
        # travellers would queue forever and then cancel — the
        # same one-direction bug generation had.
        places = sorted(self.places())
        for first, second in combinations(places, 2):
            for origin, destination in ((first, second), (second, first)):
                queue = self._traveller_queues.get((origin, destination))
                if not queue:
                    continue
                for _ in range(DEPARTURES_PER_PAIR_PER_DAY):
                    if not queue:
                        break
                    traveller = queue[0]
                    if traveller.status != "queued":
                        # Stale queue entry (status changed directly).
                        queue.popleft()
                        self._traveller_queued_ids.discard(traveller.traveller_id)
                        continue
                    queue.popleft()
                    self._traveller_queued_ids.discard(traveller.traveller_id)
                    traveller.status = "in_transit"
                    traveller.departure_day = self.day
                    traveller.arrival_day = self.day + traveller.travel_days
        # Cancellations: queued more than 7 days.  Queues are
        # bounded (departures + the 7-day cap), so scanning them
        # is bounded, unlike scanning the full traveller dict.
        for queue in list(self._traveller_queues.values()):
            for traveller in list(queue):
                if (traveller.status == "queued"
                        and traveller.queued_since_day is not None
                        and self.day - traveller.queued_since_day > QUEUE_CANCEL_DAYS):
                    traveller.status = "cancelled"
                    try:
                        queue.remove(traveller)
                    except ValueError:
                        pass
                    self._traveller_queued_ids.discard(traveller.traveller_id)
                    self._archive_traveller(traveller)

    # -- layer indices ---------------------------------------------------
    def _update_indices(self) -> None:
        # Delivered arrivals are the archived delivered-by-
        # destination count, plus any still-active delivered
        # record (directly inserted, not yet archived).  This
        # replaces the pre-fix rescan of every traveller ever
        # generated, which grew with run age.
        arrivals: Dict[str, int] = dict(self._delivered_by_destination)
        for traveller in self.travellers.values():
            if traveller.status == "delivered":
                arrivals[traveller.destination] = arrivals.get(
                    traveller.destination, 0) + 1
        for town in self.places():
            self.service_index_by_town[town] = round(
                1.0 + min(0.20, 0.005 * arrivals.get(town, 0)), 4)
            rented = sum(1 for l in self.landlords.values()
                         if l.town == town and l.status == "operating")
            vacant_proxy = self._place_population(town) * STOCK_PER_PERSON * VACANCY_RATE_PROXY
            self.vacant_layer_by_town[town] = round(
                max(0.0, vacant_proxy - rented), 2)

    # -- step / run ------------------------------------------------------
    def step(self) -> None:
        self.base.step()
        self.day = self.base.day
        # Landlords: at most one new landlord per town per day, to target.
        for town in self.places():
            operating = sum(1 for l in self.landlords.values()
                            if l.town == town and l.status == "operating")
            if operating < self._landlord_target(town):
                self._form_landlord(town)
        for landlord in list(self.landlords.values()):
            self._advance_landlord(landlord)
        self._generate_travellers()
        self._advance_travellers()
        self._update_indices()

    def run(self, days: int) -> "IndividualisationWorld":
        for _ in range(days):
            self.step()
        return self

    # -- totals / validation ----------------------------------------------
    def operating_landlords(self) -> List[PopLandlord]:
        return [l for l in self.landlords.values() if l.status == "operating"]

    def totals(self) -> Dict[str, float]:
        out: Dict[str, float] = {}
        ops = self.operating_landlords()
        out["landlords_formed"] = float(len(self.landlords))
        out["landlords_operating"] = float(len(ops))
        out["landlords_sold"] = float(sum(
            1 for l in self.landlords.values() if l.status == "sold"))
        out["landlord_rent_total"] = float(sum(
            l.rent_total for l in self.landlords.values()))
        out["landlord_tax_total"] = float(sum(
            l.tax_total for l in self.landlords.values()))
        out["landlord_mortgage_paid"] = float(sum(
            l.mortgage_paid_total for l in self.landlords.values()))
        out["landlord_mortgage_balance"] = float(sum(
            l.mortgage_balance for l in self.landlords.values()))
        out["landlord_cash_total"] = float(sum(l.cash for l in ops))
        out["landlord_vacant_days"] = float(sum(
            l.vacant_days for l in self.landlords.values()))
        out["tenants_total"] = float(len(self.tenants))
        out["tenants_active"] = float(sum(
            1 for t in self.tenants.values() if t.status == "active"))
        out["tenants_moved"] = float(sum(
            1 for t in self.tenants.values() if t.status == "moved"))
        out["tenant_rent_total"] = float(sum(
            t.rent_paid_total for t in self.tenants.values()))
        # Totals are active travellers plus forward-archived
        # counts: generated = active + archived delivered +
        # archived cancelled, and no archived traveller is ever
        # counted twice (archived records are out of the dict).
        active = list(self.travellers.values())
        out["travellers_generated"] = float(
            len(active) + self._archived_delivered + self._archived_cancelled)
        for status in ("queued", "in_transit", "delivered", "cancelled"):
            count = sum(1 for t in active if t.status == status)
            if status == "delivered":
                count += self._archived_delivered
            elif status == "cancelled":
                count += self._archived_cancelled
            out[f"travellers_{status}"] = float(count)
        for purpose in PURPOSES:
            out[f"travellers_{purpose}"] = float(
                sum(1 for t in active if t.purpose == purpose)
                + self._archived_purpose.get(purpose, 0))
        return out

    def validate(self):
        checks: List[str] = []
        gaps: List[str] = []
        try:
            passed, base_checks, base_gaps = self.base.validate()
        except Exception as exc:
            passed, base_checks, base_gaps = False, [], [f"base validate: {exc}"]
        checks.extend(base_checks)
        gaps.extend(base_gaps)
        for landlord in self.landlords.values():
            if not landlord.cash_identity_ok():
                gaps.append(f"landlord {landlord.landlord_id} ({landlord.town}): "
                            f"cash ${landlord.cash:,.2f} breaks identity")
        tot = self.totals()
        accounted = (tot["travellers_delivered"] + tot["travellers_in_transit"]
                     + tot["travellers_queued"] + tot["travellers_cancelled"])
        if tot["travellers_generated"] != accounted:
            gaps.append(f"travellers generated {tot['travellers_generated']:.0f} "
                        f"!= accounted {accounted:.0f}")
        if abs(tot["landlord_rent_total"] - tot["tenant_rent_total"]) > 0.01:
            gaps.append(f"landlord rent ${tot['landlord_rent_total']:,.2f} != "
                        f"tenant rent ${tot['tenant_rent_total']:,.2f}")
        tenants_accounted = tot["tenants_active"] + tot["tenants_moved"]
        if tot["tenants_total"] != tenants_accounted:
            gaps.append(f"tenants {tot['tenants_total']:.0f} != accounted "
                        f"{tenants_accounted:.0f}")
        for town, index in self.service_index_by_town.items():
            if not (1.0 <= index <= 1.20):
                gaps.append(f"service index {town} {index} outside [1.0, 1.20]")
        checks.append(
            f"individualisation: {tot['landlords_operating']:.0f} operating "
            f"pop landlords, {tot['tenants_active']:.0f} active tenants, "
            f"{tot['travellers_delivered']:.0f} individual travellers delivered "
            f"of {tot['travellers_generated']:.0f} generated, "
            f"${tot['landlord_rent_total']:,.2f} pop landlord rent")
        return passed and not gaps, checks, gaps

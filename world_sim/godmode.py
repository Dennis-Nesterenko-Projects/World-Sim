"""God-mode operator interventions for World-Sim, on top of the
central bank backbone (which sits on demographics / reporting /
corruption / expansion / media / transport / property /
insurance / housing / families / companies).

WHAT WAS MISSING, AND WHAT THIS ADDS
--------------------------------------
Until now there was no operator API at all: every change in
a run was organic (a formation, a permit decision, a
policy change by faction influence, a corruption payment).
Dennis's original god-mode examples were a storm in one
town while the rest of the region is cloudless, and
spawning an enormous tungsten cube in a country.  Those
examples are instances, not the whole API: this layer
generalises them into a small, validated operator API
whose interventions change state at a chosen day, town,
and target, after which the simulation runs organically
from the forced state.  A forced action never scripts
its downstream cascade, and it is never counted as an
organic formation, failure, or decision.

INTERVENTIONS (general, not a preset list)
------------------------------------------
1. weather: force weather in ONE town only, for a
   documented duration and severity (0..1).  Kinds:
   clear, storm, drought, flood.  The weather state is
   town-scoped by construction: other towns keep their
   own weather (clear in this build unless separately
   forced).  Immediate, real backbone effect on the
   forced day: a storm reduces the town's housing stock
   condition by 0.05 * severity (clamped at 0.10, the
   housing floor), which feeds organically into the
   next day's effective rent (rent * (0.5 + 0.5 *
   condition)) and into the housing service-demand
   factor; it also creates debris stock in that town
   (100 tonnes * severity).  Reported (not wired into
   backbone multipliers, stated plainly) daily factors
   while a storm is active: construction factor
   1 - 0.30 * severity, transport factor 1 - 0.20 *
   severity, utility-demand factor 1 + 0.25 * severity.
   Drought and flood use the same condition/debris
   mechanism with smaller condition hits (0.02 and
   0.03 * severity) and no debris for drought.  Wiring
   these factors into backbone construction/transport
   multipliers would silently rewrite backbone ledgers
   that validate on their own identities, so the factors
   are measured in this layer and the wired effect is
   the housing-condition channel, which is real.
2. spawn_object: spawn a physical object in a town.
   Parameters are material, side length in metres, and
   town.  Volume = side^3, mass = volume * density
   (documented densities below), mass in tonnes =
   mass_kg / 1000.  The object is a real stock in this
   layer's ledger (location, mass, site area = side^2),
   and it creates hauling demand: loads = ceil(mass
   tonnes / 20 tonnes per truckload, model parameter).
   Spawned matter is a spawn primitive: it is not
   purchased from any backbone cash, and it is not
   counted as backbone construction material, so it
   cannot silently feed the shared materials stock.
   Hauling is proved in tests (haul loads, status
   becomes hauled when loads reach zero); in the run
   the cube is spawned and its hauling demand is
   reported, but no hauling actually moves it — that
   is a caveat, not a claim.
3. transfer: move cash between two backbone companies
   in the registry (donor and recipient entity ids,
   amount > 0, donor cash >= amount).  Donor cash falls
   by the amount, recipient cash rises by the amount,
   so total registry cash is unchanged and no cash is
   created.  A transfer to/from a company that does not
   exist, or for more cash than the donor holds, is
   rejected with ValueError and logged as rejected,
   not applied.
4. force_policy: set one policy value on one existing
   government (government id, policy key already in
   that government's policies, new value in [0, 2]).
   The old and new values are recorded; downstream
   effects run organically through the backbone's own
   permit/policy scoring on later days.  This is a
   forced decision, not a faction-influence change,
   and it is logged separately from organic policy
   changes.
5. spawn_facility: create a facility in a town, paid
   for from the operator fund (see below), with a
   documented staff count and capacity = staff * 5.
   The facility is a godmode-layer ledger record, NOT
   a backbone operation, so it is never counted in the
   backbone operations total — forced vs organic
   separation by construction.  Staff is a ledger
   count, not a draw on the backbone labour pool
   (which would break backbone employment identities).
6. remove_facility: remove a previously spawned
   facility (status operating -> removed, staff
   released in the ledger).  No cash refund: the spawn
   cost is sunk, documented.

OPERATOR FUND (documented primitive)
------------------------------------
The operator fund is seeded at $10,000, like the central
bank's $20,000 reserves seed and the expansion layer's
$5,000 settlement seed: it is not backbone cash, is
never counted in any backbone total, and is only spent
through documented facility spawns.  Identity,
validated exactly: fund = seed - sum(spawn costs).
Facility spawns that would exceed the fund are
rejected, not overdrawn.

VALIDATION AND SEPARATION
-------------------------
Every intervention is validated before it is applied
(known town or settlement, known kind, parameters in
range, known target company/government/facility, donor
solvency, fund solvency); a rejected intervention is
recorded in rejected_interventions and never applied.
Applied interventions go in interventions (the audit
trail: day, town, kind, target, parameters, immediate
state change).  Forced totals are reported separately
from organic totals: backbone operations, formations,
and decisions are the backbone's own counts, and
godmode facilities/objects/weather are this layer's
counts.  Nothing forced is added to a backbone total.

No real LLM call, no voting, no rollback / branch-
restore (god-mode forces forward; it never restores
history), no second country (the first entry only, towns and
settlements from the backbone).  Town names in this
module come from the backbone (TOWNS) and from
settlement objects at runtime, never from a hardcoded
list of interventions.  Deterministic: no random draws
in this layer at all; ordering choices are deterministic
sorts, and any timing offset uses md5, never Python
hash().
"""

from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from world_sim.central_bank import CentralBankWorld
from world_sim.services import TOWNS

# --- documented model parameters -----------------------------------
OPERATOR_FUND_SEED = 10000.0
TRUCKLOAD_TONNES = 20.0
STORM_CONDITION_HIT = 0.05
FLOOD_CONDITION_HIT = 0.03
DROUGHT_CONDITION_HIT = 0.02
HOUSING_CONDITION_FLOOR = 0.10
DEBRIS_TONNES_PER_SEVERITY = 100.0
FACILITY_CAPACITY_PER_STAFF = 5.0
POLICY_MIN = 0.0
POLICY_MAX = 2.0

WEATHER_KINDS = ("clear", "storm", "drought", "flood")
INTERVENTION_KINDS = ("weather", "spawn_object", "transfer",
                      "force_policy", "spawn_facility", "remove_facility",
                      "force_field_event")

# Density in kg per cubic metre (model parameters, documented).
MATERIAL_DENSITY_KG_M3 = {
    "tungsten": 19250.0,
    "steel": 7850.0,
    "stone": 2700.0,
    "wood": 700.0,
    "generic": 1000.0,
}






def object_mass_tonnes(material: str, side_m: float) -> float:
    """Mass in tonnes for a cube of side side_m of material."""
    if material not in MATERIAL_DENSITY_KG_M3:
        raise ValueError(f"unknown material: {material!r}")
    if side_m <= 0:
        raise ValueError("side_m must be > 0")
    volume_m3 = side_m ** 3
    return volume_m3 * MATERIAL_DENSITY_KG_M3[material] / 1000.0


def hauling_loads(mass_tonnes: float) -> int:
    """Truckloads needed at TRUCKLOAD_TONNES per load."""
    if mass_tonnes <= 0:
        return 0
    return int(math.ceil(mass_tonnes / TRUCKLOAD_TONNES))


@dataclass
class Intervention:
    intervention_id: str
    day: int
    kind: str
    town: str
    target: str
    params: Dict = field(default_factory=dict)
    immediate_change: str = ""
    status: str = "applied"  # applied | rejected


@dataclass
class SpawnedObject:
    object_id: str
    material: str
    side_m: float
    town: str
    day: int
    volume_m3: float = 0.0
    mass_tonnes: float = 0.0
    site_area_m2: float = 0.0
    loads_total: int = 0
    loads_remaining: int = 0
    status: str = "stored"  # stored | hauling | hauled

    def haul(self, loads: int) -> int:
        """Move loads towards hauled; returns loads actually moved."""
        if loads <= 0:
            raise ValueError("loads must be > 0")
        moved = min(loads, self.loads_remaining)
        self.loads_remaining -= moved
        self.status = ("hauled" if self.loads_remaining == 0
                       else "hauling")
        return moved


@dataclass
class SpawnedFacility:
    facility_id: str
    kind: str
    town: str
    day: int
    staff: float = 0.0
    cost: float = 0.0
    capacity: float = 0.0
    status: str = "operating"  # operating | removed


@dataclass
class WeatherState:
    town: str
    kind: str
    severity: float
    days_remaining: int
    started_day: int


class GodModeWorld:
    """CentralBankWorld + a validated operator intervention API."""

    def __init__(self, seed: int = 20261024, countries=None):
        self.seed = seed
        self.day = 0
        self.base = CentralBankWorld(seed=seed, countries=countries)
        # Backbone aliases, same pattern as earlier layers.
        self.cb_world = self.base
        self.demo = self.base.demo
        self.exp = self.base.exp
        self.media = self.base.media
        self.trans = self.base.trans
        self.prop = self.base.prop
        self.ins = self.base.ins
        self.housing = self.base.housing
        self.fam = self.base.fam
        self.comp = self.base.comp
        self.cw = self.base.cw
        self.svc = self.base.svc
        self.gov = self.base.gov
        self.inst = self.base.inst
        self.registry = self.base.registry
        self.families = self.base.families
        self.cohorts = self.base.cohorts
        self.events: List[str] = []
        self.operator_fund = OPERATOR_FUND_SEED
        self.interventions: List[Intervention] = []
        self.rejected_interventions: List[Intervention] = []
        self.spawned_objects: Dict[str, SpawnedObject] = {}
        self.spawned_facilities: Dict[str, SpawnedFacility] = {}
        self.active_weather: Dict[str, WeatherState] = {}
        self.weather_history: List[Dict] = []
        self.debris_tonnes: Dict[str, float] = {}
        self.transfer_total: float = 0.0
        self.transfer_count: int = 0
        self._next_id = 1

    # -- validation helpers -------------------------------------------
    def _known_places(self) -> List[str]:
        places = list(TOWNS)
        for settlement in getattr(self.exp, "settlements", []) or []:
            if settlement.name not in places:
                places.append(settlement.name)
        return places

    def _check_town(self, town: str) -> None:
        if town not in self._known_places():
            raise ValueError(f"unknown town/settlement: {town!r}")

    def _next_intervention_id(self, kind: str) -> str:
        ident = f"god_{kind}_{self._next_id:04d}"
        self._next_id += 1
        return ident

    def _record(self, day: int, kind: str, town: str, target: str,
                params: Dict, change: str) -> Intervention:
        inv = Intervention(
            intervention_id=self._next_intervention_id(kind), day=day,
            kind=kind, town=town, target=target, params=dict(params),
            immediate_change=change, status="applied")
        self.interventions.append(inv)
        self.events.append(f"Day {day}: GOD-MODE {kind} in {town}: {change}")
        return inv

    def _reject(self, day: int, kind: str, town: str, target: str,
                params: Dict, reason: str) -> Intervention:
        inv = Intervention(
            intervention_id=self._next_intervention_id(kind), day=day,
            kind=kind, town=town, target=target, params=dict(params),
            immediate_change=f"REJECTED: {reason}", status="rejected")
        self.rejected_interventions.append(inv)
        return inv

    # -- interventions --------------------------------------------------
    def apply_weather(self, town: str, kind: str, severity: float,
                      duration_days: int, day: Optional[int] = None) -> Intervention:
        """LEGACY one-town weather force (Step 5 side-by-side,
        R5-11(d)). Kept until force_field_event's acceptance set
        passes AND this force's tests are migrated — that
        removal condition is NOT met at ship, so both systems
        coexist, labelled, never silently dual."""
        day = self.day if day is None else day
        try:
            self._check_town(town)
            if kind not in WEATHER_KINDS:
                raise ValueError(f"unknown weather kind: {kind!r}")
            if not (0.0 <= severity <= 1.0):
                raise ValueError("severity must be in [0, 1]")
            if not (1 <= duration_days <= 30):
                raise ValueError("duration_days must be in [1, 30]")
        except ValueError as exc:
            return self._reject(day, "weather", town, kind,
                                {"kind": kind, "severity": severity,
                                 "duration_days": duration_days}, str(exc))
        hit = {"storm": STORM_CONDITION_HIT,
               "flood": FLOOD_CONDITION_HIT,
               "drought": DROUGHT_CONDITION_HIT,
               "clear": 0.0}[kind]
        stock = (self.housing.stocks or {}).get(town)
        before = float(stock.condition) if stock is not None else 0.0
        if stock is not None and hit > 0:
            stock.condition = max(HOUSING_CONDITION_FLOOR,
                                  stock.condition - hit * severity)
        after = float(stock.condition) if stock is not None else 0.0
        debris = 0.0
        if kind in ("storm", "flood"):
            debris = DEBRIS_TONNES_PER_SEVERITY * severity
            self.debris_tonnes[town] = self.debris_tonnes.get(town, 0.0) + debris
        self.active_weather[town] = WeatherState(
            town=town, kind=kind, severity=severity,
            days_remaining=duration_days, started_day=day)
        change = (f"{kind} severity {severity:.2f} for {duration_days} "
                  f"days; housing condition {before:.2f} -> {after:.2f}; "
                  f"debris +{debris:.1f} tonnes")
        return self._record(day, "weather", town, kind,
                            {"kind": kind, "severity": severity,
                             "duration_days": duration_days}, change)

    def force_field_event(self, kind: str, day: Optional[int] = None,
                          **params) -> Intervention:
        """Step 5 (R5-11(d)): field-event forcing through the
        shared disaster machinery. Forcing sets STATE, totals
        emerge, never written. A forced hurricane follows model
        physics after release; a forced quake depletes exactly
        the release it claims; a forced terrain raise persists
        as elevation without silently rewriting the mask.
        Kinds: quake (cell, magnitude), hurricane (cell),
        drought (cells, duration_days, severity),
        terrain (cell, delta_m), sea_level (delta_m).
        The DisasterWorld is reached via ``self.disasters``
        (set by the attacher, duck-typed); without one the
        forcing is rejected, labelled, never silently dropped.
        Containment boundary: forcings are labelled player
        actions, never shadow-org caseload items (only Dennis
        can overturn)."""
        day = self.day if day is None else day
        disasters = getattr(self, "disasters", None)
        target = str(params.get("cell", params.get("cells", "")))
        try:
            if disasters is None:
                raise ValueError("no DisasterWorld attached")
            if kind == "quake":
                ev, released = disasters.force_quake(
                    int(params["cell"]), float(params["magnitude"]), day)
                change = (f"forced quake {ev.event_id}: released "
                          f"{released:.3f} stress (before minus after, "
                          f"measured)")
            elif kind == "hurricane":
                ev = disasters.force_hurricane_seed(int(params["cell"]), day)
                change = (f"seeded hurricane {ev.event_id}; follows "
                          f"model physics after release")
            elif kind == "drought":
                ev = disasters.force_drought(
                    params["cells"], int(params.get("duration_days", 30)),
                    float(params.get("severity", 0.5)), day)
                change = f"forced drought {ev.event_id} (record-only in v1)"
            elif kind == "terrain":
                elev = disasters.force_terrain(
                    int(params["cell"]), float(params["delta_m"]), day)
                change = (f"forced terrain to {elev:.1f} m elevation; "
                          f"mask moves only via ocean recompute")
            elif kind == "sea_level":
                level = disasters.force_sea_level(float(params["delta_m"]), day)
                change = f"forced sea level to {level:.4f} m"
            else:
                raise ValueError(f"unknown field-event kind: {kind!r}")
        except (ValueError, KeyError, TypeError) as exc:
            return self._reject(day, "force_field_event", "", target,
                                {"field_kind": kind, **params}, str(exc))
        return self._record(day, "force_field_event", "", target,
                            {"field_kind": kind, **params}, change)

    def apply_spawn_object(self, town: str, material: str, side_m: float,
                           day: Optional[int] = None) -> Intervention:
        day = self.day if day is None else day
        try:
            self._check_town(town)
            mass = object_mass_tonnes(material, side_m)
            if side_m > 100:
                raise ValueError("side_m must be <= 100")
        except ValueError as exc:
            return self._reject(day, "spawn_object", town, material,
                                {"material": material, "side_m": side_m},
                                str(exc))
        object_id = f"obj_{len(self.spawned_objects) + 1:04d}"
        obj = SpawnedObject(
            object_id=object_id, material=material, side_m=side_m,
            town=town, day=day, volume_m3=side_m ** 3,
            mass_tonnes=mass, site_area_m2=side_m ** 2,
            loads_total=hauling_loads(mass),
            loads_remaining=hauling_loads(mass))
        self.spawned_objects[object_id] = obj
        change = (f"spawned {material} cube side {side_m}m in {town}: "
                  f"volume {obj.volume_m3:,.0f} m3, mass "
                  f"{mass:,.0f} tonnes, site {obj.site_area_m2:,.0f} m2, "
                  f"hauling demand {obj.loads_total} loads")
        return self._record(day, "spawn_object", town, object_id,
                            {"material": material, "side_m": side_m,
                             "mass_tonnes": mass}, change)

    def apply_transfer(self, donor_id: str, recipient_id: str,
                       amount: float, day: Optional[int] = None) -> Intervention:
        day = self.day if day is None else day
        companies = getattr(self.registry, "companies", {}) or {}
        donor = companies.get(donor_id)
        recipient = companies.get(recipient_id)
        try:
            if donor is None:
                raise ValueError(f"unknown donor company: {donor_id!r}")
            if recipient is None:
                raise ValueError(f"unknown recipient company: {recipient_id!r}")
            if donor_id == recipient_id:
                raise ValueError("donor and recipient must differ")
            if amount <= 0:
                raise ValueError("amount must be > 0")
            if float(donor.cash) < amount:
                raise ValueError(
                    f"donor cash ${float(donor.cash):,.2f} < "
                    f"transfer ${amount:,.2f}")
        except ValueError as exc:
            return self._reject(day, "transfer",
                                getattr(donor, "town", "") or "",
                                f"{donor_id} -> {recipient_id}",
                                {"amount": amount}, str(exc))
        donor.cash -= amount
        recipient.cash += amount
        self.transfer_total += amount
        self.transfer_count += 1
        change = (f"${amount:,.2f} from {donor.name} ({donor.town}) to "
                  f"{recipient.name} ({recipient.town}); total registry "
                  f"cash unchanged")
        return self._record(day, "transfer", donor.town,
                            f"{donor_id} -> {recipient_id}",
                            {"amount": amount}, change)

    def apply_force_policy(self, government_id: str, policy_key: str,
                           new_value: float,
                           day: Optional[int] = None) -> Intervention:
        day = self.day if day is None else day
        govs = getattr(self.gov, "governments", {}) or {}
        gov = govs.get(government_id)
        try:
            if gov is None:
                raise ValueError(f"unknown government: {government_id!r}")
            if policy_key not in (gov.policies or {}):
                raise ValueError(
                    f"unknown policy key {policy_key!r} for {government_id}")
            if not (POLICY_MIN <= new_value <= POLICY_MAX):
                raise ValueError("new_value must be in [0, 2]")
        except ValueError as exc:
            return self._reject(day, "force_policy", "",
                                f"{government_id}:{policy_key}",
                                {"new_value": new_value}, str(exc))
        old = float(gov.policies[policy_key])
        gov.policies[policy_key] = float(new_value)
        change = (f"{gov.name} policy {policy_key} {old:.2f} -> "
                  f"{new_value:.2f} (forced, not faction influence)")
        return self._record(day, "force_policy",
                            ",".join(gov.towns) if gov.towns else "",
                            f"{government_id}:{policy_key}",
                            {"old": old, "new_value": new_value}, change)

    def apply_spawn_facility(self, town: str, kind: str, staff: float,
                             cost: float,
                             day: Optional[int] = None) -> Intervention:
        day = self.day if day is None else day
        try:
            self._check_town(town)
            if not kind or not isinstance(kind, str):
                raise ValueError("facility kind must be a non-empty string")
            if staff <= 0:
                raise ValueError("staff must be > 0")
            if cost < 0:
                raise ValueError("cost must be >= 0")
            if cost > self.operator_fund:
                raise ValueError(
                    f"operator fund ${self.operator_fund:,.2f} < "
                    f"cost ${cost:,.2f}")
        except ValueError as exc:
            return self._reject(day, "spawn_facility", town, kind,
                                {"staff": staff, "cost": cost}, str(exc))
        facility_id = f"fac_{len(self.spawned_facilities) + 1:04d}"
        facility = SpawnedFacility(
            facility_id=facility_id, kind=kind, town=town, day=day,
            staff=staff, cost=cost,
            capacity=staff * FACILITY_CAPACITY_PER_STAFF)
        self.spawned_facilities[facility_id] = facility
        self.operator_fund -= cost
        change = (f"spawned {kind} facility in {town}: staff {staff:.0f}, "
                  f"capacity {facility.capacity:.0f}, cost "
                  f"${cost:,.2f} from operator fund")
        return self._record(day, "spawn_facility", town, facility_id,
                            {"kind": kind, "staff": staff, "cost": cost},
                            change)

    def apply_remove_facility(self, facility_id: str,
                              day: Optional[int] = None) -> Intervention:
        day = self.day if day is None else day
        facility = self.spawned_facilities.get(facility_id)
        try:
            if facility is None:
                raise ValueError(f"unknown facility: {facility_id!r}")
            if facility.status != "operating":
                raise ValueError(f"facility {facility_id} is not operating")
        except ValueError as exc:
            return self._reject(day, "remove_facility", "", facility_id,
                                {}, str(exc))
        facility.status = "removed"
        change = (f"removed {facility.kind} facility in {facility.town} "
                  f"(staff {facility.staff:.0f} released in ledger; "
                  f"spawn cost sunk, no refund)")
        return self._record(day, "remove_facility", facility.town,
                            facility_id, {}, change)

    def apply(self, kind: str, **kwargs) -> Intervention:
        """Dispatch one intervention by kind (validated, logged)."""
        if kind == "weather":
            return self.apply_weather(**kwargs)
        if kind == "spawn_object":
            return self.apply_spawn_object(**kwargs)
        if kind == "transfer":
            return self.apply_transfer(**kwargs)
        if kind == "force_policy":
            return self.apply_force_policy(**kwargs)
        if kind == "spawn_facility":
            return self.apply_spawn_facility(**kwargs)
        if kind == "remove_facility":
            return self.apply_remove_facility(**kwargs)
        if kind == "force_field_event":
            field_kind = kwargs.pop("field_kind", None)
            if field_kind is None:
                return self._reject(self.day, "force_field_event", "", "", kwargs,
                                    "missing field_kind: apply('force_field_event', field_kind=<kind>, ...)")
            return self.force_field_event(kind=field_kind, **kwargs)
        return self._reject(self.day, kind, "", "", kwargs,
                            f"unknown intervention kind: {kind!r}")

    def haul_object(self, object_id: str, loads: int) -> int:
        """Move hauling loads for a spawned object (ledger only)."""
        obj = self.spawned_objects.get(object_id)
        if obj is None:
            raise ValueError(f"unknown spawned object: {object_id!r}")
        return obj.haul(loads)

    # -- daily step -------------------------------------------------------
    def step(self) -> None:
        self.day = self.base.day + 1
        self.base.step()
        self.day = self.base.day
        # Advance active weather: record one effect row per town
        # per day, then decrement; expiry clears the state but
        # keeps the history (the audit trail).
        for town in list(self.active_weather.keys()):
            state = self.active_weather[town]
            if state.kind == "storm":
                construction_factor = 1.0 - 0.30 * state.severity
                transport_factor = 1.0 - 0.20 * state.severity
                utility_factor = 1.0 + 0.25 * state.severity
            elif state.kind == "flood":
                construction_factor = 1.0 - 0.20 * state.severity
                transport_factor = 1.0 - 0.15 * state.severity
                utility_factor = 1.0 + 0.15 * state.severity
            elif state.kind == "drought":
                construction_factor = 1.0 - 0.05 * state.severity
                transport_factor = 1.0
                utility_factor = 1.0 + 0.10 * state.severity
            else:
                construction_factor = transport_factor = utility_factor = 1.0
            self.weather_history.append({
                "day": self.day, "town": town, "kind": state.kind,
                "severity": state.severity,
                "construction_factor": construction_factor,
                "transport_factor": transport_factor,
                "utility_factor": utility_factor,
                "debris_tonnes": self.debris_tonnes.get(town, 0.0),
            })
            state.days_remaining -= 1
            if state.days_remaining <= 0:
                del self.active_weather[town]

    def run(self, days: int) -> "GodModeWorld":
        for _ in range(days):
            self.step()
        return self

    # -- totals -----------------------------------------------------------
    @property
    def total_spawned_mass_tonnes(self) -> float:
        return sum(o.mass_tonnes for o in self.spawned_objects.values())

    @property
    def total_hauling_loads(self) -> int:
        return sum(o.loads_total for o in self.spawned_objects.values())

    @property
    def total_facility_cost(self) -> float:
        return sum(f.cost for f in self.spawned_facilities.values())

    @property
    def operating_facilities(self) -> List[SpawnedFacility]:
        return [f for f in self.spawned_facilities.values()
                if f.status == "operating"]

    def weather_rows_for_town(self, town: str) -> List[Dict]:
        return [r for r in self.weather_history if r["town"] == town]

    def validate(self):
        checks: List[str] = []
        gaps: List[str] = []
        passed, base_checks, base_gaps = self.base.validate()
        checks.extend(base_checks)
        gaps.extend(base_gaps)
        # Operator fund identity.
        expected_fund = OPERATOR_FUND_SEED - self.total_facility_cost
        if abs(self.operator_fund - expected_fund) > 1.0:
            gaps.append(
                f"operator fund ${self.operator_fund:,.2f} != seed "
                f"${OPERATOR_FUND_SEED:,.2f} - facility costs "
                f"${self.total_facility_cost:,.2f}")
        else:
            checks.append(
                f"operator fund reconciles: ${self.operator_fund:,.2f} = "
                f"seed ${OPERATOR_FUND_SEED:,.2f} - facility costs "
                f"${self.total_facility_cost:,.2f}")
        # Spawned object mass identity.
        for obj in self.spawned_objects.values():
            expected = object_mass_tonnes(obj.material, obj.side_m)
            if abs(obj.mass_tonnes - expected) > 1.0:
                gaps.append(
                    f"spawned object {obj.object_id} mass "
                    f"{obj.mass_tonnes:,.0f} != volume*density "
                    f"{expected:,.0f}")
            if obj.loads_total != hauling_loads(obj.mass_tonnes):
                gaps.append(
                    f"spawned object {obj.object_id} loads "
                    f"{obj.loads_total} != ceil(mass/20)")
            if obj.loads_remaining < 0 or obj.loads_remaining > obj.loads_total:
                gaps.append(
                    f"spawned object {obj.object_id} loads remaining "
                    f"out of range")
        if self.spawned_objects:
            checks.append(
                f"spawned objects: {len(self.spawned_objects)}, mass "
                f"{self.total_spawned_mass_tonnes:,.0f} tonnes, "
                f"hauling loads {self.total_hauling_loads}")
        # Weather towns are all known places.
        for row in self.weather_history:
            if row["town"] not in self._known_places():
                gaps.append(f"weather row for unknown town {row['town']}")
        # Rejected interventions were never applied.
        applied_ids = {i.intervention_id for i in self.interventions}
        for rej in self.rejected_interventions:
            if rej.intervention_id in applied_ids:
                gaps.append("rejected intervention also in applied log")
        checks.append(
            f"god-mode: {len(self.interventions)} applied, "
            f"{len(self.rejected_interventions)} rejected, "
            f"{self.transfer_count} transfers "
            f"(${self.transfer_total:,.2f}), "
            f"{len(self.spawned_facilities)} facilities, "
            f"{len(self.weather_history)} weather days")
        return len(gaps) == 0, checks, gaps

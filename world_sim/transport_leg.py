"""Cross-town transport leg + backhaul + buffers + staff conversion
(D8 step 9, one build).

TransportLegWorld wraps MarketWorld (D8 step 8). It binds market
goods to the ONE individually tracked vehicles fleet that already
exists, adds the return leg that fleet lacks, and unifies staff
claims in a register on the shared cw object. It creates NO second
fleet, NO second staff pool, and NO second price.

READ THIS FIRST (re-grounding against merged market code, f927268):
the design doc (world_sim-design-transport.md) was written against
5b4d3f5 plus the market DESIGN doc, not merged market code. Every
deviation below is stated here and in the vault Decisions report;
merged code governs wherever the design and the code disagree:

- D-C1 CONTRACTS ARE SAME-TOWN. Merged market contracts form and
  deliver inside ONE town's market day (pair history keyed by
  (buyer, seller, good, town); buyers/sellers are that town's
  operations). A cross-town contract delivery is therefore
  structurally impossible in the live run without a market change
  (forbidden: market.py untouched). The leg implements the
  contract shipment class (priority 1) and proves it with a
  synthetic cross-town contract in tests; the live run is NOT
  claimed to show one.
- D-M1 NO MARKET-IDENTITY LEG TERM. The design's leg term in the
  market quantity identity would require rewriting _market_day;
  market.py is untouched. Leg deliveries are leg-layer transfers
  (same tax pattern as market transfers). This is safe for market
  validate(): it checks per-day-record identities only, with NO
  cross-day backlog continuity check (its backlog block was
  intentionally removed), so leg backlog fills between market
  steps do not break it. The leg proves its OWN freight, fleet,
  staff, buffer, and money identities instead.
- D-S1 STAFF IDENTITY IS CONVERTED-HOLDER ONLY. The design's
  register_sum(town) == ledger_employed(town) cannot hold in one
  build: operations employ thousands via _recruit with no
  per-holder ledger split, so no register can cover every
  employed person. What the leg proves exactly: for converted
  holders, net ledger moves made by the register == sum of
  ledger_moved entries per town; every other claim is listed
  UN-BACKED with its holder named, never silently included.
- D-DR1 DRIVER POOL SHRINK APPLIES TO AVAILABLE DRIVERS ONLY.
  An in-transit driver cannot be removed mid-trip without
  breaking vehicle linkage, so drivers beyond free_skilled cover
  who are in transit are listed UN-BACKED; available drivers
  beyond cover are removed (pool shrinks). Shrink is proved in
  the tight-pool unit test.
- D-RO1 ROLES EXTENDED. Roles are labels, not counts; the design
  list gains "operator", "manufacturer", "transport" labels for
  holders whose staff is neither driver nor handler.
- D-H1 NO SEPARATE HANDLER HIRES IN PHASE 1. Loading labour is
  the driver's trip; no loading-labour model exists in the
  vehicles layer to hire handlers against. The handler role
  exists in the schema; handler hires are 0, stated.
- D-SZ1 SHIPMENT SIZING. Creation qty is capped at the fleet-max
  operator goods capacity (live: bus 5 units; no truck exists in
  the fleet). A larger shipment could never load (O12: no
  splitting), so sizing to fleet capacity is not splitting, it
  is the only loadable size. The cap is measured live each day.
- D-B1 BACKHAUL COVER TEST. The design leaves "freight value"
  undefined; the non-circular reading is goods value: a backhaul
  load moves iff qty x destination clearing price >= leg cost
  (fuel + driver wage + maintenance share). Freight charged
  always equals cost by formula, so charging freight against
  cost would be vacuous.
- D-RD1 ROAD SHARE IS $0. No per-trip road rate exists in the
  vehicles precedent (road fund maintenance is episodic $20,
  not per-trip); inventing a rate would be fabrication.
- D-O11 NO EXTRA PER-KM WEAR. Departure already applies
  condition -0.002 - dist/50000 and _age applies -0.001/day to
  present vehicles; the leg adds no further distance wear.
- D-TAX LEG TRANSFERS ARE TAXED. Merged market taxes every
  market transfer (O8 landed YES in code: buyer -X = seller
  +(X-tax) + treasuries +tax). Leg freight and leg buffer sales
  follow the same split; holding fees go untaxed to the town
  treasury (storage precedent).
- D-BUF BUFFER CAPACITY IS FLAT 500 PER (TOWN, GOOD). Merged
  market distributors form WITHOUT premises (market header:
  no registry-Company premises path exists), so a
  premises-based capacity has no holder. 500/warehouse-row is
  adopted as a flat per-(town, good) capacity, refusal above
  90%, redirect after 7 buffer-wait days.
- D-SET SETTLEMENT LEGS EXCLUDED (O9): no settlement labour
  pool, no settlement market register. Backbone towns only.
- D-LAG PUBLISH PATTERN KEPT. The leg publishes tomorrow's
  queue onto cw at step end; vehicles _dispatch_for (commercial)
  reads it first, before layer demand. Lag identity with ageing:
  depart_day == published_day + 1 + aged_days.

No voting, no LLM calls, no preset lists, no scripted outcomes.
Determinism: md5 draws only, never hash(). Dict iteration follows
insertion order.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from world_sim.market import MarketWorld, REF_PRICE, TOWNS_BACKBONE, BASE_HANDLING
from world_sim.holders import HolderBook
from world_sim.transport import ROUTE_DISTANCE
from world_sim.country_registry import get_registry, FIRST_ENTRY

# ---------------------------------------------------------------- constants
# Design s7 open decisions, adopted as proposed unless noted above.
BACKHAUL_WAIT_BOUND = 3          # O1, days at destination
EMPTY_SHARE_CAP = 2.0            # O2, outbound freight multiplier cap
BUFFER_CAPACITY = 500.0          # O3, flat per (town, good), see D-BUF
BUFFER_REFUSAL_SHARE = 0.90      # O3, no new inbound above this share
BUFFER_WAIT_BOUND = 7            # O3, days before redirection
DAMAGE_SHARE = 0.10              # O5, arrival-breakdown damage fraction
FUEL_PRICE = 0.50                # O8, vehicles precedent, reused
FREIGHT_UNIT_LAYER = 2.0         # vehicles FREIGHT_UNIT, layer backhaul
SPOILAGE_RATE = {"food": 0.02, "medicine": 0.01}  # market rates, others 0
TOL = 1e-6

PRIORITY = {"contract": 1, "distributor": 2, "spot": 3}




def _clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))


def route_distance(a: str, b: str) -> Optional[float]:
    """Backbone route distance, or None when no backbone route exists."""
    if (a, b) in ROUTE_DISTANCE:
        return float(ROUTE_DISTANCE[(a, b)])
    if (b, a) in ROUTE_DISTANCE:
        return float(ROUTE_DISTANCE[(b, a)])
    return None


# ---------------------------------------------------------------- register
class StaffRegister:
    """One staff record, counted once, on the shared cw object.

    One entry per (holder_id, town). Hire/release go through here;
    read-totals read here. Summing company workforce fields across
    layers is forbidden: operation workforce is ledger-employed via
    _recruit and a company workforce field is a VIEW of the same
    people, not a second hire.
    """

    ROLES = ("labour", "skilled", "driver", "handler", "dispatcher",
             "faculty", "officer", "clerk",
             "operator", "manufacturer", "transport")  # D-RO1 labels

    def __init__(self):
        self.entries: Dict[Tuple[str, str], dict] = {}
        # Net ledger moves made by THIS register, per town, for the
        # converted-holder identity (D-S1). ledger_move=False
        # entries (already-backed claims) never touch these.
        self.ledger_moves: Dict[str, Dict[str, float]] = {}
        self.unbacked: List[dict] = []

    # -- ledger plumbing (same min() semantics as services._hire_staff)
    def _ledger(self, cw, town):
        return cw.ledgers[town]

    def hire(self, cw, holder_id: str, town: str, lab_wanted: float,
             sk_wanted: float, role: str, source: str,
             ledger_move: bool = True) -> Tuple[float, float]:
        """Hire through the register. Returns what was actually hired.

        ledger_move=True: take min(wanted, free) from the ledger and
        record the taken amounts. ledger_move=False: the move already
        happened in another layer (transport companies, courts,
        governments); record the claimed amounts with no ledger move.
        """
        key = (holder_id, town)
        if ledger_move:
            try:
                led = self._ledger(cw, town)
                lab = min(lab_wanted, float(led.free_lab))
                sk = min(sk_wanted, float(led.free_skilled))
                led.employed_lab += lab
                led.employed_skilled += sk
            except Exception:
                lab, sk = 0.0, 0.0
            mv = self.ledger_moves.setdefault(
                town, {"lab": 0.0, "skilled": 0.0})
            mv["lab"] += lab
            mv["skilled"] += sk
        else:
            lab, sk = float(lab_wanted), float(sk_wanted)
        prev = self.entries.get(key)
        if prev is not None:
            lab += prev["lab"]
            sk += prev["skilled"]
        self.entries[key] = {"holder": holder_id, "town": town,
                             "lab": lab, "skilled": sk, "role": role,
                             "source": source, "ledger_move": ledger_move}
        return lab, sk

    def release(self, cw, holder_id: str, town: str) -> Tuple[float, float]:
        """Release through the register. Unrecorded release is a gap."""
        key = (holder_id, town)
        ent = self.entries.pop(key, None)
        if ent is None:
            return 0.0, 0.0
        if ent["ledger_move"]:
            try:
                led = self._ledger(cw, town)
                led.employed_lab = max(
                    0.0, float(led.employed_lab) - ent["lab"])
                led.employed_skilled = max(
                    0.0, float(led.employed_skilled) - ent["skilled"])
            except Exception:
                pass
            mv = self.ledger_moves.setdefault(
                town, {"lab": 0.0, "skilled": 0.0})
            mv["lab"] -= ent["lab"]
            mv["skilled"] -= ent["skilled"]
        return ent["lab"], ent["skilled"]

    def move_town(self, cw, holder_id: str, old_town: str,
                  new_town: str) -> bool:
        """A driver's register entry moves town with the driver
        (vehicles precedent: driver relocates on arrival). The
        ledger claim transfers town; it is never duplicated."""
        key = (holder_id, old_town)
        ent = self.entries.pop(key, None)
        if ent is None:
            return False
        if ent["ledger_move"]:
            try:
                old = self._ledger(cw, old_town)
                new = self._ledger(cw, new_town)
                old.employed_lab = max(
                    0.0, float(old.employed_lab) - ent["lab"])
                old.employed_skilled = max(
                    0.0, float(old.employed_skilled) - ent["skilled"])
                new.employed_lab += ent["lab"]
                new.employed_skilled += ent["skilled"]
            except Exception:
                pass
            mv_old = self.ledger_moves.setdefault(
                old_town, {"lab": 0.0, "skilled": 0.0})
            mv_new = self.ledger_moves.setdefault(
                new_town, {"lab": 0.0, "skilled": 0.0})
            mv_old["lab"] -= ent["lab"]
            mv_old["skilled"] -= ent["skilled"]
            mv_new["lab"] += ent["lab"]
            mv_new["skilled"] += ent["skilled"]
        ent["town"] = new_town
        self.entries[(holder_id, new_town)] = ent
        return True

    def has(self, holder_id: str, town: str) -> bool:
        return (holder_id, town) in self.entries

    def town_totals(self, town: str) -> Dict[str, float]:
        """Register sums per town, split by backing (D-S1)."""
        moved_lab = moved_sk = backed_lab = backed_sk = 0.0
        for (h, t), e in self.entries.items():
            if t != town:
                continue
            if e["ledger_move"]:
                moved_lab += e["lab"]
                moved_sk += e["skilled"]
            else:
                backed_lab += e["lab"]
                backed_sk += e["skilled"]
        return {"moved_lab": moved_lab, "moved_skilled": moved_sk,
                "backed_lab": backed_lab, "backed_skilled": backed_sk}

    def validate(self, cw=None, country_of=None) -> Tuple[List[str], List[str]]:
        """Converted-holder identity (D-S1): net ledger moves made by
        this register == sum of ledger_moved entries, per town.
        REGISTRY (phase 2): with cw given, the same identity is
        also checked partitioned per country (a per-town pass
        implies the per-country sums, so the partition guards
        country attribution of towns, not arithmetic). Towns no
        entry claims are reported as unclaimed, not guessed."""
        checks, gaps = [], []
        for town, mv in self.ledger_moves.items():
            tot = self.town_totals(town)
            if abs(mv["lab"] - tot["moved_lab"]) > TOL or \
                    abs(mv["skilled"] - tot["moved_skilled"]) > TOL:
                gaps.append(
                    f"staff identity gap in {town}: moves "
                    f"{mv} vs entries {tot}")
        if cw is not None:
            from world_sim.country_registry import get_registry
            _reg = get_registry(cw)
            # country_of (call site) resolves settlement towns
            # via expansion origins; the registry alone knows
            # backbone towns only, so settlement staff would
            # otherwise land in "unclaimed".
            def _country(_town: str) -> str:
                _c = _reg.country_of_town(_town)
                if _c is not None:
                    return _c
                if country_of is not None:
                    _c = country_of(_town)
                    if _c is not None:
                        return _c
                return "unclaimed"
            _cm: dict = {}
            _ce: dict = {}
            for _town, _mv in self.ledger_moves.items():
                _c = _country(_town)
                _d = _cm.setdefault(_c, {"lab": 0.0, "skilled": 0.0})
                _d["lab"] += _mv["lab"]
                _d["skilled"] += _mv["skilled"]
            for (_h, _t), _e in self.entries.items():
                if not _e["ledger_move"]:
                    continue
                _c = _country(_t)
                _d = _ce.setdefault(_c, {"lab": 0.0, "skilled": 0.0})
                _d["lab"] += _e["lab"]
                _d["skilled"] += _e["skilled"]
            for _c in sorted(set(_cm) | set(_ce)):
                _mv = _cm.get(_c, {"lab": 0.0, "skilled": 0.0})
                _et = _ce.get(_c, {"lab": 0.0, "skilled": 0.0})
                if _c == "unclaimed" and (_mv["lab"] or _mv["skilled"]
                                         or _et["lab"] or _et["skilled"]):
                    gaps.append(
                        f"staff entries in unclaimed towns for country "
                        f"partition: moves {_mv} vs entries {_et}")
                elif abs(_mv["lab"] - _et["lab"]) > TOL or \
                        abs(_mv["skilled"] - _et["skilled"]) > TOL:
                    gaps.append(
                        f"staff identity gap in country {_c}: moves "
                        f"{_mv} vs entries {_et}")
                else:
                    checks.append(
                        f"staff register country {_c}: moves == entries "
                        f"(lab {_mv['lab']:.1f}, skilled {_mv['skilled']:.1f})")
        if cw is not None:
            # Entry counts per country, all backing kinds
            # (informational: backed claims never touch the
            # identity above, so an the second entry staff presence
            # with no ledger moves still shows here).
            _cnt: dict = {}
            for (_h, _t), _e in self.entries.items():
                _cnt[_country(_t)] = _cnt.get(_country(_t), 0) + 1
            for _c in sorted(_cnt):
                checks.append(
                    f"staff register country {_c}: "
                    f"{_cnt[_c]} entries total")
        checks.append(
            f"staff register: {len(self.entries)} entries, "
            f"{len(self.unbacked)} un-backed claims listed")
        return checks, gaps


# ---------------------------------------------------------------- records
@dataclass
class Shipment:
    shipment_id: str
    good: str
    qty: float
    origin: str
    dest: str
    shipper_id: str
    shipper_name: str = ""
    kind: str = "spot"  # contract | distributor | spot | empty
    contract_id: str = ""
    status: str = "staged"  # staged | in_transit | buffer_wait |
    # buffered | delivered | damaged | redirected | empty_done
    staged_day: int = 0
    published_day: int = 0
    aged_days: int = 0
    depart_day: int = 0
    arrival_day: int = 0
    vehicle_id: str = ""
    backhaul_of: str = ""
    redirected_from: str = ""
    source: str = ""  # distributor_stock | unsold_flow | contract
    freight_gross: float = 0.0
    freight_tax: float = 0.0
    freight_net: float = 0.0
    fuel_cost: float = 0.0
    wage_cost: float = 0.0
    maint_share: float = 0.0
    empty_cost: float = 0.0  # cash cost of empty returns charged here
    loaded_qty: float = 0.0
    first_published_day: int = 0
    arrival_broken: bool = False
    unloaded_qty: float = 0.0
    buffered_qty: float = 0.0
    facility_credited_qty: float = 0.0
    delivered_qty: float = 0.0
    damaged_qty: float = 0.0
    spoiled_qty: float = 0.0
    holding_paid: float = 0.0
    buffer_wait_days: int = 0


# ---------------------------------------------------------------- world
class TransportLegWorld:
    """MarketWorld + cross-town transport leg, backhaul, buffers."""

    def __init__(self, seed: int = 20261024, leg_enabled: bool = True, countries=None):
        self.seed = seed
        self.day = 0
        self.base = MarketWorld(seed=seed, countries=countries)
        self.cw = self.base.cw
        self.events: List[str] = []
        self.leg_enabled = leg_enabled
        self._init_state()

    # -- state ------------------------------------------------------
    def _init_state(self) -> None:
        self.shipments: Dict[str, Shipment] = {}
        self.inbound: Dict[Tuple[str, str], list] = {}   # (town, good) -> [sid, qty]
        self.outbound: Dict[Tuple[str, str], list] = {}  # (town, good) -> [sid, qty]
        self.buf_terms: Dict[Tuple[str, str], dict] = {}
        self.transfers: List[dict] = []
        self._counter = 0
        # F1: count of _leg_step executions on this leg. The spine
        # asserts leg_steps == stepped days (one leg step per day,
        # zero double-counted legs). Incremented in _leg_step only
        # when the leg actually steps (veh present).
        self.leg_steps = 0
        self.conversion_done = False
        self.conversion_day = 0
        self.delivered_vehicles: Dict[str, dict] = {}  # vid -> home/outbound/wait
        self.staged_flow: Dict[Tuple[str, str, int], float] = {}
        self.created_today: Dict[Tuple[str, str], float] = {}
        self.stockout_days: Dict[Tuple[str, str], int] = {}
        self.layer_taken = 0
        self.layer_backhaul_loads = 0
        self.layer_backhaul_qty = 0.0
        self.empty_returns = 0
        self.empty_completed = 0
        self.redirects = 0
        self.redirect_extended = 0
        self.broken_arrivals = 0
        self.leg_grounded = 0
        self.leg_fuel_shortage: Dict[str, int] = {}
        self.leg_wages_total = 0.0
        self.leg_shadow_total = 0.0
        self.freight_gross_total = 0.0
        self.freight_tax_total = 0.0
        self.freight_net_total = 0.0
        self.buffer_sales_total = 0.0
        self.facility_arrival_total = 0.0
        # FT lane: food-transfer cash total + the C6 silent
        # tax-drop record (a non-empty list fails validate).
        self.food_transfer_total = 0.0
        self.tax_split_drops: List[dict] = []
        self.holding_total = 0.0
        self.spoiled_total = 0.0
        self.driver_counts_log: List[dict] = []
        self._unbacked_keys: set = set()
        self._obj_cache: Dict[str, object] = {}

    def _ensure_state(self) -> None:
        if getattr(self, "shipments", None) is None:
            self._init_state()
        if getattr(self.cw, "staff_register", None) is None:
            self.cw.staff_register = StaffRegister()
        if getattr(self.cw, "leg_shipments_next", None) is None:
            self.cw.leg_shipments_next = []
        # _walk ablation (2026-11-09): the per-step reset of
        # _obj_cache below was removed. The reset forced a whole-graph
        # _walk on the first lookup of every step; the ablation proves
        # the found layer objects are stable, so the cache persists
        # across steps. The result is stored unconditionally,
        # including None (see food_chain.py).

    def _next_id(self, prefix: str) -> str:
        self._counter += 1
        return f"{prefix}_{self._counter:04d}"

    # -- chain walk (market pattern) ----------------------------------
    def _walk(self):
        seen = set()
        stack = [self.base]
        while stack:
            obj = stack.pop()
            if obj is None or id(obj) in seen:
                continue
            seen.add(id(obj))
            yield obj
            try:
                vals = list(vars(obj).values())
            except Exception:
                continue
            for v in vals:
                if isinstance(v, dict):
                    stack.extend(v.values())
                elif isinstance(v, list):
                    stack.extend(v)
                elif hasattr(v, "__dict__"):
                    stack.append(v)

    def _find_obj(self, type_name: str):
        if type_name in self._obj_cache:
            return self._obj_cache[type_name]
        found = None
        for obj in self._walk():
            if type(obj).__name__ == type_name:
                found = obj
                break
        self._obj_cache[type_name] = found
        return found

    def _vehicles(self):
        return self._find_obj("VehiclesWorld")

    def _governments(self):
        return self._find_obj("GovernmentsWorld")

    def _registry(self):
        cw_ = self._find_obj("CompaniesWorld")
        return cw_.registry if cw_ is not None else None

    def _route_km(self, a: str, b: str) -> Optional[float]:
        """Route km for a leg: the country registry's route table
        first (covers the second entry pairs), then the legacy the first entry
        ROUTE_DISTANCE view. Cross-country pairs have no route
        (None) — the border core must supply crossings, this layer
        must not invent a km for them."""
        from world_sim.country_registry import get_registry
        reg = get_registry(self.cw)
        leg = reg.routes.get((a, b)) or reg.routes.get((b, a))
        if leg is not None:
            return float(leg.km)
        return route_distance(a, b)

    def _transport_world(self):
        return self._find_obj("TransportWorld")

    def _register(self) -> StaffRegister:
        reg = getattr(self.cw, "staff_register", None)
        if reg is None:
            reg = StaffRegister()
            self.cw.staff_register = reg
        return reg

    # -- readers ------------------------------------------------------
    def _latest_clearing(self, town: str, good: str) -> float:
        for r in reversed(self.base.day_records):
            if r.town == town and r.good == good \
                    and r.clearing_price is not None:
                return float(r.clearing_price)
        return float(REF_PRICE[good])

    def _policy_for(self, town: str) -> Dict[str, float]:
        snap = getattr(self.base, "_policy_snapshot", None) or {}
        pol = snap.get(town)
        if pol is None:
            pol = self.base._read_policies().get(town, {})
        return {"country": float(pol.get("country", 0.05)),
                "state": float(pol.get("state", 0.03)),
                "county": float(pol.get("county", 0.02)),
                "town_fee": float(pol.get("town_fee", 0.01)),
                "road_factor": float(pol.get("road_factor", 1.0))}

    def _tax_split(self, amount: float, town: str) -> Tuple[float, float]:
        """Market transfer pattern: buyer -gross = seller +(gross-tax)
        + tier treasuries +tax. Returns (tax, net); treasuries move."""
        if amount <= 0.0:
            return 0.0, 0.0
        pol = self._policy_for(town)
        rates = {"country": pol["country"], "state": pol["state"],
                 "county": pol["county"], "town": pol["town_fee"]}
        tax = amount * sum(rates.values())
        govw = self._governments()
        if govw is not None:
            from world_sim.governments import STATE_ID, TOWN_COUNTY
            govs = govw.governments
            # Register 6335: a known registry town pays its OWN
            # entry tiers (market._pay_tax_split form); first-entry
            # ids are only the unknown/settlement-town path below,
            # whose recorded-drop behaviour is unchanged.
            _entry = None
            try:
                _entry = get_registry(self.cw).entry_for_town(town)
            except Exception:
                _entry = None
            if _entry is not None:
                _tiers = ((_entry.government_id, rates["country"]),
                          (_entry.state_id, rates["state"]),
                          (_entry.town_county.get(town), rates["county"]),
                          (f"town_{town.lower()}", rates["town"]))
            else:
                _tiers = ((FIRST_ENTRY.government_id, rates["country"]),
                          (STATE_ID, rates["state"]),
                          (TOWN_COUNTY.get(town), rates["county"]),
                          (f"town_{town.lower()}", rates["town"]))
            # FT lane C6: each tier's credit is guarded
            # separately; a failed credit is RECORDED (never
            # silently dropped). The tax still leaves the seller
            # (net = amount - tax); a recorded drop fails the
            # leg validate loud (see validate()).
            for _gid, _share in _tiers:
                try:
                    if _gid is None or _gid not in govs:
                        raise KeyError(_gid)
                    govs[_gid].add_revenue(amount * _share)
                except Exception as _exc:
                    _drops = getattr(self, "tax_split_drops", None)
                    if _drops is None:
                        _drops = self.tax_split_drops = []
                    _drops.append({
                        "day": self.day, "town": town,
                        "government": str(_gid),
                        "amount": float(amount * _share),
                        "error": str(_exc)})
        return tax, amount - tax

    def _shortage_signal(self, town: str, good: str) -> bool:
        hist = self.base.history.get((town, good), [])
        window = list(hist)[-30:]
        if len(window) < 30:
            return False
        unmet = sum(1 for h in window if h[5])
        mean_unfilled = sum(h[2] for h in window) / len(window)
        mean_demand = sum(h[3] for h in window) / len(window)
        return unmet >= 10 and mean_demand > 0 \
            and mean_unfilled >= 0.05 * mean_demand

    def _fleet_cap(self) -> float:
        veh = self._vehicles()
        if veh is None:
            return 0.0
        from world_sim.vehicles import SPECS
        caps = [SPECS[v.spec]["goods"] for v in veh.vehicles.values()
                if v.owner_kind == "operator" and v.status != "scrapped"]
        return max(caps) if caps else 0.0

    def _unsold_remaining(self, town: str, good: str) -> float:
        rec = None
        for r in reversed(self.base.day_records):
            if r.town == town and r.good == good and r.day == self.day:
                rec = r
                break
        if rec is None:
            return 0.0
        staged = self.staged_flow.get((town, good, self.day), 0.0)
        return max(0.0, float(rec.unsold_flow) - staged)

    def _backlog_total(self, town: str, good: str) -> float:
        return sum(lot.qty for lot in
                   self.base.backlog.get((town, good), []))

    def _inbound_stock(self, town: str, good: str) -> float:
        return sum(q for _sid, q in self.inbound.get((town, good), []))

    def _buf_terms(self, town: str, good: str) -> dict:
        key = (town, good)
        if key not in self.buf_terms:
            self.buf_terms[key] = {
                "in_arrived": 0.0, "in_allocated": 0.0,
                "in_spoiled": 0.0, "in_shipped_out": 0.0,
                "out_staged": 0.0, "out_shipped": 0.0,
                "out_spoiled": 0.0}
        return self.buf_terms[key]

    def _trailing_empty_share(self, a: str, b: str) -> float:
        """Trailing-30-day empty share of completed return legs on
        the unordered route pair; no history charges x1."""
        pair = {a, b}
        window_start = self.day - 30
        total = empty = 0
        for s in self.shipments.values():
            if s.kind != "empty" or s.status != "empty_done":
                continue
            if s.depart_day is None or s.depart_day < window_start:
                continue
            if {s.origin, s.dest} != pair:
                continue
            total += 1
            empty += 1
        loaded_back = 0
        for s in self.shipments.values():
            if s.backhaul_of and s.status in ("delivered", "buffered",
                                              "in_transit") \
                    and s.depart_day is not None \
                    and s.depart_day >= window_start \
                    and {s.origin, s.dest} == pair:
                loaded_back += 1
        total += loaded_back
        if total == 0:
            return 0.0
        return empty / total

    # -- step ---------------------------------------------------------
    def step(self) -> None:
        self.day = self.base.day + 1
        self.base.step()
        self.day = self.base.day
        if not self.leg_enabled:
            return
        self._ensure_state()
        self._leg_step()

    def run(self, days: int) -> "TransportLegWorld":
        for _ in range(days):
            self.step()
        return self

    def _leg_step(self) -> None:
        self.created_today = {}
        veh = self._vehicles()
        if veh is None:
            return
        # F1: the leg stepped this day. Counted here (not in step())
        # so the count is leg executions, never skipped-leg days.
        self.leg_steps += 1
        self._convert_staff()
        self._confirm_loads()
        self._process_arrivals()
        self._allocate_buffers()
        self._buffer_economics()
        self._scan_backhaul()
        self._create_shipments()
        self._publish_queue()
        # Driver counts per town (drain visibility, design s10).
        self.driver_counts_log.append({
            "day": self.day,
            "counts": {t: sum(1 for d in veh.drivers.values()
                              if d.town == t and d.status == "available"
                              and d.licensed)
                       for t in get_registry(self.cw).towns_in_order()
                       if t in self.cw.towns}})

    # -- staff conversion ----------------------------------------------
    def _unbacked(self, holder: str, town: str, claimed_lab: float,
                  claimed_sk: float, reason: str) -> None:
        key = (holder, town, reason)
        if key in self._unbacked_keys:
            return
        self._unbacked_keys.add(key)
        self._register().unbacked.append({
            "day": self.day, "holder": holder, "town": town,
            "claimed_lab": claimed_lab, "claimed_skilled": claimed_sk,
            "reason": reason})

    def _convert_staff(self) -> None:
        veh = self._vehicles()
        reg = self._register()
        cw = self.cw
        # Drivers: hire licensed + trainees from free_skilled (D-DR1).
        # A driver holding an entry in ANY town is skipped here: the
        # relocation pass below moves that entry, and hiring again
        # in the new town would double-count the claim.
        entry_towns = {}
        for (h, t) in reg.entries:
            entry_towns.setdefault(h, set()).add(t)
        for d in list(veh.drivers.values()):
            if d.driver_id in entry_towns:
                continue
            if d.status == "training":
                _lab, sk = reg.hire(cw, d.driver_id, d.town, 0.0, 1.0,
                                    "driver", "vehicles", True)
                if sk < 1.0:
                    self._unbacked(d.driver_id, d.town, 0.0, 1.0,
                                   "trainee, free_skilled short")
                continue
            _lab, sk = reg.hire(cw, d.driver_id, d.town, 0.0, 1.0,
                                "driver", "vehicles", True)
            if sk < 1.0:
                if d.status == "available":
                    # Pool shrinks: available drivers beyond cover
                    # are removed (in-transit drivers cannot be).
                    del veh.drivers[d.driver_id]
                    self.events.append(
                        f"Day {self.day}: driver pool shrinks in "
                        f"{d.town}: {d.driver_id} unbacked, removed.")
                else:
                    self._unbacked(d.driver_id, d.town, 0.0, 1.0,
                                   "in_transit, free_skilled short")
        # Driver relocation: entry moves town with the driver.
        for d in veh.drivers.values():
            for (h, t), e in list(reg.entries.items()):
                if h == d.driver_id and t != d.town and e["role"] == "driver":
                    reg.move_town(cw, d.driver_id, t, d.town)
                    break
        # Operators / manufacturers: hire staff at formation (or at
        # leg-enable for existing ones); shortfall listed un-backed.
        for o in veh.operators.values():
            if reg.has(o.operator_id, o.town):
                continue
            _lab, sk = reg.hire(cw, o.operator_id, o.town, 0.0,
                                float(o.staff), "operator", "vehicles",
                                True)
            if sk < float(o.staff):
                self._unbacked(o.operator_id, o.town, 0.0, float(o.staff),
                               "operator staff, free_skilled short")
        for m in veh.manufacturers.values():
            if reg.has(m.manufacturer_id, m.town):
                continue
            _lab, sk = reg.hire(cw, m.manufacturer_id, m.town, 0.0,
                                float(m.staff), "manufacturer",
                                "vehicles", True)
            if sk < float(m.staff):
                self._unbacked(m.manufacturer_id, m.town, 0.0,
                               float(m.staff),
                               "manufacturer staff, free_skilled short")
        # Transport companies: already ledger-hired via
        # svc._hire_staff -- register with NO ledger move.
        tw = self._transport_world()
        if tw is not None:
            for tc in getattr(tw, "companies", []):
                if getattr(tc, "status", "") == "closed":
                    continue
                cid = getattr(tc, "company_id", None)
                if cid is None or reg.has(cid, tc.town):
                    continue
                reg.hire(cw, cid, tc.town, float(getattr(tc, "staff_lab", 0.0)),
                         float(getattr(tc, "staff_skilled", 0.0)),
                         "transport", "transport", False)
        # Courts: ledger-backed at formation (courts.py hires from
        # free_skilled) -- register with no extra move.
        courtsw = self._find_obj("JusticeWorld")
        if courtsw is not None:
            courts = getattr(courtsw, "courts", None)
            if isinstance(courts, dict):
                items = courts.values()
            elif isinstance(courts, list):
                items = courts
            else:
                items = []
            for c in items:
                cid = getattr(c, "court_id", None) or getattr(c, "id", None)
                town = getattr(c, "town", None)
                staff = float(getattr(c, "staff", 0.0))
                if cid is None or town is None or staff <= 0:
                    continue
                if reg.has(cid, town):
                    continue
                reg.hire(cw, cid, town, 0.0, staff, "officer", "courts",
                         False)
        # Governments (step-7 staff): hiring moves employed_skilled
        # (governments.py) -- register with no extra move.
        govw = self._governments()
        if govw is not None:
            for gid, gov in getattr(govw, "governments", {}).items():
                staff = float(getattr(gov, "staff", 0.0))
                if staff <= 0:
                    continue
                town = getattr(gov, "town", None)
                if town is None:
                    # Government ids carry the town for town govs.
                    from world_sim.country_registry import get_registry
                    for t in get_registry(self.cw).towns_in_order():
                        if gid == f"town_{t.lower()}":
                            town = t
                            break
                if town is None or reg.has(gid, town):
                    continue
                reg.hire(cw, gid, town, 0.0, staff, "clerk",
                         "governments", False)
        # Education: staff_total per school, ledger move NOT verified
        # in this build's audit -- listed UN-BACKED, never counted.
        eduw = self._find_obj("EducationWorld")
        if eduw is not None:
            schools = getattr(eduw, "schools", None)
            if isinstance(schools, dict):
                sitems = schools.values()
            elif isinstance(schools, list):
                sitems = schools
            else:
                sitems = []
            for s in sitems:
                try:
                    total = float(s.staff_total())
                except Exception:
                    continue
                town = getattr(s, "town", None)
                sid = getattr(s, "school_id", None) or getattr(s, "id", None)
                if town is None or sid is None or total <= 0:
                    continue
                self._unbacked(sid, town, 0.0, total,
                               "education staff, ledger move unverified")
        if not self.conversion_done:
            self.conversion_done = True
            self.conversion_day = self.day

    # -- freight --------------------------------------------------------
    def _charge_freight(self, s: Shipment, vehicle, operator) -> bool:
        """Shipper Company cash -> operator layer cash, taxed at the
        market effective rate (D-TAX). Fuel was already charged by
        dispatch; freight reimburses it as a component, never twice.
        Driver wage leaves operator cash here (wages_total += wage,
        so the vehicles cash identity still anchors)."""
        from world_sim.vehicles import SPECS
        reg = self._registry()
        if reg is None:
            return False
        shipper = reg.companies.get(s.shipper_id)
        if shipper is None or operator is None:
            self.events.append(
                f"Day {self.day}: freight uncharged for {s.shipment_id}: "
                f"shipper or operator missing.")
            return False
        dist = self._route_km(s.origin, s.dest)
        if dist is None:
            return False
        travel = max(1, int(vehicle.arrival_day) - int(self.day))
        from world_sim.wage_service import published_blended_wage
        wage_rate = published_blended_wage(self.cw, s.origin)
        s.fuel_cost = dist * SPECS[vehicle.spec]["fuel"] * FUEL_PRICE
        s.wage_cost = travel * wage_rate
        s.maint_share = (dist * SPECS[vehicle.spec]["maint"]
                         / SPECS[vehicle.spec]["speed"])
        share = self._trailing_empty_share(s.origin, s.dest)
        mult = min(1.0 + share, EMPTY_SHARE_CAP)
        gross = (s.fuel_cost + s.wage_cost + s.maint_share) * mult
        tax, net = self._tax_split(gross, s.origin)
        shipper.cash -= gross
        operator.cash += net
        operator.revenue_total += net
        operator.cash -= s.wage_cost
        operator.wages_total += s.wage_cost
        self.leg_wages_total += s.wage_cost
        s.freight_gross = gross
        s.freight_tax = tax
        s.freight_net = net
        self.freight_gross_total += gross
        self.freight_tax_total += tax
        self.freight_net_total += net
        self.transfers.append({
            "day": self.day, "kind": f"freight:{s.kind}",
            "shipper": s.shipper_id, "operator": operator.operator_id,
            "shipment": s.shipment_id, "gross": gross, "tax": tax,
            "net": net})
        return True

    def _outbound_take(self, shipment_id: str, qty: float) -> None:
        """Remove a staged lot from the outbound buffer when its
        shipment loads; the shipped_out term keeps the identity."""
        for key, lots in self.outbound.items():
            for lot in list(lots):
                if lot[0] == shipment_id:
                    take = min(qty, lot[1])
                    lot[1] -= take
                    self._buf_terms(key[0], key[1])["out_shipped"] += take
                    if lot[1] <= TOL:
                        lots.remove(lot)
                    return

    def _confirm_loads(self) -> None:
        """Vehicles dispatched yesterday's queue (in base.step today)
        carry leg markers; confirm them into shipments and charge
        freight. A marker on a vehicle that is no longer in transit
        is an arrival, handled by _process_arrivals."""
        veh = self._vehicles()
        for v in veh.vehicles.values():
            marker = getattr(v, "_leg_shipment", None)
            if marker is None or v.location != "in_transit":
                continue
            s = self.shipments.get(marker)
            if s is None or s.status != "staged":
                continue
            s.status = "in_transit"
            s.depart_day = self.day
            s.arrival_day = int(v.arrival_day)
            s.vehicle_id = v.vehicle_id
            s.loaded_qty = float(getattr(v, "_leg_qty", s.qty))
            self._outbound_take(s.shipment_id, s.loaded_qty)
            if hasattr(v, "_leg_waiting"):
                delattr(v, "_leg_waiting")
            self.delivered_vehicles.pop(v.vehicle_id, None)
            op = veh.operators.get(v.owner_id)
            self._charge_freight(s, v, op)

    # -- arrivals / buffers ----------------------------------------------
    def _unload(self, s: Shipment, vehicle) -> bool:
        """Unload a leg vehicle into the destination inbound buffer.
        Returns False when the buffer refuses (over capacity)."""
        stock = self._inbound_stock(s.dest, s.good)
        if stock + s.loaded_qty > BUFFER_CAPACITY:
            return False
        broken = bool(getattr(s, "arrival_broken", False))
        damaged = s.loaded_qty * DAMAGE_SHARE if broken else 0.0
        unloaded = s.loaded_qty - damaged
        s.unloaded_qty = unloaded
        s.damaged_qty = damaged
        s.buffered_qty = unloaded
        s.status = "damaged" if damaged > 0 else "buffered"
        self.inbound.setdefault((s.dest, s.good), []).append(
            [s.shipment_id, unloaded])
        self._buf_terms(s.dest, s.good)["in_arrived"] += unloaded
        self._settle_facility_arrival(s)
        # FT lane Q1: food arrivals settle here, never through
        # _settle_facility_arrival (its :976-977 food early
        # return stays).
        self._settle_food_arrival(s)
        return True

    def _settle_facility_arrival(self, s: Shipment) -> None:
        """Facility-arrival-credit + buyer-pays-on-arrival.

        Moves arrived qty out of the leg inbound buffer into the
        destination's operating facilities that can hold the good
        (construction.py facilities_in_town, entity_id order), and
        the facility's owner company buys it on arrival at the
        destination clearing price, taxed market-transfer pattern
        (_tax_split). No facility that can hold the good, no room,
        or no buyer cash -> the qty stays in the inbound buffer
        (current behaviour); nothing is credited twice. The buffer
        identity is exact: the credited qty is an in_allocated
        move out of the inbound lot, so in_arrived == in_allocated
        + in_spoiled + in_stock + in_shipped_out still holds.
        Chain-build Q3: food arrivals NEVER credit a facility.
        The food layer owns the town food stock (production lands
        on the shelf via convert; inter-town arrivals have no
        transfer_in recording), so a facility credit here is
        unbacked in the destination town's town-balance check
        (Wenland day 235: +0.001626 with master 0.0). The qty
        stays in the inbound buffer, as before the lane added
        the food row to STORAGE_REQUIREMENTS."""
        if s.good == "food":
            return
        if s.unloaded_qty <= TOL or s.buffered_qty <= TOL:
            return
        get_facilities = getattr(self.cw, "facilities_in_town", None)
        room_for = getattr(self.cw, "warehouse_capacity_remaining",
                           None)
        if get_facilities is None or room_for is None:
            return
        reg = self._registry()
        if reg is None:
            return
        shipper = reg.companies.get(s.shipper_id)
        if shipper is None:
            return
        price = self._latest_clearing(s.dest, s.good)
        if price <= 0.0:
            return
        remaining = s.buffered_qty
        for fac in get_facilities(s.dest, s.good):
            if remaining <= TOL:
                break
            if fac.owner_kind != "company":
                continue
            buyer = reg.companies.get(fac.owner_id)
            if buyer is None:
                continue
            room = room_for(fac, s.good)
            affordable = max(0.0, float(buyer.cash) / price)
            credit = min(remaining, room, affordable)
            if credit <= TOL:
                continue
            amount = credit * price
            tax, net = self._tax_split(amount, s.dest)
            buyer.cash -= amount
            shipper.cash += net
            fac.stock[s.good] = float(fac.stock.get(s.good, 0.0)) \
                + credit
            fac.bought[s.good] = float(fac.bought.get(s.good, 0.0)) \
                + credit
            fac.trade_bought_amount += amount
            for lot in self.inbound.get((s.dest, s.good), []):
                if lot[0] == s.shipment_id:
                    lot[1] -= credit
                    if lot[1] <= TOL:
                        self.inbound[(s.dest, s.good)].remove(lot)
                    break
            self._buf_terms(s.dest, s.good)["in_allocated"] += credit
            s.facility_credited_qty += credit
            s.delivered_qty += credit
            s.buffered_qty -= credit
            self.facility_arrival_total += amount
            self.transfers.append({
                "day": self.day, "kind": "facility_arrival_sale",
                "shipper": s.shipper_id,
                "operator": fac.owner_id,
                "shipment": s.shipment_id, "gross": amount,
                "tax": tax, "net": net})
            remaining -= credit
        if s.buffered_qty <= TOL and s.status in ("buffered",
                                                  "damaged"):
            s.status = "delivered"

    def _record_food_transfer_row(self, s: Shipment, qty: float,
                                    gross: float, tax: float, net: float,
                                    operator: str) -> float:
        """Append one food_transfer leg row + the origin store debit
        (spot source only). Returns the origin-debited amount. The
        food layer's §1 read sums these rows per (origin, dest, day)."""
        origin_debited = 0.0
        if s.source == "unsold_flow" and qty > TOL:
            origin_debited = HolderBook._store_debit(
                self.cw, s.origin, "food", qty)
        self.transfers.append({
            "day": self.day, "kind": "food_transfer",
            "shipper": s.shipper_id, "operator": operator,
            "shipment": s.shipment_id, "gross": gross,
            "tax": tax, "net": net,
            "origin": s.origin, "dest": s.dest, "good": s.good,
            "qty": qty, "source": s.source,
            "origin_debited": origin_debited})
        return origin_debited

    def _settle_food_arrival(self, s: Shipment) -> None:
        """Food-arrival credit + buyer-pays-on-arrival (FT lane Q1).

        Mirrors _settle_facility_arrival for food, which that writer
        must never touch. Moves arrived qty out of the leg inbound
        buffer into the destination's operating STORE facilities
        (HolderBook._store_facilities, entity_id order), and the
        store's owner company buys it on arrival at the destination
        RETAIL price (clearing + handling, BASE_HANDLING / road) via
        the market _transfer (kind "food_transfer"). No store, no
        room, or no buyer cash -> the qty stays in the inbound buffer
        (refused lot, Q5); nothing is credited twice. The buffer
        identity is exact: the credited qty is an in_allocated move
        out of the inbound lot. The stock credit lines are identical
        to HolderBook._store_credit (same facilities, order, cap);
        the per-facility loop is used (not the helper) because cash
        must be attributed per facility (each store owner pays its
        own credit) and _store_credit returns only the total.

        Origin debit (Q1 step 1, spot source only): the origin STORE
        facility is debited via HolderBook._store_debit; the food
        layer's §4 apply covers the remainder from the storage
        reserve (town balance). A distributor-source lot is NOT
        debited at the origin: its stock already left the origin town
        at buy time and the leg draw already counted as a sale there
        (F1c); debiting the origin store would break the town
        balance. Same-country only (creation already enforces it;
        re-checked here).
        """
        if s.good != "food":
            return
        if s.unloaded_qty <= TOL or s.buffered_qty <= TOL:
            return
        reg = self._registry()
        if reg is None:
            return
        shipper = reg.companies.get(s.shipper_id)
        if shipper is None:
            return
        _creg = get_registry(self.cw)
        if (_creg is not None
                and _creg.country_of_town(s.origin) is not None
                and _creg.country_of_town(s.dest) is not None
                and _creg.country_of_town(s.origin)
                != _creg.country_of_town(s.dest)):
            return
        clearing = self._latest_clearing(s.dest, s.good)
        if clearing <= 0.0:
            return
        road = float(self._policy_for(s.dest).get("road_factor", 1.0))
        handling = BASE_HANDLING / road if road > 0 else BASE_HANDLING
        retail = clearing + handling
        if retail <= 0.0:
            return
        stores = HolderBook._store_facilities(self.cw, s.dest)
        if not stores:
            return
        room_for = getattr(self.cw, "warehouse_capacity_remaining", None)
        if room_for is None:
            return
        total_credited = 0.0
        total_amount = 0.0
        total_tax = 0.0
        total_net = 0.0
        first_buyer = ""
        remaining = s.buffered_qty
        for fac in stores:
            if remaining <= TOL:
                break
            if fac.owner_kind != "company":
                continue
            buyer = reg.companies.get(fac.owner_id)
            if buyer is None:
                continue
            room = room_for(fac, s.good)
            affordable = max(0.0, float(buyer.cash) / retail)
            credit = min(remaining, room, affordable)
            if credit <= TOL:
                continue
            amount = credit * retail
            _transfer = getattr(self.base, "_transfer", None)
            if _transfer is not None:
                paid, tax = _transfer(
                    buyer, shipper, amount, s.dest, "food_transfer")
            else:
                paid = min(amount, max(0.0, float(buyer.cash)))
                tax, net = self._tax_split(paid, s.dest)
                buyer.cash -= paid
                shipper.cash += net
            if paid <= 0.0:
                continue
            if paid < amount - 1e-9:
                credit = min(credit, paid / retail)
            if credit <= TOL:
                continue
            if not first_buyer:
                first_buyer = str(fac.owner_id)
            fac.stock[s.good] = float(fac.stock.get(s.good, 0.0)) + credit
            fac.bought[s.good] = float(fac.bought.get(s.good, 0.0)) + credit
            fac.trade_bought_amount += paid
            # FT fix (b): publish the store's arrival purchase at
            # retail (clearing + handling). The store bought this
            # food for the town's households; the pool reimburses
            # the store via pool_to_store. Same key shape as the
            # Phase 4 site: (dest town, store facility
            # entity_id). The published amount is the ACTUAL PAID
            # amount -- the same value trade_bought_amount books.
            # The base may be a stub (unit tests) without the
            # publish dicts; then there is nothing to publish to.
            _hsp = getattr(self.base, "household_store_purchases", None)
            _hsp_town = getattr(
                self.base, "household_store_purchases_by_town", None)
            if _hsp is not None and _hsp_town is not None:
                _c2key = (s.dest, str(fac.entity_id))
                _hsp[_c2key] = _hsp.get(_c2key, 0.0) + float(paid)
                _hsp_town[s.dest] = _hsp_town.get(s.dest, 0.0) + float(paid)
            for lot in self.inbound.get((s.dest, s.good), []):
                if lot[0] == s.shipment_id:
                    lot[1] -= credit
                    if lot[1] <= TOL:
                        self.inbound[(s.dest, s.good)].remove(lot)
                    break
            self._buf_terms(s.dest, s.good)["in_allocated"] += credit
            s.facility_credited_qty += credit
            s.delivered_qty += credit
            s.buffered_qty -= credit
            total_credited += credit
            total_amount += paid
            total_tax += tax
            total_net += paid - tax
            remaining -= credit
        if total_credited <= TOL:
            return
        self.food_transfer_total += total_amount
        self._record_food_transfer_row(
            s, total_credited, total_amount, total_tax, total_net,
            first_buyer)
        if s.buffered_qty <= TOL and s.status in ("buffered", "damaged"):
            s.status = "delivered"

    def _free_vehicle(self, vehicle, s: Shipment) -> None:
        """Clear leg markers; the vehicle becomes a backhaul
        candidate at its destination (or stays put if broken)."""
        for attr in ("_leg_shipment", "_leg_qty"):
            if hasattr(vehicle, attr):
                delattr(vehicle, attr)
        if vehicle.status == "operating":
            vehicle._leg_waiting = True  # type: ignore[attr-defined]
            self.delivered_vehicles[vehicle.vehicle_id] = {
                "home": s.origin, "outbound": s.shipment_id,
                "wait_days": 0}

    def _process_arrivals(self) -> None:
        veh = self._vehicles()
        # Empty returns first: marker _leg_empty, arrived home.
        for v in list(veh.vehicles.values()):
            empty_of = getattr(v, "_leg_empty", None)
            if empty_of is None or v.location == "in_transit":
                continue
            for s in self.shipments.values():
                if s.kind == "empty" and s.backhaul_of == empty_of \
                        and s.status == "in_transit" \
                        and s.vehicle_id == v.vehicle_id:
                    s.status = "empty_done"
                    self.empty_completed += 1
                    break
            if hasattr(v, "_leg_empty"):
                delattr(v, "_leg_empty")
            self.delivered_vehicles.pop(v.vehicle_id, None)
        # Leg shipments: arrivals and buffer-wait retries.
        for v in list(veh.vehicles.values()):
            marker = getattr(v, "_leg_shipment", None)
            if marker is None or v.location == "in_transit":
                continue
            s = self.shipments.get(marker)
            if s is None or s.status not in ("in_transit", "buffer_wait"):
                continue
            if s.status == "in_transit":
                s.arrival_broken = (v.status == "broken")
                if v.status == "broken":
                    self.broken_arrivals += 1
            if self._unload(s, v):
                self._free_vehicle(v, s)
            else:
                s.status = "buffer_wait"
                # Vehicle stays loaded at the destination; the
                # marker excludes it from layer dispatch (see the
                # _dispatch_for filter) until room frees.

    def _allocate_buffers(self) -> None:
        """Sell inbound buffer stock to destination backlog lots,
        oldest first, at the destination clearing price. Company
        lots pay (taxed market-transfer pattern); household lots
        are shadow deliveries (no cash account exists)."""
        reg = self._registry()
        for (town, good), lots in list(self.inbound.items()):
            backlog = self.base.backlog.get((town, good), [])
            while lots and backlog:
                sid, qty = lots[0]
                s = self.shipments.get(sid)
                if s is None:
                    lots.pop(0)
                    continue
                lot = backlog[0]
                if float(lot.qty) <= TOL:
                    backlog.pop(0)
                    continue
                take = min(qty, float(lot.qty))
                if take <= 0:
                    break
                price = self._latest_clearing(town, good)
                amount = take * price
                if lot.buyer == "household":
                    self.leg_shadow_total += amount
                    # FT lane: a food lot delivered to a household
                    # is a real arrival in the destination town
                    # (shadow cash, as before); record it for the
                    # food layer.
                    if good == "food":
                        # Shadow delivery: no cash moves, so
                        # gross is 0.0 (the leg money identity
                        # requires gross == net + tax per kind;
                        # the food layer reads qty, not gross).
                        self._record_food_transfer_row(
                            s, take, 0.0, 0.0, 0.0, "household")
                else:
                    buyer = reg.companies.get(lot.buyer) if reg else None
                    shipper = reg.companies.get(s.shipper_id) if reg else None
                    # FT lane Q5(a): a warehouse/store buyer is not
                    # a registry company; resolve it via the market
                    # adapter (owner-company cash + facility).
                    _adapter = None
                    if (buyer is None and isinstance(lot.buyer, str)
                            and lot.buyer.startswith(("warehouse:", "store:"))):
                        _bfn = getattr(self.base, "_tc1_buyer_for", None)
                        if _bfn is not None:
                            _adapter = _bfn(lot.buyer)
                        if _adapter is not None:
                            buyer = _adapter
                    if buyer is not None and shipper is not None:
                        tax, net = self._tax_split(amount, town)
                        buyer.cash -= amount
                        shipper.cash += net
                        self.buffer_sales_total += amount
                        self.transfers.append({
                            "day": self.day, "kind": "buffer_sale",
                            "shipper": s.shipper_id,
                            "operator": "",
                            "shipment": sid, "gross": amount,
                            "tax": tax, "net": net})
                        # FT lane Q5(a): credit the buying
                        # facility's stock (capacity-capped); a
                        # warehouse/store fill that pays but never
                        # credits stock is the shadow-fill defect.
                        _bfac = getattr(buyer, "facility", None)
                        _bcredit = 0.0
                        if _bfac is not None:
                            _broom = self.cw.warehouse_capacity_remaining(
                                _bfac, good)
                            _bcredit = min(take, max(0.0, _broom))
                            if _bcredit > 0:
                                _bfac.stock[good] = float(
                                    _bfac.stock.get(good, 0.0)) + _bcredit
                                _bfac.bought[good] = float(
                                    _bfac.bought.get(good, 0.0)) + _bcredit
                        # FT lane: a food lot drained from the
                        # buffer to a paying buyer is a real arrival
                        # in the destination town; record it. The
                        # row qty is the amount actually credited
                        # to the facility (_bcredit), not the full
                        # drained take: the food layer's §4
                        # in-credit (master) must match the
                        # holders' rise (facility credit), or the
                        # town balance leaks by (take - _bcredit)
                        # per lot. Only record when credited (a
                        # regular-company buyer has no facility).
                        if good == "food" and _bcredit > TOL:
                            self._record_food_transfer_row(
                                s, _bcredit, amount, tax, net,
                                str(lot.buyer))
                            self.food_transfer_total += amount
                    else:
                        self.leg_shadow_total += amount
                lot.qty -= take
                if lot.qty <= TOL:
                    backlog.pop(0)
                qty -= take
                s.delivered_qty += take
                s.buffered_qty -= take
                self._buf_terms(town, good)["in_allocated"] += take
                if qty <= TOL:
                    lots.pop(0)
                else:
                    lots[0][1] = qty
                if s.buffered_qty <= TOL and s.status in ("buffered",
                                                          "damaged"):
                    s.status = "delivered"

    def _buffer_economics(self) -> None:
        """Spoilage then holding fee on remaining buffer stock, per
        (town, good). Stock-out days counted; buffer-wait ageing and
        redirection after BUFFER_WAIT_BOUND."""
        reg = self._registry()
        govw = self._governments()
        # Spoilage + holding fee on inbound lots.
        for (town, good), lots in list(self.inbound.items()):
            rate = SPOILAGE_RATE.get(good, 0.0)
            fee_unit = self._policy_for(town)["town_fee"] \
                * self._latest_clearing(town, good)
            for lot in list(lots):
                sid, qty = lot
                s = self.shipments.get(sid)
                if s is None:
                    continue
                if rate > 0 and qty > 0:
                    spoiled = qty * rate
                    qty -= spoiled
                    s.spoiled_qty += spoiled
                    s.buffered_qty -= spoiled
                    self.spoiled_total += spoiled
                    self._buf_terms(town, good)["in_spoiled"] += spoiled
                if fee_unit > 0 and qty > 0:
                    fee = fee_unit * qty
                    shipper = reg.companies.get(s.shipper_id) if reg else None
                    if shipper is not None:
                        shipper.cash -= fee
                        if govw is not None:
                            try:
                                govw.governments[
                                    f"town_{town.lower()}"].add_revenue(fee)
                            except Exception:
                                pass
                        s.holding_paid += fee
                        self.holding_total += fee
                lot[1] = qty
                if qty <= TOL:
                    lots.remove(lot)
                    if s.buffered_qty <= TOL and s.status in ("buffered",
                                                              "damaged"):
                        s.status = "delivered"
            # Stock-out: empty buffer while backlog exists.
            stock = sum(q for _sid, q in lots)
            if stock <= TOL and self._backlog_total(town, good) > 0:
                self.stockout_days[(town, good)] = \
                    self.stockout_days.get((town, good), 0) + 1
        # Spoilage + holding fee on outbound staged lots.
        for (town, good), lots in list(self.outbound.items()):
            rate = SPOILAGE_RATE.get(good, 0.0)
            fee_unit = self._policy_for(town)["town_fee"] \
                * self._latest_clearing(town, good)
            for lot in list(lots):
                sid, qty = lot
                s = self.shipments.get(sid)
                if s is None or s.status != "staged":
                    continue
                if rate > 0 and qty > 0:
                    spoiled = qty * rate
                    qty -= spoiled
                    s.spoiled_qty += spoiled
                    self.spoiled_total += spoiled
                    self._buf_terms(town, good)["out_spoiled"] += spoiled
                if fee_unit > 0 and qty > 0:
                    fee = fee_unit * qty
                    shipper = reg.companies.get(s.shipper_id) if reg else None
                    if shipper is not None:
                        shipper.cash -= fee
                        if govw is not None:
                            try:
                                govw.governments[
                                    f"town_{town.lower()}"].add_revenue(fee)
                            except Exception:
                                pass
                        s.holding_paid += fee
                        self.holding_total += fee
                lot[1] = qty
                if qty <= TOL:
                    lots.remove(lot)
        # Buffer-wait ageing + redirection.
        veh = self._vehicles()
        for s in list(self.shipments.values()):
            if s.status != "buffer_wait":
                continue
            s.buffer_wait_days += 1
            if s.buffer_wait_days <= BUFFER_WAIT_BOUND:
                continue
            # Redirect to the nearest backbone town with room, in
            # the SAME country: redirecting a buffer across a
            # border would move goods between countries with no
            # customs mechanism (phase-2 refusal by construction).
            from world_sim.country_registry import get_registry
            _dest_country = get_registry(self.cw).country_of_town(s.dest)
            cands = []
            for t in get_registry(self.cw).towns_in_order():
                if t == s.dest:
                    continue
                if get_registry(self.cw).country_of_town(t) != _dest_country:
                    continue
                dist = self._route_km(s.dest, t)
                if dist is None:
                    continue
                if self._inbound_stock(t, s.good) + s.loaded_qty \
                        <= BUFFER_CAPACITY:
                    cands.append((dist, t))
            if not cands:
                self.redirect_extended += 1
                continue
            cands.sort()
            new_dest = cands[0][1]
            v = veh.vehicles.get(s.vehicle_id)
            if v is None or v.location != s.dest \
                    or v.status != "operating":
                self.redirect_extended += 1
                continue
            new_id = self._next_id("ship")
            new_s = Shipment(
                shipment_id=new_id, good=s.good, qty=s.loaded_qty,
                origin=s.dest, dest=new_dest, shipper_id=s.shipper_id,
                shipper_name=s.shipper_name, kind=s.kind,
                contract_id=s.contract_id, status="staged",
                staged_day=self.day, published_day=self.day,
                first_published_day=self.day, backhaul_of=s.backhaul_of,
                redirected_from=s.shipment_id, source="redirect")
            self.shipments[new_id] = new_s
            self.outbound.setdefault((s.dest, s.good), []).append(
                [new_id, s.loaded_qty])
            self._buf_terms(s.dest, s.good)["out_staged"] += s.loaded_qty
            s.status = "redirected"
            self.redirects += 1
            # The waiting vehicle departs leg-side at once with the
            # redirected load (it is already loaded; the queue
            # would skip a marked vehicle).
            if hasattr(v, "_leg_shipment"):
                delattr(v, "_leg_shipment")
            if hasattr(v, "_leg_qty"):
                delattr(v, "_leg_qty")
            if self._depart_leg_side(v, s.dest, new_dest, new_s):
                self._outbound_take(new_id, new_s.loaded_qty)
                self._charge_freight(new_s, v,
                                     veh.operators.get(v.owner_id))

    # -- leg-side departures ----------------------------------------------
    def _depart_leg_side(self, vehicle, origin: str, dest: str,
                         shipment, marker: str = "shipment") -> bool:
        """Departure mechanics for legs the queue cannot serve:
        empty returns, redirects, and layer-goods backhaul. Mirrors
        _dispatch_for commercial mechanics (driver, roll, fuel,
        wear) without touching layer queues or counters."""
        from world_sim.vehicles import (SPECS, FUEL_PRICE, REPAIR_DAYS,
                                      breakdown_prob, travel_days,
                                      md5_offset, clamp)
        from world_sim.wage_service import published_blended_wage
        veh = self._vehicles()
        driver = None
        for d in veh.drivers.values():
            if d.town == origin and d.status == "available" and d.licensed:
                driver = d
                break
        if driver is None:
            return False
        dist = self._route_km(origin, dest)
        if dist is None:
            return False
        road = veh._road(origin, dest)
        roll = md5_offset(f"dep|{vehicle.vehicle_id}|{self.day}")
        if roll < breakdown_prob(vehicle.condition, True):
            vehicle.status = "broken"
            vehicle.repair_days_left = REPAIR_DAYS
            veh.breakdowns += 1
            return False
        fuel_need = dist * SPECS[vehicle.spec]["fuel"]
        if veh.fuel_stock.get(origin, 0.0) < fuel_need:
            veh.grounded_days += 1
            veh.fuel_shortage_days[origin] = \
                veh.fuel_shortage_days.get(origin, 0) + 1
            self.leg_grounded += 1
            return False
        veh.fuel_stock[origin] -= fuel_need
        veh.fuel_consumed += fuel_need
        fuel_cost = fuel_need * FUEL_PRICE
        op = veh.operators.get(vehicle.owner_id)
        if op is not None:
            op.cash -= fuel_cost
            op.fuel_total += fuel_cost
        veh.fuel_fund += fuel_cost
        veh.fuel_fund_in += fuel_cost
        travel = travel_days(vehicle.spec, dist, road.condition)
        wage = travel * published_blended_wage(self.cw, origin)
        if op is not None:
            op.cash -= wage
            op.wages_total += wage
        self.leg_wages_total += wage
        vehicle.location = "in_transit"
        vehicle.dest = dest
        vehicle.arrival_day = self.day + travel
        vehicle.driver_id = driver.driver_id
        vehicle.licensed_driver = True
        driver.status = "in_transit"
        vehicle.odometer_km += dist
        vehicle.condition = clamp(vehicle.condition - 0.002
                                  - dist / 50000.0, 0.0, 1.0)
        vehicle.trips += 1
        road.trips += 1
        if hasattr(vehicle, "_leg_waiting"):
            delattr(vehicle, "_leg_waiting")
        if shipment is not None and marker == "shipment":
            shipment.status = "in_transit"
            shipment.depart_day = self.day
            shipment.arrival_day = vehicle.arrival_day
            shipment.vehicle_id = vehicle.vehicle_id
            shipment.loaded_qty = float(
                getattr(vehicle, "_leg_qty", shipment.qty))
            vehicle._leg_shipment = shipment.shipment_id
            vehicle._leg_qty = shipment.loaded_qty
        elif shipment is not None and marker == "empty":
            shipment.status = "in_transit"
            shipment.depart_day = self.day
            shipment.arrival_day = vehicle.arrival_day
            shipment.vehicle_id = vehicle.vehicle_id
            vehicle._leg_empty = shipment.backhaul_of
        elif shipment is not None and marker == "layer":
            shipment.status = "in_transit"
            shipment.depart_day = self.day
            shipment.arrival_day = vehicle.arrival_day
            shipment.vehicle_id = vehicle.vehicle_id
        return True

    # -- shipment creation -----------------------------------------------
    def _stage(self, s: Shipment, qty: float) -> None:
        """Stage a shipment's quantity in its origin outbound buffer
        (the staged_in term of the outbound buffer identity)."""
        self.outbound.setdefault((s.origin, s.good), []).append(
            [s.shipment_id, qty])
        self._buf_terms(s.origin, s.good)["out_staged"] += qty

    def _new_shipment(self, good: str, qty: float, origin: str, dest: str,
                      shipper_id: str, shipper_name: str, kind: str,
                      source: str, contract_id: str = "",
                      backhaul_of: str = "") -> Shipment:
        s = Shipment(
            shipment_id=self._next_id("ship"), good=good, qty=qty,
            origin=origin, dest=dest, shipper_id=shipper_id,
            shipper_name=shipper_name, kind=kind, contract_id=contract_id,
            status="staged", staged_day=self.day,
            published_day=self.day, first_published_day=self.day,
            backhaul_of=backhaul_of, source=source)
        self.shipments[s.shipment_id] = s
        self._stage(s, qty)
        return s

    def _leg_cost(self, origin: str, dest: str, spec: str,
                  travel: int) -> Optional[float]:
        """Fuel + driver wage + maintenance share for one leg, no
        empty multiplier (the backhaul cover test, D-B1)."""
        from world_sim.vehicles import SPECS, FUEL_PRICE
        from world_sim.wage_service import published_blended_wage
        dist = self._route_km(origin, dest)
        if dist is None:
            return None
        fuel = dist * SPECS[spec]["fuel"] * FUEL_PRICE
        wage = travel * published_blended_wage(self.cw, origin)
        maint = dist * SPECS[spec]["maint"] / SPECS[spec]["speed"]
        return fuel + wage + maint

    def _successor_stock_guarded(self, d) -> bool:
        """Successor S1 guard (register 6131): operating
        distributor CFacility stock of a wholesale good
        (tools / housing_material) never leaves inter-town
        on the transport leg -- shipment creation, backhaul
        and the contract path all exclude it before any
        stock drain or cash movement. Same-town wholesale
        links are its only exit besides spoilage/closure;
        inter-town named-good movement stays filed-0 until
        its own lane. Keyed to the facility record, not
        company kind alone: a legacy distributor with no
        S1 facility, any other good, and the both-off
        control are untouched."""
        if getattr(d, "good", "") not in (
                "tools", "housing_material"):
            return False
        if getattr(d, "status", "") != "operating":
            return False
        if getattr(self.base, "_successor_off", False):
            return False
        fid = getattr(d, "facility_id", "") or ""
        if not fid:
            return False
        fac = getattr(self.cw, "facilities", {}).get(fid)
        return (fac is not None
                and getattr(fac, "kind", "") == "distributor"
                and getattr(fac, "status", "") == "operating"
                and getattr(fac, "town", "") == d.town)

    def _scan_backhaul(self) -> None:
        """Return-leg decision for every delivered vehicle sitting at
        a non-home town: scan contract -> distributor -> spot ->
        generic layer demand; wait up to BACKHAUL_WAIT_BOUND days;
        then a priced empty return charged to the outbound account."""
        from world_sim.vehicles import SPECS, travel_days
        veh = self._vehicles()
        reg = self._registry()
        for vid, rec in list(self.delivered_vehicles.items()):
            v = veh.vehicles.get(vid)
            if v is None or v.status == "scrapped":
                del self.delivered_vehicles[vid]
                continue
            if v.location == "in_transit":
                # Left on layer business (no leg marker) or broken
                # mid-trip: it is no longer a backhaul candidate.
                if getattr(v, "_leg_shipment", None) is None \
                        and getattr(v, "_leg_empty", None) is None:
                    del self.delivered_vehicles[vid]
                    self.layer_taken += 1
                continue
            town = v.location
            home = rec["home"]
            if town == home or v.status != "operating":
                continue
            road = veh._road(town, home)
            dist = road.distance
            travel = travel_days(v.spec, dist, road.condition)
            cost = self._leg_cost(town, home, v.spec, travel)
            loaded = False
            # (a) Contract shipments due from this town to home.
            # Live scan: merged contracts are same-town (D-C1), so
            # this is structurally empty in-run; the scan still runs.
            if reg is not None:
                for c in self.base.contracts.values():
                    if c.status != "live":
                        continue
                    buyer = reg.companies.get(c.buyer_id)
                    seller = reg.companies.get(c.seller_id)
                    if buyer is None or seller is None:
                        continue
            # (b) Distributor stock movement to a home shortage.
            has_staged_backhaul = any(
                s.status == "staged"
                and s.backhaul_of == rec["outbound"]
                for s in self.shipments.values())
            if not loaded and not has_staged_backhaul:
                for d in self.base.distributors.values():
                    if d.town != town or d.status != "operating" \
                            or d.stock <= 0 \
                            or self._successor_stock_guarded(d):
                        continue
                    if not self._shortage_signal(home, d.good):
                        continue
                    need = self._backlog_total(home, d.good)
                    if need <= 0:
                        continue
                    qty = min(d.stock, need, self._fleet_cap())
                    if qty <= 0:
                        continue
                    value = qty * self._latest_clearing(home, d.good)
                    if cost is not None and value < cost:
                        continue
                    # BA1: external exit debited through the
                    # distributor facility exactly once.
                    _debit = getattr(self.base, "_dist_debit", None)
                    if _debit is not None:
                        _debit(d, qty, 0.0, buyer_id="",
                               seller_id=d.company_id,
                               link="transport_exit", amount=0.0,
                               reason="transport_exit", dest=home)
                    else:
                        d.stock -= qty
                    # Border-trade fix F1c: goods leaving a
                    # distributor's stock on a leg shipment are
                    # sold out of that distributor (the leg system
                    # accounts for them in transit/buffer/delivered
                    # and sells them from the destination buffer,
                    # never from a distributor).  Without this the
                    # distributor stock identity (bought - sold -
                    # spoiled = stock) breaks by exactly the shipped
                    # quantity -- proved by the second entry City metal
                    # D57: 5.0 + 3.2029 staged = 8.202884 off.
                    d.sold_total += qty
                    d.handled_total += qty
                    self._new_shipment(
                        d.good, qty, town, home, d.company_id, d.name,
                        "distributor", "distributor_stock",
                        backhaul_of=rec["outbound"])
                    loaded = True
                    break
            # (c) Spot backlog from this town to home.
            if not loaded and not has_staged_backhaul:
                for good in REF_PRICE:
                    need = self._backlog_total(home, good)
                    if need <= 0:
                        continue
                    flow = self._unsold_remaining(town, good)
                    if flow <= 0:
                        continue
                    qty = min(flow, need, self._fleet_cap())
                    if qty <= 0:
                        continue
                    value = qty * self._latest_clearing(home, good)
                    if cost is not None and value < cost:
                        continue
                    self.staged_flow[(town, good, self.day)] = \
                        self.staged_flow.get((town, good, self.day), 0.0) \
                        + qty
                    shipper = self._largest_producer(town, good)
                    if shipper is None:
                        continue
                    # BA2: staging debits named producer ops
                    # pro-rata by held stock, exactly once;
                    # staged_flow is guard/mirror only.
                    _stage = getattr(
                        self.base, "_producer_stage_debit", None)
                    if _stage is not None:
                        _stage(town, good, qty,
                               "transport_stage", home)
                    self._new_shipment(
                        good, qty, town, home, shipper.entity_id,
                        shipper.name, "spot", "unsold_flow",
                        backhaul_of=rec["outbound"])
                    loaded = True
                    break
            # (d) Generic layer demand as residual fill (layer goods,
            # layer accounting -- never a market shipment).
            if not loaded:
                q = veh.goods_queue.get((town, home), 0.0)
                if q > 0:
                    qty = min(q, SPECS[v.spec]["goods"])
                    value = qty * FREIGHT_UNIT_LAYER
                    if cost is None or value >= cost:
                        veh.goods_queue[(town, home)] = q - qty
                        veh.goods_in_transit += qty
                        op = veh.operators.get(v.owner_id)
                        rev = qty * FREIGHT_UNIT_LAYER
                        if op is not None:
                            op.cash += rev
                            op.revenue_total += rev
                        if self._depart_leg_side(v, town, home, None,
                                                 marker="layer"):
                            v.goods_load = qty
                            self.layer_backhaul_loads += 1
                            self.layer_backhaul_qty += qty
                            del self.delivered_vehicles[vid]
                            loaded = True
            if loaded:
                # Vehicle stays a candidate until dispatch takes it;
                # wait_days keeps counting only while it sits.
                continue
            rec["wait_days"] += 1
            if rec["wait_days"] >= BACKHAUL_WAIT_BOUND:
                # Priced empty return, charged to the outbound
                # shipment's freight account (D: multiplier revenue
                # collected on the outbound leg covers it in
                # aggregate; attribution is per-shipment).
                out = self.shipments.get(rec["outbound"])
                empty = Shipment(
                    shipment_id=self._next_id("ship"), good="", qty=0.0,
                    origin=town, dest=home,
                    shipper_id=out.shipper_id if out else "",
                    shipper_name=out.shipper_name if out else "",
                    kind="empty", status="staged", staged_day=self.day,
                    published_day=self.day,
                    first_published_day=self.day,
                    backhaul_of=rec["outbound"], source="empty")
                self.shipments[empty.shipment_id] = empty
                if self._depart_leg_side(v, town, home, empty,
                                         marker="empty"):
                    from world_sim.vehicles import SPECS as _SP, FUEL_PRICE as _FP
                    from world_sim.wage_service import \
                        published_blended_wage as _pbw
                    travel2 = max(1, empty.arrival_day - self.day)
                    fuel_c = dist * _SP[v.spec]["fuel"] * _FP
                    wage_c = travel2 * _pbw(self.cw, town)
                    empty_cost = fuel_c + wage_c
                    if out is not None:
                        out.empty_cost += empty_cost
                    self.empty_returns += 1
                    del self.delivered_vehicles[vid]
                else:
                    # No driver/fuel: keep waiting, retry tomorrow.
                    self.shipments.pop(empty.shipment_id, None)

    def _largest_producer(self, town: str, good: str):
        reg = self._registry()
        if reg is None:
            return None
        best = None
        best_cap = -1.0
        for op in self.cw.operations.values():
            if op.town != town or op.output != good:
                continue
            comp = reg.company_for_source(op.entity_id)
            if comp is None:
                continue
            if op.effective_capacity > best_cap:
                best_cap = op.effective_capacity
                best = comp
        return best

    def _create_shipments(self) -> None:
        """Create shipments from today's measured market state, in
        priority order: contract, distributor, spot (O7). Creation
        qty is capped at fleet capacity (D-SZ1) and at the
        destination's remaining unfilled backlog today."""
        reg = self._registry()
        if reg is None:
            return
        cap = self._fleet_cap()
        if cap <= 0:
            return
        # REGISTRY (phase 2): destinations are the registry towns
        # in cw.towns; every source below is filtered to the
        # destination's country (no cross-border shipments before
        # the border core builds crossings/customs).
        from world_sim.country_registry import get_registry
        _creg = get_registry(self.cw)
        for dest in _creg.towns_in_order():
            if dest not in self.cw.towns:
                continue
            for good in REF_PRICE:
                backlog = self._backlog_total(dest, good)
                if backlog <= 0:
                    continue
                created = self.created_today.get((dest, good), 0.0)
                need = backlog - created
                if need <= 0:
                    continue
                # Overstock gate (vacuous while backlog exists, but
                # kept: no new inbound above 90% with no backlog).
                if self._inbound_stock(dest, good) >= \
                        BUFFER_REFUSAL_SHARE * BUFFER_CAPACITY \
                        and backlog <= 0:
                    continue
                # (a) Cross-town contracts (D-C1: none live).
                for c in self.base.contracts.values():
                    if c.status != "live" or c.good != good:
                        continue
                    buyer = reg.companies.get(c.buyer_id)
                    seller = reg.companies.get(c.seller_id)
                    if buyer is None or seller is None:
                        continue
                    if buyer.town == dest and seller.town != dest \
                            and _creg.country_of_town(seller.town) == \
                            _creg.country_of_town(dest):
                        origin = seller.town
                        avail = 0.0
                        source = ""
                        dist_seller = None
                        for d in self.base.distributors.values():
                            if d.company_id == c.seller_id \
                                    and d.status == "operating":
                                dist_seller = d
                                break
                        if dist_seller is not None and dist_seller.stock > 0 \
                                and not self._successor_stock_guarded(
                                    dist_seller):
                            avail = dist_seller.stock
                            source = "distributor_stock"
                        else:
                            avail = self._unsold_remaining(origin, good)
                            source = "unsold_flow"
                        qty = min(c.daily_share, avail, cap, need)
                        if qty <= 0:
                            continue
                        if source == "distributor_stock":
                            _debit = getattr(
                                self.base, "_dist_debit", None)
                            if _debit is not None:
                                _debit(dist_seller, qty, 0.0,
                                       buyer_id=c.buyer_id,
                                       seller_id=c.seller_id,
                                       link="transport_exit",
                                       amount=0.0,
                                       reason="transport_exit",
                                       dest=dest)
                            else:
                                dist_seller.stock -= qty
                            # F1c (see backhaul path): a leg draw
                            # from distributor stock is a sale out
                            # of that distributor.
                            dist_seller.sold_total += qty
                            dist_seller.handled_total += qty
                        else:
                            self.staged_flow[(origin, good, self.day)] = \
                                self.staged_flow.get(
                                    (origin, good, self.day), 0.0) + qty
                            _stage = getattr(
                                self.base,
                                "_producer_stage_debit", None)
                            if _stage is not None:
                                _stage(origin, good, qty,
                                       "transport_stage",
                                       c.buyer_id)
                        self._new_shipment(
                            good, qty, origin, dest, c.seller_id,
                            c.seller_name, "contract", source,
                            contract_id=c.contract_id)
                        self.created_today[(dest, good)] = \
                            self.created_today.get((dest, good), 0.0) + qty
                        need -= qty
                        if need <= 0:
                            break
                if need <= 0:
                    continue
                # (b) Distributor stock movement to a shortage.
                if self._shortage_signal(dest, good):
                    for d in self.base.distributors.values():
                        if d.town == dest or d.status != "operating" \
                                or d.good != good or d.stock <= 0 \
                                or self._successor_stock_guarded(d):
                            continue
                        if _creg.country_of_town(d.town) != \
                                _creg.country_of_town(dest):
                            continue
                        qty = min(d.stock, need, cap)
                        if qty <= 0:
                            continue
                        _debit = getattr(self.base, "_dist_debit", None)
                        if _debit is not None:
                            _debit(d, qty, 0.0, buyer_id="",
                                   seller_id=d.company_id,
                                   link="transport_exit", amount=0.0,
                                   reason="transport_exit", dest=dest)
                        else:
                            d.stock -= qty
                        # F1c (see backhaul path): a leg draw
                        # from distributor stock is a sale out
                        # of that distributor.
                        d.sold_total += qty
                        d.handled_total += qty
                        self._new_shipment(
                            good, qty, d.town, dest, d.company_id, d.name,
                            "distributor", "distributor_stock")
                        self.created_today[(dest, good)] = \
                            self.created_today.get((dest, good), 0.0) + qty
                        need -= qty
                        if need <= 0:
                            break
                if need <= 0:
                    continue
                # (c) Spot backlog from the largest-surplus town.
                best_origin = None
                best_flow = 0.0
                for origin in _creg.towns_in_order():
                    if origin == dest or origin not in self.cw.towns:
                        continue
                    if _creg.country_of_town(origin) != \
                            _creg.country_of_town(dest):
                        continue
                    flow = self._unsold_remaining(origin, good)
                    if flow > best_flow:
                        best_flow = flow
                        best_origin = origin
                if best_origin is not None and best_flow > 0:
                    shipper = self._largest_producer(best_origin, good)
                    if shipper is not None:
                        qty = min(best_flow, need, cap)
                        if qty > 0:
                            self.staged_flow[
                                (best_origin, good, self.day)] = \
                                self.staged_flow.get(
                                    (best_origin, good, self.day), 0.0) + qty
                            _stage = getattr(
                                self.base,
                                "_producer_stage_debit", None)
                            if _stage is not None:
                                _stage(best_origin, good, qty,
                                       "transport_stage", dest)
                            self._new_shipment(
                                good, qty, best_origin, dest,
                                shipper.entity_id, shipper.name, "spot",
                                "unsold_flow")
                            self.created_today[(dest, good)] = \
                                self.created_today.get((dest, good), 0.0) \
                                + qty

    def _publish_queue(self) -> None:
        """Tomorrow's shipment queue onto cw, in priority order
        (contract, distributor, spot; oldest staged first). Queue
        qty is the CURRENT staged lot qty (spoilage may have
        shrunk it since creation)."""
        staged = [s for s in self.shipments.values()
                  if s.status == "staged"]
        staged.sort(key=lambda s: (PRIORITY.get(s.kind, 3),
                                   s.staged_day, s.shipment_id))
        queue = []
        for s in staged:
            if s.first_published_day == 0:
                s.first_published_day = self.day
                s.published_day = self.day
                s.aged_days = 0
            elif s.published_day < self.day:
                s.aged_days += (self.day - s.published_day)
                s.published_day = self.day
            qty = s.qty
            for lot in self.outbound.get((s.origin, s.good), []):
                if lot[0] == s.shipment_id:
                    qty = lot[1]
                    break
            queue.append({"shipment_id": s.shipment_id, "good": s.good,
                          "qty": qty, "origin": s.origin, "dest": s.dest,
                          "priority": PRIORITY.get(s.kind, 3)})
        self.cw.leg_shipments_next = queue

    # -- validation / totals ----------------------------------------------
    def validate(self):
        checks, gaps = [], []
        passed, base_checks, base_gaps = self.base.validate()
        checks.extend(base_checks)
        gaps.extend(base_gaps)
        if not self.leg_enabled:
            checks.append("leg disabled: layer-off control, base only")
            return len(gaps) == 0, checks, gaps
        self._ensure_state()
        # Freight identity (with transfer + buffer-wait terms, see
        # module header): shipped = arrived + in_transit + lost +
        # transferred + buffer_wait. Empty returns carry 0 goods.
        shipped = arrived = intransit = lost = transferred = bufwait = 0.0
        for s in self.shipments.values():
            if s.kind == "empty":
                continue
            if s.status == "redirected":
                transferred += s.loaded_qty
            elif s.status == "in_transit":
                shipped += s.loaded_qty
                intransit += s.loaded_qty
            elif s.status in ("buffered", "delivered", "damaged"):
                shipped += s.loaded_qty
                arrived += s.unloaded_qty
                lost += s.damaged_qty
            elif s.status == "buffer_wait":
                shipped += s.loaded_qty
                bufwait += s.loaded_qty
        if abs(shipped - (arrived + intransit + lost + transferred
                          + bufwait)) > TOL:
            gaps.append(
                f"freight identity gap: shipped {shipped:.4f} vs "
                f"arrived {arrived:.4f} + in_transit {intransit:.4f} + "
                f"lost {lost:.4f} + transferred {transferred:.4f} + "
                f"buffer_wait {bufwait:.4f}")
        else:
            checks.append(
                f"freight identity holds: shipped {shipped:.2f} = "
                f"arrived {arrived:.2f} + in_transit {intransit:.2f} + "
                f"lost {lost:.4f} + transferred {transferred:.4f} + "
                f"buffer_wait {bufwait:.2f}")
        # Fleet identity (refines vehicles manufactured-scrapped).
        veh = self._vehicles()
        if veh is not None:
            operating = sum(1 for v in veh.vehicles.values()
                            if v.status == "operating"
                            and v.location != "in_transit")
            intransit_v = sum(1 for v in veh.vehicles.values()
                              if v.location == "in_transit")
            broken = sum(1 for v in veh.vehicles.values()
                         if v.status == "broken")
            scrapped = sum(1 for v in veh.vehicles.values()
                           if v.status == "scrapped")
            if veh.manufactured != operating + intransit_v + broken \
                    + scrapped:
                gaps.append(
                    f"fleet identity gap: manufactured "
                    f"{veh.manufactured} vs operating {operating} + "
                    f"in_transit {intransit_v} + broken {broken} + "
                    f"scrapped {scrapped}")
            else:
                checks.append(
                    f"fleet identity holds: manufactured "
                    f"{veh.manufactured} = operating {operating} + "
                    f"in_transit {intransit_v} + broken {broken} + "
                    f"scrapped {scrapped}")
        # Staff identity (converted-holder, D-S1).
        reg = self._register()
        _exp = self._find_obj("ExpansionWorld")
        def _country_of(_town: str):
            if _exp is not None:
                for _s in _exp.settlements:
                    if _s.name == _town:
                        return _exp._settlement_country(_s)
            return None
        schecks, sgaps = reg.validate(cw=self.cw, country_of=_country_of)
        checks.extend(schecks)
        gaps.extend(sgaps)
        # Buffer identities, per (town, good).
        worst = 0.0
        for (town, good), terms in self.buf_terms.items():
            in_stock = self._inbound_stock(town, good)
            # Inbound: arrived = allocated + spoiled + closing +
            # shipped_out (redirects out of the inbound buffer;
            # zero in practice, since redirects leave buffer_wait
            # before unloading -- kept so the term is explicit).
            in_gap = abs(terms["in_arrived"]
                         - (terms["in_allocated"] + terms["in_spoiled"]
                            + in_stock + terms["in_shipped_out"]))
            out_stock = sum(q for _sid, q in
                            self.outbound.get((town, good), []))
            out_gap = abs(terms["out_staged"]
                          - (terms["out_shipped"] + terms["out_spoiled"]
                             + out_stock))
            worst = max(worst, in_gap, out_gap)
            if in_gap > TOL or out_gap > TOL:
                gaps.append(
                    f"buffer identity gap ({town}, {good}): "
                    f"in {in_gap:.6f}, out {out_gap:.6f}")
        if worst <= TOL:
            checks.append(
                f"buffer identities hold on {len(self.buf_terms)} "
                f"(town, good) pairs (worst gap {worst:.2e})")
        # Lag identity with ageing (D-LAG).
        lag_bad = 0
        for s in self.shipments.values():
            if s.status == "in_transit" and s.kind != "empty" \
                    and not s.redirected_from:
                expect = s.first_published_day + 1 + s.aged_days
                if s.depart_day != expect:
                    lag_bad += 1
        if lag_bad:
            gaps.append(f"lag identity violated on {lag_bad} shipments")
        else:
            checks.append("lag identity holds (depart = first publish "
                          "+ 1 + aged days)")
        # Money identities per transfer class (gross = net + tax).
        for kind in sorted({t["kind"] for t in self.transfers}):
            gross = sum(t["gross"] for t in self.transfers
                        if t["kind"] == kind)
            net = sum(t["net"] for t in self.transfers
                      if t["kind"] == kind)
            tax = sum(t["tax"] for t in self.transfers
                      if t["kind"] == kind)
            if abs(gross - (net + tax)) > TOL:
                gaps.append(f"transfer identity gap ({kind}): "
                            f"{gross:.2f} vs {net:.2f} + {tax:.2f}")
        checks.append(
            f"transfer identities checked on {len(self.transfers)} "
            f"leg transfers")
        # No vehicle carries two leg shipments; no shipment loads
        # twice (loaded_qty set once, at confirmation/departure).
        seen = set()
        for v in (veh.vehicles.values() if veh is not None else []):
            marker = getattr(v, "_leg_shipment", None)
            if marker is not None:
                if marker in seen:
                    gaps.append(f"vehicle double-load on {marker}")
                seen.add(marker)
        # Shipment status sanity: every staged shipment is queued.
        queued = {q["shipment_id"]
                  for q in getattr(self.cw, "leg_shipments_next", [])}
        for s in self.shipments.values():
            if s.status == "staged" and s.shipment_id not in queued:
                gaps.append(f"staged shipment {s.shipment_id} not queued")
                break
        else:
            checks.append("all staged shipments published in queue")
        # FT lane C6: a recorded _tax_split drop is a silent tax
        # loss and fails validate loud, never silently.
        _drops = getattr(self, "tax_split_drops", None) or []
        if _drops:
            gaps.append(
                f"tax_split dropped {_drops[0]['amount']:.2f} to "
                f"{_drops[0]['government']} on day "
                f"{_drops[0]['day']} ({len(_drops)} drops total)")
        else:
            checks.append("tax_split: no dropped tier credits")
        return len(gaps) == 0, checks, gaps

    def totals(self) -> Dict[str, float]:
        veh = self._vehicles()
        return {
            "shipments": float(len(self.shipments)),
            "shipped_qty": float(sum(
                s.loaded_qty for s in self.shipments.values()
                if s.kind != "empty" and s.status in (
                    "in_transit", "buffered", "delivered", "damaged",
                    "buffer_wait", "redirected"))),
            "delivered_qty": float(sum(
                s.delivered_qty for s in self.shipments.values())),
            "damaged_qty": float(sum(
                s.damaged_qty for s in self.shipments.values())),
            "freight_gross": self.freight_gross_total,
            "freight_tax": self.freight_tax_total,
            "freight_net": self.freight_net_total,
            "buffer_sales": self.buffer_sales_total,
            "facility_arrival_sales": self.facility_arrival_total,
            "holding_fees": self.holding_total,
            "spoiled": self.spoiled_total,
            "leg_wages": self.leg_wages_total,
            "leg_shadow": self.leg_shadow_total,
            "empty_returns": float(self.empty_returns),
            "empty_completed": float(self.empty_completed),
            "layer_backhaul_loads": float(self.layer_backhaul_loads),
            "layer_backhaul_qty": self.layer_backhaul_qty,
            "redirects": float(self.redirects),
            "broken_arrivals": float(self.broken_arrivals),
            "register_entries": float(len(self._register().entries)),
            "unbacked_claims": float(len(self._register().unbacked)),
            "stockout_days": float(sum(self.stockout_days.values())),
            "vehicles": float(len(veh.vehicles)) if veh else 0.0,
            "layer_taken": float(self.layer_taken),
        }

    def leg_summary(self) -> Dict[str, object]:
        reg = self._register()
        return {
            "day": self.day,
            "shipments": len(self.shipments),
            "by_status": {st: sum(1 for s in self.shipments.values()
                                  if s.status == st)
                          for st in ("staged", "in_transit", "buffer_wait",
                                     "buffered", "delivered", "damaged",
                                     "redirected", "empty_done")},
            "by_kind": {k: sum(1 for s in self.shipments.values()
                               if s.kind == k)
                        for k in ("contract", "distributor", "spot",
                                  "empty")},
            "totals": self.totals(),
            "register_entries": len(reg.entries),
            "unbacked": reg.unbacked,
            "driver_counts_latest": self.driver_counts_log[-1]
            if self.driver_counts_log else None,
        }

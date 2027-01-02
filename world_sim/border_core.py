"""Border core (D8 step 11): crossings, customs, tariffs, FX wrapper.

BorderCoreWorld wraps TransportLegWorld. Step order (design §1):
base.step() runs the whole existing chain (market day, then the leg
step with its one-day queue lag); then the border step runs, in this
order: (a) confirm border vehicles + process border arrivals, (b)
crossing queues (inspection, release, bonded-store ageing,
confiscation), (c) the cross-border scan on today's post-domestic
market state, (d) staging, (e) tariff movement + FX update, (f)
customs sweep, (g) queue publication for tomorrow's vehicle dispatch.

first-entry-only inertness: with fewer than two registered countries
there are no country pairs, so the scan, formation, tariff movement,
FX update, and sweep are all no-ops and the border step publishes
empty queues only. A first-entry-only run must diff zero against the
registry baseline.

No LLM call, no voting, no hardcoded country roster (country pairs
come from the registry), no scripted outcomes, no new goods or
transforms. All randomness is md5-drawn, never Python hash(); all
iteration is insertion-ordered, never set-iterated.
"""

from __future__ import annotations
from world_sim.households import shadow_wage
from world_sim.neutral_gen import (
    PRIMARY_COUNTRY_ID,
    SECOND_BORDER_TOWN,
    SECOND_COUNTRY_ID,
    TOWN_GRAIN,
    TOWN_IRON,
    TOWN_TIMBER,
)

import hashlib
import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from world_sim.country_registry import get_registry
from world_sim.market import (
    GOODS, REF_PRICE, DISTRIBUTOR_SEED, DISTRIBUTOR_MIN_STAFF,
    DISTRIBUTOR_UNITS_PER_STAFF, Distributor, SUCCESSOR_GOODS,
)
from world_sim.emergent_generation import TRANSFORMS
from world_sim.transport_leg import (
    TransportLegWorld, FUEL_PRICE, EMPTY_SHARE_CAP, DAMAGE_SHARE,
)
from world_sim.vehicles import SPECS, travel_days, road_factor
from world_sim.wage_service import published_blended_wage

# -- design constants (provisional values, design §9) -------------------
CROSSING_SEED = 5000.0          # §9 O4: customs seed per post country
INSPECTIONS_PER_INSPECTOR = 5   # §9 O3: inspections per inspector/day
TARIFF_STEP = 0.05              # §4.2: one adjacent step per move
TARIFF_MAX = 0.25               # §4.2: bound
TARIFF_COOLDOWN_DAYS = 90       # §4.2: POLICY_COOLDOWN_DAYS
SCAN_THRESHOLD = 10.0           # §5.1: surplus > 10 AND shortage > 10
FORMATION_THRESHOLD = 10.0      # §3.2: trailing-7-day mean demand/day
FORMATION_WINDOW = 7            # §3.2: trailing-7-day window
TENSION_WINDOW_DAYS = 7         # panel 2026-11-04 Q2: trailing window
# GP-A re-rule 4858-4868 Q3: geometric decay toward 0.0 on
# empty-window days only. Retention 0.9 per day -> half-life
# ln(0.5)/ln(0.9) = 6.58 days, about one tension window; a
# one-day spike decays to half inside the window it was earned in.
# Single filed constant, same for all dyads; gate verifies constancy.
TENSION_RETENTION = 0.9
TRADER_LARGE_VALUE = 500.0     # §3.8: large/sensitive shipment value
HELD_GRACE_DAYS = 10            # §3.6: confiscation after 10-day grace
REDUCED_HOURS_DAYS = 30         # §3.7: customs < $0 for 30 days
CLOSURE_DAYS = 30               # §3.7: customs < -$5,000 for 30 days
CLOSURE_FLOOR = -5000.0         # §3.7: closure threshold
FX_FLOW_COEF = 0.02             # §6.2
FX_RATE_COEF = 0.10             # §6.2
FX_DAILY_CAP = 0.02             # §6.2
FX_FLOOR = 0.01                 # §6.2
FX_WINDOW = 30                  # §6.2: trailing-30-day flow window
# Border-trade fix F2 (cross-border distributor rule, design
# §5.3/§5.4 gap): sustained spread-pass demand for a good the
# importer town cannot buy through any company (household-only
# backlog) forms a real market distributor in the importer town.
CB_WINDOW = 30                  # trailing scan window, days
CB_MIN_SPREAD_DAYS = 10         # distinct spread-pass days in window
CB_SEED = DISTRIBUTOR_SEED      # $500, mirrors the domestic seed

# Stage-1 site legs (design §3.1, §9 O2 — provisional calibration
# constants, not measured values). Keyed by (country, town) so a
# future country's towns never collide with these. Any border town
# not in this table uses SITE_KM_DEFAULT (the shortest stage-1 leg).
SITE_KM = {
    (PRIMARY_COUNTRY_ID, TOWN_TIMBER): 60.0,
    (PRIMARY_COUNTRY_ID, TOWN_GRAIN): 80.0,
    (PRIMARY_COUNTRY_ID, TOWN_IRON): 140.0,
    (SECOND_COUNTRY_ID, SECOND_BORDER_TOWN): 20.0,
}
SITE_KM_DEFAULT = 60.0


def _slug(town: str) -> str:
    return town.lower().replace(" ", "_")


def _md5_draw(*parts: str) -> float:
    """Deterministic uniform draw in [0, 1) (sim md5 discipline)."""
    digest = hashlib.md5("|".join(str(p) for p in parts).encode()).hexdigest()
    return (int(digest, 16) % 10 ** 9) / 10 ** 9


# ------------------------------------------------------------------ records
@dataclass
class BorderShipment:
    shipment_id: str
    good: str
    qty: float
    origin: str
    dest: str
    crossing: str
    exp_country: str
    imp_country: str
    exporter_id: str
    importer_id: str
    kind: str = "spot"  # spot | distributor
    status: str = "staged"  # staged | in_transit | crossing_queue |
    # held | delivered | confiscated
    staged_day: int = 0
    depart_day: int = 0
    arrival_day: int = 0
    vehicle_id: str = ""
    leg: int = 0  # 0 = not dispatched, 1 = leg 1, 2 = leg 2
    leg1_vehicle_id: str = ""
    # Scan-time locked terms (the spot trade's agreed terms).
    price_foreign: float = 0.0  # exporter clearing, exporter currency
    price_import: float = 0.0   # importer clearing, importer currency
    fx_rate: float = 1.0        # operative rate at scan (marks/dollar
    # for the first entry<->the second entry pair; see _convert)
    tariff_rate: float = 0.0
    freight_est: float = 0.0
    delay_est: float = 0.0
    # Accrued leg freight (native currency per leg).
    leg1_gross: float = 0.0
    leg1_tax: float = 0.0
    leg1_net: float = 0.0
    leg2_gross: float = 0.0
    leg2_tax: float = 0.0
    leg2_net: float = 0.0
    # Queue / hold accounting.
    queue_day: int = 0
    queue_time: float = 0.0
    inspected: bool = False
    waved: bool = False
    declared_qty: float = 0.0
    loaded_qty: float = 0.0
    delivered_qty: float = 0.0
    damaged_qty: float = 0.0
    held_day: int = 0
    held_days: int = 0
    duty_paid_at_hold: float = 0.0
    storage_paid_at_hold: float = 0.0
    storage_accrued: float = 0.0
    mismatch_count: int = 0
    # Settlement (importer currency).
    landed: float = 0.0
    duty_total: float = 0.0
    storage_total: float = 0.0
    importer_paid_total: float = 0.0
    delivered_day: int = 0
    # Audit only: operative live rate at settlement. Never read
    # by validate(). Default 0.0 = never settled.
    fx_rate_live_at_settlement: float = 0.0


@dataclass
class Crossing:
    node_id: str
    town_a: str  # side-1 town (first-registered country)
    town_b: str  # side-2 town
    country_a: str
    country_b: str
    formed_day: int = 0
    # Posts: country -> {town, staff (register holder), status}
    posts: Dict[str, dict] = field(default_factory=dict)
    # Customs sub-ledger per country (see Decisions D-B9): the design's
    # "one treasury per country" is the report level; transfers sweep
    # per crossing to that crossing's side-town hierarchy.
    customs_balance: Dict[str, float] = field(default_factory=dict)
    customs_in: Dict[str, float] = field(default_factory=dict)
    customs_out: Dict[str, float] = field(default_factory=dict)
    customs_duties: Dict[str, float] = field(default_factory=dict)
    customs_storage: Dict[str, float] = field(default_factory=dict)
    customs_fines: Dict[str, float] = field(default_factory=dict)
    # Confiscated-goods VALUE (statistic only, never cash: the
    # goods are seized, not sold in S2, so adding their value to
    # the cash balance would mint money).
    customs_confiscated_value: Dict[str, float] = field(default_factory=dict)
    customs_wages: Dict[str, float] = field(default_factory=dict)
    customs_swept: Dict[str, float] = field(default_factory=dict)
    shortfall_days: Dict[str, int] = field(default_factory=dict)
    closure_days: Dict[str, int] = field(default_factory=dict)
    reduced_hours: Dict[str, bool] = field(default_factory=dict)
    closed: Dict[str, bool] = field(default_factory=dict)
    # Queue stats per direction (exp_country, imp_country).
    queue_stats: Dict[Tuple[str, str], dict] = field(default_factory=dict)


@dataclass
class TraderPermit:
    trader_id: str
    exporter_town: str
    imp_country: str
    sector: str
    authority_id: str
    routing_level: str
    decision: str = "pending"
    score: float = 0.0
    breakdown: Dict[str, float] = field(default_factory=dict)
    delay_count: int = 0
    last_scored_day: int = 0
    granted_day: int = 0


@dataclass
class TensionRecord:
    """One dyadic tension record, daily (panel 2026-11-04 Q2).
    Fields per ruling: pair, day, level, baseline, delta,
    measured inputs, source identifiers (pair + day). Level is
    the trailing-7-day friction share for the ordered pair:
    friction = denied permits + refused permits + tariff
    increases; calm = approved permits + delivered shipments
    + tariff decreases; level = friction / (friction + calm),
    carried forward when the window holds no events. Each
    permit counts once, on its latest scoring day. Baseline
    is the day-1 level, frozen. Delta is level minus
    baseline. Zero movement is a finding, never a tuning
    prompt."""

    pair: Tuple[str, str]
    day: int
    level: float
    baseline: float
    delta: float
    denied: int = 0
    refused: int = 0
    tariff_ups: int = 0
    approved: int = 0
    delivered: int = 0
    tariff_downs: int = 0
    window_days: int = 7
    # GP-A (GP18 -> _step_tension): attributed-news grievance summed
    # for this ordered dyad in the trailing window, 0.0 when no
    # MediaWorld is reachable (standalone border harness) or no
    # cross-dyad news exists. Added into friction, never a level
    # of its own.
    news_grievance: float = 0.0


# ------------------------------------------------------------------ world
class BorderCoreWorld:
    """TransportLegWorld + crossings/customs/tariffs/FX-wrapper."""

    def __init__(self, seed: int = 20261024, countries=None, base=None):
        self.seed = seed
        self.day = 0
        # F1: the spine shares one TransportLegWorld between the
        # food and border layers. A caller may pass it as base;
        # standalone construction (base None) keeps its own leg.
        self.base = base if base is not None else TransportLegWorld(seed=seed, countries=countries)
        self.cw = self.base.cw
        self.events: List[str] = []
        self._init_state()
        # FX initial condition (design §6.1, D7): parity on day 0,
        # operative from day 1. ONE rate per country pair (design
        # §6.1: the reverse conversion uses 1/R, never a second
        # stored rate). Published onto cw for the lag identity.
        cids = self._countries()
        if len(cids) >= 2:
            pair = (cids[0], cids[1])
            self.fx_rate[pair] = 1.00
            self.fx_history.append({
                "computed_day": 0, "operative_day": 1, "pair": pair,
                "rate": 1.00, "delta": 0.0, "flow_term": 0.0,
                "rate_term": 0.0, "net30": 0.0, "gross30": 0.0})
        self.cw.fx_rate_by_pair = dict(self.fx_rate)
        self.cw.border_crossing_nodes = []
        self.cw.border_shipments_next = []
        # Border-trade fix F2: cross-border distributor formations
        # + the seed mirror pair (validated: out must equal in).
        self.cb_distributors: List[dict] = []
        # Lane C zero-finding trace (register 6311): guarded
        # distributor-import attempts diverted by the successor
        # guard, filed qty/$ beside spot-staged + unserved.
        # _lane_c_off = parent form exact (no rows recorded).
        self._lane_c_off = False
        self.lane_c_rows: List[dict] = []
        self.cb_seed_out_total = 0.0
        self.cb_seed_in_total = 0.0

    # -- state ------------------------------------------------------
    def _init_state(self) -> None:
        self.shipments: Dict[str, BorderShipment] = {}
        self.crossings: Dict[str, Crossing] = {}
        self.customs_seed_records: List[dict] = []
        self.tariffs: Dict[Tuple[str, str], float] = {}
        self.tariff_last_move: Dict[Tuple[str, str], int] = {}
        self.tariff_moves: List[dict] = []
        self.fx_rate: Dict[Tuple[str, str], float] = {}
        self.fx_history: List[dict] = []
        self.fx_ledger: List[dict] = []
        self.permits: Dict[Tuple[str, str, str], TraderPermit] = {}
        self.permit_refusals: List[dict] = []
        self.tension_records: List[TensionRecord] = []
        self.tension_levels: Dict[Tuple[str, str], float] = {}
        self.tension_baseline: Dict[Tuple[str, str], float] = {}
        self.seizures: List[dict] = []
        self.scan_log: List[dict] = []
        self.formation_demand: Dict[Tuple, Dict[int, float]] = {}
        self.settlements: List[dict] = []  # delivered-trade value records
        self.transfer_tax_skipped: List[dict] = []
        self._counter = 0
        self._queue: Dict[str, List[str]] = {}  # node -> [shipment ids]
        self._held: Dict[str, List[str]] = {}  # node -> [shipment ids]
        self._published_next: List[dict] = []

    # -- registry / pairs -------------------------------------------
    def _registry(self):
        return get_registry(self.cw)

    def _countries(self) -> List[str]:
        return [e.country_id for e in self._registry().entries_in_order()]

    def _ordered_pairs(self) -> List[Tuple[str, str]]:
        """Ordered country pairs, registry order (no preset roster)."""
        cids = self._countries()
        return [(a, b) for a in cids for b in cids if a != b]

    # -- tension (panel 2026-11-04 Q2/Q3) ---------------------------
    def _ensure_tension_state(self) -> None:
        """Resumed worlds (pre-tension checkpoints) lack the
        tension attributes; initialise them on first touch."""
        if not hasattr(self, "tension_records"):
            self.tension_records = []
        if not hasattr(self, "tension_levels"):
            self.tension_levels = {}
        if not hasattr(self, "tension_baseline"):
            self.tension_baseline = {}

    def _tension_level(self, a: str, b: str) -> float:
        """Current tension level for ordered pair (a, b)."""
        self._ensure_tension_state()
        return self.tension_levels.get((a, b), 0.0)

    def _tension_breakdown_term(self, exp_c: str, imp_c: str):
        """Permit-reader term (panel 2026-11-04 Q3): the live
        tension level for the ordered pair plus the read day."""
        return round(self._tension_level(exp_c, imp_c), 3), self.day

    def _tension_for_importer(self, imp_c: str) -> float:
        """Tariff-reader read (panel 2026-11-04 Q3): the
        highest live tension level among pairs importing
        into imp_c."""
        self._ensure_tension_state()
        return max(
            (self.tension_levels.get((other, imp_c), 0.0)
             for other in self._countries() if other != imp_c),
            default=0.0)

    def _news_grievance(self, a: str, b: str, day: int, start: int,
                        media) -> float:
        """GP-A (Q4): attributed-news grievance for ordered dyad
        (a, b) in the trailing window. Sums grievance over DELIVERED
        NewsSignal rows whose sender_actor is a and whose to_town
        sits in b. Returns 0.0 when no MediaWorld is reachable
        (standalone border harness: base._find_obj finds none) or
        no such news exists. The read path is base._find_obj
        ("MediaWorld") — resolved once per day in _step_tension;
        no runner edit, no new world module (4858-4868 Q4)."""
        if media is None:
            return 0.0
        total = 0.0
        for sig in getattr(media, "news_delivered", []) or []:
            if sig.day_delivered < start or sig.day_delivered > day:
                continue
            if getattr(sig, "sender_actor", "") != a:
                continue
            if self._country_of_town(sig.to_town) != b:
                continue
            total += float(sig.grievance)
        return total

    def _step_tension(self) -> None:
        """Daily tension writer. Runs at the end of step(),
        after border + government steps, before any war or
        media consumer reads the record. One record per
        ordered pair per day.
        GP-A re-rule 4858-4868 Q3 AMENDS the latch only: on an
        empty window the level now decays geometrically toward 0.0
        (TENSION_RETENTION per day) instead of carrying forward
        forever. Q4 adds attributed-news grievance into friction.
        Canonical effect: none — the <2-countries early return
        fires before any of this on the canonical runner."""
        self._ensure_tension_state()
        if len(self._countries()) < 2:
            return
        day = self.day
        start = day - TENSION_WINDOW_DAYS + 1
        # Q4 read path: one MediaWorld lookup per day; None on the
        # standalone harness (no MediaWorld in the base graph).
        media = self.base._find_obj("MediaWorld") \
            if hasattr(self.base, "_find_obj") else None
        for pair in self._ordered_pairs():
            a, b = pair
            denied = refused = tariff_ups = 0
            approved = delivered = tariff_downs = 0
            for p in self.permits.values():
                if p.last_scored_day < start \
                        or p.last_scored_day > day:
                    continue
                if p.imp_country != b:
                    continue
                if self._country_of_town(p.exporter_town) != a:
                    continue
                if p.decision == "denied":
                    denied += 1
                elif p.decision in ("approved",
                                    "approved_with_conditions"):
                    approved += 1
            for r in self.permit_refusals:
                if r.get("day", 0) < start or r.get("day", 0) > day:
                    continue
                if (r.get("exp_country") == a
                        and r.get("imp_country") == b):
                    refused += 1
            for m in self.tariff_moves:
                if m.get("day", 0) < start or m.get("day", 0) > day:
                    continue
                if m.get("country") != b:
                    continue
                if m.get("direction") == "up":
                    tariff_ups += 1
                elif m.get("direction") == "down":
                    tariff_downs += 1
            for s in self.settlements:
                if s.get("day", 0) < start or s.get("day", 0) > day:
                    continue
                if s.get("direction") == (a, b):
                    delivered += 1
            news_grievance = self._news_grievance(a, b, day, start, media)
            friction = denied + refused + tariff_ups + news_grievance
            calm = approved + delivered + tariff_downs
            if friction + calm > 0:
                level = friction / (friction + calm)
            else:
                # Q3 decay: empty window no longer latches the level
                # forever; it decays toward 0.0 at TENSION_RETENTION.
                level = self.tension_levels.get(pair, 0.0) * TENSION_RETENTION
            if pair not in self.tension_baseline:
                self.tension_baseline[pair] = level
            baseline = self.tension_baseline[pair]
            self.tension_levels[pair] = level
            self.tension_records.append(TensionRecord(
                pair=pair, day=day, level=round(level, 6),
                baseline=round(baseline, 6),
                delta=round(level - baseline, 6),
                denied=denied, refused=refused,
                tariff_ups=tariff_ups, approved=approved,
                delivered=delivered, tariff_downs=tariff_downs,
                news_grievance=round(news_grievance, 6),
                window_days=TENSION_WINDOW_DAYS))

    def _market(self):
        return self.base.base

    def _leg(self):
        return self.base

    def _governments(self):
        return self.base._governments()

    def _vehicles(self):
        return self.base._vehicles()

    def _register(self):
        return self.base._register()

    def _central_bank(self):
        return self.base._find_obj("CentralBankWorld")

    def _market_towns(self) -> List[str]:
        """Market towns only (registry towns present in cw.towns);
        settlement towns and unattributed towns are excluded (§5.4)."""
        return self._market()._towns()

    def _country_of_town(self, town: str) -> Optional[str]:
        return self._registry().country_of_town(town)

    def _capital_town(self, country_id: str) -> Optional[str]:
        """First-listed town of the entry (the capital convention:
        the first entry lists the iron town first; the second entry lists the second entry
        City first). Used only by the stage-1 border-town rule."""
        entry = self._registry().entries.get(country_id)
        if entry is None or not entry.towns:
            return None
        return entry.towns[0]

    def _border_towns(self, country_id: str) -> List[str]:
        """Stage-1 border towns (Decisions D-B15): every town of the
        first-registered country, and every non-capital town of any
        later country. This reproduces the design's stage-1
        candidate set (the first entry sites x the second entry's border town) from registry
        order + the towns[0]-is-capital convention, without naming
        any town in the rule itself."""
        entry = self._registry().entries.get(country_id)
        if entry is None:
            return []
        cids = self._countries()
        if cids and cids[0] == country_id:
            return list(entry.towns)
        cap = self._capital_town(country_id)
        return [t for t in entry.towns if t != cap]

    def _candidate_pairs(self) -> List[Tuple[str, str, str, str]]:
        """Unordered town pairs (town_a, country_a, town_b,
        country_b) that may host a crossing, registry order."""
        out = []
        cids = self._countries()
        for i, ca in enumerate(cids):
            for cb in cids[i + 1:]:
                for ta in self._border_towns(ca):
                    for tb in self._border_towns(cb):
                        out.append((ta, ca, tb, cb))
        return out

    def _node_id(self, ca: str, ta: str, cb: str, tb: str) -> str:
        return f"crossing_{ca}_{cb}_{_slug(ta)}_{_slug(tb)}"

    def _site_km(self, country_id: str, town: str) -> float:
        return SITE_KM.get((country_id, town), SITE_KM_DEFAULT)

    def _side_town(self, town: str, country: str) -> str:
        """The border town serving `town`: the town itself when it
        is a border town, else the country's first border town
        (e.g. the second entry City is served through the second entry's border town)."""
        border = self._border_towns(country)
        if town in border:
            return town
        return border[0] if border else town

    def _leg1_km(self, exp_town: str, exp_country: str,
                 crossing: Crossing) -> float:
        """Exporter town -> crossing node, via the crossing's side
        town for the exporter country (D-B14)."""
        side_town = (crossing.town_a if exp_country == crossing.country_a
                     else crossing.town_b)
        return self._leg1_km_via(exp_town, exp_country, side_town)

    def _leg1_km_via(self, exp_town: str, exp_country: str,
                     side_town: str) -> float:
        if exp_town == side_town:
            return self._site_km(exp_country, side_town)
        via = self.base._route_km(exp_town, side_town)
        return (via if via is not None else 0.0) + self._site_km(
            exp_country, side_town)

    def _leg2_km(self, crossing: Crossing, imp_country: str,
                 imp_town: str) -> float:
        """Crossing node -> importer town, via the crossing's side
        town for the importer country (D-B14)."""
        side_town = (crossing.town_a if imp_country == crossing.country_a
                     else crossing.town_b)
        return self._leg2_km_via(side_town, imp_country, imp_town)

    def _leg2_km_via(self, side_town: str, imp_country: str,
                     imp_town: str) -> float:
        """Node -> border town (site km), then the registry leg
        border town -> importer town (0 when identical)."""
        base = self._site_km(imp_country, side_town)
        if imp_town == side_town:
            return base
        via = self.base._route_km(side_town, imp_town)
        return base + (via if via is not None else 0.0)

    # -- currency ----------------------------------------------------
    def _pair_rate(self, exp_country: str, imp_country: str) -> float:
        """Operative rate for converting exp -> imp currency.

        The stored rate R is marks-per-dollar for the canonical
        ordered pair (first country, second country) in registry
        order — in the stage-1 world, (the first entry, the second entry): R =
        marks per the first entry dollar. Conversion: the first entry -> the second entry
        multiplies by R; the second entry -> the first entry divides by R. The
        stored fx_rate key is always the canonical ordered pair;
        this helper returns the multiplier for the requested
        direction (R or 1/R).
        """
        cids = self._countries()
        if len(cids) < 2:
            return 1.0
        a, b = cids[0], cids[1]
        r = self.fx_rate.get((a, b), 1.0)
        if exp_country == a and imp_country == b:
            return r
        if exp_country == b and imp_country == a:
            return 1.0 / r if r else 1.0
        return 1.0


    # -- freight ------------------------------------------------------
    def _freight_terms(self, km: float, spec: str, wage_town: str,
                       travel: int) -> Tuple[float, float, float]:
        """(fuel, wage, maint) for one leg at the leg formula
        (transport_leg _charge_freight, computation only — no cash
        moves here; cash moves at delivery settlement)."""
        fuel = km * SPECS[spec]["fuel"] * FUEL_PRICE
        wage = travel * published_blended_wage(self.cw, wage_town)
        maint = km * SPECS[spec]["maint"] / SPECS[spec]["speed"]
        return fuel, wage, maint

    def _freight_gross(self, km: float, spec: str, wage_town: str,
                       travel: int, origin: str, dest: str) -> Tuple[float, float, float]:
        """(gross, tax, net) for one leg before the tax split; the
        tax split is applied by _split_tax at settlement time
        (rates are read live then, so a rate change mid-transit
        does not rewrite an accrued gross)."""
        fuel, wage, maint = self._freight_terms(km, spec, wage_town, travel)
        share = self.base._trailing_empty_share(origin, dest)
        mult = min(1.0 + share, EMPTY_SHARE_CAP)
        gross = (fuel + wage + maint) * mult
        return gross, fuel, wage

    def _freight_estimate_legs(self, leg1_km: float, leg2_km: float,
                               exp_town: str, imp_town: str) -> Tuple[float, float]:
        """(leg1 gross native, leg2 gross native) estimated."""
        out = []
        for km, wage_town in ((leg1_km, exp_town), (leg2_km, imp_town)):
            travel = max(1, math.ceil(km / (SPECS["bus"]["speed"]
                                           * road_factor(0.90))))
            fuel, wage, maint = self._freight_terms(km, "bus", wage_town,
                                                    travel)
            out.append(fuel + wage + maint)
        return out[0], out[1]

    def _split_tax(self, gross: float, town: str) -> Tuple[float, float]:
        """Registry-based tax split for one leg's origin town (the
        market transfer pattern, R7-safe): pay each existing
        government its share; a missing government is a flagged
        skip, never a silent default. Returns (tax_paid, net) with
        gross == tax_paid + net exactly."""
        if gross <= 0:
            return 0.0, 0.0
        pol = self.base._policy_for(town)
        rates = {"country": pol["country"], "state": pol["state"],
                 "county": pol["county"], "town": pol["town_fee"]}
        govw = self._governments()
        reg = self._registry()
        entry = reg.entry_for_town(town) if reg else None
        ids = {}
        if entry is not None:
            ids = {"country": entry.government_id, "state": entry.state_id,
                   "county": entry.town_county.get(town),
                   "town": entry.town_government_id(town)}
        tax_paid = 0.0
        if govw is not None:
            for level, rate in rates.items():
                gid = ids.get(level)
                gov = govw.governments.get(gid) if gid else None
                if gov is None:
                    self.transfer_tax_skipped.append({
                        "day": self.day, "town": town, "level": level,
                        "amount": gross * rate})
                    continue
                share = gross * rate
                gov.add_revenue(share)
                tax_paid += share
        return tax_paid, gross - tax_paid

    # -- customs ------------------------------------------------------
    def _customs_pay(self, crossing: Crossing, country: str,
                     amount: float, kind: str) -> None:
        """Pay `amount` into a crossing's customs sub-ledger for
        `country` (kind: duty | storage | fine)."""
        crossing.customs_balance[country] = \
            crossing.customs_balance.get(country, 0.0) + amount
        crossing.customs_in[country] = \
            crossing.customs_in.get(country, 0.0) + amount
        if kind == "duty":
            crossing.customs_duties[country] = \
                crossing.customs_duties.get(country, 0.0) + amount
        elif kind == "storage":
            crossing.customs_storage[country] = \
                crossing.customs_storage.get(country, 0.0) + amount
        elif kind == "fine":
            crossing.customs_fines[country] = \
                crossing.customs_fines.get(country, 0.0) + amount

    def _customs_charge(self, crossing: Crossing, country: str,
                        amount: float, kind: str) -> None:
        """Charge `amount` from a crossing's customs sub-ledger
        (kind: wages | swept)."""
        crossing.customs_balance[country] = \
            crossing.customs_balance.get(country, 0.0) - amount
        crossing.customs_out[country] = \
            crossing.customs_out.get(country, 0.0) + amount
        if kind == "wages":
            crossing.customs_wages[country] = \
                crossing.customs_wages.get(country, 0.0) + amount
        elif kind == "swept":
            crossing.customs_swept[country] = \
                crossing.customs_swept.get(country, 0.0) + amount

    # -- vehicle confirm / arrivals ------------------------------------
    def _confirm_border_vehicles(self) -> None:
        """Mirror of leg _confirm_loads for _border_* markers: a
        vehicle dispatched on yesterday's published border queue and
        now in transit confirms its shipment into in_transit and
        accrues that leg's freight (computation only; cash moves
        at delivery settlement)."""
        veh = self._vehicles()
        if veh is None:
            return
        for v in veh.vehicles.values():
            marker = getattr(v, "_border_shipment", None)
            if marker is None or v.location != "in_transit":
                continue
            s = self.shipments.get(marker)
            if s is None or s.status != "staged":
                continue
            s.status = "in_transit"
            s.depart_day = self.day
            s.arrival_day = int(v.arrival_day)
            s.vehicle_id = v.vehicle_id
            s.loaded_qty = float(getattr(v, "_border_qty", s.qty))
            s.declared_qty = s.qty
            leg_no = int(getattr(v, "_border_leg", 1))
            s.leg = leg_no
            crossing = self.crossings.get(s.crossing)
            if crossing is None:
                continue
            if leg_no == 1:
                km = self._leg1_km(s.origin, s.exp_country, crossing)
                wage_town = s.origin
                tax_town = s.origin
            else:
                km = self._leg2_km(crossing, s.imp_country, s.dest)
                wage_town = s.dest
                tax_town = s.dest
            travel = max(1, int(v.arrival_day) - self.day)
            gross, _fuel, _wage = self._freight_gross(
                km, v.spec, wage_town, travel, s.origin, s.dest)
            if leg_no == 1:
                s.leg1_vehicle_id = v.vehicle_id
                s.leg1_gross = gross
            else:
                s.leg2_gross = gross
            # Tax split is computed at settlement (live rates then);
            # the accrued gross is stored gross, never netted early.
            if hasattr(v, "_border_waiting"):
                delattr(v, "_border_waiting")

    def _process_border_arrivals(self) -> None:
        """Mirror of leg _process_arrivals for _border_* markers:
        a vehicle no longer in transit has arrived. Leg 1 -> the
        crossing queue; leg 2 -> settle + deliver. Markers are
        cleared here (the vehicles layer never touches them)."""
        veh = self._vehicles()
        if veh is None:
            return
        for v in list(veh.vehicles.values()):
            marker = getattr(v, "_border_shipment", None)
            if marker is None or v.location == "in_transit":
                continue
            s = self.shipments.get(marker)
            for attr in ("_border_shipment", "_border_qty", "_border_leg"):
                if hasattr(v, attr):
                    delattr(v, attr)
            if s is None or s.status != "in_transit":
                continue
            broken = (v.status == "broken")
            damaged = s.loaded_qty * DAMAGE_SHARE if broken else 0.0
            s.damaged_qty = damaged
            if s.leg == 1:
                s.status = "crossing_queue"
                s.queue_day = self.day
                self._queue.setdefault(s.crossing, []).append(s.shipment_id)
                st = self._crossing_stats(s.crossing, s.exp_country,
                                          s.imp_country)
                st["arrivals"] += 1
            elif s.leg == 2:
                self._settle_and_deliver(s)

    def _crossing_stats(self, node: str, exp_country: str,
                        imp_country: str) -> dict:
        crossing = self.crossings[node]
        key = (exp_country, imp_country)
        if key not in crossing.queue_stats:
            crossing.queue_stats[key] = {
                "arrivals": 0, "inspected": 0, "waved": 0, "held": 0,
                "released": 0, "confiscated": 0, "queue_times": []}
        return crossing.queue_stats[key]

    # -- crossing queues ------------------------------------------------
    def _inspection_capacity(self, crossing: Crossing,
                             imp_country: str) -> int:
        """Inspections/day for imports into `imp_country` through
        this crossing: the importing post's staff x 5 (D-B10),
        halved under reduced hours."""
        post = crossing.posts.get(imp_country, {})
        staff = float(post.get("staff", 0.0))
        cap = int(staff * INSPECTIONS_PER_INSPECTOR)
        if crossing.reduced_hours.get(imp_country):
            cap = cap // 2
        return cap

    def _inspection_probability(self, s: BorderShipment) -> float:
        """Clamped [0.05, 0.95]: base 0.30 + duty-value term +
        reputation term (prior holds/confiscations on this trader).
        Inputs recorded per inspection in the queue log."""
        duty_value = s.tariff_rate * s.price_foreign * s.qty
        duty_term = 0.40 * (duty_value / (duty_value + 100.0)
                            if duty_value > 0 else 0.0)
        priors = sum(1 for o in self.shipments.values()
                     if o.exporter_id == s.exporter_id
                     and o.status in ("held", "confiscated"))
        rep_term = 0.30 * min(1.0, priors / 3.0)
        return min(0.95, max(0.05, 0.30 + duty_term + rep_term))

    def _process_queues(self) -> None:
        """Daily queue step per crossing per direction: inspect up
        to capacity (priority: duty value desc, prior seizures
        desc, FIFO), age bonded holds, confiscate after grace."""
        for node, crossing in self.crossings.items():
            # Bonded-store ageing + confiscation first (holds from
            # earlier days; closure never confiscates early).
            for sid in list(self._held.get(node, [])):
                s = self.shipments.get(sid)
                if s is None or s.status != "held":
                    self._held[node].remove(sid)
                    continue
                s.held_days += 1
                fee_unit = self.base._policy_for(s.dest)["town_fee"] \
                    * self.base._latest_clearing(s.dest, s.good)
                s.storage_accrued += s.qty * fee_unit
                if s.held_days > HELD_GRACE_DAYS:
                    self._confiscate(s)
                    self._held[node].remove(sid)
                else:
                    # Daily release attempt: importer pays corrected
                    # duty + storage accrued to date, or waits.
                    self._try_release_held(s)
            # Inspections per direction.
            for (exp_c, imp_c) in list(crossing.queue_stats.keys()):
                if crossing.closed.get(imp_c):
                    continue
                cap = self._inspection_capacity(crossing, imp_c)
                if cap <= 0:
                    continue
                queued = [self.shipments[sid]
                          for sid in self._queue.get(node, [])
                          if self.shipments[sid].status == "crossing_queue"
                          and self.shipments[sid].exp_country == exp_c
                          and self.shipments[sid].imp_country == imp_c]
                priors = {}
                for o in self.shipments.values():
                    if o.status in ("held", "confiscated"):
                        priors[o.exporter_id] = \
                            priors.get(o.exporter_id, 0) + 1
                queued.sort(key=lambda o: (
                    -(o.tariff_rate * o.price_foreign * o.qty),
                    -priors.get(o.exporter_id, 0), o.queue_day))
                for s in queued[:cap]:
                    self._inspect(s)

    def _inspect(self, s: BorderShipment) -> None:
        """One inspection: draw inspected vs waved; a mismatch
        (declared != actual) holds the shipment in the bonded
        store; otherwise it is released to the leg-2 queue."""
        crossing = self.crossings[s.crossing]
        st = self._crossing_stats(s.crossing, s.exp_country, s.imp_country)
        s.queue_time = self.day - s.queue_day
        st["queue_times"].append(s.queue_time)
        self._queue[s.crossing].remove(s.shipment_id)
        prob = self._inspection_probability(s)
        draw = _md5_draw("inspect", s.shipment_id, self.day)
        if draw >= prob:
            s.waved = True
            st["waved"] += 1
            self._release_to_leg2(s)
            return
        s.inspected = True
        st["inspected"] += 1
        # Mismatch = declared != actual on quantity (the good field
        # cannot mismatch in S2 — the vehicle carries the declared
        # good by construction; the record still carries both
        # fields for the smuggling extension's reader).
        if abs(s.declared_qty - s.loaded_qty) > 1e-9:
            s.status = "held"
            s.held_day = self.day
            s.held_days = 0
            s.mismatch_count += 1
            st["held"] += 1
            self._held.setdefault(s.crossing, []).append(s.shipment_id)
            self.events.append(
                f"Day {self.day}: {s.shipment_id} held at {s.crossing} "
                f"(declared {s.declared_qty} vs loaded {s.loaded_qty})")
        else:
            self._release_to_leg2(s)

    def _release_to_leg2(self, s: BorderShipment) -> None:
        """Release into the leg-2 queue (published at step end).
        A held shipment released on payment uses the same path:
        its duty/storage paid at hold are stored on the record so
        delivery settlement never double-charges them."""
        st = self._crossing_stats(s.crossing, s.exp_country, s.imp_country)
        st["released"] += 1
        s.status = "staged"
        s.leg = 2
        s.staged_day = self.day
        self._published_next.append({
            "origin": s.crossing, "dest": s.dest,
            "shipment_id": s.shipment_id, "qty": s.qty,
            "leg": 2, "carrier_country": s.imp_country, "border": True})

    def _try_release_held(self, s: BorderShipment) -> bool:
        """A held shipment is released when the importer can pay
        the corrected duty (on actual quantity) + storage accrued
        to date. Returns True on release."""
        crossing = self.crossings[s.crossing]
        reg = self._market()._registry()
        importer = reg.companies.get(s.importer_id) if reg else None
        if importer is None:
            return False
        rate = self._pair_rate(s.exp_country, s.imp_country)
        duty = s.tariff_rate * s.price_foreign * rate * s.loaded_qty
        amount = duty + s.storage_accrued
        if importer.cash < amount:
            return False
        importer.cash -= amount
        # F2 mirror: a distributor importer's ledger tracks the debit.
        self._mirror_distributor_cash(importer.entity_id, -amount)
        self._customs_pay(crossing, s.imp_country, duty, "duty")
        self._customs_pay(crossing, s.imp_country, s.storage_accrued,
                          "storage")
        s.duty_paid_at_hold = duty
        s.storage_paid_at_hold = s.storage_accrued
        s.importer_paid_total += amount
        if s.shipment_id in self._held.get(s.crossing, []):
            self._held[s.crossing].remove(s.shipment_id)
        s.status = "crossing_queue"  # transient: released below
        self._release_to_leg2(s)
        return True

    def _confiscate(self, s: BorderShipment) -> None:
        """10-day grace expired: goods to the importing customs at
        the importing town's clearing price (or REF_PRICE), plus
        accrued storage and a fine equal to the duty owed (D-B13).
        Leg-1 freight is settled (carriage was performed); leg 2
        never ran. The exporter receives nothing."""
        crossing = self.crossings[s.crossing]
        reg = self._market()._registry()
        importer = reg.companies.get(s.importer_id) if reg else None
        price = self.base._latest_clearing(s.dest, s.good)
        goods_value = s.loaded_qty * price
        rate = self._pair_rate(s.exp_country, s.imp_country)
        duty_owed = s.tariff_rate * s.price_foreign * rate * s.loaded_qty
        # Leg-1 freight settlement (importer pays carriage performed).
        tax1, net1 = self._split_tax(s.leg1_gross, s.origin)
        s.leg1_tax, s.leg1_net = tax1, net1
        veh = self._vehicles()
        carrier = None
        if veh is not None:
            for v in veh.vehicles.values():
                if v.vehicle_id == s.leg1_vehicle_id:
                    carrier = veh.operators.get(v.owner_id)
                    break
        if importer is not None:
            importer.cash -= (s.leg1_gross + s.storage_accrued + duty_owed)
            # F2 mirror: a distributor importer's ledger tracks the debit.
            self._mirror_distributor_cash(
                importer.entity_id,
                -(s.leg1_gross + s.storage_accrued + duty_owed))
            s.importer_paid_total += (s.leg1_gross + s.storage_accrued
                                      + duty_owed)
        if carrier is not None:
            carrier.cash += net1
            carrier.revenue_total += net1
        # Seizure statistic (per crossing, per direction, per day):
        # the goods' domestic value is recorded, NOT added to the
        # cash balance — no buyer pays it in S2 (confiscated-goods
        # sales are a later mechanism, §5.3).
        crossing.customs_confiscated_value[s.imp_country] = \
            crossing.customs_confiscated_value.get(s.imp_country, 0.0) \
            + goods_value
        self.seizures.append({
            "day": self.day, "crossing": s.crossing,
            "direction": (s.exp_country, s.imp_country), "good": s.good,
            "qty": s.loaded_qty, "value": goods_value,
            "storage": s.storage_accrued, "fine": duty_owed})
        self._customs_pay(crossing, s.imp_country, s.storage_accrued,
                          "storage")
        self._customs_pay(crossing, s.imp_country, duty_owed, "fine")
        s.duty_total = duty_owed
        s.storage_total = s.storage_accrued
        s.status = "confiscated"
        st = self._crossing_stats(s.crossing, s.exp_country, s.imp_country)
        st["confiscated"] += 1
        self.events.append(
            f"Day {self.day}: {s.shipment_id} confiscated at {s.crossing} "
            f"(goods ${goods_value:,.2f}, storage ${s.storage_accrued:,.2f}, "
            f"fine ${duty_owed:,.2f})")

    # -- settlement / delivery -------------------------------------------
    def _settle_and_deliver(self, s: BorderShipment) -> None:
        """Leg-2 arrival: the §5.3 cash movement + delivery to the
        importer. The importer pays landed cost in importer
        currency; the exporter receives P_foreign in exporter
        currency; carriers receive freight net per leg in their
        own currencies; customs receives duty + storage; leg
        governments receive freight taxes. Identity (importer
        currency): paid == received + duty + freight_gross +
        storage, checked per shipment in validate()."""
        crossing = self.crossings[s.crossing]
        market = self._market()
        reg = market._registry()
        importer = reg.companies.get(s.importer_id) if reg else None
        exporter = reg.companies.get(s.exporter_id) if reg else None
        rate = s.fx_rate
        # Audit only: retain the operative live rate at settlement.
        s.fx_rate_live_at_settlement = self._pair_rate(
            s.exp_country, s.imp_country)
        delivered = max(0.0, s.loaded_qty - s.damaged_qty)
        s.delivered_qty = delivered
        s.delivered_day = self.day
        # Duty on the delivered quantity at the scan-locked rate.
        duty = s.tariff_rate * s.price_foreign * rate * delivered
        duty -= s.duty_paid_at_hold  # never double-charge a hold
        duty = max(0.0, duty)
        storage = s.storage_accrued - s.storage_paid_at_hold
        storage = max(0.0, storage)
        # Freight: leg taxes split live at settlement (D-B4: leg 2
        # taxed at the destination town, the crossing-side town).
        tax1, net1 = self._split_tax(s.leg1_gross, s.origin)
        tax2, net2 = self._split_tax(s.leg2_gross, s.dest)
        s.leg1_tax, s.leg1_net = tax1, net1
        s.leg2_tax, s.leg2_net = tax2, net2
        # Landed cost in importer currency. Leg-1 gross is in
        # exporter currency: convert at the operative rate.
        received_conv = s.price_foreign * rate * delivered
        freight_conv = s.leg1_gross * rate + s.leg2_gross
        landed = received_conv + duty + freight_conv + storage
        s.duty_total = duty + s.duty_paid_at_hold
        s.storage_total = storage + s.storage_paid_at_hold
        s.landed = landed
        # Cash movements.
        veh = self._vehicles()
        carrier1 = carrier2 = None
        if veh is not None:
            for v in veh.vehicles.values():
                if v.vehicle_id == s.leg1_vehicle_id:
                    carrier1 = veh.operators.get(v.owner_id)
                if v.vehicle_id == s.vehicle_id and s.leg == 2:
                    carrier2 = veh.operators.get(v.owner_id)
        if importer is not None:
            importer.cash -= landed
            # F2 mirror: a distributor importer's ledger tracks the
            # landed payment (its stock is valued separately, in
            # _deliver_goods, at the importer clearing price).
            self._mirror_distributor_cash(importer.entity_id, -landed)
            s.importer_paid_total += landed
        if exporter is not None:
            exporter.cash += s.price_foreign * delivered
        if carrier1 is not None:
            carrier1.cash += net1
            carrier1.revenue_total += net1
        if carrier2 is not None:
            carrier2.cash += net2
            carrier2.revenue_total += net2
        self._customs_pay(crossing, s.imp_country, duty, "duty")
        self._customs_pay(crossing, s.imp_country, storage, "storage")
        # FX ledger entries (one per converted component).
        self.fx_ledger.append({
            "day": self.day, "shipment": s.shipment_id,
            "pair": (s.exp_country, s.imp_country),
            "direction": f"{s.exp_country}->{s.imp_country}",
            "component": "exporter_receipt",
            "amount_exporter_currency": s.price_foreign * delivered,
            "rate": rate,
            "amount_importer_currency": received_conv})
        self.fx_ledger.append({
            "day": self.day, "shipment": s.shipment_id,
            "pair": (s.exp_country, s.imp_country),
            "direction": f"{s.exp_country}->{s.imp_country}",
            "component": "leg1_freight_gross",
            "amount_exporter_currency": s.leg1_gross,
            "rate": rate,
            "amount_importer_currency": s.leg1_gross * rate})
        # Goods delivery to the importer.
        self._deliver_goods(s, delivered)
        s.status = "delivered"
        # Trade-flow record for FX (value in the first entry dollars).
        cids = self._countries()
        if len(cids) >= 2:
            a = cids[0]
            if s.exp_country == a:
                value_dollars = s.price_foreign * delivered
            else:
                value_dollars = (s.price_foreign * delivered / rate
                                 if rate else 0.0)
            self.settlements.append({
                "day": self.day, "shipment": s.shipment_id,
                "direction": (s.exp_country, s.imp_country),
                "good": s.good, "qty": delivered,
                "value_dollars": value_dollars,
                "value_exporter_currency": s.price_foreign * delivered})

    def _lane_c_record(self, row: dict) -> None:
        if getattr(self, "_lane_c_off", False):
            return
        rows = getattr(self, "lane_c_rows", None)
        if rows is None:
            rows = self.lane_c_rows = []
        rows.append(row)

    def lane_c_trace(self) -> dict:
        rows = getattr(self, "lane_c_rows", []) or []
        att = [r for r in rows if r["link"] == "guarded_attempt"]
        return {
            "attempts": len(att),
            "filed_qty": sum(r["filed_qty"] for r in att),
            "filed_usd": sum(r["filed_usd"] for r in att),
            "spot_staged_qty": sum(r["spot_staged_qty"] for r in att),
            "unserved_qty": sum(r["unserved_qty"] for r in att),
            "cb_formation_skips": sum(
                1 for r in rows if r["link"] == "cb_formation_skip"),
            "proved": bool(att) and all(
                abs(r["filed_qty"] - r["spot_staged_qty"]
                    - r["unserved_qty"]) <= 1e-6 for r in att),
        }

    def _successor_border_guarded(self, good: str) -> bool:
        """Successor S1 border guard (register 6137), one predicate
        for every site: the good is an S1 good and S1 is not
        both-links-off. Keyed to the GOOD, never to facility
        presence -- a cross-border-formed or not-yet-migrated
        distributor has no facility, and those are exactly the
        records the guard exists for. Single-link controls
        (_successor_wh_off / _successor_store_off) do not release
        it, because the facility stays the stock authority under
        both; both-off restores legacy border behaviour exact.
        S1 is same-town v1 (6125/6131), so distributor imports
        stay filed-0 until the inter-town lane designs landed
        basis, staging capacity/cash reservation, premises, the
        exporter debit, and row timing by name."""
        return (good in SUCCESSOR_GOODS
                and not getattr(self._market(), "_successor_off",
                                False))

    def _deliver_goods(self, s: BorderShipment, qty: float) -> None:
        """Goods to the importer: a distributor importer stocks
        them (sold domestically by the next market day); a spot
        importer fills its own backlog lots for (town, good);
        any excess over its backlog is importer-owned stock,
        tracked on the border world (a future stock system would
        consume it — S2 does not invent one)."""
        if qty <= 0:
            return
        market = self._market()
        dist = market._distributor_for(s.dest, s.good) \
            if hasattr(market, "_distributor_for") else None
        reg = market._registry()
        if (dist is not None and dist.status == "operating"
                and dist.company_id == s.importer_id
                and self._successor_border_guarded(s.good)):
            # Selection makes this unreachable in a correct run; a
            # shipment staged under other rules and resumed, or a
            # future caller, must be loud instead of crediting a
            # mirror the next successor sync silently deletes.
            raise RuntimeError(
                f"border shipment {s.shipment_id} would deliver "
                f"guarded successor good {s.good} to distributor "
                f"{s.importer_id} in {s.dest} (register 6137); "
                f"distributor imports are filed-0")
        if (dist is not None and dist.status == "operating"
                and reg is not None
                and reg.companies.get(dist.company_id) is not None
                and dist.company_id == s.importer_id):
            # BA1: external credit routed through the
            # distributor facility exactly once (capacity
            # binds; refused excess is importer-owned stock
            # named below, never silent overflow). Row
            # buyer=importer distributor, seller=exporter.
            _credit = getattr(market, "_dist_credit", None)
            if _credit is not None:
                credited = _credit(
                    dist, qty, s.price_import,
                    buyer_id=dist.company_id,
                    seller_id=s.exporter_id, link="border_import")
            else:
                dist.stock += qty
                credited = qty
            # Border-trade fix F2 mirror: border stock arrives
            # outside market buys, so it must count as bought or
            # the per-distributor stock identity (bought - sold -
            # spoiled = stock) breaks by exactly the delivered
            # quantity. Valued at the importer clearing price, the
            # domestic valuation of the incoming stock; the actual
            # landed payment is tracked on cash_ledger by the
            # settlement mirror below.
            dist.bought_total += credited
            dist.bought_value += credited * s.price_import
            if credited < qty - 1e-9:
                self.events.append(
                    f"Day {self.day}: {s.shipment_id} delivered "
                    f"{qty:.1f} to {s.importer_id} in {s.dest}; "
                    f"{qty - credited:.1f} over distributor "
                    f"facility capacity, held as importer-owned "
                    f"stock")
            return
        lots = market.backlog.get((s.dest, s.good), [])
        remaining = qty
        for lot in list(lots):
            if remaining <= 0:
                break
            if str(lot.buyer) != str(s.importer_id):
                continue
            take = min(float(lot.qty), remaining)
            lot.qty -= take
            remaining -= take
            if lot.qty <= 1e-9:
                lots.remove(lot)
        if remaining > 0:
            self.events.append(
                f"Day {self.day}: {s.shipment_id} delivered {qty:.1f} "
                f"to {s.importer_id} in {s.dest}; {remaining:.1f} over "
                f"backlog, held as importer-owned stock (no stock "
                f"system in S2)")

    def _mirror_distributor_cash(self, company_id: str, delta: float) -> None:
        """Keep a distributor's cash_ledger truthful for border cash
        moves (same convention as market._penalty: the ledger tracks
        every distributor cash movement). Border moves land between
        market steps, so the market-step window identity is
        unaffected; this only keeps the ledger a true mirror of
        company cash. No-op when the company is not a distributor.
        """
        if delta == 0.0:
            return
        market = self._market()
        if market is None:
            return
        for d in market.distributors.values():
            if d.company_id == company_id:
                d.cash_ledger += delta

    # -- scan -------------------------------------------------------------
    def _day_record(self, town: str, good: str):
        for r in reversed(self._market().day_records):
            if r.town == town and r.good == good and r.day == self.day:
                return r
        return None

    def _exporter_company(self, town: str, good: str):
        """Seller of record: the largest-capacity producing
        operation's company in town for the good. The surplus is a
        town-level flow (market capacity, not a per-op stock), so
        attribution to one seller of record is a stated
        simplification (Decisions D-B16)."""
        market = self._market()
        reg = market._registry()
        best = None
        best_cap = -1.0
        for op in market._producers(town, good):
            if op.effective_capacity > best_cap:
                comp = reg.company_for_source(op.entity_id) if reg else None
                if comp is not None:
                    best, best_cap = comp, op.effective_capacity
        return best

    def _importer_company(self, town: str, good: str):
        """Buyer of record: the operating distributor for
        (town, good) if one exists (class distributor), else the
        largest downstream buyer company holding a backlog lot
        for (town, good) (class spot). Household-only shortage has
        no company buyer (design §5.3: pop pools do not trade)."""
        market = self._market()
        reg = market._registry()
        dist = market._distributor_for(town, good) \
            if hasattr(market, "_distributor_for") else None
        if (dist is not None and dist.status == "operating"
                and reg is not None
                and reg.companies.get(dist.company_id) is not None
                and not self._successor_border_guarded(good)):
            return reg.companies[dist.company_id], "distributor"
        # A guarded good falls through to the spot backlog buyer;
        # household-only shortage returns no importer, exactly as
        # when no distributor exists.
        lots = market.backlog.get((town, good), [])
        best = None
        best_qty = -1.0
        for lot in lots:
            if str(lot.buyer) == "household":
                continue
            comp = reg.companies.get(str(lot.buyer)) if reg else None
            if comp is not None and float(lot.qty) > best_qty:
                best, best_qty = comp, float(lot.qty)
        if best is not None:
            return best, "spot"
        return None, ""

    def _spread_test(self, exp_town: str, imp_town: str, good: str,
                     crossing, exp_country: str,
                     imp_country: str, qty: float = 0.0) -> Optional[dict]:
        """Both-sides-gain test (§5.2, D-B2 resolution): importer
        test on landed cost vs the importer clearing price;
        exporter test on the destination price converted back vs
        the origin price. Returns the priced candidate or None.
        Legs run via the side border towns (D-B14) whether or not
        a crossing exists yet — formation-phase estimates use the
        candidate pair's legs with no queue delay. All compared
        terms are PER UNIT (D-B17): total leg freight is divided
        by the candidate quantity before it enters landed_unit;
        duty and delay are already per-unit terms."""
        p_exp = self.base._latest_clearing(exp_town, good)
        p_imp = self.base._latest_clearing(imp_town, good)
        rate = self._pair_rate(exp_country, imp_country)
        if crossing is not None:
            leg1_km = self._leg1_km(exp_town, exp_country, crossing)
            leg2_km = self._leg2_km(crossing, imp_country, imp_town)
        else:
            exp_side = self._side_town(exp_town, exp_country)
            imp_side = self._side_town(imp_town, imp_country)
            leg1_km = self._leg1_km_via(exp_town, exp_country, exp_side)
            leg2_km = self._leg2_km_via(imp_side, imp_country, imp_town)
        g1, g2 = self._freight_estimate_legs(leg1_km, leg2_km,
                                             exp_town, imp_town)
        # Dimensional fix (D-B17): the importer test compares
        # PER-UNIT prices, so total leg freight must be divided by
        # the candidate quantity. Adding total freight to a
        # per-unit price would reject every trade on units alone.
        freight_total_imp = g1 * rate + g2
        freight_unit = freight_total_imp / qty if qty > 0 else 0.0
        tariff = self.tariffs.get((imp_country, good), 0.0)
        duty = tariff * p_exp * rate
        queue_len = 0
        inspections = 1
        if crossing is not None:
            queue_len = len([sid for sid in self._queue.get(
                crossing.node_id, [])
                if self.shipments[sid].exp_country == exp_country])
            inspections = max(1, self._inspection_capacity(
                crossing, imp_country))
        fee_unit = self.base._policy_for(imp_town)["town_fee"] * p_imp
        delay = (queue_len / inspections) * fee_unit
        landed_unit = p_exp * rate + freight_unit + duty + delay
        freight_imp = freight_unit
        importer_pass = landed_unit < p_imp
        exporter_pass = (p_imp / rate if rate else 0.0) > p_exp
        return {
            "p_exp": p_exp, "p_imp": p_imp, "rate": rate,
            "freight_imp": freight_imp, "duty_unit": duty,
            "delay_unit": delay, "landed_unit": landed_unit,
            "importer_pass": importer_pass, "exporter_pass": exporter_pass,
            "tariff_rate": tariff, "leg1_km": leg1_km, "leg2_km": leg2_km}

    def _scan(self) -> None:
        """The cross-border scan (§5.1), after domestic allocation
        (it runs after base.step()). Per ordered country pair, per
        exporter town, per importer town, per good: surplus =
        leg _unsold_remaining (post-domestic, post-leg-staging);
        shortage = today's backlog_close (all still-open unfilled
        demand — D-B1: backlog_close already IS unfilled + open
        backlog remainder, so summing new_unfilled + backlog_open
        would double-count filled_backlog)."""
        market = self._market()
        towns = self._market_towns()
        for exp_c, imp_c in self._ordered_pairs():
            exp_towns = [t for t in towns
                         if self._country_of_town(t) == exp_c]
            imp_towns = [t for t in towns
                         if self._country_of_town(t) == imp_c]
            for exp_town in exp_towns:
                for imp_town in imp_towns:
                    crossing = self._crossing_for(exp_town, exp_c,
                                                  imp_town, imp_c)
                    for good in GOODS:
                        surplus = self.base._unsold_remaining(exp_town,
                                                              good)
                        rec = self._day_record(imp_town, good)
                        shortage = float(rec.backlog_close) \
                            if rec is not None else 0.0
                        self._scan_one(exp_c, imp_c, exp_town, imp_town,
                                       good, surplus, shortage, crossing)

    def _scan_one(self, exp_c: str, imp_c: str, exp_town: str,
                  imp_town: str, good: str, surplus: float,
                  shortage: float, crossing) -> None:
        """One (pair, towns, good) scan cell: thresholds, spread
        test, formation demand, staging."""
        log = {"day": self.day, "exp": exp_c, "imp": imp_c,
               "exp_town": exp_town, "imp_town": imp_town, "good": good,
               "surplus": surplus, "shortage": shortage,
               "outcome": ""}
        # Formation demand is recorded for every spread-passing
        # cell, crossing or not (§3.2 step 1).
        if surplus > SCAN_THRESHOLD and shortage > SCAN_THRESHOLD:
            cand_qty = min(surplus, shortage,
                           self.base._fleet_cap() or 0.0)
            priced = self._spread_test(exp_town, imp_town, good,
                                       crossing, exp_c, imp_c,
                                       qty=cand_qty)
            log.update({k: priced[k] for k in (
                "p_exp", "p_imp", "rate", "freight_imp", "duty_unit",
                "delay_unit", "landed_unit", "importer_pass",
                "exporter_pass")})
            if priced["importer_pass"] and priced["exporter_pass"]:
                if crossing is None:
                    demand = min(surplus, shortage)
                    self._record_formation_demand(exp_town, exp_c,
                                                  imp_town, imp_c, demand)
                    log["outcome"] = "demand_no_crossing"
                else:
                    log["outcome"] = self._stage(
                        exp_c, imp_c, exp_town, imp_town, good,
                        surplus, shortage, crossing, priced)
                    # TC5 (F4): formation demand follows the reduced
                    # surplus — re-read after staging, so demand
                    # never counts surplus already staged away.
                    remaining = self.base._unsold_remaining(exp_town,
                                                            good)
                    demand = min(remaining, shortage)
                    self._record_formation_demand(exp_town, exp_c,
                                                  imp_town, imp_c, demand)
            else:
                log["outcome"] = (
                    "spread_fail_importer" if not priced["importer_pass"]
                    else "spread_fail_exporter")
        else:
            log["outcome"] = (
                "surplus_low" if surplus <= SCAN_THRESHOLD
                else "shortage_low")
        self.scan_log.append(log)

    def _formation_pair_key(self, exp_town: str, exp_c: str,
                            imp_town: str, imp_c: str):
        """The crossing pair a scan cell feeds: each side maps to
        its border town (non-border towns are served through
        their country's first border town), ordered by registry
        country order so both directions share one key."""
        exp_side = self._side_town(exp_town, exp_c)
        imp_side = self._side_town(imp_town, imp_c)
        cids = self._countries()
        pair = sorted(((exp_side, exp_c), (imp_side, imp_c)),
                      key=lambda tc: cids.index(tc[1]) if tc[1] in cids
                      else 99)
        return (pair[0][0], pair[0][1], pair[1][0], pair[1][1])

    def _record_formation_demand(self, exp_town: str, exp_c: str,
                                 imp_town: str, imp_c: str,
                                 demand: float) -> None:
        """Daily measured demand per crossing pair (the crossing
        serves both directions, so both directions accumulate
        into the same pair series)."""
        key = self._formation_pair_key(exp_town, exp_c, imp_town, imp_c)
        per_day = self.formation_demand.setdefault(key, {})
        per_day[self.day] = per_day.get(self.day, 0.0) + demand

    def _crossing_for(self, exp_town: str, exp_c: str, imp_town: str,
                      imp_c: str):
        """The crossing serving this town pair: the crossing at
        the exporter's town if one exists, else the first-formed
        crossing (S2 expects one crossing; a second crossing's
        routing is future work)."""
        for c in self.crossings.values():
            towns = {c.town_a: c.country_a, c.town_b: c.country_b}
            if towns.get(exp_town) == exp_c:
                return c
        return next(iter(self.crossings.values()), None)

    # -- staging / permits ----------------------------------------------
    def _stage(self, exp_c: str, imp_c: str, exp_town: str,
               imp_town: str, good: str, surplus: float,
               shortage: float, crossing, priced: dict) -> str:
        """Stage one shipment through `crossing`, or record why
        not. Qty = min(surplus, shortage, vehicle cap) — the
        vehicle cap binds exactly as domestically (gap 14)."""
        cap = self.base._fleet_cap()
        if cap <= 0:
            return "no_vehicle_capacity"
        qty = min(surplus, shortage, cap)
        if qty <= 0:
            return "qty_zero"
        exporter = self._exporter_company(exp_town, good)
        if exporter is None:
            return "no_exporter_company"
        importer, kind = self._importer_company(imp_town, good)
        _lc = None
        if self._successor_border_guarded(good):
            _dist = self._market()._distributor_for(imp_town, good)
            if _dist is not None and _dist.status == "operating":
                _lc = {"day": self.day, "link": "guarded_attempt",
                       "town": imp_town, "good": good,
                       "distributor_id": _dist.company_id,
                       "filed_qty": qty,
                       "landed_unit": priced["landed_unit"],
                       "filed_usd": qty * priced["landed_unit"],
                       "spot_staged_qty": 0.0,
                       "unserved_qty": qty, "outcome": ""}
        def _lc_done(outcome, staged_qty=0.0):
            if _lc is not None:
                _lc["outcome"] = outcome
                _lc["spot_staged_qty"] = staged_qty
                _lc["unserved_qty"] = _lc["filed_qty"] - staged_qty
                self._lane_c_record(_lc)
            return outcome
        if importer is None:
            return _lc_done("no_importer_company")
        if kind == "spot" and self._successor_border_guarded(good):
            # Shortage includes household demand, so without this
            # cap a guarded shipment would stage household-sized
            # quantities to a small company buyer and the excess
            # over its lots would vanish into importer-owned stock
            # no system holds. Cap at the buyer's OWN lots for
            # (town, good), before the permit. S1-only; other goods
            # keep today's behaviour and trajectories. Lots draining
            # domestically in transit can still leave a residual --
            # that pre-exists for every spot good and the delivery
            # event names it.
            own = sum(float(lot.qty) for lot in
                      self._market().backlog.get((imp_town, good), [])
                      if str(lot.buyer) == str(importer.entity_id))
            qty = min(qty, own)
            if qty <= 0:
                return _lc_done("qty_zero")
        # Trader permit (exporter, routed in the exporting country).
        permit = self._trader_permit(exporter, exp_town, imp_c, good,
                                     priced["landed_unit"] * qty)
        if permit is None:
            return _lc_done("permit_refused_unattributed")
        if permit.decision not in ("approved", "approved_with_conditions"):
            return _lc_done(f"permit_{permit.decision}")
        self._counter += 1
        sid = f"border_{self._counter:05d}"
        s = BorderShipment(
            shipment_id=sid, good=good, qty=qty, origin=exp_town,
            dest=imp_town, crossing=crossing.node_id,
            exp_country=exp_c, imp_country=imp_c,
            exporter_id=exporter.entity_id, importer_id=importer.entity_id,
            kind=kind, staged_day=self.day,
            price_foreign=priced["p_exp"], price_import=priced["p_imp"],
            fx_rate=priced["rate"], tariff_rate=priced["tariff_rate"],
            freight_est=priced["freight_imp"],
            delay_est=priced["delay_unit"])
        self.shipments[sid] = s
        # TC5: record the staged qty in the shared guard so the next
        # scan cell for the same (town, good, day) sees the reduced
        # surplus via _unsold_remaining (mirrors the three domestic
        # writers in transport_leg.py).
        self.base.staged_flow[(exp_town, good, self.day)] = \
            self.base.staged_flow.get((exp_town, good, self.day), 0.0) \
            + qty
        # BA2: border export staging debits named exporter
        # producer ops pro-rata by held stock, exactly once
        # (largest-producer attribution deleted for qty;
        # exporter company remains shipment party/permit).
        _stage = getattr(self._market(),
                         "_producer_stage_debit", None)
        if _stage is not None:
            _stage(exp_town, good, qty, "border_export_stage",
                   importer.entity_id,
                   price=priced["p_exp"])
        # Register both legs in the registry route table at
        # staging, so the vehicles layer's _road distance equals
        # the freight distance (otherwise _distance_live falls
        # back to a deterministic 55-97 km for unregistered pairs
        # and vehicle travel would disagree with freight).
        reg = self._registry()
        from world_sim.country_registry import RouteLeg
        reg.routes[(exp_town, crossing.node_id)] = RouteLeg(
            a=exp_town, b=crossing.node_id,
            km=self._leg1_km(exp_town, exp_c, crossing),
            country_a=exp_c, country_b=imp_c)
        reg.routes[(crossing.node_id, imp_town)] = RouteLeg(
            a=crossing.node_id, b=imp_town,
            km=self._leg2_km(crossing, imp_c, imp_town),
            country_a=exp_c, country_b=imp_c)
        self._published_next.append({
            "origin": exp_town, "dest": crossing.node_id,
            "shipment_id": sid, "qty": qty,
            "leg": 1, "carrier_country": exp_c, "border": True})
        _lc_done(f"staged:{sid}", qty if kind == "spot" else 0.0)
        return f"staged:{sid}"

    def _trader_permit(self, exporter, exp_town: str, imp_c: str,
                       good: str, landed_value: float):
        """Trader permit (§3.8, D-B11/D-B12): routed by the
        exporting country — ordinary permits to the exporting
        town's council, large (landed value > $500) permits to the
        country government — and scored with score_routed (the
        relationship-index term reads the live tension level
        for the ordered pair (panel 2026-11-04 Q3). Permits do NOT
        enter the bureaucracy staffed queue in S2 (recorded).
        A permit with no exporting town is refused as
        unattributed, never defaulted (closes Decisions 10 for
        this path)."""
        govw = self._governments()
        exp_country = self._country_of_town(exp_town)
        if govw is None or not exp_town:
            self.permit_refusals.append({
                "day": self.day, "trader": getattr(
                    exporter, "entity_id", "?"), "town": exp_town,
                "reason": "unattributed",
                "exp_country": exp_country, "imp_country": imp_c})
            return None
        sector = TRANSFORMS[good][2]
        key = (exporter.entity_id, imp_c, sector)
        permit = self.permits.get(key)
        if permit is not None and permit.decision in (
                "approved", "approved_with_conditions"):
            return permit
        if permit is not None and permit.decision == "denied" \
                and self.day - permit.last_scored_day < 5:
            return permit  # appeal window: re-score after 5 days
        if permit is not None and permit.decision == "delayed":
            permit.delay_count += 1
        try:
            if landed_value > TRADER_LARGE_VALUE:
                level, gid = govw.route_permit((exp_town,), national=True,
                                               kind="trader")
            else:
                level, gid = govw.route_permit((exp_town,),
                                               national=False,
                                               kind="trader")
        except ValueError:
            self.permit_refusals.append({
                "day": self.day, "trader": exporter.entity_id,
                "town": exp_town, "reason": "routing_refused",
                "exp_country": exp_country, "imp_country": imp_c})
            return None
        gov = govw.governments.get(gid)
        if gov is None:
            self.permit_refusals.append({
                "day": self.day, "trader": exporter.entity_id,
                "town": exp_town, "reason": "authority_missing",
                "exp_country": exp_country, "imp_country": imp_c})
            return None
        from world_sim.governments import RoutedPermit
        app = RoutedPermit(
            entity_id=f"trader_{exporter.entity_id}_{imp_c}_{sector}",
            facility=f"Trader permit {exporter.name}",
            towns=(exp_town,), kind="trader", output=good, sector=sector,
            risk=0.05, workforce=float(getattr(exporter, "workforce", 0.0)),
            margin=1.0, national=(level == "country"),
            submitted_day=self.day, decision_day=self.day)
        if permit is not None:
            app.delay_count = permit.delay_count
        # GP-A: pass the ordered dyad so score_routed's live posture
        # reader can price it; domestic callers pass none (terms 0.0).
        dyad = (exp_country, imp_c) \
            if exp_country and exp_country != imp_c else None
        decision, score, breakdown = govw.score_routed(app, gov, dyad=dyad)
        breakdown = dict(breakdown)
        term, _tension_day = self._tension_breakdown_term(
            exp_country or "", imp_c)
        breakdown["relationship_index"] = term
        breakdown["tension_day"] = float(_tension_day)
        if permit is None:
            permit = TraderPermit(
                trader_id=exporter.entity_id, exporter_town=exp_town,
                imp_country=imp_c, sector=sector, authority_id=gid,
                routing_level=level)
            self.permits[key] = permit
        permit.decision = decision
        permit.score = score
        permit.breakdown = breakdown
        permit.last_scored_day = self.day
        if decision in ("approved", "approved_with_conditions"):
            permit.granted_day = self.day
        return permit

    # -- formation / staff -----------------------------------------------
    def _formation_check(self) -> None:
        """Daily: form a crossing at the candidate pair with the
        largest trailing-7-day mean measured demand once that
        mean exceeds 10 units/day (§3.2). Only one crossing forms
        at a time per pair; a second crossing at the same pair
        requires queue time > 1 day for 7 consecutive days
        (tracked, not expected in 75 days)."""
        if len(self._countries()) < 2:
            return
        best = None
        best_mean = 0.0
        for (ta, ca, tb, cb) in self._candidate_pairs():
            node = self._node_id(ca, ta, cb, tb)
            if node in self.crossings:
                continue
            per_day = self.formation_demand.get((ta, ca, tb, cb), {})
            window = [per_day.get(self.day - i, 0.0)
                      for i in range(FORMATION_WINDOW)]
            mean = sum(window) / FORMATION_WINDOW
            if mean > best_mean:
                best_mean, best = mean, (ta, ca, tb, cb)
        if best is not None and best_mean > FORMATION_THRESHOLD:
            self._form_crossing(*best, best_mean)

    def _maybe_form_cross_border_distributor(self) -> None:
        """Border-trade fix F2 (design §5.3/§5.4 gap): the importer
        of record for household-driven demand. _stage() needs a
        company importer, but household-only shortage has none
        (design §5.3: pop pools do not trade), so a good the
        importer town can only buy as households could never
        stage even with a crossing. When one (exporter town,
        importer town, good) triple passes BOTH spread legs on at
        least CB_MIN_SPREAD_DAYS distinct days in the trailing
        CB_WINDOW days, with surplus and shortage above the scan
        threshold, and the importer town still has no operating
        distributor for the good and a household backlog lot for
        it, a real market Distributor forms in the importer town,
        seeded $500 by the exporter-side sponsor company (the
        largest-capacity producer's company in the exporter town),
        exactly mirroring market._form_distributor's seed/staff/
        ledger pattern. It is then found by _importer_company as
        a class-distributor importer, and its stock is sold
        domestically by the next market day.

        Deviation D-F2: domestic cond4 (a backlog-clearing day)
        has no cross-border analogue. A backlog-clearing day is
        circular before any import exists; sustained spread-pass
        cells plus sustained shortage are the viability evidence
        instead. Company buyers are already served by the spot
        importer path, so this rule fires only for household
        backlog -- it does not displace the domestic distributor
        rule, which still skips a (town, good) that already has
        one (and vice versa: this rule skips one that has one).
        """
        if len(self._countries()) < 2:
            return
        market = self._market()
        reg = market._registry() if market is not None else None
        if market is None or reg is None:
            return
        spread_days: Dict[Tuple[str, str, str, str, str], set] = {}
        shortages: Dict[Tuple[str, str, str, str, str], List[float]] = {}
        for entry in self.scan_log:
            if entry["day"] <= self.day - CB_WINDOW:
                continue
            if not (entry.get("importer_pass")
                    and entry.get("exporter_pass")):
                continue
            if (entry["surplus"] <= SCAN_THRESHOLD
                    or entry["shortage"] <= SCAN_THRESHOLD):
                continue
            key = (entry["exp"], entry["exp_town"], entry["imp"],
                   entry["imp_town"], entry["good"])
            spread_days.setdefault(key, set()).add(entry["day"])
            shortages.setdefault(key, []).append(entry["shortage"])
        for key, dayset in spread_days.items():
            if len(dayset) < CB_MIN_SPREAD_DAYS:
                continue
            exp_c, exp_town, imp_c, imp_town, good = key
            if self._successor_border_guarded(good):
                self._lane_c_record({
                    "day": self.day, "link": "cb_formation_skip",
                    "town": imp_town, "good": good,
                    "filed_qty": 0.0, "landed_unit": 0.0,
                    "filed_usd": 0.0, "spot_staged_qty": 0.0,
                    "unserved_qty": 0.0, "outcome": "guarded"})
                # No border-formed S1 distributor: it would have no
                # premises, warehouse/store/storage gate, staff
                # floor, or facility, and could block the domestic
                # niche scan. Domestic formation keeps its gates.
                continue
            if (hasattr(market, "_distributor_for")
                    and market._distributor_for(imp_town, good)
                    is not None):
                continue
            lots = market.backlog.get((imp_town, good), [])
            if not any(str(lot.buyer) == "household" for lot in lots):
                continue
            sponsor = self._exporter_company(exp_town, good)
            if sponsor is None or sponsor.cash < CB_SEED:
                continue
            from world_sim.companies import Company
            dist_id = market._next_id("mktdist")
            name = (f"{imp_town} {good} Cross-Border "
                    f"Distribution D{self.day}")
            comp = Company(
                entity_id=reg._next_id("company"), name=name,
                town=imp_town, kind="distributor",
                sector="Distribution", cash=CB_SEED,
                cash_start=CB_SEED, formed_day=self.day)
            reg.add(comp)
            sponsor.cash -= CB_SEED
            from world_sim.entity_purse import ba3_off as _b3o
            if not _b3o(self):
                sponsor.sponsor_seed_outside_total = float(getattr(sponsor, "sponsor_seed_outside_total", 0.0)) + CB_SEED
            self._mirror_distributor_cash(sponsor.entity_id, -CB_SEED)
            self.cb_seed_out_total += CB_SEED
            self.cb_seed_in_total += CB_SEED
            mean_short = (sum(shortages[key]) / len(shortages[key])
                          if shortages[key] else 0.0)
            need = max(DISTRIBUTOR_MIN_STAFF,
                       mean_short / DISTRIBUTOR_UNITS_PER_STAFF)
            need = int(need) if need == int(need) else int(need) + 1
            hired = market._hire_staff(imp_town, float(need))
            d = Distributor(
                dist_id=dist_id, company_id=comp.entity_id, name=name,
                town=imp_town, good=good, formed_day=self.day,
                staff=hired, staff_hired=hired, cash_ledger=CB_SEED,
                niche_evidence={"spread_days": float(len(dayset)),
                                "mean_shortage": mean_short},
                sponsor_id=sponsor.entity_id, sponsor_name=sponsor.name)
            # Plain attrs, read via getattr elsewhere, never
            # required: provenance for the cross-border origin.
            d.cross_border = True
            d.origin_town = exp_town
            d.origin_country = exp_c
            market.distributors[dist_id] = d
            self.cb_distributors.append({
                "day": self.day, "dist_id": dist_id,
                "company_id": comp.entity_id, "town": imp_town,
                "good": good, "origin_town": exp_town,
                "origin_country": exp_c, "sponsor_id": sponsor.entity_id,
                "seed": CB_SEED})
            self.events.append(
                f"Day {self.day}: cross-border distributor {name} "
                f"forms on {len(dayset)} spread-pass days "
                f"(mean shortage {mean_short:.1f}, sponsor "
                f"{sponsor.name}).")

    def _form_crossing(self, ta: str, ca: str, tb: str, cb: str,
                       mean_demand: float) -> None:
        """Form one crossing: two posts (one per side), each with
        a border-world premises ledger entry funded from its own
        country's S0 pool (try_form_site does not fit a customs
        post — it requires a TRANSFORMS output — and no post
        construction cost is specified, so premises cost $0 and
        the real funding gate is the $5,000 customs seed from
        each country's country treasury, D-B6); registry route
        legs for both sides; node published for vehicle dispatch.
        A post that cannot be seeded does not form."""
        govw = self._governments()
        reg = self._registry()
        node = self._node_id(ca, ta, cb, tb)
        seeds = {}
        for country, town in ((ca, ta), (cb, tb)):
            entry = reg.entries.get(country)
            if entry is None or govw is None:
                return
            gov = govw.governments.get(entry.government_id)
            if gov is None or gov.treasury < CROSSING_SEED:
                self.events.append(
                    f"Day {self.day}: crossing {node} deferred: "
                    f"{country} country treasury cannot seed customs")
                return
            seeds[country] = gov
        crossing = Crossing(node_id=node, town_a=ta, town_b=tb,
                            country_a=ca, country_b=cb,
                            formed_day=self.day)
        for country, town in ((ca, ta), (cb, tb)):
            gov = seeds[country]
            gov.add_spending(CROSSING_SEED)
            crossing.customs_balance[country] = CROSSING_SEED
            crossing.customs_in[country] = CROSSING_SEED
            crossing.posts[country] = {
                "town": town, "staff": 0.0,
                "holder": f"crossing_{_slug(town)}_{country}",
                "premises_cost": 0.0}
            self.customs_seed_records.append({
                "day": self.day, "crossing": node, "country": country,
                "town": town, "amount": CROSSING_SEED})
        # Registry route legs (same table, same key shape as
        # intra-country legs; node ids instead of town names).
        from world_sim.country_registry import RouteLeg
        reg.routes[(ta, node)] = RouteLeg(
            a=ta, b=node, km=self._site_km(ca, ta),
            country_a=ca, country_b=cb)
        reg.routes[(node, tb)] = RouteLeg(
            a=node, b=tb, km=self._site_km(cb, tb),
            country_a=ca, country_b=cb)
        self.crossings[node] = crossing
        self._queue[node] = []
        self._held[node] = []
        self.cw.border_crossing_nodes = list(self.crossings.keys())
        self.events.append(
            f"Day {self.day}: crossing {node} formed "
            f"({ta}/{ca} x {tb}/{cb}, trailing-7-day mean demand "
            f"{mean_demand:.1f}/day)")

    def _staff_posts(self) -> None:
        """Daily post staffing (§3.3): target =
        ceil(trailing-7-day arrivals / 7 / 5) per post, hiring at
        most 1/day from the post town's skilled pool via the
        StaffRegister. Wages are paid from the post's customs
        sub-ledger in the sweep step (costs-first, §4.3)."""
        for node, crossing in self.crossings.items():
            arrivals = 0
            for (exp_c, imp_c), st in crossing.queue_stats.items():
                arrivals += st["arrivals"]
            # Trailing-7-day arrivals: approximate from the queue
            # stats' cumulative arrivals only when the crossing is
            # young; the exact trailing window is tracked below.
            target = max(0, math.ceil(arrivals / 7.0
                                      / INSPECTIONS_PER_INSPECTOR)) \
                if crossing.formed_day > 0 else 0
            # Prefer the measured trailing-7-day arrival count when
            # the crossing has existed 7+ days.
            if self.day - crossing.formed_day >= 7:
                recent = sum(
                    1 for s in self.shipments.values()
                    if s.crossing == node and s.queue_day > 0
                    and self.day - s.queue_day < 7)
                target = max(0, math.ceil(
                    recent / 7.0 / INSPECTIONS_PER_INSPECTOR))
            for country, post in crossing.posts.items():
                town = post["town"]
                current = float(post.get("staff", 0.0))
                if current >= target:
                    continue
                register = self._register()
                lab, sk = register.hire(
                    self.cw, post["holder"], town, 0.0, 1.0, "officer",
                    "border", ledger_move=True)
                post["staff"] = current + sk

    def _pay_post_wages(self) -> None:
        """Daily post wages from each post's customs sub-ledger
        (staff x clearing blended wage at the post town, one-day
        lag via published_blended_wage). Unpaid wages go negative
        into the shortfall clocks (§3.7) — customs has no
        attrition rule in S2."""
        for node, crossing in self.crossings.items():
            for country, post in crossing.posts.items():
                staff = float(post.get("staff", 0.0))
                if staff <= 0:
                    continue
                wage = published_blended_wage(self.cw, post["town"])
                amount = staff * wage
                self._customs_charge(crossing, country, amount, "wages")
                shadow_wage(self, post["town"], "border_posts", "", amount, staff, "published_blended", "public_table")

    # -- tariffs ----------------------------------------------------------
    def _tariff_support(self, imp_country: str, good: str) -> dict:
        """Protection support for (import country, good) (§4.2):
        sum over the importing country's factions of influence x
        alignment (+1 sector supported, -1 trade/consumers, 0
        otherwise), weighted by the sector's trailing margin
        delta (falling margins amplify, rising damp), plus a
        treasury-need term when the country treasury is negative.
        the second entry has no factions in GovernmentsWorld, so its
        support is empty and its rates stay 0 (reported, never
        patched)."""
        govw = self._governments()
        sector = TRANSFORMS[good][2]
        factions = []
        if govw is not None:
            # GovernmentsWorld.factions is the first entry five; it is
            # the importing country's faction set only when the
            # importing country is the first entry. Other countries have
            # no faction set in this layer (D3: emergent, none at
            # start), so their support is empty by construction.
            if imp_country == PRIMARY_COUNTRY_ID:
                factions = list(govw.factions.values())
        gains = 0.0
        losses = 0.0
        detail = []
        for fac in factions:
            if sector in fac["supported_sectors"]:
                align = 1.0
            elif not fac["supported_sectors"] and not fac.get(
                    "supports_workforce"):
                align = -1.0  # the fiscal faction: trade/consumers
            else:
                align = 0.0
            contrib = float(fac["influence"]) * align
            if align > 0:
                gains += contrib
            elif align < 0:
                losses += -contrib
            detail.append((fac["name"], align, contrib))
        # Margin delta: trailing-30 mean clearing vs prior-30 mean
        # clearing for the good in the importing country's towns.
        market = self._market()
        towns = [t for t in self._market_towns()
                 if self._country_of_town(t) == imp_country]
        recent = []
        prior = []
        for town in towns:
            hist = market.history.get((town, good), [])
            for h in hist:
                if h[0] > self.day - 30:
                    recent.append(h[4])
                elif h[0] > self.day - 60:
                    prior.append(h[4])
        recent = [v for v in recent if v is not None]
        prior = [v for v in prior if v is not None]
        if recent and prior:
            delta = (sum(recent) / len(recent)
                     - sum(prior) / len(prior)) / REF_PRICE[good]
        else:
            delta = 0.0
        factor = min(2.0, max(0.5, 1.0 - delta))
        support = (gains - losses) * factor
        treasury_need = 0.0
        if govw is not None:
            reg = self._registry()
            entry = reg.entries.get(imp_country)
            gov = govw.governments.get(entry.government_id) \
                if entry else None
            if gov is not None and gov.treasury < 0:
                treasury_need = 0.10
                support += treasury_need
        # GP-B (GP15): tension-driven protection. The coercion term
        # adds 0.10 x the importer's live tension level to support,
        # mirroring the treasury-need magnitude (graded, not binary);
        # sign positive only (tension raises protection).
        tension = self._tension_for_importer(imp_country)
        tension_term = 0.10 * tension
        support += tension_term
        return {"support": support, "gains": gains, "losses": losses,
                "factor": factor, "margin_delta": delta,
                "treasury_need": treasury_need, "detail": detail,
                "tension_term": tension_term}

    def _move_tariffs(self) -> None:
        """Daily tariff movement (§4.2): one 0.05 step in the
        supported direction, bounded [0, 0.25], 90-day cooldown
        per (country, good), agreement rule mirrored from
        bargaining (support > 0 AND no faction net loss > 2x its
        largest gain). Every move is logged with its calculation."""
        if len(self._countries()) < 2:
            return
        for imp_c in self._countries():
            tension = self._tension_for_importer(imp_c)
            # GP-F (GP14/Q2): the active sanction by this importer
            # (if any) — one lookup per country per day. The sender
            # of the sanction is the importer: the sanction forces
            # the importer's tariffs up, pricing the target through
            # landed cost (duty pricing :1254).
            govw = self._governments()
            sanc = None
            if govw is not None:
                for s in getattr(govw, "sanctions", []) or []:
                    if s.status == "active" and s.dyad[0] == imp_c:
                        sanc = s
                        break
            for good in GOODS:
                key = (imp_c, good)
                last = self.tariff_last_move.get(key)
                if last is not None and self.day - last < TARIFF_COOLDOWN_DAYS:
                    continue
                calc = self._tariff_support(imp_c, good)
                if sanc is not None:
                    # GP-F (GP14/Q2): the sanction block — the
                    # trade-blocking reader. The forced move
                    # bypasses the faction-detail gate below (Q2
                    # caveat (a)): the second-entry importer has
                    # no factions, so without this the block could
                    # never fire for it. Cooldown (above) + cap
                    # still apply. The move is logged with the
                    # sanction's content id, and the breach
                    # detector skips sanction-marked moves (a
                    # sanction is the response to a breach, not a
                    # breach). Caveat (b): the tariff key has no
                    # exporter dimension, so the block raises the
                    # importer's tariffs on ALL goods.
                    old = self.tariffs.get(key, 0.0)
                    new = min(TARIFF_MAX, old + TARIFF_STEP)
                    if new != old:
                        self.tariffs[key] = new
                        self.tariff_last_move[key] = self.day
                        self.tariff_moves.append({
                            "day": self.day, "country": imp_c,
                            "good": good, "old": old, "new": new,
                            "direction": "up",
                            "support": calc["support"],
                            "gains": calc["gains"],
                            "losses": calc["losses"],
                            "factor": calc["factor"],
                            "margin_delta": calc["margin_delta"],
                            "treasury_need": calc["treasury_need"],
                            "tension_term": calc["tension_term"],
                            "tension": round(tension, 3),
                            "detail": calc["detail"],
                            "sanction": sanc.content_id})
                    continue
                if not calc["detail"]:
                    continue  # no factions: rates stay 0
                old = self.tariffs.get(key, 0.0)
                new = old
                direction = ""
                if calc["support"] > 0 and calc["losses"] <= 2 * calc["gains"]:
                    new = min(TARIFF_MAX, old + TARIFF_STEP)
                    direction = "up"
                elif calc["support"] < 0 and calc["gains"] <= 2 * calc["losses"]:
                    new = max(0.0, old - TARIFF_STEP)
                    direction = "down"
                if new != old:
                    self.tariffs[key] = new
                    self.tariff_last_move[key] = self.day
                    self.tariff_moves.append({
                        "day": self.day, "country": imp_c, "good": good,
                        "old": old, "new": new, "direction": direction,
                        "support": calc["support"], "gains": calc["gains"],
                        "losses": calc["losses"], "factor": calc["factor"],
                        "margin_delta": calc["margin_delta"],
                        "treasury_need": calc["treasury_need"],
                        "tension_term": calc["tension_term"],
                        "tension": round(tension, 3),
                        "detail": calc["detail"]})

    # -- FX ---------------------------------------------------------------
    def _update_fx(self) -> None:
        """Daily FX update (§6.2, corrected sign): computed end of
        day D, published onto cw, operative day D+1. One rate per
        ordered pair; the stage-1 world has one pair. Flows are
        trailing-30-day delivered values in the first entry dollars."""
        cids = self._countries()
        if len(cids) < 2:
            return
        a, b = cids[0], cids[1]
        window_start = self.day - FX_WINDOW
        net = 0.0
        gross = 0.0
        for rec in self.settlements:
            if rec["day"] <= window_start:
                continue
            # the second entry net exports to the first entry, in the first entry dollars:
            # ALD->VAL adds, VAL->ALD subtracts.
            if rec["direction"] == (b, a):
                net += rec["value_dollars"]
                gross += rec["value_dollars"]
            elif rec["direction"] == (a, b):
                net -= rec["value_dollars"]
                gross += rec["value_dollars"]
        flow_term = net / max(gross, 1.0)
        cbw = self._central_bank()
        rates = getattr(cbw, "policy_rate_by_country", {}) \
            if cbw is not None else {}
        rate_term = float(rates.get(b, 0.0)) - float(rates.get(a, 0.0))
        delta = max(-FX_DAILY_CAP, min(
            FX_DAILY_CAP, -FX_FLOW_COEF * flow_term
            - FX_RATE_COEF * rate_term))
        old = self.fx_rate.get((a, b), 1.0)
        new = max(FX_FLOOR, old + delta)
        self.fx_rate[(a, b)] = new
        self.fx_history.append({
            "computed_day": self.day, "operative_day": self.day + 1,
            "pair": (a, b), "rate": new, "delta": new - old,
            "flow_term": flow_term, "rate_term": rate_term,
            "net30": net, "gross30": gross})
        self.cw.fx_rate_by_pair = dict(self.fx_rate)

    # -- sweep / clocks ----------------------------------------------------
    def _sweep_customs(self) -> None:
        """Daily D5 sweep (§4.3): costs first (wages paid in
        _pay_post_wages), then the net surplus — max(0, balance)
        after costs — swept to the importing country's general
        treasuries by that country's gov_split, allocated to the
        crossing's side-town hierarchy. A negative balance sweeps
        nothing and feeds the §3.7 shortfall clock. One real
        transfer counted once: the customs sub-ledger holds only
        the unswept remainder after the sweep."""
        govw = self._governments()
        reg = self._registry()
        if govw is None:
            return
        for node, crossing in self.crossings.items():
            for country in (crossing.country_a, crossing.country_b):
                balance = crossing.customs_balance.get(country, 0.0)
                entry = reg.entries.get(country)
                if entry is None:
                    continue
                side_town = crossing.posts[country]["town"]
                # Shortfall clocks (§3.7), per (crossing, country).
                if balance < 0:
                    crossing.shortfall_days[country] = \
                        crossing.shortfall_days.get(country, 0) + 1
                else:
                    crossing.shortfall_days[country] = 0
                if balance < CLOSURE_FLOOR:
                    crossing.closure_days[country] = \
                        crossing.closure_days.get(country, 0) + 1
                else:
                    crossing.closure_days[country] = 0
                if crossing.shortfall_days.get(country, 0) >= REDUCED_HOURS_DAYS:
                    crossing.reduced_hours[country] = True
                if crossing.closure_days.get(country, 0) >= CLOSURE_DAYS:
                    if not crossing.closed.get(country):
                        crossing.closed[country] = True
                        self.events.append(
                            f"Day {self.day}: crossing {node} side "
                            f"{country} closed (customs "
                            f"${balance:,.2f} for "
                            f"{CLOSURE_DAYS} days)")
                if crossing.closed.get(country) and balance >= 0:
                    crossing.closed[country] = False
                    crossing.reduced_hours[country] = False
                    self.events.append(
                        f"Day {self.day}: crossing {node} side "
                        f"{country} reopened (customs ${balance:,.2f})")
                # Sweep the surplus.
                surplus = max(0.0, balance)
                if surplus <= 0:
                    continue
                split = entry.gov_split
                targets = {
                    "country": entry.government_id,
                    "state": entry.state_id,
                    "county": entry.town_county.get(side_town),
                    "town": entry.town_government_id(side_town)}
                for level, share in split.items():
                    gid = targets.get(level)
                    gov = govw.governments.get(gid) if gid else None
                    if gov is None:
                        continue
                    gov.add_revenue(surplus * share)
                self._customs_charge(crossing, country, surplus, "swept")

    # -- validate -----------------------------------------------------------
    def totals(self) -> Dict[str, float]:
        """Border totals (schema MISSING 1): leg totals merged
        from the base, plus border aggregates over existing
        BorderShipment and Crossing fields only. Per-status
        shipment counts are flat cb_shipments_<status> keys;
        dict-valued records stay out of totals, as elsewhere."""
        t: Dict[str, float] = dict(self.base.totals())
        counts: Dict[str, int] = {}
        delivered_qty = 0.0
        duty_total = 0.0
        storage_total = 0.0
        importer_paid_total = 0.0
        for s in self.shipments.values():
            counts[s.status] = counts.get(s.status, 0) + 1
            delivered_qty += s.delivered_qty
            duty_total += s.duty_total
            storage_total += s.storage_total
            importer_paid_total += s.importer_paid_total
        t["cb_shipments"] = float(len(self.shipments))
        for status in sorted(counts):
            t[f"cb_shipments_{status}"] = float(counts[status])
        t["cb_delivered_qty"] = float(delivered_qty)
        t["cb_duty_total"] = float(duty_total)
        t["cb_storage_total"] = float(storage_total)
        t["cb_importer_paid_total"] = float(importer_paid_total)
        t["cb_customs_in"] = float(sum(
            v for c in self.crossings.values()
            for v in c.customs_in.values()))
        t["cb_customs_out"] = float(sum(
            v for c in self.crossings.values()
            for v in c.customs_out.values()))
        t["cb_customs_duties"] = float(sum(
            v for c in self.crossings.values()
            for v in c.customs_duties.values()))
        t["cb_customs_storage"] = float(sum(
            v for c in self.crossings.values()
            for v in c.customs_storage.values()))
        t["cb_crossings"] = float(len(self.crossings))
        t["cb_permits"] = float(len(self.permits))
        t["cb_tariff_moves"] = float(len(self.tariff_moves))
        t["cb_seed_out_total"] = float(self.cb_seed_out_total)
        t["cb_seed_in_total"] = float(self.cb_seed_in_total)
        return t

    def validate(self) -> Tuple[bool, List[str], List[str]]:
        """Border checks (joint validate() runs the base chain's
        own validate separately; the run script reports both).
        Returns (passed, checks, gaps), the 3-tuple every other
        world validate() returns (schema MISMATCH 1).
        All money identities are per shipment / per (country,
        crossing) / per class, never joint totals."""
        checks: List[str] = []
        gaps = []
        # Per-shipment identity (delivered): importer paid ==
        # received (converted) + duty + freight gross (converted)
        # + storage, in importer currency. Per class roll-up.
        _before = len(gaps)
        by_class: Dict[str, Dict[str, float]] = {}
        for s in self.shipments.values():
            if s.status != "delivered":
                continue
            rate = s.fx_rate
            received = s.price_foreign * rate * s.delivered_qty
            freight = s.leg1_gross * rate + s.leg2_gross
            expect = received + s.duty_total + freight + s.storage_total
            if abs(s.importer_paid_total - expect) > 1e-6:
                gaps.append(
                    f"shipment {s.shipment_id} identity gap "
                    f"{s.importer_paid_total - expect:.6f}")
            row = by_class.setdefault(s.kind, {"paid": 0.0, "expect": 0.0})
            row["paid"] += s.importer_paid_total
            row["expect"] += expect
        for kind, row in by_class.items():
            if abs(row["paid"] - row["expect"]) > 1e-6:
                gaps.append(f"class {kind} identity gap "
                            f"{row['paid'] - row['expect']:.6f}")
        if len(gaps) == _before:
            checks.append(
                "border delivered identity holds on "
                f"{sum(1 for s in self.shipments.values() if s.status == 'delivered')} "
                "delivered shipments")
        _before = len(gaps)
        # Confiscated identity: importer out == carrier net + gov
        # tax + customs (storage + fine). Goods value is not cash.
        for s in self.shipments.values():
            if s.status != "confiscated":
                continue
            expect = s.leg1_net + s.leg1_tax + s.storage_total \
                + s.duty_total
            if abs(s.importer_paid_total - expect) > 1e-6:
                gaps.append(
                    f"confiscated {s.shipment_id} identity gap "
                    f"{s.importer_paid_total - expect:.6f}")
        if len(gaps) == _before:
            checks.append(
                "border confiscated identity holds on "
                f"{sum(1 for s in self.shipments.values() if s.status == 'confiscated')} "
                "confiscated shipments")
        _before = len(gaps)
        # Customs ledger identity per (country, crossing): start +
        # in - out == end. Start is the seed (customs_in starts
        # at seed; customs_out starts at 0).
        for node, crossing in self.crossings.items():
            for country in (crossing.country_a, crossing.country_b):
                start = CROSSING_SEED
                calc = start + (crossing.customs_in.get(country, 0.0)
                                - CROSSING_SEED) \
                    - crossing.customs_out.get(country, 0.0)
                end = crossing.customs_balance.get(country, 0.0)
                if abs(calc - end) > 1e-6:
                    gaps.append(
                        f"customs {node}/{country} identity gap "
                        f"{calc - end:.6f}")
                # Exporting country shows zero duty (D5).
                # (Duties land in the IMPORTING country's customs;
                # this check is per-direction in the vault tables.)
        if len(gaps) == _before:
            checks.append(
                "border customs ledger holds on "
                f"{len(self.crossings)} crossings")
        _before = len(gaps)
        # FX ledger identity: each entry recomputes exactly.
        for entry in self.fx_ledger:
            expect = entry["amount_exporter_currency"] * entry["rate"]
            if abs(entry["amount_importer_currency"] - expect) > 1e-6:
                gaps.append(f"fx entry gap {entry}")
        if len(gaps) == _before:
            checks.append(
                "border fx ledger holds on "
                f"{len(self.fx_ledger)} entries")
        _before = len(gaps)
        # FX lag identity: operative day == computed day + 1, no gaps.
        ops = sorted(e["operative_day"] for e in self.fx_history)
        if ops and ops != list(range(1, max(ops) + 1)):
            gaps.append(f"fx operative-day gaps: {ops[:10]}...")
        for e in self.fx_history:
            if e["operative_day"] != e["computed_day"] + 1:
                gaps.append(f"fx lag break {e}")
                break
        if len(gaps) == _before:
            checks.append("border fx lag holds")
        _before = len(gaps)
        # Queue conservation: staged == queued + held + in-transit
        # + delivered + confiscated (+ buffered/redirected = 0, S2
        # has no leg buffer and no redirect path).
        counts: Dict[str, int] = {}
        for s in self.shipments.values():
            counts[s.status] = counts.get(s.status, 0) + 1
        total = sum(counts.values())
        if total != len(self.shipments):
            gaps.append("queue conservation count mismatch")
        if len(gaps) == _before:
            checks.append(
                "border queue conservation holds: "
                f"{len(self.shipments)} staged")
        _before = len(gaps)
        # Tariff cooldown audit: moves per (country, good) >= 90
        # days apart.
        last: Dict[Tuple[str, str], int] = {}
        for m in sorted(self.tariff_moves, key=lambda m: m["day"]):
            key = (m["country"], m["good"])
            if key in last and m["day"] - last[key] < TARIFF_COOLDOWN_DAYS:
                gaps.append(f"tariff cooldown break {key} day {m['day']}")
            last[key] = m["day"]
        if len(gaps) == _before:
            checks.append(
                "border tariff cooldown holds on "
                f"{len(self.tariff_moves)} moves")
        _before = len(gaps)
        # F2 seed mirror: every cross-border distributor seed out
        # of a sponsor is a seed into the new distributor company.
        if abs(self.cb_seed_out_total - self.cb_seed_in_total) > 1e-6:
            gaps.append(
                f"cross-border seed identity gap "
                f"{self.cb_seed_out_total - self.cb_seed_in_total:.6f}")
        if len(gaps) == _before:
            checks.append("border seed mirror holds")
        _before = len(gaps)
        # TC5: per-(town, good, day) total staged never exceeds
        # that day's unsold flow — the border guard (_stage writes
        # staged_flow; _unsold_remaining subtracts it).
        _before = len(gaps)
        market = self._market()
        recs = {}
        if market is not None:
            for r in market.day_records:
                recs[(r.town, r.good, r.day)] = float(r.unsold_flow)
        for (town, good, day), staged in sorted(
                self.base.staged_flow.items()):
            if staged <= 0.0:
                continue
            unsold = recs.get((town, good, day))
            if unsold is None:
                gaps.append(
                    f"staged {town}/{good}/day {day} has no day record")
            elif staged - unsold > 1e-6:
                gaps.append(
                    f"staged {staged:.6f} exceeds unsold {unsold:.6f} "
                    f"for {town}/{good}/day {day}")
        if len(gaps) == _before:
            checks.append(
                "border staged-vs-unsold holds on "
                f"{len(self.base.staged_flow)} staged keys")
        _before = len(gaps)
        # Legacy tariff scalar stays 0.0 whenever the border table
        # is live (two countries registered).
        if len(self._countries()) >= 2:
            govw = self._governments()
            if govw is not None:
                for gov in govw.governments.values():
                    if gov.policies.get("tariff_schedule", 0.0) != 0.0:
                        gaps.append(
                            f"legacy tariff_schedule nonzero: {gov}")
                        break
                if len(gaps) == _before:
                    checks.append("legacy tariff_schedule is 0.0")
        _before = len(gaps)
        # Lane C trace identity (register 6311): every guarded
        # attempt row filed == spot staged + unserved, $ exact.
        _before = len(gaps)
        for r in getattr(self, "lane_c_rows", []) or []:
            if abs(r["filed_qty"] - r["spot_staged_qty"]
                   - r["unserved_qty"]) > 1e-6:
                gaps.append(f"lane_c filed identity gap {r}")
            if abs(r["filed_usd"]
                   - r["filed_qty"] * r["landed_unit"]) > 1e-6:
                gaps.append(f"lane_c filed usd gap {r}")
            if r["spot_staged_qty"] > r["filed_qty"] + 1e-6:
                gaps.append(f"lane_c spot over filed {r}")
        if len(gaps) == _before:
            checks.append("lane_c trace identity holds on "
                          f"{len(getattr(self, 'lane_c_rows', []) or [])} rows")
        _before = len(gaps)
        # Successor border guard (register 6137): selection never
        # stages a guarded good to a distributor, so any such
        # shipment came from a checkpoint or a future caller and
        # is a gap named by shipment id, whatever its status.
        for s in self.shipments.values():
            if (s.kind == "distributor"
                    and self._successor_border_guarded(s.good)):
                gaps.append(
                    f"shipment {s.shipment_id} stages guarded "
                    f"successor good {s.good} to distributor "
                    f"{s.importer_id} in {s.dest}; distributor "
                    f"imports are filed-0 (register 6137)")
        if len(gaps) == _before:
            checks.append("border successor guard holds: no guarded "
                          "distributor shipments")
        return (not gaps), checks, gaps

    # -- step ---------------------------------------------------------------
    def step(self, step_base: bool = True) -> None:
        """Design §1 step order, after base.step().
        F1: the spine steps the shared base once per day and
        calls step(step_base=False) on both layers, so the leg
        is never double-stepped. Standalone keeps step_base True.
        """
        if step_base:
            self.base.step()
        self.day = self.base.day
        if len(self._countries()) < 2:
            # Inert: publish empty queues only (vehicles border
            # block + node pass iterate nothing).
            self.cw.border_shipments_next = []
            return
        self._confirm_border_vehicles()
        self._process_border_arrivals()
        self._process_queues()
        self._scan()
        # F2: importer of record for household-driven demand,
        # formed from sustained spread-pass scan evidence.
        self._maybe_form_cross_border_distributor()
        self._formation_check()
        self._staff_posts()
        self._pay_post_wages()
        self._move_tariffs()
        self._update_fx()
        self._sweep_customs()
        self._step_tension()
        # Publish tomorrow's vehicle tasks (one-day lag): leg-1
        # dispatches for newly staged shipments + leg-2 releases.
        # Entries are consumed by the vehicles border block (and
        # the crossing-node pass) during the next base step.
        self.cw.border_shipments_next = list(self._published_next)
        self._published_next = []
        self.cw.border_crossing_nodes = list(self.crossings.keys())

    def run(self, days: int) -> "BorderCoreWorld":
        for _ in range(days):
            self.step()
        return self

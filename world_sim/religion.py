"""Religion and culture institutions for World-Sim, on top of the
economy backbone.

WRAP, PLUS A DOCUMENTED ACCOUNTING BOUNDARY
---------------------------------------------
This layer WRAPS ``world_sim/economy.py`` (and, through it,
infrastructure / environment / safety-net / education /
health / emergency / wiring / vehicles / security-forces /
god-mode / central-bank / demographics / reporting /
corruption / expansion / media / transport / property /
insurance / housing / families / companies / courts /
unified backbone).  It follows the health / education
pattern: institutions around a social service, with
premises, a training pipeline, a reconciled budget, and
members — but it does NOT rewrite backbone ledgers.

WHAT WAS MISSING, AND WHAT THIS ADDS
--------------------------------------
Before this layer, the first entry had population groups with
grievance and cohesion, emergent institutions (banks,
unions), and trait-cluster cultures from the courts
layer, but no religious congregation, no cultural
organisation, no religious or cultural event, and no
institution that turned shared practice into a measured
cohesion / grievance / trust effect.  Culture was a
trait cluster, not an institution with premises,
leaders, members, activities, and a budget.

This layer adds, per town (backbone towns plus operating
expansion settlements):
* A religious congregation and a cultural organisation
  as general spec rows, NOT a preset list of real
  religions, real cultures, or real festivals, and NOT
  using any real religion, culture, or festival name as
  if it were simulated.  Kinds are only "religious" and
  "cultural"; a congregation's identity is its town,
  its kind, and its generated id, never a named creed.
  Congregations form from documented conditions
  (population, town grievance, and unmet school need —
  unplaced children from the education layer where it
  reaches), with premises, leaders, members, and a
  reconciled budget.  Leaders are a trained profession:
  a 5-day pipeline, with quality from trained leaders
  (instructors) and a deterministic md5 offset.
* Cultural organisations on the same pattern: premises,
  members, activities (events), and a reconciled budget.
* Events: a generic gathering (religious) or festival
  (cultural) — generic event types, not named festivals
  — held every 15 days by each operating organisation,
  with attendance, donations, and a measured layer
  effect on grievance and trust (see below).
* Emergence and change: organisations grow toward
  capacity, split when they outgrow it (RULE CHANGE
  2026-10-25, approved by Dennis as the most
  human-faithful split rule: the split DIVIDES
  capacity — parent and daughter each get HALF the
  parent's previous capacity, because a splinter group
  does not magically acquire a second full-size
  premises — and both halves are then under a split
  cooldown, because a schism is costly and a group
  needs stabilisation time before another split is
  conceivable), merge when two small organisations
  of the same kind in the same town are both below
  20% of capacity, and dissolve after 10 consecutive
  days of negative cash (distress).
  Splits and merges are layer operations with exact
  cash/member accounting (split_out / merge_in fields,
  so the cash identity still holds); dissolutions in
  the main run are reported, never filled.

BINDING EFFECTS — LAYER INDICES, NEVER BACKBONE WRITES
-------------------------------------------------------
Religion/culture institutions change a layer cohesion
index, a layer grievance index, and a layer trust index
per town, computed from this layer's own members and
events and from the backbone grievance read (never
written):
  member_share = total members in town / town population
  cohesion = clamp(0.50 + 0.30*member_share
                   + 0.05*min(1, events_in_town/10), 0, 1)
  grievance_layer = clamp(backbone_grievance
                          - 0.05*member_share
                          - 0.002*events_in_town, 0, 1)
  trust_layer = clamp(0.60 + 0.03*member_share
                      + 0.001*events_in_town, 0, 1)
The backbone government trust and grievance are read,
never written; the "with institutions" figures are this
layer's indices, and the "without" figures are the
backbone reads, so the effect is measured, not claimed
as a backbone change.

ACCOUNTING BOUNDARY (read this before claiming more)
-----------------------------------------------------
Organisation cash, donations, members, leaders, events,
and the cohesion/grievance/trust indices are THIS
layer's ledgers, seeded as documented primitives (like
the hospital and school seeds).  They are never added
to a backbone total, and backbone ledgers are never
mutated ONLY by the TC6 labour debit: staff are debited to
the town labour ledger at intake (capped by free_lab /
free_skilled) and released on closure; town grievance, school
unplaced counts, and population are READ, never
written; and members/leaders are aggregate counts by
town, never named individuals (families are not named
here, because the families layer does not name
congregation members).

No real LLM call, no voting, no god-mode interventions
in this run, no rollback, no second country (the first entry
only).  Grievance, trust, and cohesion remain abstract
simulation effects: no graphic religious conflict detail
is modelled or described.  Determinism: hashlib.md5,
never Python hash(), for every threshold and timing.

PERFORMANCE INDEXES (2026-10-25, ten-year pilot gate fix)
-----------------------------------------------------------
Performance only — no rule change: split, merge,
dissolution, capacity, member-growth, donation, wage,
and maintenance rules and every threshold are exactly
as documented above.  What changed is how the layer
reads its own state:
* An active-org index (building + operating orgs only,
  in orgs-dict insertion order) replaces iterating
  every org ever created on every step, split check,
  and event day; closed/merged orgs stay in
  ``self.orgs``/``self.changes``/``self.rel_events``
  and remain fully retrievable — nothing is archived
  away, so no record becomes unretrievable by this fix.
* Per-town running totals (operating members by town
  and kind, events by town and kind) replace
  ``_update_indices`` re-summing every org and every
  event for every town on every day.  Totals are
  updated only on the mutation that changes them
  (member growth, budget, split, merge, dissolution,
  event), so ``_update_indices`` and ``totals()`` are
  O(towns), not O(towns x orgs/events).
* Per-step caches (labour cap, population, grievance,
  unplaced children per town) replace re-walking the
  wrapper chain for every org: those reads are frozen
  during a religion step (the base step has already
  run, and this layer never writes them), so caching
  them for one step returns exactly the same values.
* A ``_sync_indexes`` guard rebuilds the indexes and
  running totals from a full scan only if a caller
  appended to ``orgs``/``changes``/``rel_events``
  directly (unit tests do this); in a normal step the
  counts already match, so the guard is three integer
  comparisons.  All tracked mutation paths update the
  count snapshot, so a normal step never rebuilds.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from world_sim.economy import EconomyWorld
from world_sim.services import TOWNS, TOWN_POPULATION

PREMISES_DAYS = 3
LEADER_TRAINING_DAYS = 5
LEADER_WAGE = 2.0
DONATION_PER_MEMBER = {"religious": 0.08, "cultural": 0.06}
CAPACITY_SHARE = {"religious": 0.10, "cultural": 0.08}
EVENT_EVERY_DAYS = 15
EVENT_ATTENDANCE_SHARE = 0.5
EVENT_DONATION_PER_ATTENDEE = 0.10
DISTRESS_GRACE_DAYS = 10
SPLIT_MEMBER_MIN = 200.0
SPLIT_CAPACITY_FRACTION = 0.90
# RULE CHANGE 2026-10-25 (approved by Dennis): after a split,
# neither half may split again for 90 days.  Human terms: a
# schism divides people, premises, cash, and leaders, and the
# resulting groups need time to stabilise — rebuild trust,
# train leaders to the new (halved) target, and settle into
# their premises — before another doctrinal break is
# conceivable; real groups do not schism every few weeks.
# Sim terms: halving capacity alone cannot prevent a
# recursive re-split, because members and capacity both
# halve, so the members/capacity ratio stays ~0.90, exactly
# the split threshold — without a cooldown the same org
# would split again on the next step (the bug the original
# full-capacity daughter was papering over).  90 days is one
# sim season (seasons are 90-day blocks of the 360-day year),
# long enough to exceed the ~20-day regrowth time by several
# times, short enough that splits still occur in a 75-day run
# (first splits are by orgs that have never split, so the
# cooldown does not gate them) and repeatedly over a year.
# The daughter inherits the split day as its last-split day,
# so a lineage cannot dodge the cooldown by splitting
# through the daughter.
SPLIT_COOLDOWN_DAYS = 90
MERGE_CAPACITY_FRACTION = 0.20
FORMATION_DEMAND_THRESHOLD = 20.0
KINDS = ("religious", "cultural")


def clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))


def md5_offset(key: str) -> float:
    digest = hashlib.md5(key.encode("utf-8")).hexdigest()
    return int(digest[:8], 16) / 0xFFFFFFFF


_UNSET = object()


@dataclass
class LeaderCohort:
    count: int
    entered_day: int
    quality: float = 0.85


@dataclass
class Org:
    org_id: str
    town: str
    kind: str  # "religious" | "cultural"
    capacity: float = 0.0
    status: str = "building"  # building | operating | closed | merged
    formed_day: Optional[int] = None
    operating_day: Optional[int] = None
    premises_days_remaining: int = PREMISES_DAYS
    members: float = 0.0
    members_cum: float = 0.0
    leaders_trained: float = 0.0
    leaders_target: float = 0.0
    trainees: List[LeaderCohort] = field(default_factory=list)
    # TC6 mirrors (design panel 4420-4429): amounts this org has
    # debited from the town ledger (leaders skilled-only). Debit
    # at trainee intake, release on closure. The mirror equals
    # leaders_trained + trainees (integer all-skilled recruits),
    # so a split moves half the trained mirror to the daughter
    # and a merge moves the absorbed mirror to the survivor.
    hired_lab: float = 0.0
    hired_sk: float = 0.0
    leaders_quality_total: float = 0.0
    leaders_graduates: int = 0
    cash: float = 0.0
    seed: float = 0.0
    donations_total: float = 0.0
    event_donations_total: float = 0.0
    wages_total: float = 0.0
    maint_total: float = 0.0
    split_out_total: float = 0.0
    merge_in_total: float = 0.0
    events_count: int = 0
    distress_days: int = 0
    split_from: Optional[str] = None
    # Day of this org's most recent split (as parent or as
    # daughter); None if it has never split.  Enforces
    # SPLIT_COOLDOWN_DAYS.  New formations start at None.
    last_split_day: Optional[int] = None

    def leader_ratio(self) -> float:
        if self.leaders_target <= 0:
            return 0.0
        return clamp(self.leaders_trained / self.leaders_target, 0.0, 1.0)

    def leader_quality(self) -> float:
        if self.leaders_graduates <= 0:
            return 0.85
        return self.leaders_quality_total / self.leaders_graduates

    def leader_effectiveness(self) -> float:
        eff = self.leader_ratio() * self.leader_quality()
        if self.status == "closed":
            eff = 0.0
        return round(clamp(eff, 0.0, 1.0), 4)

    def cash_identity_ok(self, tol: float = 1.0) -> bool:
        expected = (self.seed + self.donations_total
                    + self.event_donations_total + self.merge_in_total
                    - self.wages_total - self.maint_total
                    - self.split_out_total)
        return abs(self.cash - expected) <= tol


@dataclass
class RelEvent:
    day: int
    town: str
    org_id: str
    kind: str
    event_type: str  # "gathering" | "festival"
    attendance: float = 0.0
    donations: float = 0.0


@dataclass
class OrgChange:
    day: int
    town: str
    kind: str
    change: str  # "formed" | "split" | "merge" | "dissolved"
    org_id: str
    detail: str = ""


class ReligionCultureWorld:
    """EconomyWorld + emergent religion/culture institutions.
    Backbone ledgers are mutated ONLY by the TC6 labour debit
    (staff debited at intake, released on closure)."""

    def __init__(self, seed: int = 20261024, countries=None):
        self.seed = seed
        self.day = 0
        self.base = EconomyWorld(seed=seed, countries=countries)
        self.cw = self.base.cw
        self.events: List[str] = []
        # GRIEVANCE-TRUTH AUDIT: fallback flag (see _grievance).
        self.grievance_fallback_used: bool = False
        self.grievance_fallback_towns: List[str] = []
        self.orgs: Dict[str, Org] = {}
        self.rel_events: List[RelEvent] = []
        self.changes: List[OrgChange] = []
        self._counter = 0
        self._first_events: set = set()
        self._initial_formed: set = set()
        # Performance indexes (see module header).  _active_orgs
        # holds building + operating orgs in insertion order;
        # _idx_town_kind maps (town, kind) -> ordered dict of
        # active org ids (a dict, not a set, so merge-pass order
        # matches the original orgs-dict order exactly).
        self._active_orgs: Dict[str, Org] = {}
        self._idx_town_kind: Dict[Tuple[str, str], Dict[str, None]] = {}
        self._members_by_town: Dict[str, float] = {}
        self._members_by_kind: Dict[str, float] = {}
        self._operating_by_kind: Dict[str, int] = {}
        self._events_by_town: Dict[str, int] = {}
        self._events_by_kind: Dict[str, int] = {}
        self._run_leaders: float = 0.0
        self._run_graduates: float = 0.0
        self._run_cash: float = 0.0
        self._run_donations: float = 0.0
        self._run_event_donations: float = 0.0
        self._run_attendance: float = 0.0
        self._run_splits: int = 0
        self._run_merges: int = 0
        self._run_dissolutions: int = 0
        self._run_formations: int = 0
        self._run_closed: int = 0
        self._run_merged: int = 0
        self._idx_counts: Tuple[int, int, int] = (-1, -1, -1)
        # Step-local caches (None outside a step(); see step()).
        self._step_cache: Optional[Dict[str, Dict[str, float]]] = None
        self._gov_cache = _UNSET
        self._edu_cache = _UNSET
        self.cohesion_by_town: Dict[str, float] = {}
        self.grievance_layer_by_town: Dict[str, float] = {}
        self.trust_layer_by_town: Dict[str, float] = {}
        self.grievance_backbone_by_town: Dict[str, float] = {}

    def _find_attr(self, attr: str):
        obj = self.base
        seen = set()
        while obj is not None and id(obj) not in seen:
            seen.add(id(obj))
            if hasattr(obj, attr):
                return getattr(obj, attr)
            obj = getattr(obj, "base", None)
        return None

    def _find_obj(self, type_name: str):
        obj = self.base
        seen = set()
        while obj is not None and id(obj) not in seen:
            seen.add(id(obj))
            if type(obj).__name__ == type_name:
                return obj
            obj = getattr(obj, "base", None)
        return None

    def _next_id(self, prefix: str) -> str:
        self._counter += 1
        return f"{prefix}_{self._counter:04d}"

    def _event_once(self, key: str, text: str) -> None:
        if key not in self._first_events:
            self._first_events.add(key)
            self.events.append(text)

    # -- performance indexes -----------------------------------------
    def _refresh_counts(self) -> None:
        """Mark indexes in sync after a tracked mutation.  All
        tracked mutation paths call this, so a normal step never
        triggers a rebuild in _sync_indexes."""
        self._idx_counts = (len(self.orgs), len(self.changes),
                            len(self.rel_events))

    def _sync_indexes(self) -> None:
        """Rebuild indexes/running totals from a full scan, but
        only if a caller appended to orgs/changes/rel_events
        directly (unit tests do this).  In a normal step the
        counts already match and this is three len() calls.
        Lists/dicts here are append-only, so count equality
        plus the tracked mutation paths (which maintain the
        running totals) is a valid sync check; field mutation
        of an existing org outside a tracked path is NOT
        detected, and totals()/indices readers always sync
        first, so such a mutation is picked up on the next
        read at the latest."""
        if (len(self.orgs), len(self.changes),
                len(self.rel_events)) == self._idx_counts:
            return
        active: Dict[str, Org] = {}
        town_kind: Dict[Tuple[str, str], Dict[str, None]] = {}
        members_town: Dict[str, float] = {}
        members_kind: Dict[str, float] = {}
        operating_kind: Dict[str, int] = {}
        events_town: Dict[str, int] = {}
        events_kind: Dict[str, int] = {}
        leaders = graduates = cash = donations = 0.0
        event_donations = attendance = 0.0
        splits = merges = dissolutions = formations = 0
        closed = merged = 0
        for org in self.orgs.values():
            if org.status in ("building", "operating"):
                active[org.org_id] = org
                town_kind.setdefault((org.town, org.kind),
                                     {})[org.org_id] = None
            if org.status == "operating":
                members_town[org.town] = (members_town.get(org.town, 0.0)
                                          + org.members)
                members_kind[org.kind] = (members_kind.get(org.kind, 0.0)
                                          + org.members)
                operating_kind[org.kind] = operating_kind.get(org.kind, 0) + 1
                leaders += org.leaders_trained
                cash += org.cash
            if org.status == "closed":
                closed += 1
            if org.status == "merged":
                merged += 1
            graduates += org.leaders_graduates
            donations += org.donations_total
            event_donations += org.event_donations_total
        for ev in self.rel_events:
            events_town[ev.town] = events_town.get(ev.town, 0) + 1
            events_kind[ev.kind] = events_kind.get(ev.kind, 0) + 1
            attendance += ev.attendance
        for ch in self.changes:
            if ch.change == "split":
                splits += 1
            elif ch.change == "merge":
                merges += 1
            elif ch.change == "dissolved":
                dissolutions += 1
            elif ch.change == "formed":
                formations += 1
        self._active_orgs = active
        self._idx_town_kind = town_kind
        self._members_by_town = members_town
        self._members_by_kind = members_kind
        self._operating_by_kind = operating_kind
        self._events_by_town = events_town
        self._events_by_kind = events_kind
        self._run_leaders = leaders
        self._run_graduates = graduates
        self._run_cash = cash
        self._run_donations = donations
        self._run_event_donations = event_donations
        self._run_attendance = attendance
        self._run_splits = splits
        self._run_merges = merges
        self._run_dissolutions = dissolutions
        self._run_formations = formations
        self._run_closed = closed
        self._run_merged = merged
        self._refresh_counts()

    def _register_active(self, org: Org) -> None:
        self._active_orgs[org.org_id] = org
        self._idx_town_kind.setdefault((org.town, org.kind),
                                       {})[org.org_id] = None

    def _unregister_active(self, org: Org) -> None:
        self._active_orgs.pop(org.org_id, None)
        key = (org.town, org.kind)
        bucket = self._idx_town_kind.get(key)
        if bucket is not None:
            bucket.pop(org.org_id, None)

    def _operating_add(self, org: Org, sign: float) -> None:
        """Add (sign +1) or remove (sign -1) an operating org
        from the operating running totals, at its current
        field values.  Callers must call this with the values
        as they stand at the transition."""
        self._members_by_town[org.town] = (
            self._members_by_town.get(org.town, 0.0)
            + sign * org.members)
        self._members_by_kind[org.kind] = (
            self._members_by_kind.get(org.kind, 0.0)
            + sign * org.members)
        self._operating_by_kind[org.kind] = (
            self._operating_by_kind.get(org.kind, 0) + int(sign))
        self._run_leaders += sign * org.leaders_trained
        self._run_cash += sign * org.cash

    def _gov_obj(self):
        if self._gov_cache is _UNSET:
            self._gov_cache = self._find_attr("gov")
        return self._gov_cache

    def _edu_obj(self):
        if self._edu_cache is _UNSET:
            self._edu_cache = self._find_obj("EducationWorld")
        return self._edu_cache

    def _cached(self, bucket: str, town: str, compute):
        """Step-local cache for a per-town read.  Outside a
        step() (cache is None) this computes directly, exactly
        as before; inside a step() the base step has already
        run and this layer never writes these reads, so the
        cached value is exactly the value a fresh read would
        return for the rest of the step."""
        if self._step_cache is not None:
            cache = self._step_cache[bucket]
            if town not in cache:
                cache[town] = compute(town)
            return cache[town]
        return compute(town)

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

    def _labour_cap(self, town: str) -> float:
        try:
            return float(self.base._labour_cap(town))
        except Exception:
            return float(self._place_population(town) * 0.45)

    def _grievance(self, town: str) -> float:
        # GRIEVANCE-TRUTH AUDIT (D8 step 4): fallback is 0.0
        # with a flag, never a silent 0.5 (see health.py).
        # Settlement towns read the migration layer's MEASURED
        # value via the security hook (single truth, §2.1).
        gov = self._gov_obj()
        if gov is not None:
            try:
                return float(gov.town_grievance(town))
            except Exception:
                pass
        try:
            sec = self._find_obj("SecurityForcesWorld")
            hook = getattr(sec, "settlement_grievance_by_town", {}) or {}
            if town in hook:
                return float(hook[town])
        except Exception:
            pass
        try:
            return float(self.cw.town_grievance(town))
        except Exception:
            self.grievance_fallback_used = True
            towns = getattr(self, "grievance_fallback_towns", None)
            if towns is None:
                towns = []
                self.grievance_fallback_towns = towns
            if town not in towns:
                towns.append(town)
            return 0.0

    def _unplaced_children(self, town: str) -> float:
        edu = self._edu_obj()
        if edu is None:
            return 0.0
        total = 0.0
        try:
            for school in getattr(edu, "schools", {}).values():
                if getattr(school, "town", "") == town:
                    total += float(getattr(school, "unplaced_today", 0.0))
        except Exception:
            return 0.0
        return total

    def _formation_demand(self, town: str) -> float:
        pop = self._cached("pop", town, self._place_population)
        return (pop * 0.01
                + self._cached("grievance", town, self._grievance) * pop * 0.01
                + self._cached("unplaced", town, self._unplaced_children) * 0.05)

    # -- formation -----------------------------------------------------
    def _ensure_orgs(self) -> None:
        self._sync_indexes()
        for town in self.places():
            for kind in KINDS:
                if (town, kind) in self._initial_formed:
                    continue
                demand = self._formation_demand(town)
                if demand < FORMATION_DEMAND_THRESHOLD:
                    continue
                pop = self._cached("pop", town, self._place_population)
                is_settlement = town not in TOWN_POPULATION
                seed = 1000.0 if is_settlement else 2000.0
                capacity = max(20.0, pop * CAPACITY_SHARE[kind])
                org = Org(
                    org_id=self._next_id("org"), town=town, kind=kind,
                    capacity=float(capacity),
                    leaders_target=max(1.0, capacity / 100.0),
                    cash=float(seed), seed=float(seed))
                self.orgs[org.org_id] = org
                self._register_active(org)
                self._initial_formed.add((town, kind))
                self.changes.append(OrgChange(
                    day=self.day, town=town, kind=kind, change="formed",
                    org_id=org.org_id,
                    detail=f"demand {demand:.1f}, capacity {capacity:.0f}"))
                self._run_formations += 1
                self._refresh_counts()

    # -- premises / training / growth / budget -------------------------
    def _advance_org(self, org: Org) -> None:
        self._sync_indexes()
        if org.status == "building":
            org.premises_days_remaining -= 1
            if org.premises_days_remaining <= 0:
                org.status = "operating"
                org.operating_day = self.day
                # Members/leaders are 0 for a building org (growth
                # and training only run while operating), but add
                # whatever it holds, so the transition is exact
                # even for a directly constructed building org.
                self._operating_add(org, +1.0)
                self._event_once(
                    f"operating_{org.town}_{org.kind}",
                    f"Day {self.day}: {org.kind} organisation operating "
                    f"in {org.town} (capacity {org.capacity:.0f})")
            return
        if org.status != "operating":
            return
        # Leader training: graduates after 5 days; quality from
        # trained leaders (instructors) plus a deterministic offset.
        for cohort in list(org.trainees):
            if self.day - cohort.entered_day >= LEADER_TRAINING_DAYS:
                org.leaders_trained += cohort.count
                org.leaders_quality_total += cohort.count * cohort.quality
                org.leaders_graduates += cohort.count
                self._run_leaders += cohort.count
                self._run_graduates += cohort.count
                org.trainees.remove(cohort)
        # Recruit leaders toward target, capped by labour supply.
        # Labour cap is identical for every org in a town on a
        # given day (the base step has already run), so it is
        # cached per town for the step instead of re-walking
        # the wrapper chain for every org.
        in_training = sum(c.count for c in org.trainees)
        need = org.leaders_target - org.leaders_trained - in_training
        if need > 0:
            # TC6 E6: leaders are skilled-only; the debit reads the
            # ledger's free_skilled fresh (never the cached supply
            # cap, whose //100 is dead). Free near 0 -> 0, never 1.
            led = self.cw.ledgers.get(org.town)
            if led is None:
                led = self.cw.ensure_settlement_ledger(
                    org.town, self._labour_cap(org.town) / 0.45)
            recruits = min(int(need), 2, int(led.free_skilled))
            if recruits > 0:
                # TC6: debit at intake, before the trainee
                # is appended.
                self.cw.debit_labour(org.town, 0.0, float(recruits))
                org.hired_sk += float(recruits)
                quality = clamp(0.70 + 0.20 * org.leader_ratio()
                                + 0.10 * md5_offset(
                                    f"{org.town}:{org.kind}:{self.day}"),
                                0.0, 1.0)
                org.trainees.append(LeaderCohort(
                    count=recruits, entered_day=self.day, quality=quality))
        # Member growth toward capacity: faster when leaders are
        # effective, slower when they are not — a leader shortage
        # measurably lowers growth.
        gap = org.capacity - org.members
        if gap > 0:
            growth = gap * 0.08 * (0.5 + 0.5 * org.leader_effectiveness()) + 1.0
            growth = min(growth, gap)
            org.members += growth
            org.members_cum += growth
            self._members_by_town[org.town] = (
                self._members_by_town.get(org.town, 0.0) + growth)
            self._members_by_kind[org.kind] = (
                self._members_by_kind.get(org.kind, 0.0) + growth)
        # Budget: donations in, wages and maintenance out.
        donations = org.members * DONATION_PER_MEMBER[org.kind]
        wages = org.leaders_trained * LEADER_WAGE
        maint = org.capacity * 0.01
        org.donations_total += donations
        org.wages_total += wages
        org.maint_total += maint
        org.cash += donations - wages - maint
        self._run_donations += donations
        self._run_cash += donations - wages - maint
        # Distress: 10 consecutive days of negative cash closes it.
        if org.cash < 0:
            org.distress_days += 1
        else:
            org.distress_days = 0
        if org.distress_days >= DISTRESS_GRACE_DAYS:
            # TC6: release the whole mirror before closing.
            self.cw.release_labour(org.town, org.hired_lab, org.hired_sk)
            org.hired_lab = 0.0
            org.hired_sk = 0.0
            self._operating_add(org, -1.0)
            self._unregister_active(org)
            org.status = "closed"
            self._run_closed += 1
            self.changes.append(OrgChange(
                day=self.day, town=org.town, kind=org.kind,
                change="dissolved", org_id=org.org_id,
                detail="distress: cash negative 10 consecutive days"))
            self._run_dissolutions += 1
            self._refresh_counts()

    # -- events ----------------------------------------------------------
    def _hold_events(self) -> None:
        if self.day % EVENT_EVERY_DAYS != 0:
            return
        self._sync_indexes()
        for org in list(self._active_orgs.values()):
            if org.status != "operating":
                continue
            attendance = org.members * EVENT_ATTENDANCE_SHARE
            donations = attendance * EVENT_DONATION_PER_ATTENDEE
            org.cash += donations
            org.event_donations_total += donations
            org.events_count += 1
            self._run_cash += donations
            self._run_event_donations += donations
            self._run_attendance += attendance
            self._events_by_town[org.town] = (
                self._events_by_town.get(org.town, 0) + 1)
            self._events_by_kind[org.kind] = (
                self._events_by_kind.get(org.kind, 0) + 1)
            self.rel_events.append(RelEvent(
                day=self.day, town=org.town, org_id=org.org_id,
                kind=org.kind,
                event_type="gathering" if org.kind == "religious"
                else "festival",
                attendance=attendance, donations=donations))
            self._event_once(
                f"event_{org.town}_{org.kind}",
                f"Day {self.day}: first {org.kind} event in {org.town} "
                f"(attendance {attendance:.0f})")
        self._refresh_counts()

    # -- split / merge ---------------------------------------------------
    def _split_org(self, org: Org) -> Optional[Org]:
        """Split an over-capacity organisation in two. Returns the
        new organisation, or None. Cash/member accounting is exact:
        the original records split_out, the new organisation is
        seeded with the split cash, so both cash identities hold."""
        self._sync_indexes()
        if org.status != "operating":
            return None
        if org.members < SPLIT_MEMBER_MIN:
            return None
        if org.members < SPLIT_CAPACITY_FRACTION * org.capacity:
            return None
        # Split cooldown (rule change 2026-10-25): neither half
        # may split again until SPLIT_COOLDOWN_DAYS have passed
        # since the last split.  Without this, halving capacity
        # below would leave the member/capacity ratio unchanged
        # (~0.90, the split threshold) and the same org would
        # split again on the next step, recursively.
        if (org.last_split_day is not None
                and self.day - org.last_split_day < SPLIT_COOLDOWN_DAYS):
            return None
        # RULE CHANGE 2026-10-25: a split DIVIDES capacity.
        # The daughter does NOT get a second full-size
        # premises for free; parent and daughter each keep
        # half the parent's previous capacity, and each
        # leader target is recomputed from its new capacity
        # (capacity/100).  Members, cash, and leaders are
        # halved exactly as before, so those running totals
        # are unchanged by a split (both halves stay
        # operating and sum to their pre-split values);
        # capacity itself is not a running total, so no
        # totals bookkeeping is needed for the capacity
        # change, only the operating count gaining the
        # daughter below.  Halving leaders and halving the
        # leaders target together keeps the leader ratio
        # (and hence leader effectiveness) continuous.
        half_members = org.members / 2.0
        half_cash = org.cash / 2.0
        half_leaders = org.leaders_trained / 2.0
        half_capacity = org.capacity / 2.0
        org.members = half_members
        org.cash = half_cash
        org.split_out_total += half_cash
        org.leaders_trained = half_leaders
        # TC6: the mirror splits with the trained leaders
        # (trainees stay with the parent).
        org.hired_sk -= half_leaders
        org.capacity = float(half_capacity)
        org.leaders_target = max(1.0, half_capacity / 100.0)
        org.last_split_day = self.day
        new = Org(
            org_id=self._next_id("org"), town=org.town, kind=org.kind,
            capacity=float(half_capacity), status="operating",
            formed_day=self.day, operating_day=self.day,
            premises_days_remaining=0, members=float(half_members),
            members_cum=float(half_members),
            leaders_trained=float(half_leaders),
            hired_sk=float(half_leaders),
            leaders_target=max(1.0, half_capacity / 100.0),
            cash=float(half_cash), seed=float(half_cash),
            split_from=org.org_id,
            last_split_day=self.day)
        self.orgs[new.org_id] = new
        self._register_active(new)
        self._operating_by_kind[new.kind] = (
            self._operating_by_kind.get(new.kind, 0) + 1)
        self.changes.append(OrgChange(
            day=self.day, town=org.town, kind=org.kind, change="split",
            org_id=new.org_id,
            detail=f"split from {org.org_id}: {half_members:.0f} members, "
                   f"${half_cash:,.2f}"))
        self._run_splits += 1
        self._refresh_counts()
        return new

    def merge_orgs(self, survivor_id: str, absorbed_id: str) -> bool:
        """Merge two organisations of the same town and kind.
        The survivor absorbs the absorbed organisation's members
        (capped at its capacity), cash (recorded as merge_in, so
        its cash identity holds), and leaders; the absorbed
        organisation is marked merged. Returns False unless both
        exist, share town and kind, and are operating."""
        self._sync_indexes()
        surv = self.orgs.get(survivor_id)
        absorbed = self.orgs.get(absorbed_id)
        if surv is None or absorbed is None:
            return False
        if surv.org_id == absorbed.org_id:
            return False
        if surv.town != absorbed.town or surv.kind != absorbed.kind:
            return False
        if surv.status != "operating" or absorbed.status != "operating":
            return False
        # Operating totals: members change only by the capacity
        # cap (survivor + absorbed, capped); leaders and cash
        # transfer to the survivor, so their operating sums are
        # unchanged; the absorbed org leaves the operating count.
        old_members = surv.members + absorbed.members
        surv.members = min(surv.capacity, old_members)
        delta_members = surv.members - old_members
        self._members_by_town[surv.town] = (
            self._members_by_town.get(surv.town, 0.0) + delta_members)
        self._members_by_kind[surv.kind] = (
            self._members_by_kind.get(surv.kind, 0.0) + delta_members)
        self._operating_by_kind[surv.kind] = (
            self._operating_by_kind.get(surv.kind, 0) - 1)
        surv.merge_in_total += absorbed.cash
        surv.cash += absorbed.cash
        surv.leaders_trained += absorbed.leaders_trained
        # TC6: the absorbed org's mirror moves to the survivor
        # (its trainees stay on the absorbed record, frozen, but
        # their debits are now the survivor's obligation).
        surv.hired_sk += absorbed.hired_sk
        absorbed.hired_sk = 0.0
        self._unregister_active(absorbed)
        absorbed.status = "merged"
        absorbed.members = 0.0
        absorbed.leaders_trained = 0.0
        self._run_merged += 1
        self.changes.append(OrgChange(
            day=self.day, town=surv.town, kind=surv.kind, change="merge",
            org_id=surv.org_id,
            detail=f"merged {absorbed.org_id} into {surv.org_id}"))
        self._run_merges += 1
        self._refresh_counts()
        return True

    def _check_splits_merges(self) -> None:
        self._sync_indexes()
        for org in list(self._active_orgs.values()):
            self._split_org(org)
        # Merge pass: two small same-town, same-kind organisations.
        # The town/kind index already groups operating orgs in
        # orgs-dict order, so no per-day rebuild is needed.
        for (town, kind), ids in list(self._idx_town_kind.items()):
            orgs = [self._active_orgs[i] for i in ids
                    if i in self._active_orgs
                    and self._active_orgs[i].status == "operating"]
            small = [o for o in orgs
                     if o.members < MERGE_CAPACITY_FRACTION * o.capacity]
            while len(small) >= 2:
                first, second = small[0], small[1]
                if self.merge_orgs(first.org_id, second.org_id):
                    small = [o for o in small if o.org_id != second.org_id]
                else:
                    break

    # -- layer indices ---------------------------------------------------
    def _update_indices(self) -> None:
        self._sync_indexes()
        for town in self.places():
            pop = self._cached("pop", town, self._place_population)
            members = self._members_by_town.get(town, 0.0)
            events_n = self._events_by_town.get(town, 0)
            share = (members / pop) if pop > 0 else 0.0
            backbone = self._cached("grievance", town, self._grievance)
            self.grievance_backbone_by_town[town] = backbone
            self.cohesion_by_town[town] = round(clamp(
                0.50 + 0.30 * share + 0.05 * min(1.0, events_n / 10.0),
                0.0, 1.0), 4)
            self.grievance_layer_by_town[town] = round(clamp(
                backbone - 0.05 * share - 0.002 * events_n, 0.0, 1.0), 4)
            self.trust_layer_by_town[town] = round(clamp(
                0.60 + 0.03 * share + 0.001 * events_n, 0.0, 1.0), 4)

    # -- step / run --------------------------------------------------------
    def step(self) -> None:
        self.base.step()
        self.day = self.base.day
        # Step-local caches: the base step has already run, and
        # this layer never writes population, grievance, labour
        # cap, or unplaced children, so these reads are frozen
        # for the rest of this step.  Cleared at the end, so no
        # cached value ever leaks into a later step.
        self._step_cache = {"labour": {}, "pop": {}, "grievance": {},
                            "unplaced": {}}
        try:
            self._sync_indexes()
            self._ensure_orgs()
            for org in list(self._active_orgs.values()):
                self._advance_org(org)
            self._hold_events()
            self._check_splits_merges()
            self._update_indices()
        finally:
            self._step_cache = None

    def run(self, days: int) -> "ReligionCultureWorld":
        for _ in range(days):
            self.step()
        return self

    # -- totals / validation ------------------------------------------------
    def operating(self) -> List[Org]:
        return [o for o in self.orgs.values() if o.status == "operating"]

    def totals(self) -> Dict[str, float]:
        # Running totals (see module header); _sync_indexes
        # rebuilds them from a full scan if a caller mutated
        # orgs/changes/rel_events directly, so a totals() read
        # after direct insertion is still exact.
        self._sync_indexes()
        out: Dict[str, float] = {}
        out["orgs_formed"] = float(len(self.orgs))
        out["orgs_operating"] = float(sum(self._operating_by_kind.values()))
        out["orgs_closed"] = float(self._run_closed)
        out["orgs_merged"] = float(self._run_merged)
        out["members_total"] = float(sum(self._members_by_town.values()))
        out["leaders_total"] = float(self._run_leaders)
        out["leaders_graduates"] = float(self._run_graduates)
        out["cash_total"] = float(self._run_cash)
        out["donations_total"] = float(self._run_donations)
        out["event_donations_total"] = float(self._run_event_donations)
        out["events_total"] = float(len(self.rel_events))
        out["event_attendance_total"] = float(self._run_attendance)
        out["splits"] = float(self._run_splits)
        out["merges"] = float(self._run_merges)
        out["dissolutions"] = float(self._run_dissolutions)
        out["formations"] = float(self._run_formations)
        for kind in KINDS:
            out[f"{kind}_operating"] = float(
                self._operating_by_kind.get(kind, 0))
            out[f"{kind}_members"] = float(
                self._members_by_kind.get(kind, 0.0))
            out[f"{kind}_events"] = float(
                self._events_by_kind.get(kind, 0))
        return out

    def validate(self):
        checks: List[str] = []
        gaps: List[str] = []
        try:
            passed, base_checks, base_gaps = self.base.validate()
        except Exception as exc:  # base validation must not mask layer checks
            passed, base_checks, base_gaps = False, [], [f"base validate: {exc}"]
        checks.extend(base_checks)
        gaps.extend(base_gaps)
        for org in self.orgs.values():
            if not org.cash_identity_ok():
                gaps.append(f"org {org.org_id} ({org.town}, {org.kind}): "
                            f"cash ${org.cash:,.2f} breaks identity")
            if org.status == "operating" and org.members > org.capacity + 1.0:
                gaps.append(f"org {org.org_id}: members {org.members:.1f} "
                            f"> capacity {org.capacity:.1f}")
        for town in self.places():
            if town not in self.cohesion_by_town:
                gaps.append(f"indices missing for {town}")
        checks.append(f"religion: {len(self.operating())} operating "
                      f"organisations, {sum(o.members for o in self.operating()):,.0f} "
                      f"members, {len(self.rel_events)} events, "
                      f"{sum(1 for c in self.changes if c.change == 'split')} splits, "
                      f"{sum(1 for c in self.changes if c.change == 'merge')} merges, "
                      f"{sum(1 for c in self.changes if c.change == 'dissolved')} dissolutions")
        return (passed and not gaps), checks, gaps

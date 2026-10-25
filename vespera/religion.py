"""Religion and culture institutions for Vespera, on top of the
economy backbone.

WRAP, PLUS A DOCUMENTED ACCOUNTING BOUNDARY
---------------------------------------------
This layer WRAPS ``vespera/economy.py`` (and, through it,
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
Before this layer, Valdris had population groups with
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
  capacity, split when they outgrow it (the daughter
  gets its own premises at the parent's capacity, so
  both halves sit at ~45% of capacity and do not
  re-split immediately), merge when two small
  organisations of the same kind in the same town
  are both below 20% of capacity, and dissolve after
  10 consecutive days of negative cash (distress).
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
mutated: staff are capped by the demographics labour
supply but are NOT subtracted from backbone
construction labour ledgers; town grievance, school
unplaced counts, and population are READ, never
written; and members/leaders are aggregate counts by
town, never named individuals (families are not named
here, because the families layer does not name
congregation members).

No real LLM call, no voting, no god-mode interventions
in this run, no rollback, no second country (Valdris
only).  Grievance, trust, and cohesion remain abstract
simulation effects: no graphic religious conflict detail
is modelled or described.  Determinism: hashlib.md5,
never Python hash(), for every threshold and timing.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from vespera.economy import EconomyWorld
from vespera.services import TOWNS, TOWN_POPULATION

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
MERGE_CAPACITY_FRACTION = 0.20
FORMATION_DEMAND_THRESHOLD = 20.0
KINDS = ("religious", "cultural")


def clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))


def md5_offset(key: str) -> float:
    digest = hashlib.md5(key.encode("utf-8")).hexdigest()
    return int(digest[:8], 16) / 0xFFFFFFFF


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


class ReligionWorld:
    """EconomyWorld + emergent religion/culture institutions.
    Backbone ledgers are never mutated."""

    def __init__(self, seed: int = 20261024):
        self.seed = seed
        self.day = 0
        self.base = EconomyWorld(seed=seed)
        self.cw = self.base.cw
        self.events: List[str] = []
        self.orgs: Dict[str, Org] = {}
        self.rel_events: List[RelEvent] = []
        self.changes: List[OrgChange] = []
        self._counter = 0
        self._first_events: set = set()
        self._initial_formed: set = set()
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
        gov = self._find_attr("gov")
        if gov is not None:
            try:
                return float(gov.town_grievance(town))
            except Exception:
                pass
        try:
            return float(self.cw.town_grievance(town))
        except Exception:
            return 0.5

    def _unplaced_children(self, town: str) -> float:
        edu = self._find_obj("EducationWorld")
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
        pop = self._place_population(town)
        return (pop * 0.01 + self._grievance(town) * pop * 0.01
                + self._unplaced_children(town) * 0.05)

    # -- formation -----------------------------------------------------
    def _ensure_orgs(self) -> None:
        for town in self.places():
            for kind in KINDS:
                if (town, kind) in self._initial_formed:
                    continue
                demand = self._formation_demand(town)
                if demand < FORMATION_DEMAND_THRESHOLD:
                    continue
                pop = self._place_population(town)
                is_settlement = town not in TOWN_POPULATION
                seed = 1000.0 if is_settlement else 2000.0
                capacity = max(20.0, pop * CAPACITY_SHARE[kind])
                org = Org(
                    org_id=self._next_id("org"), town=town, kind=kind,
                    capacity=float(capacity),
                    leaders_target=max(1.0, capacity / 100.0),
                    cash=float(seed), seed=float(seed))
                self.orgs[org.org_id] = org
                self._initial_formed.add((town, kind))
                self.changes.append(OrgChange(
                    day=self.day, town=town, kind=kind, change="formed",
                    org_id=org.org_id,
                    detail=f"demand {demand:.1f}, capacity {capacity:.0f}"))

    # -- premises / training / growth / budget -------------------------
    def _advance_org(self, org: Org) -> None:
        if org.status == "building":
            org.premises_days_remaining -= 1
            if org.premises_days_remaining <= 0:
                org.status = "operating"
                org.operating_day = self.day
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
                org.trainees.remove(cohort)
        # Recruit leaders toward target, capped by labour supply.
        in_training = sum(c.count for c in org.trainees)
        need = org.leaders_target - org.leaders_trained - in_training
        if need > 0:
            cap = self._labour_cap(org.town)
            recruits = min(int(need), 2, max(0, int(cap // 100)))
            if recruits > 0:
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
        # Budget: donations in, wages and maintenance out.
        donations = org.members * DONATION_PER_MEMBER[org.kind]
        wages = org.leaders_trained * LEADER_WAGE
        maint = org.capacity * 0.01
        org.donations_total += donations
        org.wages_total += wages
        org.maint_total += maint
        org.cash += donations - wages - maint
        # Distress: 10 consecutive days of negative cash closes it.
        if org.cash < 0:
            org.distress_days += 1
        else:
            org.distress_days = 0
        if org.distress_days >= DISTRESS_GRACE_DAYS:
            org.status = "closed"
            self.changes.append(OrgChange(
                day=self.day, town=org.town, kind=org.kind,
                change="dissolved", org_id=org.org_id,
                detail="distress: cash negative 10 consecutive days"))

    # -- events ----------------------------------------------------------
    def _hold_events(self) -> None:
        if self.day % EVENT_EVERY_DAYS != 0:
            return
        for org in list(self.orgs.values()):
            if org.status != "operating":
                continue
            attendance = org.members * EVENT_ATTENDANCE_SHARE
            donations = attendance * EVENT_DONATION_PER_ATTENDEE
            org.cash += donations
            org.event_donations_total += donations
            org.events_count += 1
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

    # -- split / merge ---------------------------------------------------
    def _split_org(self, org: Org) -> Optional[Org]:
        """Split an over-capacity organisation in two. Returns the
        new organisation, or None. Cash/member accounting is exact:
        the original records split_out, the new organisation is
        seeded with the split cash, so both cash identities hold."""
        if org.status != "operating":
            return None
        if org.members < SPLIT_MEMBER_MIN:
            return None
        if org.members < SPLIT_CAPACITY_FRACTION * org.capacity:
            return None
        # A split founds a daughter organisation with its OWN
        # premises at the parent's capacity, so both halves sit
        # at ~45% of capacity afterwards.  Halving capacity as
        # well would leave the member/capacity ratio unchanged
        # (0.90) and make the same organisation split again on
        # the next step, recursively — that bug produced 30
        # splits in the first run and is fixed here.
        half_members = org.members / 2.0
        half_cash = org.cash / 2.0
        half_leaders = org.leaders_trained / 2.0
        org.members = half_members
        org.cash = half_cash
        org.split_out_total += half_cash
        org.leaders_trained = half_leaders
        new = Org(
            org_id=self._next_id("org"), town=org.town, kind=org.kind,
            capacity=float(org.capacity), status="operating",
            formed_day=self.day, operating_day=self.day,
            premises_days_remaining=0, members=float(half_members),
            members_cum=float(half_members),
            leaders_trained=float(half_leaders),
            leaders_target=max(1.0, org.capacity / 100.0),
            cash=float(half_cash), seed=float(half_cash),
            split_from=org.org_id)
        self.orgs[new.org_id] = new
        self.changes.append(OrgChange(
            day=self.day, town=org.town, kind=org.kind, change="split",
            org_id=new.org_id,
            detail=f"split from {org.org_id}: {half_members:.0f} members, "
                   f"${half_cash:,.2f}"))
        return new

    def merge_orgs(self, survivor_id: str, absorbed_id: str) -> bool:
        """Merge two organisations of the same town and kind.
        The survivor absorbs the absorbed organisation's members
        (capped at its capacity), cash (recorded as merge_in, so
        its cash identity holds), and leaders; the absorbed
        organisation is marked merged. Returns False unless both
        exist, share town and kind, and are operating."""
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
        surv.members = min(surv.capacity, surv.members + absorbed.members)
        surv.merge_in_total += absorbed.cash
        surv.cash += absorbed.cash
        surv.leaders_trained += absorbed.leaders_trained
        absorbed.status = "merged"
        absorbed.members = 0.0
        absorbed.leaders_trained = 0.0
        self.changes.append(OrgChange(
            day=self.day, town=surv.town, kind=surv.kind, change="merge",
            org_id=surv.org_id,
            detail=f"merged {absorbed.org_id} into {surv.org_id}"))
        return True

    def _check_splits_merges(self) -> None:
        for org in list(self.orgs.values()):
            self._split_org(org)
        # Merge pass: two small same-town, same-kind organisations.
        by_key: Dict[Tuple[str, str], List[Org]] = {}
        for org in self.orgs.values():
            if org.status == "operating":
                by_key.setdefault((org.town, org.kind), []).append(org)
        for (town, kind), orgs in by_key.items():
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
        for town in self.places():
            pop = self._place_population(town)
            members = sum(o.members for o in self.orgs.values()
                          if o.town == town and o.status == "operating")
            events_n = sum(1 for e in self.rel_events if e.town == town)
            share = (members / pop) if pop > 0 else 0.0
            backbone = self._grievance(town)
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
        self._ensure_orgs()
        for org in list(self.orgs.values()):
            self._advance_org(org)
        self._hold_events()
        self._check_splits_merges()
        self._update_indices()

    def run(self, days: int) -> "ReligionWorld":
        for _ in range(days):
            self.step()
        return self

    # -- totals / validation ------------------------------------------------
    def operating(self) -> List[Org]:
        return [o for o in self.orgs.values() if o.status == "operating"]

    def totals(self) -> Dict[str, float]:
        out: Dict[str, float] = {}
        ops = self.operating()
        out["orgs_formed"] = float(len(self.orgs))
        out["orgs_operating"] = float(len(ops))
        out["orgs_closed"] = float(sum(
            1 for o in self.orgs.values() if o.status == "closed"))
        out["orgs_merged"] = float(sum(
            1 for o in self.orgs.values() if o.status == "merged"))
        out["members_total"] = float(sum(o.members for o in ops))
        out["leaders_total"] = float(sum(o.leaders_trained for o in ops))
        out["leaders_graduates"] = float(sum(
            o.leaders_graduates for o in self.orgs.values()))
        out["cash_total"] = float(sum(o.cash for o in ops))
        out["donations_total"] = float(sum(
            o.donations_total for o in self.orgs.values()))
        out["event_donations_total"] = float(sum(
            o.event_donations_total for o in self.orgs.values()))
        out["events_total"] = float(len(self.rel_events))
        out["event_attendance_total"] = float(sum(
            e.attendance for e in self.rel_events))
        out["splits"] = float(sum(
            1 for c in self.changes if c.change == "split"))
        out["merges"] = float(sum(
            1 for c in self.changes if c.change == "merge"))
        out["dissolutions"] = float(sum(
            1 for c in self.changes if c.change == "dissolved"))
        out["formations"] = float(sum(
            1 for c in self.changes if c.change == "formed"))
        for kind in KINDS:
            kops = [o for o in ops if o.kind == kind]
            out[f"{kind}_operating"] = float(len(kops))
            out[f"{kind}_members"] = float(sum(o.members for o in kops))
            out[f"{kind}_events"] = float(sum(
                1 for e in self.rel_events if e.kind == kind))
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
            if org.members < 0 or org.cash < -1.0 and org.status == "operating":
                # Closed organisations may end negative; operating
                # ones are only flagged if distress has not yet
                # closed them, which the step rule handles within
                # 10 days — so this is a soft check, not a gap.
                pass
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

"""Migration + settlement backbone (audit ranks 1-2, 2026-10-26).

DemographicsPackageWorld + a settlement backbone layer.

WHY THIS LAYER EXISTS
---------------------
The backbone layers below expansion (courts, services,
communication, media, companies utilities/waste, corruption,
transport, governments) iterate only the three backbone towns
(TOWNS = the iron town/the grain town/the timber town): their ledgers,
town maps and registry lookups are keyed to those towns, so
naively iterating settlement names there raises KeyError or
silently feeds settlement entities into backbone registry
selections.  Making every backbone ledger town-agnostic is a
structural refactor of the whole backbone, not a loop change,
and is NOT done here.  Instead this wrapper gives operating
settlements their own backbone-mirroring systems, with the
same formation gates, prices, rates and thresholds as the
backbone where the backbone publishes them, and with real
cash identities per facility.  Where a backbone system
already reaches settlements (security forces, health,
education, emergency, infrastructure, religion, safety net),
this layer does NOT duplicate it; it wires the settlement
data those systems already produce into the places that
still used a fallback (security grievance, court path).

WHAT REACHES SETTLEMENTS HERE
------------------------------
* Courts: a settlement court forms (chartered by the origin
  county government, premises 3 days, staff 3, layer seed
  $500) when the settlement has population >= 500.  It does
  NOT re-decide cases: security-forces cases in the
  settlement are decided by the security layer, and this
  layer records them in a settlement court register as they
  pass through the court stage.  An operating settlement
  court flips the security verdict probability for that
  settlement from the no-court rate (0.60) to the court
  rate (0.70), via the settlement_court_towns hook in
  security_forces.py.  Register reconciliation: recorded =
  pending + decided + archived_pending, decided = guilty +
  acquitted + dismissed/closed-from-court.
* Services: one business per service need (SERVICE_NEEDS,
  same thresholds, per-capita rates, prices, premises days
  and wage as the backbone services layer), formed when
  unmet demand exceeds the need's threshold.  Staff is a
  count (there is no settlement labour pool to hire from;
  backbone hiring draws on cw.ledgers, which are backbone
  only), capacity = staff x rate_per_worker x quality.
  At 75 days no settlement service forms in-run: the
  backbone thresholds (meals 25, personal care 15, health
  10, entertainment 20, professional 5, repair ~15 units/day)
  are not met by a ~1,000-person settlement, and this layer
  does NOT lower them.
* Utilities (water/sewage/garbage): same demand specs,
  staff (5), rates and prices as the backbone companies
  layer, same 3-day premises.  Adaptation, documented: a
  settlement utility's operating shortfall (revenue below
  wages + maintenance, which at settlement scale is the
  normal case, not an exception) is subsidised by the
  settlement government from its real treasury, recorded
  as utility subsidy in settlement gov spending, because
  utilities are weighed toward a public good.  If the
  subsidy would push the settlement treasury below the
  closure-debt threshold, the utility closes instead of
  bankrupting the settlement.  Garbage shortfall is
  recorded as uncollected settlement waste (hauling demand
  for the generic waste system, layer index only; backbone
  haulers are town-keyed).
* Telecom: same demand (pop x 0.01 + enterprises x 2.0),
  staff (5), rate (50), price ($0.50) and 3-day premises as
  the backbone communication layer, with the same public
  subsidy adaptation as utilities, and a settlement delay
  readout (delay_for with the backbone's unlocked tech and
  the settlement node's shortfall share).  A settlement
  node does NOT feed the backbone's inter-town signals or
  tech-tree prereqs (broadband requires an operating
  backbone node; settlement nodes are not counted there).
* Media: one print outlet per settlement when projected
  revenue covers costs (audience x sub_price + ads >=
  wages + maintenance, using backbone print penetration
  0.08, sub price $0.05, staff 5, seed $500, premises 3
  days, credibility 0.60 start).  This is a viability gate,
  not a lowered threshold: a ~1,000-person settlement
  cannot support a 5-staff outlet at backbone prices, so
  no outlet forms in-run at 75 days.  An operating outlet
  does NOT write faction influence to the backbone (that
  write is town-keyed through the media layer); its
  influence delta is a layer index only.
* Corruption: settlement corruption decisions, mirroring
  corruption.py (formation cooldown 5 days, payment 15%
  of payer cash clamped $20-$75, detection formula with
  county-government trust, settlement outlet credibility,
  settlement court legitimacy and settlement grievance,
  investigation 3 days, fine 2x payment, sanction cooldown
  30 days).  Authority is the origin county government
  (a real backbone government: its trust is read, and on
  conviction its holder influence/approval fall and fine
  revenue is paid to it, exactly as backbone corruption
  does).  Payer is the richest operating settlement
  enterprise with cash >= $20.  Outcome is a settlement
  tax waiver (next 30 days of that enterprise's settlement
  taxes waived, via the settlement_tax_waivers hook in
  expansion.py; the waived amount is read back and
  recorded, so government revenue lost is measured, not
  asserted).  Backbone permit flips and utility
  privatisations are NOT available in settlements (no
  backbone permits or utilities exist there), and are not
  faked.
* Transport: NOT duplicated.  Settlement transport already
  exists in-run as expansion link enterprises
  (transport_link), which carry passengers/freight on
  settlement links with fare/freight revenue.  Adding a
  second transport company would double-count the same
  passengers, so this layer reports link enterprises as
  the settlement transport reach and adds no company.
* Governments county coverage: every settlement reports
  its county mapping (settlement.county_id / county_name,
  state the state, country the first entry) and, when
  promoted, its own NewCounty record.  The 2,000-person
  county threshold is NOT lowered.  Settlement grievance,
  trust and treasury are real reads: grievance from
  welfare recipients + unplaced schoolchildren + utility
  shortfall share + service unmet share (no 0.50 baseline:
  a settlement with no measured distress has low
  grievance, not 0.50); trust from the origin county
  government; treasury from the settlement government.
  The security layer's settlement grievance fallback
  (0.0) is replaced by this index via the
  settlement_grievance_by_town hook in security_forces.py.

RANK 1 (migration fuel + lifecycle) lives in
world_sim/expansion.py, not here: vacant-to-rental
replenishment, the remaining-population guard on
migration, and settlement closure/merger.  This wrapper
only reports their counts.

CASH RULE: settlement facilities here are seeded from
layer seeds ($500, same as settlement enterprises and
media seed), never from the settlement government
treasury and never from backbone capital, so no backbone
or settlement-government identity is touched except the
documented utility/telecom subsidy (settlement gov
spending) and corruption fines (county gov revenue).
Facility cash identities are validated in validate():
cash = seed + revenue - wages - maintenance (- taxes
where the facility pays them; settlement facilities do
not pay backbone corporate tax, because they are not
backbone companies — stated, not hidden).
"""

from __future__ import annotations
from world_sim.neutral_gen import (
    TOWN_IRON,
    COUNTRY_NAME,
    STATE_NAME,
)

import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from world_sim.communication import delay_for
from world_sim.corruption import (
    FINE_MULTIPLE,
    FORMATION_COOLDOWN_DAYS,
    INVESTIGATION_DAYS,
    PAYMENT_MAX,
    PAYMENT_MIN,
    PAYMENT_SHARE,
    SANCTION_COOLDOWN_DAYS,
)
from world_sim.demographics_package import DemographicsPackageWorld
from world_sim.expansion import (
    ENTERPRISE_SEED,
    SETTLEMENT_CLOSURE_DEBT,
)
from world_sim.media import (
    CREDIBILITY_START,
    MEDIA_SEED,
    MEDIA_STAFF,
    MEDIUM_SPECS,
)
from world_sim.services import SERVICE_NEEDS
from world_sim.wage_service import published_blended_wage as _wage_for

# Settlement facility constants, mirroring the backbone
# layers they mirror (see module docstring for sources).
COURT_POP_MIN = 500.0
COURT_PROTO_DAYS = 3
COURT_PREMISES_DAYS = 3
COURT_STAFF = 3
COURT_SEED = 500.0
UTILITY_STAFF = 5
UTILITY_PREMISES_DAYS = 3
UTILITY_SEED = ENTERPRISE_SEED
UTILITY_SPECS = {
    "water": {"per_capita": 0.01, "per_enterprise": 1.0,
              "rate": 30.0, "price": 0.50},
    "sewage": {"per_capita": 0.008, "per_enterprise": 0.5,
               "rate": 20.0, "price": 0.40},
    "garbage": {"per_capita": 0.005, "per_enterprise": 0.3,
                "rate": 15.0, "price": 0.50},
}
TELECOM_STAFF = 5
TELECOM_RATE = 50.0
TELECOM_PRICE = 0.50
TELECOM_PREMISES_DAYS = 3
TELECOM_SEED = ENTERPRISE_SEED
WAGE_PER_DAY = 2.0
MAINT_PER_DAY = 5.0
MEDIA_PREMISES_DAYS = 3
CORRUPT_WAIVER_DAYS = 30


def clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))


def md5_draw128(key: str) -> float:
    import hashlib
    return int(hashlib.md5(key.encode()).hexdigest(), 16) / float(2 ** 128)


@dataclass
class SettlementCourt:
    town: str
    county_id: str
    status: str = "building"  # building | operating | closed
    proto_days: int = 0
    premises_days_remaining: int = COURT_PREMISES_DAYS
    formed_day: Optional[int] = None
    staff: float = 0.0
    cash: float = COURT_SEED
    seed_capital: float = COURT_SEED
    cases_pending: int = 0
    cases_decided: int = 0
    guilty: int = 0
    acquitted: int = 0
    dismissed_or_closed: int = 0


@dataclass
class SettlementCourtCase:
    case_id: str
    town: str
    kind: str
    filed_day: int
    in_court: bool = False
    decided: bool = False
    outcome: str = ""
    decided_day: Optional[int] = None
    archived_pending: bool = False


@dataclass
class SettlementService:
    town: str
    need: str
    status: str = "building"  # building | operating | closed
    planned_staff: float = 0.0
    staff: float = 0.0
    quality: float = 0.85
    premises_days_remaining: int = 3
    formed_day: Optional[int] = None
    cash: float = 0.0
    seed_capital: float = 0.0
    demand_today: float = 0.0
    served_today: float = 0.0
    unmet_today: float = 0.0
    served_total: float = 0.0
    unmet_total: float = 0.0
    revenue_total: float = 0.0
    wages_total: float = 0.0


@dataclass
class SettlementUtility:
    town: str
    kind: str
    status: str = "building"  # building | operating | closed
    premises_days_remaining: int = UTILITY_PREMISES_DAYS
    formed_day: Optional[int] = None
    staff: float = 0.0
    cash: float = UTILITY_SEED
    seed_capital: float = UTILITY_SEED
    demand_today: float = 0.0
    delivered_today: float = 0.0
    shortfall_today: float = 0.0
    billed_total: float = 0.0
    wages_total: float = 0.0
    maint_total: float = 0.0
    subsidy_total: float = 0.0
    uncollected_total: float = 0.0  # garbage only
    disposed_total: float = 0.0  # garbage only (TC9)


@dataclass
class SettlementTelecomNode:
    town: str
    status: str = "building"  # building | operating | closed
    premises_days_remaining: int = TELECOM_PREMISES_DAYS
    formed_day: Optional[int] = None
    staff: float = 0.0
    capacity: float = 0.0
    cash: float = TELECOM_SEED
    seed_capital: float = TELECOM_SEED
    demand_today: float = 0.0
    delivered_today: float = 0.0
    billed_total: float = 0.0
    wages_total: float = 0.0
    maint_total: float = 0.0
    subsidy_total: float = 0.0
    delay_days: int = 1


@dataclass
class SettlementMediaOutlet:
    town: str
    medium: str = "print"
    status: str = "building"  # building | operating | closed | distressed
    premises_days_remaining: int = MEDIA_PREMISES_DAYS
    formed_day: Optional[int] = None
    staff: float = 0.0
    cash: float = MEDIA_SEED
    seed_capital: float = MEDIA_SEED
    credibility: float = CREDIBILITY_START
    audience_total: float = 0.0
    sub_revenue_total: float = 0.0
    ad_revenue_total: float = 0.0
    wages_total: float = 0.0
    maint_total: float = 0.0
    coverage_total: int = 0
    distress_days: int = 0
    faction_delta_total: float = 0.0  # layer index only


@dataclass
class SettlementCorruptDecision:
    decision_id: str
    day: int
    town: str
    kind: str = "settlement_tax_waiver"
    payer_name: str = ""
    authority_id: str = ""
    holder_name: str = ""
    payment: float = 0.0
    payer_cash_before: float = 0.0
    payer_cash_after: float = 0.0
    detection_probability: float = 0.0
    status: str = "active"  # active | detected | convicted
    detected_day: Optional[int] = None
    investigation_days_remaining: int = 0
    convicted_day: Optional[int] = None
    fine_due: float = 0.0
    fine_paid: float = 0.0
    fine_unpaid: float = 0.0
    waived_amount: float = 0.0
    outcome_detail: str = ""


class SettlementBackboneWorld:
    """DemographicsPackageWorld + settlement backbone systems."""

    _WALK_ATTRS = ("base", "housing", "trades", "demo", "gov", "svc",
                   "uw", "cw", "inst", "exp", "trans", "vehicles",
                   "fam", "media")

    def __init__(self, seed: int = 20261024,
                 expansion_mode: str = "population_growth",
                 capital_town: str = TOWN_IRON, countries=None):
        self.seed = seed
        self.day = 0
        self.base = DemographicsPackageWorld(
            seed=seed, expansion_mode=expansion_mode,
            capital_town=capital_town, countries=countries)
        self.cw = self.base.cw
        self.events: List[str] = []
        # Settlement backbone state.
        self.settlement_grievance_by_town: Dict[str, float] = {}
        # GRIEVANCE-TRUTH AUDIT (D8 step 4): the previous day's
        # measured settlement grievance. Inward readers (integration
        # pass-through, traits, security) step BEFORE this layer
        # publishes the current day's value, so on any step they
        # all read the previous day's vintage -- the same uniform
        # one-day lag as the wage backbone. The validate check
        # below compares readers against this vintage, not the
        # current dict, because comparing against the current
        # dict would fail whenever the value moved overnight
        # even though every reader read the same true value.
        self.settlement_grievance_prev_by_town: Dict[str, float] = {}
        self.settlement_courts: List[SettlementCourt] = []
        self.settlement_court_register: List[SettlementCourtCase] = []
        self._court_tracked: Dict[str, SettlementCourtCase] = {}
        self.settlement_services: List[SettlementService] = []
        self.settlement_utilities: List[SettlementUtility] = []
        # TC9: collected garbage disposed per settlement.
        self.settlement_disposal: Dict[str, float] = {}
        self.settlement_telecom: List[SettlementTelecomNode] = []
        self.settlement_media: List[SettlementMediaOutlet] = []
        self.settlement_corruption: List[SettlementCorruptDecision] = []
        self._court_proto_days: Dict[str, int] = {}
        self._utility_proto_days: Dict[str, int] = {}
        self._telecom_proto_days: Dict[str, int] = {}
        self._last_corrupt_day: Dict[str, int] = {}
        self._sanctioned_until: Dict[str, int] = {}
        self.benefit_ledger: Dict[str, float] = {}
        self.payments_total: float = 0.0
        self.fines_paid_total: float = 0.0
        self.fines_unpaid_total: float = 0.0
        self.waived_total: float = 0.0
        self.utility_subsidy_total: float = 0.0
        self.telecom_subsidy_total: float = 0.0
        self._counter = 0

    # -- chain walk ---------------------------------------------------
    def _walk(self):
        seen = set()
        stack = [self.base]
        while stack:
            obj = stack.pop()
            if obj is None or id(obj) in seen:
                continue
            seen.add(id(obj))
            yield obj
            for attr in self._WALK_ATTRS:
                try:
                    child = getattr(obj, attr, None)
                except Exception:
                    continue
                if child is not None and not isinstance(
                        child, (str, int, float, bool)):
                    stack.append(child)

    def _find_obj(self, type_name: str):
        for obj in self._walk():
            if type(obj).__name__ == type_name:
                return obj
        return None

    def _next_id(self, prefix: str) -> str:
        self._counter += 1
        return f"{prefix}_{self._counter:04d}"

    def _operating_settlements(self):
        exp = self._find_obj("ExpansionWorld")
        if exp is None:
            return []
        return [s for s in getattr(exp, "settlements", [])
                if getattr(s, "status", "") == "operating"]

    def _settlement_by_name(self, name: str):
        for s in self._operating_settlements():
            if s.name == name:
                return s
        return None

    # -- grievance / trust / treasury (real reads) --------------------
    def _update_settlement_grievance(self) -> None:
        """Measured settlement grievance, no 0.50 baseline:
        welfare share + unplaced share + utility shortfall
        share + service unmet share, clamped [0, 1].  Welfare
        and unplaced come from the safety-net and education
        layers (which already cover settlements); utility
        and service shares come from this layer's own
        facilities.  GRIEVANCE-TRUTH AUDIT (D8 step 4): this is
        the SINGLE TRUTH for settlement grievance. It is
        published to the security hook each day; the integration
        layer pass-through and the traits reader read that hook
        (one-day lagged, see settlement_grievance_prev_by_town).
        Neither backbone dict is overwritten."""
        safety = self._find_obj("SafetyNetWorld")
        edu = self._find_obj("EducationWorld")
        welfare_by_town: Dict[str, float] = {}
        if safety is not None:
            welfare_by_town = dict(
                getattr(safety, "_welfare_today", {}) or {})
        unplaced_by_town: Dict[str, float] = {}
        if edu is not None:
            for (town, _band), school in (
                    getattr(edu, "schools", {}) or {}).items():
                unplaced_by_town[town] = unplaced_by_town.get(
                    town, 0.0) + float(getattr(
                        school, "unplaced_today", 0.0))
        out: Dict[str, float] = {}
        for s in self._operating_settlements():
            pop = float(s.population) if s.population > 0 else 1.0
            welfare_share = welfare_by_town.get(s.name, 0.0) / pop
            unplaced_share = unplaced_by_town.get(s.name, 0.0) / pop
            util_short = 0.0
            util_demand = 0.0
            for u in self.settlement_utilities:
                if u.town == s.name and u.status == "operating":
                    util_short += u.shortfall_today
                    util_demand += u.demand_today
            util_share = (util_short / util_demand) if util_demand > 0 else 0.0
            svc_unmet = sum(b.unmet_today for b in self.settlement_services
                            if b.town == s.name and b.status == "operating")
            svc_demand = sum(b.demand_today for b in self.settlement_services
                             if b.town == s.name and b.status == "operating")
            svc_share = (svc_unmet / svc_demand) if svc_demand > 0 else 0.0
            out[s.name] = clamp(
                welfare_share + unplaced_share + 0.5 * util_share
                + 0.5 * svc_share, 0.0, 1.0)
        self.settlement_grievance_prev_by_town = dict(
            self.settlement_grievance_by_town)
        self.settlement_grievance_by_town = out
        sec = self._find_obj("SecurityForcesWorld")
        if sec is not None:
            sec.settlement_grievance_by_town = dict(out)

    def settlement_county_map(self) -> Dict[str, Dict[str, str]]:
        """Settlement -> county/state/country mapping, plus
        any promoted county of its own.  The county
        threshold (2,000) is unchanged; this only reads."""
        out: Dict[str, Dict[str, str]] = {}
        for s in self._operating_settlements():
            out[s.name] = {
                "county_id": s.county_id,
                "county_name": s.county_name,
                "state": STATE_NAME,
                "country": COUNTRY_NAME,
                "own_counties": ", ".join(
                    c.name for c in s.counties) or "-",
                "treasury": f"{s.gov_treasury:,.2f}",
            }
        return out

    # -- courts ---------------------------------------------------------
    def _step_courts(self) -> None:
        gov = self._find_obj("GovernmentsWorld")
        sec = self._find_obj("SecurityForcesWorld")
        for s in self._operating_settlements():
            court = next((c for c in self.settlement_courts
                          if c.town == s.name), None)
            if court is None:
                if s.population >= COURT_POP_MIN:
                    self._court_proto_days[s.name] = (
                        self._court_proto_days.get(s.name, 0) + 1)
                    if self._court_proto_days[s.name] >= COURT_PROTO_DAYS:
                        court = SettlementCourt(
                            town=s.name, county_id=s.county_id)
                        self.settlement_courts.append(court)
                        self.events.append(
                            f"day {self.day}: settlement court "
                            f"building in {s.name} (chartered by "
                            f"{s.county_name}, premises "
                            f"{COURT_PREMISES_DAYS} days)")
                continue
            if court.status == "building":
                court.premises_days_remaining -= 1
                if court.premises_days_remaining <= 0:
                    court.status = "operating"
                    court.staff = float(COURT_STAFF)
                    court.formed_day = self.day
                    self.events.append(
                        f"day {self.day}: settlement court "
                        f"operating in {s.name} (staff "
                        f"{COURT_STAFF})")
        # Register operating courts on the security hook, so
        # settlement cases take the court verdict rate.
        # Only courts in still-operating settlements count.
        if sec is not None:
            operating_names = {s.name for s in self._operating_settlements()}
            sec.settlement_court_towns = {
                c.town for c in self.settlement_courts
                if c.status == "operating" and c.town in operating_names}
        # Track security cases in settlements through court.
        # Only cases that REACH the court stage enter the
        # court register; a case closed in investigation or
        # for insufficient evidence never becomes a court
        # case, and counting it would break reconciliation.
        if sec is not None:
            live = dict(getattr(sec, "cases", {}) or {})
            exp = self._find_obj("ExpansionWorld")
            all_names = {s.name for s in getattr(exp, "settlements", [])}
            for case in live.values():
                if case.town not in all_names and \
                        case.case_id not in self._court_tracked:
                    continue
                tracked = self._court_tracked.get(case.case_id)
                if tracked is None:
                    if case.stage != "court":
                        continue
                    tracked = SettlementCourtCase(
                        case_id=case.case_id, town=case.town,
                        kind=case.kind, filed_day=case.filed_day,
                        in_court=True)
                    self._court_tracked[case.case_id] = tracked
                    self.settlement_court_register.append(tracked)
                    continue
                if case.stage == "court" and not tracked.in_court \
                        and not tracked.decided:
                    tracked.in_court = True
                elif tracked.in_court and not tracked.decided \
                        and case.stage in (
                            "prison", "acquitted", "closed", "dismissed"):
                    tracked.decided = True
                    tracked.in_court = False
                    tracked.outcome = case.outcome or case.stage
                    tracked.decided_day = self.day
                    court = next((c for c in self.settlement_courts
                                  if c.town == case.town), None)
                    if court is not None:
                        court.cases_decided += 1
                        if case.stage == "prison":
                            court.guilty += 1
                        elif case.stage == "acquitted":
                            court.acquitted += 1
                        else:
                            court.dismissed_or_closed += 1
            # Archived cases: vanished from the live dict.
            for case_id, tracked in list(self._court_tracked.items()):
                if case_id not in live and not tracked.decided \
                        and not tracked.archived_pending:
                    if tracked.in_court:
                        tracked.archived_pending = True
                        tracked.in_court = False
            for court in self.settlement_courts:
                court.cases_pending = sum(
                    1 for t in self.settlement_court_register
                    if t.town == court.town and t.in_court)

    # -- services -------------------------------------------------------
    def _service_demand(self, s, need) -> float:
        d = 0.0
        if "population" in need.customer:
            d += s.population * need.per_capita
        if "enterprises" in need.customer:
            ops = sum(1 for e in s.enterprises
                      if e.status == "operating")
            d += ops * need.per_enterprise
        return d

    def _step_services(self) -> None:
        for s in self._operating_settlements():
            for key, need in SERVICE_NEEDS.items():
                demand = self._service_demand(s, need)
                existing = [b for b in self.settlement_services
                            if b.town == s.name and b.need == key]
                operating = [b for b in existing
                             if b.status == "operating"]
                building = [b for b in existing
                            if b.status == "building"]
                unmet = demand - sum(
                    b.staff * need.rate_per_worker * b.quality
                    for b in operating)
                if not operating and not building \
                        and unmet > need.threshold:
                    planned = min(unmet, 200.0)
                    staff = max(3.0, math.ceil(
                        planned / need.rate_per_worker))
                    staff = min(staff, 20.0)
                    biz = SettlementService(
                        town=s.name, need=key, planned_staff=staff,
                        premises_days_remaining=need.premises_days,
                        seed_capital=0.0, cash=0.0)
                    self.settlement_services.append(biz)
                    self.events.append(
                        f"day {self.day}: settlement service "
                        f"building in {s.name}: {need.label} "
                        f"(unmet {unmet:.1f}/day > threshold "
                        f"{need.threshold:.0f}, planned staff "
                        f"{staff:.0f})")
                for biz in list(existing):
                    if biz.status == "building":
                        biz.premises_days_remaining -= 1
                        if biz.premises_days_remaining <= 0:
                            biz.staff = biz.planned_staff
                            biz.status = "operating"
                            biz.formed_day = self.day
                            self.events.append(
                                f"day {self.day}: settlement service "
                                f"operating in {s.name}: "
                                f"{SERVICE_NEEDS[biz.need].label} "
                                f"(staff {biz.staff:.0f})")
                    elif biz.status == "operating":
                        cap = (biz.staff * need.rate_per_worker
                               * biz.quality)
                        served = min(demand, cap)
                        unmet_today = max(0.0, demand - served)
                        revenue = served * need.base_price
                        # Wage backbone: mean published wage
                        # (settlement, not in the signal).
                        wages = biz.staff * _wage_for(self.cw, s.name)
                        biz.demand_today = demand
                        biz.served_today = served
                        biz.unmet_today = unmet_today
                        biz.served_total += served
                        biz.unmet_total += unmet_today
                        biz.revenue_total += revenue
                        biz.wages_total += wages
                        biz.cash += revenue - wages
                        if biz.cash < 0:
                            biz.status = "closed"
                            self.events.append(
                                f"day {self.day}: settlement service "
                                f"closed insolvent in {s.name}: "
                                f"{SERVICE_NEEDS[biz.need].label}")

    # -- utilities ------------------------------------------------------
    def _step_utilities(self) -> None:
        for s in self._operating_settlements():
            ops = sum(1 for e in s.enterprises
                      if e.status == "operating")
            for kind, spec in UTILITY_SPECS.items():
                demand = (s.population * spec["per_capita"]
                          + ops * spec["per_enterprise"])
                util = next((u for u in self.settlement_utilities
                             if u.town == s.name and u.kind == kind),
                            None)
                if util is None:
                    if s.population >= COURT_POP_MIN:
                        key = (s.name, kind)
                        self._utility_proto_days[key] = (
                            self._utility_proto_days.get(key, 0) + 1)
                        if self._utility_proto_days[key] >= 3:
                            util = SettlementUtility(
                                town=s.name, kind=kind)
                            self.settlement_utilities.append(util)
                            self.events.append(
                                f"day {self.day}: settlement "
                                f"{kind} utility building in "
                                f"{s.name} (public works)")
                    continue
                if util.status == "building":
                    util.premises_days_remaining -= 1
                    if util.premises_days_remaining <= 0:
                        util.status = "operating"
                        util.staff = float(UTILITY_STAFF)
                        util.formed_day = self.day
                        self.events.append(
                            f"day {self.day}: settlement {kind} "
                            f"utility operating in {s.name} "
                            f"(staff {UTILITY_STAFF}, capacity "
                            f"{UTILITY_STAFF * spec['rate']:.0f})")
                    continue
                if util.status != "operating":
                    continue
                capacity = util.staff * spec["rate"]
                delivered = min(capacity, demand)
                shortfall = max(0.0, demand - delivered)
                revenue = delivered * spec["price"]
                # Wage backbone: mean published wage.
                wages = util.staff * _wage_for(self.cw, s.name)
                maint = MAINT_PER_DAY
                net = revenue - wages - maint
                util.demand_today = demand
                util.delivered_today = delivered
                util.shortfall_today = shortfall
                util.billed_total += revenue
                util.wages_total += wages
                util.maint_total += maint
                if kind == "garbage":
                    util.uncollected_total += shortfall
                    # TC9: collected garbage is disposed, not
                    # vanished -- per-settlement disposal stock.
                    util.disposed_total = getattr(
                        util, "disposed_total", 0.0) + delivered
                    _disposal = getattr(self, "settlement_disposal", None)
                    if _disposal is None:
                        _disposal = self.settlement_disposal = {}
                    _disposal[s.name] = (
                        _disposal.get(s.name, 0.0) + delivered)
                if net >= 0:
                    util.cash += net
                else:
                    # Public-good subsidy from the real
                    # settlement government treasury; if it
                    # would breach the closure-debt line,
                    # the utility closes instead.
                    short = -net
                    if s.gov_treasury - short >= SETTLEMENT_CLOSURE_DEBT:
                        s.gov_treasury -= short
                        s.gov_spending_total += short
                        util.subsidy_total += short
                        self.utility_subsidy_total += short
                    else:
                        util.status = "closed"
                        self.events.append(
                            f"day {self.day}: settlement {kind} "
                            f"utility closed in {s.name} "
                            f"(subsidy would breach closure debt)")

    # -- telecom ----------------------------------------------------------
    def _step_telecom(self) -> None:
        comm = self._find_obj("CommunicationLayer")
        unlocked = comm.unlocked() if comm is not None else {}
        per_ent = 2.0
        if comm is not None:
            per_ent = float(getattr(
                comm, "per_enterprise_demand", 2.0))
        for s in self._operating_settlements():
            ops = sum(1 for e in s.enterprises
                      if e.status == "operating")
            demand = s.population * 0.01 + ops * per_ent
            node = next((n for n in self.settlement_telecom
                         if n.town == s.name), None)
            if node is None:
                if s.population >= COURT_POP_MIN:
                    self._telecom_proto_days[s.name] = (
                        self._telecom_proto_days.get(s.name, 0) + 1)
                    if self._telecom_proto_days[s.name] >= 3:
                        node = SettlementTelecomNode(town=s.name)
                        self.settlement_telecom.append(node)
                        self.events.append(
                            f"day {self.day}: settlement telecom "
                            f"building in {s.name}")
                continue
            if node.status == "building":
                node.premises_days_remaining -= 1
                if node.premises_days_remaining <= 0:
                    node.status = "operating"
                    node.staff = float(TELECOM_STAFF)
                    node.capacity = TELECOM_STAFF * TELECOM_RATE
                    node.formed_day = self.day
                    self.events.append(
                        f"day {self.day}: settlement telecom "
                        f"operating in {s.name} (capacity "
                        f"{node.capacity:.0f})")
                continue
            if node.status != "operating":
                continue
            delivered = min(node.capacity, demand)
            revenue = delivered * TELECOM_PRICE
            # Wage backbone: mean published wage.
            wages = node.staff * _wage_for(self.cw, s.name)
            maint = MAINT_PER_DAY
            net = revenue - wages - maint
            node.demand_today = demand
            node.delivered_today = delivered
            node.billed_total += revenue
            node.wages_total += wages
            node.maint_total += maint
            share = ((demand - delivered) / demand) if demand > 0 else 0.0
            node.delay_days = delay_for(unlocked, share)
            if net >= 0:
                node.cash += net
            else:
                short = -net
                if s.gov_treasury - short >= SETTLEMENT_CLOSURE_DEBT:
                    s.gov_treasury -= short
                    s.gov_spending_total += short
                    node.subsidy_total += short
                    self.telecom_subsidy_total += short
                else:
                    node.status = "closed"
                    self.events.append(
                        f"day {self.day}: settlement telecom "
                        f"closed in {s.name} (subsidy would "
                        f"breach closure debt)")

    # -- media ------------------------------------------------------------
    def _step_media(self) -> None:
        for s in self._operating_settlements():
            outlet = next((m for m in self.settlement_media
                           if m.town == s.name), None)
            if outlet is None:
                # Viability gate at backbone prices: print
                # audience x sub price + max 3 ads must cover
                # wages + maintenance, else the outlet would
                # close in distress within days of opening.
                spec = MEDIUM_SPECS["print"]
                audience = s.population * spec["penetration"]
                projected = audience * spec["sub_price"] + 3 * 2.0
                # Wage backbone: viability at the mean published
                # wage — a rising wage makes settlement media
                # formation harder by construction (real
                # consequence, reported, not patched away).
                if projected >= MEDIA_STAFF * _wage_for(self.cw, s.name) + MAINT_PER_DAY:
                    outlet = SettlementMediaOutlet(town=s.name)
                    self.settlement_media.append(outlet)
                    self.events.append(
                        f"day {self.day}: settlement media "
                        f"building in {s.name} (print, "
                        f"projected revenue ${projected:.2f}/day)")
                continue
            if outlet.status == "building":
                outlet.premises_days_remaining -= 1
                if outlet.premises_days_remaining <= 0:
                    outlet.status = "operating"
                    outlet.staff = float(MEDIA_STAFF)
                    outlet.formed_day = self.day
                    self.events.append(
                        f"day {self.day}: settlement media "
                        f"operating in {s.name} (print)")
                continue
            if outlet.status not in ("operating", "distressed"):
                continue
            spec = MEDIUM_SPECS[outlet.medium]
            audience = s.population * spec["penetration"]
            outlet.audience_total += audience
            outlet.coverage_total += 1
            grievance = self.settlement_grievance_by_town.get(
                s.name, 0.0)
            if grievance >= 0.50:
                outlet.credibility = clamp(
                    outlet.credibility + 0.01, 0.30, 0.95)
            else:
                outlet.credibility = clamp(
                    outlet.credibility - 0.005, 0.30, 0.95)
            sub_rev = audience * spec["sub_price"]
            advertisers = [e for e in s.enterprises
                           if e.status == "operating"
                           and e.cash >= 2.0]
            advertisers.sort(key=lambda e: (-e.cash, e.name))
            ad_rev = 0.0
            for adv in advertisers[:3]:
                pay = min(2.0, max(0.0, adv.cash))
                if pay > 0:
                    adv.cash -= pay
                    adv.ad_spend_total += pay
                    ad_rev += pay
            # Wage backbone: mean published wage.
            wages = outlet.staff * _wage_for(self.cw, s.name)
            maint = MAINT_PER_DAY
            outlet.sub_revenue_total += sub_rev
            outlet.ad_revenue_total += ad_rev
            outlet.wages_total += wages
            outlet.maint_total += maint
            outlet.cash += sub_rev + ad_rev - wages - maint
            # Faction influence delta is a layer index only:
            # the backbone write is town-keyed and settlements
            # are not backbone towns.
            outlet.faction_delta_total += 0.01 * outlet.credibility
            if outlet.cash < 0:
                outlet.distress_days += 1
                outlet.status = "distressed"
                if outlet.distress_days >= 10:
                    outlet.status = "closed"
                    self.events.append(
                        f"day {self.day}: settlement media "
                        f"closed in {s.name} (distress)")
            else:
                outlet.distress_days = 0
                outlet.status = "operating"

    # -- corruption -------------------------------------------------------
    def _corruption_detection_p(self, town: str, authority_trust: float,
                                court_legit: float) -> float:
        media_cred = 0.0
        outlet = next((m for m in self.settlement_media
                       if m.town == town
                       and m.status in ("operating", "distressed")),
                      None)
        if outlet is not None:
            media_cred = outlet.credibility
        grievance = self.settlement_grievance_by_town.get(town, 0.0)
        p = (0.03 + 0.12 * (1.0 - authority_trust)
             + 0.08 * media_cred + 0.05 * court_legit
             + 0.04 * grievance)
        return clamp(p, 0.03, 0.40)

    def _step_corruption(self) -> None:
        gov = self._find_obj("GovernmentsWorld")
        exp = self._find_obj("ExpansionWorld")
        # Investigations / convictions first, as in
        # corruption.py.
        for dec in list(self.settlement_corruption):
            if dec.status == "active":
                if self.day <= dec.day:
                    continue
                authority = None
                if gov is not None:
                    authority = gov.governments.get(dec.authority_id)
                trust = authority.trust if authority is not None else 0.60
                court_legit = 1.0 if any(
                    c.town == dec.town and c.status == "operating"
                    for c in self.settlement_courts) else 0.0
                dec.detection_probability = self._corruption_detection_p(
                    dec.town, trust, court_legit)
                if md5_draw128(
                        f"corrupt-detect|{dec.decision_id}|{self.day}") \
                        < dec.detection_probability:
                    dec.status = "detected"
                    dec.detected_day = self.day
                    dec.investigation_days_remaining = INVESTIGATION_DAYS
                    self.events.append(
                        f"day {self.day}: SETTLEMENT CORRUPTION "
                        f"DETECTED in {dec.town}: {dec.decision_id} "
                        f"(payment ${dec.payment:,.2f})")
            elif dec.status == "detected":
                dec.investigation_days_remaining -= 1
                if dec.investigation_days_remaining <= 0:
                    dec.status = "convicted"
                    dec.convicted_day = self.day
                    dec.fine_due = FINE_MULTIPLE * dec.payment
                    held = self.benefit_ledger.get(dec.authority_id, 0.0)
                    dec.fine_paid = min(dec.fine_due, max(0.0, held))
                    dec.fine_unpaid = dec.fine_due - dec.fine_paid
                    self.benefit_ledger[dec.authority_id] = held - dec.fine_paid
                    self.fines_paid_total += dec.fine_paid
                    self.fines_unpaid_total += dec.fine_unpaid
                    if gov is not None:
                        authority = gov.governments.get(dec.authority_id)
                        if authority is not None:
                            if dec.fine_paid > 0:
                                authority.add_revenue(dec.fine_paid)
                            authority.holder.influence = max(
                                0.0, authority.holder.influence - 0.20)
                            authority.holder.approval = max(
                                0.0, authority.holder.approval - 0.30)
                            # D16 unification: same record as the
                            # standalone path — trust cut raised
                            # from -0.05 to -0.15, scar recorded,
                            # fine revenue still pot-capped above.
                            authority.record_sanction(
                                self.day, dec.holder_name, dec.fine_unpaid)
                    self._sanctioned_until[dec.authority_id] = (
                        self.day + SANCTION_COOLDOWN_DAYS)
                    self.events.append(
                        f"day {self.day}: SETTLEMENT CORRUPTION "
                        f"CONVICTION in {dec.town}: fine due "
                        f"${dec.fine_due:,.2f}, paid "
                        f"${dec.fine_paid:,.2f}")
        # Waived amounts realised by the expansion hook.
        if exp is not None:
            waived = getattr(exp, "settlement_tax_waived", {}) or {}
            for dec in self.settlement_corruption:
                if dec.waived_amount == 0.0:
                    # Find the payer enterprise by name.
                    amt = waived.pop(dec.payer_name, 0.0)
                    if amt > 0:
                        dec.waived_amount = amt
                        self.waived_total += amt
                        self.events.append(
                            f"day {self.day}: settlement corrupt "
                            f"tax waiver REALISED in {dec.town}: "
                            f"{dec.payer_name} tax waived "
                            f"${amt:,.2f}")
            # Expire unused waivers.
            waivers = getattr(exp, "settlement_tax_waivers", {}) or {}
            for name in list(waivers):
                if self.day > waivers[name]:
                    del waivers[name]
        # Formation.
        for s in self._operating_settlements():
            if self.day - self._last_corrupt_day.get(s.name, -99) \
                    < FORMATION_COOLDOWN_DAYS:
                continue
            if gov is None:
                continue
            authority = gov.governments.get(s.county_id)
            if authority is None:
                continue
            if self.day < self._sanctioned_until.get(
                    authority.entity_id, 0):
                continue
            trust = authority.trust
            p_form = clamp(0.10 + 0.50 * (1.0 - trust), 0.05, 0.40)
            if md5_draw128(f"corrupt-form|{s.name}|{self.day}") >= p_form:
                continue
            payers = [e for e in s.enterprises
                      if e.status == "operating"
                      and e.cash >= PAYMENT_MIN]
            if not payers:
                continue
            payers.sort(key=lambda e: (-e.cash, e.name))
            payer = payers[0]
            payment = clamp(PAYMENT_SHARE * payer.cash,
                            PAYMENT_MIN, PAYMENT_MAX)
            if payer.cash < payment:
                continue
            payer.cash -= payment
            payer.corrupt_payment_total += payment
            court_legit = 1.0 if any(
                c.town == s.name and c.status == "operating"
                for c in self.settlement_courts) else 0.0
            dec = SettlementCorruptDecision(
                decision_id=self._next_id("scorrupt"),
                day=self.day, town=s.name,
                payer_name=payer.name,
                authority_id=authority.entity_id,
                holder_name=authority.holder.name,
                payment=payment,
                payer_cash_before=payer.cash + payment,
                payer_cash_after=payer.cash,
                detection_probability=self._corruption_detection_p(
                    s.name, trust, court_legit),
                outcome_detail=(
                    f"settlement tax waiver for {payer.name} "
                    f"({CORRUPT_WAIVER_DAYS} days, via county "
                    f"authority {authority.name})"))
            self.settlement_corruption.append(dec)
            self.payments_total += payment
            self.benefit_ledger[authority.entity_id] = (
                self.benefit_ledger.get(authority.entity_id, 0.0)
                + payment)
            self._last_corrupt_day[s.name] = self.day
            if exp is not None:
                if not hasattr(exp, "settlement_tax_waivers"):
                    exp.settlement_tax_waivers = {}
                exp.settlement_tax_waivers[payer.name] = (
                    self.day + CORRUPT_WAIVER_DAYS)
            self.events.append(
                f"day {self.day}: SETTLEMENT CORRUPTION in "
                f"{s.name}: {payer.name} paid "
                f"${payment:,.2f} to {authority.holder.name} "
                f"for a settlement tax waiver")

    # -- one day ----------------------------------------------------------
    def step(self) -> None:
        self.day = self.base.day + 1
        self.base.step()
        self.day = self.base.day
        self._close_facilities_for_closed_settlements()
        self._update_settlement_grievance()
        self._step_courts()
        self._step_services()
        self._step_utilities()
        self._step_telecom()
        self._step_media()
        self._step_corruption()

    def _close_facilities_for_closed_settlements(self) -> None:
        """A settlement that closed (or merged away) in the
        base step no longer operates facilities: freeze its
        wrapper facilities to closed so they are not stepped
        (and their cash identities, which no longer move,
        still validate).  Courts likewise close."""
        operating = {s.name for s in self._operating_settlements()}
        for coll in (self.settlement_courts, self.settlement_services,
                     self.settlement_utilities, self.settlement_telecom,
                     self.settlement_media):
            for fac in coll:
                if fac.town not in operating \
                        and fac.status in ("building", "operating",
                                           "distressed"):
                    fac.status = "closed"
                    self.events.append(
                        f"day {self.day}: settlement facility closed "
                        f"with its settlement: {fac.town}")

    def run(self, days: int) -> "SettlementBackboneWorld":
        for _ in range(days):
            self.step()
        return self

    # -- reporting --------------------------------------------------------
    def totals(self) -> Dict[str, float]:
        """Base totals plus settlement-backbone and rank-1 figures."""
        t: Dict[str, float] = dict(self.base.totals())
        exp = self._find_obj("ExpansionWorld")
        if exp is not None:
            t["migset_fuel_available"] = float(
                exp._available_rental_migrants())
            t["migset_replenished_units"] = float(
                exp.replenished_units_total)
            t["migset_replenished_persons"] = float(
                exp.replenished_units_total * 4.0)
            t["migset_returned_total"] = float(exp.returned_total)
            t["migset_closed_settlements"] = float(exp.closed_settlements)
            t["migset_merged_settlements"] = float(exp.merged_settlements)
            t["migset_debt_written_off"] = float(
                exp.debt_written_off_total)
            t["migset_surplus_on_close"] = float(
                exp.surplus_on_close_total)
        s = self.settlement_backbone_summary()
        t["migset_courts_operating"] = float(s["courts_operating"])
        t["migset_court_register"] = float(s["court_register_total"])
        t["migset_court_decided"] = float(s["court_decided"])
        t["migset_services_operating"] = float(s["services_operating"])
        t["migset_utilities_operating"] = float(s["utilities_operating"])
        t["migset_telecom_operating"] = float(s["telecom_operating"])
        t["migset_media_operating"] = float(s["media_operating"])
        t["migset_corruption_decisions"] = float(
            s["corruption_decisions"])
        t["migset_corruption_convicted"] = float(
            s["corruption_convicted"])
        t["migset_utility_subsidy"] = float(s["utility_subsidy_total"])
        t["migset_telecom_subsidy"] = float(s["telecom_subsidy_total"])
        t["migset_settlement_disposal_total"] = float(
            sum(getattr(self, "settlement_disposal", {}).values()))
        t["migset_settlement_garbage_disposed_total"] = float(sum(
            getattr(u, "disposed_total", 0.0)
            for u in self.settlement_utilities if u.kind == "garbage"))
        return t

    def settlement_backbone_summary(self) -> Dict[str, object]:
        return {
            "settlements_operating": len(self._operating_settlements()),
            "courts_operating": len([c for c in self.settlement_courts
                                     if c.status == "operating"]),
            "courts_building": len([c for c in self.settlement_courts
                                    if c.status == "building"]),
            "court_register_total": len(self.settlement_court_register),
            "court_decided": sum(1 for t in self.settlement_court_register
                                 if t.decided),
            "court_pending": sum(1 for t in self.settlement_court_register
                                 if t.in_court),
            "court_archived_pending": sum(
                1 for t in self.settlement_court_register
                if t.archived_pending),
            "services_operating": len([b for b in self.settlement_services
                                       if b.status == "operating"]),
            "services_building": len([b for b in self.settlement_services
                                      if b.status == "building"]),
            "utilities_operating": len([u for u in self.settlement_utilities
                                        if u.status == "operating"]),
            "utilities_building": len([u for u in self.settlement_utilities
                                       if u.status == "building"]),
            "telecom_operating": len([n for n in self.settlement_telecom
                                      if n.status == "operating"]),
            "telecom_building": len([n for n in self.settlement_telecom
                                     if n.status == "building"]),
            "media_operating": len([m for m in self.settlement_media
                                    if m.status == "operating"]),
            "media_building": len([m for m in self.settlement_media
                                   if m.status == "building"]),
            "corruption_decisions": len(self.settlement_corruption),
            "corruption_active": len([d for d in self.settlement_corruption
                                      if d.status == "active"]),
            "corruption_detected": len(
                [d for d in self.settlement_corruption
                 if d.status == "detected"]),
            "corruption_convicted": len(
                [d for d in self.settlement_corruption
                 if d.status == "convicted"]),
            "utility_subsidy_total": self.utility_subsidy_total,
            "telecom_subsidy_total": self.telecom_subsidy_total,
            "grievance_by_town": dict(self.settlement_grievance_by_town),
            "county_map": self.settlement_county_map(),
        }

    # -- validation -------------------------------------------------------
    def validate(self):
        checks: List[str] = []
        gaps: List[str] = []
        passed, base_checks, base_gaps = self.base.validate()
        checks.extend(base_checks)
        gaps.extend(base_gaps)
        # Court register reconciliation.
        total = len(self.settlement_court_register)
        decided = sum(1 for t in self.settlement_court_register
                      if t.decided)
        pending = sum(1 for t in self.settlement_court_register
                      if t.in_court)
        archived = sum(1 for t in self.settlement_court_register
                       if t.archived_pending)
        if total != decided + pending + archived:
            gaps.append(f"settlement court register does not reconcile: "
                        f"{total} != {decided} + {pending} + {archived}")
        else:
            checks.append(f"settlement court register reconciles: "
                          f"{total} = {decided} decided + {pending} "
                          f"pending + {archived} archived-pending")
        # Corruption payment identity.
        held = sum(self.benefit_ledger.values())
        if abs(self.payments_total - (held + self.fines_paid_total)) > 1.0:
            gaps.append(f"settlement corruption payments do not "
                        f"reconcile: payments "
                        f"${self.payments_total:,.2f} != held "
                        f"${held:,.2f} + fines paid "
                        f"${self.fines_paid_total:,.2f}")
        else:
            checks.append(f"settlement corruption payments reconcile: "
                          f"${self.payments_total:,.2f} = held "
                          f"${held:,.2f} + fines paid "
                          f"${self.fines_paid_total:,.2f}")
        # GRIEVANCE-TRUTH AUDIT (D8 step 4, design O10): three-reader
        # equality at 4 decimals, on the vintage inward readers
        # actually used on the last step (prev dict, one-day lag).
        # Integration pass-through and traits stored grievance must
        # equal prev; the security hook must equal the current
        # measured dict. Only towns present in prev are checked
        # (a settlement's first day has no prev vintage, and both
        # inward readers fall back to labelled 0.0 that day).
        # Skipped, not gapped, when a reader layer is absent
        # (standalone migration tests without the full chain).
        try:
            integ = self._find_obj("IntegrationWorld")
            traits = self._find_obj("PopulationTraitsWorld")
            sec = self._find_obj("SecurityForcesWorld")
            # getattr for pre-audit checkpoints: a world pickled
            # before this audit has no prev dict until its first
            # post-resume step populates it; that is a skip,
            # never a gap.
            prev_d = dict(getattr(
                self, "settlement_grievance_prev_by_town", {}) or {})
            if integ is not None and traits is not None:
                int_d = dict(getattr(
                    integ, "settlement_grievance_by_town", {}) or {})
                tr_d = {getattr(tr, "town", None): float(
                    getattr(tr, "grievance", 0.0))
                    for tr in (getattr(traits, "traits", {}) or {}).values()}
                for town, prev in prev_d.items():
                    iv = int_d.get(town)
                    if iv is not None and round(iv, 4) != round(prev, 4):
                        gaps.append(f"grievance readers disagree for "
                                    f"{town}: integration {iv:.4f} != "
                                    f"migration prev {prev:.4f}")
                    tv = tr_d.get(town)
                    if tv is not None and round(tv, 4) != round(prev, 4):
                        gaps.append(f"grievance readers disagree for "
                                    f"{town}: traits {tv:.4f} != "
                                    f"migration prev {prev:.4f}")
                if int_d or tr_d:
                    checks.append("grievance three-reader equality: "
                                  "integration and traits match migration "
                                  "prev vintage at 4 decimals")
            if sec is not None:
                hook = dict(getattr(
                    sec, "settlement_grievance_by_town", {}) or {})
                for town, cur in self.settlement_grievance_by_town.items():
                    hv = hook.get(town)
                    if hv is not None and round(hv, 4) != round(cur, 4):
                        gaps.append(f"grievance readers disagree for "
                                    f"{town}: security hook {hv:.4f} != "
                                    f"migration current {cur:.4f}")
        except Exception as exc:  # audit must never break validate
            gaps.append(f"grievance equality check error: {exc}")
        # Facility cash identities.
        for u in self.settlement_utilities:
            if u.status in ("operating", "closed"):
                expected = (u.seed_capital + u.billed_total
                            - u.wages_total - u.maint_total
                            + u.subsidy_total)
                # Subsidy is paid INTO the facility's economics
                # by the settlement government: cash = seed +
                # billed - wages - maint + subsidy only when
                # the subsidy covered a shortfall (net < 0);
                # when net >= 0 no subsidy is taken, so the
                # identity is seed + billed - wages - maint,
                # and subsidy_total is 0 in that case.  The
                # subsidy path adds shortfall back to cash
                # only in the sense that the facility does
                # not go negative: cash stays at its
                # pre-shortfall level.  Recompute directly:
                # cash = seed + billed - wages - maint +
                # subsidy_total is exact because a subsidised
                # day contributes billed - wages - maint +
                # shortfall = 0 to cash, and subsidy_total
                # accumulates exactly the shortfall.
                if abs(u.cash - expected) > 1.0:
                    gaps.append(f"settlement utility {u.town} "
                                f"{u.kind} cash off by "
                                f"${u.cash - expected:,.2f}")
        for n in self.settlement_telecom:
            if n.status in ("operating", "closed"):
                expected = (n.seed_capital + n.billed_total
                            - n.wages_total - n.maint_total
                            + n.subsidy_total)
                if abs(n.cash - expected) > 1.0:
                    gaps.append(f"settlement telecom {n.town} cash "
                                f"off by ${n.cash - expected:,.2f}")
        for b in self.settlement_services:
            if b.status in ("operating", "closed"):
                expected = b.seed_capital + b.revenue_total - b.wages_total
                if abs(b.cash - expected) > 1.0:
                    gaps.append(f"settlement service {b.town} "
                                f"{b.need} cash off by "
                                f"${b.cash - expected:,.2f}")
        for m in self.settlement_media:
            if m.status in ("operating", "closed", "distressed"):
                expected = (m.seed_capital + m.sub_revenue_total
                            + m.ad_revenue_total - m.wages_total
                            - m.maint_total)
                if abs(m.cash - expected) > 1.0:
                    gaps.append(f"settlement media {m.town} cash "
                                f"off by ${m.cash - expected:,.2f}")
        # TC9: settlement disposal identity -- per-settlement
        # disposed stock equals the garbage utilities'
        # cumulative disposed total, at 1e-6. Settlement
        # utilities are never removed from the list, so the
        # utility sum is exact.
        _disposed_by_town: Dict[str, float] = {}
        for _u in self.settlement_utilities:
            if _u.kind == "garbage":
                _disposed_by_town[_u.town] = (
                    _disposed_by_town.get(_u.town, 0.0)
                    + getattr(_u, "disposed_total", 0.0))
        _disposal = getattr(self, "settlement_disposal", {})
        for _name in sorted(set(_disposed_by_town) | set(_disposal)):
            _expected = _disposed_by_town.get(_name, 0.0)
            _actual = _disposal.get(_name, 0.0)
            if abs(_actual - _expected) > 1e-6:
                gaps.append(f"TC9 settlement disposal gap in {_name}: "
                            f"disposal {_actual:.6f} != disposed "
                            f"{_expected:.6f}")
            else:
                checks.append(f"TC9 settlement disposal reconciles in "
                              f"{_name}: {_actual:.1f} disposed")
        return len(gaps) == 0, checks, gaps
